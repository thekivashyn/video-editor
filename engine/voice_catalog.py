"""Stable public codes. Keep existing choices valid across SDK updates and reorderings."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LAB = ROOT.parent / "tiktok/tri-lowtech/edits/voice-lab"
GALLERY = LAB / "index.html"
MODELS = {
    "nano": ("A", "VieNeu Nano", "pnnbao-ump/VieNeu-TTS-v3-Nano"),
    "turbo": ("B", "VieNeu Turbo", "pnnbao-ump/VieNeu-TTS-v3-Turbo"),
    "korva": ("C", "KorvaTTS", "dogenthq/KorvaTTS"),
    "supertonic": ("D", "Supertonic 3", "Supertone/supertonic-3"),
}
KORVA = {"Gia Bảo": "gia_bao", "Hoàng Nam": "hoang_nam", "Hữu Đạt": "huu_dat",
         "Quang Huy": "quang_huy", "Thanh Phong": "thanh_phong"}
NAMES = {
    "nano": ("Adam", "Đức Trí", "Hữu Quân", "Anh Khôi", "Minh Quân", "Mạnh Dũng"),
    "turbo": ("Adam bựa", "Thiện Minh", "Hải Đăng", "Thiền Tâm Đức", "Quang Sơn",
              "Minh Đức", "Phạm Tuyên", "Thái Sơn", "Xuân Vĩnh", "Thanh Bình",
              "Minh Triết", "Đức Trí", "Adam", "Quốc Tuấn"),
    "korva": tuple(KORVA),
    "supertonic": ("M1", "M2", "M3", "M4", "M5"),
}
CODES = {f"{MODELS[key][0]}{i:02}": (key, name)
         for key, names in NAMES.items() for i, name in enumerate(names, 1)}


def model_url(model):
    return "https://huggingface.co/" + MODELS[model][2]


def selection(code):
    pair = CODES.get(code.strip().upper())
    if not pair:
        raise ValueError(f"Mã giọng không hợp lệ. Xem {GALLERY}")
    return pair

