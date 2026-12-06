# Playbook, market regime and the NVDA card check (notes to pick up later)

Written 2026-12-04 (Day 140 follow-up). No STA code was changed. These are notes, not a plan.

## 1. Where the work is

- Playbook dashboard (private): https://claude.ai/artifact/PPG6Bi4mF34NmXNiTdq4GN
- Older Beginner Playbook (shared by link): https://claude.ai/artifact/CfnNDEEs8jS112MuTU4HPp
- Research prompt never run: `PLAYBOOK_RESEARCH_PROMPT_DAY127.md` (ROADMAP #21)
- The app has no credit spreads, GDP, retail sales, PCE or 10-year yield.

## 2. STA's market regime rule

- Unfavorable: VIX above 30, or SPY below its 200-day average.
- Favorable: VIX below 20, SPY above its 200-day average, 50-day average not falling.
- Neutral: everything else.
- Code: `frontend/src/utils/categoricalAssessment.js` (`assessRiskMacro`) and `backend/backtest/categorical_engine.py` (`assess_risk_macro`).
- Dec 3 close: SPY 739.18, 200-day 732.17 (+1.0%), 50-day 754.68 and falling, VIX 18.46. Label: Neutral.
- Our own earlier proof is for the 50-day part only and is weak: bear-market trades 9 to 7, win rate 55.56% to 71.43% (Coherence Audit Day 57).

## 3. Test on public data (run 2026-12-04)

Rules were written before running. Yahoo data. Signal at the close, used two closes later. Cash earns 0. No trading costs.

| Period | Yearly return: always hold / only above 200-day | Worst fall: always hold / rule |
|---|---|---|
| S&P price 1929-2026 | 6.03% / 6.79% | -86.2% / -53.7% |
| S&P price 1929-1960 | 2.97% / 6.50% | -86.2% / -53.7% |
| S&P price 1960-2007 | 6.97% / 7.06% | -49.1% / -22.7% |
| S&P price 2007-2026 | 8.67% / 6.59% | -56.8% / -23.1% |
| SPY with dividends 1994-2007 | 10.77% / 10.29% | -47.5% / -16.6% |
| SPY with dividends 2007-2026 | 10.65% / 7.40% | -55.2% / -23.5% |
| SPY with dividends 2010-2026 | 13.83% / 8.26% | -33.7% / -23.5% |

About 6 to 6.5 switches a year.

Next 21 trading days after each STA label, SPY 1994-2026 (all days: +0.96% average):

| Label | Days | Separate spells | Average | Median | Times up | 1 in 20 worse than | Lost more than 8% |
|---|---|---|---|---|---|---|---|
| Favorable | 4658 | 224 | +0.76% | +1.25% | 66.0% | -5.0% | 1.3% |
| Neutral | 1665 | 277 | +1.66% | +2.24% | 70.8% | -6.1% | 2.0% |
| Unfavorable | 1976 | 130 | +0.83% | +1.59% | 59.9% | -10.7% | 10.0% |

Unfavorable average: -0.13% in 1994-2009, +2.55% in 2010-2026.

**Reading:** the 200-day filter cut the worst falls in every period and has cost return since 2007. The labels point to the size of the danger, not the direction. The VIX lines at 20 and 30 are not proven. The 21-day windows overlap, so trust the spell counts more than the day counts.

**Outside research (seen only as search summaries):**
- Faber, 10-month average: https://www.scribd.com/doc/116881446/SSRN-id962461
- Zakamulin: https://papers.ssrn.com/abstract=2677212
- Journal of Asset Management 2014: https://ideas.repec.org/a/pal/assmgt/v15y2014i4d10.1057_jam.2014.25.html
- VIX after very high readings (broker article): https://www.interactivebrokers.com/campus/traders-insight/securities/macro/vix-50-why-this-rare-signal-may-mark-the-start-of-a-bull-market/

## 4. NVDA Trade Setup card check (2026-12-04)

Card: Buy 124.30, Stop 101.64, Target 163.63, reward:risk 1.7, based on the Dec 3 close of 150.57.

Checked and matching:
- Arithmetic (17.4% below, 18.2% stop, 31.6% target, 1.74, 8.7% above).
- ATR(14): app 11.33, separate calculation on Yahoo unadjusted bars 11.36.
- Swing dates: 124.30 is the Nov 20 low, 163.63 is the Mar 30 low.
- Interactive Brokers and Yahoo traded prices agree: Nov 20 low 124.51 / 124.50, Mar 30 low 164.27, Oct 6 high 243.37.

Things to know:
- The card uses dividend-adjusted prices (Yahoo adjusted gives exactly 124.30, 163.63, 242.98). A broker chart shows about 0.2% to 0.4% higher on these dates.
- Support is one day only (Nov 20), the low of the year. Next day up 31.5% on Yahoo.
- The Nov 25 low (about 141) is not a level: the Nov 20 low is within 5 bars before it. On Dec 4 morning price was already below it.
- ATR is large: 11.33, while the middle daily true range of the last 60 days is 6.69. The stop is 2 x ATR, so it is wide.
- ADX 43.6 is a strong trend that is DOWN (DI- 39.2, DI+ 19.0). The card line does not show the direction.
- Dec 4, 09:53 New York: about 139.7, down 7.2% (Tradier through the app, Yahoo agrees). Buy 124.30 is then about 11% below price.

## 5. Open items (nothing approved yet)

- Test STA's own entry rules with and without the regime gate (the biggest gap).
- Check section 3 on a second data source (for example Ken French's market data).
- Show trend direction next to ADX on the Trade Setup card; say on the card that levels are dividend-adjusted. (Code changes: need a plan.)
- Empty CPI card on the Context tab; FRED key appears inside error URLs in `backend/backend.log`.
- Credit-spread card; building the playbook into STA.

## 6. Script for section 3

The first copy was in a temporary folder, so it is saved here. Run with `backend/venv/bin/python -I <file> 20`.

```python
# RULES FIXED BEFORE RUNNING (STA assess_risk_macro as written; no tuning afterwards)
# above = close > 200-day SMA. 50-decline = 50-day SMA down more than 1% (STA's definition checked in code below)
# Unfavorable: VIX>30 or not above. Favorable: VIX<20 and above and not 50-declining. Else Neutral.
# Signal at close t, returns start close t+1. Cash earns 0. No costs.
import yfinance as yf, pandas as pd, numpy as np, sys
def get(t,s): 
    d=yf.download(t,start=s,end='2026-12-04',progress=False,auto_adjust=True)['Close']
    return d[t].dropna() if hasattr(d,'columns') else d.dropna()
def timing(px,label,start,end='2026-12-04'):
    ma=px.rolling(200).mean(); on=(px>ma).astype(float)[ma.notna()]
    r=px.pct_change()
    pos=on.shift(2).reindex(r.index)
    for name,ret in (('buy and hold',r),('only above 200d',r*pos)):
        x=ret[pos.notna()&(ret.index>=start)&(ret.index<end)].fillna(0)
        eq=(1+x).cumprod();yrs=len(x)/252
        print(f'{label:10} {start[:4]}-{end[:4]} {name:16} yearly {100*(eq.iloc[-1]**(1/yrs)-1):6.2f}%  worst fall {100*(eq/eq.cummax()-1).min():6.1f}%  swing {100*x.std()*252**.5:5.1f}%')
    sw=on.diff().abs().sum()/(len(on)/252); print('   switches per year',round(sw,1))
g=get('^GSPC','1927-12-30'); s=get('SPY','1993-01-01'); v=get('^VIX','1990-01-01')
print(g.index[0],s.index[0],v.index[0])
for a,b in [('1929-01-01','2026-12-04'),('1929-01-01','1960-01-01'),('1960-01-01','2007-01-01'),('2007-01-01','2026-12-04')]: timing(g,'S&P price',a,b)
for a,b in [('1994-01-01','2007-01-01'),('2007-01-01','2026-12-04'),('2010-01-01','2026-12-04')]: timing(s,'SPY total',a,b)
ma=s.rolling(200).mean();m50=s.rolling(50).mean();dec=(m50/m50.shift(int(sys.argv[1]))-1)<-0.01
d=pd.DataFrame({'p':s,'v':v.reindex(s.index),'ab':s>ma,'dec':dec})[ma.notna()].dropna()
lab=np.where((d.v>30)|~d.ab,'Unfavorable',np.where((d.v<20)&~d.dec,'Favorable','Neutral'))
d['lab']=lab
px=s
for h in (21,):
    f=(px.shift(-h-1)/px.shift(-1)-1).reindex(d.index); d['f']=f*100
for per,sub in [('1994-2026',d),('1994-2009',d[:'2009']),('2010-2026',d['2010':])]:
    sub=sub.dropna(subset=['f'])
    print('\n',per,'next 21 days after each label (all days:',round(sub.f.mean(),2),')')
    for l in ['Favorable','Neutral','Unfavorable']:
        z=sub[sub.lab==l].f; ep=((sub.lab==l)&(sub.lab.shift()!=l)).sum()
        print(f'{l:12} days {len(z):5} spells {ep:3} avg {z.mean():5.2f}% median {z.median():5.2f}% up {100*(z>0).mean():4.1f}% worst-1-in-20 {z.quantile(.05):6.1f}% loss>8% {100*(z<-8).mean():4.1f}%')
today=d.iloc[-1]; print('today',d.index[-1].date(),today.lab,round(today.v,2))

```

## 7. "Turned here 1x / 2x": is it accurate? (tested 2026-12-04)

**The count is right.** A separate recount of 874 zones on 117 tickers: 0 differences.

**The count depends on the daily swing size (ATR).** NVDA with ATR 11.33 shows one zone 169.6-178.5 (6 turns). With ATR 6.69 it splits into 4 and 2. The 124.3 and 163.6 zones stay at 1.

**More turns did not hold better.** History test, 117 tickers, Dec 2017 to Nov 2026, up to 10 years each from Yahoo (adjusted). Rules fixed before running (top of the script). Held = a close 1 ATR back on the good side comes first, within 10 days of the touch. Made-up levels sit at the same kind of distance, 5 shuffles.

| Nearest zone | Turns | Touches | Held, of decided: real | Made-up level |
|---|---|---|---|---|
| Support | 1 | 8122 | 51.9% | 52.8% |
| Support | 2 | 3573 | 52.7% | 52.5% |
| Support | 3 | 2188 | 50.4% | 52.2% |
| Support | 4+ | 2659 | 51.3% | 51.4% |
| Resistance | 1 | 9406 | 42.4% | 43.0% |
| Resistance | 2 | 3857 | 40.8% | 43.6% |
| Resistance | 3 | 2391 | 40.7% | 41.6% |
| Resistance | 4+ | 3942 | 43.6% | 43.5% |

2+ turns minus 1 turn: support -0.3 points (95% range -2.6 to +1.7), resistance -0.5 (-2.3 to +1.3). Similar before 2023 and from 2023.

Limits: one definition of "held"; today's ticker list (picked with hindsight); daily bars; does not test the stop, target or any trade result.

Script (run from an empty folder, it downloads and saves `data.pkl` there):

```python
# RULES FIXED BEFORE RUNNING
# Levels: the app's own compute_simple_sr on data up to day t only (no look-ahead). t every 5th bar after 252 bars.
# Level = nearest support (zone high) / resistance (zone low); zones price is inside are skipped.
# Touch = first day in the next 21 where low<=support (high>=resistance).
# Within touch day..+10: first CLOSE 1 ATR back on the good side = held; 1 ATR through = broke; else neither.
# Same (ticker, side, touch day) counted once. Control = made-up level at a distance (in ATR) shuffled within the same turn group, 5 shuffles.
import sys, pickle, numpy as np, pandas as pd, datetime, logging
B='/Users/balajik/projects/swing-trade-analyzer/backend'; sys.path.append(B); logging.disable(logging.CRITICAL)
import yfinance as yf, simple_sr, split_adjust
U=open(B+'/audit_universe.txt').read().split()[:117]
END='2026-12-03'
try: data=pickle.load(open('data.pkl','rb'))
except FileNotFoundError:
    data={}
    for t in U:
        d=yf.Ticker(t).history(period='10y',auto_adjust=True)
        if len(d)==0: continue
        d.columns=[c.lower() for c in d.columns]; d=d[['open','high','low','close','volume']]
        d.index=pd.to_datetime(d.index.strftime('%Y-%m-%d')); d=d[d.index<=END].dropna(subset=['high','low','close'])
        r=split_adjust.fix_frame(d,t); data[t]=r[0] if isinstance(r,tuple) else r
    pickle.dump(data,open('data.pkl','wb'))
NOW=datetime.datetime(2027,1,15,12,0,tzinfo=datetime.timezone.utc)

# 1) independent recount of today's zones
def mine(df,atr):
    h,l=df.high.values,df.low.values;n=len(df);sw=[]
    for arr,f in ((h,max),(l,min)):
        last=None
        for i in range(max(5,n-252),n-5):
            if arr[i]==f(arr[i-5:i+6]):
                if last and round(last[1],2)==round(arr[i],2) and i-last[0]<11: last=(i,arr[i]);continue
                last=(i,arr[i]);sw.append(arr[i])
    z=[]
    for p in sorted(sw):
        if z and p-z[-1][-1]<=0.5*atr and p-z[-1][0]<=atr: z[-1].append(p)
        else: z.append([p])
    return z
tot=bad=0
for t,d in data.items():
    d=d.tail(520)
    if len(d)<60: continue
    r=simple_sr.compute_simple_sr(d,now=NOW); z=mine(d,r['atr'])
    for q in r['zones']:
        tot+=1; m=[x for x in z if abs(x[0]-q['low'])<0.011]
        if not m or len(m[0])!=q['swings']: bad+=1; print('differs',t,q['low'],q['swings'],[len(x) for x in m])
print('recount: zones',tot,'different',bad,'tickers',len(data))
d=data['NVDA'].tail(520); r=simple_sr.compute_simple_sr(d,now=NOW)
sw=simple_sr._swings(d,5,252)
for a in (r['atr'],6.69):
    print('NVDA zones with ATR',round(a,2),[(round(z['low'],1),round(z['high'],1),len(z['_members'])) for z in simple_sr._zones(sw,a) if 110<z['low']<200])

# 2) does the count matter
ev=[];seen=set();samples=[]
for t,d in data.items():
    n=len(d)
    for i in range(252,n-1,5):
        s=d.iloc[max(0,i-519):i+1]
        try: r=simple_sr.compute_simple_sr(s,now=NOW)
        except simple_sr.SimpleSRError: continue
        for side in ('support','resistance'):
            q=next((z for z in r['zones'] if z['nearest'] and z['side']==side and not z['insideZone']),None)
            if q is None: continue
            edge=q['high'] if side=='support' else q['low']
            sg=1 if side=='support' else -1
            samples.append((t,i,side,min(q['swings'],4),sg*(r['currentPrice']-edge)/r['atr'],r['atr'],r['currentPrice'],edge))
H={t:(d.high.values,d.low.values,d.close.values,d.index) for t,d in data.items()}
def run(t,i,side,edge,atr):
    h,l,c,ix=H[t];n=len(c)
    for j in range(i+1,min(i+22,n)):
        if (l[j]<=edge) if side=='support' else (h[j]>=edge):
            if j+10>=n: return None
            sg=1 if side=='support' else -1
            for k in range(j,j+11):
                m=sg*(c[k]-edge)
                if m>=atr: return j,'held',ix[j]
                if m<=-atr: return j,'broke',ix[j]
            return j,'neither',ix[j]
    return None
def collect(edges,kind):
    out=[];seen=set()
    for (t,i,side,g,dist,atr,px,_),e in zip(samples,edges):
        x=run(t,i,side,e,atr)
        if x and (t,side,x[0]) not in seen:
            seen.add((t,side,x[0])); out.append((kind,side,g,x[1],x[2].strftime('%Y-%m'),t))
    return out
rows=collect([s[7] for s in samples],'real')
rng=np.random.default_rng(1)
S=pd.DataFrame(samples,columns=['t','i','side','g','dist','atr','px','edge'])
for rep in range(5):
    d2=S.groupby(['side','g'])['dist'].transform(lambda x: rng.permutation(x.values))
    sg=np.where(S.side=='support',1,-1)
    rows+=collect(list(S.px-sg*d2*S.atr),'fake%d'%rep)
R=pd.DataFrame(rows,columns=['kind','side','g','out','month','t'])
R['k']=np.where(R.kind=='real','real','fake')
print('\ndates',R.month.min(),R.month.max(),'samples',len(samples))
def share(x): 
    dec=x[x.out!='neither']; return 100*(dec.out=='held').mean()
months=sorted(R.month.unique())
def boot(fn,df,B=600):
    g={m:v for m,v in df.groupby('month')};ks=list(g);v=[]
    for _ in range(B):
        s=pd.concat([g[k] for k in rng.choice(ks,len(ks))]);v.append(fn(s))
    return np.percentile(v,[2.5,97.5]).round(1)
for side in ('support','resistance'):
    print('\n',side.upper())
    for g in (1,2,3,4):
        a=R[(R.side==side)&(R.g==g)]; x=a[a.k=='real']; f=a[a.k=='fake']
        ci=boot(lambda s: share(s[s.k=='real'])-share(s[s.k=='fake']),a,400)
        print(f'turns {g}{"+" if g==4 else " "} touches {len(x):5} held {100*(x.out=="held").mean():4.1f}% broke {100*(x.out=="broke").mean():4.1f}% neither {100*(x.out=="neither").mean():4.1f}% | held of decided real {share(x):4.1f}% fake {share(f):4.1f}% gap CI {ci}')
    a=R[(R.side==side)&(R.k=='real')]
    print(' 2+ minus 1:',round(share(a[a.g>1])-share(a[a.g==1]),1),'CI',boot(lambda s: share(s[s.g>1])-share(s[s.g==1]),a))
    for lab,sub in (('to 2022',a[a.month<'2023']),('2023 on',a[a.month>='2023'])):
        print(' ',lab,{g:(round(share(sub[sub.g==g]),1),len(sub[sub.g==g])) for g in (1,2,3,4)})
```

## 8. TQQQ.TO (BetaPro 3x Nasdaq-100): how STA handled it (2026-12-04, about 11:46 New York)

The user's paste showed symbol "QQQ"; the price and change (25.34, -1.69 from 27.03) match TQQQ.TO.

Works: prices and live quote (Yahoo), 200/50/21-day facts, ADX with direction in Technical Read, mean-reversion read, breakout read, QQQ line in the market backdrop. The API classes it "Leveraged ETF".

Gaps seen on the real page:
- Not in `leveraged_underlyings.json` (neither TQQQ.TO nor TQQQ): no Leveraged Fund Check card. The page says "Exchange-traded fund (ETF)"; no 3x line seen in the page text.
- Trade Setup during the session: Buy 25.29, target 25.65 (+1.4%), stop 21.03 (-16.8%), 0.1 : 1. The ruler's CLOSE is 27.03, above the target and inside the "resistance" zone 25.65-27.06. Zones are sided by the live price; the card measures from the last close.
- `QQQ.TO` (no such symbol on Yahoo): /api/stock answers 503 "rate limit or outage, try again"; /api/sr answers 404 "No data". One call each.
- `QQQ` alone is the US Invesco QQQ, a different, unleveraged fund.

Measured to Dec 3 (Yahoo adjusted):

| Period | QQQ | 3 x QQQ | TQQQ (US) | TQQQ.TO |
|---|---|---|---|---|
| 1 month | -1.9% | -5.7% | -11.4% | -11.4% |
| 3 months | -5.1% | -15.4% | -22.7% | -23.3% |
| 6 months | -9.3% | -27.9% | -37.4% | -38.4% |
| 1 year | +11.6% | +34.8% | +5.9% | +1.5% |

Daily multiple against QQQ over the last year: TQQQ.TO 2.95, TQQQ 2.94.

Possible work (needs a plan): add TQQQ.TO and TQQQ to the leveraged map (ROADMAP #33); fix the in-session Trade Setup mix; correct the QQQ.TO error text.
