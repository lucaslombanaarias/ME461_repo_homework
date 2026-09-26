"""The only module that talks to the COM port.

Protocol (fixed by the RedBoard firmware, HW2code.c):
  Python -> board : "<int>\r\n"   bit n-1 of <int> = LED n
  board -> Python : "<int>\r\n"   low 4 bits = push-buttons, sent every 50 ms

SerialLink reads in a background thread so the game loop never blocks.
FakeLink has the same interface and no hardware, for development and demos
without the board plugged in.
"""

import threading
import time

import buttons

BAUD = 115200
RESEND_SECONDS = 0.5     # re-send the LED word this often even if unchanged (board resets)
STALE_SECONDS = 1.0      # no line from the board for this long = "not alive"


class LinkBase:
    connected = False
    is_fake = False

    def button_word(self):
        """Latest raw word from the board (only the low 4 bits matter)."""
        raise NotImplementedError

    def set_leds(self, word):
        """Send a 16-bit LED word.  Cheap to call every frame."""
        raise NotImplementedError

    def alive(self):
        """True while the board is actually talking to us."""
        return self.connected

    def close(self):
        pass


class SerialLink(LinkBase):
    def __init__(self, port, baud=BAUD):
        import serial  # pyserial; imported here so FakeLink works without it

        self.port = port
        self.ser = serial.Serial(port, baud, timeout=0.1)
        self._lock = threading.Lock()
        self._raw = 0            # latest sample
        self._seen = 0           # bits that were high in any sample since the last poll
        self._led = None
        self._led_at = 0.0
        self.rx_count = 0
        self.last_rx = time.monotonic()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()
        self.connected = True

    def _reader(self):
        while not self._stop.is_set():
            try:
                line = self.ser.readline()
            except Exception:          # board unplugged mid-read
                with self._lock:
                    self._raw = self._seen = 0
                self.connected = False
                return
            text = line.decode("ascii", errors="ignore").strip()
            if not text:
                continue
            try:
                value = int(text)
            except ValueError:         # corrupted line, skip it
                continue
            with self._lock:
                self._raw = value
                self._seen |= value
                self.rx_count += 1
                self.last_rx = time.monotonic()

    def button_word(self):
        # A press that started and ended between two polls (a slow frame)
        # would be lost if we only returned the latest sample; the latch makes
        # it show as held for exactly one poll instead.
        with self._lock:
            word = self._raw | self._seen
            self._seen = 0
            return word

    def alive(self):
        return self.connected and time.monotonic() - self.last_rx < STALE_SECONDS

    def set_leds(self, word):
        word &= 0xFFFF
        now = time.monotonic()
        if word == self._led and now - self._led_at < RESEND_SECONDS:
            return                     # the board keeps its state; refresh only occasionally
        self._led, self._led_at = word, now
        self._write(word)

    def _write(self, word):
        try:
            self.ser.write(f"{word}\r\n".encode("ascii"))
        except Exception:
            self.connected = False

    def close(self):
        self._stop.set()
        self._thread.join(0.5)
        self._write(0)             # leave the board dark
        try:
            self.ser.close()
        except Exception:
            pass
        self.connected = False


class FakeLink(LinkBase):
    """No hardware.  The UI calls set_button() from keyboard events."""

    is_fake = True
    connected = True

    def __init__(self):
        self.held = [False] * 4
        self.led = 0
        self.rx_count = 0

    def set_button(self, k, held):
        self.held[k - 1] = bool(held)

    def button_word(self):
        return buttons.pack(self.held)

    def set_leds(self, word):
        self.led = word & 0xFFFF

    def alive(self):
        return True


def open_link(port):
    """port None / "" / "fake" -> FakeLink, otherwise a real SerialLink.

    Raises the pyserial exception if the port cannot be opened, so the caller
    can decide whether to fall back to FakeLink.
    """
    if not port or port.lower() == "fake":
        return FakeLink()
    return SerialLink(port)
