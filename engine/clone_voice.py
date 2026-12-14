#!/usr/bin/env python3
"""Apply a local OpenVoice V2 voice reference to a mono Vietnamese narration WAV."""

import argparse
from math import gcd, isfinite
from pathlib import Path
import wave

import numpy as np
import onnxruntime as ort
from scipy.io import wavfile
from scipy.signal import resample_poly


MODEL_DIR = Path(__file__).resolve().parent / "tools" / "openvoice-int8"
RATE = 22050
FFT = 1024
HOP = 256


def read_audio(path, start=0, duration=None):
    rate, data = wavfile.read(path)
    if data.dtype != np.int16:
        raise ValueError(f"Dùng WAV PCM 16 bit cho {path.name}.")
    begin = round(start * rate)
    end = None if duration is None else begin + round(duration * rate)
    audio = data[begin:end].astype(np.float32) / 32768
    if audio.ndim == 2:
        audio = audio.mean(axis=1)
    if audio.size < rate // 2 or not np.any(np.abs(audio) > 0.005):
        raise ValueError(f"Âm thanh quá ngắn hoặc quá nhỏ trong {path.name}.")
    if rate != RATE:
        ratio = gcd(rate, RATE)
        audio = resample_poly(audio, RATE // ratio, rate // ratio)
    return audio


def spectrogram(audio):
    # OpenVoice V2 uses a periodic Hann window and reflect padding around its STFT.
    pad = (FFT - HOP) // 2
    padded = np.pad(audio, pad, mode="reflect")
    frames = np.lib.stride_tricks.sliding_window_view(padded, FFT)[::HOP]
    window = np.hanning(FFT + 1)[:-1]
    spectrum = np.fft.rfft(frames * window, axis=-1)
    return np.sqrt(np.square(np.abs(spectrum)) + 1e-6).astype(np.float32)


def convert(source, reference):
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.inter_op_num_threads = 1
    provider = ["CPUExecutionProvider"]
    encoder = ort.InferenceSession(str(MODEL_DIR / "ref_encoder.onnx"), options, providers=provider)
    converter = ort.InferenceSession(str(MODEL_DIR / "converter.onnx"), options, providers=provider)

    source_spec = spectrogram(source)
    reference_spec = spectrogram(reference)
    source_voice = encoder.run(None, {"spec": source_spec[None]})[0]
    target_voice = encoder.run(None, {"spec": reference_spec[None]})[0]
    noise = np.random.default_rng(0).standard_normal((1, 192, len(source_spec)), dtype=np.float32)
    audio = converter.run(None, {
        "spec": np.ascontiguousarray(source_spec.T[None]),
        "noise": noise,
        "src_se": source_voice[..., None],
        "tgt_se": target_voice[..., None],
    })[0].reshape(-1)
    peak = np.max(np.abs(audio))
    if not np.isfinite(peak) or peak < 0.005:
        raise ValueError("Model trả về audio rỗng hoặc không hợp lệ.")
    return audio * (0.85 / peak)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Bản đọc WAV tiếng Việt")
    parser.add_argument("reference", type=Path, help="File WAV dùng làm mẫu giọng")
    parser.add_argument("output", type=Path)
    parser.add_argument("--ref-start", type=float, default=0)
    parser.add_argument("--ref-duration", type=float, default=8)
    args = parser.parse_args()
    if not isfinite(args.ref_start) or args.ref_start < 0 or not 0.5 <= args.ref_duration <= 30:
        parser.error("Mốc bắt đầu phải từ 0, thời lượng mẫu từ 0,5 đến 30 giây.")
    if args.output.suffix.lower() != ".wav" or args.output.exists():
        parser.error("Chọn đường dẫn WAV mới.")
    output = convert(
        read_audio(args.source),
        read_audio(args.reference, args.ref_start, args.ref_duration),
    )
    with args.output.open("xb") as file:
        with wave.open(file, "wb") as writer:
            writer.setparams((1, 2, RATE, 0, "NONE", ""))
            writer.writeframes((output * 32767).astype("<i2").tobytes())
    print(args.output)


if __name__ == "__main__":
    main()
