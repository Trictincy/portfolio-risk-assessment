---
name: portfolio-risk-assessment
description: 衡量股票投资组合相对市场基准的风险敞口，输出单文件可视化看板。当用户要求评估组合风险暴露、Beta、跟踪误差 TE、信息比率 IR、Alpha、集中度、风险贡献、回撤、与基准对比，或提到 IBKR 持仓风险体检、风险敞口看板、相对基准的风险分析时使用。支持 QQQ / SPY 双基准切换与口径对照。
agent_created: true
---

# 投资组合风险敞口评估

把一个真实账户的持仓，变成一套「相对基准」的风险敞口指标 + 一份单文件可视化看板。
核心不是罗列指标，而是回答三个问题：**敞口有多大、偏离来自哪里、这份偏离值不值**。

## 第 0 步（强制，必须最先执行）

本技能一被触发，第一个动作就是发出下面的提醒并等待用户确认。
**在用户确认之前，禁止读取 CSV、禁止调用任何工具、禁止运行任何脚本、禁止开始分析**
—— 行情拉取依赖 IB Gateway，网关未启动会让整条流水线空跑、白白消耗 token。

用 `AskUserQuestion` 向用户发出：

> ⚠️ **请先启动 IB Gateway / TWS 并登录账户**，确认
> `Configure → Settings → API → Settings` 已勾选 **Enable ActiveX and Socket Clients**，
> API 端口为 **4001**（TWS 实盘 7496 / 模拟盘 7497 时需改用 `--port`）。
> Gateway 需保持登录，直到行情拉取完成。

选项（第一个为推荐）：

| 选项 | 后续动作 |
|---|---|
| **已启动并启用 API，继续** | 跑 `run.py --check-gateway --port <port>` 真实预检，通过后再跑全流程 |
| **离线运行（复用已有行情快照）** | 加 `--reuse`，复用工作区已有 `data/analysis.json`；不存在则告知用户必须先联网跑一次 |
| **取消** | 直接结束 |

收到确认后仍要**先做真实端口预检**；预检失败就把错误原样告知并停止，不要自作主张继续。

## 前置依赖

数据层复用 `ibkr-portfolio-insight` 技能（它负责账单解析、行情拉取、TWR 口径校验）。
`scripts/run.py` 会依次查找：`$IBKR_PORTFOLIO_SKILL_DIR` → **与本技能并排的兄弟目录** →
`$WORKBUDDY_SKILLS_DIR` → `~/.workbuddy/skills/` → 插件缓存目录。
找不到时给出明确指引，不要假装能跑。

缺依赖时一键装齐（本技能 + 上游）：

```bash
curl -fsSL https://raw.githubusercontent.com/Trictincy/portfolio-risk-assessment/main/install.sh | bash
```

仓库地址：本技能 <https://github.com/Trictincy/portfolio-risk-assessment>，
上游 <https://github.com/Trictincy/portfolio_insight>。

## 输入

- **必需**：IBKR「完整活动账单」CSV（含 `Statement` / `交易` / `已实现和未实现的表现总结` / `净资产值` / `金融产品信息` 段）。未给路径时，`run.py` 自动在 `~/Downloads` 找最近修改的 `U*_*.csv`。
- **可选**：出入金 CSV（同格式；只有表头也合法，表示期内无现金出入金）。
- **可选**：初始保证金（无 IBKR MCP 时省略，看板标注「未采集」）。

**绝不假设期间长度，也不要把账户号、日期、金额写进任何文案。** 期间由 `Statement.Period` 解析，指标与图表全部按实际窗口自适应。

## 工作流

1. 向用户确认网关状态（第 0 步）。
2. 预检：
   ```bash
   python3 <skill>/scripts/run.py --check-gateway --port 4001
   ```
3. 一键全流程：
   ```bash
   python3 <skill>/scripts/run.py --workspace "<输出目录>" --port 4001 --benchmark QQQ
   ```
   依次执行：上游 `pipeline.py`（build_dataset → fetch_bars → analyze → build_dashboard → validate）→ `risk_metrics.py` → `build_risk_board.py`。
4. 读 `<workspace>/validation.txt`：确认硬校验全部通过。若重建 TWR 与官方差异超 1pct 或有标的行情缺失，按 `references/workflow.md` 的故障排查定位，**不要带着错误数字交付**。
5. 可选渲染自检：用 Chrome 无头截图后检查元素重叠/裁切：
   ```bash
   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-sandbox \
     --disable-gpu --hide-scrollbars --window-size=1200,3400 \
     --screenshot=chk.png "file://<看板绝对路径>"
   ```
   再对 `chk.png` 用 `ViewImage` 逐区块核对。手写 SVG 图表务必走这一步，别盲交。
6. 用 `present_files` 打开看板，正文给出高信号摘要（见「解读要求」）。

换基准不需要重跑行情：`run.py --workspace <目录> --reuse --benchmark SPY`。

## 指标口径

五层结构，完整定义、公式、阈值与避坑见 `references/metric-definitions.md`。最小可用集：

| 层 | 指标 | 公式 | 参考阈值 |
|---|---|---|---|
| 方向 | Beta | `Cov(rp,rb)/Var(rb)` | 配合 R² 看；R²<0.7 时 Beta 不可信 |
| 方向 | 上下行 Beta | 基准涨/跌日分别回归 | 下行 β > 上行 β ＝ 尾部杠杆 |
| 偏离 | Active Share | `½Σ\|wp−wb\|` | >60% 真主动；<20% 伪主动 |
| 波动 | 跟踪误差 TE | `σ(rp−rb)×√252` | <2% 准指数；6–12% 主动常态；>15% 脱钩 |
| 效率 | 信息比率 IR | `年化超额 / TE` | >0.5 良好；>1.0 罕见；<0 毁灭价值 |
| 效率 | Alpha | 回归截距 ×252 | 必须用多因子调整后的 α |
| 尾部 | 相对回撤倍数 | `组合MDD / 基准MDD` | 高度依赖基准选择 |
| 结构 | 有效持仓数 | `1/Σw²` | 与基准 N_eff 对比才有意义 |

**必算的两个结构性诊断**（最容易出洞察的地方）：

- **权重 vs 风险贡献错配**：`RC_i = w_i·(Σw)_i/σ_p`。权重最大的往往不是风险最大的；降风险应优先动风险贡献最高那只，而不是权重最高那只。
- **TE 的性质拆解**：若 `sqrt(1−R²)×组合波动 ≈ TE`，说明跟踪误差几乎全是特质风险，不是 Beta 偏离——那么降风险只能靠降个股集中度，调总仓位或加指数对冲没用。

## 解读要求

正文必须给出经过推演的判断，不是平铺指标。至少覆盖：

1. **基准选择如何改写结论**。同一组合换基准，Beta / TE / IR / Alpha / 回撤倍数会全面变形。务必解释差额来源（如基准自身相对另一基准的 Beta），并明确「这个尺子量的到底是什么」。基准错配是最常见的误判来源。
2. **超额是否跨过风险门槛**。给 IR 与 Alpha，并指出算术 Alpha 与几何到手收益的差距（波动率拖累）。
3. **风险集中度**，点名贡献最高的标的及其「权重—风险」错配。
4. **上下行对称性**：没有凸性保护的多头组合，跌时同样放大。
5. **基准本身是否合适**。若组合是主题集中型，说明自建复合基准的必要性。

语气：允许明确批评式结论，不空喊风控。所有数字必须能追溯到来源与时点。

## 输出规范

- 单文件自包含 HTML，**零外部依赖、离线可用**；涨红跌绿（中国习惯）；浅底深字研报风。
- 版式：表头元信息 → 6 个 KPI 卡 + 6 个小指标 → 5 张图（净值与回撤、权重 vs 风险贡献、滚动 Beta、主题暴露、日收益分布）→ 编号结论 → 监控阈值表 → 口径页脚。
- 图表用手写 SVG（Python 拼字符串）最稳；若改用 ECharts 必须内联，且交付前做 JS 语法自检。
- 页脚固定写明：官方 TWR 与重建序列的口径差异、基准为价格收益（不含股息）、风险贡献未含现金、全程只读。

## 约束

- **全程只读**：只用活动账单 CSV 与 `reqHistoricalData`；不注册下单接口、不修改账户。回复中明确写出「全程只读、未下单」。
- **任何一步失败即停并如实报告**，不假装成功、不跳步、不在中途切换口径。
- 交付必须附固定免责声明（原文，不得改写缩减）：

  > **免责声明**：以上内容基于公开数据和量化分析，仅供参考，不构成投资建议。市场有风险，投资需谨慎。任何投资决策应结合个人风险承受能力、资金状况和投资目标独立判断，必要时咨询持牌专业机构。过往表现不预示未来收益。

## 文件

```
portfolio-risk-assessment/
├── SKILL.md
├── scripts/
│   ├── run.py               一键编排：上游流水线 → 指标 → 看板
│   ├── risk_metrics.py      相对基准指标计算，输出 data/risk.json
│   └── build_risk_board.py  手写 SVG 渲染单文件 HTML
└── references/
    ├── metric-definitions.md  五层指标定义、公式、阈值、避坑
    └── workflow.md            参数、口径、故障排查
```
