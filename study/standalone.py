"""Self-contained reader with the report and all D/F/H/K scheduled replays for any local path."""
import base64,re,argparse,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def standalone(out):
    directory=ROOT/"phase2"
    body=(directory/"index.html").read_text(encoding="utf8")
    def text(name):return (directory/name).read_text(encoding="utf8")
    def script(source):
        if "</script" in source.lower():raise ValueError("unsafe script terminator")
        return "<script>\n"+source+"\n</script>"
    css=text("reader.css")
    body=body.replace('<link rel="stylesheet" href="reader.css">',"<style>\n"+css+"\n</style>")
    body=body.replace('<script defer src="data.js"></script><script defer src="reader.js"></script>',"")
    body=re.sub(r'<a class="read" href="[^"]+">','<a class="read" target="_blank" rel="noopener" href="#">',body)
    body=re.sub(r'<a href="\.\./docs/.+?</footer>',"独立阅读版 · 完整数据与操作记录见实验档案压缩包</footer>",body,flags=re.S)
    traces="\n".join(text(f"traces/block{i}.js") for i in range(1,91))
    blob=(ROOT/"output/pdf/NPC第二阶段实验报告.pdf").read_bytes()
    encoded=base64.b64encode(blob).decode("ascii")
    sources=[text("data.js"),'window.LAB_TRACE={};\n'+traces,
        'document.querySelector(".read").href=URL.createObjectURL(new Blob([Uint8Array.from(atob("'+encoded+'"),c=>c.charCodeAt(0))],{type:"application/pdf"}));',
        text("reader.js")]
    body=body.replace("</body>",("\n".join(script(s) for s in sources))+"\n</body>")
    if re.search(r'<(?:script|img|link)\s+[^>]*(?:src|href)=',body) or "../docs/" in body:raise ValueError("external resources")
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(body,encoding="utf8",newline="\n")
    print(out,out.stat().st_size)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    original=ROOT/"output/NPC-Phase2.html"
    p.add_argument("out",nargs="?",type=Path,default=original)
    p.add_argument("--compare",action="store_true")
    a=p.parse_args()
    if a.compare and (a.out.exists() or a.out.resolve()==original.resolve()):
        raise ValueError("compare with a fresh output file")
    standalone(a.out)
    if a.compare:
        digest=lambda f:hashlib.sha256(f.read_bytes()).digest()
        if digest(a.out)!=digest(original):raise ValueError("offline reader mismatch")
        print("Same offline HTML, report and replay payloads")
