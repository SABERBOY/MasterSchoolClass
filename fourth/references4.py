"""Verify that reader links and local evidence citations resolve from the distributed tree."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import unquote,urlsplit
from collections import Counter
import json,re,argparse

ROOT=Path(__file__).resolve().parents[1]
PAGES=['index','mechanism','tactics','maps','replay']
SUFFIX=['','-Mechanism','-Tactics','-Maps','-Replay']

class Local(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=[];self.to=[];self.sources=[];self.text=[];self.script=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if 'href' in a:self.to.append(a['href'])
        if 'src' in a:self.sources.append(a['src'])
        if tag=='script' and a.get('id')=='payload':self.script=True
    def handle_data(self,s):
        if self.script:self.text.append(s)
    def handle_endtag(self,tag):
        if tag=='script':self.script=False

def link(src,target):
    parts=urlsplit(target)
    if parts.netloc or parts.scheme or not parts.path:return False
    p=(src.parent/unquote(parts.path)).resolve()
    if not p.is_relative_to(ROOT) or not p.exists():
        raise ValueError(f'Missing link in {src.name} toward {target}')
    return True

def read(src):
    h=Local()
    html=src.read_text(encoding='utf8')
    h.feed(html);h.close()
    duplicates=[k for k,v in Counter(h.ids).items() if v>1]
    if duplicates or h.sources:raise ValueError((src.name,duplicates,h.sources))
    for x in h.to:
        if not x.startswith('#') and not link(src,x):raise ValueError((src,x))
    return h

def references(preview=False,skip_reader=False):
    paths=sorted((ROOT/'fourth').rglob('*.md'))
    if not paths:raise ValueError('Missing research notes')
    links=0
    for p in paths:
        for x in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf8')):
            if preview and (p.parent/x).resolve().is_relative_to(ROOT) and not (p.parent/x).exists():continue
            links+=int(link(p,x))
    print('DOCUMENTS',len(paths),'local references',links)
    if skip_reader:return
    book=read(ROOT/'phase4/book.html')
    if not book.ids:raise ValueError('Missing print pages')
    if any(x[1:] not in book.ids for x in book.to if x.startswith('#')):raise ValueError('Print page links')
    print('PRINT',len(book.ids),'anchors')
    for name,suffix in zip(PAGES,SUFFIX):
        path=ROOT/'phase4'/(name+'.html')
        d=read(path)
        data=json.loads(''.join(d.text))
        refs=data.pop('links')
        if list(refs)!=PAGES or not all(link(path,v) for v in refs.values()):raise ValueError(name)
        ext=ROOT/'output'/('NPC-Phase4'+suffix+'.html')
        if ext.exists():
            other=json.loads(''.join(read(ext).text))
            if not all(link(ext,v) for v in other.pop('links').values()) or data!=other:raise ValueError('Alternate view '+name)
        print('GUIDE',name,len(d.ids),'anchors',len(d.to),'static links')
    print('ALL LOCAL REFERENCES VERIFIED')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--preview',action='store_true')
    a=p.parse_args()
    references(a.preview,a.preview)
