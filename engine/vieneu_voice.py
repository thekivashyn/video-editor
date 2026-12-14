"""Synthesize Vietnamese locally with a reference voice and the staged VieNeu model."""

import argparse
from pathlib import Path
import wave

import numpy as np
from vieneu import Vieneu


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path)
    parser.add_argument("reference", type=Path, help="Mono WAV in PCM 16 bit")
    parser.add_argument("output", type=Path)
    parser.add_argument("--start", type=float, default=0)
    args = parser.parse_args()
    text = args.script.read_text(encoding="utf-8-sig").strip()
    if not text:
        parser.error("File lời đọc đang rỗng.")
    with wave.open(str(args.reference), "rb") as source:
        if source.getnchannels() != 1 or source.getsampwidth() != 2:
            parser.error("Mẫu giọng cần WAV mono PCM 16 bit.")
        rate = source.getframerate()
        start = round(args.start * rate)
        if not 0 <= start < source.getnframes():
            parser.error("Mốc vào mẫu giọng nằm ngoài file.")
        source.setpos(start)
        pcm = source.readframes(round(7.8 * rate))
    reference = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    if len(reference) < 3 * rate or float(np.max(np.abs(reference))) < 0.005:
        parser.error("Mẫu giọng cần ít nhất 3 giây có tiếng nói.")

    models = Path(__file__).resolve().parent / "tools" / "vieneu-nano" / "models"
    tts = Vieneu(mode="v3nano", onnx_dir=str(models), threads=4)
    speaker, style = tts.engine.prepare_reference(reference, sr=rate, denoise=False)
    audio = tts.infer(text, voice={"speaker_emb": speaker, "style": style}, steps=20, seed=14)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if not np.isfinite(audio).all() or peak < 0.005:
        raise ValueError("VieNeu không tạo được tiếng đọc.")
    with args.output.open("xb") as file:
        with wave.open(file, "wb") as writer:
            writer.setparams((1, 2, tts.sample_rate, 0, "NONE", ""))
            writer.writeframes((audio * (0.86 * 32767 / peak)).astype("<i2").tobytes())


if __name__ == "__main__":
    main()
