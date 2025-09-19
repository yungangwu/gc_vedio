#!/bin/bash

# Auto Edit GPU加速启动脚本

# 设置脚本目录为工作目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 检查Python是否可用
if ! command -v python3 &> /dev/null; then
    echo "错误: Python3 未找到"
    exit 1
fi

# 检查配置文件是否存在
if [ ! -f "auto_edit_config.json" ]; then
    echo "配置文件不存在，将使用默认配置"
fi

# 设置环境变量
export PYTHONPATH="$SCRIPT_DIR:$PYTHONPATH"

# 运行启动器
python3 auto_edit_launcher.py "$@"