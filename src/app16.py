import app12 as a
import time, json, urllib.request, urllib.error, os
from urllib.parse import urlencode

def init():
 a.init(); a.developer_init()
 with a.db() as c:
  c.execute('CREATE TABLE IF NOT EXISTS jupiter_evidence(mint TEXT PRIMARY KEY,wallet TEXT,metadata TEXT,checked INTEGER NOT NULL)')

def batch():
 now=int(time.time())
 with a.db() as c:
  mints=[r[0] for r in c.execute('SELECT t.mint FROM tokens t LEFT JOIN jupiter_evidence j ON j.mint=t.mint WHERE j.mint IS NULL ORDER BY t.seen DESC,t.mint LIMIT 100')]
 if not mints:return False
 key=(a.ROOT/'.jupiter-key').read_text().strip()
 req=urllib.request.Request('https://api.jup.ag/tokens/v2/search?'+urlencode({'query':','.join(mints)}),headers={'x-api-key':key})
 with urllib.request.urlopen(req,timeout=60) as r: data=json.load(r)
 if not isinstance(data,list):raise ValueError('Unexpected Jupiter response')
 found={x['id']:x for x in data if isinstance(x,dict) and x.get('id') in mints}
 with a.db() as c:
  for mint in mints:
   x=found.get(mint,{}); wallet=a.valid_wallet(x.get('dev'))
   c.execute('INSERT OR REPLACE INTO jupiter_evidence VALUES (?,?,?,?)',(mint,wallet,json.dumps(x),now))
   if wallet:
    c.execute('INSERT INTO developer_index VALUES (?,?,?) ON CONFLICT(mint) DO UPDATE SET wallet=excluded.wallet,checked=excluded.checked WHERE developer_index.wallet IS NULL OR developer_index.wallet=\'\'',(mint,wallet,now))
  c.execute('INSERT OR REPLACE INTO status VALUES (?,?)',('last:jupiter',str(now)))
 return True

def run(mode):
 init()
 while True:
  try:
   if mode=='jupiter': time.sleep(1 if batch() else 60)
   else:
    a.discover(); a.status('last:discovery',int(time.time())); a.status('collection','CoinGecko discovery; Jupiter classification'); time.sleep(600)
  except urllib.error.HTTPError as e:
   print(mode,'HTTP',e.code,flush=True)
   try: delay=max(30,int(e.headers.get('Retry-After','60')))
   except ValueError: delay=60
   time.sleep(delay if e.code==429 else 120)
  except Exception as e:
   print(mode,type(e).__name__,flush=True);time.sleep(60)
if __name__=='__main__':
 import sys
 run(sys.argv[1])
