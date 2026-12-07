#!/usr/bin/env bash
# سكربت رفع أدوات المغني + مكتبة الشاملة المستخرجة (19GB) + فهرس SQLite إلى سيرفر Hetzner
# قابل للاستئناف التلقائي لو انقطع الإنترنت أثناء الرفع!
#
# الاستخدام من الماك:
#   SERVER_HOST=root@YOUR_SERVER_IP bash remote_mcp_server/sync_data_to_server.sh
set -euo pipefail

SERVER_HOST="${SERVER_HOST:-}"
if [ -z "$SERVER_HOST" ]; then
  echo "الاستخدام: SERVER_HOST=root@YOUR_SERVER_IP bash remote_mcp_server/sync_data_to_server.sh"
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_REMOTE="/opt/almoghni-mcp"
DATA_REMOTE="/srv/shamela"

echo "=== 1. رفع كود خادم MCP وأدوات الشاملة ==="
ssh "$SERVER_HOST" "mkdir -p $APP_REMOTE/remote_mcp_server $APP_REMOTE/web_ui $DATA_REMOTE/shamela4_data"
rsync -avz --progress \
  "$REPO_ROOT/remote_mcp_server/" \
  "$SERVER_HOST:$APP_REMOTE/remote_mcp_server/"
rsync -avz --progress \
  "$REPO_ROOT/web_ui/shamela_local_mcp.py" \
  "$SERVER_HOST:$APP_REMOTE/web_ui/shamela_local_mcp.py"

echo "=== 2. رفع مكتبة الشاملة المستخرجة (shamela4_data — قابل للاستئناف) ==="
if [ -d "$REPO_ROOT/shamela4_data" ]; then
  rsync -avz --partial --info=progress2 \
    "$REPO_ROOT/shamela4_data/" \
    "$SERVER_HOST:$DATA_REMOTE/shamela4_data/"
else
  echo "⚠️ لم يُعثر على $REPO_ROOT/shamela4_data"
fi

echo "=== 3. رفع فهرس SQLite إن وُجد (أو يمكن بناؤه مباشرةً على السيرفر في دقائق) ==="
for DB_CAND in \
  "$REPO_ROOT/shamela_index.db" \
  "$HOME/Library/Application Support/Almoghni/shamela_index.db" \
  "$HOME/Library/Application Support/Almoghni/runtime/shamela_index.db"; do
  if [ -f "$DB_CAND" ] && [ -s "$DB_CAND" ]; then
    echo "رفع الفهرس: $DB_CAND"
    rsync -avz --partial --progress "$DB_CAND" "$SERVER_HOST:$DATA_REMOTE/shamela_index.db"
    break
  fi
done

echo "=== 4. ضبط صلاحيات القراءة فقط وإعادة تشغيل الخدمة ==="
ssh "$SERVER_HOST" "chown -R almoghni:almoghni $APP_REMOTE && chown -R root:almoghni $DATA_REMOTE && chmod -R g+rX,o-rwx $DATA_REMOTE && systemctl restart almoghni-mcp && sleep 2 && curl -s http://127.0.0.1:8090/health"
echo ""
echo "✅ تم الرفع والتشغيل بنجاح!"
