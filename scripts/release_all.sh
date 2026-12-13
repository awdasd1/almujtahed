#!/usr/bin/env bash
# سكربت الإصدار والمزامنة الشاملة للمغني:
# يحدّث جميع النسخ الأربع (ماك + ويندوز + الخادم السحابي mcp.almoghni.ai + جيت هب)
# ويرفع نسختَي التحميل (almoghni.dmg و almoghni.exe) وسجل الإصدارات إلى الموقع الرسمي https://almoghni.ai
#
# الاستخدام:
#   bash scripts/release_all.sh
#   SKIP_PUSH=1 bash scripts/release_all.sh   # إن كان الدفع إلى main قد تم مسبقًا
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SERVER="${SERVER:-root@188.40.107.42}"
APP_VERSION="$(grep -m1 '^## ' "$ROOT/changes.md" | sed 's/^## \([0-9.]*\).*/\1/')"
[ -n "$APP_VERSION" ] || { echo "❌ تعذر استخراج رقم الإصدار من changes.md" >&2; exit 1; }

echo "============================================================"
echo "🚀 بدء النشر الشامل للمغني — الإصدار $APP_VERSION"
echo "============================================================"

# 1. جيت هب (التحقق من دفع main إن لم يُطلب التخطي)
if [ "${SKIP_PUSH:-0}" != "1" ]; then
  echo "1/6 📤 دفع الفرع main إلى GitHub…"
  git -C "$ROOT" push origin main
else
  echo "1/6 ⏭️ تخطي git push (SKIP_PUSH=1)"
fi

# 2. بناء نسخة ماك (almoghni.app + almoghni.dmg) مع بوابة الاختبارات
echo "2/6 🍎 بناء نسخة ماك (almoghni.app و almoghni.dmg)…"
bash "$ROOT/macos/build_app.sh" "$HOME/Downloads/almoghni.app"

# تثبيت/مزامنة التطبيق المحلي على ماك + مجلد runtime
echo "    ↳ تثبيت النسخة الجديدة في /Applications/almoghni.app و runtime…"
pkill -f "almoghni.app" || true
PIDS="$(lsof -ti :8085 2>/dev/null || true)"
[ -n "$PIDS" ] && kill -9 $PIDS 2>/dev/null || true
sleep 1
rm -rf /Applications/almoghni.app
cp -R "$HOME/Downloads/almoghni.app" /Applications/almoghni.app
if [ -d "$HOME/Library/Application Support/Almoghni/runtime" ]; then
  rsync -a \
    --exclude='.venv/' \
    --exclude='__pycache__/' \
    --exclude='*.db' \
    --exclude='*.sqlite' \
    --exclude='shamela4_data/' \
    --exclude='models/' \
    --exclude='uploads/' \
    --exclude='remote_shamela_config.json' \
    "/Applications/almoghni.app/Contents/Resources/source/" \
    "$HOME/Library/Application Support/Almoghni/runtime/"
fi

# 3. بناء نسخة ويندوز (almoghni.exe) بالتجميع المتقاطع عبر .NET 8
echo "3/6 🪟 بناء نسخة ويندوز (almoghni.exe)…"
bash "$ROOT/windows/build_app.sh" "$HOME/Downloads/almoghni.exe"

# 4. مزامنة الخادم السحابي mcp.almoghni.ai وإعادة تشغيله
echo "4/6 ☁️ مزامنة الخادم السحابي mcp.almoghni.ai ($SERVER:/opt/almoghni-mcp/)…"
rsync -az \
  --exclude='__pycache__/' \
  "$ROOT/remote_mcp_server/" \
  "$SERVER:/opt/almoghni-mcp/remote_mcp_server/"

CLOUD_WEB_UI_FILES=(
  "shamela_local_mcp.py"
  "library_search.py"
  "almoghni_mcp_server.py"
  "book_identity.py"
  "hadith_takhrij.py"
  "rawi_isnad_engine.py"
  "shamela_pdf.py"
  "quran_uthmani.json"
  "anchor_table.json"
  "madhhab_authority.json"
  "discipline_books.json"
  "build_ayah_index.py"
  "build_hadith_gradings.py"
  "build_library_index.py"
)
RSYNC_WEB_PATHS=()
for f in "${CLOUD_WEB_UI_FILES[@]}"; do
  [ -f "$ROOT/web_ui/$f" ] && RSYNC_WEB_PATHS+=("$ROOT/web_ui/$f")
done
rsync -az "${RSYNC_WEB_PATHS[@]}" "$SERVER:/opt/almoghni-mcp/web_ui/"
ssh "$SERVER" 'chown -R almoghni:almoghni /opt/almoghni-mcp && systemctl restart almoghni-mcp && sleep 2 && curl -fsS http://127.0.0.1:8090/health && echo ""'

# 5. نسخ المثبّتين إلى مجلد الموقع الرسمي ومزامنة https://almoghni.ai
echo "5/6 🌐 تحديث الموقع الرسمي https://almoghni.ai بالنسختين ($APP_VERSION)…"
mkdir -p "$ROOT/website/files/downloads"
cp -f "$HOME/Downloads/almoghni.dmg" "$ROOT/website/files/downloads/almoghni.dmg"
cp -f "$HOME/Downloads/almoghni.exe" "$ROOT/website/files/downloads/almoghni.exe"
SYNC_INSTALLERS=1 SERVER="$SERVER" bash "$ROOT/website/deploy/sync_site_to_server.sh"

# 6. إعادة تشغيل تطبيق ماك والتحقق الحي من كل الجهات
echo "6/6 ✅ تشغيل تطبيق ماك والتحقق الحي من جميع الجهات…"
open -a /Applications/almoghni.app
for i in $(seq 1 25); do
  if curl -fsS http://127.0.0.1:8085/changes.md 2>/dev/null | grep -q "$APP_VERSION"; then
    echo "   ✓ ماك المحلي حيّ بالإصدار: $APP_VERSION"
    break
  fi
  sleep 1
done

echo "   ✓ فحص الخادم السحابي https://mcp.almoghni.ai/health:"
curl -fsS https://mcp.almoghni.ai/health && echo ""
echo "   ✓ فحص كتالوج الموقع https://almoghni.ai/data/catalog.json:"
curl -fsS https://almoghni.ai/data/catalog.json | head -n 22
echo ""
echo "🎉 اكتمل النشر الشامل للإصدار $APP_VERSION على (GitHub · Cloud MCP · macOS · Windows · almoghni.ai)!"
