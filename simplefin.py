#!/usr/bin/env python3
"""Read-only SimpleFIN Bridge access for the local ledger."""
import base64
import datetime as dt
import getpass
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


BRIDGE_HOSTS = {'bridge.simplefin.org', 'beta-bridge.simplefin.org'}
CREDENTIAL = 'simplefin-access'


class SimpleFINError(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def bridge_url(value):
    try:
        url = urlsplit(value)
        if (url.scheme == 'https' and url.hostname in BRIDGE_HOSTS and url.port in (None, 443)
                and not url.query and not url.fragment):
            return url
    except ValueError:
        pass
    raise SimpleFINError('Use an HTTPS URL from SimpleFIN Bridge.')


def bridge_request(request, claim=False):
    request.add_header('User-Agent', 'Gregular-Ledger')
    try:
        with build_opener(NoRedirect()).open(request, timeout=25) as response:
            content = response.read(16 * 1024 * 1024 + 1)
    except HTTPError as error:
        if error.code == 403:
            message = ('SimpleFIN rejected the setup token. It may already have been claimed. Revoke it in Bridge if it was claimed unexpectedly, then generate a fresh token.'
                       if claim else 'SimpleFIN denied access. Check whether this connection was revoked in Bridge.')
        else:
            message = f'SimpleFIN returned HTTP {error.code}.'
        raise SimpleFINError(message) from None
    except (URLError, OSError):
        raise SimpleFINError('Could not reach SimpleFIN Bridge over HTTPS.') from None
    if len(content) > 16 * 1024 * 1024:
        raise SimpleFINError('SimpleFIN returned more data than Gregular Ledger can read in one request.')
    return content


def connect(token, directory):
    path = Path(directory) / CREDENTIAL
    if path.exists():
        raise SimpleFINError('A SimpleFIN connection is already saved.')
    try:
        decoded = base64.b64decode(''.join(token.split()), validate=True).decode('ascii')
    except (ValueError, UnicodeError):
        raise SimpleFINError('Invalid SimpleFIN setup token.') from None
    url = bridge_url(decoded)
    if url.username is not None or not re.fullmatch(r'/simplefin/claim/[A-Za-z0-9_-]+', url.path):
        raise SimpleFINError('Invalid SimpleFIN setup token.')
    response = bridge_request(Request(decoded, data=b'', method='POST'), claim=True)
    try:
        access = response.decode('ascii').strip()
    except UnicodeError:
        raise SimpleFINError('SimpleFIN did not return a valid access URL.') from None
    validate_access(access)
    # Write the claimed credential before making any account requests. Keep it
    # separate from the database, which can be exported or backed up in the app.
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(access + '\n')
            output.flush()
            os.fsync(output.fileno())
            os.link(temporary, path)
        finally:
            temporary.unlink()


def validate_access(value):
    url = bridge_url(value)
    if not url.username or not url.password or url.path.rstrip('/') != '/simplefin':
        raise SimpleFINError('SimpleFIN did not return a valid access URL.')
    return url


def fetch_accounts(directory, days=45, balances_only=False):
    try:
        url = validate_access((Path(directory) / CREDENTIAL).read_text().strip())
    except FileNotFoundError:
        raise SimpleFINError('Connect SimpleFIN first.') from None
    end = dt.datetime.now(dt.timezone.utc)
    params = {'version': 2}
    if balances_only:
        params['balances-only'] = 1
    else:
        params.update({'start-date': int((end - dt.timedelta(days=days)).timestamp()), 'end-date': int(end.timestamp())})
    address = urlunsplit(('https', url.hostname, url.path.rstrip('/') + '/accounts', urlencode(params), ''))
    credentials = f'{unquote(url.username)}:{unquote(url.password)}'
    auth = base64.b64encode(credentials.encode('utf-8')).decode('ascii')
    try:
        payload = json.loads(bridge_request(Request(address, headers={'Authorization': 'Basic ' + auth})))
    except (ValueError, UnicodeError):
        raise SimpleFINError('SimpleFIN did not return valid account data.') from None
    if not isinstance(payload, dict) or not isinstance(payload.get('accounts'), list):
        raise SimpleFINError('SimpleFIN did not return an account list.')
    return payload


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['connect']:
            directory = Path(os.environ.get('BUDGET_DATA_DIR', Path(__file__).resolve().parent / 'data'))
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            connect(getpass.getpass('SimpleFIN setup token: '), directory)
            print('SimpleFIN connection saved locally.')
        else:
            sys.exit('Usage: python3 simplefin.py connect')
    except SimpleFINError as error:
        sys.exit(str(error))
