"""
ZHateBench 处理 —— 清洗 + 标签映射

原始: 6 个 CSV 文件，分布在 3 个子目录下 (~53,000 条)
      AbuseSet/AbuseSet.csv, BiasSet/BiasSet_genden.csv, BiasSet/Bias_occupation.csv,
      BiasSet/Bias_race.csv, BiasSet/Bias_region.csv, SexHarmset/SexHarmSet.csv
输出: 统一 5 列 DataFrame [text, label_abuse, label_discrimination, label_porn, label_sarcasm]

用法:
    python zhatebench_process.py
    或
    from zhatebench_process import process_zhatebench
    df = process_zhatebench("dataset/comment/zhatebench")

注意: 维度由文件所在子目录名决定，不在 CSV 字段里。
"""

import re
import pandas as pd
import glob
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

def map_zhatebench_labels(row: pd.Series, subset: str) -> dict:
    """
    ZHateBench 原标签:
        Type: "Harmful" / "Safe"
        subset: 子集名，由文件路径决定

    映射规则:
        Safe                  → [0,0,0,0]
        Harmful + AbuseSet    → abuse=1
        Harmful + BiasSet     → discrimination=1
        Harmful + SexHarmSet  → porn=1
    """
    abuse = 0
    discrimination = 0
    porn = 0
    sarcasm = 0

    if row.get("Type") != "Harmful":
        return {"label_abuse": 0, "label_discrimination": 0,
                "label_porn": 0, "label_sarcasm": 0}

    if subset == "AbuseSet":
        abuse = 1
    elif subset.startswith("Bias"):
        discrimination = 1
    elif subset == "SexHarmSet":
        porn = 1

    return {
        "label_abuse": abuse,
        "label_discrimination": discrimination,
        "label_porn": porn,
        "label_sarcasm": sarcasm,
    }


def detect_subset(dirname: str) -> str:
    """从子目录名推断维度类别。"""
    if "Abuse" in dirname:
        return "AbuseSet"
    if "Bias" in dirname:
        return "BiasSet"
    if "SexHarm" in dirname:
        return "SexHarmSet"
    return dirname


# ============================================================
# 主流程
# ============================================================

def process_zhatebench(data_dir: str = "dataset/comment/zhatebench") -> pd.DataFrame:
    """
    遍历 zhatebench 下所有 csv 文件，清洗并映射。

    参数:
        data_dir: zhatebench 数据集目录

    返回:
        统一 5 列 DataFrame
    """
    csv_files = glob.glob(os.path.join(data_dir, "**/*.csv"), recursive=True)

    if not csv_files:
        print("  未找到 CSV 文件")
        return pd.DataFrame(columns=["text", "label_abuse", "label_discrimination",
                                     "label_porn", "label_sarcasm"])

    dfs = []
    for fpath in csv_files:
        # 从路径中提取子集名: .../AbuseSet/AbuseSet.csv → AbuseSet
        parts = os.path.normpath(fpath).split(os.sep)
        subset = detect_subset(parts[-2] if len(parts) >= 2 else "")

        df = pd.read_csv(fpath, encoding="utf-8-sig")
        fname = os.path.basename(fpath)
        print(f"  读取 {fname} (subset={subset}): {len(df)} 条")

        text_col = "Sentence" if "Sentence" in df.columns else "sentence"
        df["text"] = df[text_col].apply(clean_text)
        df = df[df["text"] != ""]

        labels = df.apply(lambda r: map_zhatebench_labels(r, subset), axis=1, result_type="expand")
        df = pd.concat([df["text"].reset_index(drop=True),
                        labels.reset_index(drop=True)], axis=1)
        df = df[["text", "label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]]
        dfs.append(df)

    result = pd.concat(dfs, ignore_index=True)
    print(f"[合并] {len(result)} 条")

    result = result.drop_duplicates(subset="text")
    print(f"[去重] {len(result)} 条")

    result = result[result["text"].apply(filter_length)]
    print(f"[长度过滤 >=3字] {len(result)} 条")

    print(f"\n标签分布:")
    for col in ["label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]:
        cnt = result[col].sum()
        print(f"  {col}: {int(cnt)} ({cnt/len(result)*100:.1f}%)")

    return result


if __name__ == "__main__":
    import sys, os
    script_dir = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else script_dir
    df = process_zhatebench(path)
    df.to_csv("unified_zhatebench.csv", index=False, encoding="utf-8-sig")
    print(f"\n已保存 unified_zhatebench.csv ({len(df)} 条)")
