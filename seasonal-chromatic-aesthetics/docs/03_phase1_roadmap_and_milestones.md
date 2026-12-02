# 第一阶段任务路线图与实施里程碑（Phase 1 MVP Roadmap）

**项目代号**：P01-SCA  
**阶段目标**：在不投入任何商业采购经费的前提下，利用全开源遥感、地面物候网与中/日历史文化结构化数据，跑通核心数据处理管线，产出决定顶刊投稿走向的**“四张生死验证图（4 Make-or-Break Diagnostic Figures）”**与模型显著性检验报告。

---

## 一、四阶段里程碑总览（Milestones M1.1 – M1.4）

| 里程碑编号 | 里程碑名称 | 对应 WorkBuddy 工单 | 核心交付物（Git 必检文件） | 验收判据（Acceptance Gate） |
| :--- | :--- | :--- | :--- | :--- |
| **M1.1** | **色彩物理底座与黄经工具链打通** | `WB-T01` | `scripts/00_utils/s01_color_space_transforms.py` 及单元测试报告 | D65 线性反射率 → XYZ → OKLab/CIELAB 转换零误差；太阳视黄经计算与天文历书节气时刻误差 $< 0.05^\circ$（$< 1.5$ 小时）。 |
| **M1.2** | **星-地双源自然物候色度采样完成** | `WB-T02`, `WB-T03` | `data/processed/env_modis_mcd43a4_24st_by_region_v1.csv`<br>`data/processed/env_phenocam_24st_calibration_v1.csv` | 覆盖 4 大核心自然植被研究区 × 24 节气；去云去城市掩膜生效；成功算出均值色度、空间色度熵及相邻节气 KL 惊奇色度质心；PhenoCam 与 MODIS 绿度/红度季节相位相关系数 $r > 0.75$。 |
| **M1.3** | **中日双文明历史时令色彩清洗入库** | `WB-T04`, `WB-T05` | `data/processed/cul_tang_song_poetry_seasonal_colors_v1.csv`<br>`data/processed/cul_kasane_irome_seasonal_palettes_v1.csv`<br>`data/processed/cul_cn_384_traditional_24st_bench_v1.csv` | 《全唐诗》《全宋诗》完成节气字面自泄露屏蔽 + 隐喻词黑名单剔除 + 物候锚点共现过滤；随机抽样 100 句人工/规则复核实景色彩准确率 $\ge 90\%$；日本《袭の色目》95+ 组表里双色完成标准色值与节气映射。 |
| **M1.4** | **四大竞争模型对决与“四张生死图”出炉** | `WB-T06` | `results/phase1_mvp/figures/fig_p1_01..04.*`<br>`results/phase1_mvp/tables/stat_p1_*.csv`<br>`results/phase1_mvp/diagnostics/qa_p1_data_audit_report.md` | 完成 10,000 次环状相位旋转置换检验（Circular Permutation Test），输出模型 AIC/BIC 对比表与全部四张核心验证图，提交 Git 分支进入第一轮学术会诊。 |

---

## 二、决定顶刊成败的“四张生死验证图”规范

WorkBuddy 在完成 `WB-T06` 时，必须严格按以下科学逻辑生成四张诊断图（存放于 `results/phase1_mvp/figures/`）：

### 图 1：`fig_p1_01_mean_vs_surprise_trajectory`（自然界的均值泥潭 vs 惊奇流形）
- **画什么**：在 OKLab $(a, b)$ 对立色平面上，分别绘制黄河核心区、江南核心区、京都盆地周缘山地一年 24 节气的两条闭合轨迹：
  1. **内圈微缩轨迹**：空间平均色 $\hat{\boldsymbol{\mu}}^{(M_1)}_{r,t}$；
  2. **外圈扩张轨迹**：Top 5% 时序惊奇色质心 $\boldsymbol{\mu}^{\text{surprise}}_{r,t}$，节点大小编码节气间 KL 散度 $D_{\text{KL}}(P_t \| P_{t-1})$。
- **我们要验证的视觉冲击力**：直观展示自然界空间均值确实蜷缩在原点附近的灰棕-暗绿小团块里，而时序惊奇轨迹自然展开为一圈饱满、有明显春季嫩绿跃迁与深秋红黄爆发的花瓣状色环。

### 图 2：`fig_p1_02_cultural_model_comparison_fit`（四大竞争模型预测文化色彩的对决）
- **画什么**：
  - 左面板：24 节气（或 12 月份）横轴上，对比唐宋诗词实景色相/色度、日本《袭の色目》双色轨迹，与 $M_1$（均值镜像）、$M_2$（色度惊奇）、$M_3$（熵控切换）、$M_4$（五行教条）的预测曲线。
  - 右面板：四个模型在中、日两套独立文化数据上的对数似然增益 / AIC 权重 / 环状置换检验 $p$ 值柱状对比图。
- **Go / No-Go 判据**：若 $M_2$ 和 $M_3$ 在中、日两个独立文明体系上均以显著优势（置换检验 $p < 0.01$）击败 $M_1$ 与 $M_4$，则核心主命题宣告成立！

### 图 3：`fig_p1_03_winter_antiphase_compensation`（冬季色度坍缩与审美反相补偿效应）
- **画什么**：双轴或相空间分岔图——横轴为 24 节气（以冬至为中心对齐展示 ST13 立秋 → ST06 谷雨），对比**自然景观色度熵 $H(P_{r,t})$ / 自然暖色占比**与**诗词及传统礼俗时令色中的暖色饱和度占比**；附散点图展示生长季斜率为正（追踪自然）、休眠季斜率反转或截距跃升（心理补偿），并叠加《袭の色目》“表色 vs 里色对比度 $\Delta E$”在冬春之交（如“雪の下”：白表红梅里）的峰值。

### 图 4：`fig_p1_04_tang_song_biome_shift_experiment`（唐黄河 vs 宋江南千年南迁自然实验）
- **画什么**：
  - 对比四条季节色度变化曲线：① 黄河遥感物候色度曲线、② 江南遥感物候色度曲线、③ 唐代（长安/洛阳及北方）诗歌时令色彩曲线、④ 宋代（江南核心区）诗歌时令色彩曲线。
  - 绘制跨区域交叉相关矩阵（Cross-Region Alignment Matrix）与混合权重 $\hat{\alpha}$（区分“日常写景诗”与“节气命题诗”）。

---

## 三、双智能体（Cursor × WorkBuddy）迭代闭环协议

1. **第一轮（当前）**：架构落盘至分支 `cursor/solar-terms-chromatic-aesthetics-32d5`。
2. **第二轮（WorkBuddy 执行）**：WorkBuddy 拉取该分支，按 `tasks/WORKBUDDY_PHASE1_TASKS.md` 编写 `scripts/` 代码、拉取公共数据、生成 `data/processed/*.csv` 与 `results/phase1_mvp/*`，更新 `tasks/STATUS_BOARD.md` 并 `git commit & push` 回同一分支（或子分支 PR）。
3. **第三轮（Cursor 审计与精修）**：检查 WorkBuddy 提交的中间统计量、排查辐射转换/分词泄露/自相关检验中的潜在 Bug，根据首轮实证信号强度微调数学模型参数，推进 Phase 2（补入 WikiArt 欧洲风景画跨大陆第三极 + 40 年气候变暖“节气色彩失配速度”延伸图 + 顶刊正文撰写）。
