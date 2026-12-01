"""Recolector de titulares públicos. No verifica los hechos."""
import concurrent.futures, datetime as dt, email.utils, hashlib, json, re, unicodedata, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'site'/'alertas.json'
STATUS=ROOT/'site'/'estado.json'
QUERIES=[
 ('Perú','(UNACEM OR Pacasmayo OR Yura OR "Cementos Inka" OR ASOCEM) (cemento OR clinker OR concreto OR OPA) when:7d','es-419','PE','PE:es-419'),
 ('Perú','(cemento OR concreto OR clinker) (Perú OR peruano) (precios OR importaciones OR despachos OR construcción) when:7d','es-419','PE','PE:es-419'),
 ('Latinoamérica','(Cemex OR Argos OR Holcim OR "Loma Negra" OR Votorantim) (cemento OR concreto OR adquisición OR EBITDA) when:7d','es-419','MX','MX:es-419'),
 ('Global','(Holcim OR "Heidelberg Materials" OR CRH OR Cemex OR "Titan Cement") (cement OR clinker OR acquisition OR earnings OR capacity) when:7d','en-US','US','US:en')]
COMPANIES=[('unacem','Grupo UNACEM'),('pacasmayo','Cementos Pacasmayo'),('holcim','Holcim'),('yura','Yura'),('cementos inka','Cementos Inka'),('cemex','Cemex'),('argos','Cementos Argos'),('heidelberg','Heidelberg Materials'),('votorantim','Votorantim'),('loma negra','Loma Negra'),('crh','CRH'),('titan cement','Titan Cement'),('asocem','ASOCEM')]
def norm(s): return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKD',s.lower()).encode('ascii','ignore').decode()))
def has(t,words): return any(re.search(r'\b'+re.escape(w)+r'\b',t) for w in words)
def classify(title,region):
 t=norm(title); company=' / '.join(v for k,v in COMPANIES if has(t,[k])) or 'Mercado cementero'
 if has(t,['opa','adquisicion','acquisition','merger','fusion','takeover','expansion','capacity','capacidad','planta','inversion','investment']):
  cat='M&A y expansión'; impact='Verificar alcance, inversión, capacidad y posible efecto competitivo.'
 elif has(t,['ebitda','earnings','resultados','profits','profit','utilidad','margen','revenue','ingresos','quarter','trimestre','dividendos']):
  cat='Resultados financieros'; impact='Contrastar cifras, periodo y factores de rentabilidad con el reporte oficial.'
 elif has(t,['carbon','co2','emisiones','decarbonization','descarbonizacion','energia','energy','climate','reciclaje']):
  cat='Sostenibilidad y tecnología'; impact='Examinar posibles efectos en costos energéticos, emisiones y competitividad.'
 else:
  cat='Mercado y competencia'; impact='Contrastar precios, demanda y volúmenes con datos oficiales.'
 priority='Alta' if region=='Perú' and (cat in ['M&A y expansión','Resultados financieros'] or has(t,['precios','importaciones','despachos'])) else 'Media'
 return company,cat,priority,'Hipótesis de seguimiento: '+impact
def parse(raw,region,now):
 out=[]
 root=ET.fromstring(raw)
 channel=root.find('channel')
 if channel is None: raise ValueError('RSS sin canal')
 for node in channel.findall('item'):
  title=(node.findtext('title') or '').strip(); url=(node.findtext('link') or '').strip(); source=(node.findtext('source') or 'Medio sin identificar').strip()
  if title.endswith(' - '+source): title=title[:-len(source)-3].strip()
  if not title or len(title)>600 or urllib.parse.urlparse(url).scheme not in ('http','https'): continue
  try:
   d=email.utils.parsedate_to_datetime(node.findtext('pubDate') or '')
   if d.tzinfo is None: d=d.replace(tzinfo=dt.timezone.utc)
   if d<now-dt.timedelta(days=8) or d>now+dt.timedelta(hours=1): continue
  except (ValueError,TypeError,OverflowError): continue
  company,cat,priority,impact=classify(title,region)
  if not has(norm(title),['cemento','cement','cementos','clinker','concreto','concrete','cementera','cementeras']) and company=='Mercado cementero': continue
  out.append(dict(id='rss-'+hashlib.sha256(norm(title).encode()).hexdigest()[:24],title=title,company=company,date=d.astimezone(dt.timezone(dt.timedelta(hours=-5))).date().isoformat(),published_at=d.astimezone(dt.timezone.utc).isoformat(),category=cat,priority=priority,region=region,source=source,url=url,impact=impact,verification='Pendiente de contraste'))
 return out
def fetch(q):
 region,query,hl,gl,ceid=q
 url='https://news.google.com/rss/search?'+urllib.parse.urlencode(dict(q=query,hl=hl,gl=gl,ceid=ceid))
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 RadarCementero/1.0'})
 with urllib.request.urlopen(req,timeout=25) as r: raw=r.read(4000000)
 return parse(raw,region,dt.datetime.now(dt.timezone.utc))
def main():
 old=json.loads(DATA.read_text()); seen={norm(x['title']) for x in old}; urls={x['url'] for x in old}; new=[]; errors=[]; successful=0
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for q,f in zip(QUERIES,[pool.submit(fetch,q) for q in QUERIES]):
   try: items=f.result(); successful+=1
   except Exception as e: errors.append(q[0]+': '+type(e).__name__); continue
   for a in items:
    key=norm(a['title'])
    if key in seen or a['url'] in urls: continue
    seen.add(key); urls.add(a['url']); new.append(a)
 combined=sorted(old+new,key=lambda x:x.get('published_at',x['date']),reverse=True)[:2000]
 DATA.write_text(json.dumps(combined,ensure_ascii=False,indent=2)+'\n')
 STATUS.write_text(json.dumps(dict(last_attempt_utc=dt.datetime.now(dt.timezone.utc).isoformat(),successful_queries=successful,total_queries=len(QUERIES),new_records=len(new),errors=errors,mode='RSS; titulares pendientes de contraste'),ensure_ascii=False,indent=2)+'\n')
 print(f'{successful}/{len(QUERIES)} consultas, {len(new)} novedades, {len(combined)} registros')
 if not successful: print('AVISO: ninguna fuente accesible; se conserva la base anterior.')
if __name__=='__main__': main()
