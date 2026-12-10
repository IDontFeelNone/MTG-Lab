"""CI entry point; shared release evidence verification lives in src."""
import json
import os
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from release_validation import *

def git(*args):
    return subprocess.check_output(['git', *args], timeout=10)


def main():
    # Fail closed even if inspection unexpectedly terminates before completion.
    output = Path(os.environ['GITHUB_OUTPUT'])
    with output.open('a') as stream:
        stream.write('full=true\n')
    commit = git('rev-parse', 'HEAD').decode().strip()
    require(commit == os.environ['GITHUB_SHA'], 'workflow checkout differs from event commit')
    tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
    parents = git('show', '-s', '--format=%P', 'HEAD').decode().split()
    event_name = os.environ['GITHUB_EVENT_NAME']
    event_path = Path(os.environ['GITHUB_EVENT_PATH'])
    require(event_path.stat().st_size <= MAX_BYTES, 'event budget exceeded')
    event = json.loads(event_path.read_bytes())
    paths = []
    if event_name == 'push' and len(parents) == 2:
        paths = git('diff', '--name-only', '--no-renames', '-z', parents[0], commit).decode().split('\0')[:-1]
    api = None
    if event_name == 'push':
        try:
            api = GitHub(os.environ['GITHUB_REPOSITORY'], os.environ.get('GH_TOKEN'))
        except Inconclusive:
            pass
    result = decide(event_name, event, os.environ['GITHUB_REPOSITORY'], commit, tree, parents, paths, api)
    print(json.dumps(result, sort_keys=True))
    with output.open('a') as stream:
        stream.write('full=' + str(result['full']).lower() + '\n')
    with Path(os.environ['GITHUB_STEP_SUMMARY']).open('a') as stream:
        stream.write('## Validation scope\n\n```json\n' + json.dumps(result, indent=2, sort_keys=True) + '\n```\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
