#!/bin/bash
# 准备模型文件 → ModelScope 部署目录
# 在项目根目录执行: bash cloud_deploy/modelscope/prep_model.sh

set -e

MODEL_SRC="outputs/final"
MODEL_DST="cloud_deploy/modelscope/model"

echo "📦 准备模型文件..."
echo "  源: $MODEL_SRC"
echo "  目标: $MODEL_DST"

mkdir -p "$MODEL_DST"

# 复制模型权重
if [ -f "$MODEL_SRC/model.safetensors" ]; then
    cp "$MODEL_SRC/model.safetensors" "$MODEL_DST/"
    echo "  ✓ model.safetensors"
elif [ -f "$MODEL_SRC/pytorch_model.bin" ]; then
    cp "$MODEL_SRC/pytorch_model.bin" "$MODEL_DST/"
    echo "  ✓ pytorch_model.bin"
else
    echo "  ⚠️ 未找到模型权重文件！"
fi

# 复制配置文件
for f in config.json tokenizer.json tokenizer_config.json vocab.txt special_tokens_map.json; do
    if [ -f "$MODEL_SRC/$f" ]; then
        cp "$MODEL_SRC/$f" "$MODEL_DST/"
        echo "  ✓ $f"
    fi
done

# 复制标签配置
if [ -f "$MODEL_SRC/label_config.json" ]; then
    cp "$MODEL_SRC/label_config.json" "$MODEL_DST/"
    echo "  ✓ label_config.json"
fi

echo "✅ 模型文件准备完成！"
echo ""
echo "下一步：将这些文件上传到 ModelScope 创空间"
echo "  cd cloud_deploy/modelscope"
echo "  git init && git add . && git commit -m 'deploy'"
echo "  然后推送到 ModelScope 空间"
ls -lh "$MODEL_DST/"
