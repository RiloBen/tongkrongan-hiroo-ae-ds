"""Opt-in MySQL demo seed. Never writes to an existing operational database."""
import argparse, os
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv
from src.pipeline import ROOT

def seed(folder):
    import mysql.connector
    load_dotenv(ROOT/'.env')
    name=os.environ['DB_NAME']
    if not name.endswith('_demo') or os.getenv('DS_DATA_SOURCE')!='demo_db': raise ValueError('Requires a separate DB ending _demo and DS_DATA_SOURCE=demo_db')
    conn=mysql.connector.connect(host=os.environ['DB_HOST'],port=int(os.getenv('DB_PORT','3306')),database=name,user=os.environ['DEMO_SEED_USER'],password=os.environ['DEMO_SEED_PASSWORD'],connection_timeout=5,ssl_ca=os.getenv('DB_SSL_CA') or None,ssl_verify_cert=bool(os.getenv('DB_SSL_CA')))
    try:
        cur=conn.cursor(); conn.start_transaction()
        for table in ['shifts','orders','order_items','payments','reservations','reservation_items','reservation_transactions','reservation_status_history']:
            cur.execute(f'SELECT COUNT(*) FROM {table}');
            if cur.fetchone()[0]: raise ValueError(f'{table} is not empty; seed aborted')
        m=pd.read_csv(Path(folder)/'menus.csv'); cur.execute('SELECT id,name,category,price FROM menus'); actual={r[0]:(r[1],r[2],float(r[3])) for r in cur.fetchall()}
        if set(actual)!=set(m.id): raise ValueError('Demo menu IDs differ from catalog')
        for r in m.itertuples():
            if actual.get(r.id)!=(r.name,r.category,float(r.price)): raise ValueError(f'Catalog mismatch for menu {r.id}')
        cur.execute("SELECT u.id FROM users u JOIN roles r ON r.id=u.role_id WHERE u.id=3 AND r.name='cashier' AND u.is_active=1")
        if cur.fetchone() is None: raise ValueError('Active demo cashier id 3 required')
        for table in ['shifts','orders','order_items','payments','reservations','reservation_items','reservation_transactions','reservation_status_history']:
            df=pd.read_csv(Path(folder)/f'{table}.csv'); cols=list(df.columns)
            # Avoid pandas NaN/float integer artifacts for nullable foreign keys.
            rows=[tuple(None if pd.isna(v) else v.item() if hasattr(v,'item') else v for v in row) for row in df.itertuples(index=False,name=None)]
            sql=f"INSERT INTO `{table}` ({','.join('`'+c+'`' for c in cols)}) VALUES ({','.join(['%s']*len(cols))})"
            cur.executemany(sql,rows)
        conn.commit(); print('Synthetic demo rows inserted; never reuse this DB as actual.')
    except Exception:
        conn.rollback(); raise
    finally: conn.close()
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--input',default=str(ROOT/'data/demo')); p.add_argument('--confirm-demo-only',action='store_true'); a=p.parse_args()
    if not a.confirm_demo_only: p.error('Explicit --confirm-demo-only required')
    seed(a.input)
