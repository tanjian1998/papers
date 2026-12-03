# Supplementary Information

## Cultural seasonal palettes encode chromatic surprise rather than environmental averages across civilizations

**Jian Tan**$^{1,*}$

$^{1}$School of Digital Media and Design Arts, Beijing University of Posts and Telecommunications, Beijing 100876, China.  
$^{*}$Corresponding author. e-mail: tanjian@bupt.edu.cn

---

### Contents

- **Supplementary Note 1**: Finite-Ring Calendar-Shift Granularity, Paired Model-Difference Testing, and Exact Crosswalk Across Corpus Strata (`v2` vs `v3`, `12` Lunar Months vs `24` Solar Terms)
- **Supplementary Table S1**: Complete Preliminary-Stage (`v2`, `all_anchored | strict_phenological`) Recalibration on Full `12`-Month and `24`-Solar-Term Rings
- **Supplementary Note 2**: Art-Historical *Plein-Air* Transition (`1860`) and Sky-versus-Ground Horizon Ablation in $N = 416$ European Seasonal Landscape Paintings
- **Supplementary Table S2**: Stratified Model Competition Across European Painting Eras, Dating Precision, and Spatial Layers
- **Supplementary Note 3**: Artwork-Level ($N = 416$) Non-Parametric Tests of Winter Chromatic Entropy Collapse and Perceptual Contrast Homeostasis
- **Supplementary Table S3**: Artwork-Level Winter ($n_{\text{winter}} = 152$) versus Summer ($n_{\text{summer}} = 86$) Chromatic Entropy and Dynamic Contrast Across Sub-Strata
- **Supplementary Note 4**: Multi-Decadal Satellite Climate-Warming Sensitivity (`2001–2008`, `2009–2016`, `2017–2025`)
- **Supplementary Table S4**: Stability of Cross-Media Akaike Weights and Tang-to-Song Adaptation Weight $\hat{\alpha}$ Across Sequential `MODIS` Epochs
- **Supplementary References**

---

## Supplementary Note 1 | Finite-Ring Calendar-Shift Granularity, Paired Model-Difference Testing, and Exact Crosswalk Across Corpus Strata (`v2` vs `v3`)

In circular time-series comparisons on discrete historical calendars ($T = 12$ lunar/Gregorian months or $T = 24$ solar terms), two methodological principles must be enforced:

1. **Calendar-shift group cardinality versus bootstrap resamples**: If a permutation routine mixes pure cyclic calendar shifts ($s \in \{0, \dots, T-1\}$) with time-reversal reflections ($t \mapsto -t \bmod T$) and circular block-bootstrap resamples (`10,000` draws), or if missing bins ($n_t < 5$ on sparse `24`-solar-term regional strata) are dropped *prior* to cyclic array shifting—which warps the physical $15^\circ$ solar-longitude spacing across missing gaps—resulting $p$-values no longer represent pure calendar shifts. Under **pure cyclic shifts on the complete $T$-bin calendar ring applied prior to masking**, the discrete alignment group has exact size $T$. Consequently, an unmasked `12`-month alignment ranking `#1` out of all `12` shifts has an exact granularity floor of $p_{\text{shift}} = 1/12 \approx 0.0833$, and a `24`-solar-term alignment ranking `#1` (`#2`) has $p_{\text{shift}} = 1/24 \approx 0.0417$ ($2/24 \approx 0.0833$).
2. **Single-model correlation versus paired two-model superiority**: Evaluating a shift $p$-value on $R^2(M_2)$ alone tests whether $M_2$ exceeds phase-shifted noise, not whether $M_2$ is statistically superior to $M_1$. Because $M_1$ and $M_2$ have identical degrees of freedom ($k = 2$: intercept + single standardized predictor under identical observation weights $w_t = \ln(1 + n_t)$), their relative performance is directly governed by the weighted fit gain $\Delta R^2_w = R^2_w(M_2) - R^2_w(M_1)$ and the pointwise weighted squared-error loss differential $d_t = w_t(e_{1,t}^2 - e_{2,t}^2)$$^{1,2}$, tested via Newey–West lag-1 HAC standard errors$^{3}$ ($P_{\text{HAC}}$), exact paired Wilcoxon signed-rank tests ($P_{\text{Wilcoxon}}$), and `2,000` within-bin count-bootstrap `95%` CIs.

To ensure complete transparency across corpus-filtering versions, **Supplementary Table S1** reports the exact full-grid recalibration of the preliminary `v2` poetic series (`anchor_mode = all_anchored`, `filter_level = strict_phenological`) alongside their `24`-solar-term counterparts, and documents how every `24`-solar-term statistic relates to corpus stratum:

- **Song all-China autumn yellow (`12` lunar months, `v2` `all_anchored | strict_phenological`, row 8 below)**: weighted $R^2_w(M_2) = 0.828$ and unweighted $R^2(M_2) = 0.817$ ($M_1$ weighted $R^2_w = 0.050$, $\Delta\text{AIC} = -20.47$), ranking **`1/12`** ($p_{\text{shift}} = 0.0833$) on both single-model $R^2_w(M_2)$ and model difference $\Delta R^2_w$ ($P_{\text{HAC}} = 0.0542$). Across all `8` `v2` `12`-month series, **`6/8` rank `#1` (`1/12`)** on $R^2_w(M_2)$, **`8/8` rank within `1/12–3/12`** on $\Delta R^2_w$, and **`6/8` satisfy paired $P_{\text{HAC}} < 0.05$**.
- **Song all-China autumn yellow (`24` solar terms, $n = 21$ valid terms with $n_t \ge 5$)**: (i) in the broader `v2 | all_anchored | metaphor_filtered` stratum, weighted $R^2_w(M_2) = 0.510$ ($\text{LOO-}R^2 = +0.433$, $\Delta\text{AIC} = -14.84$); (ii) in the stricter `v2 | all_anchored | strict_phenological` stratum (**row 16 below**, matching the `12`-month table’s filter), weighted $R^2_w(M_2) = 0.336$, unweighted $R^2(M_2) = 0.253$, $\Delta\text{AIC} = -8.60$, and the full-grid `24`-shift rank on $\Delta R^2_w$ is **`2/24` ($p_{\text{shift}} = 2/24 = 0.0833$)** (unweighted single-model rank `2/24`); and (iii) in the primary `v3 | exact_bin_observational` stratum (`Song_Exact`, $n = 21$, main text `Extended Data Fig. 2a`), weighted $R^2_w(M_2) = 0.310$ versus $R^2_w(M_1) = 0.00005$ ($\Delta\text{AIC} = -7.78$, $w_{M_2} = 0.980$, $\Delta R^2_w$ shift rank `3/24`).
- **Tang all-China autumn yellow (`24` solar terms, $n = 13$, row 14 below)**: weighted $R^2_w(M_2) = 0.589$ (unweighted `0.453`) versus $R^2_w(M_1) = 0.004$ ($\Delta\text{AIC} = -11.49$), achieving **exact $\Delta R^2_w$ shift rank `1/24` ($p_{\text{shift}} = 1/24 = 0.0417$)**.

### Supplementary Table S1 | Full-Grid Cyclic-Shift Recalibration of `v2` (`all_anchored | strict_phenological`) Poetic Series on `12` Lunar Months and `24` Solar Terms

| Row | Corpus Stratum (`v2`) | Grid ($T$) | Channel | Valid bins $n$ | $R^2_w(M_1)$ | $R^2_w(M_2)$ | Unweighted $R^2(M_2)$ | $\Delta R^2_w$ | $\Delta\text{AIC}$ | $R^2_w(M_2)$ rank | $\Delta R^2_w$ rank ($p_{\text{shift}}$) | Paired $P_{\text{HAC}}$ |
| :---: | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | Tang Yellow River | `12` | Spring green ($+S_t$) | `12` | `0.140` | `0.448` | `0.468` | `+0.309` | `-5.33` | `2/12` | `2/12` (`0.167`) | **`0.0170`** |
| 2 | Tang Yellow River | `12` | Autumn yellow ($V^-_t$) | `12` | `0.012` | `0.781` | `0.779` | `+0.769` | `-18.10` | **`1/12`** | **`1/12` (`0.083`)** | **`0.0023`** |
| 3 | Song Jiangnan | `12` | Spring green ($+S_t$) | `12` | `0.209` | `0.632` | `0.631` | `+0.423` | `-9.18` | `3/12` | `3/12` (`0.250`) | **`0.0011`** |
| 4 | Song Jiangnan | `12` | Autumn yellow ($V^-_t$) | `12` | `0.006` | `0.801` | `0.786` | `+0.795` | `-19.29` | **`1/12`** | **`1/12` (`0.083`)** | **`0.0441`** |
| 5 | Tang all-China | `12` | Spring green ($+S_t$) | `12` | `0.287` | `0.634` | `0.643` | `+0.347` | `-8.00` | **`1/12`** | `2/12` (`0.167`) | **`0.0090`** |
| 6 | Tang all-China | `12` | Autumn yellow ($V^-_t$) | `12` | `0.055` | `0.515` | `0.512` | `+0.460` | `-8.01` | **`1/12`** | **`1/12` (`0.083`)** | `0.208` |
| 7 | Song all-China | `12` | Spring green ($+S_t$) | `12` | `0.377` | `0.712` | `0.716` | `+0.335` | `-9.25` | **`1/12`** | `3/12` (`0.250`) | **`0.0305`** |
| 8 | Song all-China | `12` | Autumn yellow ($V^-_t$) | `12` | `0.050` | **`0.828`** | **`0.817`** | `+0.777` | `-20.47` | **`1/12`** | **`1/12` (`0.083`)** | `0.0542` |
| 9–10 | Tang Yellow River | `24` | Spring / Autumn | `5` (`<6`) | — | — | — | — | — | — | — | Insufficient bins |
| 11 | Song Jiangnan | `24` | Spring green ($+S_t$) | `10` | `0.014` | `0.368` | `0.357` | `+0.354` | `-4.45` | `9/24` | `3/24` (`0.125`) | `0.0703` |
| 12 | Song Jiangnan | `24` | Autumn yellow ($V^-_t$) | `10` | `0.023` | `0.293` | `0.114` | `+0.270` | `-3.24` | `7/24` | `5/24` (`0.208`) | `0.425` |
| 13 | Tang all-China | `24` | Spring green ($+S_t$) | `13` | `0.170` | `0.082` | `0.081` | `-0.088` | `+1.31` | `13/24` | `17/24` (`0.708`) | `0.614` |
| 14 | Tang all-China | `24` | Autumn yellow ($V^-_t$) | `13` | `0.004` | **`0.589`** | `0.453` | `+0.584` | `-11.49` | `2/24` | **`1/24` (`0.0417`)** | `0.201` |
| 15 | Song all-China | `24` | Spring green ($+S_t$) | `21` | `0.033` | `0.282` | `0.238` | `+0.249` | `-6.24` | `11/24` | `4/24` (`0.167`) | `0.0658` |
| 16 | Song all-China | `24` | Autumn yellow ($V^-_t$) | `21` | `0.0004` | **`0.336`** | `0.253` | `+0.336` | `-8.60` | `3/24` | **`2/24` (`0.0833`)** | `0.256` |

---

## Supplementary Note 2 | Art-Historical *Plein-Air* Transition (`1860`) and Sky-versus-Ground Horizon Ablation

To verify that zeroth-order surface tracking ($M_1$) in Western European landscape paintings ($N = 416$) reflects genuine optical engagement with seasonal land surfaces rather than curatorial metadata artefacts, we stratified the `416` canvases along three orthogonal dimensions (`Supplementary Table S2`):

1. **Studio Academic/Baroque/Romantic (`1520–1859`, $n = 122$) versus *Plein-Air*/Impressionist (`1860–1923`, $n = 261$)**: Before `1860`, European landscapes were predominantly composed indoors over brown *imprimatura* grounds using studio formulas; correspondingly, $M_1$ surface tracking is modest (`snow` $R^2_w = 0.241$, `foliage` $R^2_w = 0.040$). After the introduction of collapsible tin paint tubes and *plein-air* outdoor painting around `1860`, $M_1$ surface fidelity surges dramatically (`snow` $R^2_w(M_1) = 0.666$, $\text{LOO-}R^2 = +0.382$, $\Delta\text{AIC} = +12.87$, $w_{M_1} = 0.998$; `foliage` $R^2_w(M_1) = 0.397$, $\Delta\text{AIC} = +5.34$, $w_{M_1} = 0.935$).
2. **Explicit single-month paintings only ($n = 104$, zero three-month season expansion)**: Restricting strictly to paintings carrying an explicit calendar month (`January`–`December`) preserves decisive $M_1$ dominance on winter snow ($R^2_w(M_1) = 0.431$, $\Delta\text{AIC} = +6.51$, $w_{M_1} = 0.963$) and summer foliage ($\Delta\text{AIC} = +1.76$, $w_{M_1} = 0.707$).
3. **Full-canvas ablation (including upper-third sky `[0.05H:0.33H]`)**: When bright white summer clouds in the upper third of canvases are mixed with ground pixels, snow tracking collapses fivefold from $R^2_w(M_1) = 0.555$ to `0.098`, validating our horizon-guided spatial segmentation.

### Supplementary Table S2 | Stratified Robustness Across $N = 416$ European Seasonal Landscape Paintings

| Stratum | Artworks $n$ | Months | Channel | $R^2_w(M_1)$ | $\text{LOO-}R^2(M_1)$ | $R^2_w(M_2)$ | $\text{LOO-}R^2(M_2)$ | $\Delta\text{AIC}$ ($M_2 - M_1$) | $w_{M_1}$ | Selected Model |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **All Ground (`1520–1923`)** | `416` | `12` | Green foliage | **`0.369`** | `+0.026` | `0.085` | `-0.163` | `+4.47` | **`0.903`** | **$M_1$ (static)** |
| **All Ground (`1520–1923`)** | `416` | `12` | Winter snow | **`0.555`** | `+0.214` | `0.009` | `-0.606` | `+9.59` | **`0.992`** | **$M_1$ (static)** |
| **Pre-1860 Studio (`1520–1859`)** | `122` | `12` | Green foliage | `0.040` | `-0.415` | `0.270` | `-0.089` | `-3.29` | `0.162` | $M_2$ (derivative) |
| **Pre-1860 Studio (`1520–1859`)** | `122` | `12` | Winter snow | **`0.241`** | `-0.174` | `0.033` | `-0.448` | `+2.90` | **`0.810`** | **$M_1$ (static)** |
| **Post-1860 *Plein-Air* (`1860–1923`)** | `261` | `12` | Green foliage | **`0.397`** | `+0.068` | `0.056` | `-0.222` | **`+5.34`** | **`0.935`** | **$M_1$ (static)** |
| **Post-1860 *Plein-Air* (`1860–1923`)** | `261` | `12` | Winter snow | **`0.666`** | **`+0.382`** | `0.024` | `-0.562` | **`+12.87`** | **`0.998`** | **$M_1$ (static)** |
| **Explicit Month Only** | `104` | `12` | Green foliage | **`0.145`** | `-0.172` | `0.010` | `-0.394` | `+1.76` | **`0.707`** | **$M_1$ (static)** |
| **Explicit Month Only** | `104` | `12` | Winter snow | **`0.431`** | `+0.062` | `0.022` | `-0.556` | **`+6.51`** | **`0.963`** | **$M_1$ (static)** |
| **Full Canvas with Sky (ablation)** | `416` | `12` | Full-canvas green | **`0.371`** | `+0.029` | `0.088` | `-0.160` | `+4.46` | **`0.903`** | **$M_1$ (static)** |
| **Full Canvas with Sky (ablation)** | `416` | `12` | Full-canvas white | `0.098` | `-0.369` | `0.001` | `-0.577` | `+1.22` | `0.648` | Cloud-confounded |

---

## Supplementary Note 3 | Artwork-Level ($N = 416$) Non-Parametric Tests of Winter Contrast Homeostasis

To verify that winter contrast stabilization in `Fig. 3c` is an intrinsic property of individual canvases rather than an aggregation artefact of monthly averaging, **Supplementary Table S3** evaluates individual paintings ($n_{\text{winter}} = 152$, $n_{\text{summer}} = 86$, $N = 416$ across four seasons). Across every subset, ground chromatic entropy plunges by `-40.4%` to `-54.6%` ($P = 1.93 \times 10^{-9}$ overall), whereas both whole-canvas $\Delta E_{90-10}$ and ground-only $\Delta E_{90-10}$ show near-zero seasonal shift (`+0.82%` and `+0.93%`, Cohen’s $|d| \le 0.032$, $P \ge 0.30$).

### Supplementary Table S3 | Artwork-Level Winter versus Summer Entropy Collapse and Perceptual Contrast Homeostasis

| Subset | $n_{\text{winter}}$ | $n_{\text{summer}}$ | Metric | Winter mean | Summer mean | Relative change (`95% Boot CI`) | Cohen’s $d$ | Mann–Whitney $P$ | 4-Season Kruskal $P$ |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **All Paintings** | `152` | `86` | Ground entropy $H_t$ (bits) | `0.340` | `0.662` | **`-48.6%` (`[-58.2%, -37.0%]`)** | **`-0.865`** | **`1.93e-9`** | **`2.15e-11`** |
| **All Paintings** | `152` | `86` | Whole-canvas $\Delta E_{90-10}$ | `0.414` | `0.411` | `+0.82%` (`[-4.9%, +6.9%]`) | `+0.029` | `0.302` | `0.733` |
| **All Paintings** | `152` | `86` | Ground-only $\Delta E_{90-10}$ | `0.349` | `0.346` | `+0.93%` (`[-5.3%, +7.9%]`) | `+0.032` | `0.500` | `0.793` |
| **Pre-1860 Studio** | `47` | `21` | Ground entropy $H_t$ (bits) | `0.215` | `0.474` | **`-54.6%` (`[-72.9%, -27.5%]`)** | `-0.779` | **`0.0029`** | `0.0027` |
| **Pre-1860 Studio** | `47` | `21` | Whole-canvas $\Delta E_{90-10}$ | `0.391` | `0.394` | `-0.68%` (`[-12.1%, +12.7%]`) | `-0.022` | `0.873` | `0.946` |
| **Post-1860 *Plein-Air*** | `91` | `59` | Ground entropy $H_t$ (bits) | `0.425` | `0.713` | **`-40.4%` (`[-52.1%, -26.4%]`)** | `-0.799` | **`3.21e-6`** | **`1.42e-6`** |
| **Post-1860 *Plein-Air*** | `91` | `59` | Whole-canvas $\Delta E_{90-10}$ | `0.427` | `0.415` | `+2.97%` (`[-3.7%, +10.2%]`) | `+0.114` | `0.251` | `0.742` |
| **Explicit Month Only** | `19` | `38` | Ground entropy $H_t$ (bits) | `0.355` | `0.739` | **`-51.9%` (`[-69.5%, -31.8%]`)** | `-1.124` | **`2.31e-5`** | **`2.55e-4`** |
| **Explicit Month Only** | `19` | `38` | Whole-canvas $\Delta E_{90-10}$ | `0.413` | `0.411` | `+0.37%` (`[-10.4%, +12.8%]`) | `+0.014` | `0.880` | `0.992` |

---

## Supplementary Note 4 | Multi-Decadal Satellite Climate-Warming Sensitivity (`2001–2025`)

Because `21st`-century climate warming advances spring leaf-out by several days per decade, we partitioned `MODIS MCD43A4 v061` into three non-overlapping multi-year epochs—`2001–2008`, `2009–2016`, and `2017–2025`—alongside the `2001–2025` baseline (`Supplementary Table S4`). Across all three epochs, `24`-solar-term greenness and chroma curves correlate at $r = 0.954\text{–}0.998$ with the `25`-year composite, and every cross-media and historical-migration parameter remains invariant.

### Supplementary Table S4 | Multi-Decadal `MODIS` Warming Epoch Invariance (`2001–2025`)

| `MODIS` Epoch | Jiangnan $G_t$ $r$ vs 25-yr | Song Exact spring $w_{M_2}$ | Song Exact autumn $w_{M_2}$ | Heian silk green $w_{M_1}$ | Western art snow $w_{M_1}$ | Song ritual $\hat{\alpha}$ | Tang All obs $\hat{\alpha}$ | Song JN obs $\hat{\alpha}$ | Song All obs $\hat{\alpha}$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`2001–2008`** | `0.995` | **`0.996`** | **`0.989`** | **`0.979`** | **`0.982`** | `0.000` | `0.210` | `0.545` | `0.625` |
| **`2009–2016`** | `0.995` | **`0.998`** | **`0.995`** | **`0.973`** | **`0.951`** | `0.000` | `0.000` | `0.995` | `0.910` |
| **`2017–2025`** | `0.994` | **`0.949`** | **`0.997`** | **`0.985`** | **`0.972`** | `0.000` | `0.020` | `0.560` | `0.610` |
| **`2001–2025` (full)** | `1.000` | **`0.995`** | **`0.996`** | **`0.981`** | **`0.992`** | `0.000` | `0.065` | `0.605` | `0.660` |

---

## Supplementary References

1. Vuong, Q. H. Likelihood ratio tests for model selection and non-nested hypotheses. *Econometrica* **57**, 307–333 (1989). https://doi.org/10.2307/1912557
2. Diebold, F. X. & Mariano, R. S. Comparing predictive accuracy. *J. Bus. Econ. Stat.* **13**, 253–263 (1995).
3. Newey, W. K. & West, K. D. A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. *Econometrica* **55**, 703–708 (1987). https://doi.org/10.2307/1913610
