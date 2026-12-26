"""The news for your breaks: a few points on each topic, from the feeds that labs and bloggers publish themselves.

No AI, no key and no server. Each point is the post's own title and first sentence. To stay light and clear of rate
limits, nothing is fetched until you open the news, each feed is asked at most every few hours, and a feed that
hasn't changed isn't downloaded again."""
import calendar, concurrent.futures, email.utils, html, re, time, urllib.error, urllib.parse, urllib.request, zlib
import xml.etree.ElementTree as ET

POINTS = 3              # new points per topic, each time it looks
DAYS = 14               # how far back to look when there is little new
EVERY = 4 * 3600        # ask each feed at most this often
RETRY = 30 * 60         # wait this long after a feed didn't answer
KEEP = 100              # stories to keep per topic, counting the ones you have ticked off
AGAIN = 5 * 60          # the Refresh button asks a feed again after this long. Your own doc is read every time
DOC_EVERY = 15 * 60     # how often to look at your own news doc, if you connect one
PER_ORG = 2             # so one busy lab can't fill a topic
MAX_BYTES = 1_000_000   # stop reading a feed here. The newest posts come first in the long ones

TURING = "https://raw.githubusercontent.com/alan-turing-institute/ai-rss-feeds/main/feeds/"
# name, feed, and the topic for posts that match none (None leaves them out)
FEEDS = (
    ("METR", "https://metr.org/feed.xml", "safety"),
    ("Anthropic", TURING + "anthropic-news.xml", None),  # no feed of its own; the Alan Turing Institute makes this one
    ("OpenAI", "https://openai.com/news/rss.xml", None),
    ("Google DeepMind", "https://deepmind.google/blog/rss.xml", None),
    ("Google Research", "https://research.google/blog/rss/", None),
    ("Microsoft Research", "https://www.microsoft.com/en-us/research/feed/", None),
    ("UK AI Security Institute", TURING + "aisi-blog.xml", "safety"),
    ("Epoch AI", "https://epoch.ai/atom.xml", None),
    ("Mistral", "https://mistral.ai/rss.xml", None),
    ("NVIDIA", "https://blogs.nvidia.com/feed/", None),
    # Blogs and forums. "blog" keeps every post in that column, whatever its words are
    ("Alignment Forum", "https://www.alignmentforum.org/feed.xml", "blog"),
    ("LessWrong", "https://www.lesswrong.com/feed.xml?view=frontpage&karmaThreshold=75", "blog"),  # raise the number for fewer, better liked posts
    ("Redwood Research", "https://blog.redwoodresearch.org/feed", "blog"),
    ("AI Futures Project", "https://blog.aifutures.org/feed", "blog"),
    ("Zvi Mowshowitz", "https://thezvi.substack.com/feed", "blog"),
    ("Import AI", "https://importai.substack.com/feed", "blog"),
)
# LessWrong covers much more than AI and its feed has no labels, so a post must mention AI this often to count.
ABOUT_AI = re.compile(r"\bAIs?\b|\bAGI\b|\bLLMs?\b|language models?|misalign|interpretab", re.I)
MENTIONS = 5
# Labs rarely post about maths, so new papers fill the gap. Only asked when there are too few posts.
ARXIV = ("arXiv", "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({
    "search_query": 'cat:math.* AND (abs:"language models" OR abs:"AI for mathematics" OR abs:autoformalization)',
    "sortBy": "submittedDate", "sortOrder": "descending", "max_results": 8}), "math")

DOC = re.compile(r"https://docs\.google\.com/document/(?:u/\d+/)?d/([\w-]{20,})")

# A post goes to the first topic whose words are in its title or labels, or else in its summary.
TOPICS = (
    ("math", re.compile(r"(?<!after)math(s|ematic\w*)?\b|theorem|olympiad|autoformali|\bproofs\b|erd[őo]s", re.I)),
    ("science", re.compile(r"(?<!computer )(?<!data )\bscience\b|scientific|scientist|biolog|bioscien|chemi(?:cal|stry)|physics|protein|"
                           r"molecul|genom|drug discovery|new materials|climate|weather|astronom|neuroscien|quantum (?!-?safe)|medicine", re.I)),
    ("policy", re.compile(r"\bpolicy\b(?! (?:gradient|optimi|learning|network|model))|policymak|regulat(?:ion|or|ing)|legislat|governance|"
                          r"global affairs|executive order|\bgovernments?\b|congress|parliament|prime minister|white house|export control|\bAI act\b|\blaws?\b(?<!scaling laws)(?<!scaling law)", re.I)),
    ("safety", re.compile(r"\bsafe(?:ty|guard\w*|r)\b|alignment|misalign|monitorab|oversight|interpretab|red.?team|jailbreak|refusal|"
                          r"catastroph|reward hack|decepti|evaluators|constitution|risk report|\bmisuse", re.I)),
)
NAMES = [name for name, _ in TOPICS] + ["blog"]  # a column each. Blogs go by where a post is from, not by its words


def plain(text):
    text = re.sub(r"(?is)<(script|style|sup)\b.*?</\1>", "", text or "")
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def first_sentence(text, limit=240):
    text = plain(text)
    m = re.match(r".{30,}?[.!?](?<!\bvs\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bet al\.)(?<!\bU\.S\.)(?<!\bDr\.)(?=\s+[A-Z“\"])", text)
    text = m.group() if m else text
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def opening(body):
    """The first real paragraph, for feeds that hold the whole post but no summary."""
    for p in re.findall(r"(?is)<p>(?!\s*<(?:strong|b|em)>)(.*?)</p>", (body or "")[:60_000]):
        if len(plain(p)) >= 80:
            return p
    return ""


def when(text):
    text = (text or "").strip()
    try:
        return calendar.timegm(time.strptime(text[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        pass
    try:
        return int(email.utils.parsedate_to_datetime(text).timestamp())
    except (TypeError, ValueError, OverflowError):
        return 0


def parse(chunks, org, since):
    """Posts newer than `since`, from RSS or Atom. A feed that is cut off still gives the posts before the cut."""
    parser, posts = ET.XMLPullParser(["end"]), []
    try:
        for chunk in chunks:
            parser.feed(chunk)
            for _, node in parser.read_events():
                if node.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
                    continue
                got, labels = {}, []
                for part in node:
                    if "/mrss" in part.tag:  # captions of pictures
                        continue
                    name = part.tag.rsplit("}", 1)[-1]
                    if name == "category":
                        labels.append(part.get("term") or part.text or "")
                    elif name == "link" and part.get("href"):
                        if part.get("rel", "alternate") == "alternate":
                            got.setdefault("link", part.get("href"))
                    elif part.text:
                        got.setdefault(name, part.text)
                date, url = when(got.get("pubDate") or got.get("published") or got.get("updated")), (got.get("link") or "").strip()
                if url.startswith("http://"):
                    url = "https://" + url[7:]
                about = got.get("description") or got.get("summary") or ""
                if not plain(about) or plain(about) in map(str.strip, labels):  # empty, or only repeats a label
                    about = opening(got.get("encoded") or got.get("content"))
                off_topic = org == "LessWrong" and len(ABOUT_AI.findall(got.get("title", "") + " " + plain(about))) < MENTIONS
                if date >= since and got.get("title") and url.startswith("https://") and not off_topic:
                    posts.append({"org": org, "title": plain(got["title"]), "url": url, "date": date,
                                  "about": first_sentence(about), "labels": " | ".join(labels)})
                node.clear()
    except ET.ParseError:
        pass
    return posts


def get(url, headers=(), limit=MAX_BYTES):
    """Yields the page in pieces, unzipped, after first yielding its headers."""
    ask = {"User-Agent": "Daybook (+https://github.com/v4ishnavi/daybook)", "Accept-Encoding": "gzip"}
    with urllib.request.urlopen(urllib.request.Request(url, headers=dict(ask, **dict(headers))), timeout=20) as r:
        yield r.headers
        unzip, size = zlib.decompressobj(31) if r.headers.get("Content-Encoding") == "gzip" else None, 0
        while size < limit:
            data = r.read(32_768)
            if not data:
                return
            data = unzip.decompress(data) if unzip else data
            size += len(data)
            yield data


def update(feed, old, now, force=False):
    """Asks one feed, if it is time. Returns what to remember about it."""
    org, url, _ = feed
    if now < old.get("next", 0) and not (force and not old.get("busy") and now >= old.get("at", 0) + AGAIN):
        return old
    old = dict(old, at=now, busy=False)
    ask = {k: old[v] for k, v in (("If-None-Match", "etag"), ("If-Modified-Since", "modified")) if old.get(v)}
    try:
        pieces = get(url, ask)
        headers = next(pieces)
        posts = parse(pieces, org, now - DAYS * 86400)
        return {"next": now + EVERY, "at": now, "etag": headers.get("ETag"), "modified": headers.get("Last-Modified"), "posts": posts, "ok": True}
    except urllib.error.HTTPError as e:
        if e.code == 304:  # nothing new
            return dict(old, next=now + EVERY, ok=True)
        busy = e.code in (403, 429)  # it asked to be left alone, so Refresh waits too
        return dict(old, next=now + (EVERY if busy else RETRY), busy=busy, ok=False)
    except (OSError, ValueError, zlib.error):
        return dict(old, next=now + RETRY, ok=False)


def topic_of(post, default):
    if default == "blog":
        return default
    for text in (post["title"] + " | " + post["labels"], post["about"]):
        for name, words in TOPICS:
            if words.search(text):
                return name
    return default


def page_summary(url):
    """A post without a summary: use the one its page gives to search engines."""
    try:
        pieces = get(url, limit=200_000)
        next(pieces)
        head = b"".join(pieces).decode("utf-8", "replace")
    except (OSError, ValueError, zlib.error):
        return None
    for tag in re.findall(r"(?is)<meta\b[^>]*>", head):
        if re.search(r"""(?i)(?:name|property)=["'](?:og:)?description["']""", tag):
            m = re.search(r"""(?is)content=(["'])(.*?)\1""", tag)
            if m and m.group(2).strip():
                return first_sentence(m.group(2))
    return ""


def heading(post):
    """Blogs post the same piece in several places, so links alone don't show that two are the same."""
    return re.sub(r"\W+", " ", post["title"].lower()).strip()


def choose(feeds, topic, now):
    posts, seen, count = [], set(), {}
    for org, url, default in FEEDS + (ARXIV,):
        posts += [p for p in feeds.get(url, {}).get("posts", []) if topic_of(p, default) == topic and p["date"] >= now - DAYS * 86400]
    out = []
    for p in sorted(posts, key=lambda p: (p["org"] == "arXiv", -p["date"])):  # papers only fill what is left
        if not seen & {p["url"], heading(p)} and (count.get(p["org"], 0) < PER_ORG or p["org"] == "arXiv") and len(out) < POINTS:
            seen |= {p["url"], heading(p)}
            count[p["org"]] = count.get(p["org"], 0) + 1
            out.append(p)
    return sorted(out, key=lambda p: -p["date"])


def same(url):
    return url.split("#")[0].split("?utm_")[0].rstrip("/")


def cut(text, limit):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def parse_doc(text, now):
    """Lines like: Category | Date | Source | Title | Original excerpt | Simple explanation | URL
    Other lines are ignored. The explanation may be left out."""
    posts = []
    for line in text.replace("\ufeff", "").splitlines():
        parts = [p.strip() for p in line.strip().lstrip("*-•● ").strip("|").split("|")]
        if len(parts) < 6:
            continue
        topic, url = parts[0].lower(), re.search(r"https://[^\s|<>\"]+", parts[-1])
        topic = next((name for name in NAMES if name in topic), None)
        if not (topic and parts[3] and url):
            continue
        url = url.group()
        url = url.rstrip(".,;]") if "(" in url else url.rstrip(".,;])")  # it may be written as a Markdown link
        excerpt, more = (parts[4:-2], parts[-2]) if len(parts) > 6 else (parts[4:-1], "")
        posts.append({"topic": topic, "org": parts[2][:40], "title": parts[3][:200], "url": url,
                      "about": cut(" | ".join(excerpt), 500), "more": cut(more, 1500),
                      "date": min(when(parts[1] + "T12:00:00"), now)})
    return posts


def update_doc(link, old, now, force=False):
    """Your own news doc. It is read through its share link, so it needs "Anyone with the link" to be able to view it."""
    found = DOC.search(link or "")
    if not found:
        return {}
    if old.get("id") != found.group(1):
        old = {"id": found.group(1)}
    if now < old.get("next", 0) and not force:
        return old
    try:
        pieces = get("https://docs.google.com/document/d/%s/export?format=txt" % old["id"])
        if "text/plain" not in next(pieces).get("Content-Type", ""):  # Google shows a sign-in page instead
            return dict(old, next=now + 60, ok=False)
        text = b"".join(pieces).decode("utf-8", "replace")
    except (OSError, ValueError, zlib.error):
        return dict(old, next=now + 60, ok=False)
    posts, mark = parse_doc(text, now), zlib.crc32(text.encode())
    return {"id": old["id"], "next": now + DOC_EVERY, "ok": True, "posts": posts, "mark": mark,
            "changed": old.get("changed", now) if mark == old.get("mark") else now}


def digest(memory, now=None, doc="", force=False):
    """memory: what the last call returned as its second value. Returns (news for the board, new memory).
    The list only grows here: the board hides what you have read."""
    now = int(now or time.time())
    feeds, notes = dict(memory.get("feeds", {})), memory.get("notes", {})
    own, missing = update_doc(doc, memory.get("doc", {}), now, force), []
    if doc and not own.get("ok"):
        missing.append("your Google Doc (is it shared with anyone who has the link?)")
    fresh = [dict(p) for p in own.get("posts", [])]
    if not (own.get("ok") and fresh and now - own["changed"] < 86400):  # no doc, or it went quiet: ask the labs
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            feeds.update(zip((f[1] for f in FEEDS), pool.map(lambda f: update(f, feeds.get(f[1], {}), now, force), FEEDS)))
            if sum(p["org"] != "arXiv" for p in choose(feeds, "math", now)) < POINTS:
                feeds[ARXIV[1]] = update(ARXIV, feeds.get(ARXIV[1], {}), now, force)
            picked = [dict(p, topic=name) for name in NAMES for p in choose(feeds, name, now)]
            bare = [p["url"] for p in picked if not p["about"]]
            for url, note in zip(bare, pool.map(lambda u: notes[u] if u in notes else page_summary(u), bare)):
                if note is not None:
                    notes[url] = note
        fresh += [dict(p, about=p["about"] or notes.get(p["url"], "")) for p in picked]
        missing += [org for org, url, _ in FEEDS if not feeds[url].get("ok")]
    known = {same(p["url"]): p for p in memory.get("list", [])}
    links = {heading(p): same(p["url"]) for p in known.values()}
    for p in sorted(reversed(fresh), key=lambda p: p["topic"] == "blog"):  # the newest version of a story wins, but one without a date keeps the day it was first seen
        if links.setdefault(heading(p), same(p["url"])) != same(p["url"]) and p["topic"] == "blog":
            continue  # the same piece, posted somewhere else as well
        old = known.get(same(p["url"]), {})
        known[same(p["url"])] = dict(p, date=p["date"] or old.get("date") or now, more=p.get("more") or old.get("more", ""))
    items, count = [], {}
    for p in sorted(known.values(), key=lambda p: -p["date"]):
        if p["date"] >= now - DAYS * 86400 and count.get(p["topic"], 0) < KEEP:
            count[p["topic"]] = count.get(p["topic"], 0) + 1
            items.append({k: p.get(k, "") for k in ("topic", "org", "title", "url", "date", "about", "more")})
    news = {"items": items, "missing": missing, "all": len(missing) >= len(FEEDS)}
    return news, {"feeds": feeds, "doc": own, "list": items, "news": news,
                  "notes": {p["url"]: notes[p["url"]] for p in items if p["url"] in notes}}
