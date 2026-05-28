"""
SCCD 数据集处理 —— 清洗 + 标签映射

原始: sccd/comments.csv (38,999 条)
输出: 统一 5 列 DataFrame [text, label_abuse, label_discrimination, label_porn, label_sarcasm]

用法:
    python sccd_process.py          # 直接运行，输出 unified_sccd.csv
    或
    from sccd_process import process_sccd
    df = process_sccd("dataset/comment/sccd/comments.csv")
"""

import re
import pandas as pd
from typing import Optional


# ============================================================
# 清洗
# ============================================================

def clean_text(text: Optional[str]) -> str:
    """单条文本清洗。返回清洗后字符串，可能为空。"""
    if pd.isna(text) or not isinstance(text, str):
        return ""

    # ① URL → [URL]
    text = re.sub(r'https?://\S+|www\.\S+', '[URL]', text)

    # ② @mention 移除
    text = re.sub(r'@\w+', '', text)

    # ③ Hashtag 移除 (#话题名# 或 #话题名)
    text = re.sub(r'#\S+?#', '', text)
    text = re.sub(r'#\S+', '', text)

    # ④ HTML 实体解码
    #这里解码的原因是网页里有些符号不能直接写，会被转成奇怪的编码，比如：空格 → &nbsp;小于号 <
    text = text.replace('&nbsp;', ' ').replace('&lt;', '<').replace('&gt;', '>')
    text = text.replace('&amp;', '&').replace('&quot;', '"').replace('&apos;', "'")

    # ⑤ 连续重复字符压缩: 标点3连 / 汉字2连
    text = re.sub(r'([!?！？])\1{3,}', r'\1\1\1', text)    # !!!! → !!!
    text = re.sub(r'([。，、；：""''…—])\1{2,}', r'\1\1\1', text)  # 。。。 → 。。。
    text = re.sub(r'([^\x00-\x7f!?！？。，、；：""''…—\s])\1{2,}', r'\1\1', text)  # 哈哈哈哈哈 → 哈哈

    # ⑥ 空白规范化
    text = re.sub(r'\s+', ' ', text).strip()

    return text

    #过滤掉长度不大于3的回复
def filter_length(text: str, min_len: int = 3) -> bool:
    """长度过滤：>= min_len 保留"""
    return len(text) >= min_len


# ============================================================
# 标签映射
# ============================================================

def map_sccd_labels(row: pd.Series) -> dict:
    """
    单行标签映射。

    SCCD 原标签:
        label:        "CB" | "Non-CB"
        target:       "Individual" | "Group"   (Non-CB 为 NaN)
        sarcasm:      "Yes" | "No"             (Non-CB 为 NaN)
        expression:   "explicit" | "implicit"  (Non-CB 为 NaN)

    映射规则:
        Non-CB                → [0,0,0,0]
        CB + target=Individual → abuse=1
        CB + target=Group      → discrimination=1
        CB + sarcasm=Yes       → sarcasm=1
        CB + expression=implicit → sarcasm=1
    """
    abuse = 0
    discrimination = 0
    porn = 0          # SCCD 不贡献此维度
    sarcasm = 0

    if row["label"] != "CB":
        return {"label_abuse": 0, "label_discrimination": 0,
                "label_porn": 0, "label_sarcasm": 0}

    # target 决定了是辱骂个人还是歧视群体
    if row.get("target") == "Individual":
        abuse = 1
    elif row.get("target") == "Group":
        discrimination = 1

    # sarcasm 和 implicit expression 都算阴阳怪气
    if row.get("sarcasm") == "Yes":
        sarcasm = 1
    if row.get("expression") == "implicit":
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

def process_sccd(csv_path: str) -> pd.DataFrame:
    """
    加载 SCCD → 清洗 → 去重 → 长度过滤 → 标签映射 → 返回统一 DataFrame。

    参数:
        csv_path: sccd/comments.csv 的路径

    返回:
        DataFrame，列: [text, label_abuse, label_discrimination, label_porn, label_sarcasm]
    """
    # 加载
    df = pd.read_csv(csv_path)
    print(f"[1/5] 加载: {len(df)} 条")

    # 清洗文本
    #apply等于循环调用前面的数组里的值到后面的函数里运行，最后返回数组
    df["text"] = df["comment_content"].apply(clean_text)
    df = df[df["text"] != ""]
    print(f"[2/5] 清洗: {len(df)} 条 (移除空文本)")

    # 去重
    df = df.drop_duplicates(subset="text")
    print(f"[3/5] 去重: {len(df)} 条")

    # 长度过滤
    df = df[df["text"].apply(filter_length)]
    print(f"[4/5] 长度过滤(>=3字): {len(df)} 条")

    # 标签映射
    labels = df.apply(map_sccd_labels, axis=1, result_type="expand")
    df = pd.concat([df["text"].reset_index(drop=True), labels.reset_index(drop=True)], axis=1)
    print(f"[5/5] 标签映射完成")

    # 仅保留 5 列
    result = df[["text", "label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]]

    # 打印分布
    print(f"\n标签分布:")
    for col in ["label_abuse", "label_discrimination", "label_porn", "label_sarcasm"]:
        cnt = result[col].sum()
        print(f"  {col}: {int(cnt)} ({cnt/len(result)*100:.1f}%)")

    return result


# ============================================================
# 入口
# ============================================================

if __name__ == "__main__":
    import sys, os
    # 默认路径：脚本所在目录下的 comments.csv
    script_dir = os.path.dirname(os.path.abspath(__file__))
    default_path = os.path.join(script_dir, "comments.csv")
    path = sys.argv[1] if len(sys.argv) > 1 else default_path
    df = process_sccd(path)
    df.to_csv("unified_sccd.csv", index=False, encoding="utf-8-sig")
    print(f"\n已保存 unified_sccd.csv ({len(df)} 条)")
