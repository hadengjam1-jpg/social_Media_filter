import os
"""
将人工审核后的 top2000 修正写回训练集

用法:
    1. 在 Excel 中修改 clean_top2000.csv 的 *_label 列
    2. python clearloop/apply_clean.py

流程:
    读取 clean_top2000.csv → 按 idx 定位 → 更新 train_data.csv 的对应行
    特殊规则: text 列删空 → 对应行从训练集中删除
    自动备份到 train_data_backup.csv，方便回滚
"""
import os
import shutil
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "dataset/train_data.csv")
BACKUP_PATH = os.path.join(BASE_DIR, "dataset/train_data_backup.csv")
CLEAN_PATH = os.path.join(BASE_DIR, "clearloop/clean_top2000.csv")

LABELS = ["label_attack", "label_region", "label_race", "label_gender", "label_sarcasm"]
DIM_NAMES = ["attack", "region", "race", "gender", "sarcasm"]

# ─── 检查文件 ──────────────────────────────────────────────────────
if not os.path.exists(CLEAN_PATH):
    print(f"[错误] 未找到审核文件: {CLEAN_PATH}")
    print(f"       请先运行 python clean_data_loop.py 生成")
    exit(1)

# ─── 读取 ──────────────────────────────────────────────────────────
print("=" * 60)
print("  回写修正到训练集")
print("=" * 60)

print(f"\n[1/3] 读取审核文件: {CLEAN_PATH}")
clean_df = pd.read_csv(CLEAN_PATH)
print(f"  共 {len(clean_df)} 条")

# 检查是否有 idx 列
if "idx" not in clean_df.columns:
    print("[错误] 审核文件缺少 idx 列，请重新运行 clean_data_loop.py 生成")
    exit(1)

# 过滤出有修改的行（对比原始 *_label 和 *_prob 列）
# 用户只改了 *_label 列，*_prob 不变
modified = []
for _, row in clean_df.iterrows():
    old_labels = {dim: int(row[f"{dim}_label"]) for dim in DIM_NAMES}
    # 检查是否有维度被修改（与原始标注不同）
    # 注意：原始标注就是 *_label 列本身，所以需要额外标记
    # 我们通过检查冲突值反推：如果用户改了 label，那新的 label 可能与 prob 更接近
    # 但更简单的方法：让用户改完后另存，我们直接信任所有 *_label
    modified.append(row)

print(f"\n[2/3] 读取原始数据集: {DATA_PATH}")
train_df = pd.read_csv(DATA_PATH)
print(f"  共 {len(train_df)} 条")

# ─── 备份 ──────────────────────────────────────────────────────────
shutil.copy2(DATA_PATH, BACKUP_PATH)
print(f"  已备份到: {BACKUP_PATH}")

# ─── 回写 ──────────────────────────────────────────────────────────
update_count = 0
delete_count = 0
for _, row in clean_df.iterrows():
    idx = int(row["idx"])
    if idx < 0 or idx >= len(train_df):
        print(f"  [警告] idx={idx} 超出范围，跳过")
        continue

    # 规则：text 为空 → 删除该行
    text = str(row.get("text", ""))
    if pd.isna(row.get("text")) or text.strip() == "":
        train_df.at[idx, "text"] = ""
        delete_count += 1
        continue

    # 读取审核后的标注值
    new_labels = {}
    for dim in DIM_NAMES:
        new_labels[dim] = int(row[f"{dim}_label"])

    # 与原始值对比，记录变化
    changes = []
    for dim in DIM_NAMES:
        col = f"label_{dim}"
        old_val = int(train_df.at[idx, col])
        new_val = new_labels[dim]
        if old_val != new_val:
            train_df.at[idx, col] = new_val
            changes.append(f"{dim}: {old_val}->{new_val}")

    if changes:
        update_count += 1

# ─── 删除 text 为空的行 ──────────────────────────────────────────
before = len(train_df)
train_df = train_df[train_df["text"].str.strip() != ""]
deleted = before - len(train_df)

# ─── 保存 ──────────────────────────────────────────────────────────
train_df.to_csv(DATA_PATH, index=False, encoding="utf-8-sig")
print(f"\n[3/3] 回写完成")
print(f"  修改了 {update_count}/{len(clean_df)} 条")
print(f"  删除了 {deleted} 条（text 置空的行）")
print(f"  已保存到: {DATA_PATH}")

# 统计
print(f"\n更新后标签分布:")
for col in LABELS:
    cnt = int(train_df[col].sum())
    print(f"  {col}: {cnt} ({cnt/len(train_df)*100:.1f}%)")

print(f"\n提示:")
print(f"  - 备份文件: {BACKUP_PATH}（如需回滚，手动复制回去即可）")
print(f"  - 改完后建议重新训练: python train.py")
