# Kabar rules

News sources and ranking rules for Kabar, a personal Android news reader. The app reads `rules.json` from here once a day and takes it if its `version` is higher than the one it has.

- `rules.json`: where the headlines come from, who owns each publisher, what makes a story matter, where the article stands on a publisher's page (`reading`), what counts as news about clubs (`nightlife`), and the figures of the economy panel (`figures`).
- `check.py`: asks every source and checks the rules. Run `pip install regex beautifulsoup4 lxml`, then `python3 check.py`.

## How to change the rules

1. Edit `rules.json`. Raise `version` by 1 and set `updated` to today.
2. Run `python3 check.py`. It has to end with `OK`.
3. Commit to `main`.

Keep to these limits, or the app refuses the file and stays on its last good rules:

- In `feeds`, `topic` is `economy`, `global`, `politics` or `law`. Each of the 4 has a feed. The feeds of `nightlife` stand in its own part, because Kabar 1.2 refuses a topic that it does not know.
- Every address starts with `https://`.
- Patterns are regular expressions for ICU, the engine that Android uses. Case is ignored.
- `reading.body` and `reading.drop` are CSS selectors: the part of a page with the article, and the parts inside it to leave out. `reading.noise` is a pattern for lines such as "Baca juga". Without a match for `body` the app takes the part of the page with most text.
- `reading.closed` names publishers whose pages refuse an app (401 or 403). Their articles open as a web page in Kabar.
- `group` of a publisher is `Indonesia` (if left out), `Abroad` or `Club press`: the groups of the check boxes.
- No key, password or personal setting belongs in this repository. It is public.

## Nightlife

A story about clubs is marked by what it can do to a venue in Jakarta or Bali, not by how many outlets tell it, because often only 1 does:

- 100: it can hit every venue here (entertainment tax, closing hours, alcohol ban or tax, a ban, a deadly accident). Signals with 60 points.
- 50: it hits 1 venue or event here (a raid, a licence, a festival that is off), or a deadly accident abroad. 42 to 59 points.
- 20: what others do (openings, crowds, line-ups, rules elsewhere). 10: the rest.

`points` counts for Jakarta and Bali (`here`) and for national rules (`national`), `far` for everywhere else. `rules` names the signals of the part "Rules and raids". Raids in other towns, football players in clubs, seized bottles and Dharma Wanita Persatuan ("DWP") stay out.

## Figures

No free source sends these to an app, so the weekly check writes them, each with its date. The app shows them as they stand here.

- `markets`: `id10` is the yield of Indonesia's 10-year government bond, `brent` the spot price from FRED (`DCOILBRENTEU`). `us10` is a spare: the app reads the newest one from the US Treasury by itself. `day` is the day of the figure, as `2026-12-24`.
- `reports`: inflation (BPS, year on year), growth (BPS, year on year), BI Rate (Bank Indonesia), PMI (S&P Global, manufacturing), trade balance (BPS), foreign reserves (Bank Indonesia). `says` is short: "Nov, was 3.23%".
- Only figures from the institution itself, or from 2 outlets that agree. If in doubt, the old figure stays, with its old date.
