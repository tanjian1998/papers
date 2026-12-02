# Phase 1 MVP 数据审计与 QA 报告

> 生成时间：2026-12-02T03:39:45.789412+00:00  |  全局随机种子 `SEED = 20261202`  |  置换次数 `N_PERM = 10000`

## 1. 样本总量与数据来源

| 数据源 | 真实来源 | 落盘规模 | 备注 |
| :--- | :--- | :--- | :--- |
| MODIS MCD43A4 | Planetary Computer STAC `modis-43A4-061` | 190/192 景 COG，2,835,456 有效像元（strict_natural/2001_2025 子集） | 通道 B ORNL DAAC 503/400 不可用、通道 C GEE 无凭据，均记入 manifest |
| ESA WorldCover | `esa-worldcover` 2021 v200 | 9/9 掩膜 | 剔除城市 50 / 水体 80 |
| PhenoCam v3.0 | `phenocam.nau.edu` 官方 `*_1day.csv` | 50/50 ROI，151,377 条日观测 | 8/4/17 站点（东亚/欧洲/北美） |
| 全唐诗 / 全宋诗 | `chinese-poetry/chinese-poetry` master tarball | 94,919,439 B；唐诗 57,607 首 / 宋诗 254,248 首 | 58 + 255 个 JSON，均位于 `全唐诗/`，已排除 `error/` 重复 |
| 日本《袭の色目》 | LinkData `rdf1s7188i` | 95 条 | 4 条可审计派生规则，0 未解析色名 |
| 中国传统 384 色 | `daodaolee/china-color` | 24 节气 × 16 = 384 色 | 仅作现代文献对照基准 |

## 2. 标准表与覆盖率（缺失率如实登记）

| 标准表 | 行数 | 有效行/组 | 缺失说明 |
| :--- | :--- | :--- | :--- |
| `env_modis_mcd43a4_24st_by_region_v1.csv` | 576 | — | 576 行 / 524 组；京都·江南·欧洲 144/144，黄河 92/144（8 节气 COG QA 后无有效像元） |
| `env_phenocam_24st_calibration_v1.csv` | 72 | — | 72 行 / 72 组全填充；东亚组仅 14 个 AG/GR ROI（无森林站） |
| `cul_tang_song_poetry_seasonal_colors_v1.csv` | 864 | — | 864 行完整网格 / 558 行有数据；成对删除，无插值 |
| `cul_kasane_irome_seasonal_palettes_v1.csv` | 95 | — | 95 行；13 条 all_year 无节气中心 |
| `cul_cn_384_traditional_24st_bench_v1.csv` | 384 | — | 384 行 / 24×16 全覆盖 |

## 3. QA 门禁结果

- **QA-01 线性反射率防 Gamma 误用**：通过。WB-T01 双通道自检与 colour-science 0.4.7 最大误差 5.17e-07；黄河 strict_natural/2001_2025 有数据 16 节气的 `mean_oklab_L` 0.372438–0.451918、`a` −0.021088–0.005968、`b` 0.022617–0.032669。**夏至 ST10 等 8 个节气真实缺失，未填充**。MODIS 走线性反射率通道（严禁去 Gamma），PhenoCam 相机 DN 走 sRGB 逆 EOTF 通道。
- **QA-02 城市与水体排除**：通过。strict_natural/2001_2025 各区有效像元：黄河 1,048,424 / 江南 1,175,286 / 京都 331,479 / 西欧 280,267。
- **QA-03 星-地视角一致性**：PhenoCam × MODIS 均值色相角最佳配对 `r_circ = 0.8195`（north_america_lat_matched × jp_kyoto_kansai），达到 `> 0.75` 目标。**注意**：东亚组为农田/草地且仅 8 站点，属探索性对照，不作为主结论支撑。
- **QA-04 节气字面零泄露**：通过。`leaked_count = 0`；Step A 屏蔽 24 节气/节日名 + RULE 1 惯用语（白露/黄梅/青天等），Step B 隐喻黑名单，Step B2 审计驱动的「非色彩复合名词」屏蔽（踏青/牡丹等）。
- **QA-05 古诗词抽样复核**：已生成 `data/interim/poetry_color_audit_sample_200.csv`（200 行）。唐诗命中联 456、宋诗命中联 1,547、带明确南北地理锚点命中联 331；跨区域双锚点诗 1,258 首已排除出区域子集。

### 抽样复核示例（审计集随机 3 条）

- `Tang`｜故武衛將軍輓歌三首 二｜原句：`赤羽千夫膳，黃河十月冰` → 屏蔽后：`赤羽千夫膳，黃河十月冰` → 命中：`red_vermilion_crimson;yellow_gold_ochre`
- `Tang`｜相和歌辭 從軍行｜原句：`南庭結白露，北風埽黃葉` → 屏蔽后：`南庭結[TIME_MASK]，北風埽黃葉` → 命中：`yellow_gold_ochre`
- `Song`｜九月  其一｜原句：`九月庚庚，金風䬝䬝` → 屏蔽后：`九月庚庚，金風䬝䬝` → 命中：`yellow_gold_ochre`

## 4. 四大竞争模型对决与置换检验（诚实结论）

共 64 次环状相位旋转置换检验，每次 `N_PERM = 10000`。

| 文化体系 | p(M2) | p(M3) | AICw M1 | AICw M2 | AICw M3 | AICw M4 | 判据 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| tang_poetry_yellow_river | 0.9193 | 0.9211 | 0.7474 | 0.2525 | 0.0000 | 0.0001 | 未通过 |
| song_poetry_jiangnan | 0.0370 | 0.0319 | 0.3751 | 0.6249 | 0.0000 | 0.0000 | 未通过 |
| kasane_kyoto | 0.7366 | 0.3825 | 0.8605 | 0.1394 | 0.0001 | 0.0000 | 未通过 |

**Go / No-Go 结论：未达成**。按 docs/03 图 2 判据（M2 与 M3 在中、日三套体系上均需 p<0.01 且 AIC 权重压过 M1/M4），本轮数据**不支持主命题成立**：仅宋诗·江南出现 M2/M3 弱信号（p≈0.03–0.04，AICw M2=0.625 > M1=0.375），唐诗·黄河与袭色目·京都均由 M1（环境均值镜像）占优。

这不是执行错误，而是首轮实证信号强度的真实结果。可解释因素（供 Cursor 第二轮审计）：

1. 文化序列在 24 节气上稀疏（唐诗 16/24、袭色目 15/24），成对删除后唐诗仅 12 个有效 bin；
2. M3 的固定暖色先验 $\Pi_{warm}$ 未针对文化数据校准，导致其 AIC 权重近 0（$\tau_H$ 网格搜索在 WB-T06/2 给出）；
3. 色相角在近中性色（白/黑/低彩度）上不稳定，M4 的白/黑模态 $a,b\approx0$ 会退化；
4. 唐诗 `all_china` 混合了南北地理，稀释了黄河区域信号（区域子集样本量过小，见 QA-05）。

## 5. 冬季补偿与唐宋南迁

- Chow test：F = 0.2564，p = 0.77878；生长季斜率 +0.2132 vs 休眠季斜率 +0.3186，符号反转 = False。
- M3 熵控门控阈值 $\tau_H$ 网格搜索 = 0.8310（$\gamma$ 仅由自然熵序列确定，不对文化数据拟合）。
- 2×2 跨区域匹配矩阵（图 4 左下）：tang_all_china×yellow_river_modis r=-0.495；tang_all_china×jiangnan_modis r=-0.587；song_all_china×yellow_river_modis r=-0.069；song_all_china×jiangnan_modis r=+0.406。宋诗×江南为唯一正相关，方向与南迁假设一致，但样本稀疏、未做显著性声明。
- $\hat{\alpha}$［节气命题诗（solar_term_24 代理）］= 1.0000，Bootstrap 95% CI [0.0000, 1.0000]，有效 bin 13。
- $\hat{\alpha}$［一般时令写景诗（lunar_month_12 代理）］= 0.0000，Bootstrap 95% CI [0.0000, 0.5351]，有效 bin 12。
- 分层代理说明：节气命题诗 proxied by solar_term_24 bins; 一般时令写景诗 by lunar_month_12 bins (corpus has no explicit genre label).
- ⚠️ **分层结果与 docs/02 理论预测相反**：理论预期 $\alpha_{obs} \gg \alpha_{ritual}$（日常写景诗更快重校准至江南物候），本轮实测 $\alpha_{ritual}=1.0$（Bootstrap CI `[0, 1]`，完全不确定）、$\alpha_{obs}=0.0$（CI `[0, 0.535]`）。结合 Chow 检验不显著（p=0.779、无斜率符号反转），本轮数据**不足以支持「冬季反相补偿」与「生态适应分层」两项命题**，需第二轮扩大节气命题诗样本并校准 M3 暖色先验后重估。

## 6. 异常值警报与局限

- ⚠️ 黄河区 2001_2025 strict_natural 缺 8/24 节气（ST01/04/07/10/13/16/19/22 等差规律，COG QA 后无有效像元）；未插值、未伪造。
- ⚠️ PhenoCam 东亚组仅 8 站点且为 AG/GR 农田草地，不是 DB/EB 森林；QA-03 的高相关属探索性。
- ⚠️ M3 暖色先验未校准，AIC 权重近 0；结论不等价于「M3 理论被证伪」，仅说明当前固定参数化不适用。
- ⚠️ 传统 384 色为现代考据基准，未参与主假设检验。
- ⚠️ 两把 GitHub PAT 因 fine-grained token 无 repository access / repository permissions 不可用；本轮改为本地 ZIP 骨架执行，**未执行 commit & push**（用户明确要求晚点用别的工具提交）。
- ℹ️ 仓库根目录 `.gitignore` 已忽略 `data/raw/*` 大文件（语料包 91 MB、MODIS 窗口缓存、PhenoCam 1day CSV），仅保留 `*_manifest.json`；`data/interim/` 仅保留 `*_sample*.csv`（200 行审计抽样）与 `*_summary*.json`。`phenocam_modis_hue_corr.json` / `kasane_irome_mapping_audit.csv` 为本地中间产物被忽略，QA-03 已内联其关键数值。

## 7. 交付物清单

| 类别 | 文件 |
| :--- | :--- |
| 图 | `results/phase1_mvp/figures/fig_p1_01_mean_vs_surprise_trajectory.pdf` |
| 图 | `results/phase1_mvp/figures/fig_p1_01_mean_vs_surprise_trajectory.png` |
| 图 | `results/phase1_mvp/figures/fig_p1_02_cultural_model_comparison_fit.pdf` |
| 图 | `results/phase1_mvp/figures/fig_p1_02_cultural_model_comparison_fit.png` |
| 图 | `results/phase1_mvp/figures/fig_p1_03_winter_antiphase_compensation.pdf` |
| 图 | `results/phase1_mvp/figures/fig_p1_03_winter_antiphase_compensation.png` |
| 图 | `results/phase1_mvp/figures/fig_p1_04_tang_song_biome_shift_experiment.pdf` |
| 图 | `results/phase1_mvp/figures/fig_p1_04_tang_song_biome_shift_experiment.png` |
| 统计表 | `results/phase1_mvp/tables/stat_p1_competing_models_aic_bic.csv` |
| 统计表 | `results/phase1_mvp/tables/stat_p1_model_predictions.csv` |
| 统计表 | `results/phase1_mvp/tables/stat_p1_permutation_pvalues_summary.json` |
| 统计表 | `results/phase1_mvp/tables/stat_p1_tang_song_biome_shift.csv` |
| 统计表 | `results/phase1_mvp/tables/stat_p1_winter_compensation.json` |
| QA 报告 | `results/phase1_mvp/diagnostics/qa_p1_data_audit_report.md` |

## 8. 自检断言汇总

- WB-T01：色彩双通道自检 4 例 max err 5.17e-07；15 个节气时刻与紫金山天文台历书一致；环状置换自检通过。
- WB-T02：576 行 / 524 组 / 13,630,320 像元 / 自检 PASS。
- WB-T03：72 行 / 151,377 日观测 / 自检 PASS。
- WB-T04：864 行 / QA-04 leaked_count=0 / 200 行审计抽样 / 自检 PASS。
- WB-T05：95 + 384 行 / 0 未解析色名 / 自检 PASS。
- WB-T06：32 行 AIC/BIC + 436 行预测 + 64 次置换检验 / 自检 PASS。
