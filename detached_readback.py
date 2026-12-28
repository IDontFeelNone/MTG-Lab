"""Read-only PM evidence exercise. Only immutable PR runs. Never a release."""
from pathlib import Path
import hashlib
import os
import re
import sys
import subprocess

import release_validation as v

head, tree, base, feature, run, job, size, log_sha, count = sys.argv[1:]
run, job, size, count = map(int, (run, job, size, count))
repo = 'IDontFeelNone/MTG-Lab'


def git(*args):
    return subprocess.check_output(['git',*args],timeout=20).decode().strip()


assert git('rev-parse','HEAD') == head and git('rev-parse','HEAD^{tree}') == tree
assert git('rev-parse','HEAD^1','HEAD^2').splitlines() == [base, feature]
assert git('rev-parse','HEAD^2^{tree}') == tree
assert not git('branch','--show-current')
paths = git('diff','--name-only','HEAD^1','HEAD').splitlines()
vid = v.v3_identity(lambda file: Path(file).read_bytes())
assert vid == 'sha256:3576d023e26d878ffecb3b1a0c05aa408211f8754538eefb1da01e178c3ca765'
remote = v.GitHub(repo, os.environ.pop('READ_ACTIONS'), max_bytes=1048576)
rp = f'/actions/runs/{run}'
jp = f'{rp}/attempts/1/jobs?per_page=100'
lp = f'/actions/jobs/{job}/logs'
meta = remote.get(rp)
assert meta['event']=='pull_request' and meta['head_sha']==feature
jobs = remote.get(jp)
log = remote.get(lp, text=True)
assert remote.get(rp)==meta
assert len(log.encode())==size
assert hashlib.sha256(log.encode()).hexdigest()==log_sha
print('Verified exact detached checkout, 23 dependencies and actual PR bytes',head,tree,vid,remote.requests)


class Readback:
    def __init__(self, content, control):
        self.table = {rp:dict(meta,event='push',head_branch='main',head_sha=head) if control else meta,
                      jp:jobs,lp:content}
        self.n = 0

    def get(self, name, *, text=False):
        self.n += 1
        assert self.n <= 4
        value = self.table[name]
        if text and len(value.encode())>1048576:
            raise v.Inconclusive('response size')
        return value


def verify(content, control=True, validation=vid):
    api = Readback(content,control)
    outcome = v.release_evidence_v3(api,repo,head,tree,[base,feature],paths,run,
                                    validation_id=validation)
    assert api.n == 4
    assert outcome['job_id']==job and not outcome['reused']
    data = outcome['evidence']['validation']
    assert data['outer_tests']==count
    return data['writer']


def reject(label, *args):
    try:
        verify(*args)
    except (v.Inconclusive, KeyError, TypeError, ValueError) as exc:
        print('Refused',label,type(exc).__name__)
    else:
        raise AssertionError(label)


reject('real PR is not a release',log,False)
receipt = verify(log)
print('Offline push-metadata control only',receipt['readback_head'],receipt['nested_discovery'])
reject('policy mismatch',log,True,'sha256:'+'0'*64)
reject('frame gap',log.replace('expanded-log-v3 1 ','expanded-log-v3 0 ',1))
reject('incomplete',log[:len(log)//2])
reject('response cap',log+'x'*1048576)
reject('readback',log.replace('"readback_head": "'+receipt['readback_head'],'"readback_head": "'+'0'*40))
reject('writer',log.replace('"actual_writer_card_count": 654','"actual_writer_card_count": 653'))
reject('wrong checkout',log.replace(head,'0'*40))
print('Evidence controls complete. No release or publication performed.')
