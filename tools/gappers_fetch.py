"""Fetch US-stock gapper data from Alpaca (free SIP history) into ./store (data-stocks branch).
Stages (each resumable): news since 2026-04-29 -> daily bars 2017+ -> per-day 1-min bars for gap candidates.
Stops cleanly after MAX_SECONDS so the workflow can commit and re-dispatch itself."""
import os, json, time, gzip, io, re, sys, urllib.request, urllib.parse, urllib.error, datetime as dt
from zoneinfo import ZoneInfo
import pandas as pd
NY = ZoneInfo('America/New_York'); T0 = time.time(); MAX = int(os.environ.get('MAX_SECONDS', '18600'))
H = {'APCA-API-KEY-ID': os.environ['ALPACA_KEY_ID'], 'APCA-API-SECRET-KEY': os.environ['ALPACA_SECRET'], 'accept': 'application/json'}
ST = 'store'; LAST = [0.0]; CALLS = [0]
def timeup(): return time.time() - T0 > MAX
def get(url, q):
    u = url + '?' + urllib.parse.urlencode(q)
    for k in range(8):
        w = 0.32 - (time.time() - LAST[0])
        if w > 0: time.sleep(w)
        LAST[0] = time.time(); CALLS[0] += 1
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=90).read())
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500: time.sleep(4 * (k + 1)); continue
            raise
        except Exception: time.sleep(4 * (k + 1))
    raise RuntimeError('gave up ' + u[:120])
def bars(syms, tf, start, end):
    out, tok = {}, None
    while True:
        q = {'symbols': ','.join(syms), 'timeframe': tf, 'start': start, 'end': end, 'feed': 'sip', 'adjustment': 'split', 'limit': 10000}
        if tok: q['page_token'] = tok
        j = get('https://data.alpaca.markets/v2/stocks/bars', q)
        for s, v in (j.get('bars') or {}).items(): out.setdefault(s, []).extend(v)
        tok = j.get('next_page_token')
        if not tok: return out

# ---------- stage 1: news ----------
def news():
    d = f'{ST}/news'; os.makedirs(d, exist_ok=True)
    m = pd.Timestamp('2026-04-01'); today = pd.Timestamp.utcnow().tz_localize(None).normalize()
    while m <= today:
        f = f'{d}/{m:%Y-%m}.jsonl.gz'; nxt = m + pd.offsets.MonthBegin(1)
        complete = nxt <= today - pd.Timedelta(days=1)
        if os.path.exists(f) and complete: m = nxt; continue
        rows, tok = [], None
        while True:
            q = {'start': f'{m:%Y-%m-%d}T00:00:00Z', 'end': f'{min(nxt, today + pd.Timedelta(days=1)):%Y-%m-%d}T00:00:00Z', 'limit': 50, 'sort': 'asc', 'include_content': 'false'}
            if tok: q['page_token'] = tok
            j = get('https://data.alpaca.markets/v1beta1/news', q)
            for x in j.get('news', []):
                rows.append({k: x.get(k) for k in ['id', 'created_at', 'updated_at', 'symbols', 'headline', 'source']} | {'summary': (x.get('summary') or '')[:400]})
            tok = j.get('next_page_token')
            if not tok: break
        with gzip.open(f, 'wt') as fh:
            for r in rows: fh.write(json.dumps(r, separators=(',', ':')) + '\n')
        print('news', f'{m:%Y-%m}', len(rows), flush=True); m = nxt

# ---------- stage 2: universe + daily bars ----------
EXCL = re.compile(r'\b(ETF|ETN|ProShares|Direxion|iShares|SPDR|Invesco|Vanguard|Leveraged|Ultra|[23]X|Fund|Warrant|Rights?|Units?)\b', re.I)
def universe():
    f = f'{ST}/universe.csv'
    if os.path.exists(f): return pd.read_csv(f, keep_default_na=False, na_values=[])
    a = get('https://paper-api.alpaca.markets/v2/assets', {'status': 'all', 'asset_class': 'us_equity'})
    u = pd.DataFrame([{k: x.get(k) for k in ['symbol', 'name', 'exchange', 'status', 'tradable']} for x in a])
    u = u[u.exchange.isin(['NYSE', 'NASDAQ', 'AMEX', 'ARCA', 'BATS'])]
    u = u[~u.name.fillna('').str.contains(EXCL)]
    u = u[u.symbol.str.fullmatch(r'[A-Z]{1,5}')]
    os.makedirs(ST, exist_ok=True); u.to_csv(f, index=False); print('universe', len(u), flush=True); return u
def daily(u):
    d = f'{ST}/daily'; os.makedirs(d, exist_ok=True); syms = u.symbol.tolist()
    this_year = dt.date.today().year
    for y in range(2017, this_year + 1):
        f = f'{d}/{y}.csv.gz'
        if os.path.exists(f) and y < this_year: continue
        end = f'{y}-12-31' if y < this_year else str(dt.date.today() - dt.timedelta(days=1))  # free plan: no SIP data from the last 15 min
        recs = []
        for i in range(0, len(syms), 400):
            for s, v in bars(syms[i:i + 400], '1Day', f'{y}-01-01', end).items():
                for b in v: recs.append((s, b['t'][:10], b['o'], b['h'], b['l'], b['c'], b['v']))
        pd.DataFrame(recs, columns=['sym', 'date', 'o', 'h', 'l', 'c', 'v']).to_csv(f, index=False)
        print('daily', y, len(recs), 'calls', CALLS[0], flush=True)
        if timeup(): return False
    return True

# ---------- stage 3: per-day minute bars for gap candidates ----------
def candidates():
    D = pd.concat([pd.read_csv(f'{ST}/daily/{x}', keep_default_na=False, na_values=['']) for x in sorted(os.listdir(f'{ST}/daily'))])
    D = D.sort_values(['sym', 'date']); D['pc'] = D.groupby('sym').c.shift(1); D['pv'] = D.groupby('sym').v.shift(1)
    D['og'] = D.o / D.pc - 1
    c = D[(D.pc >= 2) & (D.og.abs() >= 0.025) & (D.v >= 200_000) & (D.date >= '2018-01-01')]
    return c[['sym', 'date', 'pc']]
def minutes(c):
    d = f'{ST}/min'; os.makedirs(d, exist_ok=True)
    days = sorted(c.date.unique(), reverse=True)   # newest first: the news era is ready first
    today = str(dt.date.today()); done = 0
    for day in days:
        if day >= today: continue
        fm = f'{d}/{day[:7]}'; os.makedirs(fm, exist_ok=True)
        fe = f'{fm}/{day}_events.csv'
        if os.path.exists(fe): continue
        cc = c[c.date == day]; pcs = dict(zip(cc.sym, cc.pc)); syms = cc.sym.tolist()
        ev, keep = [], []
        for i in range(0, len(syms), 100):
            got = bars(syms[i:i + 100], '1Min', f'{day}T08:00:00Z', f'{day}T21:00:00Z')
            for s, v in got.items():
                b = pd.DataFrame(v)
                if b.empty: continue
                t = pd.to_datetime(b.t).dt.tz_convert(NY); b['m'] = t.dt.hour * 60 + t.dt.minute
                pm = b[(b.m >= 240) & (b.m < 570)]
                if pm.empty: continue
                p925 = pm[pm.m < 565].c.iloc[-1] if (pm.m < 565).any() else None
                if p925 is None: continue
                g = p925 / pcs[s] - 1; pmv = pm.v.sum()
                if abs(g) <= 0.03 or pmv < 100_000 or p925 < 2: continue
                sess = b[(b.m >= 570) & (b.m < 960)]
                if sess.empty: continue
                ev.append({'date': day, 'sym': s, 'pc': pcs[s], 'p925': p925, 'gap': round(g, 5), 'pm_high': pm.h.max(), 'pm_low': pm.l.min(),
                           'pm_vol': int(pmv), 'pm_high_min': int(pm.m[pm.h.idxmax()]), 'open': sess.o.iloc[0]})
                keep.append(sess.assign(sym=s)[['sym', 'm', 'o', 'h', 'l', 'c', 'v']])
        if keep: pd.concat(keep).to_csv(f'{fm}/{day}_bars.csv.gz', index=False)
        pd.DataFrame(ev, columns=['date', 'sym', 'pc', 'p925', 'gap', 'pm_high', 'pm_low', 'pm_vol', 'pm_high_min', 'open']).to_csv(fe, index=False)
        done += 1
        if done % 20 == 0: print('minutes', day, 'cands', len(syms), 'events', len(ev), 'calls', CALLS[0], 'elapsed', int(time.time() - T0), flush=True)
        if timeup(): return False
    return True

stage = sys.argv[1] if len(sys.argv) > 1 else 'all'
news()
u = universe()
ok = daily(u)
if ok and stage == 'all':
    ok = minutes(candidates())
open('status.txt', 'w').write('done' if ok else 'more')
print('STATUS', 'done' if ok else 'more', 'calls', CALLS[0], flush=True)
