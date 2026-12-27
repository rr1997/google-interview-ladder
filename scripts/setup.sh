#!/bin/sh
# One-time setup on a Mac (Apple Silicon). Safe to run again: it skips what is already there.
#   scripts/setup.sh
# Installs the command-line tools from Homebrew, downloads the free Kokoro voice (about 370 MB, from GitHub
# releases of k2-fsa/sherpa-onnx) into tools/, and compiles the small voice worker. Nothing comes from PyPI or npm.
set -e
cd "$(dirname "$0")/.."
REPO=$(pwd)
SHERPA=v2.0.3
SHERPA_DIR="tools/sherpa-onnx-$SHERPA-osx-arm64-shared"
MODEL_DIR="tools/kokoro-multi-lang-v1_0"
RELEASES=https://github.com/k2-fsa/sherpa-onnx/releases/download

echo "1/4  Checking the basics"
command -v python3 >/dev/null || { echo "Python 3 is missing (brew install python)"; exit 1; }
command -v clang++ >/dev/null || { echo "clang++ is missing: run  xcode-select --install"; exit 1; }
[ -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ] || echo "   Note: Google Chrome is needed for the room and the PDFs"
command -v brew >/dev/null || { echo "Homebrew is missing: https://brew.sh"; exit 1; }

echo "2/4  Homebrew tools: d2 (live board), espeak-ng (voice fallback), poppler (PDF previews)"
for f in d2 espeak-ng poppler; do brew list "$f" >/dev/null 2>&1 || brew install "$f"; done

echo "3/4  The Kokoro voice"
mkdir -p tools
if [ ! -d "$SHERPA_DIR" ]; then
  curl -fL --progress-bar -o tools/sherpa.tar.bz2 "$RELEASES/$SHERPA/sherpa-onnx-$SHERPA-osx-arm64-shared.tar.bz2"
  tar xjf tools/sherpa.tar.bz2 -C tools && rm tools/sherpa.tar.bz2
fi
if [ ! -f "$MODEL_DIR/model.onnx" ]; then
  curl -fL --progress-bar -o tools/kokoro.tar.bz2 "$RELEASES/tts-models/kokoro-multi-lang-v1_0.tar.bz2"
  tar xjf tools/kokoro.tar.bz2 -C tools && rm tools/kokoro.tar.bz2
fi

echo "4/4  Compiling the voice worker"
clang++ -std=c++17 -O2 -Wall -Wextra tools/kokoro_worker.cpp -I "$SHERPA_DIR/include" -L "$SHERPA_DIR/lib" \
  -lsherpa-onnx-c-api -Wl,-rpath,"$REPO/$SHERPA_DIR/lib" -o tools/kokoro_worker
python3 -c "import sys; sys.path.insert(0, 'interview_room'); import kokoro_tts as k; \
pcm = k.tts('Setup is complete. See you in the interview room.'); k._worker.stop(); \
print(f'     voice works: {len(pcm) / 48000:.1f} s of audio')"

echo
echo "Done. Start the room:  scripts/run_room.sh"
echo "Then start the Copilot CLI in this folder and say:  \"start google interview\"  or  \"start system design interview\""
echo "Check everything:      python3 tests/run_all.py"
