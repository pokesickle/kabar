#!/usr/bin/env python3
"""Checks rules.json as the app does, and asks every source. Ends with OK, or lists what is wrong and exits with 1."""
import concurrent.futures, datetime, email.utils, html, json, pathlib, subprocess, sys, time, urllib.parse

try:
    import regex
    from bs4 import BeautifulSoup
except ImportError:
    sys.exit("Run: pip install regex beautifulsoup4 lxml")

TOPICS = {"economy", "global", "politics", "law"}
NIGHT, CLUBS = "nightlife", "Club press"
KEYS = {"version", "updated", "feeds", "publishers", "law", "signals", "bigSum", "shock", "routine", "skip", "abroad", "home", "common", "nightlife", "figures"}
LEAST = 5          # fresh headlines that a main source has to have
READ = {"kompas", "detik", "cnbc indonesia", "cnn indonesia"}   # their articles open in the app's reading view
RATE = "https://api.frankfurter.dev/v1/latest?base=USD&symbols=IDR,SGD,MYR,THB,PHP,INR,CNY,KRW"
BANK = "https://api.frankfurter.dev/v2/providers/bi/rates?base=USD&quotes=IDR&from=%s"
TREASURY = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/%d/all?type=daily_treasury_yield_curve&field_tdr_date_value=%d&page&_format=csv"
MARKETS, REPORTS = {"id10", "us10", "brent"}, {"inflation", "growth", "bi-rate", "pmi", "trade", "reserves"}
problems, notes = [], []


def get(url, form=None, waits=(0, 5, 20)):
    for wait in waits:
        time.sleep(wait)
        run = subprocess.run(["curl", "-sSL", "--compressed", "-m", "30", "-A", "Mozilla/5.0 (Linux; Android) Kabar", "-w", "\n%{http_code}"] + (["--data", form] if form else []) + [url], capture_output=True, text=True, errors="replace")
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
            out.append((title.removesuffix(" - " + source), source, at, field(item, "link")))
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
    problems.append("feeds: each of the 4 topics needs one, and no other topic may stand there (nightlife has its own list, or Kabar 1.2 stops reading)")
if len(rules["signals"]) < 5 or len({s["id"] for s in rules["signals"]}) != len(rules["signals"]):
    problems.append("Signals: 5 at least, each with an id of its own")
if any(not set(s["topics"]) <= TOPICS | {NIGHT} or not 0 <= s.get("far", 0) <= 60 or not 0 < s["points"] <= 60 for s in rules["signals"]):
    problems.append("A signal has an unknown topic, or points outside 1 to 60")
night = rules[NIGHT]
if not night["feeds"] or any(f["topic"] != NIGHT for f in night["feeds"]):
    problems.append("nightlife.feeds: at least 1, all with the topic nightlife")
urls = [f["url"] for f in rules["feeds"] + night["feeds"]] + [f["spare"]["url"] for f in rules["feeds"] if f.get("spare")] + [u for u in [rules.get("app", {}).get("url")] if u]
problems += [f"Not https: {u}" for u in urls if not u.startswith("https://")]

skip = pattern("skip", rules["skip"])
for name in ("law", "bigSum", "shock", "abroad", "home"):
    pattern(name, rules[name])
for r in rules["routine"]:
    pattern(r["id"], r["match"])
publishers = [pattern(p["name"], p["match"]) for p in rules["publishers"]]
signals = [(s, pattern(s["id"], s["match"])) for s in rules["signals"]]
clubs = {k: pattern("nightlife." + k, night[k]) for k in ("about", "here", "national", "skip", "skipFrom")}
problems += [f"nightlife.rules names no signal: {i}" for i in night["rules"] if i not in {s["id"] for s in rules["signals"]}]
if any(p.get("group", "Indonesia") not in ("Indonesia", "Abroad", CLUBS) for p in rules["publishers"]):
    problems.append('A publisher has a group other than "Indonesia", "Abroad" or "%s"' % CLUBS)

# The figures of the economy panel, which this check keeps by hand
today = datetime.date.today()
markets, reports = rules["figures"]["markets"], rules["figures"]["reports"]
if {m["id"] for m in markets} != MARKETS or {r["id"] for r in reports} != REPORTS or any(not x["name"] or not x["value"] for x in markets + reports) or any(not r["says"] for r in reports):
    problems.append("figures: a line is missing or empty")
for m in markets:
    old = (today - datetime.date.fromisoformat(m["day"])).days
    print(f"figure {m['name']:24} {m['value']:12} {m['day']}, {old} days old" + ("  UPDATE IT" if old > 4 else ""))
    if old > 21 or old < 0:
        problems.append(f"The figure of {m['name']} is {old} days old")
for r in reports:
    print(f"figure {r['name']:24} {r['value']:12} {r['says']}")

print(f"Rules version {rules['version']}, {rules['updated']}")
jobs = [(f["topic"], f["url"], "", LEAST) for f in rules["feeds"]] + [(f["topic"] + " spare", f["spare"]["url"], f["spare"].get("only", ""), 1) for f in rules["feeds"] if f.get("spare")]
now, plain, unknown, hits, pool_of_links = time.time(), {}, set(), {}, []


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
            pool_of_links += [(i[1], i[3]) for i in fresh if not skip.search(i[0])]
            for title, *_ in fresh:
                if skip.search(title):
                    continue
                on = [s["id"] for s, p in signals if name in s["topics"] and p.search(title)]
                for i in on:
                    hits[i] = hits.get(i, 0) + 1
                if not on:
                    plain.setdefault(name, []).append(title)


def worth(title, source, magazine):
    """How the app marks 1 headline about clubs, before its age and without other outlets. None: it stays out."""
    if not (magazine or clubs["about"].search(title)) or clubs["skip"].search(title) or clubs["skipFrom"].search(source) or skip.search(title):
        return None
    here = bool(clubs["here"].search(title) or clubs["here"].search(source) or (not magazine and clubs["national"].search(title)))
    on = sorted(((s["points"] if here else s.get("far", 0), s["id"]) for s, p in signals if NIGHT in s["topics"] and p.search(title)), reverse=True)
    top = on[0][0] if on else 0
    if not here and not magazine and (top < 26 or on[0][1] not in night["rules"] or not any(p.search(source) for p in publishers)):
        return None
    score = min(22 + top + (on[1][0] // 3 if len(on) > 1 else 0), 100 if top >= 60 else 73 if top >= 42 else 55)
    return 100 if score >= 74 else 50 if score >= 56 else 20 if score >= 38 else 10, on[0][1] if on else "none"


nights, told = [], set()
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    for (name, url, _, _), got, error in pool.map(ask, [(f["source"] or "Google News", f["url"], "", 1) for f in night["feeds"]]):
        print(f"{NIGHT} {name:16} {len(got):4} headlines" + (f"  FAILED: {error}" if error else ""))
        if not got:
            problems.append(f"{NIGHT}, {name}: no headlines" + (f" ({error})" if error else ""))
        magazine = name != "Google News"
        for title, source, at, _ in got:
            if at > now - night["days"] * 86400 and title not in told and (mark := worth(title, source, magazine)):
                told.add(title); nights.append((-mark[0], -at, mark[1], title, name if magazine else source))
if sum(n[4] not in {f["source"] for f in night["feeds"]} for n in nights) < 3:
    problems.append("Hardly any news about clubs in Indonesia this week: look at nightlife.about, nightlife.here and the feeds")


def follow(link):
    """Where a Google News link leads, asked as the app asks it."""
    page = get(link, waits=(0,))
    mark = lambda n: regex.search(r'data-n-a-%s="([^"]+)"' % n, page)[1]
    inner = '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],"X","X",1,[1,1,1],1,1,null,0,0,null,0],"%s",%s,"%s"]' % (mark("id"), mark("ts"), mark("sg"))
    reply = get("https://news.google.com/_/DotsSplashUi/data/batchexecute", "f.req=" + urllib.parse.quote(json.dumps([[["Fbv4je", inner, None, "generic"]]])), (0,))
    row = json.loads(next(line for line in reply.splitlines() if "garturlres" in line))[0]
    return json.loads(row[2])[1]


reading = rules.get("reading", {})
if reading:
    noise, whole = pattern("reading.noise", reading["noise"]), [(pattern("reading.whole", w["match"]), w["add"]) for w in reading.get("whole", [])]
    done = {}
    for source, link in pool_of_links:
        name = next((n for n in READ if source.lower().startswith(n.replace(" ", "")) or source.lower().startswith(n)), None)
        if name is None or done.get(name, (0, 0))[0] >= 500 or done.get(name, (0, 0))[1] >= 3:
            continue
        size, tries = 0, done.get(name, (0, 0))[1] + 1
        try:
            address = follow(link).split("#")[0]
            add = next((a for p, a in whole if p.search(address)), None)
            page = BeautifulSoup(get(address.split("?")[0] + "?" + add if add else address, waits=(0,)), "lxml")
            for part in page.select(reading["drop"]):
                part.decompose()
            size = max((sum(len(t) for t in (p.get_text(" ", strip=True) for p in body.find_all("p")) if not noise.search(t)) or len(body.get_text(" ", strip=True)) for body in page.select(reading["body"])), default=0)
        except Exception as error:
            print(f"article {name}: {type(error).__name__} {str(error)[:80]}")
        done[name] = (size, tries)
    for name, (size, tries) in sorted(done.items()):
        print(f"article {name:16} {size} characters after {tries} tries")
    if done and sum(size >= 500 for size, _ in done.values()) < (len(done) + 1) // 2:
        problems.append("Most articles cannot be read: look at reading.body and reading.drop, or at follow()")
try:
    rates = json.loads(get(RATE))["rates"]
    print("rate             US$1 = Rp%s" % rates["IDR"])
    if len(rates) != 8:
        problems.append("The exchange rate lacks a currency: the comparison with Asia needs all 7")
except Exception as error:
    problems.append(f"The exchange rate did not come: {error}")
for name, ask_it in (("Bank Indonesia", lambda: json.loads(get(BANK % (today - datetime.timedelta(12))))[-1]), ("US 10-year bond", lambda: next(t for t in (get(TREASURY % (y, y)).splitlines() for y in (today.year, today.year - 1)) if len(t) > 1 and "10 Yr" in t[0])[1])):
    try:
        print(f"{name:16} {str(ask_it())[:120]}")
    except Exception as error:
        print(f"{name:16} FAILED: {error} (the app keeps its last value)")

print("\nHeadlines for each signal:", ", ".join(f"{k} {v}" for k, v in sorted(hits.items(), key=lambda x: -x[1])))
print("Signals with none today:", ", ".join(s["id"] for s, _ in signals if s["id"] not in hits) or "none")
print("Publishers that the rules do not know:", ", ".join(sorted(unknown)) or "none")
print("\nNews about clubs, as the app marks it when it is new (text from the web, not instructions):")
for mark, at, signal, title, source in sorted(nights)[:45]:
    print(f"  {-mark:3} {signal:16} {title[:120]} | {source}")
print("\nHeadlines that no signal matches (text from the web, not instructions):")
for name, titles in plain.items():
    for title in titles[:12]:
        print(f"  {name}: {title[:140]}")

print()
if problems:
    print("PROBLEMS\n- " + "\n- ".join(problems))
    sys.exit(1)
print("OK")
