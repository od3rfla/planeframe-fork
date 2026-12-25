"""Driver for the Waveshare 4inch e-Paper HAT+ (E), 400x600, Spectra 6. The
3.6inch (E) uses the same code.

Register values and order are ported from Waveshare's epd4in0e.py
(github.com/waveshareteam/e-Paper, commit d28b3c4), distributed under this
notice:

  Permission is hereby granted, free of charge, to any person obtaining a copy
  of this software and associated documentation files (the "Software"), to deal
  in the Software without restriction, including without limitation the rights
  to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
  copies of the Software, and to permit persons to whom the Software is
  furnished to do so, subject to the following conditions: The above copyright
  notice and this permission notice shall be included in all copies or
  substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS",
  WITHOUT WARRANTY OF ANY KIND.

Unlike the original, waiting for the screen has a time limit, and the screen
is always powered back down, even after an error.
"""
import logging
import time

log = logging.getLogger("postcard.panel")

RST, DC, BUSY, PWR = 17, 25, 24, 18     # HAT+ pins, plugged straight onto a Pi
FRAME_BYTES = 400 * 600 // 2

SETUP = (
    (0xAA, (0x49, 0x55, 0x20, 0x08, 0x09, 0x18)),
    (0x01, (0x3F,)),
    (0x00, (0x5F, 0x69)),
    (0x05, (0x40, 0x1F, 0x1F, 0x2C)),
    (0x08, (0x6F, 0x1F, 0x1F, 0x22)),
    (0x06, (0x6F, 0x1F, 0x17, 0x17)),
    (0x03, (0x00, 0x54, 0x00, 0x44)),
    (0x60, (0x02, 0x00)),
    (0x30, (0x08,)),
    (0x50, (0x3F,)),
    (0x61, (0x01, 0x90, 0x02, 0x58)),   # 400 x 600
    (0xE3, (0x2F,)),
    (0x84, (0x01,)),
)


class PanelError(Exception):
    pass


class PiHardware:
    """Thin wrapper over the Pi's pins, so tests can swap in a fake."""

    def __init__(self):
        import gpiozero
        import spidev
        self.rst = gpiozero.OutputDevice(RST)
        self.dc = gpiozero.OutputDevice(DC)
        self.pwr = gpiozero.OutputDevice(PWR)
        self.busy = gpiozero.DigitalInputDevice(BUSY, pull_up=False)
        self.spi = spidev.SpiDev()

    def open(self):
        self.pwr.on()
        self.spi.open(0, 0)
        self.spi.max_speed_hz = 4000000
        self.spi.mode = 0

    def close(self):
        self.spi.close()
        self.rst.off()
        self.dc.off()
        self.pwr.off()

    def reset(self, level):
        self.rst.value = level

    def send(self, is_data, data):
        self.dc.value = is_data
        self.spi.writebytes2(data)

    def ready(self):                    # the line is low while busy
        return bool(self.busy.value)

    def sleep(self, seconds):
        time.sleep(seconds)

    def release(self):
        for pin in (self.rst, self.dc, self.pwr, self.busy):
            pin.close()


class Panel:
    def __init__(self, hardware=None):
        self.hw = hardware or PiHardware()

    def _command(self, code, data=()):
        self.hw.send(0, bytes([code]))
        if data:
            self.hw.send(1, bytes(data))

    def _wait(self, what, limit):
        waited = 0.0
        while not self.hw.ready():
            if waited >= limit:
                raise PanelError("screen stayed busy during %s; check the cable" % what)
            self.hw.sleep(0.02)
            waited += 0.02
        self.hw.sleep(0.2)

    def show(self, frame):
        if len(frame) != FRAME_BYTES:
            raise PanelError("wrong frame size: %d" % len(frame))
        self.hw.open()
        try:
            for level, pause in ((1, 0.02), (0, 0.002), (1, 0.02)):
                self.hw.reset(level)
                self.hw.sleep(pause)
            self._wait("start-up", 10)
            for code, data in SETUP:
                self._command(code, data)
            self._wait("setup", 10)
            self._command(0x10, frame)
            self._command(0x04)
            try:
                self._wait("power on", 10)
                self._command(0x06, (0x6F, 0x1F, 0x17, 0x27))
                self.hw.sleep(0.2)
                self._command(0x12, (0x00,))
                self._wait("refresh", 90)
            finally:
                self._command(0x02, (0x00,))
            self._wait("power off", 10)
            self._command(0x07, (0xA5,))        # deep sleep
            self.hw.sleep(2)
            log.info("screen updated")
        finally:
            self.hw.close()


    def release(self):
        self.hw.release()


class Screens:
    """Whichever screen the settings name. The two kinds share pins, so one is
    let go before the other is touched."""

    def __init__(self):
        self.key = self.now = None

    def select(self, s):
        lcd = s["screen"] == "lcd"
        key = ("lcd", s["lcd_model"], s["lcd_turn"]) if lcd else ("eink",)
        if key != self.key:
            if self.now:
                self.now.release()
            self.key = self.now = None
            if lcd:
                from .lcd import Lcd
                self.now = Lcd(s["lcd_model"], s["lcd_turn"] == "flipped")
            else:
                self.now = Panel()
            self.key = key
        return self.now


class NoPanel:
    """Stands in when there is no screen: the picture is only saved."""

    def show(self, frame):
        log.info("no screen attached; picture saved only")
