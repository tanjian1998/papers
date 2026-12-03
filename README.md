# Papers Monorepo

跨学科定量研究与顶刊论文工程仓库（GitHub 协同工作流：架构设计与学术把关 × WorkBuddy 自动化采样与统计执行）。

## 在研项目索引

| 项目代号 | 目录路径 | 论文工作标题 / 核心问题 | 当前阶段 |
| :--- | :--- | :--- | :--- |
| **P01-SCA** | [`seasonal-chromatic-aesthetics/`](./seasonal-chromatic-aesthetics/) | **Seasonal Chromatic Surprise**: 自然物候色度流形的一阶突变、反相补偿与跨文明时令色彩美学的地球物理起源 | Phase 1：MVP 四图生死验证与多源公共数据采样 |

---

## 协同工作流约定

1. 每个独立论文课题在本仓库根目录下拥有唯一子目录（小写 `kebab-case`）。
2. 自动化智能体（如 **WorkBuddy**）接入本仓库执行检索、数据下载、清洗与统计任务时，须严格遵循对应子目录下的 `FILE_CONVENTIONS.md`、`configs/data_schemas.json` 与 `tasks/WORKBUDDY_PHASE1_TASKS.md`，并在每次任务运行后更新 `tasks/STATUS_BOARD.md`。
3. 原始大体量语料或栅格影像存放于子项目 `data/raw/`（已配置 `.gitignore` 防止触发 GitHub 文件体积上限），聚合后的标准色度表（`data/processed/`）及统计图表/诊断报告（`results/`）必须提交至同一分支以便审查与迭代。
