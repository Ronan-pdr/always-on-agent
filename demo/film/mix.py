"""Synthesise the film's soundtrack (stdlib only) and mix the voice-over on top.

Writes mix.wav (120 s, 44.1 kHz mono) and vo.json (per-scene voice timings + subtitles).
Every sound effect is generated here: no samples, no downloads, no credits.
"""
import array
import json
import math
import random
import wave

SR = 44100
DUR = 120
N = SR * DUR
buf = array.array('f', [0.0]) * N
rnd = random.Random(7)


def add(t0, dur, fn, amp):
    a = int(t0 * SR)
    b = min(N, int((t0 + dur) * SR))
    for i in range(a, b):
        buf[i] += amp * fn((i - a) / SR)


def noise_burst(t0, dur, amp, smooth=0.3, shape=lambda p: 1 - p):
    lp, a, b = 0.0, int(t0 * SR), min(N, int((t0 + dur) * SR))
    for i in range(a, b):
        p = (i - a) / max(1, b - a)
        lp += (rnd.uniform(-1, 1) - lp) * smooth
        buf[i] += amp * lp * shape(p)


sine = lambda f: (lambda x: math.sin(2 * math.pi * f * x))

# --- bed: a soft night drone, quieter than before so the gags read ---
for i in range(N):
    t = i / SR
    env = min(1, t / 2) * min(1, (DUR - t) / 3)
    sw = 0.5 + 0.5 * math.sin(2 * math.pi * t / 16)
    buf[i] += env * (0.03 * math.sin(2 * math.pi * 55 * t) + 0.02 * math.sin(2 * math.pi * 82.41 * t) * sw)

# --- S1 (0-10): phone buzzing on the nightstand, then the on-call snores ---
for k in range(3):
    add(0.5 + k * 0.9, 0.55, lambda x: (1 if math.sin(2 * math.pi * 150 * x) > 0 else -1) * (0.6 + 0.4 * math.sin(2 * math.pi * 23 * x)), 0.05)


def snore(t0, amp):
    noise_burst(t0, 1.3, amp, smooth=0.06, shape=lambda p: math.sin(math.pi * p) ** 2)        # inhale rumble
    add(t0 + 0.1, 1.1, lambda x: math.sin(2 * math.pi * (70 + 15 * math.sin(2 * math.pi * 30 * x)) * x) * math.sin(math.pi * x / 1.1) ** 2, amp * 0.5)
    noise_burst(t0 + 1.6, 0.9, amp * 0.5, smooth=0.2, shape=lambda p: math.sin(math.pi * p))  # exhale whistle


for t0 in (3.4, 6.4):
    snore(t0, 0.32)

# --- S2 (10-22): ticking clock while the tickets pile up ---
k = 10.3
while k < 21.6:
    f = 2600 if int((k - 10.3) * 2) % 2 == 0 else 2000
    add(k, 0.03, lambda x, f=f: math.sin(2 * math.pi * f * x) * math.exp(-x / 0.006), 0.12)
    k += 0.5
for i in range(5):  # card thuds as they land
    add(10 + 0.2 + i * 0.4 + 0.55, 0.15, lambda x: math.sin(2 * math.pi * 90 * x) * math.exp(-x / 0.04), 0.25)

# --- S3 (22-30): whoosh as the owl flies in, then "hoo-hoo" ---
noise_burst(21.9, 1.3, 0.35, smooth=0.15, shape=lambda p: math.sin(math.pi * p) ** 2)


def hoot(t0, amp, f0=420):
    for j, d in ((0, 0.28), (0.38, 0.5)):
        add(t0 + j, d, lambda x, d=d: math.sin(2 * math.pi * (f0 - 70 * x / d) * x) * math.sin(math.pi * x / d) * (1 + 0.15 * math.sin(2 * math.pi * 6 * x)), amp)


hoot(23.5, 0.16)

# --- S4 (30-55): detective walking bass, typing clicks, the STAMP ---
notes = [55, 65.41, 73.42, 82.41, 98, 82.41, 73.42, 65.41]
k, n = 30.2, 0
while k < 54.5:
    f = notes[n % len(notes)]
    add(k, 0.5, lambda x, f=f: (math.sin(2 * math.pi * f * x) + 0.3 * math.sin(4 * math.pi * f * x)) * math.exp(-x / 0.18), 0.13)
    k += 0.6
    n += 1
for tt in [0.3, 1.2, 2.2, 2.6, 3.2, 4.0, 4.6, 5.0, 5.4, 5.7, 6.2, 6.6, 7.2]:
    for c in range(6):
        add(30 + tt + c * 0.055, 0.02, lambda x: math.sin(2 * math.pi * 3200 * x) * math.exp(-x / 0.003), 0.05)
add(36.95, 0.5, lambda x: math.sin(2 * math.pi * (60 + 40 * math.exp(-x / 0.03)) * x) * math.exp(-x / 0.12), 0.7)   # THUD
noise_burst(36.95, 0.18, 0.4, smooth=0.5)
add(37.3, 1.4, lambda x: (math.sin(2 * math.pi * 880 * x) + 0.6 * math.sin(2 * math.pi * 1320 * x)) * math.exp(-x / 0.35), 0.08)

# --- S5 (55-68): boings as the queue sorts, bubbles for the red herring, the kick ---
for i in range(5):
    t0 = 55 + 5.0 + i * 0.12
    add(t0, 0.35, lambda x: math.sin(2 * math.pi * (180 + 500 * x + 40 * math.sin(2 * math.pi * 18 * x)) * x) * math.exp(-x / 0.12), 0.12)
for j in range(7):
    t0 = 55 + 3.8 + j * 0.3 + rnd.uniform(0, 0.08)
    add(t0, 0.09, lambda x: math.sin(2 * math.pi * (500 + 2600 * x) * x) * math.exp(-x / 0.03), 0.08)
noise_burst(55 + 7.3, 0.12, 0.35, smooth=0.6)                                                    # kick
add(55 + 7.35, 0.7, lambda x: math.sin(2 * math.pi * (300 + 900 * x) * x) * math.exp(-x / 0.3), 0.07)  # whee
add(55 + 8.05, 0.3, lambda x: math.sin(2 * math.pi * 140 * x) * math.exp(-x / 0.06), 0.3)        # lands in the bin

# --- S6 (68-85): matrix ticks, two gavel knocks, a referee whistle for the red card ---
for j in range(3):
    for r in range(7):
        add(68 + 1.0 + (j * 7 + r) * 0.2, 0.08, lambda x: math.sin(2 * math.pi * 1600 * x) * math.exp(-x / 0.015), 0.05)
for t0 in (68 + 5.7, 68 + 6.0):
    add(t0, 0.25, lambda x: (math.sin(2 * math.pi * 210 * x) + 0.5 * math.sin(2 * math.pi * 630 * x)) * math.exp(-x / 0.05), 0.55)
    noise_burst(t0, 0.05, 0.3, smooth=0.7)
add(68 + 6.05, 0.6, lambda x: math.sin(2 * math.pi * (2900 + 120 * math.sin(2 * math.pi * 45 * x)) * x) * min(1, x / 0.02) * math.exp(-x / 0.4), 0.06)
for k in range(10):  # counter ticks up
    add(68 + 7.0 + k * 0.2, 0.05, lambda x: math.sin(2 * math.pi * (900 + 60 * k) * x) * math.exp(-x / 0.02), 0.06)

# --- S9 (112-120): calm snore, a sleepy hoot, end chord ---
snore(112.6, 0.18)
hoot(115.2, 0.12, 380)
for f in (220, 277.18, 329.63, 440):
    add(112.2, 7.8, lambda x, f=f: math.sin(2 * math.pi * f * x) * min(1, x / 0.8) * math.exp(-x / 4), 0.04)

# --- voice-over on top ---
starts = {'s1': 0, 's2': 10, 's3': 22, 's4': 30, 's5': 55, 's6': 68, 's7': 85, 's8': 100, 's9': 112}
AT = 0.6
texts = {l.split('\t')[0]: l.split('\t')[2] for l in open(__import__('os').environ.get('VO_TSV', 'vo.tsv'), encoding='utf-8').read().splitlines() if l}
vo = {}
for sid, st in starts.items():
    w = wave.open(f'vo/{sid}.wav')
    n = w.getnframes()
    data = array.array('h', w.readframes(n))
    a = int((st + AT) * SR)
    for i, v in enumerate(data):
        if a + i < N:
            buf[a + i] += 0.95 * v / 32768
    shown = texts[sid]  # subtitles show what the voice spells out
    for spoken, written in (('four point eight point two', '4.8.2'), ('P zero', 'P0'), ('Three oh seven a.m.', '3:07 a.m.'),
                            ('Two thousand four hundred', '2,400'), ('quatre point huit point deux', '4.8.2'), ('P zéro', 'P0')):
        shown = shown.replace(spoken, written)
    vo[sid] = {'at': AT, 'd': round(n / SR, 2), 'text': shown}

peak = max(abs(x) for x in buf)
g = 0.95 / peak if peak > 0.95 else 1
out = array.array('h', (int(max(-1, min(1, x * g)) * 32767) for x in buf))
w = wave.open('mix.wav', 'wb')
w.setnchannels(1)
w.setsampwidth(2)
w.setframerate(SR)
w.writeframes(out.tobytes())
w.close()
json.dump(vo, open('vo.json', 'w'), ensure_ascii=False)
print('mix ok peak', round(peak, 2))
