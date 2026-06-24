{
    'name': 'Petty Cash Management',
    'version': '19.0.2.0.0',
    'category': 'Accounting',
    'summary': 'Manage petty cash funds, vouchers, approvals, replenishments and reporting',
    'description': """
        Petty Cash Management Module for Odoo 19
        ==========================================

        A complete imprest petty cash solution:

        * Dedicated petty cash funds with custodians, journals, accounts,
          Initial Fund Amount (opening balance) and cash limits.
        * The Initial Fund Amount cannot be edited directly once the fund is
          live — changing it requires an Initial Amount Change Request that
          must pass Manager Approval and Finance Verification before it is
          applied, with a full audit trail (chatter) on both the request and
          the fund.
        * Expense vouchers and reimbursement (replenishment) vouchers are
          always recorded, listed, and reported on separately — never
          merged into one combined list or report.
        * Reimbursement vouchers can only be initiated through the
          "Replenish Cash (Quick)" wizard, never typed directly into a list,
          and they still go through the full standard approval workflow.
        * Configurable expense categories (Office Supplies, Transport,
          Refreshments, Maintenance, Miscellaneous, ...).
        * 4-stage approval workflow: Employee submission, Manager approval,
          Finance verification, Payment confirmation - with amount-based
          approval routing rules.
        * Segregation of duties: whoever submitted/requested an item cannot
          also approve, verify, or apply it themselves (maker-checker).
        * Configurable requirement for a receipt/invoice attachment before
          an expense voucher can be submitted (standard documentary-evidence
          control).
        * Automatic journal entry posting, fully integrated with the
          General Ledger and chart of accounts.
        * Real-time cash balance tracking (opening, receipts, payments, closing).
        * Multi-currency support with exchange rate handling.
        * Cash count / reconciliation for periodic and surprise audits.
        * Role based security: Petty Cash Officer, Manager, Accountant, Administrator.
        * Full audit trail via chatter (who created / approved / modified).
        * Download a Petty Cash Statement as PDF for a specific Month, Year,
          or custom Date Range, with Expenses and Reimbursements always
          shown in separate sections.
        * Reports: Petty Cash Statement (PDF), Petty Cash Ledger, Cash Book,
          Daily Expense Report, Daily Reimbursement Report, Expense Summary,
          Cash Balance, Custodian-wise.
        * Works out of the box on Odoo's mobile app for on-the-go expense
          submission and receipt capture.
    """,

    'author': 'Janith Harshana',
    'website': 'https://harshanawaj.vercel.app/',

    'license': 'LGPL-3',
    'depends': [
        'base',
        'mail',
        'account',
        'hr',
        'accountant'
    ],

    'data': [
        # Security: groups must load before rules/access/menus that reference them
        'security/petty_cash_security_groups.xml',
        'security/ir.model.access.csv',
        'security/petty_cash_security_rules.xml',

        # Sequences & demo configuration data
        'data/petty_cash_sequences.xml',
        'data/petty_cash_type_data.xml',

        # Views (wizard views must load before the views/actions that reference them)
        'views/petty_cash_setting_view.xml',
        'views/petty_cash_type_views.xml',
        'views/petty_cash_replenish_wizard_views.xml',
        'views/petty_cash_fund_amount_change_views.xml',
        'views/petty_cash_fund_amount_change_wizard_views.xml',
        'views/petty_cash_fund_views.xml',
        'views/petty_cash_voucher_views.xml',
        'views/petty_cash_count_views.xml',
        'views/petty_cash_report_views.xml',

        # Reports
        'report/petty_cash_report_actions.xml',
        'report/petty_cash_voucher_report_template.xml',
        'report/petty_cash_ledger_report_template.xml',
        'report/petty_cash_cash_book_report_template.xml',

        # Menu (last, references all actions above)
        'menu/petty_cash_menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
        ],
    },

    'installable': True,
    'application': True,
    'auto_install': False,

    'price': 0.0,
    'currency': 'USD',
}
