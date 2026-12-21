"""Local-only self-contained readers. Each page is assembled directly from verified measurements."""
from base4 import *
from html import escape
from argparse import ArgumentParser
import importlib

SITE=ROOT/'phase4';OUTPUT=ROOT/'output'
PAGES={'index':('','研究概览'),'mechanism':('-Mechanism','纯状态对照'),'tactics':('-Tactics','战术场景'),
       'maps':('-Maps','跨图复验'),'replay':('-Replay','逐局回放')}

def title(slug,standalone):
    return ('NPC-Phase4'+PAGES[slug][0] if standalone else slug)+'.html'
def json_text(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
def compact(path,key):
    return list(records(P/path,key))
def read(k):return (SITE/k).read_text(encoding='utf8')
def packed(slug,payload,standalone,solo=False):
    names={s:title(s,standalone) for s in PAGES}
    nav=''.join('<a href="'+names[s]+'"'+(' aria-current="page"' if s==slug else '')+'>'+label+'</a>' for s,(_,label) in PAGES.items())
    heading=PAGES[slug][1]
    pdf=('' if standalone else '../output/')+'pdf/NPC第四阶段实验报告.pdf'
    extra=f'<nav aria-label="实验章节">{nav}</nav><a class="download" href="{pdf}">实验报告 <span>PDF ↗</span></a>'
    if solo:
        extra='<span class="note">用户指定对局 · 离线回放</span>';names['index']='#main'
    style=read('reader.css')+'\n'+read(slug+'.css')
    body=read(slug+'.shell.html')
    js=read('ui4.js')+'\n'+read(slug+'.js')
    if 'panels' in payload:
        style+='\n'+read('panel.css')
        js+='\n'+read('panel.js')+'\npairedBrowser("#comparison",DATA.panels);'
    if 'clock' in payload:
        need('panels' in payload and 'id="comparison"' in body,'clock browser anchor')
        mark='<section class="paper pad chapter" id="comparison">'
        body=body.replace(mark,'<section class="paper pad chapter" id="runtime"></section>\n '+mark)
        need('id="runtime"' in body,'browser added')
        js+='\n'+read('clock.js')
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; font-src data:; connect-src 'none'; base-uri 'none'; object-src 'none';">
<title>{heading} · 战术 NPC 第四阶段实验</title>
<style>{style}</style></head>
<body class="{slug}"><a class="skip" href="#main">跳到正文</a>
<header><div class="mast limit"><a class="symbol" aria-label="实验概览" href="{names['index']}"><svg viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="8" fill="#12574f"/><path d="M9 16V9h7M20 9h7v7M27 20v7h-7M16 27H9v-7" stroke="#fbfaf6" stroke-width="2" fill="none"/><path fill="#e6b469" d="M18 12l6 10h-12z"/></svg><span>战术 NPC <b>04</b></span></a>
{extra}</div></header>
<main id="main" class="limit">{body}</main>
<footer class="limit"><span>硕士论文实验记录　/　第四阶段　·　2026</span><span>开发实验　·　固定对手、微策略与延迟　·　离线阅读</span></footer>
<script type="application/json" id="payload">{json_text(dict(**payload,links=names))}</script>
<script>"use strict";\n{js}</script></body></html>"""

def generate(slug,groups=None):
    if slug=='replay':
        from episodes4 import cases,scopes
        return cases(groups or list(dict.fromkeys(x.stage for x in scopes())))
    return importlib.import_module('data_'+slug+'4').data()
def emit(slug,trial=None,groups=None,check=False):
    need(not groups or trial,'subsets belong in a preview')
    values=generate(slug,groups)
    for standalone in ([True] if trial else [True,False]):
        file=(trial or (OUTPUT if standalone else SITE))/title(slug,standalone)
        s=packed(slug,values,standalone)
        if check:
            if not standalone or file.exists():require_equal(file.read_text(encoding='utf8')==s,True,'page '+file.name)
        else:
            file.parent.mkdir(exist_ok=True,parents=True)
            file.write_text(s,encoding='utf8',newline='\n')
        print('CHECK' if check else 'BUILT',file,len(s.encode()),now(),flush=True)
if __name__=='__main__':
    a=ArgumentParser();a.add_argument('pages',nargs='+',choices=PAGES)
    a.add_argument('--preview',type=Path);a.add_argument('--groups',nargs='+');a.add_argument('--check',action='store_true')
    args=a.parse_args()
    dest=fresh(args.preview) if args.preview else None
    for label in args.pages:emit(label,dest,args.groups,args.check)
