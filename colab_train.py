# Colab 训练脚本 —— 复制到 Colab notebook 里逐格运行

# ============================================================
# 第 1 格：挂载 Google Drive + 安装依赖
# ============================================================
from google.colab import drive
drive.mount('/content/drive')

!pip install transformers datasets scikit-learn -q

# ============================================================
# 第 2 格：导入
# ============================================================
import os, json
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch.utils.data import Dataset
from transformers import (
    AutoTokenizer, AutoModelForSequenceClassification,
    TrainingArguments, Trainer, EarlyStoppingCallback,
)
from sklearn.metrics import accuracy_score, precision_recall_fscore_support

print(f"CUDA: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"GPU: {torch.cuda.get_device_name(0)}")
    !nvidia-smi --query-gpu=name,memory.total --format=csv

# ============================================================
# 第 3 格：配置
# ============================================================
LABEL_COLS = ["label_attack", "label_region", "label_race", "label_gender", "label_sarcasm"]
MASK_COLS = ["mask_attack", "mask_region", "mask_race", "mask_gender", "mask_sarcasm"]
NUM_LABELS = 5
MODEL_PATH = "hfl/chinese-macbert-base"
MAX_LEN = 128
BATCH_SIZE = 64
EPOCHS = 5
LR = 2e-5

# 数据路径
DATA_FILE = "/content/drive/MyDrive/train_data.csv"
OUTPUT_DIR = "outputs"

# ============================================================
# 第 4 格：Dataset
# ============================================================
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

class MaskedBCELossTrainer(Trainer):
    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        labels = inputs.pop("labels"); mask = inputs.pop("mask")
        outputs = model(**inputs)
        loss = F.binary_cross_entropy_with_logits(outputs.logits, labels, reduction="none")
        loss = (loss * mask).sum() / (mask.sum() + 1e-8)
        return (loss, outputs) if return_outputs else loss

def compute_metrics(eval_pred):
    logits, labels = eval_pred
    preds = (torch.sigmoid(torch.tensor(logits)).numpy() > 0.5).astype(int)
    labels_bin = (labels > 0.5).astype(int)
    results = {}
    all_f1 = []
    for i, name in enumerate(LABEL_COLS):
        p, r, f1, _ = precision_recall_fscore_support(labels_bin[:, i], preds[:, i], average="binary", zero_division=0)
        results[f"{name}_acc"] = accuracy_score(labels_bin[:, i], preds[:, i])
        results[f"{name}_f1"] = f1; all_f1.append(f1)
    results["macro_f1"] = np.mean(all_f1)
    return results

# ============================================================
# 第 5 格：加载数据 & 拆分
# ============================================================
df = pd.read_csv(DATA_FILE)
print(f"数据: {len(df)} 条")

pos_mask = df[LABEL_COLS].sum(axis=1) > 0
pos_df, neg_df = df[pos_mask], df[~pos_mask]
pos_eval = pos_df.sample(frac=0.2, random_state=42)
pos_train = pos_df.drop(pos_eval.index)
neg_eval_count = min(len(pos_eval), len(neg_df))
neg_eval = neg_df.sample(n=neg_eval_count, random_state=42)
neg_train = neg_df.drop(neg_eval.index)

train_df = pd.concat([pos_train, neg_train]).sample(frac=1, random_state=42)
eval_df = pd.concat([pos_eval, neg_eval]).sample(frac=1, random_state=42)
print(f"Train: {len(train_df)}, Eval: {len(eval_df)}")

# ============================================================
# 第 6 格：训练
# ============================================================
tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_PATH, num_labels=NUM_LABELS,
    problem_type="multi_label_classification", ignore_mismatched_sizes=True,
)

train_ds = ToxicDataset(train_df, tokenizer)
eval_ds = ToxicDataset(eval_df, tokenizer)

args = TrainingArguments(
    output_dir=OUTPUT_DIR, eval_strategy="epoch", save_strategy="epoch",
    learning_rate=LR, per_device_train_batch_size=BATCH_SIZE,
    per_device_eval_batch_size=BATCH_SIZE * 2, num_train_epochs=EPOCHS,
    weight_decay=0.01, logging_steps=50, load_best_model_at_end=True,
    metric_for_best_model="macro_f1", greater_is_better=True,
    save_total_limit=2, fp16=True, dataloader_num_workers=2,
    remove_unused_columns=False, report_to="none",
)

trainer = MaskedBCELossTrainer(
    model=model, args=args, train_dataset=train_ds, eval_dataset=eval_ds,
    data_collator=data_collator, compute_metrics=compute_metrics,
    callbacks=[EarlyStoppingCallback(early_stopping_patience=2)],
)

trainer.train()

# ============================================================
# 第 7 格：保存到 Google Drive
# ============================================================
final_dir = "/content/drive/MyDrive/outputs_final"
trainer.save_model(final_dir)
tokenizer.save_pretrained(final_dir)
with open(os.path.join(final_dir, "label_config.json"), "w") as f:
    json.dump({"labels": LABEL_COLS, "model_path": MODEL_PATH}, f, ensure_ascii=False, indent=2)

eval_result = trainer.evaluate()
print(json.dumps(eval_result, indent=2))
print(f"模型已保存到 Google Drive: {final_dir}")
