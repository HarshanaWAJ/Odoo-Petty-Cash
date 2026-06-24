# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class PettyCashVoucher(models.Model):
    """Petty Cash Voucher.

    Two flavours share one model so they can share the same approval
    workflow, numbering, attachments and reporting — but they are always
    kept apart in menus, smart buttons and reports (never listed together):
      - 'expense'        : a small day-to-day payment out of the fund.
      - 'replenishment'   : a cash top-up / imprest reimbursement into the fund.

    Reimbursement vouchers can ONLY be created through the Quick Reimburse
    wizard (petty.cash.replenish.wizard) — see create() below — they still
    go through the exact same standard 4-stage approval as everything else;
    "quick" only describes how fast the entry point is, not the approval.

    Workflow (4-stage, configurable per petty.cash.type via
    petty.cash.approval.rule):
        draft -> submitted -> manager_approved -> finance_verified -> posted
    Any stage can be rejected back to draft, or cancelled.
    """

    _name = "petty.cash.voucher"
    _description = "Petty Cash Voucher"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, id desc"

    name = fields.Char(string="Voucher No.", copy=False, readonly=True, default=lambda self: _("New"))
    voucher_type = fields.Selection(
        [("expense", "Expense Payment"), ("replenishment", "Cash Replenishment")],
        string="Voucher Type",
        required=True,
        default="expense",
        tracking=True,
    )

    fund_id = fields.Many2one(
        "petty.cash.fund",
        string="Petty Cash Fund",
        required=True,
        tracking=True,
        domain="[('state', '=', 'active'), ('company_id', '=', company_id)]",
    )
    company_id = fields.Many2one(
        "res.company", string="Company", required=True, default=lambda self: self.env.company
    )
    currency_id = fields.Many2one(
        "res.currency", string="Currency", related="fund_id.currency_id", store=True, readonly=True
    )
    company_currency_id = fields.Many2one(
        "res.currency", string="Company Currency", related="company_id.currency_id", store=True, readonly=True
    )

    date = fields.Date(string="Date", required=True, default=fields.Date.context_today, tracking=True)

    # --- Expense-side fields ---
    petty_cash_type_id = fields.Many2one(
        "petty.cash.type",
        string="Expense Category",
        tracking=True,
        help="Office Supplies, Transport, Refreshments, Maintenance, Miscellaneous, etc.",
    )
    payee_partner_id = fields.Many2one("res.partner", string="Payee / Vendor")
    payee_name = fields.Char(
        string="Payee Name",
        help="Free-text payee name when there is no vendor record (e.g. taxi driver, small shop).",
    )
    description = fields.Text(string="Description / Purpose")

    # --- Replenishment-side fields ---
    source_account_id = fields.Many2one(
        "account.account",
        string="Source Account (Bank/Cash)",
        help="The bank or main cash account the top-up is coming from.",
    )

    # --- Amounts ---
    amount = fields.Monetary(string="Amount", required=True, currency_field="currency_id", tracking=True)
    exchange_rate = fields.Float(
        string="Exchange Rate",
        digits=(12, 6),
        default=1.0,
        help="Rate applied to convert the voucher amount into the company currency, when the fund "
        "currency differs from the company currency.",
    )
    amount_company_currency = fields.Monetary(
        string="Amount (Company Currency)",
        compute="_compute_amount_company_currency",
        store=True,
        currency_field="company_currency_id",
    )

    # --- Custodian / submitter ---
    employee_id = fields.Many2one(
        "hr.employee",
        string="Submitted By (Employee)",
        default=lambda self: self.env.user.employee_id,
        tracking=True,
    )

    # --- Attachments / audit evidence ---
    attachment_ids = fields.Many2many(
        "ir.attachment",
        "petty_cash_voucher_ir_attachments_rel",
        "voucher_id",
        "attachment_id",
        string="Receipts / Invoices",
        help="Scanned receipts, bills or supporting documents for this voucher.",
    )
    attachment_count = fields.Integer(string="Receipt Count", compute="_compute_attachment_count")

    # --- Approval workflow ---
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("manager_approved", "Manager Approved"),
            ("finance_verified", "Finance Verified"),
            ("posted", "Paid / Posted"),
            ("rejected", "Rejected"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        default="draft",
        tracking=True,
        copy=False,
    )
    required_approver_group_id = fields.Many2one(
        "res.groups",
        string="Required Approver Group",
        compute="_compute_required_approver_group",
        help="Resolved from the expense category's approval rules based on amount.",
    )

    submitted_by = fields.Many2one("res.users", string="Submitted By", readonly=True, copy=False)
    submitted_date = fields.Datetime(readonly=True, copy=False)
    manager_approved_by = fields.Many2one("res.users", string="Manager Approved By", readonly=True, copy=False)
    manager_approved_date = fields.Datetime(readonly=True, copy=False)
    finance_verified_by = fields.Many2one("res.users", string="Finance Verified By", readonly=True, copy=False)
    finance_verified_date = fields.Datetime(readonly=True, copy=False)
    paid_by = fields.Many2one("res.users", string="Payment Confirmed By", readonly=True, copy=False)
    paid_date = fields.Datetime(readonly=True, copy=False)
    rejected_by = fields.Many2one("res.users", string="Rejected By", readonly=True, copy=False)
    rejection_reason = fields.Text(string="Rejection Reason")

    # --- Accounting integration ---
    move_id = fields.Many2one("account.move", string="Journal Entry", readonly=True, copy=False)
    payment_id = fields.Many2one("account.payment", string="Related Payment", readonly=True, copy=False)

    notes = fields.Text(string="Internal Notes")

    _sql_constraints = [
        ("amount_positive", "CHECK(amount > 0)", "Voucher amount must be greater than zero."),
    ]

    # ------------------------------------------------------------------
    # Compute / onchange
    # ------------------------------------------------------------------
    @api.depends("amount", "exchange_rate")
    def _compute_amount_company_currency(self):
        for rec in self:
            rec.amount_company_currency = rec.amount * (rec.exchange_rate or 1.0)

    def _compute_attachment_count(self):
        for rec in self:
            rec.attachment_count = len(rec.attachment_ids)

    @api.depends("petty_cash_type_id", "amount")
    def _compute_required_approver_group(self):
        for rec in self:
            group = False
            rules = rec.petty_cash_type_id.approval_rule_ids.sorted("sequence")
            for rule in rules:
                if rule.min_amount <= rec.amount <= rule.max_amount:
                    group = rule.approver_group_id
                    break
            rec.required_approver_group_id = group

    @api.onchange("fund_id")
    def _onchange_fund_id(self):
        if self.fund_id:
            if self.voucher_type == "replenishment" and not self.source_account_id:
                self.source_account_id = self.fund_id.reimbursement_account_id

    @api.onchange("voucher_type")
    def _onchange_voucher_type(self):
        if self.voucher_type == "replenishment":
            self.petty_cash_type_id = False
            if self.fund_id:
                self.source_account_id = self.fund_id.reimbursement_account_id
        else:
            self.source_account_id = False

    @api.constrains("voucher_type", "petty_cash_type_id")
    def _check_expense_category_required(self):
        for rec in self:
            if rec.voucher_type == "expense" and not rec.petty_cash_type_id:
                raise ValidationError(_("An expense category is required for expense vouchers."))

    @api.constrains("voucher_type", "source_account_id")
    def _check_replenishment_source(self):
        for rec in self:
            if rec.voucher_type == "replenishment" and not rec.source_account_id:
                raise ValidationError(_("A source account is required for replenishment vouchers."))

    @api.constrains("amount", "fund_id", "voucher_type")
    def _check_cash_limit(self):
        for rec in self:
            if rec.voucher_type == "expense" and rec.fund_id and rec.fund_id.cash_limit:
                projected = rec.fund_id.closing_balance - rec.amount
                if projected < 0:
                    raise ValidationError(
                        _(
                            "This expense (%(amount)s) exceeds the available balance (%(balance)s) "
                            "of fund '%(fund)s'.",
                            amount=rec.amount,
                            balance=rec.fund_id.closing_balance,
                            fund=rec.fund_id.name,
                        )
                    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                seq_code = "petty.cash.voucher"
                vals["name"] = self.env["ir.sequence"].next_by_code(seq_code) or _("New")
        self._check_replenishment_only_via_wizard(vals_list)
        return super().create(vals_list)

    def _check_replenishment_only_via_wizard(self, vals_list):
        """Standard control rule: reimbursement/replenishment vouchers must
        only ever be initiated through the Quick Reimburse wizard, never
        typed directly into a list/form. Administrators retain an explicit
        escape hatch for data migration purposes."""
        if self.env.context.get("petty_cash_from_replenish_wizard"):
            return
        if self.env.user.has_group("petty_cash_book.group_petty_cash_administrator"):
            return
        for vals in vals_list:
            if vals.get("voucher_type") == "replenishment":
                raise UserError(
                    _(
                        "Reimbursement vouchers can only be created through the 'Replenish Cash "
                        "(Quick)' wizard, not by direct creation. Please use Petty Cash → "
                        "Transactions → Replenish Cash (Quick)."
                    )
                )

    # ------------------------------------------------------------------
    # Workflow actions
    # ------------------------------------------------------------------
    def action_submit(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Only draft vouchers can be submitted."))
            if (
                rec.voucher_type == "expense"
                and rec.company_id.petty_cash_require_receipt
                and not rec.attachment_ids
            ):
                raise UserError(
                    _(
                        "A receipt/invoice attachment is required before submitting an expense "
                        "voucher (company setting: Petty Cash → Require Receipt for Expense Vouchers)."
                    )
                )
            rec.write(
                {
                    "state": "submitted",
                    "submitted_by": self.env.user.id,
                    "submitted_date": fields.Datetime.now(),
                }
            )
            rec.message_post(body=_("Voucher submitted by %s for approval.") % self.env.user.name)

    def action_manager_approve(self):
        for rec in self:
            if rec.state != "submitted":
                raise UserError(_("Only submitted vouchers can be manager-approved."))
            rec._check_approver_authorized()
            rec._check_segregation_of_duties()
            rec.write(
                {
                    "state": "manager_approved",
                    "manager_approved_by": self.env.user.id,
                    "manager_approved_date": fields.Datetime.now(),
                }
            )
            rec.message_post(body=_("Approved by manager: %s") % self.env.user.name)

    def action_finance_verify(self):
        for rec in self:
            if rec.state != "manager_approved":
                raise UserError(_("Only manager-approved vouchers can be finance-verified."))
            if not rec.env.user.has_group("petty_cash_book.group_petty_cash_accountant") and not rec.env.user.has_group(
                "petty_cash_book.group_petty_cash_administrator"
            ):
                raise UserError(_("Only Finance/Accountant users can verify this voucher."))
            rec._check_segregation_of_duties()
            rec.write(
                {
                    "state": "finance_verified",
                    "finance_verified_by": self.env.user.id,
                    "finance_verified_date": fields.Datetime.now(),
                }
            )
            rec.message_post(body=_("Finance verification completed by %s") % self.env.user.name)

    def action_confirm_payment(self):
        """Final stage: confirm payment/receipt and post the journal entry."""
        for rec in self:
            if rec.state != "finance_verified":
                raise UserError(_("Only finance-verified vouchers can be paid/posted."))
            rec._check_segregation_of_duties()
            rec._post_journal_entry()
            rec.write(
                {
                    "state": "posted",
                    "paid_by": self.env.user.id,
                    "paid_date": fields.Datetime.now(),
                }
            )
            rec.message_post(body=_("Payment confirmed and journal entry posted by %s") % self.env.user.name)

    def action_reject(self):
        for rec in self:
            if rec.state in ("posted", "cancelled"):
                raise UserError(_("Posted or cancelled vouchers cannot be rejected."))
            rec.write({"state": "rejected", "rejected_by": self.env.user.id})
            rec.message_post(body=_("Voucher rejected by %s") % self.env.user.name)

    def action_reset_to_draft(self):
        for rec in self:
            if rec.state == "posted":
                raise UserError(_("Posted vouchers cannot be reset to draft. Cancel the journal entry first."))
            rec.write({"state": "draft"})

    def action_cancel(self):
        for rec in self:
            if rec.state == "posted" and rec.move_id and rec.move_id.state == "posted":
                raise UserError(_("Cancel/reverse the related journal entry before cancelling this voucher."))
            rec.write({"state": "cancelled"})

    def _check_approver_authorized(self):
        """Ensure the current user belongs to the group required by the
        amount-based approval rule on the expense category, if configured."""
        for rec in self:
            required_group = rec.required_approver_group_id
            if required_group and self.env.user not in required_group.users:
                raise UserError(
                    _("You are not authorized to approve this voucher. Required approver group: %s")
                    % required_group.name
                )

    def _check_segregation_of_duties(self):
        """Maker-checker control: whoever submitted the voucher cannot also
        approve, verify or confirm payment on it themselves."""
        for rec in self:
            if rec.submitted_by and self.env.user.id == rec.submitted_by.id:
                raise UserError(
                    _(
                        "Segregation of duties: %s submitted this voucher and cannot also approve, "
                        "verify or confirm payment on it."
                    )
                    % self.env.user.name
                )

    # ------------------------------------------------------------------
    # Accounting integration
    # ------------------------------------------------------------------
    def _get_credit_debit_accounts(self):
        """Return (debit_account, credit_account) for the journal entry."""
        self.ensure_one()
        if self.voucher_type == "expense":
            debit_account = self.petty_cash_type_id.expense_account_id
            credit_account = self.fund_id.account_id
        else:  # replenishment
            debit_account = self.fund_id.account_id
            credit_account = self.source_account_id
        return debit_account, credit_account

    def _post_journal_entry(self):
        self.ensure_one()
        if self.move_id:
            return self.move_id
        debit_account, credit_account = self._get_credit_debit_accounts()
        if not debit_account or not credit_account:
            raise UserError(_("Both debit and credit accounts must be configured before posting."))

        if self.voucher_type == "expense":
            label = self.description or self.petty_cash_type_id.name or _("Petty Cash Expense")
        else:
            label = self.description or _("Petty Cash Replenishment")

        move_vals = {
            "move_type": "entry",
            "journal_id": self.fund_id.journal_id.id,
            "date": self.date,
            "ref": self.name,
            "line_ids": [
                (
                    0,
                    0,
                    {
                        "name": label,
                        "account_id": debit_account.id,
                        "debit": self.amount_company_currency,
                        "credit": 0.0,
                        "partner_id": self.payee_partner_id.id or False,
                    },
                ),
                (
                    0,
                    0,
                    {
                        "name": label,
                        "account_id": credit_account.id,
                        "debit": 0.0,
                        "credit": self.amount_company_currency,
                        "partner_id": self.payee_partner_id.id or False,
                    },
                ),
            ],
        }
        move = self.env["account.move"].create(move_vals)
        move.action_post()
        self.move_id = move.id
        return move

    def action_view_journal_entry(self):
        self.ensure_one()
        if not self.move_id:
            raise UserError(_("No journal entry has been posted for this voucher yet."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Journal Entry"),
            "res_model": "account.move",
            "view_mode": "form",
            "res_id": self.move_id.id,
        }

    def action_view_attachments(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Receipts / Attachments"),
            "res_model": "ir.attachment",
            "view_mode": "list,form",
            "domain": [("id", "in", self.attachment_ids.ids)],
            "context": {
                "default_res_model": "petty.cash.voucher",
                "default_res_id": self.id,
            },
        }
