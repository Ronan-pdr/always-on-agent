# Demo film (2:00)

A 2-minute pre-sales film of the Always-On Ops Agent, in French, with voice-over and subtitles.

| Output | File |
|---|---|
| **Video** MP4 1920×1080, 25 fps, H.264 + AAC, 2:00, 47 MB | [`dist/always-on-film.mp4`](dist/always-on-film.mp4) |
| Standalone web version (open in a browser, plays with sound, seekable, works offline) | [`dist/always-on-film.html`](dist/always-on-film.html) |
| Subtitles (French, SRT for LinkedIn/YouTube/Teams) | [`dist/always-on-film.fr.srt`](dist/always-on-film.fr.srt) |
| Final soundtrack (voice + music mix) | [`dist/soundtrack.m4a`](dist/soundtrack.m4a) |
| Voice-over clips, one per scene | [`dist/voice-over/`](dist/voice-over/) |
| Contact sheet (9 stills for review) | [`dist/stills/contact-sheet.jpg`](dist/stills/contact-sheet.jpg) |
| Hosted interactive version (private until shared) | https://claude.ai/artifact/3NwzeseMz414Db9f3UrubY |

To watch: open `dist/always-on-film.mp4` on GitHub ("View raw" downloads it), or clone the repo and double-click it.
`make.sh` rebuilds everything into `out/`. Copy the result into `dist/` when you want to publish a new cut.

## Storyboard

| Time | Scene | What the viewer sees |
|---|---|---|
| 0:00 | 01 L'alerte | 03:07, checkout p99 8.2 s, errors +340 %, 2,400 payments blocked |
| 0:10 | 02 Le chaos | 5 untriaged incidents, 5 deploys, 3 runbooks: who connects the dots? |
| 0:22 | 03 Reveal | Always-On Ops Agent |
| 0:30 | 03 L'enquête | Agent terminal correlates deploys; the card flips to **P0**; rollback → v4.8.1 |
| 0:55 | 04 Le tri | Queue sorts itself: P0, P1 (same root cause), P2, P2, not an incident; red herring struck out |
| 1:08 | 05 Les contrats | Contract × rule matrix fills in; Sirius goes red; counter reaches 10 GitHub alerts |
| 1:25 | 06 La preuve | Real screenshots of this GitHub repo (issues, finding, triage report) |
| 1:40 | 07 La confiance | Sourced conclusions · it recommends, you decide · it runs by itself |
| 1:52 | End | "Laissez l'agent veiller. Votre équipe peut dormir." |

Every figure in the film comes from the repo data (`issues/`, `deploys/`, `reports/`). The 03:07 clock is a dramatisation.

## How it is built
- `src.html`: the film. Everything on screen is a pure function of time (`renderAt(t)`), so it renders identically in the browser and frame by frame.
- `vo.tsv`: voice-over script, one line per scene (`id`, slot seconds, text). Each line must stay ~1 s shorter than its slot.
- `mix.py`: synthesises the soundtrack (heartbeat, reveal whoosh, P0 ping, matrix ticks, end chord) and mixes the voice-over; writes `vo.json` for subtitles.
- `build.py`: inlines screenshots, subtitles and audio into `always-on-film.html`.
- `frames.mjs` + `cdp.mjs`: headless Chrome renders 3,000 frames. `stills.mjs <t…>` renders single frames for review.
- `encode.swift`: AVFoundation encodes the frames and audio into the MP4.
- `shots.mjs`: re-captures the GitHub screenshots in `shots/`.

## Voice
The published cut uses **ElevenLabs**: voice *Brian* (premade, works on the free plan), model `eleven_v4`, `language_code=fr`, stability 0.5, similarity 0.75, each line generated with the previous and next lines as context. Cost: about 1,150 characters of the 10,000 monthly free quota.
The generated clips are committed in `voice-elevenlabs/`, so the film can be rebuilt **without spending credits**:

```bash
VOICE_DIR=voice-elevenlabs ./make.sh
```

Plain `./make.sh` falls back to the free macOS voice "Thomas". To change the script, edit `vo.tsv`, regenerate only the lines you changed, and keep each line about 1 s shorter than its slot.
