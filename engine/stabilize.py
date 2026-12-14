"""Plan a bounded, constant-crop correction for one shot at its delivery FPS."""
from functools import lru_cache
import math
import subprocess
from tempfile import TemporaryFile

from camera_tools import native
from cut import canvas_size


@lru_cache(maxsize=64)
def measure(path, stamp, start, count, geometry, w, h, fps, ffmpeg):
    # Mirror the actual, autorotated FFmpeg input and its cut clock. Stream
    # the proxy so even a long shot never lives in memory as raw video.
    exe = native("motion_estimate")
    chain = ",".join(["setpts=PTS-STARTPTS", f"fps={fps}:start_time=0", *geometry, "format=gray"])
    with TemporaryFile() as errors, subprocess.Popen(
        [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-ss", str(start), "-threads", "2", "-i", path,
         "-an", "-map", "0:v:0", "-filter_threads", "1", "-vf", chain, "-frames:v", str(count),
         "-pix_fmt", "gray", "-c:v", "rawvideo", "-threads:v", "1", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE, stderr=errors
    ) as decoder:
        result = subprocess.run([exe, str(w), str(h)], stdin=decoder.stdout, capture_output=True, text=True)
        decoder.stdout.close()
        if decoder.wait() or result.returncode:
            errors.seek(0)
            raise ValueError(f"Không đo được rung của {path.name}. " + errors.read().decode(errors="replace")[-350:])
    return tuple(tuple(map(float, line.split())) for line in result.stdout.splitlines())


def probe_motion(path, shot, aspect, fps, ffmpeg):
    from edit import frame_geometry
    w,h = canvas_size(aspect, 5)
    count = round((shot["out"]-shot["in"])*fps)
    stat = path.stat()
    rows = measure(path, (stat.st_mtime_ns,stat.st_size), shot["in"], count, frame_geometry(shot,w,h),w,h,fps,ffmpeg)
    return rows, w, h, count


def _residual(series, sigma):
    """Local linear fit preserves a constant pan, including both ends of the take."""
    radius = math.ceil(2.75*sigma)
    weights = [math.exp(-.5*(k/sigma)**2) for k in range(radius+1)]
    result = []
    for i, centre in enumerate(series):
        a = b = c = d = e = 0.
        for k in range(max(-i, -radius), min(len(series)-i, radius+1)):
            weight = weights[abs(k)]
            a += weight
            b += k*weight
            c += k*k*weight
            d += series[i+k]*weight
            e += k*series[i+k]*weight
        result.append(centre-(c*d-b*e)/max(1e-9, a*c-b*b))
    return result


def _limit(signal, bounds, fps):
    # Redistribute excursions over neighbouring frames rather than snapping
    # against a hard crop stop during a footstep.
    for _ in range(4):
        excess = [v-max(-m, min(m, v)) for v,m in zip(signal,bounds)]
        if max(map(abs, excess)) < .00001:
            break
        residual = _residual(excess, fps*.083)
        signal = [v-e+r for v,e,r in zip(signal,excess,residual)]
    return [max(-m, min(m, v)) for v,m in zip(signal,bounds)]


def plan(rows, w, h, count, fps, focus=None):
    """Return inverse motion in normalized image units and radians."""
    report = {"frames":count}
    def skip(reason):
        return None, {**report, "state":reason}
    if count < 10 or len(rows) < count-2:
        return skip("insufficient_frames")
    if any(hits < 6 or hits < .32*total for _,_,_,hits,total,_ in rows):
        return skip("unreliable_motion")
    if max(math.hypot(x/w, y/h) for x,y,*_ in rows) > .032:
        return skip("fast_pan")
    jitter = sorted(math.hypot((b[0]-a[0])/w, (b[1]-a[1])/h, .5*(b[2]-a[2]))
                    for a,b in zip(rows,rows[1:]))
    report["shake_p80"] = round(jitter[int(len(jitter)*.8)], 7)
    if report["shake_p80"] < .00108:
        return skip("steady")
    crop_limit = .066
    if focus:
        x,y,fw,fh = focus
        # Leave the marked subject in-frame even at the most displaced edge.
        crop_limit = min(crop_limit, min(x,y,1-x-fw,1-y-fh)*.98)
    if crop_limit < .015:
        return skip("edge_subject")

    x = y = theta = 0.
    trajectory = [(0.,0.,0.)]
    for u,v,r,*_ in rows[:count-1]:
        theta += r
        x += math.cos(theta)*u + math.sin(theta)*v
        y += math.cos(theta)*v - math.sin(theta)*u
        trajectory.append((x,y,theta))
    if len(trajectory)<count:
        trajectory.append(trajectory[-1])
    dx,dy,angles = (_residual(axis, fps*.17) for axis in zip(*trajectory))
    offsets = [(.94*(math.cos(t)*a-math.sin(t)*b)/w,.94*(math.sin(t)*a+math.cos(t)*b)/h)
               for a,b,(_,_,t) in zip(dx,dy,trajectory)]
    turns = _limit([.84*r for r in angles], [min(.018, .32*crop_limit*min(w/h,h/w))]*count, fps)
    pad = .0022
    demand = [2*max(abs(a)+abs(r)*h/(2*w), abs(b)+abs(r)*w/(2*h)) for (a,b),r in zip(offsets,turns)]
    crop = min(crop_limit, max(demand)+2*pad)
    if crop < .011:
        return skip("minor_motion")
    horizontal = _limit([x for x,_ in offsets], [(crop-abs(a)*h/w)/2-pad for a in turns], fps)
    vertical = _limit([y for _,y in offsets], [(crop-abs(a)*w/h)/2-pad for a in turns], fps)
    path = [[round(x,7),round(y,7),round(r,7)] for x,y,r in zip(horizontal,vertical,turns)]
    return ({"crop":round(crop,7), "path":path},
            {**report,"state":"stabilized","zoom":round(1/(1-crop),4),
             "max_roll_deg":round(math.degrees(max(map(abs, turns))),3)})


def _lookup(values):
    # FFmpeg perspective numbers the first input frame 1. A balanced tree
    # keeps expression depth logarithmic even for a long continuous take.
    def build(a,b):
        if b-a==1:
            return f"{values[a]:.7f}"
        mid=(a+b)//2
        return f"if(lte(on,{mid}),{build(a,mid)},{build(mid,b)})"
    return build(0,len(values))


def validate(clip, source, aspect, fps, frames):
    fix = clip.get("stabilization")
    if (not isinstance(fix, dict) or fix.get("source") != source.name or fix.get("aspect") != aspect
            or fix.get("fps") != fps or fix.get("source_in") != clip.get("in")
            or not isinstance(fix.get("path"), list) or len(fix["path"]) != frames):
        raise ValueError("Đã đổi nguồn, thời gian hoặc khung hình. Chạy lại direct để đo rung.")
    for item in fix["path"]:
        if not isinstance(item, list) or len(item) != 3 or not all(
            type(x) in (int,float) and math.isfinite(x) and abs(x) <= .05 for x in item
        ):
            raise ValueError("Điểm bù rung không hợp lệ.")


def transform(clip, w, h, frame=None):
    fix = clip.get("stabilization")
    if fix is None:
        return ""
    from cut import seconds
    crop = seconds(fix.get("crop"),"stabilization.crop",.066)
    path = fix["path"]
    if frame is not None:
        path=[path[min(len(path)-1,frame)]]
    corners=[[] for _ in range(8)]
    for x,y,r in path:
        c,s=(1-crop)*math.cos(r),(1-crop)*math.sin(r)
        for i,(u,v) in enumerate(((-.5,-.5),(.5,-.5),(-.5,.5),(.5,.5))):
            a,b=.5+x+c*u-s*v*h/w,.5+y+c*v+s*u*w/h
            if not (.0005<=a<=.9995 and .0005<=b<=.9995):
                raise ValueError("Điểm bù rung vượt mép khung hình.")
            corners[i*2].append(a*w)
            corners[i*2+1].append(b*h)
    args = ":".join(f"{'xy'[i%2]}{i//2}='{_lookup(series)}'" for i,series in enumerate(corners))
    return "perspective="+args+":sense=source:eval=frame:interpolation=cubic"


def prepare(settings, shots, report, sources, profile, captions, aspect, fps, ffmpeg):
    from camera_tools import enabled
    from concurrent.futures import ThreadPoolExecutor
    default = enabled(settings.get("stabilize",False), "stabilize")
    if not default and not any("stabilize" in shot for shot in shots):
        return
    pointers = {cue["shot"] for cue in captions if "pointer" in cue}
    def analyze(item):
        shot, row = item
        if not enabled(shot.pop("stabilize",default), "stabilize"):
            return
        if (profile=="performance" or shot["role"] not in ("broll","ambience","dialogue")
            or shot.get("fit","crop")!="crop" or shot["id"] in pointers
            or any(k in shot for k in ("detail_insert","screen_blur","sound_accent","visual_effect"))
            or shot.get("audio_role")=="proof"):
            row["stabilization"]={"state":"protected"}
            return
        source=sources[shot["source"]]
        rows,w,h,count = probe_motion(source,shot,aspect,fps,ffmpeg)
        focus = row["ranked_candidates"][0]["take"].get("output_focus_box")
        data, summary = plan(rows,w,h,count,fps,focus)
        row["stabilization"]=summary
        if data:
            shot["stabilization"]={**data, "fps":fps,"source_in":shot["in"],"source":source.name,"aspect":aspect}
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(analyze,zip(shots,report,strict=True)))

