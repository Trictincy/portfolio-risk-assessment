# 参数、输出与故障排查

## 脚本分工

| 脚本 | 职责 | 输入 | 输出 |
|---|---|---|---|
| `run.py` | 一键编排，串联三段 | 见下 | 全部产物 |
| `risk_metrics.py` | 相对基准指标计算 | `data/analysis.json`、`data/bars.json` | `data/risk.json` |
| `build_risk_board.py` | 单文件 HTML 渲染 | `data/risk.json`、`data/analysis.json` | `投资组合风险敞口看板.html` |

`run.py` 本身不解析账单也不拉行情，这两件事由上游技能 `ibkr-portfolio-insight` 的 `pipeline.py` 完成。

## run.py 参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `--workspace` | `.` | 输出目录，数据与看板都落这里 |
| `--statement` | 自动查找 | IBKR 完整活动账单 CSV |
| `--deposits` | 无 | 出入金 CSV，可选 |
| `--benchmark` | `QQQ` | `QQQ` 或 `SPY` |
| `--port` | `4001` | IB Gateway API 端口（TWS 实盘 7496 / 模拟 7497） |
| `--client-id` | `143` | 与其它客户端冲突时换一个 |
| `--initial-margin` | 无 | 初始保证金，无 IBKR MCP 时省略 |
| `--reuse` | 关 | 跳过上游流水线，复用已有 `data/analysis.json` |
| `--check-gateway` | 关 | 只做端口预检 |
| `--out` | `投资组合风险敞口看板.html` | 输出文件名 |

常用组合：

```bash
# 预检
python3 run.py --check-gateway --port 4001
# 全流程
python3 run.py --workspace ./board --port 4001 --benchmark QQQ
# 换基准重算（不重拉行情）
python3 run.py --workspace ./board --reuse --benchmark SPY
# 单独重跑某一步
python3 risk_metrics.py --workspace ./board --benchmark QQQ
python3 build_risk_board.py --workspace ./board
```

## 产物

```
<workspace>/
├── 投资组合风险敞口看板.html   交付物（单文件、零外链、离线可用）
├── 交易分析与配置看板.html     上游顺带产出（交易习惯/盈亏归因/行为偏差）
├── validation.txt              上游口径校验报告
├── data/
│   ├── dataset.json            账单解析结果
│   ├── bars.json               行情快照
│   ├── analysis.json           上游分析结果（权重、净值序列、基准序列）
│   └── risk.json               本技能计算的相对基准指标
└── config.json                 上游流水线参数
```

## 数据来源优先级

1. 用户已连接的金融类 MCP（若可用）
2. IBKR 活动账单 CSV + IB Gateway 历史行情（本技能主路径）
3. 其他公开来源（仅在补充分类映射时使用，且须标注来源与时点）

## 口径（回复用户时必须区分）

- **对外说业绩用官方 TWR**（账单「净资产值」段的时间加权收益率）。重建 TWR 只用于回撤/波动率曲线形状与校验。
- 本技能算的 Beta / TE / IR / 波动 / 回撤基于**剔除外部现金流的日收益序列**，其累计年化与官方 TWR 通常差 0.3–0.6pct，属现金流日内处理时点差异。交付时必须在页脚写明，不要让读者以为两个数字应该相等。
- 基准是 QQQ / SPY 的**价格收益**（不含股息），组合收益含股息与利息 —— 该对比对组合略微有利。
- 风险贡献基于**权益仓**当前权重与期间协方差矩阵，未含现金。要得到含现金的口径，按 `RC_total = RC_equity × 权益仓位比例` 近似。
- 组合波动有两个不可混用的口径：`当前权重的前瞻波动`（如 42%）与`全年实测波动`（如 28%）。前者是「现在这个仓位未来大概多波动」，后者含期间仓位变化。引用时必须说明是哪个。
- 港股收益按本币计价，未单独剥离汇率影响。

## 故障排查

| 现象 | 原因 | 处理 |
|---|---|---|
| 预检失败 `不可达` | Gateway 未启动 / API 未勾选 / 端口不对 | 让用户重启 Gateway，确认 Enable ActiveX and Socket Clients，检查端口（4001/7496/7497） |
| `未找到上游技能` | 缺 `ibkr-portfolio-insight` | 安装该技能，或设 `IBKR_PORTFOLIO_SKILL_DIR`；已有数据可加 `--reuse` |
| `未找到活动账单` | `~/Downloads` 无合规 CSV | 让用户从 IBKR 客户端导出「完整活动账单」（不是 MTM 总结） |
| 重建 TWR 与官方差 > 1pct | 有大额转仓 / 拆股未识别 | 看 `validation.txt` 与账单「公司行动」段，确认 FOP / 拆股是否解析到 |
| 某标的行情缺失 | 代码映射错误或已退市 | 查 `data/bars.json` 的 `data.<symbol>.meta`，修正上游映射 |
| 看板图表错位 / 标签重叠 | 手写 SVG 坐标算错 | 用 Chrome 无头截图 + `ViewImage` 定位，修 `build_risk_board.py` 里的留白与 `nice()` 刻度 |
| `Beta 为 None 或异常大` | 基准序列与组合日期未对齐 | 检查 `analysis.json` 的 `benchmark.returns` 与 `spySeries/qqqSeries` 日期是否同源 |

## 换其他基准（如自定义复合基准）

当前只支持 SPY / QQQ，因为两者序列已由上游 `analyze.py` 写入 `analysis.json`。要纳入新基准：

1. 上游 `analyze.py` 已把基准写在 `A["benchmark"]` 下（`spySeries` / `qqqSeries`）。
2. 在 `risk_metrics.py` 的 `bm_key` 映射中加一项。
3. 若基准不是现成 ETF，需先用成分权重构造合成序列，写进同一结构再跑。

对主题集中型组合，复合基准（如 60% QQQ + 40% 等权主题篮子）往往比单一宽基更能分离「主题 Beta」与「选股 Alpha」。
