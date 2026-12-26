# Flight postcard

A small e-paper picture that turns planes passing over your home into
travel-poster postcards. It runs on a Raspberry Pi Zero W with a small screen
plugged into it: six-color e-ink, or a full-color LCD.

![Sixteen sample postcards](sample.png)

The same postcards on an LCD:

![Six sample postcards in full color, four tall and two wide](sample-lcd.png)

## Which way should I use?

| You want to | Use | You need |
| --- | --- | --- |
| Watch planes on your own computer | [The laptop way](#try-it-on-a-laptop) | Git, Python and Terminal |
| Share it with friends by link | [The website way](web/README.md) | A Cloudflare account and Node |
| Open a link a friend sent you | [Steps for friends](web/README.md#for-friends) | A browser, and maybe one pasted command |
| Update the website after merging a pull request | [The five commands](web/README.md#after-you-merge-a-pull-request) | Terminal |
| Put it on a shelf | [The Raspberry Pi](#parts) | A Pi Zero W and a screen |

Each one works without the others.

## What it draws

The project stands alone. It needs no ESP32 and no FlightPortrait firmware, app or
art. Every plane is drawn by the code in `postcard/`.

**True to scale:** 52 aircraft.

- **Airbus:** A220-100 and -300; A300-600; A319, A320, A321 and neos; A330-200,
  -300 and -900neo; A350-900 and -1000; A380.
- **Boeing:** 717; 737-700, -800, -900ER, MAX 8 and MAX 9; 747-400, 747-8 and
  its freighter; 757-200 and -300; 767-300 and -400ER; 777-200 and -300ER; 787-8,
  -9 and -10; MD-11.
- **Regional:** Embraer E145, E170, E175 and E195-E2; CRJ200, CRJ700 and CRJ900.
- **Private:** a Cessna Citation X, which also stands in for similar jets.
- **Small:** a Cessna 172, which also stands in for the 150, 152, 182 and 206;
  a Cessna 180, also used for the 185;
  a Cirrus SR22, also used for the SR20; a Pilatus PC-12; a
  Grand Caravan; a Piper Cherokee, also used for the Warrior and Archer; a Beechcraft
  Bonanza with either tail; and a King Air 350, also used for the 200.
- **Helicopters:** a Robinson R44, also used for the R66; and a Bell 407, also
  used for the JetRanger.

**Real liveries:** 73 airlines, plus four regional brands, a generic
private jet and one paint scheme for each small plane and helicopter.

- **United States:** American, Delta, United, Southwest, Frontier, JetBlue,
  Alaska, Hawaiian, Allegiant, Breeze, Sun Country and JSX, with American Eagle,
  Delta Connection and United Express.
- **Everywhere else:** British Airways, Virgin Atlantic, Aer Lingus, Air France,
  KLM, Lufthansa, Discover, SWISS, Icelandair, Turkish Airlines, Emirates, Qatar
  Airways, Singapore Airlines, ANA, Japan Airlines, Korean Air, Air China,
  China Airlines, EVA Air, Cathay Pacific, Air New Zealand, Aeromexico,
  Volaris, Avianca, Copa, LATAM, Caribbean, TAP, Iberia, Austrian, Etihad, Air
  India, Air Premia, Finnair, Air Europa, La Compagnie, EgyptAir, Ethiopian,
  Kenya Airways, Philippine Airlines, STARLUX, Qantas, ZIPAIR,
  Porter, WestJet, SAS, ITA Airways, El Al, Vietnam Airlines, China Eastern,
  China Southern, French bee, Fiji Airways, Brussels
  Airlines, Royal Air Maroc, Royal Jordanian, Saudia, Air Canada and Air Canada Express.
- **Cargo:** UPS, FedEx and Atlas Air.

Republic, SkyWest and Mesa fly for several airlines, so they wear the colors of
whoever sold the ticket. Every Frontier tail has a different animal; ours all
carry Grizwald the Bear. JetBlue and Icelandair planes come in several paint
schemes; ours all wear one. Horizon wears Alaska's colors, as does SkyWest when
Alaska sold the ticket. Hawaiian flies under Alaska's callsign, so it is known by
its aircraft: the A330, A321neo and 717. Alaska's 787s wear their own aurora
paint. Sun Country and Atlas also fly planes painted for Amazon
and DHL, which are drawn in Sun Country's and Atlas's own colors. Other
airlines get the right shape with a plain colored tail, and other aircraft get
a simpler drawing.

Shapes live in `postcard/shapes.py` and paint in `postcard/liveries.py`. They
combine on their own, so a new livery fits every shape that airline flies.
Airline names and logos belong to their owners; they are here to depict real
aircraft for personal use.

**Status:** tested on Linux with a simulated screen. Not yet run on a
real Pi or a real panel.

## Try it on a laptop

No screen, Pi or password needed. You need [Git](https://git-scm.com/downloads)
and [Python](https://www.python.org/downloads/) 3.9 or newer.

### Mac (and Linux)

Open Terminal. The first time:

```sh
git clone https://github.com/od3rfla/planeframe-fork.git
cd planeframe-fork/postcard
python3 -m venv .venv
.venv/bin/pip install pillow
.venv/bin/python -m postcard laptop
```

After that, from the folder that holds `planeframe-fork`:

```sh
cd planeframe-fork/postcard
git pull
.venv/bin/python -m postcard laptop
```

### Windows

Open PowerShell or Command Prompt. The first time:

```bat
git clone https://github.com/od3rfla/planeframe-fork.git
cd planeframe-fork\postcard
py -m venv .venv
.venv\Scripts\python -m pip install pillow
.venv\Scripts\python -m postcard laptop
```

After that, from the folder that holds `planeframe-fork`:

```bat
cd planeframe-fork\postcard
git pull
.venv\Scripts\python -m postcard laptop
```

### Once it is running

1. Your browser opens the control page. If not, go to <http://localhost:8080>.
2. Open **Settings** and enter your latitude and longitude. West and south are
   negative.
3. Save, and wait a few seconds for flights to appear.
4. Open **Now** and press **Show** beside a flight. Or set **New postcard every**
   to **Live** in Settings, then press **Borderless view**.

Press Ctrl+C in the terminal to stop. Only your own computer can open this
page. Settings are kept in `.postcard` in your home folder; delete that folder
to start over.

To save sixteen sample postcards into a `demo` folder instead, end the last
command with `demo` in place of `laptop`.

### If something goes wrong

- **"This Python has no security certificates" (Mac):** stop the app, run this
  once, then start it again:

  ```sh
  open /Applications/Python\ 3*/Install\ Certificates.command
  ```

- **Nothing new is drawn in the evening:** quiet hours run from 22:00 to 07:00
  unless you change them. Set both to the same time to turn them off.
- **"Address already in use":** something else is using port 8080. Add
  `--port 8090` to the end of the command.

## Parts

- Raspberry Pi Zero W, with a 2x20 pin header fitted
- One screen that plugs onto the Pi:
  - **E-ink:** Waveshare 4inch or 3.6inch e-Paper HAT+ (E), 400x600, Spectra 6,
    *with* its driver board. Waveshare drives both with the same code.
  - **LCD:** a 3.5 inch, 320x480 screen with the ILI9486 chip: the generic kind
    (Hosyond and others) or Waveshare's 3.5inch RPi LCD (A) or (B). It must be
    the SPI kind, not HDMI.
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
   in the top left corner. Use the line for your screen:

   ```sh
   sudo postcard test-screen
   sudo postcard test-screen --screen lcd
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
python3 -m postcard export            # all of them, which takes minutes
python3 -m postcard export qatar      # just one airline, or a shape such as A359
```

## Choose the screen

Under **Look** in Settings, pick e-ink or LCD and save. The postcard
on show is redrawn in the new style. Pick the one that is really plugged in,
and unplug the Pi before swapping them.

**Shape** makes the postcard tall or wide on either screen, and **Which way up**
turns it over to suit how the screen is mounted.

If an LCD looks wrong:

- **White, or colors like a photo negative:** try another **LCD model**.
- **Upside down:** change **Which way up**.

Do not install the "LCD-show" driver that comes with these screens. The app
talks to the LCD itself, and that driver takes over the same pins.

An LCD goes black in quiet hours. Most of these have a backlight that cannot be
switched off, so a faint glow remains. Touch is not used.

## Choose what it draws

- **Live** draws planes as they pass: at most every 2 minutes on a laptop, and
  every 3 on e-ink, which is the shortest gap Waveshare recommends. An LCD uses
  2 minutes too.
  It waits until a plane is overhead or as close as it will get.
- **Special planes come first.** Widebodies count most, then airlines and
  aircraft types that rarely fly over you. It learns what is common from its own
  last 30 days, so give it a few days to settle. On an LCD, a much more special
  plane can cut in after 30 seconds. An airline
  with no livery here gets no head start: its plain white plane only comes up when
  nothing painted is waiting.
- **First time seen.** The first time an airline or aircraft type ever flies
  over, its postcard gets a red tag, such as "First Emirates". These start after
  three days, once it knows your regulars.
- **Today's best catch.** In Live mode, after ten minutes with nothing new, it
  brings back the most special flight since midnight. It gets a gold tag, and says when
  you saw it. The next live plane replaces it. On an ordinary day with no big
  jets, rare airlines or firsts, the last plane stays up.
- **Or pick one yourself.** The **Now** page lists every flight overhead, most
  special first. **Show** puts one on the screen for five minutes.
- **Airport and direction** keep only flights arriving at, departing from, or
  using one airport. It checks the flight number's known routes and whether
  the plane is climbing or descending. It is a good guess, not a certainty,
  and flights with no known route only count when they are low, near the
  airport and lined up with it.
- **Lowest and highest height** use the plane's height at its closest point.
- **Borderless view** opens only the picture, sized like the LCD, and keeps it up
  to date. Drag it to any small screen and click it for full screen; click again
  to leave. Browsers insist on a title bar until then.

## What the postcard says

1. The far end of the trip, in large letters
2. The full route
3. Airline, flight number, aircraft and height
4. When the plane was there, in the time zone of the computer or Pi

A wide postcard puts the large letters on the left and the rest in a column on
the right.

When a city has several airports, the route names the one in use, such as "New
York (JFK)". The list of those cities is in `postcard/cities.py`.

The flight number is the one on the ticket, such as AA1612, when the airline's
code is known. Otherwise it is the plane's own callsign. If no route is known,
the airline and aircraft take the first two lines.

The data credits are on the control page. If you show
the postcards to the public, keep those credits with them.

## See what it is doing

The top of the **Now** page says when it last looked, what is on the screen, what
happens next, which flight is likely to come up, and what it is looking for. It
updates every few seconds. **Recent activity** lists the last dozen things it did
since it started.

## How it behaves

- It checks for planes once a minute, or every 20 seconds in Live, and keeps
  30 days of sightings.
- It draws on the schedule you pick, and rests during quiet hours.
- Routes are a best guess from each flight number's history. Ones that could
  not pass over you are thrown out; if none fit, the poster names the airline.
- An e-ink screen always gets at least 3 minutes between refreshes.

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
  makes at most three a minute.
- **Routes and names:** looked up once for each new flight, a few at a time,
  and again when it is drawn. (c) [FlightPortrait network](https://flightportrait.com/network)
  feeders and credited sources, ODbL 1.0.

To use other providers, replace the one class in `postcard/source.py`.

## Tests

```sh
python3 -m unittest
```

A few tests draw every design and take minutes. After changing one airline's
paint, draw only that one:

```sh
ONLY=qatar python3 -m unittest
```

## Licenses

Code: Apache-2.0, like the rest of this repository. The screen setup sequence
in `postcard/panel.py` comes from Waveshare (notice in that file). Fonts:
Bebas Neue and Barlow Condensed, SIL Open Font License (in `postcard/fonts`).

Airline names, logos and liveries are trademarks of their owners. They are here
only to identify real aircraft, are not covered by the Apache license, and imply
no endorsement. `postcard/marks.json` holds simplified outlines taken from
[Soaring Symbols](https://github.com/soaring-symbols/soaring-symbols) and, for
FedEx, [Simple Icons](https://github.com/simple-icons/simple-icons). JSX, Discover, Sun
Country and Air Premia were traced from their published logos. A few plain
words are set in Open Sans (SIL Open Font License). Alaska's tail was traced
from the paint of a flight simulator model, so check its terms before reusing
that one elsewhere. Hawaiian's tail, flowers and lei, Copa's globe, the Philippine
sun, the Qantas kangaroo, Caribbean's tail, EgyptAir's falcons, and the names of
ZIPAIR, Porter, Caribbean and La Compagnie were traced from photographs, which
are not included. "Philippines" is set in Liberation Sans and
"Frenchbee" in Figtree (both SIL Open Font License).
