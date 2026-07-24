#!/bin/bash
# 启动鲲宇播放器（本地开发用）
# 用法：
#   ./run.sh        → 启动 pygame 本地 UI
#   ./run.sh web    → 启动 Web 版（浏览器访问 http://localhost:8080）

set -e

cd "$(dirname "$0")"

export PYTHONPATH="$(pwd)/vendor:${PYTHONPATH}"

VENV_DIR="$(pwd)/.venv"
PYTHON="${VENV_DIR}/bin/python3"
PIP="${VENV_DIR}/bin/pip3"

# ---------- 寻找合适的系统 Python（pygame 不支持 Python 3.14） ----------
find_sys_python() {
  for py in /usr/local/bin/python3.12 /usr/local/bin/python3.13 \
            /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.13 \
            python3.12 python3.13; do
    if command -v "$py" >/dev/null 2>&1; then
      echo "$py"
      return 0
    fi
  done
  # 兜底：用默认 python3（可能会遇到 pygame 不兼容问题）
  echo "python3"
}

# ---------- 检查并自动创建虚拟环境 ----------
if [ ! -x "$PYTHON" ]; then
  echo "[run] 虚拟环境未找到，正在自动创建..."

  SYS_PYTHON=$(find_sys_python)
  echo "[run] 使用系统 Python：$($SYS_PYTHON --version 2>&1)"

  # 创建虚拟环境
  "$SYS_PYTHON" -m venv "$VENV_DIR"
  echo "[run] 虚拟环境已创建：$VENV_DIR"

  # 安装依赖
  echo "[run] 正在安装依赖（flask, requests, pygame）..."
  "$PIP" install --upgrade pip
  "$PIP" install flask requests pygame
  echo "[run] 依赖安装完成"
fi

# ---------- 启动 ----------
if [ "$1" = "web" ]; then
  echo "启动 Web 版播放器... http://localhost:8080"
  "$PYTHON" web_player.py
else
  echo "启动本地 pygame UI..."
  "$PYTHON" kunyu_player.py
fi
