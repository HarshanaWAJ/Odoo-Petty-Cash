from odoo import _, api, models, fields

class ResConfigSettings(models.TransientModel):

    _inherit = 'res.config.settings'

    petty_cash_journal_id = fields.Many2one(
        related="company_id.petty_cash_journal_id",
        readonly=False
    )

    petty_cash_account_id = fields.Many2one(
        related="company_id.petty_cash_account_id",
        readonly=False
    )

    petty_cash_reimbursement_account_id = fields.Many2one(
        related="company_id.petty_cash_reimbursement_account_id",
        readonly=False
    )

    petty_cash_reimbursement_limit = fields.Monetary(
        related="company_id.petty_cash_reimbursement_limit",
        readonly=False
    )

    petty_cash_require_receipt = fields.Boolean(
        related="company_id.petty_cash_require_receipt",
        readonly=False
    )