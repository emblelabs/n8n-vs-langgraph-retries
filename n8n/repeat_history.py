"""Run three fresh n8n trials with history size two and write per-step CSV.

Run next to retention.py and its original JSON files. Requires n8n 2.50.20
and a supported Node.js. Run offline, with no n8n instance or account needed.
"""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from retention import read, require, parse, INPUT, CONTROL, WORKFLOW

ORDERS = {
    'same_middle': ('F03', 'F08', 'F08', 'F03'),
    'distinct_middle': ('F03', 'F08', 'F02', 'F03'),
    'repeat_first': ('F03', 'F08', 'F03', 'F02', 'F03'),
}
VERSION = '2.50.20'


def run(item):
    case, order = item
    binary = shutil.which(sys.argv[1] if len(sys.argv) > 1 else 'n8n')
    require(binary, 'Supply the path to the local n8n CLI.')
    cli = [str(Path(binary).absolute())]
    if sys.platform == 'darwin' and Path('/usr/bin/sandbox-exec').exists():
        cli = ['/usr/bin/sandbox-exec', '-p', '(version 1)(allow default)(deny network*)'] + cli

    rows = read('input.json', INPUT) + read('control.json', CONTROL)
    messages = {r['id']: r for r in rows}
    require(all(messages[r['id']] == r for r in rows), 'Message fields differ for the same ID.')
    flow = read('workflow.json', WORKFLOW)
    flow['id'] = 'embleFourBatches'
    options = flow['nodes'][-1]['parameters']['options']
    require(options == {'scope':'node','historySize':10000}, 'Unexpected node options.')
    options['historySize'] = 2
    workflow = json.dumps([flow], ensure_ascii=False, sort_keys=True).encode()
    results = []
    with tempfile.TemporaryDirectory(prefix='emble-history-') as directory:
        work = Path(directory).resolve()
        env = dict(PATH=os.environ['PATH'], HOME=str(work), TMPDIR=str(work), N8N_USER_FOLDER=str(work),
                   N8N_DIAGNOSTICS_ENABLED='false', N8N_VERSION_NOTIFICATIONS_ENABLED='false',
                   N8N_TEMPLATES_ENABLED='false', N8N_PERSONALIZATION_ENABLED='false',
                   N8N_COMMUNITY_PACKAGES_ENABLED='false', N8N_LOG_LEVEL='info',
                   N8N_LISTEN_ADDRESS='127.0.0.1', N8N_EXPRESSION_ENGINE='quickjs',
                   N8N_CODE_TASKS_BACKEND='sandbox', N8N_CODE_SANDBOX_URL='http://127.0.0.1:1',
                   N8N_CODE_SANDBOX_API_KEY='unused')

        def call(*args):
            return subprocess.run(cli + list(args), cwd=work, env=env, timeout=120,
                                  stdout=subprocess.PIPE, text=True, check=True).stdout

        require(call('--version').strip() == VERSION, 'Unexpected n8n version.')
        source = work / '.n8n-files' / 'input.json'
        source.parent.mkdir(exist_ok=True)
        (work / 'flow.json').write_bytes(workflow)
        call('import:workflow', '--input=flow.json')
        for step, key in enumerate(order, 1):
            batch = [messages[key]]
            source.write_text(json.dumps(batch, ensure_ascii=False), encoding='utf8')
            result = parse(call('execute', '--id=' + flow['id'], '--rawOutput'), batch)
            require(result['kept'] + result['discarded'] == [key], 'Expected one accounted output.')
            results.append((case, 2, step, key, 'kept' if result['kept'] else 'discarded'))
    return results


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=3) as pool:
        trials = list(pool.map(run, ORDERS.items()))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['trial', 'history_size', 'step', 'message_id', 'history_output'])
    for trial in trials:
        out.writerows(trial)
