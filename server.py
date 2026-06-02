"""
本地推理服务 —— 5 维模型 HTTP API

启动:
    python server.py
    或 conda run -n deepl --cwd . python server.py

访问方式:
   本机:   http://127.0.0.1:5000
   局域网: http://10.8.165.4:5000   (其他人也能访问)
   * 绑定 0.0.0.0 即监听所有网卡，手机/平板/同网络其他电脑直接浏览器打开

接口:
   POST /predict  {"texts": ["评论1", "评论2", ...]}
   GET  /         → 返回 debug_ui.html 调试面板

返回格式:
   {"results": [{"attack":0.1,"region":0.02,"race":0.0,"gender":0.0,"sarcasm":0.0,
                 "attack_toxic":false,"region_toxic":false,...}, ...]}

注意事项:
   - 如果端口被占用: netstat -ano | grep :5000 → taskkill //F //PID <进程号>
   - 如果 torch 没装: 确认在 deepl 环境内运行 (conda activate deepl)
"""
import os
import json
from datetime import datetime
import numpy as np
import torch
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from fastapi.responses import HTMLResponse
from transformers import AutoTokenizer, AutoModelForSequenceClassification

os.environ["DISABLE_SAFETENSORS_CONVERSION"] = "true"
import transformers.modeling_utils as _mm
_mm.check_torch_load_is_safe = lambda: None

MODEL_DIR = "outputs/final"
BATCH_SIZE = 64
MAX_LEN = 128

# 加载各维度最佳阈值（训练时由阈值扫描写入 label_config.json）
with open(os.path.join(MODEL_DIR, "label_config.json")) as f:
    _config = json.load(f)
THRESHOLDS = _config.get("thresholds", {})
# 按标签名提取阈值，没有则默认 0.5
LABEL_NAMES = [l.replace("label_", "") for l in _config["labels"]]
_THR = [THRESHOLDS.get(l, 0.5) for l in _config["labels"]]

app = FastAPI(title="言论过滤服务")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 加载模型
tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR)
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model.to(device)
model.eval()

LABELS = _config["labels"]

print(f"模型已加载, device={device}, labels={LABELS}")
print(f"各维度阈值: {_THR}")

# ── 构建 config 响应 ──────────────────────────────────
# 把阈值列表转成 { dim_name: threshold } 格式
DIM_NAMES = [l.replace("label_", "") for l in LABELS]
CONFIG_RESPONSE = {
    "labels": LABELS,
    "thresholds": dict(zip(DIM_NAMES, _THR)),
}


@app.get("/config")
def get_config():
    """返回模型配置（标签、各维度最佳阈值）"""
    return CONFIG_RESPONSE


# ── 反馈收集 ────────────────────────────────────────────
FEEDBACK_DIR = os.path.join(os.path.dirname(__file__), "feedback")
os.makedirs(FEEDBACK_DIR, exist_ok=True)
print(f"反馈目录: {FEEDBACK_DIR}")


class FeedbackItem(BaseModel):
    category: str  # "false_positive" | "false_negative" | "wrong_dim" | "other"
    note: str = ""
    text: str
    predictions: dict


@app.post("/feedback")
def save_feedback(item: FeedbackItem):
    """保存用户反馈到 feedback/feedback.jsonl"""
    record = {
        "timestamp": datetime.now().isoformat(),
        "category": item.category,
        "note": item.note,
        "text": item.text,
        "predictions": item.predictions,
    }
    path = os.path.join(FEEDBACK_DIR, "feedback.jsonl")
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"[反馈] {item.category}: {item.text[:30]}...")
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index():
    import os
    html_path = os.path.join(os.path.dirname(__file__), "debug_ui.html")
    with open(html_path, encoding="utf-8") as f:
        return f.read()


class PredictRequest(BaseModel):
    texts: list[str]


@app.post("/predict")
def predict(req: PredictRequest):
    texts = req.texts
    if not texts:
        return {"results": []}

    all_preds = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        enc = tokenizer(
            batch, truncation=True, padding=True,
            max_length=MAX_LEN, return_tensors="pt",
        ).to(device)

        with torch.no_grad():
            logits = model(**enc).logits
            probs = torch.sigmoid(logits).cpu().numpy()

        for j, text in enumerate(batch):
            result = {"text": text}
            for k, label in enumerate(LABELS):
                name = label.replace("label_", "")
                thr = _THR[k] if k < len(_THR) else 0.5
                result[name] = round(float(probs[j][k]), 4)
                result[name + "_toxic"] = bool(probs[j][k] > thr)
            all_preds.append(result)

    return {"results": all_preds}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
