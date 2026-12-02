# Phase 1 任务执行与质量审计状态看板（STATUS BOARD）

> **使用说明**：WorkBuddy 每执行完一个工单（`WB-T01` – `WB-T06`），请直接更新下表对应行的状态、实际采用的数据通道、核心样本量统计及 QA 断言结果，并随代码与 `data/processed/`、`results/phase1_mvp/` 一并提交至 Git。

---

## 1. 工单进度总表

| 工单 ID | 任务模块 | 当前状态 | 实际采用数据源/API通道 | 关键样本量 / 覆盖度指标 | QA 自检断言通过 | 最近更新者 & 时间 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **WB-T01** | 色彩物理转换底座与黄经/环状统计工具库 | `PENDING` | - | - | `[ ]` | Architecture Init (2026-12-02) |
| **WB-T02** | MODIS MCD43A4 四大研究区 24 节气色度采样 | `PENDING` | 待选 (Planetary Computer / ORNL DAAC / GEE) | - | `[ ]` | Architecture Init (2026-12-02) |
| **WB-T03** | PhenoCam v3.0 地面平视色度序列星-地校准 | `PENDING` | PhenoCam Public HTTP API | - | `[ ]` | Architecture Init (2026-12-02) |
| **WB-T04** | 《全唐诗》《全宋诗》检索、防泄露清洗与南北分层 | `PENDING` | GitHub `chinese-poetry` + `OpenQTS` | - | `[ ]` | Architecture Init (2026-12-02) |
| **WB-T05** | 日本《袭の色目》双色表与中国传统色参考表清洗 | `PENDING` | LinkData `rdf1s7188i` + Open Traditional Palettes | - | `[ ]` | Architecture Init (2026-12-02) |
| **WB-T06** | 四大竞争模型对决、唐宋南迁检验与四张生死图 | `PENDING` | 本地 `data/processed/` 联合建模 | - | `[ ]` | Architecture Init (2026-12-02) |

---

## 2. 关键科学质检门禁清单（WorkBuddy 运行后逐项勾选并填数）

- [ ] **QA-01 线性反射率防 Gamma 误用检查**：确认 MODIS 地表反射率转 XYZ 时未误套非线性 sRGB 逆 Gamma（记录黄河区夏至森林平均 `mean_oklab_L = ____`, `a = ____`, `b = ____`）。
- [ ] **QA-02 城市与水体污染排除检查**：确认 `strict_natural` 掩膜已100%剔除城市建成区（IGBP=13 / WorldCover=50）与永久水体（记录各区有效采样像素/样方数：`YR=____`, `JN=____`, `KY=____`, `EU=____`）。
- [ ] **QA-03 星-地视角一致性检查**：MODIS 俯视绿度/色相角与同纬度带 PhenoCam 平视序列的 24 节气环状相关系数 `r_circ = ____`（目标 `> 0.75`）。
- [ ] **QA-04 节气字面同义反复零泄露检查**：确认“白露”“小雪”“大雪”“清明”等节气词本身未被计入“白/青”色彩词频（断言测试计数 `leaked_count == 0`）。
- [ ] **QA-05 古诗词实景提取抽样复核**：已生成 `data/interim/poetry_color_audit_sample_200.csv`（唐诗总命中句数 `N_Tang = ____`，宋诗总命中句数 `N_Song = ____`，其中带明确南北地理锚点句数 `N_Geo = ____`）。
- [ ] **QA-06 核心假说首轮信号速报（填完即触发 Cursor 审查迭代）**：
  - 黄河区自然均值色度全年动态范围 $\Delta C_{\text{mean}} = \text{\_\_\_\_}$ vs 惊奇质心色度动态范围 $\Delta C_{\text{surprise}} = \text{\_\_\_\_}$；
  - 预测唐诗时令色相：$M_1$（均值）环状相关 $r = \text{\_\_\_\_}$ ($p_{\text{perm}} = \text{\_\_\_\_}$) vs $M_2$（色度惊奇）环状相关 $r = \text{\_\_\_\_}$ ($p_{\text{perm}} = \text{\_\_\_\_}$)；
  - 预测日本《袭の色目》：$M_1$ 误差 $\text{RMSE} = \text{\_\_\_\_}$ vs $M_2$ 误差 $\text{RMSE} = \text{\_\_\_\_}$ ($p_{\text{perm}} = \text{\_\_\_\_}$)；
  - 宋代江南写景诗生态适应权重 $\hat{\alpha} = \text{\_\_\_\_}$ (95% CI: `[____, ____]`)。

---

## 3. 执行日志与异常备忘（Execution Log & Blockers）

- `2026-12-02`：初始化 Phase 1 目录结构、Schema 契约、防泄露词表与六大自动化工单。等待 WorkBuddy 接入执行。
