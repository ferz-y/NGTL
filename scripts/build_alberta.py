"""Build data/alberta.json: Alberta gas price vs Henry Hub, the utilization link,
the West Gate evidence and the capacity-growth comparison.

Inputs (edit the paths for your machine):
  AB_CSV  - Alberta natural gas reference price, C$/GJ, one row per year, columns 1..12
            (copied from alberta.ca/alberta-natural-gas-reference-price, Table 1)
  FX_CSV  - Bank of Canada daily USD/CAD (series FXUSDCAD), CSV download
  CER_CSV - CER NGTL throughput and capacity file
  EIA_TXT - EIA natural gas bulk file (NG.txt)
"""
import json, sys
import numpy as np, pandas as pd
from scipy import stats

AB_CSV = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/gas/ab/ab_ref.csv'
FX_CSV = '/mnt/user-data/uploads/cbe9c7a5-FXUSDCAD-sd-2010-01-01.csv'
CER_CSV = '/mnt/user-data/uploads/40fee23a-ngtl-throughput-and-capacity.csv'
EIA_TXT = '/home/claude/gas/eia/NG.txt'
OUT = '/home/claude/gas/ngtl-flow-monitor/data/alberta.json'

GJ_PER_MMBTU = 1 / 0.947817   # 1 GJ = 0.947817 MMBtu
K = 35314.7 / 1e9             # 1000 m3/d -> Bcf/d
iso = lambda d: d.strftime('%Y-%m-%d')
r3 = lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), 4)

# ---------------- prices
ab = pd.read_csv(AB_CSV).melt(id_vars='year', var_name='m', value_name='cad').dropna()
ab.index = pd.to_datetime(ab.year.astype(str) + '-' + ab.m.astype(str) + '-01')
ab = ab.cad.sort_index()
fx = pd.read_csv(FX_CSV, skiprows=8, parse_dates=['date']).set_index('date').FXUSDCAD
fxm = fx.resample('MS').mean()

idx = {}
for line in open(EIA_TXT):
    if line.startswith('{"series_id"'):
        idx[line[14:line.index('"', 14)]] = line
def ser(sid):
    o = json.loads(idx[sid]); out = {}
    for d, v in o['data']:
        if v is None: continue
        out[pd.Timestamp(d[:4] + '-' + d[4:6] + '-01') if len(d) == 6 else pd.Timestamp(d)] = float(v)
    return pd.Series(out).sort_index()
hhm = ser('NG.RNGWHHD.D').resample('MS').mean()

M = pd.DataFrame({'ab_cad': ab, 'fx': fxm, 'hh': hhm}).dropna()
M['ab_usd'] = M.ab_cad / M.fx * GJ_PER_MMBTU
M['gap'] = M.ab_usd - M.hh
M['gap_pct'] = M.ab_usd / M.hh - 1

# ---------------- CER
df = pd.read_csv(CER_CSV, parse_dates=['Date']).rename(columns={'Capacity (1000 m3/d)': 'cap', 'Throughput (1000 m3/d)': 'thr', 'Key Point': 'kp'})
KPS = {'East Gate': 'eg', 'West Gate': 'wg', 'Upstream of James River': 'jr'}
cer = {}
for kp, c in KPS.items():
    d = df[df.kp == kp].set_index('Date').sort_index()
    d['t'] = d.thr * K; d['c'] = d.cap * K; d['u'] = d.t / d.c
    cer[c] = d
    M[c + '_u'] = d.u.resample('MS').mean()
M = M.dropna(subset=['eg_u'])
print('months', len(M), M.index.min().date(), M.index.max().date())

# ---------------- which key point moves the discount?
ds = lambda s: s - s.groupby(s.index.month).transform('mean')
corr = {}
for c in KPS.values():
    a, b = M[c + '_u'], M.gap_pct
    corr[c] = {'lvl': stats.pearsonr(a, b)[0], 'des': stats.pearsonr(ds(a), ds(b))[0],
               'dif': stats.pearsonr(a.diff()[1:], b.diff()[1:])[0],
               'lvl_usd': stats.pearsonr(a, M.gap)[0], 'p': stats.pearsonr(a, b)[1]}
print({k: {a: round(b, 3) for a, b in v.items()} for k, v in corr.items()})
q = pd.qcut(M.eg_u, 5, labels=False)
Q = M.groupby(q).agg(n=('gap', 'size'), lo=('eg_u', 'min'), hi=('eg_u', 'max'), gap=('gap', 'mean'), pct=('gap_pct', 'mean'), sd=('gap_pct', 'std'))
Q['se'] = Q.sd / np.sqrt(Q.n)
full, loose = M[M.eg_u >= 1.0], M[M.eg_u < 0.90]
fit = stats.linregress(M.eg_u * 100, M.gap_pct * 100)
annual = []
for y, g in M.groupby(M.index.year):
    annual.append({'y': int(y), 'n': int(len(g)), 'ab_cad': g.ab_cad.mean(), 'fx': g.fx.mean(), 'ab_usd': g.ab_usd.mean(),
                   'hh': g.hh.mean(), 'gap': g.gap.mean(), 'pct': g.gap_pct.mean(), 'eg_u': g.eg_u.mean()})

# ---------------- West Gate: what changed, Jan-Sep 2026 vs Jan-Sep 2025
def bcfd(sid):  # EIA monthly MMcf -> Bcf/d
    s = ser(sid); return s / 1000 / s.index.days_in_month
pow_w = sum(bcfd(f'NG.N3045{st}2.M') for st in ['CA', 'WA', 'OR', 'ID', 'NV'])
pow_ca = bcfd('NG.N3045CA2.M')
eastport = bcfd('NG.NA1277_YEPRT-NCA_2.M'); sumas = bcfd('NG.NA1277_YSUMS-NCA_2.M')
pac = ser('NG.N5020912.M') / 1000  # Bcf
def win(s, y): return float(s[f'{y}-01-01':f'{y}-09-30'].mean())
def cwin(c, col, y): return float(cer[c][col][f'{y}-01-01':f'{y}-09-30'].mean())
Y0, Y1 = 2025, 2026
rows = [
    ['wg_t', 'West Gate flow', 'Bcf/d', cwin('wg', 't', Y0), cwin('wg', 't', Y1)],
    ['wg_c', 'West Gate capacity', 'Bcf/d', cwin('wg', 'c', Y0), cwin('wg', 'c', Y1)],
    ['eastport', 'US imports at Eastport, Idaho (Alberta gas via West Gate)', 'Bcf/d', win(eastport, Y0), win(eastport, Y1)],
    ['sumas', 'US imports at Sumas, Washington (B.C. gas)', 'Bcf/d', win(sumas, Y0), win(sumas, Y1)],
    ['pow_w', 'Gas burned for power, five western states', 'Bcf/d', win(pow_w, Y0), win(pow_w, Y1)],
    ['pow_ca', 'Gas burned for power, California', 'Bcf/d', win(pow_ca, Y0), win(pow_ca, Y1)],
    ['pac', 'Pacific region gas in storage, average', 'Bcf', win(pac, Y0), win(pac, Y1)],
    ['eg_t', 'East Gate flow', 'Bcf/d', cwin('eg', 't', Y0), cwin('eg', 't', Y1)],
    ['eg_u', 'East Gate utilization', '%', cwin('eg', 'u', Y0), cwin('eg', 'u', Y1)],
    ['jr_t', 'Upstream of James River flow', 'Bcf/d', cwin('jr', 't', Y0), cwin('jr', 't', Y1)],
]
for r in rows: print(r[0], round(r[3], 3), round(r[4], 3), round(r[4] - r[3], 3), f'{(r[4] / r[3] - 1) * 100:.1f}%')
wgm = cer['wg'].t.resample('MS').mean()
S = pd.DataFrame({'wg': wgm, 'eastport': eastport, 'sumas': sumas}).loc['2022-01-01':'2026-09-01']
# five-year range of West Gate flow for each month (for the 2026 line)
# ---------------- capacity growth, 2017 vs 2025 (full years)
growth = {}
for c in KPS.values():
    a, b = cer[c].loc['2017'], cer[c].loc['2025']
    growth[c] = {'c0': a.c.mean(), 'c1': b.c.mean(), 't0': a.t.mean(), 't1': b.t.mean(), 'u0': a.u.mean(), 'u1': b.u.mean()}
    print(c, {k: round(v, 3) for k, v in growth[c].items()})
uyear = {c: {str(y): float(cer[c].u[str(y)].mean()) for y in range(2017, 2027)} for c in KPS.values()}

out = {
    'asof': iso(M.index.max()),
    'm': {'dates': [iso(d) for d in M.index], **{k: [r3(v) for v in M[k]] for k in ['ab_cad', 'fx', 'ab_usd', 'hh', 'gap', 'gap_pct', 'eg_u', 'wg_u', 'jr_u']}},
    'annual': [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in a.items()} for a in annual],
    'corr': corr,
    'quint': [{'n': int(r.n), 'lo': r.lo, 'hi': r.hi, 'gap': r.gap, 'pct': r.pct, 'se': r.se} for _, r in Q.iterrows()],
    'buckets': {'full': {'n': len(full), 'gap': full.gap.mean(), 'pct': full.gap_pct.mean()},
                'loose': {'n': len(loose), 'gap': loose.gap.mean(), 'pct': loose.gap_pct.mean()}},
    'fit': {'slope': fit.slope, 'r2': fit.rvalue ** 2},
    'wg': {'y0': Y0, 'y1': Y1, 'rows': [{'k': r[0], 'name': r[1], 'unit': r[2], 'a': r[3], 'b': r[4]} for r in rows],
           'm': {'dates': [iso(d) for d in S.index], **{k: [r3(v) for v in S[k]] for k in S.columns}}},
    'growth': growth, 'uyear': uyear,
}
json.dump(out, open(OUT, 'w'), separators=(',', ':'), default=float)
print('wrote', OUT)
