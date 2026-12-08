"""Read a consistent snapshot without importing credentials or customer details."""
import os
from pathlib import Path
import pandas as pd
from src.pipeline import FIELDS, ROOT, read_csv
from src.reservations import FIELDS as RESERVATION_FIELDS
from dotenv import load_dotenv
load_dotenv(ROOT/'.env')

def load_source():
    mode=os.getenv('DS_DATA_SOURCE','demo_csv')
    if mode=='demo_csv':
        folder=Path(os.getenv('DS_DEMO_DIR',str(ROOT/'data/demo')))
        return read_csv(folder),'synthetic_csv',pd.read_csv(folder/'events.csv') if (folder/'events.csv').exists() else None
    if mode not in ('demo_db','actual_db'): raise ValueError('Invalid DS_DATA_SOURCE')
    engine=os.getenv('DB_ENGINE','mysql')
    if mode=='actual_db' and os.environ['DB_NAME'].lower().endswith('_demo'): raise ValueError('Actual mode cannot use a demo database')
    if mode=='demo_db' and not os.environ['DB_NAME'].lower().endswith('_demo'): raise ValueError('Demo mode requires an isolated _demo database')
    config=dict(host=os.environ['DB_HOST'],port=int(os.getenv('DB_PORT','3306' if engine=='mysql' else '5432')),user=os.environ['DB_USER'],password=os.environ['DB_PASSWORD'])
    if engine=='mysql':
        import mysql.connector
        conn=mysql.connector.connect(**config,database=os.environ['DB_NAME'],connection_timeout=5,ssl_ca=os.getenv('DB_SSL_CA') or None,ssl_verify_cert=bool(os.getenv('DB_SSL_CA')))
    elif engine=='postgres':
        import psycopg
        conn=psycopg.connect(**config,dbname=os.environ['DB_NAME'],connect_timeout=5,sslmode=os.getenv('DB_SSLMODE','verify-full'))
    else: raise ValueError('Invalid DB_ENGINE')
    try:
        cur=conn.cursor()
        if engine=='mysql': cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ'); cur.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
        else: cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        tables={}
        for t,cols in {**FIELDS, **RESERVATION_FIELDS}.items():
            cur.execute(f"SELECT {', '.join(cols)} FROM {t}")
            tables[t]=pd.DataFrame(cur.fetchall(),columns=cols)
        conn.rollback()
        return tables, 'synthetic_db' if mode=='demo_db' else 'hiroo_actual_db', None
    finally: conn.close()
