from pathlib import Path
import os,sqlite3,uuid
os.chdir(Path(__file__).resolve().parent)
# The dashboard needs only a fresh local demo ledger. Signing stays in Node.
target=Path("atlas-v4.sqlite")
if not target.exists():
    import tempfile
    with tempfile.TemporaryDirectory(dir=".") as d:
        tmp=Path(d)/"fresh.db"
        db=sqlite3.connect(tmp)
        try:
            db.executescript("""
            PRAGMA user_version=4;
            CREATE TABLE network(singleton INTEGER PRIMARY KEY CHECK(singleton=1),realm TEXT NOT NULL) STRICT;
            CREATE TABLE wallet(id TEXT PRIMARY KEY,pk TEXT UNIQUE NOT NULL,
              locked INTEGER NOT NULL CHECK(((id='Founder' AND locked=1000000000 AND balance=locked) OR (id!='Founder' AND locked IN (0,10))) AND locked<=balance), balance INTEGER NOT NULL CHECK(balance BETWEEN 0 AND 1000000000000)) STRICT;
            CREATE TABLE receipt(ref TEXT PRIMARY KEY,payer TEXT NOT NULL,amount INTEGER NOT NULL,
              stamp INTEGER NOT NULL,message BLOB NOT NULL,proof BLOB NOT NULL,workerProof BLOB) STRICT;
            """)
            db.execute("INSERT INTO network VALUES(1,?)",(str(uuid.uuid4()),))
            db.execute("INSERT INTO wallet VALUES('Treasury','reserved',0,999000000000)")
            db.execute("INSERT INTO wallet VALUES('Founder','owner-reserve',1000000000,1000000000)")
            db.commit()
        finally:db.close()
        if os.name=='nt':os.rename(tmp,target)
        else:os.link(tmp,target)
if not Path('mission.txt').exists():
    Path('mission.txt').write_text('ATLAS private pilot. Help people compare offers through agent collaboration. Track repeat use. Draft only. No external actions, purchases or outreach.')
if not Path('model.txt').exists():Path('model.txt').touch()
