"""SENTINEL: test disposable copies only. Never load the owner's ledger."""
import os, sys, shutil, tempfile, subprocess, time, json, hashlib, re
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parent
def node24():
    paths=[shutil.which('node')]
    if os.name=='nt':
        if os.environ.get("NVM_HOME"):
            paths.extend(str(p) for p in sorted(Path(os.environ["NVM_HOME"]).glob("v24.*/node.exe"),reverse=True))
        paths+=subprocess.run(['where.exe','node.exe'],capture_output=True,text=True).stdout.splitlines()
    for path in filter(None,paths):
        try:
            if subprocess.run([path,'-e',"require('node:crypto').generateKeyPairSync('ml-dsa-65');require('node:sqlite')"],capture_output=True,timeout=10).returncode==0:return path
        except (OSError,subprocess.TimeoutExpired):pass
    return None
def run():
    now=int(time.time())
    rows=[]
    def record(label,status,detail):
        rows.append(dict(name=label,status=status,detail=detail))
    py=[sys.executable,'-B']
    files=['control.py','buy.py','atlas-owner.cjs','test.py','sentinel.py','github_report.py','escrow.cjs','escrow-test.cjs','cloud.mjs','cloud-test.mjs','cloud.sql','cloud.py','report_test.py','room.py','.github/workflows/sentinel.yml']
    files.extend(['progress.py','pilot.cjs','pilot-test.cjs'])
    rev=hashlib.sha256()
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        for f in files:
            if (ROOT/f).is_file():
                rev.update(f.encode()+(ROOT/f).read_bytes())
                if '/' not in f:shutil.copy(ROOT/f,base)
        (base/'mission.txt').write_text('Synthetic offline planning tests only.')
        def check(title,cmd,success):
            try:
                p=subprocess.run(cmd,cwd=base,capture_output=True,timeout=60)
                if p.returncode==0:
                    record(title,'PASS',success)
                    return True
                out=(p.stderr or p.stdout).decode(errors='replace')
                lines=re.findall(r'([\w.-]+\.(?:py|cjs))(?:", line |:)(\d+)',out)
                location=' · '.join(':'.join(x) for x in lines[-3:])
                record(title,'FAIL',f'Exit {p.returncode} {location}. Reproduce with '+ ' '.join([Path(cmd[0]).stem,*cmd[1:]]))
            except (OSError,subprocess.TimeoutExpired) as e:
                record(title,'FAIL',type(e).__name__)
            return False
        check('Development / Python build',py+['-m','py_compile','control.py','test.py','buy.py','sentinel.py','room.py','github_report.py'],'Six modules compiled')
        check('Payments / buy-only simulator',py+['buy.py','--test'],'Asset, network, duplicate receipts, rollback and 100B boundary')
        check('Report import',py+['report_test.py'],'Empty database and invalid response preserve accurate cache state')
        node=node24()
        if node:
            check('Private onboarding',[node,'pilot-test.cjs'],'Temporary signer, enrollment, locked grant, replay and signed practice work')
            check('Escrow / local credits',[node,'escrow-test.cjs'],'Signed holds, cancellation, revisions, refunds, disputes and double spending checks')
            check('Cloud / simulated worker',[node,'cloud-test.mjs'],'Rotation, duplicate events, pause and failures')
            check('Security / signed payments',[node,'atlas-owner.cjs','--test'],'Signature checks, replay rejection, spending limits, locked credits and founder reserve')
            if check('Ledger / fresh initialization',[node,'atlas-owner.cjs'],'Synthetic v4 ledger created'):
                check('Operations / dashboard',py+['test.py'],'Simulated discussion, purchasing rules, errors, pause, escaping, heartbeat and reserve')
                check('Development / rendering',py+['control.py','preview'],'Offline dashboard rendered')
            else:record('Dashboard','BLOCKED','Requires a working ledger')
        else:record('Ledger and dashboard','BLOCKED','Install Node 24.24 with ML-DSA-65 support')
    sha=os.getenv('GITHUB_SHA','')
    version=sha if re.fullmatch('[a-f0-9]{40}',sha) else 'Local '+rev.hexdigest()[:16]
    status='PASS' if all(x['status']=='PASS' for x in rows) else 'ATTENTION'
    report=dict(at=now,version=version,status=status,checks=rows)
    text='# SENTINEL | '+status+'\n\n'+datetime.fromtimestamp(now,timezone.utc).isoformat()+' · '+version+'\n\n'
    text+='\n'.join('- **{status}** {name} — {detail}'.format(**x) for x in rows)
    text+='\n\nScope: disposable test data and simulated model responses. No live payments, hosting checks, penetration testing or security certification.\n'
    dest=ROOT/'reports'
    dest.mkdir(exist_ok=True)
    (dest/'latest.md').write_text(text,encoding='utf8')
    with (dest/'history.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(report)+'\n')
    path=dest/'latest.tmp'
    path.write_text(json.dumps(report),encoding='utf8')
    path.replace(dest/'latest.json')
    print(text)
    return status=='PASS'
if __name__=='__main__':sys.exit(0 if run() else 1)
