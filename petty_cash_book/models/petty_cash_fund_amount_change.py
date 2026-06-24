# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class PettyCashFundAmountChange(models.Model):
    """Initial Amount Change Request for a Petty Cash Fund.

    This model tracks requests to change the Initial Fund Amount (opening
    balance) of a petty cash fund. Each request must go through an approval
    workflow: Manager Approval -> Finance Verification -> Application.
    """

    _name = "petty.cash.fund.amount.change"
    _inherit = ["mail.thread"]
    _description = "Petty Cash Fund Amount Change Request"
    _order = "request_date desc, id desc"

    name = fields.Char(
        string="Request Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
    )
    fund_id = fields.Many2one(
        "petty.cash.fund",
        string="Petty Cash Fund",
        required=True,
        ondelete="cascade",
        tracking=True,
    )
    requested_amount = fields.Monetary(
        string="Requested New Opening Balance",
        currency_field="currency_id",
        required=True,
        tracking=True,
        help="The new value for the fund's Initial Fund Amount (opening balance).",
    )
    current_amount = fields.Monetary(
        string="Current Opening Balance",
        currency_field="currency_id",
        related="fund_id.opening_balance",
        readonly=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        related="fund_id.company_id",
        store=True,
        readonly=True,
    )
    currency_id = fields.Many2one(related="fund_id.currency_id", readonly=True)
    difference = fields.Monetary(
        string="Difference",
        currency_field="currency_id",
        compute="_compute_difference",
        help="Requested amount minus current opening balance.",
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("manager_approved", "Manager Approved"),
            ("finance_verified", "Finance Verified"),
            ("applied", "Applied"),
            ("rejected", "Rejected"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        default="draft",
        tracking=True,
    )
    request_date = fields.Date(
        string="Request Date",
        default=fields.Date.context_today,
        required=True,
    )
    manager_id = fields.Many2one(
        "res.users",
        string="Approving Manager",
        tracking=True,
    )
    manager_date = fields.Date(string="Manager Approval Date")
    finance_id = fields.Many2one(
        "res.users",
        string="Verifying Finance",
        tracking=True,
    )
    finance_date = fields.Date(string="Finance Verification Date")
    applied_date = fields.Date(string="Application Date")
    reason = fields.Text(string="Reason for Change")

    _sql_constraints = [
        (
            "requested_amount_positive",
            "CHECK(requested_amount >= 0)",
            "Requested amount cannot be negative.",
        )
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "petty.cash.fund.amount.change"
                ) or _("New")
        return super().create(vals_list)

    @api.depends("requested_amount", "current_amount")
    def _compute_difference(self):
        for request in self:
            request.difference = request.requested_amount - request.current_amount

    def action_manager_approve(self):
        self.ensure_one()
        if self.state != "draft":
            raise UserError(_("Only draft requests can be approved by manager."))
        self.write(
            {
                "state": "manager_approved",
                "manager_id": self.env.uid,
                "manager_date": fields.Date.context_today(self),
            }
        )

    def action_finance_verify(self):
        self.ensure_one()
        if self.state != "manager_approved":
            raise UserError(_("Only manager-approved requests can be verified by finance."))
        self.write(
            {
                "state": "finance_verified",
                "finance_id": self.env.uid,
                "finance_date": fields.Date.context_today(self),
            }
        )

    def action_apply(self):
        self.ensure_one()
        if self.state != "finance_verified":
            raise UserError(_("Only finance-verified requests can be applied."))
        # Update the fund's opening balance with the requested amount.
        # Use the context flag to bypass the write restriction on opening_balance.
        self.fund_id.with_context(petty_cash_allow_balance_change=True).write(
            {"opening_balance": self.requested_amount}
        )
        self.write(
            {
                "state": "applied",
                "applied_date": fields.Date.context_today(self),
            }
        )

    def action_reject(self):
        self.ensure_one()
        if self.state not in ("draft", "manager_approved", "finance_verified"):
            raise UserError(
                _(
                    "Only draft, manager-approved, or finance-verified requests can be rejected."
                )
            )
        self.write({"state": "rejected"})

    def action_cancel(self):
        self.ensure_one()
        if self.state in ("applied", "rejected", "cancelled"):
            raise UserError(_("Applied, rejected, or cancelled requests cannot be cancelled."))
        self.write({"state": "cancelled"})