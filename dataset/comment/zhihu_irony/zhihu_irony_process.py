"""
知乎阴阳怪气 (ICL-DiTox) 处理 —— 清洗 + 标签映射

原始: zhihu_irony/知乎单条.xlsx (5,018 条)
      字段: 标签贴名, 评论内容, 偏见等级(1-4), 互动分析, 完整分析
输出: 统一 5 列 DataFrame [text, label_abuse, label_discrimination, label_porn, label_sarcasm]

用法:
    python zhihu_irony_process.py
    或
    from zhihu_irony_process import process_irony
    df = process_irony("dataset/comment/zhihu_irony")
"""

import re
import pandas as pd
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

def map_irony_labels(row: pd.Series) -> dict:
    """
    zhihu_irony 原标签:
        bias_level: 1-4 偏见等级
        interaction: "情绪倾向:负面/中性/正面\n敏感程度:低/中/高"

    映射规则:
        bias_level=1                    → [0,0,0,0]
        bias_level>=2                   → sarcasm=1
        情绪倾向=负面 + 敏感程度=高     → sarcasm=1 (加强信号)
    """
    abuse = 0
    discrimination = 0
    porn = 0
    sarcasm = 0

    bias = row.get("bias_level", 1)
    if pd.notna(bias) and int(bias) >= 2:
        sarcasm = 1

    # 互动分析加强信号
    interaction = row.get("interaction", "")
    if isinstance(interaction, str):
        if "负面" in interaction and "高" in interaction.split("\n")[-1] if "\n" in interaction else False:
            sarcasm = 1

    return {
        "label_abuse": abuse,
        "label_discrimination": discrimination,
        "label_porn": porn,
        "label_sarcasm": sarcasm,
    }


# ============================================================
# 主流程
# ============================================================

def process_irony(data_dir: str = "dataset/comment/zhihu_irony") -> pd.DataFrame:
    """
    处理知乎阴阳怪气 xlsx 文件。

    参数:
        data_dir: zhihu_irony 数据集目录

    返回:
        统一 5 列 DataFrame
    """
    xlsx_path = os.path.join(data_dir, "知乎单条.xlsx")
    if not os.path.exists(xlsx_path):
        print(f"  文件不存在: {xlsx_path}")
        return pd.DataFrame(columns=["text", "label_abuse", "label_discrimination",
                                     "label_porn", "label_sarcasm"])

    df = pd.read_excel(xlsx_path)
    print(f"  读取 知乎单条.xlsx: {len(df)} 条")
    print(f"  原始列名: {list(df.columns)}")

    # 列名可能有空格差异，做一次映射
    col_map = {}
    for col in df.columns:
        col_stripped = col.strip()
        if "评论" in col_stripped or "内容" in col_stripped:
            col_map[col] = "content"
        elif "偏见" in col_stripped or "等级" in col_stripped:
            col_map[col] = "bias_level"
        elif "互动" in col_stripped:
            col_map[col] = "interaction"
        elif "标签" in col_stripped:
            col_map[col] = "tag"
        elif "完整" in col_stripped or "分析" in col_stripped:
            col_map[col] = "full_analysis"
    df = df.rename(columns=col_map)

    if "content" not in df.columns:
        print("  错误: 未找到评论文本列")
        return pd.DataFrame()

    df["text"] = df["content"].apply(clean_text)
    df = df[df["text"] != ""]

    labels = df.apply(map_irony_labels, axis=1, result_type="expand")
    df = pd.concat([df["text"].reset_index(drop=True),
                    labels.reset_index(drop=True)], axis=1)

    df = df[df["text"].apply(filter_length)]
    print(f"[清洗+过滤] {len(df)} 条")

    df = df.drop_duplicates(subset="text")
    print(f"[去重] {len(df)} 条")

    result = df[["text", "label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]]

    print(f"\n标签分布:")
    for col in ["label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]:
        cnt = result[col].sum()
        print(f"  {col}: {int(cnt)} ({cnt/len(result)*100:.1f}%)")

    return result


if __name__ == "__main__":
    import sys, os
    script_dir = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else script_dir
    df = process_irony(path)
    df.to_csv("unified_zhihu_irony.csv", index=False, encoding="utf-8-sig")
    print(f"\n已保存 unified_zhihu_irony.csv ({len(df)} 条)")
