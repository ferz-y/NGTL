import json,pandas as pd,numpy as np
from scipy import stats
KPS=['East Gate','West Gate','Upstream of James River']
iso=lambda x:x.strftime('%Y-%m-%d')
# ---------- load CER
df=pd.read_csv('/mnt/user-data/uploads/40fee23a-ngtl-throughput-and-capacity.csv',parse_dates=['Date']).rename(columns={'Capacity (1000 m3/d)':'cap','Throughput (1000 m3/d)':'thr','Key Point':'kp'})
K=35314.7/1e9
cer={}
for kp in KPS:
    d=df[df.kp==kp].set_index('Date').sort_index(); d['t']=d.thr*K; d['c']=d.cap*K; d['u']=d.t/d.c; cer[kp]=d
LAST=df.Date.max()
# ---------- load EIA
def load(sid):
    for line in open('/home/claude/gas/eia/NG.txt'):
        if line.startswith('{"series_id":"%s"'%sid): return json.loads(line)
def ser(sid):
    o=load(sid); out={}
    for d,v in o['data']:
        if v is None: continue
        out[pd.Timestamp(d[:4]+'-'+d[4:6]+'-01') if len(d)==6 else pd.Timestamp(d)]=float(v)
    return pd.Series(out).sort_index()
vol=ser('NG.NA1277_YEPRT-NCA_2.M'); pr=ser('NG.NA1277_YEPRT-NCA_3.M'); hh=ser('NG.RNGWHHD.D')
BTU=1.037   # MMBtu per Mcf, assumption (EIA typical average heat content)
X={}
# ================= ITEM 1: monthly link
wg=cer['West Gate']; mu=wg.u.resample('MS').mean(); mt=wg.t.resample('MS').mean()
hhm=hh.resample('MS').mean()
M=pd.DataFrame({'wg_u':mu,'wg_t':mt,'epo_vol':vol/1000/vol.index.days_in_month,'border':pr/BTU,'hh':hhm}).dropna()
M['spread']=M.border-M.hh
M=M[M.index>='2011-01-01']
print('months',len(M),M.index.min(),M.index.max())
def pear(a,b): r,p=stats.pearsonr(a,b); return float(r)
ds=lambda s:s-s.groupby(s.index.month).transform('mean')
S={}
S['recon_r']=pear(M.wg_t,M.epo_vol); S['recon_ratio']=float((M.epo_vol/M.wg_t).mean()); S['recon_ratio_recent']=float((M.epo_vol/M.wg_t)[M.index>='2023-01-01'].mean())
for nm,sub in [('all',M),('2011-18',M[M.index<'2019-01-01']),('2019-26',M[M.index>='2019-01-01'])]:
    S['lvl_'+nm]=pear(sub.wg_u,sub.spread); S['des_'+nm]=pear(ds(sub.wg_u),ds(sub.spread)); S['n_'+nm]=len(sub)
S['dif_all']=pear(M.wg_u.diff().dropna(),M.spread.diff().dropna())
for nm,sub in [('all',M),('2011-18',M[M.index<'2019-01-01']),('2019-26',M[M.index>='2019-01-01'])]:
    S['sp_'+nm]=float(stats.spearmanr(sub.wg_u,sub.spread)[0])
S['mean_spread_all']=float(M.spread.mean()); S['mean_spread_1118']=float(M[M.index<'2019-01-01'].spread.mean()); S['mean_spread_1926']=float(M[M.index>='2019-01-01'].spread.mean())
S['mean_spread_mar_sep26']=float(M.spread['2026-03-01':'2026-09-01'].mean())
S['top_premium']=[[d.strftime('%Y-%m'),float(v)] for d,v in M.spread.nlargest(2).items()]
S['wg_u_corr_note']=0
print({k:(round(v,3) if isinstance(v,float) else v) for k,v in S.items()})
M['q']=pd.qcut(M.wg_u,5,labels=False)
Q=M.groupby('q').agg(n=('spread','size'),ulo=('wg_u','min'),uhi=('wg_u','max'),spread=('spread','mean'),sd=('spread','std')); Q['se']=Q.sd/np.sqrt(Q.n); print(Q.round(3))
print(M.tail(10).round(3))
X['link']={'dates':[iso(d) for d in M.index],'wg_u':[round(v,4) for v in M.wg_u],'wg_t':[round(v,4) for v in M.wg_t],'epo':[round(v,4) for v in M.epo_vol],'border':[round(v,3) for v in M.border],'hh':[round(v,3) for v in M.hh],'spread':[round(v,3) for v in M.spread],
  'stats':S,'quint':[{'n':int(r.n),'ulo':r.ulo,'uhi':r.uhi,'mean':r.spread,'se':r.se} for _,r in Q.iterrows()],'btu':BTU}
# ================= ITEM 2: January 2026 case study
a,b=pd.Timestamp('2026-01-05'),pd.Timestamp('2026-02-20'); days=pd.date_range(a,b)
hhd=hh.reindex(days).ffill()
case={'dates':[iso(d) for d in days],'hh':[round(float(v),2) for v in hhd],'trading':[bool(d in hh.index) for d in days]}
for kp in KPS: case['u_'+kp]=[round(float(cer[kp].u.get(d,np.nan)),4) for d in days]
# weekly storage by region
REG={'Lower 48':'R48','East':'R31','Midwest':'R32','South Central':'R33','Mountain':'R34','Pacific':'R35'}
SW={}
for nm,c in REG.items():
    SW[nm]=ser(f'NG.NW2_EPG0_SWO_{c}_BCF.W')
Sd={nm:s.resample('D').interpolate() for nm,s in SW.items()}
wks=[w for w in SW['Lower 48'].index if a<=w<=b+pd.Timedelta(days=1)]
weeks=[]
for w in wks:
    row={'wk':iso(w)}
    for nm in REG:
        s=SW[nm]; chg=s[w]-s[w-pd.Timedelta(days=7)]
        norm=np.mean([Sd[nm].get(w-pd.DateOffset(years=k))-Sd[nm].get(w-pd.Timedelta(days=7)-pd.DateOffset(years=k)) for k in range(1,6)])
        row[nm]=[float(chg),float(norm)]
    weeks.append(row)
case['weeks']=weeks
# rank of the biggest weekly withdrawal in L48 history
chgs=SW['Lower 48'].diff().dropna(); pk=chgs.idxmin(); case['biggest_draw']={'wk':iso(pk),'bcf':float(chgs.min())}
case['draw_rank']=[{'wk':iso(w),'bcf':float(v)} for w,v in chgs.nsmallest(5).items()]
case['jr_record']={'date':'2026-01-25','bcf':float(cer['Upstream of James River'].t.max()),'is_max':bool(cer['Upstream of James River'].t.idxmax()==pd.Timestamp('2026-01-25'))}
case['peak']={'date':'2026-01-23','price':float(hh['2026-01-23']),'pre':float(hh['2026-01-16']),'dow':'Friday'}
case['peak_util']={kp:float(cer[kp].u['2026-01-23']) for kp in KPS}; case['peak_t']={kp:float(cer[kp].t['2026-01-23']) for kp in KPS}
case['jan_avg_util']={kp:float(cer[kp].u['2026-01-05':'2026-01-16'].mean()) for kp in KPS}; case['spike_avg_util']={kp:float(cer[kp].u['2026-01-20':'2026-01-30'].mean()) for kp in KPS}
print(json.dumps({k:v for k,v in case.items() if k not in('dates','hh','trading') and not k.startswith('u_')},indent=0,default=float)[:2500])
X['case']=case
# ================= ITEM 4: operations
ops={'cap_events':{},'qc':{}}
START=pd.Timestamp('2019-01-01'); exp_days=(LAST-START).days+1
for kp in KPS:
    d=cer[kp].loc[START:LAST]; c=d.c; ch=c.pct_change().abs(); ev=ch[ch>=0.01].index
    evs=[]
    for e in ev:
        before=float(c.shift(1)[e]); after=float(c[e])
        nxt=c[e:]; # duration at new level: days until capacity deviates >1% from 'after'
        dev=(nxt/after-1).abs()>0.01; dev.iloc[0]=False
        dur=int((dev.idxmax()-e).days) if dev.any() else int((LAST-e).days)+1
        evs.append({'d':iso(e),'from':round(before,3),'to':round(after,3),'pct':round((after/before-1)*100,1),'dur':dur,'open':not dev.any()})
    # collapse events within 3 days into first
    out=[];lastd=None
    for e in evs:
        dd=pd.Timestamp(e['d'])
        if lastd is not None and (dd-lastd).days<=3: lastd=dd; continue
        out.append(e); lastd=dd
    ops['cap_events'][kp]=out
    print(kp,len(evs),'raw ->',len(out),'events; last 3:',out[-3:])
    # QC
    thr=d.t
    ops['qc'][kp]={'rows':int(len(d)),'expected':int(exp_days),'dups':int(d.index.duplicated().sum()),'nulls':int(d[['t','c']].isna().sum().sum()),'nonpos':int((d.t<=0).sum()),'capnonpos':int((d.c<=0).sum()),
      'over100':float((d.u>1).mean()),'over105':float((d.u>1.05).mean()),'n105':int((d.u>1.05).sum()),
      'jump15':int(((d.t.diff().abs()/d.c.shift(1))>0.15).sum()),'maxjump_date':iso((d.t.diff().abs()/d.c.shift(1)).idxmax()),'maxjump':float((d.t.diff().abs()/d.c.shift(1)).max())}
    print(kp,ops['qc'][kp])
ops['qc']['_']={'asof':iso(LAST),'today':'2026-12-03','age':int((pd.Timestamp('2026-12-03')-LAST).days),
  'wg2025':float(cer['West Gate'].t['2025'].mean()),'jr2024':float(cer['Upstream of James River'].t['2024'].mean()),'recon_r':S['recon_r'],'recon_ratio':S['recon_ratio']}
X['ops']=ops
json.dump(X,open('/home/claude/gas/site/extra.json','w'),separators=(',',':'),default=float)
import os;print(os.path.getsize('/home/claude/gas/site/extra.json')//1024,'KB')
