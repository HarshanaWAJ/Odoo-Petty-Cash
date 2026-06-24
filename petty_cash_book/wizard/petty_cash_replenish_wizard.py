# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class PettyCashReplenishWizard(models.TransientModel):
    """Quick wizard to record a replenishment / cash top-up transfer from
    the main bank or cash account into a petty cash fund (imprest system)."""

    _name = "petty.cash.replenish.wizard"
    _description = "Petty Cash Replenishment Wizard"

    fund_id = fields.Many2one("petty.cash.fund", string="Petty Cash Fund", required=True)
    date = fields.Date(string="Date", default=fields.Date.context_today, required=True)
    amount = fields.Monetary(string="Amount", required=True, currency_field="currency_id")
    currency_id = fields.Many2one(related="fund_id.currency_id")
    source_account_id = fields.Many2one(
        "account.account",
        string="Source Account (Bank/Cash)",
        required=True,
    )
    description = fields.Char(string="Description", default="Petty Cash Replenishment")

    @api.onchange("fund_id")
    def _onchange_fund_id(self):
        if self.fund_id:
            self.source_account_id = self.fund_id.reimbursement_account_id
            # Suggest topping up back to the cash limit (classic imprest system).
            if self.fund_id.cash_limit:
                shortfall = self.fund_id.cash_limit - self.fund_id.closing_balance
                if shortfall > 0:
                    self.amount = shortfall

    def action_create_voucher(self):
        self.ensure_one()
        if not self.source_account_id:
            raise UserError(_("Please select a source account for the replenishment."))
        # Context flag is the *only* sanctioned way to create a replenishment
        # voucher — see petty.cash.voucher._check_replenishment_only_via_wizard.
        voucher = self.env["petty.cash.voucher"].with_context(petty_cash_from_replenish_wizard=True).create(
            {
                "voucher_type": "replenishment",
                "fund_id": self.fund_id.id,
                "date": self.date,
                "amount": self.amount,
                "source_account_id": self.source_account_id.id,
                "description": self.description,
            }
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Replenishment Voucher"),
            "res_model": "petty.cash.voucher",
            "view_mode": "form",
            "res_id": voucher.id,
        }
