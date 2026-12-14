"""Picture-only joins between a held, processed outgoing frame and the live incoming take.

Transition progress uses the incoming shot clock. The last frame of the join is
always fully incoming, including for the staggered and textured mattes.
"""

import math


KINDS = ("dissolve", "wipe_left", "wipe_right", "paper_edge", "split_slide")


def validate_transition(spec, index, fps):
    if index == 0:
        raise ValueError("Cảnh đầu chưa có cảnh trước để chuyển tiếp.")
    if not isinstance(spec, dict) or set(spec) != {"kind", "frames"}:
        raise ValueError("incoming_transition cần đúng hai trường kind và frames.")
    if spec["kind"] not in KINDS:
        raise ValueError("Kiểu chuyển cảnh cần một trong: " + ", ".join(KINDS))
    if type(spec["frames"]) is not int or not 2 <= spec["frames"] <= fps:
        raise ValueError(f"Chuyển cảnh cần từ 2 đến {fps} frame.")
    return spec


def _paper_plane(progress, paper):
    # Calculate the shaped edge only in the narrow band where it can enter a pixel.
    # The three scales of irregularity follow the paper edge, fixed in image space.
    y = "((Y+0.5)/H)"
    edge = (f"ld(0)+0.105*({y}-0.5)+0.055*(abs(mod({y}*9.7+0.13,1)-0.5)-0.25)"
            f"+0.014*(abs(mod({y}*33.1,1)-0.5)-0.25)"
            f"+0.006*(abs(mod({y}*103.7,1)-0.5)-0.25)")
    # d>0 is incoming. A narrow paper lip sits just behind the feathered front.
    detailed = (f"st(1,{edge});st(2,clip(0.5+ld(1)/0.009,0,1));"
                "st(3,B+(A-B)*ld(2));"
                f"ld(3)+({paper}-ld(3))*0.62*max(0,1-abs(ld(1)-0.003)/0.010)")
    return (f"st(0,1.18*({progress})-0.09-(X+0.5)/W);"
            f"if(gt(abs(ld(0)),0.086),if(gt(ld(0),0),A,B),{detailed})")


def blend_join(spec, live, hold, output):
    # Each plane uses its own dimensions, including subsampled chroma.
    frames = spec["frames"]
    progress = f"min(1,N/{frames})"
    kind = spec["kind"]
    if kind == "paper_edge":
        # The engine's SDR yuv420p graph uses BT.709 limited range. Keep the
        # fibre highlight warm and below white. Plane 0 is also valid for gray.
        options = ":".join(f"c{i}_expr='{_paper_plane(progress, paper)}'"
                           for i, paper in enumerate((212, 121, 134)))
    elif kind == "split_slide":
        # Middle panel opens to the left first, then top and bottom to the right.
        expression = (f"st(0,floor(3*(Y+0.5)/H));"
                      f"st(1,clip((({progress})-if(eq(ld(0),1),0,if(eq(ld(0),0),0.11,0.22)))/0.78,0,1));"
                      "st(2,ld(1)*ld(1)*(3-2*ld(1)));"
                      "st(3,if(eq(ld(0),1),1-(X+0.5)/W,(X+0.5)/W));"
                      "if(lte(ld(3),ld(2)),A,B)")
        options = f"all_expr='{expression}'"
    elif kind == "dissolve":
        options = f"all_expr='A*({progress})+B*(1-({progress}))'"
    else:
        position = "(X+0.5)/W" if kind == "wipe_right" else "(W-X-0.5)/W"
        options = f"all_expr='if(lte({position},{progress}),A,B)'"
    # Blend expression N starts at one. Timeline enable n starts at zero.
    return f"{live}{hold}blend={options}:enable='lt(n,{frames - 1})'{output}"


def reference_transition(outgoing, incoming, width, kind, progress):
    """Compose same-size luma planes for independent post-encode checks."""
    if width <= 0 or len(outgoing) != len(incoming) or len(incoming) % width or not 0 <= progress <= 1:
        raise ValueError("Ảnh đối chiếu chuyển cảnh cần cùng kích thước và tiến độ 0–1.")
    if kind not in KINDS:
        raise ValueError("Không có kiểu chuyển cảnh này để đối chiếu.")
    if progress == 1:
        return bytes(incoming)
    if progress == 0:
        return bytes(outgoing)
    if kind == "dissolve":
        return bytes(int(a * progress + b * (1 - progress)) for a, b in zip(incoming, outgoing))
    if kind in ("wipe_left", "wipe_right"):
        reveal = [(x + .5) / width <= progress if kind == "wipe_right" else (width - x - .5) / width <= progress
                  for x in range(width)]
        return bytes(a if reveal[i % width] else b for i, (a, b) in enumerate(zip(incoming, outgoing)))

    height = len(incoming) // width
    result = bytearray(len(incoming))
    for row in range(height):
        y = (row + .5) / height
        if kind == "paper_edge":
            edge = (1.18*progress - .09 + .105*(y-.5)
                    + .055*(abs((y*9.7+.13) % 1-.5)-.25)
                    + .014*(abs(y*33.1 % 1-.5)-.25)
                    + .006*(abs(y*103.7 % 1-.5)-.25))
        else:
            band = math.floor(3*y)
            phase = max(0, min(1, (progress-(.11, 0, .22)[band])/.78))
            edge = phase*phase*(3-2*phase)
        for col in range(width):
            x = (col + .5)/width
            i = row*width + col
            if kind == "split_slide":
                position = 1-x if band == 1 else x
                result[i] = incoming[i] if position <= edge else outgoing[i]
            else:
                distance = edge-x
                alpha = min(1, max(0, .5+distance/.009))
                base = outgoing[i] + (incoming[i]-outgoing[i])*alpha
                rim = .62*max(0, 1-abs(distance-.003)/.010)
                result[i] = int(base + (212-base)*rim)
    return bytes(result)
