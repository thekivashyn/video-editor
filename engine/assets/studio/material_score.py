"""Rebuild the three original material sounds with NumPy and Python's WAV writer."""

from pathlib import Path
import wave

import numpy as np

from build import RATE, TAU, pitch, time

ROOT = Path(__file__).resolve().parent
BPM = 90


def write_wav(path, samples, peak):
    data = samples * (peak / np.max(np.abs(samples)))
    path.parent.mkdir(exist_ok=True)
    with wave.open(str(path), "wb") as file:
        file.setparams((2, 2, RATE, len(samples), "NONE", "not compressed"))
        file.writeframes(np.rint(data * 32767).astype("<i2").tobytes())


def stereo(signal, pan):
    return np.column_stack((signal * np.sqrt((1-pan)/2), signal * np.sqrt((1+pan)/2)))


def band_noise(rng, size, low, high):
    """Band-limited Gaussian air, with frequency-domain tapered edges."""
    noise = rng.standard_normal(size)
    frequencies = np.fft.rfftfreq(size, 1/RATE)
    gain = np.minimum(np.clip((frequencies-low*.65)/(low*.35), 0, 1),
                      np.clip((high*1.15-frequencies)/(high*.15), 0, 1))
    sound = np.fft.irfft(np.fft.rfft(noise) * gain, n=size)
    return sound / max(np.std(sound), 1e-8)


def bump(t, at, spread):
    return np.exp(-.5*((t-at)/spread)**2)


def paper_edge(rng):
    t = time(.54)
    grain = band_noise(rng, len(t), 600, 4100)
    air = band_noise(rng, len(t), 2700, 6200)
    pressure = .17*bump(t,.064,.026) + .55*bump(t,.14,.017) + .08*bump(t,.21,.048)
    # Fingertip stopping a page: brief low body surrounded by granular rubbing.
    u = np.maximum(0, t-.129)
    landing = np.sin(TAU*(146*u + 1.2*(1-np.exp(-37*u)))) * np.exp(-39*u) * (1-np.exp(-290*u))
    fibres = sum(.055*bump(t, at, .0027) for at in (.042,.066,.093,.122,.149,.179,.209))
    motion = np.clip(-.36 + 2.7*t, -.36, .36)
    return stereo(grain*(pressure+fibres) + .13*air*bump(t,.12,.045), motion) + stereo(.53*landing, 0)


def split_slide(rng):
    t = time(.47)
    layers = np.zeros((len(t), 2))
    for at, spread, pan, low, high in ((.058,.021,-.42,450,1800),(.139,.026,.40,650,3200)):
        friction = band_noise(rng, len(t), low, high)
        layers += stereo(.18*friction*bump(t,at,spread), pan)
    u = np.maximum(t-.162,0)
    ring = (np.sin(TAU*715*u)*np.exp(-46*u) + .44*np.sin(TAU*1422*u)*np.exp(-75*u)
            + .92*np.sin(TAU*241*u)*np.exp(-26*u))
    layers += stereo(.73*ring*(1-np.exp(-610*u)), .07)
    return layers


def mallet(t, note):
    phase = TAU*pitch(note)*t
    return ((np.sin(phase + .25*np.sin(2.007*phase)*np.exp(-10*t))*np.exp(-3.5*t)
             + .22*np.sin(2.78*phase)*np.exp(-8*t) + .07*np.sin(4.06*phase)*np.exp(-13*t))
            * (1-np.exp(-175*t)))


def bass(t, note):
    phase = TAU*pitch(note)*t
    return ((np.sin(phase)+.27*np.sin(2*phase)*np.exp(-1.8*t)+.075*np.sin(3*phase))
            * (1-np.exp(-83*t))*np.exp(-2.9*t))


def score(rng):
    beat = 60/BPM
    bars = 18
    track = np.zeros((round(RATE*bars*4*beat), 2))
    # Circular placement lets room tails cross the loop seam without a hard cut.
    def place(sound, at, gain, pan):
        start = round(at*RATE) % len(track)
        room = stereo(sound*gain, pan)
        count = min(len(room), len(track)-start)
        track[start:start+count] += room[:count]
        if count < len(room):
            track[:len(room)-count] += room[count:]

    chords = ((46, (57,60,65,69)), (43, (53,57,62,65)),
              (39, (55,58,62,65)), (41, (53,57,62,67)))
    sequence = (0,1,2,3,0,1,2,3,1,2,0,3,2,1,0,3,2,3)
    low_note = time(1.25)
    upper = time(1.7)
    taps = time(.25)
    kick = np.sin(TAU*(52*taps + 1.45*(1-np.exp(-47*taps))))*np.exp(-23*taps)*(1-np.exp(-320*taps))
    for bar, harmony in enumerate(sequence):
        root, chord = chords[harmony]
        start = 4*beat*bar
        bridge = 8 <= bar < 12
        last = bar == bars-1
        for when, key, velocity in [(0,root,.36), (2.68,root+7,.20)][:1 if bridge or last else 2]:
            place(bass(low_note,key),start+when*beat,velocity,0)
        # Spread a three-note felt strike in time and space (close mic + side reflection).
        for offset, gain in ([(.45,.13)] if bridge else [(.06,.16),(2.06,.12)]):
            for j, key in enumerate(chord[:3]):
                struck = mallet(upper,key)
                on = start + beat*offset + .013*j
                pan = (-.3,.12,.32)[j]
                place(struck,on,gain,pan)
                place(struck,on+.082,gain*.11,-pan)
        if bar%2 == 0 or bridge:
            for when, key, level in ((1.54,chord[3],.14),(3.28,chord[2],.092)):
                place(mallet(upper,key),start+when*beat,level*(-.15*bridge+1),.18)
        if not bridge:
            for when in ([0] if last else [0,2.49]):
                place(kick,start+when*beat,.23,0)
            for when in (1.025,3.025):
                bristles = band_noise(rng,len(taps),900,4100)
                brush = bristles*(.43*bump(taps,.034,.018) + .10*bump(taps,.097,.029))
                place(brush,start+when*beat,.095,-.20)
            for i,when in enumerate((.56,1.57,2.56,3.57)):
                hiss = band_noise(rng,len(taps),3200,6400)
                place(hiss*bump(taps,.018,.009),start+when*beat,.027 if i%2 else .039,.35)
        elif bar%2 == 1:
            sweep = band_noise(rng,len(taps),1400,4400)*bump(taps,.10,.048)
            place(sweep,start+3.49*beat,.027,-.32)
    return np.tanh(track*.92)


if __name__ == "__main__":
    write_wav(ROOT/"sfx/paper-edge-swish.wav", paper_edge(np.random.default_rng(118)), .57)
    write_wav(ROOT/"sfx/split-slide-tick.wav", split_slide(np.random.default_rng(297)), .60)
    write_wav(ROOT/"music/felt-workbench.wav", score(np.random.default_rng(843)), .69)
