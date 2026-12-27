"""Screens for the blind review: TARGET=<build folder> python3 -B shots.py OUT_DIR [--serve PORT]
The same example data and the same screens for every build, at 1280 and 375 pixels wide. With --serve the site stays up on PORT afterwards."""
from test_hidden import *
from test_hidden import T as Base

out = os.path.abspath(sys.argv[1]); os.makedirs(out, exist_ok=True)


def shot(b, name, width):
    size = b.js("[document.documentElement.scrollWidth,document.documentElement.scrollHeight]"); h = min(max(size[1], 800), 4000)
    d = b.cmd("Page.captureScreenshot", format="png", captureBeyondViewport=True, clip={"x": 0, "y": 0, "width": max(size[0], width), "height": h, "scale": 1})
    with open(f"{out}/{name}-{width}.png", "wb") as f: f.write(base64.b64decode(d["data"]))
    notes.append(f"{name}-{width}: page is {size[0]} px wide in a {width} px window")


class S(Base):
    def runTest(s):
        ids = {}
        pages = [("dan", "/applications"), ("zoe", "/queue"), ("ivy", "/applications"), ("ada", "/applications"), ("amal", "/applications")]
        def main_screens(tag):
            for w in (1280, 375):
                for who, path in pages: b = s.chrome(who, w); b.go(path); time.sleep(.5); shot(b, f"{tag}-{who}-main", w); b.close()
        main_screens("1-empty")
        long = s.make(s.u("amal"), 1, "Extension with a roof garden, solar panels and a separate entrance on the north side"); ids["draft"] = s.make(s.u("amal"), 2, "Garden studio")
        ids["review"] = s.new(title="Corner bakery", address="12 Mill Street", category="commercial"); ids["unpaid"] = s.new(paid=False, title="Garage")
        r = ids["returned"] = s.new(title="Two-storey house", address="7 Bay Road"); s.dec("zoe", r, "request_changes", "Show the distance to the north boundary.", "Add the drain."); s.dec("sam", r)
        j = s.new(title="Boat shed"); s.dec("zoe", j, "reject", "The plot is in a protected area.")
        a = ids["approved"] = s.approved(title="Villa Palm"); v = s.book(a)[1]["id"]
        for n in range(12): s.new(title=f"Row house {n + 1}", address=f"{n + 1} Station Lane")
        s.day("2026-12-02"); s.res(v); s.day("2026-12-20"); main_screens("2-data")
        for w in (1280, 375):
            b = s.chrome(None, w); b.go("/login"); shot(b, "3-sign-in", w); b.fill("Email", "amal@example.test"); b.fill("Password", "wrong"); b.click("Sign in"); time.sleep(.5); shot(b, "3-sign-in-error", w); b.go("/"); shot(b, "4-public", w); b.close()
            b = s.chrome("amal", w)
            for k in ("draft", "unpaid", "returned", "approved"): b.go("/applications/" + ids[k]); time.sleep(.4); shot(b, f"5-applicant-{k}", w)
            b.go("/applications/new"); shot(b, "6-new", w); b.fill("Title", "Pool house"); b.fill("Address", "3 Lake View"); b.fill("Category", "residential"); b.fill("Floor area", "0"); b.click("Save draft"); time.sleep(.6); shot(b, "6-new-error", w); b.close()
            for who in ("zoe", "ivy", "dan"): b = s.chrome(who, w); b.go("/applications/" + ids["review" if who == "zoe" else "approved"]); time.sleep(.4); shot(b, f"7-{who}-detail", w); b.close()
        b = s.chrome("zoe", 1280); b.go("/applications/" + ids["review"]); b.fill("Decision", "approve"); b.click("Record decision"); time.sleep(.8); shot(b, "8-after-decision", 1280)
        with open(out + "/sizes.txt", "w") as f: f.write("\n".join(notes) + "\n")
        print("saved", len(notes), "screens;", json.dumps(ids), flush=True)
        if "--serve" in sys.argv:
            port = int(sys.argv[sys.argv.index("--serve") + 1]); s.a.kill(); s.a.log = open(os.devnull, "ab")
            s.a.proc = subprocess.Popen([sys.executable, "app.py", "--port", str(port), "--db", s.a.dir + "/data.db", "--seed", s.a.dir + "/seed.json", "--clock", s.a.dir + "/clock"], cwd=WORK, stdout=s.a.log, stderr=s.a.log)
            print("serving on", port, flush=True); s.a.proc.wait()


notes = []
r = unittest.TextTestRunner().run(S()); sys.exit(not r.wasSuccessful())
