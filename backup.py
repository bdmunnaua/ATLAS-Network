"""Snapshot local state. Run with the monitor and local writers stopped."""
import hashlib, sqlite3, shutil, tempfile
from pathlib import Path
from contextlib import closing

def backup(root):
    base=root/'backups'
    base.mkdir(exist_ok=True)
    target=Path(tempfile.mkdtemp(dir=base,prefix='snapshot-'))
    print(target)
    hashes=[]
    for src in root.rglob('*'):
        rel=src.relative_to(root)
        if rel.parts[0] in ('backups','.git','.wrangler','node_modules','__pycache__'):continue
        if not src.is_file() or src.name.endswith(('-wal','-shm','-journal')):continue
        if src.is_symlink() or not src.resolve().is_relative_to(root):raise ValueError(rel)
        dest=target/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        if src.suffix=='.sqlite':
            with closing(sqlite3.connect(src.as_uri()+'?mode=ro',uri=True)) as db, closing(sqlite3.connect(dest)) as out:
                db.backup(out)
                if out.execute('pragma integrity_check').fetchall()!=[('ok',)]:raise ValueError(rel)
        else:
            shutil.copy2(src,dest)
            if dest.read_bytes()!=src.read_bytes():raise ValueError(rel)
        hashes.append(hashlib.sha256(dest.read_bytes()).hexdigest()+'  '+rel.as_posix())
    (target/'SHA256SUMS').write_text('\n'.join(hashes),encoding='utf8')
    print('Verified',len(hashes),'files')

if __name__=='__main__':backup(Path(__file__).resolve().parent)
