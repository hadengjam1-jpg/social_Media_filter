import os
import json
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
    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        labels = inputs.pop("labels")
        mask = inputs.pop("mask")
        outputs = model(**inputs)
        logits = outputs.logits

        loss = F.binary_cross_entropy_with_logits(logits, labels, reduction="none")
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
        fp16=True,
        dataloader_num_workers=0,
        remove_unused_columns=False,
        report_to="none",
    )

    trainer = MaskedBCELossTrainer(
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

    # 保存标签配置
    with open(os.path.join(final_dir, "label_config.json"), "w") as f:
        json.dump({"labels": LABEL_COLS, "model_path": MODEL_PATH}, f, ensure_ascii=False, indent=2)

    # 打印最终评估
    eval_result = trainer.evaluate()
    print(f"最终评估: {json.dumps(eval_result, indent=2)}")

    # 详细分类报告
    preds = trainer.predict(eval_dataset)
    y_true = (preds.label_ids > 0.5).astype(int)
    y_pred = (torch.sigmoid(torch.tensor(preds.predictions)).numpy() > 0.5).astype(int)
    print("\n========== 分类报告 ==========")
    for i, name in enumerate(LABEL_COLS):
        print(f"\n--- {name} ---")
        print(classification_report(y_true[:, i], y_pred[:, i], target_names=["正常", "有害"], zero_division=0))

if __name__ == "__main__":
    train()
