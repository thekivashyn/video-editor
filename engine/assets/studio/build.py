"""Rebuild the original studio sounds from oscillators, seeded noise and an original score."""
from pathlib import Path
import math
import wave

import numpy as np

ROOT = Path(__file__).resolve().parent
RATE = 48000
TAU = 2 * math.pi
rng = np.random.default_rng(398)


def time(duration):
    return np.arange(round(RATE * duration)) / RATE


def pitch(note):
    return 440 * 2 ** ((note - 69) / 12)


def noise(t, smooth):
    kernel = np.hanning(smooth + 2)[1:-1]
    return np.convolve(rng.normal(size=len(t)), kernel, mode="same") / np.sqrt(np.sum(kernel ** 2))


def voice(t, frequency, instrument):
    phase = TAU * t * frequency
    if instrument == "felt":
        wavelet = np.sin(phase + .46 * np.exp(-7*t) * np.sin(2*phase))
        partial = .22*np.sin(2.003*phase)*np.exp(-2.7*t) + .08*np.sin(3.98*phase)*np.exp(-7*t)
        return (wavelet + partial) * np.exp(-2.35*t) * (1-np.exp(-100*t))
    if instrument == "glass":
        return (np.sin(phase) + .33*np.sin(2.71*phase)*np.exp(-6*t) +
                .14*np.sin(4.08*phase)*np.exp(-8*t)) * np.exp(-3.1*t) * (1-np.exp(-200*t))
    if instrument == "string":
        sound = sum(np.sin(h*phase + .003*h*np.sin(TAU*3.1*t)) * np.exp(-(.95+.58*h)*t)
                    * np.sin(h*.82) / h for h in range(1, 12))
        return sound * (1-np.exp(-170*t))
    return (np.sin(phase) + .18*np.sin(phase*2)*np.exp(-6*t)) * np.exp(-2.3*t)*(1-np.exp(-95*t))


def place(track, sound, at, gain, pan=0):
    start = round(at * RATE)
    if start < 0 or start >= len(track):
        return
    size = min(len(sound), len(track)-start)
    stereo = [math.sqrt((1-pan)/2), math.sqrt((1+pan)/2)]
    track[start:start+size] += sound[:size,None] * gain * stereo


def note(track, at, midi, length, gain, pan, instrument):
    t = time(length)
    fade = np.minimum(1, (length-t)/.05)
    sound = voice(t, pitch(midi), instrument) * fade
    place(track, sound, at, gain, pan)
    if instrument != "bass":
        place(track, sound, at+.074, gain*.09, -pan)


def drum(track, at, kind, gain, pan=0):
    t = time({"kick":.25, "rim":.14, "hat":.08, "brush":.18}[kind])
    if kind == "kick":
        signal = np.sin(TAU*(48*t + 1.7*(1-np.exp(-39*t))))*np.exp(-18*t)
    elif kind == "rim":
        signal = (.53*np.sin(TAU*1680*t) + .3*np.sin(TAU*628*t) + .21*noise(t,3))*np.exp(-64*t)
    elif kind == "brush":
        signal = (noise(t,4)-.75*noise(t,29))*np.exp(-23*t)
    else:
        white = rng.normal(size=len(t))
        signal = np.diff(white, prepend=white[0])*np.exp(-85*t)
    place(track,signal*(1-np.exp(-500*t)),at,gain,pan)


def score(name, bpm, bars, chords, instrument):
    beat = 60/bpm
    track = np.zeros((round((bars*4*beat+.65)*RATE),2), np.float32)
    for bar in range(bars):
        start = bar*4*beat
        chord = chords[bar % len(chords)]
        last = bar == bars-1
        if name == "desk-grid":
            for offset in ([0] if last else [0,1.75,3.25]):
                for j, key in enumerate(chord[1:]):
                    note(track,start+beat*offset+j*.012,key,1.55,.095,(-.42,0,.4)[j],instrument)
            for offset in ([0] if last else [0,2.5]):
                note(track,start+beat*offset,chord[0],1,.18,0,"bass")
            if not last:
                for offset in [0,2.5]: drum(track,start+beat*offset,"kick",.17)
                for offset in [1,3]: drum(track,start+beat*offset+.016,"rim",.075,-.2)
                for offset in [.56,1.54,2.56,3.56]: drum(track,start+beat*offset,"hat",.024,.38)
                if bar % 4 == 3: note(track,start+beat*3.7,chord[2]+12,.42,.09,.46,"felt")
        elif name == "signal-path":
            arpeggio = [(0,1),(1.5,3),(2.75,2)] if bar%2 == 0 else [(.5,3),(1.75,2),(3.25,1)]
            for offset,idx in ([(0,1)] if last else arpeggio):
                note(track,start+beat*offset,chord[idx],1.05,.16,(-.4,0,.35,.18)[idx],instrument)
            note(track,start,chord[0],1.75,.16,0,"bass")
            if bar>=2 and not last:
                for offset in [0,2]: drum(track,start+beat*offset,"kick",.14)
                drum(track,start+beat*3,"rim",.065,.38)
                if bar%4!=0:
                    for offset in [.75,1.25,2.5,3.5]: drum(track,start+beat*offset,"hat",.024,-.2)
        else:
            for offset, idx in ([(0,1)] if last else [(0,1),(.67,2),(1.5,3),(2.1,1),(2.83,3),(3.5,2)]):
                note(track,start+beat*offset,chord[idx],1.62,.19,(-.5,-.3,.2,.5)[idx],instrument)
            for offset in ([0] if last else [0,2]):
                note(track,start+beat*offset,chord[0]+(7 if offset else 0),1.1,.15,0,"bass")
            if bar%8 not in (0,7) and not last:
                for offset in [1,3]: drum(track,start+beat*offset,"brush",.035,-.5)
                drum(track,start,"kick",.10)
    return track


def save(path, samples, peak=.70):
    samples = np.array(samples, dtype=np.float32, copy=True)
    if samples.ndim == 1:
        samples = samples[:,None]
    tail = min(len(samples)//2,round(RATE*.018))
    samples[:tail] *= np.minimum(1, np.arange(tail)/(.001*RATE))[:,None]
    samples[-tail:] *= np.linspace(1,0,tail)[:,None]
    samples *= peak/np.max(np.abs(samples))
    with wave.open(str(ROOT/path),"wb") as wav:
        wav.setparams((samples.shape[1],2,RATE,0,"NONE","not compressed"))
        wav.writeframes(np.rint(samples*32767).astype("<i2").tobytes())


def accents():
    for name,freq,ratios,decays in [
        ("caliper-index",880,[1,2.36,4.71],[32,92,103]),
        ("matrix-confirm",485,[1,1.5,3.22],[16,18,55]),
        ("porcelain-mark",730,[1,2.83,4.52],[11,18,28]),
        ("walnut-stop",215,[1,1.8,3.72],[30,39,72]),
    ]:
        t=time(.56)
        x=sum(np.sin(TAU*freq*r*t)*np.exp(-decay*t)/(idx+1)
              for idx,(r,decay) in enumerate(zip(ratios,decays)))
        save(f"sfx/{name}.wav",x*(1-np.exp(-610*t)),.64)
    for name,kind in [("linen-turn","cloth"),("air-cut","band"),("shutter-fold","fold")]:
        t=time(.68)
        swell=(np.clip(t/.35,0,1)**2)*np.exp(-np.maximum(t-.35,0)*24)
        if kind=="cloth":
            body=noise(t,33)*(.8+.2*np.sin(TAU*46*t))
        elif kind=="band":
            body=noise(t,5)-noise(t,41)*.3
            swell=(np.clip(t/.22,0,1)**3)*np.exp(-np.maximum(t-.22,0)*32)
        else:
            body=noise(t,16)*(.7+.3*np.sin(TAU*(24*t+67*t*t)))
        save(f"sfx/{name}.wav",swell*body,.62)
    for name,pitches,delays in [("chapter-lift",[66,73],[0,.12]),("soft-resolve",[67,62],[0,.19]),
                                  ("route-turn",[59,66,69],[0,.10,.25])]:
        x=np.zeros((int(RATE*1.0),2))
        for idx,(midi,at) in enumerate(zip(pitches,delays)):
            note(x,at,midi,.64,.38,-.35+idx*.34,"felt")
        save(f"sfx/{name}.wav",x,.62)
    for name,base,speed in [("vent-bed",58,.21),("travel-hush",86,.39)]:
        t=time(14)
        layers=[]
        for channel in range(2):
            base_noise=noise(t,105 if name=="vent-bed" else 47)
            air=noise(t,19 if name=="vent-bed" else 29)
            signal=.38*base_noise+.16*air
            signal*=.72+.12*np.sin(TAU*speed*t+channel*.35)+.09*np.sin(TAU*.19*t)
            signal+=.09*np.sin(TAU*base*t)*(.9+.1*np.cos(t))
            layers.append(signal)
        save(f"ambience/{name}.wav",np.column_stack(layers),.39)


if __name__=="__main__":
    scores = [
        ("desk-grid",96,16,[(38,57,60,64),(43,55,59,64),(41,57,60,64),(45,55,59,62)],"felt"),
        ("signal-path",104,18,[(42,61,66,68),(38,57,62,66),(45,61,64,68),(40,59,64,66)],"glass"),
        ("late-platform",88,16,[(43,59,62,66),(40,55,59,62),(36,55,59,64),(38,57,60,64)],"string"),
    ]
    for name,bpm,bars,chords,instrument in scores:
        save(f"music/{name}.wav",score(name,bpm,bars,chords,instrument),.72)
    accents()
