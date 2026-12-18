# steam-free-activator

Cloud-hosted clone of the SteamDB "Free Packages" flow: logs in with your
Steam session cookies, opens https://steamdb.info/freepackages/, clicks
"Activate these packages now" and lets the page's rate-limited loop run until
every free game / demo / DLC / soundtrack is in your library.

Same shape as [raffle-joiner-v2](https://github.com/Or3nges/raffle-joiner-v2):
headful Chrome on Xvfb on GitHub's free runners, hourly cron + manual dispatch,
marathon model with cancel-in-progress.

## Secrets
- `STEAM_COOKIES` — your Steam session cookie string
  (`steamLogin=...; steamLoginSecure=...; browserid=...; steamLang=...`).

## Run
Actions tab -> "Steam free-packages activator" -> Run workflow, or wait for the
hourly cron (minutes 17/47).
