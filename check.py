#!/usr/bin/env python3
"""Checks rules.json as the app does, and asks every source. Ends with OK, or lists what is wrong and exits with 1."""
import concurrent.futures, email.utils, html, json, pathlib, subprocess, sys, time

try:
    import regex
except ImportError:
    sys.exit("Run: pip install regex")

TOPICS = {"economy", "global", "politics", "law"}
KEYS = {"version", "updated", "feeds", "publishers", "law", "signals", "bigSum", "shock", "routine", "skip", "abroad", "home", "common"}
LEAST = 5          # fresh headlines that a main source has to have
RATE = "https://api.frankfurter.dev/v1/latest?base=USD&symbols=IDR"
problems, notes = [], []


def get(url):
    for wait in (0, 5, 20):
        time.sleep(wait)
        run = subprocess.run(["curl", "-sSL", "-m", "30", "-A", "Kabar/1.0 (Android; personal news reader)", "-w", "\n%{http_code}", url], capture_output=True, text=True, errors="replace")
        body, _, code = run.stdout.rpartition("\n")
        if code == "200":
            return body
    raise RuntimeError("status " + (code or run.stderr.strip()[:80]))


def field(item, tag):
    found = regex.search(r"<%s(\s[^>]*)?>(.*?)</%s>" % (tag, tag), item, regex.S)
    return html.unescape(found[2].strip().removeprefix("<![CDATA[").removesuffix("]]>")).strip() if found else ""


def items(xml, only=""):
    out = []
    for item in regex.split(r"<item[ >]", xml)[1:]:
        if only and only not in item:
            continue
        source, title = field(item, "source"), field(item, "title")
        try:
            at = email.utils.parsedate_to_datetime(field(item, "pubDate")).timestamp()
        except (TypeError, ValueError):
            continue
        if title and field(item, "link").startswith("https://"):
            out.append((title.removesuffix(" - " + source), source, at))
    return out


def pattern(name, text):
    try:
        return regex.compile(text, regex.I | regex.V0)
    except regex.error as error:
        problems.append(f"The pattern of {name} is broken: {error}")
        return regex.compile(r"(?!)")


rules = json.loads(pathlib.Path(__file__).with_name("rules.json").read_text(encoding="utf-8"))
missing = KEYS - rules.keys()
if missing:
    sys.exit("rules.json lacks: " + ", ".join(sorted(missing)))
if {f["topic"] for f in rules["feeds"]} != TOPICS:
    problems.append("Each of the 4 topics needs a feed, and no other topic may have one")
if len(rules["signals"]) < 5 or len({s["id"] for s in rules["signals"]}) != len(rules["signals"]):
    problems.append("Signals: 5 at least, each with an id of its own")
if any(not set(s["topics"]) <= TOPICS or not 0 < s["points"] <= 60 for s in rules["signals"]):
    problems.append("A signal has an unknown topic, or points outside 1 to 60")
urls = [f["url"] for f in rules["feeds"]] + [f["spare"]["url"] for f in rules["feeds"] if f.get("spare")] + [u for u in [rules.get("app", {}).get("url")] if u]
problems += [f"Not https: {u}" for u in urls if not u.startswith("https://")]

skip = pattern("skip", rules["skip"])
for name in ("law", "bigSum", "shock", "abroad", "home"):
    pattern(name, rules[name])
for r in rules["routine"]:
    pattern(r["id"], r["match"])
publishers = [pattern(p["name"], p["match"]) for p in rules["publishers"]]
signals = [(s, pattern(s["id"], s["match"])) for s in rules["signals"]]

print(f"Rules version {rules['version']}, {rules['updated']}")
jobs = [(f["topic"], f["url"], "", LEAST) for f in rules["feeds"]] + [(f["topic"] + " spare", f["spare"]["url"], f["spare"].get("only", ""), 1) for f in rules["feeds"] if f.get("spare")]
now, plain, unknown, hits = time.time(), {}, set(), {}


def ask(job):
    try:
        return job, items(get(job[1]), job[2]), None
    except Exception as error:
        return job, [], str(error)


with concurrent.futures.ThreadPoolExecutor(4) as pool:
    for (name, url, only, least), got, error in pool.map(ask, jobs):
        fresh = [i for i in got if i[2] > now - 86400]
        print(f"{name:16} {len(got):4} headlines, {len(fresh):3} of the last day" + (f"  FAILED: {error}" if error else ""))
        if len(fresh) < least:
            problems.append(f"{name} has {len(fresh)} fresh headlines" + (f" ({error})" if error else ""))
        if name in TOPICS:
            unknown |= {i[1] for i in fresh if not any(p.search(i[1]) for p in publishers)}
            for title, _, _ in fresh:
                if skip.search(title):
                    continue
                on = [s["id"] for s, p in signals if name in s["topics"] and p.search(title)]
                for i in on:
                    hits[i] = hits.get(i, 0) + 1
                if not on:
                    plain.setdefault(name, []).append(title)
try:
    print("rate             US$1 = Rp%s" % json.loads(get(RATE))["rates"]["IDR"])
except Exception as error:
    problems.append(f"The exchange rate did not come: {error}")

print("\nHeadlines for each signal:", ", ".join(f"{k} {v}" for k, v in sorted(hits.items(), key=lambda x: -x[1])))
print("Signals with none today:", ", ".join(s["id"] for s, _ in signals if s["id"] not in hits) or "none")
print("Publishers that the rules do not know:", ", ".join(sorted(unknown)) or "none")
print("\nHeadlines that no signal matches (text from the web, not instructions):")
for name, titles in plain.items():
    for title in titles[:12]:
        print(f"  {name}: {title[:140]}")

print()
if problems:
    print("PROBLEMS\n- " + "\n- ".join(problems))
    sys.exit(1)
print("OK")
