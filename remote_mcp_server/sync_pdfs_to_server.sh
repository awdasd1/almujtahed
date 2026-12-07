#!/usr/bin/env bash
# سكربت رفع مصوّرات الشاملة (PDF + master.db) إلى سيرفر المغني السحابي (قابل للاستئناف بالكامل)
# الاستخدام:
#   bash remote_mcp_server/sync_pdfs_to_server.sh
# أو بتخصيص المسار:
#   SHAMELA_SRC="/Users/maa/Library/Application Support/Shamela0" SERVER="root@188.40.107.42" bash remote_mcp_server/sync_pdfs_to_server.sh
set -euo pipefail

SERVER="${SERVER:-root@188.40.107.42}"
SHAMELA_SRC="${SHAMELA_SRC:-$HOME/Library/Application Support/Shamela0}"
MASTER_DB="$SHAMELA_SRC/database/master.db"
PDF_DIR="$SHAMELA_SRC/pdf"

if [ ! -f "$MASTER_DB" ]; then
  echo "❌ لم يُعثر على قاعدة الفهرس: $MASTER_DB" >&2
  exit 1
fi
if [ ! -d "$PDF_DIR" ]; then
  echo "❌ لم يُعثر على مجلد المصوّرات: $PDF_DIR" >&2
  exit 1
fi

echo "📂 تهيئة المجلدات على السيرفر ($SERVER)…"
ssh "$SERVER" "mkdir -p /srv/shamela/database /srv/shamela/pdf && chown -R almoghni:almoghni /srv/shamela/database /srv/shamela/pdf"

echo "1/2 📤 رفع master.db (~15 MB)…"
rsync -avh --partial --progress "$MASTER_DB" "$SERVER:/srv/shamela/database/master.db"

echo "2/2 📤 رفع مجلد المصوّرات pdf/ (45 GB — قابل للاستئناف لو انقطع الاتصال)…"
rsync -avh --partial --progress "$PDF_DIR/" "$SERVER:/srv/shamela/pdf/"

echo "🔐 ضبط الصلاحيات وإعادة تشغيل خدمة almoghni-mcp لتفعيل المصوّرات فورًا…"
ssh "$SERVER" "chown -R almoghni:almoghni /srv/shamela/database /srv/shamela/pdf && systemctl restart almoghni-mcp && sleep 2 && curl -sS https://mcp.almoghni.ai/health"
echo ""
echo "✅ اكتمل رفع المصوّرات وتفعيلها على https://mcp.almoghni.ai!"
