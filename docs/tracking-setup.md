# Open and click tracking (optional)

**Tracking is optional and off by default** (`TRACKING_ENABLED=false`). You do not need it to use Polyspan, and you
do not need it to contribute. Leave it off unless you want open or click counts and can run an HTTPS address that
is reachable from the internet.

## What works without tracking

Everything except open and click counts:

- sending personalised email from the sheet, with both safety switches and the typed confirmation;
- duplicate-send prevention: send keys, reservation, the run lock, the last-moment re-check;
- reply and bounce detection, which reads your Gmail and does not use tracking;
- `Merge status` written back to the sheet (`EMAIL_SENT`, `RESPONDED`, `BOUNCED`, ...);
- the `daily` routine, `refresh`, `resend`, `clear-bounced`, `track report` and the scheduled refresh.

With tracking off:
- emails are sent as plain text, exactly your template;
- the `EMAIL_OPENED` status is never set;
- `daily` shows `tracking is OFF`.

## How tracking works

When `TRACKING_ENABLED=true`, each email is sent as plain text (your template) **plus** an HTML copy. That copy
carries a tiny image and, if click tracking is on, rewritten links. Both point at **your** tracking address:

| Path | What it does |
|---|---|
| `/o/<id>.gif` | Records an open, and always returns the same image. |
| `/c/<id>` | Records a click, then redirects only to the link stored for that id. |
| `/healthz` | Returns `ok`. Polyspan checks it before sending. |

The tracking server is `python run.py track serve`.
- It never sends email and never contacts Google.
- It listens on `127.0.0.1:8787` by default (`TRACKING_HOST`, `TRACKING_PORT`), so it is **not** reachable from the
  internet on its own.
- To make it reachable, you need a public **HTTPS** address that forwards to it. You choose how to provide that
  address; Polyspan does not depend on any particular service.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `TRACKING_ENABLED` | `false` | Master switch. Off: no image, no link rewriting, plain-text email only. |
| `TRACKING_BASE_URL` | - | The public address of your tracking server, for example `https://track.example.org`. Required when tracking is on. It must be `https` (plain `http` is accepted only for `localhost`) and must not contain a query, fragment or user name. |
| `TRACKING_CLICKS` | `true` | Once tracking is on, links are also rewritten. Set `false` for opens only, which is recommended. |
| `TRACKING_LINK_DOMAINS` | - | Comma-separated list. If set, only links on these domains are rewritten. |
| `TRACKING_HOST` / `TRACKING_PORT` | `127.0.0.1` / `8787` | Where the server listens. |
| `TRACKING_TRUST_PROXY` | `false` | Honour `X-Forwarded-For`. Enable it only behind a proxy you control. |
| `TRACKING_RATE_LIMIT_PER_MIN` | `120` | Requests per client per minute. |
| `TRACKING_OPEN_MIN_DELAY_SECONDS` | `20` | Opens sooner than this after sending are treated as scanners. |
| `TRACKING_COUNT_SUSPECT_OPENS` | `false` | Whether those suspect opens may set `EMAIL_OPENED`. |
| `TRACKING_DB_PATH` | `data/tracking.db` | The local database (shared with sending history). |

Invalid combinations stop Polyspan with a clear error instead of sending broken mail. Examples: tracking on with no
`TRACKING_BASE_URL`, or a non-HTTPS public address.

## Choosing a public HTTPS address

Any of these can work. Pick one you trust and understand:

- **A tunnel from your computer.** Examples: Tailscale Funnel, Cloudflare Tunnel, ngrok. The tunnel publishes
  `127.0.0.1:8787` at an HTTPS address. Tracking then works only while your computer is on and the tunnel is
  connected.
- **A server or VPS you already run**, with a reverse proxy (for example Caddy or nginx). It terminates HTTPS and
  forwards the requests to the tracking server on your computer, over a VPN or an SSH tunnel.

The tracking server itself must run on the computer that sends, because it looks up each tracking id in the same
database (`TRACKING_DB_PATH`) where the sends are recorded.

Two rules apply whichever you choose:

1. **The address must stay the same.** Already-sent emails keep pointing at the old address forever. A temporary
   address that changes every session breaks the images and links in earlier emails.
2. **Keep the server private apart from those three paths.** It needs no other access from the internet.

## Set it up

1. Start the server and check that it answers locally:
   ```
   python run.py track serve
   ```
   In another terminal, `http://127.0.0.1:8787/healthz` should return `ok`.
2. Publish it at your HTTPS address, using your tunnel's or proxy's own instructions. Check that
   `https://<your-address>/healthz` returns `ok` from outside your network, for example from your phone.
3. In `.env`, set:
   ```
   TRACKING_BASE_URL=https://<your-address>
   TRACKING_CLICKS=false
   TRACKING_ENABLED=true
   ```
   `TRACKING_CLICKS=false` gives opens only.
4. On Windows, you can start the server automatically at logon:
   ```
   powershell -ExecutionPolicy Bypass -File scripts\install_tracker_task.ps1           # shows the plan only
   powershell -ExecutionPolicy Bypass -File scripts\install_tracker_task.ps1 -Install
   ```
5. Run `python run.py daily`. Step 1 should say `tracking is ON (opens only); tracking address: reachable`.

### Example: Tailscale Funnel

This is one way to do step 2, if you already use Tailscale. Funnel must be enabled for your tailnet.

```
tailscale funnel --bg 8787          # publish 127.0.0.1:8787
tailscale funnel status             # shows the https://<machine>.<tailnet>.ts.net address
```

Use that address as `TRACKING_BASE_URL`. To stop publishing: `tailscale funnel --https=443 off`.

## Check it

```
powershell -ExecutionPolicy Bypass -File scripts\install_tracker_task.ps1 -Status
python run.py track report --by tab          # opens appear here once tracked emails are sent
```

## When the address is down

- **Opens only** (`TRACKING_CLICKS=false`): sending is allowed, with a warning. Opens during the outage are simply not
  recorded, and recipients see nothing broken.
- **Click tracking on**: `send` and `daily --send` **refuse to send**, because the links in the emails would be dead.
  Start the tracking server, check that `TRACKING_BASE_URL/healthz` answers, or set `TRACKING_CLICKS=false`.

## Limits to expect

- Gmail loads images through its own proxy. You see **one open per email** at best, and an "open" within about
  20 seconds of sending is treated as a scanner and not counted.
- Apple Mail pre-loads images, which can show an open that no person made.
- Recipients who block images are never counted.
- Tracked emails include HTML, which can make spam filters slightly more suspicious of cold email.
- Tracking only works while your tracking server and its public address are up.

Open counts are an estimate, never proof that someone read an email.

## Turn it off

1. Set `TRACKING_ENABLED=false` in `.env`. Emails go back to plain text only. Past tracking data stays in the database.
2. Optionally remove the logon task: `scripts\install_tracker_task.ps1 -Uninstall`.
3. Stop publishing the address with your tunnel or proxy.
