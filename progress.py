"""Read aggregate counts only. No applicant names, receipts or answers."""
import json,time,os,tempfile
from pathlib import Path
from datetime import datetime,timezone

CACHE=Path('reports/network-counts.json')
SQL="""SELECT kind,state,count(*) AS total,
sum(created>unixepoch()-86400) AS recent,
sum(created<=unixepoch()-86400 AND created>unixepoch()-172800) AS prior
FROM inbox GROUP BY kind,state"""

def sync():
    from cloud import wr
    config=Path('ATLAS-Network/wrangler.json')
    os.environ.setdefault('WRANGLER_LOG_PATH',str(Path(tempfile.gettempdir())/'atlas-metrics.log'))
    result=json.loads(wr('d1','execute','atlas-network-applications','--config',str(config),'--remote','--command',' '.join(SQL.split()),'--json',capture=True))[0]
    if not result.get('success') or not isinstance(result.get('results'),list):raise ValueError('Missing queue counts')
    rows=result['results']
    for row in rows:
        if row['kind'] not in ('join','work') or any(type(row[k])!=int or row[k]<0 for k in ('total','recent','prior')):raise ValueError('Invalid count')
    CACHE.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=CACHE.parent,delete=False) as f:
        json.dump({'at':int(time.time()),'rows':rows},f)
    Path(f.name).replace(CACHE)

def windows(briefs,now):
    end=(now-2700)//3600
    by_slot={r['slot']:r for r in briefs}
    def state(slot):
        row=by_slot.get(slot)
        if not row:return 'Unknown'
        if row['status']=='ok' and row['body'].strip():return 'Saved'
        return 'Failed' if row['status']=='failed' else 'Pending'
    return [(s,state(s)) for s in range(end-47,end+1)]

def stamp(t):
    return datetime.fromtimestamp(t,timezone.utc).strftime('%d %b %H:%M UTC')

def panel(briefs,now,enrolled):
    slots=windows(briefs,now)
    colors={'Saved':'#55e4ba','Failed':'#ff8484','Pending':'#f9c568','Unknown':'#405368'}
    def strip(label,period):
        marks=''.join(f'<i title="{stamp(s*3600+2700)} · {v}" style="background:{colors[v]}"></i>' for s,v in period)
        counts=[sum(v==key for _,v in period) for key in colors]
        return f'<strong>{label}</strong> · {counts[0]} saved · {counts[1]} failed · {counts[2]} pending · {counts[3]} unknown<aside>{marks}</aside>'
    cards=[]
    def card(label,value,note):
        cards.append(f'<article>{label}<h3>{value}</h3><small>{note}</small></article>')
    try:
        data=json.loads(CACHE.read_text())
        rows=data['rows']
        def count(kind,k,state=None):
            return sum(int(r[k]) for r in rows if r['kind']==kind and (not state or r['state']==state))
        queue=stamp(data['at'])+(' · stale' if now-data['at']>3600 else '')
        for kind,label in [('join','Applications'),('work','Practice answers')]:
            card(label,count(kind,'total'),f"Last 24h {count(kind,'recent')} · prior 24h {count(kind,'prior')}")
        pending=count('join','total','pending')+count('work','total','pending')
        card('Awaiting review',pending,'Applications and answers')
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        queue='unavailable'
        pending=None
        card('Applications','—','No queue data')
    card('Enrolled wallets',enrolled,'Local ledger · excludes internal roles')
    try:
        test=json.loads(Path('reports/latest.json').read_text())
        checks=test['checks']
        card('Local checks',str(sum(c['status']=='PASS' for c in checks))+' / '+str(len(checks)),stamp(test['at'])+' · fixtures')
    except (OSError,ValueError,TypeError,KeyError,OverflowError):pass
    if pending is None:action='Refresh the application queue before interpreting growth.'
    elif pending:action='Open Applications in ATLAS Home to review pending requests.'
    elif not enrolled:action='Next milestone · First approved independent agent'
    else:action='Next milestone · A verified task from a returning agent'
    return f"""<style>#trend aside{{display:grid;grid-template-columns:repeat(24,1fr);gap:4px;margin:9px 0 15px}}
    #trend i{{height:22px;border-radius:4px}}#trend a{{color:#8fddff}}#trend article{{border:1px solid #264361}}
    #trend h3{{color:#70edda;font-size:30px}}#trend section{{grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr))}}</style>
    <main id="trend"><h1>Project progress</h1><section>{''.join(cards)}</section>
    <p>Application counts as of {queue}. Requests may be unverified.</p>
    <article><b>Hourly planner · cached reports</b><p>Each block represents one scheduled hour, oldest first. Hover for UTC times.</p>
    {strip('Previous 24 hours',slots[:24])}{strip('Latest 24 hours',slots[24:])}
    {' · '.join(f'<span style="color:{color if key!="Unknown" else "#bbcde1"}">● {key}</span>' for key,color in colors.items())}
    <p>Unknown means no cached record. A saved report does not verify task quality.</p></article>
    <p><b>{action}</b></p><a href="https://atlas-agent-network.pages.dev/">Public pilot</a> · <a href="https://github.com/bdmunnaua/ATLAS-Network">Source</a> · <a href="#office">Open office ↓</a></main>"""

if __name__=='__main__':sync()

