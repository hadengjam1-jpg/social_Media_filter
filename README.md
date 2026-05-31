# 社交媒体言论过滤

浏览器插件 + 本地模型推理，自动检测知乎评论区的有害言论并模糊屏蔽。

## 功能

- **5 维检测**：人身攻击、地域歧视、种族歧视、性别对立、阴阳怪气
- **知乎适配**：支持首页/回答页、内嵌评论区、悬浮评论框三种场景
- **可视化**：右下角指示灯显示状态，F12 控制台输出详细日志
- **可配置**：插件面板可开关每个维度的屏蔽

## 环境

- **Python** ≥ 3.10
- **PyTorch** ≥ 2.0 (GPU 推荐，CPU 也可)
- **Edge/Chrome** 浏览器

```bash
pip install -r requirements.txt
```

## 项目结构

```
├── train.py                    # 训练脚本
├── server.py                   # FastAPI 推理服务
├── requirements.txt            # Python 依赖
│
├── dataset/
│   ├── train_data.xlsx         # 训练集 (14,944 条，Excel 可编辑)
│   ├── train_data.csv          # 训练集 CSV 备份
│   ├── train_data_info.txt     # 训练数据说明
│   └── comment/                # 原始数据集（供参考，不参与训练）
│
├── extension/                  # 浏览器插件
│   ├── manifest.json           # 插件配置
│   ├── content.js              # 核心：DOM 抓取 + 调用服务 + 模糊屏蔽
│   ├── popup.html              # 设置面板
│   └── popup.js                # 设置逻辑
│
├── outputs/final/              # 训练好的模型
├── hf_cache/                   # 预训练模型缓存（不上传）
└── social_media_photo/         # 开发截图
```

## 快速开始

### 1. 启动推理服务

```bash
python server.py
```

服务启动在 `http://127.0.0.1:5000`。

API 格式：
```
POST /predict
{"texts": ["评论1", "评论2", ...]}
→ {"results": [{"attack":0.02, "attack_toxic":false, ...}, ...]}
```

### 2. 安装浏览器插件

**Edge**：
1. 打开 `edge://extensions/`
2. 开启"开发人员模式"
3. 点击"加载解压缩的扩展" → 选择 `extension/` 文件夹

**Chrome**：
1. 打开 `chrome://extensions/`
2. 同上步骤

### 3. 使用

1. 打开知乎任意页面
2. 右下角指示灯变绿 → 评论已检测
3. 有害评论自动模糊，点击可查看原文
4. 点击插件图标可开关各维度

### 快捷键

| 快捷键 | 功能 |
|--------|------|
| `Alt+Shift+F` | 手动触发扫描 |
| `Alt+Shift+Z` | 清空记录重新扫描 |

## 训练模型

### 训练数据

`dataset/train_data.xlsx`（Excel 格式，方便编辑）：

| 列 | 说明 |
|----|------|
| `text` | 评论文本 |
| `label_attack` | 人身攻击 (0/1) |
| `label_region` | 地域歧视 (0/1) |
| `label_race` | 种族歧视 (0/1) |
| `label_gender` | 性别对立 (0/1) |
| `label_sarcasm` | 阴阳怪气 (0/1) |
| `mask_*` | 该条是否对该维度计算 loss (0/1) |

数据来源：
- **ToxiCN** (12,011 条)：大连理工 ACL 2023，贡献全部 5 维
- **知乎阴阳怪气** (2,933 条)：兰州大学 ESWA，仅贡献 sarcasm 维度

训练方式：masked loss，每条样本只对 `mask=1` 的维度计算 loss。

### 开始训练

```bash
python train.py
```

训练参数可在 `train.py` 顶部修改（`MAX_LEN`, `BATCH_SIZE`, `EPOCHS` 等）。

模型输出到 `outputs/final/`。

## 模型

| 项目 | 值 |
|------|-----|
| 基座 | `hfl/chinese-macbert-base` |
| 输出 | 5 标签多标签分类 (sigmoid) |
| 当前 F1 | macro ≈ 63% |
| 瓶颈 | 训练数据量（~15k 条） |

## 注意事项

- 模型 128 tokens 截断，超长评论尾部会被丢弃
- 插件依赖本地服务 `127.0.0.1:5000`，需先启动 `server.py`
- 扩展重载后需刷新知乎页面，否则 `chrome.storage` 会失效
- `hf_cache/` 已加入 `.gitignore`。`train.py` 和 `server.py` 首次运行时，transformers 会自动下载预训练模型（~400MB）到此目录