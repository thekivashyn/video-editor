"""Local, sample-aligned treatment of wind in camera recordings only."""
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from camera_tools import enabled, native


def clean(path, start, length, ffmpeg, scratch=None):
    """Stream bounded audio through the detector. Analysis discards its output."""
    processor = native("wind_filter")
    sink = (tempfile.NamedTemporaryFile(dir=scratch, suffix=".wav", delete=False)
            if scratch is not None else open("/dev/null", "wb"))
    with sink, tempfile.TemporaryFile() as errors:
        if scratch is not None:
            sink.write(bytes(44))
            sink.flush()
        with subprocess.Popen(
            [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-ss", str(start), "-i", path,
             "-t", str(length), "-vn", "-map", "0:a:0", "-ac", "2", "-ar", "48000", "-f", "f32le", "-"],
            stdout=subprocess.PIPE, stderr=errors,
        ) as decoder:
            result = subprocess.run([processor], stdin=decoder.stdout, stdout=sink, stderr=subprocess.PIPE)
            decoder.stdout.close()
            if decoder.wait() or result.returncode:
                errors.seek(0)
                detail = (errors.read()+result.stderr).decode(errors="replace")[-400:]
                raise ValueError(f"Không lọc được tiếng gió ở {path.name}. {detail}")
        stats = json.loads(result.stderr)
        size = stats["samples"]*8
        if stats["samples"] < (length-.04)*48000:
            raise ValueError(f"Thiếu mẫu âm thanh ở {path.name}.")
        if scratch is None:
            return None, stats
        if size > 0xffffffff-36 or sink.tell() != size+44:
            raise ValueError(f"Độ dài WAV không hợp lệ ở {path.name}.")
        # IEEE float WAV, no resampling or quantization between steps.
        sink.seek(0)
        sink.write(struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", size+36, b"WAVE", b"fmt ", 16,
                               3, 2, 48000, 48000*8, 8, 32, b"data", size))
        return Path(sink.name), stats


def prepare(brief, edit, report, sources, profile, ffmpeg):
    default = enabled(brief.get("wind_filter", False), "wind_filter")
    for group in ("shots", "field_audio"):
        for cue, row in zip(edit.get(group, []), report.get(group, []), strict=True):
            explicit = "wind_filter" in cue
            requested = enabled(cue.pop("wind_filter", default), "wind_filter")
            if not requested:
                continue
            role = row["role"]
            if (profile == "performance" or cue.get("mute_source") or row.get("peak_dbfs") is None
                    or not (role == "speech" or (explicit and role == "ambience"))):
                row["wind"] = {"state": "protected"}
                continue
            _, stats = clean(sources[cue["source"]], cue["in"], cue["out"]-cue["in"], ffmpeg)
            apply = stats["active_seconds"] >= .085 and stats["peak"] >= .32
            row["wind"] = {"state": "filtered" if apply else "clean", **stats}
            if apply:
                cue["wind_filter"] = True
