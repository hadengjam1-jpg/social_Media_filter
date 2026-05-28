"""
ToxiCN 数据集处理 —— 清洗 + 标签映射

原始: toxicn/ToxiCN_1.0.csv (12,000 条)
      toxicn/data/train.json, toxicn/data/test.json (可选)
输出: 统一 5 列 DataFrame [text, label_abuse, label_discrimination, label_porn, label_sarcasm]

用法:
    python toxicn_process.py
    或
    from toxicn_process import process_toxicn
    df = process_toxicn("dataset/comment/toxicn")
"""

import re
import pandas as pd
import json
import os
from typing import Optional


# ============================================================
# 清洗
# ============================================================

def clean_text(text: Optional[str]) -> str:
    """单条文本清洗。"""
    if pd.isna(text) or not isinstance(text, str):
        return ""

    text = re.sub(r'https?://\S+|www\.\S+', '[URL]', text)
    text = re.sub(r'@\w+', '', text)
    text = re.sub(r'#\S+?#', '', text)
    text = re.sub(r'#\S+', '', text)
    text = text.replace('&nbsp;', ' ').replace('&lt;', '<').replace('&gt;', '>')
    text = text.replace('&amp;', '&').replace('&quot;', '"').replace('&apos;', "'")
    text = re.sub(r'([!?！？])\1{3,}', r'\1\1\1', text)
    text = re.sub(r'([。，、；：""''…—])\1{2,}', r'\1\1\1', text)
    text = re.sub(r'([^\x00-\x7f!?！？。，、；：""''…—\s])\1{2,}', r'\1\1', text)
    text = re.sub(r'\s+', ' ', text).strip()

    return text


def filter_length(text: str, min_len: int = 3) -> bool:
    return len(text) >= min_len


# ============================================================
# 标签映射
# ============================================================

def map_toxicn_csv(row: pd.Series) -> dict:
    """
    ToxiCN CSV 原标签:
        toxic:       0=非毒性, 1=毒性
        toxic_type:  0=非毒性, 1=一般攻击性语言, 2=仇恨言论
        expression:  0=非仇恨, 1=显式仇恨, 2=隐式仇恨, 3=举报

    映射规则:
        toxic=0                → [0,0,0,0]
        toxic=1 + type=1       → abuse=1
        toxic=1 + type=2       → discrimination=1
        toxic=1 + expression=2 → sarcasm=1
    """
    abuse = 0
    discrimination = 0
    porn = 0
    sarcasm = 0

    if row.get("toxic") != 1:
        return {"label_abuse": 0, "label_discrimination": 0,
                "label_porn": 0, "label_sarcasm": 0}

    if row.get("toxic_type") == 1:
        abuse = 1
    if row.get("toxic_type") == 2:
        discrimination = 1
    if row.get("expression") == 2:
        sarcasm = 1

    return {
        "label_abuse": abuse,
        "label_discrimination": discrimination,
        "label_porn": porn,
        "label_sarcasm": sarcasm,
    }


def map_toxicn_json(item: dict) -> dict:
    """同 CSV 映射，但 one-hot 是 list 不是字符串。"""
    abuse = 0
    discrimination = 0
    porn = 0
    sarcasm = 0

    if item.get("toxic") != 1:
        return {"text": item["content"],
                "label_abuse": 0, "label_discrimination": 0,
                "label_porn": 0, "label_sarcasm": 0}

    if item.get("toxic_type") == 1:
        abuse = 1
    if item.get("toxic_type") == 2:
        discrimination = 1
    if item.get("expression") == 2:
        sarcasm = 1

    return {
        "text": item["content"],
        "label_abuse": abuse,
        "label_discrimination": discrimination,
        "label_porn": porn,
        "label_sarcasm": sarcasm,
    }


# ============================================================
# 主流程
# ============================================================

def process_toxicn(data_dir: str = "dataset/comment/toxicn") -> pd.DataFrame:
    """
    处理 ToxiCN CSV + JSON 数据。

    参数:
        data_dir: toxicn 数据集目录

    返回:
        统一 5 列 DataFrame
    """
    rows = []

    # --- CSV ---
    csv_path = os.path.join(data_dir, "ToxiCN_1.0.csv")
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path, encoding="utf-8-sig")
        print(f"  读取 ToxiCN_1.0.csv: {len(df)} 条")

        df["text"] = df["content"].apply(clean_text)
        df = df[df["text"] != ""]

        labels = df.apply(map_toxicn_csv, axis=1, result_type="expand")
        df = pd.concat([df["text"].reset_index(drop=True),
                        labels.reset_index(drop=True)], axis=1)
        rows.append(df)

    # --- JSON ---
    for fname in ["train.json", "test.json"]:
        json_path = os.path.join(data_dir, "data", fname)
        if not os.path.exists(json_path):
            continue
        with open(json_path, encoding="utf-8") as f:
            data = json.load(f)
        print(f"  读取 data/{fname}: {len(data)} 条")

        for item in data:
            mapped = map_toxicn_json(item)
            text = clean_text(mapped["text"])
            if not text or not filter_length(text):
                continue
            rows.append(pd.DataFrame([{
                "text": text,
                "label_abuse": mapped["label_abuse"],
                "label_discrimination": mapped["label_discrimination"],
                "label_porn": mapped["label_porn"],
                "label_sarcasm": mapped["label_sarcasm"],
            }]))

    if rows:
        result = pd.concat(rows, ignore_index=True)
    else:
        result = pd.DataFrame(columns=["text", "label_abuse", "label_discrimination",
                                       "label_porn", "label_sarcasm"])
    result = result.dropna(subset=["text"])

    print(f"[合并] {len(result)} 条")

    result = result.drop_duplicates(subset="text")
    print(f"[去重] {len(result)} 条")

    if "text" in result.columns:
        result = result[result["text"].apply(filter_length)]
        print(f"[长度过滤 >=3字] {len(result)} 条")

    print(f"\n标签分布:")
    for col in ["label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]:
        cnt = result[col].sum()
        print(f"  {col}: {int(cnt)} ({cnt/len(result)*100:.1f}%)")

    return result[["text", "label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]]


if __name__ == "__main__":
    import sys, os
    script_dir = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else script_dir
    df = process_toxicn(path)
    df.to_csv("unified_toxicn.csv", index=False, encoding="utf-8-sig")
    print(f"\n已保存 unified_toxicn.csv ({len(df)} 条)")
