# WorkBuddy 任务书：按源 CSV 导出投稿数字对照包与需重绘主图（2026-12-04）

> **任务代号**：`P01-SCA · CSV Concordance Pack 2026-12-04`
> **基线分支（只读检出）**：`cursor/solar-terms-chromatic-aesthetics-32d5`（提交 `ada6220471da651679099d96629d8067687266e8`）
> **仓库**：`tanjian1998/papers`
> **交付物**：一个压缩包 `nhb_csv_concordance_pack_20261204.zip`，交回布置任务的人。不要把压缩包或带姓名的稿件推到 `main`，不要合并已有 PR，不要在公开 PR 上评论。

独立核对已经发现：当前投稿正文和补充材料里有多处数字与磁盘上的源 CSV 不一致，其中几处会改变结论。本任务只做**只读核算、完整表导出、按现有脚本重绘受影响的图**。改匿名正文、四位作者附信和投稿系统，由布置任务的人在拿到压缩包后处理。

---

## 0. 铁律

1. **以源 CSV 为准，禁止编造数字。** 每一个导出格子必须写明：CSV 相对路径、行键、列名、原始值、建议投稿舍入值。舍入跟随稿件既有习惯（相关系数、R²、权重等多用三位小数），同时保留原始值。
2. **不要重跑完整分析管线**，除非某个所需数字在现有 CSV 里确实不存在。若必须补算，只写新的一次性脚本，输出到本任务的导出目录，**不得覆盖** `results/` 或 `data/processed/` 里已有 CSV。
3. **不要修改** 已有结果表、已有分析脚本的默认输出路径、以及 `manuscript/submission_nhb/` 里的稿件文件。本任务不是改稿任务。
4. 源数据里**没有 Heian / Kasane 的气候分期列**。Table S4 不要发明这一列。
5. 气候分期 α̂ 若只用了 200 次 bootstrap（主分析是 1,000 次），必须在表注里写明。
6. 不要发送任何邮件，不要投稿，不要把仓库改回更公开。

---

## 1. 源文件（均相对于 `seasonal-chromatic-aesthetics/`）

主要统计表在 `results/phase2_global/tables/`：

- `stat_ext_00_round2_codex_recalibration.csv`
- `stat_ext_01_fdr_and_24st_sensitivity.csv`
- `stat_ext_02_painting_strata_robustness.csv`
- `stat_ext_03_artwork_level_winter_homeostasis.csv`
- `stat_ext_04_climate_epoch_invariance.csv`
- `stat_p2_tang_song_physical_alpha.csv`
- `stat_p2_alpha_profile_likelihood.csv`
- `stat_p2_biogeographic_specificity_matrix.csv`
- `stat_p2_modern_384_palette_genealogy.csv`
- `stat_p2_palette_variance_decomposition.csv`
- `stat_p2_three_civ_model_competition.csv`

以及核对报告用到的处理表，例如：

- `data/processed/env_modis_mcd43a4_24st_by_region_v2.csv`（2001_2025 年均 L̄、C̄）
- `data/processed/cul_cn_384_traditional_24st_bench_v1.csv`（384 色 C̄）
- `data/interim/western_painting_artwork_level_v1.csv`（逐幅熵与对比度）
- 诗歌季节色与 Kasane 相关 processed 表

绘图脚本优先复用已有的 `scripts/05_phase2_global/` 出版图脚本，只用现有 CSV 重出，不要改历史 phase1 结果。

---

## 2. 必须导出的对照（核对报告第 2a、2b 节）

写一份机器可读表 `concordance_2a_2b.csv`（或 `.json`）以及一份给人看的 `concordance_2a_2b.md`。每一行包含：位置（正文/图/SI/附信）、稿件旧值、CSV 真值、来源文件与字段、是否会改变结论（2a 为是，2b 为否）。

### 2a. 会改变结论的（必须全部从 CSV 核实后写出）

1. 冬季整幅对比度 ΔE90–10：稿件写冬 0.414 vs 夏 0.411，+0.82%，CI [-4.9%, +6.9%]，d +0.029，P = 0.302。请按 `stat_ext_03` 给出真值（核对应为冬 0.414 vs 夏 0.444，-6.68%，CI [-12.8%, +0.35%]，d -0.253，Mann–Whitney P = 0.092）。
2. 1860 年前画作对比度：稿件写 P = 0.873（不变）。请给出真值（核对应为 -13.1%，P = 0.038）。
3. 1860 年后、单月子集对比度，以及地面层 ΔE：按 CSV 给出百分比与 P。
4. Table 2 / Fig. 4：Tang_All_obs α̂ 的 95% CI。稿件写 [0.000, 0.255] 并称与 Song_All_obs [0.420, 0.830]「不重叠」。请按 `stat_p2_tang_song_physical_alpha.csv` 给出真值（核对应为 [0.000, 0.710]，与 Song_All_obs 重叠）。
5. Table 2：Song_JN_obs / Song_JN_exact 的 CI，以及 5 行联合 R²w。稿件写 0.159 / 0.409 / 0.471 / 0.553 / 0.388，请给出 CSV 真值。
6. SI Note 2 / Table S2：单月画作（n = 104）的雪和叶。稿件写雪、叶均为 M1 胜（ΔAIC +6.51 与 +1.76）。请给出 CSV 真值（核对应为 M2 胜，ΔAIC -3.41 与 -4.08）。
7. 气候分期：Tang_All_obs α̂ 在 2009–2016 是否为 0.58、其他分期是否为 0.00 / 0.09。把四期全部列出。

### 2b. 结论不变但必须改成 CSV 值的

请全部按 CSV 核实并导出：mean mire 的 L̄ 与 C̄ 区间；384 色 C̄（稿件 0.121，核对应为 0.079）；Fig. 5a 内环 MODIS C̄；诗歌原型彩度；Fig. 1b / 1c 的 r；PhenoCam 预测秋黄 R²w；东亚秋黄在东亚基线上的 R²w 范围（含 Tang_All 例外）；Kasane ΔE vs H_t；诗歌冬季绿/白红比例及相对夏季的百分点；画作逐幅熵（n_winter、均值、CI、d、P、KW）；单月子集熵；SI Table S2 其余被指出的格子；SI Table S3 分层的 n 与均值。

若 CSV 与上述核对预期不一致，以你读到的 CSV 为准，并在报告里醒目写明差异，不要为了迎合核对报告而改数字。

---

## 3. 完整表：Supplementary Table S2、S3、S4

导出三张**完整、逐格等于 CSV** 的表（CSV + Markdown）：

- `table_S2_from_csv.csv` / `.md`：来源以 `stat_ext_02` 为主，含单月子集与核对报告提到的全部分层。
- `table_S3_from_csv.csv` / `.md`：来源以 `stat_ext_03` 为主，包含正确的 n 与均值。
- `table_S4_from_csv.csv` / `.md`：只使用 `stat_ext_04_climate_epoch_invariance.csv` 中有的列。不要 Heian 分期列。建议列包括：MODIS 分期、江南 G_t 与 25 年 r、黄河 V⁻ 与 25 年 r、Song_Exact 春/秋的 w_M2 与 R²w、西画雪 w_M1 与 R²w、Song_ritual α̂、Tang_All_obs α̂、Song_JN_obs α̂、Song_All_obs α̂、冬季常绿差 JN−YR。表注写明 bootstrap 次数。

SI Note 4 的 "r = 0.954–0.998" 请确认是否仍与 S4 一致。

---

## 4. 按 CSV 重绘受影响的图

用现有出版绘图脚本和现有 CSV，重出至少这些图的 350 DPI PNG 与矢量 PDF（若脚本默认 300 DPI，保持脚本默认并在 README 说明）：

- Fig. 1a / 1b / 1c（mean mire、r、C̄）
- Fig. 3c 与 Extended Data Fig. 1（冬季对比度，不得再画成「不变」）
- Fig. 4（α̂ 与 CI，不得再画成「区间不重叠」）
- Fig. 5a（384 色与 MODIS 内环 C̄）
- 任何因 Table S2 / S3 数字改变而需要更新的 SI 图

图放在压缩包的 `figures/` 下，文件名写清对应图号。不要把旧的错误数字画回去。

---

## 5. 压缩包内容与命名

打包为 **`nhb_csv_concordance_pack_20261204.zip`**，建议目录：

```
README.md
SHA256SUMS.txt
concordance_2a_2b.md
concordance_2a_2b.csv
tables/table_S2_from_csv.csv
tables/table_S2_from_csv.md
tables/table_S3_from_csv.csv
tables/table_S3_from_csv.md
tables/table_S4_from_csv.csv
tables/table_S4_from_csv.md
figures/
diagnostics/qa_csv_concordance_20261204.md
```

`README.md` 用几段话写清：用了哪条 git 提交、有没有补算、哪些图重画了、与核对预期不一致的条目。`qa_csv_concordance_20261204.md` 列出上述 2a/2b 每一项是通过还是仍缺。

不要把 `data/raw/` 大文件、博物馆缓存或带作者姓名的投稿 Word/PDF 打进包。

完成后把这一个压缩包交回布置任务的人即可。
