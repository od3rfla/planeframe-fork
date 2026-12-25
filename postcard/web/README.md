# Flight postcard on the web

The same postcards in a browser, for friends who would rather open a link than
run a program. It is separate from the Pi version, which needs none of this.

- **The browser** draws the postcards and keeps everything personal: the exact
  location, the name on the postcard, and what has flown over.
- **One Cloudflare Worker** checks the invite and fetches flights.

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

To update it later, run `git pull` and `npx wrangler deploy` again. When you are
done, `npx wrangler logout` removes the access from your computer.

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

[adsb.fi](https://adsb.fi/) allows **personal, non-commercial use** and one request
a second. All visitors share one queue that stays under that, and people near
each other share one answer. Ask adsb.fi before sharing this beyond a few friends,
and keep the credits on the page. Airline names and logos belong to their owners.

## Working on it

`npm run dev` runs it on your computer; put `INVITE="sixteen characters or more"`
in a file named `.dev.vars` first. `npm test` runs the checks. After changing a
shape or a livery, run `python web/make_data.py` from the `postcard` folder.
