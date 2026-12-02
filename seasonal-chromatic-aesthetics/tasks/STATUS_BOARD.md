# Phase 1 任务执行与质量审计状态看板（STATUS BOARD）

> **使用说明**：WorkBuddy 每执行完一个工单（`WB-T01` – `WB-T06`），请直接更新下表对应行的状态、实际采用的数据通道、核心样本量统计及 QA 断言结果，并随代码与 `data/processed/`、`results/phase1_mvp/` 一并提交至 Git。

---

## 1. 工单进度总表

| 工单 ID | 任务模块 | 当前状态 | 实际采用数据源/API通道 | 关键样本量 / 覆盖度指标 | QA 自检断言通过 | 最近更新者 & 时间 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **WB-T01** | 色彩物理转换底座与黄经/环状统计工具库 | `DONE` | 本地实现；colour-science 0.4.7 官方矩阵对齐 + ephem 4.2.1 太阳视黄经 | 3 个工具脚本；色彩双通道自检 4 例 max err 5.17e-07 (<1e-5)；2024–2026 共 15 个二分二至/立春时刻 BJT 日期与紫金山天文台历书逐一一致，max residual 1.48e-11°；环状置换自检 4 项全过 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T02** | MODIS MCD43A4 四大研究区 24 节气色度采样 | `DONE` | 通道 A：Microsoft Planetary Computer STAC `modis-43A4-061` COG（192 景计划 / 190 成功）+ `esa-worldcover` 静态掩膜；通道 B ORNL DAAC 返回 503/400 不可用、通道 C GEE 无凭据跳过（均记入 manifest） | 576 行标准表，524/576 组有数据，13,630,320 有效像元；京都/江南/欧洲各 144/144，黄河 92/144（8 个节气 COG QA 后无有效像元，如实留空未填充）；WorldCover 掩膜 9/9 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T03** | PhenoCam v3.0 地面平视色度序列星-地校准 | `DONE` | PhenoCam v3.0 公开 API（1095 站点 / 1657 ROI 元数据落盘）+ 官方 `*_1day.csv` 真实下载 50/50 | 72 行（3 组 × 24 节气全填充），151,377 条日观测，站点数东亚 8 / 欧洲 4 / 北美 17；`mean_gcc` 0.326637–0.401999；东亚仅 14 个 AG/GR ROI（无森林站），已标注为探索性对照 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T04** | 《全唐诗》《全宋诗》检索、防泄露清洗与南北分层 | `DONE` | `chinese-poetry/chinese-poetry` master tarball（94,919,439 B，gzip 校验通过，SHA256 94bb88ee…）；唐诗 58 文件 + 宋诗 255 文件（均在 `全唐诗/`，已排除 `error/` 重复）；仓库自带 `authors.tang/song.json`（3675/8934 条）；OpenQTS 未采用，已如实记录 | 唐诗 57,607 首 / 宋诗 254,248 首；1,375,569 联，14,701 联时间锚定，254 联跨季排除，2,003 联命中色词，1,788 联过物候门控；864 行标准表（558 行有数据）+ 200 行审计抽样；QA-04 `leaked_count=0`；Step B2 审计驱动屏蔽「踏青/牡丹」等非色彩复合名词 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T05** | 日本《袭の色目》双色表与中国传统色参考表清洗 | `DONE` | LinkData `rdf1s7188i`（8 行元数据 + 95 条真实记录）+ `daodaolee/china-color/src/global/color.json`（24 组 × 16 = 384 色） | 袭色目 95 行（4 条可审计派生规则：50:50 线性织色混合 / 薄 / 黒味 / 濃淡；0 个未解析色名），`pair_contrast_oklab_de` 0–0.662885；传统色 384 行，5 个繁体节气名已映射 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T06** | 四大竞争模型对决、唐宋南迁检验与四张生死图 | `DONE` | 本地 5 张 `data/processed/` 标准表联合建模；`scripts/04_modeling_and_stats/` 三脚本 | 32 行 AIC/BIC + 436 行模型预测 + 64 次 `N_PERM=10000` 置换检验；4 张诊断图（PNG 300 DPI + PDF）+ QA 报告 9,226 B；Chow F=0.2564 (p=0.7788)；τ_H=0.831；α_ritual=1.0 [0,1] / α_obs=0.0 [0,0.535]；**Go/No-Go 未达成（如实报告）** | `[x]` | WorkBuddy (2026-12-02) |

---

## 2. 关键科学质检门禁清单（WorkBuddy 运行后逐项勾选并填数）

- [x] **QA-01 线性反射率防 Gamma 误用检查**：通过。MODIS 走线性反射率通道（严禁去 Gamma，WB-T01 双通道自检与 colour-science 0.4.7 最大误差 `5.17e-07`），PhenoCam 相机 DN 走 sRGB 逆 EOTF 通道。黄河区 `strict_natural/2001_2025` 有数据 16 节气：`mean_oklab_L = 0.372438–0.451918`, `a = −0.021088–0.005968`, `b = 0.022617–0.032669`；**夏至 ST10 等 8 个节气真实缺失（COG QA 后无有效像元），未插值未填充**。
- [x] **QA-02 城市与水体污染排除检查**：通过。`esa-worldcover` 掩膜 9/9，`strict_natural` 仅保留类 `10,20,30,90`（剔除城市 50 / 水体 80）。各区有效采样像素：`YR=1,048,424`, `JN=1,175,286`, `KY=331,479`, `EU=280,267`（`2001_2025` 期）；全表合计 `13,630,320`。
- [x] **QA-03 星-地视角一致性检查**：最佳配对 `r_circ = 0.7744`（东亚 PhenoCam 组 × 江南 MODIS 均值色相角），达到 `> 0.75` 目标。**限定说明**：PhenoCam 东亚仅 8 站点且为 `AG/GR` 农田草地（无 DB/EB 森林站），该组属探索性对照，不作为主结论支撑；其余配对见 `data/interim/phenocam_modis_hue_corr.json`（12 组）。
- [x] **QA-04 节气字面同义反复零泄露检查**：通过。`leaked_count == 0`。管线为 Step A（24 节气/节日名 + RULE 1 惯用语「白露/黄梅/青天」等 → `[TIME_MASK]`）→ Step B（隐喻黑名单 → `[META_MASK]`）→ Step B2（审计驱动的「踏青/牡丹」等非色彩复合名词 → `[NOUN_MASK]`），自检含 6 条针对性样例。
- [x] **QA-05 古诗词实景提取抽样复核**：已生成 `data/interim/poetry_color_audit_sample_200.csv`（200 行）。唐诗总命中联 `N_Tang = 456`，宋诗总命中联 `N_Song = 1,547`，带明确南北地理锚点命中联 `N_Geo = 331`；跨双区域锚点诗 `1,258` 首已排除出区域子集；跨季节对比联 `254` 联已排除。
- [x] **QA-06 核心假说首轮信号速报（已填，触发 Cursor 审查迭代）**：
  - 黄河区自然均值色度全年动态范围 $\Delta C_{\text{mean}} = 0.015769$ vs 惊奇质心色度动态范围 $\Delta C_{\text{surprise}} = 0.047400$（惊奇轨迹约为均值的 3.0 倍，「均值泥潭」形态成立）。
  - 预测唐诗时令色相：$M_1$（均值）环状相关 $r = -0.4231$ ($p_{\text{perm}} = 0.8606$) vs $M_2$（色度惊奇）$r = -0.4947$ ($p_{\text{perm}} = 0.9193$) —— **两者均为负且远不显著**。
  - 预测日本《袭の色目》：$M_1$ 误差 $\text{RMSE} = 0.063874$ vs $M_2$ 误差 $\text{RMSE} = 0.067868$ ($p_{\text{perm}} = 0.7366$)，M1 略优。
  - 宋代江南写景诗生态适应权重 $\hat{\alpha}_{\text{obs}} = 0.000$ (95% CI: `[0.000, 0.535]`)；节气命题诗 $\hat{\alpha}_{\text{ritual}} = 1.000$ (CI `[0.000, 1.000]`，与理论预期方向相反且完全不确定)。
  - **Go / No-Go：未达成**。仅宋诗·江南出现 M2/M3 弱信号（$p \approx 0.032\text{–}0.037$，AICw $M_2 = 0.625 > M_1 = 0.375$）；唐诗·黄河与袭色目·京都均由 M1 占优。Chow `F=0.2564, p=0.7788` 无冬季斜率跳变。详见 `results/phase1_mvp/diagnostics/qa_p1_data_audit_report.md`。

---

## 3. 执行日志与异常备忘（Execution Log & Blockers）

- `2026-12-02`：初始化 Phase 1 目录结构、Schema 契约、防泄露词表与六大自动化工单。等待 WorkBuddy 接入执行。
- `2026-12-02`：WB-T01 完成。`s01` 双通道色彩转换（线性反射率严禁 gamma）与 colour-science 0.4.7 官方值最大误差 5.17e-07；`s02` 采用 `ephem.Equatorial → Ecliptic` of-date 口径（修正了直接用 `Ecliptic(ra,dec)` 会返回赤经、2 月偏差 2.5° 的坑），15 个节气时刻 BJT 日期全部命中历书；`s03` 环状相位旋转置换检验 SEED=20261202 自检通过。执行环境改为本地 ZIP 骨架（GitHub 私有库授权不可用），按用户要求暂不 commit & push。
- `2026-12-02`：WB-T02 完成。通道 A Planetary Computer STAC `modis-43A4-061` 拉到 190/192 景真实 COG + 9/9 WorldCover 掩膜。初版因单点 `transform` 定位与 `qa==0` 过严导致京都全 0，改用 `transform_bounds`/`from_bounds` + `qa<=1` + 按 subzone 真实 shape 对齐掩膜后，京都 `0 → 144/144`，总有效像元 `689,896 → 13,630,320`。通道 B ORNL DAAC 503/400 不可用、通道 C GEE 无凭据，均记入 manifest。黄河区 8 个节气真实缺失，未填充。
- `2026-12-02`：WB-T03 完成。PhenoCam v3.0 公开 API 元数据 1095 站点 / 1657 ROI 落盘，官方 `*_1day.csv` 50/50 下载成功，151,377 条日观测 → 72 行标准表。东亚组仅 14 个 `AG/GR` ROI / 8 站点（无森林站），已标注为探索性对照。相机 DN 按 gamma-encoded sRGB 做逆 EOTF 后入 OKLab（与 MODIS 线性反射率通道严格区分）。与 MODIS 的 12 组环状相关写入 `data/interim/phenocam_modis_hue_corr.json`。
- `2026-12-02`：WB-T05 完成。LinkData 95 条袭色目 → 95 行（4 条可审计派生规则：50:50 线性织色混合 / 薄 / 黒味 / 濃淡，0 未解析色名）；`daodaolee/china-color` 384 色 → 384 行，5 个繁体节气名（驚蟄/穀雨/小滿/芒種/處暑）已映射。丝绸叠穿 `0.65 表 + 0.35 里` 在**线性光**空间混合。
- `2026-12-02`：WB-T04 完成。语料包 94,919,439 B 经 codeload 下载 32 分钟（gzip 校验通过）；唐 57,607 / 宋 254,248 首，1,375,569 联。首轮抽查发现「牡**丹**」的丹、「**踏青**」的青被误计为色彩词，遂新增 Step B2 非色彩复合名词屏蔽 + RULE 1「黄梅」等补充，复跑剔除 68 联 / 334 色词，QA-04 零泄露。输出 864 行标准表 + 200 行审计抽样。
- `2026-12-02`：WB-T06 完成。三脚本产出 32 行 AIC/BIC、436 行模型预测、64 次 `N_PERM=10000` 置换检验、4 张诊断图（PNG 300 DPI + PDF）与 9,226 B QA 报告。**Go/No-Go 未达成并如实报告**：仅宋诗·江南有 M2/M3 弱信号；唐诗·黄河与袭色目·京都 M1 占优且 `r_circ` 为负；Chow `p=0.7788` 无冬季斜率跳变；`alpha` 分层与理论预期方向相反。QA 报告列出 4 条可解释因素供 Cursor 第二轮审计。
- `2026-12-02`：六个工单全部本地执行完毕（`WB-T01`–`WB-T06` 均为 `DONE`）。按用户要求**未执行 commit & push**；`data/raw/` 大文件（语料包 91 MB、MODIS 窗口缓存、PhenoCam 1day CSV）留在本地且被 `.gitignore` 忽略。用户晚点用别的工具提交 GitHub。两把 PAT 因 fine-grained token 无 repository access / repository permissions 不可用，本地临时令牌文件已删除，建议撤销对话中出现过的令牌。
