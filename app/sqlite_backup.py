"""Local backup/restore. Stop the application for restore; retain pre-restore copy."""
import argparse,sqlite3,os,tempfile
from pathlib import Path
from datetime import datetime

def verify(path):
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True) as c:
        if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('SQLite integrity check failed')
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'users','entries','reports'}<=tables:raise ValueError('Not a Bình Minh database')
def backup(src,dst):
    src=Path(src);dst=Path(dst)
    if not src.is_file() or dst.exists():raise ValueError('Source missing or destination already exists')
    dst.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(dst,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    try:
        with sqlite3.connect(src.resolve().as_uri()+'?mode=ro',uri=True) as s,sqlite3.connect(dst) as d:s.backup(d)
        verify(dst)
    except Exception:
        dst.unlink(missing_ok=True);raise

def restore(src,dst):
    src=Path(src);dst=Path(dst);verify(src)
    if dst.resolve()==src.resolve():raise ValueError('Source and destination must differ')
    if any(Path(str(dst)+suffix).exists() for suffix in ('-wal','-shm','-journal')):raise ValueError('Stop server and close SQLite before restoring')
    if dst.exists():backup(dst,dst.with_name(dst.name+'.before-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')))
    tmp=dst.with_name(dst.name+'.restore-'+datetime.now().strftime('%Y%m%d%H%M%S%f'))
    backup(src,tmp);os.replace(tmp,dst);verify(dst)

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['backup','restore']);p.add_argument('source');p.add_argument('destination');p.add_argument('--stopped',action='store_true');a=p.parse_args()
    if a.action=='restore' and not a.stopped:p.error('Stop the application before restoring; confirm with --stopped')
    (backup if a.action=='backup' else restore)(a.source,a.destination);print('OK:',a.destination)
if __name__=='__main__':main()
