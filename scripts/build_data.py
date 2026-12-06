import pandas as pd, numpy as np, json
SRC='/mnt/user-data/uploads/40fee23a-ngtl-throughput-and-capacity.csv'
df=pd.read_csv(SRC,parse_dates=['Date']).rename(columns={'Capacity (1000 m3/d)':'cap','Throughput (1000 m3/d)':'thr','Key Point':'kp'})
K=35314.7/1e9                      # 1000 m3/d -> Bcf/d  (1 m3 = 35.3147 cf)
KPS=['East Gate','West Gate','Upstream of James River']
df=df[df.kp.isin(KPS)].copy(); df['t']=df.thr*K; df['c']=df.cap*K; df['u']=df.t/df.c
LAST=df.Date.max(); START=pd.Timestamp('2019-01-01')
# sanity: CER published West Gate 2025 = 2.69 Bcf/d
print('WG 2025 avg', round(df[(df.kp=='West Gate')&(df.Year==2025)].t.mean(),3), 'JR 2024', round(df[(df.kp=='Upstream of James River')&(df.Year==2024)].t.mean(),2),'(CER: 2.69 / 11.76)')
idx=pd.date_range(START,LAST)
out={'asof':LAST.strftime('%Y-%m-%d'),'dates':[d.strftime('%Y-%m-%d') for d in idx],'kp':{},'cards':{},'annual':{},'monthly':{},'season':{},'brief':{}}
for kp in KPS:
    d=df[df.kp==kp].set_index('Date').sort_index()
    assert d.index.is_unique
    full=d.reindex(pd.date_range(d.index.min(),LAST))
    missing=full.t.isna().sum(); print(kp,'missing days',missing)
    full=full.interpolate(limit=3) if missing else full
    s=full.loc[START:LAST]
    out['kp'][kp]={'t':[round(x,4) for x in s.t],'c':[round(x,4) for x in s.c]}
    # cards
    L=full.loc[LAST-pd.Timedelta(days=29):LAST]; L90=full.loc[LAST-pd.Timedelta(days=89):LAST]
    L365=full.loc[LAST-pd.Timedelta(days=364):LAST]
    base=[]
    for k in range(1,6):
        a=(LAST-pd.Timedelta(days=89)).replace(year=(LAST-pd.Timedelta(days=89)).year-k); b=LAST.replace(year=LAST.year-k)
        base.append(full.loc[a:b][['t','c','u']].mean())
    B=pd.DataFrame(base).mean()
    ge=full[full.u>=.98]
    out['cards'][kp]={'u30':L.u.mean(),'t30':L.t.mean(),'head30':(L.c-L.t).mean(),'c30':L.c.mean(),
      'd90':int((L90.u>=.98).sum()),'d365':int((L365.u>=.98).sum()),
      'u90':L90.u.mean(),'t90':L90.t.mean(),'u90_norm':B.u,'t90_norm':B.t,
      'last98':ge.index.max().strftime('%Y-%m-%d') if len(ge) else None}
    # Jan-Sep like-for-like annual (window ends at the last month in data)
    lm=LAST.month
    w=full[(full.index.month<=lm)&(full.index.year>=2019)]
    g=w.groupby(w.index.year).agg(t=('t','mean'),c=('c','mean'),u=('u','mean'),d98=('u',lambda x:int((x>=.98).sum())))
    g['n']=w.groupby(w.index.year).size()
    out['annual'][kp]={str(y):{k:(round(float(v),4) if k!='d98' and k!='n' else int(v)) for k,v in r.items()} for y,r in g.iterrows()}
    # monthly util heatmap
    m=full.u.resample('MS').mean(); m=m[m.index>=START]
    out['monthly'][kp]={f"{i.year}-{i.month:02d}":round(float(v),4) for i,v in m.items()}
    # seasonal band for last 365 days (7-day rolling throughput vs same days of prior 5 years)
    r7=full.t.rolling(7,min_periods=5).mean()
    days=pd.date_range(LAST-pd.Timedelta(days=364),LAST); mn=[];mean=[];mx=[];cur=[]
    for dday in days:
        vals=[r7.get(dday-pd.DateOffset(years=k),np.nan) for k in range(1,6)]
        vals=[v for v in vals if v==v]
        mn.append(min(vals));mean.append(float(np.mean(vals)));mx.append(max(vals));cur.append(r7.get(dday))
    out['season'][kp]={'dates':[x.strftime('%Y-%m-%d') for x in days],'cur':[round(x,4) for x in cur],'min':[round(x,4) for x in mn],'mean':[round(x,4) for x in mean],'max':[round(x,4) for x in mx]}
for kp in KPS:
    c=out['cards'][kp]; print(kp,{k:(round(v,3) if isinstance(v,float) else v) for k,v in c.items()})
for kp in KPS:
    print(kp,{y:(round(v['u'],3),round(v['t'],3),round(v['c'],3),v['d98'],v['n']) for y,v in out['annual'][kp].items() if y in('2025','2026')})
json.dump(out,open('site/data.json','w'),separators=(',',':'),default=float)
import os; print(os.path.getsize('site/data.json')//1024,'KB')
