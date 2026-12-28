"""Replay four synthetic deliveries against three local SQLite policies."""
import csv
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
CONTROL_SHA = '0cbfe3f4915bdfb954c833fad21648054d915846b87dfe5909b9000fd1ae9856'
POLICIES = ('always-insert', 'id-only', 'id-and-content')
# Keep the historical three-policy report reproducible. The approval exercise
# adds one option and explicitly includes the separate, downstream decision.
APPROVAL = 'id-content-and-decision'
COLUMNS = ('policy', 'step', 'delivery', 'request', 'response', 'receipt',
           'saved_orders', 'saved_reviews', 'original_intact')


def deliveries():
    data = (ROOT / 'fixtures' / 'control.json').read_bytes().replace(b'\r\n', b'\n')
    if sha256(data).hexdigest() != CONTROL_SHA:
        raise ValueError('Use the supplied, unmodified control.json.')
    first, second, copy = json.loads(data)
    if second != copy or first['id'] != 'F03' or second['id'] != 'F02':
        raise ValueError('Unexpected message order.')
    changed = dict(first, message=first['message'].replace('at South', 'at North'))
    # The approval and review decisions below are scripted after the original drafts.
    return [('lost-response', first, 'order'), ('retry', first, 'order'),
            ('new-message', second, 'review'), ('reused-id', changed, 'review')]


def encode(payload):
    return json.dumps(payload, sort_keys=True, ensure_ascii=False)


def deliver(path, policy, item, decision, lose_response=False):
    """Process one delivery and close the connection before returning anything."""
    if policy not in (*POLICIES, APPROVAL) or decision not in ('order', 'review'):
        raise ValueError('Unexpected policy or decision.')
    with closing(sqlite3.connect(path)) as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('''CREATE TABLE IF NOT EXISTS work (
            number INTEGER PRIMARY KEY, request_id TEXT, body TEXT, decision TEXT)''')
        saved = db.execute('SELECT number, body, decision FROM work WHERE request_id=? ORDER BY number LIMIT 1',
                           (item['id'],)).fetchone()
        if policy == 'always-insert' or saved is None:
            receipt = db.execute('INSERT INTO work(request_id,body,decision) VALUES(?,?,?)',
                                 (item['id'], encode(item), decision)).lastrowid
            response = 'created'
        elif ((policy in ('id-and-content', APPROVAL) and saved[1] != encode(item))
              or (policy == APPROVAL and saved[2] != decision)):
            response, receipt = 'conflict', None
        else:
            response, receipt = 'replayed', saved[0]
        db.commit()
    if lose_response:
        return 'lost', None
    return response, receipt


def inspect_saved(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute('SELECT number, request_id, body, decision FROM work ORDER BY number').fetchall()


def experiment():
    sequence = deliveries()
    original = encode(sequence[0][1])
    with TemporaryDirectory(dir=ROOT) as folder:
        for policy in POLICIES:
            path = Path(folder) / (policy + '.sqlite')
            for step, (label, item, decision) in enumerate(sequence, 1):
                answer, receipt = deliver(path, policy, item, decision, lose_response=step == 1)
                records = inspect_saved(path)
                def ids(kind):
                    return ' | '.join(f'{n}-{key}' for n, key, _, k in records if k == kind)
                intact = (1, 'F03', original, 'order') in records
                yield (policy, step, label, item['id'], answer, receipt, ids('order'), ids('review'), intact)


if __name__ == '__main__':
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(COLUMNS)
    writer.writerows(experiment())
