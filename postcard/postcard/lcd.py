"""Driver for 3.5 inch 320x480 LCDs that plug onto the Pi (ILI9486 family).

Waveshare's 3.5inch RPi LCD (A), the many copies of it, and the IPS (B). They
share one wiring and differ only in the start-up values below, which are facts
from the Raspberry Pi kernel's "piscreen" overlay, Waveshare's own overlays, and
the "tft35a" overlay that generic screens come with.
Every command and value is sent as 16 bits, because of a chip on the board.
"""
import time

from PIL import Image, ImageChops

from .panel import PanelError

RST, DC = 25, 24                         # and the first SPI chip select
WIDTH, HEIGHT = 320, 480
CHUNK = 4096                             # what the SPI driver takes at once
SPEED = 16000000

_CURVE_A = (0x0F, 0x32, 0x2E, 0x0B, 0x0D, 0x05, 0x47, 0x75, 0x37, 0x06, 0x10, 0x03, 0x24, 0x20, 0x00)
_CURVE_G = (0x0F, 0x1F, 0x1C, 0x0C, 0x0F, 0x08, 0x48, 0x98, 0x37, 0x0A, 0x13, 0x04, 0x11, 0x0D, 0x00)
MODELS = {
    "g": ((0xF1, (0x36, 0x04, 0x00, 0x3C, 0x0F, 0x8F)),
          (0xF2, (0x18, 0xA3, 0x12, 0x02, 0xB2, 0x12, 0xFF, 0x10, 0x00)),
          (0xF8, (0x21, 0x04)), (0xF9, (0x00, 0x08)), (0xB4, (0x00,)), (0xC1, (0x41,)),
          (0xC5, (0x00, 0x91, 0x80, 0x00)), (0xE0, _CURVE_G), (0xE1, _CURVE_A),
          (0x3A, (0x55,)), (0x11, ())),
    "a": ((0xB0, (0x00,)), (0x11, ()), (0x3A, (0x55,)), (0xC2, (0x44,)),
          (0xC5, (0x00, 0x00, 0x00, 0x00)),
          (0xE0, _CURVE_G),
          (0xE1, _CURVE_A), (0xE2, _CURVE_A)),
    "b": ((0xB0, (0x00,)), (0x11, ()), (0x3A, (0x55,)), (0x21, ()), (0xC0, (0x09, 0x09)),
          (0xC1, (0x41, 0x00)), (0xC5, (0x00, 0x36)),
          (0xE0, (0x00, 0x2C, 0x2C, 0x0B, 0x0C, 0x04, 0x4C, 0x64, 0x36, 0x03, 0x0E, 0x01, 0x10,
                  0x01, 0x00)),
          (0xE1, (0x0F, 0x37, 0x37, 0x0C, 0x0F, 0x05, 0x50, 0x32, 0x36, 0x04, 0x0B, 0x00, 0x19,
                  0x14, 0x0F))),
    "b2": ((0xB0, (0x00,)), (0x11, ()), (0x21, ()), (0x3A, (0x55,)), (0xC2, (0x33,)),
           (0xC5, (0x00, 0x1E, 0x80)), (0xB1, (0xB0,)),
           (0xE0, (0x00, 0x13, 0x18, 0x04, 0x0F, 0x06, 0x3A, 0x56, 0x4D, 0x03, 0x0A, 0x06, 0x30,
                   0x3E, 0x0F)),
           (0xE1, (0x00, 0x13, 0x18, 0x01, 0x11, 0x06, 0x38, 0x34, 0x4D, 0x06, 0x0D, 0x0B, 0x31,
                   0x37, 0x0F))),
}
UPRIGHT, FLIPPED = 0x88, 0x48            # which way the glass is read, for portrait

# A faint fixed pattern hides the bands that 65,000 colors leave in a sky.
_GRAIN = bytes((0, 4, 1, 5, 6, 2, 7, 3, 1, 5, 0, 4, 7, 3, 6, 2))


def to_565(picture):
    """RGB picture to the LCD's own bytes: 5 bits red, 6 green, 5 blue."""
    if picture.size == (HEIGHT, WIDTH):  # wide: turn it onto its side
        picture = picture.transpose(Image.ROTATE_90)
    if picture.size != (WIDTH, HEIGHT):
        raise ValueError("expected a %dx%d picture" % (WIDTH, HEIGHT))
    tile = Image.frombytes("L", (4, 4), _GRAIN)
    grain = Image.new("L", picture.size)
    for x in range(0, WIDTH, 4):
        grain.paste(tile, (x, 0))
    row = grain.crop((0, 0, WIDTH, 4))
    for y in range(4, HEIGHT, 4):
        grain.paste(row, (0, y))
    red, green, blue = picture.convert("RGB").split()
    red, blue = ImageChops.add(red, grain), ImageChops.add(blue, grain)
    green = ImageChops.add(green, grain.point([v // 2 for v in range(256)]))
    # high byte rrrrrggg, low byte gggbbbbb
    high = ImageChops.add(red.point([v & 0xF8 for v in range(256)]),
                          green.point([v >> 5 for v in range(256)]))
    low = ImageChops.add(green.point([(v & 0x1C) << 3 for v in range(256)]),
                         blue.point([v >> 3 for v in range(256)]))
    out = bytearray(WIDTH * HEIGHT * 2)
    out[0::2], out[1::2] = high.tobytes(), low.tobytes()
    return bytes(out)


class LcdHardware:
    """Thin wrapper over the Pi's pins, so tests can swap in a fake."""

    def __init__(self):
        import gpiozero
        import spidev
        self.rst = gpiozero.OutputDevice(RST, initial_value=True)
        self.dc = gpiozero.OutputDevice(DC)
        self.spi = spidev.SpiDev()
        self.spi.open(0, 0)
        self.spi.max_speed_hz = SPEED
        self.spi.mode = 0

    def reset(self, level):
        self.rst.value = level

    def send(self, is_data, data):
        self.dc.value = is_data
        self.spi.writebytes2(data)

    def sleep(self, seconds):
        time.sleep(seconds)

    def release(self):
        self.spi.close()
        self.rst.close()
        self.dc.close()


class Lcd:
    def __init__(self, model="a", flipped=False, hardware=None):
        self.setup, self.turn = MODELS[model], FLIPPED if flipped else UPRIGHT
        self.hw = hardware or LcdHardware()
        self.started = False

    def _command(self, code, data=()):
        self.hw.send(0, bytes((0, code)))
        if data:
            self.hw.send(1, bytes(b for value in data for b in (0, value)))

    def _start(self):
        for level, pause in ((1, .02), (0, .02), (1, .15)):
            self.hw.reset(level)
            self.hw.sleep(pause)
        for code, data in self.setup:
            self._command(code, data)
            if code == 0x11:             # waking up takes a moment
                self.hw.sleep(.25)
        self._command(0x36, (self.turn,))
        self.started = True

    def show(self, picture):
        frame = to_565(picture)
        try:
            if not self.started:
                self._start()
            self._command(0x2A, (0, 0, (WIDTH - 1) >> 8, (WIDTH - 1) & 255))
            self._command(0x2B, (0, 0, (HEIGHT - 1) >> 8, (HEIGHT - 1) & 255))
            self._command(0x2C)
            for i in range(0, len(frame), CHUNK):
                self.hw.send(1, frame[i:i + CHUNK])
            self._command(0x29)
        except OSError as err:
            self.started = False
            raise PanelError("the LCD did not take the picture (%s)" % err) from None

    def release(self):
        self.hw.release()
