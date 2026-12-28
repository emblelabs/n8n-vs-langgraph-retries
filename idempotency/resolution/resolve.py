"""Replay the F03 location conflict in a disposable SQLite work queue."""
from contextlib import closing
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from idempotency import deliver, deliveries, encode

RULES = ('check-queue-only', 'check-order-version')
COLUMNS = ('rule', 'step', 'event', 'result', 'reviewer_saw', 'requested', 'saved_site',
           'order_version', 'queue_owner', 'queue_status', 'approved_from_version', 'F02')


def site(body):
    """Read the location in the subject of the supplied fictional messages."""
    return json.loads(body)['message'].splitlines()[0].split(' at ')[1]


def start(path, review=None):
    changes = deliveries()
    owner = 'Facilities'
    if review is not None:
        # Only the fixed synthetic handoff belongs in this demonstration.
        before = changes[0][1]
        expected = dict(request=before['id'], assigned_to=owner, decision='pending',
                        reason='Same request ID, different message', saved=before['message'],
                        proposed=changes[-1][1]['message'])
        if review != expected:
            raise ValueError('Review did not describe the supplied F03 correction.')
        owner = review['assigned_to']
        changes[-1] = ('reused-id', dict(before, message=review['proposed']), 'review')
    for event, item, decision in changes:
        result = deliver(path, 'id-and-content', item, decision, event == 'lost-response')
    if result != ('conflict', None):
        raise ValueError('Expected the original North conflict.')
    # This is a separate, scripted handoff after the original four deliveries.
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('ALTER TABLE work ADD COLUMN version INTEGER NOT NULL DEFAULT 1')
        db.execute('''CREATE TABLE queue (
            order_no INTEGER PRIMARY KEY, owner TEXT, proposal TEXT, approved_from INTEGER)''')
        db.execute("""INSERT INTO queue SELECT number, ?, ?, NULL FROM work
                      WHERE request_id='F03' AND decision='order'""", (owner, encode(item)))


@dataclass(frozen=True)
class Screen:
    order: int
    owner: str
    saved: str
    version: int
    proposal: str
    approved_from: int | None
    other: str


def read(path):
    # New read-only connection for every observation, including failed saves.
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        row, = db.execute("""SELECT w.number, q.owner, w.body, w.version, q.proposal,
                                    q.approved_from, other.decision
                             FROM work w JOIN queue q ON w.number=q.order_no
                             JOIN work other ON other.request_id='F02'
                             WHERE w.request_id='F03' AND w.decision='order'""").fetchall()
        return Screen(*row)


def move_west(path):
    """A separate operator corrects the order after Facilities opened it."""
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        body, = db.execute("SELECT body FROM work WHERE request_id='F03'").fetchone()
        if site(body) != 'South':
            raise ValueError('Expected the original order.')
        item = json.loads(body)
        item['message'] = item['message'].replace('at South', 'at West')
        db.execute("UPDATE work SET body=?, version=version+1 WHERE request_id='F03'",
                   (encode(item),))


def approve(path, screen, rule):
    if rule not in RULES:
        raise ValueError('Unknown approval rule.')
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('''SELECT approved_from FROM queue
                            WHERE order_no=? AND owner=? AND proposal=?''',
                         (screen.order, screen.owner, screen.proposal)).fetchone()
        if row is None:
            return 'review changed'
        if row[0] is not None:
            return 'already closed'
        sql = "UPDATE work SET body=?, version=version+1 WHERE number=? AND decision='order'"
        args = [screen.proposal, screen.order]
        if rule == 'check-order-version':
            sql += ' AND version=?'
            args.append(screen.version)
        if db.execute(sql, args).rowcount != 1:
            return 'reload required'
        db.execute('UPDATE queue SET approved_from=? WHERE order_no=?',
                   (screen.version, screen.order))
        return 'applied'


def experiment(review=None):
    with TemporaryDirectory() as folder:
        for rule in RULES:
            path = Path(folder) / (rule + '.sqlite')
            start(path, review)

            def record(step, event, result, screen=None):
                now = read(path)
                return (rule, step, event, result, site(screen.saved) if screen else '',
                        site(now.proposal), site(now.saved), now.version, now.owner,
                        'open' if now.approved_from is None else 'closed',
                        now.approved_from, now.other)

            first = read(path)
            yield record(1, 'open North request', 'conflict', first)
            move_west(path)
            yield record(2, 'other operator saves West', 'saved')
            yield record(3, 'approve from original screen', approve(path, first, rule), first)
            latest = read(path)
            yield record(4, 'read again', 'read', latest)
            if latest.approved_from is None:
                accepted = latest
                yield record(5, 'approve if open', approve(path, latest, rule), latest)
            else:
                accepted = first
                yield record(5, 'approve if open', 'skipped')
            yield record(6, 'repeat accepted approval', approve(path, accepted, rule), accepted)


if __name__ == '__main__':
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(COLUMNS)
    writer.writerows(experiment())
