# Docker 部署 —— 社交媒体言论过滤 API
FROM python:3.10-slim

WORKDIR /app

# 复制依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制模型和代码
COPY server.py .
COPY outputs/final ./outputs/final
COPY label_config.json ./outputs/final/label_config.json 2>/dev/null || true

# 环境变量：可配置 API Key
ENV API_KEY="" \
    MODEL_DIR="outputs/final"

EXPOSE 5000

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "5000"]
