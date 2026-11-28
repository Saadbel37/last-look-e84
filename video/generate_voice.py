import asyncio
import json
import subprocess
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg

STUDIO = Path(__file__).resolve().parent

BEATS = [
    ("hook", "This Infineon board watches an entire study room. Without a camera, and without a mic."),
    ("problem", "Campus study rooms waste hours every day on ghost bookings, early checkouts, and forgotten chargers."),
    ("silicon", "So we put a P-Soc Edge E84 on the door. Book two hours? You get a five percent window. Six minutes to prove you're there."),
    ("qr", "No fake check-ins from bed. Its four point three inch touchscreen rotates a six-digit QR code from hardware TRNG, or tap CapSense at the door."),
    ("desk", "Leave early? It frees instantly. An eight by eight depth grid scans the desk. The room's laptop stays ignored, while a forgotten charger lights up over twelve millimeters."),
    ("outro", "Hardware TRNG, Bosch IMU, watchdog, and zero bytes of media ever sent. That's Last Look E84."),
]

VOICE = "en-US-AndrewNeural"
RATE = "+12%"


async def synth_beat(beat_id: str, text: str):
    comm = edge_tts.Communicate(text, VOICE, rate=RATE, boundary="WordBoundary")
    audio_chunks = bytearray()
    words = []
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            wtext = chunk["text"].replace("P-Soc", "PSOC")
            words.append({
                "text": wtext,
                "start": chunk["offset"] / 1e7,
                "duration": chunk["duration"] / 1e7,
                "end": (chunk["offset"] + chunk["duration"]) / 1e7,
            })
    mp3_path = STUDIO / f"beat_{beat_id}.mp3"
    mp3_path.write_bytes(bytes(audio_chunks))
    return mp3_path, words


async def main():
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    timeline_beats = []
    all_words = []
    cursor = 0.20
    gap = 0.16

    for idx, (beat_id, text) in enumerate(BEATS):
        mp3_path, words = await synth_beat(beat_id, text)
        wav_path = STUDIO / f"beat_{beat_id}.wav"
        subprocess.run(
            [
                ffmpeg, "-y", "-v", "error", "-i", str(mp3_path),
                "-ar", "48000", "-ac", "2", str(wav_path),
            ],
            check=True,
        )
        with wave.open(str(wav_path), "rb") as w:
            dur = w.getnframes() / w.getframerate()

        last_word_end = max((w["end"] for w in words), default=dur)
        eff_dur = min(dur, last_word_end + 0.14)

        beat_start = cursor
        beat_end = beat_start + eff_dur
        beat_words = []
        for w in words:
            ww = {
                "beat": beat_id,
                "text": w["text"],
                "start": round(beat_start + w["start"], 4),
                "end": round(beat_start + w["end"], 4),
            }
            beat_words.append(ww)
            all_words.append(ww)

        timeline_beats.append({
            "id": beat_id,
            "text": text.replace("P-Soc", "PSOC"),
            "start": round(beat_start, 4),
            "end": round(beat_end, 4),
            "duration": round(eff_dur, 4),
            "wav": wav_path.name,
            "words": beat_words,
        })
        cursor = beat_end + (gap if idx < len(BEATS) - 1 else 0.0)

    total_duration = round(cursor + 1.45, 3)
    out = {
        "voice": VOICE,
        "rate": RATE,
        "total_duration": total_duration,
        "beats": timeline_beats,
        "words": all_words,
    }
    (STUDIO / "voice_timeline.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Total video duration: {total_duration:.2f}s ({len(all_words)} words across {len(BEATS)} beats)")
    for b in timeline_beats:
        print(f"  [{b['start']:5.2f}s - {b['end']:5.2f}s] ({b['duration']:4.2f}s) {b['id']:8s}: {len(b['words'])} words")


if __name__ == "__main__":
    asyncio.run(main())
