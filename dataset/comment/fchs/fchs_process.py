"""
FCHSD 处理 —— 清洗 + 标签映射

原始: fchs/train.json (4,000 条), fchs/test1.json (2,000 条，无标注)
      output 字段格式: "原文片段 | 目标片段 | 类型 | 标签 [END]"
输出: 统一 5 列 DataFrame [text, label_abuse, label_discrimination, label_porn, label_sarcasm]

用法:
    python fchs_process.py
    或
    from fchs_process import process_fchs
    df = process_fchs("dataset/comment/fchs")

注意: test1.json 缺少 output 字段（比赛测试集），无法用于训练，仅收集文本。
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

def parse_output(output: str) -> dict:
    """
    解析 output 字段。

    格式: "原文片段 | 目标片段 | 类型 | 标签 [END]"
    示例: "国女 | 愿意倒贴钱找外国男人 | Sexism | hate [END]"
    示例: "人 | 大可不必学狗 | non-hate | non-hate [END]"

    返回: dict with keys: source, target_text, hate_type, label
    """
    # 去掉末尾的 [END]
    output = output.replace("[END]", "").strip()
    parts = [p.strip() for p in output.split("|")]

    return {
        "source": parts[0] if len(parts) > 0 else "",
        "target_text": parts[1] if len(parts) > 1 else "",
        "hate_type": parts[2] if len(parts) > 2 else "non-hate",
        "label": parts[3] if len(parts) > 3 else "non-hate",
    }


def map_fchs_labels(item: dict) -> dict:
    """
    FCHSD 原标签（解析后的 output）:
        label: "hate" / "non-hate"
        hate_type: "Racism" / "Sexism" / "Region" / "LGBTQ" / "others" / "non-hate"

    映射规则:
        label=non-hate                    → [0,0,0,0]
        label=hate + type=others          → abuse=1
        label=hate + type in {Racism,Sexism,Region,LGBTQ} → discrimination=1
    """
    abuse = 0
    discrimination = 0
    porn = 0
    sarcasm = 0

    parsed = parse_output(item.get("output", ""))

    if parsed["label"] != "hate":
        return {
            "text": item["content"],
            "label_abuse": 0, "label_discrimination": 0,
            "label_porn": 0, "label_sarcasm": 0,
        }

    hate_type = parsed["hate_type"]
    if hate_type in ("Racism", "Sexism", "Region", "LGBTQ"):
        discrimination = 1
    else:
        abuse = 1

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

def process_fchs(data_dir: str = "dataset/comment/fchs") -> dict[str, pd.DataFrame]:
    """
    处理 FCHSD JSON 文件，保留原始切分。

    参数:
        data_dir: fchs 数据集目录

    返回:
        {"train": DataFrame, "test": DataFrame}  (test 无标注，仅含 text 列)
    """
    results = {}

    # --- train.json (有标注) ---
    train_path = os.path.join(data_dir, "train.json")
    train_rows = []
    if os.path.exists(train_path):
        with open(train_path, encoding="utf-8") as f:
            train_data = json.load(f)
        print(f"  读取 train.json: {len(train_data)} 条")

        for item in train_data:
            mapped = map_fchs_labels(item)
            text = clean_text(mapped["text"])
            if not text or not filter_length(text):
                continue
            train_rows.append({
                "text": text,
                "label_abuse": mapped["label_abuse"],
                "label_discrimination": mapped["label_discrimination"],
                "label_porn": mapped["label_porn"],
                "label_sarcasm": mapped["label_sarcasm"],
            })

        train_df = pd.DataFrame(train_rows)
        train_df = train_df.drop_duplicates(subset="text")
        print(f"  去重+过滤后: {len(train_df)} 条")
        results["train"] = train_df

    # --- test1.json (无标注，仅输出文本) ---
    test_path = os.path.join(data_dir, "test1.json")
    test_rows = []
    if os.path.exists(test_path):
        with open(test_path, encoding="utf-8") as f:
            test_data = json.load(f)
        print(f"  读取 test1.json: {len(test_data)} 条 (无 output 标注)")

        for item in test_data:
            text = clean_text(item.get("content", ""))
            if not text or not filter_length(text):
                continue
            test_rows.append({
                "text": text,
                "label_abuse": 0,
                "label_discrimination": 0,
                "label_porn": 0,
                "label_sarcasm": 0,
            })

        test_df = pd.DataFrame(test_rows)
        print(f"  清洗+过滤后: {len(test_df)} 条")
        results["test"] = test_df

    if not results:
        print("  无可用数据")
        return {}

    print(f"\n标签分布:")
    for split_name, df in results.items():
        total = len(df)
        parts = [f"{col}={int(df[col].sum())}" for col in
                 ["label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]]
        print(f"  [{split_name}] ({total}条) " + ", ".join(parts))

    return results


if __name__ == "__main__":
    import sys, os
    script_dir = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else script_dir
    results = process_fchs(path)
    for split_name, df in results.items():
        out = f"unified_fchs_{split_name}.csv"
        df.to_csv(out, index=False, encoding="utf-8-sig")
        print(f"已保存 {out} ({len(df)} 条)")
