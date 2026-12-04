"""
Ticket Closed: original sound logo + Reel sound effects (numpy + stdlib wave). All sounds are synthesized here,
no samples, no third-party audio, so there is nothing to license.

Motif "TICK-et CLOSED": two quick keyboard clacks, then a short-short-LONG bell figure (E5, E5, B5+E6) over a sub boom.
  intro_sting()  ~1.6 s  opens every Reel
  outro_sting()  ~2.4 s  closes every Reel (stamp thud, rising E-G#-B arpeggio, resolved E major bell + check "ding")
  reel_mix(...)  full soundtrack for a manga Reel timeline

python reel_audio.py <outdir>   -> intro_sting.wav, outro_sting.wav, reel_sfx_2026-12-04.wav
"""
import os, sys, wave
import numpy as np

SR = 48000
rng = np.random.default_rng(16)


def t_(d):
    return np.arange(int(SR * d)) / SR


def hz(note):
    names = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
    n, o = note[:-1], int(note[-1])
    return 440.0 * 2 ** ((names[n] + 12 * (o + 1) - 69) / 12)


def bell(f, d=1.2, amp=0.5, decay=0.45, index=2.2, ratio=3.5):
    """FM bell: bright attack, warm tail."""
    t = t_(d)
    env = np.exp(-t / decay) * (1 - np.exp(-t / 0.003))
    mod = index * np.exp(-t / (decay * 0.5)) * np.sin(2 * np.pi * f * ratio * t)
    return amp * env * np.sin(2 * np.pi * f * t + mod)


def pad(freqs, d=1.6, amp=0.18, attack=0.04, decay=0.9):
    t = t_(d)
    env = (1 - np.exp(-t / attack)) * np.exp(-t / decay)
    s = sum(np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t + 0.3) for f in freqs)
    return amp * env * s / len(freqs)


def boom(d=0.9, amp=0.9, f0=110, f1=42):
    """Sub hit: sine with a fast pitch drop."""
    t = t_(d)
    f = f1 + (f0 - f1) * np.exp(-t / 0.06)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return amp * np.sin(ph) * np.exp(-t / 0.28) * (1 - np.exp(-t / 0.002))


def bandnoise(d, lo, hi, amp=0.5):
    n = rng.standard_normal(int(SR * d))
    spec = np.fft.rfft(n)
    fr = np.fft.rfftfreq(len(n), 1 / SR)
    spec[(fr < lo) | (fr > hi)] = 0
    out = np.fft.irfft(spec, len(n))
    return amp * out / (np.abs(out).max() + 1e-9)


def clack(amp=0.55, heavy=False):
    """Mechanical keyboard key: click transient + short body thock."""
    d = 0.09 if heavy else 0.06
    t = t_(d)
    click = bandnoise(d, 2500, 9000, 1.0) * np.exp(-t / 0.004)
    body = np.sin(2 * np.pi * (180 if heavy else 260) * t) * np.exp(-t / (0.025 if heavy else 0.015))
    return amp * (0.7 * click + (0.8 if heavy else 0.5) * body)


def whoosh(d=0.5, amp=0.9, up=True):
    t = t_(d)
    n = bandnoise(d, 400, 6000, 1.0)
    env = np.sin(np.pi * t / d) ** 2
    tilt = (t / d) if up else (1 - t / d)
    hp = np.concatenate([[0], np.diff(n)]) * 3
    return amp * env * ((1 - tilt) * n + tilt * hp)


def tick(amp=0.7):
    t = t_(0.03)
    return amp * bandnoise(0.03, 3000, 8000, 1.0) * np.exp(-t / 0.004)


def thud(amp=0.8):
    return boom(0.45, amp, 90, 50) + 0.4 * bandnoise(0.45, 80, 900, 1.0) * np.exp(-t_(0.45) / 0.05)


def reverb(x, mix=0.25):
    out = x.copy()
    for ms, g in ((29, .45), (37, .4), (53, .33), (71, .28), (97, .22), (131, .17), (173, .12), (229, .08)):
        k = int(SR * ms / 1000)
        out[k:] += g * mix * 2 * x[:-k]
    return out


def place(buf, clip, at):
    i = int(at * SR)
    j = min(len(buf), i + len(clip))
    buf[i:j] += clip[:j - i]


def intro_sting():
    buf = np.zeros(int(SR * 1.7))
    place(buf, clack(0.5), 0.00)
    place(buf, clack(0.6, heavy=True), 0.11)
    place(buf, bell(hz("E5"), 0.25, 0.35, 0.08), 0.30)          # TICK
    place(buf, bell(hz("E5"), 0.25, 0.30, 0.08), 0.42)          # et
    place(buf, boom(1.0, 0.9), 0.58)                            # CLOSED
    place(buf, bell(hz("B5"), 1.1, 0.40, 0.42), 0.58)
    place(buf, bell(hz("E6"), 1.1, 0.30, 0.42, index=1.6), 0.58)
    place(buf, pad([hz("E3"), hz("B3"), hz("G#4")], 1.1, 0.22), 0.58)
    return reverb(buf)


def outro_sting():
    buf = np.zeros(int(SR * 2.5))
    place(buf, thud(0.85), 0.00)                                # stamp
    for k, n in enumerate(("E5", "G#5", "B5")):                 # rising "resolved" arpeggio
        place(buf, bell(hz(n), 0.6, 0.30, 0.18), 0.22 + k * 0.11)
    place(buf, boom(1.2, 0.8, 95, 41), 0.58)
    place(buf, bell(hz("E6"), 1.8, 0.38, 0.6), 0.58)
    place(buf, bell(hz("B6"), 1.4, 0.16, 0.5, index=1.2), 0.60)
    place(buf, pad([hz("E3"), hz("B3"), hz("E4"), hz("G#4")], 1.9, 0.26, decay=1.1), 0.58)
    place(buf, bell(hz("E7"), 0.5, 0.12, 0.12, index=0.8), 0.95)  # check "ding"
    return reverb(buf, 0.3)


def reel_mix(total, panel_times, stamp_at, end_at, tick_span=None):
    """panel_times: seconds where panels wipe in; stamp_at: stamp lands; end_at: end card."""
    buf = np.zeros(int(SR * total))
    place(buf, intro_sting(), 0.0)
    for p in panel_times:
        place(buf, whoosh(), max(0, p - 0.1))
    if tick_span:
        a, b = tick_span
        x = a
        while x < b:
            place(buf, tick(), x); x += 0.5
    place(buf, thud(0.7), stamp_at)
    place(buf, outro_sting(), end_at)
    fade = int(SR * 0.25)
    buf[-fade:] *= np.linspace(1, 0, fade)
    return buf


def save(path, x, peak_db=-1.0):
    x = x / (np.abs(x).max() + 1e-9) * 10 ** (peak_db / 20)
    pcm = (np.stack([x, x], 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    save(os.path.join(out, "intro_sting.wav"), intro_sting())
    save(os.path.join(out, "outro_sting.wav"), outro_sting())
    # timeline matches manga_reel durations [1.6, 2.3, 2.6, 1.8, 2.4], 0.35 s fades -> 11.05 s
    save(os.path.join(out, "reel_sfx_2026-12-04.wav"),
         reel_mix(11.05, panel_times=(1.6, 3.9), stamp_at=6.5, end_at=8.3, tick_span=(1.9, 3.8)))
    print("ok")
