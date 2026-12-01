import datetime as dt,json,math,urllib.request,concurrent.futures
from pathlib import Path
OUT=Path(__file__).resolve().parents[1]/'site'/'drivers.json'
SERIES={'inflation':('PN01273PM','monthly'),'fx':('PD04638PD','daily'),'oil':('PD04705XD','daily'),'construction':('PN01724AM','monthly'),'rate':('PD04722MM','monthly'),'copper':('PD04701XD','daily'),'publiccap':('PN02210FM','monthly')}
def fetch(spec):
 code,freq=spec
 now=dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))).date()
 start=now-dt.timedelta(days=65 if freq=='daily' else 450)
 fmt='%Y-%m-%d' if freq=='daily' else '%Y-%m'
 url=f'https://estadisticas.bcrp.gob.pe/estadisticas/series/api/{code}/json/{start.strftime(fmt)}/{now.strftime(fmt)}/esp'
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 AlertaEstrategica/1.0','Accept':'application/json'})
 with urllib.request.urlopen(req,timeout=30) as response:
  data=json.load(response)
 points=[]
 for p in data.get('periods',[]):
  try:
   v=float(p['values'][0])
   if math.isfinite(v): points.append({'period':p['name'],'value':v})
  except (ValueError,TypeError,KeyError,IndexError): continue
 if not points: raise ValueError('sin datos validos')
 return {'code':code,'frequency':freq,'points':points[-(40 if freq=='daily' else 13):],'error':None,'fetched_at':dt.datetime.now(dt.timezone.utc).isoformat()}
def main():
 try: previous=json.loads(OUT.read_text()).get('series',{})
 except (OSError,ValueError): previous={}
 result={}
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
  jobs={k:pool.submit(fetch,v) for k,v in SERIES.items()}
  for k,job in jobs.items():
   try: result[k]=job.result()
   except Exception as exc:
    result[k]={**previous.get(k,{'code':SERIES[k][0],'frequency':SERIES[k][1],'points':[]}),'error':type(exc).__name__}
    print(k,type(exc).__name__)
 OUT.write_text(json.dumps({'updated_at':dt.datetime.now(dt.timezone.utc).isoformat(),'series':result},ensure_ascii=False,indent=2)+'\n')
 print('Series validas:',sum(not x.get('error') for x in result.values()),'/',len(SERIES))
if __name__=='__main__': main()
