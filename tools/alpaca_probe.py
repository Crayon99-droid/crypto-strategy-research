import os, json, urllib.request, urllib.parse
K=os.environ['ALPACA_KEY_ID']; S=os.environ['ALPACA_SECRET']
H={'APCA-API-KEY-ID':K,'APCA-API-SECRET-KEY':S,'accept':'application/json'}
def get(u):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read())
    except urllib.error.HTTPError as e: return {'HTTPERR':e.code,'body':e.read()[:200].decode('utf8','ignore')}
print('keys set:', bool(K), bool(S), 'key length', len(K))
a=get('https://paper-api.alpaca.markets/v2/assets?status=all&asset_class=us_equity')
if isinstance(a,list):
    print('assets', len(a), 'active', sum(x['status']=='active' for x in a), 'tradable', sum(x['tradable'] for x in a))
else: print('assets', a)
for start in ['2015-01-01','2016-06-01','2018-01-01']:
    n=get('https://data.alpaca.markets/v1beta1/news?'+urllib.parse.urlencode({'start':start+'T00:00:00Z','end':start[:8]+'28T00:00:00Z','limit':50,'sort':'asc'}))
    ns=n.get('news',[]) if isinstance(n,dict) else []
    print('news from',start,':',len(ns), (ns[0]['created_at'],ns[0]['symbols'],ns[0]['headline'][:80],ns[0].get('source')) if ns else n)
b=get('https://data.alpaca.markets/v2/stocks/bars?'+urllib.parse.urlencode({'symbols':'AAPL,NVAX','timeframe':'1Min','start':'2020-07-07T08:00:00Z','end':'2020-07-07T13:35:00Z','feed':'sip','limit':10000}))
bb=b.get('bars',{}) if isinstance(b,dict) else {}
print('premarket bars', {k:(len(v),v[0]['t'],v[-1]['t']) for k,v in bb.items()} if bb else b)
d=get('https://data.alpaca.markets/v2/stocks/bars?'+urllib.parse.urlencode({'symbols':'AAPL,MSFT,NVAX','timeframe':'1Day','start':'2016-01-01','end':'2016-01-10','feed':'sip','adjustment':'raw','limit':10000}))
print('daily', {k:len(v) for k,v in d.get('bars',{}).items()} if 'bars' in d else d)
