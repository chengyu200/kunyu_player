#!/bin/bash
# update.sh — 更新鲲宇播放器到 Volumio（仅更新代码，不重装依赖）
# 用法：./update.sh

set -e

VOLUMIO_HOST="192.168.3.220"
VOLUMIO_USER="volumio"
VOLUMIO_PASS="${VOLUMIO_PASS:-volumio}"
REMOTE_DIR="/home/volumio/kunyu_player"
SERVICE_NAME="kunyu-player"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

SSH="ssh -o StrictHostKeyChecking=no ${VOLUMIO_USER}@${VOLUMIO_HOST}"
SCP="scp -o StrictHostKeyChecking=no"

echo "==> [1/2] 上传代码..."
${SCP} -q "${SCRIPT_DIR}/web_player.py" ${VOLUMIO_USER}@${VOLUMIO_HOST}:${REMOTE_DIR}/
${SCP} -q "${SCRIPT_DIR}/templates/index.html" ${VOLUMIO_USER}@${VOLUMIO_HOST}:${REMOTE_DIR}/templates/
echo "     上传完成"

echo "==> [2/2] 重启服务..."
${SSH} "echo ${VOLUMIO_PASS} | sudo -S systemctl restart ${SERVICE_NAME}"
sleep 2
${SSH} "echo ${VOLUMIO_PASS} | sudo -S systemctl status ${SERVICE_NAME} --no-pager"

echo ""
echo "✓ 更新完成！访问地址：http://${VOLUMIO_HOST}:8080"
