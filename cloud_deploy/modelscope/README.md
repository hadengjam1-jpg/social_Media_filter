# ModelScope 魔搭 · 云端部署指南

将模型部署到 ModelScope 创空间，浏览器插件直接调用云端 API，无需本地跑模型。

---

## 目录结构

```
cloud_deploy/modelscope/
├── app.py              # Gradio 应用（UI + REST API）
├── requirements.txt    # Python 依赖
├── prep_model.sh       # 模型文件准备脚本
├── README.md           # 本文件
└── model/              # ← 放训练好的模型（见下方步骤）
    ├── model.safetensors   (391MB)
    ├── config.json
    ├── tokenizer.json
    ├── tokenizer_config.json
    ├── vocab.txt
    └── label_config.json
```

---

## 部署步骤（约 10 分钟）

### 0. 前提

- 模型已训练完成（`outputs/final/` 下有内容）
- 注册 [ModelScope 账号](https://www.modelscope.cn)

### 1. 准备模型文件

```bash
# 在项目根目录执行
bash cloud_deploy/modelscope/prep_model.sh
```

会自动把 `outputs/final/` 下的模型文件复制到 `cloud_deploy/modelscope/model/`。

### 2. 创建创空间

1. 登录 [ModelScope](https://www.modelscope.cn) → 点击右上角头像 → **创空间**
2. 点击 **创建创空间**
   - **空间名称**：`toxic-filter`（或任意名称）
   - **空间类型**：**Gradio**
   - **硬件规格**：免费 GPU（A10）即可
   - **可见性**：公开（免费额度需要公开空间）
3. 点击 **创建**

### 3. 上传文件

创建成功后，你会看到一个 Git 仓库地址，如：
```
https://oauth2:YOUR_TOKEN@www.modelscope.cn/your_name/toxic-filter.git
```

在命令行操作：

```bash
cd cloud_deploy/modelscope

# 克隆空间仓库（注意不是 clone 到子目录，是单独拉下来）
git clone https://oauth2:YOUR_TOKEN@www.modelscope.cn/your_name/toxic-filter.git /tmp/ms_space
cp app.py requirements.txt /tmp/ms_space/
cp -r model /tmp/ms_space/

cd /tmp/ms_space

# 大文件用 LFS 追踪
git lfs track "model/*.safetensors"
git add .gitattributes app.py requirements.txt model/
git commit -m "部署言论过滤 API"
git push
```

> **注意**：`model.safetensors` 约 391MB，用 Git LFS 上传需要几分钟，耐心等待。

### 4. 等待部署

推送完成后，ModelScope 会自动构建部署。去创空间页面查看状态：
- 🟡 **构建中** → 等 2-3 分钟
- 🟢 **运行中** → 部署完成 ✅

部署成功后你会得到一个 URL：
```
https://your_name.toxic-filter.modelscope.cn
```

### 5. 验证 API

浏览器打开上面的 URL，应该能看到检测 UI。用 curl 测试 API：

```bash
curl -X POST https://your_name.toxic-filter.modelscope.cn/api/predict \
  -H "Content-Type: application/json" \
  -d '{"data": ["你这个废物\n今天天气真好"]}'
```

---

## 修改浏览器插件

### content.js

第 7 行改 API 地址，并修改 `predict` 函数适配 Gradio 格式：

```javascript
// 第 7 行
const API_URL = "https://your_name.toxic-filter.modelscope.cn/api/predict";

// 替换原来的 predict 函数
async function predict(texts) {
  const res = await fetch(API_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ data: [texts.join("\n")] }),
  });
  if (!res.ok) throw new Error("HTTP " + res.status);
  const json = await res.json();
  // Gradio 返回格式：{ data: [jsonString], is_generating: false }
  const result = JSON.parse(json.data[0]);
  return result.results;
}
```

### manifest.json

第 8 行加上 ModelScope 域名：

```json
"host_permissions": [
  "https://www.zhihu.com/*",
  "https://your_name.toxic-filter.modelscope.cn/*"
]
```

---

## 本地测试（部署前）

先在本地跑起来确认没问题：

```bash
cd cloud_deploy/modelscope
pip install -r requirements.txt
python app.py
```

浏览器打开 `http://127.0.0.1:7860` 就能看到 UI 并测试。

---

## 注意事项

| 项 | 说明 |
|----|------|
| **冷启动** | 首次请求 ~5-10s（加载模型到 GPU），后续 ~10ms |
| **免费额度** | 公开空间每日有免费 GPU 时长，超限后排队或降级 CPU |
| **模型大小** | ~391MB，上传需几分钟，务必用 LFS |
| **国内访问** | ModelScope 是国内站，延迟低，无需备案 |
| **鉴权** | 当前无鉴权，URL 不要公开传播 |

---

## 费用估算

| 使用量 | 费用 |
|--------|------|
| 个人日常（~100次/天） | 免费 |
| 小群体（~1000次/天） | 免费额度可能够，不够可升配 |
| 大流量 | 转阿里云 GPU 实例（~3元/小时） |
