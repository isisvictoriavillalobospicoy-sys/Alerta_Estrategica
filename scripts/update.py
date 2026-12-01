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

# Relevance gate: a sector/entity signal AND a strategic event signal are required.
SECTOR=['cemento','cement','cementos','cementera','cementeras','clinker','concrete','hormigon','ready mix','aggregates','aridos']
AMBIGUOUS={'pacasmayo','yura','argos','crh'}
NOISE=[
 'sicario','sicarios','mototaxista','asesinato','homicidio','balean','robo','ladrones','policial','feminicidio',
 'catedra','scholarship','becas','alumnos','estudiantes','sponsoreo','patrocinio deportivo','sponsorship','river plate','donacion','dona','visita guiada',
 'stock price news quote','stock price news quote and history','interactive stock chart','latest stock news and headlines','stock forecast','analyst predictions','premarket','before xetra trading',
 'is cemex a buy','should drive upside','earning headwinds','earnings headwinds','stock estimates cut','earnings call transcript','can cemex sustain','preferencial de sura',
 'fired because','wore a skirt','aniversario','anos de olavarria','comision de sostenibilidad','fabrica de morata','jovenes de jerez'
]
EVENTS=[
 ('M&A y expansión',['opa','oferta publica de adquisicion','adquisicion','adquiere','adquirir','adquisiciones','acquisition','acquire','acquires','acquiring','merger','fusion','takeover','takes control','toma control','control de cementos','participacion en cementos','acciones de cementos','acciones logro comprar','comprara','comprar','desinversion','divestment','expansion','expand','expande','ampliacion de planta','nueva planta','new plant','capacidad productiva','production capacity','capex','inversion','investment','integracion de nuevos activos','manufacture for','produccion para','cierre de planta','plant closure','director independiente','gerencia corporativa','chief executive','ceo','cfo']),
 ('Resultados financieros',['ebitda','reports earnings','reports q3','reports q4','reports q1','reports q2','reporta resultados','resultados financieros','resultados trimestrales','utilidad neta','margen operativo','operating margin','net profit','net income','dividendo','dividend','revenue','ingresos consolidados']),
 ('Sostenibilidad y tecnología',['descarbonizacion','decarbonization','carbon capture','captura de carbono','arcilla calcinada','calcined clay','combustibles alternativos','alternative fuels','emisiones de co2','emisiones de carbono','inteligencia artificial','artificial intelligence','prospeccion comercial','eficiencia energetica','energy efficiency']),
 ('Mercado y competencia',['precio','precios','price increase','price increases','cement prices','ventas de cemento','cement sales','caida de las ventas','despacho','despachos','importaciones','imports','exportaciones','exports','cuota de mercado','market share','demanda de cemento','cement demand','costos de produccion','production costs','antidumping','antitrust','libre competencia','competencia economica','abastecimiento de cemento','cement shortage','escasez de cemento'])
]
def company_matches(t):
 sector=has(t,SECTOR)
 matches=[]
 for k,v in COMPANIES:
  if not has(t,[k]): continue
  if k in AMBIGUOUS:
   # Pacasmayo, Yura and Argos can refer to geography/other companies.
   if k=='pacasmayo' and not (has(t,['cementos pacasmayo','cemento pacasmayo','holcim']) or (sector and has(t,['empresa','cementera']))): continue
   if k=='yura' and not (has(t,['cementos yura','cemento yura','yura sa','cementera yura']) or (sector and has(t,['empresa','cementera']))): continue
   if k=='argos' and not (has(t,['cementos argos','cemento argos','argos cement']) or (sector and not has(t,['grupo argos','grupo sura']))): continue
   if k=='crh' and not (sector or has(t,['crh plc','crh to acquire','crh comprara','crh adquiere','karreman quarries'])): continue
  matches.append(v)
 return matches
def strategic_topic(t):
 for category,terms in EVENTS:
  if has(t,terms): return category
 return None
def relevant(title):
 t=norm(title)
 if has(t,NOISE): return False
 # Market quotes without a substantive business event, not financial results.
 if re.search(r'\bstock\b.*\b(?:eur|premarket|quote|gains)\b',t): return False
 return bool((company_matches(t) or has(t,SECTOR)) and strategic_topic(t))
def group_key(a):
 t=norm(a['title'])
 # Only merge known strongly identifiable equivalent stories, not whole companies.
 if has(t,['crh']) and has(t,['karreman quarries','brisbane']) and has(t,['acquire','acquisition','comprara','adquisicion','adquiere']): return 'crh-karreman-brisbane-acquisition'
 if has(t,['holcim','huaxin']) and has(t,['huaxin']) and has(t,['philippines','filipinas']) and has(t,['control','acquisition','adquisicion']): return 'huaxin-holcim-philippines-control'
 if has(t,['holcim']) and has(t,['pacasmayo']) and has(t,['93 65']): return 'holcim-pacasmayo-stake-93-65'
 return None
def source_score(a):
 s=norm(a.get('source',''))
 if s in ['business wire','pr newswire','globe newswire']: return 4
 if s in ['gestion','reuters','bloomberg','infobae','cemnet com','agg net','construction demolition recycling','el economista','larepublica co','revista construir']: return 3
 return 1
def dedup_events(items):
 chosen={}; result=[]
 for a in items:
  key=group_key(a)
  if not key: result.append(a); continue
  if key not in chosen or source_score(a)>source_score(chosen[key]): chosen[key]=a
 return result+list(chosen.values())
def quality_tests():
 bad=[
 'La Libertad: sicarios balean a mototaxista y muere camino al hospital en Pacasmayo',
 'Cátedra Cemex impulsa el futuro de la arquitectura desde las aulas',
 'Holcim AG Stock Price, News, Quote & History',
 'Yura: nueva planta de tratamiento de aguas en el distrito',
 '159 años de Olavarría: del campamento en el Tapalqué a la ciudad del cemento',
 'Preferencial de Sura y de Argos, entre las más llamativas para invertir la prima de Navidad']
 good=[
 'Holcim aumenta su participación en Cementos Pacasmayo al 93,65 %',
 'CRH to acquire Karreman Quarries in Australia',
 'Diego Macera se incorpora como director independiente de Grupo UNACEM',
 'Cementos Pacasmayo multiplica por cinco su capacidad de prospección comercial con inteligencia artificial',
 'FUERTE CAÍDA DE LAS VENTAS DE CEMENTO LOMA NEGRA',
 'Holcim reports Q3 results, acquires Burdett Group',
 'Suben los precios del cemento en Perú']
 for t in bad: assert not relevant(t), 'Falso positivo: '+t
 for t in good: assert relevant(t), 'Falso negativo: '+t

def classify(title,region):
 t=norm(title); company=' / '.join(company_matches(t)) or 'Mercado cementero'
 cat=strategic_topic(t) or 'Mercado y competencia'
 impacts={'M&A y expansión':'Contrastar alcance, inversión, control y efecto competitivo con el anuncio oficial.','Resultados financieros':'Contrastar cifras, periodo y factores de rentabilidad con el reporte oficial.','Sostenibilidad y tecnología':'Evaluar posibles efectos en eficiencia, costos, emisiones o productividad comercial.','Mercado y competencia':'Contrastar precios, demanda, volúmenes y participación con datos oficiales.'}
 priority='Alta' if (region=='Perú' or has(t,['unacem','cementos pacasmayo','cementos yura','cementos inka'])) and cat in ['M&A y expansión','Resultados financieros','Mercado y competencia'] else 'Media'
 return company,cat,priority,'Hipótesis de seguimiento: '+impacts[cat]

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
  if not relevant(title): continue
  company,cat,priority,impact=classify(title,region)
  out.append(dict(id='rss-'+hashlib.sha256(norm(title).encode()).hexdigest()[:24],title=title,company=company,date=d.astimezone(dt.timezone(dt.timedelta(hours=-5))).date().isoformat(),published_at=d.astimezone(dt.timezone.utc).isoformat(),category=cat,priority=priority,region=region,source=source,url=url,impact=impact,verification='Pendiente de contraste'))
 return out
def fetch(q):
 region,query,hl,gl,ceid=q
 url='https://news.google.com/rss/search?'+urllib.parse.urlencode(dict(q=query,hl=hl,gl=gl,ceid=ceid))
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 RadarCementero/1.0'})
 with urllib.request.urlopen(req,timeout=25) as r: raw=r.read(4000000)
 return parse(raw,region,dt.datetime.now(dt.timezone.utc))
def main():
 quality_tests()
 previous=json.loads(DATA.read_text())
 old=[]
 for a in previous:
  if not relevant(a['title']): continue
  a['company'],a['category'],a['priority'],a['impact']=classify(a['title'],a['region'])
  old.append(a)
 removed=len(previous)-len(old)
 seen={norm(x['title']) for x in old}; urls={x['url'] for x in old}; new=[]; errors=[]; successful=0
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for q,f in zip(QUERIES,[pool.submit(fetch,q) for q in QUERIES]):
   try: items=f.result(); successful+=1
   except Exception as e: errors.append(q[0]+': '+type(e).__name__); continue
   for a in items:
    key=norm(a['title'])
    if key in seen or a['url'] in urls: continue
    seen.add(key); urls.add(a['url']); new.append(a)
 deduped=dedup_events(old+new)
 duplicates=len(old)+len(new)-len(deduped)
 combined=sorted(deduped,key=lambda x:x.get('published_at',x['date']),reverse=True)[:2000]
 DATA.write_text(json.dumps(combined,ensure_ascii=False,indent=2)+'\n')
 STATUS.write_text(json.dumps(dict(last_attempt_utc=dt.datetime.now(dt.timezone.utc).isoformat(),successful_queries=successful,total_queries=len(QUERIES),new_records=sum(a in combined for a in new),removed_irrelevant=removed,merged_duplicates=duplicates,errors=errors,mode='RSS; filtro de relevancia estratégica v2; titulares pendientes de contraste'),ensure_ascii=False,indent=2)+'\n')
 print(f'{successful}/{len(QUERIES)} consultas, {removed} descartes históricos, {duplicates} duplicados de evento, {len(combined)} registros finales')
 if not successful: print('AVISO: ninguna fuente accesible; se conserva la base anterior.')
if __name__=='__main__': main()
