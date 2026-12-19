# 电信客户流失预测

本项目从客户属性、合约、服务和账单字段预测 `Churn`（`Yes` 为流失，`No` 为未流失）。当前阶段已搭建数据分析、训练、评估和预测的工程入口。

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

当前阶段使用 `eda` 查看真实数据。训练、评估及预测通过合成数据测试。可以在 PyCharm 的 Terminal 中运行测试，也可以为 `tests/test_workflows.py` 建立 **Python Tests → Unittests** 配置，工作目录使用项目根目录。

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
