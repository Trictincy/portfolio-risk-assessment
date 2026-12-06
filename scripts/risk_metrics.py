#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 analysis.json / bars.json 计算相对基准的风险敞口指标（只读本地数据）。

用法:
    python3 risk_metrics.py --workspace <数据目录> [--benchmark QQQ|SPY]

<数据目录> 下需存在 data/analysis.json 与 data/bars.json（由上游 IBKR 账单流水线产出）；
本脚本写出 <数据目录>/data/risk.json。
"""
import json, math, os, sys
from statistics import mean, stdev

def _arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


WS = os.path.abspath(_arg("--workspace", os.getcwd()))
BM = (_arg("--benchmark", "QQQ") or "QQQ").upper()
if BM not in ("SPY", "QQQ"):
    sys.exit(f"不支持的基准 {BM}：仅支持 SPY / QQQ（如需其他基准需在 analysis.json 中补行情序列）")

for _f in ("data/analysis.json", "data/bars.json"):
    if not os.path.exists(os.path.join(WS, _f)):
        sys.exit(f"缺少输入文件 {os.path.join(WS, _f)}：请先运行上游 IBKR 账单流水线（build_dataset → fetch_bars → analyze）")

A = json.load(open(os.path.join(WS, "data/analysis.json"), encoding="utf-8"))
B = json.load(open(os.path.join(WS, "data/bars.json"), encoding="utf-8"))
ANN = 252


def ann_ret(rets):
    eq = 1.0
    for r in rets:
        eq *= (1 + r)
    return eq ** (ANN / len(rets)) - 1


def max_dd(series):
    peak, mdd, pi, ti = series[0], 0.0, 0, 0
    pk = 0
    for i, v in enumerate(series):
        if v > peak:
            peak, pk = v, i
        dd = v / peak - 1
        if dd < mdd:
            mdd, pi, ti = dd, pk, i
    return mdd, pi, ti


def beta_of(y, x):
    n = len(x)
    mx, my = mean(x), mean(y)
    cov = sum((x[i] - mx) * (y[i] - my) for i in range(n)) / (n - 1)
    var = sum((v - mx) ** 2 for v in x) / (n - 1)
    return cov / var, cov / (stdev(x) * stdev(y))


# ---------- 组合日收益（TWR，已剔除外部现金流）----------
rows = A["benchmark"]["returns"]
dates = [r["date"] for r in rows]
rp = [r["r"] for r in rows]

bm_key = {"SPY": "spySeries", "QQQ": "qqqSeries"}[BM]
alt_key = "qqqSeries" if BM == "SPY" else "spySeries"
bm_map = {d["date"]: d["v"] for d in A["benchmark"][bm_key]}
alt_map = {d["date"]: d["v"] for d in A["benchmark"][alt_key]}
prev = A["benchmark"]["navSeries"][0]["date"]


def series_from_map(m, ds, base_date):
    out, last = [], m[base_date]
    for d in ds:
        v = m[d]
        out.append(v / last - 1)
        last = v
    return out


def rel_metrics(y, x):
    """组合 y 相对基准 x 的一组相对指标。"""
    bta, crr = beta_of(y, x)
    u = [i for i in range(len(x)) if x[i] > 0]
    d = [i for i in range(len(x)) if x[i] < 0]
    e = [y[i] - x[i] for i in range(len(x))]
    te_ = stdev(e) * math.sqrt(ANN)
    bu, _ = beta_of([y[i] for i in u], [x[i] for i in u])
    bd, _ = beta_of([y[i] for i in d], [x[i] for i in d])
    return {
        "beta": bta, "corr": crr, "r2": crr ** 2, "te": te_,
        "ir": (ann_ret(y) - ann_ret(x)) / te_,
        "alpha": (mean(y) - bta * mean(x)) * ANN,
        "upCap": sum(y[i] for i in u) / sum(x[i] for i in u),
        "downCap": sum(y[i] for i in d) / sum(x[i] for i in d),
        "betaUp": bu, "betaDown": bd, "nUp": len(u), "nDown": len(d),
        "ret": ann_ret(x), "vol": stdev(x) * math.sqrt(ANN),
        "mdd": max_dd(_cum(x))[0],
    }


def _cum(x):
    c = [1.0]
    for v in x:
        c.append(c[-1] * (1 + v))
    return c


r_bm = series_from_map(bm_map, dates, prev)
r_alt = series_from_map(alt_map, dates, prev)
n = len(rp)

M = rel_metrics(rp, r_bm)
MA = rel_metrics(rp, r_alt)

beta_bm, corr_bm, r2 = M["beta"], M["corr"], M["r2"]
beta_alt, corr_alt = MA["beta"], MA["corr"]
bm_beta_vs_alt, _ = beta_of(r_bm, r_alt)
beta_up, beta_dn = M["betaUp"], M["betaDown"]
up = [i for i in range(n) if r_bm[i] > 0]
dn = [i for i in range(n) if r_bm[i] < 0]
te = M["te"]
ret_p, ret_bm = ann_ret(rp), M["ret"]
vol_p, vol_bm = stdev(rp) * math.sqrt(ANN), M["vol"]
ir = M["ir"]
alpha_a = M["alpha"]
up_cap, dn_cap = M["upCap"], M["downCap"]

srt = sorted(rp)
var95 = srt[int(0.05 * n)]
cvar95 = mean(srt[: max(1, int(0.05 * n))])
m2 = sum((v - mean(rp)) ** 2 for v in rp) / n
m3 = sum((v - mean(rp)) ** 3 for v in rp) / n
skew = m3 / (m2 ** 1.5)
kurt = sum((v - mean(rp)) ** 4 for v in rp) / n / (m2 ** 2) - 3

navs = [d["nav"] for d in A["benchmark"]["navSeries"]]
idx = [v / navs[0] for v in navs]
mdd, p_i, t_i = max_dd(idx)
bm_idx = [d["v"] / A["benchmark"][bm_key][0]["v"] for d in A["benchmark"][bm_key]]
mdd_bm, _, _ = max_dd(bm_idx)

roll = []
for i in range(59, n):
    b, _ = beta_of(rp[i - 59:i + 1], r_bm[i - 59:i + 1])
    roll.append({"date": dates[i], "b": b})

# ---------- 权益仓协方差风险贡献 ----------
wmap = {p["symbol"]: p["weight"] for p in A["allocation"]["bySymbol"]}
close = {}
for sym, meta in B["data"].items():
    d = {b["date"]: b["close"] for b in meta["bars"]}
    ds = sorted(d)
    close[sym] = {ds[j]: d[ds[j]] / d[ds[j - 1]] - 1 for j in range(1, len(ds)) if d[ds[j - 1]]}

hold = [s for s in wmap if s in close]
common = [d for d in dates if all(d in close[s] for s in hold)]
R = {s: [close[s][d] for d in common] for s in hold}
w = {s: wmap[s] / sum(wmap[s] for s in hold) for s in hold}
bm_ret = {d: r for d, r in zip(dates, r_bm)}

cov = {}
for a in hold:
    for b_ in hold:
        xa, xb = R[a], R[b_]
        ma, mb = mean(xa), mean(xb)
        cov[(a, b_)] = sum((xa[i] - ma) * (xb[i] - mb) for i in range(len(xa))) / (len(xa) - 1)

sig = {s: math.sqrt(cov[(s, s)] * ANN) for s in hold}
pv = math.sqrt(sum(w[a] * w[b_] * cov[(a, b_)] for a in hold for b_ in hold) * ANN)
rc = {s: w[s] * sum(w[b_] * cov[(s, b_)] for b_ in hold) * ANN / pv for s in hold}
rc_share = {s: rc[s] / pv for s in hold}

cash_w = A["allocation"]["concentration"]["cashWeight"]

sym_beta, sym_corr = {}, {}
wbeta = 0.0
for s in hold:
    rr = [close[s][d] for d in common]
    bb = [bm_ret[d] for d in common]
    bta, cr = beta_of(rr, bb)
    sym_beta[s], sym_corr[s] = bta, cr
    wbeta += w[s] * bta

out = {
    "benchmark": BM,
    "benchmarkName": {"SPY": "SPY（标普 500）", "QQQ": "QQQ（纳斯达克 100）"}[BM],
    "window": {"start": dates[0], "end": dates[-1], "n": n},
    "perf": {
        "retPort": ret_p, "retBm": ret_bm, "volPort": vol_p, "volBm": vol_bm,
        "mdd": mdd, "mddBm": mdd_bm,
        "mddPeak": A["benchmark"]["navSeries"][p_i]["date"],
        "mddTrough": A["benchmark"]["navSeries"][t_i]["date"],
        "twrOfficial": A["meta"]["twrOfficial"],
    },
    "exposure": {
        "betaBm": beta_bm, "betaAlt": beta_alt, "r2": r2,
        "corrBm": corr_bm, "corrAlt": corr_alt,
        "betaUp": beta_up, "betaDown": beta_dn, "nUp": len(up), "nDown": len(dn),
        "te": te, "ir": ir, "alpha": alpha_a,
        "upCap": up_cap, "downCap": dn_cap,
        "bmBetaVsAlt": bm_beta_vs_alt,
        "equityBeta": wbeta,
    },
    "altBenchmark": alt_key.replace("Series", "").replace("spy", "SPY").replace("qqq", "QQQ"),
    "alt": {
        "beta": MA["beta"], "r2": MA["r2"], "te": MA["te"], "ir": MA["ir"],
        "alpha": MA["alpha"], "upCap": MA["upCap"], "downCap": MA["downCap"],
        "betaUp": MA["betaUp"], "betaDown": MA["betaDown"],
        "ret": MA["ret"], "vol": MA["vol"], "mdd": MA["mdd"],
    },
    "tail": {"var95": var95, "cvar95": cvar95, "skew": skew, "exKurt": kurt},
    "structure": {
        "cashW": cash_w, "eqW": 1 - cash_w,
        "top1": A["allocation"]["concentration"]["top1"],
        "top5": A["allocation"]["concentration"]["top5"],
        "hhi": A["allocation"]["concentration"]["hhi"],
        "effN": A["allocation"]["concentration"]["effectiveNames"],
        "names": A["allocation"]["concentration"]["names"],
        "portVolEquity": pv,
    },
    "riskContrib": [
        {"symbol": s, "w": w[s], "vol": sig[s], "rc": rc[s], "share": rc_share[s],
         "beta": sym_beta[s], "corr": sym_corr[s], "value": wmap[s] * A["meta"]["equityTotal"]}
        for s in sorted(hold, key=lambda x: -rc_share[x])
    ],
    "theme": A["allocation"]["byTheme"],
    "region": A["allocation"]["byRegion"],
    "series": {
        "dates": dates,
        "nav": idx[1:],
        "bm": [v / bm_idx[0] for v in bm_idx[1:]],
        "dd": [v / max(idx[: i + 2]) - 1 for i, v in enumerate(idx[1:])],
        "ex": [idx[i + 1] / bm_idx[i + 1] - 1 for i in range(n)],
        "roll": roll,
        "hist": [round(v, 4) for v in rp],
    },
}

json.dump(out, open(os.path.join(WS, "data/risk.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

e = out["exposure"]
print(f"基准 {BM}  窗口 {dates[0]}~{dates[-1]}  n={n}")
print(f"组合年化 {ret_p:7.2%} 波动 {vol_p:6.2%} 回撤 {mdd:7.2%}")
print(f"{BM}   年化 {ret_bm:7.2%} 波动 {vol_bm:6.2%} 回撤 {mdd_bm:7.2%}")
print(f"Beta({BM}) {beta_bm:5.2f}  R2 {r2:5.2f}  corr {corr_bm:5.2f}  | Beta(SPY) {beta_alt:5.2f}")
print(f"{BM} 自身 Beta vs SPY {bm_beta_vs_alt:5.2f}")
print(f"Beta 上行 {beta_up:5.2f} / 下行 {beta_dn:5.2f}  (上行日 {len(up)} 下行日 {len(dn)})")
print(f"TE {te:6.2%}  IR {ir:5.2f}  Alpha {alpha_a:6.2%}")
print(f"捕获率 上行 {up_cap:.2f} / 下行 {dn_cap:.2f}")
print(f"权益仓加权 Beta {wbeta:.2f}  → 含现金 {wbeta*(1-cash_w):.2f}")
print("风险贡献：")
for r in out["riskContrib"]:
    print(f"  {r['symbol']:6s} w {r['w']:6.2%}  vol {r['vol']:6.2%}  RC {r['share']:6.2%}  beta {r['beta']:.2f}")
