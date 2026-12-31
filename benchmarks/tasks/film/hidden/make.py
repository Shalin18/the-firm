"""Makes the reference film from its source: python3 make.py FOLDER. Records again only what changed."""
import base64, hashlib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from frames import HERE, Frames

out = os.path.abspath(sys.argv[1]); src = out + "/source"; tool = os.path.join(HERE, "../../../../skills/firm/assets/record.mjs")
mark = hashlib.sha256(b"".join(open(f"{src}/{n}", "rb").read() for n in ("list.mjs", "chart.mjs", "scene.html"))).hexdigest(); done = src + "/made.txt"
if not os.path.exists(done) or open(done).read() != mark:
    def record(x): subprocess.run(["node", tool, src + "/scene.html", f"{out}/{x[0]}", "--size", x[1], "--fps", "30", "--mbps", "5", "--replace"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with ThreadPoolExecutor(2) as pool: list(pool.map(record, (("film.mp4", "1920x1080"), ("film-tall.mp4", "1080x1920"))))
    code = f"""import {{shots,chartAt,sources}} from '{src}/list.mjs';import {{bars}} from '{src}/chart.mjs';import {{writeFileSync as w}} from 'node:fs';
      const t=s=>'00:00:'+s.toFixed(3).padStart(6,'0');w('{out}/film.json',JSON.stringify({{shots:shots.map(({{seen,...s}})=>s),chart:{{at:chartAt,wide:bars(1920,1080),tall:bars(1080,1920)}},sources}},null,1));
      w('{out}/descriptions.vtt','WEBVTT\\n\\n'+shots.map(s=>`${{t(s.start)}} --> ${{t(s.end)}}\\n${{s.seen}}\\n`).join('\\n'))"""
    subprocess.run(["node", "--input-type=module", "-e", code], check=True); f = Frames(out)
    try:
        with open(out + "/poster.jpg", "wb") as p: p.write(base64.b64decode(f.run("const v=await at('film.mp4',16),[c]=pic(v,1920,1080);return c.toDataURL('image/jpeg',.85).split(',')[1]")))
    finally: f.close()
    with open(done, "w") as h: h.write(mark)
