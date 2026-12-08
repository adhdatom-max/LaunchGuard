import urllib.error
import os,json,sqlite3,time,urllib.request,html,threading
from pathlib import Path
from urllib.parse import urlparse,parse_qs,urlencode
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
ROOT=Path(__file__).resolve().parent
BASE='https://pro-api.coingecko.com/api/v3'
def db():
 c=sqlite3.connect(str(ROOT/'catalogue.db'),timeout=30); c.row_factory=sqlite3.Row; return c
def init():
 with db() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS tokens(mint TEXT PRIMARY KEY,name TEXT,symbol TEXT,coin_id TEXT,seen INTEGER); CREATE TABLE IF NOT EXISTS pools(address TEXT PRIMARY KEY,mint TEXT,dex TEXT,created TEXT,liquidity REAL,volume REAL,change REAL,seen INTEGER); CREATE TABLE IF NOT EXISTS ranking(mint TEXT PRIMARY KEY,rank INTEGER); CREATE TABLE IF NOT EXISTS verified(mint TEXT PRIMARY KEY,official_url TEXT,evidence TEXT); CREATE TABLE IF NOT EXISTS status(key TEXT PRIMARY KEY,value TEXT); CREATE TABLE IF NOT EXISTS token_info(mint TEXT PRIMARY KEY,launchpad TEXT,metadata TEXT,checked INTEGER); CREATE INDEX IF NOT EXISTS pools_mint ON pools(mint);''')
def developer_init():
 with db() as c:
  c.executescript("CREATE TABLE IF NOT EXISTS developer_index(mint TEXT PRIMARY KEY,wallet TEXT,checked INTEGER NOT NULL); CREATE INDEX IF NOT EXISTS developer_wallet ON developer_index(wallet);")
  for r in c.execute("SELECT mint,metadata,checked FROM token_info WHERE mint NOT IN (SELECT mint FROM developer_index)").fetchall():
   try: attrs=json.loads(r[1])
   except (ValueError,TypeError): continue
   if 'developer_address' in attrs: c.execute('INSERT OR IGNORE INTO developer_index VALUES (?,?,?)',(r[0],valid_wallet(attrs.get('developer_address')),r[2]))
def valid_wallet(value):
 import re
 return value if isinstance(value,str) and re.fullmatch('[1-9A-HJ-NP-Za-km-z]{32,44}',value) else None
def ingest_info(mint,payload):
 a=payload.get('data',{}).get('attributes',{})
 if a.get('address')!=mint: raise ValueError('Token metadata address mismatch')
 now=int(time.time())
 with db() as c:
  c.execute('INSERT OR REPLACE INTO token_info VALUES (?,?,?,?)',(mint,json.dumps(a.get('launchpad_details') or {}),json.dumps(a),now))
  c.execute('INSERT OR REPLACE INTO developer_index VALUES (?,?,?)',(mint,valid_wallet(a.get('developer_address')),now))
def enrich():
 with db() as c:
  rows=c.execute("SELECT t.mint FROM tokens t JOIN pools p ON p.mint=t.mint LEFT JOIN developer_index i ON i.mint=t.mint WHERE i.mint IS NULL GROUP BY t.mint ORDER BY MIN(p.created) DESC LIMIT 25").fetchall()
  retry=c.execute("SELECT mint FROM developer_index WHERE wallet IS NULL AND checked<? ORDER BY checked LIMIT 3",(int(time.time())-86400,)).fetchall()
 for r in list(rows)+list(retry):
  mint=r[0]
  try: ingest_info(mint,api('/onchain/networks/solana/tokens/'+mint+'/info'))
  except urllib.error.HTTPError as e:
   if e.code!=404: raise
   with db() as c:c.execute('INSERT OR REPLACE INTO developer_index VALUES (?,?,?)',(mint,None,int(time.time())))
  time.sleep(1)
def api(path):
 day=time.strftime('%Y-%m-%d',time.gmtime()); key='calls:'+day
 with db() as c:
  c.execute('BEGIN IMMEDIATE')
  n=int(get_status(key,c) or 0)
  if n>=int(os.environ.get('LG_DAILY_LIMIT','5000')):raise RuntimeError('Daily API budget reached')
  c.execute('INSERT OR REPLACE INTO status VALUES (?,?)',(key,str(n+1)))
 req=urllib.request.Request(BASE+path,headers={'x-cg-pro-api-key':os.environ['COINGECKO_API_KEY']})
 with urllib.request.urlopen(req,timeout=60) as r:return json.load(r)
def num(x):
 try:return float(x)
 except (TypeError,ValueError):return None
def status(k,v):
 with db() as c:c.execute('INSERT OR REPLACE INTO status VALUES (?,?)',(k,str(v)))
def get_status(key,c=None):
 if c is None:
  with db() as conn:return get_status(key,conn)
 row=c.execute('SELECT value FROM status WHERE key=?',(key,)).fetchone()
 return row[0] if row else None

def registry():
 coins=api('/coins/list?include_platform=true'); now=int(time.time()); mapping={}
 with db() as c:
  for x in coins:
   mint=(x.get('platforms') or {}).get('solana')
   if not mint:continue
   mapping[x['id']]=mint
   c.execute('INSERT INTO tokens VALUES (?,?,?,?,?) ON CONFLICT(mint) DO UPDATE SET name=excluded.name,symbol=excluded.symbol,coin_id=excluded.coin_id',(mint,x['name'],x['symbol'],x['id'],now))
def rankings():
 with db() as c:mapping={r['coin_id']:r['mint'] for r in c.execute('SELECT coin_id,mint FROM tokens WHERE coin_id IS NOT NULL')}
 ranked=api('/coins/markets?vs_currency=usd&category=solana-ecosystem&order=market_cap_desc&per_page=100&page=1')
 with db() as c:
  c.execute('DELETE FROM ranking')
  for i,x in enumerate(ranked,1):
   if x['id'] in mapping:c.execute('INSERT OR IGNORE INTO ranking VALUES (?,?)',(mapping[x['id']],i))
def collect(path):
 data=api(path); now=int(time.time()); meta={x['id']:x.get('attributes',{}) for x in data.get('included',[]) if x.get('type')=='token'}
 with db() as c:
  for p in data.get('data',[]):
   a=p['attributes']; rel=p['relationships']; tid=rel['base_token']['data']['id']; mint=tid.split('_',1)[-1]; m=meta.get(tid,{})
   c.execute('INSERT INTO tokens VALUES (?,?,?,?,?) ON CONFLICT(mint) DO UPDATE SET name=COALESCE(tokens.name,excluded.name),symbol=COALESCE(tokens.symbol,excluded.symbol)',(mint,m.get('name'),m.get('symbol') or a.get('name','').split(' / ')[0],None,now))
   c.execute('INSERT OR REPLACE INTO pools VALUES (?,?,?,?,?,?,?,?)',(a['address'],mint,rel['dex']['data']['id'],a.get('pool_created_at'),num(a.get('reserve_in_usd')),num(a.get('volume_usd',{}).get('h24')),num(a.get('price_change_percentage',{}).get('h24')),now))
 return len(data.get('data',[]))
def refresh_batch():
 with db() as c:
  rows=c.execute('SELECT address FROM pools WHERE seen<? ORDER BY created DESC,seen,address LIMIT 50',(int(time.time())-21600,)).fetchall()
 if not rows:return False
 collect('/onchain/networks/solana/pools/multi/'+','.join(r[0] for r in rows))
 return True

def discover():
 # New pools are a rolling feed, not an arbitrary historical date query.
 for page in range(1,21):
  n=collect('/onchain/networks/solana/new_pools?page='+str(page)+'&include=base_token,quote_token')
  status('discovery:last_page',page)
  if not n:break
  time.sleep(1)
 status('discovery:last_complete',int(time.time()))

def refresh_all():
 for _ in range(10):
  if not refresh_batch():break
  time.sleep(1)


def worker():
 init()
 developer_init()
 # Kit 01 already seeded the registry and rankings; avoid immediate re-download.
 with db() as c:
  for key,table in [('registry','tokens'),('rankings','ranking')]:
   if not get_status('last:'+key,c) and c.execute('SELECT count(*) FROM '+table).fetchone()[0]:
    c.execute('INSERT INTO status VALUES (?,?)',('last:'+key,str(int(time.time()))))
 while True:
  try:
   jobs=[('discovery',600,discover),('registry',86400,registry),('rankings',21600,rankings),('refresh',1800,refresh_all),('developers',600,enrich)]
   for key,interval,fn in jobs:
    if time.time()-int(get_status('last:'+key) or 0)>=interval:
     fn();status('last:'+key,int(time.time()));time.sleep(3)
   status('collection','Cache maintained; API attempts today: '+str(get_status('calls:'+time.strftime('%Y-%m-%d',time.gmtime())) or 0))
  except Exception as e:
   status('collection','Collection paused: '+type(e).__name__);print(type(e).__name__,flush=True);time.sleep(900)
  time.sleep(60)
def esc(x):return html.escape(str(x if x is not None else 'Unavailable'),quote=True)
CSS='*{box-sizing:border-box}body{margin:0;background:#15131e;color:#f5efe5;font:16px system-ui}main,nav{max-width:1200px;margin:auto;padding:20px}nav{display:flex;justify-content:space-between;align-items:center}a{color:#a7e5cb;text-decoration:none}a:hover{text-decoration:underline}.hero{position:relative;overflow:hidden;border-radius:22px;background:#30251e}.hero img{width:100%;display:block;max-height:430px;object-fit:cover}.intro{padding:24px;background:#242131}h1{font-size:clamp(30px,5vw,52px);margin:0}form{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0}.controls{display:flex;flex-wrap:wrap;align-items:end;gap:12px;width:100%}.controls label{display:grid;gap:5px;font-size:13px}.controls select{font:inherit;padding:12px;border-radius:8px;background:#fff;color:#15131e}input,button{font:inherit;padding:14px;border:0;border-radius:9px}input{flex:1;min-width:0;background:#fff;color:#15131e}button{background:#e8bc78;color:#20180e;font-weight:bold;cursor:pointer}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px;margin:20px 0}.stat{background:#242131;padding:18px;border-radius:12px}.stat strong{display:block;font-size:26px}.muted,small{color:#bcb7c7}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;background:#242131}td,th{text-align:left;padding:14px;border-bottom:1px solid #393546}th{color:#e8bc78;font-size:13px}footer{padding:24px 0;color:#bcb7c7}details{max-width:330px;overflow-wrap:anywhere}summary{cursor:pointer}'
def layout(body):return '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LaunchGuard: Proof of Rug Making</title><style>'+CSS+'</style></head><body><nav><a href="/">LaunchGuard: Proof of Rug Making</a><a href="/?top=1">Top 100</a><a href="/lessons">Lessons</a></nav><main>'+body+'<footer>CoinGecko data. Educational only. No wallet connection. Not a safety rating.</footer></main></body></html>'
def money(v):return 'Unavailable' if v is None else '${:,.2f}'.format(v)
def home(params):
 q=params.get('q',[''])[0][:128];top=params.get('top',['0'])[0]=='1'
 try:page=max(1,min(100000,int(params.get('page',['1'])[0])))
 except ValueError:page=1
 where='WHERE (t.mint=? OR t.name LIKE ? OR t.symbol LIKE ?)'+(' AND r.rank IS NOT NULL' if top else '')
 args=(q,'%'+q+'%','%'+q+'%'); join=' FROM tokens t LEFT JOIN ranking r ON r.mint=t.mint LEFT JOIN verified v ON v.mint=t.mint '
 with db() as c:
  count=c.execute('SELECT count(*) FROM tokens').fetchone()[0]; verified=c.execute('SELECT count(*) FROM verified JOIN ranking USING(mint)').fetchone()[0]; pools=c.execute('SELECT count(*) FROM pools').fetchone()[0]; st=c.execute("SELECT value FROM status WHERE key='collection'").fetchone(); total=c.execute('SELECT count(*)'+join+where,args).fetchone()[0]
  rows=c.execute('SELECT t.*,r.rank,v.official_url,v.evidence'+join+where+' ORDER BY '+('r.rank' if top else 't.seen DESC,t.mint')+' LIMIT 50 OFFSET ?',args+((page-1)*50,)).fetchall()
 body='<section class="hero"><img src="/hero.webp" alt="Memecoin tapestry"><div class="intro"><h1>LaunchGuard: Proof of Rug Making<br>Not Rug Pulling.</h1><p>Explore Solana tokens and learn how markets work.</p><form><input name="q" placeholder="Name, symbol or mint" value="'+esc(q)+'"><input type="hidden" name="top" value="'+str(int(top))+'"><button>Search</button></form></div></section>'
 body+='<div class="stats">'+''.join('<div class="stat"><small>'+k+'</small><strong>'+str(v)+'</strong></div>' for k,v in [('Indexed tokens',count),('Observed pools',pools),('Verified top 100',verified)])+'</div><p>'+esc(st[0] if st else 'Awaiting collection')+'</p><p>Partial catalogue of Solana tokens, including memecoins. CoinGecko listing is not verification.</p><h2>'+('Top 100 Solana ecosystem candidates' if top else 'Token catalogue')+'</h2><p>'+str(total)+' matches</p><div class="scroll"><table><tr><th>Token</th><th>Mint</th><th>Verification</th></tr>'
 for r in rows:body+='<tr><td><a href="/token?'+esc(urlencode({'mint':r['mint']}))+'">'+esc(r['symbol'])+' · '+esc(r['name'])+'</a></td><td><small>'+esc(r['mint'])+'</small></td><td>'+('Verified address' if r['official_url'] and r['evidence'] else 'Not independently verified')+'</td></tr>'
 body+='</table></div>'
 for n,label in [(page-1,'Previous'),(page+1,'Next')]:
  if n>=1 and (n-1)*50<total:body+='<a href="/?'+esc(urlencode({'q':q,'top':int(top),'page':n}))+'">'+label+'</a> · '
 return layout(body)
def token(mint):
 with db() as c:
  t=c.execute('SELECT * FROM tokens WHERE mint=?',(mint,)).fetchone(); rows=c.execute('SELECT * FROM pools WHERE mint=? ORDER BY liquidity DESC',(mint,)).fetchall(); v=c.execute('SELECT * FROM verified WHERE mint=?',(mint,)).fetchone()
 if not t:return None
 b='<h1>'+esc(t['name'] or t['symbol'])+'</h1><p style="overflow-wrap:anywhere">Mint: '+esc(mint)+'</p>'
 if v:b+='<p>Verification evidence: '+esc(v['evidence'])+' · Official route: '+esc(v['official_url'])+'</p>'
 b+='<p>Pool-level observations, not creator intent or token-wide totals.</p><div class="scroll"><table><tr><th>DEX / pool</th><th>Created</th><th>Liquidity</th><th>24h volume</th><th>24h change</th></tr>'
 for r in rows:b+='<tr><td>'+esc(r['dex'])+'<br><small>'+esc(r['address'])+'</small></td><td>'+esc(r['created'])+'</td><td>'+money(r['liquidity'])+'</td><td>'+money(r['volume'])+'</td><td>'+esc(r['change'])+('%' if r['change'] is not None else '')+'</td></tr>'
 return layout(b+'</table></div>')
LESSONS={'Mint addresses':'Names and symbols can be copied. A mint identifies a specific token; compare it with independently confirmed official sources.','Liquidity':'Pool reserves support swaps. Low or declining liquidity can make selling difficult. A low reserve alone does not establish fraud.','Volume':'Trading volume measures activity, not genuine demand or unique people.','FDV and market cap':'Fully diluted valuation uses total supply assumptions; market cap uses circulating supply. Neither measures cash available to withdraw.','Rug-making practices':'Misleading promotion, concentrated control and liquidity withdrawal can harm holders. Price declines alone do not prove intent.','Creator behaviour':'Repeated launches can be educational evidence when independently observed. This edition does not infer creator identities from pool data.'}
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  u=urlparse(self.path);p=parse_qs(u.query);typ='text/html; charset=utf-8'
  if u.path=='/hero.webp':b=(ROOT/'hero.webp').read_bytes();typ='image/webp'
  elif u.path=='/':b=home(p).encode()
  elif u.path=='/token':
   s=token(p.get('mint',[''])[0]);
   if s is None:self.send_error(404);return
   b=s.encode()
  elif u.path=='/lessons':b=layout('<h1>Lessons</h1>'+''.join('<section class="stat"><h2>'+esc(k)+'</h2><p>'+esc(v)+'</p></section><br>' for k,v in LESSONS.items())).encode()
  elif u.path=='/health':b=b'{"status":"ok"}';typ='application/json'
  else:self.send_error(404);return
  self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
if __name__=='__main__':
 import sys
 init()
 if '--collect' in sys.argv:worker()
 else:ThreadingHTTPServer((os.environ.get('LG_BIND','127.0.0.1'),int(os.environ.get('LG_PORT','8799'))),Handler).serve_forever()
