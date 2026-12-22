"""Offline shop. No payment network or real funds. Run python buy.py --test."""
import contextlib, sqlite3, re, sys, uuid, json, time, tempfile
from pathlib import Path
from decimal import Decimal
ROOT=Path(__file__).resolve().parent
LIMIT=100_000_000_000
NETWORK='BNB Smart Chain'
ASSET='USDC'
CANDIDATE_CONTRACT=None
RECIPIENT=None  # screenshot only, never use as a payment destination
def quote(raw,asset=ASSET,network=NETWORK):
    if (asset,network)!=(ASSET,NETWORK):
        raise ValueError('USDC on BNB Smart Chain only')

    if not isinstance(raw,str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,8})(?:[.][0-9]{1,3})?',raw):
        raise ValueError('Enter positive USDC with at most three decimals.')
    n=int(Decimal(raw)*1000)
    if n<=0:raise ValueError('Amount must be positive')
    return n
def demo(path,raw,ref):
    n=quote(raw)
    if not re.fullmatch('[a-f0-9]{32}',ref):raise ValueError('Invalid demo receipt')
    with contextlib.closing(sqlite3.connect(path,isolation_level=None)) as db:
        try:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS demo_orders(ref TEXT PRIMARY KEY, usdc TEXT, ain INTEGER, stamp INTEGER)')
            db.execute('INSERT INTO demo_orders VALUES(?,?,?,?)',(ref,raw,n,int(time.time())))
            total=db.execute('SELECT sum(ain) FROM demo_orders').fetchone()[0]
            treasury=999_000_000_000-total
            if treasury<0:raise ValueError('Insufficient demo treasury')
            if total>LIMIT:
                raise ValueError(f'Next price pending. Remaining at initial price: {max(0,LIMIT-total+n):,} AIN. No order processed.')
            db.execute('COMMIT')
            return n,total,treasury
        except Exception:
            db.rollback()
            raise

def test():
    for asset,chain in [('USDT',NETWORK),('USDC','Ethereum')]:
        try: quote('1',asset,chain)
        except ValueError: pass
        else: raise AssertionError()
    print('PASS: rejected wrong asset and network')
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'test.sqlite'
        a='a'*32
        assert demo(path,'1',a)==(1000,1000,998999999000)
        try:demo(path,'1',a)
        except sqlite3.IntegrityError:pass
        else:raise AssertionError()
        for v in ['0','-1','1.0001','NaN','1e9','USDT']:
            try:quote(v)
            except ValueError:continue
            raise AssertionError()
        try:demo(path,'999000000','b'*32)
        except ValueError:pass
        else:raise AssertionError()
        assert demo(path,'2.125','c'*32)==(2125,3125,998999996875)
        assert demo(path,'99999996.875','d'*32)[1]==LIMIT
        try:demo(path,'0.001','e'*32)
        except ValueError as ex:assert 'Next price' in str(ex)
        else:raise AssertionError()
        print('PASS: 100B boundary, next-tier pause')
        print('PASS: quotes, precision, duplicate receipt, supply, rollback')
if __name__=='__main__':
    if '--test' in sys.argv:test()
    else:
        print('ATLAS | BUY ONLY | SIMULATION ONLY - DO NOT SEND FUNDS')
        print('USDC on BNB Smart Chain | 1 USDC = 1,000 AIN | First 100B AIN only | No platform fee | No cash-out or resale')
        while True:
            raw=input('USDC to simulate (blank exits): ').strip()
            if not raw:break
            try:
                print(f'You receive {quote(raw):,} demo AIN.')
                if input('Type BUY to simulate: ').strip()=='BUY':
                    ref=uuid.uuid4().hex
                    n,total,t=demo(ROOT/'shop-demo.sqlite',raw,ref)
                    print(f'Demo receipt {ref} | Demo buyer balance {total:,} AIN | Demo treasury {t:,}')
            except ValueError as ex:print(ex)

