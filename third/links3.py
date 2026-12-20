"""Check all local document and viewer references without opening a network connection."""
import argparse,html.parser,re
from pathlib import Path
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parents[1]

class Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__();self.files=[];self.ids=set()
    def handle_starttag(self,tag,attrs):
        for k,v in attrs:
            if k in ('src','href') and v:self.files.append(v)
            if k=='id':
                if v in self.ids:raise ValueError('duplicate id '+v)
                self.ids.add(v)

def check(preview):
    count=0;issues=[]
    files=sorted((ROOT/'third').rglob('*.md'))
    files+=sorted(p for p in (ROOT/'phase3').glob('*.html') if not p.name.endswith('.shell.html'))
    files+=sorted((ROOT/'output').glob('NPC-Phase3*.html'))
    for src in files:
        doc=src.read_text(encoding='utf8')
        if src.suffix=='.md':
            links=re.findall(r'\]\(([^)\n]+)\)',doc)
        else:
            parser=Links();parser.feed(doc);parser.close()
            links=parser.files
        for link in links:
            if link.startswith('#'):
                if src.suffix=='.html' and link[1:] not in parser.ids:issues.append([src.name,link])
                continue
            path=unquote(link.split('#',1)[0])
            if preview and (path.endswith('NPC第三阶段实验报告.pdf') or path=='../third/README.md'):continue
            dest=(src.parent/path).resolve()
            count+=1
            if not dest.is_relative_to(ROOT) or not dest.exists():issues.append([src.name,link])
    if issues:
        for s,k in issues:print('missing',s,k)
        raise ValueError(f'{len(issues)} links')
    if not preview:
        required=['third/README.md','phase3/book.html','phase3/index.html','output/pdf/NPC第三阶段实验报告.pdf']
        for x in required:
            if not (ROOT/x).is_file():raise ValueError(x)
    print('Verified local links',count,'in',len(files),'texts')
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--preview',action='store_true')
    check(parser.parse_args().preview)
