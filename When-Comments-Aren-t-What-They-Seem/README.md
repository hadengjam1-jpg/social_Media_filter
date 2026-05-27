# Zhihu Toxic Comment Dataset for ICL-DiTox

This repository contains a curated dataset extracted from the social media platform **Zhihu**, which was used in the paper:

> **When Comments Aren’t What They Seem: The Social Media Comment Toxicity Detector for Understanding Contextual Comments**  
> *Zichen Song, Xiaopeng Fan, Yutong Wang, Feixuan Yan, Zijin Wu, Zhongfeng Kang*  
> *Lanzhou University, 2025*

# 🧠 ICL-DiTox: Multimodal Contextual Toxicity Detection

This repository accompanies the paper:

> **When Comments Aren’t What They Seem: The Social Media Comment Toxicity Detector for Understanding Contextual Comments**  
> Submitted to *Expert Systems with Applications (ESWA)*

---

## 🔍 Overview

**ICL-DiTox** is a context-aware and multimodal framework for detecting nuanced toxic behavior in online comments. Unlike traditional models that treat comments in isolation, ICL-DiTox simulates interactive threads using large language models and supports multimodal inputs (e.g., memes + text). The framework is particularly suited for multilingual and cross-cultural toxicity analysis across diverse platforms.

---

## 📊 Dataset Description

The dataset contains **5,018 annotated social media comments** from the following platforms:

- **Zhihu**: Academic-style discussions (Chinese)
- **Bilibili**: Informal video comments (Chinese)
- **Weibo**: Mixed-topic microblogging (Chinese)
- **YouTube**: Multilingual global comments (EN, ZH, FR, DE, ES, IT)
- **RedNote**: Lifestyle and social content (Chinese/Korean)

A subset of **1,300 image-text pairs** is provided for evaluating multimodal toxicity detection.

---

## 🧠 Fine-grained Toxicity Taxonomy

Each comment is annotated with:
- A **binary toxicity label** (`toxic` or `non-toxic`)
- A **fine-grained toxicity category**, chosen from:

| Code | Category                  | Description                             |
|------|---------------------------|-----------------------------------------|
| DA   | Direct Abuse              | Slurs, personal insults                 |
| SI   | Sarcasm / Irony           | Mock praise, ironic tone                |
| IB   | Implicit Bias             | Stereotypes or group prejudice          |
| HP   | Homophone / Pun           | Sound-based or visual puns              |
| MB   | Mockery / Belittling      | Dismissive or belittling remarks        |
| HV   | Harassment / Provocation  | Pile-ons, aggressive provocation        |
| CN   | Contextual Non-toxic      | Harsh but acceptable in context         |
| OT   | Other / Unclear           | Ambiguous, unclear or uncategorized     |

We release this taxonomy and sample annotation cues to facilitate reproducibility and further benchmarking.

---

## 📁 Dataset Composition

- All annotations were performed by **three trained annotators**, with adjudication for ambiguous cases.
- **Language-specific guidelines** were used to reduce cultural annotation bias.
- **Balanced distribution** across platforms and toxicity types.
- Full dataset version: `v1.1-multilingual-contextual`
- Fine-grained label file: `taxonomy.csv`
- Train/validation/test splits: `splits/`

Each sample includes:
- Platform name
- Raw text
- (Optional) Image path
- Toxicity label
- Fine-grained category
- Thread context (if applicable)

---

## 🌐 Multimodal Content

- 1,300 comments contain **associated images**, including memes, screenshots, or contextually relevant visuals.
- Visual content is paired with toxic or ambiguous comments for joint reasoning.
- This subset supports evaluation in **cross-modal sarcasm**, **image-based toxicity**, and **visual-linguistic alignment**.

---

## 🧩 Thread Simulation with In-Context Learning

To address implicit and context-dependent toxicity:
- We generate **multi-level conversational threads** using GPT-based simulation.
- Templates reflect role-specific, culturally consistent prompting across languages.
- Generated threads were filtered using a **3-step protocol**:
  - Hallucination removal
  - Toxicity label drift check
  - Coherence and relevance evaluation

Only high-quality threads are retained and made available.

---

## 📄 Reproducibility and Versioning

To ensure full reproducibility:

- The **complete dataset**, prompts, and filtered threads are released with clear version tags.
- **Annotation protocols**, **simulation templates**, and **taxonomy definitions** are documented.
- All data splits (train/val/test) are version-controlled.
- Filtering and simulation outputs are provided separately.

This complies with **ESWA’s reproducibility standards**, including:

- Transparent data release  
- Consistent train/test splits  
- Prompt/label documentation  
- Filtering logs  
- Bias audit metadata  
- SHAP-based interpretability artifacts  

---

## 📌 How to Use This Repository

This repository is intended for:

- Benchmarking context-aware toxicity detection
- Evaluating multimodal social NLP models
- Studying sarcasm, bias, and visual-text interaction
- Extending fine-grained annotation taxonomies

Researchers may reuse the data, taxonomy, prompts, and filtering protocol for academic purposes.

---


## 🧠 Citation

If you use this dataset in your research, please cite our paper:

```bibtex
@article{song2025iclditox,
  title={When Comments Aren’t What They Seem: The Social Media Comment Toxicity Detector for Understanding Contextual Comments},
  author={Song, Zichen and Fan, Xiaopeng and Wang, Yutong and Yan, Feixuan and Wu, Zijin and Kang, Zhongfeng},
  journal={Expert Systems with Applications},
  year={2025}
}

