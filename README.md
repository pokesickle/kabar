# Kabar rules

News sources and ranking rules for Kabar, a personal Android news reader. The app reads `rules.json` from here once a day and takes it if its `version` is higher than the one it has.

- `rules.json`: where the headlines come from, who owns each publisher, what makes a story matter, and where the article stands on a publisher's page (`reading`).
- `check.py`: asks every source and checks the rules. Run `pip install regex beautifulsoup4 lxml`, then `python3 check.py`.

## How to change the rules

1. Edit `rules.json`. Raise `version` by 1 and set `updated` to today.
2. Run `python3 check.py`. It has to end with `OK`.
3. Commit to `main`.

Keep to these limits, or the app refuses the file and stays on its last good rules:

- `topic` is `economy`, `global`, `politics` or `law`. Each of the 4 has a feed.
- Every address starts with `https://`.
- Patterns are regular expressions for ICU, the engine that Android uses. Case is ignored.
- `reading.body` and `reading.drop` are CSS selectors: the part of a page with the article, and the parts inside it to leave out. `reading.noise` is a pattern for lines such as "Baca juga". Without a match for `body` the app takes the part of the page with most text.
- `reading.closed` names publishers whose pages refuse an app (401 or 403). Their articles open as a web page in Kabar.
- No key, password or personal setting belongs in this repository. It is public.
