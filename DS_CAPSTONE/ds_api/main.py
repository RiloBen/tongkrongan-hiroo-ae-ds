from fastapi import FastAPI
from ds_api.router import router
app=FastAPI(title='Hiroo POS — Analytics API',version='2.1.0')
app.include_router(router)
@app.get('/health')
def health(): return {'status':'ok'}
