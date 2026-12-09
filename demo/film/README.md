# Demo film (2:00)

A 2-minute pre-sales film of the Always-On Ops Agent, in English, with voice-over and subtitles. A French voice-over is kept as an alternative cut.

| Output | File |
|---|---|
| **Video** MP4 1920×1080, 25 fps, H.264 + AAC, 2:00, 47 MB | [`dist/always-on-film.mp4`](dist/always-on-film.mp4) |
| Standalone web version (open in a browser, plays with sound, seekable, works offline) | [`dist/always-on-film.html`](dist/always-on-film.html) |
| Subtitles (English, SRT for LinkedIn/YouTube/Teams) | [`dist/always-on-film.en.srt`](dist/always-on-film.en.srt) |
| Final soundtrack (voice + music mix) | [`dist/soundtrack.m4a`](dist/soundtrack.m4a) |
| Voice-over clips, one per scene | [`dist/voice-over/`](dist/voice-over/) |
| Contact sheet (9 stills for review) | [`dist/stills/contact-sheet.jpg`](dist/stills/contact-sheet.jpg) |
| Hosted interactive version (private until shared) | https://claude.ai/artifact/3NwzeseMz414Db9f3UrubY |

To watch: open `dist/always-on-film.mp4` on GitHub ("View raw" downloads it), or clone the repo and double-click it.
`make.sh` rebuilds everything into `out/`. Copy the result into `dist/` when you want to publish a new cut.

## Storyboard

The cast: an on-call engineer who is asleep, and **Hoot**, the owl who watches prod (the agent's mascot: an owl is a night watcher).

| Time | Scene | What the viewer sees | Gag |
|---|---|---|---|
| 0:00 | 01 The alert | Bedroom at night, phone buzzing, alarm clock 03:07; checkout p99 8.2 s, errors +340 %, 2,400 payments blocked | "… and on-call is snoring." (snoring) |
| 0:10 | 02 The chaos | 5 untriaged tickets fall onto a conspiracy wall, red yarn to 5 deploys and 3 runbooks | "(spoiler: nobody. It's 3 a.m.)" (ticking clock) |
| 0:22 | 03 Reveal | Hoot swoops in: Always-On Ops Agent | "← Hoot, on call since forever" (hoo-hoo) |
| 0:30 | 03 The investigation | Detective Hoot reads the terminal with a magnifier; deploys correlated; a **GUILTY** stamp slams the P0 | "Guilty: payment-service v4.8.2. Alibi: none." (walking bass, stamp thud) |
| 0:55 | 04 The triage | Queue bounces into P0/P1/P2/P2; the red herring swims away as an actual red fish; the feature request is kicked into the BACKLOG | "an actual red herring", "yeet." (boings, bubbles) |
| 1:08 | 05 The contracts | Matrix fills in, judge Hoot bangs the gavel, Sirius gets a red card, counter reaches 10 | (gavel ×2, referee whistle) |
| 1:25 | 06 The proof | Real screenshots of this GitHub repo | "Yes, the owl wrote all of it. →" |
| 1:40 | 07 The trust | Sourced · it recommends, you decide · it runs by itself | "The owl cites its sources / never touches prod / never sleeps." |
| 1:52 | End | Same bedroom: the engineer sleeps peacefully, Hoot watches from the headboard | "Let the agent keep watch. Your team can sleep." (calm snore, sleepy hoot) |

Every figure in the film comes from the repo data (`issues/`, `deploys/`, `reports/`). The 03:07 clock and the bedroom are dramatisation. Humour stays in the film: the agent's own outputs remain dry (see `CLAUDE.md`, "Humour has one seat").

## How it is built
- `src.html`: the film. Everything on screen is a pure function of time (`renderAt(t)`), so it renders identically in the browser and frame by frame.
- `vo.tsv`: voice-over script, one line per scene (`id`, slot seconds, text). Each line must stay ~1 s shorter than its slot.
- `mix.py`: synthesises the whole soundtrack and every sound effect (phone buzz, snores, ticking clock, owl hoots, detective bass, stamp, boings, bubbles, gavel, whistle, end chord) with the standard library, then mixes the voice-over; writes `vo.json` for subtitles.
- `build.py`: inlines screenshots, subtitles and audio into `always-on-film.html`.
- `framecheck.mjs`: samples the film every 0.5 s and fails if any visible element stays outside the safe area (x 60–1860, y 20–1060) for more than 1 s. `make.sh` runs it before rendering.
- `frames.mjs` + `cdp.mjs`: headless Chrome renders 3,000 frames. `stills.mjs <t…>` renders single frames for review.
- `encode.swift`: AVFoundation encodes the frames and audio into the MP4.
- `shots.mjs`: re-captures the GitHub screenshots in `shots/`.

## Voice
The published cut is in **English**, voiced with **ElevenLabs**: premade voice *Brian* (works on the free plan), model `eleven_v4`, stability 0.5, similarity 0.75, each line generated with the previous and next lines as context. About 1,150 characters per language out of the 10,000 monthly free quota.
The generated clips are committed, so the film can be rebuilt **without spending credits**:

```bash
./make.sh                                                      # English (default): voice-elevenlabs-en/ + vo.tsv
VOICE_DIR=voice-elevenlabs-fr VO_SCRIPT=vo.fr.tsv ./make.sh    # French voice-over (on-screen text stays English)
VOICE_DIR=none ./make.sh                                       # free macOS voice "Daniel", no ElevenLabs
```

To change the script, edit `vo.tsv`, regenerate only the lines you changed, and keep each line about 1 s shorter than its slot.
