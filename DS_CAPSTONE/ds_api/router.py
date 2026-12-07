import os, secrets, logging
from datetime import date, timedelta
from fastapi import APIRouter, Header, HTTPException, Depends, Query
from ds_api.database import load_source
from src.pipeline import prepare, summarize, records
from src.reservations import summarize_reservations

router=APIRouter(prefix='/analytics',tags=['Data Science'])
log=logging.getLogger(__name__)

def authorize(x_service_key: str = Header(default='')):
    expected=os.getenv('DS_API_KEY','')
    if not expected: raise HTTPException(503,'DS_API_KEY is not configured')
    if not secrets.compare_digest(x_service_key,expected): raise HTTPException(401,'Invalid service key')

def fetch(start_date,end_date):
    if end_date<start_date or (end_date-start_date).days>366: raise HTTPException(422,'Date range must be 1–367 days')
    try:
        tables,source,events=load_source()
        result, frames = summarize(prepare(tables),start_date,end_date,source,events)
        result['sales_scope'] = 'pos_orders_only'
        result['reservations'] = summarize_reservations(tables,start_date,end_date,source)
        return result, frames
    except Exception:
        log.exception('Analytics source or processing failure')
        raise HTTPException(503,'Analytics data unavailable; check server configuration and schema')

@router.get('/dashboard',dependencies=[Depends(authorize)])
def dashboard(start_date:date,end_date:date):
    return fetch(start_date,end_date)[0]

@router.get('/daily-report',dependencies=[Depends(authorize)])
def daily_report(business_date:date):
    result,frames=fetch(business_date,business_date)
    return dict(data_source=result['data_source'],is_synthetic=result['is_synthetic'],business_date=str(business_date),kpi=result['kpi'],payments=result['payments'],transactions=records(frames['transactions_clean']))

@router.get('/menu-daily',dependencies=[Depends(authorize)])
def menu_daily(start_date:date,end_date:date):
    result,frames=fetch(start_date,end_date)
    return dict(data_source=result['data_source'],is_synthetic=result['is_synthetic'],period=result['period'],rows=records(frames['menu_daily_reference']))

@router.get('/reservations', dependencies=[Depends(authorize)])
def reservations(start_date: date, end_date: date):
    return fetch(start_date, end_date)[0]['reservations']
