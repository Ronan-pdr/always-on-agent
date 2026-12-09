#!/usr/bin/env bash
# Rebuild the 2-minute demo film: voice-over -> soundtrack mix -> HTML film -> frames -> MP4.
# Requires macOS (say, afconvert, swift), Node >= 22 and Google Chrome. No downloads.
# Usage: ./make.sh            # full build, MP4 in out/always-on-film.mp4
#        VOICE_DIR=my-vo ./make.sh   # use your own s1..s9 .wav voice clips (e.g. ElevenLabs) instead of macOS "Thomas"
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p vo out
if [[ -n "${VOICE_DIR:-}" ]]; then
  for i in 1 2 3 4 5 6 7 8 9; do afconvert -f WAVE -d LEI16@44100 -c 1 "$VOICE_DIR/s$i".* "vo/s$i.wav"; done
else
  while IFS=$'\t' read -r id _ txt; do say -v Thomas -r 175 -o "vo/$id.aiff" "$txt"; afconvert -f WAVE -d LEI16@44100 -c 1 "vo/$id.aiff" "vo/$id.wav"; done < vo.tsv
fi
python3 -I mix.py                       # mix.wav + vo.json (timings and subtitles)
afconvert -f m4af -d aac -b 128000 mix.wav mix.m4a
python3 -I build.py                     # always-on-film.html (self-contained) + capture.html
node frames.mjs                         # frames/*.jpg, 25 fps, 1920x1080
swift encode.swift frames mix.m4a out/always-on-film.mp4
