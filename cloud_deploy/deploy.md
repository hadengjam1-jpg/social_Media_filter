# 云端部署指南

## 前提
- 模型已训练完成，保存在 `outputs/final/`
- 安装好 Docker（服务器端）

---

## 1. 构建 Docker 镜像

```bash
# 在项目根目录执行
docker build -t toxic-filter:latest -f cloud_deploy/Dockerfile .
```

## 2. 推送到镜像仓库（可选）

```bash
docker tag toxic-filter:latest your-registry/toxic-filter:latest
docker push your-registry/toxic-filter:latest
```

## 3. 在服务器上运行

```bash
docker run -d \
  --name toxic-filter \
  --restart unless-stopped \
  -p 5000:5000 \
  -e API_KEY="your-secret-key" \
  toxic-filter:latest
```

不带 API Key 则为开放访问（仅建议内网/测试）：

```bash
docker run -d --name toxic-filter --restart unless-stopped -p 5000:5000 toxic-filter:latest
```

## 4. 验证部署

```bash
curl -X POST http://你的服务器IP:5000/predict \
  -H "Content-Type: application/json" \
  -d '{"texts": ["你这个废物"]}'
```

---

## 部署平台推荐

### 低成本入门（个人用）

| 平台 | 配置 | 价格 | 备注 |
|------|------|------|------|
| 阿里云轻量 | 2C2G | ~68元/月 | 够用，延迟低 |
| 腾讯云轻量 | 2C4G | ~90元/月 | 推荐，4G 内存跑模型更稳 |
| Vultr | 2C4G | $12/月 | 海外免备案，国内延迟 ~100ms |

### 生产级（多用户）

| 平台 | 配置 | 价格 | 备注 |
|------|------|------|------|
| 阿里云 GPU | T4 竞价 | ~3元/小时 | 推理快 20 倍 |
| 腾讯云 TIR | TI-ONE 平台 | 按量付费 | 自带模型服务框架 |

---

## 拓展需要改的代码

### extension/content.js

```javascript
// 第 7 行
const API_URL = "http://127.0.0.1:5000/predict";
// 改成 ↓
const API_URL = "https://你的域名.com/predict";
```

加上 API Key（如果需要鉴权）：
```javascript
async function predict(texts) {
  const res = await fetch(API_URL, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": "your-secret-key",  // 新增
    },
    body: JSON.stringify({ texts }),
  });
}
```

### extension/manifest.json

```json
{
  "host_permissions": [
    "https://www.zhihu.com/*",
    "https://你的域名.com/*"      // 新增
  ]
}
```
