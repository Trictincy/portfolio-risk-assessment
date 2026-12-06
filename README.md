# 投资组合风险敞口评估（portfolio-risk-assessment）

把 IBKR 账户的真实持仓，变成一套**相对市场基准**的风险敞口指标，加一份**单文件、离线可用**的可视化看板。

它不是又一个"持仓概览"。它只回答三个问题：

1. **敞口有多大** —— Beta、上下行 Beta、R²
2. **偏离来自哪里** —— Active Share、有效持仓数、权重 vs 风险贡献错配
3. **这份偏离值不值** —— 跟踪误差 TE、信息比率 IR、Alpha、相对回撤

看板是一个自包含 HTML，不依赖 CDN、不需要联网加载资源，双击即可打开。
全流程**只读**：只读取本地账单 CSV 与 IBKR Gateway 的历史行情，**不下单、不改单、不修改账户**。

---

## 1. 它长什么样

单页 5 张手写 SVG 图 + 6 个 KPI 卡：

| 区块 | 内容 |
|---|---|
| KPI 卡 | Beta、TE、IR、Alpha、最大回撤、有效持仓数 |
| 图 1 | 净值曲线 + 水下回撤双面板（组合 vs 基准） |
| 图 2 | 权重 vs 风险贡献双条对照（看错配） |
| 图 3 | 60 日滚动 Beta（看暴露是否漂移） |
| 图 4 | 主题暴露分布（看仓位实际押在什么叙事上） |
| 图 5 | 日收益分布 + VaR / CVaR 标注（看尾部） |
| 结论区 | 编号结论 + 监控阈值表 + 口径页脚 |

涨红跌绿（中国习惯）、浅底深字研报风，所有数字可追溯到来源与时点。

---

## 2. 五层指标框架

完整定义、公式、阈值与 5 条避坑见 [`references/metric-definitions.md`](references/metric-definitions.md)。最小可用集：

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

框架里最出洞察的是两个**结构性诊断**，SKILL.md 要求每次必算：

- **权重 vs 风险贡献错配**：`RC_i = w_i·(Σw)_i/σ_p`。权重最大的往往不是风险最大的，降风险应优先动风险贡献最高那只。
- **TE 的性质拆解**：若 `sqrt(1−R²)×组合波动 ≈ TE`，说明跟踪误差几乎全是特质风险而非 Beta 偏离 —— 那么降风险只能靠降个股集中度，调总仓位或加指数对冲没用。

---

## 3. 基准是可切换的尺子

`--benchmark` 支持 **QQQ** / **SPY**，默认 QQQ。

这不是一个装饰性选项。同一组合换基准，Beta、TE、IR、Alpha、回撤倍数会全面变形，
因为它量的是不同的东西。程序会**同时**输出主基准与对照基准两套指标，并在看板内做逐项对照表，
让"差额从哪来"可被验证，而不是靠口头解释。

一个真实案例：某组合 QQQ 口径 Beta 1.07，SPY 口径 1.61。看着像"1.6 倍市场暴露"，
但 QQQ 自身对 SPY 的 Beta 是 1.47，`1.07 × 1.47 ≈ 1.57 ≈ 1.61` ——
差额几乎全部由基准间的风格差解释。**基准错配是这类分析最常见的误判来源**，
所以换尺子时差额来源必须能被追溯。

---

## 4. 安装

### 方式 A：一键脚本（推荐）

```bash
curl -fsSL https://raw.githubusercontent.com/Trictincy/portfolio-risk-assessment/main/install.sh | bash
```

脚本会做三件事：装本技能、装上游依赖 `ibkr-portfolio-insight`、打印依赖自检结果。

自定义安装位置：

```bash
WORKBUDDY_SKILLS_DIR=/path/to/skills bash install.sh
```

只装本技能、跳过上游依赖：

```bash
bash install.sh --only-risk
```

### 方式 B：手动

```bash
SKILLS=~/.workbuddy/skills
mkdir -p "$SKILLS"

# 本技能
curl -L https://github.com/Trictincy/portfolio-risk-assessment/archive/refs/heads/main.tar.gz \
  | tar xz -C "$SKILLS"
mv "$SKILLS/portfolio-risk-assessment-main" "$SKILLS/portfolio-risk-assessment"

# 上游依赖（本技能的脚本会调用它的 pipeline.py）
curl -L https://github.com/Trictincy/portfolio_insight/archive/refs/heads/main.tar.gz \
  | tar xz -C "$SKILLS"
mv "$SKILLS/portfolio_insight-main" "$SKILLS/ibkr-portfolio-insight"
```

> 上游仓库根目录就是一个可安装的 skill，解压后必须命名为 `ibkr-portfolio-insight`，
> 校验方式：`ls ~/.workbuddy/skills/ibkr-portfolio-insight/SKILL.md` 应存在。

### 方式 C：git clone（想跟更新）

```bash
git clone --depth 1 https://github.com/Trictincy/portfolio-risk-assessment.git \
  ~/.workbuddy/skills/portfolio-risk-assessment
```

更新：`cd ~/.workbuddy/skills/portfolio-risk-assessment && git pull`

---

## 5. 前置条件

### ① IBKR Gateway / TWS（必需，用于拉历史行情）

- Gateway 登录并保持在线，`Configure → Settings → API → Settings` 勾选 **Enable ActiveX and Socket Clients**
- 端口：Gateway **4001**、TWS 实盘 **7496**、TWS 模拟盘 **7497**
- 拉取期间不要断开登录，否则流水线会空跑

### ② Python 3.9+（无第三方依赖）

脚本只用标准库，不需要 `pip install` 任何东西。

### ③ 数据文件

| 文件 | 必需 | 说明 |
|---|---|---|
| IBKR **完整活动账单** CSV | 是 | 文件名形如 `U*_*.csv`；必须是「完整活动账单」而非 MTM 总结 |
| 出入金 / 存取款 CSV | 否 | 只有表头也合法，表示期内无现金出入金 |

未指定 `--statement` 时，脚本自动在 `~/Downloads` 找最近修改的合规 `U*_*.csv`。

---

## 6. 用法

技能触发后**第一个动作**是提醒你启动 IB Gateway 并等待确认，确认前不会读任何文件、不跑任何脚本。
下面是脚本层的手动调用方式。

```bash
S=~/.workbuddy/skills/portfolio-risk-assessment/scripts/run.py

# 网关预检（只探测端口，不拉数据）
python3 $S --check-gateway --port 4001

# 全流程：上游流水线 → 风险指标 → 渲染看板
python3 $S --workspace ./out --port 4001 --benchmark QQQ

# 换基准，不重跑行情
python3 $S --workspace ./out --reuse --benchmark SPY
```

参数：

| 参数 | 说明 |
|---|---|
| `--workspace` | 输出目录，数据与看板都落在这里 |
| `--statement` | 活动账单 CSV，省略则自动在 `~/Downloads` 查 |
| `--deposits` | 出入金 CSV（可选） |
| `--benchmark {QQQ,SPY}` | 市场基准，默认 QQQ |
| `--port` | Gateway API 端口，默认 4001 |
| `--client-id` | 区分同日多进程调用 |
| `--initial-margin` | 初始保证金（可选，缺省时看板标注「未采集」） |
| `--reuse` | 跳过上游流水线，复用已有 `data/analysis.json` |
| `--check-gateway` | 只做端口预检 |
| `--out` | 输出 HTML 文件名 |

---

## 7. 产物

```
<workspace>/
├── data/
│   ├── dataset.json      账单解析结果（持仓、交易、盈亏归因）
│   ├── bars.json         各标的历史日线（Gateway 拉取）
│   ├── analysis.json     上游分析产物（含基准序列）
│   └── risk.json         相对基准指标（主基准 + 对照基准）
├── validation.txt        硬校验结果，12 项全过才算有效
├── 交易分析与配置看板.html    上游产出（配置画像 / 交易习惯 / 盈亏归因）
└── 投资组合风险敞口看板.html  本技能主交付
```

交付前必看 `validation.txt`：若重建 TWR 与官方差异超过 1pct、或有标的行情缺失，
就**不能带着错误数字交付**。

---

## 8. 常见问题

| 现象 | 原因与处理 |
|---|---|
| `Gateway 预检失败` | 网关未启动 / 未登录 / 未勾选 ActiveX / 端口不对。先开网关再重跑，别跳过预检 |
| `未找到活动账单` | `~/Downloads` 无合规 CSV。从 IBKR 客户端导出「完整活动账单」，不是 MTM 总结 |
| `找不到上游技能` | 装 `ibkr-portfolio-insight`，或设环境变量 `IBKR_PORTFOLIO_SKILL_DIR` 指向它 |
| 某标的行情缺失 | 该标的是新上市 / 已退市 / 代码变更，检查账单「金融产品信息」段的代码别名 |
| 重建 TWR 与官方差异 >1pct | 外部现金流日内处理时点不同，核对出入金 CSV 是否提供了完整记录 |
| 换基准后结论全变 | 正常。见第 3 节，这是尺子问题不是数据问题，务必解释差额来源 |

---

## 9. 目录结构

```
portfolio-risk-assessment/
├── SKILL.md                     技能定义：触发条件、强制网关提醒、工作流、解读要求
├── README.md                    本文件
├── install.sh                   一键安装（含上游依赖）
├── scripts/
│   ├── run.py                   一键编排：上游流水线 → 指标 → 看板
│   ├── risk_metrics.py          相对基准指标计算，输出 data/risk.json
│   └── build_risk_board.py      手写 SVG 渲染单文件 HTML
└── references/
    ├── metric-definitions.md    五层指标定义、公式、阈值、避坑
    └── workflow.md              参数、产物、口径区分、故障排查
```

---

## 10. 相关仓库

- [Trictincy/portfolio_insight](https://github.com/Trictincy/portfolio_insight) —— 上游数据层：账单解析、行情拉取、交易分析与配置看板。本技能依赖它。

---

## 免责声明

以上内容基于公开数据和量化分析，仅供参考，不构成投资建议。市场有风险，投资需谨慎。任何投资决策应结合个人风险承受能力、资金状况和投资目标独立判断，必要时咨询持牌专业机构。过往表现不预示未来收益。
