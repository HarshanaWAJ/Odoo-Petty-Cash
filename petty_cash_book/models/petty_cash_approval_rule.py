from odoo import api, fields, models
from odoo.exceptions import ValidationError


class PettyCashApprovalRule(models.Model):
    _name = "petty.cash.approval.rule"
    _description = "Petty Cash Approval Rule"
    _order = "sequence"

    sequence = fields.Integer(default=10)

    petty_cash_type_id = fields.Many2one(
        "petty.cash.type",
        required=True,
        ondelete="cascade",
    )

    min_amount = fields.Float(
        string="From Amount",
        required=True,
    )

    max_amount = fields.Float(
        string="To Amount",
        required=True,
    )

    approver_group_id = fields.Many2one(
        "res.groups",
        string="Approver Group",
        required=True,
    )

    company_id = fields.Many2one(
        "res.company",
        default=lambda self: self.env.company,
        required=True,
    )

    @api.constrains("min_amount", "max_amount")
    def _check_amounts(self):
        for rec in self:
            if rec.max_amount <= rec.min_amount:
                raise ValidationError(
                    "Maximum Amount must be greater than Minimum Amount."
                )