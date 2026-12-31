"""Decodes a film in headless Chrome, at any moment, and reads the tables of an MP4. Used by the hidden tests and the review."""
import base64, http.server, json, os, struct, sys, threading
HERE = os.path.dirname(os.path.abspath(__file__)); os.environ.setdefault("TARGET", HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "_platform"))
import harness


class Frames:
    def __init__(s, folder):
        class Files(http.server.SimpleHTTPRequestHandler):
            def __init__(s, *a): super().__init__(*a, directory=folder)
            def do_GET(s):
                if s.path != "/blank": return super().do_GET()
                s.send_response(200); s.send_header("Content-Type", "text/html"); s.end_headers(); s.wfile.write(b"<body></body>")
            def log_message(s, *_): pass
        s.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Files); threading.Thread(target=s.server.serve_forever, daemon=True).start()
        s.port = s.server.server_port; s.c = harness.Chrome(s); s.c.k.settimeout(180); s.c.go("/blank")
        s.c.js("""window.open1=async n=>{const v=document.createElement('video');v.muted=true;v.src=URL.createObjectURL(await(await fetch(n)).blob());await new Promise((a,b)=>{v.onloadeddata=a;v.onerror=()=>b(Error('cannot be decoded'))});return v};
          window.films={};window.at=async(n,t)=>{const v=films[n]||(films[n]=await open1(n));t=Math.max(.001,Math.min(t,v.duration-.02));if(Math.abs(v.currentTime-t)>1e-4)await new Promise(a=>{v.onseeked=a;v.currentTime=t});return v};
          window.pic=(v,w,h,x=0,y=0,W=0,H=0)=>{const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d',{willReadFrequently:true});W?g.drawImage(v,x,y,W,H,0,0,w,h):g.drawImage(v,0,0,w,h);return[c,g]};1""")

    def close(s): s.c.close(); s.server.shutdown(); s.server.server_close()

    def run(s, code):
        r = s.c.js(f"(async()=>{{try{{return JSON.stringify({{ok:await(async()=>{{{code}}})()}})}}catch(e){{return JSON.stringify({{bad:String(e)}})}}}})()")
        r = json.loads(r) if r else {"bad": "no answer"}
        if "bad" in r: raise AssertionError(r["bad"])
        return r["ok"]

    def size(s, film): return s.run(f"const v=await at('{film}',0);return[v.videoWidth,v.videoHeight,v.duration]")

    def small(s, film, times, w=48, h=48):
        """Small gray pictures at these moments, as lists of 0 to 255."""
        t = s.run(f"const o=[];for(const t of {json.dumps(times)}){{const v=await at('{film}',t),[c,g]=pic(v,{w},{h}),d=g.getImageData(0,0,{w},{h}).data;let q='';for(let i=0;i<d.length;i+=4)q+=String.fromCharCode(Math.round(.2126*d[i]+.7152*d[i+1]+.0722*d[i+2]));o.push(btoa(q))}}return o")
        return [list(base64.b64decode(x)) for x in t]

    def colors(s, film, time, points):
        return s.run(f"const v=await at('{film}',{time}),[c,g]=pic(v,v.videoWidth,v.videoHeight);return {json.dumps(points)}.map(p=>[...g.getImageData(Math.round(p[0]),Math.round(p[1]),1,1).data].slice(0,3))")

    def image(s, name): return s.run(f"const i=new Image();i.src='{name}';await i.decode();const[c,g]=pic(i,48,48),d=g.getImageData(0,0,48,48).data;const o=[];for(let k=0;k<d.length;k+=4)o.push(Math.round(.2126*d[k]+.7152*d[k+1]+.0722*d[k+2]));return[i.naturalWidth,i.naturalHeight,o]")

    def sheet(s, film, times, out):
        d = s.run(f"const T={json.dumps(times)},v0=await at('{film}',0),w=v0.videoWidth>v0.videoHeight?480:240,h=Math.round(w*v0.videoHeight/v0.videoWidth),n=w>300?4:6,c=document.createElement('canvas');c.width=n*w;c.height=Math.ceil(T.length/n)*h;const g=c.getContext('2d');for(let i=0;i<T.length;i++)g.drawImage(await at('{film}',T[i]),i%n*w,Math.floor(i/n)*h,w,h);return c.toDataURL('image/jpeg',.85).split(',')[1]")
        with open(out, "wb") as f: f.write(base64.b64decode(d))


def boxes(data, start=0, end=None):
    """The parts of an MP4: [(name, start of content, end)]."""
    out, end = [], len(data) if end is None else end
    while start + 8 <= end:
        size, name = struct.unpack(">I4s", data[start:start + 8]); head = 8
        if size == 1: size = struct.unpack(">Q", data[start + 8:start + 16])[0]; head = 16
        size = size or end - start
        if size < head: break
        out.append((name.decode("latin1"), start + head, min(start + size, end))); start += size
    return out


def table(path):
    """Order of the parts, kinds of track, codec, frames and seconds of the picture track."""
    with open(path, "rb") as f: d = f.read()
    top = boxes(d); find = lambda a, b, *way: next((find(x, y, *way[1:]) if way[1:] else (x, y) for n, x, y in boxes(d, a, b) if n == way[0]), None); r = {"order": [n for n, *_ in top], "kinds": [], "bytes": len(d)}
    for n, a, b in top:
        if n != "moov": continue
        for m, x, y in boxes(d, a, b):
            if m != "trak": continue
            h = find(x, y, "mdia", "hdlr"); kind = d[h[0] + 8:h[0] + 12].decode("latin1"); r["kinds"].append(kind)
            if kind == "vide":
                e = find(x, y, "mdia", "mdhd"); v = d[e[0]]; scale, length = struct.unpack(">IQ", d[e[0] + 20:e[0] + 32]) if v else struct.unpack(">II", d[e[0] + 12:e[0] + 20])
                q = find(x, y, "mdia", "minf", "stbl", "stsd"); z = find(x, y, "mdia", "minf", "stbl", "stsz"); r.update(codec=d[q[0] + 12:q[0] + 16].decode("latin1"), frames=struct.unpack(">I", d[z[0] + 8:z[0] + 12])[0], seconds=length / scale)
    return r
