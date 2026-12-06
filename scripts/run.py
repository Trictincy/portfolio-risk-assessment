#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""风险敞口看板一键流水线。

串联三段：
  1) 上游取数与口径校验（复用 ibkr-portfolio-insight 技能的 pipeline.py）
  2) 相对基准的风险敞口指标计算（risk_metrics.py）
  3) 单文件 HTML 看板渲染（build_risk_board.py）

用法示例：
    # 完整流程（需先启动 IB Gateway 并启用 API）
    python3 run.py --workspace ./board --port 4001

    # 只做端口预检
    python3 run.py --check-gateway --port 4001

    # 复用已有 data/analysis.json，只重算指标与看板（换基准时用）
    python3 run.py --workspace ./board --reuse --benchmark SPY
"""
import argparse
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UPSTREAM_SKILL = "ibkr-portfolio-insight"


def find_upstream():
    """定位上游 IBKR 账单流水线技能目录。

    查找顺序（越靠前优先级越高）：
      1) 环境变量 IBKR_PORTFOLIO_SKILL_DIR 显式指定
      2) 与本技能并排的兄弟目录（install.sh 就是把两个技能装在同一层）
      3) 环境变量 WORKBUDDY_SKILLS_DIR 指定的技能根目录
      4) 默认用户级技能目录 ~/.workbuddy/skills
      5) 插件缓存与应用内置目录
    """
    cands = []
    env = os.environ.get("IBKR_PORTFOLIO_SKILL_DIR")
    if env:
        cands.append(env)

    # 兄弟目录：本文件在 <skill>/scripts/run.py，故 <skill> 的父目录即技能根
    skills_root = os.path.dirname(os.path.dirname(HERE))
    cands.append(os.path.join(skills_root, UPSTREAM_SKILL))

    wb_root = os.environ.get("WORKBUDDY_SKILLS_DIR")
    if wb_root:
        cands.append(os.path.join(wb_root, UPSTREAM_SKILL))

    cands.append(os.path.expanduser(f"~/.workbuddy/skills/{UPSTREAM_SKILL}"))
    cands.append(os.path.expanduser(f"~/.workbuddy/skills/*/{UPSTREAM_SKILL}"))
    cands.append(os.path.expanduser(f"~/.workbuddy/plugins/cache/*/{UPSTREAM_SKILL}"))
    cands.append(f"/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/resources/plugins/*/skills/{UPSTREAM_SKILL}")
    for c in cands:
        for path in glob.glob(c):
            if os.path.exists(os.path.join(path, "scripts", "pipeline.py")):
                return path
    return None


def find_statement():
    """在 ~/Downloads 中找最近修改的 IBKR 完整活动账单。"""
    rows = []
    for p in glob.glob(os.path.expanduser("~/Downloads/U*_*.csv")):
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as fh:
                head = fh.read(4000)
        except OSError:
            continue
        if "Statement" in head and "活动账单" in head:
            rows.append((os.path.getmtime(p), p))
    return max(rows)[1] if rows else None


def run(cmd, label):
    print(f"\n=== {label} ===")
    print("$ " + " ".join(cmd))
    r = subprocess.run(cmd)
    if r.returncode != 0:
        sys.exit(f"\n[{label}] 退出码 {r.returncode}，已中止。请阅读上面的报错，不要跳步继续。")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default=".", help="输出目录（数据与看板都落在这里）")
    ap.add_argument("--statement", help="IBKR 完整活动账单 CSV；省略则自动在 ~/Downloads 查找")
    ap.add_argument("--deposits", help="出入金 CSV（可选）")
    ap.add_argument("--benchmark", default="QQQ", choices=["QQQ", "SPY"], help="市场基准，默认 QQQ")
    ap.add_argument("--port", default="4001", help="IB Gateway API 端口，默认 4001")
    ap.add_argument("--client-id", default="143")
    ap.add_argument("--initial-margin", help="初始保证金（可选）")
    ap.add_argument("--reuse", action="store_true", help="跳过上游流水线，复用已有 data/analysis.json")
    ap.add_argument("--check-gateway", action="store_true", help="只做网关端口预检")
    ap.add_argument("--out", default="投资组合风险敞口看板.html", help="输出 HTML 文件名")
    a = ap.parse_args()

    ws = os.path.abspath(a.workspace)
    upstream = find_upstream()

    if a.check_gateway:
        if not upstream:
            sys.exit("未找到上游技能 ibkr-portfolio-insight，无法预检。请先安装该技能，"
                     "或用环境变量 IBKR_PORTFOLIO_SKILL_DIR 指定其目录。")
        run([sys.executable, os.path.join(upstream, "scripts", "pipeline.py"),
             "--check-gateway", "--port", str(a.port)], "Gateway 预检")
        return

    os.makedirs(os.path.join(ws, "data"), exist_ok=True)

    if not a.reuse:
        if not upstream:
            sys.exit(
                "未找到上游技能 ibkr-portfolio-insight。\n"
                "本技能复用它的账单解析与行情拉取（build_dataset / fetch_bars / analyze）。\n"
                "请先安装 ibkr-portfolio-insight，或用环境变量 IBKR_PORTFOLIO_SKILL_DIR 指向其目录；\n"
                "若已有 data/analysis.json，可加 --reuse 跳过这一步。"
            )
        stmt = a.statement or find_statement()
        if not stmt:
            sys.exit("未找到 IBKR 完整活动账单 CSV（~/Downloads 下的 U*_*.csv 且含「活动账单」）。"
                     "请用 --statement 指定路径。")
        print(f"活动账单: {stmt}")
        cmd = [sys.executable, os.path.join(upstream, "scripts", "pipeline.py"),
               "--statement", stmt, "--workspace", ws,
               "--port", str(a.port), "--client-id", str(a.client_id)]
        if a.deposits:
            cmd += ["--deposits", a.deposits]
        if a.initial_margin:
            cmd += ["--initial-margin", str(a.initial_margin)]
        run(cmd, "上游流水线：账单解析 → 行情拉取 → 分析 → 校验")

        vpath = os.path.join(ws, "validation.txt")
        if os.path.exists(vpath):
            txt = open(vpath, encoding="utf-8").read()
            if "全部通过" not in txt:
                print("\n[警告] 上游校验未全部通过，请先看 validation.txt 再决定是否采信数字。")
    else:
        if not os.path.exists(os.path.join(ws, "data", "analysis.json")):
            sys.exit(f"--reuse 需要 {ws}/data/analysis.json，但文件不存在。")

    run([sys.executable, os.path.join(HERE, "risk_metrics.py"),
         "--workspace", ws, "--benchmark", a.benchmark], "风险敞口指标计算")
    run([sys.executable, os.path.join(HERE, "build_risk_board.py"),
         "--workspace", ws, "--out", a.out], "看板渲染")

    print(f"\n完成。看板：{os.path.join(ws, a.out)}")
    print(f"中间数据：{os.path.join(ws, 'data')}")


if __name__ == "__main__":
    main()
