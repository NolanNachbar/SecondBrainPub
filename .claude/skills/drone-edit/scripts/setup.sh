#!/usr/bin/env bash
# Idempotent setup for the drone-edit skill.
# Installs OpenCV, rawpy, and Pillow to the user site. Free, no API keys.
# FFmpeg must be installed system-wide: sudo apt install ffmpeg
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "ERROR: ffmpeg not found. Install it first:  sudo apt install -y ffmpeg" >&2
  exit 1
fi

if python3 -c "import cv2, numpy, rawpy, PIL" 2>/dev/null; then
  echo "OK: all dependencies already present."
else
  echo "Installing dependencies (OpenCV, rawpy, Pillow)..."
  python3 -m pip install --user --break-system-packages -r "$HERE/requirements.txt"
fi

python3 -c "
import cv2, rawpy
from PIL import Image
import subprocess, json
ffver = subprocess.run(['ffmpeg','-version'],capture_output=True,text=True).stdout.split('\n')[0]
print('OK: drone-edit ready.')
print('  ffmpeg:', ffver)
print('  cv2:', cv2.__version__)
print('  rawpy:', rawpy.__version__)
print('  Pillow:', Image.__version__ if hasattr(Image,'__version__') else 'ok')
"

# Remind about the D-Log M LUT if it is not yet placed.
LUT="$HERE/../luts/dlog-m-rec709.cube"
if [ ! -f "$LUT" ]; then
  echo ""
  echo "NOTE: D-Log M LUT not found at luts/dlog-m-rec709.cube"
  echo "  Download DJI's official LUT from the Mini 5 Pro support page"
  echo "  and place it there to enable --dlog. See luts/README.md."
fi
