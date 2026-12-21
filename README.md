# 电信客户流失预测

本项目使用电信客户的合约、服务、在网时长和账单字段预测流失。项目包含数据分析、特征筛选、模型对比、逻辑回归调参、阈值优化、SHAP 解释和 SQL 业务分析。

## 项目成果

数据包含 7,043 位客户。分层划分得到 5,634 条训练记录和 1,409 条测试记录。最终选用 `C=100`、L2 正则化和 `liblinear` 的逻辑回归。使用约 `0.342` 的判定阈值时，测试集 ROC AUC 为 **0.8429**、F1 为 **0.6141**、流失召回率为 **70.86%**。

| 内容 | 文件 |
| --- | --- |
| 探索性数据分析 | [标签分布](analysis/eda/overall_churn.png) · [特征与流失的关系](analysis/eda/feature_churn_rates.png) |
| 模型评估 | [交叉验证](analysis/model/cv_summary.csv) · [网格搜索](analysis/model/grid_results.csv) · [最佳参数](analysis/model/best_parameters.json) · [测试指标](analysis/model/test_metrics.json) |
| 阈值与解释 | [阈值曲线](analysis/model/threshold_curves.png) · [测试集阈值对比](analysis/model/threshold_comparison.csv) · [逻辑回归系数](analysis/model/model_coefficients.csv) · [全局 SHAP](analysis/model/global_shap.png) |
| SQL 分析 | [高风险客户画像](analysis/sql/high_risk_profile.sql) · [合同交叉分析](analysis/sql/contract_interaction_crosstabs.sql) · [客户挽留优先级](analysis/sql/retention_priority.sql) |
| Power BI | [项目报告](<reports/电信流失项目vibe coding.pbix>) · [汇总表](analysis/powerbi/) · [挽留规则与策略](analysis/powerbi/retention_rules.md) |

Power BI 报告包含嵌入的数据模型。`analysis/powerbi/` 的 CSV 是对应分析的汇总结果，可用于复核。SQL 文件采用 SQLite 方言，源表来自本地客户风险评分表。合同交叉分析使用高风险画像 SQL 创建的视图。

## 搭建环境

建议使用 Python 3.13，本阶段使用 Python 3.13.5 验证。在项目根目录的 Windows PowerShell 中执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --help
```

原始数据放在 `data/WA_Fn-UseC_-Telco-Customer-Churn.csv`。在 [`config.toml`](config.toml) 中统一修改数据、日志、运行产物路径，以及随机种子、测试集比例和模型参数。配置中的相对路径以该配置文件所在目录为基准。若需切换配置，使用 `main.py --config <配置路径> <命令>`。

## 在 PyCharm 中运行

打开项目根目录并将解释器选为 `.venv/Scripts/python.exe`。在 **Run → Edit Configurations** 中添加 **Python** 配置，脚本路径选择 `main.py`，工作目录设为项目根目录。通过 Parameters 选择流程。

| Parameters | 作用 |
| --- | --- |
| `eda` | 统计标签分布、空白值、重复记录、数值摘要和各合约组的流失率 |
| `train` | 划分训练集和测试集，训练逻辑回归基线并保存评估结果 |
| `predict --model <模型路径> --input <CSV 路径>` | 用训练产物给新客户打分 |

`main.py` 的 `train` 入口提供通用逻辑回归基线。最终实验的参数与结果见 `analysis/model/`。自动化测试使用合成数据，可以在 PyCharm 的 Terminal 中运行，也可以为 `tests/test_workflows.py` 建立 **Python Tests → Unittests** 配置，工作目录使用项目根目录。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 模块职责

| 模块 | 作用 |
| --- | --- |
| [`churn/data_io.py`](churn/data_io.py) | 读取 CSV，保留客户编号的前导零 |
| [`churn/cleaning.py`](churn/cleaning.py) | 校验字段、清理空白、转换数值并编码标签 |
| [`churn/eda.py`](churn/eda.py) | 计算数据概况、标签分布和分组流失率 |
| [`churn/features.py`](churn/features.py) | 组装 sklearn Pipeline，包含清洗、插补、编码、缩放和逻辑回归 |
| [`churn/train.py`](churn/train.py) | 按标签分层划分，拟合 Pipeline 并保存实验产物 |
| [`churn/evaluate.py`](churn/evaluate.py) | 计算流失类 Precision、Recall、F1、ROC AUC、准确率和混淆矩阵 |
| [`churn/predict.py`](churn/predict.py) | 加载已保存的 Pipeline，输出预测标签与流失概率 |
| [`churn/config.py`](churn/config.py)、[`churn/logging_utils.py`](churn/logging_utils.py)、[`churn/artifacts.py`](churn/artifacts.py) | 加载统一配置，写入终端和文件日志，保存运行结果 |

训练先划分数据，再仅在训练集上拟合插补值、标准化参数、类别词表和分类器。测试和预测复用同一条 Pipeline。新客户 CSV 应提供 19 个特征列，`customerID` 可选，字段顺序任意。流失概率对应 `Churn=Yes`，`row_index` 为 CSV 数据行从 0 开始的编号。

## 日志与产物

每次执行在 `logs/` 生成一个日志文件，并将同样的日志输出到终端。每次成功运行在 `runs/` 下生成独立目录。

| 命令 | 文件 |
| --- | --- |
| `eda` | `summary.json` |
| `train` | `experiment.json` 记录实际配置、数据 SHA-256 和运行环境，`metrics.json` 保存指标，`test_predictions.csv` 保存测试集输出，`model.joblib` 保存完整 Pipeline |
| `predict` | `predictions.csv` |

Git 跟踪代码、项目配置与测试。原始数据、虚拟环境、IDE 本地配置、日志和运行产物由 `.gitignore` 排除。每个开发阶段先通过测试，再提交对应的工程变更。
