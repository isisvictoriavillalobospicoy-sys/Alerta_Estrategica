"""Recolector de titulares públicos. No verifica los hechos."""
import concurrent.futures, datetime as dt, email.utils, hashlib, json, re, unicodedata, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'site'/'alertas.json'
STATUS=ROOT/'site'/'estado.json'

# Separate company and topic queries avoid overcrowding a single feed.
# Index searches are not equivalent to a direct crawl of every official site.
CAPITAL='(recompra OR readquisición OR recompras OR dividendos OR deuda OR "asignación de capital" OR buyback OR repurchase OR dividend OR refinancing)'
BUSINESS='(adquisición OR OPA OR EBITDA OR resultados OR precios OR inversión OR capacidad OR acquisition OR earnings OR expansion OR capex)'
QUERIES=[]
def query(region,q):
 lang,gl,ceid={'Perú':('es-419','PE','PE:es-419'),'Latinoamérica':('es-419','CO','CO:es-419'),'Global':('en-US','US','US:en')}[region]
 QUERIES.append((region,q+' when:30d',lang,gl,ceid))
for region,issuer in [
 ('Perú','(UNACEM OR "Cementos Pacasmayo")'),
 ('Perú','("Cementos Yura" OR "Cementos Inka" OR "Cementos Selva" OR "Caliza Cemento Inca")'),
 ('Latinoamérica','("Cementos Argos" OR "Grupo Argos")'),
 ('Latinoamérica','(Cemex OR "Loma Negra" OR Votorantim OR "Cemento Melón")'),
 ('Latinoamérica','("Cementos Progreso" OR "Cementos Fortaleza" OR "Cementos Moctezuma" OR "Cemento Polpaico")'),
 ('Global','(Holcim OR Amrize OR "Heidelberg Materials")'),
 ('Global','(CRH OR "Titan Cement" OR "UltraTech Cement" OR "Taiheiyo Cement")'),
 ('Global','("Buzzi" OR "Vicat" OR "Martin Marietta" OR "Vulcan Materials")')]:
 query(region,issuer+' '+CAPITAL)
 query(region,issuer+' '+BUSINESS)
for region,q in [
 ('Perú','(cemento OR clinker OR concreto) (Perú OR peruano) (precios OR demanda OR importaciones OR despachos OR antidumping OR competencia)'),
 ('Perú','(site:smv.gob.pe OR site:asocem.org.pe OR site:bcrp.gob.pe OR site:gob.pe) (cemento OR UNACEM OR Pacasmayo OR clinker)'),
 ('Latinoamérica','(site:argos.co OR site:grupoargos.com OR site:superfinanciera.gov.co) (recompra OR readquisición OR dividendos OR EBITDA OR adquisición OR resultados)'),
 ('Perú','(site:unacem.com OR site:unacemcorp.com OR site:cementospacasmayo.com.pe) '+BUSINESS),
 ('Latinoamérica','(site:cemex.com OR site:argos.co OR site:lomanegra.com OR site:votorantimcimentos.com) '+BUSINESS),
 ('Global','(site:holcim.com OR site:heidelbergmaterials.com OR site:crh.com OR site:amrize.com) ('+CAPITAL[1:-1]+' OR acquisition OR earnings OR capacity)'),
 ('Global','(cement OR clinker OR concrete OR aggregates) (antitrust OR tariffs OR imports OR decarbonization OR capacity OR carbon capture)'),
 ('Latinoamérica','(cemento OR clinker OR concreto) (precios OR demanda OR producción OR importaciones OR descarbonización OR combustibles alternativos)')]:
 query(region,q)
# A maintained source registry. An RSS label alone is not proof of a primary announcement.
OFFICIAL_DOMAINS=['argos.co','grupoargos.com','superfinanciera.gov.co','smv.gob.pe','bvl.com.pe','asocem.org.pe','bcrp.gob.pe','gob.pe','unacem.com','unacemcorp.com','cementospacasmayo.com.pe','cemex.com','holcim.com','heidelbergmaterials.com','crh.com','amrize.com','lomanegra.com','votorantimcimentos.com','titancement.com','buzzi.com','vicat.com','ultratechcement.com','sec.gov','fne.gob.cl','indecopi.gob.pe','inegi.org.mx','dane.gov.co']
MEDIA_DOMAINS=['reuters.com','bloomberg.com','gestion.pe','elcomercio.pe','semanaeconomica.com','larepublica.co','valoraanalitik.com','portafolio.co','eleconomista.com.mx','eleconomista.es','cemnet.com','globalcement.com','worldcement.com','agg-net.com','constructiondive.com','businesswire.com','prnewswire.com','globenewswire.com','infobae.com','revistaconstruir.com','revistaeconomia.com','reforma.com','df.cl','ambito.com','cronista.com','marketscreener.com','thedailystar.net','cdrecycler.com']
MEDIA_NAMES=['reuters','bloomberg','gestion','el comercio','semana economica','larepublica co','la republica','valora analitik','portafolio','el economista','cemnet com','global cement','world cement','agg net','construction demolition recycling','business wire','pr newswire','globe newswire','infobae','revista construir','revista economia','reforma','diario financiero','ambito','el cronista','www marketscreener com','the daily star']
def host(url):
 try: return (urllib.parse.urlparse(url).hostname or '').lower().rstrip('.')
 except ValueError: return ''
def domain_in(h,domains): return any(h==d or h.endswith('.'+d) for d in domains)
def tier(source,source_url='',url=''):
 h=host(source_url) or host(url)
 if domain_in(h,OFFICIAL_DOMAINS): return 'Fuente oficial indexada'
 if domain_in(h,MEDIA_DOMAINS) or norm(source) in MEDIA_NAMES: return 'Medio seleccionado'
 return 'Fuente no admitida'

COMPANIES=[('grupo argos','Grupo Argos'),('amrize','Amrize'),('ultratech cement','UltraTech Cement'),('cementos progreso','Cementos Progreso'),('cementos moctezuma','Cementos Moctezuma'),('cementos fortaleza','Cementos Fortaleza'),('cemento polpaico','Polpaico'),('buzzi','Buzzi'),('vicat','Vicat'),('martin marietta','Martin Marietta'),('vulcan materials','Vulcan Materials'),('unacem','Grupo UNACEM'),('pacasmayo','Cementos Pacasmayo'),('holcim','Holcim'),('yura','Yura'),('cementos inka','Cementos Inka'),('cemex','Cemex'),('argos','Cementos Argos'),('heidelberg','Heidelberg Materials'),('votorantim','Votorantim'),('loma negra','Loma Negra'),('crh','CRH'),('titan cement','Titan Cement'),('asocem','ASOCEM')]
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
 ('Asignación de capital',['recompra','recompras','readquisicion','readquisiciones','recomprar','recomprado','recomprara','buyback','buybacks','share repurchase','repurchase','repurchases','dividendo','dividendos','dividend','dividends','asignacion de capital','capital allocation','emision de bonos','bond issuance','refinanciacion','refinancing','desapalancamiento','deleveraging','amortizacion de deuda','venta de acciones','vendio acciones','vende acciones','sold shares','reduccion de capital','capital reduction']),
 ('Gobierno corporativo',['director independiente','gerencia corporativa','chief executive','ceo','cfo','junta directiva','board appointment','nombramiento','designacion']),
 ('M&A y expansión',['opa','oferta publica de adquisicion','adquisicion','adquiere','adquirir','adquisiciones','acquisition','acquire','acquires','acquiring','merger','fusion','takeover','takes control','toma control','control de cementos','participacion en cementos','acciones de cementos','acciones logro comprar','comprara','comprar','desinversion','divestment','expansion','expand','expande','ampliacion de planta','nueva planta','new plant','capacidad productiva','production capacity','capex','inversion','investment','integracion de nuevos activos','manufacture for','produccion para','cierre de planta','plant closure','director independiente','gerencia corporativa','chief executive','ceo','cfo']),
 ('Resultados financieros',['ebitda','reports earnings','reports q3','reports q4','reports q1','reports q2','reporta resultados','resultados financieros','resultados trimestrales','utilidad neta','margen operativo','operating margin','net profit','net income','dividendo','dividend','revenue','ingresos consolidados']),
 ('Sostenibilidad y tecnología',['descarbonizacion','decarbonization','carbon capture','captura de carbono','arcilla calcinada','calcined clay','combustibles alternativos','alternative fuels','emisiones de co2','emisiones de carbono','inteligencia artificial','artificial intelligence','prospeccion comercial','eficiencia energetica','energy efficiency']),
 ('Mercado y competencia',['precio','precios','price increase','price increases','cement prices','ventas de cemento','cement sales','caida de las ventas','despacho','despachos','importaciones','imports','exportaciones','exports','cuota de mercado','market share','demanda de cemento','cement demand','costos de produccion','production costs','antidumping','antitrust','libre competencia','competencia economica','abastecimiento de cemento','cement shortage','escasez de cemento','cement production','produccion de cemento','cement shipments','shipment volumes','volumenes de cemento','cement volumes','arancel','aranceles','tariffs','investigacion antimonopolio','competition authority','cartel'])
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
   if k=='argos' and not (has(t,['cementos argos','cemento argos','argos cement','cemargos']) or (sector and not has(t,['grupo argos','grupo sura']))): continue
   if k=='crh' and not (sector or has(t,['crh plc','crh to acquire','crh comprara','crh adquiere','karreman quarries','crh announces','crh reports','crh share','crh buyback'])): continue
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
 # Event-specific clusters retain separate stages of the same program.
 date=a.get('date','')
 if has(t,['grupo argos']):
  if '2026-11-19'<=date<='2026-11-22' and has(t,['cementos argos','cemargos']) and has(t,['vendio','vende','venta','sold shares','flotante']): return 'grupoargos-sale-nov19'
  if '2026-11-18'<=date<='2026-11-19' and has(t,['recompra','readquisicion','recompras','recomprar']) and has(t,['150 000','149 200','segunda','segunda oferta']): return 'grupoargos-award-nov18'
  if '2026-11-03'<=date<='2026-11-06' and has(t,['recompra','readquisicion','recompras']) and has(t,['150 000','segunda']): return 'grupoargos-offer-nov04'
  if '2026-11-12'<=date<='2026-11-17' and has(t,['recompra','recomprar','readquisicion','participacion','flotante','ebitda']) and has(t,['cementos argos','cemargos','ace','resultados','ebitda','recompra','readquisicion','participacion']): return 'grupoargos-results-nov12'
 if has(t,['cementos argos']) and not has(t,['grupo argos']) and '2026-11-11'<=date<='2026-11-13' and has(t,['ebitda','recompras','utilidad neta','recompra','distribuciones']): return 'cementosargos-results-nov11'
 if has(t,['olympic cement']) and has(t,['heidelberg']) and has(t,['manufacture','expand','produccion','acuerdo']): return 'heidelberg-olympic-cement'
 # Only merge known strongly identifiable equivalent stories, not whole companies.
 if has(t,['crh']) and has(t,['karreman quarries','brisbane']) and has(t,['acquire','acquisition','comprara','adquisicion','adquiere']): return 'crh-karreman-brisbane-acquisition'
 if has(t,['holcim','huaxin']) and has(t,['huaxin']) and has(t,['philippines','filipinas']) and has(t,['control','acquisition','adquisicion']): return 'huaxin-holcim-philippines-control'
 if has(t,['holcim']) and has(t,['pacasmayo']) and has(t,['93 65']): return 'holcim-pacasmayo-stake-93-65'
 return None
def source_score(a):
 if a.get('verification')=='Fuente primaria revisada': return 10
 if a.get('source_tier')=='Fuente oficial indexada': return 5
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
 'Grupo Argos avanza en ACE 1.0 con una readquisición de acciones por cerca de COP 150.000 millones',
 'Cementos Argos ejecuta recompras de acciones por COP 120.000 millones',
 'Grupo Argos vendió acciones de Cementos Argos para fortalecer su programa de recompras',
 'Amrize announces share repurchase program',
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
 impacts={'Asignación de capital':'Analizar disciplina financiera, retorno a accionistas, liquidez y capacidad de inversión frente a pares.','Gobierno corporativo':'Evaluar continuidad estratégica, cambios de liderazgo y ejecución del plan.','M&A y expansión':'Contrastar alcance, inversión, control y efecto competitivo con el anuncio oficial.','Resultados financieros':'Contrastar cifras, periodo y factores de rentabilidad con el reporte oficial.','Sostenibilidad y tecnología':'Evaluar posibles efectos en eficiencia, costos, emisiones o productividad comercial.','Mercado y competencia':'Contrastar precios, demanda, volúmenes y participación con datos oficiales.'}
 priority='Alta' if cat=='Asignación de capital' or (region=='Perú' or has(t,['unacem','cementos pacasmayo','cementos yura','cementos inka'])) and cat in ['M&A y expansión','Resultados financieros','Mercado y competencia','Asignación de capital','Gobierno corporativo'] else 'Media'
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
   if d<now-dt.timedelta(days=31) or d>now+dt.timedelta(hours=1): continue
  except (ValueError,TypeError,OverflowError): continue
  source_node=node.find('source')
  source_url=source_node.get('url','') if source_node is not None else ''
  quality=tier(source,source_url,url)
  if quality=='Fuente no admitida' or not relevant(title): continue
  company,cat,priority,impact=classify(title,region)
  out.append(dict(id='rss-'+hashlib.sha256(norm(title).encode()).hexdigest()[:24],title=title,company=company,date=d.astimezone(dt.timezone(dt.timedelta(hours=-5))).date().isoformat(),published_at=d.astimezone(dt.timezone.utc).isoformat(),category=cat,priority=priority,region=region,source=source,url=url,impact=impact,source_url=source_url,source_tier=quality,verification='Pendiente de lectura del original' if quality=='Fuente oficial indexada' else 'Pendiente de contraste primario'))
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
  if a.get('verification')=='Fuente primaria revisada':
   old.append(a); continue
  quality=tier(a.get('source',''),a.get('source_url',''),a['url'])
  if quality=='Fuente no admitida' or not relevant(a['title']): continue
  a['company'],a['category'],a['priority'],a['impact']=classify(a['title'],a['region'])
  a['source_tier']=quality
  a['verification']='Pendiente de lectura del original' if quality=='Fuente oficial indexada' else 'Pendiente de contraste primario'
  old.append(a)
 removed=len(previous)-len(old)
 curated=json.loads((ROOT/'scripts'/'curated.json').read_text())
 existing={a['id'] for a in curated}
 old=[a for a in old if a['id'] not in existing]+curated
 seen={norm(x['title']) for x in old}; urls={x['url'] for x in old}; new=[]; errors=[]; successful=0
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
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
 STATUS.write_text(json.dumps(dict(last_attempt_utc=dt.datetime.now(dt.timezone.utc).isoformat(),successful_queries=successful,total_queries=len(QUERIES),new_records=sum(a in combined for a in new),removed_irrelevant=removed,merged_duplicates=duplicates,errors=errors,mode='v3; fuentes seleccionadas; cobertura 30 días; fuentes primarias revisadas separadas'),ensure_ascii=False,indent=2)+'\n')
 print(f'{successful}/{len(QUERIES)} consultas, {removed} descartes históricos, {duplicates} duplicados de evento, {len(combined)} registros finales')
 if not successful: print('AVISO: ninguna fuente accesible; se conserva la base anterior.')
if __name__=='__main__': main()
