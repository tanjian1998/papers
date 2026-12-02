# Phase 1 & Round 2 任务执行与质量审计状态看板（STATUS BOARD）

> **使用说明**：本看板同时追踪 **Round 1 基线（`v1`，已原样归档）** 与 **Round 2 修正轮（`v2`，待 WorkBuddy 执行）**。每完成一个工单请更新对应行状态、样本量与核心统计指标。

---

## 0. Round 1 法医审计结论摘要（Cursor Cloud Agent，2026-12-02）

- **审计裁定**：Round 1 的 **Go/No-Go 未达成属于可完全解释的工程与几何假阴性（False Negative）**，WorkBuddy 零造假、零粉饰的高诚实度使我们得以在 100% 原始落盘表上精确定位全部 6 个根因（详见 `docs/04_round1_forensic_audit_and_round2_redesign.md`）：
  1. **MODIS 子区/年份轮换 + 秦岭跨分幅越界**：`zones[(term-1)%3]` 使黄河区每隔 3 个节气跳到 `h26v05` 秦岭子区并匹配错 `h27v05` 分幅（造成 8 个节气等差缺失），且相邻节气的 KL 惊奇度实为跨山体空间差异 + 单日霾噪；
  2. **未中心化原点偏移陷阱**：卫星反射率在 OKLab 第二象限低彩度区，文化色在第一象限高彩度区，零参数裸欧氏距离让缩在原点附近的 $M_1$ 白捡最小误差；
  3. **红绿对立轴均值抵消**：春季桃红（$+a$）与柳绿（$-a$）求算术均值后正负抵消；
  4. **古诗词漏采诗题 `title` 时间锚点**：导致唐诗 24 节气轴出现大量 `n=0~2` 极稀疏噪音桶且与 `n=97` 等权；
  5. **古汉语单字词义错位**：裸 `"金"`（占抽样 16.5% 误击：万金/金数伏/金闺）、裸 `"粉"`（古义铅白粉/齑粉误算粉红）、裸 `"素"`（素有期）与带色地名（黄河/白帝/紫塞）污染；
  6. **《袭の色目》跨月穿着区间坍缩为单中点**。
- **首轮原表直接复算反转信号（零数据改动）**：
  - 诗歌春绿 vs 黄河 MODIS：静态绿度 $M_1$ $r = +0.305$ $\longrightarrow$ **返青速率 $+dG/dt$ ($M_2$) $r = +0.708$**（北美同纬度落叶林 PhenoCam 地面验证：**$r = +0.739$**）；
  - 诗歌秋黄 vs 黄河 MODIS：静态枯褐度 $M_1$ $r = +0.040$ $\longrightarrow$ **衰老退绿速率 $-dG/dt$ ($M_2$) $r = +0.689$**（PhenoCam 地面验证：**$r = +0.773$**；跨区特异性：黄河 `+0.689` > 江南 `+0.433` > 京都 `+0.271` > 西欧 `+0.016`）；
  - 平安朝《袭の色目》（还原穿着月份区间后）：含绿层占比 vs 京都 MODIS 绿度 **$r = +0.833$**，表里对比度 $\Delta E$ vs 自然绿度呈反相补偿 **$r = -0.506$**。

---

## 1. Round 2（Phase 1.5 修正轮）工单进度总表（`tasks/WORKBUDDY_ROUND2_TASKS.md`）

| 工单 ID | 任务模块 | 当前状态 | 目标产出文件（严禁覆盖 `v1`） | 验收核心门禁 | QA 通过 | 最近更新 |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **WB-R2-T01** | MODIS 固定子区并集 + 跨分幅拼接 + 多日去云合成 + 一阶导数/正增量惊奇列 | `TODO` | `data/processed/env_modis_mcd43a4_24st_by_region_v2.csv`, `env_phenocam_24st_calibration_v2.csv` | 四大区 **24/24 节气全满无缺失**；严禁随节气轮换子区；WorldCover `reproject` 对齐；含 `greenup_velocity` / `senescence_velocity` / `pos_surprise_*` | `[ ]` | Cursor (2026-12-02) |
| **WB-R2-T02** | 唐宋诗补入诗题时间锚点 + `v1.1.0` 词表除噪 + 五维色系分布输出 | `TODO` | `data/processed/cul_tang_song_poetry_seasonal_colors_v2.csv`, `data/interim/poetry_color_audit_sample_200_v2.csv` | 最长词优先匹配；支持 `poem["title"]` 锚定并区分 `ritual` vs `obs`；200 条抽样非色彩误击率 `< 5%`；`leaked_count == 0` | `[ ]` | Cursor (2026-12-02) |
| **WB-R2-T03** | 日本《袭の色目》真实穿着区间展开与表/里/对比度双层聚合 | `TODO` | `data/processed/cul_kasane_irome_24st_and_12m_agg_v2.csv` | 跨月区间完整激活对应节气与农历月；分离绿叶层、红梅层、雪白层与 `mean_pair_contrast_de` | `[ ]` | Cursor (2026-12-02) |
| **WB-R2-T04** | 中心化同自由度竞争模型对决（$M_0..M_3$）+ 生物地理矩阵 + 唐宋南迁检验 | `TODO` | `results/phase1_r2/tables/stat_p1_r2_*.{csv,json}` | $M_1$ 与 $M_2$ 同参数个数公平对决（含 `LOO-R²` + 10,000 次相位旋转置换）；样本量加权；跨区特异性矩阵 | `[ ]` | Cursor (2026-12-02) |
| **WB-R2-T05** | Round 2 四张顶刊级主图与 `v1 -> v2` 消融审计报告 | `TODO` | `results/phase1_r2/figures/fig_p1_r2_01..04.{png,pdf}`, `results/phase1_r2/diagnostics/qa_p1_r2_audit_report.md` | 四张主图 300 DPI PNG + 矢量 PDF；完整记录 `v1 -> v2` 消融增益与硬门槛核验 | `[ ]` | Cursor (2026-12-02) |

---

## 2. Round 1 基线工单归档记录（`v1`，已完成并原样保留）

| 工单 ID | 任务模块 | 状态 | 实际采用数据源/API通道 | 首轮样本量 / 归档说明 | QA | 完成时间 |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **WB-T01** | 色彩物理转换底座与黄经/环状统计工具库 | `ARCHIVED_V1` | `colour-science 0.4.7` 对齐 + `ephem 4.2.1` | 色彩双通道自检 max err `5.17e-07`；15 个节气时刻与历书完全一致 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T02** | MODIS MCD43A4 四大研究区首轮采样 | `ARCHIVED_V1` | Planetary Computer STAC `modis-43A4-061` + `esa-worldcover` | 524/576 组有数据，13,630,320 像元；暴露秦岭跨分幅 8 节气缺失与子区轮换问题 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T03** | PhenoCam v3.0 地面平视色度序列校准 | `ARCHIVED_V1` | PhenoCam v3.0 API + 50 个 `*_1day.csv` | 72 行全填充，151,377 条日观测（北美同纬度落叶林 17 站质量极佳） | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T04** | 《全唐诗》《全宋诗》首轮耦合检索 | `ARCHIVED_V1` | `chinese-poetry` master tarball（唐 57,607 / 宋 254,248 首） | 仅检联内时间词得 1,788 联；200 行抽样暴露裸“金/粉/素”与漏诗题问题 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T05** | 日本《袭の色目》与中国传统色参考表清洗 | `ARCHIVED_V1` | LinkData `rdf1s7188i` (95 条) + `china-color` (384 色) | 95 行双层丝绸色表 0 未解析色名；首轮中点坍缩待 R2 展开 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T06** | 首轮未中心化模型对决与诊断图 | `ARCHIVED_V1` | `results/phase1_mvp/` | 如实报告未中心化裸距离下 Go/No-Go 未达成，触发 Round 2 重构 | `[x]` | WorkBuddy (2026-12-02) |
