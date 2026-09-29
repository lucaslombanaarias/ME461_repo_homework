import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame  # noqa: E402

import audio  # noqa: E402


class Synth(unittest.TestCase):
    def test_note_names(self):
        self.assertAlmostEqual(audio.note("A4"), 440.0)
        self.assertAlmostEqual(audio.note("A5"), 880.0)
        self.assertAlmostEqual(audio.note("C4"), 261.63, places=1)
        self.assertAlmostEqual(audio.note("C#5"), 554.37, places=1)
        self.assertAlmostEqual(audio.note("Bb3"), 233.08, places=1)
        self.assertEqual(audio.note("R"), 0.0)

    def test_tone_length_and_range(self):
        s = audio.tone_samples(440, 100, volume=0.5)
        self.assertEqual(len(s), audio.RATE // 10)
        self.assertLessEqual(max(s), 0.5 * 32767 + 1)
        self.assertGreaterEqual(min(s), -0.5 * 32767 - 1)
        self.assertEqual(s[0], 0)                     # attack starts silent
        self.assertLess(abs(s[-1]), 0.02 * 32767)     # release ends (almost) silent

    def test_rest_is_silent(self):
        self.assertEqual(set(audio.tone_samples(0, 20)), {0})

    def test_sequence_concatenates(self):
        s = audio.sequence_samples([("A4", 50), ("R", 50)], gap_ms=10)
        self.assertAlmostEqual(len(s), audio.RATE * 0.12, delta=4)

    def test_every_sfx_and_track_spec_is_valid(self):
        for name, (notes, wave, volume) in audio.SFX.items():
            self.assertGreater(len(audio.sequence_samples(notes, wave, volume)), 0, name)
        for name, (notes, wave, volume) in audio.TRACKS.items():
            for n, ms in notes:
                self.assertGreaterEqual(audio.note(n) if isinstance(n, str) else n, 0, name)
                self.assertGreater(ms, 0, name)


class Playback(unittest.TestCase):
    def test_disabled_instance_is_silent_and_safe(self):
        a = audio.Audio()
        a.play("select")
        a.music("title")
        a.stop_music()
        self.assertTrue(a.toggle_mute())
        self.assertFalse(a.toggle_music())
        self.assertFalse(a.enabled)

    def test_init_and_play_with_dummy_driver(self):
        pygame.init()
        a = audio.Audio().init()
        if not a.enabled:
            self.skipTest("no audio device in this environment")
        self.assertEqual(set(a.sfx), set(audio.SFX))
        a.play("select")
        a.play("does-not-exist")
        a.music("title")
        self.assertEqual(a.current_track, "title")
        a.music("title")                              # no restart
        a.music("minigame")
        a.music("unknown-track")                      # fades out, no crash
        a.stop_music()
        a.music("title")
        self.assertTrue(a.channel.get_busy())
        self.assertTrue(a.toggle_mute())
        a.play("win")
        self.assertFalse(a.toggle_mute())
        self.assertTrue(a.channel.get_busy())         # music resumed after unmute
        self.assertEqual(a.channel.get_volume(), 1.0)
        self.assertFalse(a.toggle_music())            # music off, sfx still allowed
        a.play("select")
        a.music("minigame")                           # switching tracks keeps music off
        self.assertTrue(a.toggle_music())
        self.assertTrue(a.channel.get_busy())
        for _ in range(3):                            # repeated toggles always come back
            a.toggle_mute(); a.toggle_mute()
        self.assertFalse(a.muted)
        self.assertTrue(a.channel.get_busy())


if __name__ == "__main__":
    unittest.main()
