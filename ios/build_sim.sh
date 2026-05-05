#!/usr/bin/env bash
# Build for an iOS Simulator and (if booted) install + launch it.
set -euo pipefail
cd "$(dirname "$0")"

DEVICE="${DEVICE:-iPhone 16}"
SCHEME="VirtualGPS"
BUILD_DIR="$(pwd)/build"

if [[ ! -d VirtualGPS.xcodeproj ]]; then
  ./make_project.sh
fi

xcodebuild \
  -project VirtualGPS.xcodeproj \
  -scheme "$SCHEME" \
  -sdk iphonesimulator \
  -configuration Debug \
  -destination "platform=iOS Simulator,name=$DEVICE" \
  -derivedDataPath "$BUILD_DIR" \
  build | xcbeautify 2>/dev/null || \
xcodebuild \
  -project VirtualGPS.xcodeproj \
  -scheme "$SCHEME" \
  -sdk iphonesimulator \
  -configuration Debug \
  -destination "platform=iOS Simulator,name=$DEVICE" \
  -derivedDataPath "$BUILD_DIR" \
  build

APP="$BUILD_DIR/Build/Products/Debug-iphonesimulator/VirtualGPS.app"
echo "built: $APP"

# auto-install + launch on a booted sim if there is one
BOOTED=$(xcrun simctl list devices booted -j | python3 -c "import json,sys;d=json.load(sys.stdin);ids=[x['udid'] for v in d['devices'].values() for x in v if x['state']=='Booted'];print(ids[0] if ids else '')")
if [[ -n "$BOOTED" ]]; then
  xcrun simctl install "$BOOTED" "$APP"
  xcrun simctl launch "$BOOTED" com.virtualgps.app
  open -a Simulator
else
  echo "no booted simulator; open one with:  open -a Simulator"
fi
