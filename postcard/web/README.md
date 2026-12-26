# Flight postcard on the web

The same postcards in a browser, for friends who would rather open a link than
run a program. It is separate from the Pi version, which needs none of this.

- **The browser** draws the postcards and keeps everything personal: the exact
  location, the name on the postcard, and what has flown over.
- **One Cloudflare Worker** checks the invite and passes flights along.
- **A friend's own computer** can fetch the flights, with one pasted command.

## Put it online

You need [Node](https://nodejs.org/) 22 or newer and a Cloudflare account. A free
plan is enough to try it. In the `postcard/web` folder:

```sh
npm install
```

```sh
npx wrangler login
```

```sh
npx wrangler deploy
```

It answers "Not set up yet" until it has an invite code. Make one and copy it:

```sh
node -e "console.log(require('crypto').randomBytes(15).toString('base64url'))"
```

Paste it when this asks:

```sh
npx wrangler secret put INVITE
```

Your invite link is the address, then `/#`, then the code. To use your own
domain, open the Worker in the Cloudflare dashboard, then **Settings**,
**Domains & Routes**, **Add**, **Custom domain**.

When you are done, `npx wrangler logout` removes the access from your computer.
The site stays up.

## After you merge a pull request

Merging does not change the website by itself. To put the changes live, open a
fresh Terminal window and run these one at a time. If you cloned the project
somewhere other than your home folder, change the first line to match.

```sh
cd ~/planeframe-fork/postcard/web
```

```sh
git checkout main
```

```sh
git pull
```

```sh
npm install
```

```sh
npx wrangler deploy
```

If it says you are not logged in, run `npx wrangler login` and deploy again. The
invite code and link stay the same, and friends only need to reload the page.

## For friends

Copy this into a message and put your invite link in the first step. Send the link
only to people you want to let in, since anyone who has it can open the page.

> See the planes flying over you as travel posters:
>
> 1. Open this link: (your invite link)
> 2. Tap **Use my location**, or type a nearby airport's code.
> 3. If planes show up, you are done.
> 4. If you see **Start your flight feed**, follow its steps on a computer and
>    leave that window open. Your phone will show the planes too.
> 5. Moving more than about 10 miles? Pick the new place in **Settings** and copy
>    the new command. In the window that is running, press Control and C, paste it,
>    and press Return.

## Privacy and safety

- Without the invite there is nothing to see: no page, art or flights.
- To lock everyone out, run `npx wrangler secret put INVITE` with a new code. The
  old link and everyone's saved pass stop working at once.
- The browser rounds a location to a tenth of a degree, about 7 miles, before
  sending it. The Worker stores none of it and keeps no request logs. Cloudflare
  itself still sees visitors' internet addresses, as any host does.
- There are no accounts, cookies for tracking or outside scripts. The one cookie
  is the pass that remembers the invite.
- It needs no access to your other sites, databases or repositories. Do not add
  any. An unused domain keeps it furthest from them; a subdomain also works.

## Flight data

Some free flight sources turn away requests from cloud servers like Cloudflare's.
So a visitor's own computer can fetch the planes instead. The page shows one
command to paste into Terminal or PowerShell. Every 20 seconds it asks
[adsb.fi](https://adsb.fi/) for nearby planes and passes the list to the page.
There is nothing to install, and closing the window stops it.

- One feed covers everyone within about 10 miles, phones included.
- The command holds a key that can only send planes for that one rounded spot. It
  cannot open the page, and it lasts 180 days. Changing the invite ends it.
- The command must keep running while people watch.
- Moving more than about 10 miles needs a new command. The page notices, says so,
  and shows it.
- **If the command's window fills with HTML** that says "Just a moment...", your
  domain's bot protection is blocking it. Leave that protection on. Run
  `npx wrangler secret put FEED_SITE` in this folder and paste the Worker's
  original address, which ends in `workers.dev`. Then reload the page and use the
  new command.
- **If the window says it could not resolve the host,** `FEED_SITE` holds the
  wrong text. Set it again with the full `workers.dev` address, or remove it with
  `npx wrangler secret delete FEED_SITE`.

When nobody nearby is running a feed, the Worker tries [adsb.lol](https://adsb.lol/)
(open data, ODbL) and then [FlightPortrait](https://flightportrait.com/network)
(non-commercial use, thinner coverage). If those fail, the page offers the command.

adsb.fi is for personal, non-commercial use. Keep this among friends, ask them
before going further, and keep the credits on the page. Airline names and logos
belong to their owners.

## Two looks

**E-ink look** and **Color look** switch between the two kinds of screen the Pi
version can use. The choice is saved on that device.

**Full screen** opens a new tab with only the postcard. It keeps up with new
planes and follows the look, place and planes picked on the main page. Click it to
fill the whole screen, and again to leave. Opened from a phone's home screen, the
postcard fills the page instead, since there are no tabs there.

## Working on it

`npm run dev` runs it on your computer; put `INVITE="sixteen characters or more"`
in a file named `.dev.vars` first. `npm test` runs the checks. After changing a
shape or a livery, run `python web/make_data.py` from the `postcard` folder.
It redraws the e-ink planes too, which takes a few minutes.
