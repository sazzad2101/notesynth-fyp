#!/bin/bash
# Double-click: runs every automated test (no AI calls, free, ~1 minute).
cd "$(dirname "$0")" || exit 1
clear
echo "NoteSynth automated tests"; echo "========================="
# one-time: libraries for passkeys and the authenticator QR code
if ! .venv/bin/python -c "import webauthn, segno" 2>/dev/null; then
  echo "Installing the security libraries (one time, needs internet)..."
  .venv/bin/pip install -q "webauthn==3.0.1" "segno==1.6.6" || { read -n 1 -s -r -p "Install failed. Press any key."; exit 1; }
fi
# one-time (18 Nov): security updates of four libraries (sign-in tokens, web requests, certificates)
if ! .venv/bin/python -c "import jwt,urllib3,sys; v=lambda m: tuple(int(x) for x in m.__version__.split('.')[:2]); sys.exit(0 if v(jwt)>=(2,15) and v(urllib3)>=(2,8) else 1)" 2>/dev/null; then
  echo "Installing security updates (one time, needs internet)..."
  .venv/bin/pip install -q "PyJWT==2.15.0" "urllib3==2.8.0" "certifi==2026.10.23" "pyasn1==0.6.5" "lxml==6.1.0" || { read -n 1 -s -r -p "Install failed. Press any key."; exit 1; }
fi
.venv/bin/python -m pytest -q tests/
echo
read -n 1 -s -r -p "Done. Press any key to close this window."
