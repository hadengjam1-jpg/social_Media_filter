"""
COLDataset 处理 —— 清洗 + 标签映射

原始: cold/train.csv, cold/dev.csv, cold/test.csv (37,480 条)
输出: 统一 5 列 DataFrame [text, label_abuse, label_discrimination, label_porn, label_sarcasm]

用法:
    python cold_process.py
    或
    from cold_process import process_cold
    df = process_cold("dataset/comment/cold")
"""

import re
import pandas as pd
import os
from typing import Optional


# ============================================================
# 清洗（与 sccd 共用同一套逻辑）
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
    """长度过滤：>= min_len 保留"""
    return len(text) >= min_len


# ============================================================
# 标签映射
# ============================================================

def map_cold_labels(row: pd.Series) -> dict:
    """
    COLD 原标签:
        label: 0=安全, 1=攻击性
        topic: "race" / "region" / "gender"
        fine-grained-label (仅 test.csv):
            0=安全, 1=攻击个人, 2=攻击群体, 3=安全(反偏见)

    映射规则:
        label=0                → [0,0,0,0]
        label=1 + topic 敏感   → discrimination=1
        label=1 + 其他         → abuse=1
        test 集 fine=1         → abuse=1
        test 集 fine=2         → discrimination=1
    """
    abuse = 0
    discrimination = 0
    porn = 0
    sarcasm = 0

    if row.get("label") == 0:
        return {"label_abuse": 0, "label_discrimination": 0,
                "label_porn": 0, "label_sarcasm": 0}

    # test 集优先用细粒度标签
    fine = row.get("fine-grained-label")
    if pd.notna(fine):
        if fine == 1:
            abuse = 1
        elif fine == 2:
            discrimination = 1
        # fine=0 或 fine=3 都是安全，不管
    else:
        # train/dev 集按 topic 区分
        topic = row.get("topic", "")
        if topic in ("race", "region", "gender"):
            discrimination = 1
        else:
            abuse = 1

    return {
        "label_abuse": abuse,
        "label_discrimination": discrimination,
        "label_porn": porn,
        "label_sarcasm": sarcasm,
    }


# ============================================================
# 主流程
# ============================================================

def _process_one_csv(fpath: str) -> pd.DataFrame:
    """处理单个 CSV 文件，返回统一 5 列 DataFrame。"""
    df = pd.read_csv(fpath, encoding="utf-8-sig")
    if "Unnamed: 0" in df.columns:
        df = df.drop(columns=["Unnamed: 0"])

    text_col = "TEXT" if "TEXT" in df.columns else "content"

    df["text"] = df[text_col].apply(clean_text)
    df = df[df["text"] != ""]

    labels = df.apply(map_cold_labels, axis=1, result_type="expand")
    df["label_abuse"] = labels["label_abuse"]
    df["label_discrimination"] = labels["label_discrimination"]
    df["label_porn"] = labels["label_porn"]
    df["label_sarcasm"] = labels["label_sarcasm"]

    df = df[["text", "label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]]
    return df


def process_cold(data_dir: str = "dataset/comment/cold") -> dict[str, pd.DataFrame]:
    """
    处理 cold 下所有 CSV 文件，保留原始切分。

    参数:
        data_dir: cold 数据集目录

    返回:
        {"train": DataFrame, "dev": DataFrame, "test": DataFrame}
    """
    results = {}
    # key → 文件名, 输出前缀
    splits = {
        "train": "train.csv",
        "dev": "dev.csv",
        "test": "test.csv",
    }

    for split_name, fname in splits.items():
        fpath = os.path.join(data_dir, fname)
        if not os.path.exists(fpath):
            print(f"  跳过: {fname} (文件不存在)")
            continue

        print(f"  读取 {fname}: ", end="")
        df = _process_one_csv(fpath)
        print(f"{len(df)} 条")

        df = df.drop_duplicates(subset="text")
        df = df[df["text"].apply(filter_length)]

        print(f"  去重+过滤后: {len(df)} 条")
        results[split_name] = df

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
    results = process_cold(path)
    for split_name, df in results.items():
        out = f"unified_cold_{split_name}.csv"
        df.to_csv(out, index=False, encoding="utf-8-sig")
        print(f"已保存 {out} ({len(df)} 条)")
