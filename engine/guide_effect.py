"""Animate short registration marks around a detail verified on the final crop."""

import math


def guide_filter(kind, box, start, duration, ratio=9/16):
    if (not isinstance(box, list) or len(box) != 4 or
            any(type(v) not in (int, float) or not math.isfinite(v) for v in box)):
        raise ValueError("Hiệu ứng chỉ chi tiết cần box [x, y, rộng, cao] trên khung sau crop.")
    x, y, w, h = box
    if min(x, y) < 0 or min(w, h) < .025 or x+w > 1.000001 or y+h > 1.000001:
        raise ValueError("Vùng chỉ chi tiết phải nằm trọn trong hình và đủ rộng.")
    if kind not in {"brackets", "span"}:
        raise ValueError("Chọn brackets hoặc span cho đường chú thích.")
    filters = []
    thick = .0028 * min(1, 1 / ratio)
    # Normalize against the final canvas to keep the horizontal and vertical strokes equally thick.
    thin_y = thick * ratio
    def stroke(left, top, width, height, offset):
        enable = f"gte(t,{start+offset:.6f})*lt(t,{start+duration:.6f})"
        for shift, color in ((thick/2, "black@0.55"), (0, "0xffdf99@0.94")):
            filters.append(f"drawbox=x=iw*{left+shift:.6f}:y=ih*{top+shift*ratio:.6f}:"
                           f"w=max(1\\,iw*{width:.6f}):h=max(1\\,ih*{height:.6f}):"
                           f"color={color}:t=fill:enable='{enable}'")
    if kind == "brackets":
        arm = min(.032, w*.20, h*.20/ratio)
        for left in (x, x+w-arm):
            for top in (y, y+h-thin_y):
                stroke(left, top, arm, thin_y, .055)
        for left in (x, x+w-thick):
            for top in (y, y+h-arm*ratio):
                stroke(left, top, thick, arm*ratio, 0)
    else:
        tick = min(.018, h)
        for left in (x, x+w-thick):
            stroke(left, y+h-tick, thick, tick, 0)
        stroke(x, y+h-tick/2, w, thin_y, .067)
    return "," + ",".join(filters)
