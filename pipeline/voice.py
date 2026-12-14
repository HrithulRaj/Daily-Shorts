"""Step 3: free AI voiceover (Microsoft Edge neural voices via edge-tts)."""
import asyncio
import re
import subprocess


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", str(path)])
    return float(out.strip())


def clean_for_speech(text):
    """Small fixes so the voice reads smoothly."""
    text = text.replace(":", ",").replace("—", ", ").replace("...", ", ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


async def _say(text, voice, rate, pitch, path):
    """Saves the audio and returns the start time (seconds) of every spoken word."""
    import edge_tts
    comm = edge_tts.Communicate(clean_for_speech(text), voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    times = []
    with open(path, "wb") as fh:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                fh.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                times.append(chunk["offset"] / 1e7)
    return times


def make_voice(scenes, cfg, workdir, dry_run=False):
    """Creates one audio file per scene. Returns (durations, word start times per scene)."""
    durations, word_times = [], []
    for i, scene in enumerate(scenes):
        path = workdir / f"voice_{i:02d}.mp3"
        if dry_run:
            word_times.append(None)
            secs = max(1.5, len(scene["caption"].split()) * 0.42)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                            f"sine=f=160:r=24000:d={secs:.2f}", "-af",
                            "volume='max(0,sin(2*PI*2.7*t))*0.6':eval=frame", str(path)], check=True)
        else:
            for attempt in range(3):
                try:
                    times = asyncio.run(_say(scene["voice"], cfg["voice"]["name"], cfg["voice"]["rate"],
                                     cfg["voice"].get("pitch", "+0Hz"), path))
                    word_times.append(times or None)
                    break
                except Exception as e:
                    print(f"  voice retry {attempt + 1}: {e}")
                    if attempt == 2:
                        raise
        durations.append(duration(path))
    return durations, word_times
