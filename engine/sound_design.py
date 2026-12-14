"""Use measurements and shot intent to prepare audio and effect cues for a cut."""

import math
import os
import statistics
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path

from cut import music_windows, read_object


AUDIO_RATE = 48000
WINDOW = AUDIO_RATE // 50
SOURCE_TARGETS = {
    "proof": (-23, -4),
    "product": (-30, -7),
    "speech": (-21, -5),
    "ambience": (-34, -9),
    "broll": (-40, -11),
}
ROLE_DEFAULTS = {"demo": "product", "dialogue": "speech", "screen": "product"}
MUSIC_DUCK = {"proof": -7, "product": -4, "speech": -9, "ambience": -5, "broll": 0}
# ID, gain, length, visual strength. All audible effects here are editorial cues.
EFFECTS = {
    "reveal": ("chime", -21, 0.28, 0.18),
    "transition": ("whoosh", -23, 0.42, 0.11),
    "detail": ("tap", -24, 0.075, 0.20),
}
EFFECT_DURATIONS = {name: length for name, _, length, _ in EFFECTS.values()}
STOCK_EFFECTS = {
    "select": ("mixkit-modern-technology-select-3124.wav", ("reveal", "detail"), 0.38, 0),
    "sweep": ("mixkit-fast-small-sweep-transition-166.wav", ("transition",), 0.68, 0.19),
}
STOCK_FOLDER = Path(__file__).resolve().parent / "assets/audio/sfx"


def clamp(value, low, high):
    return max(low, min(high, value))


def bounded(value, label, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label} cần nằm trong khoảng {low:.3f}–{high:.3f}.")
    return value


def audio_blocks(lines):
    levels = {}
    for line in lines:
        if line.startswith("frame:") and levels:
            yield levels
            levels = {}
        elif line.startswith("lavfi.astats.Overall."):
            key, value = line.removeprefix("lavfi.astats.Overall.").split("=", 1)
            levels[key] = value
    if levels:
        yield levels


def measure_audio(path, start, duration, ffmpeg):
    # Measure the stereo signal at the same sample rate and precision as the mix.
    # Send 20 ms level summaries back to Python rather than every decoded sample.
    filters = (
        f"aformat=sample_fmts=fltp:sample_rates={AUDIO_RATE}:channel_layouts=stereo,"
        f"atrim=duration={duration:.6f},asetnsamples=n={WINDOW}:p=0,"
        "astats=metadata=1:reset=1:measure_perchannel=none:"
        "measure_overall=RMS_level+Peak_level+Number_of_samples,ametadata=mode=print:file=-"
    )
    command = [str(ffmpeg), "-nostdin", "-v", "error", "-ss", f"{start:.6f}", "-vn", "-i", str(path),
               "-map", "0:a:0", "-af", filters, "-f", "null", "-"]
    energies = []
    peak_db = -math.inf
    total_power = 0
    samples = 0
    # A long interview can produce hundreds of thousands of metadata blocks.
    # Keep only one level per 20 ms, not the FFmpeg dump and all its substrings.
    with tempfile.TemporaryFile(mode="w+t") as errors, subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=errors, text=True) as proc:
        for levels in audio_blocks(proc.stdout):
            count = int(float(levels["Number_of_samples"]))
            rms_db = float(levels["RMS_level"])
            peak_db = max(peak_db, float(levels["Peak_level"]))
            energies.append(rms_db)
            total_power += count * 10 ** (rms_db / 10)
            samples += count
        if proc.wait():
            errors.seek(0)
            raise ValueError(f"Không đo được tiếng trong {path}. {errors.read().strip()}")
    if not samples:
        return None

    transients = []
    for i in range(1, len(energies) - 1):
        db = energies[i]
        before = energies[max(0, i - 7):i]
        after = energies[i + 1:i + 4]
        if db > -52 and db >= max(energies[i - 1], energies[i + 1]):
            if db - statistics.median(before + after) >= 7:
                transients.append(round((i + 0.5) * WINDOW / AUDIO_RATE, 3))
    return {
        "rms_dbfs": round(10 * math.log10(max(1 / 32768**2, total_power / samples)), 2),
        "peak_dbfs": round(max(-90.31, peak_db), 2),
        "accent_at": min((energies.index(max(energies)) + 0.5) * WINDOW, samples - 1) / AUDIO_RATE,
        "transients": transients,
        "duration": samples / AUDIO_RATE,
    }


def shot_positions(shots, sources, fps):
    cursor = 0
    positions = {}
    for shot in shots:
        if not isinstance(shot, dict) or "id" not in shot or shot["id"] in positions:
            raise ValueError("Mỗi cảnh sound design cần một ID riêng.")
        source = sources.get(shot.get("source"))
        if source is None:
            raise ValueError(f"Không thấy nguồn âm thanh cho {shot['id']} trong intake.")
        limit = source["duration"]
        begin = bounded(shot.get("in"), f"in của {shot['id']}", 0, limit)
        end = bounded(shot.get("out"), f"out của {shot['id']}", begin, limit)
        frames = round((end - begin) * fps)
        if frames < 1:
            raise ValueError(f"Cảnh {shot['id']} cần dài ít nhất một khung hình.")
        positions[shot["id"]] = (cursor / fps, frames / fps)
        cursor += frames
    return positions, cursor / fps


def sound_spans(cues, positions, until, track, cut_folder, measure, ffmpeg):
    for cue in cues:
        origin = positions[cue["shot"]][0] if "shot" in cue else 0
        start = origin + cue.get("at", 0) - cue.get("lead", 0)
        if start >= until:
            continue
        if "out" in cue:
            end = start + cue["out"] - cue.get("in", 0)
        elif track == "sfx" and cue.get("id") in EFFECT_DURATIONS:
            end = start + EFFECT_DURATIONS[cue["id"]] - cue.get("in", 0)
        else:
            path = (cut_folder / cue["file"]).resolve()
            levels = measure(path, cue.get("in", 0), until - start, ffmpeg)
            end = start + (levels["duration"] if levels else 0)
        yield start, end


def check_sound_proof(cues, positions, intervals, track, cut_folder, measure, ffmpeg):
    for start, end in sound_spans(cues, positions, intervals[-1][1], track, cut_folder, measure, ffmpeg):
        if any(start < stop and end > first for first, stop in intervals):
            raise ValueError(f"{track} chồng lên đoạn test tiếng thật tại {start:.2f}s. "
                             "Dời cue hoặc đặt in/out rõ để bảo toàn đoạn test.")


def music_automation(shots, positions, reports, start, total):
    points = {}
    for shot, report in zip(shots, reports):
        first, length = positions[shot["id"]]
        left, right = max(0, first - start), min(first + length, total) - start
        if right <= left:
            continue
        role = report["role"]
        measured = report["rms_dbfs"]
        target = MUSIC_DUCK[role] if measured is not None and measured > -52 else 0
        if role == "speech":
            target = MUSIC_DUCK[role]
        ramp = min(0.14, (right - left) / 3)
        begin = round(left + ramp, 3)
        end = round(right - ramp, 3)
        if begin >= 0.001:
            points[begin] = target
        if end >= begin + 0.001:
            points[end] = target
    return [{"at": at, "db": db} for at, db in sorted(points.items()) if 0.001 <= at <= total - start]


def camera_accent(mark, shot, report, first, length, fps, sample=None):
    """Match a reviewed picture marker to a nearby recorded attack in the selected take."""
    if not isinstance(mark, dict) or not isinstance(mark.get("source"), str) or not mark["source"].strip():
        raise ValueError("sound_accent cần tên clip nguồn và mốc at theo giây raw.")
    at = bounded(mark.get("at"), "sound_accent.at", 0, math.inf)
    record = {"shot": shot["id"], "source": mark["source"], "source_at": at}
    if mark["source"] != shot["source"]:
        return {**record, "status": "source_mismatch"}
    if not shot["in"] <= at < shot["out"]:
        return {**record, "status": "outside_take"}
    frame_count = round(length * fps)

    def frame(t):
        return min(frame_count - 1, math.floor(t * fps + 0.5))

    local = at - shot["in"]
    origin = round(first * fps)
    record["action_frame"] = origin + frame(local)
    if report["source_db"] <= -60:
        return {**record, "status": "source_muted"}
    attacks = [t for t in report["transients"] if 0 <= t < length and abs(t - local) <= 2 / fps + 1e-8]
    peak = report.get("peak_dbfs")
    if not attacks and sample is not None and peak is not None and peak >= -58:
        # A cut-in shifts the 20 ms analysis grid and can split a short contact.
        # Retry around the reviewed gesture at fixed, half-overlapping raw grid phases.
        window = WINDOW / AUDIO_RATE
        start = math.floor((at - .18) / window) * window
        stop = min(shot["out"], at + .18)
        for phase in (0, window / 2):
            begin = max(shot["in"], start + phase)
            observed = sample(begin, stop - begin)
            if observed:
                attacks = [begin + t - shot["in"] for t in observed["transients"]
                           if 0 <= begin + t - shot["in"] < length and abs(begin + t - at) <= 2 / fps + 1e-8]
            if attacks:
                break
    if not attacks:
        return {**record, "status": "no_recorded_attack"}
    attack = min(attacks, key=lambda t: abs(t - local))
    attack_frame = origin + frame(attack)
    return {**record, "status": "matched", "attack_frame": attack_frame,
            "source_attack_at": round(shot["in"] + attack, 4),
            "offset_ms": round((attack - local) * 1000),
            "window": [max(origin, attack_frame - max(1, round(.18 * fps))) / fps,
                       min(origin + frame_count, attack_frame + max(1, round(.34 * fps))) / fps]}


def accent_automation(points, accents, music_start, music_end, fps):
    """Overlay short camera-action dips on an existing piecewise-linear dB envelope."""
    # Offset from the gain editor's baseline. Use the deepest dip when gestures overlap.
    curves = []
    for accent in accents:
        if accent["status"] != "matched":
            continue
        attack = accent["attack_frame"] / fps
        if not music_start <= attack < music_end:
            continue
        left, right = accent["window"]
        # At a cut allow a shorter dip, preserving the bed on adjacent shots.
        if left < attack < right:
            curves.append([(left, 0), (max((left + attack) / 2, attack - 1 / fps), -8),
                           (min((right + attack) / 2, attack + 2 / fps), -8), (right, 0)])
        else:
            curves.append([(left, 0), (min(left + 1 / fps, (left + right) / 2), -8),
                           (min(left + 2 / fps, (left + right) / 2), -8), (right, 0)])
    if not curves:
        return points

    def value(curve, at):
        for (a, db), (b, next_db) in zip(curve, curve[1:]):
            if a <= at < b:
                return db + (next_db - db) * (at - a) / (b - a)
        return curve[-1][1] if at >= curve[-1][0] else curve[0][1]

    base = [(0, 0)]
    for point in points:
        at = bounded(point["at"], "Mốc chỉnh nhạc", base[-1][0] + .001, music_end - music_start)
        base.append((at, bounded(point["db"], "Mức chỉnh nhạc", -24, 12)))
    # Each shot contributes at most one dip and its window fits inside that shot.
    # The sum is linear between the combined baseline and dip breakpoints.
    times = {t for t, _ in base if t}
    for curve in curves:
        for absolute, _ in curve:
            at = round(absolute - music_start, 6)
            if .001 <= at <= music_end - music_start and all(abs(at - t) > .001001 for t, _ in base):
                times.add(at)
    adjusted = []
    for t in sorted(times):
        dip = min(value(curve, t + music_start) for curve in curves)
        adjusted.append({"at": t, "db": round(max(-24, value(base, t) + dip), 3)})
    return adjusted


def merge_intervals(intervals):
    merged = []
    for first, stop in intervals:
        if merged and first <= merged[-1][1] + 0.001:
            merged[-1][1] = max(merged[-1][1], stop)
        else:
            merged.append([first, stop])
    return merged


def music_mute_filter(ranges, duration):
    if not isinstance(ranges, list):
        raise ValueError("music.mute_ranges cần là danh sách khoảng [đầu, cuối].")
    ramps = []
    last = 0
    for interval in ranges:
        if not isinstance(interval, list) or len(interval) != 2:
            raise ValueError("Mỗi đoạn tắt nhạc cần hai mốc [đầu, cuối].")
        first = bounded(interval[0], "Mốc đầu tắt nhạc", last, duration)
        stop = bounded(interval[1], "Mốc cuối tắt nhạc", first + 0.001, duration + 0.0005)
        # Evaluate short audio blocks and begin full mute slightly before each proof cut.
        ramps.append(f"(1-clip((t-({first - 0.142:.4f}))/0.14,0,1)"
                     f"*clip(({stop + 0.18:.4f}-t)/0.18,0,1))")
        last = stop
    if ramps:
        return f",asetnsamples=n=64:p=0,volume='{'*'.join(ramps)}':eval=frame"
    return ""


def requested_asset(request, purpose, channel):
    from studio_assets import get_asset, select_asset

    asset = request.get("asset")
    if "asset_tags" in request:
        if asset is not None:
            raise ValueError("Chọn asset hoặc asset_tags cho mỗi cue.")
        match = select_asset("sfx", request["asset_tags"], channel=channel, purpose=purpose,
                             variant=request.get("variant"))
        if match is None:
            return None
        return match["id"], match["path"], match["duration"], 0
    if not isinstance(asset, str):
        raise ValueError("asset cần là mã hiệu ứng trong thư viện.")
    if asset in STOCK_EFFECTS:
        filename, purposes, length, lead = STOCK_EFFECTS[asset]
        path = STOCK_FOLDER / filename
    else:
        match = get_asset(asset)
        if not match or match["kind"] != "sfx":
            raise ValueError(f"Không có hiệu ứng {asset!r} trong thư viện.")
        path, purposes, length, lead = match["path"], match["purposes"], match["duration"], 0
    if purpose not in purposes:
        raise ValueError(f"Tiếng {asset!r} dùng với hiệu ứng {', '.join(purposes)}.")
    return asset, path, length, lead


def choose_effects(cut, positions, reports, total, cut_folder, measure, ffmpeg, channel=None, accent_windows=()):
    cues = cut.get("sfx", [])
    existing_times = [positions.get(cue.get("shot"), (0, 0))[0] + cue.get("at", 0)
                      - cue.get("lead", 0) for cue in cues]
    generated = []
    decisions = []
    stock_levels = {}
    budget = min(6, math.ceil(total / 15))
    visuals = sum("visual_effect" in shot for shot in cut["shots"])
    for shot, report in zip(cut["shots"], reports):
        requests = shot.pop("effects", [])
        if not isinstance(requests, list):
            raise ValueError(f"effects cần là danh sách cue của {shot['id']}.")
        first, duration = positions[shot["id"]]
        for request in requests:
            if not isinstance(request, dict) or request.get("purpose") not in EFFECTS:
                raise ValueError("purpose của hiệu ứng chọn reveal, transition hoặc detail.")
            purpose = request["purpose"]
            local = bounded(request.get("at"), "Mốc hiệu ứng trong cảnh", 0, duration - 0.001)
            effect, db, length, strength = EFFECTS[purpose]
            lead = 0.16 if purpose == "transition" else 0
            asset, path = None, None
            unmatched = False
            if request.get("asset") is not None or "asset_tags" in request:
                match = requested_asset(request, purpose, channel)
                if match:
                    asset, path, length, lead = match
                else:
                    unmatched = True
            # Only align an editorial cue to a detected attack if the editor asked.
            if request.get("snap") and report["transients"]:
                nearest = min(report["transients"], key=lambda at: abs(at - local))
                if nearest < duration and abs(nearest - local) <= 0.12:
                    local = nearest
            absolute = first + local
            silent = report["peak_dbfs"] is None or report["peak_dbfs"] < -58
            protected = report["role"] in {"proof", "speech"} or (
                report["role"] == "product" and not (silent and request.get("allow_silent_product")))
            audio = "giữ tiếng gốc" if protected else "không yêu cầu"
            if unmatched and not protected:
                audio = "không có asset khớp tag"
            if request.get("audio", True) and not protected and not unmatched:
                if path is not None and path not in stock_levels:
                    stock_levels[path] = measure(path, 0, length, ffmpeg)
                if path is not None:
                    levels = stock_levels[path]
                    if not levels or levels["peak_dbfs"] < -58:
                        raise ValueError(f"Hiệu ứng {path.name} thiếu tín hiệu tại đoạn đã chọn.")
                    lead = levels.get("accent_at", lead)
                # Place the strongest part of the sound on the visual beat. At a
                # shot boundary trim the pickup so it cannot spill onto prior proof.
                trim = max(0, lead - local)
                cue_time = max(0, local - lead)
                too_close = any(abs(at - (first + cue_time)) < 1.8 for at in existing_times)
                if any(first + cue_time < stop and first + cue_time + length - trim > begin
                       for begin, stop in accent_windows):
                    audio = "giữ điểm chạm thu từ camera"
                elif len(existing_times) >= budget or too_close or cue_time + length - trim > duration:
                    audio = "ngoài khoảng hoặc đã đủ cue"
                else:
                    cue = {"shot": shot["id"], "at": round(cue_time, 3)}
                    if trim:
                        cue.update({"in": round(trim, 4), "fade_in": 0.004})
                    if path is None:
                        cue.update(id=effect, db=db)
                    else:
                        gain = round(clamp(-22 - levels["peak_dbfs"], -45, 12), 2)
                        cue.update(file=os.path.relpath(path, cut_folder.resolve()), out=length, db=gain,
                                   fade_out=min(0.12, (length - trim) / 3), highpass=90)
                    generated.append(cue)
                    existing_times.append(first + cue_time)
                    audio = asset or effect

            visual = False
            treatment = request.get("visual", False)
            if type(treatment) is not bool and treatment not in ("brackets", "span"):
                raise ValueError("visual nhận true, false, brackets hoặc span.")
            if request.get("visual") and visuals < budget and report["role"] != "proof" and "visual_effect" not in shot:
                length = min(0.72, duration - local)
                if length >= 0.3:
                    shot["visual_effect"] = {"at": round(local, 3), "duration": math.floor(length * 1000) / 1000,
                                             "focus": request.get("focus", [0.5, 0.6]), "strength": strength}
                    if type(treatment) is str:
                        shot["visual_effect"] = {"kind": treatment, "at": round(local, 3),
                                                 "duration": math.floor(length * 1000) / 1000, "box": request.get("box")}
                    visual_effect_filter(shot["visual_effect"], duration)
                    visuals += 1
                    visual = True
            decisions.append({"shot": shot["id"], "purpose": purpose, "at": round(absolute, 3),
                              "audio": audio, "visual": visual})
    if generated:
        cut["sfx"] = [*cues, *generated]
    return decisions


def visual_effect_filter(effect, seconds, ratio=9/16):
    if effect is None:
        return ""
    if not isinstance(effect, dict):
        raise ValueError("visual_effect cần một đối tượng.")
    start = bounded(effect.get("at"), "Mốc hiệu ứng hình", 0, seconds - 0.001)
    length = bounded(effect.get("duration"), "Thời lượng hiệu ứng hình", 0.001, seconds - start + 0.0005)
    if "kind" in effect:
        from guide_effect import guide_filter
        return guide_filter(effect["kind"], effect.get("box"), start, length, ratio)
    strength = bounded(effect.get("strength"), "Mức tối viền", 0.01, 0.28)
    focus = effect.get("focus", [])
    if not isinstance(focus, list) or len(focus) != 2:
        raise ValueError("Vị trí focus cần [x, y] theo tỷ lệ khung xuất.")
    x = bounded(focus[0], "focus.x", 0, 1)
    y = bounded(focus[1], "focus.y", 0, 1)
    end = start + length
    # The farthest corner bounds the smooth radial matte, even for an off-center focus.
    maximum = max(x, 1 - x) ** 2 + max(y, 1 - y) ** 2
    distance = f"((X/W-{x:.6f})^2+(Y/H-{y:.6f})^2)"
    pulse = f"4*(T-{start:.4f})*({end:.4f}-T)/{length ** 2:.8f}"
    gain = f"1-{0.4 * strength / maximum:.8f}*{distance}*({pulse})"
    return (f",format=yuv420p,geq=lum='16+(lum(X,Y)-16)*({gain})':cb='cb(X,Y)':cr='cr(X,Y)':"
            f"interpolation=nearest:enable='between(t,{start:.4f},{end:.4f})'")


def design_sound(cut, intake_path, cut_path, *, ffmpeg, fps=30, measure=measure_audio, music_target=-26):
    """Return an assembled-ready cut and measured sound/effect decisions."""
    intake_path = Path(intake_path)
    cut_path = Path(cut_path)
    result = deepcopy(cut)
    shots = result["shots"]
    if not isinstance(shots, list) or not shots:
        raise ValueError("Sound design cần danh sách cảnh.")
    intake = read_object(intake_path)
    sources = {source["file"]: source for source in intake["sources"]}
    positions, total = shot_positions(shots, sources, fps)
    master = bounded(result.get("master_db", 0), "master_db", -12, 12)

    def read_shot(shot):
        if type(shot.get("mute_source", False)) is not bool:
            raise ValueError("mute_source cần true hoặc false.")
        if shot.get("mute_source"):
            return None
        source = sources[shot["source"]]
        if not source.get("has_audio", True):
            return None
        return measure((intake_path.parent / source["path"]).resolve(),
                       shot["in"], shot["out"] - shot["in"], ffmpeg)

    with ThreadPoolExecutor(max_workers=3) as pool:
        measurements = list(pool.map(read_shot, shots))

    intervals = []
    reports = []
    accents = []
    for index, (shot, levels) in enumerate(zip(shots, measurements)):
        first, length = positions[shot["id"]]
        role = shot.pop("audio_role", ROLE_DEFAULTS.get(shot.get("role"), shot.get("role") or "broll"))
        if role not in SOURCE_TARGETS:
            raise ValueError(f"audio_role của {shot['id']} cần proof, product, speech, ambience hoặc broll.")
        if role in ("proof","speech") or "sound_accent" in shot or shot.get("role") == "dialogue":
            if shot.get("mute_source"):
                raise ValueError(f"Không tắt tiếng cần giữ ở {shot['id']}.")
            if "field_audio" in result:
                shot["protect_audio"] = True
        gain = 0
        rms = levels["rms_dbfs"] if levels else None
        peak = levels["peak_dbfs"] if levels else None
        if role == "proof" and (peak is None or peak < -58):
            raise ValueError(f"Cảnh {shot['id']} thiếu tiếng camera đủ rõ để thử tiếng thật.")
        if peak is not None and peak >= -58:
            target, ceiling = SOURCE_TARGETS[role]
            boost = 16 if role == "proof" else 12
            gain = round(clamp(min(target - rms, ceiling - peak) - master, -40, boost), 2)
        shot.setdefault("source_db", gain)
        ending = index == len(shots) - 1
        requested_in = shot.setdefault("source_fade_in", round(min(0.033, length / 4), 4))
        shot.setdefault("source_fade_out", round(max(0, min(
            0.34 if ending else 0.042, length / 2, length - requested_in)), 4))
        if role == "proof":
            intervals.append((first, first + length))
        reports.append({
            "shot": shot["id"], "role": role, "in": first, "out": first + length,
            "rms_dbfs": rms, "peak_dbfs": peak, "source_db": shot["source_db"],
            "transients": levels["transients"] if levels else [],
        })
        if "sound_accent" in shot:
            path = (intake_path.parent / sources[shot["source"]]["path"]).resolve()
            accents.append(camera_accent(shot.pop("sound_accent"), shot, reports[-1], first, length, fps,
                                         lambda begin, duration: measure(path, begin, duration, ffmpeg)))

    fields = []
    if "field_audio" in result:
        from field_audio import prepare
        fields = prepare(result, positions, total, reports, sources, intake_path.parent, master, ffmpeg, measure)
        speech = sorted((item["start"],item["end"]) for item in fields if item["role"]=="speech")
        if speech:
            for track in ("voiceover", "sfx"):
                check_sound_proof(result.get(track, []), positions, speech, track, cut_path.parent, measure, ffmpeg)
    intervals = merge_intervals(intervals)
    matched = [a for a in accents if a["status"] == "matched"]
    if matched and result.get("sfx"):
        spans = list(sound_spans(result["sfx"], positions, matched[-1]["window"][1], "sfx",
                                cut_path.parent, measure, ffmpeg))
        for accent in matched:
            first, stop = accent["window"]
            if any(start < stop and end > first for start, end in spans):
                accent["status"] = "authored_sfx"
    accent_windows = merge_intervals([a["window"] for a in matched if a["status"] == "matched"])
    music_reports = []
    for music, start, end in music_windows(result, total):
        trim = bounded(music.get("in", 0), "Mốc in của nhạc", 0, math.inf)
        stop = bounded(music.get("out", trim + end - start), "Mốc out của nhạc", trim + 0.001, math.inf)
        track = (cut_path.parent / music["file"]).resolve()
        levels = measure(track, trim, min(12, stop - trim, end - start), ffmpeg)
        if not levels:
            raise ValueError(f"Không có tín hiệu nhạc trong {track.name}.")
        music.setdefault("db", round(clamp(music_target - levels["rms_dbfs"] - master, -45, 0), 2))
        music.setdefault("gain_points", music_automation(shots, positions, reports, start, end))
        music["gain_points"] = accent_automation(music["gain_points"], accents, start, end, fps)
        music.setdefault("fade_out", round(min(0.86, (end - start) / 2), 3))
        existing_mutes = music.get("mute_ranges", [])
        music_mute_filter(existing_mutes, end - start)
        if intervals:
            muted = [[round(max(0, first - start), 4), round(min(stop, end) - start, 4)]
                     for first, stop in intervals if min(stop, end) - max(first, start) >= 0.001]
            music["mute_ranges"] = merge_intervals(sorted([*existing_mutes, *muted]))
        music_reports.append({"file": music["file"], "db": music["db"], "rms_dbfs": levels["rms_dbfs"],
                        "gain_points": music["gain_points"], "mute_ranges": music.get("mute_ranges", []),
                        "fade_out": music["fade_out"]})
    music_report = music_reports[0] if music_reports else None
    if len(music_reports) > 1:
        music_report["changes"] = music_reports[1:]
    for track in ("voiceover", "sfx"):
        if intervals:
            check_sound_proof(result.get(track, []), positions, intervals, track, cut_path.parent, measure, ffmpeg)
    protected = [*accent_windows, *((r["start"],r["end"]) for r in fields)]
    decisions = choose_effects(result, positions, reports, total, cut_path.parent, measure, ffmpeg,
                               intake.get("channel"), protected)
    return result, {"shots": reports, "music": music_report, "effects": decisions, "proof": intervals,
                    **({"accents": accents} if accents else {}), **({"field_audio":fields} if fields else {})}
