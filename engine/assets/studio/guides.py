"""Render a transparent 9:16 guide from normalized bounds on the finished frame."""
import argparse
import math
from pathlib import Path
import struct
import zlib

W, H = 1080, 1920


def guide(style, box):
    x, y, width, height = box
    if not (0 <= x < x+width <= 1 and 0 <= y < y+height <= 1):
        raise ValueError("Bounds must be a nonempty rectangle inside the frame")
    left, right, top, bottom = x*W, (x+width)*W, y*H, (y+height)*H
    if style == "span":
        middle = (left+right)/2
        return [(left,top,left,bottom),(right,top,right,bottom),
                (left,(top+bottom)/2,middle-7,(top+bottom)/2),
                (middle+7,(top+bottom)/2,right,(top+bottom)/2)]
    if style == "compare":
        middle = (left+right)/2
        return [(middle,top,middle,bottom),(left,top,right,top),(left,bottom,right,bottom)]
    length = min(28, (right-left)*.15, (bottom-top)*.15)
    segments = []
    for px, dx in ((left,length),(right,-length)):
        for py,dy in ((top,length),(bottom,-length)):
            segments.extend([(px,py,px+dx,py),(px,py,px,py+dy)])
    return segments


def draw_line(mask, segment, radius):
    x0,y0,x1,y1 = segment
    dx,dy = x1-x0,y1-y0
    squared = dx*dx+dy*dy
    for y in range(max(0,math.floor(min(y0,y1)-radius-1)),min(H,math.ceil(max(y0,y1)+radius+1))):
        for x in range(max(0,math.floor(min(x0,x1)-radius-1)),min(W,math.ceil(max(x0,x1)+radius+1))):
            ratio = min(1,max(0,((x+.5-x0)*dx+(y+.5-y0)*dy)/squared)) if squared else 0
            distance = math.hypot(x+.5-x0-ratio*dx,y+.5-y0-ratio*dy)
            coverage = min(1,max(0,radius+.5-distance))
            if coverage:
                idx = (x+y*W)*4
                mask[idx]=max(mask.get(idx,0),coverage)


def render(style, bounds, output):
    pixels=bytearray(W*H*4)
    stroke, edge = {}, {}
    for segment in guide(style,bounds):
        draw_line(edge,segment,2.8)
        draw_line(stroke,segment,1.35)
    for idx, outer in edge.items():
        fill=stroke.get(idx,0)
        outline=(1-fill)*outer*.72
        alpha=fill+outline
        for channel,(light,dark) in enumerate(zip((253,225,169),(34,30,25))):
            pixels[idx+channel]=round((light*fill+dark*outline)/alpha)
        pixels[idx+3]=round(255*alpha)
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data))
    scanlines=b"".join(b"\x00"+pixels[y*W*4:(y+1)*W*4] for y in range(H))
    with output.open("xb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",W,H,8,6,0,0,0))
                     +chunk(b"IDAT",zlib.compress(scanlines,9))+chunk(b"IEND",b""))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("style",choices=["span","compare","focus"])
    parser.add_argument("output",type=Path)
    parser.add_argument("--box",nargs=4,type=float,required=True,metavar=("X","Y","W","H"))
    args=parser.parse_args()
    render(args.style,args.box,args.output)
