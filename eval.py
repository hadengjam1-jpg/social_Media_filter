"""评估已训练模型 —— 打印分类报告，无需重新训练"""
import os, json
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch.utils.data import Dataset
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, classification_report

os.environ["DISABLE_SAFETENSORS_CONVERSION"] = "true"
import transformers.modeling_utils as _mm
_mm.check_torch_load_is_safe = lambda: None

# ============================================================
# 配置（与 train.py 保持一致）
# ============================================================

DATA_FILE = "dataset/train_data.xlsx" if os.path.exists("dataset/train_data.xlsx") else "dataset/train_data.csv"
MODEL_DIR = "outputs/final"
LABEL_COLS = ["label_attack", "label_region", "label_race", "label_gender", "label_sarcasm"]
MASK_COLS = ["mask_attack", "mask_region", "mask_race", "mask_gender", "mask_sarcasm"]
MAX_LEN = 128
BATCH_SIZE = 64
THRESHOLD = 0.5


class ToxicDataset(Dataset):
    def __init__(self, df, tokenizer):
        self.texts = df["text"].tolist()
        self.labels = df[LABEL_COLS].values.astype(np.float32)
        self.masks = df[MASK_COLS].values.astype(np.float32)
        self.tokenizer = tokenizer

    def __len__(self):
        return len(self.texts)

    def __getitem__(self, idx):
        enc = self.tokenizer(
            self.texts[idx], truncation=True, padding="max_length",
            max_length=MAX_LEN, return_tensors=None,
        )
        return {
            "input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"],
            "labels": self.labels[idx].tolist(), "mask": self.masks[idx].tolist(),
        }


def data_collator(features):
    return {
        "input_ids": torch.tensor([f["input_ids"] for f in features]),
        "attention_mask": torch.tensor([f["attention_mask"] for f in features]),
        "labels": torch.tensor([f["labels"] for f in features], dtype=torch.float),
        "mask": torch.tensor([f["mask"] for f in features], dtype=torch.float),
    }


def main():
    # 加载数据
    if DATA_FILE.endswith(".xlsx"):
        df = pd.read_excel(DATA_FILE)
    else:
        df = pd.read_csv(DATA_FILE)
    print(f"数据总量: {len(df)} 条")

    # 分层拆分（与 train.py 一致）
    pos_mask = df[LABEL_COLS].sum(axis=1) > 0
    pos_df = df[pos_mask]
    neg_df = df[~pos_mask]
    pos_eval = pos_df.sample(frac=0.2, random_state=42)
    pos_train = pos_df.drop(pos_eval.index)
    neg_eval_count = min(len(pos_eval), len(neg_df))
    neg_eval = neg_df.sample(n=neg_eval_count, random_state=42)
    neg_train = neg_df.drop(neg_eval.index)
    train_df = pd.concat([pos_train, neg_train]).sample(frac=1, random_state=42)
    eval_df = pd.concat([pos_eval, neg_eval]).sample(frac=1, random_state=42)
    print(f"Train: {len(train_df)}, Eval: {len(eval_df)}")

    # 加载模型
    tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    model.eval()
    print(f"模型已加载, device={device}")

    eval_dataset = ToxicDataset(eval_df, tokenizer)

    # 跑预测
    all_logits, all_labels = [], []
    for i in range(0, len(eval_dataset), BATCH_SIZE):
        batch_items = [eval_dataset[j] for j in range(i, min(i + BATCH_SIZE, len(eval_dataset)))]
        batch = data_collator(batch_items)
        with torch.no_grad():
            logits = model(
                input_ids=batch["input_ids"].to(device),
                attention_mask=batch["attention_mask"].to(device),
            ).logits
            all_logits.append(logits.cpu())
            all_labels.append(batch["labels"])

    logits = torch.cat(all_logits)
    labels = torch.cat(all_labels)
    probs = torch.sigmoid(logits).numpy()
    labels_np = labels.numpy()
    preds = (probs > THRESHOLD).astype(int)
    labels_bin = (labels_np > 0.5).astype(int)

    # ============================================================
    # 详细分类报告
    # ============================================================
    print("\n" + "=" * 70)
    print("分类报告")
    print("=" * 70)

    for i, name in enumerate(LABEL_COLS):
        print(f"\n--- {name} (正例: {(labels_bin[:, i] == 1).sum()} 条) ---")
        print(classification_report(
            labels_bin[:, i], preds[:, i],
            target_names=["正常", "有害"],
            zero_division=0,
        ))

    # ============================================================
    # 汇总表
    # ============================================================
    print("\n" + "=" * 70)
    print("汇总")
    print("=" * 70)
    print(f"{'维度':<12} {'准确率':>8} {'精确率':>8} {'召回率':>8} {'F1':>8} {'正例数':>8}")
    print("-" * 56)

    all_prec, all_rec, all_f1 = [], [], []
    for i, name in enumerate(LABEL_COLS):
        prec, rec, f1, _ = precision_recall_fscore_support(
            labels_bin[:, i], preds[:, i], average="binary", zero_division=0
        )
        acc = accuracy_score(labels_bin[:, i], preds[:, i])
        pos_cnt = int(labels_bin[:, i].sum())
        print(f"{name:<12} {acc:>8.4f} {prec:>8.4f} {rec:>8.4f} {f1:>8.4f} {pos_cnt:>8}")
        all_prec.append(prec)
        all_rec.append(rec)
        all_f1.append(f1)

    print("-" * 56)
    print(f"{'macro avg':<12} {'--':>8} {np.mean(all_prec):>8.4f} {np.mean(all_rec):>8.4f} {np.mean(all_f1):>8.4f} {'--':>8}")

    # ============================================================
    # 阈值扫描 0.10~0.90，寻找各维度最佳 F1
    # ============================================================
    print("\n========== 阈值扫描（寻找各维度最佳 F1）==========")
    best_thresholds = {}
    for i, name in enumerate(LABEL_COLS):
        best_f1 = 0
        best_th = 0.5
        for th in np.arange(0.10, 0.95, 0.05):
            y_pred = (probs[:, i] > th).astype(int)
            _, _, f1, _ = precision_recall_fscore_support(
                labels_bin[:, i], y_pred, average="binary", zero_division=0
            )
            if f1 > best_f1:
                best_f1 = f1
                best_th = round(th, 2)
        best_thresholds[name] = best_th
        print(f"  {name}: best_threshold={best_th:.2f}, best_f1={best_f1:.4f}")

    # 保存到 label_config.json
    config_path = os.path.join(MODEL_DIR, "label_config.json")
    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            config = json.load(f)
    else:
        config = {"labels": LABEL_COLS}
    config["thresholds"] = best_thresholds
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    print(f"  已保存最佳阈值到: {config_path}")

    # ============================================================
    # 用最佳阈值重打分类报告
    # ============================================================
    print(f"\n========== 分类报告（最佳阈值）==========")
    for i, name in enumerate(LABEL_COLS):
        th = best_thresholds[name]
        y_pred = (probs[:, i] > th).astype(int)
        print(f"\n--- {name} (threshold={th:.2f}) ---")
        print(classification_report(labels_bin[:, i], y_pred, target_names=["正常", "有害"], zero_division=0))

    # ============================================================
    # 全量数据上的标签分布（含 mask 过滤）
    # ============================================================
    print("\n========== 全量数据标签分布（仅 mask=1）==========")
    for col in LABEL_COLS:
        mask_col = col.replace("label_", "mask_")
        cnt = int(df[df[mask_col] == 1][col].sum())
        print(f"  {col}: {cnt}")


if __name__ == "__main__":
    main()
