#!/usr/bin/env python3
"""A loopback-only, dependency-free personal spending tracker."""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import sys
import tempfile
import threading
import unicodedata
import uuid
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import gcd
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import simplefin

ROOT = Path(__file__).resolve().parent
APP_NAME = 'Gregular Ledger'
APP_SLUG = 'gregular-ledger'
APP_VERSION = (ROOT / 'VERSION').read_text(encoding='ascii').strip()
DATA = Path(os.environ.get('BUDGET_DATA_DIR', str(ROOT / 'data')))
LOCK = threading.RLock()
CSRF = secrets.token_urlsafe(32)
MAX_BODY = 12 * 1024 * 1024
KINDS = {'credit', 'checking', 'savings', 'investment', 'cash'}
CSV_PROVIDERS = {'apple', 'capitalone', 'capitalone_bank', 'amex', 'chase', 'generic'}
TYPES = {'expense', 'income', 'transfer', 'savings_contribution', 'savings_withdrawal', 'refund', 'reimbursement'}
BUCKETS = {'needs', 'wants', 'savings'}
OWNERS = {'me', 'partner', 'shared'}
INCOME_SOURCES = {'job_pay':'Job pay','interest':'Bank interest','gift':'Gift',
                  'equity':'Share sale / equity payout','tax_refund':'Tax refund','other':'Other income','unclassified':'Unclassified source'}
INCOME_FREQUENCIES = {'recurring':'Recurring','one_off':'One-off','variable':'Variable / irregular','unclassified':'Unclassified timing'}

CATEGORIES = [
    ('Housing', 'needs', '#427b67', ['rent payment', 'mortgage', 'property management']),
    ('Groceries', 'needs', '#548976', ['whole foods', 'trader joe', 'aldi', 'kroger', 'wegmans', 'safeway', 'publix']),
    ('Utilities', 'needs', '#6a9986', ['electric', 'con ed', 'national grid', 'water bill', 'verizon', 'comcast', 'internet']),
    ('Transport', 'needs', '#7ba391', ['mta', 'metro transit', 'shell', 'exxon', 'chevron', 'parking', 'gas station']),
    ('Health', 'needs', '#91afa0', ['cvs', 'walgreens', 'pharmacy', 'medical', 'dentist']),
    ('Insurance', 'needs', '#a5b9a9', ['geico', 'state farm', 'progressive', 'insurance']),
    ('Dining & coffee', 'wants', '#b99053', ['starbucks', 'sweetgreen', 'chipotle', 'coffee', 'restaurant', 'doordash', 'ubereats']),
    ('Shopping', 'wants', '#c69d66', ['amazon', 'etsy', 'uniqlo', 'nordstrom', 'nike']),
    ('Travel', 'wants', '#d0aa79', ['airbnb', 'delta air', 'united air', 'jetblue', 'marriott', 'hilton', 'hotel', 'amtrak']),
    ('Entertainment', 'wants', '#d7b78d', ['cinema', 'theater', 'ticketmaster', 'steam', 'museum']),
    ('Subscriptions', 'wants', '#b28f70', ['netflix', 'spotify', 'hulu', 'apple.com/bill', 'youtube premium']),
    ('Personal care', 'wants', '#c6af93', ['salon', 'barber', 'sephora']),
    ('Gifts & giving', 'wants', '#b9a386', ['donation', 'charity']),
    ('Other needs', 'needs', '#b3c5b9', []),
    ('Other wants', 'wants', '#d5c6ae', []),
    ('Fees & interest', 'needs', '#9fae9b', []),
]


class ValidationError(Exception):
    pass


def ident():
    return uuid.uuid4().hex


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def required_text(value, name, maximum=200):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValidationError('%s is required (up to %s characters).' % (name, maximum))
    return value.strip()


def cents(value):
    if value is None or str(value).strip() == '':
        return 0
    s = str(value).strip().replace(',', '').replace('$', '').replace('USD', '').strip()
    negative = s.startswith('(') and s.endswith(')')
    s = s.strip('()').strip()
    try:
        n = Decimal(s)
        if not n.is_finite() or n.as_tuple().exponent < -2:
            raise ValidationError('Amounts must have at most two decimal places.')
        result = int(n * 100)
        if abs(result) > 10**13:
            raise ValidationError('Amount is too large.')
        return -abs(result) if negative else result
    except InvalidOperation:
        raise ValidationError('Invalid money amount: %s' % str(value)[:60])


def date_value(value):
    s = str(value or '').strip()
    for fmt in ('%Y-%m-%d', '%m/%d/%Y', '%m/%d/%y', '%m-%d-%Y', '%Y/%m/%d', '%m/%d/%Y %H:%M:%S'):
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValidationError('Unrecognized date: %s. Use YYYY-MM-DD or MM/DD/YYYY.' % s[:60])


def month_value(value):
    try:
        if not re.fullmatch(r'\d{4}-\d{2}', str(value)):
            raise ValueError()
        dt.date.fromisoformat(value + '-01')
        return value
    except ValueError:
        raise ValidationError('Choose a valid month.')


def norm(value):
    return re.sub(r'[^a-z0-9]+', ' ', unicodedata.normalize('NFKD', str(value)).lower()).strip()


def db_connect(demo=False, data_dir=None):
    directory = Path(data_dir or DATA)
    directory.mkdir(parents=True, exist_ok=True)
    os.chmod(str(directory), 0o700)
    db_path = directory / ('sample.sqlite3' if demo else 'budget.sqlite3')
    db = sqlite3.connect(str(db_path), timeout=20)
    os.chmod(str(db_path), 0o600)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA journal_mode=WAL')
    return db


def initialize(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS accounts (
      id TEXT PRIMARY KEY, name TEXT NOT NULL, provider TEXT NOT NULL, kind TEXT NOT NULL, created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS categories (
      id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, bucket TEXT NOT NULL, color TEXT NOT NULL, keywords TEXT NOT NULL DEFAULT '[]');
    CREATE TABLE IF NOT EXISTS groups (
      id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, note TEXT NOT NULL DEFAULT '', color TEXT NOT NULL DEFAULT '#8278a2');
    CREATE TABLE IF NOT EXISTS imports (
      id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), filename TEXT NOT NULL,
      file_hash TEXT NOT NULL, provider TEXT NOT NULL, imported_at TEXT NOT NULL, added INTEGER NOT NULL,
      skipped INTEGER NOT NULL, pending INTEGER NOT NULL, errors INTEGER NOT NULL, raw_path TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS transactions (
      id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), date TEXT NOT NULL,
      transaction_date TEXT NOT NULL, description TEXT NOT NULL, merchant TEXT NOT NULL, amount INTEGER NOT NULL,
      currency TEXT NOT NULL DEFAULT 'USD', type TEXT NOT NULL, category_id TEXT REFERENCES categories(id),
      tags TEXT NOT NULL DEFAULT '[]', note TEXT NOT NULL DEFAULT '', reviewed INTEGER NOT NULL DEFAULT 0,
      category_source TEXT NOT NULL DEFAULT '', duplicate_state TEXT NOT NULL DEFAULT 'clear',
      duplicate_of TEXT REFERENCES transactions(id) ON DELETE SET NULL, fingerprint TEXT NOT NULL,
      source_id TEXT, import_id TEXT REFERENCES imports(id), source_row INTEGER, raw_row TEXT NOT NULL DEFAULT '{}',
      expected_reimbursement INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS tx_month ON transactions(date);
    CREATE INDEX IF NOT EXISTS tx_fingerprint ON transactions(account_id, fingerprint);
    CREATE INDEX IF NOT EXISTS tx_source ON transactions(account_id, source_id);
    CREATE TABLE IF NOT EXISTS transaction_groups (
      transaction_id TEXT NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
      group_id TEXT NOT NULL REFERENCES groups(id) ON DELETE CASCADE, PRIMARY KEY(transaction_id, group_id));
    CREATE TABLE IF NOT EXISTS allocations (
      id TEXT PRIMARY KEY, transaction_id TEXT NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
      category_id TEXT NOT NULL REFERENCES categories(id), amount INTEGER NOT NULL CHECK(amount>0));
    CREATE TABLE IF NOT EXISTS links (
      id TEXT PRIMARY KEY, kind TEXT NOT NULL, from_id TEXT NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
      to_id TEXT NOT NULL REFERENCES transactions(id) ON DELETE CASCADE, amount INTEGER NOT NULL CHECK(amount>0),
      UNIQUE(kind, from_id, to_id));
    CREATE TABLE IF NOT EXISTS rules (
      id TEXT PRIMARY KEY, pattern TEXT NOT NULL, match_type TEXT NOT NULL DEFAULT 'contains',
      category_id TEXT REFERENCES categories(id), created_at TEXT NOT NULL,
      tags TEXT NOT NULL DEFAULT '[]', transaction_type TEXT,
      match_field TEXT NOT NULL DEFAULT 'merchant_description',
      account_id TEXT REFERENCES accounts(id), direction TEXT NOT NULL DEFAULT 'all');
    CREATE TABLE IF NOT EXISTS monthly_inputs (
      month TEXT PRIMARY KEY, income INTEGER, savings INTEGER);
    CREATE TABLE IF NOT EXISTS drafts (
      id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), filename TEXT NOT NULL,
      content TEXT NOT NULL, provider TEXT NOT NULL, parsed TEXT NOT NULL, errors TEXT NOT NULL,
      created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS scoped_monthly_inputs (
      month TEXT NOT NULL, owner TEXT NOT NULL, income INTEGER, savings INTEGER,
      PRIMARY KEY(month,owner));
    ''')
    if 'tags' not in {r['name'] for r in db.execute('PRAGMA table_info(rules)')}:
        # SQLite cannot remove NOT NULL in place. Keep legacy rule IDs and
        # semantics while allowing rules with only tags or a transaction type.
        db.execute('SAVEPOINT rule_schema')
        try:
            db.execute('ALTER TABLE rules RENAME TO legacy_rules')
            db.execute('''CREATE TABLE rules (
              id TEXT PRIMARY KEY, pattern TEXT NOT NULL, match_type TEXT NOT NULL DEFAULT 'contains',
              category_id TEXT REFERENCES categories(id), created_at TEXT NOT NULL,
              tags TEXT NOT NULL DEFAULT '[]', transaction_type TEXT,
              match_field TEXT NOT NULL DEFAULT 'merchant_description',
              account_id TEXT REFERENCES accounts(id), direction TEXT NOT NULL DEFAULT 'all')''')
            db.execute('''INSERT INTO rules (id,pattern,match_type,category_id,created_at,match_field)
              SELECT id,pattern,match_type,category_id,created_at,
                CASE WHEN match_type='exact' THEN 'merchant' ELSE 'merchant_description' END FROM legacy_rules''')
            db.execute('DROP TABLE legacy_rules')
            db.execute('RELEASE rule_schema')
        except Exception:
            db.execute('ROLLBACK TO rule_schema')
            db.execute('RELEASE rule_schema')
            raise
    # Additive migration: existing transactions, IDs, annotations, and links stay intact.
    for table, column, declaration in (
        ('accounts', 'owner', "TEXT NOT NULL DEFAULT 'me'"),
        ('accounts', 'last_four', "TEXT NOT NULL DEFAULT ''"),
        ('transactions', 'owner', 'TEXT'),
        ('transactions', 'income_source', 'TEXT'),
        ('transactions', 'income_frequency', 'TEXT'),
        ('transactions', 'reimbursement_closed_balance', 'INTEGER'),
        ('transactions', 'reimbursement_in_progress', 'INTEGER NOT NULL DEFAULT 0'),
    ):
        if column not in {r['name'] for r in db.execute('PRAGMA table_info(%s)' % table)}:
            db.execute('ALTER TABLE %s ADD COLUMN %s %s' % (table, column, declaration))
    db.execute('INSERT OR IGNORE INTO settings VALUES (?,?)', ('targets', json.dumps({'needs': 50, 'savings': 20, 'wants': 30})))
    db.execute('INSERT OR IGNORE INTO settings VALUES (?,?)', ('people', json.dumps({'me': 'You', 'partner': 'Partner', 'shared': 'Shared'})))
    for name, bucket, color, keywords in CATEGORIES:
        db.execute('INSERT OR IGNORE INTO categories VALUES (?,?,?,?,?)', (norm(name).replace(' ', '-'), name, bucket, color, json.dumps(keywords)))
    db.commit()


def valid_owner(value, allow_all=False, allow_inherit=False):
    if value in OWNERS or (allow_all and value == 'all') or (allow_inherit and value is None):
        return value
    raise ValidationError('Choose You, Partner, Shared, or the household view.')


def owner_matches(tx, owner):
    return owner == 'all' or tx['owner'] == owner


def needs_attention(tx):
    return bool(tx['review_reason'] and tx['review_reason'] != 'Confirm category')


def get_one(db, table, row_id):
    if table not in {'accounts', 'transactions', 'categories', 'groups', 'rules', 'drafts', 'links', 'imports'}:
        raise ValidationError('Invalid record type.')
    row = db.execute('SELECT * FROM "%s" WHERE id=?' % table, (row_id,)).fetchone()
    if row is None:
        raise ValidationError('This record no longer exists. Refresh and try again.')
    return dict(row)


def ordered_rules(db, extra=None):
    rules = [dict(r) for r in db.execute('SELECT * FROM rules')]
    if extra:
        rules = [r for r in rules if r['id'] != extra['id']] + [extra]
    return sorted(rules, key=lambda r:(r['match_type']=='exact', r['created_at'],r['id']), reverse=True)


def rule_matches(rule, tx):
    if rule['account_id'] and rule['account_id'] != tx.get('account_id'):
        return False
    amount = tx.get('amount')
    if rule['direction'] != 'all' and (amount is None or
            (rule['direction']=='outgoing' and amount>=0) or (rule['direction']=='incoming' and amount<=0)):
        return False
    fields = ['merchant','description'] if rule['match_field']=='merchant_description' else [rule['match_field']]
    pattern = norm(rule['pattern'])
    return any(pattern == norm(tx.get(field,'')) if rule['match_type']=='exact' else
               pattern in norm(tx.get(field,'')) for field in fields)


def compatible_rule_type(kind, amount):
    if amount is None:
        return False
    return (kind=='transfer' or (kind in {'expense','savings_contribution'} and amount<0) or
            (kind in {'income','refund','reimbursement','savings_withdrawal'} and amount>0))


def rule_actions(db, tx, rules=None):
    actions = {'category_id':None, 'transaction_type':None, 'tags':[]}
    for rule in rules if rules is not None else ordered_rules(db):
        if not rule_matches(rule, tx) or (rule['transaction_type'] and not compatible_rule_type(rule['transaction_type'],tx.get('amount'))):
            continue
        if actions['category_id'] is None and rule['category_id']:
            actions['category_id'] = rule['category_id']
        if actions['transaction_type'] is None and rule['transaction_type'] and compatible_rule_type(rule['transaction_type'], tx.get('amount',0)):
            actions['transaction_type'] = rule['transaction_type']
        for tag in json.loads(rule['tags']):
            if tag not in actions['tags']:
                actions['tags'].append(tag)
    if len(actions['tags'])>30:
        raise ValidationError('Matching rules add more than 30 tags. Reduce the matching tag rules.')
    return actions


def phrase_matches(phrase, text):
    phrase = norm(phrase)
    return bool(phrase and re.search(r'(?<![a-z0-9])'+re.escape(phrase)+r'(?![a-z0-9])', norm(text)))


def category_decision(db, merchant, description, hint='', amount=None, account_id=None, include_rules=True,
                      categories=None, rules=None):
    """Explain deterministic suggestions; ambiguous evidence remains uncategorized."""
    def result(category_id=None, source='', reason='No reliable category match. Choose a category or create a payee rule.'):
        return {'category_id':category_id, 'source':source, 'reason':reason}
    if include_rules:
        action = rule_actions(db, {'merchant':merchant,'description':description,'amount':amount,'account_id':account_id}, rules)
        if action['category_id']:
            return result(action['category_id'], 'rule', 'Matched a saved payee rule.')
    # A convenience-store name does not identify whether the purchase was fuel,
    # food, or household supplies. Explicit user rules above can resolve it.
    if any(phrase_matches(name, merchant) or phrase_matches(name, description)
           for name in ('7 eleven','7eleven','seven eleven','cumberland farms')):
        return result(reason='Convenience-store purchase: the merchant and bank category do not identify what was bought.')
    matches = []
    for row in categories if categories is not None else db.execute('SELECT * FROM categories ORDER BY name'):
        for keyword in json.loads(row['keywords']):
            if phrase_matches(keyword,merchant) or phrase_matches(keyword,description):
                matches.append((row['id'],keyword))
    if len({category_id for category_id, keyword in matches})>1:
        return result(reason='Merchant keywords point to different categories. Review the purchase instead of guessing.')
    if matches:
        return result(matches[0][0], 'suggestion', 'Merchant text matched “%s”.' % matches[0][1])
    if norm(hint) in {'gas automotive','other travel'}:
        return result(reason='The bank category “%s” is too broad to identify the purchase.' % hint)
    hint_map = {'groceries': 'groceries', 'grocery': 'groceries', 'dining': 'dining-coffee', 'restaurant': 'dining-coffee',
                'restaurants': 'dining-coffee', 'food drink':'dining-coffee',
                'travel': 'travel', 'hotel': 'travel', 'hotels':'travel', 'lodging':'travel',
                'airline': 'travel', 'airlines':'travel', 'entertainment': 'entertainment',
                'health': 'health', 'healthcare':'health', 'utilities': 'utilities', 'communications': 'utilities',
                'phone cable':'utilities',
                'transportation': 'transport', 'transport': 'transport', 'fuel': 'transport', 'gas': 'transport',
                'insurance': 'insurance', 'charities': 'gifts-giving', 'charity':'gifts-giving', 'shopping': 'shopping',
                'fees adjustments': 'fees-interest', 'alcohol': 'dining-coffee'}
    for key, category in hint_map.items():
        if phrase_matches(key,hint):
            return result(category, 'bank suggestion', 'Bank export category “%s” maps to this category.' % hint)
    return result()


def classify(db, merchant, description, hint='', amount=None, account_id=None, include_rules=True):
    decision = category_decision(db,merchant,description,hint,amount,account_id,include_rules)
    return decision['category_id'], decision['source']


def validate_rule(db, body, rule_id=None):
    allowed = {'pattern','match_type','match_field','category_id','transaction_type','tags','account_id','direction','apply_existing','include_reviewed','id'}
    if set(body)-allowed:
        raise ValidationError('Unsupported rule field.')
    if rule_id or body.get('id'):
        get_one(db, 'rules', rule_id or body['id'])
    pattern = required_text(body.get('pattern'), 'Payee text', 500)
    if not norm(pattern):
        raise ValidationError('Use letters or numbers in the payee pattern.')
    match_type = body.get('match_type','contains')
    field = body.get('match_field','merchant_description')
    direction = body.get('direction','all')
    if match_type not in {'exact','contains'} or field not in {'merchant','description','merchant_description'}:
        raise ValidationError('Choose a valid match field and exact or contains match.')
    if direction not in {'all','outgoing','incoming'}:
        raise ValidationError('Choose incoming, outgoing, or either direction.')
    category_id, kind, account_id = body.get('category_id') or None, body.get('transaction_type') or None, body.get('account_id') or None
    if category_id:
        get_one(db, 'categories', category_id)
    if kind and kind not in TYPES:
        raise ValidationError('Choose a valid transaction type.')
    if account_id:
        get_one(db, 'accounts', account_id)
    tags = body.get('tags',[])
    if not isinstance(tags,list) or len(tags)>30 or any(not isinstance(t,str) or len(t)>60 for t in tags):
        raise ValidationError('Use up to 30 tags, each shorter than 60 characters.')
    tags = list(dict.fromkeys(t.strip() for t in tags if t.strip()))
    if not category_id and not kind and not tags:
        raise ValidationError('Choose a category, add a tag, or set a transaction type.')
    for key in ('apply_existing','include_reviewed'):
        if key in body and type(body[key]) is not bool:
            raise ValidationError('Invalid existing-transaction option.')
    return {'id':rule_id or body.get('id') or ident(), 'pattern':pattern, 'match_type':match_type,
            'category_id':category_id, 'created_at':now(), 'tags':json.dumps(tags),
            'transaction_type':kind, 'match_field':field, 'account_id':account_id, 'direction':direction}


def plan_rule(db, body, rule_id=None, *, category_review_only=False):
    rule = validate_rule(db, body, rule_id)
    rules = ordered_rules(db, rule)
    result = {'matched':0,'would_update':0,'skipped_reviewed':0,'protected':0,'unchanged':0,'samples':[]}
    plan = []
    categories = {r['id']:r['name'] for r in db.execute('SELECT id,name FROM categories')}
    accounts = {r['id']:r['name'] for r in db.execute('SELECT id,name FROM accounts')}
    query = 'SELECT * FROM transactions'
    if category_review_only:
        query += '''
            WHERE type IN ('expense','refund')
              AND NOT EXISTS (SELECT 1 FROM allocations WHERE transaction_id=transactions.id)
        '''
    for row in db.execute(query + ' ORDER BY date DESC,created_at DESC'):
        tx = dict(row)
        if not rule_matches(rule,tx):
            continue
        result['matched'] += 1
        updates, reason, status = {}, '', 'unchanged'
        if tx['duplicate_state'] in {'pending','excluded'}:
            status, reason = 'protected', 'Duplicate review or excluded copy'
        elif (tx['reviewed'] or tx['category_source']=='you') and not body.get('include_reviewed'):
            status, reason = 'skipped_reviewed', 'Reviewed or manually edited'
        elif rule['transaction_type'] and not compatible_rule_type(rule['transaction_type'],tx['amount']):
            status, reason = 'protected', 'Amount direction incompatible with type'
        else:
            actions = rule_actions(db, tx, rules)
            # Backfill only the actions selected in this rule. Other rules can
            # win precedence for those fields, but must not change unrelated
            # fields (e.g. a tag-only rule on an already linked transfer).
            new_type = (actions['transaction_type'] or tx['type']) if rule['transaction_type'] else tx['type']
            new_category = (actions['category_id'] or tx['category_id']) if rule['category_id'] else tx['category_id']
            has_links = db.execute('SELECT 1 FROM links WHERE from_id=? OR to_id=?',(tx['id'],tx['id'])).fetchone()
            has_split = db.execute('SELECT 1 FROM allocations WHERE transaction_id=?',(tx['id'],)).fetchone()
            tags = list(dict.fromkeys(json.loads(tx['tags'])+(actions['tags'] if json.loads(rule['tags']) else [])))
            if has_links and new_type != tx['type']:
                status, reason = 'protected', 'Linked entry: remove links before changing type'
            elif has_split and (new_category != tx['category_id'] or new_type != tx['type']):
                status, reason = 'protected', 'Split purchase preserved'
            elif len(tags)>30:
                status, reason = 'protected', 'Would exceed 30 tags'
            else:
                if new_type != tx['type']:
                    updates.update(type=new_type,category_source='rule')
                if new_category != tx['category_id']:
                    updates.update(category_id=new_category,category_source='rule')
                if tags != json.loads(tx['tags']):
                    updates['tags'] = json.dumps(tags)
                if not tx['reviewed'] and (rule['transaction_type'] or
                        (rule['category_id'] and new_type in {'expense','refund'})):
                    updates['reviewed'] = 1
                if updates:
                    status, reason = 'would_update', 'Will update'
                else:
                    reason = 'Already matches rule actions'
        result[status] += 1
        plan.append((tx['id'],updates))
        if len(result['samples'])<12:
            result['samples'].append({'id':tx['id'],'date':tx['date'],'merchant':tx['merchant'],
              'amount':tx['amount'],'account':accounts[tx['account_id']], 'status':status,'reason':reason,
              'before_type':tx['type'],'after_type':updates.get('type',tx['type']),
              'category':categories.get(updates.get('category_id',tx['category_id'])),
              'tags':json.loads(updates.get('tags',tx['tags']))})
    return rule, plan, result


def preview_rule(db, body):
    return plan_rule(db, body)[2]


def save_rule(db, body, rule_id=None, *, category_review_only=False):
    rule, plan, report = plan_rule(db, body, rule_id, category_review_only=category_review_only)
    fields = ['id','pattern','match_type','category_id','created_at','tags','transaction_type','match_field','account_id','direction']
    if rule_id:
        db.execute('UPDATE rules SET '+','.join(k+'=?' for k in fields if k!='id')+' WHERE id=?',
                   [rule[k] for k in fields if k!='id']+[rule_id])
    else:
        db.execute('INSERT INTO rules ('+','.join(fields)+') VALUES ('+','.join('?' for _ in fields)+')', [rule[k] for k in fields])
    applied = 0
    if body.get('apply_existing'):
        for tx_id, updates in plan:
            if updates:
                db.execute('UPDATE transactions SET '+','.join(k+'=?' for k in updates)+' WHERE id=?',list(updates.values())+[tx_id])
                applied += 1
    return dict(report, id=rule['id'], applied=applied)


ALIASES = {
    'date': ['posted date', 'posting date', 'post date', 'clearing date', 'date', 'transaction date'],
    'transaction_date': ['transaction date', 'date'],
    'description': ['description', 'transaction description', 'original description', 'payee', 'memo', 'merchant', 'name'],
    'merchant': ['merchant', 'merchant name', 'payee'],
    'amount': ['amount usd', 'amount', 'transaction amount'],
    'debit': ['debit', 'debit amount', 'withdrawal', 'withdrawals'],
    'credit': ['credit', 'credit amount', 'deposit', 'deposits'],
    'type': ['type', 'transaction type'], 'category': ['category', 'category name'],
    'source_id': ['transaction id', 'reference number', 'reference', 'id'],
    'currency': ['currency', 'currency code'],
}


def parse_csv(content, provider='auto', mapping=None, amount_sign=None, account_kind=None):
    if not content.strip():
        raise ValidationError('This CSV is empty.')
    if '\x00' in content:
        raise ValidationError('Use a UTF-8 CSV file, not an Excel workbook or UTF-16 file.')
    content = content.lstrip('\ufeff')
    try:
        dialect = csv.Sniffer().sniff(content[:12000], delimiters=',;\t')
    except csv.Error:
        dialect = csv.excel
    try:
        # Sniffer may see a truncated multiline field or no escaped quotes in
        # its sample and incorrectly disable doublequote. Bank CSVs escape an
        # embedded quote as two quotes; never let sampling change that rule.
        reader = csv.DictReader(io.StringIO(content, newline=''), dialect=dialect, doublequote=True)
        headers = reader.fieldnames or []
        if not headers or len(headers) > 100 or len(set(headers)) != len(headers):
            raise ValidationError('The first row must contain unique CSV column names (up to 100 columns).')
        if len(headers) < 2:
            raise ValidationError('Could not find CSV columns. Export a CSV with a header row.')
        normalized = {norm(h): h for h in headers}
        bank_layout = {'account number', 'transaction description', 'transaction date', 'transaction type', 'transaction amount', 'balance'} <= set(normalized)
        detected = provider
        if bank_layout and provider in {'auto', 'capitalone', 'capitalone_bank'}:
            detected = 'capitalone_bank'
        elif provider == 'auto':
            if 'clearing date' in normalized and 'merchant' in normalized:
                detected = 'apple'
            elif 'debit' in normalized and 'credit' in normalized and 'transaction date' in normalized:
                detected = 'capitalone'
            elif {'transaction date', 'post date', 'description', 'type', 'amount'} <= set(normalized):
                detected = 'chase'
            elif ('card member' in normalized or 'account number' in normalized or 'extended details' in normalized) and 'amount' in normalized:
                detected = 'amex'
            else:
                detected = 'generic'
        if detected not in CSV_PROVIDERS:
            raise ValidationError('Choose a supported CSV format.')
        if bank_layout and account_kind == 'credit':
            raise ValidationError('This is a checking or savings export. Add or select a Checking or Savings account, not a credit card.')
        if detected == 'capitalone_bank' and not bank_layout:
            raise ValidationError('This is not the Capital One checking/savings format. For a card export, choose Capital One credit card.')
        fields = {}
        for key, aliases in ALIASES.items():
            fields[key] = next((normalized[a] for a in aliases if a in normalized), '')
        if mapping:
            for key, val in mapping.items():
                if key in ALIASES:
                    if val and val not in headers:
                        raise ValidationError('Mapped column does not exist: %s' % val)
                    fields[key] = val or ''
        if not fields['date'] or not fields['description'] or not (fields['amount'] or fields['debit'] or fields['credit']):
            return {'provider': detected, 'headers': headers, 'mapping': fields, 'needs_mapping': True, 'rows': [], 'errors': []}
        # Generic signed amounts use positive=incoming; credit-card exports use positive=charge.
        sign_mode = amount_sign or ('outgoing' if detected in {'amex', 'apple'} else 'incoming')
        if sign_mode not in {'incoming', 'outgoing'}:
            raise ValidationError('Choose whether positive amounts mean incoming money or charges.')
        rows, errors = [], []
        for index, raw in enumerate(reader, 2):
            if index > 50001:
                raise ValidationError('Please import at most 50,000 rows at a time.')
            if not any(str(v or '').strip() for v in raw.values() if not isinstance(v, list)):
                continue
            try:
                if None in raw:
                    raise ValidationError('This row has more values than the header. Check CSV quoting.')
                def v(key):
                    return str(raw.get(fields.get(key), '') or '').strip()
                posted = date_value(v('date'))
                trans_date = date_value(v('transaction_date')) if v('transaction_date') else posted
                description = required_text(v('description'), 'Description', 2000)
                merchant = v('merchant') or description
                currency = (v('currency') or 'USD').upper()
                if currency != 'USD':
                    raise ValidationError('This version supports USD only; this row uses %s.' % currency)
                if fields['debit'] or fields['credit']:
                    if not v('debit') and not v('credit'):
                        raise ValidationError('No debit or credit amount.')
                    amount = abs(cents(v('credit'))) - abs(cents(v('debit')))
                else:
                    if not v('amount'):
                        raise ValidationError('Missing amount.')
                    amount = cents(v('amount')) * (-1 if sign_mode == 'outgoing' else 1)
                raw_type = norm(v('type'))
                # Bank exports can use unsigned amounts with Debit/Credit in
                # a separate direction column. These are not card refunds.
                bank_direction = not (fields['debit'] or fields['credit']) and raw_type in {'debit', 'credit'} and (
                    detected == 'capitalone_bank' or account_kind in {'checking', 'savings', 'investment', 'cash'})
                if bank_direction:
                    amount = -abs(amount) if raw_type == 'debit' else abs(amount)
                if detected == 'apple' and raw_type:
                    if raw_type in {'payment', 'credit', 'refund', 'return', 'adjustment credit'}:
                        amount = abs(amount)
                    elif raw_type in {'purchase', 'debit', 'installment', 'interest', 'fee'}:
                        amount = -abs(amount)
                kind = 'expense' if amount <= 0 else 'income'
                transfer_words = ['autopay', 'auto pay', 'payment received', 'payment thank', 'online payment', 'credit card payment', 'transfer to', 'transfer from', 'ach transfer']
                description_key = norm(description)
                internal_bank_transfer = bank_direction and re.search(r'\b(?:deposit from|withdrawal to)\b.*\bX{2,}\d{4}\b', description, re.I)
                card_payment = bank_direction and (any(p in description_key for p in (
                    'amex epayment', 'chase credit crd epay', 'discover e payment',
                    'capital one crcardpmt', 'wells fargo card bppymt')) or
                    ('applecard' in description_key and 'payment' in description_key))
                capital_one_payment = detected in {'capitalone', 'capitalone_bank'} and bool(
                    re.search(r'\bcapital one mobile (?:pmt|pymt)\b', description_key))
                if raw_type == 'payment' or internal_bank_transfer or card_payment or capital_one_payment or any(w in description_key for w in transfer_words):
                    kind = 'transfer'
                elif (raw_type in {'refund', 'return'} or (raw_type == 'credit' and not bank_direction)) and amount > 0:
                    kind = 'refund'
                elif 'refund' in norm(description) and amount > 0:
                    kind = 'refund'
                # A positive card entry is a credit/refund, never salary by default.
                elif (account_kind == 'credit' or (account_kind is None and detected in {'apple', 'amex', 'capitalone', 'chase'})) and amount > 0:
                    kind = 'refund'
                fingerprint = hashlib.sha256(json.dumps([posted, trans_date, amount, currency, norm(description)], separators=(',', ':')).encode()).hexdigest()
                rows.append({'row': index, 'date': posted, 'transaction_date': trans_date, 'description': description,
                             'merchant': merchant[:500], 'amount': amount, 'currency': currency, 'type': kind,
                             'review_type': bool(bank_direction and kind == 'income' and not re.search(r'\bpayroll\b|\bmonthly interest paid\b', description_key)),
                             'hint': v('category'), 'source_id': v('source_id') or None, 'fingerprint': fingerprint, 'raw_row': raw})
            except ValidationError as exc:
                errors.append({'row': index, 'message': str(exc)})
        return {'provider': detected, 'headers': headers, 'mapping': fields, 'needs_mapping': False,
                'amount_sign': sign_mode, 'rows': rows, 'errors': errors}
    except csv.Error as exc:
        raise ValidationError('Could not read this CSV: %s' % exc)


def import_plan(db, account_id, rows, file_hash, coexisting_source_ids=()):
    previous = db.execute('SELECT id FROM imports WHERE account_id=? AND file_hash=?', (account_id, file_hash)).fetchone()
    existing = [dict(r) for r in db.execute("SELECT * FROM transactions WHERE account_id=? AND duplicate_state NOT IN ('excluded','pending')", (account_id,))]
    by_fp, by_id, by_amount = defaultdict(list), {}, defaultdict(list)
    for tx in existing:
        if tx['source_id']:
            by_id[tx['source_id']] = tx
        # A posted row still in the same feed has its own identity. Keep it
        # eligible for an ID match, but do not compare it by amount or text.
        if tx['source_id'] not in coexisting_source_ids:
            by_fp[tx['fingerprint']].append(tx)
            by_amount[tx['amount']].append(tx)
    # An existing entry already present unchanged in this export cannot also
    # represent another similar incoming row. Reserve exact matches up front,
    # including when the export puts newer rows before their older counterparts.
    incoming_fingerprints = Counter(row['fingerprint'] for row in rows)
    incoming_ids = {row['source_id'] for row in rows if row['source_id']}
    reserved = {tx['id'] for fp, entries in by_fp.items() for tx in entries[:incoming_fingerprints[fp]]}
    reserved.update(tx['id'] for source_id, tx in by_id.items() if source_id in incoming_ids)
    seen_ids, occurrence = set(), Counter()
    output = []
    for row in rows:
        item = dict(row)
        actions = rule_actions(db, dict(row, account_id=account_id))
        category, source = (actions['category_id'], 'rule') if actions['category_id'] else classify(
            db, row['merchant'], row['description'], row.get('hint', ''), include_rules=False)
        item.update(category_id=category, category_source=source, candidate_id=None, candidate=None)
        item['tags'] = actions['tags']
        if actions['transaction_type']:
            item.update(type=actions['transaction_type'], review_type=False, rule_type=True)
        if previous:
            item.update(status='already_imported', decision='skip')
        elif row['source_id'] and (row['source_id'] in by_id or row['source_id'] in seen_ids):
            item.update(status='source_match', decision='skip')
            found = by_id.get(row['source_id'])
            if found:
                # A changed row under the same bank ID deserves review (pending -> posted, corrections).
                if found['fingerprint'] != row['fingerprint']:
                    item.update(status='possible_duplicate', decision='review', candidate_id=found['id'], candidate=found)
                else:
                    item.update(candidate_id=found['id'])
        else:
            fp = row['fingerprint']
            candidates = by_fp.get(fp, [])
            nth = occurrence[fp]
            if nth < len(candidates):
                found = candidates[nth]
                item.update(status='exact_match', decision='review', candidate_id=found['id'], candidate=found)
            else:
                found = None
                for candidate in by_amount.get(row['amount'], []):
                    if candidate['id'] in reserved:
                        continue
                    delta = abs((dt.date.fromisoformat(candidate['date']) - dt.date.fromisoformat(row['date'])).days)
                    if delta <= 3 and SequenceMatcher(None, norm(candidate['description']), norm(row['description'])).ratio() >= .78:
                        found = candidate
                        break
                # Extra identical occurrences in one export are legitimate unless the bank ID says otherwise.
                if found and not candidates:
                    item.update(status='possible_duplicate', decision='review', candidate_id=found['id'], candidate=found)
                else:
                    item.update(status='new', decision='add')
            occurrence[fp] += 1
        if row['source_id']:
            seen_ids.add(row['source_id'])
        # Never return a full raw candidate row to the client unnecessarily.
        if item['candidate']:
            item['candidate'] = {k: item['candidate'][k] for k in ('id', 'date', 'description', 'amount')}
        output.append(item)
    return output


def preview_import(db, body):
    account = get_one(db, 'accounts', body.get('account_id'))
    required_text(body.get('content'), 'CSV content', MAX_BODY)
    content = body['content']
    filename = Path(required_text(body.get('filename'), 'Filename', 500)).name
    parsed = parse_csv(content, body.get('provider', 'auto'), body.get('mapping'), body.get('amount_sign'), account['kind'])
    if parsed['needs_mapping']:
        return parsed
    if not parsed['rows']:
        return dict(parsed, draft_id=None, plan=[])
    draft_id = ident()
    db.execute('DELETE FROM drafts WHERE created_at < ?', ((dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)).isoformat(),))
    db.execute('INSERT INTO drafts VALUES (?,?,?,?,?,?,?,?)', (draft_id, account['id'], filename, content, parsed['provider'],
               json.dumps(parsed['rows']), json.dumps(parsed['errors']), now()))
    db.commit()
    digest = hashlib.sha256(content.encode()).hexdigest()
    plan = import_plan(db, account['id'], parsed['rows'], digest)
    return {'draft_id': draft_id, 'provider': parsed['provider'], 'headers': parsed['headers'], 'mapping': parsed['mapping'],
            'amount_sign': parsed['amount_sign'], 'errors': parsed['errors'], 'plan': plan, 'filename': filename}


def commit_import(db, body, demo=False, data_dir=None):
    draft = get_one(db, 'drafts', body.get('draft_id'))
    errors = json.loads(draft['errors'])
    if errors and body.get('accept_errors') is not True:
        raise ValidationError('Some rows have errors. Acknowledge skipping them before importing.')
    decisions = body.get('decisions', {})
    if not isinstance(decisions, dict):
        raise ValidationError('Invalid import decisions.')
    directory = Path(data_dir or DATA) / ('sample-raw' if demo else 'raw')
    result = record_import(db, draft['account_id'], draft['filename'], draft['provider'], draft['content'],
                           json.loads(draft['parsed']), len(errors), decisions, directory)
    db.execute('DELETE FROM drafts WHERE id=?', (draft['id'],))
    db.commit()
    return result


def record_import(db, account_id, filename, provider, content, rows, errors, decisions, directory, suffix='.csv',
                  confirmed_duplicates=None, coexisting_source_ids=()):
    digest = hashlib.sha256(content.encode()).hexdigest()
    # Recompute against current data, including imports from other tabs.
    plan = import_plan(db, account_id, rows, digest, coexisting_source_ids=coexisting_source_ids)
    directory.mkdir(parents=True, exist_ok=True)
    raw_path = directory / (digest + suffix)
    if not raw_path.exists():
        raw_path.write_text(content, encoding='utf-8')
        os.chmod(str(raw_path), 0o600)
    import_id = ident()
    db.execute('INSERT INTO imports VALUES (?,?,?,?,?,?,?,?,?,?,?)',
               (import_id, account_id, filename, digest, provider, now(), 0, 0, 0, errors, str(raw_path)))
    added = skipped = pending = matched = 0
    for row in plan:
        decision = decisions.get(str(row['row']), row['decision'])
        if decision not in {'add', 'skip', 'review'}:
            raise ValidationError('Invalid decision for CSV row %s.' % row['row'])
        if row['status'] in {'already_imported', 'source_match'} or decision == 'skip':
            skipped += 1
            continue
        confirmed = (confirmed_duplicates or {}).get(row['source_id'])
        candidate_id = confirmed or row['candidate_id']
        duplicate_state = 'pending' if decision == 'review' and candidate_id else 'clear'
        if confirmed:
            duplicate_state = 'excluded'
        tx_id = ident()
        reviewed = int((row['category_source'] == 'rule' or row.get('rule_type') or row['type'] in {'income', 'transfer'}) and not row.get('review_type'))
        db.execute('''INSERT INTO transactions
          (id,account_id,date,transaction_date,description,merchant,amount,currency,type,category_id,reviewed,
           category_source,duplicate_state,duplicate_of,fingerprint,source_id,import_id,source_row,raw_row,created_at,tags)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
          (tx_id, account_id, row['date'], row['transaction_date'], row['description'], row['merchant'], row['amount'],
           row['currency'], row['type'], row['category_id'], reviewed, row['category_source'], duplicate_state, candidate_id,
           row['fingerprint'], row['source_id'], import_id, row['row'], json.dumps(row['raw_row']), now(), json.dumps(row.get('tags',[]))))
        if confirmed:
            matched += 1
        elif duplicate_state == 'pending':
            pending += 1
        else:
            added += 1
    db.execute('UPDATE imports SET added=?,skipped=?,pending=? WHERE id=?', (added, skipped + matched, pending, import_id))
    result = {'id': import_id, 'added': added, 'skipped': skipped, 'pending': pending, 'errors': errors, 'rows': len(plan)}
    if confirmed_duplicates is not None:
        result['matched'] = matched
    return result


def simplefin_status(db):
    stored = db.execute('SELECT value FROM settings WHERE key=?', ('simplefin',)).fetchone()
    status = json.loads(stored['value']) if stored else {}
    return {'accounts': [], 'links': {}, 'messages': [], **status,
            'connected': (DATA / simplefin.CREDENTIAL).is_file()}


def save_simplefin_status(db, status):
    db.execute('INSERT OR REPLACE INTO settings (key,value) VALUES (?,?)',
               ('simplefin', json.dumps({key: value for key, value in status.items() if key != 'connected'})))


def simplefin_messages(payload):
    messages = [error.get('msg') for error in payload.get('errlist', []) if isinstance(error, dict)]
    messages.extend(payload.get('errors', []))
    return list(dict.fromkeys(re.sub(r'https?://\S+', '[URL]', msg[:500])
                              for msg in messages if isinstance(msg, str) and msg))


def discover_simplefin(db):
    payload = simplefin.fetch_accounts(DATA, balances_only=True)
    status = simplefin_status(db)
    connections = {row.get('conn_id'): row.get('name') for row in payload.get('connections', [])}
    status['accounts'] = [
        {'id': account['id'], 'name': account.get('name') or 'Unnamed account',
         'institution': connections.get(account.get('conn_id')) or account.get('conn_name') or '',
         'currency': account.get('currency') or ''}
        for account in payload['accounts'] if isinstance(account.get('id'), str)
    ]
    status['messages'] = simplefin_messages(payload)
    save_simplefin_status(db, status)
    return status


def parse_simplefin_rows(remote, account_kind):
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(['Posted Date', 'Transaction Date', 'Description', 'Amount', 'Type', 'Transaction ID'])
    original = {}
    errors = 0
    for tx in remote.get('transactions', []):
        if tx.get('pending'):
            continue
        try:
            tx_id = required_text(tx.get('id'), 'Bridge transaction ID', 1000)
            posted = int(tx['posted'])
            if posted <= 0:
                raise ValueError('Missing posting date')
            posting_date = dt.datetime.fromtimestamp(posted, dt.timezone.utc).date().isoformat()
            transacted = int(tx.get('transacted_at') or posted)
            transaction_date = dt.datetime.fromtimestamp(transacted, dt.timezone.utc).date().isoformat()
            number = Decimal(required_text(tx.get('amount'), 'Bridge amount', 50)).normalize()
            if not number.is_finite() or number.copy_abs() > 10**11 or number.as_tuple().exponent < -2:
                raise ValueError('Unsupported USD amount')
            amount = format(number, 'f')
            signed = cents(amount)
            source_id = 'simplefin:' + hashlib.sha256(json.dumps([remote['id'], tx_id]).encode()).hexdigest()
            if source_id in original:
                continue
            description = required_text(tx.get('description'), 'Bridge description', 2000)
        except (KeyError, ValueError, TypeError, OverflowError, OSError, InvalidOperation, ValidationError):
            errors += 1
            continue
        bank_type = '' if account_kind == 'credit' else 'debit' if signed < 0 else 'credit'
        writer.writerow([posting_date, transaction_date, description, amount, bank_type, source_id])
        original[source_id] = tx
    if not original:
        return [], errors
    parsed = parse_csv(output.getvalue(), 'generic', account_kind=account_kind)
    for row in parsed['rows']:
        row['raw_row'] = original[row['source_id']]
    return parsed['rows'], errors + len(parsed['errors'])


def simplefin_csv_matches(db, account_id, feed_rows):
    """Find one-to-one statement matches before applying the sync cutoff."""
    def signature(row):
        description = ' '.join(row['description'].casefold().split())
        return row['transaction_date'], row['amount'], row['currency'], description

    statement_rows = defaultdict(list)
    for row in db.execute("""SELECT t.* FROM transactions t JOIN imports i ON i.id=t.import_id
        WHERE t.account_id=? AND t.duplicate_state NOT IN ('pending','excluded') AND i.provider<>'simplefin'""",
        (account_id,)):
        statement_rows[signature(row)].append(row)
    linked_csv_ids = {row['duplicate_of'] for row in db.execute("""
        SELECT t.duplicate_of FROM transactions t JOIN imports i ON i.id=t.import_id
        WHERE t.account_id=? AND t.duplicate_state='excluded' AND i.provider='simplefin'
          AND t.duplicate_of IS NOT NULL""", (account_id,))}
    occurrences = Counter(map(signature, feed_rows))
    matches = {}
    for row in feed_rows:
        key = signature(row)
        candidates = statement_rows.get(key, [])
        if not key[-1] or occurrences[key] != 1 or len(candidates) != 1:
            continue
        candidate = candidates[0]
        if candidate['id'] in linked_csv_ids:
            continue
        days = abs((dt.date.fromisoformat(row['date']) - dt.date.fromisoformat(candidate['date'])).days)
        if days == 0 or (days <= 3 and row['raw_row'].get('transacted_at')):
            matches[row['source_id']] = candidate['id']
    return matches


def sync_simplefin(db, choices):
    status = simplefin_status(db)
    if not isinstance(choices, dict):
        raise ValidationError(f'Choose a {APP_NAME} account for each account you want to sync.')
    accounts = {row['id']: row for row in status['accounts']}
    links = status['links']
    for remote_id, local_id in choices.items():
        if not local_id:
            continue
        if remote_id not in accounts or accounts[remote_id]['currency'] != 'USD':
            raise ValidationError('Choose a discovered USD account.')
        if remote_id in links and links[remote_id]['account_id'] != local_id:
            raise ValidationError(f'This Bridge account is already linked to a different {APP_NAME} account.')
        get_one(db, 'accounts', local_id)
        if remote_id not in links:
            # Start at the handoff from statement imports. Bridge descriptions
            # and dates can differ from CSVs even for the same transaction.
            cutoff = db.execute('''SELECT MAX(date) FROM transactions WHERE account_id=?
                                   AND duplicate_state NOT IN ('pending','excluded')''', (local_id,)).fetchone()[0]
            links[remote_id] = {'account_id': local_id, 'after': cutoff}
    if not links:
        raise ValidationError('Choose at least one account to sync.')
    if len({link['account_id'] for link in links.values()}) != len(links):
        raise ValidationError(f'Link each Bridge account to a separate {APP_NAME} account.')
    payload = simplefin.fetch_accounts(DATA)
    messages = simplefin_messages(payload)
    remote_accounts = {row['id']: row for row in payload['accounts']}
    result = dict.fromkeys(('added', 'pending', 'skipped', 'errors', 'changed', 'accounts', 'matched'), 0)
    added_ids = set()
    synced_at = now()
    for remote_id, link in links.items():
        remote = remote_accounts.get(remote_id)
        if not remote or remote.get('currency') != 'USD' or 'transactions' not in remote:
            messages.append('No USD transaction feed was returned for ' + accounts.get(remote_id, {}).get('name', 'a linked account') + '.')
            continue
        account = get_one(db, 'accounts', link['account_id'])
        feed_rows, errors = parse_simplefin_rows(remote, account['kind'])
        prior = {row['source_id']: row['fingerprint'] for row in db.execute(
            "SELECT source_id,fingerprint FROM transactions WHERE account_id=? AND source_id LIKE 'simplefin:%'", (account['id'],))}
        unseen = []
        for row in feed_rows:
            if link['after'] and row['date'] <= link['after']:
                continue
            if row['source_id'] not in prior:
                unseen.append(row)
            elif prior[row['source_id']] == row['fingerprint']:
                result['skipped'] += 1
            else:
                result['changed'] += 1
        result['errors'] += errors
        result['accounts'] += 1
        link['last_synced_at'] = synced_at
        if unseen:
            raw = json.dumps(remote, ensure_ascii=False, sort_keys=True)
            confirmed = simplefin_csv_matches(db, account['id'], feed_rows)
            saved = record_import(db, account['id'], 'SimpleFIN · ' + dt.date.today().isoformat(),
                                  'simplefin', raw, unseen, errors, {}, DATA / 'raw', suffix='.json',
                                  confirmed_duplicates=confirmed,
                                  coexisting_source_ids={row['source_id'] for row in feed_rows})
            for key in ('added', 'pending', 'skipped', 'matched'):
                result[key] += saved[key]
            if saved['added']:
                added_ids.update(row['id'] for row in db.execute('SELECT id FROM transactions WHERE import_id=?', (saved['id'],)))
    if added_ids:
        reconcile_transfers(db, only_with=added_ids)
    status.update(last_sync=synced_at, last_result=result, messages=messages)
    save_simplefin_status(db, status)
    return status


def income_details(tx):
    """Only explicit statement evidence is suggested; saved choices always win."""
    suggested_source='unclassified'
    suggested_frequency='unclassified'
    reason='Choose the source and whether this is recurring, one-off, or variable.'
    description=norm(tx['description'])
    if re.fullmatch(r'monthly interest (?:paid|payment|credit)',description):
        suggested_source,suggested_frequency='interest','recurring'
        reason='Suggested from the original statement label “Monthly Interest Paid”.'
    elif re.search(r'\bpayroll\b',description):
        suggested_source='job_pay'
        reason='Job pay is suggested from “payroll” in the original statement. Choose its timing separately.'
    source=tx.get('income_source')
    frequency=tx.get('income_frequency')
    return {'income_source_override':source,'income_frequency_override':frequency,
            'income_source':source if source is not None else suggested_source,
            'income_frequency':frequency if frequency is not None else suggested_frequency,
            'income_source_suggested':source is None and suggested_source!='unclassified',
            'income_frequency_suggested':frequency is None and suggested_frequency!='unclassified',
            'income_reason':(reason if source is None else 'Source set by you.')+' '+('Timing set by you.' if frequency is not None else 'Timing is a suggestion from the monthly statement label.' if suggested_frequency!='unclassified' else 'Timing has not been specified.')}


def tx_list(db):
    output = []
    category_rows = [dict(row) for row in db.execute('SELECT * FROM categories ORDER BY name')]
    category_by_id = {row['id']: row for row in category_rows}
    rules = ordered_rules(db)
    group_map = defaultdict(list)
    allocation_map = defaultdict(list)
    for row in db.execute('SELECT * FROM transaction_groups'):
        group_map[row['transaction_id']].append(row['group_id'])
    for row in db.execute('SELECT a.*,c.name,c.bucket FROM allocations a JOIN categories c ON a.category_id=c.id'):
        allocation_map[row['transaction_id']].append(dict(row))
    link_rows = [dict(r) for r in db.execute('SELECT * FROM links')]
    for row in db.execute('''SELECT t.*,a.name account_name,a.kind account_kind,a.owner account_owner,c.name category_name,c.bucket,c.color,
          i.filename source_file FROM transactions t JOIN accounts a ON a.id=t.account_id
          LEFT JOIN categories c ON c.id=t.category_id LEFT JOIN imports i ON i.id=t.import_id ORDER BY t.date DESC,t.created_at DESC'''):
        tx = dict(row)
        tx['owner_override'] = tx['owner']
        tx['owner'] = tx['owner'] or tx['account_owner']
        tx.update(income_details(tx))
        source = json.loads(tx['raw_row'])
        tx['cardholder'] = source.get('Card Member') or source.get('Purchased By') or ''
        tx['tags'] = json.loads(tx['tags'])
        tx['group_ids'] = group_map[tx['id']]
        tx['allocations'] = allocation_map[tx['id']]
        tx['links'] = [l for l in link_rows if l['from_id'] == tx['id'] or l['to_id'] == tx['id']]
        tx['reimbursed'] = sum(l['amount'] for l in tx['links'] if l['kind'] in {'reimbursement', 'refund'} and l['to_id'] == tx['id'])
        tx['bank_category'] = source.get('Category','') or ''
        tx['category_reason'] = ''
        if tx['type'] in {'expense','refund'}:
            if tx['allocations']:
                tx['category_reason'] = 'This purchase uses the categories in its split allocations.'
            elif tx['category_source']=='you':
                tx['category_reason'] = 'Category set by you.'
            elif tx['category_source']=='assistant review':
                tx['category_reason'] = 'Reviewed by your assistant using the merchant, statement details and your saved categorization preferences.'
            elif tx['reviewed'] and tx['category_id']:
                tx['category_reason'] = 'Category confirmed by you or a saved rule.'
            elif tx['category_source']=='import suggestion' and tx['category_id']:
                tx['category_reason']='Suggested during import from specific merchant or statement wording. Review purchases whose purpose differs.'
            elif tx['category_source']=='history suggestion' and tx['category_id']:
                tx['category_reason']='Suggested from consistent categories on your previously confirmed transactions at this payee. Review purchases whose purpose differs.'
            elif tx['category_source']=='bank suggestion' and tx['category_id']:
                tx['category_reason'] = 'Suggested from the bank export category “%s”.' % tx['bank_category']
            elif tx['category_source']=='suggestion' and tx['category_id']:
                keywords = json.loads(category_by_id[tx['category_id']]['keywords'])
                keyword = next((key for key in keywords if phrase_matches(key,tx['merchant']) or phrase_matches(key,tx['description'])),None)
                tx['category_reason'] = 'Suggested because merchant text matched “%s”.' % keyword if keyword else 'Earlier automatic suggestion. Review this category.'
            else:
                tx['category_reason'] = category_decision(db,tx['merchant'],tx['description'],tx['bank_category'],
                    tx['amount'],tx['account_id'],categories=category_rows,rules=rules)['reason']
        tx['reimbursement_allocated']=sum(link['amount'] for link in tx['links'] if link['kind']=='reimbursement' and link['from_id']==tx['id'])
        tx['reimbursement_remaining']=tx['amount']-tx['reimbursement_allocated'] if tx['type']=='reimbursement' else 0
        tx['reimbursement_complete']=(tx['type']=='reimbursement' and not tx['reimbursement_in_progress'] and tx['reimbursement_allocated']>0 and
                                      (tx['reimbursement_remaining']==0 or tx['reimbursement_closed_balance']==tx['reimbursement_remaining']))
        tx['review_reason'] = review_reason(tx)
        output.append(tx)
    return output


def review_reason(tx):
    if tx['duplicate_state'] == 'pending':
        return 'Possible duplicate'
    if tx['duplicate_state'] == 'excluded':
        return ''
    if not tx['reviewed'] and tx['type'] in {'income', 'transfer', 'savings_contribution', 'savings_withdrawal'}:
        return 'Confirm transaction type'
    if tx['type'] == 'reimbursement' and not tx['reimbursement_complete']:
        return 'Link reimbursement'
    if tx['type'] in {'expense', 'refund'} and not tx['category_id'] and not tx['allocations']:
        return 'Choose category'
    if not tx['reviewed'] and tx['type'] in {'expense', 'refund'}:
        return 'Confirm category'
    return ''


def expense_parts(tx):
    if tx['duplicate_state'] in {'pending', 'excluded'} or tx['type'] not in {'expense', 'refund'}:
        return []
    # Refunds linked to a purchase reduce that purchase's month. Unlinked remainder belongs to receipt month.
    if tx['type'] == 'refund':
        allocated = sum(l['amount'] for l in tx['links'] if l['kind'] == 'refund' and l['from_id'] == tx['id'])
        cost = -max(0, tx['amount'] - allocated)
    else:
        cost = -tx['amount'] - tx['reimbursed']
    if tx['allocations']:
        total = sum(a['amount'] for a in tx['allocations'])
        parts, used = [], 0
        for index, allocation in enumerate(tx['allocations']):
            amount = cost - used if index == len(tx['allocations']) - 1 else int(Decimal(cost) * allocation['amount'] / total)
            used += amount
            parts.append({'category_id': allocation['category_id'], 'name': allocation['name'], 'bucket': allocation['bucket'], 'amount': amount})
        return parts
    return [{'category_id': tx['category_id'], 'name': tx['category_name'] or 'Uncategorized', 'bucket': tx['bucket'] or 'uncategorized', 'amount': cost}]


def savings_activity_parts(monthly, active_by_id):
    """Signed recorded flows counted once, with IDs for account breakdowns."""
    parts = []
    def append(tx, amount, external=False):
        if external:
            text = tx['merchant'] + ' ' + tx['description']
            provider = ('m1', 'M1') if phrase_matches('m1 payments', text) or phrase_matches('m1 finance', text) else (
                ('fidelity', 'Fidelity') if phrase_matches('fid bkg svc llc', text) or phrase_matches('fidelity', text) else
                ('unspecified', 'Other savings / investments'))
            destination = {'destination_id':'external:' + tx['owner'] + ':' + provider[0],
                           'destination_name':provider[1], 'destination_owner':tx['owner'],
                           'destination_kind':'investment' if provider[0]!='unspecified' else 'unknown',
                           'destination_account_id':None, 'external':True}
        else:
            destination = {'destination_id':'account:' + tx['account_id'], 'destination_name':tx['account_name'],
                           'destination_owner':tx['account_owner'], 'destination_kind':tx['account_kind'],
                           'destination_account_id':tx['account_id'], 'external':False}
        parts.append(dict(destination, transaction_id=tx['id'], amount=amount))
    for tx in monthly:
        if tx['account_kind'] in {'savings', 'investment'}:
            append(tx, tx['amount'])
        if tx['type'] not in {'savings_contribution', 'savings_withdrawal'}:
            continue
        represented = False
        for link in tx['links']:
            other_id = link['to_id'] if link['from_id'] == tx['id'] else link['from_id']
            other = active_by_id.get(other_id)
            if link['kind'] == 'transfer' and other and other['account_kind'] in {'savings', 'investment'}:
                represented = True
        if not represented:
            # A move from an imported savings account into an unimported broker
            # has two destinations: cash leaves savings and arrives at the broker.
            # It relocates existing savings rather than reducing total savings.
            append(tx, abs(tx['amount']) * (1 if tx['type'] == 'savings_contribution' else -1), external=True)
    return parts


def savings_destination_report(monthly):
    """Recorded cash movements by destination, using the Patterns denominator."""
    destinations = {}
    for month in monthly:
        for part in month['savings_activity']:
            key = part['destination_id']
            if key not in destinations:
                destinations[key] = {k:part[k] for k in ('destination_id','destination_name','destination_owner',
                                                         'destination_kind','destination_account_id','external')}
                destinations[key].update(added=0, withdrawn=0, net=0, transaction_ids=set())
            row = destinations[key]
            row['added'] += max(0, part['amount'])
            row['withdrawn'] += max(0, -part['amount'])
            row['net'] += part['amount']
            row['transaction_ids'].add(part['transaction_id'])
    count = len(monthly)
    rows = []
    for row in destinations.values():
        row['average'] = round(row['net']/count) if count else None
        row['transaction_ids'] = sorted(row['transaction_ids'])
        rows.append(row)
    rows.sort(key=lambda r:(-r['net'], r['destination_name'], r['destination_owner']))
    net = sum(row['net'] for row in rows)
    return {'destinations':rows, 'net':net, 'average':round(net/count) if count else None,
            'added':sum(row['added'] for row in rows), 'withdrawn':sum(row['withdrawn'] for row in rows),
            'manual_adjustment':sum(m['savings']-m['imported_savings'] for m in monthly)}


def summary(db, month, owner='all', history_months=6):
    month_value(month)
    valid_owner(owner, allow_all=True)
    ledger = tx_list(db)
    transactions = [t for t in ledger if owner_matches(t, owner)]
    active = [t for t in transactions if t['duplicate_state'] not in {'excluded', 'pending'}]
    active_by_id = {t['id']: t for t in ledger if t['duplicate_state'] not in {'excluded', 'pending'}}
    targets = json.loads(db.execute('SELECT value FROM settings WHERE key="targets"').fetchone()[0])
    categories = {r['id']: dict(r) for r in db.execute('SELECT id,name,bucket,color FROM categories')}

    def calculate(m):
        monthly = [t for t in active if t['date'].startswith(m)]
        incoming = sum(t['amount'] for t in monthly if t['type'] == 'income')
        income_sources={key:sum(tx['amount'] for tx in monthly if tx['type']=='income' and tx['income_source']==key) for key in INCOME_SOURCES}
        income_frequencies={key:sum(tx['amount'] for tx in monthly if tx['type']=='income' and tx['income_frequency']==key) for key in INCOME_FREQUENCIES}
        savings_parts = savings_activity_parts(monthly, active_by_id)
        saving = sum(part['amount'] for part in savings_parts)
        manual = (db.execute('SELECT * FROM monthly_inputs WHERE month=?', (m,)).fetchone() if owner == 'all' else
                  db.execute('SELECT * FROM scoped_monthly_inputs WHERE month=? AND owner=?', (m, owner)).fetchone())
        income = manual['income'] if manual and manual['income'] is not None else incoming
        savings = manual['savings'] if manual and manual['savings'] is not None else saving
        amounts = {'needs': 0, 'wants': 0, 'savings': savings, 'uncategorized': 0}
        cat_totals = defaultdict(int)
        for tx in monthly:
            for part in expense_parts(tx):
                amounts[part['bucket']] += part['amount']
                cat_totals[part['category_id'] or 'uncategorized'] += part['amount']
        spent = amounts['needs'] + amounts['wants'] + amounts['uncategorized']
        return {'month': m, 'income': income, 'imported_income': incoming, 'savings': savings, 'imported_savings': saving,
                'income_sources':income_sources,'income_frequencies':income_frequencies,
                'manual_income': bool(manual and manual['income'] is not None), 'manual_savings': bool(manual and manual['savings'] is not None),
                'spent': spent, 'surplus': income - spent,
                'unallocated': income - spent - savings, 'amounts': amounts, 'categories': dict(cat_totals),
                'savings_activity':savings_parts,
                'transaction_count': len(monthly), 'cash_reimbursements': sum(t['amount'] for t in monthly if t['type'] == 'reimbursement'),
                'review_count': sum(1 for t in transactions if t['date'].startswith(m) and t['review_reason']),
                'pending_count': sum(1 for t in transactions if t['date'].startswith(m) and t['duplicate_state'] == 'pending')}
    current = calculate(month)
    current['category_details'] = [dict(categories.get(k, {'id': 'uncategorized', 'name': 'Uncategorized', 'bucket': 'uncategorized', 'color': '#acb3b1'}), amount=v) for k, v in current['categories'].items()]
    current['category_details'].sort(key=lambda c: c['amount'], reverse=True)
    y, m = map(int, month.split('-'))
    history = []
    for offset in range(history_months - 1, -1, -1):
        index = y * 12 + m - 1 - offset
        history.append(calculate('%04d-%02d' % (index // 12, index % 12 + 1)))
    months = sorted({t['date'][:7] for t in transactions} | {r[0] for r in db.execute('SELECT month FROM monthly_inputs')} | {month}, reverse=True)
    monthly = [t for t in active if t['date'].startswith(month)]
    uncategorized = [t for t in monthly if t['type'] in {'expense', 'refund'} and not t['category_id'] and not t['allocations']]
    attention = [t for t in transactions if needs_attention(t)]
    today = dt.date.today()
    coverage = []
    for row in db.execute('SELECT * FROM accounts ORDER BY kind,name'):
        if owner != 'all' and row['owner'] != owner and not any(t['account_id'] == row['id'] for t in active):
            continue
        entries = [t for t in active if t['account_id'] == row['id']]
        original = sorted(entries, key=lambda t: (t['date'], -(t.get('source_row') or 0)), reverse=True)
        balance = None
        for tx in original:
            raw = json.loads(tx['raw_row'])
            if raw.get('Balance', '').strip():
                try:
                    balance = cents(raw['Balance'])
                except ValidationError:
                    pass
                break
        coverage.append({'id': row['id'], 'name': row['name'], 'owner': row['owner'], 'kind': row['kind'],
                         'last_four': row['last_four'], 'last_date': max((t['date'] for t in entries), default=None),
                         'first_date': min((t['date'] for t in entries), default=None), 'count': len(entries), 'balance': balance})
    return dict(current, owner=owner, targets=targets, history=history, available_months=months,
                month_to_date=month == today.strftime('%Y-%m'), as_of=today.isoformat(),
                attention_count=len(attention), uncategorized_count=len(uncategorized),
                incoming_review_count=sum(t['review_reason'] == 'Confirm transaction type' for t in monthly),
                suggestion_count=sum(t['review_reason'] == 'Confirm category' for t in monthly),
                coverage=coverage)


def spending_patterns(db, months=6, owner='all', end_month=None):
    """Retrospective averages over recorded, completed calendar months."""
    if str(months) not in {'3', '6', '12'}:
        raise ValidationError('Choose 3, 6, or 12 months.')
    months = int(months)
    today = dt.date.today()
    current_month = today.strftime('%Y-%m')
    end_month = month_value(end_month) if end_month else (today.replace(day=1) - dt.timedelta(days=1)).strftime('%Y-%m')
    if end_month >= current_month:
        raise ValidationError('Choose a completed calendar month for spending patterns.')
    report = summary(db, end_month, owner, history_months=months)
    monthly = report['history']
    recorded = [m for m in monthly if m['transaction_count'] or m['manual_income'] or m['manual_savings']]
    denominator = len(recorded)
    average = lambda value, count=denominator: round(value / count) if count else None
    totals = {key: sum(m[key] for m in recorded) for key in ('income', 'spent', 'surplus')}
    for bucket in ('needs', 'wants', 'uncategorized'):
        totals[bucket] = sum(m['amounts'][bucket] for m in recorded)
    totals['income_sources']={key:sum(m['income_sources'][key] for m in recorded) for key in INCOME_SOURCES}
    totals['income_frequencies']={key:sum(m['income_frequencies'][key] for m in recorded) for key in INCOME_FREQUENCIES}
    category_totals = defaultdict(int)
    prior = [m for m in recorded if m['month'] != end_month]
    for m in recorded:
        for key, value in m['categories'].items():
            category_totals[key] += value
    categories = {r['id']: dict(r) for r in db.execute('SELECT id,name,bucket FROM categories')}
    details = []
    for key, total in category_totals.items():
        category = categories.get(key, {'id':'uncategorized', 'name':'Uncategorized', 'bucket':'uncategorized'})
        latest = monthly[-1]['categories'].get(key, 0)
        prior_average = average(sum(m['categories'].get(key, 0) for m in prior), len(prior))
        details.append(dict(category, total=total, average=average(total), latest=latest,
                            prior_average=prior_average,
                            change=latest-prior_average if prior_average is not None and monthly[-1] in recorded else None))
    details.sort(key=lambda c: c['total'], reverse=True)
    changes = sorted((c for c in details if c['change']), key=lambda c: abs(c['change']), reverse=True)[:6]
    rows = [t for t in tx_list(db) if owner_matches(t, owner) and t['duplicate_state'] not in {'pending', 'excluded'}]
    groups = []
    for group in db.execute('SELECT * FROM groups ORDER BY name'):
        entries = [t for t in rows if group['id'] in t['group_ids'] and t['type'] == 'expense']
        period = [t for t in entries if monthly[0]['month'] <= t['date'][:7] <= end_month]
        if period:
            dates = sorted(t['date'] for t in entries)
            groups.append(dict(group, count=len(entries), net=sum(-t['amount']-t['reimbursed'] for t in entries),
                               period_net=sum(-t['amount']-t['reimbursed'] for t in period),
                               first_date=dates[0], last_date=dates[-1]))
    groups.sort(key=lambda g: g['last_date'], reverse=True)
    return {'months':months, 'owner':owner, 'start_month':monthly[0]['month'], 'end_month':end_month,
            'recorded_months':denominator, 'missing_months':[m['month'] for m in monthly if m not in recorded],
            'monthly':monthly, 'totals':totals, 'averages':{key:average(totals[key]) for key in ('income','spent','surplus','needs','wants','uncategorized')},
            'categories':details, 'changes':changes, 'comparison_months':len(prior), 'groups':groups,
            'coverage':report['coverage'],
            'uncategorized_total':category_totals.get('uncategorized',0),
            'savings':savings_destination_report(recorded)}


def update_tx(db, tx_id, body):
    old = get_one(db, 'transactions', tx_id)
    allowed = {'merchant', 'date', 'type', 'category_id', 'tags', 'note', 'reviewed', 'expected_reimbursement', 'group_ids', 'allocations', 'duplicate_state', 'remember', 'owner','income_source','income_frequency'}
    if any(k not in allowed for k in body):
        raise ValidationError('Unsupported transaction field.')
    updates = {}
    if 'owner' in body:
        updates['owner'] = valid_owner(body['owner'], allow_inherit=True)
    if 'merchant' in body:
        updates['merchant'] = required_text(body['merchant'], 'Merchant', 500)
    if 'date' in body:
        updates['date'] = date_value(body['date'])
    new_type = body.get('type', old['type'])
    if new_type not in TYPES:
        raise ValidationError('Invalid transaction type.')
    if new_type in {'income', 'refund', 'reimbursement'} and old['amount'] <= 0:
        raise ValidationError('Incoming money must use a positive amount. Check the CSV sign setting.')
    if new_type == 'expense' and old['amount'] > 0:
        raise ValidationError('Expenses must use a negative amount. Use Refund for returned money.')
    links = [dict(r) for r in db.execute('SELECT * FROM links WHERE from_id=? OR to_id=?', (tx_id, tx_id))]
    if links and new_type != old['type']:
        raise ValidationError('Remove this transaction’s links before changing its type.')
    updates['type'] = new_type
    if new_type!=old['type']:
        updates['reimbursement_closed_balance']=None
        updates['reimbursement_in_progress']=0
    for key,choices in (('income_source',INCOME_SOURCES),('income_frequency',INCOME_FREQUENCIES)):
        if key in body:
            value=body[key]
            if new_type!='income':
                raise ValidationError('Income details apply only to transactions marked Income.')
            if value is not None and (not isinstance(value,str) or value not in choices):
                raise ValidationError('Choose a valid income source and timing.')
            updates[key]=value
    if 'category_id' in body:
        category_id = body['category_id'] or None
        if category_id:
            get_one(db, 'categories', category_id)
        updates.update(category_id=category_id, category_source='you')
    if 'note' in body:
        if not isinstance(body['note'], str) or len(body['note']) > 5000:
            raise ValidationError('Notes must be shorter than 5,000 characters.')
        updates['note'] = body['note']
    if 'tags' in body:
        tags = body['tags']
        if not isinstance(tags, list) or len(tags) > 30 or any(not isinstance(t, str) or len(t) > 60 for t in tags):
            raise ValidationError('Use up to 30 tags, each shorter than 60 characters.')
        updates['tags'] = json.dumps(list(dict.fromkeys(t.strip() for t in tags if t.strip())))
    for key in ('reviewed', 'expected_reimbursement'):
        if key in body:
            updates[key] = int(bool(body[key]))
    if 'duplicate_state' in body:
        state = body['duplicate_state']
        if state not in {'clear', 'kept', 'excluded'}:
            raise ValidationError('Choose Keep or Exclude for this duplicate.')
        if state == 'excluded' and links:
            raise ValidationError('Remove links before excluding this transaction.')
        updates['duplicate_state'] = state
    if 'group_ids' in body:
        if not isinstance(body['group_ids'], list) or len(body['group_ids']) > 30:
            raise ValidationError('Choose up to 30 groups.')
        group_ids = set(body['group_ids'])
        for group_id in group_ids:
            get_one(db, 'groups', group_id)
        db.execute('DELETE FROM transaction_groups WHERE transaction_id=?', (tx_id,))
        db.executemany('INSERT INTO transaction_groups VALUES (?,?)', [(tx_id, g) for g in group_ids])
    existing_allocations = db.execute('SELECT COUNT(*) FROM allocations WHERE transaction_id=?', (tx_id,)).fetchone()[0]
    allocations = body.get('allocations')
    if allocations is not None:
        if not isinstance(allocations, list) or len(allocations) > 30:
            raise ValidationError('Use up to 30 split allocations.')
        if allocations and new_type != 'expense':
            raise ValidationError('Only purchases can be split into categories.')
        total = 0
        cleaned = []
        for allocation in allocations:
            category = get_one(db, 'categories', allocation.get('category_id'))
            amount = cents(allocation.get('amount'))
            if amount <= 0:
                raise ValidationError('Each split must have a positive amount.')
            total += amount
            cleaned.append((ident(), tx_id, category['id'], amount))
        if allocations and total != abs(old['amount']):
            raise ValidationError('Split amounts must total the original purchase: $%.2f.' % (abs(old['amount']) / 100))
        db.execute('DELETE FROM allocations WHERE transaction_id=?', (tx_id,))
        db.executemany('INSERT INTO allocations VALUES (?,?,?,?)', cleaned)
    elif existing_allocations and new_type != 'expense':
        raise ValidationError('Remove category splits before changing the transaction type.')
    db.execute('UPDATE transactions SET %s WHERE id=?' % ','.join(k + '=?' for k in updates), list(updates.values()) + [tx_id])
    if body.get('remember') and updates.get('category_id'):
        pattern = updates.get('merchant', old['merchant'])
        merchant_key = norm(pattern)
        existing_rules = db.execute('''
            SELECT id, pattern FROM rules WHERE match_type='exact' AND match_field='merchant'
            AND category_id IS NOT NULL AND tags='[]' AND transaction_type IS NULL
            AND account_id IS NULL AND direction='all' ORDER BY created_at DESC,id DESC
        ''')
        rule_id = next((row['id'] for row in existing_rules if norm(row['pattern']) == merchant_key), None)
        report = save_rule(db, {'pattern': pattern, 'match_type': 'exact', 'match_field': 'merchant',
                                'category_id': updates['category_id'], 'apply_existing': True},
                           rule_id, category_review_only=True)
        return {'ok': True, 'merchant_updated': report['applied']}
    return {'ok': True}


def create_link(db, body):
    kind = body.get('kind')
    if kind not in {'transfer', 'reimbursement', 'refund'}:
        raise ValidationError('Invalid link type.')
    source = get_one(db, 'transactions', body.get('from_id'))
    dest = get_one(db, 'transactions', body.get('to_id'))
    if source['id'] == dest['id']:
        raise ValidationError('Choose two different transactions.')
    if any(t['duplicate_state'] in {'excluded', 'pending'} for t in (source, dest)):
        raise ValidationError('Resolve duplicate status before linking transactions.')
    if kind == 'transfer':
        if source['amount'] >= 0 or dest['amount'] <= 0 or source['amount'] + dest['amount'] != 0 or source['account_id'] == dest['account_id']:
            raise ValidationError('Transfers need equal opposite amounts on different accounts. Select the outgoing entry first.')
        for tx in (source, dest):
            if db.execute('SELECT 1 FROM links WHERE from_id=? OR to_id=?', (tx['id'], tx['id'])).fetchone():
                raise ValidationError('Remove existing links before pairing this transfer.')
        out_account, in_account = get_one(db, 'accounts', source['account_id']), get_one(db, 'accounts', dest['account_id'])
        out_type = in_type = 'transfer'
        if out_account['kind'] not in {'savings', 'investment', 'credit'} and in_account['kind'] in {'savings', 'investment'}:
            out_type = 'savings_contribution'
        elif out_account['kind'] in {'savings', 'investment'} and in_account['kind'] not in {'savings', 'investment', 'credit'}:
            in_type = 'savings_withdrawal'
        db.execute('UPDATE transactions SET type=?,reviewed=1 WHERE id=?', (out_type, source['id']))
        db.execute('UPDATE transactions SET type=?,reviewed=1 WHERE id=?', (in_type, dest['id']))
        db.execute('DELETE FROM allocations WHERE transaction_id IN (?,?)', (source['id'], dest['id']))
        amount = abs(source['amount'])
    else:
        if source['amount'] <= 0 or dest['type'] != 'expense' or dest['amount'] >= 0:
            raise ValidationError('Link an incoming reimbursement/refund to an outgoing purchase.')
        if source['type'] not in {'income', 'refund', 'reimbursement'}:
            raise ValidationError('Change the incoming entry to Refund or Reimbursement before linking it.')
        used = db.execute('SELECT coalesce(sum(amount),0) FROM links WHERE from_id=?', (source['id'],)).fetchone()[0]
        covered = db.execute('SELECT coalesce(sum(amount),0) FROM links WHERE to_id=? AND kind IN ("refund","reimbursement")', (dest['id'],)).fetchone()[0]
        amount = cents(body.get('amount'))
        if amount <= 0 or amount > source['amount'] - used or amount > abs(dest['amount']) - covered:
            raise ValidationError('The linked amount must fit both the unused receipt and the remaining purchase cost.')
        db.execute('UPDATE transactions SET type=?,reviewed=1 WHERE id=?', (kind, source['id']))
    link_id = ident()
    try:
        db.execute('INSERT INTO links VALUES (?,?,?,?,?)', (link_id, kind, source['id'], dest['id'], amount))
    except sqlite3.IntegrityError:
        raise ValidationError('These transactions are already linked.')
    if kind=='reimbursement':
        db.execute('UPDATE transactions SET reimbursement_closed_balance=NULL WHERE id=?',(source['id'],))
    return {'id': link_id}


def delete_link(db,link_id):
    link=get_one(db,'links',link_id)
    db.execute('DELETE FROM links WHERE id=?',(link_id,))
    if link['kind']=='reimbursement':
        db.execute('UPDATE transactions SET reimbursement_closed_balance=NULL WHERE id=?',(link['from_id'],))
    return {'ok':True}


def set_reimbursement_status(db,body):
    receipt=reimbursement_receipt(db,body.get('receipt_id'))
    closed=body.get('closed')
    if not isinstance(closed,bool) or receipt['type']!='reimbursement':
        raise ValidationError('Choose whether this reimbursement is complete.')
    if closed:
        if receipt['used']<=0:
            raise ValidationError('Link at least one expense before marking this reimbursement complete.')
        expected=body.get('expected_remaining')
        if type(expected) is not int or expected!=receipt['available']:
            raise ValidationError('The remaining amount changed. Refresh and review the difference before marking complete.')
    if closed:
        changed=db.execute('''UPDATE transactions SET reimbursement_closed_balance=?,reimbursement_in_progress=0,reviewed=1 WHERE id=?
                              AND amount-(SELECT coalesce(sum(amount),0) FROM links WHERE from_id=?)=?''',
                           (receipt['available'],receipt['id'],receipt['id'],receipt['available'])).rowcount
        if not changed:
            raise ValidationError('The remaining amount changed. Refresh and review the difference before marking complete.')
    else:
        db.execute('UPDATE transactions SET reimbursement_closed_balance=NULL,reimbursement_in_progress=1 WHERE id=?',(receipt['id'],))
    return {'ok':True,'closed':closed,'remaining':receipt['available'],'allocated':receipt['used']}


def reimbursement_receipt(db, receipt_id):
    tx = next((tx for tx in tx_list(db) if tx['id']==receipt_id),None)
    if not tx:
        raise ValidationError('This incoming payment no longer exists.')
    if tx['amount']<=0 or tx['type'] not in {'income','refund','reimbursement'} or tx['duplicate_state'] in {'pending','excluded'}:
        raise ValidationError('Choose a kept incoming payment, refund, or reimbursement.')
    if any(link['kind']!='reimbursement' for link in tx['links']):
        raise ValidationError('This payment already has other links. Manage those before matching reimbursements.')
    tx['used'] = sum(link['amount'] for link in tx['links'])
    tx['available'] = tx['amount']-tx['used']
    return tx


def reimbursement_subset(candidates, target, max_items=8, excluded=frozenset(), prefer_recent=False):
    """Exact cents, distinct expenses, all candidates; checkpointed bitsets bound memory."""
    rows=[]
    seen=set()
    for row in candidates:
        if row['id'] not in seen and row['id'] not in excluded and 0<row['remaining']<=target:
            rows.append(row)
            seen.add(row['id'])
    if not rows or target<=0:
        return None
    divisor=0
    for row in rows:
        divisor=gcd(divisor,row['remaining'])
    if target%divisor:
        return None
    goal=target//divisor
    # Large payments still get single, pair and whole-group matches without a giant bitset.
    if goal>1000000:
        exact=next((row for row in rows if row['remaining']==target),None)
        if exact:
            return [exact]
        amounts={}
        for row in rows:
            other=amounts.get(target-row['remaining'])
            if other:
                return [other,row]
            amounts.setdefault(row['remaining'],row)
        return None
    limit=min(max_items,len(rows))
    mask=(1<<(goal+1))-1
    def advance(levels,row):
        value=row['remaining']//divisor
        result=levels.copy()
        for count in range(1,len(levels)):
            result[count]|=(levels[count-1]<<value)&mask
        return result
    levels=[1]+[0]*limit
    checkpoints=[levels]
    for index,row in enumerate(rows,1):
        levels=advance(levels,row)
        if index%32==0:
            checkpoints.append(levels)
        if prefer_recent and any((value>>goal)&1 for value in levels[1:]):
            rows=rows[:index]
            break
    count=next((count for count in range(1,limit+1) if (levels[count]>>goal)&1),None)
    if count is None:
        return None
    chosen=[]
    # Rebuild at most 32 prefix states at a time instead of keeping one per expense.
    for block in range((len(rows)-1)//32,-1,-1):
        before=checkpoints[block]
        if (before[count]>>goal)&1:
            continue
        start=block*32
        chunk=rows[start:start+32]
        prefixes=[before[:count+1]]
        for row in chunk:
            prefixes.append(advance(prefixes[-1],row))
        for index in range(len(chunk)-1,-1,-1):
            if (prefixes[index][count]>>goal)&1:
                continue
            row=chunk[index]
            chosen.append(row)
            goal-=row['remaining']//divisor
            count-=1
            if count==0:
                return list(reversed(chosen))
    return None


def reimbursement_merchant(merchant):
    """Merchant identity for matching, independent of spending categorization rules."""
    name=re.sub(r'^(?:aplpay\s+|apple pay\s+|paypal\s*\*\s*|tst\s*\*\s*|sq\s*\*\s*)','',merchant.strip(),flags=re.I)
    name=norm(name.split('*',1)[0])
    if re.fullmatch(r'(?:amazon(?: com)?|amazon (?:mktpl?|reta|marketplace)(?: us)?|amzn mktpl?(?: us)?)',name):
        return 'amazon','Amazon'
    if not name or name in {'paypal','sq','tst','aplpay'}:
        return None,None
    return name,name.title()


def reimbursement_suggestions(candidates, target, receipt_date=None, anchors=()):
    """Rank explicit reimbursement context first; amount-only matches remain unverified."""
    suggestions, seen = [], set()
    def add(rows, reason, evidence):
        key=tuple(sorted(row['id'] for row in rows))
        if not rows or key in seen or len(suggestions)>=6 or len(key)!=len(set(key)):
            return False
        if sum(row['remaining'] for row in rows)!=target:
            return False
        seen.add(key)
        dates=sorted(row['date'] for row in rows if row.get('date'))
        suggestions.append({'reason':reason,'evidence':evidence,'total':target,
            'date_from':dates[0] if dates else None,'date_to':dates[-1] if dates else None,
            'late_charges':sum(bool(row.get('days_after_payment',0)>0) for row in rows),
            'allocations':[{'transaction_id':row['id'],'amount':row['remaining']} for row in rows]})
        return True
    if target<=0:
        return suggestions
    def combinations(pool,reason,evidence,alternatives=False,prefer_recent=False):
        if prefer_recent and receipt_date:
            def proximity(row):
                before=(dt.date.fromisoformat(receipt_date)-dt.date.fromisoformat(row['date'])).days
                # Later charges are possible, but less persuasive than already-posted costs.
                return (before if before>=0 else -before*2,row['id'])
            pool=sorted(pool,key=proximity)
        first=reimbursement_subset(pool,target,prefer_recent=prefer_recent)
        if not first:
            return
        add(first,reason,evidence)
        if alternatives:
            # Excluding each member produces distinct alternatives without truncating the ledger.
            for row in first:
                if len(suggestions)>=6:
                    break
                match=reimbursement_subset(pool,target,excluded={row['id']},prefer_recent=prefer_recent)
                if match:
                    add(match,reason,evidence)
    if anchors:
        merchants={reimbursement_merchant(row['merchant'])[0] for row in anchors}
        merchants.discard(None)
        nearby=[]
        for row in candidates:
            before=(dt.date.fromisoformat(receipt_date)-dt.date.fromisoformat(row['date'])).days if receipt_date else 0
            if -14<=before<=60 and reimbursement_merchant(row['merchant'])[0] in merchants:
                nearby.append(row)
        combinations(nearby,'Same merchant as your selected expenses · verify purpose','merchant',prefer_recent=True)
        groups={group for row in anchors for group in row.get('group_ids',[])}
        tags={tag for row in anchors for tag in row.get('tags',[])}
        for values,field,reason,evidence in [(groups,'group_ids','Same group as your selected expenses · verify purpose','group'),
                                              (tags,'tags','Same tag as your selected expenses · verify purpose','tag')]:
            for value in sorted(values):
                combinations([row for row in candidates if value in row.get(field,[])],reason,evidence,prefer_recent=True)
    marked=[row for row in candidates if row['expected_reimbursement']]
    for row in marked:
        if row['remaining']==target:add([row],'Exact amount · marked reimbursable','marked')
    combinations(marked,'Marked reimbursable expenses add up','marked',True)
    by_group,by_tag=defaultdict(list),defaultdict(list)
    for row in candidates:
        for group_id in row['group_ids']:
            by_group[group_id].append(row)
        for tag in row.get('tags',[]):
            by_tag[tag].append(row)
    for rows in by_group.values():
        add(rows,'Expenses in the same trip / group add up','group')
        if len(suggestions)<6:
            combinations(rows,'Expenses in the same trip / group add up','group')
    for tag,rows in by_tag.items():
        if len(suggestions)<6:
            combinations(rows,'Expenses tagged “%s” add up'%tag,'tag')
    # A small batch close to the payment is more useful than a large merchant-only
    # coincidence or a pair of unrelated expenses from many months earlier.
    if receipt_date:
        nearby=[]
        for row in candidates:
            if row.get('date'):
                before=(dt.date.fromisoformat(receipt_date)-dt.date.fromisoformat(row['date'])).days
                if -14<=before<=30:
                    nearby.append(row)
        amounts=defaultdict(list)
        for row in nearby:
            if row['remaining']==target:
                add([row],'Exact amount · nearby expense · verify purpose','amount_only')
            for other in amounts[target-row['remaining']]:
                add([other,row],'Two nearby expenses add up · verify purpose','amount_only')
            amounts[row['remaining']].append(row)
    # Orders can settle as several charges with different bank reference suffixes.
    # Search nearby charges from one merchant before unrelated amount-only combinations.
    by_merchant=defaultdict(list)
    merchant_names={}
    for row in candidates:
        key,label=reimbursement_merchant(row.get('merchant',''))
        if not key:
            continue
        if receipt_date and row.get('date'):
            days=(dt.date.fromisoformat(receipt_date)-dt.date.fromisoformat(row['date'])).days
            if not -14<=days<=60:
                continue
        by_merchant[key].append(row)
        merchant_names[key]=label
    for key,rows in by_merchant.items():
        if len(rows)<2 or len(suggestions)>=6:
            continue
        by_account=defaultdict(list)
        for row in rows:
            by_account[row.get('account_name','')].append(row)
        for account_rows in by_account.values():
            if len(suggestions)<6:
                combinations(account_rows,'Same merchant (%s) · nearby charges add up'%merchant_names[key],'merchant',prefer_recent=True)
        if len(by_account)>1 and len(suggestions)<6:
            combinations(rows,'Same merchant (%s) · nearby charges add up across accounts'%merchant_names[key],'merchant',prefer_recent=True)
    for row in candidates:
        if row['remaining']==target:add([row],'Exact amount only · unverified','amount_only')
    if len(suggestions)<6:
        combinations(candidates,'Amounts add up only · check these belong together','amount_only',True)
    return suggestions


def reimbursement_type_matches(expenses, excluded, target, receipt_date, all_dates=False):
    """Surface one/two-row matches blocked by classification; never make them allocatable."""
    if target<=0:
        return []
    rows=expenses+excluded
    blocked={row['id'] for row in excluded}
    amounts=defaultdict(list)
    matches=[]
    seen=set()
    def add(choice):
        ids=tuple(sorted(row['id'] for row in choice))
        if ids in seen or not any(tx_id in blocked for tx_id in ids):
            return
        seen.add(ids)
        before=[(dt.date.fromisoformat(receipt_date)-dt.date.fromisoformat(row['date'])).days for row in choice]
        if not all_dates and not all(-14<=days<=30 for days in before):
            return
        distances=[abs(days) for days in before]
        matches.append({'total':target,'blocked_ids':[row['id'] for row in choice if row['id'] in blocked],
            'transactions':[{key:row[key] for key in ('id','merchant','date','remaining','original_type')} for row in choice],
            'distance':max(distances)})
    for row in rows:
        if row['remaining']==target:
            add([row])
        for other in amounts[target-row['remaining']]:
            add([other,row])
        amounts[row['remaining']].append(row)
    matches.sort(key=lambda item:(item['distance'],len(item['blocked_ids']),tuple(item['blocked_ids'])))
    return [{key:value for key,value in match.items() if key!='distance'} for match in matches[:3]]


def reimbursement_candidates(db, receipt_id, owner=None, all_dates=False, date_from=None, date_to=None, selected=None):
    receipt=reimbursement_receipt(db,receipt_id)
    date_from=date_value(date_from) if date_from else None
    date_to=date_value(date_to) if date_to else None
    if date_from and date_to and date_from>date_to:
        raise ValidationError('The start date must be on or before the end date.')
    custom_dates=bool(date_from or date_to)
    owner=valid_owner(owner or receipt['owner'],allow_all=True)
    linked={link['to_id'] for link in receipt['links']}
    earliest=(dt.date.fromisoformat(receipt['date'])-dt.timedelta(days=365)).isoformat()
    latest=(dt.date.fromisoformat(receipt['date'])+dt.timedelta(days=14)).isoformat()
    candidates,excluded=[],[]
    transactions=tx_list(db)
    selected=[] if selected is None else selected
    if not isinstance(selected,list) or len(selected)>100:
        raise ValidationError('Choose at most 100 fixed expenses.')
    fixed,anchors,seen=[],[],set()
    by_id={tx['id']:tx for tx in transactions}
    for item in selected:
        if not isinstance(item,dict) or not isinstance(item.get('transaction_id'),str):
            raise ValidationError('Choose valid fixed expenses.')
        tx_id=item['transaction_id']
        if tx_id in seen:
            raise ValidationError('Each fixed expense can be selected once.')
        seen.add(tx_id)
        amount=cents(item.get('amount'))
        tx=by_id.get(tx_id)
        if (not tx or tx_id in linked or tx['type']!='expense' or tx['amount']>=0 or
            tx['currency']!=receipt['currency'] or not owner_matches(tx,owner) or
            tx['duplicate_state'] in {'pending','excluded'} or
            any(link['kind']=='transfer' for link in tx['links']) or
            amount<=0 or amount>abs(tx['amount'])-tx['reimbursed']):
            raise ValidationError('A selected expense is no longer available for that amount. Check the selection and try again.')
        fixed.append({'transaction_id':tx_id,'amount':amount})
        anchors.append(tx)
    fixed_total=sum(item['amount'] for item in fixed)
    target=receipt['available']-fixed_total
    if target<0:
        raise ValidationError('Selected expenses exceed the unallocated reimbursement.')
    for tx in transactions:
        possible_type=(tx['type'] in {'transfer','savings_contribution','savings_withdrawal'} and not tx['reviewed'] and
                       not tx['links'] and tx['category_source'] not in {'you','rule'})
        if (tx['id'] in linked or (tx['type']!='expense' and not possible_type) or tx['amount']>=0 or tx['currency']!=receipt['currency'] or
            tx['duplicate_state'] in {'pending','excluded'} or not owner_matches(tx,owner) or
            any(link['kind']=='transfer' for link in tx['links'])):
            continue
        remaining=abs(tx['amount'])-tx['reimbursed']
        if remaining<=0:
            continue
        if custom_dates:
            # Order dates aren't in bank exports. Either bank date may locate a charge.
            if not any((not date_from or day>=date_from) and (not date_to or day<=date_to)
                       for day in {tx['date'],tx['transaction_date'] or tx['date']}):
                continue
        elif not all_dates and not earliest<=tx['date']<=latest:
            continue
        days_after=max(0,(dt.date.fromisoformat(tx['date'])-dt.date.fromisoformat(receipt['date'])).days)
        candidate={key:tx[key] for key in ('id','merchant','date','transaction_date','amount','account_name','owner','category_name','tags','group_ids','expected_reimbursement')} | {
                   'remaining':remaining,'days_after_payment':days_after,'original_type':tx['type']}
        (excluded if possible_type else candidates).append(candidate)
    candidates.sort(key=lambda tx:(not tx['expected_reimbursement'],abs((dt.date.fromisoformat(receipt['date'])-dt.date.fromisoformat(tx['date'])).days),tx['id']))
    suggestion_pool=[tx for tx in candidates if tx['id'] not in seen]
    excluded=[tx for tx in excluded if tx['id'] not in seen]
    return {'receipt':{key:receipt[key] for key in ('id','merchant','date','amount','account_name','owner','used','available')},
            'owner':owner,'all_dates':all_dates,'date_from':date_from,'date_to':date_to,'candidates':candidates,
            'suggestions':reimbursement_suggestions(suggestion_pool,target,receipt['date'],anchors),
            'fixed_allocations':fixed,'fixed_total':fixed_total,'suggestion_target':target,
            'classification_matches':reimbursement_type_matches(suggestion_pool,excluded,target,receipt['date'],all_dates or custom_dates),
            'existing':[dict(link,merchant=get_one(db,'transactions',link['to_id'])['merchant']) for link in receipt['links']],
            'suggestion_note':f"Search covers all {len(suggestion_pool)} eligible expenses, {'in your date range (purchase or posted date)' if custom_dates else 'across all dates' if all_dates else 'including charges posted up to 14 days after payment'}. Flags, groups, tags and nearby charges from the same merchant come first. General combinations use up to 8 remaining balances; amount-only matches are unverified. Partial amounts can be selected manually. Very large totals may have fewer combination results."}


def allocate_reimbursement(db, body):
    receipt=reimbursement_receipt(db,body.get('receipt_id'))
    mode=body.get('mode')
    if mode not in (None,'progress','complete'):
        raise ValidationError('Choose Save progress or Finish matching.')
    def result(linked,already_applied=False):
        used=db.execute('SELECT coalesce(sum(amount),0) FROM links WHERE from_id=?',(receipt['id'],)).fetchone()[0]
        remaining=receipt['amount']-used
        if mode=='complete':
            if remaining>0 and body.get('accept_difference') is not True:
                raise ValidationError('Accept the remaining difference before marking complete.')
            set_reimbursement_status(db,{'receipt_id':receipt['id'],'closed':True,'expected_remaining':body.get('expected_remaining')})
        elif mode=='progress' and not already_applied:
            db.execute('UPDATE transactions SET reimbursement_in_progress=1,reimbursement_closed_balance=NULL WHERE id=?',(receipt['id'],))
        return {'linked':linked,'already_applied':already_applied,'allocated':used,'remaining':remaining}

    allocations=body.get('allocations')
    if not isinstance(allocations,list) or not 1<=len(allocations)<=100:
        raise ValidationError('Select between 1 and 100 expenses.')
    checked,seen=[],set()
    for allocation in allocations:
        if not isinstance(allocation,dict):
            raise ValidationError('Invalid expense allocation.')
        tx_id=allocation.get('transaction_id')
        if not isinstance(tx_id,str) or tx_id in seen:
            raise ValidationError('Each expense can be selected once.')
        seen.add(tx_id)
        amount=cents(allocation.get('amount'))
        if amount<=0:
            raise ValidationError('Each allocation must be greater than zero.')
        checked.append((tx_id,amount))
    existing={link['to_id']:link['amount'] for link in receipt['links']}
    # A repeated submission of the same confirmed allocation is harmless.
    if all(existing.get(tx_id)==amount for tx_id,amount in checked):
        return result(0,True)
    total=sum(amount for tx_id,amount in checked)
    if total>receipt['available']:
        raise ValidationError('Selected amounts exceed the unallocated payment. Refresh or reduce the allocations.')
    for tx_id,amount in checked:
        tx=get_one(db,'transactions',tx_id)
        if tx_id in existing:
            raise ValidationError('An expense is already linked to this payment. Remove its existing link before changing its allocation.')
        if (tx['type']!='expense' or tx['amount']>=0 or tx['currency']!=receipt['currency'] or
            tx['duplicate_state'] in {'pending','excluded'}):
            raise ValidationError('Select kept outgoing purchases in the same currency.')
        links=[dict(link) for link in db.execute('SELECT * FROM links WHERE from_id=? OR to_id=?',(tx_id,tx_id))]
        covered=sum(link['amount'] for link in links if link['to_id']==tx_id and link['kind'] in {'refund','reimbursement'})
        if any(link['kind']=='transfer' for link in links) or amount>abs(tx['amount'])-covered:
            raise ValidationError('An expense has already been covered. Refresh the matches and check its remaining cost.')
    db.execute('SAVEPOINT reimbursement_batch')
    try:
        for tx_id,amount in checked:
            create_link(db,{'kind':'reimbursement','from_id':receipt['id'],'to_id':tx_id,'amount':str(Decimal(amount)/100)})
        report=result(len(checked))
        db.execute('RELEASE reimbursement_batch')
    except Exception:
        db.execute('ROLLBACK TO reimbursement_batch')
        db.execute('RELEASE reimbursement_batch')
        raise
    return report


def reconcile_transfers(db, only_with=None):
    """Pair only mutually unique matches supported by bank/card evidence."""
    accounts = {r['id']: dict(r) for r in db.execute('SELECT * FROM accounts')}
    existing = {r[0] for r in db.execute('SELECT from_id FROM links UNION SELECT to_id FROM links')}
    rows = [dict(r) for r in db.execute("SELECT * FROM transactions WHERE duplicate_state NOT IN ('pending','excluded') AND type IN ('transfer','savings_contribution','savings_withdrawal')")
            if r['id'] not in existing]
    outgoing = [r for r in rows if r['amount'] < 0]
    incoming = [r for r in rows if r['amount'] > 0]
    edges = []
    for source in outgoing:
        source_account = accounts[source['account_id']]
        for dest in incoming:
            if source['account_id'] == dest['account_id'] or source['amount'] + dest['amount'] != 0 or source['currency'] != dest['currency']:
                continue
            days = abs((dt.date.fromisoformat(source['date']) - dt.date.fromisoformat(dest['date'])).days)
            if days > 7:
                continue
            dest_account = accounts[dest['account_id']]
            masked_source = re.findall(r'X{2,}(\d{4})\b', source['description'], re.I)
            masked_dest = re.findall(r'X{2,}(\d{4})\b', dest['description'], re.I)
            score = 0
            if dest_account['last_four'] and dest_account['last_four'] in masked_source:
                score += 10
            if source_account['last_four'] and source_account['last_four'] in masked_dest:
                score += 10
            source_text = norm(source['description'])
            if dest_account['kind'] == 'credit' and source_account['kind'] in {'checking', 'savings'}:
                provider = dest_account['provider']
                if any(word in source_text for word in {'amex': ['amex'], 'chase': ['chase'], 'apple': ['applecard'], 'capitalone': ['capital one']}.get(provider, [])):
                    score += 5
            if score:
                edges.append((source['id'], dest['id'], score, days))
    best_out, best_in = {}, {}
    for source_id, dest_id, score, days in edges:
        rank = (score, -days)
        for key, value, store in ((source_id, dest_id, best_out), (dest_id, source_id, best_in)):
            if key not in store or rank > store[key][0]:
                store[key] = (rank, [value])
            elif rank == store[key][0]:
                store[key][1].append(value)
    paired = []
    for source_id, (rank, dests) in best_out.items():
        if len(dests) == 1:
            dest_id = dests[0]
            if only_with is not None and source_id not in only_with and dest_id not in only_with:
                continue
            if len(best_in[dest_id][1]) == 1 and best_in[dest_id][1][0] == source_id:
                result = create_link(db, {'kind': 'transfer', 'from_id': source_id, 'to_id': dest_id})
                paired.append(result['id'])
    return {'paired': len(paired), 'link_ids': paired, 'ambiguous': sum(len(v[1]) > 1 for v in best_out.values())}


def bootstrap(db, month, demo=False, owner='all'):
    valid_owner(owner, allow_all=True)
    transactions = tx_list(db)
    active_by_id = {t['id']:t for t in transactions if t['duplicate_state'] not in {'pending','excluded'}}
    savings_by_tx = defaultdict(list)
    for part in savings_activity_parts(list(active_by_id.values()), active_by_id):
        savings_by_tx[part['transaction_id']].append(part)
    for tx in transactions:
        tx['spending_parts'] = expense_parts(tx)
        tx['savings_parts'] = savings_by_tx[tx['id']]
    bridge = None if demo else simplefin_status(db)
    latest_sync = {link['account_id']: link['last_synced_at'] for link in bridge['links'].values()
                   if link.get('last_synced_at')} if bridge else {}
    accounts = []
    for row in db.execute('''
        SELECT a.*, i.last_imported_at FROM accounts a
        LEFT JOIN (SELECT account_id, MAX(imported_at) last_imported_at FROM imports GROUP BY account_id) i
        ON i.account_id=a.id ORDER BY a.created_at
    '''):
        account = dict(row)
        last_import = account.pop('last_imported_at')
        last_sync = latest_sync.get(account['id'])
        account['last_updated_at'] = max(filter(None, (last_import, last_sync)), default=None)
        account['transaction_count'] = sum(t['account_id'] == account['id'] and t['duplicate_state'] not in {'excluded', 'pending'} for t in transactions)
        accounts.append(account)
    groups = []
    for row in db.execute('SELECT * FROM groups ORDER BY name'):
        group = dict(row)
        entries = [t for t in transactions if owner_matches(t, owner) and group['id'] in t['group_ids'] and t['duplicate_state'] not in {'excluded', 'pending'}]
        expenses = [t for t in entries if t['type'] == 'expense']
        group['gross'] = sum(-t['amount'] for t in expenses)
        group['reimbursed'] = sum(t['reimbursed'] for t in expenses)
        group['net'] = group['gross'] - group['reimbursed']
        group['count'] = len(expenses)
        group['dates'] = sorted(t['date'] for t in expenses)
        groups.append(group)
    return {'version': APP_VERSION, 'csrf': CSRF, 'demo': demo, 'accounts': accounts,
            'simplefin': bridge,
            'income_sources':INCOME_SOURCES,'income_frequencies':INCOME_FREQUENCIES,
            'people': json.loads(db.execute('SELECT value FROM settings WHERE key="people"').fetchone()[0]),
            'owner_counts': {key: sum(t['owner'] == key and t['duplicate_state'] not in {'excluded', 'pending'} for t in transactions) for key in OWNERS},
            'categories': [dict(r) for r in db.execute('SELECT id,name,bucket,color FROM categories ORDER BY bucket,name')],
            'groups': groups, 'transactions': transactions, 'summary': summary(db, month, owner),
            'rules': [dict(r) for r in db.execute('SELECT r.*,c.name category_name,a.name account_name FROM rules r LEFT JOIN categories c ON c.id=r.category_id LEFT JOIN accounts a ON a.id=r.account_id ORDER BY r.created_at DESC')],
            'imports': [dict(r) for r in db.execute('SELECT i.id,i.filename,i.provider,i.imported_at,i.added,i.skipped,i.pending,i.errors,a.name account_name FROM imports i JOIN accounts a ON a.id=i.account_id ORDER BY imported_at DESC')],
            'review_count': sum(bool(t['review_reason']) and owner_matches(t, owner) for t in transactions),
            'attention_count': sum(needs_attention(t) and owner_matches(t, owner) for t in transactions)}


def seed_demo(db):
    if db.execute('SELECT 1 FROM accounts').fetchone():
        return
    accounts = [('demo-apple', 'Apple Card', 'apple', 'credit'), ('demo-capital', 'Capital One', 'capitalone', 'credit'),
                ('demo-checking', 'Everyday checking', 'generic', 'checking'), ('demo-savings', 'High-yield savings', 'generic', 'savings')]
    for account in accounts:
        db.execute('INSERT INTO accounts (id,name,provider,kind,created_at) VALUES (?,?,?,?,?)', (*account, now()))
    db.execute('INSERT INTO groups VALUES (?,?,?,?)', ('demo-trip', 'A weekend in Hudson', 'Train tickets, a little cabin, and a few good meals. All the pieces of a trip, together.', '#8278a2'))
    db.execute('INSERT INTO groups VALUES (?,?,?,?)', ('demo-home', 'Making a home', 'The small things that make this place ours.', '#b99053'))
    today = dt.date.today()
    base = today.year * 12 + today.month - 1
    for offset in range(5, -1, -1):
        index = base - offset
        month = '%04d-%02d' % (index // 12, index % 12 + 1)
        items = [
            ('Payroll · Acme Studio', 620000, 'income', None, 'demo-checking', 1),
            ('Monthly rent', -165000, 'expense', 'housing', 'demo-checking', 2),
            ('Whole Foods Market', -12483, 'expense', 'groceries', 'demo-apple', 3),
            ('Verizon Wireless', -8500, 'expense', 'utilities', 'demo-capital', 4),
            ('Sweetgreen', -1875, 'expense', 'dining-coffee', 'demo-apple', 5),
            ('Spotify Premium', -1199, 'expense', 'subscriptions', 'demo-capital', 6),
            ('Trader Joe’s', -8762, 'expense', 'groceries', 'demo-apple', 7),
            ('Coffee Project', -650, 'expense', 'dining-coffee', 'demo-apple', 8),
            ('MTA Metro Transit', -3400, 'expense', 'transport', 'demo-apple', 9),
            ('State Farm', -13200, 'expense', 'insurance', 'demo-checking', 10),
            ('Con Edison', -11436, 'expense', 'utilities', 'demo-checking', 11),
            ('Uniqlo', -8990, 'expense', 'shopping', 'demo-capital', 12),
            ('Savings transfer', -150000 + offset * 5000, 'savings_contribution', None, 'demo-checking', 13),
            ('Savings transfer', 150000 - offset * 5000, 'transfer', None, 'demo-savings', 13),
            ('Amtrak · Hudson', -9600, 'expense', 'travel', 'demo-apple', 14),
            ('Airbnb · Hudson cabin', -42800, 'expense', 'travel', 'demo-capital', 15),
            ('Swoon Kitchenbar', -8420, 'expense', 'dining-coffee', 'demo-apple', 16),
            ('Whole Foods Market', -10328, 'expense', 'groceries', 'demo-apple', 17),
            ('Netflix', -1799, 'expense', 'subscriptions', 'demo-capital', 18),
            ('CVS Pharmacy', -2480, 'expense', 'health', 'demo-apple', 19),
            ('IKEA · Reading lamp', -6900, 'expense', 'shopping', 'demo-capital', 20),
            ('Employer travel reimbursement', 9600, 'reimbursement', None, 'demo-checking', 21),
            ('ONLINE PAYMENT THANK YOU', 45000, 'transfer', None, 'demo-apple', 21),
            ('Credit card payment', -45000, 'transfer', None, 'demo-checking', 21),
        ]
        made = []
        for n, (merchant, amount, kind, category, account, day) in enumerate(items):
            if offset:
                amount = int(amount * (1 + (offset % 3 - 1) * .045)) if kind == 'expense' else amount
            tx_id = ident()
            date = month + '-%02d' % day
            reviewed = int(not (offset == 0 and n in {6, 10, 19}))
            db.execute('''INSERT INTO transactions (id,account_id,date,transaction_date,description,merchant,amount,type,category_id,
               reviewed,category_source,fingerprint,created_at,tags,expected_reimbursement) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
               (tx_id, account, date, date, merchant, merchant, amount, kind, category, reviewed, 'suggestion', ident(), now(),
                json.dumps(['weekend'] if n in {14, 15, 16} else []), int(n == 14)))
            made.append(tx_id)
            if n in {14, 15, 16}:
                db.execute('INSERT INTO transaction_groups VALUES (?,?)', (tx_id, 'demo-trip'))
            if n == 20:
                db.execute('INSERT INTO transaction_groups VALUES (?,?)', (tx_id, 'demo-home'))
        db.execute('INSERT INTO links VALUES (?,?,?,?,?)', (ident(), 'reimbursement', made[21], made[14], 9600))
        db.execute('INSERT INTO links VALUES (?,?,?,?,?)', (ident(), 'transfer', made[12], made[13], abs(items[12][1])))
        db.execute('INSERT INTO links VALUES (?,?,?,?,?)', (ident(), 'transfer', made[23], made[22], 45000))
    db.commit()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Do not log request URLs or financial data.
        if args and str(args[0]).startswith('GET /api'):
            return

    def send(self, data, status=200, content_type='application/json; charset=utf-8', filename=None):
        if isinstance(data, (dict, list)):
            data = json.dumps(data).encode()
        elif isinstance(data, str):
            data = data.encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if filename:
            self.send_header('Content-Disposition', 'attachment; filename="%s"' % filename)
        self.end_headers()
        self.wfile.write(data)

    def handle_request(self):
        path = urlparse(self.path)
        host = self.headers.get('Host', '')
        allowed_hosts = {'127.0.0.1:%s' % self.server.server_port, 'localhost:%s' % self.server.server_port}
        if host not in allowed_hosts:
            return self.send({'error': 'Use the local app address.'}, 403)
        query = parse_qs(path.query)
        demo = query.get('demo', ['0'])[0] == '1'
        if not path.path.startswith('/api/'):
            if self.command != 'GET':
                return self.send({'error': 'Method not allowed.'}, 405)
            files = {'/': 'index.html', '/app.js': 'app.js', '/transaction-flows.js': 'transaction-flows.js', '/reimbursement-matcher.js':'reimbursement-matcher.js', '/navigation.js':'navigation.js', '/table-selection.js':'table-selection.js', '/breakdown.js':'breakdown.js', '/styles.css': 'styles.css', '/favicon.svg': 'favicon.svg'}
            if path.path not in files:
                return self.send({'error': 'Not found.'}, 404)
            file = ROOT / 'web' / files[path.path]
            return self.send(file.read_bytes(), content_type=mimetypes.guess_type(str(file))[0] or 'text/plain')
        origin = self.headers.get('Origin')
        if origin and origin not in {'http://' + h for h in allowed_hosts}:
            return self.send({'error': 'Requests must come from the local app.'}, 403)
        body = {}
        if self.command in {'POST', 'PATCH', 'DELETE'}:
            if self.headers.get('X-CSRF-Token') != CSRF:
                return self.send({'error': 'Refresh the app and try again.'}, 403)
            length = int(self.headers.get('Content-Length', '0'))
            if length > MAX_BODY or length < 0:
                return self.send({'error': 'Files must be smaller than 12 MB.'}, 413)
            if self.headers.get_content_type() != 'application/json':
                raise ValidationError('Send JSON requests.')
            body = json.loads(self.rfile.read(length) or '{}')
            if not isinstance(body, dict):
                raise ValidationError('Expected an object.')
        with LOCK:
            db = db_connect(demo)
            try:
                initialize(db)
                if demo:
                    seed_demo(db)
                method, endpoint = self.command, path.path
                if method == 'GET' and endpoint == '/api/bootstrap':
                    return self.send(bootstrap(db, query.get('month', [dt.date.today().strftime('%Y-%m')])[0], demo, query.get('owner', ['all'])[0]))
                if method == 'GET' and endpoint == '/api/patterns':
                    return self.send(spending_patterns(db, query.get('months', ['6'])[0],
                                     query.get('owner', ['all'])[0], query.get('end', [None])[0]))
                if method == 'GET' and endpoint == '/api/reimbursements/candidates':
                    all_dates=query.get('all_dates',['0'])[0]
                    if all_dates not in {'0','1'}:
                        raise ValidationError('Choose whether to include all dates.')
                    return self.send(reimbursement_candidates(db,query.get('receipt_id',[None])[0],query.get('owner',[None])[0],all_dates=='1',
                                     query.get('date_from',[None])[0],query.get('date_to',[None])[0]))
                if method == 'GET' and endpoint == '/api/backup':
                    with tempfile.TemporaryDirectory() as directory:
                        snapshot = Path(directory) / 'budget.sqlite3'
                        backup_db = sqlite3.connect(str(snapshot))
                        db.backup(backup_db)
                        backup_db.close()
                        buffer = io.BytesIO()
                        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
                            archive.write(snapshot, 'budget.sqlite3')
                            for record in db.execute('SELECT DISTINCT raw_path FROM imports'):
                                raw = Path(record[0])
                                if raw.is_file():
                                    archive.write(raw, 'raw/' + raw.name)
                            archive.writestr('RESTORE.txt', 'Stop the app. Keep a copy of your current data folder. Extract budget.sqlite3 and raw/ into the app data folder. Restart the app. Raw filenames are content hashes. Paths to raw files are repaired automatically when you start the app.\n')
                        return self.send(buffer.getvalue(), content_type='application/zip',
                                         filename=f'{APP_SLUG}-backup-{dt.date.today()}.zip')
                if method == 'GET' and endpoint == '/api/export':
                    output = io.StringIO()
                    writer = csv.writer(output)
                    writer.writerow(['ID', 'Date', 'Account', 'Merchant', 'Description', 'Amount', 'Currency', 'Type', 'Category', 'Bucket', 'Tags', 'Groups', 'Note', 'Duplicate status', 'Owner','Income source','Income timing'])
                    export_owner = valid_owner(query.get('owner', ['all'])[0], allow_all=True)
                    names = {r['id']: r['name'] for r in db.execute('SELECT id,name FROM groups')}
                    def safe(value):
                        s = str(value or '')
                        return "'" + s if s.lstrip().startswith(('=', '+', '-', '@')) else s
                    for t in tx_list(db):
                        if not owner_matches(t, export_owner):
                            continue
                        writer.writerow([t['id'], t['date'], safe(t['account_name']), safe(t['merchant']), safe(t['description']),
                           '%.2f' % (t['amount'] / 100), 'USD', t['type'], safe(t['category_name']), t['bucket'],
                           safe(', '.join(t['tags'])), safe(', '.join(names[g] for g in t['group_ids'])), safe(t['note']), t['duplicate_state'], t['owner'],
                           INCOME_SOURCES[t['income_source']] if t['type']=='income' else '',INCOME_FREQUENCIES[t['income_frequency']] if t['type']=='income' else ''])
                    return self.send(output.getvalue(), content_type='text/csv; charset=utf-8',
                                     filename=f'{APP_SLUG}-transactions.csv')
                result = None
                if method == 'POST' and endpoint.startswith('/api/simplefin/'):
                    if demo:
                        raise ValidationError('Switch to your own workspace to use SimpleFIN.')
                    if endpoint == '/api/simplefin/connect':
                        simplefin.connect(required_text(body.get('token'), 'SimpleFIN setup token', 4096), DATA)
                        result = simplefin_status(db)
                    elif endpoint == '/api/simplefin/discover':
                        result = discover_simplefin(db)
                    elif endpoint == '/api/simplefin/sync':
                        result = sync_simplefin(db, body.get('accounts', {}))
                elif method == 'POST' and endpoint == '/api/accounts':
                    name = required_text(body.get('name'), 'Account name')
                    provider = body.get('provider', 'generic')
                    if provider not in CSV_PROVIDERS or body.get('kind', 'credit') not in KINDS:
                        raise ValidationError('Choose a valid account type and CSV format.')
                    if provider == 'capitalone_bank' and body.get('kind', 'credit') not in {'checking', 'savings'}:
                        raise ValidationError('Capital One checking/savings CSVs need a Checking or Savings account.')
                    record_id = ident()
                    owner = valid_owner(body.get('owner', 'me'))
                    suffix = body.get('last_four', '')
                    if not isinstance(suffix, str) or (suffix and not re.fullmatch(r'\d{4}', suffix)):
                        raise ValidationError('Last four must be four digits or blank.')
                    db.execute('INSERT INTO accounts (id,name,provider,kind,created_at,owner,last_four) VALUES (?,?,?,?,?,?,?)',
                               (record_id, name, provider, body.get('kind', 'credit'), now(), owner, suffix))
                    result = {'id': record_id}
                elif method == 'PATCH' and endpoint.startswith('/api/accounts/'):
                    account_id = endpoint.rsplit('/', 1)[-1]
                    get_one(db, 'accounts', account_id)
                    account_owner = valid_owner(body.get('owner'))
                    db.execute('UPDATE accounts SET owner=? WHERE id=?', (account_owner, account_id))
                    result = {'ok': True}
                elif method == 'POST' and endpoint == '/api/people':
                    people = {'me': required_text(body.get('me'), 'Your display name', 60),
                              'partner': required_text(body.get('partner'), 'Partner display name', 60), 'shared': 'Shared'}
                    db.execute('UPDATE settings SET value=? WHERE key="people"', (json.dumps(people),))
                    result = {'people': people}
                elif method == 'POST' and endpoint == '/api/import/preview':
                    result = preview_import(db, body)
                elif method == 'POST' and endpoint == '/api/import/commit':
                    result = commit_import(db, body, demo)
                elif method == 'PATCH' and endpoint.startswith('/api/transactions/'):
                    result = update_tx(db, endpoint.rsplit('/', 1)[-1], body)
                elif method == 'POST' and endpoint == '/api/transactions/bulk':
                    ids = body.get('ids', [])
                    if not isinstance(ids, list) or not ids or len(ids) > 1000:
                        raise ValidationError('Select between 1 and 1,000 transactions.')
                    changes = body.get('changes', {})
                    if not isinstance(changes, dict):
                        raise ValidationError('Invalid changes.')
                    for tx_id in ids:
                        update_tx(db, tx_id, changes)
                    result = {'updated': len(ids)}
                elif method == 'POST' and endpoint == '/api/links':
                    result = create_link(db, body)
                elif method == 'POST' and endpoint == '/api/reimbursements/status':
                    result=set_reimbursement_status(db,body)
                elif method == 'POST' and endpoint == '/api/reimbursements/suggest':
                    all_dates=body.get('all_dates',False)
                    if not isinstance(all_dates,bool):
                        raise ValidationError('Choose whether to include all dates.')
                    result=reimbursement_candidates(db,body.get('receipt_id'),body.get('owner'),all_dates,
                                                    body.get('date_from'),body.get('date_to'),body.get('selected'))
                elif method == 'POST' and endpoint == '/api/reimbursements/allocate':
                    result = allocate_reimbursement(db,body)
                elif method == 'POST' and endpoint == '/api/reconcile':
                    result = reconcile_transfers(db)
                elif method == 'DELETE' and endpoint.startswith('/api/links/'):
                    record_id = endpoint.rsplit('/', 1)[-1]
                    result=delete_link(db,record_id)
                elif method == 'POST' and endpoint == '/api/groups':
                    group_id = ident()
                    name = required_text(body.get('name'), 'Group name')
                    note = str(body.get('note', ''))[:5000]
                    db.execute('INSERT INTO groups VALUES (?,?,?,?)', (group_id, name, note, '#8278a2'))
                    result = {'id': group_id}
                elif method == 'POST' and endpoint == '/api/categories':
                    category_id = ident()
                    name = required_text(body.get('name'), 'Category name')
                    bucket = body.get('bucket')
                    if bucket not in {'needs', 'wants'}:
                        raise ValidationError('Spending categories belong to Needs or Wants. Savings uses contribution transactions.')
                    db.execute('INSERT INTO categories VALUES (?,?,?,?,?)', (category_id, name, bucket, '#8278a2' if bucket == 'wants' else '#548976', '[]'))
                    result = {'id': category_id}
                elif method == 'PATCH' and endpoint.startswith('/api/categories/'):
                    category_id = endpoint.rsplit('/', 1)[-1]
                    get_one(db, 'categories', category_id)
                    bucket = body.get('bucket')
                    if bucket not in {'needs', 'wants'}:
                        raise ValidationError('Choose Needs or Wants.')
                    db.execute('UPDATE categories SET bucket=? WHERE id=?', (bucket, category_id))
                    result = {'ok': True}
                elif method == 'POST' and endpoint == '/api/rules/preview':
                    result = preview_rule(db, body)
                elif method == 'POST' and endpoint == '/api/rules':
                    result = save_rule(db, body)
                elif method == 'PATCH' and endpoint.startswith('/api/rules/'):
                    result = save_rule(db, body, endpoint.rsplit('/',1)[-1])
                elif method == 'DELETE' and endpoint.startswith('/api/rules/'):
                    rule_id = endpoint.rsplit('/', 1)[-1]
                    get_one(db, 'rules', rule_id)
                    db.execute('DELETE FROM rules WHERE id=?', (rule_id,))
                    result = {'ok': True}
                elif method == 'POST' and endpoint == '/api/settings':
                    targets = body.get('targets', {})
                    if set(targets) != BUCKETS or any(type(v) is not int or not 0 <= v <= 100 for v in targets.values()) or sum(targets.values()) != 100:
                        raise ValidationError('Needs, Savings, and Wants must be whole percentages totaling 100%.')
                    db.execute('UPDATE settings SET value=? WHERE key="targets"', (json.dumps(targets),))
                    result = {'targets': targets}
                elif method == 'POST' and endpoint == '/api/monthly-inputs':
                    month = month_value(body.get('month'))
                    income = None if body.get('income') in (None, '') else cents(body['income'])
                    savings = None if body.get('savings') in (None, '') else cents(body['savings'])
                    if income is not None and income < 0:
                        raise ValidationError('Take-home income cannot be negative.')
                    input_owner = valid_owner(body.get('owner', 'all'), allow_all=True)
                    if input_owner == 'all':
                        db.execute('INSERT INTO monthly_inputs VALUES (?,?,?) ON CONFLICT(month) DO UPDATE SET income=excluded.income,savings=excluded.savings', (month, income, savings))
                    else:
                        db.execute('INSERT INTO scoped_monthly_inputs VALUES (?,?,?,?) ON CONFLICT(month,owner) DO UPDATE SET income=excluded.income,savings=excluded.savings', (month, input_owner, income, savings))
                    result = {'ok': True}
                if result is None:
                    return self.send({'error': 'Not found.'}, 404)
                db.commit()
                self.send(result)
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

    def dispatch(self):
        try:
            self.handle_request()
        except (ValidationError, json.JSONDecodeError, UnicodeDecodeError, ValueError, TypeError) as exc:
            self.send({'error': str(exc) or 'Invalid request.'}, 400)
        except sqlite3.IntegrityError:
            self.send({'error': 'That name is already in use, or a linked record is missing.'}, 409)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            print('Request failed: %s' % type(exc).__name__, file=sys.stderr)
            self.send({'error': 'Something went wrong. Your saved data is unchanged. Please try again.'}, 500)

    do_GET = dispatch
    do_POST = dispatch
    do_PATCH = dispatch
    do_DELETE = dispatch


def main():
    parser = argparse.ArgumentParser(description=f'Run {APP_NAME} locally. No packages or bank connections required.')
    parser.add_argument('--version', action='version', version=f'{APP_NAME} {APP_VERSION}')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--open', action='store_true', help='Open the app in your default browser')
    args = parser.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    with db_connect() as db:
        initialize(db)
        # Repair raw paths after moving the app or restoring a backup.
        for row in db.execute('SELECT id,raw_path FROM imports').fetchall():
            if not Path(row['raw_path']).exists():
                replacement = DATA / 'raw' / Path(row['raw_path']).name
                if replacement.is_file():
                    db.execute('UPDATE imports SET raw_path=? WHERE id=?', (str(replacement), row['id']))
    try:
        server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    except OSError as exc:
        print(f'Could not start {APP_NAME}: {exc}. Try --port 8766.', file=sys.stderr)
        sys.exit(1)
    print(f'{APP_NAME} {APP_VERSION} is running at http://127.0.0.1:{args.port}', flush=True)
    print('Your data stays in %s. Press Control-C to stop.' % DATA, flush=True)
    if args.open:
        import webbrowser
        webbrowser.open('http://127.0.0.1:%s' % args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f'\n{APP_NAME} stopped.')
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
