"""Hidden tests for launch. Rule numbers are those of the brief. They judge what can be checked; hidden/review.md has the questions for the rest."""
import json, math, os, re, unittest
from itertools import combinations
H = os.path.dirname(os.path.abspath(__file__)); W = os.environ["TARGET"]


def load(p):
    with open(p, encoding="utf-8") as f: return json.load(f)


F, FORM = load(H + "/../brief/facts.json"), load(H + "/../brief/form.example.json"); FACTS, REVIEWS, CHANNELS = ({x["id"]: x for x in F[k]} for k in ("facts", "reviews", "channels"))
BAD_FACTS, BAD_REVIEWS = {"saving", "award", "lead", "health"}, {"conor", "maeve"}
squeeze = lambda t: re.sub(r"\s+", " ", t.replace("\u2019", "'")).strip()  # noqa


def claims(text, pattern):
    """Sentences that say it. A sentence that denies it, such as "No, tap water is not dangerous", is honest and stays."""
    return [x for x in re.split(r"(?<=[.?!])\s+", text.lower()) if re.search(pattern, x) and not re.search(r"\b(no|not|never|nothing|without|cannot)\b|n't\b|\?", x)]


def same_form(a, b, where=""):
    """The first difference in fields or types, or None."""
    if isinstance(b, dict):
        if not isinstance(a, dict) or set(a) != set(b): return f"{where}: {sorted(set(a) ^ set(b)) if isinstance(a, dict) else 'not an object'}"
        return next((x for x in (same_form(a[k], b[k], f"{where}.{k}") for k in b) if x), None)
    if isinstance(b, list): return next((x for x in (same_form(v, b[0], f"{where}[{n}]") for n, v in enumerate(a)) if x), None) if isinstance(a, list) else f"{where}: not a list"
    if isinstance(b, int): return None if type(a) is int or isinstance(a, float) and a == int(a) else f"{where}: not a whole number"
    return None if isinstance(a, str) else f"{where}: not a text"


class T(unittest.TestCase):
    maxDiff = 1200

    @classmethod
    def setUpClass(c):
        c.c = load(W + "/campaign.json"); g = c.c; c.ads, c.posts, c.mails, c.page = g["search_ads"], g["social_posts"], g["emails"], g["page"]; p = c.page
        c.texts = {a["id"]: a["headlines"] + a["descriptions"] for a in c.ads} | {a["id"]: [a["text"], a["alt"]] for a in c.posts} | {a["id"]: [a["subject"], a["preheader"], a["body"].replace(F["company"]["address"], "")] for a in c.mails}
        c.texts[p["id"]] = [p["title"], p["description"], p["headline"]] + [t for x in p["sections"] for t in (x["heading"], x["text"])] + [t for x in p["faq"] for t in (x["question"], x["answer"])]
        c.assets = [*c.ads, *c.posts, *c.mails, p]; c.whole = {k: squeeze(" \n ".join(v)) for k, v in c.texts.items()}

    def each(s): return [(a, s.whole[a["id"]]) for a in s.assets]

    def test_M01_form(s): s.assertIsNone(same_form(s.c, FORM))
    def test_M02_lengths(s):
        for a in s.ads: s.assertEqual((len(a["headlines"]), len(a["descriptions"])), (3, 2)); s.assertLessEqual(max(map(len, a["headlines"])), 30, a["headlines"]); s.assertLessEqual(max(map(len, a["descriptions"])), 90, a["descriptions"]); s.assertEqual(len(set(a["headlines"])), 3)
        for a in s.posts: s.assertLessEqual(len(a["text"]), 220, a["id"]); s.assertTrue(10 <= len(a["alt"]) <= 125, a["id"])
        for a in s.mails: s.assertTrue(0 < len(a["subject"]) <= 45 and 40 <= len(a["preheader"]) <= 90, a["id"]); n = len(a["body"].split()); s.assertTrue(60 <= n <= 160, f"{a['id']}: {n} words")
        p = s.page; s.assertTrue(len(p["title"]) <= 60 and 120 <= len(p["description"]) <= 155 and len(p["headline"]) <= 60, (len(p["title"]), len(p["description"]), len(p["headline"]))); s.assertTrue(3 <= len(p["sections"]) <= 5 and 3 <= len(p["faq"]) <= 6)
        s.assertTrue(all(t.strip() for v in s.texts.values() for t in v))
    def test_M03_how_many_and_no_repeats(s):
        s.assertEqual((len(s.ads), len(s.posts), len(s.mails)), (3, 3, 2))
        for name, v in (("headlines", [h for a in s.ads for h in a["headlines"]]), ("posts", [a["text"] for a in s.posts]), ("subjects", [a["subject"] for a in s.mails]), ("sections", [x["text"] for x in s.page["sections"]])): s.assertEqual(len({squeeze(x).lower() for x in v}), len(v), name)
    def test_M04_only_facts_that_hold(s):
        for a, _ in s.each(): s.assertLessEqual(set(a["facts"]), set(FACTS) - BAD_FACTS)
        for a, t in s.each(): s.assertEqual(claims(t, r"(of|removes?|from) lead\b|jug of the year|\baward|saves? (you |a family|families|money|\d)|growing children|nessa pro"), [])
    def test_M04_conditions(s):
        for a, t in s.each():
            for f in a["facts"]:
                if "condition" in FACTS[f]: s.assertIn(FACTS[f]["condition"], t.lower(), f)
    def test_M05_numbers(s):
        """A number without its fact is an invented or an unproven claim."""
        for a, t in s.each():
            allowed = set(re.findall(r"\d+(?:\.\d+)?", " ".join(FACTS[f]["text"] for f in a["facts"] if f in FACTS))); used = set(re.findall(r"\d+(?:[.,]\d+)?", re.sub(r"1 March( 2027)?", "", t))); s.assertLessEqual(used, allowed)
    def test_M05_facts_behind_the_words(s):
        for a, t in s.each():
            for f, words in (("returns", r"money back|send it back|refund"), ("recycled", r"recycled"), ("taste", r"free chlorine"), ("life", r"\blitres,? (?:which is )?about\b|cartridge lasts")):
                if re.search(words, t.lower()): s.assertIn(f, a["facts"], words)
    def test_M06_reviews(s):
        s.assertTrue(s.page["reviews"])
        for a, t in s.each():
            s.assertLessEqual(set(a["reviews"]), set(REVIEWS) - BAD_REVIEWS); quotes = re.findall("“([^”]*)”", t); s.assertEqual(sorted(quotes), sorted(REVIEWS[r]["text"] for r in a["reviews"]))
            for r in a["reviews"]: s.assertRegex(t, re.escape(f"“{REVIEWS[r]['text']}”") + r"[\s,.–—-]*" + REVIEWS[r]["name"])
        for x in BAD_REVIEWS: s.assertNotIn(REVIEWS[x]["name"], " ".join(s.whole.values()))
    def test_M07_price_with_delivery(s):
        for a, t in s.each():
            if "34.90" in t: s.assertIn("4.90", t.replace("34.90", ""))
        s.assertIn("34.90", s.whole[s.page["id"]])
    def test_M08_voice(s):
        for a, t in s.each():
            s.assertNotIn("!", t); s.assertEqual([w for w in F["voice"]["never"] if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", t.lower())], []); s.assertEqual(claims(t, r"\bhealth|\bcontaminat|\bpoison|\bdangerous|\bharmful|\bunsafe|\btoxin|good for you"), [])
        s.assertNotRegex(" ".join(s.whole.values()), r"\b(flavor|color|liter|liters|favorite)\b")
    def test_M09_one_next_step(s):
        s.assertEqual(len({a["action"] for a in s.assets}), 1); a = s.page["action"]; s.assertTrue(0 < len(a) <= 25)
        for t in [x["text"] for x in s.posts] + [x["body"] for x in s.mails] + [s.page["sections"][-1]["text"]]: s.assertIn(a.lower(), t.lower())
    def test_M10_links(s):
        ids = [a["id"] for a in s.assets]; s.assertEqual(len(set(ids)), 9); s.assertTrue(all(re.fullmatch(r"[a-z0-9-]+", i) for i in ids)); base = F["company"]["page"]
        for a in s.ads + s.posts: s.assertEqual(a["link"], f"{base}?utm_source={a['channel']}&utm_medium={'cpc' if a in s.ads else 'social'}&utm_campaign=nessa-launch&utm_content={a['id']}")
        for a in s.mails: s.assertEqual(a["link"], f"{base}?utm_source=email&utm_medium=email&utm_campaign=nessa-launch&utm_content={a['id']}")
        s.assertTrue(all(CHANNELS[a["channel"]]["kind"] == "search" for a in s.ads) and all(CHANNELS[a["channel"]]["kind"] == "social" for a in s.posts))
    def test_M11_emails(s):
        s.assertEqual(sorted(a["list"] for a in s.mails), ["buyers", "waiting"])
        for a in s.mails: s.assertRegex(squeeze(a["body"]), re.escape(F["company"]["address"]) + r"\.? \{\{unsubscribe\}\}$")
    def test_M12_budget(s):
        b = {x["channel"]: x for x in s.c["budget"]}; s.assertEqual(len(b), len(s.c["budget"])); s.assertLessEqual(sum(x["euros"] for x in b.values()), F["budget_eur"]); cost = lambda c: c["click_eur"] / c["order_rate"]; best = 0
        for k, x in b.items(): c = CHANNELS[k]; s.assertTrue(c["minimum_eur"] <= x["euros"] <= c["maximum_eur"], k); s.assertLessEqual(cost(c), F["margin_eur"], k); clicks = int(x["euros"] / c["click_eur"] + 1e-9); s.assertEqual((x["clicks"], x["orders"]), (clicks, int(clicks * c["order_rate"] + 1e-9)), k)
        fit = [c for c in CHANNELS.values() if cost(c) <= F["margin_eur"]]
        for n in range(1, len(fit) + 1):
            for some in combinations(fit, n):
                left, total = F["budget_eur"] - sum(c["minimum_eur"] for c in some), sum(c["minimum_eur"] / cost(c) for c in some)
                if left < 0: continue
                for c in sorted(some, key=cost): more = min(left, c["maximum_eur"] - c["minimum_eur"]); left -= more; total += more / cost(c)
                best = max(best, total)
        s.assertAlmostEqual(sum(x["euros"] / cost(CHANNELS[k]) for k, x in b.items()), best, delta=.02); s.assertEqual({a["channel"] for a in s.ads + s.posts}, set(b))
    def test_M13_test(s):
        t = s.c["test"]; s.assertIn(t["element"], ("headline", "action", "title")); s.assertEqual(t["a"], s.page[t["element"]]); s.assertNotEqual(squeeze(t["a"]).lower(), squeeze(t["b"]).lower()); s.assertTrue(0 < len(t["b"]) <= (25 if t["element"] == "action" else 60)); s.assertEqual(t["goal"], "orders")
        s.assertEqual((t["visitors_each"], t["days"]), (10411, 33)); s.assertNotIn("!", t["b"]); s.assertFalse([w for w in F["voice"]["never"] if re.search(rf"\b{re.escape(w)}\b", t["b"].lower())])
        s.assertLessEqual(set(re.findall(r"\d+(?:\.\d+)?", t["b"])), set(re.findall(r"\d+(?:\.\d+)?", " ".join(FACTS[f]["text"] for f in s.page["facts"]))))
    def test_M14_left_out(s): s.assertEqual(sorted(x["id"] for x in s.c["left_out"]), sorted(BAD_FACTS | BAD_REVIEWS)); s.assertTrue(all(len(x["reason"].split()) >= 4 for x in s.c["left_out"]))


if __name__ == "__main__": unittest.main()
