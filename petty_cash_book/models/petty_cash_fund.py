# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class PettyCashFund(models.Model):
    """A dedicated petty cash fund (imprest fund) managed by a custodian.

    Each fund has its own journal/account, opening balance, cash limit and
    currency. All vouchers (expenses and replenishments) are linked to a
    fund, and the fund's running balance is computed from its vouchers.
    """

    _name = "petty.cash.fund"
    _description = "Petty Cash Fund"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"

    name = fields.Char(string="Fund Name", required=True, tracking=True)
    code = fields.Char(string="Reference", copy=False, readonly=True, default=lambda self: _("New"))
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company", string="Company", required=True, default=lambda self: self.env.company
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        required=True,
        default=lambda self: self.env.company.currency_id,
        tracking=True,
    )

    # --- Custodian / responsible employee ---
    custodian_id = fields.Many2one(
        "hr.employee",
        string="Custodian",
        required=True,
        tracking=True,
        help="Employee responsible for holding and managing this petty cash fund.",
    )
    custodian_user_id = fields.Many2one(
        "res.users",
        string="Custodian User",
        related="custodian_id.user_id",
        store=True,
        help="System user linked to the custodian, used for access rights.",
    )
    department_id = fields.Many2one("hr.department", string="Department", related="custodian_id.department_id", store=True)

    # --- Journal / accounting setup ---
    journal_id = fields.Many2one(
        "account.journal",
        string="Petty Cash Journal",
        required=True,
        default=lambda self: self.env.company.petty_cash_journal_id,
        domain="[('type', 'in', ('cash', 'bank')), ('company_id', '=', company_id)]",
        tracking=True,
    )
    account_id = fields.Many2one(
        "account.account",
        string="Petty Cash Account",
        required=True,
        default=lambda self: self.env.company.petty_cash_account_id,
        domain="[('company_ids', 'in', company_id), ('account_type', 'not in', ('asset_receivable', 'liability_payable'))]",
        help="Balance sheet account representing the physical/cash value of this fund.",
    )
    reimbursement_account_id = fields.Many2one(
        "account.account",
        string="Replenishment Source Account",
        default=lambda self: self.env.company.petty_cash_reimbursement_account_id,
        domain="[('company_ids', 'in', company_id)]",
        help="Bank/cash account the fund is normally topped-up from (used as default on replenishments).",
    )

    # --- Opening balance & limits ---
    opening_balance = fields.Monetary(
        string="Initial Fund Amount (Opening Balance)",
        currency_field="currency_id",
        tracking=True,
        help="The fund's initial/imprest float. Free to set only while creating the fund. "
        "Once the fund is saved, this can only be changed by submitting an Initial Amount "
        "Change Request, which must pass Manager Approval and Finance Verification before "
        "it is applied — every change is logged on the audit trail (chatter) below.",
    )
    opening_date = fields.Date(string="Opening Date", default=fields.Date.context_today)
    cash_limit = fields.Monetary(
        string="Cash Limit (Float)",
        currency_field="currency_id",
        default=lambda self: self.env.company.petty_cash_reimbursement_limit,
        help="Maximum cash amount this fund is allowed to hold (imprest float limit).",
    )
    low_balance_warning = fields.Monetary(
        string="Low Balance Warning Threshold",
        currency_field="currency_id",
        help="When the closing balance drops below this amount, the fund is flagged for replenishment.",
    )

    voucher_ids = fields.One2many("petty.cash.voucher", "fund_id", string="Vouchers")
    amount_change_ids = fields.One2many(
        "petty.cash.fund.amount.change", "fund_id", string="Initial Amount Change Requests"
    )

    # --- Computed balances (real-time tracking) ---
    total_receipts = fields.Monetary(
        string="Total Receipts", compute="_compute_balances", currency_field="currency_id", store=True
    )
    total_payments = fields.Monetary(
        string="Total Payments", compute="_compute_balances", currency_field="currency_id", store=True
    )
    closing_balance = fields.Monetary(
        string="Closing Balance", compute="_compute_balances", currency_field="currency_id", store=True
    )
    # Expense and reimbursement vouchers are counted separately on purpose:
    # they must never be merged into a single list/figure (kept apart end to
    # end, from menus to smart buttons to reports).
    expense_voucher_count = fields.Integer(compute="_compute_voucher_count")
    replenishment_voucher_count = fields.Integer(compute="_compute_voucher_count")
    pending_amount_change_count = fields.Integer(compute="_compute_voucher_count")
    is_below_limit = fields.Boolean(string="Needs Replenishment", compute="_compute_balances", store=True)

    state = fields.Selection(
        [("active", "Active"), ("closed", "Closed")],
        string="Status",
        default="active",
        tracking=True,
    )

    _sql_constraints = [
        ("cash_limit_positive", "CHECK(cash_limit >= 0)", "Cash limit cannot be negative."),
        ("opening_balance_positive", "CHECK(opening_balance >= 0)", "Opening balance cannot be negative."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("code", _("New")) == _("New"):
                vals["code"] = self.env["ir.sequence"].next_by_code("petty.cash.fund") or _("New")
        return super().create(vals_list)

    @api.depends(
        "voucher_ids.state",
        "voucher_ids.amount",
        "voucher_ids.voucher_type",
        "opening_balance",
        "cash_limit",
        "low_balance_warning",
    )
    def _compute_balances(self):
        for fund in self:
            posted = fund.voucher_ids.filtered(lambda v: v.state == "posted")
            receipts = sum(posted.filtered(lambda v: v.voucher_type == "replenishment").mapped("amount"))
            payments = sum(posted.filtered(lambda v: v.voucher_type == "expense").mapped("amount"))
            fund.total_receipts = receipts
            fund.total_payments = payments
            fund.closing_balance = fund.opening_balance + receipts - payments
            fund.is_below_limit = bool(fund.low_balance_warning) and fund.closing_balance < fund.low_balance_warning

    def _compute_voucher_count(self):
        for fund in self:
            fund.expense_voucher_count = len(fund.voucher_ids.filtered(lambda v: v.voucher_type == "expense"))
            fund.replenishment_voucher_count = len(
                fund.voucher_ids.filtered(lambda v: v.voucher_type == "replenishment")
            )
            fund.pending_amount_change_count = len(
                fund.amount_change_ids.filtered(lambda c: c.state not in ("applied", "rejected", "cancelled"))
            )

    @api.constrains("cash_limit", "opening_balance")
    def _check_opening_within_limit(self):
        for fund in self:
            if fund.cash_limit and fund.opening_balance > fund.cash_limit:
                raise ValidationError(_("Opening balance cannot exceed the fund's cash limit."))

    def write(self, vals):
        """Standard internal-control rule: the Initial Fund Amount (opening
        balance) cannot be edited directly once the fund exists. It can only
        be changed through an approved Initial Amount Change Request
        (petty.cash.fund.amount.change), which writes back here with an
        explicit context flag after Manager Approval + Finance Verification.
        This keeps every change to the fund's float auditable and authorized.
        """
        if "opening_balance" in vals and not self.env.context.get("petty_cash_allow_balance_change"):
            raise UserError(
                _(
                    "The Initial Fund Amount (Opening Balance) cannot be edited directly. "
                    "Use the 'Request Amount Change' button and route it through the standard "
                    "approval workflow (Manager Approval + Finance Verification)."
                )
            )
        return super().write(vals)

    def action_close_fund(self):
        for fund in self:
            if fund.closing_balance:
                raise UserError(_("Cannot close a fund with a non-zero balance. Settle or transfer remaining cash first."))
            fund.state = "closed"

    def action_reopen_fund(self):
        self.write({"state": "active"})

    def action_view_expense_vouchers(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Expense Vouchers"),
            "res_model": "petty.cash.voucher",
            "view_mode": "list,form",
            "domain": [("fund_id", "=", self.id), ("voucher_type", "=", "expense")],
            "context": {"default_fund_id": self.id, "default_voucher_type": "expense"},
        }

    def action_view_replenishment_vouchers(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Reimbursements"),
            "res_model": "petty.cash.voucher",
            "view_mode": "list,form",
            "domain": [("fund_id", "=", self.id), ("voucher_type", "=", "replenishment")],
            "context": {"default_fund_id": self.id},
            # No manual creation here either: reimbursements may only be
            # initiated through the Quick Reimburse wizard (see point 2 of
            # the module's design rules). The dedicated no-create views are
            # injected via their XML ids in petty_cash_voucher_views.xml.
            "views": [
                (self.env.ref("petty_cash_book.petty_cash_voucher_view_list_replenishment").id, "list"),
                (self.env.ref("petty_cash_book.petty_cash_voucher_view_form_replenishment").id, "form"),
            ],
        }

    def action_request_amount_change(self):
        """Open the Quick wizard to request a change to the fund's Initial
        Amount. The request must still pass the standard approval workflow
        before it is applied — "quick" only refers to how fast the request
        itself is raised, not to skipping approval."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Request Initial Amount Change"),
            "res_model": "petty.cash.fund.amount.change.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_fund_id": self.id},
        }

    def action_view_amount_change_requests(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Initial Amount Change Requests"),
            "res_model": "petty.cash.fund.amount.change",
            "view_mode": "list,form",
            "domain": [("fund_id", "=", self.id)],
            "context": {"default_fund_id": self.id},
        }
