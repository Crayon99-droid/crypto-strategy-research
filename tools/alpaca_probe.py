import os, json, urllib.request, urllib.parse, time
H={'APCA-API-KEY-ID':os.environ['ALPACA_KEY_ID'],'APCA-API-SECRET-KEY':os.environ['ALPACA_SECRET'],'accept':'application/json'}
def get(q):
    u='https://data.alpaca.markets/v1beta1/news?'+urllib.parse.urlencode(q)
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read())
    except urllib.error.HTTPError as e: return {'HTTPERR':e.code}
for y in range(2019,2027):
    for m in [1,4,7,10]:
        n=get({'start':f'{y}-{m:02d}-01T00:00:00Z','end':f'{y}-{m:02d}-08T00:00:00Z','limit':50})
        ns=n.get('news',[]); print('month',y,m,len(ns), n.get('next_page_token') is not None, ns[0]['source'] if ns else '', ns[-1]['created_at'][:16] if ns else '')
        time.sleep(0.4)
n=get({'sort':'asc','limit':3}); print('oldest', [(x['created_at'],x['headline'][:60],x['source']) for x in n.get('news',[])])
