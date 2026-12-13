import html, json, time, threading, asyncio
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlencode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os, sqlite3
from contextlib import contextmanager
ROOT=Path(__file__).resolve().parent
@contextmanager
def read_db(path):
    c=sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True,timeout=10)
    c.row_factory=sqlite3.Row
    try: yield c
    finally: c.close()
def market(mint, compact=False):
    with read_db(ROOT/'catalogue.db') as c:
        p=c.execute('SELECT * FROM pools WHERE mint=? AND liquidity IS NOT NULL ORDER BY liquidity DESC LIMIT 1',(mint,)).fetchone()
        v=c.execute('SELECT official_url FROM verified WHERE mint=?',(mint,)).fetchone()
        t=c.execute('SELECT coin_id FROM tokens WHERE mint=?',(mint,)).fetchone()
    out='No observed market data' if p is None else f"Largest observed pool: ${p['liquidity']:,.0f} liquidity · 24h volume: "+(f"${p['volume']:,.0f}" if p['volume'] is not None else 'Unknown')
    if compact:
        return '<br><small><a href="https://www.geckoterminal.com/solana/pools/'+esc(p['address'])+'">GeckoTerminal</a></small>' if p else ''
    if v and v[0].startswith('https://'): out=esc(out)+'<br><a href="'+esc(v[0])+'">Verified identity</a>'
    else: out=esc(out)
    if p:
        out+=' · <a href="https://www.geckoterminal.com/solana/pools/'+esc(p['address'])+'">GeckoTerminal</a>'
    if t and t[0]: out+=' · <a href="https://www.coingecko.com/en/coins/'+esc(t[0])+'">CoinGecko</a>'
    return '<br><small>'+out+'</small>' 



def esc(x): return html.escape(str(x), quote=True)
def link(q): return '/?'+urlencode({'q':q})
CSS='''*{box-sizing:border-box}body{margin:0;background:#15131e;color:#f5efe5;font:16px system-ui}main,nav{max-width:1200px;margin:auto;padding:20px}nav{display:flex;justify-content:space-between;align-items:center}a{color:#a7e5cb;text-decoration:none}a:hover{text-decoration:underline}.hero{position:relative;overflow:hidden;border-radius:22px;background:#30251e}.hero img{width:100%;display:block;max-height:430px;object-fit:cover}.intro{padding:24px;background:#242131}h1{font-size:clamp(30px,5vw,52px);margin:0}form{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0}.controls{display:flex;flex-wrap:wrap;align-items:end;gap:12px;width:100%}.controls label{display:grid;gap:5px;font-size:13px}.controls select{font:inherit;padding:12px;border-radius:8px;background:#fff;color:#15131e}input,button{font:inherit;padding:14px;border:0;border-radius:9px}input{flex:1;min-width:0;background:#fff;color:#15131e}button{background:#e8bc78;color:#20180e;font-weight:bold;cursor:pointer}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px;margin:20px 0}.stat{background:#242131;padding:18px;border-radius:12px}.stat strong{display:block;font-size:26px}.muted,small{color:#bcb7c7}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;background:#242131}td,th{text-align:left;padding:14px;border-bottom:1px solid #393546}th{color:#e8bc78;font-size:13px}footer{padding:24px 0;color:#bcb7c7}details{max-width:330px;overflow-wrap:anywhere}summary{cursor:pointer}'''
CSS += '.token-cell{display:flex;gap:12px;align-items:flex-start}.token-icon{width:40px;height:40px;flex:0 0 40px;border-radius:9px;object-fit:contain;background:#393546}.token-copy{min-width:0}'
CSS += '.token-placeholder{display:grid;place-items:center;font-weight:bold;color:#e8bc78}summary{white-space:nowrap}.intro>p{font-size:1.25rem;font-weight:600}.copy-wallet{padding:6px 10px;font-size:12px;margin:4px}.credits{display:flex;flex-wrap:wrap;gap:12px;margin-top:12px}'
CSS += '.icon-stack{display:block}.icon-stack [hidden]{display:none!important}'
CREDITS='<div class="credits"><a href="https://www.coingecko.com/en/api">Data by CoinGecko API</a><a href="https://www.geckoterminal.com/">GeckoTerminal</a><a href="https://dev.jup.ag/">Enriched by Jupiter</a><a href="/credits">Licences &amp; Acknowledgements</a></div>'
COPY_SCRIPT="""<script>document.addEventListener('click',async e=>{let b=e.target.closest('[data-wallet]');if(!b)return;try{await navigator.clipboard.writeText(b.dataset.wallet);b.textContent='Copied';}catch(e){b.textContent='Copy unavailable';}});</script>"""
def copy_wallet(address):
    return '<button type="button" class="copy-wallet" data-wallet="'+esc(address)+'">Copy</button>' if address else ''
def credits_page():
    return info_page('Licences & Acknowledgements', '<p>Built independently by ArtemisInk. Thank you to the teams behind the data.</p><h2>CoinGecko &amp; GeckoTerminal</h2><p>CoinGecko powers our long-tail Solana token discovery and pool observations. Thank you to the CoinGecko team for supporting independent builders through the Long Tail Hackathon.</p><h2>Jupiter</h2><p>Jupiter Tokens API enriches the catalogue with reported developer addresses and metadata. Thank you to the Jupiter team for making this infrastructure accessible.</p><h2>Licences and rights</h2><p>Original LaunchGuard: Proof of Rug Making source code is published under the MIT licence in our <a href="https://github.com/adhdatom-max/LaunchGuard">GitHub repository</a>. Third-party data, APIs, branding and imagery remain subject to their respective rights and terms. LaunchGuard is independent and not endorsed by either provider.</p><p>Developer attribution is provider-reported, not independently verified. Observed behaviour is educational, not an accusation or investment assessment.</p>')
def provider_evidence(mint):
    with read_db(ROOT/'catalogue.db') as c:
        g=c.execute('SELECT metadata FROM token_info WHERE mint=?',(mint,)).fetchone()
        j=c.execute('SELECT wallet FROM jupiter_evidence WHERE mint=?',(mint,)).fetchone()
    try: cg=json.loads(g[0]).get('developer_address') if g else None
    except (ValueError,TypeError): cg=None
    jw=j[0] if j else None
    return '<br>CoinGecko developer: '+esc(cg or 'Not available')+'<br>Jupiter developer: '+esc(jw or 'Not available')+('<br>Provider disagreement' if cg and jw and cg!=jw else '')

def thumbnail(mint, symbol=""):
    with read_db(ROOT/'catalogue.db') as c:
        row=c.execute('SELECT metadata FROM token_info WHERE mint=?',(mint,)).fetchone()
        j=c.execute('SELECT metadata FROM jupiter_evidence WHERE mint=?',(mint,)).fetchone()
    def metadata(r):
        try: v=json.loads(r[0]) if r else {}
        except (ValueError,TypeError): return {}
        return v if isinstance(v,dict) else {}
    a=metadata(row); j=metadata(j)
    images=a.get('image') or {}
    if not isinstance(images,dict): images={}
    urls=[]
    for url in (j.get('icon'),images.get('thumb'),images.get('small'),a.get('image_url')):
        if not isinstance(url,str): continue
        if url.startswith('ipfs://'): url='https://ipfs.io/ipfs/'+url[7:].removeprefix('ipfs/')
        try: u=urlparse(url)
        except ValueError: continue
        if u.scheme=='https' and u.hostname and not u.username and not u.password and url not in urls: urls.append(url)
    placeholder='<span class="token-icon token-placeholder" aria-hidden="true">'+esc(str(symbol or '?')[0].upper())+'</span>'
    if not urls: return placeholder
    return '<span class="token-icon icon-stack"><img class="token-icon" src="'+esc(urls[0])+'" data-fallback="'+esc(json.dumps(urls[1:]))+'" width="40" height="40" loading="lazy" decoding="async" referrerpolicy="no-referrer" alt="" onerror="let a=JSON.parse(this.dataset.fallback);if(a.length){this.dataset.fallback=JSON.stringify(a.slice(1));this.src=a[0]}else{this.hidden=true;this.nextElementSibling.hidden=false}"><span class="token-icon token-placeholder" hidden aria-hidden="true">'+esc(str(symbol or '?')[0].upper())+'</span></span>'
def snapshot():
    with read_db(ROOT/'catalogue.db') as c:
        tokens=c.execute('SELECT count(*) FROM tokens').fetchone()[0]
        pools=c.execute('SELECT count(*) FROM pools').fetchone()[0]
        enriched=c.execute('SELECT count(*) FROM token_info').fetchone()[0]
    with read_db(ROOT/'catalogue.db') as c:
        wallets=c.execute('SELECT count(DISTINCT wallet) FROM developer_index WHERE wallet IS NOT NULL').fetchone()[0]
        links=c.execute('SELECT count(*) FROM developer_index WHERE wallet IS NOT NULL').fetchone()[0]
        trades=c.execute('SELECT count(*) FROM developer_index').fetchone()[0]
    return dict(records=links,creators=wallets,pending=pools,connection=tokens,trades=trades,coverage='CoinGecko and Jupiter reported developers')

LESSONS = {
    'Multiple observed launches': 'More than one developer-linked token is present in the index, without another observed behaviour category.',
    'Frequent launcher': 'At least 10 distinct developer-linked tokens observed in this index. This describes volume, not intent or project quality.',
    'Repeat launcher': 'At least two distinct mints share a non-empty token name or symbol (case insensitive). Names are not unique identifiers.',
    'Rapid launcher': 'At least three distinct token earliest observed pool dates within a ten-minute window, using pool dates, not creation times. This describes timing only.',
    'One observed launch': 'Only one developer-linked token is present in our index. Earlier or unobserved launches may exist.'
}
def profile(address):
    with read_db(ROOT/'catalogue.db') as c:
        rows=[dict(r) for r in c.execute("SELECT t.*,COALESCE(CAST(strftime('%s',(SELECT MIN(created) FROM pools WHERE mint=t.mint)) AS INTEGER),0) AS block_time,'Provider-reported developer' AS signature,'solana' AS chain,COALESCE((SELECT dex FROM pools WHERE mint=t.mint ORDER BY created LIMIT 1),'Unknown') AS launchpad FROM developer_index l JOIN tokens t ON t.mint=l.mint WHERE l.wallet=? ORDER BY block_time DESC",(address,))]
    return rows,classify(rows)

def classify(rows):
    from collections import Counter
    names=Counter(str(r['name'] or '').strip().casefold() for r in rows)
    symbols=Counter(str(r['symbol'] or '').strip().casefold() for r in rows)
    times=sorted(int(r['block_time']) for r in rows if r['block_time'] and str(r['block_time']).isdigit())
    labels=[]
    if len(rows)>=10: labels.append('Frequent launcher')
    if any(k and v>=2 for d in (names,symbols) for k,v in d.items()): labels.append('Repeat launcher')
    if any(times[i+2]-times[i]<=600 for i in range(len(times)-2)): labels.append('Rapid launcher')
    if len(rows)==1: labels.append('One observed launch')
    elif len(rows)>1 and not labels: labels.append('Multiple observed launches')
    return labels

def label_html(labels):
    return ' · '.join('<a href="/lessons#'+esc(k.replace(' ','-'))+'">'+esc(k)+'</a>' for k in labels) or 'No category established'

def info_page(title,content):
    return f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)} | LaunchGuard: Proof of Rug Making</title><style>{CSS}</style></head><body><nav><a href="/">LaunchGuard: Proof of Rug Making</a><a href="/lessons">Lessons</a></nav><main><h1>{esc(title)}</h1>{content}<footer>Information and education only. Partial Solana launch coverage. No wallet connection.{CREDITS}</footer></main>{COPY_SCRIPT}</body></html>'

def lessons_page():
    return info_page('Understanding wallet behaviour','<p>Categories describe observed activity, not intent, honesty or safety. A wallet can have multiple categories.</p>'+''.join('<section class="stat" id="'+esc(k.replace(' ','-'))+'"><h2>'+esc(k)+'</h2><p>'+esc(v)+'</p></section><br>' for k,v in LESSONS.items())+'<h2>Why mint addresses matter</h2><p>Different tokens can share names and symbols. A mint address identifies a particular token. Check the metadata source and remember that missing records do not establish absence of activity.</p>')

def format_gap(newer, older):
    if not newer or not older or newer < older: return '—'
    seconds=int(newer)-int(older)
    if seconds>=300: seconds=((seconds+30)//60)*60
    days,seconds=divmod(seconds,86400)
    hours,seconds=divmod(seconds,3600)
    minutes,seconds=divmod(seconds,60)
    return ' '.join(f'{n}{unit}' for n,unit in ((days,'d'),(hours,'h'),(minutes,'m'),(seconds,'s')) if n) or '0s'

def creator_page(address):
    rows,labels=profile(address) if address else ([],[])
    body='<p style="overflow-wrap:anywhere">'+esc(address)+copy_wallet(address)+'</p><div class="stat"><small>Observed launches</small><strong>'+format(len(rows),',')+'</strong><p>'+label_html(labels)+'</p></div><p>Categories use only indexed records. No judgement or safety rating. Developer attribution is reported by CoinGecko or Jupiter. Gaps compare earliest observed pool timestamps, not verified token creation times.</p><h2>Observed token history</h2><div class="scroll"><table><thead><tr><th>Token</th><th>Earliest pool (UTC)</th><th>Gap from older pool</th><th>Evidence</th></tr></thead><tbody>'
    for i,r in enumerate(rows):
        older=rows[i+1]['block_time'] if i+1<len(rows) else 0
        gap=format_gap(r['block_time'],older)
        from datetime import datetime, timezone
        try: stamp=datetime.fromtimestamp(int(r['block_time']),timezone.utc).strftime('%Y-%m-%d %H:%M:%S') if r['block_time'] else 'Unknown'
        except (ValueError,TypeError,OverflowError,OSError): stamp='Unknown'
        body+='<tr><td><div class="token-cell">'+thumbnail(r['mint'],r['symbol'])+'<div class="token-copy">'+esc(r['symbol'])+'<br><small>'+esc(r['name'])+'</small><br><small>'+esc(r['launchpad'])+'</small>'+market(r['mint'],compact=True)+'</div></div></td><td>'+esc(stamp)+'</td><td>'+esc(gap)+'</td><td><details><summary>Mint and source</summary>'+esc(r['mint'])+'<br>'+esc(r['signature'])+provider_evidence(r['mint'])+market(r['mint'])+'</details></td></tr>'
    return info_page('Developer profile',body+'</tbody></table></div>')

SORTS={'new':'Newest first','old':'Oldest first','few':'Fewest developer launches','most':'Most developer launches','az':'Token name A–Z'}
FILTERS={'all':'All tokens','one':'One observed launch','multiple':'Multiple observed launches','Frequent launcher':'Frequent launcher','Rapid launcher':'Rapid launcher','Repeat launcher':'Repeat launcher'}
def browse(q,sort='new',filt='all',size=25,pageno=1):
    with read_db(ROOT/'catalogue.db') as c:
        c.execute('BEGIN')
        groups={}
        for r in c.execute("SELECT d.wallet,t.mint,t.name,t.symbol,COALESCE(CAST(strftime('%s',(SELECT MIN(created) FROM pools WHERE mint=t.mint)) AS INTEGER),0) block_time FROM developer_index d JOIN tokens t ON t.mint=d.mint WHERE d.wallet IS NOT NULL AND d.wallet!=''"):
            groups.setdefault(r['wallet'],[]).append(dict(r))
        categories={w:classify(rs) for w,rs in groups.items()}
        counts={w:len(rs) for w,rs in groups.items()}
        c.create_function('wallet_count',1,lambda w:counts.get(w,0),deterministic=True)
        c.create_function('wallet_category',2,lambda w,f:int(f in categories.get(w,[])),deterministic=True)
        c.create_function('contains_ci',2,lambda v,q:int(q.casefold() in str(v or '').casefold()),deterministic=True)
        base=" FROM tokens t LEFT JOIN developer_index d ON d.mint=t.mint "
        where=[]; args=[]
        if q:
            where.append("(t.mint=? OR d.wallet=? OR contains_ci(t.name,?) OR contains_ci(t.symbol,?) OR contains_ci('solana',?) OR EXISTS(SELECT 1 FROM pools p WHERE p.mint=t.mint AND contains_ci(p.dex,?)))")
            args.extend([q]*6)
        if filt=='one': where.append('wallet_count(d.wallet)=1')
        elif filt=='multiple': where.append('wallet_count(d.wallet)>=2')
        elif filt in LESSONS: where.append('wallet_category(d.wallet,?)=1'); args.append(filt)
        clause=' WHERE '+' AND '.join(where) if where else ''
        total=c.execute('SELECT count(*)'+base+clause,args).fetchone()[0]
        pages=max(1,(total+size-1)//size); pageno=max(1,min(pageno,pages))
        order={'new':'block_time DESC','old':'block_time ASC','few':'(d.wallet IS NULL), observed_creator_launches ASC','most':'observed_creator_launches DESC','az':'t.name COLLATE NOCASE'}[sort]
        sql="SELECT t.mint,t.name,t.symbol,COALESCE(d.wallet,'') creator,CASE WHEN d.wallet IS NOT NULL THEN 'Provider-reported developer' ELSE '' END signature,0 slot,COALESCE(CAST(strftime('%s',(SELECT MIN(created) FROM pools WHERE mint=t.mint)) AS INTEGER),0) block_time,'solana' chain,COALESCE((SELECT dex FROM pools WHERE mint=t.mint ORDER BY created LIMIT 1),'Unknown') launchpad,wallet_count(d.wallet) observed_creator_launches"+base+clause+' ORDER BY '+order+', t.mint LIMIT ? OFFSET ?'
        rows=[dict(r) for r in c.execute(sql,args+[size,(pageno-1)*size])]
        for r in rows: r['platform']=r['launchpad']; r['wallets']=[r['creator']] if r['creator'] else []
    return rows,categories,total,pageno,pages

def page(q,sort='new',filt='all',size=25,pageno=1):
    s=snapshot(); rows,categories,total,pageno,pages=browse(q,sort,filt,size,pageno)
    def opts(values,current):
        return ''.join('<option value="'+esc(k)+'"'+(' selected' if k==current else '')+'>'+esc(v)+'</option>' for k,v in values.items())
    def href(n): return esc('/?'+urlencode(dict(q=q,sort=sort,filter=filt,size=size,page=n))+'#explorer')
    controls='<div class="controls"><label>Sort by<select name="sort">'+opts(SORTS,sort)+'</select></label><label>Filter<select name="filter">'+opts(FILTERS,filt)+'</select></label><label>Results per page<select name="size">'+opts({25:'25',50:'50',100:'100'},size)+'</select></label><button>Apply</button><a href="/#explorer">Clear filters</a></div>'
    pagination='<p>'+str(total)+' matching tokens · Page '+str(pageno)+' of '+str(pages)+' · '+('<a href="'+href(pageno-1)+'">Previous</a> · ' if pageno>1 else '')+('<a href="'+href(pageno+1)+'">Next</a>' if pageno<pages else '')+'</p>'
    body=''.join('<tr><td><div class="token-cell">'+thumbnail(r['mint'],r['symbol'])+'<div class="token-copy"><strong>'+esc(r['symbol'])+'</strong><br><small>'+esc(r['name'])+'</small><br><small>'+esc(r['launchpad'])+'</small>'+market(r['mint'],compact=True)+'</div></div></td><td><a href="'+esc('/creator?'+urlencode({'q':r['creator']}))+'">'+esc(r['creator'][:8]+'…' if r['creator'] else 'Not yet established')+'</a>'+copy_wallet(r['creator'])+'</td><td>'+esc(r['observed_creator_launches'] if r['creator'] else 'Unknown')+'</td><td>'+label_html(categories.get(r['creator'],[]))+'</td><td><details><summary>Evidence</summary>Mint: <a href="'+esc(link(r['mint']))+'">'+esc(r['mint'])+'</a><br>Wallet: '+esc(r['creator'])+'<br>Source: '+esc(r['signature'])+provider_evidence(r['mint'])+market(r['mint'])+'</details></td></tr>' for r in rows)
    return f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LaunchGuard: Proof of Rug Making</title><style>{CSS}</style></head><body><nav><a href="/"><strong>LaunchGuard: Proof of Rug Making</strong></a><a href="/lessons">Lessons</a></nav><main><section class="hero"><img src="/hero.webp" alt="Meme coin tapestry on a wooden loom"><div class="intro"><h1>LaunchGuard: Proof of Rug Making<br>Not Rug Pulling.</h1><p>Know the developer behind the token.</p><form action="/"><input name="q" aria-label="Search tokens or wallets" placeholder="Mint, wallet, token or launchpad" value="{esc(q)}"><button>Search</button>{controls}</form></div></section><div class="stats"><div class="stat"><small>Developer-linked tokens</small><strong id="records">{s['records']:,}</strong></div><div class="stat"><small>Reported developers</small><strong id="creators">{s['creators']:,}</strong></div><div class="stat"><small>CoinGecko tokens</small><strong id="connection">{s['connection']:,}</strong></div><div class="stat"><small>Observed pools</small><strong id="pending">{s['pending']:,}</strong></div></div><p class="muted">CoinGecko catalogue enriched by Jupiter. Dates and venues describe earliest observed pools, not necessarily token creation. Developer addresses are reported by CoinGecko or Jupiter, not independently verified creation transactions. Information and education only.</p><h2 id="explorer">{('Search results: '+esc(q)) if q else 'Explore launches'}</h2>{pagination}<p><a href="{href(pageno)}">Refresh results</a></p><div class="scroll"><table><thead><tr><th>Token</th><th>Developer wallet</th><th>Observed launches</th><th>Observed behaviour</th><th>Evidence</th></tr></thead><tbody>{body or '<tr><td colspan="5">No indexed matches.</td></tr>'}</tbody></table></div>{pagination}<footer>Your token. Your choice. No wallet connection. {CREDITS}</footer></main><script>async function update(){{try{{let r=await fetch('/api/live');if(!r.ok)throw Error();let s=await r.json();for(let k of ['records','creators','connection','pending'])document.getElementById(k).textContent=Number(s[k]).toLocaleString('en-GB');}}catch(e){{document.getElementById('connection').textContent='Unavailable';}}}}setInterval(()=>document.hidden||update(),15000);</script>{COPY_SCRIPT}</body></html>'''
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u=urlparse(self.path); q=parse_qs(u.query).get('q',[''])[0][:128]
        if u.path=='/hero.webp': b=Path(__file__).with_name('hero.webp').read_bytes(); typ='image/webp'
        elif u.path=='/creator': b=creator_page(q).encode();typ='text/html; charset=utf-8'
        elif u.path=='/credits': b=credits_page().encode();typ='text/html; charset=utf-8'
        elif u.path=='/lessons': b=lessons_page().encode();typ='text/html; charset=utf-8'
        elif u.path=='/':
            params=parse_qs(u.query)
            sort=params.get('sort',['new'])[0]; filt=params.get('filter',['all'])[0]
            if sort not in SORTS: sort='new'
            if filt not in FILTERS: filt='all'
            try: size=int(params.get('size',['25'])[0]); pageno=int(params.get('page',['1'])[0])
            except ValueError: size,pageno=25,1
            if size not in (25,50,100): size=25
            b=page(q,sort,filt,size,pageno).encode();typ='text/html; charset=utf-8' 
        elif u.path=='/health': b=b'{"status":"ok"}';typ='application/json'
        elif u.path in ('/api/live','/api/status','/api/search'):
            data=snapshot() if u.path!='/api/search' else {'coverage':'CoinGecko discovery with Jupiter enrichment','results':browse(q)[0]}
            b=json.dumps(data).encode();typ='application/json'
        else:self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','public, max-age=3600' if u.path=='/hero.webp' and typ=='image/webp' else 'no-store');self.end_headers();self.wfile.write(b)
if __name__=='__main__':
    ThreadingHTTPServer((os.environ.get('LG_BIND','127.0.0.1'),int(os.environ.get('LG_PORT','8797'))),Handler).serve_forever()
