"""Opt-in, on-device narration for reviewed product cuts."""
from html import escape
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unicodedata
import wave

from copy_desk import choose_copy, check_authored, normalize, string_list
from cut import read_object
from library import checksum
from transcript import serialize
from voice_catalog import CODES, GALLERY, KORVA, MODELS, NAMES, model_url, selection

ROOT = Path(__file__).resolve().parent
SDK = ROOT / "tools/vieneu-nano/site"
SAMPLE = "Bàn nhỏ mà vẫn cần cụm phím số? Thử đặt chuột sát bên phải, rồi rê một vòng xem có vướng không."
RUNTIME = ROOT / "tools/voice-runtime"


def add_commands(commands):
    commands.add_parser("voice-gallery", help="Đóng gói hai lượt nghe thử thành một trang HTML offline")
    commands.add_parser("voices", help="Liệt kê mã giọng và bàn nghe thử trên máy")
    lab = commands.add_parser("audition", help="Nghe cùng một câu qua các giọng nam cục bộ")
    lab.add_argument("folder", type=Path)
    lab.add_argument("--text", default=SAMPLE)
    vo = commands.add_parser("narrate", help="Rà lời theo cảnh, chỉ tổng hợp khi chọn preset và đầu ra")
    vo.add_argument("timeline", type=Path)
    vo.add_argument("script", type=Path)
    vo.add_argument("--preset")
    vo.add_argument("--code", help="Mã giọng từ bàn nghe, ví dụ B05")
    vo.add_argument("--output", type=Path)
    for cmd in (lab, vo):
        cmd.add_argument("--model", choices=tuple(MODELS))


def presets(model):
    if model in ("korva", "supertonic"):
        label = "Việt – Anh" if model == "korva" else "Đa ngôn ngữ"
        return {name: "Nam · " + label for name in NAMES[model]
                if (ROOT / "tools" / model / "voice_styles" / (KORVA.get(name, name) + ".json")).is_file()}
    path = SDK / f"vieneu/assets/voices_v3_{model}.json"
    if not path.is_file():
        return {}
    data = read_object(path)["presets"]
    return {name: data[name]["description"] for name in NAMES[model]
            if data.get(name, {}).get("description", "").startswith("Nam ·")}


def has_graphs(model):
    if model in ("korva", "supertonic"):
        assets = ROOT / "tools" / model / "onnx"
        return all((assets / f).is_file() for f in ("duration_predictor.onnx", "vector_estimator.onnx",
                   "vocoder.onnx", "text_encoder.onnx", "tts.json", "unicode_indexer.json"))
    folder = ROOT / "tools" / ("vieneu-" + model) / "models"
    if model == "turbo":
        repo = folder.parent / "codec/hub/models--OpenMOSS-Team--MOSS-Audio-Tokenizer-Nano-ONNX"
        ref = repo / "refs/main"
        if not ref.is_file():
            return False
        codec = repo / "snapshots" / ref.read_text().strip()
        if not all((codec / f).is_file() for f in (
                "moss_audio_tokenizer_decode_full.onnx", "moss_audio_tokenizer_decode_shared.data",
                "moss_audio_tokenizer_decode_step.onnx", "moss_audio_tokenizer_encode.onnx",
                "moss_audio_tokenizer_encode.data", "codec_browser_onnx_meta.json")):
            return False
        if not all((folder / f).is_file() for f in ("vieneu_backbone_shared.data", "vieneu_v3_heads.npz",
                                                  "config.json", "tokenizer.json")):
            return False
    names = ("text_encoder", "vector_estimator", "duration_predictor", "codec_decoder") if model == "nano" else (
        "vieneu_prefill", "vieneu_decode_step", "vieneu_acoustic_cached")
    return all((folder / (name + ".onnx")).is_file() for name in names)


def write_json(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


def synthesize(folder, jobs, model, run):
    if not has_graphs(model):
        raise ValueError(f"Thiếu model {model} trên máy. Chưa tải gì.")
    python = Path(os.environ.get("VIDEO_ENGINE_VIENEU_PYTHON",
                  Path.home() / ".local/share/uv/python/cpython-3.12-macos-aarch64-none/bin/python3.12"))
    if not python.is_file():
        raise ValueError("Thiếu Python 3.12 cho VieNeu.")
    write_json(folder / "requests.json", {"model": model, "jobs": jobs})
    extra = run(["/usr/bin/python3", "-m", "site", "--user-site"], capture=True).strip()
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
               HF_HUB_CACHE=str(ROOT / "tools/vieneu-turbo/codec/hub"),
               PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=os.pathsep.join((str(RUNTIME), str(SDK), extra)))
    run([python, ROOT / "preset_voice.py", folder], env=env)


def audition(folder, model, text, run):
    names = presets(model)
    if not names or not text.strip() or len(text) > 140:
        raise ValueError("Cần bộ preset cục bộ và câu thử từ 1 đến 140 ký tự.")
    if folder.exists() or "raw" in folder.parts:
        raise ValueError("Chọn thư mục nghe thử mới.")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as temp:
        work = Path(temp) / "pack"
        work.mkdir()
        synthesize(work, [{"preset": name, "spoken": text} for name in names], model, run)
        cards = []
        with wave.open(str(work / "all.wav"), "wb") as dest:
            for i, (name, desc) in enumerate(names.items(), 1):
                with wave.open(str(work / f"{i:02}.wav")) as clip:
                    if i == 1:
                        dest.setparams(clip.getparams())
                    else:
                        dest.writeframes(bytes(clip.getframerate()))
                    dest.writeframes(clip.readframes(clip.getnframes()))
                cards.append(f'<article><b>{i:02}　{escape(name)}</b><small>{escape(desc[6:])}</small>'
                             f'<audio controls preload="metadata" src="{i:02}.wav"></audio></article>')
        template = (ROOT / "audition.html").read_text()
        page = template.replace("{{model}}", MODELS[model][1]).replace("{{url}}", model_url(model))
        page = page.replace("{{cards}}", "".join(cards))
        (work / "index.html").write_text(page.replace("{{text}}", escape(text)))
        work.rename(folder)
    print(folder / "index.html")


def execute(args, run, fps):
    if args.action == "voices":
        print(GALLERY)
        for model in MODELS:
            print(MODELS[model][1], "·", "có đồ thị chính" if has_graphs(model) else "thiếu model")
            available = presets(model)
            for code, (key, name) in CODES.items():
                if key == model:
                    print(" ", code, name, "·", available.get(name, "thiếu preset"))
    elif args.action == "audition":
        audition(args.folder.resolve(), args.model or "nano", args.text, run)
    else:
        if args.code:
            if args.model or args.preset:
                raise ValueError("Chọn --code hoặc cặp --model và --preset.")
            args.model, args.preset = selection(args.code)
        args.model = args.model or "nano"
        narrate(args, run, fps)


def speak(text, dictionary):
    """One pass, longest first. Display text and evidence keep their spelling."""
    terms = {}
    for key, value in dictionary.items():
        if not key.strip() or not isinstance(value, str) or not value.strip():
            raise ValueError("Mỗi mục phát âm cần cách viết và cách đọc.")
        terms[normalize(key)] = value.strip()
    if not terms:
        return text
    pattern = "|".join(re.escape(k) for k in sorted(terms, key=len, reverse=True))
    return re.sub(rf"(?<!\w)(?:{pattern})(?!\w)", lambda m: terms[normalize(m[0])],
                  unicodedata.normalize("NFC", text), flags=re.I)


def scenes(project, direction, fps):
    clock = 0
    rows = {}
    for clip, shot, mix in zip(project["clips"], direction["shots"], direction["sound"]["shots"], strict=True):
        start = clock / fps
        clock += round((clip["out"] - clip["in"]) * fps)
        end = clock / fps
        key = shot["scene"]
        if (key != mix["shot"] or key in rows or abs(start-mix["in"]) > .001 or abs(end-mix["out"]) > .001):
            raise ValueError(f"{key} lệch timeline. Dùng đúng bản direction.")
        blocked = (clip.get("protect_audio") or clip.get("test_audio") or mix["role"] in ("speech", "proof")
                   or clip.get("audio_role") in ("proof", "speech") or any(
                       t.get("role") == "speech" and t["at"] < end and t["at"] + t["out"] - t["in"] > start
                       for t in project.get("field_audio", [])))
        rows[key] = (start, end, blocked, clip, shot)
    return rows


def observation(clip, shot):
    for record in shot["ranked_candidates"]:
        take = record["take"]["candidate"]
        if (take.get("reviewed") is True and take["source"] == Path(clip["file"]).name and
                all(abs(take[k]-clip[k]) < .001 for k in ("in", "out"))):
            return take
    raise ValueError(f"{shot['scene']} chưa khớp đúng nguồn và điểm cắt đã duyệt.")


def prepare(project, direction, script, fps):
    if project.get("voiceover"):
        raise ValueError("Timeline đã có lời đọc. Chọn bản trước khi lồng tiếng.")
    rows = scenes(project, direction, fps)
    holds = string_list(project, "hold_terms") + string_list(script, "hold_terms")
    lines = script["lines"]
    if not isinstance(lines, list) or not lines:
        raise ValueError("Cần ít nhất một câu đọc.")
    plans, history = [], []
    for line in lines:
        key = line["shot"]
        start, stop, blocked, clip, shot = rows[key]
        if blocked:
            raise ValueError(f"{key} dành riêng cho tiếng thật.")
        start += .12
        stop -= .18
        if start >= stop or (plans and plans[-1]["until"] > start):
            raise ValueError(f"{key} quá ngắn, trùng hoặc sai thứ tự.")
        take = observation(clip, shot)
        options = line["copy"]
        if any("subline" in o or not o["text"].strip() for o in options):
            raise ValueError("Lời đọc cần text. Muốn giữ im lặng, bỏ cảnh khỏi lines.")
        _, review = choose_copy(options, action=take, claims=direction.get("claims", []),
                                claim_ids=shot.get("claims", []), channel=project["channel"],
                                seconds_available=stop-start, previous=history, question=direction["question"],
                                stage=shot["stage"], hold_terms=holds, spoken=True)
        for row in review["alternatives"]:
            if row["reasons"]:
                continue
            text = row["text"]
            spoken = speak(text, script.get("pronounce", {}))
            check_authored(spoken, holds, key)
            if re.search(r"\b(mình|tôi|tui|em|anh)\s+(?:đã\s+)?(?:dùng|xài|thử|thấy|mua|test|đo)\b", normalize(text)):
                if options[row["index"]].get("experience_confirmed") is not True:
                    row["reasons"].append("Chưa xác nhận trải nghiệm cá nhân.")
            if re.search(r"\d", spoken):
                row["reasons"].append("Cần ghi cách đọc mã hoặc số trong pronounce.")
            if len(spoken) > 140 or re.search(r"[\[\]<>]", spoken):
                row["reasons"].append("Rút ngắn câu hoặc bỏ ký hiệu điều khiển.")
            row.update(spoken=spoken, estimate=round(len(spoken.split()) / 4.5 + .12 * spoken.count(","), 2))
        choices = [r for r in review["alternatives"] if not r["reasons"]]
        if not choices:
            raise ValueError(key + " · " + " ".join(s for r in review["alternatives"] for s in r["reasons"]))
        choices.sort(key=lambda r: (-r["score"], r["index"]))
        history.append(choices[0]["text"])
        plans.append(dict(shot=key, at=start, until=stop, source=review["source"], choices=choices,
                          rejected=[r for r in review["alternatives"] if r["reasons"]]))
    return plans


def fit(plans, work, preset, model, run):
    jobs = [{"preset": preset, "spoken": row["spoken"]} for plan in plans for row in plan["choices"]]
    synthesize(work, jobs, model, run)
    cues, used = [], set()
    index = 0
    for plan in plans:
        selected = None
        for row in plan["choices"]:
            index += 1
            path = work / f"{index:02}.wav"
            with wave.open(str(path), "rb") as audio:
                duration = audio.getnframes() / audio.getframerate()
            row.update(seconds=duration, file=path.name)
            if plan["at"] + duration > plan["until"]:
                row["reasons"].append("Dài hơn cảnh.")
            if normalize(row["spoken"]) in used:
                row["reasons"].append("Lặp lời đã đọc.")
            if not row["reasons"] and selected is None:
                selected = row
        if not selected:
            raise ValueError(f"{plan['shot']} còn {plan['until']-plan['at']:.2f}s. "
                             "Rút ngắn hoặc đổi câu, giữ trọn tiếng thật.")
        plan["selected_index"] = selected["index"]
        used.add(normalize(selected["spoken"]))
        cues.append(dict(start=plan["at"], end=plan["at"]+selected["seconds"], text=selected["text"],
                         file=selected["file"], sha256=checksum(work / selected["file"])))
    return cues


def narrate(args, run, fps):
    timeline = args.timeline.resolve()
    project, script = read_object(timeline), read_object(args.script)
    from finishing import reset_finish
    reset_finish(project)
    direction = read_object(args.script.parent / script["direction"])
    plans = prepare(project, direction, script, fps)
    if args.output is None and args.preset is None:
        print(json.dumps(plans, ensure_ascii=False, indent=2))
        return
    if not args.output or args.preset not in presets(args.model):
        raise ValueError(f"Chọn --code từ {GALLERY} và --output là timeline mới.")
    output = args.output.resolve()
    dest = output.with_name(output.stem + "-voice")
    if (not re.fullmatch(r"timeline-v[0-9]{2,}\.json", output.name) or "raw" in output.parts
            or output.parent != timeline.parent or output.exists() or dest.exists()):
        raise ValueError("Chọn timeline-vNN.json mới bên cạnh timeline gốc, ngoài raw.")
    with TemporaryDirectory(dir=timeline.parent) as temp:
        work = Path(temp) / "audio"
        work.mkdir()
        cues = fit(plans, work, args.preset, args.model, run)
        code = next((k for k, pair in CODES.items() if pair == (args.model, args.preset)), None)
        write_json(work / "review.json", dict(model=model_url(args.model), preset=args.preset, code=code,
                                              lines=plans, cues=cues, timeline_sha256=checksum(timeline)))
        (work / "voice.srt").write_text(serialize(cues), encoding="utf-8")
        project["voiceover"] = [dict(file=f"{dest.name}/{c['file']}", at=c["start"], db=0, text=c["text"],
                                     out=c["end"]-c["start"], source_sha256=c["sha256"],
                                     ai_preset=args.preset, ai_model=args.model, ai_voice_code=code) for c in cues]
        if script.get("hold_terms"):
            project["hold_terms"] = list(dict.fromkeys(project.get("hold_terms", []) + script["hold_terms"]))
        work.rename(dest)
        write_json(output, project)
    print(output)
