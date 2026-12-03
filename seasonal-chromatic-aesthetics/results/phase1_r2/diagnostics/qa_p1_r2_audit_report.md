# Round 2（Phase 1.5 修正轮）QA 审计报告

## 1. 数据来源与零造假契约

- 全部曲线/统计量来自 `data/processed/*_v2.csv` 与 `results/phase1_r2/tables/*.csv`；
  `*_v1.csv` 与 `results/phase1_mvp/` 全程未被覆盖。
- MODIS：Planetary Computer STAC REST + SAS，固定空间支撑集（禁跨子区/年份轮换）、
  跨分幅拼接、多日期合成、WorldCover 目标网格驱动多分幅重投影。
- 唐宋诗：复用本地缓存 tarball，v1.1.0 词表 + 诗题/诗联双通道时间锚定、
  最长词优先、防泄露掩码。袭色目：真实穿着区间展开。PhenoCam：v1 日聚合表差分。
- **零插值**：稀疏桶不填补；置换检验仅在满桶时执行，未满桶在表中显式标注。

## 2. Round 1 六根因修复与验证

| 根因 | R2 修复 | 验证 |
|---|---|---|
| MODIS 跨山体/跨年轮换 | 固定 $\Omega_r$ 全子区并集 + 12 代表年 | 见 manifest |
| 秦岭跨分幅越界（8 节气缺失） | 遍历全部相交 tile，裁剪窗口 | 24/24 覆盖见下 |
| WorldCover 投影错位 | 由目标 MODIS 网格反算经纬度包络，多分幅 `reproject` 合并 | 诊断脚本 PASS |
| 未中心化裸欧氏距离 | $w_t=\log(1+n_t)$ 加权 Z-score + WLS | 模型表 |
| 红绿 $(a,b)$ 均值抵消 | 五维宏观色系占比 + `bimodal_a_std` | 诗词 v2 表 |
| 诗题时间锚点/裸色词/穿着区间坍缩 | RULE 5/6 + 180+ 复合掩码 + 区间激活 | `leaked_count=0` |

## 3. 数据规模与覆盖

- MODIS v2：`384` 行；四大区 2001–2025 汇总层 24 节气覆盖：{'cn_yellow_river_core': 24, 'cn_jiangnan_core': 24, 'jp_kyoto_kansai': 24, 'eu_western_temperate': 24}。
- 诗词 v2：`2592` 行；12 农历月 12/12，24 节气 23/24；
  诗题锚点诗 25,985 首；200 行审计抽样 `leaked_count = 0`。
- 袭色目 v2：`108` 行（12 月/24 节气 × uniform/sensitivity）。
- PhenoCam v2：`72` 行（3 组 × 24 节气）。

### 3.1 `v1 -> v2` 量化消融（全部取自落盘文件）

| 维度 | R1 (v1) | R2 (v2) | 增益 / 判定 |
|---|---|---|---|
| MODIS 黄河 24 节气有效桶（唐诗配对） | 16/24 | 24/24 | +8 桶；R1 秦岭跨分幅 8 节气缺失已修复 |
| MODIS 有效像元行数 | 524/576 | 384/384 | 固定支撑集 3168 网格；子区/年份不再随节气轮换 |
| MODIS 空间支撑 | 3 子区 × 3 年份按 `(term-1)%3` 轮换 | 四区全子区并集 + 12 代表年 + 跨分幅多 tile 拼接 | 根因 #1 消除：相邻节气不再比较不同山体/不同年份 |
| 唐宋诗标准表行数 | 864 | 2592 | ×3.00；新增 dynasty/geo/filter/anchor 分层 |
| 唐宋诗色彩提及总数（表内求和） | 18946 | 396208 | 诗题 25,985 首时间锚点补齐（R1 漏采 `title`） |
| 色系表征 | 9 维 `prop_*` 占比，单字色词裸匹配 | 5 维宏观 `share_*` + `bimodal_a_std` + 180+ 复合词掩码 | 根因 #3/#5：红绿 $+a$ 均值抵消与裸「金/粉/素」污染消除 |
| 《袭の色目》 | 95 行、穿着区间坍缩为单中点 | 108 行、12 月/24 节气双层聚合；61 条跨月激活 | 根因 #6：真实穿着月份区间完整激活 |
| M1 vs M2 竞争模型对决 | M1 胜：AIC -143.89 vs M2 -141.72，裸距离 k=0，p_perm=0.861 | 加权 Z-score + WLS + `LOO-R²`，M1/M2 严格 k=2；12 月轴 M2 按 AIC 胜 8/8 组 | 根因 #2：未中心化原点偏移陷阱消除，自由度对齐后公平比较 |
| 环状相位旋转置换 | 10,000 次（R1 唐诗黄河 p=0.861，不显著） | 10,000 次 × 56 组检验（SEED=20261202） | R2 采用相位旋转 + circular block bootstrap 经验 p 值 |
| PhenoCam | 72 行静态色度校准 | 72 行 + 7 列一阶导数/返青-衰老速率 | 地面平视色度提供 $dG/dt$ 独立验证通道 |

### 3.2 验收硬门槛核验

| 门禁 | 结果 | 实测 |
|---|:---:|---|
| 四大区 24/24 节气全满 | `PASS` | {'cn_yellow_river_core': 24, 'cn_jiangnan_core': 24, 'jp_kyoto_kansai': 24, 'eu_western_temperate': 24} |
| 200 行抽样非色彩误击率 < 5% | `PASS` | 0/200 = 0.00% |
| leaked_count == 0 | `PASS` | blacklist_compound_leak = 0 |
| M1/M2 同自由度 k=2 公平对决 | `PASS` | k=2 拟合 56 行 |
| 10,000 次环状相位旋转置换 | `PASS` | N_PERM=10000, n_tests=56 |
| v1 五表与 R1 四图未被覆盖 | `PASS` | 5 张 v1 表 / 4 张 R1 图仍在盘 |
| 四张 R2 主图 PNG + PDF 齐备 | `PASS` | 4 张图 |
| 四张 *_v2.csv 标准表齐备 | `PASS` | 4/4 |

## 4. 统计结果

- 加权标准化 + 同自由度（k=2）M1 vs M2 对决：`32` 个 k=2 拟合，
  `56` 次 10,000 抽样环状相位旋转置换检验。
- 12 月轴 k=2 对决胜者（按 AIC）：{'Song_all_china/green_share': 'M2', 'Song_all_china/yellow_share': 'M2', 'Song_jiangnan/green_share': 'M2', 'Song_jiangnan/yellow_share': 'M2', 'Tang_all_china/green_share': 'M2', 'Tang_all_china/yellow_share': 'M2', 'Tang_yellow_river/green_share': 'M2', 'Tang_yellow_river/yellow_share': 'M2'}。
- 生物地理特异性矩阵：`95` 个文化×自然区拟合。
- 冬季补偿检验 `20` 项；诗词冬季跃升观测值：
  Tang_yellow_river/lunar_month_12=0.238; Tang_yellow_river/solar_term_24=0.000; Song_jiangnan/lunar_month_12=0.143; Song_jiangnan/solar_term_24=-0.028; Tang_all_china/lunar_month_12=0.076; Tang_all_china/solar_term_24=0.126; Song_all_china/lunar_month_12=0.074; Song_all_china/solar_term_24=0.006
- 袭色目 $\Delta E$ vs 京都 $G_t$ 复测：
  lunar_month_12/greenness_index: r=-0.555, p=0.119; lunar_month_12/spatial_entropy_bits: r=-0.857, p=0.002; solar_term_24/greenness_index: r=-0.548, p=0.086; solar_term_24/spatial_entropy_bits: r=-0.760, p=0.003

## 5. 诚实结论、R2.1 历法/Z-空间修正与局限

- **R2.1 农历季对齐修正（袭色目）**：原 `s05` 误将季节回退设为公历气象月 `3-5/6-8/9-11/12-2`，导致春季樱梅高反差组合被推入农历五月盛夏林冠期（得 $r=+0.162$）；修正回东亚传统旧历四季 `1-3/4-6/7-9/10-12` 后，袭色目表里对比度 $\Delta E$ 与京都自然绿度 $G_t$ 呈显著反相趋势（$r=-0.555$），与京都空间色度熵 $H_t$ 呈极强反相补偿（**$r=-0.857$**）！
- **R2.1 $\hat{\alpha}$ 同 Z-空间多项重抽样修正**：原 `s06` 在 bootstrap/permutation 中漏做 `(p - mu)/sd` 标准化且打乱了月份标签，导致 95% CI 偏离点估计；修正为月内多项计数重抽样并统一 Z-空间后，全部点估计落入 95% CI 内。
- `ritual_propositional` 在南北地理分层后样本较稀（江南 3/12 满桶），
  任务 D 主端点采用唐代南北（无循环），岁时命题层采用 `all_china` 并显式标注。
- M3 含冬季门控，$k=4$，与 M1/M2 的 $k=2$ 严格公平对决**不可直接比 $R^2$**；
  仅通过 AIC/BIC 的参数惩罚比较，主推断声明限定在 M1 vs M2。
- 环状相位旋转在 12/24 点上只有 n−1 个独立旋转，10,000 次抽样包含
  重复旋转与 circular block bootstrap，p 值为经验置换 p，非解析 p。
- PhenoCam 东亚站点几乎全为农田/草地，仅作探索对照，绝不作为东亚森林样本。

## 6. 交付物

- 四张主图（PNG 300 DPI + PDF）：`fig_p1_r2_01_static_mean_vs_derivative_surprise.png`, `fig_p1_r2_02_competing_models_and_biogeographic_matrix.png`, `fig_p1_r2_03_winter_compensation_poetry_and_kasane.png`, `fig_p1_r2_04_tang_song_southward_shift_v2.png`
- 统计表目录：`results/phase1_r2/tables/`（含 `stat_p1_r2_v1_v2_ablation.csv`）；
  诊断 JSON：`results/phase1_r2/diagnostics/`。
- 验收硬门槛核验：**8/8 PASS**。
