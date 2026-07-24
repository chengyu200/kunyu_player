#!/bin/bash
# deploy.sh — 一键部署鲲宇播放器到 Volumio
# 用法：
#   ./deploy.sh                    # 使用默认密码 volumio
#   VOLUMIO_PASS=xxx ./deploy.sh   # 自定义密码（sudo 操作用）

set -e

VOLUMIO_HOST="192.168.3.220"
VOLUMIO_USER="volumio"
VOLUMIO_PASS="${VOLUMIO_PASS:-volumio}"
REMOTE_DIR="/home/volumio/kunyu_player"
SERVICE_NAME="kunyu-player"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
WHEELS_DIR="${SCRIPT_DIR}/.wheels"
VENDOR_DIR="${SCRIPT_DIR}/vendor"

SSH="ssh -o StrictHostKeyChecking=no ${VOLUMIO_USER}@${VOLUMIO_HOST}"
SCP="scp -o StrictHostKeyChecking=no"

# ─────────────────────────────────────────────
# 步骤 1：在本机准备 vendor/（含 Flask 及全部依赖）
# ─────────────────────────────────────────────
echo "==> [1/4] 在本机准备 Flask 依赖包..."

if [ -d "${VENDOR_DIR}" ] && PYTHONPATH="${VENDOR_DIR}" python3 -c "import flask" 2>/dev/null; then
  echo "     vendor/ 已存在且 Flask 可用，跳过"
else
  echo "     正在下载 wheel..."
  mkdir -p "${WHEELS_DIR}" "${VENDOR_DIR}"

  pip3 download flask requests \
    --dest "${WHEELS_DIR}" \
    --only-binary=:all: \
    -q 2>/dev/null || \
  pip3 download flask requests \
    --dest "${WHEELS_DIR}" \
    -q

  pip3 install flask requests \
    --target "${VENDOR_DIR}" \
    --no-index \
    --find-links "${WHEELS_DIR}" \
    -q

  echo "     依赖包准备完成"
fi

VER=$(PYTHONPATH="${VENDOR_DIR}" python3 -c "import importlib.metadata; print(importlib.metadata.version('flask'))" 2>/dev/null || echo "未知")
echo "     Flask 版本: ${VER}"

# ─────────────────────────────────────────────
# 步骤 2：传输所有文件到 Volumio
# ─────────────────────────────────────────────
echo "==> [2/4] 传输文件到 Volumio..."
${SSH} "mkdir -p ${REMOTE_DIR}/templates"
${SCP} -q "${SCRIPT_DIR}/web_player.py" ${VOLUMIO_USER}@${VOLUMIO_HOST}:${REMOTE_DIR}/
${SCP} -q "${SCRIPT_DIR}/templates/index.html" ${VOLUMIO_USER}@${VOLUMIO_HOST}:${REMOTE_DIR}/templates/
${SCP} -qr "${SCRIPT_DIR}/vendor" ${VOLUMIO_USER}@${VOLUMIO_HOST}:${REMOTE_DIR}/
echo "     文件传输完成"

# ─────────────────────────────────────────────
# 步骤 3：验证 Volumio 上 Flask 可正常 import
# ─────────────────────────────────────────────
echo "==> [3/4] 验证 Volumio 上 Flask 可用..."
${SSH} "PYTHONPATH=${REMOTE_DIR}/vendor python3 -c \"import flask; print('     Flask import 成功')\""

# ─────────────────────────────────────────────
# 步骤 4：写入 systemd 服务并启动
# ─────────────────────────────────────────────
echo "==> [4/4] 配置并启动 systemd 服务..."

# 在本机生成 service 文件，再 scp 传过去，避免 heredoc 被本地 shell 误展开
SERVICE_FILE="${SCRIPT_DIR}/.kunyu-player.service"
cat > "${SERVICE_FILE}" << EOF
[Unit]
Description=Kunyu Player Web UI
After=network.target volumio.service
Wants=volumio.service

[Service]
Type=simple
User=volumio
WorkingDirectory=${REMOTE_DIR}
Environment=PYTHONPATH=${REMOTE_DIR}/vendor
ExecStart=/usr/bin/python3 ${REMOTE_DIR}/web_player.py
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# 先传到家目录，再 sudo 移到 systemd 目录
${SCP} -q "${SERVICE_FILE}" ${VOLUMIO_USER}@${VOLUMIO_HOST}:/home/volumio/kunyu-player.service
${SSH} "echo ${VOLUMIO_PASS} | sudo -S mv /home/volumio/kunyu-player.service /etc/systemd/system/${SERVICE_NAME}.service"
rm -f "${SERVICE_FILE}"

${SSH} "
  set -e
  echo ${VOLUMIO_PASS} | sudo -S systemctl daemon-reload
  echo ${VOLUMIO_PASS} | sudo -S systemctl enable ${SERVICE_NAME} 2>/dev/null
  echo ${VOLUMIO_PASS} | sudo -S systemctl restart ${SERVICE_NAME}
  sleep 2
  echo ${VOLUMIO_PASS} | sudo -S systemctl status ${SERVICE_NAME} --no-pager
"

echo ""
echo "✓ 部署完成！访问地址：http://${VOLUMIO_HOST}:8080"
