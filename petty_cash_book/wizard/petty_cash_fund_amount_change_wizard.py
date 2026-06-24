# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class PettyCashFundAmountChangeWizard(models.TransientModel):
    """Wizard to request a change to the Initial Fund Amount (opening balance)
    of a petty cash fund."""

    _name = "petty.cash.fund.amount.change.wizard"
    _description = "Petty Cash Fund Amount Change Wizard"

    fund_id = fields.Many2one(
        "petty.cash.fund",
        string="Petty Cash Fund",
        required=True,
        readonly=True,
        default=lambda self: self.env.context.get("default_fund_id"),
    )
    requested_amount = fields.Monetary(
        string="Requested New Opening Balance",
        currency_field="currency_id",
        required=True,
        help="The new value for the fund's Initial Fund Amount (opening balance).",
    )
    currency_id = fields.Many2one(related="fund_id.currency_id", readonly=True)
    reason = fields.Text(string="Reason for Change")

    @api.onchange("fund_id")
    def _onchange_fund_id(self):
        if self.fund_id:
            self.requested_amount = self.fund_id.opening_balance

    def action_request_change(self):
        self.ensure_one()
        if not self.fund_id:
            raise UserError(_("No petty cash fund specified."))
        if self.requested_amount < 0:
            raise UserError(_("Requested amount cannot be negative."))
        # Create the change request in draft state.
        change_request = self.env["petty.cash.fund.amount.change"].create(
            {
                "fund_id": self.fund_id.id,
                "requested_amount": self.requested_amount,
                "reason": self.reason,
                # state defaults to 'draft'
            }
        )
        # Optional: open the newly created request form.
        return {
            "type": "ir.actions.act_window",
            "name": _("Amount Change Request"),
            "res_model": "petty.cash.fund.amount.change",
            "view_mode": "form",
            "res_id": change_request.id,
            "target": "current",
        }