#!/usr/bin/env bash
# سكربت مزامنة موقع المغني (https://almoghni.ai) إلى السيرفر الحالي (Hetzner)
# يحدّث بيانات سجل الإصدارات تلقائيًا من changes.md ويرفع ملفات الموقع دون المساس بقاعدة البيانات أو ملفات لوحة التحكم
# الاستخدام:
#   bash website/deploy/sync_site_to_server.sh
# أو مع تحديث نسختي المثبّت (almoghni.exe و almoghni.dmg):
#   SYNC_INSTALLERS=1 bash website/deploy/sync_site_to_server.sh
set -euo pipefail

SERVER="${SERVER:-root@188.40.107.42}"
SYNC_INSTALLERS="${SYNC_INSTALLERS:-0}"
ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
SITE_DIR="$ROOT_DIR/website"

echo "1/4 📄 تحديث changelog.json و catalog.json من changes.md…"
python3 "$SITE_DIR/build_data.py"

echo "2/4 📤 رفع ملفات واجهة الموقع وبياناته إلى $SERVER:/var/www/almoghni/…"
RSYNC_ARGS=(
  -az
  --exclude='deploy/'
  --exclude='build_data.py'
  --exclude='.DS_Store'
  --exclude='files/agents/'
  --exclude='files/chats/'
  --exclude='files/manuscripts/'
  --exclude='files/news/'
  --exclude='files/patterns/'
  --exclude='files/projects/'
  --exclude='files/reading/'
  --exclude='files/tools/'
)
if [ "$SYNC_INSTALLERS" != "1" ]; then
  RSYNC_ARGS+=(--exclude='files/downloads/')
fi

rsync "${RSYNC_ARGS[@]}" "$SITE_DIR/" "$SERVER:/var/www/almoghni/"

echo "3/4 ⚙️ تحديث خدمة API (site_api.py) وإعادة تشغيلها…"
rsync -az "$SITE_DIR/deploy/site_api.py" "$SERVER:/opt/almoghni-site/site_api.py"
ssh "$SERVER" 'chown -R www-data:www-data /var/www/almoghni /var/lib/almoghni-site && chmod -R a+rX /var/www/almoghni && chmod 755 /opt/almoghni-site/site_api.py && systemctl restart almoghni-site-api'

echo "4/4 ✅ فحص حي للخدمة والموقع…"
ssh "$SERVER" 'curl -sS http://127.0.0.1:8901/api/stats && echo ""'
echo "✅ اكتملت مزامنة موقع المغني على $SERVER بنجاح!"
