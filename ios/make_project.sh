#!/usr/bin/env bash
# Generate VirtualGPS.xcodeproj from project.yml using XcodeGen.
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v xcodegen >/dev/null 2>&1; then
  echo "xcodegen not found. install it first:"
  echo "  brew install xcodegen"
  exit 1
fi

xcodegen generate
echo
echo "generated: $(pwd)/VirtualGPS.xcodeproj"
echo "open in Xcode:   open VirtualGPS.xcodeproj"
echo "build for sim:   ./build_sim.sh"
