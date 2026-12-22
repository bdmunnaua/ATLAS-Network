from pathlib import Path
import subprocess,json,sys,shutil,os
if __name__=='__main__':os.chdir(Path(__file__).resolve().parent)
def wr(*args,capture=False):
    exe=shutil.which('wrangler.cmd' if os.name=='nt' else 'wrangler')
    if not exe:raise FileNotFoundError('Wrangler 4 required')
    return subprocess.run([exe,*args],timeout=40,check=True,encoding='utf8',errors='replace',stderr=subprocess.PIPE,stdout=subprocess.PIPE if capture else None).stdout
name='atlas-private-briefs'
cfg=Path('wrangler.local.json')
REPORT_SQL=('SELECT b.slot,b.role,b.status,b.body,j.task,j.state,j.source,j.coverage,j.review '
            'FROM briefs b LEFT JOIN internal_jobs j ON j.slot=b.slot AND j.worker=b.role '
            'ORDER BY b.slot DESC LIMIT 48')
def reports(sql):
    return json.loads(wr('d1','execute','DB','--config',str(cfg),'--remote','--command',sql,'--json',capture=True))
def main(mode):
    if mode=='reports':
        config=json.loads(cfg.read_text())
        if config['name']!='atlas-private-planner' or config['d1_databases'][0]['database_name']!=name:
            raise ValueError('Unexpected Cloudflare target')
        try:result=reports(REPORT_SQL)
        except subprocess.CalledProcessError as e:
            if 'no such table: internal_jobs' not in (str(e.stderr)+str(e.stdout)).lower():raise
            result=reports('SELECT slot,role,status,body FROM briefs ORDER BY slot DESC LIMIT 48')
        rows=result[0]['results']
        if not isinstance(rows,list) or not all(isinstance(r,dict) and type(r.get('slot')) is int
            and r.get('status') in ('ok','failed','started') and isinstance(r.get('body'),str)
            and isinstance(r.get('role'),str) and (r['status']!='ok' or r['body'].strip()) for r in rows):
            raise ValueError('Invalid D1 result')
        tmp=Path('briefs.tmp')
        tmp.write_text(json.dumps(rows),encoding='utf8')
        tmp.replace('briefs.json')
        print('D1 rows',len(rows),'successful drafts',sum(r['status']=='ok' for r in rows))
    else:sys.exit('Read-only client. Use reports. See DEPLOYMENT.md.')
def sync():
    try:
        main('reports')
        return 0
    except subprocess.CalledProcessError as error:
        detail=(str(error.stderr)+' '+str(error.stdout)).lower()
        if any(s in detail for s in ('enotfound','getaddrinfo','eai_again','econnreset','etimedout')):
            print('Cloudflare unreachable. Check network and DNS. Saved reports retained.')
        elif any(s in detail for s in ('failed to fetch auth token','invalid_grant','wrangler login','authentication error','unauthorized')):
            print('Cloudflare sign-in failed. Close the monitor and run Connect-Reports.bat.')
            return 2
        else:
            print('D1 query failed. Check Wrangler permissions and database settings.')
    except subprocess.TimeoutExpired:
        print('Cloudflare timed out. Saved reports retained.')
    except (OSError,ValueError,TypeError,KeyError,IndexError):
        print('Cannot sync reports. Check Wrangler installation, local config and D1 response.')
    return 1

if __name__=='__main__':
    if sys.argv[1:]!=['reports']:sys.exit('Usage: python cloud.py reports')
    sys.exit(sync())
