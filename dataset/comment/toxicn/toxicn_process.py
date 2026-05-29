"""
ToxiCN 处理 —— 清洗 + 5 维标签映射

输出: [text, label_attack, label_region, label_race, label_gender, label_sarcasm,
       mask_attack, mask_region, mask_race, mask_gender, mask_sarcasm]
"""
import re, ast, json, os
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

def parse_target(target_str):
    """解析 one-hot 字符串 → target 类型集合"""
    arr = ast.literal_eval(target_str)
    mapping = ['lgbtq', 'region', 'sexism', 'racism', 'others', 'non_hate']
    result = set()
    for i, val in enumerate(arr):
        if val == 1 and i < len(mapping):
            result.add(mapping[i])
    return result

def map_toxicn_csv(row: pd.Series) -> dict:
    attack = region = race = gender = sarcasm = 0
    if row.get("toxic") != 1:
        return dict(zip(LABELS, [0]*5))
    if row.get("toxic_type") == 1:
        attack = 1
    if row.get("toxic_type") == 2:
        targets = parse_target(row["target"])
        if "region" in targets: region = 1
        if "racism" in targets: race = 1
        if "sexism" in targets or "lgbtq" in targets: gender = 1
        if "others" in targets: attack = 1
    if row.get("expression") == 2:
        sarcasm = 1
    return dict(zip(LABELS, [attack, region, race, gender, sarcasm]))

def map_toxicn_json(item: dict) -> dict:
    attack = region = race = gender = sarcasm = 0
    if item.get("toxic") != 1:
        return {"text": item["content"], **dict(zip(LABELS, [0]*5))}
    if item.get("toxic_type") == 1:
        attack = 1
    if item.get("toxic_type") == 2:
        targets = set()
        t = item.get("target", [])
        mapping = ['lgbtq', 'region', 'sexism', 'racism', 'others', 'non_hate']
        for i, val in enumerate(t):
            if val == 1 and i < len(mapping):
                targets.add(mapping[i])
        if "region" in targets: region = 1
        if "racism" in targets: race = 1
        if "sexism" in targets or "lgbtq" in targets: gender = 1
        if "others" in targets: attack = 1
    if item.get("expression") == 2:
        sarcasm = 1
    return {"text": item["content"], **dict(zip(LABELS, [attack, region, race, gender, sarcasm]))}

def process_toxicn(data_dir: str = "dataset/comment/toxicn") -> pd.DataFrame:
    rows = []
    csv_path = os.path.join(data_dir, "ToxiCN_1.0.csv")
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path, encoding="utf-8-sig")
        print(f"  读取 ToxiCN_1.0.csv: {len(df)} 条")
        df["text"] = df["content"].apply(clean_text)
        df = df[df["text"] != ""]
        labels = df.apply(map_toxicn_csv, axis=1, result_type="expand")
        df = pd.concat([df["text"].reset_index(drop=True), labels.reset_index(drop=True)], axis=1)
        rows.append(df)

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
            rows.append(pd.DataFrame([{"text": text, **dict(zip(LABELS, [mapped[l] for l in LABELS]))}]))

    if rows:
        result = pd.concat(rows, ignore_index=True)
    else:
        result = pd.DataFrame(columns=["text"] + LABELS)
    result = result.dropna(subset=["text"])
    print(f"[合并] {len(result)} 条")
    result = result.drop_duplicates(subset="text")
    print(f"[去重] {len(result)} 条")
    result = result[result["text"].apply(filter_length)]
    print(f"[长度过滤] {len(result)} 条")

    # 添加 mask 列
    for m in MASKS:
        result[m] = 1

    print(f"\n标签分布:")
    for col in LABELS:
        cnt = int(result[col].sum())
        print(f"  {col}: {cnt} ({cnt/len(result)*100:.1f}%)")
    return result[["text"] + LABELS + MASKS]

if __name__ == "__main__":
    import sys, os
    script_dir = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else script_dir
    df = process_toxicn(path)
    df.to_csv("unified_toxicn.csv", index=False, encoding="utf-8-sig")
    print(f"\n已保存 unified_toxicn.csv ({len(df)} 条)")
