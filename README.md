<p align="center">
  <a href="https://mki002.github.io/groschen-app/">
    <img src="docs/readme/hero.png" width="100%" alt="Groschen. Know what's left until payday. Self-hosted finance that sorts itself and talks to no one but your bank.">
  </a>
</p>

<p align="center">
  <a href="https://mki002.github.io/groschen-app/"><b>Try the live demo</b></a>
  &nbsp;·&nbsp; <a href="#install">Install</a>
  &nbsp;·&nbsp; <a href="#on-your-phone">Android app</a>
  &nbsp;·&nbsp; <a href="#what-leaves-your-server">Privacy</a>
  &nbsp;·&nbsp; <a href="docs/banks.md">Banks</a>
</p>

**Groschen** is a finance app you run yourself. It fetches your transactions from your bank,
works out what each one was, and answers the question most money apps leave to you and a
calculator: how much is really left until the next salary.

It is one Docker container. There is no cloud account, no subscription and no telemetry. The
sorting is done by a small language model that ships inside the image and runs on your CPU.

<sub>The name: a Groschen was Germany's ten-pfennig coin. Small change, counted properly.</sub>

<p align="center">
  <img src="docs/readme/tour.webp" width="100%" alt="A walk through Groschen: the start screen, the overview, the flow of the money, transactions, fixed costs as an orbit, the depot, and amounts being hidden.">
</p>

<sub>Sixteen seconds of the real app. Every person, employer and amount on this page is made up; it is the same sample data the <a href="https://mki002.github.io/groschen-app/">live demo</a> runs on.</sub>

## What's left until payday

The first number you see is the one you opened the app for. Groschen knows when your salary
lands and which fixed costs are still due before the next one, so rent and subscriptions are
already taken out of it. Below it runs a strip of days from the last payday to the next, with
every charge that is still to come.

Under that sit the few things worth a look: a subscription that got pricier, a month that ran
hot, guesses Groschen would like you to confirm. Everyday shopping stays out of it.

![The Overview: 5,170.65 € available until payday, 28 days to go, 14 payments still to come, and three hints worth a look](docs/readme/payday.png)

## It sorts itself

Your bank writes `VISA MCDONALDS 01234`. Groschen writes McDonald's, Restaurants & cafés, with
the logo next to it.

Three things do that work, in this order: your own corrections and rules, a built-in list of
about 10,000 shops and services from Germany, the rest of Europe and the US, and a small
multilingual model for whatever is left. Every correction teaches it, and similar transactions
follow along. What it isn't sure about goes to a review queue where one click accepts the guess.

It also knows what isn't spending. Money moved to your own savings account or broker counts as
saved or invested. A refund cancels out the purchase it belongs to. A transfer between two of
your own accounts is one grey line, not an expense and an income.

![Transactions with brand logos, readable merchant names and a category on every line](docs/readme/transactions.png)

About 3,250 brands show their logo, all of them built into the image. For the rest you can drop
in your own picture and Groschen crops and colours it to match.

## Where the money went

A whole period in one picture: what came in on the left, what became of it on the right. Follow
a band with the pointer, click it for the transactions behind it.

![Income flowing into what was invested, put aside and spent, category by category](docs/readme/flow.png)

The same months also come as a timeline, and as a year of days where every square is one day of
spending.

![A year in days: one square per day, from grey for nothing to glowing yellow for the priciest](docs/readme/year.png)

## Fixed costs that keep themselves up to date

Nobody types a subscription in here. Groschen finds the recurring payments in your history and
then keeps an eye on them. It says so when one gets more expensive, stops, starts, or comes back
after a pause, and what that does to your year.

![What changed: a new subscription, one that came back after a pause, one that stopped, one that got more expensive](docs/readme/changes.png)

The same costs as an orbit, where each payment circles toward the day it is due, or as a plain
calendar.

<p align="center">
  <img src="docs/readme/orbit.png" width="49%" alt="Fixed costs as an orbit, one ring per rhythm">
  <img src="docs/readme/calendar.png" width="49%" alt="Fixed costs on a month calendar">
</p>

## A depot without the flattering maths

Most portfolio charts go up because you keep paying in. Groschen leaves your pay-ins out unless
you ask for them, so the line shows what the market did and the bars show what each month earned
or lost.

![Depot value over ten months with the gain or loss of each month underneath](docs/readme/depot.png)

Behind the tabs: money-weighted and time-weighted return, drawdown, a heatmap of monthly returns
and a page for every ETF. The forecast runs 800 simulated futures in your browser and tells you
how many of them end below what you paid in. Savings plans are found from your transactions, with
nothing to set up.

<p align="center">
  <img src="docs/readme/forecast.png" width="49%" alt="Forecast: where the depot could be in ten years, with a bad and a good case">
  <img src="docs/readme/plans.png" width="49%" alt="Savings plans Groschen found by itself, with every payment as a coin">
</p>

## Hide the numbers

Someone looking over your shoulder, or you want to share your screen? The eye in the corner
turns every amount into blurred nines with the right number of digits. The page keeps its shape
and gives nothing away.

<p align="center">
  <img src="docs/readme/hide.webp" width="100%" alt="Clicking the eye blurs every amount on the page, clicking again brings them back">
</p>

## On your phone

The web app fits a phone as it is. For Android there is also a native app, written in Kotlin
and Jetpack Compose and not a web page in a frame. It opens with your fingerprint, syncs your
bank, and updates itself from this repository's releases.

![Transactions, the Overview and Investments on a phone](docs/readme/phones.png)

Open the [latest Android release](https://github.com/MKI002/groschen-app/releases?q=android&expanded=true)
on your phone and tap the APK, then type your server's address. Android 11 or newer. How the
fingerprint login and the updates work, and how to build it yourself, is in
[`android/README.md`](android/README.md).

## What leaves your server

![Groschen on your server talks to your bank; justETF and the European Central Bank are off until you switch them on; everything else is refused](docs/readme/network.png)

This is enforced, not promised. A guard inside the app sits in front of every name lookup and
every connection the process makes, and refuses whatever is not on the list. Each connection it
did make is in a log you can read under **Settings → Export & privacy**. Before an image is
published, a self-test inside it confirms that the guard blocks the internet.

- The bank PIN is stored encrypted. Its key lives in the data folder as `secret.key` and is
  never part of a backup. The app password is an Argon2 hash.
- No update checks, analytics, web fonts or map tiles. Fonts, icons, logos and charts are in
  the image.
- One thing your browser may load from outside, not the server: if you drag a logo in from
  Google Images, the browser fetches that one picture so it can be cropped.
- Nothing secret lives in this repository. GitHub builds the image from the code alone.
- Don't forward port 8420 on your router. From outside, use Tailscale or WireGuard.

## Install

Groschen is one image, `ghcr.io/mki002/groschen-app:latest`, for 64-bit Intel and AMD machines.
It needs a port and a data folder. Everything else is set up in the browser: the first start
opens a wizard for your login, your country and currency, and your bank.

Any Docker host will do: a Linux box, a Synology or QNAP NAS, Unraid, Portainer, TrueNAS.

**Docker Compose.** Save [`docker-compose.yml`](docker-compose.yml) in a new folder and run:

```bash
docker compose up -d
```

**Or docker run:**

```bash
docker run -d --name groschen --restart unless-stopped \
  -p 8420:8420 -v /path/to/groschen-data:/data \
  -e TZ=Europe/Berlin -e PUID=1000 -e PGID=1000 \
  --cap-drop=ALL --cap-add=CHOWN --cap-add=SETUID --cap-add=SETGID \
  --cap-add=DAC_READ_SEARCH --cap-add=FOWNER \
  --security-opt=no-new-privileges:true --memory=1g \
  ghcr.io/mki002/groschen-app:latest
```

Then open `http://your-server:8420`.

| Setting | What it is | Default |
| --- | --- | --- |
| Port `8420` | The web page. | |
| Volume `/data` | Database, the key that protects your bank PIN, and nightly backups. Back this up. | |
| `TZ` | Time zone for the sync and backup schedule. | `Europe/Berlin` |
| `PUID` / `PGID` | The user and group the app runs as. Use the owner of your data folder (`id -u`, `id -g`). | `99` / `100` |

The container starts as root only long enough to take ownership of the data folder, then runs as
`PUID:PGID`. The capability flags drop every other privilege and cap memory at 1 GB. In everyday
use it sits well below that: the model takes about 300 MB for a few seconds after a sync and
then unloads.

<details>
<summary><b>Unraid</b></summary>

1. Copy [`unraid/groschen.xml`](unraid/groschen.xml) to
   `/boot/config/plugins/dockerMan/templates-user/my-Groschen.xml`, then **Docker → Add Container**
   and pick **Groschen** as the template. Or fill in the form by hand:

   | Field | Value |
   | --- | --- |
   | Repository | `ghcr.io/mki002/groschen-app:latest` |
   | Port | container `8420`, host `8420` |
   | Path | container `/data`, host `/mnt/user/appdata/groschen` |
   | Icon URL | `http://your-server:8420/icon.png` (your server's name or IP) |
   | Extra Parameters | `--cap-drop=ALL --cap-add=CHOWN --cap-add=SETUID --cap-add=SETGID --cap-add=DAC_READ_SEARCH --cap-add=FOWNER --security-opt=no-new-privileges:true --memory=1g --cpu-shares=256` |

2. The defaults `PUID=99` and `PGID=100` are Unraid's nobody:users, so nothing else to set.
3. The app serves its own logo for the Icon URL. If the Docker tab shows a question mark because
   the container wasn't running yet, click **Edit** on Groschen and **Apply** once more.

</details>

<details>
<summary><b>Build the image yourself</b></summary>

```bash
git clone https://github.com/MKI002/groschen-app.git && cd groschen-app
docker build -t groschen:local .
```

Then use `groschen:local` instead of the image name above.

</details>

<details>
<summary><b>Look around first, without a bank</b></summary>

The quickest way is the [live demo](https://mki002.github.io/groschen-app/): the real web app in
your browser on recorded sample data. Clicks work, changes are not kept, and no server or bank
is involved.

To run the whole thing yourself, Groschen ships with a made-up person, two years of invented
transactions and a small depot:

```bash
mkdir demo-data
docker run --rm -v "$PWD/demo-data:/data" ghcr.io/mki002/groschen-app:latest python -m groschen.demo
docker run --rm -p 8420:8420 -v "$PWD/demo-data:/data" ghcr.io/mki002/groschen-app:latest
```

Open http://localhost:8420, create a login, and skip the bank step.

</details>

## Your bank

**In Germany**, Groschen talks to your bank over FinTS, read-only, and fetches balances,
transactions and, where the bank offers it, your depot. ING, the Sparkassen, Volks- and
Raiffeisenbanken, Deutsche Bank, Postbank, Commerzbank, comdirect, DKB, Consorsbank and
HypoVereinsbank are built in; pick yours by name, Bankleitzahl or IBAN. You need a free FinTS
product ID once, and until it arrives you can import files.

**Anywhere else**, export a CSV in your online banking and drop it in. Groschen reads the common
layouts by itself. For one it has never seen, it shows the first rows and asks once which column
is the date and which the amount. Pick your country and home currency on first start; money in
other currencies is converted with the European Central Bank's daily rates if you switch that on,
and the original amount stays visible.

The table of banks, how approvals and TANs work, the 90-day login and how to get older history
in: [`docs/banks.md`](docs/banks.md).

## Updates

Every change to `main` is tested and built by GitHub Actions. The image is published only if the
tests pass and the self-test inside the finished image loads the model, sorts sample texts and
confirms the network guard holds.

- Back up the data folder first.
- Pull the new image and recreate the container: `docker compose pull && docker compose up -d`,
  or **Check for updates** in Unraid, Portainer and the like. The database upgrades itself on
  start.
- Every build is also tagged with its date and commit, for example `2026.09.27-1a2b3c4`. To roll
  back, use that tag instead of `latest`.
- The app never updates itself. Base images, Python packages and GitHub Actions are pinned to
  exact versions and hashes, and change only through a reviewed pull request.

## Before you install

- Only ING has been used with a real account so far. The other German banks follow what each
  bank publishes about its FinTS access and CSV layout. If yours refuses, Settings shows what
  the bank said, and an issue here with that message helps.
- There is one login. Groschen is made for one person or one household, not for a team.
- No ARM image yet, so no Raspberry Pi.
- One dark design. There is no light mode.
- English and German.

## Working on it

Python 3.12 and FastAPI behind, React in front with no router and no chart library, Kotlin for
Android. Setup, the checks to run and a map of the code are in
[`docs/development.md`](docs/development.md).

## License

Copyright © 2026 MKI002. Groschen is free software under the
[GNU Affero General Public License v3.0](LICENSE): you may use, change and share it, and a copy
you share or run for others must stay open source under the same licence and keep the credit
to the author (see [NOTICE](NOTICE)). Brand logos come from Simple Icons (public domain) and
belong to their owners; see [the logo notice](frontend/src/data/logos/NOTICE.md).
