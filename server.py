"""
本地推理服务 —— 5 维模型 HTTP API

启动: python server.py
接口: POST /predict  {"texts": ["评论1", "评论2", ...]}
返回: {"results": [{"attack":0.1,"region":0.02,...}, ...]}
"""
import os
import json
import numpy as np
import torch
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from transformers import AutoTokenizer, AutoModelForSequenceClassification

os.environ["DISABLE_SAFETENSORS_CONVERSION"] = "true"
import transformers.modeling_utils as _mm
_mm.check_torch_load_is_safe = lambda: None

MODEL_DIR = "outputs/final"
BATCH_SIZE = 64
MAX_LEN = 128
THRESHOLD = 0.5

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

with open(os.path.join(MODEL_DIR, "label_config.json")) as f:
    LABELS = json.load(f)["labels"]

print(f"模型已加载, device={device}, labels={LABELS}")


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
                result[name] = round(float(probs[j][k]), 4)
                result[name + "_toxic"] = bool(probs[j][k] > THRESHOLD)
            all_preds.append(result)

    return {"results": all_preds}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=5000)
