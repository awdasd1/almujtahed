#!/usr/bin/env bash
# يبني تطبيق المغني لماك ويضعه في مجلد التنزيلات.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# بوابة منهجية الضبط (docs/13): لا يُبنى إصدار إن كسرت حالة ذهبية واحدة.
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo "يلزم $ROOT/.venv/bin/python لتشغيل اختبارات منهجية الضبط قبل البناء" >&2
  exit 1
fi
"$ROOT/.venv/bin/python" -m unittest discover -s "$ROOT/tests"

DEST="${1:-$HOME/Downloads/almoghni.app}"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

swiftc -O -target arm64-apple-macosx13.0 -framework Cocoa -framework WebKit \
  -o "$STAGE/almoghni" "$ROOT/macos/AlmoghniLauncher.swift"

mkdir -p "$STAGE/source"
git -C "$ROOT" archive --format=tar HEAD | tar -xf - -C "$STAGE/source"
rm -rf "$STAGE/source/qdrant_service" "$STAGE/source/init_coolify_data.py"
rm -f "$STAGE/source/.env" "$STAGE/source/web_ui/.env"
cp -p "$ROOT/.gitignore" "$ROOT/README.md" "$ROOT/changes.md" "$ROOT/dev.md" \
  "$ROOT/start_local.py" "$ROOT/start_local.sh" "$ROOT/start_local.bat" \
  "$ROOT/local_bundle.py" \
  "$STAGE/source/"
cp -p "$ROOT/web_ui/server.py" "$STAGE/source/web_ui/server.py"
cp -p "$ROOT/web_ui/unified_mcp_engine.py" "$STAGE/source/web_ui/unified_mcp_engine.py"
cp -p "$ROOT/web_ui/shamela_remote_client.py" "$STAGE/source/web_ui/shamela_remote_client.py"
cp -p "$ROOT/web_ui/journey_motion.py" "$STAGE/source/web_ui/journey_motion.py"
cp -p "$ROOT/web_ui/motion_graphics_engine.py" "$STAGE/source/web_ui/motion_graphics_engine.py"
cp -p "$ROOT/web_ui/hyperframes_studio.py" "$STAGE/source/web_ui/hyperframes_studio.py"
cp -p "$ROOT/web_ui/motion_sfx_assets.py" "$STAGE/source/web_ui/motion_sfx_assets.py"
cp -p "$ROOT/web_ui/motion_styles_studio.py" "$STAGE/source/web_ui/motion_styles_studio.py"
cp -p "$ROOT/web_ui/motion_director_pipeline.py" "$STAGE/source/web_ui/motion_director_pipeline.py"
cp -p "$ROOT/web_ui/github_service.py" "$STAGE/source/web_ui/github_service.py"
cp -p "$ROOT/web_ui/simat_engine.py" "$STAGE/source/web_ui/simat_engine.py"
cp -p "$ROOT/web_ui/teardown_reviewer.py" "$STAGE/source/web_ui/teardown_reviewer.py"
cp -p "$ROOT/web_ui/seecode_scholarly.py" "$STAGE/source/web_ui/seecode_scholarly.py"
cp -p "$ROOT/web_ui/rawi_isnad_engine.py" "$STAGE/source/web_ui/rawi_isnad_engine.py"
cp -p "$ROOT/web_ui/mcp_so_directory.py" "$STAGE/source/web_ui/mcp_so_directory.py"
cp -p "$ROOT/web_ui/shamela_pdf.py" "$STAGE/source/web_ui/shamela_pdf.py"
cp -p "$ROOT/web_ui/doc_convert.py" "$STAGE/source/web_ui/doc_convert.py"
cp -p "$ROOT/web_ui/static/js/documents.js" "$STAGE/source/web_ui/static/js/documents.js"
mkdir -p "$STAGE/source/web_ui/tools"
if command -v swiftc >/dev/null 2>&1; then
  swiftc -O -o "$STAGE/source/web_ui/tools/ocr_locate" "$ROOT/macos/ocr_locate.swift" 2>/dev/null || true
fi
cp -p "$ROOT/web_ui/static/js/reader.js" "$STAGE/source/web_ui/static/js/reader.js"
mkdir -p "$STAGE/source/web_ui/static/motion/bukhari" "$STAGE/source/web_ui/static/motion/scholars"
cp -p "$ROOT/web_ui/static/motion/bukhari/"*.png "$STAGE/source/web_ui/static/motion/bukhari/"
cp -p "$ROOT/web_ui/static/motion/scholars/"*.png "$STAGE/source/web_ui/static/motion/scholars/"
cp -p "$ROOT/web_ui/static/js/designs.js" "$STAGE/source/web_ui/static/js/designs.js"
cp -p "$ROOT/web_ui/shamela_local_mcp.py" "$ROOT/web_ui/almoghni_mcp_server.py" \
  "$ROOT/web_ui/shamela_link.py" "$ROOT/web_ui/shamela_search.py" "$ROOT/web_ui/shamela_bridge_worker.py" \
  "$ROOT/web_ui/library_search.py" "$ROOT/web_ui/build_library_index.py" \
  "$ROOT/web_ui/build_ayah_index.py" "$ROOT/web_ui/build_hadith_gradings.py" "$ROOT/web_ui/quran_uthmani.json" \
  "$ROOT/web_ui/hadith_takhrij.py" "$ROOT/web_ui/book_identity.py" \
  "$STAGE/source/web_ui/"
cp -p "$ROOT/web_ui/default_agent_groups.json" "$STAGE/source/web_ui/default_agent_groups.json"
cp -p "$ROOT/web_ui/default_projects.json" "$STAGE/source/web_ui/default_projects.json"
cp -p "$ROOT/web_ui/default_chats.json" "$STAGE/source/web_ui/default_chats.json"
test -s "$STAGE/source/web_ui/default_chats.json"
cp -p "$ROOT/web_ui/anchor_table.json" "$STAGE/source/web_ui/anchor_table.json"
cp -p "$ROOT/web_ui/madhhab_authority.json" "$STAGE/source/web_ui/madhhab_authority.json"
cp -p "$ROOT/web_ui/discipline_books.json" "$STAGE/source/web_ui/discipline_books.json"
cp -p "$ROOT/web_ui/templates/auth.html" "$ROOT/web_ui/templates/index.html" \
  "$STAGE/source/web_ui/templates/"
cp -p "$ROOT/web_ui/static/js/"*.js "$STAGE/source/web_ui/static/js/"
cp -p "$ROOT/web_ui/static/js/projects.js" "$STAGE/source/web_ui/static/js/projects.js"
cp -p "$ROOT/web_ui/static/js/reader.js" "$STAGE/source/web_ui/static/js/reader.js"
cp -p "$ROOT/web_ui/static/js/search.js" "$STAGE/source/web_ui/static/js/search.js"
cp -p "$ROOT/web_ui/static/js/chat.js" "$STAGE/source/web_ui/static/js/chat.js"
cp -p "$ROOT/web_ui/static/js/agents.js" "$STAGE/source/web_ui/static/js/agents.js"
cp -p "$ROOT/web_ui/static/js/share.js" "$STAGE/source/web_ui/static/js/share.js"
cp -p "$ROOT/web_ui/static/js/tools.js" "$STAGE/source/web_ui/static/js/tools.js"
cp -p "$ROOT/web_ui/static/js/shamela_link.js" "$STAGE/source/web_ui/static/js/shamela_link.js"
cp -p "$ROOT/web_ui/static/js/app.js" "$STAGE/source/web_ui/static/js/app.js"
cp -p "$ROOT/web_ui/static/js/force3d.js" "$STAGE/source/web_ui/static/js/force3d.js"
cp -p "$ROOT/web_ui/static/js/echarts.min.js" "$STAGE/source/web_ui/static/js/echarts.min.js"
cp -p "$ROOT/web_ui/static/js/g6.min.js" "$STAGE/source/web_ui/static/js/g6.min.js"
cp -p "$ROOT/web_ui/static/js/g2.min.js" "$STAGE/source/web_ui/static/js/g2.min.js"
mkdir -p "$STAGE/source/web_ui/static/geo"
cp -p "$ROOT/web_ui/static/geo/world.json" "$STAGE/source/web_ui/static/geo/world.json"
mkdir -p "$STAGE/source/web_ui/static/geo/examples"
cp -p "$ROOT/web_ui/static/geo/places.json" "$STAGE/source/web_ui/static/geo/places.json"
cp -p "$ROOT/web_ui/static/geo/examples/"*.js "$STAGE/source/web_ui/static/geo/examples/"
cp -p "$ROOT/web_ui/static/css/claude_theme.css" "$STAGE/source/web_ui/static/css/claude_theme.css"
chmod +x "$STAGE/source/start_local.sh" "$STAGE/source/start_local.py"

rm -rf "$DEST"
mkdir -p "$DEST/Contents/MacOS" "$DEST/Contents/Resources/fonts"
cp "$STAGE/almoghni" "$DEST/Contents/MacOS/almoghni"
cp "$ROOT/macos/launch.sh" "$DEST/Contents/Resources/launch.sh"
mkdir -p "$DEST/Contents/Resources/mcp_daemon"
cp "$ROOT/macos/mcp_daemon/com.almoghni.mcp.plist.template" "$ROOT/macos/mcp_daemon/install_mcp_daemon.sh" "$ROOT/macos/mcp_daemon/uninstall_mcp_daemon.sh" "$DEST/Contents/Resources/mcp_daemon/"
chmod +x "$DEST/Contents/Resources/mcp_daemon/install_mcp_daemon.sh" "$DEST/Contents/Resources/mcp_daemon/uninstall_mcp_daemon.sh"
cp "$ROOT/macos/Info.plist" "$DEST/Contents/Info.plist"
cp "$ROOT/macos/AppIcon.icns" "$DEST/Contents/Resources/AppIcon.icns"
cp "$ROOT/macos/open-board.png" "$DEST/Contents/Resources/open-board.png"
cp "$ROOT/web_ui/static/fonts/Almarai-Regular.ttf" "$ROOT/web_ui/static/fonts/Almarai-Bold.ttf" "$DEST/Contents/Resources/fonts/"
chmod +x "$DEST/Contents/MacOS/almoghni" "$DEST/Contents/Resources/launch.sh"
rsync -a "$STAGE/source/" "$DEST/Contents/Resources/source/"
xattr -cr "$DEST" || true

# --- التوقيع والتوثيق (Developer ID + Notarization) -----------------------
# إن وُجدت شهادة «Developer ID Application» في سلسلة المفاتيح وقّعنا
# بالتصليب الأمني وختم زمني، ثم وثّقنا عند آبل إن توفر ملف اعتماد
# التوثيق (almoghni-notary). بغيابهما يُبنى التطبيق غير موقّع كما
# كان، مع تنبيه. تعطيل التوثيق وحده: ALMOGHNI_NOTARIZE=off
SIGN_ID="${ALMOGHNI_SIGN_ID:-}"
if [ -z "$SIGN_ID" ]; then
  SIGN_ID="$(security find-identity -v -p codesigning 2>/dev/null \
    | grep 'Developer ID Application' | head -1 | sed -E 's/.*"(.*)".*/\1/' || true)"
fi
if [ -n "$SIGN_ID" ]; then
  echo "🔏 التوقيع بهوية: $SIGN_ID"
  codesign --force --options runtime --timestamp \
    --entitlements "$ROOT/macos/entitlements.plist" \
    --sign "$SIGN_ID" "$DEST/Contents/MacOS/almoghni"
  codesign --force --options runtime --timestamp \
    --entitlements "$ROOT/macos/entitlements.plist" \
    --sign "$SIGN_ID" "$DEST"
  codesign --verify --strict --verbose=2 "$DEST"
  NOTARY_PROFILE="${ALMOGHNI_NOTARY_PROFILE:-almoghni-notary}"
  if [ "${ALMOGHNI_NOTARIZE:-on}" != "off" ] \
     && xcrun notarytool history --keychain-profile "$NOTARY_PROFILE" >/dev/null 2>&1; then
    echo "📨 التوثيق عند آبل (قد يستغرق دقائق)…"
    ZIP_TMP="$(mktemp -d)/almoghni-notarize.zip"
    ditto -c -k --keepParent "$DEST" "$ZIP_TMP"
    xcrun notarytool submit "$ZIP_TMP" --keychain-profile "$NOTARY_PROFILE" --wait
    xcrun stapler staple "$DEST"
    xcrun stapler validate "$DEST"
    spctl --assess --type execute --verbose=2 "$DEST" || true
    echo "✅ تطبيق موقّع وموثّق"
  else
    echo "⚠️ وُقّع التطبيق وتخطينا التوثيق (لا ملف اعتماد توثيق «$NOTARY_PROFILE»)"
  fi
else
  echo "⚠️ لا شهادة Developer ID في سلسلة المفاتيح — التطبيق غير موقّع"
fi
DMG="${DEST%.app}.dmg"
DMG_STAGE="$(mktemp -d)"
cp -R "$DEST" "$DMG_STAGE/almoghni.app"
rm -f "$DMG"
hdiutil create -volname almoghni -srcfolder "$DMG_STAGE" -ov -format UDZO "$DMG" >/dev/null
rm -rf "$DMG_STAGE"
echo "$DEST"
echo "$DMG"
