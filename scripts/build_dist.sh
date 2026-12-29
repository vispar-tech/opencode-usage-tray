#!/bin/bash
# Builds a self-contained .app with PyInstaller and packages it into a DMG in dist/.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

if [[ ! -x ".venv/bin/python" ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
fi
if ! .venv/bin/python -c "import PyInstaller" >/dev/null 2>&1; then
  .venv/bin/pip install -q pyinstaller
fi

VERSION="$(.venv/bin/python -c "import sys; sys.path.insert(0, 'src'); import opencode_usage; print(opencode_usage.__version__)")"
ARCH="$(uname -m)"

rm -rf "dist" "build/pyinstaller" "build/dmg"
mkdir -p dist build/pyinstaller build/dmg

.venv/bin/pyinstaller \
  --noconfirm --clean --windowed \
  --name "OpenCode Usage" \
  --osx-bundle-identifier "local.opencode.usage-menubar" \
  --icon "$ROOT/assets/AppIcon.icns" \
  --paths src \
  --distpath dist \
  --workpath build/pyinstaller \
  --specpath build/pyinstaller \
  --hidden-import AppKit \
  --hidden-import Foundation \
  --hidden-import WebKit \
  --hidden-import objc \
  packaging/launcher.py

APP="dist/OpenCode Usage.app"
PLIST="$APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Delete :LSUIElement" "$PLIST" >/dev/null 2>&1 || true
/usr/libexec/PlistBuddy -c "Add :LSUIElement bool true" "$PLIST"
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$PLIST" >/dev/null 2>&1 \
  || /usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string $VERSION" "$PLIST"
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion $VERSION" "$PLIST" >/dev/null 2>&1 \
  || /usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $VERSION" "$PLIST"

# PyInstaller ad-hoc signs; re-sign after editing Info.plist.
codesign --force --deep --sign - "$APP" >/dev/null
# Keep dist/ clean: the .app is self-contained, the intermediate onedir folder is not needed.
rm -rf "dist/OpenCode Usage"

STAGE="build/dmg"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
# Optional volume icon for the DMG window.
if [[ -f "$ROOT/assets/AppIcon.icns" && -x /usr/bin/SetFile ]]; then
  cp "$ROOT/assets/AppIcon.icns" "$STAGE/.VolumeIcon.icns"
  /usr/bin/SetFile -a C "$STAGE" || true
fi
DMG="dist/OpenCode-Usage-${VERSION}-${ARCH}.dmg"
hdiutil create -volname "OpenCode Usage" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null
hdiutil verify "$DMG" >/dev/null
( cd dist && shasum -a 256 "$(basename "$DMG")" > SHA256SUMS )

echo "Built: $DMG"
echo "App:   $APP"
