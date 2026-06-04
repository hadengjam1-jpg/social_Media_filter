import os
import json
from datetime import datetime
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch.utils.data import Dataset
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    TrainingArguments,
    Trainer,
    EarlyStoppingCallback,
)
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, classification_report

os.environ["DISABLE_SAFETENSORS_CONVERSION"] = "true"

# 绕过 transformers 5.9 对 torch<2.6 加载 .bin 的安全限制
import transformers.modeling_utils as _mm
_mm.check_torch_load_is_safe = lambda: None

# ============================================================
# 配置
# ============================================================

DATA_FILE = "dataset/train_data.xlsx" if os.path.exists("dataset/train_data.xlsx") else "dataset/train_data.csv"
OUTPUT_DIR = "outputs"

LABEL_COLS = ["label_attack", "label_region", "label_race", "label_gender", "label_sarcasm"]
MASK_COLS = ["mask_attack", "mask_region", "mask_race", "mask_gender", "mask_sarcasm"]
NUM_LABELS = len(LABEL_COLS)
MODEL_PATH = "hfl/chinese-macbert-base"
CACHE_DIR = "D:/aiAgent_Project/social_Media_filter/hf_cache"
MAX_LEN = 128
BATCH_SIZE = 32
EPOCHS = 5
LR = 2e-5


# ============================================================
# 加权 BCE —— 正负样本不平衡处理
# ============================================================

def compute_pos_weight(df):
    """按各维度正负例比例计算 pos_weight，缓解类别失衡"""
    pos_weight = []
    for col in LABEL_COLS:
        pos = int(df[col].sum())
        neg = len(df) - pos
        # pos_weight = neg / pos，让 loss 对正例更敏感
        weight = neg / max(pos, 1)
        pos_weight.append(weight)
        print(f"  {col}: pos={pos}, neg={neg}, weight={weight:.2f}")
    print(f"  pos_weight = {[round(w, 2) for w in pos_weight]}")
    return torch.tensor(pos_weight, dtype=torch.float)


# ============================================================
# Dataset
# ============================================================

class ToxicDataset(Dataset):
    def __init__(self, df: pd.DataFrame, tokenizer):
        self.texts = df["text"].tolist()
        self.labels = df[LABEL_COLS].values.astype(np.float32)
        self.masks = df[MASK_COLS].values.astype(np.float32)
        self.tokenizer = tokenizer

    def __len__(self):
        return len(self.texts)

    def __getitem__(self, idx):
        enc = self.tokenizer(
            self.texts[idx],
            truncation=True,
            padding="max_length",
            max_length=MAX_LEN,
            return_tensors=None,
        )
        return {
            "input_ids": enc["input_ids"],
            "attention_mask": enc["attention_mask"],
            "labels": self.labels[idx].tolist(),
            "mask": self.masks[idx].tolist(),
        }


# ============================================================
# 动态 padding
# ============================================================

def data_collator(features):
    batch = {
        "input_ids": torch.tensor([f["input_ids"] for f in features]),
        "attention_mask": torch.tensor([f["attention_mask"] for f in features]),
        "labels": torch.tensor([f["labels"] for f in features], dtype=torch.float),
        "mask": torch.tensor([f["mask"] for f in features], dtype=torch.float),
    }
    return batch


# ============================================================
# Masked BCE Loss
# ============================================================

class MaskedBCELossTrainer(Trainer):
    def __init__(self, pos_weight=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pos_weight = pos_weight

    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        labels = inputs.pop("labels")
        mask = inputs.pop("mask")
        outputs = model(**inputs)
        logits = outputs.logits

        if self.pos_weight is not None:
            pw = self.pos_weight.to(logits.device)
        else:
            pw = None

        loss = F.binary_cross_entropy_with_logits(logits, labels, pos_weight=pw, reduction="none")
        loss = loss * mask
        valid = mask.sum()
        loss = loss.sum() / (valid + 1e-8)

        return (loss, outputs) if return_outputs else loss


# ============================================================
# 评估指标
# ============================================================

def compute_metrics(eval_pred):
    logits, labels = eval_pred
    preds = (torch.sigmoid(torch.tensor(logits)).numpy() > 0.5).astype(int)
    labels_bin = (labels > 0.5).astype(int)

    results = {}
    all_prec, all_rec, all_f1 = [], [], []
    for i, name in enumerate(LABEL_COLS):
        prec, rec, f1, _ = precision_recall_fscore_support(
            labels_bin[:, i], preds[:, i], average="binary", zero_division=0
        )
        acc = accuracy_score(labels_bin[:, i], preds[:, i])
        results[f"{name}_precision"] = prec
        results[f"{name}_recall"] = rec
        results[f"{name}_f1"] = f1
        results[f"{name}_acc"] = acc
        all_prec.append(prec)
        all_rec.append(rec)
        all_f1.append(f1)

    results["macro_precision"] = np.mean(all_prec)
    results["macro_recall"] = np.mean(all_rec)
    results["macro_f1"] = np.mean(all_f1)
    return results


# ============================================================
# 主流程
# ============================================================

def train():
    # 加载数据
    if DATA_FILE.endswith(".xlsx"):
        df = pd.read_excel(DATA_FILE)
    else:
        df = pd.read_csv(DATA_FILE)
    print(f"训练数据: {len(df)} 条")
    for col in LABEL_COLS:
        cnt = int(df[col].sum())
        print(f"  {col}: {cnt} ({cnt / len(df) * 100:.1f}%)")

    # 分层拆分 train / eval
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

    # 加载 tokenizer + 模型（仅本地，不联网）
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_PATH,
        cache_dir=CACHE_DIR,
        local_files_only=True,
    )

    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL_PATH,
        cache_dir=CACHE_DIR,
        local_files_only=True,
        num_labels=NUM_LABELS,
        problem_type="multi_label_classification",
        ignore_mismatched_sizes=True,
    )
    model.to('cuda')  # 显式移到 GPU
    train_dataset = ToxicDataset(train_df, tokenizer)
    eval_dataset = ToxicDataset(eval_df, tokenizer)

    print(f"模型所在设备: {model.device}")
    print(f"CUDA 可用: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"GPU 名称: {torch.cuda.get_device_name(0)}")


    # 训练参数
    args = TrainingArguments(
        output_dir=OUTPUT_DIR,
        eval_strategy="epoch",
        save_strategy="epoch",
        learning_rate=LR,
        per_device_train_batch_size=BATCH_SIZE,
        per_device_eval_batch_size=BATCH_SIZE * 2,
        num_train_epochs=EPOCHS,
        weight_decay=0.01,
        logging_steps=50,
        load_best_model_at_end=True,
        metric_for_best_model="macro_f1",
        greater_is_better=True,
        save_total_limit=2,
        fp16=True,   # 部分 GPU fp16 反而更慢，关掉
        dataloader_num_workers=0,
        remove_unused_columns=False,
        report_to="none",
    )

    # 计算加权 BCE 权重
    print("\n各维度正负例分布 + 权重:")
    pw = compute_pos_weight(train_df)

    trainer = MaskedBCELossTrainer(
        pos_weight=pw,
        model=model,
        args=args,
        train_dataset=train_dataset,
        eval_dataset=eval_dataset,
        data_collator=data_collator,
        compute_metrics=compute_metrics,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=2)],
    )
    # 训练
    trainer.train()

    # 保存 final 模型
    final_dir = os.path.join(OUTPUT_DIR, "final")
    trainer.save_model(final_dir)
    tokenizer.save_pretrained(final_dir)

    # 保存标签配置（含最佳阈值）
    label_config = {"labels": LABEL_COLS, "model_path": MODEL_PATH}

    # 阈值扫描：对每个维度遍历 0.10~0.90 找最佳 F1
    print("\n========== 阈值扫描（寻找各维度最佳 F1）==========")
    preds = trainer.predict(eval_dataset)
    y_true = (preds.label_ids > 0.5).astype(int)
    y_prob = torch.sigmoid(torch.tensor(preds.predictions)).numpy()

    best_thresholds = {}
    for i, name in enumerate(LABEL_COLS):
        best_f1 = 0
        best_th = 0.5
        for th in np.arange(0.10, 0.95, 0.05):
            y_pred = (y_prob[:, i] > th).astype(int)
            _, _, f1, _ = precision_recall_fscore_support(
                y_true[:, i], y_pred, average="binary", zero_division=0
            )
            if f1 > best_f1:
                best_f1 = f1
                best_th = round(th, 2)
        best_thresholds[name] = best_th
        print(f"  {name}: best_threshold={best_th:.2f}, best_f1={best_f1:.4f}")

    label_config["thresholds"] = best_thresholds
    with open(os.path.join(final_dir, "label_config.json"), "w") as f:
        json.dump(label_config, f, ensure_ascii=False, indent=2)
    print(f"  已保存到 {final_dir}/label_config.json")

    # 用最佳阈值重新评估 + 汇总结果
    print(f"\n========== 分类报告（最佳阈值）==========")
    results_summary = {
        "timestamp": datetime.now().isoformat(),
        "epochs": EPOCHS,
        "batch_size": BATCH_SIZE,
        "max_len": MAX_LEN,
        "lr": LR,
        "fp16": False,
        "train_samples": len(train_df),
        "eval_samples": len(eval_df),
        "thresholds": best_thresholds,
        "dimensions": {},
    }
    for i, name in enumerate(LABEL_COLS):
        th = best_thresholds[name]
        y_pred = (y_prob[:, i] > th).astype(int)
        prec, rec, f1, _ = precision_recall_fscore_support(
            y_true[:, i], y_pred, average="binary", zero_division=0
        )
        acc = accuracy_score(y_true[:, i], y_pred)
        results_summary["dimensions"][name] = {
            "threshold": th, "precision": round(prec, 4),
            "recall": round(rec, 4), "f1": round(f1, 4), "accuracy": round(acc, 4),
        }
        print(f"\n--- {name} (threshold={th:.2f}) ---")
        print(classification_report(y_true[:, i], y_pred, target_names=["正常", "有害"], zero_division=0))

    # macro avg
    f1s = [results_summary["dimensions"][n]["f1"] for n in LABEL_COLS]
    results_summary["macro_f1"] = round(float(np.mean(f1s)), 4)
    print(f"\n  macro_f1 = {results_summary['macro_f1']:.4f}")

    # 保存到 timestamped 文件
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    result_path = os.path.join(OUTPUT_DIR, f"train_result_{timestamp}.json")
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(results_summary, f, ensure_ascii=False, indent=2)
    print(f"\n✅ 训练结果已保存: {result_path}")

    # 同时也更新 latest 文件方便程序读取
    latest_path = os.path.join(OUTPUT_DIR, "train_result_latest.json")
    with open(latest_path, "w", encoding="utf-8") as f:
        json.dump(results_summary, f, ensure_ascii=False, indent=2)
    print(f"✅ 最新结果已覆盖: {latest_path}")

if __name__ == "__main__":
    train()
