from odoo import _, api, models, fields
from odoo.exceptions import ValidationError, UserError

class PettyCashType(models.Model):

    _name = 'petty.cash.type'
    _description = 'Petty Cash Type Configuration'
    _order = 'sequence, name'

    name = fields.Char(string='Name', required=True)
    sequence = fields.Integer(default=10)
    expense_account_id = fields.Many2one(
        'account.account',
        string='Expense Account',
        help='Expense account for this petty cash type. Required before any voucher of this '
             'category can be posted to the General Ledger.'
    )
    approval_rule_ids = fields.One2many(
        "petty.cash.approval.rule",
        "petty_cash_type_id",
        string="Approval Rules",
    )
    active = fields.Boolean(string='Active', default=True)
    company_id = fields.Many2one(
        'res.company', string='Company', default=lambda self: self.env.company
    )
    voucher_count = fields.Integer(string='Vouchers', compute='_compute_voucher_count')

    _sql_constraints = [
        ('name_company_uniq', 'unique(name, company_id)', 'An expense category with this name already exists for this company.'),
    ]

    def _compute_voucher_count(self):
        for rec in self:
            rec.voucher_count = self.env['petty.cash.voucher'].search_count(
                [('petty_cash_type_id', '=', rec.id)]
            )

    def action_view_vouchers(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Vouchers'),
            'res_model': 'petty.cash.voucher',
            'view_mode': 'list,form',
            'domain': [('petty_cash_type_id', '=', self.id)],
        }