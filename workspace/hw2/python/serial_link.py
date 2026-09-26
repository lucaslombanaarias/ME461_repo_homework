"""The only module that talks to the COM port.

Protocol (fixed by the RedBoard firmware, HW2code.c):
  Python -> board : "<int>\r\n"   bit n-1 of <int> = LED n
  board -> Python : "<int>\r\n"   low 4 bits = push-buttons, sent every 50 ms

SerialLink reads in a background thread so the game loop never blocks.
FakeLink has the same interface and no hardware, for development and demos
without the board plugged in.
"""

import threading

import buttons

BAUD = 115200


class LinkBase:
    connected = False
    is_fake = False

    def button_word(self):
        """Latest raw word from the board (only the low 4 bits matter)."""
        raise NotImplementedError

    def set_leds(self, word):
        """Send a 16-bit LED word.  Cheap to call every frame."""
        raise NotImplementedError

    def close(self):
        pass


class SerialLink(LinkBase):
    def __init__(self, port, baud=BAUD):
        import serial  # pyserial; imported here so FakeLink works without it

        self.port = port
        self.ser = serial.Serial(port, baud, timeout=0.1)
        self._lock = threading.Lock()
        self._raw = 0
        self._led = None
        self.rx_count = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()
        self.connected = True

    def _reader(self):
        while not self._stop.is_set():
            try:
                line = self.ser.readline()
            except Exception:          # board unplugged mid-read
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
                self.rx_count += 1

    def button_word(self):
        with self._lock:
            return self._raw

    def set_leds(self, word):
        word &= 0xFFFF
        if word == self._led:      # the board keeps its state; only send changes
            return
        self._led = word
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


def open_link(port):
    """port None / "" / "fake" -> FakeLink, otherwise a real SerialLink.

    Raises the pyserial exception if the port cannot be opened, so the caller
    can decide whether to fall back to FakeLink.
    """
    if not port or port.lower() == "fake":
        return FakeLink()
    return SerialLink(port)
