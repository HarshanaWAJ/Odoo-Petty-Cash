from odoo import _, api, models, fields

class ResCompany(models.Model):

    _inherit = 'res.company'

    # These company-level defaults are used to pre-fill new Petty Cash Funds
    # (see petty.cash.fund). Each fund can still override them individually,
    # which supports multiple funds/custodians per company.
    petty_cash_journal_id = fields.Many2one(
        'account.journal',
        string='Default Petty Cash Journal',
    )
    petty_cash_account_id = fields.Many2one(
        "account.account",
        string="Default Petty Cash Account"
    )
    petty_cash_reimbursement_account_id = fields.Many2one(
        "account.account",
        string="Default Reimbursement Source Account"
    )
    petty_cash_reimbursement_limit = fields.Monetary(
        string="Default Maximum Reimbursement Amount",
        currency_field="currency_id"
    )
    petty_cash_require_receipt = fields.Boolean(
        string="Require Receipt for Expense Vouchers",
        default=True,
        help="When enabled (standard accounting practice — documentary evidence for every "
             "disbursement), an expense voucher cannot be submitted for approval unless at "
             "least one receipt/invoice is attached.",
    )