"""Rebuild the other three readers and the editable report offline. Validate decoded payloads as well as templates."""
from argparse import ArgumentParser
from pathlib import Path
import base64,gzip,hashlib,re
from lab3 import ROOT,fresh,require_equal,need
import traces3,decision_view,cost_view,report3

def signature(p):
    # zlib versions may produce distinct gzip headers or coding for the very same JSON.
    def unpack(m):
        data=gzip.decompress(base64.b64decode(m[0],validate=True))
        return '<decoded-'+hashlib.sha256(data).hexdigest()+'>'
    normalized=re.sub(r'H4sI[a-zA-Z0-9+/]{40,}={0,2}',unpack,p.read_text(encoding='utf8'))
    return hashlib.sha256(normalized.encode()).hexdigest()

def run(folder):
    targets=[]
    for topic,suffix in [('gate','-Gate'),('decision','-Decision'),('price','')]:
        out=folder/topic
        if topic=='gate':traces3.render(out)
        elif topic=='decision':decision_view.render(out)
        else:cost_view.build(out,out/'single.html')
        files=sorted(x for x in out.rglob('*') if x.is_file())
        need(files,'reader data')
        for actual in files:
            key=actual.relative_to(out).as_posix()
            if key=='single.html':
                expected=ROOT/'output'/('NPC-Phase3'+suffix+'.html')
            else:
                if topic=='gate' and key=='index.html':key='gate.html'
                expected=traces3.STATIC/key
            require_equal(signature(actual),signature(expected),str(expected))
            targets.append(expected)
        print('verified',topic,len(files),'parts',flush=True)
    report3.book(folder/'book.html')
    require_equal(signature(folder/'book.html'),signature(traces3.STATIC/'book.html'),'report')
    need(len(targets)==len(set(targets)),'unique reader sources')
    print('checked',len(targets),'source and portable reader files and',len(report3.pages),'pages',flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    run(fresh(p.parse_args().out))
