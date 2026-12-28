"""Run six n8n batches, then send the one pending handoff into two local test queues."""
import argparse
from contextlib import closing
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
QUEUE = HERE.parents[1] / 'idempotency' / 'resolution'
sys.path.insert(0, str(QUEUE))
import resolve

VERSION = '2.50.20'
FLOW = 'embleCorrection'
DIGEST = '2e0127c0d9ac5f9eda89a27370b72838c7ae907abef73b941b6415cf0f23b998'


def check(ok, problem):
    if not ok:
        raise ValueError(problem)


def workflow():
    source = (HERE / 'correction.json').read_bytes().replace(b'\r\n', b'\n')
    check(sha256(source).hexdigest() == DIGEST, 'Expected the original inactive export.')
    return dict(json.loads(source), id=FLOW)


def summary(raw, batch):
    """Keep only the supplied messages, branch decisions and pending work."""
    lines = raw.splitlines()
    first = next(i for i, line in enumerate(lines) if line.strip() == '{')
    result = json.JSONDecoder().raw_decode('\n'.join(lines[first:]))[0]
    check(result['status'] == 'success' and result['finished'] and result['mode'] == 'cli',
          'n8n did not complete')
    runs = result['data']['resultData']['runData']

    def rows(name, branch=0):
        if name not in runs and name in ('Facilities review', 'Other drafts'):
            return []
        event, = runs[name]
        check(event['executionStatus'] == 'success', name)
        return [r['json'] for r in event['data']['main'][branch]]

    check(rows('Choose batch') == [{'batch': batch}], 'Wrong selector')
    return dict(batch=batch, deliveries=rows('Separate messages'),
                by_id=rows('One per ID'), kept_id=rows('Unseen IDs'), seen_id=rows('Unseen IDs', 1),
                by_content=rows('One per version'), kept_content=rows('Unseen versions'),
                seen_content=rows('Unseen versions', 1), review=rows('Facilities review'),
                other=rows('Other drafts'))


def run(cli):
    path = shutil.which(cli)
    check(path, 'Supply the path to an installed n8n CLI.')
    cmd = [str(Path(path).absolute())]
    if sys.platform == 'darwin' and Path('/usr/bin/sandbox-exec').exists():
        cmd = ['/usr/bin/sandbox-exec', '-p', '(version 1)(allow default)(deny network*)'] + cmd
    flow = workflow()
    with TemporaryDirectory(prefix='emble-correction-') as tmp:
        folder = Path(tmp).resolve()
        env = dict(PATH=os.environ['PATH'], HOME=str(folder), TMPDIR=str(folder),
                   N8N_USER_FOLDER=str(folder), N8N_LISTEN_ADDRESS='127.0.0.1',
                   N8N_DIAGNOSTICS_ENABLED='false', N8N_VERSION_NOTIFICATIONS_ENABLED='false',
                   N8N_TEMPLATES_ENABLED='false', N8N_PERSONALIZATION_ENABLED='false',
                   N8N_COMMUNITY_PACKAGES_ENABLED='false', N8N_EXPRESSION_ENGINE='quickjs',
                   N8N_CODE_TASKS_BACKEND='sandbox', N8N_CODE_SANDBOX_URL='http://127.0.0.1:1',
                   N8N_CODE_SANDBOX_API_KEY='unused')

        def call(*args):
            return subprocess.run([*cmd, *args], env=env, cwd=folder, check=True,
                                  stdout=subprocess.PIPE, text=True, timeout=120).stdout

        check(call('--version').strip() == VERSION, 'Use n8n ' + VERSION)
        (folder / 'flow.json').write_text(json.dumps([flow]), encoding='utf-8')
        call('import:workflow', '--input=flow.json')
        records = []
        for number in range(1, 7):
            if number > 1:
                # Change the selector only in the disposable, stopped CLI instance.
                dbfile = folder / '.n8n' / 'database.sqlite'
                check(dbfile.is_file() and dbfile.resolve().is_relative_to(folder), 'Missing trial database')
                with closing(sqlite3.connect(dbfile)) as db, db:
                    nodes, = db.execute('SELECT nodes FROM workflow_entity WHERE id=? AND active=0',
                                        (FLOW,)).fetchone()
                    items = json.loads(nodes)
                    selector, = [n for n in items if n['name'] == 'Choose batch']
                    check(json.loads(selector['parameters']['jsonOutput']) == {'batch': number-1},
                          'Unexpected previous batch')
                    selector['parameters']['jsonOutput'] = json.dumps({'batch': number}, indent=2)
                    db.execute('UPDATE workflow_entity SET nodes=? WHERE id=?', (json.dumps(items), FLOW))
            records.append(summary(call('execute', '--id=' + FLOW, '--rawOutput'), number))
    return records


def verify(records):
    """Independently reconstruct both histories from the original experiment."""
    check(isinstance(records, list) and len(records) == 6, 'Expected all six runs.')
    first, _, other, changed = resolve.deliveries()
    south, north = first[1], changed[1]
    a = json.loads((HERE.parent / 'input.json').read_text(encoding='utf-8'))
    control = [south, other[1], other[1]]
    expected = [a, a, a[::-1], control, [south, north, north], [north]]
    past = {'id': set(), 'content': set()}
    for n, (record, batch) in enumerate(zip(records, expected), 1):
        check(record['batch'] == n and record['deliveries'] == batch, f'Input batch {n}')
        for mode in past:
            distinct = {}
            for row in batch:
                key = row['id'] if mode == 'id' else tuple(sorted(row.items()))
                distinct.setdefault(key, row)
            kept = [row for key, row in distinct.items() if key not in past[mode]]
            seen = [row for key, row in distinct.items() if key in past[mode]]
            check(record['by_' + mode] == list(distinct.values()) and
                  record['kept_' + mode] == kept and record['seen_' + mode] == seen,
                  f'Unexpected {mode} decision in batch {n}')
            past[mode].update(distinct)
        check(record['other'] == [r for r in record['kept_content'] if r != north],
              f'Check other drafts in batch {n}')
        check(isinstance(record['review'], list) and len(record['review']) == int(n == 5),
              f'Check review count in batch {n}')
    card, = records[4]['review']
    check(isinstance(card, dict), 'Missing correction')
    actual = [[str(value) if value is not None else '' for value in row]
              for row in resolve.experiment(card)]
    with (QUEUE / 'observations.csv').open(encoding='utf-8', newline='') as handle:
        check([list(resolve.COLUMNS)] + actual == list(csv.reader(handle)),
              'Queue results changed. Inspect saved versions.')
    return actual


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--n8n', metavar='PATH', help='Execute the local n8n CLI instead of reading the saved run.')
    args = parser.parse_args()
    records = run(args.n8n) if args.n8n else json.loads((HERE / 'batches.json').read_text(encoding='utf-8'))
    verify(records)
    if args.n8n:
        print(json.dumps(records, ensure_ascii=False, indent=2))
    else:
        print('Six stored batches match. The recorded review reproduced both SQLite histories (12 rows).')
