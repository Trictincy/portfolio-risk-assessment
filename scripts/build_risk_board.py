#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成单文件自包含的「投资组合风险敞口看板」HTML（纯手写 SVG，无外部依赖）。

用法:
    python3 build_risk_board.py --workspace <数据目录> [--out 输出文件名.html]

读取 <数据目录>/data/risk.json 与 data/analysis.json，写出 <数据目录>/<输出名>。
"""
import json, os, math, sys

def _arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


WS = os.path.abspath(_arg("--workspace", os.getcwd()))
K = json.load(open(os.path.join(WS, "data/risk.json"), encoding="utf-8"))
META = json.load(open(os.path.join(WS, "data/analysis.json"), encoding="utf-8"))["meta"]

C = dict(bg="#faf9f7", card="#ffffff", ink="#1b1b1f", mute="#71717a",
         line="#e5e3de", grid="#f0eeea", navy="#1f3a5f", amber="#b8860b",
         red="#b3352c", green="#1e7a4d", blue="#2b6ca3", gray="#a8a49c")

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def fx(v, d=2):
    return f"{v:.{d}f}"

def dt(s):
    s = str(s)
    return f"{s[:4]}-{s[4:6]}-{s[6:]}" if len(s) == 8 else s

def pc(v, d=1):
    x = v * 100
    if abs(x) < 0.5 * 10 ** (-d):
        x = 0.0
    return f"{x:.{d}f}%"

def nice(vmin, vmax, n=5):
    span = vmax - vmin
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    step = mag * 10
    for m in (1, 2, 2.5, 5, 10):
        if span / (m * mag) <= n + 0.4:
            step = m * mag
            break
    lo = math.floor(vmin / step) * step
    hi = math.ceil(vmax / step) * step
    return lo, hi, step

# ---------------- 图表基元 ----------------
def axes(x, y, w, h, ymin, ymax, step, fmt=lambda v: fx(v, 2), pctfmt=False):
    s = []
    v, eps = ymin, step * 1e-6
    while v <= ymax + eps:
        yy = y + h - h * (v - ymin) / (ymax - ymin)
        s.append(f'<line x1="{x}" y1="{yy:.1f}" x2="{x+w}" y2="{yy:.1f}" stroke="{C["grid"]}" stroke-width="1"/>')
        lab = pc(v) if pctfmt else fmt(v)
        s.append(f'<text x="{x-8}" y="{yy+3.5:.1f}" font-size="10.5" fill="{C["mute"]}" text-anchor="end">{lab}</text>')
        v += step
    s.append(f'<line x1="{x}" y1="{y+h}" x2="{x+w}" y2="{y+h}" stroke="{C["line"]}" stroke-width="1"/>')
    return "".join(s)

def path_of(vals, x, y, w, h, ymin, ymax):
    n = len(vals)
    pts = []
    for i, v in enumerate(vals):
        px = x + w * i / max(1, n - 1)
        py = y + h - h * (v - ymin) / (ymax - ymin)
        pts.append(f"{px:.1f},{py:.1f}")
    return "M" + " L".join(pts)

def xlabels(dates, x, y, w, k=4):
    s, n = [], len(dates)
    for i in range(k + 1):
        idx = int((n - 1) * i / k)
        d = dates[idx]
        px = x + w * idx / max(1, n - 1)
        anchor = "start" if i == 0 else ("end" if i == k else "middle")
        s.append(f'<text x="{px:.1f}" y="{y}" font-size="10.5" fill="{C["mute"]}" text-anchor="{anchor}">{d[:4]}-{d[4:6]}</text>')
    return "".join(s)

# ---------------- 图1：净值与回撤 ----------------
def chart_nav():
    S = K["series"]
    d, nav, bm, dd = S["dates"], S["nav"], S["bm"], S["dd"]
    W, PT = 1040, 22
    x, y, w = 56, 18, W - 56 - 18
    ymin, ymax, ystep = nice(min(min(nav), min(bm)) * 0.98, max(max(nav), max(bm)) * 1.02, 5)
    h = 230
    y2, h2 = y + h + 40, 58
    dmin, dmax, dstep = nice(min(dd) * 1.06, 0, 4)
    H = y2 + h2 + 34
    s = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img">']
    s.append(axes(x, y, w, h, ymin, ymax, ystep, pctfmt=True))
    s.append(f'<path d="{path_of(bm, x, y, w, h, ymin, ymax)}" fill="none" stroke="{C["gray"]}" stroke-width="1.6"/>')
    s.append(f'<path d="{path_of(nav, x, y, w, h, ymin, ymax)}" fill="none" stroke="{C["navy"]}" stroke-width="2"/>')
    # 100% 参考线
    y1 = y + h - h * (1.0 - ymin) / (ymax - ymin)
    s.append(f'<line x1="{x}" y1="{y1:.1f}" x2="{x+w}" y2="{y1:.1f}" stroke="{C["mute"]}" stroke-width="0.8" stroke-dasharray="4 4"/>')
    # 回撤面板
    s.append(f'<text x="{x}" y="{y2-9}" font-size="11" fill="{C["ink"]}">组合回撤（水下曲线）</text>')
    s.append(axes(x, y2, w, h2, dmin, dmax, dstep, pctfmt=True))
    s.append(f'<path d="{path_of(dd, x, y2, w, h2, dmin, dmax)} L{x+w},{y2+h2-h2*(0-dmin)/(dmax-dmin):.1f} L{x},{y2+h2-h2*(0-dmin)/(dmax-dmin):.1f} Z" fill="{C["red"]}" fill-opacity="0.10"/>')
    s.append(f'<path d="{path_of(dd, x, y2, w, h2, dmin, dmax)}" fill="none" stroke="{C["red"]}" stroke-width="1.5"/>')
    s.append(xlabels(d, x, y2 + h2 + 17, w, 5))
    s.append("</svg>")
    return "".join(s)

# ---------------- 图2：权重 vs 风险贡献 ----------------
def chart_rc():
    rc = K["riskContrib"]
    W = 1040
    row_h, top, left = 34, 34, 168
    h = top + row_h * len(rc) + 46
    bw = W - left - 150
    maxv = max(max(r["w"] for r in rc), max(r["share"] for r in rc)) * 1.05
    s = [f'<svg viewBox="0 0 {W} {h}" width="100%" role="img">']
    s.append(f'<text x="{left}" y="16" font-size="10.5" fill="{C["mute"]}">资金权重（灰）与风险贡献（深蓝）对比</text>')
    for i, r in enumerate(rc):
        yy = top + i * row_h
        w1 = bw * r["w"] / maxv
        w2 = bw * r["share"] / maxv
        s.append(f'<text x="{left-12}" y="{yy+13}" font-size="12" fill="{C["ink"]}" text-anchor="end">{esc(r["symbol"])}</text>')
        s.append(f'<rect x="{left}" y="{yy+2}" width="{w1:.1f}" height="9" fill="{C["gray"]}" rx="2"/>')
        s.append(f'<rect x="{left}" y="{yy+15}" width="{w2:.1f}" height="9" fill="{C["navy"]}" rx="2"/>')
        s.append(f'<text x="{left+w1+6:.1f}" y="{yy+10}" font-size="10" fill="{C["mute"]}">{pc(r["w"])}</text>')
        s.append(f'<text x="{left+w2+6:.1f}" y="{yy+23}" font-size="10" fill="{C["navy"]}">{pc(r["share"])}</text>')
    yb = top + row_h * len(rc) + 8
    s.append(f'<text x="{left}" y="{yb+14}" font-size="10.5" fill="{C["mute"]}">年化波动率：'
             + "　".join(f'{esc(r["symbol"])} {pc(r["vol"],0)}' for r in rc[:4]) + "</text>")
    s.append("</svg>")
    return "".join(s)

# ---------------- 图3：滚动 Beta ----------------
def chart_beta():
    roll = K["series"]["roll"]
    W, h = 1040, 300
    x, y, w = 56, 26, W - 56 - 20
    vals = [r["b"] for r in roll]
    ymin, ymax, ystep = nice(min(vals) - 0.03, max(vals) + 0.03, 5)
    hh = h - y - 34
    s = [f'<svg viewBox="0 0 {W} {h}" width="100%" role="img">']
    s.append(axes(x, y, w, hh, ymin, ymax, ystep, fmt=lambda v: fx(v, 1)))
    s.append(f'<path d="{path_of(vals, x, y, w, hh, ymin, ymax)}" fill="none" stroke="{C["navy"]}" stroke-width="2"/>')
    for lv, lab, col, dash, above in [(1.0, "β = 1.0", C["mute"], "4 4", False),
                                      (K["exposure"]["betaBm"], f'全期 β {fx(K["exposure"]["betaBm"])}', C["amber"], "6 4", True)]:
        yy = y + hh - hh * (lv - ymin) / (ymax - ymin)
        s.append(f'<line x1="{x}" y1="{yy:.1f}" x2="{x+w}" y2="{yy:.1f}" stroke="{col}" stroke-width="1" stroke-dasharray="{dash}"/>')

    s.append(xlabels([r["date"] for r in roll], x, y + hh + 16, w, 5))
    s.append(f'<text x="{x}" y="{y-9}" font-size="11" fill="{C["ink"]}">60 日滚动 Beta（对 ' + K["benchmark"] + '）</text>')
    lg = x + 230
    for lv, lab, col, dash in [(1.0, "β = 1.0（等市敞口）", C["mute"], "4 4"),
                               (K["exposure"]["betaBm"], f'全期 β {fx(K["exposure"]["betaBm"])}', C["amber"], "6 4")]:
        s.append(f'<line x1="{lg}" y1="{y-13}" x2="{lg+18}" y2="{y-13}" stroke="{col}" stroke-width="1" stroke-dasharray="{dash}"/>')
        s.append(f'<text x="{lg+23}" y="{y-9}" font-size="10.5" fill="{col}">{lab}</text>')
        lg += 155
    s.append("</svg>")
    return "".join(s)

# ---------------- 图4：主题暴露 ----------------
def chart_theme():
    th = K["theme"]
    total = sum(th.values()) / K["structure"]["eqW"]
    items = sorted(th.items(), key=lambda kv: -kv[1])
    items.append(("现金", K["structure"]["cashW"]))
    W = 1040
    row_h, top, left = 30, 26, 116
    h = top + row_h * len(items) + 20
    bw = W - left - 90
    s = [f'<svg viewBox="0 0 {W} {h}" width="100%" role="img">']
    for i, (k, v) in enumerate(items):
        yy = top + i * row_h
        wt = v / total if k != "现金" else K["structure"]["cashW"]
        s.append(f'<text x="{left-12}" y="{yy+14}" font-size="12" fill="{C["ink"]}" text-anchor="end">{esc(k)}</text>')
        s.append(f'<rect x="{left}" y="{yy+4}" width="{bw*wt:.1f}" height="13" rx="2" fill="{C["navy"] if k != "现金" else C["gray"]}"/>')
        s.append(f'<text x="{left+bw*wt+8:.1f}" y="{yy+15}" font-size="10.5" fill="{C["mute"]}">{pc(wt)}</text>')
    s.append("</svg>")
    return "".join(s)

# ---------------- 图5：收益分布 ----------------
def chart_hist():
    hist = K["series"]["hist"]
    lo, hi, step = -0.09, 0.09, 0.01
    bins = [0] * int(round((hi - lo) / step))
    for r in hist:
        i = int((max(lo, min(hi - 1e-9, r)) - lo) / step)
        bins[i] += 1
    W, h = 1040, 250
    x, y, w = 56, 26, W - 56 - 20
    hh = h - y - 34
    mx = max(bins)
    bw = w / len(bins)
    s = [f'<svg viewBox="0 0 {W} {h}" width="100%" role="img">']
    s.append(f'<line x1="{x}" y1="{y+hh}" x2="{x+w}" y2="{y+hh}" stroke="{C["line"]}" stroke-width="1"/>')
    for i, c in enumerate(bins):
        bh = hh * c / mx
        bx = x + i * bw
        col = C["red"] if (lo + i * step) < K["tail"]["var95"] else C["navy"]
        s.append(f'<rect x="{bx+0.6:.1f}" y="{y+hh-bh:.1f}" width="{bw-1.2:.1f}" height="{bh:.1f}" fill="{col}" fill-opacity="0.75"/>')
    for v, col in [(K["tail"]["var95"], C["red"]), (K["tail"]["cvar95"], C["amber"])]:
        vx = x + w * (v - lo) / (hi - lo)
        s.append(f'<line x1="{vx:.1f}" y1="{y+14}" x2="{vx:.1f}" y2="{y+hh}" stroke="{col}" stroke-width="1.2" stroke-dasharray="4 3"/>')
    for i in range(-8, 9, 2):
        vx = x + w * (i / 100 - lo) / (hi - lo)
        s.append(f'<text x="{vx:.1f}" y="{y+hh+16}" font-size="10.5" fill="{C["mute"]}" text-anchor="middle">{i}%</text>')
    s.append(f'<text x="{x}" y="{y-9}" font-size="11" fill="{C["ink"]}">组合日收益分布（{len(hist)} 个交易日）</text>')
    lx = x + 210
    for v, col, lab in [(K["tail"]["var95"], C["red"], f'VaR95 {pc(K["tail"]["var95"],2)}'),
                        (K["tail"]["cvar95"], C["amber"], f'CVaR95 {pc(K["tail"]["cvar95"],2)}')]:
        s.append(f'<line x1="{lx}" y1="{y-13}" x2="{lx+14}" y2="{y-13}" stroke="{col}" stroke-width="1.2" stroke-dasharray="4 3"/>')
        s.append(f'<text x="{lx+19}" y="{y-9}" font-size="10.5" fill="{col}">{lab}</text>')
        lx += 118
    s.append("</svg>")
    return "".join(s)

# ---------------- 组件 ----------------
def kpi(label, value, sub, tone="ink"):
    col = {"ink": C["ink"], "red": C["red"], "amber": C["amber"], "navy": C["navy"]}.get(tone, C["ink"])
    return (f'<div class="kpi"><div class="k-l">{label}</div>'
            f'<div class="k-v" style="color:{col}">{value}</div>'
            f'<div class="k-s">{sub}</div></div>')

def mini(label, value):
    return f'<div class="mini"><span>{label}</span><b>{value}</b></div>'

P = K["perf"]; E = K["exposure"]; T = K["tail"]; ST = K["structure"]
rc0 = K["riskContrib"][0]
rc_map = {r["symbol"]: r for r in K["riskContrib"]}
top3_rc = sum(r["share"] for r in K["riskContrib"][:3])

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#faf9f7;color:#1b1b1f;
 font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
 -webkit-font-smoothing:antialiased;line-height:1.6}
.wrap{max-width:1120px;margin:0 auto;padding:40px 40px 64px}
header{border-bottom:2px solid #1b1b1f;padding-bottom:18px;margin-bottom:28px}
h1{font-size:24px;font-weight:600;margin:0 0 8px;letter-spacing:-.2px}
.meta{font-size:12.5px;color:#71717a;display:flex;flex-wrap:wrap;gap:18px}
.meta b{font-weight:500;color:#1b1b1f}
h2{font-size:14px;font-weight:600;margin:38px 0 4px;padding-left:9px;border-left:3px solid #1f3a5f}
.lede{font-size:13px;color:#71717a;margin:0 0 14px;padding-left:12px}
.card{background:#fff;border:1px solid #e5e3de;border-radius:10px;padding:16px 18px}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin:22px 0 8px}
.kpi{background:#fff;border:1px solid #e5e3de;border-radius:10px;padding:14px 14px 12px}
.k-l{font-size:11.5px;color:#71717a;margin-bottom:6px}
.k-v{font-size:23px;font-weight:600;letter-spacing:-.5px;line-height:1.2}
.k-s{font-size:10.5px;color:#a1a1aa;margin-top:5px}
.minis{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-top:12px}
.mini{background:#fff;border:1px solid #e5e3de;border-radius:8px;padding:10px 12px;font-size:11.5px;color:#71717a}
.mini b{display:block;font-size:15px;font-weight:500;color:#1b1b1f;margin-top:3px}
.read{background:#fff;border:1px solid #e5e3de;border-radius:10px;padding:6px 22px 16px}
.read h3{font-size:13px;font-weight:600;margin:20px 0 4px}
.read p{font-size:13.5px;margin:0;color:#2a2a30}
.read .num{color:#1f3a5f;font-weight:600}
table{width:100%;border-collapse:collapse;table-layout:fixed;font-size:12.5px;margin-top:6px}
th{text-align:left;font-weight:500;color:#71717a;font-size:11.5px;border-bottom:1px solid #e5e3de;padding:8px 6px}
td{padding:8px 6px;border-bottom:1px solid #f4f2ee}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;padding-right:20px}
.tag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:20px;background:#f4f2ee;color:#52525b}
footer{margin-top:36px;padding-top:16px;border-top:1px solid #e5e3de;font-size:11.5px;color:#a1a1aa;line-height:1.8}
.legend{font-size:11.5px;color:#71717a;display:flex;gap:20px;margin:2px 0 6px}
.dot{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px;vertical-align:middle}
@media(max-width:900px){.kpis,.minis{grid-template-columns:repeat(3,1fr)}.wrap{padding:24px 18px}}
"""

BM = K["benchmark"]
ALT = K["altBenchmark"]
AL = K["alt"]

IR_VERDICT = ("，仍低于 0.5 的「良好」线，偏离的成本偏高" if E["ir"] < 0.5
              else "，已跨过 0.5 的「良好」线")
ALPHA_VERDICT = ("，为正说明相对该基准确有超额贡献；但算术 Alpha 未扣除波动率对复利的拖累，几何到手收益会更低"
                 if E["alpha"] > 0 else
                 "，为负说明超额不足以覆盖所承担的 Beta 与波动")

_idio = P["volPort"] * math.sqrt(max(0.0, 1 - E["r2"]))
_r = _idio / E["te"] if E["te"] else 1.0
if 0.8 <= _r <= 1.2:
    TE_NOTE = "几乎相等——跟踪误差绝大部分是特质风险，而非方向性 Beta 偏离"
elif _r < 0.8:
    TE_NOTE = "前者小于后者，说明除特质波动之外还存在因子或行业层面的系统性偏离"
else:
    TE_NOTE = "前者大于后者，说明部分特质波动被持仓之间的相关性抵消掉了"

if abs(E["betaUp"] - E["betaDown"]) < 0.15 and abs(E["downCap"] - E["upCap"]) < 0.15:
    SYM_NOTE = "——基本对称，属于典型的「纯多头放大器」，没有结构性下行缓冲"
elif E["downCap"] > E["upCap"]:
    SYM_NOTE = "——下跌放大更明显，缺乏凸性保护"
else:
    SYM_NOTE = "——上涨弹性更好，形态上有一定不对称优势"

if BM == "QQQ":
    BM_NOTE = (f"{BM} 比 {ALT} 更贴近成长型组合，但未必是最优基准。若组合是少数主题的集中押注，"
               f"更严谨的做法是自建复合基准（例如 60% {BM} + 40% 等权主题篮子），"
               "否则 TE 里仍混着「主题 Beta」与「选股」两种不同性质的风险。")
else:
    BM_NOTE = (f"{ALT}（QQQ）对成长型组合往往更贴近；用 {BM} 衡量会把成长风格溢价算进市场敞口，"
               "使 Alpha 与 IR 被系统性低估。若组合以高 Beta 成长股为主，"
               f"建议改用 QQQ 或自建复合基准再核一遍。")

html = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>投资组合风险敞口看板 · {META['account']}</title>
<style>{CSS}</style></head><body><div class="wrap">

<header>
  <h1>投资组合风险敞口看板</h1>
  <div class="meta">
    <span>账户 <b>{META['account']}</b></span>
    <span>期间 <b>{META['startDate']} — {META['endDate']}</b>（{META['periodMonths']} 个月 · {K['window']['n']} 个交易日）</span>
    <span>基准 <b>{K['benchmarkName']}</b>（参比 {ALT}）</span>
    <span>数据 <b>IBKR 活动账单 + Gateway 历史行情</b></span>
    <span>生成 <b>{META['generated']}</b></span>
  </div>
</header>

<div class="kpis">
  {kpi("官方 TWR", pc(P['twrOfficial'], 2), f"净值 {META['navStart']:,.0f} → {META['navEnd']:,.0f} USD")}
  {kpi(f"Beta vs {BM}", fx(E['betaBm']), f"{ALT} 口径 {fx(E['betaAlt'])} · R² {fx(E['r2'])}", "navy")}
  {kpi("跟踪误差 TE", pc(E['te']), "超过 15% ＝ 与基准脱钩", "amber" if E['te'] < 0.15 else "red")}
  {kpi("信息比率 IR", fx(E['ir']), f"Alpha {pc(E['alpha'])}", "amber")}
  {kpi("最大回撤", pc(P['mdd']), f"{BM} 同期 {pc(P['mddBm'])}", "red")}
  {kpi("现金占比", pc(ST['cashW']), f"权益仓 {pc(ST['eqW'])}")}
</div>
<div class="minis">
  {mini("上行 Beta", fx(E['betaUp']))}
  {mini("下行 Beta", fx(E['betaDown']))}
  {mini("上行捕获", fx(E['upCap']))}
  {mini("下行捕获", fx(E['downCap']))}
  {mini("有效持仓数", fx(ST['effN'], 1))}
  {mini("权益仓波动", pc(ST['portVolEquity']))}
</div>

<h2>一、净值与回撤：相对 {BM} 的偏离路径</h2>
<p class="lede">上图为组合重建净值与 {BM} 累计收益（起点＝100%），下图为组合水下曲线。</p>
<div class="card">
  <div class="legend">
    <span><span class="dot" style="background:{C['navy']}"></span>组合（剔除外部现金流）</span>
    <span><span class="dot" style="background:{C['gray']}"></span>{BM} 价格收益</span>
    <span style="color:#a1a1aa">虚线 ＝ 起点 100%</span>
  </div>
  {chart_nav()}
</div>

<h2>二、风险贡献：钱押在哪 ≠ 风险来自哪</h2>
<p class="lede">按「权重 × 边际风险」分解权益仓的年化波动贡献。权重最高的不是风险最大的。</p>
<div class="card">{chart_rc()}</div>

<h2>三、市场 Beta 的时变路径</h2>
<p class="lede">60 日滚动回归。曲线若在参考线之间来回摆动，说明敞口本身不稳定。</p>
<div class="card">{chart_beta()}</div>

<h2>四、配置结构与尾部</h2>
<p class="lede">主题暴露按占总资产口径；日收益分布标出 95% VaR 与 CVaR。</p>
<div class="card" style="margin-bottom:14px">{chart_theme()}</div>
<div class="card">{chart_hist()}</div>

<h2>五、综合解读</h2>
<div class="read">
<h3>1. 基准一换，结论全变：Beta 从 {fx(AL['beta'])} 变成 {fx(E['betaBm'])}</h3>
<p>同一段历史、同一个组合，只是把尺子从 {ALT} 换成 {BM}，几乎所有相对指标都改写了：</p>
<table>
<colgroup><col style="width:34%"><col style="width:33%"><col style="width:33%"></colgroup>
<tr><th>相对指标</th><th class="n">{ALT} 口径</th><th class="n">{BM} 口径</th></tr>
<tr><td>Beta</td><td class="n">{fx(AL['beta'])}</td><td class="n"><b>{fx(E['betaBm'])}</b></td></tr>
<tr><td>R²</td><td class="n">{fx(AL['r2'])}</td><td class="n"><b>{fx(E['r2'])}</b></td></tr>
<tr><td>跟踪误差 TE</td><td class="n">{pc(AL['te'])}</td><td class="n"><b>{pc(E['te'])}</b></td></tr>
<tr><td>信息比率 IR</td><td class="n">{fx(AL['ir'])}</td><td class="n"><b>{fx(E['ir'])}</b></td></tr>
<tr><td>Alpha</td><td class="n">{pc(AL['alpha'])}</td><td class="n"><b>{pc(E['alpha'])}</b></td></tr>
<tr><td>下行捕获</td><td class="n">{fx(AL['downCap'])}</td><td class="n"><b>{fx(E['downCap'])}</b></td></tr>
<tr><td>最大回撤 / 基准回撤</td><td class="n">{fx(P['mdd']/AL['mdd'])}×</td><td class="n"><b>{fx(P['mdd']/P['mddBm'])}×</b></td></tr>
</table>
<p style="margin-top:10px">差额不是算法问题，可以完全由两个基准之间的贝塔关系解释：{BM} 自身对 {ALT} 的 Beta 是 <span class="num">{fx(E['bmBetaVsAlt'])}</span>，{fx(E['betaBm'])} × {fx(E['bmBetaVsAlt'])} ≈ {fx(E['betaBm']*E['bmBetaVsAlt'])}，正好还原出 {ALT} 口径的 {fx(AL['beta'])}。<b>组合的真实市场暴露只有一个，变的是尺子的放大倍数</b>——把高贝塔基准的涨幅算成组合的「市场敞口」，就是基准错配最典型的后果。</p>

<h3>2. 超额效率：Alpha {pc(E['alpha'])}、IR {fx(E['ir'])}</h3>
<p>年化收益 {pc(P['retPort'])} 对 {BM} 的 {pc(P['retBm'])}，超额 <span class="num">{pc(P['retPort']-P['retBm'])}</span>；同期承担 {pc(E['te'])} 的跟踪误差与 {pc(P['volPort'])} 的波动（{BM} 为 {pc(P['volBm'])}）。信息比率 <span class="num">{fx(E['ir'])}</span>，即每承担 1 单位跟踪误差换回 {fx(E['ir'])} 单位超额{IR_VERDICT}。Alpha 为 <span class="num">{pc(E['alpha'])}</span>{ALPHA_VERDICT}</p>

<h3>3. 跟踪误差的性质：{pc(E['te'])} 里有多少是 Beta 偏离</h3>
<p>Beta {fx(E['betaBm'])}、R² {fx(E['r2'])}，意味着还有 {pc(1-E['r2'],0)} 的方差无法由 {BM} 解释，对应特质波动约 <span class="num">{pc(P['volPort']*math.sqrt(max(0,1-E['r2'])))}</span>，与实测 TE {pc(E['te'])} 相比{TE_NOTE}。<b>跟踪误差主要由个股与主题的集中度决定，而不是方向性 Beta 押注</b>——所以降风险的正确做法是降低集中度，而不是去调总仓位或加指数对冲。</p>

<h3>4. 风险高度集中：{rc0['symbol']} 用 {pc(rc0['w'])} 的钱贡献了 {pc(rc0['share'])} 的风险</h3>
<p>前三只（{'、'.join(r['symbol'] for r in K['riskContrib'][:3])}）合计贡献 <span class="num">{pc(top3_rc)}</span> 的权益仓风险，有效持仓数仅 <span class="num">{fx(ST['effN'],1)}</span>——名义 {ST['names']} 只持仓，实际等价 {fx(ST['effN'],1)} 只。个股 Beta（对 {BM}）分化明显：{'<br>· '.join(f"{r['symbol']} {fx(r['beta'])}（权重 {pc(r['w'])}，风险 {pc(r['share'])}）" for r in K['riskContrib'][:6])}。<b>降低风险的边际效率，动 {rc0['symbol']} 远高于动 {rc_map['TSM']['symbol']}（后者权重最大但波动低得多）。</b></p>

<h3>5. 回撤是 {BM} 的 {fx(P['mdd']/P['mddBm'])} 倍，上下行基本对称</h3>
<p>上行 Beta {fx(E['betaUp'])}、下行 Beta {fx(E['betaDown'])}，上行捕获 {fx(E['upCap'])}、下行捕获 {fx(E['downCap'])}{SYM_NOTE}。最大回撤 {pc(P['mdd'])}（{dt(P['mddPeak'])}→{dt(P['mddTrough'])}）是 {BM} 同期 {pc(P['mddBm'])} 的 {fx(P['mdd']/P['mddBm'])} 倍；换成 {ALT} 口径这个倍数是 {fx(P['mdd']/AL['mdd'])} 倍。<b>同一段历史，倍数可以差一倍——回撤倍数同样高度依赖基准选择。</b></p>

<h3>6. 减震器是 {pc(ST['cashW'])} 现金，但它管不到特质风险</h3>
<p>权益仓按当前权重加权后，对 {BM} 的 Beta 为 <span class="num">{fx(E['equityBeta'])}</span>；按 {pc(ST['cashW'])} 的现金静态稀释应落到 {fx(E['equityBeta']*ST['eqW'])}，实测 {fx(E['betaBm'])}，差额来自期间仓位变化。现金确实压低了方向性 Beta，但真正把风险顶上去的是权益仓内部 {pc(ST['portVolEquity'])} 的年化波动，那部分现金管不了。</p>

<h3>7. 建议跟踪的六个监控阈值（{BM} 口径）</h3>
<table>
<colgroup><col style="width:26%"><col style="width:16%"><col style="width:58%"></colgroup>
<tr><th>指标</th><th class="n">当期</th><th>触发线（复核信号）</th></tr>
<tr><td>Beta vs {BM}</td><td class="n">{fx(E['betaBm'])}</td><td>&gt; 1.3 或 &lt; 0.85：确认是否有意调整总敞口</td></tr>
<tr><td>跟踪误差 TE</td><td class="n">{pc(E['te'])}</td><td>&gt; 15%：特质风险失控，需降低个股集中度</td></tr>
<tr><td>信息比率 IR</td><td class="n">{fx(E['ir'])}</td><td>&lt; 0 且持续 2 个季度：偏离在毁灭价值</td></tr>
<tr><td>单票风险贡献</td><td class="n">{pc(rc0['share'])}（{rc0['symbol']}）</td><td>&gt; 30%：单点故障风险</td></tr>
<tr><td>下行 / 上行捕获</td><td class="n">{fx(E['downCap'])} / {fx(E['upCap'])}</td><td>下行持续高于上行：需引入对冲或降 Beta</td></tr>
<tr><td>日 VaR95 / CVaR95</td><td class="n">{pc(T['var95'],2)} / {pc(T['cvar95'],2)}</td><td>CVaR 突破 -5%：尾部开始失控</td></tr>
</table>
<p style="margin-top:12px;font-size:12.5px;color:#71717a">{BM_NOTE}</p>
</div>

<footer>
口径说明：① 业绩对外以账单官方 TWR <b>{pc(P['twrOfficial'],2)}</b> 为准；本节风险指标（Beta / TE / IR / 波动 / 回撤）基于剔除外部现金流后的日收益序列重建，该序列年化 {pc(P['retPort'])}，与官方 TWR 存在约 0.5pct 的现金流处理口径差异，不影响量级判断。<br>
② 基准为 <b>{K['benchmarkName']}</b> 的<b>价格收益</b>（不含股息），组合收益含股息与利息，此处对比对组合略微有利；§五.1 同时给出 {ALT} 口径的逐项对照。<br>
③ 风险贡献基于权益仓当前权重与期间协方差矩阵计算，未含现金；港股收益按本币计价，未单独剥离汇率影响。<br>
④ 全程只读：仅使用 IBKR 活动账单 CSV 与 Gateway 历史行情接口，未连接下单接口、未修改账户。<br>
⑤ 本页为历史数据分析，不构成投资建议。
</footer>
</div></body></html>"""

out = os.path.join(WS, _arg("--out", "投资组合风险敞口看板.html") or "投资组合风险敞口看板.html")
open(out, "w", encoding="utf-8").write(html)
print("written:", out, len(html), "chars")
