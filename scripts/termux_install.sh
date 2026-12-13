#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
pkg install -y python git ffmpeg proot-distro
if python -m venv .venv && .venv/bin/python -m pip install --only-binary=:all: -r requirements.txt && .venv/bin/python cli.py doctor; then
 echo 'source .venv/bin/activate && python cli.py ask "mean 1 2 3"'
else
 echo 'Using Debian for glibc ARM64 wheels'
 if ! proot-distro login debian -- true >/dev/null 2>&1; then
  proot-distro install debian
 fi
 proot-distro login debian --bind "$PWD:/opt/manas" -- bash -ec '
 apt-get update
 apt-get install -y python3 python3-venv libgomp1 fonts-noto-core ffmpeg
 cd /opt/manas
 python3 -m venv .venv-linux
 .venv-linux/bin/python -m pip install -r requirements.txt
 .venv-linux/bin/python cli.py doctor'
 echo 'proot-distro login debian --bind "$PWD:/opt/manas"'
 echo 'cd /opt/manas && source .venv-linux/bin/activate && python3 cli.py ask "mean 1 2 3"'
fi
