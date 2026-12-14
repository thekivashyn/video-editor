"""Rank raw footage windows using local changes in picture and sound."""

import math
import re
import sys
from array import array
from bisect import bisect_left, bisect_right
from collections import defaultdict
from statistics import median


SCOUT_VERSION = 1
FRAME_SIDE = 40
AUDIO_RATE = 8000
AUDIO_WINDOW = 1000
TILE_SIDE = 8
SYNC_WINDOW = 0.75
TILES = [
    tuple(y * FRAME_SIDE + x for y in range(top, top + TILE_SIDE) for x in range(left, left + TILE_SIDE))
    for top in range(0, FRAME_SIDE, TILE_SIDE) for left in range(0, FRAME_SIDE, TILE_SIDE)
]
PTS_SECONDS = re.compile(rb"\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:([-+eE\d.]+)")


def motion_samples(frames, log):
    stride = FRAME_SIDE ** 2
    times = [float(match) for match in PTS_SECONDS.findall(log)]
    if len(frames) != stride * len(times):
        raise ValueError("Số khung dò chuyển động và mốc nguồn không khớp.")
    samples = []
    data = memoryview(frames)
    for index in range(1, len(times)):
        before, after = times[index - 1:index + 1]
        if not 0 < after - before <= 4:
            continue
        previous = data[(index - 1) * stride:index * stride]
        current = data[index * stride:(index + 1) * stride]
        delta = [new - old for old, new in zip(previous, current)]
        light_shift = sum(delta) / stride
        block_motion = sorted(sum(abs(delta[i] - light_shift) for i in tile) / len(tile) for tile in TILES)
        background = median(block_motion)
        # Favor localized changes and de-emphasize brightness shifts across the frame.
        motion = block_motion[20] - 0.72 * background
        samples.append(((before + after) / 2, motion))
    return samples


def audio_samples(pcm):
    data = array("h", pcm)
    if sys.byteorder != "little":
        data.byteswap()
    samples = []
    for index in range(0, len(data), AUDIO_WINDOW):
        window = data[index:index + AUDIO_WINDOW]
        if len(window) < AUDIO_WINDOW // 2:
            break
        mean_square = sum(value * value for value in window) / len(window)
        db = 10 * math.log10(max(1, mean_square) / 32768 ** 2)
        samples.append(((index + len(window) / 2) / AUDIO_RATE, db))
    return samples


def adaptive_events(samples, radius, measure):
    times = [at for at, _ in samples]
    events = []
    for index, (at, value) in enumerate(samples):
        left = bisect_left(times, at - radius)
        right = bisect_right(times, at + radius)
        neighbors = [sample for _, sample in samples[left:index]] + [sample for _, sample in samples[index + 1:right]]
        if neighbors:
            score = measure(value, median(neighbors))
            if score > 0:
                events.append((at, score))
    return events


def scout_candidates(duration, budget, motion, audio):
    def visual_score(value, baseline):
        if value < 2.2:
            return 0
        return min(1.8, max(0, math.log2((value + 1) / (baseline + 1)) - 0.48))

    def sound_score(value, baseline):
        if value < -50:
            return 0
        return min(1.7, max(0, (value - max(baseline, -68) - 7) / 13))

    video_events = adaptive_events(motion, 4, visual_score)
    audio_events = adaptive_events(audio, 1.8, sound_score)
    audio_times = [at for at, _ in audio_events]
    width = duration / budget
    grouped = defaultdict(list)

    def add(at, score, tags):
        if 0 <= at < duration:
            grouped[int(at / width)].append((score, at, tags))

    for at, score in video_events:
        left = bisect_left(audio_times, at - SYNC_WINDOW)
        right = bisect_right(audio_times, at + SYNC_WINDOW)
        if left < right:
            contact_at, strength = max(audio_events[left:right], key=lambda point: point[1])
            add(contact_at, score + strength + 0.45, ("motion", "audio"))
        add(at, score, ("motion",))
    for at, score in audio_events:
        add(at, score, ("audio",))

    # Reserve one place per time block so a long burst cannot crowd out a whole shoot.
    separation = min(2, width / 2)
    selected = []
    for index in range(budget):
        options = [event for event in grouped[index] if not selected or event[1] - selected[-1][1] >= separation]
        center = width * (index + 0.5)
        if options:
            score, at, tags = max(options, key=lambda event: (event[0], -abs(event[1] - center)))
        else:
            score, at, tags = 0, center, ("coverage",)
        selected.append((score, at, tags))
    return [
        {"at": round(at, 3), "in": round(max(0, at - 1.6), 3), "out": round(min(duration, at + 2.4), 3),
         "signals": list(tags), "score": round(score, 3)}
        for score, at, tags in selected
    ]
