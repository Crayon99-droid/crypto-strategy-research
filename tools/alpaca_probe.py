import os, json, urllib.request, urllib.parse
H={'APCA-API-KEY-ID':os.environ['ALPACA_KEY_ID'],'APCA-API-SECRET-KEY':os.environ['ALPACA_SECRET'],'accept':'application/json'}
def get(u):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read())
    except urllib.error.HTTPError as e: return {'HTTPERR':e.code,'body':e.read()[:200].decode('utf8','ignore')}
def show(tag,q):
    n=get('https://data.alpaca.markets/v1beta1/news?'+urllib.parse.urlencode(q))
    ns=n.get('news',[]) if isinstance(n,dict) else []
    print('news',tag,len(ns),[(x['created_at'][:16],x['symbols'][:3],x['headline'][:60]) for x in ns[:2]] if ns else n)
show('latest',{'limit':5})
show('AAPL',{'symbols':'AAPL','limit':5})
show('2016 AAPL',{'symbols':'AAPL','start':'2016-03-01T00:00:00Z','end':'2016-03-31T00:00:00Z','limit':5})
show('2016 all',{'start':'2016-03-01T00:00:00Z','end':'2016-03-31T00:00:00Z','limit':5})
show('2016 all desc',{'start':'2016-03-01T00:00:00Z','end':'2016-03-31T00:00:00Z','limit':5,'sort':'desc'})
show('2015',{'start':'2015-02-01','end':'2015-02-10','limit':5})
show('2020 day',{'start':'2020-07-07T00:00:00Z','end':'2020-07-07T13:30:00Z','limit':50})
