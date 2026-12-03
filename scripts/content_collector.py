#!/usr/bin/env python3
"""X card intake plus bounded TwitterAPI.io adapter; no automatic editorial changes."""
import argparse, hashlib, html, json, re, sqlite3, subprocess, tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
ID = r'[0-9]{16,22}'
URL = re.compile(r'https://x\.com/([A-Za-z0-9_]{1,15})/status/('+ID+r')')

def dt(s):
    v = datetime.fromisoformat(s)
    if v.utcoffset() is None:
        raise ValueError('时间必须含时区')
    return v.astimezone(timezone.utc)

def required(d, key, limit):
    s = d[key]
    if not isinstance(s, str) or not s.strip() or len(s)>limit or '\x00' in s:
        raise ValueError(f'缺失、无效或过长：{key}')
    return s

def item(raw, handle, start, end):
    p = {k:required(raw,k,n) for k,n in dict(url=160,author=100,text=1800,published_at=40,verified_at=40,kind=20,evidence=500).items()}
    m = URL.fullmatch(p['url'])
    if not m or m[1].lower()!=handle.lower(): raise ValueError('原帖链接必须是目标账号的 X status URL')
    t, verified = dt(p['published_at']), dt(p['verified_at'])
    if not start <= t < end: raise ValueError('发布时间不在 24 小时窗口')
    if not t <= verified <= datetime.now(timezone.utc)+timedelta(minutes=5): raise ValueError('核验时间无效')
    p.update(post_id=m[2],handle=m[1],published_at=t.isoformat(),verified_at=verified.isoformat())
    if p['kind'] not in ('original','reply','quote','reply_quote'): raise ValueError('未知帖子类型')
    if p['kind'] != 'original':
        if p['kind']=='reply_quote': keys=('reply','quote')
        else: keys=(p['kind'],)
        p['context']={}
        for k in keys:
            context=raw['context'][k]
            u=required(context,'url',160)
            ref=URL.fullmatch(u)
            if not ref or ref[2]==m[2]: raise ValueError('缺少有效父帖/引用帖链接')
            p['context'][k]={'url':u,'author':required(context,'author',100),'excerpt':required(context,'excerpt',600)}
    return p

def page(p, fixture):
    esc=html.escape
    sections=[]
    for k,c in p.get('context',{}).items():
        title={'reply':'回复对象','quote':'引用来源'}[k]
        sections.append(f'<aside><b>{title} · {esc(c["author"])}</b><p>{esc(c["excerpt"])}</p><small>{esc(c["url"])}</small></aside>')
    badge='合成测试数据 · 禁止作真实素材' if fixture else 'X 帖子资料卡 · 非原站截图'
    return f'''<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><style>
    *{{box-sizing:border-box}} body{{margin:0;background:#eef2ff;font:34px/1.52 -apple-system,"PingFang SC",sans-serif;color:#14213d}} article{{margin:28px;padding:44px;background:white;border-radius:30px;border:2px solid #dbe5ff}} header{{font-size:26px;font-weight:700;color:#3349a0}} h1{{margin:16px 0 0;font-size:44px}} p{{white-space:pre-wrap;overflow-wrap:anywhere;margin:18px 0}} main{{min-height:150px;margin:24px 0;border-top:2px solid #e8edfa}} aside{{padding:20px 24px;margin:16px 0;background:#edf2ff;border-left:5px solid #4659bc;border-radius:10px;font-size:28px}} aside p{{margin:8px 0}} small,footer{{display:block;font-size:23px;overflow-wrap:anywhere;color:#385075}} footer{{border-top:2px solid #e8edfa;padding-top:16px}}</style>
    <article><header>{badge}</header><h1>{esc(p['author'])}</h1><small>@{esc(p['handle'])} · {esc(p['published_at'].replace('T',' ').replace('+00:00',' UTC'))}</small><main><p>{esc(p['text'])}</p></main>{''.join(sections)}<footer>{esc(p['url'])}</footer></article>'''

def render(p, fixture, out):
    with tempfile.TemporaryDirectory() as tmp:
        td=Path(tmp); doc=td/'card.html'; doc.write_text(page(p,fixture)); png=td/'card.png'
        subprocess.run([CHROME,'--headless','--disable-gpu','--disable-background-networking','--disable-component-update','--no-first-run','--no-default-browser-check',f'--user-data-dir={td}/profile','--force-device-scale-factor=1','--hide-scrollbars','--window-size=1080,3400',f'--screenshot={png}',doc.as_uri()], check=True, capture_output=True, timeout=40)
        # Sample inside the left edge, outside the text area, and trim the blank footer.
        q=subprocess.run(['ffmpeg','-v','error','-i',str(png),'-vf','format=rgb24,crop=1:3400:44:0','-frames:v','1','-f','rawvideo','-'],check=True,capture_output=True,timeout=12)
        hits=[y for y in range(3400) if q.stdout[y*3:y*3+3]!=bytes.fromhex('eef2ff')]
        if len(q.stdout)!=10200 or not hits or hits[-1]>=3372: raise ValueError('卡片布局过高或不完整，禁止截断，须分页')
        height=hits[-1]+29
        staged=td/'cropped.png'
        subprocess.run(['ffmpeg','-v','error','-i',str(png),'-vf',f'crop=1080:{height}:0:0','-frames:v','1','-update','1',str(staged)],check=True,capture_output=True,timeout=12)
        data=staged.read_bytes()
        if not data.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('PNG 输出验证失败')
        with out.open('xb') as f: f.write(data)
        return hashlib.sha256(data).hexdigest()

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('file',help='本地已人工核验的帖子 JSON 数组')
    a.add_argument('--as-of',required=True,help='ISO 8601 时间窗终点（含时区）')
    a.add_argument('--fixture',action='store_true',help='只在隔离目录中写入测试数据')
    x=a.parse_args()
    end=dt(x.as_of); start=end-timedelta(hours=24)
    handle='mf_fixture' if x.fixture else 'AIPMAndy'
    base=ROOT/('output/content-collector-smoke' if x.fixture else 'raw/content-collector')
    base.mkdir(parents=True,exist_ok=True)
    f=(ROOT/x.file).resolve(strict=True)
    if not f.is_relative_to(ROOT) or not f.is_file(): raise ValueError('清单必须在工作区')
    inp=json.loads(f.read_text())
    if not isinstance(inp,list): raise ValueError('输入必须是 JSON 数组')
    db=sqlite3.connect(base/'index.sqlite3',timeout=30)
    db.execute('CREATE TABLE IF NOT EXISTS posts (platform TEXT, post_id TEXT, entry TEXT, PRIMARY KEY(platform,post_id))'); db.commit()
    failed=0
    for raw in inp:
        card=None; made=False
        try:
            p=item(raw,handle,start,end)
            db.execute('BEGIN IMMEDIATE')
            found=db.execute('SELECT entry FROM posts WHERE platform=? AND post_id=?',('x',p['post_id'])).fetchone()
            card=base/(p['post_id']+'.png')
            if found:
                old=json.loads(found[0]); compare=('url','author','text','published_at','kind','context')
                if any(p.get(k)!=old.get(k) for k in compare) or not card.is_file() or hashlib.sha256(card.read_bytes()).hexdigest()!=old['card_sha256']:
                    raise ValueError('ID 已登记但内容或卡片不符，须人工核对；未覆盖')
                print(json.dumps({'id':p['post_id'],'status':'duplicate'},ensure_ascii=False))
            else:
                p['card_sha256']=render(p,x.fixture,card); made=True
                p['card']=str(card.relative_to(ROOT)); p['artifact_kind']='local_card_not_source_screenshot'; p['fixture']=x.fixture
                db.execute('INSERT INTO posts VALUES (?,?,?)',('x',p['post_id'],json.dumps(p,ensure_ascii=False)))
                print(json.dumps({'id':p['post_id'],'status':'rendered','card':p['card']},ensure_ascii=False))
            db.commit()
        except (ValueError, KeyError, TypeError, OSError, sqlite3.Error, subprocess.SubprocessError) as e:
            db.rollback(); failed+=1
            if made: card.unlink(missing_ok=True)
            print(json.dumps({'status':'rejected','error':str(e)},ensure_ascii=False))
    with db:
        db.execute('BEGIN IMMEDIATE')
        rows=[json.loads(r[0]) for r in db.execute('SELECT entry FROM posts ORDER BY post_id')]
        with tempfile.NamedTemporaryFile(mode='w',dir=base,delete=False,encoding='utf-8') as t:
            json.dump(rows,t,ensure_ascii=False,indent=2); t.write('\n'); temp=Path(t.name)
        temp.replace(base/'manifest.json')
    db.close()
    return int(bool(failed))

# TwitterAPI.io adapter: bounded read-only requests, existing offline renderer unchanged.
def twitterapi_cli(argv):
    import os, time, sys
    from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
    from urllib.parse import urlencode
    from urllib.error import HTTPError
    from email.utils import parsedate_to_datetime
    parser = argparse.ArgumentParser(description='Bounded TwitterAPI.io intake; no automatic pagination/retries')
    parser.add_argument('action', choices=['twitterapi-fetch','twitterapi-context','twitterapi-export','twitterapi-balance-after'])
    parser.add_argument('run', help='New or existing directory under workspace logs/')
    parser.add_argument('--ids', default='', help='At most 3 missing parent/quote IDs, one batch only')
    args = parser.parse_args(argv)
    run = (ROOT/args.run).resolve()
    if not run.is_relative_to(ROOT/'logs') or run == ROOT/'logs':
        raise ValueError('run must be a subdirectory of logs/')
    run.mkdir(parents=True, exist_ok=True)
    def write(name, value):
        path=run/name
        tmp=run/(name+'.tmp')
        tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
        tmp.replace(path)
    ledger_path=run/'usage.json'
    ledger=json.loads(ledger_path.read_text()) if ledger_path.exists() else {
        'provider':'TwitterAPI.io (third-party, not X official API)',
        'as_of':datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        'max_target_posts':20,'max_search_pages':1,'max_context_ids':3,'max_requests':4,
        'requests':[],
        'pricing_reference':'https://docs.twitterapi.io/pricing',
        'cost_note':'15 credits per returned tweet, minimum 15 per successful request. Estimates are not billing receipts; account-wide balance changes may include other activity.'}
    end=dt(ledger['as_of']); start=end-timedelta(hours=24)
    ledger['window_start']=start.isoformat()
    def unpack(d):
        value=d.get('tweets')
        if value is None and isinstance(d.get('data'),dict): value=d['data'].get('tweets')
        if not isinstance(value,list): raise ValueError('Response has no tweets array')
        return value
    def created(t):
        s=t.get('createdAt','')
        try: return dt(s)
        except ValueError: return parsedate_to_datetime(s).astimezone(timezone.utc)
    def targets():
        data=json.loads((run/'search.json').read_text())
        result=[];seen=set()
        for t in unpack(data)[:20]:
            i=t.get('id'); a=t.get('author') or {}
            if not isinstance(i,str) or not re.fullmatch(ID,i) or i in seen: continue
            if a.get('userName','').lower()!='aipmandy' or a.get('protected') or t.get('isRetweet') or t.get('retweeted_tweet'): continue
            try: valid=start<=created(t)<end
            except (ValueError,TypeError,OverflowError): valid=False
            if valid: result.append(t);seen.add(i)
        return result
    def api(label, endpoint, params):
        cache=run/(label+'.json')
        if cache.exists(): return json.loads(cache.read_text())
        if any(r['label']==label for r in ledger['requests']):
            raise ValueError('Request already attempted without a valid cached result; inspect billing/result before any manual retry')
        if len(ledger['requests'])>=4: raise ValueError('Request budget exhausted')
        # Protected Gateway egress only. No plaintext/config-file/direct-network fallback.
        key=os.environ.get('TWITTERAPI_IO_API_KEY')
        proxy=os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
        if not key or not proxy: raise ValueError('Protected credential/proxy unavailable. Enable scoped Gateway egress and use a fresh turn; no direct fallback.')
        def safe_error(body):
            clean=body.replace(key,'[REDACTED]')
            clean=re.sub(r'(?i)("(?:[^"]*(?:key|token|secret|authorization|cookie|password)[^"]*)"\s*:\s*)"[^"]*"',r'\1"[REDACTED]"',clean)
            clean=re.sub(r'[A-Za-z0-9_+/=.-]{20,}', '[REDACTED]', clean)
            return clean[:2000]
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self,*a,**kw): return None
        opener=build_opener(ProxyHandler({'https':proxy}),NoRedirect())
        # Starter accounts: one request per 5 seconds. Keep 6 seconds and do not retry.
        if ledger['requests']:
            last=dt(ledger['requests'][-1]['at']).timestamp()
            time.sleep(max(0,6-(time.time()-last)))
        row={'label':label,'endpoint':endpoint,'params':params,'at':datetime.now(timezone.utc).isoformat(),'state':'attempted_effect_unknown'}
        ledger['requests'].append(row);write('usage.json',ledger)
        url='https://api.twitterapi.io'+endpoint+'?'+urlencode(params)
        try:
            with opener.open(Request(url,headers={'X-API-Key':key,'Accept':'application/json'}),timeout=50) as response:
                row['http_status']=response.status
                body=response.read(12*1024*1024+1)
                if len(body)>12*1024*1024: raise ValueError('Response exceeds 12 MiB cap')
                data=json.loads(body)
                if not isinstance(data,dict): raise ValueError('Unexpected response type')
                if data.get('status') in ('error','failed','fail') or data.get('success') is False:
                    row['provider_error']=safe_error(json.dumps(data,ensure_ascii=False))
                    row['state']='application_error_no_retry'
                    raise ValueError('Provider reported an application error')
                if label.startswith('balance'):
                    fields=dict(data)
                    if isinstance(data.get('data'),dict): fields.update(data['data'])
                    balances={}
                    for k,v in fields.items():
                        field=re.sub(r'[^a-z]','',k.lower())
                        if field not in ('rechargecredits','bonuscredits','totalbonuscredits'): continue
                        if isinstance(v,str) and re.fullmatch(r'\d{1,18}',v): v=int(v)
                        if type(v) is not int or v<0: raise ValueError('Invalid credit field')
                        bucket='recharge_credits' if field=='rechargecredits' else 'bonus_credits'
                        if bucket in balances and balances[bucket]!=v: raise ValueError('Conflicting credit aliases')
                        balances[bucket]=v
                    row['response_field_names']=[k for k in fields if re.fullmatch(r'[A-Za-z_]{1,40}',k)]
                    if not balances: raise ValueError('Balance response missing recognized credit fields')
                    data={k:balances.get(k) for k in ('recharge_credits','bonus_credits')}
                    data['reported_credits']=sum(balances.values())
                    row.update(data)
                else:
                    count=len(unpack(data));row['returned_tweets']=count
                    row['estimated_credits']=max(15,15*count)
                write(label+'.json',data);row['state']='response_saved'
                return data
        except HTTPError as e:
            row['http_status']=e.code;row['state']='http_error_no_retry'
            row['provider_error']=safe_error(e.read(4096).decode('utf-8','replace'))
            raise ValueError(f'TwitterAPI.io HTTP {e.code}; stopped, no retry') from None
        except Exception:
            # Do not print exception bodies/headers, which could expose credential data.
            raise ValueError('Request failed or schema unexpected; inspect saved HTTP status and any redacted response in usage.json; no retry.') from None
        finally: write('usage.json',ledger)
    if args.action=='twitterapi-fetch':
        before=api('balance-before','/oapi/my/info',{})
        if before['reported_credits']<1000: raise ValueError('Reported Credits below conservative 1000-credit reserve; no content request')
        query=f'from:AIPMAndy since_time:{int(start.timestamp())} until_time:{int(end.timestamp())} -filter:retweets'
        data=api('search','/twitter/tweet/advanced_search',{'query':query,'queryType':'Latest'})
        tweets=targets()
        ledger['target_posts_in_window']=len(tweets)
        ledger['has_more_not_fetched']=bool(data.get('has_next_page'))
        write('usage.json',ledger);write('targets.json',tweets)
        print(json.dumps({'status':'fetched','targets':len(tweets),'has_more_not_fetched':ledger['has_more_not_fetched'],'run':str(run.relative_to(ROOT))}))
    elif args.action=='twitterapi-context':
        ts=targets(); existing={t['id'] for t in ts}
        allowed=set()
        for t in ts:
            for ref in [t.get('quoted_tweet'),t.get('retweeted_tweet')]:
                if isinstance(ref,dict) and ref.get('id'): existing.add(ref['id'])
            if t.get('inReplyToId'): allowed.add(t['inReplyToId'])
        ids=list(dict.fromkeys(args.ids.split(',')))
        if not 1<=len(ids)<=3 or any(not re.fullmatch(ID,i) or i not in allowed-existing for i in ids):
            raise ValueError('Provide 1–3 missing direct parent IDs from current targets only')
        data=api('context','/twitter/tweets',{'tweet_ids':','.join(ids)})
        print(json.dumps({'status':'context_saved','returned':len(unpack(data))}))
    elif args.action=='twitterapi-balance-after':
        after=api('balance-after','/oapi/my/info',{})
        before=json.loads((run/'balance-before.json').read_text())
        buckets=('recharge_credits','bonus_credits')
        comparable=all((before.get(k) is None)==(after.get(k) is None) for k in buckets)
        ledger['observed_balance_delta']=before['reported_credits']-after['reported_credits'] if comparable else None
        ledger['reported_remaining_credits']=after['reported_credits']
        ledger['delta_note']='Account-wide before/after difference, not an itemized receipt; initial/final balance-call billing timing is provider-defined.'
        write('usage.json',ledger);print(json.dumps({'status':'balance_recorded','delta':ledger['observed_balance_delta'],**after}))
    else:
        ts=targets(); lookup={t['id']:t for t in ts}
        if (run/'context.json').exists(): lookup.update({t.get('id'):t for t in unpack(json.loads((run/'context.json').read_text())) if t.get('id')})
        eligible=[];rejected=[]
        for t in ts:
            try:
                i=t['id']; a=t['author'];text=t['text']
                reply=bool(t.get('isReply') or t.get('inReplyToId'));quote=bool(t.get('isQuote') or t.get('quoted_tweet'))
                kind='reply_quote' if reply and quote else 'reply' if reply else 'quote' if quote else 'original'
                p={'url':f'https://x.com/AIPMAndy/status/{i}','author':a['name'],'text':text,'published_at':created(t).isoformat(),
                   'verified_at':datetime.now(timezone.utc).isoformat(),'kind':kind,
                   'evidence':f'TwitterAPI.io third-party API response; {run.relative_to(ROOT)}/search.json; no independent X-page verification. Text preserved as returned by provider.'}
                context={}
                for k,needed,ref in [('reply',reply,lookup.get(t.get('inReplyToId'))),('quote',quote,t.get('quoted_tweet'))]:
                    if not needed: continue
                    if not isinstance(ref,dict) or not ref.get('text') or not isinstance(ref.get('author'),dict): raise ValueError('Missing '+k+' context')
                    ra=ref['author'];rid=ref.get('id');handle=ra.get('userName','')
                    if not isinstance(rid,str) or not re.fullmatch(ID,rid) or not re.fullmatch(r'[A-Za-z0-9_]{1,15}',handle) or ra.get('protected'): raise ValueError('Unverified context author/id')
                    context[k]={'url':f'https://x.com/{handle}/status/{rid}','author':ra.get('name') or handle,'excerpt':ref['text'][:600]}
                if context: p['context']=context
                item(p,'AIPMAndy',start,end)  # reuse renderer's exact validation before editorial selection
                eligible.append(p)
            except (ValueError,KeyError,TypeError) as e: rejected.append({'id':t.get('id'),'reason':str(e)})
        write('candidates.json',eligible);write('ineligible.json',rejected)
        print(json.dumps({'status':'exported_not_rendered','eligible':len(eligible),'ineligible':len(rejected)}))
    return 0

if __name__=='__main__':
    import sys
    if len(sys.argv)>1 and sys.argv[1].startswith('twitterapi-'):
        import os
        lock=ROOT/'logs'/'.twitterapi-intake.lock'
        owned=False
        try:
            fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd);owned=True
            raise SystemExit(twitterapi_cli(sys.argv[1:]))
        except (ValueError,OSError,KeyError,TypeError) as e:
            print(json.dumps({'status':'stopped','error':str(e)},ensure_ascii=False));raise SystemExit(1)
        finally:
            if owned: lock.unlink(missing_ok=True)
    raise SystemExit(main())
