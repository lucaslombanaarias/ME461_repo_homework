"""Sound effects and music, played on the laptop (the board's buzzer is not
reachable through the HW2 firmware).

Every sound is synthesized at startup from a note list, so the game needs no
audio files.  To replace a generated sound, drop a file at
data/assets/sfx/<name>.wav or data/assets/music/<track>.ogg.

Usage:
    Audio.pre_init()          # before pygame.init()
    audio.init()              # after pygame.init(); safe if there is no sound device
    audio.play("select")
    audio.music("dialogue")   # switches the looping track, no-op if already playing
"""

import math
import os
from array import array

import pygame

RATE = 22050
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "assets")

# Classic Simon pitches, one per button/row.
ROW_TONES = [415, 310, 252, 209]

_NOTE_INDEX = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def note(name):
    """'A4' -> 440.0, 'C#5' -> 554.4, 'R' -> 0 (rest)."""
    if name == "R":
        return 0.0
    n = _NOTE_INDEX[name[0]]
    rest = name[1:]
    if rest.startswith("#"):
        n += 1
        rest = rest[1:]
    elif rest.startswith("b"):
        n -= 1
        rest = rest[1:]
    octave = int(rest)
    return 440.0 * 2 ** ((octave - 4) + (n - 9) / 12)


def tone_samples(freq, ms, volume=0.4, wave="square", attack=0.004, release=0.04):
    """Mono 16-bit samples at RATE for one note (freq 0 = silence)."""
    n = int(RATE * ms / 1000)
    out = array("h")
    length = n / RATE
    for i in range(n):
        t = i / RATE
        if freq <= 0:
            v = 0.0
        else:
            phase = (t * freq) % 1.0
            if wave == "square":
                v = 1.0 if phase < 0.5 else -1.0
            elif wave == "triangle":
                v = 4.0 * abs(phase - 0.5) - 1.0
            else:
                v = math.sin(2 * math.pi * phase)
        env = 1.0
        if attack:
            env = min(env, t / attack)
        if release:
            env = min(env, (length - t) / release)
        out.append(int(max(-1.0, min(1.0, v * env)) * volume * 32767))
    return out


def sequence_samples(notes, wave="square", volume=0.4, gap_ms=0):
    """notes = [(name_or_freq, ms), ...] concatenated into one sample buffer."""
    out = array("h")
    for name, ms in notes:
        freq = note(name) if isinstance(name, str) else float(name)
        out.extend(tone_samples(freq, ms, volume, wave))
        if gap_ms:
            out.extend(tone_samples(0, gap_ms, 0))
    return out


def _to_mixer_format(samples):
    """Adapt mono RATE samples to whatever the mixer was actually opened with."""
    rate, _fmt, channels = pygame.mixer.get_init()
    if rate != RATE:
        resampled = array("h")
        n = int(len(samples) * rate / RATE)
        for i in range(n):
            resampled.append(samples[min(len(samples) - 1, int(i * RATE / rate))])
        samples = resampled
    if channels > 1:
        wide = array("h")
        for s in samples:
            for _ in range(channels):
                wide.append(s)
        samples = wide
    return samples


SFX = {
    "select":   ([("A5", 35)], "square", 0.22),
    "advance":  ([("E5", 30)], "square", 0.18),
    "sync_up":  ([("C5", 70), ("G5", 110)], "square", 0.28),
    "sync_down": ([("G4", 90), ("C4", 150)], "square", 0.28),
    "nope":     ([(110, 140)], "square", 0.3),
    "start":    ([("G4", 60), ("C5", 60), ("E5", 130)], "square", 0.28),
    "row1":     ([(ROW_TONES[0], 260)], "square", 0.32),
    "row2":     ([(ROW_TONES[1], 260)], "square", 0.32),
    "row3":     ([(ROW_TONES[2], 260)], "square", 0.32),
    "row4":     ([(ROW_TONES[3], 260)], "square", 0.32),
    "round_ok": ([("C5", 60), ("E5", 60), ("G5", 60), ("C6", 130)], "square", 0.26),
    "win":      ([("C5", 90), ("E5", 90), ("G5", 90), ("C6", 90), ("R", 60), ("C6", 240)], "square", 0.3),
    "fail":     ([(200, 150), (150, 150), (100, 320)], "square", 0.32),
}

# Looping background tracks: (notes, wave, volume).  Built lazily on first use.
_ARP = lambda *names: [(n, 200) for n in names]  # noqa: E731
TRACKS = {
    "title": (_ARP("A3", "C4", "E4", "A4", "E4", "C4", "F3", "A3", "C4", "F4", "C4", "A3",
                   "C4", "E4", "G4", "C5", "G4", "E4", "G3", "B3", "D4", "G4", "D4", "B3"),
              "triangle", 0.11),
    "dialogue": ([(n, 420) for n in ("A3", "E4", "C4", "E4", "F3", "C4", "A3", "C4",
                                      "C4", "G4", "E4", "G4", "G3", "D4", "B3", "D4")],
                 "sine", 0.08),
    "minigame": ([(n, 125) for n in ("E3", "E3", "G3", "E3", "A3", "E3", "G3", "E3",
                                      "E3", "E3", "G3", "E3", "B3", "E3", "G3", "E3")],
                 "square", 0.05),
    "ending_good": ([(n, 340) for n in ("C4", "E4", "G4", "C5", "E5", "G4", "E4", "C4",
                                         "F4", "A4", "C5", "F5", "A5", "C5", "A4", "F4")],
                    "sine", 0.1),
    "ending_bad": ([("A4", 600), ("E4", 600), ("C4", 600), ("A3", 900), ("R", 900)], "sine", 0.08),
}


class Audio:
    def __init__(self):
        self.enabled = False
        self.muted = False          # everything off
        self.music_on = True        # music only (sound effects keep playing)
        self.sfx = {}
        self.tracks = {}
        self.current_track = None
        self.channel = None

    @staticmethod
    def pre_init():
        """Call before pygame.init() so the mixer opens with our format
        (allowedchanges=0: SDL converts instead of switching to 48 kHz stereo)."""
        pygame.mixer.pre_init(RATE, -16, 1, 256, allowedchanges=0)

    def init(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(RATE, -16, 1, 256, allowedchanges=0)
        except pygame.error as e:            # no sound device: play nothing, never crash
            print(f"audio disabled: {e}")
            self.enabled = False
            return self
        pygame.mixer.set_num_channels(8)
        pygame.mixer.set_reserved(1)
        self.channel = pygame.mixer.Channel(0)
        for name, (notes, wave, volume) in SFX.items():
            self.sfx[name] = self._load("sfx", name, ".wav") or self._sound(sequence_samples(notes, wave, volume))
        for name in TRACKS:                  # build now, before the window opens, not on a scene change
            self._track(name)
        self.enabled = True
        return self

    # -- building -------------------------------------------------------

    def _sound(self, samples):
        return pygame.mixer.Sound(buffer=_to_mixer_format(samples))

    def _load(self, folder, name, ext):
        path = os.path.join(ASSETS, folder, name + ext)
        if os.path.exists(path):
            try:
                return pygame.mixer.Sound(path)
            except pygame.error as e:
                print(f"could not load {path}: {e}")
        return None

    def _track(self, name):
        if name not in self.tracks:
            spec = TRACKS.get(name)
            sound = self._load("music", name, ".ogg") or self._load("music", name, ".wav")
            if sound is None and spec is not None:
                notes, wave, volume = spec
                sound = self._sound(sequence_samples(notes, wave, volume))
            self.tracks[name] = sound
        return self.tracks[name]

    # -- playback -------------------------------------------------------

    def play(self, name):
        if not self.enabled or self.muted:
            return
        sound = self.sfx.get(name)
        if sound is not None:
            sound.play()

    def music(self, name):
        if not self.enabled or name == self.current_track:
            return
        self.current_track = name
        sound = self._track(name) if name else None
        if sound is None:
            self.channel.fadeout(400)
            return
        self.channel.play(sound, loops=-1, fade_ms=400)
        self._apply_volume()

    def stop_music(self):
        self.music(None)

    def _apply_volume(self):
        """Pause/unpause rather than volume 0, which some mixer builds do not undo cleanly."""
        if not self.enabled:
            return
        if self.muted:
            pygame.mixer.pause()                        # everything, including the music channel
            return
        pygame.mixer.unpause()
        self.channel.set_volume(1.0)
        if not self.music_on:
            self.channel.pause()                        # music only; effects keep playing

    def toggle_mute(self):
        """M: mute everything, instantly (music keeps its place and resumes)."""
        self.muted = not self.muted
        if self.enabled and self.muted:
            for i in range(1, pygame.mixer.get_num_channels()):
                pygame.mixer.Channel(i).stop()          # cut any sound effect mid-play
        self._apply_volume()
        return self.muted

    def toggle_music(self):
        """N: music off, sound effects stay on."""
        self.music_on = not self.music_on
        self._apply_volume()
        return self.music_on


audio = Audio()
