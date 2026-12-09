#!/usr/bin/env python3
"""Local assistant interface. Never connects to a bank or external service."""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3

import server


def backup():
    directory = server.DATA / 'backups'
    directory.mkdir(parents=True, exist_ok=True)
    os.chmod(str(directory), 0o700)
    destination = directory / ('before-managed-import-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.sqlite3')
    original = server.DATA / 'budget.sqlite3'
    if original.exists():
        with sqlite3.connect(original.resolve().as_uri() + '?mode=ro', uri=True) as source:
            with sqlite3.connect(str(destination)) as target:
                source.backup(target)
        os.chmod(str(destination), 0o600)
        return str(destination)
    return None


def ingest(db, sources, data_dir=None):
    prepared = []
    # Validate every source before adding any transactions.
    for source in sources:
        content = Path(source['path']).read_bytes().decode('utf-8')
        parsed = server.parse_csv(content, source['provider'], account_kind=source['kind'])
        if parsed.get('needs_mapping') or parsed['errors']:
            raise server.ValidationError('Source needs attention before importing: ' + Path(source['path']).name)
        prepared.append((source, content))
    results = []
    for source, content in prepared:
        digest = hashlib.sha256(content.encode()).hexdigest()
        existing = db.execute('SELECT account_id FROM imports WHERE file_hash=? LIMIT 1', (digest,)).fetchone()
        account_id = source.get('account_id') or (existing['account_id'] if existing else None)
        if account_id:
            account = server.get_one(db, 'accounts', account_id)
        else:
            account = db.execute('SELECT * FROM accounts WHERE name=?', (source['name'],)).fetchone()
            account = dict(account) if account else None
        if not account:
            account_id = server.ident()
            db.execute('''INSERT INTO accounts (id,name,provider,kind,created_at,owner,last_four) VALUES (?,?,?,?,?,?,?)''',
                       (account_id, source['name'], source['provider'], source['kind'], server.now(), source.get('owner', 'me'), source.get('last_four', '')))
        else:
            account_id = account['id']
            if account['kind'] != source['kind']:
                raise server.ValidationError('Existing account has a different type: ' + account['name'])
            db.execute('UPDATE accounts SET provider=?,owner=?,last_four=? WHERE id=?',
                       (source['provider'], server.valid_owner(source.get('owner', account.get('owner', 'me'))), source.get('last_four', account.get('last_four', '')), account_id))
        db.commit()
        already = db.execute('SELECT id FROM imports WHERE account_id=? AND file_hash=?', (account_id, digest)).fetchone()
        if already:
            results.append({'file': Path(source['path']).name, 'account_id': account_id, 'added': 0, 'already_present': True})
            continue
        preview = server.preview_import(db, {'account_id': account_id, 'filename': Path(source['path']).name, 'content': content, 'provider': source['provider']})
        result = server.commit_import(db, {'draft_id': preview['draft_id']}, data_dir=data_dir)
        results.append(dict(result, file=Path(source['path']).name, account_id=account_id))
    return results


def categorize(db):
    updated = 0
    for row in db.execute("SELECT * FROM transactions WHERE reviewed=0 AND type IN ('expense','refund') AND duplicate_state NOT IN ('excluded','pending')").fetchall():
        # Preserve explicit edits and category splits.
        if row['category_source'] in {'you','rule','source rule'} or db.execute('SELECT 1 FROM allocations WHERE transaction_id=?', (row['id'],)).fetchone():
            continue
        raw = json.loads(row['raw_row'])
        hint = raw.get('Category', '')
        category, category_source = server.classify(db, row['merchant'], row['description'], hint,
                                                    amount=row['amount'], account_id=row['account_id'])
        # Retract unsupported automatic guesses as well as adding suggestions.
        if (category or row['category_source'] in {'suggestion','bank suggestion'}) and (category != row['category_id'] or category_source != row['category_source']):
            db.execute('UPDATE transactions SET category_id=?,category_source=? WHERE id=?', (category, category_source, row['id']))
            updated += 1
    return updated


def suggest_categories_from_history(db, transaction_ids):
    """Suggest only unanimous, repeated confirmed payees, on new rows only."""
    from collections import defaultdict
    transactions = server.tx_list(db)
    known = defaultdict(list)
    ambiguous_retail = ('amazon', 'target', 'walmart', 'venmo', 'zelle', 'paypal', 'cash app')
    for tx in transactions:
        if tx['id'] in transaction_ids or not tx['reviewed'] or tx['duplicate_state'] != 'clear' or tx['type'] not in {'expense','refund'}:
            continue
        known[(tx['owner'], server.norm(tx['merchant']))].append(tx)
    changed = []
    for tx in transactions:
        if tx['id'] not in transaction_ids or tx['type'] not in {'expense','refund'} or tx['category_source'] in {'you','rule'} or tx['allocations']:
            continue
        merchant = server.norm(tx['merchant'])
        if any(server.phrase_matches(name,merchant) for name in ambiguous_retail):
            continue
        history = known[(tx['owner'],merchant)]
        categories = {old['category_id'] if not old['allocations'] else None for old in history}
        if len(history)<2 or len(categories)!=1 or None in categories:
            continue
        category = next(iter(categories))
        if tx['category_id'] == category:
            continue
        db.execute('UPDATE transactions SET category_id=?,category_source="history suggestion",reviewed=0 WHERE id=?', (category, tx['id']))
        changed.append({'id':tx['id'],'category_id':category,'evidence_ids':[old['id'] for old in history]})
    return changed


def assign_cardholders(db, aliases):
    updated = 0
    normalized = {server.norm(name): server.valid_owner(owner) for name, owner in aliases.items()}
    for row in db.execute('SELECT id,raw_row,owner FROM transactions').fetchall():
        if row['owner'] is not None:
            continue
        raw = json.loads(row['raw_row'])
        name = raw.get('Card Member') or raw.get('Purchased By')
        if name and server.norm(name) in normalized:
            db.execute('UPDATE transactions SET owner=? WHERE id=?', (normalized[server.norm(name)], row['id']))
            updated += 1
    return updated


def apply_transaction_rules(db, rules, transaction_ids=None):
    updated = 0
    for tx in db.execute('''SELECT t.*,a.provider FROM transactions t JOIN accounts a ON a.id=t.account_id
                           WHERE t.reviewed=0 AND t.duplicate_state NOT IN ('pending','excluded')''').fetchall():
        if (transaction_ids is not None and tx['id'] not in transaction_ids) or tx['category_source'] == 'you':
            continue
        for rule in rules:
            if rule.get('provider') and tx['provider'] != rule['provider']:
                continue
            if server.norm(rule['pattern']) not in server.norm(tx['description']):
                continue
            kind = rule['type']
            if kind not in server.TYPES:
                raise server.ValidationError('Invalid managed transaction type.')
            if kind == 'savings_contribution' and tx['amount'] >= 0:
                continue
            if tx['type'] != kind or tx['category_source'] != 'source rule':
                db.execute('UPDATE transactions SET type=?,category_source="source rule",reviewed=? WHERE id=?',
                           (kind, 0 if rule.get('review', True) else 1, tx['id']))
                updated += 1
            break
    return updated


def main():
    parser = argparse.ArgumentParser(description='Back up, import, categorize, and reconcile known local CSV sources.')
    parser.add_argument('--version', action='version', version=f'{server.APP_NAME} {server.APP_VERSION}')
    parser.add_argument('manifest', type=Path, help='Private JSON file containing sources and optional cardholder aliases')
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    backup_path = backup()
    db = server.db_connect()
    try:
        server.initialize(db)
        results = ingest(db, manifest['sources'])
        types = apply_transaction_rules(db, manifest.get('transaction_rules', []))
        categories = categorize(db)
        owners = assign_cardholders(db, manifest.get('cardholders', {}))
        if manifest.get('people'):
            labels = dict({'me': 'You', 'partner': 'Partner', 'shared': 'Shared'}, **manifest['people'])
            db.execute('UPDATE settings SET value=? WHERE key="people"', (json.dumps(labels),))
        transfers = server.reconcile_transfers(db)
        db.commit()
        report = {'backup': backup_path, 'sources': results, 'category_suggestions_updated': categories,
                  'transaction_type_suggestions_updated': types,
                  'cardholders_assigned': owners, 'transfers': transfers,
                  'total_transactions': db.execute('SELECT COUNT(*) FROM transactions').fetchone()[0]}
        log_dir = server.DATA / 'operations'
        log_dir.mkdir(exist_ok=True)
        log = log_dir / ('import-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.json')
        log.write_text(json.dumps(report, indent=2))
        os.chmod(str(log), 0o600)
        print(json.dumps(report, indent=2))
    finally:
        db.close()


if __name__ == '__main__':
    main()
