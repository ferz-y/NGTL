import json,pandas as pd,numpy as np
from scipy import stats
def load(sid):
    for line in open('/home/claude/gas/eia/NG.txt'):
        if line.startswith('{"series_id":"%s"'%sid): return json.loads(line)
st=load('NG.NW2_EPG0_SWO_R48_BCF.W'); hh=load('NG.RNGWHHD.D')
S=pd.Series({pd.Timestamp(d):float(v) for d,v in st['data'] if v is not None}).sort_index()
H=pd.Series({pd.Timestamp(d):float(v) for d,v in hh['data'] if v is not None}).sort_index()
LAST_S=S.index.max(); LAST_H=H.index.max()
Sd=S.resample('D').interpolate()   # daily interpolation for same-date sampling
def sd(d): return Sd.get(d,np.nan)
iso=lambda x:x.strftime('%Y-%m-%d')
M={'asofS':iso(LAST_S),'asofH':iso(LAST_H)}

# ---- storage vs 5-yr range, last 53 weeks
wk=S.index[S.index>LAST_S-pd.Timedelta(days=371)]
cur=[];mn=[];av=[];mx=[]
for d in wk:
    v=[sd(d-pd.DateOffset(years=k)) for k in range(1,6)]
    cur.append(S[d]);mn.append(min(v));av.append(float(np.mean(v)));mx.append(max(v))
M['stor']={'dates':[iso(d) for d in wk],'cur':cur,'min':[round(x,1) for x in mn],'avg':[round(x,1) for x in av],'max':[round(x,1) for x in mx]}
d=LAST_S; prev=d-pd.Timedelta(days=7)
wkchg=S[d]-S[prev]
chg5=np.mean([sd(d-pd.DateOffset(years=k))-sd(prev-pd.DateOffset(years=k)) for k in range(1,6)])
ly=sd(d-pd.DateOffset(years=1))
M['storcard']={'level':S[d],'avg5':M['stor']['avg'][-1],'min5':M['stor']['min'][-1],'max5':M['stor']['max'][-1],'lastyr':ly,'wkchg':wkchg,'wkchg5':chg5}
# ---- technicals on Henry Hub spot
P=H.copy(); lr=np.log(P).diff()
t=pd.DataFrame({'p':P})
t['sma20']=P.rolling(20).mean(); t['sma50']=P.rolling(50).mean(); t['sma200']=P.rolling(200).mean()
sdv=P.rolling(20).std(ddof=0); t['bbu']=t.sma20+2*sdv; t['bbl']=t.sma20-2*sdv
dlt=P.diff(); up=dlt.clip(lower=0); dn=-dlt.clip(upper=0)
ru=up.ewm(alpha=1/14,adjust=False,min_periods=14).mean(); rd=dn.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
t['rsi']=100-100/(1+ru/rd)
t['rv']=lr.rolling(20).std()*np.sqrt(252)*100
tail=t.iloc[-260:]
M['tech']={'dates':[iso(x) for x in tail.index]}
for c in ['p','sma20','sma50','sma200','bbu','bbl','rsi','rv']:
    M['tech'][c]=[None if np.isnan(x) else round(float(x),3) for x in tail[c]]
rvh=t.rv.dropna(); rvh=rvh[rvh.index>='2015-01-01']
L=t.iloc[-1]
M['techcard']={'p':L.p,'sma50':L.sma50,'sma200':L.sma200,'rsi':L.rsi,'rv':L.rv,'rv_pct':float((rvh<L.rv).mean()*100),
 'hi52':float(P.iloc[-252:].max()),'lo52':float(P.iloc[-252:].min()),'p_ago_20':float(P.iloc[-21]),
 'cross':'above' if L.sma50>L.sma200 else 'below','bbpos':float((L.p-L.bbl)/(L.bbu-L.bbl))}
# ---- event study
rows=[];skipped=0
for w in S.index:
    if w<pd.Timestamp('2015-02-01'): continue
    prev=w-pd.Timedelta(days=7)
    if prev not in S.index: continue
    c=S[w]-S[prev]
    norm=np.mean([sd(w-pd.DateOffset(years=k))-sd(prev-pd.DateOffset(years=k)) for k in range(1,6)])
    rel=w+pd.Timedelta(days=6)
    if rel not in P.index: skipped+=1; continue
    i=P.index.get_loc(rel)
    if i==0: continue
    ret=np.log(P.iloc[i]/P.iloc[i-1])*100
    rows.append((iso(w),iso(rel),c,norm,c-norm,ret))
E=pd.DataFrame(rows,columns=['wk','rel','chg','norm','sur','ret'])
print('events',len(E),'skipped(holiday etc)',skipped, E.wk.min(),E.wk.max())
def stat(e):
    r,p=stats.pearsonr(e.sur,e.ret); sl=stats.linregress(e.sur,e.ret)
    nz=e[(e.ret!=0)&(e.sur!=0)]; hit=((np.sign(nz.sur)!=np.sign(nz.ret))).sum()
    bp=stats.binomtest(int(hit),len(nz),.5).pvalue
    return {'n':len(e),'r':r,'p':p,'slope10':sl.slope*10,'hit':hit/len(nz),'hit_n':len(nz),'hit_p':bp}
E['yr']=E.wk.str[:4].astype(int); E['mo']=E.wk.str[5:7].astype(int)
S_all=stat(E); S_tr=stat(E[E.yr<=2022]); S_te=stat(E[E.yr>=2023])
S_inj=stat(E[(E.mo>=4)&(E.mo<=10)]); S_wd=stat(E[(E.mo>=11)|(E.mo<=3)])
for k,v in [('all',S_all),('2015-22',S_tr),('2023-26',S_te),('Apr-Oct',S_inj),('Nov-Mar',S_wd)]: print(k,{a:round(b,3) for a,b in v.items()})
E['q']=pd.qcut(E.sur,5,labels=False)
Q=E.groupby('q').agg(n=('ret','size'),lo=('sur','min'),hi=('sur','max'),mean=('ret','mean'),sd=('ret','std'))
Q['se']=Q.sd/np.sqrt(Q.n); print(Q.round(3))
# release-day vs other-day absolute move
lrp=(lr*100).dropna(); lrp=lrp[lrp.index>='2015-02-01']
relset=set(pd.to_datetime(E.rel)); isrel=lrp.index.isin(relset)
print('mean |move| release-days %.2f%%  other days %.2f%%  (thursdays-non-release %.2f%%)'%(lrp[isrel].abs().mean(),lrp[~isrel].abs().mean(),lrp[(~isrel)&(lrp.index.dayofweek==3)].abs().mean()))
M['event']={'stats':{'all':S_all,'train':S_tr,'test':S_te,'inj':S_inj,'wd':S_wd},
 'quint':[{'n':int(r.n),'lo':r.lo,'hi':r.hi,'mean':r['mean'],'se':r.se} for _,r in Q.iterrows()],
 'absmove':{'rel':float(lrp[isrel].abs().mean()),'oth':float(lrp[~isrel].abs().mean())},
 'skipped':skipped,'n':len(E),'first':E.wk.min(),'last':E.wk.max()}
# latest storage "surprise" (the newest report)
w=LAST_S; M['latest']={'wk':iso(w),'chg':wkchg,'norm':chg5,'sur':wkchg-chg5}
json.dump(M,open('/home/claude/gas/site/market.json','w'),separators=(',',':'),default=float)
import os;print(os.path.getsize('/home/claude/gas/site/market.json')//1024,'KB')
print({k:(round(v,3) if isinstance(v,float) else v) for k,v in M['storcard'].items()});print({k:(round(v,3) if isinstance(v,float) else v) for k,v in M['techcard'].items()});print(M['latest'])
