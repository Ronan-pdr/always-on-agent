#!/usr/bin/env bash
# Rebuild the 2-minute demo film: voice-over -> soundtrack mix -> HTML film -> frames -> MP4.
# Requires macOS (say, afconvert, swift), Node >= 22 and Google Chrome. No downloads.
# Usage: ./make.sh            # full build, MP4 in out/always-on-film.mp4
#        VOICE_DIR=voice-elevenlabs-fr VO_SCRIPT=vo.fr.tsv ./make.sh   # French cut (on-screen text stays English)
#        VOICE_DIR=none ./make.sh    # free macOS voice instead of the committed ElevenLabs clips
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p vo out
VOICE_DIR="${VOICE_DIR:-voice-elevenlabs-en}"
export VO_TSV="${VO_SCRIPT:-vo.tsv}"
if [[ "$VOICE_DIR" != none ]]; then
  for i in 1 2 3 4 5 6 7 8 9; do afconvert -f WAVE -d LEI16@44100 -c 1 "$VOICE_DIR/s$i".* "vo/s$i.wav"; done
else
  while IFS=$'\t' read -r id _ txt; do say -v Daniel -r 175 -o "vo/$id.aiff" "$txt"; afconvert -f WAVE -d LEI16@44100 -c 1 "vo/$id.aiff" "vo/$id.wav"; done < "$VO_TSV"
fi
python3 -I mix.py                       # mix.wav + vo.json (timings and subtitles)
afconvert -f m4af -d aac -b 128000 mix.wav mix.m4a
python3 -I build.py                     # always-on-film.html (self-contained) + capture.html
node framecheck.mjs                     # fails if any element stays outside the safe area
export FRAMES_DIR="${FRAMES_DIR:-${TMPDIR:-/tmp}/always-on-film-frames}"
node frames.mjs || for try in 1 2 3 4; do echo "frame render interrupted, resuming ($try/4)"; RESUME=1 node frames.mjs && break; [[ $try == 4 ]] && exit 1; done   # $FRAMES_DIR/*.jpg, 25 fps, 1920x1080
swift encode.swift "$FRAMES_DIR" mix.m4a out/always-on-film.mp4
