"""Turn an editorial brief and reviewed footage candidates into a cut."""

from copy import deepcopy
from functools import lru_cache
from itertools import groupby
from math import ceil, floor
import os
import re
from urllib.parse import urlsplit

from cut import (aspect_ratio, canvas_size, delivery_aspect, delivery_platform, read_object,
                 relocate_cut_media, seconds, series_requirements, validate_minimum_duration)
from profiles import prepare_beats, ranking_role, resolve_profile
from transcript import bind_lines, conform, load_transcripts


STAGES = {"hook", "context", "proof", "detail", "close"}
CLIP_FIELDS = ("zoom", "anchor_x", "anchor_y", "fit", "screen_blur", "grade_lut",
               "chroma_denoise", "fade_in", "fade_out", "mute_source", "stabilize", "wind_filter",
               "screen_focus", "finish_lock")


def text_field(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Direct cần nội dung cho {name}.")
    return value.strip()


def string_set(items):
    return {item.casefold().strip() for item in items}


def check_claims(claims, beats):
    checked = {}
    for claim in claims:
        claim_id = text_field(claim.get("id"), "claims.id")
        text_field(claim.get("text"), f"claims.{claim_id}.text")
        if claim_id in checked or claim.get("type") not in {"footage", "manufacturer"}:
            raise ValueError(f"Kiểm tra nguồn và ID của nhận định {claim_id}.")
        if claim["type"] == "manufacturer":
            source = urlsplit(text_field(claim.get("url"), f"claims.{claim_id}.url"))
            if source.scheme != "https" or not source.hostname:
                raise ValueError(f"Nhận định {claim_id} cần link nguồn HTTPS.")
        checked[claim_id] = claim

    proven = set()
    for beat in beats:
        for claim_id in beat.get("claims", []):
            if claim_id not in checked:
                raise ValueError(f"Cảnh {beat['id']} dẫn đến nhận định chưa ghi nguồn {claim_id}.")
            if beat["stage"] in {"proof", "detail"}:
                proven.add(claim_id)
    pending = [name for name in checked if name not in proven]
    if pending:
        raise ValueError(f"Thêm cảnh chứng minh hoặc minh họa cho: {', '.join(pending)}.")
    return checked


def clip_overlap(candidate, selected):
    """Seconds already seen, counting intersecting earlier spans only once."""
    cursor, total = candidate["in"], 0
    for start, end in sorted((other["in"], other["out"]) for other in selected
                             if other["source"] == candidate["source"]):
        total += max(0, min(end, candidate["out"]) - max(start, cursor))
        cursor = max(cursor, end)
    return total


def previous_source_intervals(paths, folder, intake_path, sources):
    if not isinstance(paths, list):
        raise ValueError("previous_timelines cần danh sách đường dẫn timeline.")
    source_paths = {s["file"]: (intake_path.parent / s["path"]).resolve() for s in sources}
    durations = {source_paths[s["file"]]: s["duration"] for s in sources}
    intervals = {}
    for entry in paths:
        timeline = (folder / text_field(entry, "previous_timelines")).resolve()
        clips = read_object(timeline).get("clips")
        if not isinstance(clips, list):
            raise ValueError(f"Timeline cũ {timeline.name} cần danh sách clips.")
        for clip in clips:
            if not isinstance(clip, dict):
                raise ValueError(f"Mỗi clip trong {timeline.name} cần là một đối tượng.")
            path = (timeline.parent / text_field(clip.get("file"), "clips.file")).resolve()
            if path not in durations:
                continue
            duration = durations[path]
            start = seconds(clip.get("in", 0), "in", duration)
            stop = seconds(clip.get("out", duration), "out", duration)
            if stop <= start:
                raise ValueError(f"Đoạn {path.name} trong {timeline.name} cần out sau in.")
            intervals.setdefault(path, []).append((start, stop))
    for path, spans in intervals.items():
        merged = []
        for start, stop in sorted(spans):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(stop, merged[-1][1]))
            else:
                merged.append((start, stop))
        intervals[path] = merged
    return {name: intervals.get(path, []) for name, path in source_paths.items()}


def available_notes(beats, sources):
    """Drop offline alternatives, but identify every beat left without footage."""
    missing, blocked = set(), []
    for beat in beats:
        if "queries" not in beat:
            continue
        missing.update(c["source"] for c in beat["candidates"] if not sources[c["source"]].is_file())
        beat["candidates"] = [c for c in beat["candidates"] if c["source"] not in missing]
        if not beat["candidates"]:
            blocked.append(beat["id"])
    if blocked:
        raise ValueError("Thiếu file gốc cho cảnh " + ", ".join(blocked) + "\n" +
                         "\n".join(str(sources[key]) for key in sorted(missing)))
    return sorted(missing)


def measure_scene(beat, intake_path, defaults, *, ranker, ffmpeg, probe, fps, proof_levels=None,
                  profile=None, aspect="9:16", locked_index=None, record_indices=False, trim=None):
    candidates = []
    if not isinstance(beat.get("candidates"), list):
        raise ValueError(f"Cảnh {beat['id']} cần candidates hoặc queries đi cùng notes.")
    unavailable = []
    for index, item in enumerate(beat["candidates"]):
        if locked_index is not None and index != locked_index:
            continue
        if not isinstance(item, dict):
            raise ValueError(f"Ứng viên cảnh {beat['id']} cần là một đối tượng JSON.")
        name = text_field(item.get("source"), f"source của cảnh {beat['id']}")
        candidate = {**defaults.get(name, {}), **item}
        if record_indices:
            candidate["candidate_index"] = index
        if profile:
            for key in CLIP_FIELDS:
                if key in beat and key not in item:
                    candidate[key] = beat[key]
            screen = beat.get("role") == "screen" and candidate.get("zoom", 1) == 1
            candidate.setdefault("fit", "contain" if screen else "auto")
        if "queries" in beat:
            candidate.update({k: beat[k] for k in CLIP_FIELDS if k in beat})
            if beat.get("role") == "screen" and "zoom" not in candidate:
                candidate.setdefault("fit", "contain")
        if type(candidate.get("reviewed", True)) is not bool:
            raise ValueError(f"reviewed của cảnh {beat['id']} cần true hoặc false.")
        if not candidate.get("reviewed", True):
            continue
        text_field(candidate.get("evidence"), f"bằng chứng cảnh {beat['id']}")
        if "smart_trim" in candidate:
            raise ValueError("Khai báo smart_trim tại cảnh, dùng keep riêng trong từng ứng viên.")
        if "smart_trim" in beat:
            from frame_edit import WindowUnavailable
            try:
                candidate = trim(beat, candidate)
            except WindowUnavailable as error:
                unavailable.append(str(error))
                continue
        if "frame_edit" in candidate or "frame_edit" in beat:
            from frame_edit import WindowUnavailable, select_window
            window = candidate.get("frame_edit", beat.get("frame_edit"))
            try:
                candidate, decision = select_window(candidate, window, fps=fps,
                                                     cues=candidate.get("caption_intents", beat.get("caption_intents", [])))
            except WindowUnavailable:
                if len(beat["candidates"]) == 1:
                    raise
                continue
            if decision is not None:
                candidate["frame_selection"] = decision
        candidates.append(candidate)
    if not candidates:
        raise ValueError(f"Cảnh {beat['id']} thiếu nguồn đã rà. " + " ".join(unavailable))
    takes = ranker(intake_path, candidates, ffmpeg=ffmpeg, probe=probe,
                   query=beat.get("query"), role=ranking_role(beat, profile), output_aspect=aspect_ratio(aspect))
    min_hold = seconds(beat.get("min_hold", 0), f"min_hold của cảnh {beat['id']}", float("inf"))
    max_hold = seconds(beat.get("max_hold", 36000), f"max_hold của cảnh {beat['id']}", float("inf"))
    if max_hold < min_hold or max_hold == 0:
        raise ValueError(f"Kiểm tra min_hold và max_hold của cảnh {beat['id']}.")
    for take in takes:
        candidate = take["candidate"]
        duration = candidate["out"] - candidate["in"]
        take["frames"] = round(duration * fps)
        usable = take.get("usable", True) and take["frames"] > 0
        if not min_hold <= take["frames"] / fps <= max_hold:
            take["warnings"].append(f"Thời lượng sau làm tròn nằm ngoài {min_hold:g}–{max_hold:g} giây.")
            usable = False
        for cue in candidate.get("caption_intents", beat.get("caption_intents", [])):
            anchor = cue.get("evidence_time")
            if cue.get("required") and anchor is not None:
                if not isinstance(anchor, dict):
                    raise ValueError("evidence_time cần source và at.")
                at = seconds(anchor.get("at"), "evidence_time.at", float("inf"))
                if anchor.get("source") != candidate["source"] or not candidate["in"] <= at < candidate["out"]:
                    usable = False
                    take["warnings"].append("Thiếu mốc bằng chứng của nhãn bắt buộc.")
        audio = candidate.get("audio_role", beat.get("audio_role"))
        if usable and proof_levels and (audio == "proof" or ((profile or "lines" in beat) and audio == "speech")):
            levels = proof_levels(candidate)
            if not levels or levels["peak_dbfs"] < -58:
                usable = False
                take["warnings"].append("Thiếu tín hiệu thu lời gốc." if audio == "speech" else
                                        "Thiếu tiếng camera đủ rõ để thử tiếng thật.")
        take["usable_for_beat"] = usable
    if not any(take["usable_for_beat"] for take in takes):
        why = dict.fromkeys(w for take in takes for w in take["warnings"])
        raise ValueError(f"Cảnh {beat['id']} thiếu đoạn đủ rõ và đủ {min_hold:g} giây. " + " ".join(why))
    return takes


def select_scene(beat, takes, chosen, preferences, minimum_frames, previous=None):
    stage = beat["stage"]
    prefer = string_set(preferences.get("prefer_tags", []))
    avoid = string_set(preferences.get("avoid_tags", []))
    has_alternative = sum(t["usable_for_beat"] and t["frames"] >= minimum_frames for t in takes) > 1
    ranked = []
    for take in takes:
        candidate = take["candidate"]
        beat_length = candidate["out"] - candidate["in"]
        fit = seconds(candidate.get("relevance", 0.5), "relevance", 1)
        mute = seconds(candidate.get("mute_clarity", 0.5), "mute_clarity", 1)
        tags = string_set(candidate.get("tags", []))
        overlap = clip_overlap(candidate, chosen)
        reuse = 0 if beat.get("allow_reuse") else min(0.2, 0.2 * overlap / beat_length)
        score = (take["score"] * 0.004 + fit * (0.34 if stage == "hook" else 0.49)
                 + mute * (0.26 if stage == "hook" else 0.11) - reuse
                 + 0.03 * bool(prefer & tags) - 0.05 * bool(avoid & tags))
        result = {"take": take, "score": score,
                  "eligible": take["usable_for_beat"] and take["frames"] >= minimum_frames}
        if stage == "hook" and candidate["source"] in preferences.get("_still_sources", ()):
            result["opening_still"] = True
            if has_alternative:
                result["score"] -= .4
        if previous is not None:
            used = sum(max(0, min(candidate["out"], end) - max(candidate["in"], start))
                       for start, end in previous.get(candidate["source"], []))
            fraction = min(1, used / beat_length)
            result["previous_overlap_fraction"] = round(fraction, 5)
            if has_alternative and not beat.get("allow_reuse"):
                result["score"] -= 0.12 * fraction
            if stage == "hook" and preferences.get("story_edit"):
                end = min(candidate["out"], candidate["in"] + 3)
                seen = sum(max(0, min(end, right) - max(candidate["in"], left))
                           for left, right in previous.get(candidate["source"], []))
                result["opening_reuse_seconds"] = round(seen, 4)
                if has_alternative and not beat.get("allow_reuse"):
                    result["score"] -= .25 * seen / (end - candidate["in"])
        ranked.append(result)
    ranked.sort(key=lambda result: (result["eligible"], result["score"]), reverse=True)
    return ranked[0]["take"]["candidate"], ranked


def plan_sequence(beats, measured, preferences, minimum, target, previous=None, *, width=128, maximum=None, test=None):
    """Keep several complete-cut possibilities open until the final beat.

    Bounds use integer output frames. With two hard bounds, track discrete
    suffix lengths, so pruning cannot discard the only feasible duration.
    """
    options = []
    for beat, takes in zip(beats, measured):
        if type(beat.get("allow_reuse", False)) is not bool:
            raise ValueError(f"allow_reuse của {beat['id']} cần true hoặc false.")
        _, ranked = select_scene(beat, takes, [], preferences, 1, previous)
        options.append([r for r in ranked if r["eligible"]])
    shortest = sum(min(r["take"]["frames"] for r in rows) for rows in options)
    longest = sum(max(r["take"]["frames"] for r in rows) for rows in options)
    reachable = {}
    if maximum is not None and maximum < longest:
        if shortest > maximum:
            raise ValueError(f"Cảnh ngắn nhất ghép lại cần {shortest} frame, vượt tối đa {maximum} frame.")
        if minimum > shortest:
            # Bits represent excess over the shortest possible remaining cut.
            bits = 1
            for i in reversed(range(len(options))):
                reachable[i] = bits
                lengths = {r["take"]["frames"] for r in options[i]}
                offsets = {n - min(lengths) for n in lengths}
                if len(offsets) > 1:
                    suffix = bits
                    for extra in offsets:
                        if 0 < extra <= maximum - shortest:
                            bits |= suffix << extra
                    if bits.bit_length() > maximum - shortest + 1:
                        bits &= (1 << (maximum - shortest + 1)) - 1
    # (unrequested reuse, score, elapsed frames, selected candidates)
    states = [(0, 0, 0, ())]
    pruned = False
    for i, (beat, rows) in enumerate(zip(beats, options)):
        shortest -= min(r["take"]["frames"] for r in rows)
        longest -= max(r["take"]["frames"] for r in rows)
        paths = []
        for repeated, score, elapsed, picks in states:
            for row in rows:
                frames = elapsed + row["take"]["frames"]
                if frames + longest < minimum:
                    continue
                if maximum is not None:
                    base = frames + shortest
                    if base > maximum:
                        continue
                    if base < minimum:
                        suffix = reachable.get(i)
                        if suffix is not None:
                            possible = suffix >> (minimum - base)
                            if not possible or (possible & -possible).bit_length() > maximum - minimum + 1:
                                continue
                take = row["take"]["candidate"]
                overlap = 0 if beat.get("allow_reuse") else clip_overlap(take, picks)
                paths.append((repeated + overlap, score + row["score"], frames, picks + (take,)))

        def priority(state):
            repeated, score, elapsed, _ = state
            gap = max(0, elapsed + shortest - target, target - elapsed - longest) if target else 0
            coverage = test.rank(state[3]) if test else ()
            return (*coverage, round(repeated, 6), gap, -score)

        if not paths:
            if maximum is not None:
                raise ValueError(f"Không có tổ hợp nào trong {minimum}–{maximum} frame. Rà lại điểm cắt.")
            raise ValueError("Không đủ khung hình cho thời lượng tối thiểu.")
        pruned |= len(paths) > width
        states = sorted(paths, key=priority)[:width]
    repeated, _, frames, picks = states[0]
    if test and (issues := test.assess(picks)["issues"]):
        raise ValueError(" ".join(issues))
    return picks, {"minimum_frames": minimum, "target_frames": target, "frames": frames,
                   **({"maximum_frames": maximum} if maximum is not None else {}),
                   "unrequested_reuse_seconds": round(repeated, 6), "pruned": pruned}


def resolve_tracked_pointer(cue, shot, sources, ffmpeg, fps, frame_geometry, aspect="9:16"):
    from motion_track import track_points

    pointer = cue["pointer"]
    config = pointer.pop("track")
    if not isinstance(config, dict) or "points" in pointer or "visible_ranges" in pointer:
        raise ValueError("Chọn pointer.track với một điểm seed hoặc pointer.points đặt tay.")
    seed = config.get("seed")
    if not isinstance(seed, list) or len(seed) != 2:
        raise ValueError("pointer.track.seed cần [x, y] trên khung xuất đầu cue.")
    seed = [seconds(value, "Tọa độ điểm bám", 1) for value in seed]
    rate = config.get("fps", 12)
    if type(rate) is not int or not 1 <= rate <= fps:
        raise ValueError(f"pointer.track.fps cần là số nguyên từ 1 đến {fps}.")
    length = cue["end"] - cue["start"]
    begin = shot["in"] + cue["start"]
    geometry = ",".join(frame_geometry(shot, *canvas_size(aspect, 4)))
    samples = track_points(ffmpeg, sources[shot["source"]], begin, min(shot["out"], begin + length),
                           geometry, seed, rate)
    points, ranges = [], []
    for visible, run in groupby(samples, key=lambda sample: sample["point"] is not None):
        if not visible:
            continue
        group = list(run)
        if len(group) < 2:
            continue  # A lone match cannot establish motion or a reliable reacquisition.
        start, last = group[0]["t"], group[-1]["t"]
        if last >= length:
            raise ValueError("Điểm bám vượt thời lượng cue.")
        stop = last + 1 / fps
        if group[-1] is samples[-1] and length - last <= 1 / rate + 1e-6:
            stop = length
        ranges.append({"start": start, "end": min(stop, length)})
        points.extend({"at": s["t"], "x": s["point"][0], "y": s["point"][1]} for s in group)
    if ranges:
        pointer.update(points=points, visible_ranges=ranges)
    else:
        cue.pop("pointer")
    return {"shot": shot["id"], "text": cue["text"], "source": shot["source"], "source_start": begin,
            "sample_fps": rate, "seed": seed, "samples": samples, "visible_ranges": ranges,
            "visible_fraction": round(sum(r["end"] - r["start"] for r in ranges) / length, 4)}


def scene_copy(beat, take, brief, channel, duration, previous, decisions, *, fps=30, timing=None, earlier_hooks=None):
    from caption_art import caption_look
    from copy_desk import choose_copy

    for original in take.get("caption_intents", beat.get("caption_intents", [])):
        cue = {**original, "shot": beat["id"]}
        required = cue.pop("required", False)
        if type(required) is not bool:
            raise ValueError("caption.required cần true hoặc false.")
        if "copy" in cue:
            start = seconds(cue.get("start", min(0.12, duration)), "Mốc vào chữ", duration)
            end = seconds(cue.get("end", duration), "Mốc ra chữ", duration)
            if end <= start:
                raise ValueError("Khoảng dành cho câu chữ phải có thời lượng dương.")
            # Reserve a little time for the entrance before the line can be read.
            style, motion, _ = caption_look(cue, channel)
            lead = 0 if motion == "still" else seconds(cue.get("motion_duration", .16 if style == "pop" else .2),
                                                       "Thời gian motion caption", .7)
            if motion == "fade":
                lead *= 2
            available = duration if "evidence_time" in cue else max(0, end-start-lead)
            chosen, report = choose_copy(cue.pop("copy"), action=take, claims=brief.get("claims", []),
                                         claim_ids=beat.get("claims", []), channel=channel,
                                         seconds_available=available, previous=previous,
                                         question=brief["question"], stage=beat["stage"],
                                         hold_terms=brief.get("hold_terms", []), earlier_hooks=earlier_hooks)
            decisions.append({"shot": beat["id"], "source_file": take["source"], "source_in": take["in"],
                              "source_out": take["out"], "decision": report})
            if chosen is None:
                if required:
                    reasons = [reason for option in report["alternatives"] for reason in option["reasons"]]
                    raise ValueError(f"{beat['id']}: thiếu câu bắt buộc. " + " ".join(dict.fromkeys(reasons)))
                continue
            cue.pop("subline", None)
            cue.update(chosen)
            if "highlight" in cue and cue["highlight"].casefold() not in cue["text"].casefold():
                cue.pop("highlight")
        if "evidence_time" in cue:
            from copy_timing import time_to_evidence
            cue, record = time_to_evidence(cue, take, channel=channel, fps=fps)
            if timing is not None:
                timing.append({"shot": beat["id"], **record})
            if cue is None:
                if required:
                    raise ValueError(f"{beat['id']}: thiếu mốc hiện câu bắt buộc ({record['status']}).")
                continue
        previous.append(cue)


def build_direction(brief_path, cut_path, *, ffmpeg, probe, fps, measure_captions=None, frame_geometry=None,
                    measure_background=None, variant=None, locked=None, audio_measure=None):
    from caption_art import SAFE_AREA, plan_captions
    from footage import rank_footage
    from sound_design import design_sound, measure_audio
    from intent import resolve_notes

    brief = read_object(brief_path)
    from copy_desk import string_list, check_authored
    holds = string_list(brief, "hold_terms")
    intake_path = (brief_path.parent / text_field(brief.get("intake"), "intake")).resolve()
    intake = read_object(intake_path)
    platform = delivery_platform(intake)
    profile = resolve_profile(brief, intake)
    from product_test import ProductTest
    test = ProductTest(brief["product_test"], fps) if "product_test" in brief else None
    if test and profile != "product":
        raise ValueError("product_test dùng với profile product.")
    legacy = platform == "tiktok" and profile == "product" and "profile" not in brief and variant is None
    aspect = delivery_aspect({"platform": platform, "aspect": variant or brief.get("aspect", delivery_aspect(intake))})
    if profile != "product":
        brief.setdefault("question", brief.get("title") or brief.get("goal") or intake.get("brief"))
        brief.setdefault("takeaway", brief.get("goal") or intake.get("brief") or brief.get("question"))
    question = text_field(brief.get("question"), "question" if profile == "product" else "title hoặc goal")
    answer = text_field(brief.get("takeaway"), "takeaway")
    requirements = series_requirements(brief_path.parent, brief)
    if platform == "tiktok":
        if requirements["min_duration"] is not None and requirements["min_duration"] < 30:
            raise ValueError("Video TikTok dựng mới cần ít nhất 30 giây.")
        requirements["min_duration"] = requirements["min_duration"] or 30
    needed = max(1, ceil((requirements["min_duration"] or 0) * fps - 1e-9))
    maximum = None
    if "max_duration" in brief:
        maximum = floor(seconds(brief["max_duration"], "max_duration", float("inf")) * fps + 1e-9)
        if maximum < needed:
            raise ValueError("max_duration quá ngắn so với số frame tối thiểu.")
    previous = (previous_source_intervals(brief["previous_timelines"], brief_path.parent, intake_path, intake["sources"])
                if "previous_timelines" in brief else None)
    preferences = dict(brief.get("preferences", {}))
    earlier_hooks = None
    if profile == "product" and platform == "tiktok" and intake["channel"] == "tri-lowtech":
        from story_review import past_hooks
        # Reproduce old, versioned cuts without silently changing their ranking.
        existing = cut_path.with_name(cut_path.name.replace("cut-", "direction-", 1))
        default = not existing.exists() or read_object(existing).get("story_edit") is True
        enabled = brief.get("story_edit", default)
        if type(enabled) is not bool:
            raise ValueError("story_edit cần true hoặc false.")
        preferences["story_edit"] = enabled
        if enabled:
            preferences["_still_sources"] = {s["file"] for s in intake["sources"] if s.get("still_source")}
            earlier_hooks = past_hooks(brief_path.parent, brief.get("previous_timelines", []))
    beats = prepare_beats(brief, intake, brief_path.parent, profile)
    tracks = load_transcripts(brief, intake, brief_path.parent)
    durations = {s["file"]: s["duration"] for s in intake["sources"]}
    for beat in beats:
        if "lines" in beat:
            bind_lines(beat, tracks, durations)
    ids = [text_field(beat.get("id"), "beats.id") for beat in beats]
    if len(set(ids)) != len(ids):
        raise ValueError("Mỗi cảnh cần một ID duy nhất.")
    for beat in beats:
        stage = text_field(beat.get("stage"), "stage")
        if profile == "product" and stage not in STAGES:
            raise ValueError("stage của product phải là hook, context, proof, detail hoặc close.")
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", stage):
            raise ValueError("stage cần tên ngắn bằng chữ thường không dấu, số, gạch ngang hoặc gạch dưới.")
    claims = check_claims(brief.get("claims", []), beats)
    from_notes = "beats" not in brief or any("queries" in beat for beat in beats)
    if from_notes and "beats" in brief:
        notes = text_field(brief.get("notes"), "notes")
        beats = resolve_notes(beats, intake, (brief_path.parent / notes).resolve())
    target = None
    if "target_duration" in brief:
        seconds_target = seconds(brief["target_duration"], "target_duration", float("inf"))
        if seconds_target <= 0 or seconds_target < (requirements["min_duration"] or 0):
            raise ValueError("target_duration cần lớn hơn hoặc bằng min_duration.")
        if maximum is not None and seconds_target > brief["max_duration"]:
            raise ValueError("target_duration không được vượt max_duration.")
        target = max(needed, round(seconds_target * fps))
        if maximum is not None:
            target = min(target, maximum)

    sources = {s["file"]: (intake_path.parent / s["path"]).resolve() for s in intake["sources"]}
    missing = available_notes(beats, sources)
    silent = {s["file"] for s in intake["sources"] if not s.get("has_audio", True)}
    # Share measurements between candidates and the final mix for this run only.
    measure = audio_measure or lru_cache(maxsize=256)(measure_audio)
    probe_once = lru_cache(maxsize=256)(probe)

    def proof_levels(candidate):
        source = candidate["source"]
        if source not in silent:
            return measure(sources[source], candidate["in"], candidate["out"] - candidate["in"], ffmpeg)

    import rhythm
    import smart_trim
    pacing = rhythm.prepare(brief, beats, profile, brief.get("episode", intake.get("episode")),
                            fps=fps, ffmpeg=ffmpeg, minimum=needed, maximum=maximum)

    def trim(beat, candidate):
        name = candidate["source"]
        if name not in sources or not sources[name].is_file():
            raise ValueError(f"Thiếu nguồn smart_trim trong intake hoặc trên máy · {name}")
        if profile == "performance" or name in tracks and not candidate.get("mute_source"):
            raise ValueError("Không tự rút tiết mục hoặc đoạn có phụ đề nguồn. Chọn câu bằng lines.")
        return smart_trim.choose(candidate, beat, sources[name], durations[name], ffmpeg=ffmpeg, fps=fps,
                                 frames=pacing["frames"].get(beat["id"]) if pacing else None)

    measured = [measure_scene(beat, intake_path, brief.get("source_defaults", {}), ranker=rank_footage, trim=trim,
                              ffmpeg=ffmpeg, probe=probe_once, fps=fps, proof_levels=proof_levels,
                              profile=None if legacy else profile, aspect=aspect, record_indices=variant is not None,
                              locked_index=locked[beat["id"]] if locked is not None else None) for beat in beats]
    if test:
        for beat, takes in zip(beats, measured):
            for take in takes:
                candidate = take["candidate"]
                if not take["usable_for_beat"] or not test.sound(candidate):
                    continue
                # An unrelated click elsewhere in the shot must not qualify a silent test.
                checks = [c for c in test.checks if c.get("sound") and test.covers(candidate, c)]
                missing_signal = any(not (levels := proof_levels(c)) or levels["peak_dbfs"] < -58
                                     or levels["duration"] + .04 < c["out"]-c["in"] for c in checks)
                if (missing_signal or candidate.get("mute_source", beat.get("mute_source"))
                        or candidate.get("audio_role", beat.get("audio_role")) == "speech"):
                    take["usable_for_beat"] = False
                    take["warnings"].append("Phép thử cần tiếng camera rõ và không chồng lời.")
            if not any(t["usable_for_beat"] for t in takes):
                raise ValueError(f"Rà lại tiếng camera cho phép thử ở {beat['id']}.")
    longest = [max(t["frames"] for t in takes if t["usable_for_beat"]) for takes in measured]
    remaining = sum(longest)
    validate_minimum_duration(requirements["min_duration"], remaining, fps=fps, label=cut_path.name)
    picks, sequence = plan_sequence(beats, measured, preferences, needed, target, previous,
                                    maximum=maximum, test=test)
    explain = not legacy or maximum is not None or from_notes or target is not None or any(len(b["candidates"]) > 1 for b in beats)
    if sequence["unrequested_reuse_seconds"] and from_notes:
        conflicts = [beat["id"] for i, (beat, take) in enumerate(zip(beats, picks))
                     if not beat.get("allow_reuse") and clip_overlap(take, picks[:i]) > 1e-6]
        raise ValueError("Phương án còn lặp raw ở " + ", ".join(conflicts) +
                         ". Bổ sung ứng viên hoặc đặt allow_reuse ở cảnh chủ ý nhắc lại.")
    chosen, shots, intents, report, copy_review = [], [], [], [], []
    timing = []
    for beat, takes, max_frames, selected in zip(beats, measured, longest, picks):
        purpose = text_field(beat.get("purpose"), f"mục đích của {beat['id']}")
        remaining -= max_frames
        required_here = max(1, needed - remaining)
        _, ranked = select_scene(beat, takes, chosen, preferences, required_here, previous)
        local_rank = next(i for i, row in enumerate(ranked) if row["take"]["candidate"] is selected)
        # The selected take must stay first for screening and existing direction readers.
        ranked.insert(0, ranked.pop(local_rank))
        needed -= ranked[0]["take"]["frames"]
        shot = {key: deepcopy(selected[key]) for key in CLIP_FIELDS if key in selected}
        shot.update(id=beat["id"], source=selected["source"], role=beat.get("role", "demo"))
        shot.update({"in": selected["in"], "out": selected["out"]})
        for key in ("audio_role", "effects", "avoid", "pointer_avoid", "sound_accent", "incoming_transition"):
            if key in selected or key in beat:
                shot[key] = deepcopy(selected.get(key, beat.get(key)))
        if test and test.sound(selected):
            shot["audio_role"] = "proof"
        subject = ranked[0]["take"].get("output_focus_box")
        if (profile in {"vlog", "montage", "action"} and shot.get("fit") == "contain"
                and ranked[0]["take"].get("framing") and shot["role"] != "screen"):
            shot["fit"] = "blur"
        if "avoid" not in shot and subject:
            shot["avoid"] = [subject]
        scene_copy(beat, selected, brief, intake["channel"], ranked[0]["take"]["frames"] / fps, intents, copy_review,
                   fps=fps, timing=timing, earlier_hooks=earlier_hooks)
        if explain:
            ranked[0]["selection"] = {"local_rank": local_rank + 1, "reuse_seconds": round(clip_overlap(selected, chosen), 6),
                                       "allow_reuse": beat.get("allow_reuse", False)}
        chosen.append(selected)
        shots.append(shot)
        report.append({"scene": beat["id"], "stage": beat["stage"], "purpose": purpose,
                       "claims": beat.get("claims", []), "minimum_frames_for_duration": required_here,
                       "ranked_candidates": ranked})

    frames = sum(round((shot["out"] - shot["in"]) * fps) for shot in shots)
    validate_minimum_duration(requirements["min_duration"], frames, fps=fps, label=cut_path.name)
    tracking = []

    def resolve_pointer(cue, shot):
        if isinstance(cue.get("pointer"), dict) and "track" in cue["pointer"]:
            if frame_geometry is None:
                raise ValueError("Đo điểm bám cần hình học crop của bản dựng.")
            tracking.append(resolve_tracked_pointer(cue, shot, sources, ffmpeg, fps, frame_geometry, aspect))

    readability = brief.get("caption_readability", False)
    if type(readability) is not bool:
        raise ValueError("caption_readability nhận true hoặc false.")
    def prepare_background(cue, shot):
        if measure_background is None:
            raise ValueError("Đo nền caption cần bộ lọc hình của bản dựng.")
        return measure_background(cue, shot, sources[shot["source"]], brief_path.parent, aspect=aspect)

    transcript = {"cues":[], "omitted":[]}
    if tracks:
        transcript, subtitles = conform(shots, tracks, fps)
        if brief.get("subtitles") == "both":
            intents.extend(subtitles)
    if "field_audio" in brief:
        from field_audio import caption_intents
        from sound_design import shot_positions
        source_index = {s["file"]:s for s in intake["sources"]}
        positions, total = shot_positions(shots, source_index, fps)
        extra, spoken = caption_intents(brief["field_audio"], positions, total, source_index, fps)
        intents.extend(extra)
        if spoken:
            cues = sorted([*transcript["cues"], *spoken], key=lambda c:c["start"])
            if any(a["end"] > b["start"] for a,b in zip(cues, cues[1:])):
                raise ValueError("Phụ đề field_audio chồng lời gốc. Rà nguồn và mute_source của cảnh minh họa.")
            transcript["cues"] = cues
    safe_area = SAFE_AREA if aspect == "9:16" else (0.06, 0.07, 0.88, 0.83)
    captions, caption_review = plan_captions(shots, intents, channel=intake["channel"], fps=fps,
                                              canvas=canvas_size(aspect), safe_area=brief.get("safe_area", safe_area),
                                              measure=measure_captions, resolve_pointer=resolve_pointer,
                                              prepare_background=prepare_background if readability else None)
    from detail_insert import plan_insert
    for beat, take, shot, decision in zip(beats, chosen, shots, report):
        if "detail_insert" in beat or "detail_insert" in take:
            config = take.get("detail_insert", beat.get("detail_insert"))
            insert, details = plan_insert(config, shot, captions, fps)
            decision["detail_insert"] = details
            if insert:
                shot["detail_insert"] = insert
    creative = None
    if "creative_direction" in brief:
        from creative_direction import plan_creative
        options = brief.get("auto_assets")
        allow_sfx = not isinstance(options, dict) or options.get("sfx", True)
        shots, captions, creative = plan_creative(
            brief["creative_direction"], channel=intake["channel"], question=question, shots=shots,
            beats=[{**beat, "selected_take": take} for beat, take in zip(beats, chosen)],
            captions=captions, folder=brief_path.parent, fps=fps, allow_sfx=allow_sfx)
    from stabilize import prepare as stabilize_shots
    stabilize_shots(brief, shots, report, sources, profile, captions, aspect, fps, ffmpeg)
    # Keep subject/label geometry until the asset planner has placed the PNGs.
    edit = {"caption_style": brief.get("caption_style", "editorial"), "shots": shots, "captions": captions,
            "export_episode": text_field(brief.get("episode", intake.get("episode")), "episode")}
    if holds:
        edit["hold_terms"] = holds
        for cue in captions:
            check_authored(" ".join(cue.get(k, "") for k in ("label", "text", "subline")),
                           holds, f"Chữ ở {cue['shot']}")
    if variant:
        edit["export_episode"] += "-" + variant.replace(":", "x")
    if requirements["min_duration"] is not None:
        edit["min_duration"] = requirements["min_duration"]
    if not legacy or "aspect" in brief:
        edit["aspect"] = aspect
    for field in ("product", "music", "music_changes", "voiceover", "master_db", "max_duration", "sfx", "graphics", "field_audio"):
        if field in brief:
            edit["export_product" if field == "product" else field] = deepcopy(brief[field])
    if pacing:
        rhythm.anchor(edit, pacing, fps)
    asset_plan = None
    if "auto_assets" not in brief:
        previous_trace = cut_path.with_name(cut_path.name.replace("cut-", "direction-", 1))
        brief["auto_assets"] = (not cut_path.exists() or
                                previous_trace.is_file() and "auto_assets" in read_object(previous_trace))
    if brief["auto_assets"] is not False:
        from scene_assets import plan_assets
        def video_for(source):
            return next((s for s in probe_once(sources[source])["streams"] if s["codec_type"] == "video"), None)

        asset_plan = plan_assets(edit, brief, beats, chosen, caption_review, profile, aspect,
                                 brief.get("safe_area", safe_area), fps, creative,
                                 video_for=video_for,
                                 metrics=[s["ranked_candidates"][0]["take"].get("metrics", {}) for s in report])
        if pacing:
            rhythm.record_bed(asset_plan, pacing)
        if creative and creative["enabled"] and asset_plan["beds"]:
            creative["music"] = asset_plan["beds"][0]["id"]
    elif edit.get("music") == "auto":
        from creative_direction import music_for_format
        if not creative or not creative["enabled"]:
            raise ValueError("Bật creative_direction để chọn nhạc theo dạng video.")
        config = brief["creative_direction"]
        variant = config.get("variant", question) if isinstance(config, dict) else question
        track = music_for_format(creative["format"], intake["channel"], variant, creative.get("finish"))
        creative["music"] = track["id"] if track else None
        if track:
            edit["music"] = {"file": os.path.relpath(track["path"], brief_path.parent.resolve())}
        else:
            edit.pop("music")
    for shot in shots:
        shot.pop("avoid", None)
        shot.pop("pointer_avoid", None)
    from library import bind_assets
    bind_assets(edit, brief_path.parent)
    if brief_path.parent != cut_path.parent:
        relocate_cut_media(edit, brief_path.parent, cut_path.parent)
    music_led = pacing and all(s.get("mute_source") for s in shots if s["id"] in pacing["frames"])
    edit, audio_review = design_sound(edit, intake_path, cut_path, ffmpeg=ffmpeg, fps=fps, measure=measure,
                                      music_target=-20.5 if music_led else -26)
    from wind import prepare as prepare_wind
    prepare_wind(brief, edit, audio_review, sources, profile, ffmpeg)
    trace = {"question": question, "takeaway": answer, "duration": frames / fps,
             "claims": list(claims.values()), "shots": report, "captions": caption_review, "sound": audio_review}
    if earlier_hooks is not None:
        trace["story_edit"] = True
    if test:
        trace["product_test"] = test.finish(chosen, edit, audio_review, sources)
    if tracks or transcript["cues"]:
        trace["transcript"] = transcript
    if pacing:
        trace["rhythm"] = pacing
    if not legacy:
        trace["delivery"] = {"platform": platform, "profile": profile, "aspect": aspect,
                             "size": canvas_size(aspect), "fps": fps, "safe_area": safe_area}
    if explain:
        trace["sequence"] = sequence
        if missing:
            sequence["offline_sources"] = missing
    if tracking:
        trace["pointer_tracking"] = tracking
    if copy_review:
        trace["copy_review"] = copy_review
    if timing:
        trace["evidence_timing"] = timing
    if creative and creative["enabled"]:
        trace["creative_direction"] = creative
    if asset_plan:
        trace["auto_assets"] = asset_plan
        for scene in asset_plan["scenes"]:
            scene["effects"] = [fx for fx in audio_review["effects"] if fx["shot"] == scene["shot"]]
    if "post_copy" in brief:
        from copy_desk import choose_copy

        reviewed = [take for take in chosen if take.get("reviewed") is True]
        context = {"reviewed": bool(reviewed), "tags": [tag for take in reviewed for tag in take.get("tags", [])],
                   "description": "\n".join(take.get("description", "") for take in reviewed),
                   "evidence": "\n".join(take.get("evidence", "") for take in reviewed)}
        post, decision = choose_copy(brief["post_copy"], action=context, claims=brief.get("claims", []),
                                     claim_ids=[key for beat, take in zip(beats, chosen) if take.get("reviewed") is True
                                                for key in beat.get("claims", [])],
                                     channel=intake["channel"], seconds_available=60, previous=intents,
                                     question=question, stage="post", hold_terms=holds)
        trace["post_copy"] = {"draft": post["text"] if post else None, "decision": decision}
    return edit, intake_path, requirements, trace
