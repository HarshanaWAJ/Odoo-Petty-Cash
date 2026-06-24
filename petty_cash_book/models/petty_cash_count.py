# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class PettyCashCount(models.Model):
    """Physical cash count / reconciliation, used for surprise audits and
    periodic float verification. Compares the system (book) balance of a
    fund against the actual physical cash counted by the auditor."""

    _name = "petty.cash.count"
    _description = "Petty Cash Count / Reconciliation"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "count_date desc, id desc"

    name = fields.Char(string="Reference", copy=False, readonly=True, default=lambda self: _("New"))
    fund_id = fields.Many2one("petty.cash.fund", string="Petty Cash Fund", required=True, tracking=True)
    company_id = fields.Many2one(related="fund_id.company_id", store=True)
    currency_id = fields.Many2one(related="fund_id.currency_id", store=True)

    count_date = fields.Datetime(string="Count Date", default=fields.Datetime.now, required=True, tracking=True)
    counted_by = fields.Many2one(
        "res.users", string="Counted By", default=lambda self: self.env.user, tracking=True
    )
    is_surprise_audit = fields.Boolean(string="Surprise Audit", help="Mark if this was an unannounced spot-check.")

    book_balance = fields.Monetary(
        string="Book Balance (System)",
        currency_field="currency_id",
        compute="_compute_book_balance",
        store=True,
        help="Closing balance per the system at the time of count.",
    )
    physical_amount = fields.Monetary(string="Physical Cash Counted", currency_field="currency_id", required=True, tracking=True)
    variance = fields.Monetary(
        string="Variance (Physical - Book)", currency_field="currency_id", compute="_compute_variance", store=True
    )
    variance_status = fields.Selection(
        [("matched", "Matched"), ("shortage", "Shortage"), ("overage", "Overage")],
        compute="_compute_variance",
        store=True,
    )
    notes = fields.Text(string="Notes / Explanation")
    state = fields.Selection(
        [("draft", "Draft"), ("confirmed", "Confirmed")], default="draft", tracking=True
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code("petty.cash.count") or _("New")
        return super().create(vals_list)

    @api.depends("fund_id.closing_balance")
    def _compute_book_balance(self):
        for rec in self:
            rec.book_balance = rec.fund_id.closing_balance

    @api.depends("physical_amount", "book_balance")
    def _compute_variance(self):
        for rec in self:
            rec.variance = rec.physical_amount - rec.book_balance
            if not rec.currency_id or rec.currency_id.is_zero(rec.variance):
                rec.variance_status = "matched"
            elif rec.variance < 0:
                rec.variance_status = "shortage"
            else:
                rec.variance_status = "overage"

    def action_confirm(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Only draft counts can be confirmed."))
            rec.state = "confirmed"
            rec.message_post(
                body=_("Cash count confirmed. Book: %(book)s, Physical: %(phys)s, Variance: %(var)s")
                % {"book": rec.book_balance, "phys": rec.physical_amount, "var": rec.variance}
            )

    def action_reset_to_draft(self):
        self.write({"state": "draft"})
