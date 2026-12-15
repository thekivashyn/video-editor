"""Bind a buyer question to reviewed intervals, from candidate search to decoded MP4."""
import math
from pathlib import Path
import statistics

from cut import seconds


class ProductTest:
    """Checks refer to camera seconds, never shot indices or untrimmed descriptions."""

    def __init__(self, config, fps=30):
        if not isinstance(config, dict) or set(config) - {"checks", "answer_by", "match_gain", "payoff", "payoff_by"}:
            raise ValueError("product_test cần checks và có thể thêm answer_by, match_gain, payoff, payoff_by.")
        self.fps = fps
        self.checks = config.get("checks")
        if not isinstance(self.checks, list) or not self.checks:
            raise ValueError("product_test cần ít nhất một khoảng hình hoặc tiếng đã xem.")
        self.deadline = config.get("answer_by")
        if "answer_by" in config:
            seconds(self.deadline, "product_test.answer_by", math.inf)
        self.match_gain = config.get("match_gain", False)
        if type(self.match_gain) is not bool:
            raise ValueError("match_gain nhận true hoặc false.")
        for i, check in enumerate(self.checks):
            if (not isinstance(check, dict) or set(check) - {"label", "source", "in", "out", "sound", "background"}
                    or any(not isinstance(check.get(k), str) or not check[k].strip() for k in ("label", "source"))
                    or type(check.get("sound", False)) is not bool):
                raise ValueError("Mỗi check cần label, source, in, out và có thể thêm sound dạng true/false.")
            if "background" in check and (not check.get("sound") or
                    not isinstance(check["background"], str) or not check["background"].strip()):
                raise ValueError("background ghi kết quả nghe trọn cảnh có sound.")
            a, b = [seconds(check.get(k), f"product_test.{k}", math.inf) for k in ("in", "out")]
            if b-a < (.8 if check.get("sound") else 1/fps) - 1e-8:
                raise ValueError(f"{check['label']} cần tối thiểu một frame hình hoặc 0,8 giây cho đối chiếu tiếng.")
            for other in self.checks[:i]:
                if other["label"].strip().casefold() == check["label"].strip().casefold():
                    raise ValueError("Đặt tên riêng cho từng phép thử.")
                if check["source"] == other["source"] and a < other["out"] and b > other["in"]:
                    raise ValueError("Hai phép thử không được tính hai lần cùng một khoảng raw.")
        if self.match_gain and sum(bool(c.get("sound")) for c in self.checks) < 2:
            raise ValueError("match_gain cần ít nhất hai đoạn sound đã nghe.")
        # A setup shot can be evidence without resolving the opening question.
        self.payoff = config.get("payoff")
        self.payoff_by = config.get("payoff_by")
        if "payoff" in config or "payoff_by" in config:
            if self.payoff not in [c["label"] for c in self.checks]:
                raise ValueError("payoff cần đúng label của khoảng cho thấy kết quả trong checks.")
            if "payoff_by" in config:
                seconds(self.payoff_by, "product_test.payoff_by", math.inf)

    def covers(self, take, check):
        if take.get("reviewed") is not True or take["source"] != check["source"]:
            return False
        # Use the shorter of the actual recording and the rounded export.
        length = take["out"]-take["in"]
        end = take["in"] + min(length, round(length*self.fps)/self.fps)
        return take["in"] <= check["in"]+1e-7 and end >= check["out"]-1e-7

    def sound(self, take):
        return any(c.get("sound") and self.covers(take, c) for c in self.checks)

    def assess(self, takes):
        cursor = 0
        matches = {}
        for i, take in enumerate(takes):
            for c in self.checks:
                if c["label"] not in matches and self.covers(take, c):
                    offset = cursor/self.fps - take["in"]
                    matches[c["label"]] = {**c, "index": i, "start": c["in"]+offset, "end": c["out"]+offset}
            cursor += round((take["out"]-take["in"])*self.fps)
        ordered = sorted(matches.values(), key=lambda row: row["start"])
        first = ordered[0]["start"] if ordered else None
        issues = [f"Thiếu {c['label']} · {c['source']} {c['in']:g}–{c['out']:g}s sau khi cắt."
                  for c in self.checks if c["label"] not in matches]
        if first is not None and self.deadline is not None and first > self.deadline + 1e-7:
            issues.append(f"Phép thử đầu ở {first:.2f}s, muộn hơn mốc {self.deadline:g}s trong brief.")
        result = {"checks": ordered, "first": first, "issues": issues}
        if self.payoff:
            end = matches[self.payoff]["end"] if self.payoff in matches else None
            result.update(payoff=self.payoff, payoff_end=end, payoff_by=self.payoff_by)
            if end is not None and self.payoff_by is not None and end > self.payoff_by + 1e-7:
                issues.append(f"Kết quả «{self.payoff}» kết thúc ở {end:.2f}s, sau mốc {self.payoff_by:g}s.")
        return result

    def rank(self, takes):
        row = self.assess(takes)
        return len(row["issues"]), len(self.checks)-len(row["checks"])

    def finish(self, takes, edit, sound, sources):
        from library import checksum
        hashes = {}
        plan = self.assess(takes)
        if plan["issues"]:
            raise ValueError(" ".join(plan["issues"]))
        plan["answer_by"] = self.deadline
        indices = set()
        for c in plan["checks"]:
            i = c["index"]
            shot, row = edit["shots"][i], sound["shots"][i]
            c["shot"] = shot["id"]
            # No labelled test may be hidden by the cut itself.
            lead = max(shot.get("fade_in", 0), shot.get("incoming_transition", {}).get("frames", 0)/self.fps)
            tail = shot.get("fade_out", 0)
            if c.get("sound"):
                if row["role"] != "proof" or shot.get("wind_filter") or shot.get("mute_source"):
                    raise ValueError(f"{c['label']} cần giữ tiếng camera gốc.")
                path = sources[shot["source"]]
                if path not in hashes:
                    hashes[path] = checksum(path)
                shot["protect_audio"] = True
                shot.setdefault("test_audio", []).append({
                    "label": c["label"], "source": path.name, "sha256": hashes[path],
                    "in": shot["in"], "out": shot["out"], "at": row["in"],
                    "background": c.get("background")
                })
                indices.add(i)
                lead = max(lead, shot["source_fade_in"])
                tail = max(tail, shot["source_fade_out"])
            if c["start"] < row["in"]+lead-1e-6 or c["end"] > row["out"]-tail+1e-6:
                raise ValueError(f"{c['label']} vướng chuyển cảnh hoặc fade. Chừa thêm đầu và đuôi cho cảnh.")
        if self.match_gain:
            # Preserve recorded level differences. Independent normalization
            # would turn a quieter tap into an artificially loud one.
            gain = min(sound["shots"][i]["source_db"] for i in indices)
            for i in indices:
                row = sound["shots"][i]
                row["independent_db"] = row["source_db"]
                edit["shots"][i]["source_db"] = row["source_db"] = gain
            plan["source_db"] = gain
        for c in plan["checks"]:
            if c.get("sound"):
                c["expected_db"] = round(edit["shots"][c["index"]]["source_db"] + edit.get("master_db", 0), 3)
        return plan


def screen_test(plan, clips, spans, mix, folder, ffmpeg, note, findings, human):
    """Check just the requested intervals, including measured relative level after AAC."""
    from screening import AUDIO_RATE, audio_evidence, audio_samples
    result = {**plan, "checks": []}
    for original in plan["checks"]:
        c = original.copy()
        result["checks"].append(c)
        i = c["index"]
        shot, clip = spans[i], clips[i]
        a, b = c["start"], c["end"]
        offset = shot["start"] - shot["source_in"]
        if (c["shot"] != shot["shot"] or Path(shot["file"]).name != Path(c["source"]).name
                or abs(a-c["in"]-offset) > 1e-5 or abs(b-c["out"]-offset) > 1e-5
                or a < shot["start"]-1e-6 or b > shot["end"]+1e-6):
            raise ValueError("Đã thay mốc raw của phép thử. Chạy lại direct.")
        if not c.get("sound"):
            continue
        if c.get("background") != "clear":
            detail = c.get("background") or "Chưa xác nhận âm thanh lọt vào mic."
            note(human, "test_background", a, b, f"{c['label']} · {detail}")
        if not mix:
            note(findings, "missing_test_audio", a, b, f"{c['label']} thiếu tiếng trong MP4.")
            continue
        if (clip.get("wind_filter") or clip.get("mute_source") or clip.get("source_mute_ranges")
                or ("source_db" in plan and clip.get("source_db") != plan["source_db"])):
            note(findings, "test_mix_changed", a, b, f"{c['label']} đã đổi gain, lọc hoặc tắt tiếng gốc.")
        raw = audio_samples((folder/clip["file"]).resolve(), c["in"], b-a, ffmpeg)
        out = mix[round(a*AUDIO_RATE):round(b*AUDIO_RATE)]
        windows = audio_evidence(out, raw, None)
        c["windows"] = windows
        score = statistics.median(w["source_match"] for w in windows) if windows else 0
        c["source_match"] = round(score, 3)
        if len(windows) < 2 or score < .75 or abs(len(raw)-len(out)) > AUDIO_RATE*.04:
            note(human, "test_listen", a, b, f"Nghe lại {c['label']}. Chưa đủ tín hiệu trùng nguồn để so mức tiếng.")
            continue
        size = min(len(raw), len(out))
        def power(x):
            return sum(v*v for v in x[:size])
        c["measured_db"] = round(10*math.log10(max(1, power(out))/max(1, power(raw))), 2)
        if abs(c["measured_db"] - c["expected_db"]) > 1.5:
            note(human, "test_level", a, b, f"{c['label']} lệch mức tiếng dự kiến hơn 1,5 dB. Nghe lại đoạn thử.")
    if "source_db" in plan:
        rows = [c for c in result["checks"] if c.get("sound")]
        if all("measured_db" in c for c in rows):
            gains = [c["measured_db"] for c in rows]
            result["gain_spread_db"] = round(max(gains)-min(gains), 2)
            if result["gain_spread_db"] > 1:
                note(human, "test_balance", rows[0]["start"], rows[-1]["end"],
                     "Độ chênh giữa các bản thu thay đổi hơn 1 dB trên MP4. So lại cùng mức âm lượng.")
    return result
