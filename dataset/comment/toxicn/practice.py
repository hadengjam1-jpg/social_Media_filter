import re
import pandas as pd
import json
from typing import Optional
#optional是可选的意思，也就是这个值可以是str和空
def clean_text(text:Optional[str])-> str:
    #pd.isna是一个表示空值的库，假如text满足isna的条件则为true，因为空值有很多种表示形式
    #isinstance是 Python 内置函数，用来判断一个对象是否属于某个类型
    if pd.isna(text) or not isinstance(text,str):
        return ""

    text=re.sub(r'https?://\S+|www\.\S+',"[URL]",text)
    text=re.sub(r'@\w+',"[AT]",text)




    return text
