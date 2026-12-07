"""Example only: run from AE with DS_API_URL and DS_API_KEY in its environment."""
import os
import httpx
import pandas as pd


def request_ds(path, params):
    base = os.environ['DS_API_URL'].rstrip('/')
    response = httpx.get(base+path,params=params,headers={'x-service-key':os.environ['DS_API_KEY']},timeout=30)
    response.raise_for_status()
    return response.json()


def menu_daily(start_date, end_date):
    data = request_ds('/analytics/menu-daily', {'start_date':start_date,'end_date':end_date})
    return pd.DataFrame(data['rows']), data['is_synthetic']


def dashboard(start_date, end_date):
    return request_ds('/analytics/dashboard', {'start_date':start_date,'end_date':end_date})
