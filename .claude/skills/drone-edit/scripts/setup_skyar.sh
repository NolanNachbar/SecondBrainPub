#!/usr/bin/env bash
# Optional, one-time setup for AI sky replacement (SkyAR).
#
# SkyAR is heavy (PyTorch) It runs on CPU (slow) or GPU. Clones the repo and installs deps; the pretrained
# model is a large Google Drive file you finish downloading manually (printed below).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:-$HOME/tools/SkyAR}"

echo "Installing SkyAR to: $DEST"
if [ ! -d "$DEST/.git" ]; then
  git clone https://github.com/jiupinjia/SkyAR.git "$DEST"
else
  echo "Repo already present; pulling."
  git -C "$DEST" pull --ff-only || true
fi

echo "Installing Python deps (torch, torchvision, opencv, etc.)..."
python3 -m pip install --user --break-system-packages \
  torch torchvision opencv-python-headless numpy scikit-image

cat <<EOF

------------------------------------------------------------------
SkyAR code is installed at: $DEST

ONE MANUAL STEP - the pretrained model (large Google Drive file):
  1. Open the SkyAR README: https://github.com/jiupinjia/SkyAR
  2. Download the pretrained 'ckpt' (checkpoints_G_coord_resnet50).
     (tip: 'pip install --user gdown' then 'gdown <file-id>' if you have the id)
  3. Unzip so this folder exists:
       $DEST/checkpoints_G_coord_resnet50/

Then enable it for drone-edit by exporting the repo path:
  export DRONE_EDIT_SKYAR="$DEST"
(add that line to ~/.bashrc to make it permanent)

Skybox styles live in: $DEST/skybox/  (use the filename as --sky-replace value)
------------------------------------------------------------------
EOF
