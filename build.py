"""Turn a story text file into a finished MP3.

Usage: python build.py stories/foo.txt [more.txt ...]
Needs: ffmpeg on PATH, espeak-ng installed, pip packages in requirements.txt.
"""
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

import config

ROOT = Path(__file__).parent
SR = config.SAMPLE_RATE
KOKORO_SR = 24000

_pipelines = {}


def warn(msg):
    print(f"WARNING: {msg}", file=sys.stderr)


# ---------- parsing ----------

def parse_story(path):
    meta, events = {}, []
    in_header = True
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if in_header:
            m = re.match(r"^(title|category|music)\s*:\s*(.*?)\s*(?:#.*)?$", line, re.I)
            if m:
                meta[m.group(1).lower()] = m.group(2)
                continue
            in_header = False
        if m := re.match(r"^\[sfx:([^\]]+)\]$", line):
            events.append(("sfx", m.group(1).strip()))
        elif m := re.match(r"^\[pause:(\d+)\]$", line):
            events.append(("pause", int(m.group(1))))
        elif m := re.match(r"^([A-Z][A-Z0-9_]*)\s*:\s*(.+)$", line):
            events.append(("speech", m.group(1), m.group(2)))
        elif events and events[-1][0] == "speech":  # continuation line
            events[-1] = ("speech", events[-1][1], events[-1][2] + " " + line)
        else:
            warn(f"ignoring unrecognised line: {line!r}")
    return meta, events


# ---------- audio helpers ----------

def silence(ms):
    return np.zeros(int(SR * ms / 1000), dtype=np.float32)


def ffmpeg(args, data=None):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *args],
                       input=data, capture_output=True)
    if r.returncode:
        sys.exit(f"ffmpeg failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def decode_file(path):
    out = ffmpeg(["-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"])
    return np.frombuffer(out, dtype=np.float32)


def resample_kokoro(audio):
    out = ffmpeg(["-f", "f32le", "-ar", str(KOKORO_SR), "-ac", "1", "-i", "-",
                  "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                 audio.astype(np.float32).tobytes())
    return np.frombuffer(out, dtype=np.float32)


# ---------- TTS ----------

PRON_RE = re.compile(r"\b(" + "|".join(map(re.escape, config.PRONUNCIATIONS)) + r")\b")


def apply_pronunciations(text):
    return PRON_RE.sub(lambda m: f"[{m.group(1)}](/{config.PRONUNCIATIONS[m.group(1)]}/)", text)


def synth(speaker, text):
    from kokoro import KPipeline
    if speaker not in config.VOICES:
        warn(f"unknown speaker {speaker}; using NARRATOR")
        speaker = "NARRATOR"
    voice, speed = config.VOICES[speaker]
    lang = voice[0]
    if lang not in _pipelines:
        _pipelines[lang] = KPipeline(lang_code=lang)
    chunks = [np.asarray(a, dtype=np.float32)
              for _, _, a in _pipelines[lang](apply_pronunciations(text), voice=voice, speed=speed)
              if a is not None]
    if not chunks:
        warn(f"no audio produced for {speaker}: {text[:40]!r}")
        return np.zeros(0, dtype=np.float32)
    return resample_kokoro(np.concatenate(chunks))


# ---------- assembly ----------

def assemble(events, synth_fn=synth):
    parts, pending_gap = [], None

    def add_gap():
        nonlocal pending_gap
        if parts:
            parts.append(silence(config.GAP_MS if pending_gap is None else pending_gap))
        pending_gap = None

    for ev in events:
        if ev[0] == "pause":
            pending_gap = ev[1]
        elif ev[0] == "sfx":
            f = config.SFX.get(ev[1])
            if not f:
                warn(f"sfx cue '{ev[1]}' not defined in config.SFX; skipping")
                continue
            p = ROOT / f
            if not p.exists():
                warn(f"sfx file missing: {p}; skipping")
                continue
            add_gap()
            parts.append(decode_file(p))
        else:
            add_gap()
            parts.append(synth_fn(ev[1], ev[2]))
    return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)


def add_music(voice, music_path):
    p = ROOT / music_path
    if not p.exists():
        warn(f"music file missing: {p}; continuing without music")
        return voice
    m = decode_file(p)
    if not len(m):
        return voice
    m = np.tile(m, len(voice) // len(m) + 1)[:len(voice)] * config.MUSIC_VOLUME
    fade = min(len(voice) // 2, SR * 3)
    ramp = np.linspace(0, 1, fade, dtype=np.float32)
    m[:fade] *= ramp
    m[-fade:] *= ramp[::-1]
    return voice + m


def encode_mp3(audio, out_path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    peak = np.abs(audio).max()
    if peak > 1:
        audio = audio / peak
    ffmpeg(["-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
            "-af", f"loudnorm=I={config.LOUDNESS_LUFS}:TP=-1.5:LRA=11",
            "-ar", str(SR), "-b:a", config.BITRATE, str(out_path)],
           audio.astype(np.float32).tobytes())


def build(story_path, synth_fn=synth):
    meta, events = parse_story(story_path)
    audio = assemble(events, synth_fn)
    if not len(audio):
        sys.exit(f"{story_path}: nothing to render")
    if meta.get("music"):
        audio = add_music(audio, meta["music"])
    category = re.sub(r"[^\w-]+", "_", meta.get("category", "misc"))
    out = ROOT / config.OUTPUT_DIR / category / (Path(story_path).stem + ".mp3")
    encode_mp3(audio, out)
    print(f"wrote {out}")
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for s in sys.argv[1:]:
        build(s)
