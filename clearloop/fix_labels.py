"""
根据 conflict_dim 翻转对应的 _label 列（1↔0），严格只改这一列，其余所有列原样保留。
用 utf-8-sig 编码避免乱码。

用法: python fix_labels.py
"""

INPUT = "clearloop/clean_top2000.csv"
OUTPUT = "clearloop/clean_top2000_fixed.csv"

DIM_MAP = {
    "attack": "attack_label",
    "region": "region_label",
    "race": "race_label",
    "gender": "gender_label",
    "sarcasm": "sarcasm_label",
}

# 用逐行方式处理，避免 pandas 改变任何值
with open(INPUT, "r", encoding="utf-8") as fin:
    lines = fin.readlines()

header = lines[0].strip().split(",")
print(f"列名: {header}")

# 找到各 label 列的索引位置
label_col_idx = {}
for dim, col_name in DIM_MAP.items():
    if col_name in header:
        label_col_idx[dim] = header.index(col_name)
        print(f"  {dim} → {col_name} (第{header.index(col_name)}列)")

# 找到 conflict_dim 列索引
conflict_dim_idx = header.index("conflict_dim")
print(f"  conflict_dim → 第{conflict_dim_idx}列\n")

flip_count = 0

for i in range(1, len(lines)):  # 跳过表头
    fields = lines[i].strip().split(",")

    # 取 conflict_dim 值
    dim = fields[conflict_dim_idx]
    if dim not in label_col_idx:
        continue

    target_idx = label_col_idx[dim]
    old_val = int(fields[target_idx])
    new_val = 1 - old_val
    fields[target_idx] = str(new_val)

    # 只改这一个字段，拼回去
    lines[i] = ",".join(fields) + "\n"
    flip_count += 1

    if flip_count <= 5:
        print(f"[行{i}] {dim} → {DIM_MAP[dim]}: {old_val}→{new_val} | {fields[1][:30]}")

print(f"\n共翻转 {flip_count} 行")

with open(OUTPUT, "w", encoding="utf-8") as fout:
    fout.writelines(lines)

print(f"已保存: {OUTPUT}")
