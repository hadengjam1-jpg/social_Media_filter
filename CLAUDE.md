# social_Media_filter — 中文社交媒体有害内容检测

## 项目概述
本项目汇集了三个中文社交媒体有害内容检测相关的子项目，用于研究和开发中文网络空间的毒性语言、网络欺凌和攻击性语言检测模型。

## 子项目结构

### 1. ToxiCN/ — 中文毒性语言细粒度检测
- 来源：ACL 2023 (main, long paper)，大连理工大学 DUTIR 团队
- 数据集：ToxiCN_1.0.csv，12k 条标注评论，来自知乎和贴吧
- 分类体系（Monitor Toxic Frame）：
  - Level I: 是否 toxic (0/1)
  - Level II: toxic_type — 非毒性(0)、一般攻击性语言(1)、仇恨言论(2)
  - Level III: target — LGBTQ、地域、性别、种族、其他
  - Level IV: expression — 非仇恨(0)、显式仇恨(1)、隐式仇恨(2)、举报(3)
- 基线模型：TKE (Toxic Knowledge Enhancement)，实现见 modeling_bert.py
- 词汇表：ToxiCN_ex/ToxiCN/lexicon/ 下有 general/LGBT/racism/region/sexism 分类词典
- 依赖：transformers 3.1.0

### 2. SCCD/ — 基于会话的中文网络欺凌检测
- 来源：COLING 2025，北京邮电大学 STAIR 团队
- 数据集：677 个会话、38,999 条评论，来自微博
- 标注维度：是否网络欺凌、欺凌程度（轻/中/重）、表达方式、是否讽刺、针对个人/群体、群体类型
- 数据文件：posts.csv, comments.csv, reposts.csv, users.csv

### 3. Chinese-offensive-language-detect/ — 中文攻击性语言检测 (ZHateBench)
- 检测 6 类有害言论：涉黄、辱骂（含谐音）、地域歧视、性别歧视、种族歧视、职业歧视
- 三个自建数据集：SexHarmSet, AbuseSet, BiasSet
- 使用 LLM 生成 harmful/safe 配对数据，每条关键词生成 10+10 条
- 模型：基于 hfl/chinese-macbert-base 微调，三个检测器 D1(涉黄)、D2(辱骂)、D3(偏见) + 集成学习
- 包含谐音检测：拼音转换 + Pinyin2Hanzi 还原
- Demo：Flask 后端 + Node.js + 前端

## 技术栈
- Python 3.10, PyTorch, Transformers
- 模型：BERT (macbert-base), 自定义 TKE 架构
- NLP 任务：文本分类、毒性检测、细粒度标注

## 关键文件路径
- 毒性数据集：ToxiCN/ToxiCN_1.0.csv
- TKE 模型实现：ToxiCN/modeling_bert.py
- 攻击性检测训练：Chinese-offensive-language-detect/train.py
- 攻击性检测 Demo：Chinese-offensive-language-detect/Demo/Flask/app.py
- SCCD 数据：SCCD/posts.csv, SCCD/comments.csv

---

## 当前项目：社交媒体言论过滤浏览器插件

### 项目目标
做一个浏览器插件，自动检测社交媒体（微博/知乎等）上的用户评论，识别有害/无意义言论并屏蔽。用于 AI Agent 学习班的 transformers 调库实战作业。

### 技术方案

**架构：浏览器插件 + 本地 Flask 模型服务**

```
网页评论 → 插件读取 DOM → POST localhost:5000 → 模型推理 → 返回结果 → 插件屏蔽/模糊
```

- 插件（JavaScript）：读写页面 DOM、拦截评论、发送请求
- 本地服务（Python Flask + PyTorch）：加载模型、推理预测
- 通信方式：HTTP，评论数据不出用户机器

**数据来源（现成，直接可用）：**
- ToxiCN：12k 条标注评论（知乎/贴吧）
- SCCD：38,999 条评论（微博），含会话级标注
- Chinese-offensive-language-detect：三个自建数据集（SexHarmSet, AbuseSet, BiasSet）

**候选模型：**
- 主选：`hfl/chinese-macbert-base`（与 Chinese-offensive-language-detect 一致）
- 可选：蒸馏/TinyBERT 级别（如需进一步减小体积）

### 分类体系：6 维度多标签（已定案）

**4 个模型维度 + 2 个规则维度，用户可自选屏蔽：**

| 维度 | 实现方式 | 数据来源 | 可靠性 |
|------|---------|---------|--------|
| 辱骂人身攻击 | 模型 | ZHateBench AbuseSet + COLD + ToxiCN | 高 |
| 歧视性言论 | 模型 | ToxiCN + SCCD + COLD + FCHSD（含地域/性别/种族/LGBTQ）| 高 |
| 涉黄低俗 | 模型 | ZHateBench SexHarmSet | 高 |
| 阴阳怪气/反讽 | 模型 | SCCD `sarcasm=Yes` (1,326条) + ToxiCN `expression=2` implicit | 中 |
| 无意义刷屏 | 规则 | 无需数据（连续重复、纯数字/表情、短文本模式匹配）| 高 |
| 广告推广 | 规则 | 无需数据（URL 检测、广告关键词）| 中 |

**不做但讨论过的维度：**
- 玩梗/用典识别：知识问题非分类问题，小模型做不了，答辩时可提"梗知识库 + 规则匹配"作为扩展方向
- 负能量检测：无标注数据，边界模糊，容易误杀

**插件设置面板设计：**
```
☑ 辱骂人身攻击      ← 模型
☑ 歧视性言论        ← 模型
☑ 涉黄低俗          ← 模型
☑ 阴阳怪气/反讽     ← 模型
☐ 无意义刷屏        ← 规则
☐ 广告推广          ← 规则
```

### 关键设计决策：延迟消除——"先藏后放"

防止用户刷到评论时出现"闪现再被屏蔽"：
1. 首屏批量预判：页面加载时一次性抓取全部评论 → 批量请求模型 → 统一屏蔽
2. 滚动增量拦截：`MutationObserver` 监听 DOM 变化 → 新评论插入时立即拦截 → 异步预测 → 用户滚动到可见区域前完成屏蔽
3. 批量推理延迟 ~100-200ms，远小于评论插入到用户滚动看到的时间差

### 设备限制
- ✅ 桌面端 Chrome/Edge 插件 + 本地服务：完全可行
- ❌ 手机浏览器：Chrome Android 不支持扩展，移动端无 Python 环境
- 🔮 未来扩展：ONNX 浏览器内推理实现无依赖安装

### 与其他选题对比
- 反馈自动分配：缺数据 → 不推荐
- 合同风险分析：长文本 + 小模型不够用 → 不推荐
- 言论过滤：数据现成 + 短文本分类 + 小模型友好 → 最优选择

### 协作方式
- 默认只给建议、讨论方案
- 用户明确说"操作"时才动手改代码
- 先讨论后执行
