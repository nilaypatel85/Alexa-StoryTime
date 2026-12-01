"""All tunable settings live here."""

# character -> (Kokoro voice, speed). First letter of voice picks accent: a=American, b=British.
VOICES = {
    "NARRATOR":  ("af_heart", 0.95),
    "GANESHA":   ("am_puck", 1.0),
    "KARTIKEYA": ("am_adam", 1.0),
    "SHIVA":     ("am_michael", 0.85),
    "PARVATI":   ("af_bella", 0.95),
    "NARADA":    ("bm_george", 1.0),
}

# Applied to every story. Misaki phoneme notation (A = "ay" as in day, I = "eye").
# Tune by ear.
PRONUNCIATIONS = {
    "Ganesha":   "ɡənˈAʃə",    # guh-NAY-sha
    "Kartikeya": "kˈɑɹtɪkˌAjə",  # KAAR-ti-kay-ya
    "Parvati":   "pˈɑɹvətˌi",  # PAAR-vuh-tee
    "Shiva":     "ʃˈɪvə",      # SHIV-uh
    "Kailash":   "kIlˈɑʃ",     # kai-LAASH
    "Narada":    "nˈɑɹədə",    # NAA-ruh-da
    "Mooshak":   "mˈuʃək",     # MOO-shuk
}

# cue name -> file. Missing file = warning + skip.
SFX = {
    "conch":    "sfx/conch.mp3",
    "chime":    "sfx/chime.mp3",
    "elephant": "sfx/elephant.mp3",   # Ganesha
    "wind":     "sfx/wind.mp3",       # Hanuman
    "flute":    "sfx/flute.mp3",      # Krishna
    "forest":   "sfx/forest.mp3",
}

SAMPLE_RATE = 44100
BITRATE = "128k"
LOUDNESS_LUFS = -16        # integrated loudness target
GAP_MS = 300               # silence between lines
MUSIC_VOLUME = 0.12        # linear gain for background music under speech
OUTPUT_DIR = "output"
