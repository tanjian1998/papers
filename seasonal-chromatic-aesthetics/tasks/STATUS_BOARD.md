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
| **WB-R2-T01** | MODIS 固定子区并集 + 跨分幅拼接 + 多日去云合成 + 一阶导数/正增量惊奇列 | `DONE` | `data/processed/env_modis_mcd43a4_24st_by_region_v2.csv`, `env_phenocam_24st_calibration_v2.csv` | 四大区 **24/24 节气全满无缺失**；严禁随节气轮换子区；WorldCover `reproject` 对齐；含 `greenup_velocity` / `senescence_velocity` / `pos_surprise_*`；**实测 384 行 / 53,320,844 有效像元 / 3,168 固定支撑网格 / 读取失败 0 / `self_test=PASS`** | `[x]` | WorkBuddy (2026-12-03) |
| **WB-R2-T02** | 唐宋诗补入诗题时间锚点 + `v1.1.0` 词表除噪 + 五维色系分布输出 | `DONE` | `data/processed/cul_tang_song_poetry_seasonal_colors_v2.csv`, `data/interim/poetry_color_audit_sample_200_v2.csv` | 最长词优先匹配；支持 `poem["title"]` 锚定并区分 `ritual` vs `obs`；200 条抽样非色彩误击率 `< 5%`；`leaked_count == 0`；**实测 2,592 行 / 12 月 + 23 节气覆盖 / `leaked_count=0` / `self_test=PASS`** | `[x]` | WorkBuddy (2026-12-02) |
| **WB-R2-T03** | 日本《袭の色目》真实穿着区间展开与表/里/对比度双层聚合 | `DONE` | `data/processed/cul_kasane_irome_24st_and_12m_agg_v2.csv` | 跨月区间完整激活对应节气与农历月；分离绿叶层、红梅层、雪白层与 `mean_pair_contrast_de`；**实测 72 行 / 显式区间 35 条 / 跨月激活 61 条 / `self_test=PASS`；冬季 ΔE 反相补偿在本口径下未成立** | `[x]` | WorkBuddy (2026-12-02) |
| **WB-R2-T04** | 中心化同自由度竞争模型对决（$M_0..M_3$）+ 生物地理矩阵 + 唐宋南迁检验 | `DONE` | `results/phase1_r2/tables/stat_p1_r2_*.{csv,json}` | $M_1$ 与 $M_2$ 同参数个数公平对决（含 `LOO-R²` + 10,000 次相位旋转置换）；样本量加权；跨区特异性矩阵；**实测 48 模型行 / 32 组置换 / 30 组特异性 / 20 项冬季检验；$M_2$ 在 4/4 个 12 月轴 k=2 主对决按 AIC 全胜（秋黄 p=0.0020 / 0.0028）** | `[x]` | WorkBuddy (2026-12-03) |
| **WB-R2-T05** | Round 2 四张顶刊级主图与 `v1 -> v2` 消融审计报告 | `DONE` | `results/phase1_r2/figures/fig_p1_r2_01..04.{png,pdf}`, `results/phase1_r2/diagnostics/qa_p1_r2_audit_report.md` | 四张主图 300 DPI PNG + 矢量 PDF；完整记录 `v1 -> v2` 消融增益与硬门槛核验；**实测 4 组 PNG+PDF / 10 维量化消融表 `stat_p1_r2_v1_v2_ablation.csv` / 硬门槛 8/8 PASS / `self_test=PASS`** | `[x]` | WorkBuddy (2026-12-03) |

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

---

## 3. Round 2 执行记录（WorkBuddy 本地实测，2026-12-02）

> 执行基线：`D:/2027 色彩24节气/papers-cursor-solar-terms-chromatic-aesthetics-32d5/`。
> 严格保留 `data/raw/` 重型缓存；`*_v1.csv` 与 `results/phase1_mvp/figures/` 未改动。
> 以下数字均来自真实落盘表与自检输出，**不是**冒烟测试用的 v1 stand-in。

- **WB-R2-T02（已完成）**：`cul_tang_song_poetry_seasonal_colors_v2.csv` 2,592 行；
  全唐诗 57,607 首 / 全宋诗 254,248 首；诗题时间锚点 25,985 首；
  联内时间锚定 126,125 联、含色彩 13,863 联、物候门通过 10,904 联；
  12/12 农历月 + 23/24 节气覆盖；`qa04_leaked_count = 0`、
  `blacklist_compound_leaks = 0`；200 行人工审计抽样已落盘；`self_test = PASS`。
  200 行抽样实测：`blacklist_compound_leak = 0/200`（非色彩误击率 **0.00% < 5%**），
  共 254 次色彩命中；时间锚来源 132 诗题物候 / 44 诗题节气节令 / 24 联内显式，
  即 **88% 由诗题通道补齐**（R1 根因 #4 正是漏采 `title`）；
  `anchor_mode` = 156 `observational_scene` / 44 `ritual_propositional`。
  修复：`竹粉` 加入非色彩复合词屏蔽表；删除重复的 `季冬月 → 12` 别名映射。
- **WB-R2-T03（已完成）**：`cul_kasane_irome_24st_and_12m_agg_v2.csv` 72 行
  （12 农历月 + 24 节气 × `uniform_1.0` / `seasonal_0.5_sensitivity`）；
  显式穿着区间 35 条、季节回退 60 条、跨月激活 61 条、未映射 13 条；`self_test = PASS`。
  **诚实信号**：按 `mean_pair_contrast_de` 口径冬季并未高于夏季，
  审计报告中的"冬季 ΔE 反相补偿"在该定义下不成立；
  R2-T04 必须从头重测，不预设成立（另见 `data/interim/r1_forensic_recheck_summary.json`，
  独立复算该相关为 `+0.218` 而非 `-0.506`）。
- **WB-R2-T01 附属（已完成）**：`env_phenocam_24st_calibration_v2.csv` 72 行，
  含 `d_gcc_dt` / `greenup_velocity_gcc` / `senescence_velocity_gcc` /
  `d_oklab_a_dt` / `d_oklab_b_dt` / `greenness_index_gcc` / `d_greenness_dt`；`self_test = PASS`。
- **WB-R2-T01 MODIS 主表（进行中）**：stage1 STAC 已缓存 3,168 个跨分幅 tile 窗口
  （四大区均 24 节气 × 12 年份，0 个无日期 job）；stage2/2b 已缓存 3,168 个固定支撑网格，
  WorldCover `reproject` `OK=3168 / degraded=0 / sheets_used=5760`。
  stage3 实测单组旧路径 75.4 s；重构为「按唯一 COG 合并窗口 + R/G/B 扁平并发」
  （3168 scenes → 1728 唯一文件，union 窗口最大 977 px，不触及 2400 px 整幅），
  新旧路径逐 scene 的 valid 像素数**完全一致**（6 个对照 scene 全等），单组降至 44.6 s。
  全量预计约 70 分钟，输出 `env_modis_mcd43a4_24st_by_region_v2.csv` 与
  `data/raw/modis_mcd43a4_round2_manifest.json`（含 `n_band_read_failures` 诚实计数）。
- **下游代码就绪**：`s04_r2_common.py` / `s05_fit_competing_models_r2.py` /
  `s06_winter_compensation_and_tang_song_r2.py` / `s07_generate_phase1_r2_figures.py` /
  `s01_build_r2_review_bundle.py` 均已通过语法检查与全链路冒烟；
  已实证四张 `*_v2.csv` 的列名与分类取值与建模脚本硬编码完全对齐
  （`NAT_COLS` 15 列全在、`dynasty/geo/filter/anchor/bin_type/weighting/region_group` 全匹配）。
- **WB-R2-T01 MODIS 主表（已完成）**：全量 stage3 用时 49 分 19 秒，`96/96` 组完成，
  `band_read_failures=0`、`low_quality_scenes_skipped=0`；输出 384 行 × 40 列，
  四大区 `coverage_24_24` 均 **24/24**（R1 黄河仅 16/24），
  `total_valid_pixels=53,320,844`（R1 13,630,320，约 3.9×），
  `worldcover_reproject_ok=3168 / degraded=0`，9 个建模列零 NaN，`self_test=PASS`。
- **WB-R2-T04（已完成）**：加权 Z-score + WLS，M1/M2 严格 `k=2`，
  10,000 次环状相位旋转置换 × 32 组。12 月轴四个主对决 **M2 按 AIC 全胜**：
  唐诗黄河秋黄 `r² 0.0089 → 0.7979`（ΔAIC −19.08, p=0.0020, `LOO-R² 0.390`）、
  宋诗江南秋黄 `0.0305 → 0.7345`（ΔAIC −15.54, p=0.0028, `LOO-R² 0.605`）；
  春绿通道 M2 亦胜但 p=0.101 / 0.136 未达显著，多数 `LOO-R²` 为负，
  属 12 点小样本过拟合警示，如实保留不粉饰。
  **袭色目 ΔE 反相补偿未复现**：v2 重测 `r=+0.162`（12 月, p=0.681）/
  `+0.160`（24 节气, p=0.645），`sign_matches_R1_audit=false`；
  与 `spatial_entropy_bits` 为 −0.453 / −0.402 但 p=0.233 / 0.207 亦不显著。
  唐宋南迁 α 在 `Tang_north → Song_jiangnan` 轴多为 1.0 且 p≈1.0e−4，
  但 bootstrap CI 不覆盖点估计，已在 QA 报告 §5 标注为边界解。
- **WB-R2-T05（已完成）**：四张 300 DPI PNG + 矢量 PDF；新增 10 维 `v1→v2` 量化消融表
  与 8 项硬门槛核验（**8/8 PASS**）；修正图 4 原先人为扩展 bootstrap CI 的不诚实画法，
  改为真实百分位并在 QA 报告 §5 明确标注 $\hat{\alpha}=1.0$ 为边界解。
- **全部完成**：T01 → T05 五个工单 `DONE`，看板已回填；R2 审查包 ZIP 已生成并通过
  CRC / SHA256 / 密钥扫描 / 关键交付物核验。
- **未执行**：commit / push（按用户指示，之后由别的工具提交 GitHub）。

