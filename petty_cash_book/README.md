# Petty Cash Management — Odoo 19

A complete imprest petty cash solution built on top of `account`, `hr`, and `mail`.

## What's included

| Feature | Where |
|---|---|
| Petty cash fund setup (custodian, journal, account, Initial Fund Amount, cash limit) | **Petty Cash → Petty Cash Funds** |
| **Initial Fund Amount is locked after creation** — changing it requires an approved Initial Amount Change Request | Fund form → "Request Amount Change" button; **Petty Cash → Transactions → Initial Amount Change Requests** |
| Expense vouchers — recorded, listed and reported **separately** from reimbursements | **Petty Cash → Transactions → Expense Vouchers** |
| Reimbursement vouchers — recorded, listed and reported **separately** from expenses; **can only be created through the Quick Reimburse wizard** | **Petty Cash → Transactions → Reimbursements** (view/approve only) + **Replenish Cash (Quick)** (create) |
| 4-stage approval workflow: Submit → Manager Approve → Finance Verify → Confirm Payment — used identically for expense vouchers, reimbursement vouchers, and Initial Amount Change Requests | On every voucher / change-request form |
| Segregation of duties (maker-checker): whoever submitted/requested an item cannot also approve, verify, confirm payment, or apply it | Enforced server-side on every approval step |
| Configurable requirement for a receipt/invoice attachment before an expense voucher can be submitted | Settings → Petty Cash → "Require Receipt for Expense Vouchers" (on by default) |
| Automatic journal entry posting on payment confirmation | Linked from each posted voucher ("Journal Entry" smart button) |
| Real-time balance tracking (Initial Fund Amount / receipts / payments / closing) | Fund form + Cash Balance Report |
| Quick replenishment wizard (imprest top-up to cash limit) | **Petty Cash → Transactions → Replenish Cash (Quick)** |
| Cash count / reconciliation for surprise audits | **Petty Cash → Cash Count / Audit** |
| **Download a Petty Cash Statement as PDF** for a specific Month, Year, or custom Date Range — Expenses and Reimbursements always in separate sections | **Petty Cash → Reporting → Petty Cash Statement (PDF)** |
| Reports: Voucher print, Petty Cash Ledger (PDF, separated sections), Cash Book (PDF), Daily Expense Report, Daily Reimbursement Report, Expense Summary, Cash Balance, Custodian-wise | **Petty Cash → Reporting** |
| Multi-currency vouchers with exchange rate to company currency | Voucher form (shown when fund currency ≠ company currency) |
| Role-based security: Officer / Manager / Accountant / Administrator | Settings → Users & Companies → Groups |
| Full audit trail (who created/requested/approved/applied/modified, and when) | Chatter on every fund, voucher, change-request, and count record |
| Mobile access | Works automatically through the standard Odoo mobile app — no extra setup |

## Installation

1. Copy the `petty_cash_book` folder into your Odoo `addons` path.
2. Update the apps list (Settings → Activate developer mode → Apps → Update Apps List).
3. Search for **"Petty Cash Management"** and click Install.
4. Dependencies (`base`, `mail`, `account`, `hr`) will be installed automatically if not already present.

## First-time setup

1. **Assign users to a role** (Settings → Users): Petty Cash Officer, Manager, Accountant, or Administrator.
2. **(Optional) Set company-wide defaults**: Settings → (search) Petty Cash — set a default journal, account, reimbursement source account, reimbursement limit, and whether a receipt attachment is required before an expense voucher can be submitted. These pre-fill new funds but each fund can override them.
3. **Configure expense categories**: Petty Cash → Configuration → Expense Categories. Five categories are pre-loaded (Office Supplies, Transport, Refreshments, Maintenance, Miscellaneous) — open each one and set its **Expense Account** before posting any voucher in that category. Optionally add amount-based approval rules per category.
4. **Create a Petty Cash Fund**: Petty Cash → Petty Cash Funds → New. Set the custodian (must be an `hr.employee` record), journal, account, **Initial Fund Amount** (opening balance — free to set only at this point), and cash limit.
5. You're ready to record vouchers.

## Day-to-day usage

**Recording an expense:**
Petty Cash → Transactions → Expense Vouchers → New → pick the fund, category, amount, payee, attach the receipt → Submit → workflow proceeds through approval → Confirm Payment posts the journal entry automatically.

**Topping up a fund (reimbursement):**
Petty Cash → Transactions → Replenish Cash (Quick) → pick the fund (the wizard suggests topping up to the cash limit) → creates a reimbursement voucher ready to route through the same standard approval workflow. This is the *only* way to create a reimbursement voucher — the **Reimbursements** list (Petty Cash → Transactions → Reimbursements) is for tracking and approving existing ones only; it cannot be used to type a new one in directly.

**Changing a fund's Initial Fund Amount:**
The Initial Fund Amount (opening balance) cannot be edited directly once a fund is saved — there is no plain field edit, by design. Open the fund and click **"Request Amount Change"**, enter the new amount and a reason, then Submit. The request must pass **Manager Approval** and **Finance Verification** before it is **Applied** — only then does the fund's Initial Fund Amount actually change. Every step (who requested, who approved, who verified, who applied, and when) is logged on the request's chatter and on the fund's own chatter.

**Surprise audit / cash count:**
Petty Cash → Cash Count / Audit → New → select the fund, count the physical cash, enter the amount. The system compares it against the book balance and flags shortage/overage.

**Downloading a Petty Cash Statement (PDF):**
Petty Cash → Reporting → Petty Cash Statement (PDF) → choose a fund (or leave empty for all funds) and a period — **Specific Month**, **Specific Year**, or **Custom Date Range** — then click **Download PDF**. The statement always shows Reimbursements and Expense Payments in two separate sections (never merged), with a reconciliation summary (Opening Balance b/f → + Reimbursements → − Expenses → Closing Balance c/f) and a per-category expense breakdown. Only posted (fully approved) vouchers are included.

## Notes on accounting integration

- Expense voucher journal entry: **Debit** the category's Expense Account, **Credit** the fund's Petty Cash Account.
- Reimbursement voucher journal entry: **Debit** the fund's Petty Cash Account, **Credit** the Source (Bank/Cash) Account.
- Entries post only at the final "Confirm Payment / Post" stage, and only after Finance Verification — by design, draft/pending vouchers never touch the General Ledger.
- If a voucher's category has no Expense Account configured, posting will raise a clear error asking you to configure it first (Petty Cash → Configuration → Expense Categories).

## Internal controls / standard accounting practice notes

- **Imprest system**: the fund is topped up back to its fixed float (the Initial Fund Amount / cash limit), not arbitrarily — this is the standard petty cash control model.
- **Authorization & audit trail for capital changes**: the Initial Fund Amount can only change through a request that passes Manager Approval + Finance Verification (Applied), exactly mirroring the approval rigor already used for vouchers. Nothing can silently change a fund's float.
- **Segregation of duties (maker-checker)**: on vouchers *and* on Initial Amount Change Requests, whoever submitted/requested an item is blocked from also approving, verifying, confirming payment, or applying it — even if they hold the approver role. This only restricts the *original submitter*; it does not enforce that every stage be performed by a different person (e.g. the same Accountant can both Finance-Verify and Confirm Payment/Apply, matching their normal role).
- **Documentary evidence**: expense vouchers require at least one receipt/invoice attachment before submission (toggle in Settings if your organization needs to relax this).
- **No negative cash / no overdraft**: an expense voucher cannot be posted if it would take a fund's balance below zero; the Initial Fund Amount and cash limit can never be negative.
- **Posting only after full approval**: journal entries are only created at the final "Confirm Payment / Post" stage — draft/pending vouchers never hit the General Ledger.
- **Separation of expense and reimbursement records**: by design, expenses and reimbursements are never combined in the same list, smart button, or report — they are recorded, displayed, and reported on independently end to end, including in the PDF statement.

## Security model

| Group | Can do |
|---|---|
| Petty Cash Officer | Create/submit vouchers, counts, and Initial Amount Change Requests for their own fund(s); upload receipts |
| Petty Cash Manager | Everything Officer can, plus manager-approve vouchers and amount-change requests, configure funds & categories |
| Petty Cash Accountant | Everything Officer can, plus finance-verify/confirm-payment on vouchers, finance-verify/apply on amount-change requests, full reporting |
| Petty Cash Administrator | Full access to everything, including security configuration and the data-migration escape hatch for direct reimbursement-voucher creation |

Record rules ensure Officers only see vouchers/funds/requests tied to their own employee record; Managers, Accountants, and Administrators see all funds within their company (or companies, in multi-company setups).

## Known limitations / things to verify in your environment

- This module ships without a live-tested install (the build environment had no Odoo runtime/PostgreSQL available); it has been validated through static checks — XML well-formedness, Python syntax, and exhaustive cross-referencing of every field, view, action, menu, security, and report-data reference against the model definitions. Please do a test install on a staging database before production use.
- The five default expense categories are created without an Expense Account (since the correct account depends on your chart of accounts/fiscal localization) — set these before posting.
- `account.account` domains assume the standard Odoo 17+ `company_ids` (Many2many) field; if you're on a heavily customized chart of accounts module this domain may need adjusting.
- Segregation of duties only blocks self-approval by the original submitter/requester; it does not require a *different* approver at every individual stage (e.g. the same Accountant may both Finance-Verify and Confirm Payment).
