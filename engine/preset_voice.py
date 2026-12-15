"""Offline synthesis worker. Run only with the staged VieNeu environment."""
import json
from pathlib import Path
import sys
import wave

import numpy as np
from voice_catalog import KORVA, NAMES, ROOT


def save(audio, sample_rate, path):
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    if not audio.size or not np.isfinite(audio).all() or np.max(np.abs(audio)) < .005:
        raise ValueError("Giọng đọc rỗng hoặc lỗi.")
    # Retain a little room on both ends, including soft final consonants.
    active = np.flatnonzero(np.abs(audio) >= np.max(np.abs(audio)) * .003)
    audio = audio[max(0, active[0] - int(.04 * sample_rate)):active[-1] + 1 + int(.09 * sample_rate)]
    rms = float(np.mean(audio**2))**.5
    gain = min(10**(-19/20) / rms, .79 / float(np.max(np.abs(audio))))
    with path.open("xb") as f, wave.open(f, "wb") as wav:
        wav.setparams((1, 2, sample_rate, 0, "NONE", ""))
        wav.writeframes((audio * gain * 32767).astype("<i2").tobytes())


def reader(model):
    tools = ROOT / "tools"
    if model == "korva":
        from korvatts import TTS
        tts = TTS(assets_dir=tools / model, auto_download=False, device="cpu", num_threads=4)
        return tts.sample_rate, lambda text, name: tts.synthesize(text, voice=KORVA[name], lang="vi", seed=14)[0]
    if model == "supertonic":
        from supertonic import TTS
        tts = TTS(model="supertonic-3", model_dir=tools / model, auto_download=False,
                  intra_op_num_threads=4, inter_op_num_threads=1)
        return tts.sample_rate, lambda text, name: tts.synthesize(
            text, voice_style=tts.get_voice_style(name), lang="vi", total_steps=16)[0]
    from vieneu import Vieneu
    models = tools / ("vieneu-" + model) / "models"
    tts = Vieneu(mode="v3" + model, onnx_dir=str(models), threads=4, backend="onnx", device="cpu")
    options = {"steps": 20, "seed": 14} if model == "nano" else {}
    return tts.sample_rate, lambda text, name: tts.infer(text, voice=name, **options)


def main(folder):
    batch = json.loads((folder / "requests.json").read_text())
    model = batch["model"]
    if model not in NAMES:
        raise ValueError(model)
    rate, infer = reader(model)
    for i, job in enumerate(batch["jobs"]):
        if job["preset"] not in NAMES[model]:
            raise ValueError("Preset không tồn tại trong SDK.")
        save(infer(job["spoken"], job["preset"]), rate, folder / f"{i+1:02}.wav")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
