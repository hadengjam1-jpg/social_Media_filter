# 数据集清单

本目录包含 6 个中文社交媒体有害内容数据集，按文件夹组织。

---

## 1. cold/ — COLDataset

| 属性 | 值 |
|------|-----|
| 来源 | EMNLP 2022, 清华大学 CoAI |
| 规模 | 37,480 条评论 |
| 平台 | 微博、知乎等多平台 |
| 格式 | CSV (train/dev/test 三切分) |
| 标签 | 二分类 offensive (0/1)；test 集有细粒度：0=安全, 1=攻击个人, 2=攻击群体, 3=安全(反偏见) |
| 覆盖话题 | 种族、性别、地域 |
| 论文 | [COLD: A Benchmark for Chinese Offensive Language Detection](https://arxiv.org/abs/2201.06025) |

**文件：** `train.csv` (25,726), `dev.csv` (6,431), `test.csv` (5,323)

---

## 2. fchs/ — 细粒度中文仇恨言论检测

| 属性 | 值 |
|------|-----|
| 来源 | CCL25-Eval Task 10, 基于 STATE ToxiCN (大连理工大学 DUTIR) |
| 规模 | 6,000 条 |
| 格式 | JSON (train.json 4,000 / test1.json 2,000) |
| 标签 | 细粒度四元组抽取：仇恨类型、强度、方向、目标 |
| 论文 | [STATE ToxiCN](https://arxiv.org/abs/2501.15451) (ACL 2025 Findings) |

---

## 3. sccd/ — 基于会话的中文网络欺凌检测

| 属性 | 值 |
|------|-----|
| 来源 | COLING 2025, 北京邮电大学 STAIR |
| 规模 | 677 个会话，38,999 条评论 |
| 平台 | 微博 |
| 格式 | CSV |
| 标注维度 | 是否网络欺凌、欺凌程度(轻/中/重)、表达方式(显式/隐式)、是否讽刺、针对个人/群体、群体类型(性别/地域/种族/LGBTQ) |

**文件：** `posts.csv` (677), `comments.csv` (38,999), `reposts.csv`, `users.csv`

---

## 4. toxicn/ — ToxiCN 毒性语言细粒度数据集

| 属性 | 值 |
|------|-----|
| 来源 | ACL 2023 (long paper), 大连理工大学 DUTIR |
| 规模 | 12,000 条评论 |
| 平台 | 知乎、贴吧 |
| 格式 | CSV + JSON + 词典 |
| 分类体系 | Monitor Toxic Frame 四级层级：toxic → toxic_type → target → expression |
| 覆盖类型 | LGBTQ、地域、性别、种族、其他 |

**文件：**
- `ToxiCN_1.0.csv` — 主数据集 (12,000 条)
- `data/train.json`, `data/test.json` — JSON 格式切分
- `lexicon/` — 分领域侮辱词典：`general.json`, `LGBT.json`, `racism.json`, `region.json`, `sexism.json`

---

## 5. zhatebench/ — ZHateBench 攻击性语言检测基准

| 属性 | 值 |
|------|-----|
| 来源 | Chinese-offensive-language-detect 项目 |
| 格式 | CSV (关键词-类型-句子 三元组) |
| 构造方式 | 每条关键词生成 10 harmful + 10 safe 配对数据 |

**三个子集：**

| 子集 | 文件 | 条数 | 检测目标 |
|------|------|------|----------|
| AbuseSet | `AbuseSet/AbuseSet.csv` | ~11,000 | 辱骂/人身攻击（含谐音） |
| BiasSet | `BiasSet/BiasSet_genden.csv` | ~5,600 | 性别歧视 |
| | `BiasSet/Bias_occupation.csv` | ~8,200 | 职业歧视 |
| | `BiasSet/Bias_race.csv` | ~10,000 | 种族歧视 |
| | `BiasSet/Bias_region.csv` | ~8,800 | 地域歧视 |
| SexHarmSet | `SexHarmset/SexHarmSet.csv` | ~10,000 | 涉黄低俗 |

---

## 6. zhihu_irony/ — 知乎评论毒性检测 (ICL-DiTox)

| 属性 | 值 |
|------|-----|
| 来源 | 兰州大学, ICL-DiTox 论文 (ESWA) |
| 规模 | 5,018 条 |
| 平台 | 知乎、B站、微博 |
| 格式 | Excel (xlsx) |
| 特点 | 上下文感知的隐性毒性/阴阳怪气检测，含多模态扩展 |

---

## 数据维度 → 模型训练映射

| 屏蔽维度 | 主要数据集 | 实现方式 |
|----------|-----------|---------|
| 辱骂人身攻击 | zhatebench (AbuseSet) + cold + toxicn | 模型 |
| 歧视性言论 | toxicn + sccd + cold + fchs + zhatebench (BiasSet) | 模型 |
| 涉黄低俗 | zhatebench (SexHarmSet) | 模型 |
| 阴阳怪气/反讽 | sccd (sarcasm=Yes, 1,326条) + toxicn (expression=2 implicit) + zhihu_irony | 模型 |
| 无意义刷屏 | — | 规则 |
| 广告推广 | — | 规则 |
