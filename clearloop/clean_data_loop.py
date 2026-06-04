"""
数据清洗闭环 —— 用当前模型扫描训练集，按冲突分排序输出 top2000

冲突分 = prob - label（带正负号），按绝对值从大到小排序
正冲突 → 模型判有问题，标注说没问题（疑似漏标）
负冲突 → 模型判没问题，标注说有问题（疑似误标）

用法:
    conda run -n deepl --cwd . python clearloop/clean_data_loop.py
    输出: clearloop/clean_top2000.csv（Excel 直接打开）
"""
import os
import json
import warnings
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

warnings.filterwarnings("ignore")
os.environ["DISABLE_SAFETENSORS_CONVERSION"] = "true"
import transformers.modeling_utils as _mm
_mm.check_torch_load_is_safe = lambda: None

# ─── 配置 ───────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "dataset/train_data.csv")
MODEL_DIR = os.path.join(BASE_DIR, "outputs/final")
BATCH_SIZE = 64
MAX_LEN = 128
TOP_K = 2000
OUTPUT_PATH = os.path.join(BASE_DIR, "clearloop/clean_top2000.csv")

LABELS = ["label_attack", "label_region", "label_race", "label_gender", "label_sarcasm"]
DIM_NAMES = ["attack", "region", "race", "gender", "sarcasm"]
MASKS = ["mask_attack", "mask_region", "mask_race", "mask_gender", "mask_sarcasm"]

# ─── 加载数据 ──────────────────────────────────────────────────────
print("=" * 60)
print("  数据清洗闭环")
print("=" * 60)

print(f"\n[1/4] 加载数据集: {DATA_PATH}")
df = pd.read_csv(DATA_PATH)
print(f"  总条数: {len(df)}")

# 检查必要列
for col in LABELS + MASKS + ["text"]:
    assert col in df.columns, f"缺少列: {col}"

# ─── 加载模型 ──────────────────────────────────────────────────────
print(f"\n[2/4] 加载模型: {MODEL_DIR}")
tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR)
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model.to(device)
model.eval()
print(f"  device: {device}")

# ─── 推理 ──────────────────────────────────────────────────────────
print(f"\n[3/4] 模型推理（共 {len(df)} 条，batch_size={BATCH_SIZE}）...")
all_probs = []

for i in range(0, len(df), BATCH_SIZE):
    batch_texts = df["text"].iloc[i:i+BATCH_SIZE].tolist()
    enc = tokenizer(
        batch_texts, truncation=True, padding=True,
        max_length=MAX_LEN, return_tensors="pt",
    ).to(device)

    with torch.no_grad():
        logits = model(**enc).logits
        probs = torch.sigmoid(logits).cpu().numpy()

    for row_probs in probs:
        all_probs.append({DIM_NAMES[k]: round(float(row_probs[k]), 4)
                          for k in range(len(DIM_NAMES))})

    if (i // BATCH_SIZE) % 10 == 0:
        print(f"  进度: {min(i+BATCH_SIZE, len(df))}/{len(df)}")

print(f"  推理完成")

# ─── 计算冲突分 ────────────────────────────────────────────────────
print(f"\n[4/4] 计算冲突分，取 top{TOP_K}...")

records = []
for idx in range(len(df)):
    text = df.iloc[idx]["text"]

    # 各维度的实际标签
    labels = {DIM_NAMES[k]: int(df.iloc[idx][LABELS[k]]) for k in range(len(LABELS))}
    masks = {DIM_NAMES[k]: int(df.iloc[idx][MASKS[k]]) for k in range(len(MASKS))}
    probs = all_probs[idx]

    # 计算每个维度的冲突分，只对 mask=1 的维度
    max_conflict = 0.0
    max_dim = ""
    max_label = 0
    max_prob = 0.0

    for dim in DIM_NAMES:
        if masks[dim] == 0:
            continue
        conflict = probs[dim] - labels[dim]  # 带正负号
        abs_conflict = abs(conflict)

        if abs_conflict > max_conflict:
            max_conflict = abs_conflict
            max_dim = dim
            max_label = labels[dim]
            max_prob = probs[dim]

    if max_dim:  # 至少有一个 mask=1 的维度
        records.append({
            "idx": idx,  # 原始数据集行号，供 apply_clean.py 回写定位
            "text": text,
            # 标注五维
            "attack_label": labels["attack"],
            "region_label": labels["region"],
            "race_label": labels["race"],
            "gender_label": labels["gender"],
            "sarcasm_label": labels["sarcasm"],
            # 预测五维
            "attack_prob": probs["attack"],
            "region_prob": probs["region"],
            "race_prob": probs["race"],
            "gender_prob": probs["gender"],
            "sarcasm_prob": probs["sarcasm"],
            # 冲突信息
            "conflict_dim": max_dim,          # 冲突最大的维度
            "conflict_value": max_label,       # 该维度原始标签
            "conflict_prob": max_prob,         # 该维度预测概率
            "conflict": round(probs[max_dim] - labels[max_dim], 4),  # 带正负号
        })

result = pd.DataFrame(records)

# 按冲突绝对值从大到小排序
result["conflict_abs"] = result["conflict"].abs()
result = result.sort_values("conflict_abs", ascending=False).reset_index(drop=True)

# 取前 TOP_K
top = result.head(TOP_K).copy()

# 统计
pos_conflict = (top["conflict"] > 0).sum()
neg_conflict = (top["conflict"] < 0).sum()
print(f"\n  top{TOP_K} 中:")
print(f"    正冲突（疑似漏标）: {pos_conflict} 条")
print(f"    负冲突（疑似误标）: {neg_conflict} 条")
print(f"    各维度分布:")
for dim in DIM_NAMES:
    cnt = (top["conflict_dim"] == dim).sum()
    if cnt > 0:
        print(f"      {dim}: {cnt} 条")

# ─── 导出 CSV ──────────────────────────────────────────────────────
top.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")
print(f"\n[完成] 已导出: {OUTPUT_PATH}")
print(f"   共 {len(top)} 条，用 Excel 直接打开即可")
print(f"   列说明:")
print(f"     idx             -> 原始数据行号（用于回写定位）")
print(f"     text            -> 原文")
print(f"     *_label         -> 当前标注（0/1）")
print(f"     *_prob          -> 模型预测概率（0~1）")
print(f"     conflict_dim    -> 冲突最大的维度名")
print(f"     conflict        -> 冲突分 = prob - label（正=疑似漏标，负=疑似误标）")
print(f"     conflict_abs    -> 冲突绝对值（排序依据）")
