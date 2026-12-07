#!/usr/bin/env bash
# سكربت تجهيز خادم الشاملة MCP البعيد على Ubuntu 24.04 (Hetzner Bare-Metal)
# يُشغّل مرة واحدة على السيرفر كـ root:
#   sudo DOMAIN=mcp.yourdomain.com bash deploy_hetzner.sh
set -euo pipefail

DOMAIN="${DOMAIN:-}"
WORKERS="${WORKERS:-8}"
APP_DIR="/opt/almoghni-mcp"
DATA_DIR="/srv/shamela"
USER_NAME="almoghni"

echo "=== 1. تحديث النظام وتفعيل التحديثات الأمنية التلقائية ==="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip sqlite3 rsync ufw unattended-upgrades caddy curl jq

dpkg-reconfigure -f noninteractive unattended-upgrades || true

echo "=== 2. ضبط جدار الحماية UFW (إغلاق كل المنافذ عدا SSH و HTTPS) ==="
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "=== 3. إنشاء مستخدم غير جذري (non-root) ومسارات الخدمة والبيانات ==="
id -u "$USER_NAME" &>/dev/null || useradd --system --create-home --shell /usr/sbin/nologin "$USER_NAME"
mkdir -p "$APP_DIR/web_ui" "$APP_DIR/remote_mcp_server" "$DATA_DIR/shamela4_data"

echo "=== 4. إعداد بيئة Python المعزولة ==="
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --upgrade pip -q
if [ -f "$APP_DIR/remote_mcp_server/requirements.txt" ]; then
  "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/remote_mcp_server/requirements.txt" -q
fi

echo "=== 5. توليد مفتاح وصول أولي عشوائي قوي إذا لم يوجد ==="
ENV_FILE="$APP_DIR/mcp.env"
if [ ! -f "$ENV_FILE" ]; then
  GEN_TOKEN="almoghni_$(openssl rand -hex 24)"
  cat > "$ENV_FILE" <<EOF
SHAMELA_DATA_DIR=$DATA_DIR/shamela4_data
SHAMELA_DB_PATH=$DATA_DIR/shamela_index.db
ALMOGHNI_WEB_UI_DIR=$APP_DIR/web_ui
REMOTE_SHAMELA_TOKEN=$GEN_TOKEN
REMOTE_SHAMELA_TOKENS_FILE=$APP_DIR/tokens.json
REMOTE_SHAMELA_RPM=240
REMOTE_SHAMELA_HEAVY_RPM=24
REMOTE_SHAMELA_MAX_HEAVY=6
PYTHONUTF8=1
EOF
  chmod 600 "$ENV_FILE"
  echo "🔑 مفتاح الوصول الأولي (احفظه في مكان آمن): $GEN_TOKEN"
fi

if [ ! -f "$APP_DIR/tokens.json" ]; then
  echo '{}' > "$APP_DIR/tokens.json"
  chmod 600 "$APP_DIR/tokens.json"
fi

chown -R "$USER_NAME:$USER_NAME" "$APP_DIR"
chown -R root:"$USER_NAME" "$DATA_DIR"
chmod -R g+rX,o-rwx "$DATA_DIR"

echo "=== 6. إنشاء خدمة systemd متعددة العمّال ($WORKERS workers · Zero Query Logging) ==="
cat > /etc/systemd/system/almoghni-mcp.service <<EOF
[Unit]
Description=Almoghni Remote Shamela MCP Server (Read-Only)
After=network.target

[Service]
Type=exec
User=$USER_NAME
Group=$USER_NAME
WorkingDirectory=$APP_DIR/remote_mcp_server
EnvironmentFile=$APP_DIR/mcp.env
ExecStart=$APP_DIR/.venv/bin/gunicorn mcp_api:app \
  --workers $WORKERS \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 127.0.0.1:8090 \
  --timeout 120 \
  --keep-alive 15 \
  --access-logfile /dev/null
Restart=always
RestartSec=3
NoNewPrivileges=true
ProtectSystem=strict
ReadOnlyPaths=$DATA_DIR
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable almoghni-mcp.service

if [ -n "$DOMAIN" ]; then
  echo "=== 7. تهيئة Caddy لشهادة HTTPS تلقائية لـ $DOMAIN (بلا تسجيل استعلامات) ==="
  cat > /etc/caddy/Caddyfile <<EOF
$DOMAIN {
    reverse_proxy 127.0.0.1:8090
    encode gzip zstd
    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
        X-Content-Type-Options "nosniff"
        -Server
    }
}
EOF
  systemctl reload caddy || systemctl restart caddy
else
  echo "ℹ️ لم يُمرر DOMAIN؛ عند جاهزية النطاق أضفه في /etc/caddy/Caddyfile وأعد تحميل caddy."
fi

echo "✅ اكتمل تجهيز السيرفر! الخطوة التالية: ارفع الكود والبيانات عبر sync_data_to_server.sh ثم شغّل: systemctl restart almoghni-mcp"
