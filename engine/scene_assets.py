"""Plan local music beds and small accents from the takes the director actually chose."""
from collections import Counter
from hashlib import sha256
from math import ceil

from caption_art import avoid_boxes, overlap, rectangle
from creative_direction import evidence_text, matches
from cut import aspect_ratio, canvas_size
from footage import intersect, output_focus_box, visible_area
import library
from sound_design import ROLE_DEFAULTS

# Match specific subjects before broad language. Style can also be supplied by
# the agent on an individual beat when the intended mood isn't in the notes.
STYLES = {
    "comedy": ("hài hước", "thú cưng", "ngộ nghĩnh", "meme", "funny", "comedy"),
    "gaming": ("chơi game", "gaming", "gameplay", "tay cầm game"),
    "scifi": ("robot", "viễn tưởng", "sci fi", "trí tuệ nhân tạo", "tự động hóa"),
    "synthwave": ("rgb", "phố đêm", "retro", "neon", "đèn led"),
    "jazz": ("quán cà phê", "cafe", "bữa tối", "jazz", "nhà hàng"),
    "romance": ("hẹn hò", "kỷ niệm", "đám cưới", "lãng mạn"),
    "piano": ("hoài niệm", "hồi tưởng", "tâm sự", "piano", "sâu lắng"),
    "cinematic": ("toàn cảnh núi", "hùng vĩ", "điện ảnh", "flycam", "cinematic"),
    "world": ("du lịch", "chợ đêm", "ẩm thực đường phố", "hành trình", "travel"),
    "acoustic": ("thiên nhiên", "hoàng hôn", "vườn", "dã ngoại", "gia đình", "nấu ăn", "acoustic"),
    "pop": ("thời trang", "skincare", "làm đẹp", "mỹ phẩm", "trang điểm", "phối đồ"),
    "funk": ("lắp ráp", "lắp bàn", "trước sau", "so sánh", "before after", "funk"),
    "upbeat": ("khui hộp", "mở hộp", "bóc hộp", "unbox", "unboxing", "giới thiệu", "sản phẩm mới"),
    "edm": ("thể thao", "chạy bộ", "tốc độ", "nhịp nhanh", "edm"),
    "electronic": ("kết nối", "cài đặt", "ứng dụng", "công nghệ", "giao diện", "bluetooth", "hướng dẫn"),
    "score": ("thử thách", "kịch tính", "điều tra"),
    "lofi": ("bàn làm việc", "đọc sách", "cận cảnh", "giải thích", "làm việc", "chill", "lofi"),
}
DEFAULTS = {"action":"edm", "tutorial":"electronic", "montage":"funk", "vlog":"acoustic",
            "documentary":"ambient", "product":"upbeat", "interview":"lofi"}
TEMPO = {"edm":132, "pop":118, "upbeat":118, "gaming":123, "electronic":110, "funk":112,
         "comedy":115, "cinematic":105, "score":98, "synthwave":106, "world":103, "latin":115}
# The cue is an editorial marker, never a replacement for sound under test.
ACTIONS = [
    (("kết nối thành công", "đã kết nối", "hoàn tất", "lắp xong", "đèn báo xanh", "xác nhận thành công"),
     "ui-confirmation-001", "icon-checkmark", "reveal"),
    (("báo lỗi", "kết nối thất bại", "cảnh báo"), "ui-error-001", "icon-warning", "detail"),
    (("nhấn nút nguồn", "bật nguồn", "bật công tắc"), "ui-toggle-001", "icon-power", "detail"),
    (("bấm chuột", "click", "nhấp chuột"), "ui-click-001", "icon-mouse", "detail"),
    (("chạm nút", "nhấn nút", "bấm nút", "chọn tab", "đổi chế độ", "cài đặt"),
     "ui-click-001", "icon-gear", "detail"),
    (("cuộn trang", "cuộn màn hình"), "ui-scroll-001", "icon-scroll-vertical", "detail"),
    (("mở hộp", "khui hộp", "bóc hộp", "mở nắp hộp", "nhấc nắp"), "ui-open-001", "particle-star-01", "reveal"),
    (("lật giấy", "lật trang", "bóc giấy", "giấy gói"), "foley-paper-01", None, "detail"),
    (("siết ốc", "bắt vít", "lắp ráp"), "ui-pluck-001", "icon-wrench", "detail"),
    (("bật đèn", "đèn sáng", "lên đèn", "đổi màu"), "ui-pluck-001", "particle-star-01", "reveal"),
    (("thêm vào giỏ", "mở giỏ hàng"), "ui-click-001", "icon-shopping-cart", "detail"),
    (("lia nhanh", "vuốt sang", "trước sau", "đổi góc"), "swish-swish-1", None, "transition"),
]


def classify(text):
    for style, words in STYLES.items():
        hits = matches(text, words)
        if hits:
            return style, hits[0]
    return None, None


def select_music(style, seconds, seed, speech, used, tags, motion, *, eligible=None):
    """Rank only documented, fingerprinted tracks. Stable variation within good matches."""
    target = TEMPO.get(style, 88) + (10 if motion >= 16 else -6 if motion < 4 else 0)
    if speech:
        target = min(target, 94)
    scored = []
    for row in library.catalog().values():
        if row["kind"] != "music" or library.state(row) not in ("cc0", "original"):
            continue
        if not row.get("analysis") or row["id"] in used:
            continue
        if eligible is not None and not eligible(row):
            continue
        a = row["analysis"]
        genre = row["genre"]
        score = 8 if style == genre else 4 if style in row["tags"] else 0
        score += 5 * len(tags.intersection(row["tags"]))
        if row["duration"] < seconds:
            score -= 2 if "loop" in row["tags"] else 6
        if a["bpm"]:
            score -= min(abs(a["bpm"] - target) / 30, 2)
        if speech:
            score -= min(2, a["attack"] * 3)
        # A small bounded tie-breaker avoids assigning the same cue to every episode.
        weight = int(sha256((seed + "/" + row["id"]).encode()).hexdigest()[:6], 16) / 0xffffff
        scored.append((score + 1.7 * weight, row["id"], row))
    for _, key, row in sorted(scored, reverse=True):
        if row["path"].is_file() and library.checksum(row["path"]) == row["sha256"]:
            return row
    if eligible is not None:
        raise ValueError("Không có bài phù hợp với số nhịp, độ dài cảnh và giới hạn thời lượng. Rà smart_trim.beats.")
    raise ValueError("Không có nhạc nguyên vẹn phù hợp. Chạy library --check hoặc chọn nhạc trong TikTok.")


def cml_options(style, seconds):
    """Reference metadata only. Do not infer a local licence from a chart match."""
    data = library.cml_data()
    terms = {"jazz":["jazz"], "comedy":["comical","cat meme","cute"], "piano":["piano","strings"],
             "electronic":["techno","hack"], "gaming":["techno","hack"], "synthwave":["midnight","urban"],
             "upbeat":["super sale","good vibes","happy","pop"], "funk":["funk","bass"],
             "world":["travel","holiday","tokyo"], "edm":["sport","dance","party"],
             "pop":["pop","dance"], "cinematic":["strings","action"], "acoustic":["cooking","breezeway"]}
    keywords = terms.get(style, ["zen","instrumental","piano","sunrise"])
    genres = {"lofi":["LO-FI","JAZZ"], "acoustic":["COUNTRY","BLUES"], "piano":["JAZZ","BLUES"],
              "comedy":["POP","REGGAE"], "upbeat":["DANCE_POP","POP"], "romance":["POP","JAZZ"],
              "synthwave":["ELECTRONIC","EDM"], "gaming":["EDM","ELECTRONIC"],
              "funk":["HIP_HOP/RAP","BLUES"], "cinematic":["ROCK"], "world":["REGGAE","COUNTRY"],
              "scifi":["ELECTRONIC"], "latin":["REGGAE","DANCE_POP"], "disco":["DANCE_POP"],
              "ambient":["LO-FI","JAZZ"], "score":["ELECTRONIC","ROCK"]}
    wanted = genres.get(style, [style.upper()])

    def priority(row):
        relevant = [g for g in wanted if g in row.get("genres", [])]
        ranks = row.get("charts", {})
        title = row["title"].casefold()
        word = any(k in title for k in keywords)
        return (min((wanted.index(g) for g in relevant), default=len(wanted)),
                not word, min((ranks.get(g, 101) for g in relevant), default=ranks.get("ALL", 101)))

    found = []
    artists = set()
    for row in sorted(data["entries"], key=priority):
        if row["seconds"] < seconds or row["artist"] in artists:
            continue
        tier, missing, _ = priority(row)
        if tier == len(wanted) and missing:
            continue
        found.append(row)
        artists.add(row["artist"])
        if len(found)==3:
            break
    return {"market":data["market"], "checked":data["observed"], "suggestions":found,
            "note":"Gợi ý theo thể loại và thời lượng. Tra đúng ID, phạm vi và thời lượng cho phép trong TikTok khi đăng."}


def music_plan(edit, scenes, config, seed, tags):
    mode = config.get("music", "auto")
    if mode not in ("auto", "continuous", "scene", "off", "cml"):
        raise ValueError("auto_assets.music nhận auto, continuous, scene, off hoặc cml.")
    if edit.get("music") not in (None, "auto"):
        if mode in ("off","cml"):
            raise ValueError("Bỏ nhạc chỉ định trong brief trước khi dùng off hoặc cml.")
        return []
    if "music" in edit and edit["music"] is None:
        return []
    edit.pop("music", None)
    if mode in ("off", "cml"):
        return []
    sections = []
    previous = None
    for scene in scenes:
        if scene["role"] == "proof":
            continue
        style = scene["style"]
        if (not sections or (mode != "continuous" and style != previous and
                (mode == "scene" or scene["forced"] or scene["at"]-sections[-1][0]["at"] >= 12
                 and scene["length"] >= 6 and scene["reason"] != "profile"))):
            sections.append([])
            previous = style
        sections[-1].append(scene)
    report = []
    for i, members in enumerate(sections):
        start = members[0]["at"]
        end = sections[i+1][0]["at"] if i+1 < len(sections) else scenes[-1]["end"]
        weights = Counter()
        for scene in members:
            weights[scene["style"]] += scene["length"]
        style = members[0]["style"] if members[0]["forced"] else weights.most_common(1)[0][0]
        speech = any(s["role"]=="speech" for s in members) or bool(edit.get("voiceover"))
        motion = sum((s["motion"] or 0)*s["length"] for s in members) / sum(weights.values())
        row = select_music(style, end-start, seed+"/"+members[0]["shot"], speech,
                           {report[-1]["id"]} if report else set(), tags, motion)
        a = row["analysis"]
        offset = min(a["cue_in"], max(0, row["duration"] - (end-start) - .1))
        cue = {"asset":row["id"], "at":start, "in":round(offset, 3)}
        if i+1 < len(sections):
            cue["fade_out"] = min(.32, (end-start)/3)
        if i:
            edit.setdefault("music_changes", []).append(cue)
        else:
            edit["music"] = cue
        report.append({"id":row["id"], "style":style, "genre":row["genre"], "at":start, "end":end,
                       "in":cue["in"], "bpm_estimate":a["bpm"], "license":row["origin"]["license"],
                       "source":row["origin"]["page"], "sha256":row["sha256"]})
        for scene in members:
            scene["music"] = row["id"]
    return report


def blurred_boxes(shot, video, aspect):
    """Map privacy masks from the rotated source to the final edit canvas."""
    ratio = aspect_ratio(aspect)
    crop = visible_area(shot, video, ratio)
    for mask in shot.get("screen_blur", []):
        points = list(mask.get("points", []))
        for pose in mask.get("keyframes", []):
            points.extend(pose["points"])
        if points:
            xs, ys = zip(*points)
            region = min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys)
        else:
            region = [mask[k] for k in ("x","y","w","h")]
        box = output_focus_box(shot.get("fit","crop"), video, crop, intersect(crop, region), ratio)
        if box:
            yield rectangle(box)


def element(shot, cue, duration, aspect, safe_area, captions, layout, video):
    """Search corners of the output-safe region in post-crop coordinates."""
    obstacles = avoid_boxes(shot.get("avoid", []) + shot.get("pointer_avoid", []), cue, duration)
    if shot.get("screen_blur"):
        if video is None:
            return None
        obstacles.extend(blurred_boxes(shot, video, aspect))
    # Leave the middle clear even when the take lacks subject annotations.
    obstacles.append((.245, .23, .755, .78))
    for c, pos in zip(captions, layout, strict=True):
        if c["shot"] == shot["id"] and c["start"] < cue["end"] and c["end"] > cue["start"]:
            if c.get("pointer") or pos.get("warnings"):
                return None
            obstacles.append(pos["bounds"])
    w,h = canvas_size(aspect)
    rw,rh = .095*min(w,h)/w, .095*min(w,h)/h
    l,t,r,b = rectangle(safe_area)
    if r-l < rw+.04 or b-t < rh+.04:
        return None
    for y in (t+.02, b-rh-.02):
        for x in (l+.02, r-rw-.02):
            box = (x-.018,y-.018,x+rw+.018,y+rh+.018)
            if not any(overlap(box, other) for other in obstacles):
                return dict(cue, width=.095, x=round(x/(1-rw),5), y=round(y/(1-rh),5), opacity=.94)


def plan_assets(edit, brief, beats, chosen, layout, profile, aspect, safe, fps, creative, *, metrics, video_for=None):
    value = brief["auto_assets"]
    config = {} if value is True else value
    if not isinstance(config, dict) or set(config)-{"music","style","sfx","graphics","variant"}:
        raise ValueError("auto_assets nhận true, false hoặc music, style, sfx, graphics, variant.")
    if any(type(config.get(k, True)) is not bool for k in ("graphics","sfx")):
        raise ValueError("auto_assets.sfx và graphics nhận true hoặc false.")
    seed = config.get("variant", brief.get("episode") or edit["export_episode"])
    if not isinstance(seed, str) or not seed.strip():
        raise ValueError("auto_assets.variant cần tên có nội dung.")
    pool = {r["genre"] for r in library.catalog().values() if r.get("genre")}
    default, topic = classify(brief.get("question",""))
    default = default or DEFAULTS.get(profile, "lofi")
    if "style" in config and (not isinstance(config["style"],str) or config["style"] not in pool):
        raise ValueError("Chọn style trong " + ", ".join(sorted(pool)))
    scenes, cursor = [], 0
    evidence = []
    for shot, beat, take, measure in zip(edit["shots"], beats, chosen, metrics, strict=True):
        seen = evidence_text(take)
        evidence.append(seen)
        kind, why = classify(seen)
        forced = beat.get("music_style", config.get("style"))
        if forced is not None and (not isinstance(forced, str) or forced not in pool):
            raise ValueError("music_style cần một trong " + ", ".join(sorted(pool)))
        start = cursor/fps
        cursor += round((shot["out"] - shot["in"])*fps)
        role = shot.get("audio_role", ROLE_DEFAULTS.get(shot["role"], shot["role"]))
        scenes.append(dict(shot=shot["id"], at=start, end=cursor/fps, length=cursor/fps-start, role=role,
                           motion=measure.get("motion"),
                           style=forced or kind or default, forced=bool(forced),
                           reason="brief" if forced else why or topic or "profile", music=None))
    if profile in ("interview", "performance") or (creative or {}).get("format") == "sound_test":
        if "music" not in edit and "music" not in config:
            config = {**config, "music":"off"}
    auto = config.get("music","auto")
    tags = brief.get("music_tags", [])
    if not isinstance(tags,list) or any(not isinstance(t,str) for t in tags):
        raise ValueError("music_tags cần danh sách từ khóa.")
    report = {"mode":auto, "scenes":scenes, "beds":music_plan(edit, scenes, config, seed, set(tags))}
    if brief.get("affiliate") or auto == "cml":
        report["cml"] = cml_options(report["beds"][0]["style"] if report["beds"] else default, cursor/fps)
    max_icons = min(6,ceil(cursor/fps/12))
    last_icon, count = -20, 0
    placed = list(edit.get("graphics", []))
    for scene, shot, take, beat, seen in zip(scenes, edit["shots"], chosen, beats, evidence, strict=True):
        if scene["role"] in ("proof","speech") or profile=="performance":
            scene["skip"] = "Giữ nguyên đoạn thử, lời thoại hoặc tiết mục."
            continue
        if not seen:
            scene["skip"] = "Thiếu ghi chú đã duyệt cho đúng đoạn nguồn."
            continue
        if "effects" in shot or shot.get("sound_accent") or shot.get("detail_insert"):
            scene["skip"] = "Ưu tiên điểm nhấn đã dựng."
            continue
        action = next(((hits[0],sfx,icon,purpose) for words,sfx,icon,purpose in ACTIONS
                       if (hits := matches(seen, words))), None)
        if not action or matches(seen, ("chưa", "không thể", "không có", "không bật", "không lên")):
            scene["skip"] = "Không có thao tác đủ rõ để đặt dấu nhấn."
            continue
        clue, sfx, icon, purpose = action
        scene["action"] = clue
        length = scene["length"]
        cues = take.get("caption_intents",beat.get("caption_intents", []))
        anchor = take.get("frame_edit",beat.get("frame_edit")) or next(
            (c["evidence_time"] for c in cues if c.get("evidence_time")), {})
        if anchor and anchor.get("source",shot["source"]) != shot["source"]:
            continue
        at = anchor.get("at", shot["in"] + min(.48, length*.3)) - shot["in"]
        at = round(at*fps)/fps
        if not 0 <= at <= length-.25 or at < shot.get("incoming_transition",{}).get("frames",0)/fps:
            continue
        if config.get("sfx",True) and scene["role"] in ("broll","ambience","product") and not edit.get("voiceover"):
            shot["effects"] = [{"asset":sfx, "purpose":purpose, "at":at, "snap":True,
                                "allow_silent_product":True}]
            scene["requested_sfx"] = sfx
        if (not icon or not config.get("graphics",True) or count>=max_icons or
                scene["at"]+at-last_icon < 5 or length-at<.55 or
                shot["role"]=="screen" and not shot.get("avoid")):
            continue
        cue = dict(asset=icon, shot=shot["id"], start=at, end=min(at+.86,length))
        if any((g.get("shot") == shot["id"] or "shot" not in g and g["start"]<scene["at"]+cue["end"]
                and g["end"]>scene["at"]+at) for g in placed):
            continue
        video = video_for(shot["source"]) if shot.get("screen_blur") and video_for else None
        graphic = element(shot, cue, length, aspect, safe, edit["captions"], layout, video)
        if graphic:
            edit.setdefault("graphics",[]).append(graphic)
            count += 1
            last_icon = scene["at"]+at
            scene["graphic"] = dict(graphic)
    return report
