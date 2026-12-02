# 目录结构、文件命名与数据规范（FILE CONVENTIONS）

本规范适用于 `seasonal-chromatic-aesthetics/` 下所有人工与自动化 Agent（WorkBuddy / Cursor）产出物，确保双端无缝对接与脚本零路径冲突。

---

## 1. 标准目录树

```text
seasonal-chromatic-aesthetics/
├── README.md
├── FILE_CONVENTIONS.md
├── requirements.txt
├── configs/
│   ├── study_regions_and_solar_terms.json   # 研究区地理框、自然覆被掩膜代码、24节气太阳黄经表
│   ├── chinese_color_lexicon_seed.json      # 古诗词实景色词映射表 + 隐喻词黑名单 + 节气/月份时间锚点词
│   ├── chinese_historical_geo_anchors.json  # 唐宋诗词南北核心区（关洛黄河 vs 太湖江南）历史地名锚点表
│   ├── jp_traditional_dye_hex_map.json      # 日本平安朝《袭の色目》传统染织色名标准 HEX 映射表
│   └── data_schemas.json                    # 所有标准输出表的字段 Schema 定义
├── docs/
│   ├── 01_novelty_and_literature_audit.md
│   ├── 02_theoretical_framework_and_models.md
│   └── 03_phase1_roadmap_and_milestones.md
├── tasks/
│   ├── WORKBUDDY_PHASE1_TASKS.md            # WorkBuddy 分步执行指令书
│   └── STATUS_BOARD.md                      # 任务状态、样本统计与 QA 质检回填表
├── scripts/
│   ├── 00_utils/                            # 通用工具（sRGB/XYZ/OKLab/CIELAB转换、黄经计算、圆形统计）
│   ├── 01_remote_sensing/                   # GEE / Planetary Computer / MODIS MCD43A4 采样脚本
│   ├── 02_phenocam/                         # PhenoCam v3.0 地面平视色度序列检索与校准脚本
│   ├── 03_cultural_corpora/                 # 唐宋诗词、日本《袭の色目》、传统节气色卡清洗脚本
│   └── 04_modeling_and_stats/               # 竞争模型拟合、置换检验与 Phase 1 四张核心图绘制脚本
├── data/
│   ├── raw/                                 # 原始下载缓存（大体量文件被 .gitignore 忽略，仅提交 *_manifest.json）
│   ├── interim/                             # 中间调试表（仅提交 *_sample.csv 或 *_summary.json）
│   └── processed/                           # 标准化干净宽表（全部纳入 Git 追踪，单文件须 < 10 MB）
└── results/
    ├── phase1_mvp/
    │   ├── tables/                          # 统计检验结果表 (.csv / .json)
    │   ├── figures/                         # 诊断图表（同时输出 300 DPI .png 与矢量 .pdf）
    │   └── diagnostics/                     # 数据质量审计报告 (.md / .json)
    └── manuscript_figs/                     # 正刊定稿图目录（Phase 2 启用）
```

---

## 2. 文件命名铁律

1. **统一字符集**：所有脚本、数据表、图片、日志文件名仅允许使用**小写英文字母、数字与下划线**（`snake_case`），严禁出现空格、中文、括号或特殊符号。
2. **脚本命名规则**：`scripts/<模块目录>/s<两位序号>_<动词>_<对象>.py`
   - 示例：
     - `scripts/00_utils/s01_color_space_transforms.py`
     - `scripts/01_remote_sensing/s01_fetch_modis_mcd43a4_solar_terms.py`
     - `scripts/02_phenocam/s01_extract_phenocam_chromatic_series.py`
     - `scripts/03_cultural_corpora/s01_parse_tang_song_seasonal_colors.py`
     - `scripts/03_cultural_corpora/s02_clean_kasane_irome_palette.py`
     - `scripts/04_modeling_and_stats/s01_test_mean_vs_surprise_models.py`
3. **标准化数据表命名规则（`data/processed/`）**：`<domain>_<source>_<granularity>_v<version>.csv`
   - 必须产出的 Phase 1 核心表文件名（固定死，便于下游模型脚本直接读取）：
     - `env_modis_mcd43a4_24st_by_region_v1.csv`：各研究区 × 24节气遥感地表色度统计表（均值、分位数、色度协方差、相邻节气 KL 散度与色差导数）。
     - `env_phenocam_24st_calibration_v1.csv`：地面物候相机 24 节气平视色度序列校准表。
     - `cul_tang_song_poetry_seasonal_colors_v1.csv`：唐宋诗词（分朝代、分南北区域、去隐喻后）节气/月份实景色彩分布表。
     - `cul_kasane_irome_seasonal_palettes_v1.csv`：日本平安朝《袭の色目》表里双色 OKLab/CIELAB 标准时令表。
     - `cul_cn_384_traditional_24st_bench_v1.csv`：中国传统 24 节气 / 72 候文献整理色卡基准表（仅作对比参考组，不作主模型唯一真值）。
4. **Phase 1 结果文件命名规则（`results/phase1_mvp/`）**：
   - 图表：`fig_p1_01_mean_vs_surprise_trajectory.png`（同名配套 `.pdf`）
   - 图表：`fig_p1_02_cultural_model_comparison_fit.png`
   - 图表：`fig_p1_03_winter_antiphase_compensation.png`
   - 图表：`fig_p1_04_tang_song_biome_shift_experiment.png`
   - 统计表：`stat_p1_competing_models_aic_bic.csv`
   - 统计表：`stat_p1_permutation_pvalues_summary.json`
   - 质检报告：`qa_p1_data_audit_report.md`

---

## 3. 物理与色彩计算统一基准（严禁混用！）

为保证遥感物理反射率与人文色彩数据在同一感知空间严格可比，所有脚本必须遵守以下统一转换链路：

1. **照明体与观察者基准**：统一采用 **CIE Standard Illuminant D65**，2° 标准观察者。
2. **MODIS NBAR 地表反射率转感知色彩**：
   - 输入波段：`MODIS/061/MCD43A4` 的 `Nadir_Reflectance_Band1` (Red, 620–670 nm), `Band4` (Green, 545–565 nm), `Band3` (Blue, 459–479 nm)，比例因子 `0.0001`。
   - **重要物理注意**：地表双向反射率（Surface Reflectance $\rho \in [0, 1]$）是线性辐射物理量，**绝不是经过 Gamma 压缩的 sRGB**！转换时必须先将窄波段反射率通过经验光谱转换矩阵（或直接作为线性 RGB 近似并做灵敏度检验）映射到线性 CIE XYZ（D65），再转入 **OKLab $(L, a, b)$ / OKLCh $(L, C, h^\circ)$** 与 **CIELAB $(L^*, a^*, b^*)$**；**严禁对线性反射率直接套用默认输入为 Gamma-sRGB 的 `skimage.color.rgb2lab` 而不做线性声明**！同时必须保留一份经标准真彩亮度归一化的对照序列以检验算法稳健性。
3. **主色彩分析空间**：
   - 主模型统一使用 **OKLab**（Björn Ottosson, 2020）及其极坐标 **OKLCh**（$L \in [0,1]$, 色度 $C = \sqrt{a^2+b^2}$, 色相角 $h \in [0^\circ, 360^\circ)$），因其在蓝色与高饱和区解决了 CIELAB 的色相扭曲（hue non-linearity）问题。
   - 同步输出 **CIELAB ($\Delta E_{00}$)** 作为稳健性复核列（迎合传统视觉与色彩科学审稿人习惯）。
4. **时间对齐基准（太阳视黄经 $\lambda_\odot$）**：
   - 严禁按固定公历日期粗糙切分！24 节气严格按太阳视黄经 $\lambda_\odot \in [0^\circ, 360^\circ)$ 每 $15^\circ$ 一候段切分（春分 $\lambda_\odot = 0^\circ$，立春 $\lambda_\odot = 315^\circ$）。为了符合东亚传统时序展示习惯，`solar_term_index` 从 `1`（立春，$315^\circ$–$330^\circ$）编码至 `24`（大寒，$300^\circ$–$315^\circ$）。
5. **随机种子与可复现性**：
   - 所有 Bootstrap、Monte Carlo 相位旋转置换检验（Circular Phase-Shift Permutation Test）固定全局随机种子 `SEED = 20261202`，置换次数 `N_PERM = 10000`。
