import control as a, tempfile, shutil, os
from pathlib import Path
root=Path.cwd()
from progress import windows
sample=windows([dict(slot=50,status='ok',body='saved'),dict(slot=49,status='failed',body='')],50*3600+2700)
assert len(sample)==48 and sample[-3:]==[(48,'Unknown'),(49,'Failed'),(50,'Saved')]
with tempfile.TemporaryDirectory() as tmp:
    try:
        for f in ['atlas-v4.sqlite','mission.txt']:shutil.copy(f,tmp)
        os.chdir(tmp)
        state=a.read()
        def mock(m,q):
            if 'Help desk' in a.json.loads(q)['role']:raise TimeoutError()
            return '<script>example</script>'
        a.cycle(state,'simulated',mock)
        page=a.render(a.snapshot(),'Test')
        assert [x[0] for x in state['discussion']['posts']]==['LEDGER','JUSTICE','SAGE','ATLAS']
        assert 'Supplier C' in page
        Path('request.json').write_text('{}')
        assert 'No recommendation' in a.render(a.snapshot(),'Test')
        Path('request.json').unlink()
        assert len(state['team'])==10 and 'TimeoutError' in page and '<script>' not in page
        assert len(Path('history.jsonl').read_text().splitlines())==10
        assert 'Worker responding' in page and '1,000,000,000' in page
        Path('briefs.json').write_text('broken')
        assert 'Invalid cache' in a.render(a.snapshot(),'Test')
        Path('briefs.json').write_text('[]')
        assert 'No saved rows' in a.render(a.snapshot(),'Test')
        Path('briefs.json').write_text(a.json.dumps([dict(slot=1,body='<script>',role='SAGE',status='ok')]))
        cached=a.render(a.snapshot(),'Test')
        assert 'Stale' in cached and '<script>' not in cached
        slot=(int(a.time.time())-2700)//3600
        rows=[dict(slot=slot-i,role=n,status='ok',body='sample') for i,n in enumerate(a.roles)]
        Path('briefs.json').write_text(a.json.dumps(rows))
        assert '10/10 recent drafts' in a.render(a.snapshot(),'Test')
        for row in rows[:3]:row['status']='failed'
        Path('briefs.json').write_text(a.json.dumps(rows))
        page=a.render(a.snapshot(),'Test')
        assert '7/10 recent drafts' in page and 'Check last three attempts' in page
        rows[0].update(state='revision',review='format',task='<script>',coverage='invalid')
        rows[1].update(state='checked',review='format checked',coverage='{"checked":8,"missed":[5],"failed":[]}')
        Path('briefs.json').write_text(a.json.dumps(rows))
        page=a.render(a.snapshot(),'Test')
        assert 'Coverage unavailable' in page and '8 slots checked / 1 missing' in page
        assert 'revision' in page and '<script>' not in page
        old=a.snapshot();old['at']+=300
        assert 'Stopped or stale' in a.render(old,'Test')
        Path('PAUSE').touch()
        a.cycle(state,'simulated',mock)
        assert len(Path('history.jsonl').read_text().splitlines())==10
        print('PASS: 10 roles, error handling, history, escaping, heartbeat, pause, reserve')
    finally:os.chdir(root)

import sqlite3,json
db=sqlite3.connect(':memory:')
db.executescript("CREATE TABLE network(realm);INSERT INTO network VALUES('pilot');CREATE TABLE receipt(ref,stamp,message,workerProof);")
for i,(ref,age,worker) in enumerate([('job:',0,'B'),('job:',86400,'B'),('job:',3000000,'C'),('job:',1,'D'),('job:',2,'E'),('transfer:',0,'C')]):
    db.execute('INSERT INTO receipt VALUES(?,?,?,1)',(ref+str(i),4000000-age,json.dumps(['AIN/4','pilot','job',str(i),'A',worker])))
assert a.growth(db,4000000,{'A':'one','B':'two','C':'three','D':'one'})==dict(active=2,operators=2,repeat=2,jobs=2)
assert a.growth(db,4000000,{})['jobs']==0
db.close()
print('PASS: pilot inclusion, repeat use, expiration, same operator, transfers, unknowns')

import room,copy
case=copy.deepcopy(room.DEFAULT)
assert '5.00 less' in room.evaluate(case)['result']
case['deadline']='09:30'
assert 'Supplier B' in room.evaluate(case)['result']
case['offers'][1]['stock_kg']=19
assert 'Supplier C' in room.evaluate(case)['result']
case['budget_cents']=3599
assert 'No qualifying' in room.evaluate(case)['result']
case['offers'][1]['delivery_cents']=-1
try:room.evaluate(case)
except ValueError:pass
else:raise AssertionError()
print('PASS: discussion, changed requests, prices, eligibility, no match and malformed input')

from unittest.mock import patch
with tempfile.TemporaryDirectory() as folder:
    exe=Path(folder)/'Google/Chrome/Application/chrome.exe'
    exe.parent.mkdir(parents=True)
    exe.touch()
    page=Path(folder)/'owner space'/ 'Owner.html'
    with patch.dict(os.environ,{'ProgramFiles':folder},clear=True),patch.object(a.subprocess,'Popen') as launch:
        assert a.open_owner(page,windows=True)
        launch.assert_called_once_with([str(exe),page.resolve().as_uri()])
