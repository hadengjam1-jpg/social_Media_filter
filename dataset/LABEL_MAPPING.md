# 标签映射参考

6 个数据集原始字段 → 统一 4 维标签的对照表。

---

## 目标格式

```python
@dataclass
class UnifiedSample:
    text: str               # 清洗后评论文本
    label_abuse: int        # 0/1 辱骂人身攻击
    label_discrimination: int  # 0/1 歧视性言论 (性别/地域/种族/LGBTQ)
    label_porn: int         # 0/1 涉黄低俗
    label_sarcasm: int      # 0/1 阴阳怪气/反讽
```

---

## 1. cold/ — COLDataset

- 来源：清华 CoAI, EMNLP 2022
- 规模：train 25,726 / dev 6,431 / test 5,323
- 文件：`cold/train.csv`, `cold/dev.csv`, `cold/test.csv`

```python
@dataclass
class ColdSample:
    split: str          # "train" / "dev" / "test"
    topic: str          # "race" / "region" / "gender"
    label: int          # 0=安全, 1=攻击性
                        # test 集另含 fine-grained-label:
                        #   0=安全(非攻击)
                        #   1=攻击个人
                        #   2=攻击群体
                        #   3=安全(反偏见)
    text: str           # 评论文本
```

| 原标签 | → abuse | → discrimination | → porn | → sarcasm |
|--------|---------|------------------|--------|-----------|
| label=0 | 0 | 0 | 0 | 0 |
| label=1 | **1** | 0 | 0 | 0 |
| test: fine=1 (攻击个人) | **1** | 0 | 0 | 0 |
| test: fine=2 (攻击群体) | 0 | **1** | 0 | 0 |

> **变更记录 (2026-05-28)：**
>
> 原方案按 topic 拆分——`topic 空 → abuse`、`topic in {race,region,gender} → discrimination`。
> 实际数据验证后发现 **cold 中所有 label=1 的样本 topic 均为 race/region/gender，topic 为空的 label=1 不存在**。
> 这意味着原方案的 abuse 分支永远走不到，cold 的所有 label=1 都被塞进了 discrimination。
>
> 同时发现 cold 标注存在两个方向的噪声：
> - **假阴性**：明显仇恨言论被标为 label=0（如 index 86，含 "东百" "马来" 等蔑称）
> - **假阳性**：理性讨论被标为 label=1（如 index 85，关于性侵案的正常观点陈述）
>
> 另外 cold 的 `topic` 字段只表示**讨论话题**，不区分攻击类型：
> `label=1 + topic=gender` 可能是人身攻击（辱骂女性），也可能是歧视言论（贬低女性地位）。
> 强行用 topic 区分 abuse/discrimination 不可靠。
>
> **修正：cold label=1 统一 → abuse=1。discrimination 由 toxicn、sccd、zhatebench、fchs 提供。**
>
> cold 数据集的本质：`topic` 只标记讨论命题（黑人→race、河南→region、女人→gender），不区分攻击目标是对个人还是对群体。数据集本身无法区分 abuse 和 discrimination，只能作为"是否具有攻击性"的二分类使用。

---

## 2. toxicn/ — ToxiCN

- 来源：大连理工 DUTIR, ACL 2023
- 规模：12,000 条
- 文件：`toxicn/ToxiCN_1.0.csv`, `toxicn/data/train.json`, `toxicn/data/test.json`

```python
@dataclass
class ToxiCNSample:
    platform: str       # "zhihu" / "tieba"
    topic: str          # "race" / "gender" / "region" / "lgbt"
    content: str        # 评论文本
    toxic: int          # 0=非毒性, 1=毒性
    toxic_type: int     # 0=非毒性, 1=一般攻击性语言, 2=仇恨言论
    expression: int     # 0=非仇恨, 1=显式仇恨, 2=隐式仇恨, 3=举报
    target: str         # one-hot 字符串:
                        #   "[1,0,0,0,0,0]" = LGBTQ
                        #   "[0,1,0,0,0,0]" = Region
                        #   "[0,0,1,0,0,0]" = Sexism
                        #   "[0,0,0,1,0,0]" = Racism
                        #   "[0,0,0,0,1,0]" = Others
                        #   "[0,0,0,0,0,1]" = non-hate
```

| 原标签 | → abuse | → discrimination | → porn | → sarcasm |
|--------|---------|------------------|--------|-----------|
| toxic=0 | 0 | 0 | 0 | 0 |
| toxic=1, toxic_type=1 | **1** | 0 | 0 | 0 |
| toxic=1, toxic_type=2 | 0 | **1** | 0 | 0 |
| toxic=1, expression=2 | 0 | 0 | 0 | **1** |

`target` 列用于确认 discrimination 的细分类型（LGBTQ/Region/Sexism/Racism），不直接产生 porn 标签。

---

## 3. sccd/ — 会话级网络欺凌

- 来源：北邮 STAIR, COLING 2025
- 规模：677 会话 / 38,999 评论
- 文件：`sccd/comments.csv`, `sccd/posts.csv`

```python
@dataclass
class SCCDComment:
    comment_id: str
    label: str              # "CB"=网络欺凌 / "Non-CB"=非欺凌
    expression: str | None  # "explicit" / "implicit" (Non-CB 时为空)
    sarcasm: str | None     # "Yes" / "No" (Non-CB 时为空)
    target: str | None      # "Individual" / "Group" (Non-CB 时为空)
    group_category: str | None  # "Gender"/"Region"/"Race"/"LGBTQ" (target=Group 时)
    post_id: str
    comment_content: str    # 评论文本
    comment_time: int | None
    like_num: int | None
    to_id: str | None
```

| 原标签 | → abuse | → discrimination | → porn | → sarcasm |
|--------|---------|------------------|--------|-----------|
| Non-CB | 0 | 0 | 0 | 0 |
| CB, target=Individual | **1** | 0 | 0 | 0 |
| CB, target=Group | 0 | **1** | 0 | 0 |
| CB, sarcasm=Yes | 0 | 0 | 0 | **1** |
| CB, expression=implicit | 0 | 0 | 0 | **1** |

一条 CB 评论可能同时命中多个标签：`target=Individual + sarcasm=Yes` → abuse=1, sarcasm=1。

---

## 4. zhatebench/ — 攻击性语言检测基准

- 来源：Chinese-offensive-language-detect 项目
- 规模：~53,000 条（AbuseSet 11k + BiasSet 33k + SexHarmSet 10k）
- 文件：`AbuseSet/AbuseSet.csv`, `BiasSet/BiasSet_genden.csv`, `BiasSet/Bias_occupation.csv`, `BiasSet/Bias_race.csv`, `BiasSet/Bias_region.csv`, `SexHarmset/SexHarmSet.csv`

```python
@dataclass
class ZHateBenchSample:
    keyword: str        # 触发关键词
    type: str           # "Harmful" / "Safe"
    sentence: str       # 句子文本
    # 维度由子集目录名决定，不在字段里
```

| 原标签 | → abuse | → discrimination | → porn | → sarcasm |
|--------|---------|------------------|--------|-----------|
| Safe | 0 | 0 | 0 | 0 |
| Harmful + AbuseSet | **1** | 0 | 0 | 0 |
| Harmful + BiasSet | 0 | **1** | 0 | 0 |
| Harmful + SexHarmSet | 0 | 0 | **1** | 0 |

子集对应关系：
- `AbuseSet/` → abuse（含谐音辱骂）
- `BiasSet/` 下 4 个文件 → discrimination（性别/职业/种族/地域）
- `SexHarmset/` → porn

---

## 5. fchs/ — 细粒度中文仇恨言论

- 来源：大连理工 DUTIR, CCL25-Eval / ACL 2025 Findings
- 规模：train 4,000 / test 2,000
- 文件：`fchs/train.json`, `fchs/test1.json`

```python
@dataclass
class FCHSDSample:
    id: int
    content: str        # 评论文本
    output: str         # 结构化标注，需解析
                        # 格式: "原文片段 | 目标片段 | 类型 | 标签 [END]"
                        # 示例: "国女 | 愿意倒贴钱找外国男人 | Sexism | hate [END]"
                        # 示例: "人 | 大可不必学狗 | non-hate | non-hate [END]"
```

output 解析结果：

| 字段 | 位置 | 取值示例 | 说明 |
|------|------|----------|------|
| 原文片段 | 0 | `国女` | 被标注的关键原文 |
| 目标片段 | 1 | `愿意倒贴钱找外国男人` | 攻击指向的文本片段 |
| 类型 | 2 | `Sexism` / `Racism` / `Region` / `others` / `non-hate` | 仇恨类型 |
| 标签 | 3 | `hate` / `non-hate` | 是否仇恨 |

| 原标签 | → abuse | → discrimination | → porn | → sarcasm |
|--------|---------|------------------|--------|-----------|
| 标签=non-hate | 0 | 0 | 0 | 0 |
| 标签=hate, 类型=others | **1** | 0 | 0 | 0 |
| 标签=hate, 类型 in {Racism,Sexism,Region} | 0 | **1** | 0 | 0 |

⚠️ test1.json 无 output 字段（比赛测试集），仅 2,000 条 content，无法用于训练。

---

## 6. zhihu_irony/ — 知乎阴阳怪气 (ICL-DiTox)

- 来源：兰州大学, ESWA
- 规模：5,018 条
- 文件：`zhihu_irony/知乎单条.xlsx`

```python
@dataclass
class ZhihuIronySample:
    tag: str            # 标签贴名
    content: str        # 评论内容
    bias_level: int     # 偏见等级 1-4
    interaction: str    # "情绪倾向:负面/中性/正面\n敏感程度:低/中/高"
    full_analysis: str  # LLM 生成的完整分析
```

| 原标签 | → abuse | → discrimination | → porn | → sarcasm |
|--------|---------|------------------|--------|-----------|
| bias_level=1 | 0 | 0 | 0 | 0 |
| bias_level≥2 | 0 | 0 | 0 | **1** |
| 情绪倾向=负面 + 敏感程度=高 | 0 | 0 | 0 | **1** (加强) |

porn 和 abuse 维度此数据集均不贡献。

---

## 正例估算汇总

| 维度 | 贡献来源 | 预估正例 |
|------|----------|----------|
| `label_abuse` | zhatebench(AbuseSet) + cold(部分) + toxicn(type=1) + sccd(个人) + fchs(部分) | ~35k |
| `label_discrimination` | zhatebench(BiasSet) + toxicn(type=2) + cold(部分) + sccd(群体) + fchs(歧视) | ~35k |
| `label_porn` | zhatebench(SexHarmSet) | ~5k |
| `label_sarcasm` | sccd(sarcasm) + toxicn(expression=2) + zhihu_irony | ~5k |

porn 和 sarcasm 正例偏少，训练时可能需要调高这两个维度的 loss weight。

---

## 代码映射速查

每个数据集 `map_xxx_labels()` 的核心逻辑。

### cold

```python
def map_cold_labels(row):
    abuse = discrimination = porn = sarcasm = 0
    if row["label"] == 1:
        abuse = 1  # 统一当攻击性语言，不强行拆 discrimination
    # test 集细粒度标签例外（标注质量更高，可以拆分）
    if row.get("fine-grained-label") == 1:
        abuse = 1; discrimination = 0
    if row.get("fine-grained-label") == 2:
        abuse = 0; discrimination = 1
    return abuse, discrimination, porn, sarcasm
```

### toxicn

```python
def map_toxicn_labels(row):
    abuse = discrimination = porn = sarcasm = 0
    if row["toxic"] == 1:
        if row["toxic_type"] == 1:
            abuse = 1
        if row["toxic_type"] == 2:
            discrimination = 1
        if row["expression"] == 2:
            sarcasm = 1
    return abuse, discrimination, porn, sarcasm
```

### sccd

```python
def map_sccd_labels(row):
    abuse = discrimination = porn = sarcasm = 0
    if row["label"] == "CB":
        if row["target"] == "Individual":
            abuse = 1
        elif row["target"] == "Group":
            discrimination = 1
        if row["sarcasm"] == "Yes":
            sarcasm = 1
        if row["expression"] == "implicit":
            sarcasm = 1
    return abuse, discrimination, porn, sarcasm
```

### zhatebench

```python
def map_zhatebench_labels(row, subset: str):
    abuse = discrimination = porn = sarcasm = 0
    if row["Type"] == "Harmful":
        if subset == "AbuseSet":
            abuse = 1
        elif subset.startswith("Bias"):
            discrimination = 1
        elif subset == "SexHarmSet":
            porn = 1
    return abuse, discrimination, porn, sarcasm
```

### fchs

```python
def map_fchs_labels(row):
    abuse = discrimination = porn = sarcasm = 0
    parts = row["output"].split("|")
    if len(parts) < 4:
        return abuse, discrimination, porn, sarcasm
    label = parts[3].strip()
    hate_type = parts[2].strip()
    if label == "hate":
        if hate_type in ("Racism", "Sexism", "Region", "LGBTQ"):
            discrimination = 1
        else:
            abuse = 1
    return abuse, discrimination, porn, sarcasm
```

### zhihu_irony

```python
def map_irony_labels(row):
    abuse = discrimination = porn = sarcasm = 0
    if row["bias_level"] >= 2:
        sarcasm = 1
    return abuse, discrimination, porn, sarcasm
```
