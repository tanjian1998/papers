# 理论框架、感知色度空间与四大竞争数学模型

**项目代号**：P01-SCA  
**文档定位**：指导 `scripts/00_utils/` 与 `scripts/04_modeling_and_stats/` 的核心数学规范

---

## 一、统一时空与感知色度表征

### 1.1 天文时间坐标：太阳视黄经离散化
以地球公转轨道的太阳视黄经 $\lambda_\odot \in [0^\circ, 360^\circ)$ 为跨文明、跨年代绝对时间标尺，每 $\Delta \lambda = 15^\circ$ 定义一个节气时间窗 $t \in \{1, 2, \dots, 24\}$（其中 $t=1$ 为立春 $[315^\circ, 330^\circ)$，$t=4$ 为春分 $[0^\circ, 15^\circ)$，依此类推，首尾满足模 24 周期边界条件 $t \equiv t \pmod{24}$）。

### 1.2 感知均匀色彩空间：OKLab / OKLCh
对于研究区 $r$ 在节气窗 $t$ 内经自然植被掩膜与去云质量控制后的有效地面观测像元（或地面相机 ROI 帧）集合 $i \in \Omega_{r,t}$，将其线性地表反射率三波段 $(\rho_{R,i}, \rho_{G,i}, \rho_{B,i})$ 在 D65 标准照明体下映射至 CIE XYZ，继而转换至感知均匀空间 **OKLab**：
$$\mathbf{x}_i = (L_i, a_i, b_i)^\top \in \mathbb{R}^3$$
其中 $L_i$ 为感知明度，$(a_i, b_i)$ 为红-绿与黄-蓝对立色度平面坐标；极坐标色度（Chroma）与色相角（Hue）定义为：
$$C_i = \sqrt{a_i^2 + b_i^2}, \qquad h_i = \operatorname{atan2}(b_i, a_i) \bmod 360^\circ$$

在色度平面 $(a, b)$ 上，采用核密度估计（KDE）或规则二维网格离散化，得到研究区 $r$ 在节气 $t$ 的**自然环境色度概率分布**：
$$P_{r,t}(a, b), \qquad \iint P_{r,t}(a, b)\,da\,db = 1$$
其景观色度香农熵（Chromatic Entropy）定义为：
$$H(P_{r,t}) = -\sum_{u,v} P_{r,t}(a_u, b_v) \log_2 P_{r,t}(a_u, b_v)$$

---

## 二、解释文化时令色彩起源的四大竞争模型

设某一文化语料体系 $k$（唐诗、宋诗、日本《袭の色目》、欧洲季节画）在节气（或月份）$t$ 观测到的文化色度分布为 $Q_{k,t}(a, b)$，其经验色度质心为 $\boldsymbol{\mu}^{\text{cul}}_{k,t} = (\bar{a}^{\text{cul}}_{k,t}, \bar{b}^{\text{cul}}_{k,t})^\top$。我们构建四个可严格比较 AIC / BIC / 留一交叉验证对数似然的生成模型：

### 模型 $M_1$：自然均值镜像假说（Environmental Mean Mirror Hypothesis）
假设人类时令审美直接反映当期自然景观的平均色彩统计量：
$$\hat{\boldsymbol{\mu}}^{(M_1)}_{r,t} = \mathbb{E}_{(a,b) \sim P_{r,t}} \begin{bmatrix} a \\ b \end{bmatrix}$$
概率分布形式：$Q^{(M_1)}_{r,t}(a, b) = P_{r,t}(a, b)$。
- **理论预期（待证伪）**：由于土壤、树干与常绿/落叶冠层背景占绝对面积优势，$\hat{\boldsymbol{\mu}}^{(M_1)}_{r,t}$ 的色度模长 $\|\hat{\boldsymbol{\mu}}^{(M_1)}_{r,t}\|$ 全年极小，且色相局限在窄幅黄褐—暗绿区间，预计对文化色彩的解释力很弱且严重低估色相旋转幅度与饱和度。

### 模型 $M_2$：贝叶斯色度惊奇与尾部显著性假说（Bayesian Chromatic Surprise Hypothesis）——【核心主模型】
基于视觉注意力的预测编码理论（Itti & Baldi, 2009），人类观察者以相邻前一节气（或前三候滑动窗口）的自然色度分布 $P^{\text{prior}}_{r,t} = (1-\epsilon) P_{r, t-1} + \epsilon P_{r,\text{annual}}$ 作为背景先验预期。在节气 $t$ 新涌现的色度单元 $(a, b)$ 所携带的**逐点时序惊奇度（Pointwise Temporal Surprise）**定义为对数似然比：
$$S_{r,t}(a, b) = \max\left(0,\; \log_2 \frac{P_{r,t}(a, b)}{P^{\text{prior}}_{r,t}(a, b)}\right)$$
整个景观在节气 $t$ 的总体物候色彩剧变程度由 **Kullback–Leibler 散度**度量：
$$D_{\text{KL}}\!\left(P_{r,t} \,\|\, P^{\text{prior}}_{r,t}\right) = \sum_{u,v} P_{r,t}(a_u, b_v) \log_2 \frac{P_{r,t}(a_u, b_v)}{P^{\text{prior}}_{r,t}(a_u, b_v)}$$
文化编码分布按生态惊奇度与感知色度显著性进行指数族重加权（Boltzmann / Softmax Salience Selection）：
$$Q^{(M_2)}_{r,t}(a, b; \beta_S, \beta_C) \propto P_{r,t}(a, b) \cdot \exp\!\Big(\beta_S \, S_{r,t}(a, b) + \beta_C \, C(a, b)\Big)$$
经验简化指标（无参数验证版）：直接提取每个节气内逐点惊奇值 $S_{r,t}(a,b)$ 排名前 $q\%$（$q \in \{1\%, 5\%, 10\%\}$）像元的色度质心 $\boldsymbol{\mu}^{\text{surprise}}_{r,t}$，检验其与文化色度质心 $\boldsymbol{\mu}^{\text{cul}}_{k,t}$ 的环状相关性与欧氏误差是否显著优于 $\hat{\boldsymbol{\mu}}^{(M_1)}_{r,t}$。

### 模型 $M_3$：熵控机制切换模型（Entropy-Gated Regime-Switching: Surprise + Winter Compensation）——【终极完整模型】
当冬季（或旱季枯凋期）来临时，自然景观的色度熵 $H(P_{r,t})$ 与平均色度 $\bar{C}_{r,t}$ 跌破感知活跃阈值 $\tau_H$，外部环境失去色度惊奇输入。此时人类审美从“外源物候追踪态”切换至“内源享乐暖色补偿态”（偏好火焰、朱砂、腊梅、金橘等高饱和暖色对抗严寒单调）：
$$Q^{(M_3)}_{r,t}(a, b) = g(H_{r,t}) \cdot Q^{(M_2)}_{r,t}(a, b) + \big(1 - g(H_{r,t})\big) \cdot \Pi_{\text{warm}}(a, b)$$
其中门控函数 $g(H_{r,t}) = \sigma\!\big(\gamma (H_{r,t} - \tau_H)\big)$ 为 Sigmoid 软切换函数，$\Pi_{\text{warm}}(a, b)$ 为集中在暖色象限（$a > 0, b > 0$，高 $C$）的补偿先验（加上降雪事件触发的高明度极白模态）。
- **关键可证伪预测**：自然色度 $\bar{C}_{r,t}$ 与文化色度 $\bar{C}^{\text{cul}}_{k,t}$ 在生长季（ST03–ST18）呈显著正相关，而在休眠季（ST19–ST02）转为负相关或解耦上翘（呈现标志性的“V 型反相分叉”）。

### 模型 $M_4$：纯文化哲学先验假说（Five-Elements Symbolic Prior Null/Competitor）
不依赖任何遥感输入，仅按中国传统阴阳五行五色礼制固定映射：
- 春（ST01–ST06）$\to$ 青；夏（ST07–ST12）$\to$ 赤；季夏土旺 $\to$ 黄；秋（ST13–ST18）$\to$ 白；冬（ST19–ST24）$\to$ 黑（玄）。
通过方差分解（Variance Partitioning / Partial $R^2$），定量测算真实历史语料（如唐宋诗与袭色目）中究竟有多少比例归因于**地球物理物候惊奇（$M_2/M_3$）**，多少比例归因于**纯粹礼制哲学教条（$M_4$）**。（直觉预判：真实诗歌审美强烈违背“秋白冬黑”的教条——秋天实景大量出现霜叶红与菊金黄，冬天出现梅红与瑞雪白，从而在统计上碾压纯符号决定论 $M_4$！）

---

## 三、“唐（黄河）→ 宋（江南）”南迁自然实验计量设计

为实现准因果识别，定义两个核心自然生物地理区的遥感惊奇轨迹：
- $\boldsymbol{\Theta}_{\text{YR}}(t)$：黄河核心区（`cn_yellow_river_core`）的 24 节气色度惊奇轨迹；
- $\boldsymbol{\Theta}_{\text{JN}}(t)$：江南核心区（`cn_jiangnan_core`）的 24 节气色度惊奇轨迹。

对于唐代诗歌色度序列 $\mathbf{Y}_{\text{Tang}}(t)$ 与南宋（或宋代江南籍/江南创作）诗歌色度序列 $\mathbf{Y}_{\text{Song-JN}}(t)$，构建凸组合混合回归与跨滞后相关检验：
$$\mathbf{Y}_{\text{Song-JN}}(t) = \alpha \, \mathbf{f}\!\big(\boldsymbol{\Theta}_{\text{JN}}(t)\big) + (1 - \alpha) \, \mathbf{f}\!\big(\boldsymbol{\Theta}_{\text{YR}}(t)\big) + \boldsymbol{\varepsilon}_t, \qquad \alpha \in [0, 1]$$
- $\alpha \to 1$：**完全生态适应（Ecological Plasticity）**——文人审美实时重校准至江南亚热带物候（如春色更早转绿、秋冬季常绿基底更高、梅花物候提前）；
- $\alpha \to 0$：**完全祖源印记（Ancestral Biome Imprint）**——节气文学意象被唐代及先秦黄河历法经典锁死；
- $0 < \alpha < 1$（且可按“明确节气名诗” vs “日常纪行写景诗”分层估计 $\alpha_{\text{ritual}}$ 与 $\alpha_{\text{observational}}$）：预计**日常写景诗 $\alpha_{\text{obs}} \gg$ 节气命题诗 $\alpha_{\text{ritual}}$**——这一分层双解若成立，将成为计算人文与文化演化领域的教科书级发现！
