import json
import math
import wave
from pathlib import Path

import numpy as np
from scipy import signal

STUDIO = Path(__file__).resolve().parent
SR = 48000


def read_wav_stereo(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        raw = w.readframes(w.getnframes())
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if w.getnchannels() == 1:
            data = np.stack([data, data], axis=-1)
        else:
            data = data.reshape(-1, 2)
    return data


def main():
    tl = json.loads((STUDIO / "voice_timeline.json").read_text(encoding="utf-8"))
    total_sec = tl["total_duration"]
    n_samples = int(math.ceil(total_sec * SR))

    # 1. Assemble voice track at exact beat timestamps
    voice = np.zeros((n_samples, 2), dtype=np.float32)
    for b in tl["beats"]:
        wav_path = Path(b["wav"])
        if not wav_path.is_absolute():
            wav_path = STUDIO / wav_path
        seg = read_wav_stereo(wav_path)
        max_len = min(len(seg), int(b["duration"] * SR))
        seg = seg[:max_len]
        fade = min(int(0.015 * SR), len(seg))
        seg[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        s0 = int(round(b["start"] * SR))
        s1 = min(n_samples, s0 + len(seg))
        voice[s0:s1] += seg[: s1 - s0]

    sos_hp = signal.butter(2, 85, btype="highpass", fs=SR, output="sos")
    voice = signal.sosfilt(sos_hp, voice, axis=0).astype(np.float32)
    peak_v = np.max(np.abs(voice)) + 1e-6
    voice = voice * (0.86 / peak_v)

    env = np.mean(np.abs(voice), axis=1)
    sos_env = signal.butter(2, 4.0, btype="lowpass", fs=SR, output="sos")
    env = np.clip(signal.sosfilt(sos_env, env) * 4.5, 0.0, 1.0).astype(np.float32)

    # 2. Procedural dark-tech ambient pulse bed (116 BPM, F minor)
    t = np.arange(n_samples, dtype=np.float32) / SR
    bpm = 116.0
    beat_sec = 60.0 / bpm
    bar_sec = beat_sec * 4.0

    roots = [43.65, 34.65, 51.91, 38.89]
    pad_chords = [
        [174.61, 207.65, 261.63, 329.63],
        [138.59, 174.61, 207.65, 261.63],
        [207.65, 261.63, 311.13, 392.00],
        [155.56, 196.00, 233.08, 311.13],
    ]

    bar_idx = (t / bar_sec).astype(np.int32) % 4
    phase_in_eighth = (t / (beat_sec * 0.5)) % 1.0
    eighth_gate = np.exp(-phase_in_eighth * 4.2).astype(np.float32)

    bass_freq = np.array([roots[i] for i in bar_idx], dtype=np.float32)
    bass_phase = np.cumsum(2.0 * math.pi * bass_freq / SR)
    sub_bass = (np.sin(bass_phase) * 0.65 + np.sin(2.0 * bass_phase) * 0.25) * (0.45 + 0.55 * eighth_gate)

    pad_l = np.zeros(n_samples, dtype=np.float32)
    pad_r = np.zeros(n_samples, dtype=np.float32)
    for c_i in range(4):
        mask = (bar_idx == c_i).astype(np.float32)
        mask = signal.sosfilt(signal.butter(1, 2.5, btype="lowpass", fs=SR, output="sos"), mask).astype(np.float32)
        for f_i, freq in enumerate(pad_chords[c_i]):
            detune = 0.0025 * (f_i - 1.5)
            pad_l += mask * np.sin(2.0 * math.pi * freq * (1.0 - detune) * t) * 0.14
            pad_r += mask * np.sin(2.0 * math.pi * freq * (1.0 + detune) * t) * 0.14

    rng = np.random.default_rng(84)
    noise = rng.standard_normal(n_samples).astype(np.float32)
    sos_hat = signal.butter(2, [5500, 11000], btype="bandpass", fs=SR, output="sos")
    hat_noise = signal.sosfilt(sos_hat, noise).astype(np.float32)
    sixteenth_phase = (t / (beat_sec * 0.25)) % 1.0
    hat_env = np.exp(-sixteenth_phase * 38.0).astype(np.float32)
    quarter_accent = (((t / (beat_sec * 0.25)).astype(np.int32) % 4) == 2).astype(np.float32)
    hats = hat_noise * hat_env * (0.04 + 0.06 * quarter_accent)

    half_phase = (t / (beat_sec * 2.0)) % 1.0
    kick_t = half_phase * (beat_sec * 2.0)
    kick_env = np.exp(-kick_t * 14.0).astype(np.float32) * (kick_t < 0.28)
    kick_freq = 48.0 + 75.0 * np.exp(-kick_t * 32.0)
    kick = np.sin(2.0 * math.pi * kick_freq * kick_t) * kick_env * 0.42

    music_l = sub_bass * 0.28 + pad_l * 0.34 + hats * 0.45 + kick * 0.36
    music_r = sub_bass * 0.28 + pad_r * 0.34 + hats * 0.40 + kick * 0.36
    music = np.stack([music_l, music_r], axis=-1)

    sos_lp = signal.butter(2, 3400, btype="lowpass", fs=SR, output="sos")
    music = signal.sosfilt(sos_lp, music, axis=0).astype(np.float32)

    fade_in = int(0.5 * SR)
    fade_out = int(1.1 * SR)
    music[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)[:, None]
    music[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)[:, None]

    duck = (0.30 - 0.16 * env)[:, None]
    music = music * duck

    # 3. Micro-SFX synchronized to exact word/beat events
    sfx = np.zeros((n_samples, 2), dtype=np.float32)

    def add_whoosh(t0: float, dur: float = 0.24, amp: float = 0.20):
        i0 = max(0, int((t0 - dur * 0.5) * SR))
        length = int(dur * SR)
        i1 = min(n_samples, i0 + length)
        if i1 <= i0:
            return
        seg_len = i1 - i0
        wn = rng.standard_normal(seg_len).astype(np.float32)
        sos_w = signal.butter(2, [350, 2600], btype="bandpass", fs=SR, output="sos")
        wn = signal.sosfilt(sos_w, wn).astype(np.float32)
        win = np.maximum(0.0, np.sin(np.linspace(0.0, math.pi, seg_len, dtype=np.float32))) ** 1.6
        seg = wn * win * amp
        sfx[i0:i1, 0] += seg
        sfx[i0:i1, 1] += seg * 0.92

    def add_ping(t0: float, freq: float = 880.0, dur: float = 0.18, amp: float = 0.18, second_freq: float | None = None):
        i0 = max(0, int(t0 * SR))
        length = int(dur * SR)
        i1 = min(n_samples, i0 + length)
        if i1 <= i0:
            return
        seg_len = i1 - i0
        tt = np.arange(seg_len, dtype=np.float32) / SR
        env_p = np.exp(-tt * (6.5 / dur)) * np.minimum(1.0, tt / 0.004)
        tone = np.sin(2.0 * math.pi * freq * tt) * 0.75 + np.sin(2.0 * math.pi * freq * 2.0 * tt) * 0.15
        if second_freq:
            tone += np.sin(2.0 * math.pi * second_freq * tt) * 0.55
        seg = (tone * env_p * amp).astype(np.float32)
        sfx[i0:i1, 0] += seg
        sfx[i0:i1, 1] += seg

    def add_bass_hit(t0: float, amp: float = 0.34):
        i0 = max(0, int(t0 * SR))
        length = int(0.65 * SR)
        i1 = min(n_samples, i0 + length)
        if i1 <= i0:
            return
        seg_len = i1 - i0
        tt = np.arange(seg_len, dtype=np.float32) / SR
        f = 44.0 + 95.0 * np.exp(-tt * 22.0)
        seg = (np.sin(2.0 * math.pi * f * tt) * np.exp(-tt * 4.5) * amp).astype(np.float32)
        sfx[i0:i1, 0] += seg
        sfx[i0:i1, 1] += seg

    def find_word_time(beat_id: str, needle: str, fallback: float) -> float:
        for w in tl["words"]:
            if w["beat"] == beat_id and needle.lower() in w["text"].lower():
                return w["start"]
        return fallback

    for b in tl["beats"][1:]:
        add_whoosh(b["start"], dur=0.22, amp=0.18)

    add_bass_hit(0.18, amp=0.24)
    add_ping(find_word_time("hook", "camera", 2.8), freq=520, dur=0.12, amp=0.14)
    add_ping(find_word_time("hook", "mic", 4.1), freq=440, dur=0.12, amp=0.14)
    add_ping(find_word_time("silicon", "five", 14.2), freq=660, dur=0.16, amp=0.15, second_freq=990)
    add_ping(find_word_time("qr", "QR", 21.8), freq=1046, dur=0.12, amp=0.14)
    add_ping(find_word_time("qr", "CapSense", 24.0), freq=880, dur=0.20, amp=0.16, second_freq=1318)
    add_ping(find_word_time("desk", "instantly", 27.0), freq=784, dur=0.16, amp=0.14, second_freq=1175)
    t_charger = find_word_time("desk", "charger", 32.5)
    add_ping(t_charger, freq=988, dur=0.14, amp=0.16)
    add_ping(t_charger + 0.15, freq=1318, dur=0.22, amp=0.18)
    add_bass_hit(find_word_time("outro", "Last", 40.0), amp=0.32)

    mix = voice + music + sfx
    mix = np.tanh(mix * 1.08) * 0.94

    assert np.isfinite(mix).all(), "Non-finite audio sample!"
    pcm = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)
    out_wav = STUDIO / "master_audio.wav"
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())

    print(f"Master audio written: {out_wav} ({total_sec:.2f}s, 48kHz stereo, {out_wav.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
