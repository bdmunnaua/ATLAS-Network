import json, tempfile, os
from pathlib import Path
from unittest.mock import patch
import cloud

root=Path.cwd()
with tempfile.TemporaryDirectory() as tmp:
    try:
        os.chdir(tmp)
        cloud.cfg.write_text(json.dumps(dict(name='atlas-private-planner',d1_databases=[dict(database_name=cloud.name)])))
        with patch.object(cloud,'wr') as wr:
            wr.return_value='[{"results":[]}]'
            cloud.main('reports')
            assert Path('briefs.json').read_text()=='[]'
            assert 'SELECT ' in wr.call_args.args[-2]
            wr.return_value='[{"results":[{"slot":1,"role":"ATLAS","status":"ok","body":" " }]}]'
            try:cloud.main('reports')
            except ValueError:pass
            else:raise AssertionError('Blank draft accepted')
            assert Path('briefs.json').read_text()=='[]'
            for message,expected in [('Failed to fetch auth token: 400 Bad Request',2),('getaddrinfo ENOTFOUND',1)]:
                wr.side_effect=cloud.subprocess.CalledProcessError(1,'wrangler',stderr=message)
                assert cloud.sync()==expected
                assert Path('briefs.json').read_text()=='[]'
    finally:os.chdir(root)

import sqlite3
db=sqlite3.connect(':memory:')
db.executescript(Path('cloud.sql').read_text())
db.execute("INSERT INTO briefs VALUES(1,'FORGE','ok','historical')")
assert db.execute(cloud.REPORT_SQL).fetchone()[5] is None
db.execute("INSERT INTO internal_jobs(slot,worker,task,state,coverage) VALUES(1,'FORGE','test','checked','{}')")
assert db.execute(cloud.REPORT_SQL).fetchone()[5]=='checked'
db.close()
