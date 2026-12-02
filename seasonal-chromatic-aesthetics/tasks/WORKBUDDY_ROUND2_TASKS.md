# WorkBuddy Round 2（Phase 1.5 修正轮）自动化执行任务书

> **致 WorkBuddy Agent**：
> 你在首轮（`WB-T01`–`WB-T06`）中的工程执行质量与科研诚实度非常出色——零造假、严格区分线性反射率与 sRGB 逆 Gamma、如实暴露黄河 8 节气缺失与 Go/No-Go 未达成。你的全部首轮成果已原样归档至仓库 `v1` 基线。
>
> 经逐行代码与数据法医审计（完整推导与实证复算见 `docs/04_round1_forensic_audit_and_round2_redesign.md`），首轮未达标的原因已 100% 查明：**并非假说不成立，而是 3 处采样/解析 Bug + 2 处跨模态色度几何抵消把原本高达 $r = 0.69 \sim 0.83$ 的强信号掩盖成了噪声**。
>
> 请按本任务书执行 **Round 2（工单 `WB-R2-T01` 至 `WB-R2-T05`）**。
> **重要铁律**：
> 1. **严禁覆盖首轮 `*_v1.csv` 与 `results/phase1_mvp/`**！所有第二轮新产出统一命名为 `data/processed/*_v2.csv`，图表与统计表统一输出至 `results/phase1_r2/{figures,tables,diagnostics}/`，以便我们在论文 SI 中透明对比修正前后的消融效果。
> 2. 配置文件 `configs/chinese_color_lexicon_seed.json`（已升至 `v1.1.0`）和 `configs/study_regions_and_solar_terms.json`（已升至 `v1.1.0`）已在仓库中为你更新完毕，请直接读取新版配置！

---

## 工单 WB-R2-T01：修复 MODIS 跨子区跳变、秦岭跨分幅越界与正弦投影重采样

- **修改/新建脚本**：升级 `scripts/01_remote_sensing/s01_fetch_modis_mcd43a4_solar_terms.py`（支持 `--output-version v2` 或新建 `s02_fetch_modis_mcd43a4_fixed_support_v2.py`）。
- **必须修复的 4 处硬伤**：
  1. **严禁跨子区/跨年份轮换（最关键！）**：删除首轮 `zones[(term_index - 1) % len(zones)]` 和单年份轮换逻辑！对同一 `region_id` 的全部 24 个节气 `ST01..ST24`，**必须遍历并合并该区域全部 `natural_anchor_subzones` 的自然像元**（固定空间支撑集 $\Omega_r$），确保相邻节气差分 $\Delta_t$ 与 $D_{\text{KL}}(P_t \| P_{t-1})$ 100% 反映纯时间物候变化，零山体切换伪影！
  2. **修复黄河区秦岭北麓跨 MODIS 分幅越界（消灭 8 节气缺失）**：`Qinling North Slope` 位于 `h26v05` 分幅，而伏牛山/太行山位于 `h27v05` 分幅。STAC 检索某个子区 `bbox` 时，**严禁只取 `items[0]`**！必须遍历返回的所有与子区真正相交的 Tile Item（验证 raster bounds 与重投影后 subzone bounds 交集面积 `> 0`，跳过 `col_off`/`row_off` 完全越界的无交集分幅）。黄河区 24 个节气必须实现 **24/24 全覆盖**！
  3. **每个年代层多景合成去单日霾噪**：每个 `(region, era_stratum, solar_term)` 不得只取 1 天！请在每个 8 年层内均匀抽取 **至少 4–6 个代表年份**（`2001_2025` 汇总层自动合并全部 3 个年代层的 12–18 个日期），剔除单景有效自然像元数过低（重度云雪遮挡）的异常景后再聚合。
  4. **修复 WorldCover 投影对齐与新增物候一阶导数列**：
     - 使用 `rasterio.warp.reproject(..., resampling=Resampling.nearest)` 将 `EPSG:4326` 的 WorldCover 掩膜精确重投影到每个 MODIS 正弦窗口网格；
     - 在输出表 `data/processed/env_modis_mcd43a4_24st_by_region_v2.csv` 中，除保留原有列外，**新增一阶时间导数与正增量惊奇列**：
       - `greenness_index` ($G_t = -\text{mean\_oklab\_a}$),
       - `d_greenness_dt` (环状中心差分 $\frac{G_{t+1}-G_{t-1}}{2}$ 及前向差分 `delta_greenness_fwd` = $G_t - G_{t-1}$),
       - `greenup_velocity` ($V_t^{+} = \max(0, G_t - G_{t-1})$),
       - `senescence_velocity` ($V_t^{-} = \max(0, G_{t-1} - G_t)$),
       - `pos_surprise_oklab_L`, `pos_surprise_oklab_a`, `pos_surprise_oklab_b`, `pos_surprise_chroma_C`, `pos_surprise_hue_deg`（**正增量分布质心**：仅对满足 $p_{t,k} > p_{t-1,k}$ 的桶按正概率增量 $(p_{t,k} - p_{t-1,k})_+$ 加权求质心！这能精确捕获春季新冒出的嫩绿/花色与秋季新冒出的黄叶，彻底避免概率减法产生负权重或背景漂移！）,
       - `snow_white_pixel_share`（高亮度低彩度像元占比：$L > 0.65, C < 0.03$）。
- **同步补充 PhenoCam 导数列**：基于已下载的地面数据生成 `data/processed/env_phenocam_24st_calibration_v2.csv`，同样补齐 `d_gcc_dt`, `greenup_velocity_gcc`, `senescence_velocity_gcc`, `d_oklab_a_dt`, `d_oklab_b_dt`。

---

## 工单 WB-R2-T02：升级唐宋诗解析器（补入诗题时间锚点 + 消除“金/粉/素/地名”噪音 + 输出色系概率分布）

- **修改/新建脚本**：升级 `scripts/03_cultural_corpora/s01_parse_tang_song_seasonal_colors.py`（读取新版 `configs/chinese_color_lexicon_seed.json` `v1.1.0`）。
- **必须修复的 5 处关键逻辑**：
  1. **最长词优先匹配（RULE 6）**：所有掩膜词表（`temporal_name_masks`, `metaphor_blacklist`, `toponym_and_noncolor_compound_masks`）、时间别名表、色彩词表在匹配前**一律按字符长度降序排列**（修复首轮 `"季冬月"` 误匹配 `"冬月"`=11 月的 Bug）。
  2. **同时检索诗题 `poem["title"]` 与诗联正文的时间锚点（RULE 5）**：
     - 先在诗联正文匹配节气/节日/农历月；若诗联正文无显式时令词，则继承 `poem["title"]` 中的显式节气/节日/农历月（例如《立春日》《咏廿四气诗·清明》《早春呈水部张十八员外》《九日齐山登高》《冬至》）！
     - 记录每条命中联的 `anchor_source`：`couplet_explicit`（联内显式时令）、`title_solar_term_or_festival`（诗题节气/岁时节日命题）、`title_seasonal_obs`（诗题月份/早春暮秋等日常写景）。这直接为唐宋南迁实验提供高样本量的 `ritual_title` vs `observational` 分层！
     - 注意防泄露：诗题命中节气词（如《白露》）时，诗题本身不参与色彩词提取，正文联内的 `"白露"` 仍按 RULE 1 严格屏蔽为 `[TIME_MASK]`，确保 `leaked_count == 0`！
  3. **启用新版 `v1.1.0` 词表彻底清除裸“金/粉/素”与地名误击**：
     - 先屏蔽 `temporal_name_masks` $\to$ `metaphor_blacklist` $\to$ `toponym_and_noncolor_compound_masks`（含 `万金/金数伏/金气/金闺/齑粉/粉壁/素有/黄河/白帝/紫塞` 等 180+ 高频干扰复合词）；
     - 色彩词采用新版 `color_categories`（已移除裸单字 `"金"`、裸 `"粉"`、裸 `"素"`、裸 `"橘"`、裸 `"玄"`，保留明确的视觉色彩词与复合词）。
  4. **新增 `青` 字语境消歧列（敏感性检验）**：当单字 `"青"` 同联共现植物词（`草/柳/苔/林/叶/树/麦/稻/桑/芜/荑/竹/松`）且无天空词时，在消歧敏感性层归入 `green_foliage`；共现 `天/云/霄/冥/山/峰/烟/水` 时归入 `cyan_sky_water`。
  5. **同时输出五维宏观色系占比（解决红绿正负抵消！）**：
     - 输出 `data/processed/cul_tang_song_poetry_seasonal_colors_v2.csv`（包含 `solar_term_24` 与 `lunar_month_12` 两种粒度，以及 `anchor_mode` 区分 `all_anchored`, `ritual_propositional`, `observational_scene`）；
     - 除加权 OKLab 质心外，**显式输出 5 大宏观色系占比列**：
       - `share_green_foliage` (`tender_yellow_green` + `vivid_green_emerald`),
       - `share_green_with_plant_qing` (含植物语境 `青` 的绿叶总占比),
       - `share_red_pink_floral` (`pink_peach_rouge` + `red_vermilion_crimson`),
       - `share_yellow_autumn` (`yellow_gold_ochre`),
       - `share_white_snow_frost` (`white_frost_snow`),
       - `share_cyan_dark_ink` (`cyan_blue_indigo` + `purple_violet` + `black_dark_ink`),
       - 以及双模态色度离散度 `bimodal_a_std`（同一时间桶内色词 $a$ 轴标准差，度量“红绿映衬”张力）。
     - 重新导出 200 条随机抽样表 `data/interim/poetry_color_audit_sample_200_v2.csv`，核验非色彩误击率降至 `< 5%`！

---

## 工单 WB-R2-T03：修复日本《袭の色目》跨月穿着区间展开与双层编码表

- **修改/新建脚本**：升级 `scripts/03_cultural_corpora/s02_clean_kasane_irome_palette.py`。
- **关键升级**：
  1. 保留 `cul_kasane_irome_seasonal_palettes_v1.csv` 95 条记录明细，另新增输出**按真实穿着区间展开的月度/节气聚合表** `data/processed/cul_kasane_irome_24st_and_12m_agg_v2.csv`：
     - 若一条袭色目注明穿着区间为 `[m_start, m_end]`（支持跨年区间如 `11..2`），则它在该区间覆盖的所有农历月及对应节气均处于**活跃可穿状态（Active Wearing Set）**，严禁只坍缩到区间中点单节气！
     - 仅标注笼统四季（春/夏/秋/冬、无具体月份）的条目，均匀激活该季对应的 3 个农历月 / 6 个节气（权重 `1.0` 或敏感性权重 `0.5`，分别出列）。
  2. 在聚合表中分别统计**表层（Omote）、里层（Ura）与组合层**的功能指标：
     - `share_green_layer`（表或里含绿叶色系 `萌黄/青/緑/柳/若草/松葉/木賊` 的活跃袭色目占比），
     - `share_red_pink_layer`（含紅/梅/桜/桃/蘇芳/茜），
     - `share_yellow_autumn_layer`（含黄/朽葉/山吹/女郎花/櫨/香），
     - `share_white_snow_layer`（含白/雪/氷/卯の花），
     - `mean_pair_contrast_de`（表里双层 OKLab $\Delta E$ 均值，直接检验冬季自然低熵期表里高反差审美补偿！）。

---

## 工单 WB-R2-T04：升级竞争模型对决与唐宋南迁检验（消除原点偏移 + 公平自由度 AIC/BIC）

- **修改/新建脚本**：`scripts/04_modeling_and_stats/s01_fit_competing_models_and_permtest.py` 与 `s02_test_tang_song_biome_shift.py`（输出至 `results/phase1_r2/tables/`）。
- **核心统计规范（详见 `docs/04_round1_forensic_audit_and_round2_redesign.md` 第三节）**：
  1. **严禁未中心化裸欧氏距离**：所有连续指标与轨迹比较一律先做**样本量加权标准化（Weighted Z-score / Procrustes 中心化缩放）**，权重 $w_t = \log(1 + n_t)$，且对 24 节气轴剔除 `n < 5` 的极稀疏桶；同时**将 12 农历月（12/12 满桶高信噪比）与 24 节气（诗题补全后高覆盖桶）并列作为双主检验尺度**！
  2. **公平参数个数的竞争模型对决（$M_0, M_1, M_2, M_3$）**：
     - **任务 A（核心色系动力学对决）**：
       - 检验**绿色通道** $q_t^{\text{green}}$：$M_1$（静态绿度 $G_t$，2 参数：截距+斜率）vs $M_2$（返青速率 $V_t^{+} = \max(0, \Delta G_t)$ 或含导数项，对比单预测元 2 参数 `k=2` 公平对决：`Static G_t` vs `Velocity +dG/dt` vs `Pos-Surprise`！）vs $M_3$（生长季导数 + 冬季指示项）；
       - 检验**秋黄通道** $q_t^{\text{yellow}}$：$M_1$（静态退绿度 $-G_t$，`k=2`）vs $M_2$（衰老速率 $V_t^{-} = \max(0, -\Delta G_t)$，`k=2`！严格同参数量直接比 $R^2$、$\Delta\text{AIC}$ 与环状相位旋转置换 $p_{\text{perm}}$，10,000 次置换！）；
       - 检验**全调色板多通道联合似然（Multivariate / Compositional Fit）**：用自然静态特征向量 $\mathbf{x}_t^{(1)} = (G_t, Y_t)$（$M_1$）vs 自然物候导数特征向量 $\mathbf{x}_t^{(2)} = (V_t^{+}, V_t^{-})$（$M_2$，参数维数与 $M_1$ **完全相等**！）vs 含冬季低熵门控补偿 $\mathbf{x}_t^{(3)} = (V_t^{+}, V_t^{-}, \mathbb{I}_{H_t < \tau_H})$（$M_3$）预测文化五维色系分布 $\mathbf{q}_t$（清点总对数似然、$\Delta\text{AIC}$、$\Delta\text{BIC}$、留一交叉验证 `LOO-R²` 及环状旋转置换 $p$ 值）！
     - **任务 B（生物地理特异性矩阵 Cross-Region Specificity Matrix）**：计算唐诗（黄河）、宋诗（江南）、袭色目（京都）分别与**四大自然研究区（黄河、江南、京都、西欧）+ 北美同纬度落叶林 PhenoCam** 的 $M_1$ 与 $M_2$ 拟合矩阵——验证本文化与本生境物候导数的匹配度显著高于异域海洋性气候（西欧）！
     - **任务 C（冬季反相暖白/高对比补偿检验 $M_3$）**：
       1. 检验唐宋诗冬季（农历 10–12 月 / `ST19–ST24`）`share_white_snow_frost + share_red_pink_floral` 相对静态绿度崩塌的反相跃升；
       2. 检验日本《袭の色目》表里对比度 `mean_pair_contrast_de` 与京都自然绿度 $G_t$ / 空间色度熵 $H_t$ 的负相关性及环状置换 $p$ 值。
     - **任务 D（唐宋南迁双机制解耦升级检验）**：
       - 在 5 维色系季节轮廓向量（春季返青相位、夏秋绿黄比、九月秋黄尖峰度、冬季青绿留存率）上，拟合宋代**江南实景写景诗**（`observational_scene`）与**节气/岁时命题诗**（`ritual_propositional`）对黄河基线与江南生态特征的凸组合权重 $\hat{\alpha}_{\text{obs}}$ vs $\hat{\alpha}_{\text{ritual}}$（配 Bootstrap 95% CI 与置换检验）。

---

## 工单 WB-R2-T05：生成 Round 2 四张顶刊级主图与第二轮审计报告

- **输出目录**：`results/phase1_r2/figures/`（300 DPI PNG + 矢量 PDF）与 `results/phase1_r2/diagnostics/qa_p1_r2_audit_report.md`：
  1. `fig_p1_r2_01_static_mean_vs_derivative_surprise.{png,pdf}`：同图对比四大研究区修复后的 24/24 完整 MODIS 轨迹——左：未中心化 OKLab 中缩在第二象限的“均值泥潭” vs 正增量惊奇轨迹；右：**核心发现面板**——诗歌春绿锁相返青正导数 $+dG/dt$（超前静态绿度峰值 2 个月）、诗歌秋黄锁相退绿负导数 $-dG/dt$（静态枯褐度完全失效），配 MODIS 与 PhenoCam 双平台波形叠合！
  2. `fig_p1_r2_02_competing_models_and_biogeographic_matrix.{png,pdf}`：左：同自由度下 $M_0, M_1, M_2, M_3$ 的 $\Delta\text{AIC}$、AIC 权重与 `LOO-R²` 森林图/柱状图（标注 10,000 次相位旋转置换 $p$ 值）；右：**文化 × 生物地理区交叉匹配热力图**（展示黄河 > 江南 > 京都 $\gg$ 西欧的物候特异性）。
  3. `fig_p1_r2_03_winter_compensation_poetry_and_kasane.{png,pdf}`：双文明冬季反相补偿图——上：京都 MODIS 绿度/色度熵季节曲线 vs 平安朝《袭の色目》含绿层占比（同相 $r \approx +0.83$）与表里对比度 $\Delta E$ / 瑞雪红梅层（反相负相关）；下：唐宋诗生长季（绿/黄导数驱动）向隆冬（雪白+红梅高反差跃升）的相变切换。
  4. `fig_p1_r2_04_tang_song_southward_shift_v2.{png,pdf}`：补齐诗题锚点与南北分层后的唐（关中—洛阳）vs 宋（江南写景 vs 岁时命题）季节色彩指纹偏移与 $\hat{\alpha}$ 区间估计图。
- **更新 `tasks/STATUS_BOARD.md`**：填写 Round 2 工单表与 `v1 -> v2` 关键指标对比！
