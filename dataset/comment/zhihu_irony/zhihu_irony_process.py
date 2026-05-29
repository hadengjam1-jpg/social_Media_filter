"""
知乎阴阳怪气处理 —— 清洗 + 5 维标签映射

仅贡献 sarcasm 维度。筛选规则: bias_level>=4 或 full_analysis 含 讽刺/阴阳/戏谑

输出: [text, label_attack, label_region, label_race, label_gender, label_sarcasm,
       mask_attack, mask_region, mask_race, mask_gender, mask_sarcasm]
"""
import re, os
import pandas as pd
from typing import Optional

def clean_text(text: Optional[str]) -> str:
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

LABELS = ["label_attack", "label_region", "label_race", "label_gender", "label_sarcasm"]
MASKS = ["mask_attack", "mask_region", "mask_race", "mask_gender", "mask_sarcasm"]

def map_irony_labels(row: pd.Series) -> dict:
    attack = region = race = gender = sarcasm = 0
    bias = row.get("bias_level", 1)
    if pd.notna(bias) and int(bias) >= 4:
        sarcasm = 1
    analysis = row.get("full_analysis", "")
    if isinstance(analysis, str):
        if any(k in analysis for k in ["讽刺", "阴阳", "戏谑"]):
            sarcasm = 1
    return dict(zip(LABELS, [attack, region, race, gender, sarcasm]))

def process_irony(data_dir: str = "dataset/comment/zhihu_irony") -> pd.DataFrame:
    xlsx_path = os.path.join(data_dir, "知乎单条.xlsx")
    if not os.path.exists(xlsx_path):
        print(f"  文件不存在: {xlsx_path}")
        return pd.DataFrame(columns=["text"] + LABELS + MASKS)

    df = pd.read_excel(xlsx_path)
    print(f"  读取 知乎单条.xlsx: {len(df)} 条")
    col_map = {}
    for col in df.columns:
        col_s = col.strip()
        if "评论" in col_s or "内容" in col_s: col_map[col] = "content"
        elif "偏见" in col_s or "等级" in col_s: col_map[col] = "bias_level"
        elif "互动" in col_s: col_map[col] = "interaction"
        elif "标签" in col_s: col_map[col] = "tag"
        elif "完整" in col_s or "分析" in col_s: col_map[col] = "full_analysis"
    df = df.rename(columns=col_map)

    if "content" not in df.columns:
        print("  错误: 未找到评论文本列")
        return pd.DataFrame()

    df["text"] = df["content"].apply(clean_text)
    df = df[df["text"] != ""]
    labels = df.apply(map_irony_labels, axis=1, result_type="expand")
    df = pd.concat([df["text"].reset_index(drop=True), labels.reset_index(drop=True)], axis=1)
    df = df[df["text"].apply(filter_length)]
    print(f"[清洗+过滤] {len(df)} 条")
    df = df.drop_duplicates(subset="text")
    print(f"[去重] {len(df)} 条")

    result = df[["text"] + LABELS]
    # mask: 仅 sarcasm=1，其余为 0
    result["mask_attack"] = 0
    result["mask_region"] = 0
    result["mask_race"] = 0
    result["mask_gender"] = 0
    result["mask_sarcasm"] = 1

    print(f"\n标签分布:")
    for col in LABELS:
        cnt = int(result[col].sum())
        print(f"  {col}: {cnt} ({cnt/len(result)*100:.1f}%)")
    return result

if __name__ == "__main__":
    import sys, os
    script_dir = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else script_dir
    df = process_irony(path)
    df.to_csv("unified_zhihu_irony.csv", index=False, encoding="utf-8-sig")
    print(f"\n已保存 unified_zhihu_irony.csv ({len(df)} 条)")
