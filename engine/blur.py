"""Build feathered blur masks in the displayed source frame."""

import math


MASK_FPS = 15


def value(item, name, low, high):
    if type(item) not in (float, int) or not low <= item <= high:
        raise ValueError(f"{name} cần nằm trong khoảng {low:g} đến {high:g}.")
    return item


def screen_points(points, width, height):
    if not isinstance(points, list) or len(points) != 4 or any(
        not isinstance(point, list) or len(point) != 2 for point in points
    ):
        raise ValueError("screen_blur.points cần bốn cặp [x, y] theo thứ tự quanh viền.")
    pixels = [(value(x, "screen_blur.points.x", 0, 1) * width,
               value(y, "screen_blur.points.y", 0, 1) * height) for x, y in points]
    for i in range(4):
        ax, ay = pixels[i - 2]
        bx, by = pixels[i - 1]
        cx, cy = pixels[i]
        if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) <= 0:
            raise ValueError("Bốn góc blur phải tạo tứ giác lồi theo chiều kim đồng hồ.")
    return pixels


def write_mask(path, bounds, poses, feather):
    left, top, width, height = bounds
    ratio = min(1, (180 if len(poses) > 1 else 360) / max(width, height))
    cols, rows = max(2, round(width * ratio)), max(2, round(height * ratio))
    xs = [left + (col + 0.5) * width / cols for col in range(cols)]
    ys = [top + (row + 0.5) * height / rows for row in range(rows)]
    active = 0
    with path.open("wb") as masks:
        masks.write(f"YUV4MPEG2 W{cols} H{rows} F{MASK_FPS}:1 Ip A1:1 Cmono\n".encode())
        for frame in range(math.ceil(poses[-1][0] * MASK_FPS) + 1):
            at = frame / MASK_FPS
            while active + 1 < len(poses) and poses[active + 1][0] <= at:
                active += 1
            start, points = poses[active]
            if active + 1 < len(poses):
                end, following = poses[active + 1]
                weight = (at - start) / (end - start)
                points = [(x + (u - x) * weight, y + (v - y) * weight)
                          for (x, y), (u, v) in zip(points, following)]
            edges = []
            for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
                dx, dy = bx - ax, by - ay
                length = math.hypot(dx, dy)
                edges.append((-dy / length, dx / length, (dy * ax - dx * ay) / length))
            pixels = bytearray()
            for y in ys:
                offsets = [(a, b * y + c) for a, b, c in edges]
                for x in xs:
                    distance = min(a * x + offset for a, offset in offsets)
                    pixels.append(round(255 * min(1, max(0, 1 + distance / feather))))
            masks.write(b"FRAME\n")
            masks.write(pixels)


def blur_filters(regions, input_index, stream, seconds, deep_color, scratch):
    if not isinstance(regions, list):
        raise ValueError("screen_blur cần là danh sách vùng màn hình.")
    if not regions:
        return ""
    rotation = next((entry["rotation"] for entry in stream.get("side_data_list", [])
                     if "rotation" in entry), 0)
    width, height = stream["width"], stream["height"]
    if abs(rotation) % 180 == 90:
        width, height = height, width
    filters = ["setpts=PTS-STARTPTS,"]
    for index, region in enumerate(regions):
        if not isinstance(region, dict):
            raise ValueError("Mỗi vùng screen_blur cần là một đối tượng.")
        label = f"screen-{input_index}-{index}"
        if "points" not in region and not {"x", "y", "w", "h"} <= region.keys():
            raise ValueError("screen_blur cần points hoặc x, y, w, h theo khung nguồn đã xoay.")

        if "points" not in region:
            x = value(region["x"], "screen_blur.x", 0, 0.95)
            y = value(region["y"], "screen_blur.y", 0, 0.95)
            w = value(region["w"], "screen_blur.w", 0.05, 1 - x)
            h = value(region["h"], "screen_blur.h", 0.05, 1 - y)
            if "feather" not in region and "keyframes" not in region:
                sigma = value(region.get("sigma", 27), "screen_blur.sigma", 1, 64)
                filters.append(
                    f"split=2[{label}-base][{label}-crop];"
                    f"[{label}-crop]crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},"
                    f"gblur=sigma={sigma}[{label}-soft];[{label}-base][{label}-soft]"
                    f"overlay=x=main_w*{x}:y=main_h*{y}:format=auto,"
                )
                continue
            points = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]
        else:
            points = region["points"]

        sigma = value(region.get("sigma", 14), "screen_blur.sigma", 1, 64)
        feather = value(region.get("feather", 0.012), "screen_blur.feather", 0.001, 0.10) * min(width, height)
        poses = [(0, screen_points(points, width, height))]
        keys = region.get("keyframes", [])
        if not isinstance(keys, list):
            raise ValueError("screen_blur.keyframes cần là danh sách mốc.")
        for key in keys:
            if not isinstance(key, dict) or not {"at", "points"} <= key.keys():
                raise ValueError("Mỗi mốc blur cần at và points.")
            at = value(key["at"], "screen_blur.keyframes.at", poses[-1][0] + 0.001, seconds)
            poses.append((at, screen_points(key["points"], width, height)))

        xs, ys = zip(*(point for _, outline in poses for point in outline))
        left = 2 * max(0, math.floor((min(xs) - feather) / 2))
        top = 2 * max(0, math.floor((min(ys) - feather) / 2))
        right = 2 * min(width // 2, math.ceil((max(xs) + feather) / 2))
        bottom = 2 * min(height // 2, math.ceil((max(ys) + feather) / 2))
        w, h = right - left, bottom - top
        if w < 2 or h < 2:
            raise ValueError("Vùng blur quá nhỏ.")
        mask = f"{label}.y4m"
        if scratch is not None:
            write_mask(scratch / mask, (left, top, w, h), poses, feather)
        alpha_format = "gray10le" if deep_color else "gray"
        overlay_format = "yuv420p10" if deep_color else "yuv420"
        filters.append(
            f"split=2[{label}-base][{label}-crop];"
            f"[{label}-crop]crop={w}:{h}:{left}:{top},gblur=sigma={sigma}[{label}-soft];"
            f"movie={mask},scale={w}:{h}:in_range=pc:out_range=pc,format={alpha_format}[{label}-alpha];"
            f"[{label}-soft][{label}-alpha]alphamerge[{label}-masked];"
            f"[{label}-base][{label}-masked]overlay={left}:{top}:format={overlay_format},"
        )
    return "".join(filters)
