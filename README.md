# Kabar rules

News sources and ranking rules for Kabar, a personal Android news reader. The app reads `rules.json` from here once a day and takes it if its `version` is higher than the one it has.

- `rules.json`: where the headlines come from, who owns each publisher, and what makes a story matter.
- `check.py`: asks every source and checks the rules. Run `pip install regex`, then `python3 check.py`.

## How to change the rules

1. Edit `rules.json`. Raise `version` by 1 and set `updated` to today.
2. Run `python3 check.py`. It has to end with `OK`.
3. Commit to `main`.

Keep to these limits, or the app refuses the file and stays on its last good rules:

- `topic` is `economy`, `global`, `politics` or `law`. Each of the 4 has a feed.
- Every address starts with `https://`.
- Patterns are regular expressions for ICU, the engine that Android uses. Case is ignored.
- No key, password or personal setting belongs in this repository. It is public.
