"""Turn a product's story cards and verified rushes into a series and two comparable openings."""

import math
import os
import re
import subprocess
from copy import deepcopy
from heapq import nsmallest
from statistics import median

from cut import compile_edit, read_object, relocate_cut_media, seconds, series_requirements
from intent import rank, words


def intersects(a, b):
    return a["source"] == b["source"] and min(a["out"], b["out"]) > max(a["in"], b["in"])

def card_window(spec, action):
    from frame_edit import select_window
    if not isinstance(spec["frame_edit"], dict) or not spec["frame_edit"].get("source"):
        raise ValueError("frame_edit của story card cần tên clip gốc trong source.")
    return select_window(action, spec["frame_edit"], fps=30, cues=[spec.get("caption", {})])[0]


def candidates(spec, actions, reserved=(), *, test=None, story_edit=False):
    queries = spec.get("queries")
    if not isinstance(queries, list) or not queries or any(not isinstance(q, str) or not words(q) for q in queries):
        raise ValueError("Mỗi cảnh ở story card cần queries có từ khóa cụ thể.")
    terms = [words(q) for q in queries]
    matches = []
    for action in actions:
        if action["reviewed"] is not True:
            continue
        if spec.get("audio") == "proof" and not action["metrics"]["has_audio"]:
            continue
        scores = [rank(query, action["description"], action["tags"]) for query in terms]
        score = max((s for s in scores if s), default=None)
        if score is None or action["out"] - action["in"] < spec.get("min_hold", 1.5):
            continue
        if "frame_edit" in spec:
            from frame_edit import WindowUnavailable
            try:
                action = card_window(spec, action)
            except WindowUnavailable:
                continue
            if action["out"] - action["in"] < spec.get("min_hold", 1.5) - 1e-8:
                continue
        if test and test.sound(action) and (not action["metrics"]["has_audio"]
                                            or spec.get("mute_source") or spec.get("audio") == "speech"):
            continue
        cue = spec.get("caption", {})
        if cue.get("required") and "evidence_time" in cue:
            anchor = cue["evidence_time"]
            if anchor["source"] != action["source"] or not action["in"] <= anchor["at"] < action["out"]:
                continue
        # Prefer verified evidence reserved by fewer other episodes, then phrase match and hold.
        if story_edit:
            from director import clip_overlap
            reuse = round(clip_overlap(action, reserved) / (action["out"] - action["in"]), 5)
        else:
            reuse = sum(intersects(action, other) for other in reserved)
        matches.append((reuse, -score[0], -score[1], -min(7, action["out"] - action["in"]), action["id"], action))
    return [entry[-1] for entry in sorted(matches)]


def select_angle(cards, question):
    tokens = set(words(question))
    scores = []
    for card in cards:
        hits = [len(set(words(phrase))) for phrase in [card["question"], *card["keywords"]]
                if set(words(phrase)) and set(words(phrase)) <= tokens]
        if hits:
            scores.append((max(hits), card["id"]))
    if not scores:
        raise ValueError("Câu hỏi chưa khớp góc kể đã nghiên cứu. Bổ sung story card hoặc chọn: " +
                         " / ".join(c["question"] for c in cards))
    winners = [key for score, key in scores if score == max(scores)[0]]
    if len(winners) != 1:
        raise ValueError("Câu hỏi khớp nhiều góc kể. Chọn cụ thể: " + ", ".join(winners))
    return winners[0]


def card_timing(deck, card):
    minimum = max(30, seconds(deck.get("min_duration", 30), "min_duration", math.inf),
                  seconds(card.get("min_duration", 30), "min_duration", math.inf))
    target = card.get("target_duration", deck.get("target_duration"))
    if target is not None and seconds(target, "target_duration", math.inf) < minimum:
        raise ValueError(f"{card['id']} cần target_duration từ {minimum:g} giây.")
    return minimum, target


def plan_card(card, actions, reserved, minimum=30, target=None, *, story_edit=False, stills=()):
    from product_test import ProductTest
    test = ProductTest(card["product_test"]) if "product_test" in card else None
    hook_options = [candidates(h, actions, reserved, test=test, story_edit=story_edit) for h in card["hooks"]]
    if story_edit and stills:
        for options in hook_options:
            options.sort(key=lambda take: take["source"] in stills)
    body_options = [candidates(beat, actions, reserved, test=test, story_edit=story_edit) for beat in card["beats"]]
    missing = [spec.get("pickup", spec["queries"][0]) for spec, opts in
               zip(card["hooks"] + card["beats"], hook_options + body_options) if not opts and not spec.get("optional")]
    result = {"id": card["id"], "question": card["question"], "missing": missing, "ready": False}
    if missing:
        return result
    if len(hook_options) != 2:
        raise ValueError("Mỗi góc kể cần hai cách mở A/B.")
    # Keep both opens independent, and one identical body that works after either.
    # Retain different assignments so an early choice cannot consume a later proof.
    required = math.ceil(minimum * 30 - 1e-9)
    goal = round(target * 30) if target else None

    def frames(action):
        return round((action["out"] - action["in"]) * 30)

    lengths = [max(map(frames, opts), default=0) for opts in body_options]
    remaining = sum(lengths)

    def priority(state):
        cost, hooks, body, total = state
        ends = [total + frames(hook) for hook in hooks]
        shortage = max(0, required - min(ends) - remaining)
        distance = sum(max(0, n - goal, goal - n - remaining) for n in ends) if goal else 0
        coverage = ()
        if test:
            # Neither hook may consume the only take supporting a promise in the shared body.
            tail = [a for _, a in body]
            coverage = max(test.rank([hook, *tail]) for hook in hooks)
        return shortage, *coverage, distance, cost

    pairs = ((ia + ib, [a, b], [], 0) for ia, a in enumerate(hook_options[0])
             for ib, b in enumerate(hook_options[1]) if not intersects(a, b))
    states = nsmallest(96, pairs, key=priority)
    if not states:
        result["missing"] = ["Hai đoạn mở cần hai khoảng raw không chồng nhau. Rà lại mốc của hook A và B."]
        return result
    for index, (spec, options) in enumerate(zip(card["beats"], body_options)):
        remaining -= lengths[index]
        next_states = []
        for cost, hooks, body, total in states:
            if spec.get("optional"):
                next_states.append((cost + 5, hooks, body, total))
            used = [*hooks, *(act for _, act in body)]
            for pos, act in enumerate(options):
                if not any(intersects(act, taken) for taken in used):
                    next_states.append((cost + pos, hooks, body + [(index, act)], total + frames(act)))
        states = nsmallest(96, next_states, key=priority)
        if not states:
            result["missing"] = [f"Cảnh {index + 1} trùng raw đã chọn. Rà thêm góc cho {spec.get('pickup', spec['queries'][0])}."]
            return result
    _, hooks, body, body_frames = states[0]
    if test:
        result["product_test"] = {key: test.assess([hook, *(a for _, a in body)])
                                  for key, hook in zip("ab", hooks)}
        result["missing"] = [f"Mở {key.upper()} · {msg}" for key, report in result["product_test"].items()
                             for msg in report["issues"]]
        if result["missing"]:
            return result
    durations = [body_frames + frames(h) for h in hooks]
    if minimum != 30 or target is not None:
        result.update(minimum_frames=required, target_frames=goal, hook_totals=dict(zip("ab", durations)))
    if min(durations) >= required:
        if story_edit:
            from director import clip_overlap
            result["opening_reuse_seconds"] = {}
            if stills:
                result["opening_still"] = {k: h["source"] in stills for k, h in zip("ab", hooks)}
            for key, hook in zip("ab", hooks):
                elapsed, reused = 0, 0
                for take in [hook, *(act for _, act in body)]:
                    if elapsed >= 90:
                        break
                    end = min(take["out"], take["in"] + (90-elapsed)/30)
                    reused += clip_overlap({**take, "out": end}, reserved)
                    elapsed += frames(take)
                result["opening_reuse_seconds"][key] = round(reused, 3)
        result.update(ready=True, hooks=[a["id"] for a in hooks],
                      body=[{"beat": i, "action": a["id"]} for i, a in body],
                      hook_choices=[[a["id"] for a in opts] for opts in hook_options],
                      beat_choices=[[a["id"] for a in opts] for opts in body_options])
        return result
    result["missing"] = [f"Bản {key} thiếu {required - total} frame ({(required-total)/30:.2f}s) "
                         f"để đủ {minimum:g} giây. Rà thêm cảnh độc lập."
                         for key, total in zip("AB", durations) if total < required]
    return result


def series_plan(deck, rushes, question, *, history=(), story_edit=False, stills=()):
    cards = deck["angles"]
    keys = [c["id"] for c in cards]
    if len(set(keys)) != len(keys) or any(not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", k) for k in keys):
        raise ValueError("Mỗi góc kể cần slug riêng.")
    wanted = select_angle(cards, question)
    indexed = {a["id"]: a for a in rushes["actions"]}
    reserved, plans = list(history), []
    # Plan the whole deck in a stable order, even when each episode is run separately.
    order = cards if story_edit else sorted(cards, key=lambda c: c["id"] != wanted)
    for card in order:
        plan = plan_card(card, rushes["actions"], reserved, *card_timing(deck, card), story_edit=story_edit, stills=stills)
        if plan["ready"]:
            def planned(spec, action_id):
                action = indexed[action_id]
                return card_window(spec, action) if "frame_edit" in spec else action
            proof = [planned(card["beats"][item["beat"]], item["action"]) for item in plan["body"]
                     if card["beats"][item["beat"]]["stage"] == "proof"]
            plan["shared_proof"] = [a["id"] for a in proof if any(intersects(a, old) for old in reserved)]
            if story_edit:
                reserved.extend(planned(spec, key) for spec, key in zip(card["hooks"], plan["hooks"]))
                reserved.extend(planned(card["beats"][row["beat"]], row["action"]) for row in plan["body"])
            else:
                reserved.extend([planned(card["hooks"][0], plan["hooks"][0]), *proof])
        plans.append(plan)
    plans.sort(key=lambda plan: plan["id"] != wanted)
    return {"question": question, "selected": wanted, "angles": plans, **({"story_edit": True} if story_edit else {})}


def compare_hooks(exports, card, plan, indexed, ffmpeg, opening_text=None, *, sources, earlier_hooks=()):
    """Compare the encoded openings. These checks judge legibility/intent, not retention."""
    results = []
    for key, path, spec, action_id in zip("ab", exports, card["hooks"], plan["hooks"]):
        action = indexed[action_id]
        args = [str(ffmpeg), "-v", "error", "-i", str(path), "-an", "-t", "2", "-vf",
                "fps=8,scale=54:96,format=gray", "-f", "rawvideo", "-"]
        decoded = subprocess.run(args, capture_output=True)
        size = 54 * 96
        if decoded.returncode or len(decoded.stdout) != 16 * size:
            raise ValueError(f"Không đo được hai giây đầu của {path.name}.")
        frames = [decoded.stdout[i:i+size] for i in range(0, len(decoded.stdout), size)]
        dark = sum(sum(v < 20 for v in f) > .92 * size for f in frames)
        bright = sum(sum(v > 240 for v in f) > .92 * size for f in frames)
        sound_ok, evidence = True, {}
        if spec.get("audio") == "proof":
            from screening import audio_evidence, audio_samples
            window = card_window(spec, action) if "frame_edit" in spec else action
            length = min(2, window["out"] - window["in"])
            mix = audio_samples(path, 0, length, ffmpeg)
            raw = audio_samples(sources[window["source"]], window["in"], length, ffmpeg)
            hits = audio_evidence(mix, raw, None)
            sound_ok = len(hits) >= 2 and median(h["source_match"] for h in hits) >= 0.55
            evidence["audio_windows"] = hits
        text = opening_text[key] if opening_text is not None else spec.get("text", "")
        caption = set(words(text))
        if "opening_reuse_seconds" in plan:
            from copy_desk import hook_notes
            proof = plan.get("product_test", {}).get(key, {})
            evidence.update(opening_reuse_seconds=plan["opening_reuse_seconds"][key],
                            opening_still=plan.get("opening_still", {}).get(key, False),
                            first_proof=proof.get("first"), payoff_end=proof.get("payoff_end"),
                            hook_notes=hook_notes(text, earlier_hooks))
        keywords = {t for phrase in card["keywords"] for t in words(phrase)}
        topic_matches = sorted(caption & keywords)
        results.append({"hook": key, "file": path.name, "source_action": action_id, "opening_samples": 16,
                        "near_black": dark, "near_white": bright, "sound_evidence_ok": sound_ok,
                        "caption_topic_matches": topic_matches, **evidence})
    def priority(row):
        return (row["near_black"] + row["near_white"], not row["sound_evidence_ok"],
                row.get("opening_still", False), len(row.get("hook_notes", [])), (row.get("first_proof") or 0) > 3,
                row.get("opening_reuse_seconds", 0), row.get("payoff_end") or 0, -len(row["caption_topic_matches"]))
    best = min(results, key=priority)
    if "opening_reuse_seconds" in plan:
        return {"preferred": best["hook"], "samples": results,
                "criteria": "Ưu tiên hình rõ, tiếng thử đúng, cảnh động, câu mở cụ thể, có bằng chứng trong 3 giây, ít lặp nguồn, kết quả sớm và chữ sát chủ đề. Hòa chọn A."}
    return {"preferred": best["hook"], "samples": results,
            "criteria": "Ưu tiên mở rõ hình, có tiếng nguồn khi thử âm, rồi tới chữ gọi đúng câu hỏi. Nếu bằng nhau, ưu tiên A."}


def make_brief(deck, card, plan, variant, intake_path, actions, source_settings, music, *, auto_assets=False):
    from copy_desk import string_list
    holds = list(dict.fromkeys(string_list(deck, "hold_terms") + string_list(card, "hold_terms")))
    minimum, target = card_timing(deck, card)
    takes = [(card["hooks"][variant], actions[plan["hooks"][variant]])]
    takes.extend((card["beats"][row["beat"]], actions[row["action"]]) for row in plan["body"])
    beats = []
    for index, (spec, action) in enumerate(takes):
        stage = spec.get("stage", "hook")
        take = {key: deepcopy(action[key]) for key in ("source", "in", "out", "tags", "description", "evidence")}
        take["evidence"] = take["evidence"] or take["description"]
        take.update(deepcopy(source_settings.get(take["source"], {})))
        for key in ("screen_blur", "mute_source", "zoom", "anchor_x", "anchor_y", "wind_filter", "stabilize"):
            if key in spec:
                take[key] = deepcopy(spec[key])
        if action.get("focus_box") is not None:
            take["focus_box"] = action["focus_box"]
        window = card_window(spec, action) if "frame_edit" in spec else take
        duration = round((window["out"] - window["in"]) * 30) / 30
        beat = {"id": "open" if not index else f"beat-{index:02d}", "stage": stage, "purpose": spec["purpose"],
                "candidates": [take], "audio_role": spec.get("audio", "broll")}
        if "copy" in spec or "post_copy" in card or auto_assets or "product_test" in card:
            take["reviewed"] = action.get("reviewed") is True
        if spec.get("text") or "copy" in spec:
            intent = {"purpose": {"detail":"proof", "context":"action"}.get(stage, stage),
                      "text": spec.get("text", ""), "start": 0.07 if not index else 0.16,
                      "end": min(duration - 0.08, spec.get("hold", 3.4)), "hero": False}
            intent.update(deepcopy(spec.get("caption", {})))
            if "copy" in spec:
                intent["copy"] = deepcopy(spec["copy"])
                intent.setdefault("keep_phrases", [])
            beat["caption_intents"] = [intent]
        for field in ("claims", "effects", "frame_edit", "sound_accent", "detail_insert", "incoming_transition", "music_style"):
            if field in spec:
                beat[field] = deepcopy(spec[field])
        beats.append(beat)
    return {"episode": card["id"], "product": deck["product"], "question": card["question"], "takeaway": card["takeaway"],
            **({"story_edit": "opening_reuse_seconds" in plan} if "story_edit" in deck or "opening_reuse_seconds" in plan else {}),
            **({"previous_timelines": deck["previous_timelines"]} if "previous_timelines" in deck else {}),
            "intake": os.path.relpath(intake_path, deck["_folder"]), "min_duration": minimum, "affiliate": deck.get("affiliate", False),
            **({"target_duration": target} if target is not None else {}),
            **({"research": deck["research"]} if "research" in deck else {}), "claims": card.get("claims", []), "beats": beats,
            **({"music": {"file": os.path.relpath(music["path"], deck["_folder"])}} if music else {}),
            "master_db": deck.get("master_db", 0),
            **({"hold_terms": holds} if holds else {}),
            **({"product_test": deepcopy(card["product_test"])} if "product_test" in card else {}),
            **({"caption_readability": deck["caption_readability"]} if "caption_readability" in deck else {}),
            **({"post_copy": card["post_copy"]} if "post_copy" in card else {})}


def copy_sheet(timelines, version):
    lines = ["# Duyệt câu chữ", ""]
    openings = {}
    for key, timeline in zip("ab", timelines):
        project = read_object(timeline)
        cut = read_object(timeline.with_name(f"cut-{version}.json"))
        trace = read_object(timeline.with_name(f"direction-{version}.json"))
        captions = project["captions"]
        openings[key] = " ".join(c["text"] for c in cut["captions"] if c["shot"] == "open")
        lines += [f"## Bản mở {key.upper()}", "", "| Giây | Chữ trên hình |",
                  "| --- | --- |"]
        elapsed_frames = 0
        for shot in cut["shots"]:
            start = elapsed_frames / 30
            elapsed_frames += round((shot["out"] - shot["in"]) * 30)
            end = elapsed_frames / 30
            visible = [c for c in captions if start-1e-7 <= c["start"] < end-1e-7]
            if not visible:
                lines.append(f"| {start:.2f}–{end:.2f} | *Để hình và tiếng dẫn đoạn.* |")
            for cue in visible:
                content = "<br>".join(str(cue[k]).replace("\n", "<br>").replace("|", "\\|")
                                       for k in ("label", "text", "subline") if cue.get(k))
                lines.append(f"| {cue['start']:.2f}–{cue['end']:.2f} | {content} |")
        if "post_copy" in trace:
            lines += ["", "**Caption bài đăng · bản nháp**", "",
                      trace["post_copy"]["draft"] or "*Chưa có câu phù hợp với footage đã chọn.*"]
        lines.append("")
    return "\n".join(lines), openings


def studio(intake_path, question, *, deck_path, version, mode, hook, api, desk=None, finish=False):
    from rushes import scan_rushes, write_rushes_board
    from studio_assets import select_asset

    if not re.fullmatch(r"v[0-9]{2,}", version):
        raise ValueError("Phiên bản cần có dạng v01.")
    if desk and mode not in ("full", "review"):
        raise ValueError("Dùng studio --desk với --mode full hoặc review để duyệt trên MP4 toàn tập.")
    if finish and mode != "full":
        raise ValueError("Dùng studio --finish với --mode full.")
    folder = deck_path.parent
    if "raw" in folder.parts:
        raise ValueError("Lưu story card ngoài raw.")
    intake = read_object(intake_path)
    if intake.get("platform", "tiktok") != "tiktok":
        raise ValueError("studio dùng cho series TikTok. Dùng direct với profile để dựng YouTube hoặc local.")
    if not deck_path.exists() and deck_path == intake_path.parent.parent / "studio-deck.json":
        review_folder = folder / "studio-intake" / version
        rushes = scan_rushes(intake_path, ffmpeg=api.get_tool("ffmpeg"), cache_dir=intake_path.parent / "rushes-cache")
        api.store_versioned_json(review_folder / "rushes.json", rushes, "Chỉ mục raw")
        api.store_versioned_json(review_folder / "assignment.json", {
            "question": question, "status": "awaiting_visual_review", "source_board": "frames/board.json",
            "next": "Xem ba mốc của từng đề xuất, xác nhận hành động và nguồn thông số rồi viết story card cho sản phẩm.",
        }, "Phiếu nhận raw")
        board = review_folder / "frames" / "board.json"
        if not board.exists():
            board = write_rushes_board(intake_path, rushes, board.parent, api.get_tool("ffmpeg"))
        print(f"Buổi quay mới cần agent xem và ghi bằng chứng cho câu hỏi {question!r}.")
        print(board)
        return
    deck = read_object(deck_path)
    deck["_folder"] = folder
    if mode == "review":
        group = folder / "series" / select_angle(deck["angles"], question)
        main = group / f"timeline-{version}.json"
        project = read_object(main)
        full = api.dated_export_path(main, project, intake["channel"], False)
        review_episode(main, full, api, version, desk=desk)
        return
    notes = folder / deck.get("notes", "scene-notes.json")
    rushes = scan_rushes(intake_path, notes if notes.is_file() else None, api.get_tool("ffmpeg"),
                         cache_dir=intake_path.parent / "rushes-cache")
    from director import previous_source_intervals
    from story_review import past_hooks
    saved = folder / "series" / select_angle(deck["angles"], question) / f"studio-{version}.json"
    default = intake["channel"] == "tri-lowtech" and (not saved.exists() or read_object(saved).get("story_edit") is True)
    story_edit = deck.get("story_edit", default)
    if type(story_edit) is not bool:
        raise ValueError("story_edit cần true hoặc false.")
    prior = (previous_source_intervals(deck["previous_timelines"], folder, intake_path, intake["sources"])
             if "previous_timelines" in deck else {})
    history = [{"source": src, "in": a, "out": b} for src, ranges in prior.items() for a, b in ranges]
    stills = {s["file"] for s in intake["sources"] if s.get("still_source")}
    plan = series_plan(deck, rushes, question, history=history, story_edit=story_edit, stills=stills)
    group = folder / "series" / plan["selected"]
    store = api.store_versioned_json
    store(group / f"rushes-{version}.json", rushes, "Rushes")
    store(group / f"studio-{version}.json", plan, "Kế hoạch series")
    choice = plan["angles"][0]
    if not choice["ready"]:
        raise ValueError("Cần footage cho tập này: " + " / ".join(choice["missing"]))
    if mode == "plan":
        print(group / f"studio-{version}.json")
        return
    card = next(c for c in deck["angles"] if c["id"] == plan["selected"])
    indexed = {a["id"]: a for a in rushes["actions"]}
    settings = deck.get("source_defaults", {})
    tags = card.get("music_tags", [])
    music = select_asset("music", tags, channel=intake["channel"]) if tags and tags != "auto" else None
    timelines = []
    for i, key in enumerate("ab"):
        brief_path = folder / f"direct-{card['id']}-{version}-hook-{key}.json"
        previous = read_object(brief_path) if brief_path.exists() else None
        configured = previous is None or "auto_assets" in previous
        options = card.get("auto_assets", deck.get("auto_assets", True)) if configured else False
        brief = make_brief(deck, card, choice, i, intake_path, indexed, settings, music,
                           auto_assets=options is not False)
        # Replay pre-planner versions exactly. New tri-lowtech briefs use automatic direction.
        config = card.get("creative_direction", deck.get("creative_direction"))
        if config is None and intake["channel"] == "tri-lowtech":
            config = previous.get("creative_direction") if previous is not None else {"finish": "auto"}
        if config is not None:
            brief["creative_direction"] = config
        if configured:
            brief["auto_assets"] = options
            if isinstance(tags, list) and tags and not music:
                brief["music_tags"] = tags
        if tags == "auto":
            brief["music"] = "auto"
        store(brief_path, brief, "Brief")
        timeline_folder = group / f"hook-{key}"
        timeline = timeline_folder / f"timeline-{version}.json"
        api.direct_episode(brief_path, timeline)
        timelines.append(timeline)
    opening_text = None
    if mode == "copy" or "post_copy" in card or any("copy" in s for s in card["hooks"] + card["beats"]):
        script, opening_text = copy_sheet(timelines, version)
        copy_path = group / f"copy-{version}.md"
        api.store_versioned_text(copy_path, script, "Bản duyệt câu chữ")
        print(copy_path)
    if mode == "copy":
        return
    main = group / f"timeline-{version}.json"
    project = read_object(timelines[0])
    full = api.dated_export_path(timelines[0], project, intake["channel"], False)
    exports = []
    for key, timeline in zip("ab", timelines):
        output = full.with_stem(f"{full.stem}-hook-{key}-preview")
        if output.exists():
            api.check_export(output, preview=True, expected_frames=180)
        else:
            api.render(timeline, output, preview=True, interval=("0", "6"))
        exports.append(output)
    sources = {s["file"]: (intake_path.parent / s["path"]).resolve() for s in intake["sources"]}
    trial = compare_hooks(exports, card, choice, indexed, api.get_tool("ffmpeg"), opening_text, sources=sources,
                          earlier_hooks=past_hooks(folder, deck.get("previous_timelines", [])) if story_edit else ())
    store(group / f"hook-review-{version}.json", trial, "So hai đoạn mở")
    if hook == "auto":
        hook = trial["preferred"]
    print(f"Hook đề xuất {trial['preferred'].upper()} · hook chọn {hook.upper()}")
    if mode == "hooks":
        return
    if finish and full.exists():
        raise ValueError("Đã có bản xuất. Tăng phiên bản để hậu kỳ.")
    project = use_selected_direction(timelines["ab".index(hook)], main, intake_path,
                                     series_requirements(folder, deck), api, finish=finish)
    if full.exists():
        api.check_export(full, expected_frames=sum(round((c["out"] - c["in"]) * 30) for c in project["clips"]))
    else:
        api.render(main, full)
    review_episode(main, full, api, version, desk=desk)


def use_selected_direction(selected, main, intake, requirements, api, *, finish=False):
    """Publish the exact decisions already made for the selected opening in the episode folder."""
    cut_name = selected.name.replace("timeline-", "cut-", 1)
    direction_name = selected.name.replace("timeline-", "direction-", 1)
    cut = read_object(selected.with_name(cut_name))
    trace = read_object(selected.with_name(direction_name))
    relocate_cut_media(cut, selected.parent, main.parent)
    if trace["sound"].get("music"):
        trace["sound"]["music"]["file"] = cut["music"]["file"]
        for change, bed in zip(trace["sound"]["music"].get("changes", []), cut.get("music_changes", []), strict=True):
            change["file"] = bed["file"]
    cut_path = main.with_name(cut_name)
    project = compile_edit(intake, cut, cut_path, main, fps=api.FPS, **requirements)
    if finish:
        from finishing import prepare
        prepare(project, main, trace, api.get_tool("ffmpeg"))
    api.store_versioned_json(cut_path, cut, "Cut")
    api.store_timeline(main, project)
    api.store_versioned_json(main.with_name(direction_name), trace, "Báo cáo dựng")
    return project


def review_episode(main, full, api, version, *, desk=None):
    from review_desk import write_desk
    from screening import repair_screening, screen_export
    group = main.parent
    store = api.store_versioned_json
    report = screen_export(main, full, ffmpeg=api.get_tool("ffmpeg"), ffprobe=api.get_tool("ffprobe"))
    report_path = group / f"screening-{version}.json"
    store(report_path, report, "Báo cáo duyệt MP4")
    if desk:
        print(write_desk(desk, report, api.get_tool("ffmpeg")))
    notes_file = group / f"visual-review-{version}.json"
    if notes_file.is_file():
        report = screen_export(main, full, ffmpeg=api.get_tool("ffmpeg"), ffprobe=api.get_tool("ffprobe"),
                               review_notes=notes_file)
        report_path = group / f"editorial-screening-{version}.json"
        store(report_path, report, "Nhận xét trên bản dựng")
        print(report_path)
    if any(f.get("repair") for f in report["findings"]):
        fixed = group / f"timeline-{version}-review.json"
        revised = full.with_stem(full.stem + "-review")
        changes = repair_screening(main, report, fixed)
        if changes:
            if not revised.exists():
                api.render(fixed, revised)
            checked = screen_export(fixed, revised, ffmpeg=api.get_tool("ffmpeg"), ffprobe=api.get_tool("ffprobe"),
                                    direction_path=group / f"direction-{version}.json")
            store(group / f"screening-{version}-review.json", checked, "Báo cáo sau sửa")
            print(revised)
            print(group / f"screening-{version}-review.json")
            return
    print(full)
    if not notes_file.is_file():
        print(report_path)
