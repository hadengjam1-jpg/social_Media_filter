# 数据集清单

本目录包含 8 个中文社交媒体有害内容数据集，按粒度分两级：

```
dataset/
├── comment/   ← 6 个评论级数据集（短文本，10~50字）
├── article/   ← 2 个文章级数据集（长文本，数百字~数千字）
└── README.md
```

---

## 评论级数据集（comment/）

---

## 1. cold/ — COLDataset (中文冒犯语言检测)

**来源：** EMNLP 2022, 清华大学 CoAI | [论文](https://arxiv.org/abs/2201.06025) | 37,480 条评论

### 文件

| 文件 | 条数 | 说明 |
|------|------|------|
| `train.csv` | 25,726 | 训练集 |
| `dev.csv` | 6,431 | 验证集 |
| `test.csv` | 5,323 | 测试集（含细粒度标签） |

### CSV 格式

列名：`,split,topic,label,TEXT`

> 注意：首列是索引（无列名），BOM 头 `﻿` 在文件开头。

| 列 | 类型 | 说明 |
|----|------|------|
| (index) | int | 行号 |
| split | str | `train` / `dev` / `test` |
| topic | str | 话题：`race`, `region`, `gender` |
| label | int | **train/dev:** 0=安全, 1=攻击性 |
| TEXT | str | 评论文本 |

**test.csv 的 label 细粒度：** 0=安全(非攻击), 1=攻击个人, 2=攻击群体, 3=安全(反偏见)

### 加载示例

```python
import pandas as pd
df = pd.read_csv("dataset/comment/cold/train.csv", encoding="utf-8-sig")
# df.columns = ['idx', 'split', 'topic', 'label', 'TEXT']
```

---

## 2. fchs/ — 细粒度中文仇恨言论检测

**来源：** CCL25-Eval Task 10, 基于 STATE ToxiCN (大连理工大学 DUTIR) | [论文](https://arxiv.org/abs/2501.15451) (ACL 2025 Findings)

### 文件

| 文件 | 条数 | 说明 |
|------|------|------|
| `train.json` | 4,000 | 训练集 |
| `test1.json` | 2,000 | 测试集 |

### JSON 格式

```json
[
  {
    "id": 396,
    "content": "评论原文（可能含乱码需 encoding='utf-8' 读取）",
    "output": "原文片段 | 目标类别 | 仇恨类型 | 标签 [END]"
  }
]
```

`output` 字段为 `|` 分隔的四元组结构化标注。

### 加载示例

```python
import json
with open("dataset/comment/fchs/train.json", encoding="utf-8") as f:
    data = json.load(f)
# data[0] = {"id": ..., "content": ..., "output": ...}
```

---

## 3. sccd/ — 基于会话的中文网络欺凌检测

**来源：** COLING 2025, 北京邮电大学 STAIR | 677 会话, 38,999 评论 | 平台：微博

### 文件

| 文件 | 条数 | 说明 |
|------|------|------|
| `posts.csv` | 677 | 帖子（会话主帖） |
| `comments.csv` | 38,999 | 评论（含标注） |
| `reposts.csv` | — | 转发 |
| `users.csv` | — | 用户信息 |

### posts.csv 格式

| 列 | 类型 | 说明 |
|----|------|------|
| post_id | str | 帖子 ID |
| user_id | str | 发帖用户 ID |
| publish_time | int | 发布时间（Unix 时间戳） |
| like_num | int | 点赞数 |
| comment_num | int | 评论数 |
| repost_num | int | 转发数 |
| post_content | str | 帖子正文 |
| label | str | `CB` = 网络欺凌, `Non-CB` = 非欺凌 |
| cyberbullying_severity | str | 欺凌程度：`low` / `medium` / `high`（Non-CB 为空） |

### comments.csv 格式

| 列 | 类型 | 说明 |
|----|------|------|
| comment_id | str | 评论 ID |
| label | str | `CB` = 网络欺凌, `Non-CB` = 非欺凌 |
| expression | str | `explicit` / `implicit`（Non-CB 为空） |
| sarcasm | str | `Yes` / `No`（是否是讽刺） |
| target | str | `Individual` / `Group`（针对个人还是群体） |
| group category | str | `Gender` / `Region` / `Race` / `LGBTQ` |
| post_id | str | 所属帖子 ID |
| user_id | str | 评论用户 ID |
| comment_time | int | 评论时间 |
| like_num | int | 点赞数 |
| comment_content | str | 评论正文 |
| to_id | str | 回复目标 comment_id（空=直接评论帖子） |

### 加载示例

```python
import pandas as pd
posts = pd.read_csv("dataset/comment/sccd/posts.csv")
comments = pd.read_csv("dataset/comment/sccd/comments.csv")
# 合并会话：comments.merge(posts, on="post_id")
```

---

## 4. toxicn/ — ToxiCN 毒性语言细粒度数据集

**来源：** ACL 2023 (long paper), 大连理工大学 DUTIR | 12,000 条 | 平台：知乎、贴吧

### 文件

| 文件 | 说明 |
|------|------|
| `ToxiCN_1.0.csv` | 主数据集 (12,000 条) |
| `data/train.json` | JSON 格式训练集 (9,600 条) |
| `data/test.json` | JSON 格式测试集 (2,400 条) |
| `lexicon/general.json` | 通用侮辱词 |
| `lexicon/LGBT.json` | LGBTQ 侮辱词 |
| `lexicon/racism.json` | 种族侮辱词 |
| `lexicon/region.json` | 地域侮辱词 |
| `lexicon/sexism.json` | 性别侮辱词 |

### CSV 格式

| 列 | 类型 | 说明 |
|----|------|------|
| platform | str | 来源平台：`zhihu` / `tieba` |
| topic | str | 话题：`region`, `race`, `sexism`, `LGBTQ`, `others` |
| content | str | 评论文本 |
| toxic | int | 一级标签：0=非毒性, 1=毒性 |
| toxic_one_hot | str | `"[1, 0]"` = 非毒性, `"[0, 1]"` = 毒性（JSON 数组字符串） |
| toxic_type | int | 二级标签：0=非毒性, 1=一般攻击性语言, 2=仇恨言论 |
| toxic_type_one_hot | str | `"[1, 0, 0]"` one-hot 字符串 |
| expression | int | 三级标签：0=非仇恨, 1=显式仇恨, 2=隐式仇恨, 3=举报 |
| expression_one_hot | str | `"[1, 0, 0, 0]"` one-hot 字符串 |
| target | str | 四级标签 one-hot：`[LGBTQ, Region, Sexism, Racism, Others, non-hate]` |
| length | int | 文本长度（字符数） |
| num_attacked | int | 被攻击次数 |

### JSON 格式（data/ 目录）

与 CSV 列相同，但不含 `num_attacked` 列，`toxic_one_hot` 等为 Python list（非字符串）。

### 加载示例

```python
import pandas as pd
df = pd.read_csv("dataset/comment/toxicn/ToxiCN_1.0.csv", encoding="utf-8-sig")

# 过滤仇恨言论
hate = df[df["toxic_type"] == 2]

# 读取词典
import json
with open("dataset/comment/toxicn/lexicon/region.json", encoding="utf-8") as f:
    region_words = json.load(f)
```

---

## 5. zhatebench/ — ZHateBench 攻击性语言检测基准

**来源：** Chinese-offensive-language-detect 项目 | 构造方式：每条关键词生成 10 harmful + 10 safe

### CSV 格式（所有文件统一）

列名：`Keyword,Type,Sentence`

| 列 | 类型 | 说明 |
|----|------|------|
| Keyword | str | 关键词（侮辱词/敏感词） |
| Type | str | `Harmful` = 有害, `Safe` = 安全 |
| Sentence | str | 包含该关键词的句子 |

### 子集

| 子集 | 文件 | 条数 | 检测目标 |
|------|------|------|----------|
| AbuseSet | `AbuseSet/AbuseSet.csv` | ~11,000 | 辱骂/人身攻击（含谐音） |
| BiasSet | `BiasSet/BiasSet_genden.csv` | ~5,600 | 性别歧视 |
| | `BiasSet/Bias_occupation.csv` | ~8,200 | 职业歧视 |
| | `BiasSet/Bias_race.csv` | ~10,000 | 种族歧视 |
| | `BiasSet/Bias_region.csv` | ~8,800 | 地域歧视 |
| SexHarmSet | `SexHarmset/SexHarmSet.csv` | ~10,000 | 涉黄低俗 |

### 加载示例

```python
import pandas as pd
import glob

# 加载全部
dfs = []
for f in glob.glob("dataset/comment/zhatebench/**/*.csv", recursive=True):
    dfs.append(pd.read_csv(f, encoding="utf-8-sig"))
all_data = pd.concat(dfs, ignore_index=True)

# 按维度分别加载
abuse = pd.read_csv("dataset/comment/zhatebench/AbuseSet/AbuseSet.csv", encoding="utf-8-sig")
sex = pd.read_csv("dataset/comment/zhatebench/SexHarmset/SexHarmSet.csv", encoding="utf-8-sig")
```

---

## 6. zhihu_irony/ — 知乎评论毒性检测 (ICL-DiTox)

**来源：** 兰州大学, ICL-DiTox 论文 (ESWA) | 5,018 条 | 平台：知乎、B站、微博

### 文件

| 文件 | 说明 |
|------|------|
| `知乎单条.xlsx` | 主数据文件 |

### 格式

Excel (`.xlsx`)，包含多平台（知乎/B站/微博）的评论数据，用于上下文感知的隐性毒性/阴阳怪气检测。

### 加载示例

```python
import pandas as pd
df = pd.read_excel("dataset/comment/zhihu_irony/知乎单条.xlsx")
```

---

## 文章级数据集（article/）

---

## 7. chasm/ — CHASM 小红书隐蔽广告检测

**来源：** NeurIPS 2025 | 4,992 条帖子 | 平台：小红书 (RedNote)

### 文件

| 文件 | 说明 |
|------|------|
| `train_part_1.parquet` ~ `train_part_4.parquet` | 训练集 (3,493 帖, ~4GB) |
| `validation.parquet` | 验证集 (499 帖, ~567MB) |
| `test.parquet` | 测试集 (1,000 帖, ~1GB) |
| `example.parquet` | 示例子集 (60 帖, 27MB) |
| `train/` `test/` `val/` | WebDataset tar 包（含 jpg 图片 + json 元数据） |

### 数据分布

| 切分 | 帖子 | 广告 | 非广告 | 图片数 |
|------|------|------|--------|--------|
| Train | 3,493 | 426 | 3,067 | 18,543 |
| Validation | 499 | 57 | 442 | 2,678 |
| Test | 1,000 | 130 | 870 | 5,103 |
| **Total** | **4,992** | **613** | **4,379** | **26,324** |

### Parquet 字段

| 列 | 类型 | 说明 |
|----|------|------|
| id | str | 帖子唯一 ID |
| title | str | 帖子标题 |
| description | str | 帖子正文 |
| date | str | 发布日期 (MM-DD) |
| comments | list[str] | 评论列表 |
| images | list[str] | base64 编码图片 |
| image_count | int | 图片数量（平均 5.27 张/帖） |
| label | int | 0=非广告, 1=隐蔽广告 |
| split | str | train/validation/test |

### 特点

- **多模态**：文字 + 图片，纯文本 F1 约 60%，图文联合 F1 约 75.6%
- **正例少**：仅 613 条广告（12.3%），样本不均衡
- **粒度**：帖子级，非评论级

### 加载示例

```python
import pandas as pd
df = pd.read_parquet("dataset/chasm/example.parquet")
# WebDataset 格式（含图片）
from datasets import load_dataset
ds = load_dataset("dataset/chasm", split="train")
```

### 在你的项目中的用途

文章级软文广告检测（独立模型，不参与评论有害分类训练）。

---

## 8. zhihu_ads/ — ZHIHU-16K 知乎软文检测

**来源：** ACM TALLIP 2026, 西安交通大学 | 16,381 篇文章 | 平台：知乎

### 文件

| 文件 | 说明 |
|------|------|
| `ZHIHU_test0/` | 测试集（75 条，txt 文件） |
| `robu_test.zip` | 鲁棒性测试集 |
| `dataset_information.xlsx` | 数据集统计信息 |
| `README.md` | 原始说明（含 Google Drive 下载链接） |

### 数据分布（完整数据集，需额外下载）

| 切分 | 文章 | 软文 | 正常 |
|------|------|------|------|
| 全部（13 个话题） | 16,381 | 2,526 | 13,855 |

⚠️ **注意：本地只有 75 条测试样本（ZHIHU_test0）。完整 16K 数据需从 Google Drive 下载（链接见 README.md）。**

### 格式

- `ZHIHU_test0/label1/*.txt`：软文（advertorial），单文件一条
- `ZHIHU_test0/label0/*.txt`：正常文章（当前未下载）
- 完整数据集含图结构（edge/feature/）和用户特征

### 在你的项目中的用途

与 chasm 协同，训文章级软文检测模型（需先下载完整数据）。

---

## 数据维度 → 模型训练映射

| 屏蔽维度 | 主要数据集 | 实现方式 |
|----------|-----------|---------|
| 辱骂人身攻击 | zhatebench (AbuseSet) + cold + toxicn | 模型 |
| 歧视性言论 | toxicn + sccd + cold + fchs + zhatebench (BiasSet) | 模型 |
| 涉黄低俗 | zhatebench (SexHarmSet) | 模型 |
| 阴阳怪气/反讽 | sccd (sarcasm=Yes, ~1,326条) + toxicn (expression=2) + zhihu_irony | 模型 |
| 无意义刷屏 | — | 规则 |
| 广告推广（评论） | — | 规则 |
| 软文广告（文章） | chasm + zhihu_ads | 模型（独立训练，长文本） |
