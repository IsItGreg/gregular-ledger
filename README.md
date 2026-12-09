# Gregular Ledger

A local spending and saving tracker. Import bank and credit card CSVs, review overlaps, and see what’s left for savings after spending. CSV imports, category suggestions, and reports run on your device without AI, API keys, or an account signup. SimpleFIN Bridge is optional for people who want to sync transactions.

## Install and run

1. Make sure you have Python 3.9 or newer and a browser. Gregular Ledger uses Python’s standard library, so there are no Python packages to install. [Download Python](https://www.python.org/downloads/)
2. On GitHub, choose **Code → Download ZIP**, extract it, and open the folder containing `server.py` and `VERSION`. With Git installed, you can also clone the repository.

   ```bash
   git clone https://github.com/IsItGreg/gregular-ledger.git
   cd gregular-ledger
   ```

3. Start Gregular Ledger from the project folder. On macOS, you can double-click **Start Gregular Ledger.command**. The terminal commands work on the platforms below.

   | Platform | Command |
   | --- | --- |
   | macOS or Linux | `python3 -B server.py` |
   | Windows | `python -B server.py` |

4. Open [127.0.0.1:8765](http://127.0.0.1:8765) in your browser. Keep the terminal open while you use the app. Press **Ctrl+C** to stop it. If port 8765 is busy, add `--port 8766` to the command and open [127.0.0.1:8766](http://127.0.0.1:8766).

## Get started

- **Explore first.** On the empty Overview, click **Try sample data**. Look through the Overview, Transactions, and Patterns with fictional records. Click **Use my data** to return to your own workspace. The sample uses a separate database.
- **Start with your own records.** Export one month of transactions from your bank or card as a USD CSV. You can also use the [synthetic Chase fixture](tests/fixtures/chase.csv) if you want to practice the import steps.

### Import your first CSV

1. Click **Import CSV** to open **Data & accounts**. Click **Add an account**, enter a name such as *Checking* or *Chase card*, and choose the account type and CSV format. Create one account per bank account or card.
2. Under **Import CSVs**, select the account and choose or drop a UTF-8 CSV (up to 8 MB). Gregular Ledger supports Apple Card, Capital One, AmEx, Chase, and generic bank CSVs.
3. Click **Preview import** and check the columns and signs. Purchases are negative and incoming money is positive. Use **Column mapping & amount signs** if the columns or signs need adjustment. Click **Confirm import** to save the transactions.
4. Open **Review** to confirm unfamiliar merchants, transaction types, and possible duplicates. Then open **Overview** and choose the month you imported to see income, spending, and what’s left for savings.
5. If you imported only credit card records, click **Adjust totals** on the Overview to enter take-home income and net contributions. Blank fields use imported totals. In **Settings**, assign spending categories to Needs or Wants and download a backup when you’re ready.

CSV import works offline and SimpleFIN Bridge setup is optional. The app serves its interface only at a local address on your device.

## Personal and household views

Use Household, your name, Partner, or Shared to filter reports, transactions, groups, reviews, and CSV exports. Household counts every transaction once. Personal views exclude Shared; no 50/50 split is assumed. Set account ownership and display names in Settings. Override individual purchases in their details when a second cardholder uses the same account. Original cardholder names from supported exports are searchable and filterable too.

Review starts with the selected month, prioritizing unknown categories, transaction types, and duplicates. Turn on All months to work through older imports. Suggested categories already affect reports and can be confirmed separately. Each account shows its latest imported date; bank balances come from CSV balance fields and are not live balances.

Manual income/savings adjustments belong to the selected view. A household adjustment does not silently replace personal totals. Use Household for the combined allocation; personal views exclude Shared income and spending.

In Transactions, **All flows** opens a checkbox filter. Select all inflows or outflows, or combine individual types across both groups. Direction follows the signed amount, including transfers and card payments; these ledger flows differ from budget income/spending. Filters combine with the selected person, date range, account, tags, and groups. Changes apply immediately, and Clear selection shows no matching rows until you select a type or All again.

Matched transfers show **From / To** accounts and owners on each row, with **Transfer in / Transfer out** referring to the account in that row. The transaction details explain the savings effect. Moving savings to checking changes neither income nor spending, but reduces actual net savings activity once; the positive checking entry is the receiving side of that same move. Transfers without a matched counterpart keep their original description and explicitly say the other account has not been matched.

Automatic categorization uses saved payee rules first, then whole-word merchant keywords, then specific bank categories. Conflicting keywords, mixed-purpose convenience stores (including 7-Eleven and Cumberland Farms), broad Gas/Automotive or Other Travel labels, and generic Merchandise & Supplies labels are left for review unless a saved rule resolves them. Keyword fragments inside other words do not match. Transaction details show **Why this category?** and the original bank category. Refreshing automatic suggestions can retract unsupported guesses; confirmed categories, manual choices, saved-rule assignments, and splits are preserved.

Income entries have independent **Income source** (job pay, bank interest, gift, equity payout/sale, tax refund, other, unclassified) and **Income timing** (recurring, one-off, variable, unclassified). Edit them in transaction details, or select several income entries and choose **Set income details**. Explicit payroll labels suggest job pay without assuming timing; Monthly Interest Paid suggests recurring bank interest. These are read-time statement suggestions until overridden, and explicit choices survive overlapping imports. Unclassified can override a suggestion; Statement suggestion restores automatic interpretation. Share-sale receipts are cash classifications, not a calculation of investment gains. Tracked account transfers and reimbursements stay outside income.

Overview and Patterns show **Income mix** by source and timing. Click a breakdown to filter its entries, retaining the selected person and period. The income ledger adds source/timing filters. This segmentation does not change income or savings-capacity totals. Manual monthly income overrides remain separate from the imported-transaction breakdown. CSV exports include source/timing, and backups preserve explicit overrides.

## Looking back at spending

The app focuses on retrospective review: understanding past spending to adjust future choices. **Patterns** shows 3, 6, or 12 completed calendar months, ending at the month you choose. Use the arrows beside **Through** to move the window one month at a time while keeping its length and person filter. **Latest** returns to the most recent completed month; you can also select an ending month directly. It defaults to the six months ending before the current month. It shows recorded monthly averages, category totals, the final month's changes against earlier recorded months, each underlying month, and whole-trip/project totals spanning payment dates.

Months without transactions or manual totals are shown as missing and excluded from the average, rather than treated as zero. Category averages use the same recorded-month denominator, including zero spending for that category in other recorded months. Activity dates do not prove complete statement coverage; a disclosure shows each account's imported activity dates. These are descriptions of imported history, not forecasts or spending allowances.

Trip/project costs remain part of spending once. Their group totals are additional views; overlapping groups are not added to the overall total. The selected-period cost and whole-group net cost are shown separately. Category drill-downs preserve the selected date range; changes open the final month. All views respect personal/shared filters and existing splits, refunds, and reimbursements.

## Batch CSV imports

For an optional command-line workflow, keep a private JSON manifest in ignored `data/sources.json`, then run:

```bash
python3 -B manage.py data/sources.json
```

The manifest contains a `sources` list with `path`, `name`, `provider`, `kind`, `owner` (`me`, `partner`, or `shared`), optional `account_id`, and optional `last_four`. Optional `people` sets display names; `cardholders` maps exact source cardholder names to owners. Optional `transaction_rules` contains a provider, description pattern, type, and review flag. Uncertain type suggestions should keep `review: true`.

The command saves a SQLite backup before changes, validates sources, reuses known accounts, skips already imported files, refreshes unreviewed category suggestions, preserves explicit edits and splits, and reconciles transfers. It writes a private operation report under `data/operations/`. Future overlapping exports use the same conservative duplicate review as the UI.

## CSV formats

- **Apple Card:** Transaction Date, Clearing Date, Description, Merchant, Category, Type, Amount (USD). Purchases become negative; payments and refunds positive.
- **Capital One:** Transaction Date, Posted Date, Card No., Description, Category, Debit, Credit. Credit minus debit supplies the signed amount.
- **Capital One checking / savings:** Account Number, Transaction Description, Transaction Date, Transaction Type, Transaction Amount, Balance. The bank supplies positive amounts for both directions: Debit becomes outgoing and Credit incoming. Use a Checking or Savings account, with a separate account for each export. Masked internal-account transfers and recognizable AmEx/Chase/Discover/Apple Card payments are excluded from spending. Payroll and interest are income; unfamiliar incoming deposits are flagged to confirm their type. Net savings includes all signed activity in imported savings accounts, including payroll, interest, and withdrawals. A salary paid directly into savings counts as income and as money retained in savings; paired checking entries do not add a second contribution.
- **AmEx:** Date, Description, Amount (with optional Card Member / Account # / category). Positive export amounts are charges. For short exports without identifying headers, explicitly choose American Express rather than automatic detection.
- **Chase credit card:** Transaction Date, Post Date, Description, Category, Type, Amount, with optional Memo. Signed amounts are preserved: purchases and fees are negative, payments and returned money positive. Post Date determines the budget month; payments are transfers. Auto-detection is supported. Exports without transaction IDs use the same conservative overlap review as other cards. The adapter is tested with synthetic fixtures; verify the first preview against your own export.
- **Other / bank CSV:** date, description and either signed amount or debit / credit columns. Flexible manual mapping is available. Positive signed amounts mean incoming money unless you select the opposite convention.

The app supports USD only. Non-USD rows are rejected visibly rather than combined without conversion. Dates support ISO, US month/day/year (including two-digit years), and common variants. AmEx multiline details and escaped quotes are preserved. CSV variants should be checked against an actual export before relying on their totals. Malformed rows are listed; importing valid rows requires explicit acknowledgment of the skipped errors.

## Deduplication

- An identical file on the same account is skipped, even if its filename changes.
- Stable transaction IDs are matched within each account. Changed records with an existing bank ID are held for review.
- Without bank IDs, overlapping rows use original dates, original description, currency, and exact cents. These matches are **held for review**, not silently deleted. In preview you can explicitly choose **Use existing for all exact matches** or make individual decisions.
- Similar descriptions and equal amounts within three days may be held as possible matches.
- Multiple identical rows in one new export are preserved. Extra occurrences beyond the existing count are preserved too. No heuristic can conclusively distinguish two genuinely identical purchases from an overlapping export without a bank ID: the decision remains yours.
- Pending duplicates do not affect reports. Excluding a copy preserves its original row and audit details. You can restore it in Transactions by enabling Show excluded.
- Merchant, category, note, date, group, and tag edits do not change the original source fingerprint. Reimporting preserves your edits.

## What counts where

- Reports use **posted month**. Groups span all dates; tagging a trip never moves an expense between months.
- Categories map to Needs or Wants. Individual purchases can be split across categories; split amounts must exactly equal the original purchase.
- Earned income is separate from refunds, reimbursements, transfers, and savings withdrawals.
- Credit-card payments are transfers, not a second expense. Descriptions such as online payment / autopay are detected; inspect unfamiliar descriptions and correct the type when needed.
- Net savings is the signed cash movement in imported savings/investment accounts plus explicit contributions to unimported destinations. Payroll and interest increase it; withdrawals, direct bills, and card payments reduce it. Moving existing savings into another savings/investment destination creates an outflow from one and an inflow into the other, with no new net savings. Linked imported counterparts count once. Cross-month pairs use the savings account’s posted date. This measures cash movements, not investment market gains.
- Patterns shows **Where savings went**, grouped by imported savings account or an identifiable external destination such as M1 or Fidelity. External destinations use transactions already classified as savings contributions/withdrawals; a provider name alone never reclassifies a purchase. Destination totals and monthly averages use the selected window and person. Click an account to inspect the underlying transactions. Manual savings overrides remain separate from destinations because they do not identify an actual account movement.
- **Include savings** adds a purple net-savings slice and monthly average to the Patterns chart and remembers your choice. It uses positive net additions after withdrawals, so moving existing savings between destinations does not inflate the slice. Net withdrawals remain visible in the savings details, without a negative pie slice. The outer savings ring breaks down the relative mix of destinations with net increases; its legend shows actual destination changes and the withdrawals that offset them. Click a destination slice or legend entry to inspect its movements.
- **Match transfers** pairs opposite entries only when the account references or card issuer provide evidence and both entries have a unique best match. Ambiguous entries stay unpaired. Unpaired card payments remain transfers and do not become spending.
- Expected reimbursements do not reduce costs. Link an actual incoming receipt to one or more purchases, up to the receipt and purchase amounts. Partial reimbursements are supported.
- Open an eligible incoming payment and choose **Match reimbursement** to select several expenses at once. The matcher shows received, allocated, and remaining amounts, including earlier links. Adjust each selected amount for partial coverage. Exact-amount and combination suggestions prioritize reimbursable expenses and groups; review the suggestions before confirming. Amount matching is bounded and does not prove that purchases belong together. Defaults show the receipt owner's expenses in the year before payment; change the person/date filters or search across merchants, accounts, tags, and groups. Person/date changes clear the current selection. Confirmation rechecks all balances and saves the allocations together, with no partial batch if a match has changed. Existing links can be removed in payment details.
- Received linked refunds and reimbursements reduce the **original purchase month** and group cost. A later receipt can therefore revise an earlier month's report. Its receipt date stays in the ledger. Unlinked refunds reduce spending in the month received; an unlinked reimbursement waits for allocation and does not count as earned income.
- A linked refund is never subtracted a second time. Split expenses receive proportional offsets, with exact cent totals.
- **Left for savings** is recorded income minus all net spending, including uncategorized purchases. It has no cap and is not reduced again when money moves between your accounts. If it is negative, the overview shows a **Shortfall**. Unknown categories make the Needs / Wants breakdown provisional, without hiding their effect on spending.
- **Actual net savings activity** is shown separately. It tracks recorded flows into savings/investments less withdrawals; it is not a full balance or investment-value change. Moving existing cash into savings can produce a different figure from income minus spending, especially with card-payment timing. A manual savings override only changes this activity figure.
- A waterfall shows income, Needs, Wants, uncategorized spending, and the remainder, including negative values and net refunds. The recent cash-flow table shows six months and marks the current month as incomplete. Old target settings are retained for API/data compatibility but are not used by the overview or offered in Settings.
- Trip/project groups total purchases across their actual posting dates. The overview links to these whole-project costs. It does not automatically spread transactions across months or invent a recurring-expense baseline. A future planning view can do that separately from the original ledger.

## Transaction rules and rent

Open an outgoing transaction and use **Set as rent** to select Housing, Expense, and the `rent` tag. **Save & create rule** saves the transaction and opens a rule prefilled from its original description and account. Preview the matches, then save. Rules can also be created or edited on the Rules page, using the rent preset or any other actions.

Rules can match payee text or the immutable original description, exactly or by contained text, with an optional account and incoming/outgoing filter. Choose any combination of category, transaction type, and tags. Tags are added without removing existing tags. A tag-only rule is supported and does not confirm an unknown category. Rent paid to an outside payee should use Expense and Housing so it counts as Needs spending; a transaction left as Transfer is excluded from spending even if it has a rent tag.

Rules apply during future import previews and commits. Exact matches take priority, then newer matching rules, separately for category and type. Tags from matching rules combine. Amount signs must be compatible with a type action. Source rows and deduplication fingerprints stay unchanged.

The preview shows matching existing records, planned changes, and skipped records. Backfilling is optional and only applies the selected rule's actions to matching payees. Reviewed/manual records are skipped unless explicitly included. Type changes to linked entries, category/type changes that conflict with splits, and pending/excluded duplicate rows are protected. Notes, groups, original rows, receipt links, and unrelated transactions are preserved. Editing/deleting a rule does not undo earlier classifications or remove tags already added.

## Files, privacy, and backups

Application data is stored in the ignored `data/` directory:

- `budget.sqlite3`: your transactions, settings, rules, import history, groups, links, and drafts.
- `raw/<SHA-256>.csv`: original imported CSV content, kept unchanged. Import records preserve the original filenames.
- `sample.sqlite3`: separate fictional workspace; not part of your personal backup.

The server uses standard-library Python and the frontend uses browser APIs. There are no remote fonts, analytics, or external scripts. The optional SimpleFIN connection uses the official Bridge API over HTTPS. Local files are protected with owner-only data-directory permissions; they are not encrypted by the application. Use your device's normal disk encryption and backups.

Download a ZIP backup in Settings. It includes a consistent SQLite snapshot and raw CSVs. To restore: stop the server, preserve a copy of the current data directory, extract the backup's `budget.sqlite3` and `raw/` into `data/`, remove stale `budget.sqlite3-wal` / `budget.sqlite3-shm` files only while the server is stopped, then restart. Raw file paths are repaired on startup. Do not commit or upload the data folder.

The CSV export includes the ledger with duplicate status, categories, tags, and group names. Use the ZIP backup to preserve split allocations, receipt links, rules, and source files too.

Keep personal statements, exports, and backups under `data/` or outside the repository. Git ignores common financial export formats, with explicit exceptions for the synthetic CSV fixtures in `tests/fixtures/`. Before committing, use `git status --short` and `git diff --cached --name-only` to review what Git will include.

Regression tests use synthetic statement files. Preview new export variants before importing.

## Releases

Check the installed version in **Settings** or run `python3 -B server.py --version` on macOS or Linux. On Windows, run `python -B server.py --version`.

[VERSION](VERSION) holds the release number in `MAJOR.MINOR.PATCH` form. During `0.x`, increment `PATCH` for fixes and `MINOR` for features or changes that affect compatibility. Record what changed and any upgrade steps in [CHANGELOG.md](CHANGELOG.md).

For each release, update `VERSION` and the changelog together, run the checks below, and review the staged files for private data. Commit with the name and email you intend to publish. Create an annotated tag that matches `VERSION`, such as `v0.1.0`, and use that tag for the GitHub release.

## Verify

```bash
python3 -B -m unittest discover -s tests -v
node --check web/app.js
node --test tests/*.cjs
```

Python tests cover parsers, amount signs, exact cents, duplicate review, overlapping exports, repeated legitimate purchases, unchanged raw files, preserved edits, partial reimbursements, cross-month refunds, savings pairing, group totals, rules, and sample-workspace isolation. Tests also cover ownership overrides, household scopes, cardholder mapping, direct payroll into savings, cross-month transfers, ambiguous matches, managed import idempotency, and scoped manual adjustments. HTTP tests cover target validation, requests, snapshots, ownership, exports, and transaction updates.
