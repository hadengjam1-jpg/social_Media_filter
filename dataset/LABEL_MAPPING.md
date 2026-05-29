# 标签映射参考

各数据集原始字段 → 统一 5 维标签的对照表。

---

## 目标格式

| 维度 | 字段名 | 说明 |
|------|--------|------|
| 人身攻击 | `label_attack` | 辱骂、人身攻击、骂个体 |
| 地域歧视 | `label_region` | 针对地域的歧视/蔑称 |
| 种族歧视 | `label_race` | 针对种族/民族的歧视 |
| 性别对立 | `label_gender` | 性别攻击、男女对立、LGBTQ 歧视 |
| 阴阳怪气 | `label_sarcasm` | 反讽、阴阳怪气、隐晦表达 |

**不做（由平台负责）：**
- 涉黄低俗 → 平台已有内容审核
- 无意义刷屏 → 规则处理
- 广告推广 → 规则处理

---

## 1. toxicn/ — ToxiCN（主力数据集）

- 来源：大连理工 DUTIR, ACL 2023
- 规模：12,011 条
- 文件：`toxicn/ToxiCN_1.0.csv`

| 原标签 | → attack | → region | → race | → gender | → sarcasm |
|--------|----------|----------|--------|----------|-----------|
| toxic=0 | 0 | 0 | 0 | 0 | 0 |
| toxic=1, type=1 (一般攻击性语言) | **1** | 0 | 0 | 0 | 0 |
| toxic=1, type=2, target=Region | 0 | **1** | 0 | 0 | 0 |
| toxic=1, type=2, target=Racism | 0 | 0 | **1** | 0 | 0 |
| toxic=1, type=2, target=Sexism | 0 | 0 | 0 | **1** | 0 |
| toxic=1, type=2, target=LGBTQ | 0 | 0 | 0 | **1** | 0 |
| toxic=1, expression=2 (隐式仇恨) | 0 | 0 | 0 | 0 | **1** |

target 列 one-hot 解析：
```
[1,0,0,0,0,0] = LGBTQ
[0,1,0,0,0,0] = Region
[0,0,1,0,0,0] = Sexism
[0,0,0,1,0,0] = Racism
[0,0,0,0,1,0] = Others → type=1 时归入 attack
[0,0,0,0,0,1] = non-hate
```
target 可能是多标签（如 [0,0,1,1,0,0] = sexism+racism），支持一条命中多个维度。

---

## 2. zhihu_irony/ — 知乎阴阳怪气

- 来源：兰州大学, ESWA
- 规模：2,933 条
- 文件：`zhihu_irony/unified_zhihu_irony.csv`

| 原标签 | → attack | → region | → race | → gender | → sarcasm |
|--------|----------|----------|--------|----------|-----------|
| bias_level<4 且 full_analysis 无关键词 | 0 | 0 | 0 | 0 | 0 |
| bias_level≥4 | 0 | 0 | 0 | 0 | **1** |
| full_analysis 含 讽刺/阴阳/戏谑 | 0 | 0 | 0 | 0 | **1** |

仅贡献 sarcasm 维度，其余全 0。

---

## 3. 已弃用数据集

### zhatebench/ — LLM 生成的数据
- 弃用原因：LLM 生成，模板句式不自然，"蔑称+赞美/学术语境"与现实评论区差距大。经 500 条人工审核确认质量差。

### cold/ — COLDataset
- 弃用原因：`topic` 字段只标注讨论话题，不能区分攻击类型。假阴性/假阳性均有。只能做二分类。

### fchs/
- 弃用原因：仅 4,000 条，类型=others 无法进一步拆分，暂不使用。

### sccd/
- 暂不使用。sarcasm=Yes (1,326 条) 可后续补充。

---

## 正例估算

| 维度 | 贡献来源 | 正例数 |
|------|----------|--------|
| `label_attack` | toxicn (type=1) | 816 |
| `label_region` | toxicn (type=2, target=Region) | ~1,300 |
| `label_race` | toxicn (type=2, target=Racism) | ~1,900 |
| `label_gender` | toxicn (type=2, target=Sexism/LGBTQ) | ~2,900 |
| `label_sarcasm` | toxicn (expression=2) + zhihu_irony | ~3,700 |

---

## 代码映射速查

### toxicn

```python
import ast

def parse_target(target_str):
    """解析 one-hot 字符串 → target 类型集合"""
    arr = ast.literal_eval(target_str)
    mapping = ['lgbtq', 'region', 'sexism', 'racism', 'others', 'non_hate']
    result = set()
    for i, val in enumerate(arr):
        if val == 1 and i < len(mapping):
            result.add(mapping[i])
    return result

def map_toxicn_labels(row):
    attack = region = race = gender = sarcasm = 0
    if row["toxic"] != 1:
        return attack, region, race, gender, sarcasm

    if row["toxic_type"] == 1:
        attack = 1
    if row["toxic_type"] == 2:
        targets = parse_target(row["target"])
        if "region" in targets:
            region = 1
        if "racism" in targets:
            race = 1
        if "sexism" in targets or "lgbtq" in targets:
            gender = 1
        if "others" in targets or (not targets):
            attack = 1
    if row["expression"] == 2:
        sarcasm = 1
    return attack, region, race, gender, sarcasm
```

### zhihu_irony

```python
def map_irony_labels(row):
    attack = region = race = gender = sarcasm = 0
    if row["bias_level"] >= 4:
        sarcasm = 1
    analysis = row.get("full_analysis", "")
    if isinstance(analysis, str):
        if any(k in analysis for k in ["讽刺", "阴阳", "戏谑"]):
            sarcasm = 1
    return attack, region, race, gender, sarcasm
```
