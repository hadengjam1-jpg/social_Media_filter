#作用是引入模型到本地，把模型参数放在了hfcache里
from transformers import AutoTokenizer, AutoModelForMaskedLM
import os
os.environ["DISABLE_SAFETENSORS_CONVERSION"] = "true"
tokenizer = AutoTokenizer.from_pretrained(
    "hfl/chinese-macbert-base",
    cache_dir="D:/aiAgent_Project/social_Media_filter/hf_cache"
)
model = AutoModelForMaskedLM.from_pretrained(
    "hfl/chinese-macbert-base",
    cache_dir="D:/aiAgent_Project/social_Media_filter/hf_cache"
)
print("加载成功")
