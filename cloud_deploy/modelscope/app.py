"""
ModelScope 创空间部署 —— 社交媒体言论过滤 API

使用 Gradio 框架（ModelScope 原生支持，免费 GPU 推理）
同时暴露 REST API 供浏览器插件调用。
"""
import os
import json
import numpy as np
import torch
import gradio as gr
from transformers import AutoTokenizer, AutoModelForSequenceClassification

os.environ["DISABLE_SAFETENSORS_CONVERSION"] = "true"
import transformers.modeling_utils as _mm
_mm.check_torch_load_is_safe = lambda: None

# ============================================================
# 模型路径：部署时模型文件放在 model/ 目录下
# ============================================================
MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model")
BATCH_SIZE = 64
MAX_LEN = 128
THRESHOLD = 0.5

# 标签配置
LABEL_NAMES = {
    "attack": "人身攻击",
    "region": "地域歧视",
    "race": "种族歧视",
    "gender": "性别对立",
    "sarcasm": "阴阳怪气",
}
LABEL_COLS = [f"label_{k}" for k in LABEL_NAMES]

# ============================================================
# 加载模型
# ============================================================
print(f"正在加载模型: {MODEL_DIR}")
tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR)
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model.to(device)
model.eval()
print(f"模型已加载, device={device}")

# 如果有 label_config.json，读取标签顺序
label_config = os.path.join(MODEL_DIR, "label_config.json")
if os.path.exists(label_config):
    with open(label_config) as f:
        cfg = json.load(f)
    if "labels" in cfg:
        LABEL_COLS = cfg["labels"]

# ============================================================
# 推理函数
# ============================================================

def predict_texts(texts: list[str]) -> list[dict]:
    """批量预测，返回 [{label: score, label_toxic: bool}, ...]"""
    if not texts:
        return []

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
            for k, col in enumerate(LABEL_COLS):
                name = col.replace("label_", "")
                score = round(float(probs[j][k]), 4)
                result[name] = score
                result[name + "_toxic"] = bool(score > THRESHOLD)
            all_preds.append(result)

    return all_preds


# ============================================================
# Gradio 接口（UI + API）
# ============================================================

def gradio_predict(text: str) -> str:
    """
    Gradio 接口函数。
    - 输入：文本框内容（多条用换行分隔）
    - 输出：JSON 格式的预测结果
    """
    texts = [t.strip() for t in text.strip().split("\n") if t.strip()]
    if not texts:
        return json.dumps({"error": "请输入文本"}, ensure_ascii=False, indent=2)

    results = predict_texts(texts)
    return json.dumps({"results": results}, ensure_ascii=False, indent=2)


def gradio_predict_single(text: str) -> dict:
    """
    单条预测（给 Gradio Label / Highlight 组件用）。
    返回格式：{"人身攻击": "有害 ✓" | "安全", "地域歧视": "...", ...}
    """
    if not text.strip():
        return {name: "" for name in LABEL_NAMES.values()}

    results = predict_texts([text.strip()])
    if not results:
        return {name: "" for name in LABEL_NAMES.values()}

    pred = results[0]
    output = {}
    for key, cname in LABEL_NAMES.items():
        if pred.get(key + "_toxic", False):
            output[cname] = f"🚫 {pred[key]:.0%}"
        else:
            output[cname] = f"✓ 安全 ({pred[key]:.0%})"
    return output


# ============================================================
# 构建 Gradio UI
# ============================================================

with gr.Blocks(
    title="社交媒体言论过滤",
    css="""
    .toxic-box { border-left: 4px solid #e74c3c; padding: 12px; margin: 8px 0; background: #fdf2f2; border-radius: 4px; }
    .safe-box { border-left: 4px solid #27ae60; padding: 12px; margin: 8px 0; background: #f0faf4; border-radius: 4px; }
    footer { display: none !important; }
    """,
) as demo:
    gr.Markdown(
        """
        # 🛡️ 社交媒体言论过滤 API

        输入中文文本，检测是否包含 **人身攻击 / 地域歧视 / 种族歧视 / 性别对立 / 阴阳怪气**。

        > 浏览器插件也使用此 API，部署后只需修改插件 `content.js` 中的 `API_URL` 即可。
        """
    )

    with gr.Tab("📝 单条检测"):
        with gr.Row():
            with gr.Column(scale=2):
                input_single = gr.Textbox(
                    label="输入文本",
                    placeholder="在此输入要检测的中文评论...",
                    lines=4,
                )
                with gr.Row():
                    btn_single = gr.Button("检测", variant="primary", scale=2)
                    btn_clear = gr.Button("清空", scale=1)

            with gr.Column(scale=1):
                output_labels = {}
                for key, cname in LABEL_NAMES.items():
                    output_labels[key] = gr.Label(label=cname)

        btn_single.click(
            fn=gradio_predict_single,
            inputs=input_single,
            outputs=list(output_labels.values()),
        )
        btn_clear.click(
            fn=lambda: ("" + "" * len(LABEL_NAMES)),
            inputs=[],
            outputs=[input_single] + list(output_labels.values()),
        )

    with gr.Tab("📋 批量检测"):
        input_batch = gr.Textbox(
            label="批量输入（每行一条评论）",
            placeholder="评论1\n评论2\n评论3\n...",
            lines=8,
        )
        btn_batch = gr.Button("批量检测", variant="primary")
        output_batch = gr.JSON(label="检测结果")

        btn_batch.click(
            fn=gradio_predict,
            inputs=input_batch,
            outputs=output_batch,
        )

    with gr.Tab("🔌 API 说明"):
        gr.Markdown(
            """
            ## 浏览器插件调用方式

            插件 `content.js` 调用此 API 的格式如下：

            ```javascript
            // 请求地址（POST）
            {your_space_url}/api/predict

            // 请求体
            {"data": ["评论1\\n评论2\\n评论3"]}

            // 响应解析
            const jsonStr = response.data[0];
            const result = JSON.parse(jsonStr);
            const results = result.results;
            ```

            ## 建议修改 content.js

            ```javascript
            // 第 7 行：修改 API 地址
            const API_URL = "{your_space_url}/api/predict";

            // predict 函数改为 Gradio 格式
            async function predict(texts) {
              const res = await fetch(API_URL, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ data: [texts.join("\\n")] }),
              });
              if (!res.ok) throw new Error("HTTP " + res.status);
              const json = await res.json();
              const result = JSON.parse(json.data[0]);
              return result.results;
            }
            ```

            ## 直接用 curl 测试

            ```bash
            curl -X POST https://你的空间名.modelscope.cn/api/predict \\
              -H "Content-Type: application/json" \\
              -d '{"data": ["你这个废物"]}'
            ```
            """
        )

    gr.Markdown("---\n*部署平台：ModelScope 创空间 · 基座模型：hfl/chinese-macbert-base*")

# ============================================================
# 启动（ModelScope 会自动处理端口）
# ============================================================
if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0")
