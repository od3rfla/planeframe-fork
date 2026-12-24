# Flight postcard

A small e-paper picture that turns planes passing over your home into
travel-poster postcards. It runs on a Raspberry Pi Zero W with a Waveshare
4" six-color screen plugged into it.

![Six sample postcards](sample.png)

It stands alone. It needs no ESP32 and no FlightPortrait firmware, app or
art. Every plane is drawn by the code in `postcard/`.

The A320neo and A321neo are true to scale, and Delta's are in the airline's
real livery (`postcard/aircraft.py`). Other aircraft are simpler stand-ins for
now. Airline names and logos belong to their owners; they are here to depict
real aircraft for personal use.

**Status:** tested on a computer with a simulated screen. Not yet run on a
real Pi or a real panel.

## Try it now, without the hardware

You need Python 3.11 or newer, and Pillow:

```sh
cd postcard
python3 -m pip install pillow
python3 -m postcard demo
```

Open the pictures in the `demo` folder. To run everything except the screen:

```sh
python3 -m postcard password
python3 -m postcard run --no-screen
```

Then open <http://localhost:8080> and enter your location.

## Parts

- Raspberry Pi Zero W, with a 2x20 pin header fitted
- Waveshare 4inch e-Paper HAT+ (E): 400x600, Spectra 6, *with* its driver board
- microSD card and a 5 V micro USB supply

## Set up the Pi

1. In Raspberry Pi Imager choose **Raspberry Pi OS Lite (32-bit)**. In its
   settings add your Wi-Fi (2.4 GHz), your time zone, and an SSH key.
2. **Unplug the Pi** before fitting the screen board onto the pins.
3. Copy this `postcard` folder to the Pi and run, from inside it:

   ```sh
   sudo sh deploy/install.sh
   ```

4. Check the screen. You should see six labeled color bars, with "TOP LEFT"
   in the top left corner:

   ```sh
   sudo postcard test-screen
   ```

5. Choose a password for the control page, then start:

   ```sh
   sudo postcard password
   sudo systemctl start postcard
   ```

6. On your phone, on the same Wi-Fi, open `http://<the Pi's name>.local:8080`.
   In Safari, Share > Add to Home Screen makes it feel like an app.

If something is wrong: `journalctl -u postcard -n 50`.

## Reuse the drawings

`designs/` has every true-to-scale aircraft as SVG (sharp at any size, in the
airline's own colors) and as transparent PNG in the six inks. To remake them:

```sh
python3 -m postcard export
```

## How it behaves

- It checks for planes once a minute and keeps 30 days of sightings.
- It draws on the schedule you pick, and rests during quiet hours. Each new
  postcard favors close passes and aircraft types it rarely sees.
- The screen always gets at least 3 minutes between refreshes.

## Security and privacy

- **Use a password you use nowhere else.** The page is plain `http`, so
  someone already on your Wi-Fi could capture it.
- **Do not open a router port to it.** It refuses visitors from public
  addresses as a backstop, but that is not a substitute. For access away
  from home use a private VPN such as Tailscale.
- The page has a login limit, blocks other websites from pressing its
  buttons, and treats all flight data as untrusted text.
- The service runs as its own limited user and makes no remote updates to
  itself. Keep the Pi's own software up to date.
- adsb.fi sees your home's internet address and a location rounded to 0.1
  degree (up to about 8 km off). Your exact location stays on the Pi.
  FlightPortrait is only asked about flight numbers, airports and airlines.

## Flight data

- **Live positions:** [adsb.fi](https://adsb.fi/), for personal
  non-commercial use, with credit. Its limit is one request a second; this
  makes one a minute.
- **Routes and names:** (c) [FlightPortrait network](https://flightportrait.com/network)
  feeders and credited sources, ODbL 1.0.

To use other providers, replace the one class in `postcard/source.py`.

## Tests

```sh
python3 -m unittest
```

## Licenses

Code: Apache-2.0, like the rest of this repository. The screen setup sequence
in `postcard/panel.py` comes from Waveshare (notice in that file). Fonts:
Bebas Neue and Barlow Condensed, SIL Open Font License (in `postcard/fonts`).
