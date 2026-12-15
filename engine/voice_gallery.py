"""Build a portable, offline player from verified local audition packs."""
from array import array
from base64 import b64encode
import json
import math
from pathlib import Path
import tempfile
import wave

from cut import read_object
from narration import presets
from voice_catalog import CODES, GALLERY, LAB, MODELS, model_url


def clip(path, ffmpeg, run):
    with wave.open(str(path), "rb") as f:
        if f.getnchannels() != 1 or f.getsampwidth() != 2:
            raise ValueError(f"Rà định dạng WAV của {path}.")
        rate = f.getframerate()
        samples = array("h", f.readframes(f.getnframes()))
    if len(samples) < rate * .5 or max(map(abs, samples)) < 200:
        raise ValueError(f"Mẫu quá ngắn hoặc thiếu tiếng ở {path}.")
    bars = []
    for i in range(64):
        chunk = samples[i*len(samples)//64:(i+1)*len(samples)//64]
        bars.append(math.sqrt(sum(x*x for x in chunk) / len(chunk)))
    peak = max(bars)
    encoded = run([ffmpeg, "-v", "error", "-i", path, "-c:a", "libmp3lame", "-b:a", "128k",
                   "-map_metadata", "-1", "-f", "mp3", "pipe:1"], capture=True, binary=True)
    return {"seconds": round(len(samples) / rate, 2), "rate": rate,
            "wave": [round(100 * x / peak) for x in bars],
            "audio": "data:audio/mpeg;base64," + b64encode(encoded).decode("ascii")}


def sample_pack(model, test):
    stem = model if test == 0 else ("ma-may" if model == "nano" else model + "-ma-may")
    folder = LAB / (stem + "-v01")
    data = read_object(folder / "requests.json")
    if data["model"] != model:
        raise ValueError(f"Rà model của {stem}.")
    return {job["preset"]: (job["spoken"], folder / f"{i:02}.wav")
            for i, job in enumerate(data["jobs"], 1)}


def build(ffmpeg, run):
    packs = {key: [sample_pack(key, k) for k in (0, 1)] for key in MODELS}
    data = {key: presets(key) for key in MODELS}
    rows = []
    for code, (key, name) in CODES.items():
        desc = data[key][name].split(" · ")
        samples = []
        for pack in packs[key]:
            spoken, path = pack[name]
            samples.append(dict(clip(path, ffmpeg, run), text=spoken))
        rows.append(dict(code=code, name=name, model=MODELS[key][1],
                         region=desc[1] if len(desc) == 3 else "",
                         style=desc[-1] if len(desc) == 2 else desc[-1].removeprefix("Phong cách ").removeprefix("Giọng đọc ").capitalize(),
                         source=model_url(key), samples=samples))
    template = Path(__file__).with_name("voice_gallery.html").read_text()
    page = template.replace("__CATALOG__", json.dumps(rows, ensure_ascii=False).replace("<", r"\u003c"))
    with tempfile.TemporaryDirectory(dir=LAB) as tmp:
        out = Path(tmp) / "index.html"
        out.write_text(page, encoding="utf-8")
        out.replace(GALLERY)
    print(GALLERY)
