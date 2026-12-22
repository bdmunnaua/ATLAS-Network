"""Optional read-only GitHub report sync. Only fetch the named workflow artifact."""
import json,re,subprocess,sys,tempfile
from pathlib import Path
def sync():
    repo=Path('github-repo.txt').read_text().strip()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*',repo):raise ValueError()
    def gh(*args):
        return subprocess.check_output(['gh',*args,'--repo',repo],timeout=25,stderr=subprocess.DEVNULL)
    runs=json.loads(gh('run','list','--workflow','sentinel.yml','--branch','main','--limit','1','--json','databaseId,status,headSha,conclusion'))
    r=runs[0]
    if r['status']!='completed':return 'GitHub run in progress'
    dest=Path('reports/github.json')
    if dest.exists() and json.loads(dest.read_text()).get('run')==r['databaseId']:return 'GitHub run '+str(r['databaseId'])
    with tempfile.TemporaryDirectory() as tmp:
        gh('run','download',str(r['databaseId']),'--name','sentinel-report','--dir',tmp)
        data=json.loads((Path(tmp)/'latest.json').read_text(encoding='utf8'))
        if data['version']!=r['headSha']:raise ValueError()
        if r['conclusion']!='success':data['status']='ATTENTION'
        data['run']=r['databaseId']
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(json.dumps(data))
    return 'GitHub run '+str(r['databaseId'])
