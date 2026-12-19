"""Embed the leave-out estimates and every crossed diagnostic cell into a local report."""
from lab3 import *
from traces3 import STATIC,dump,compact
from sensitivity import PAIRS
def text():
    data=list(records(D/'S/derived','details'))
    def format_row(r):
        keys=('mode','axis','value')
        return {k:v if k in keys else (float(v) if v else None) for k,v in r.items() if k not in ('stage','label','ref')}
    items=[]
    for stage,groups in PAIRS.items():
        for x,y in groups:
            rows=[format_row(r) for r in data if (r['stage'],r['label'],r['ref'])==(stage,x,y)]
            first=rows[0]
            need(first['mode']=='all' and first['n'] in (1152,2304),'scope')
            blocks=[v for v in rows if v['mode']=='cell']
            need(len(blocks)==len({r['value'] for r in blocks})==36,'balanced cells')
            for k in ('gain','loss','retained','neither','n'):
                require_equal(sum(v[k] for v in blocks),first[k],'cell composition')
            items.append(dict(stage=stage,name=x,base=y,rows=rows))
    need(sum(len(it['rows']) for it in items)==len(data)==634,'all scopes')
    template=(STATIC/'sensitivity.shell.html').read_text(encoding='utf8')
    template=template.replace('/*STYLE*/',(STATIC/'sensitivity.css').read_text(encoding='utf8'))
    template=template.replace('/*LOGIC*/',(STATIC/'sensitivity.js').read_text(encoding='utf8'))
    return template.replace('/*DATA*/',compact(items))

def render(test=False):
    s=text()
    for target,val in [(STATIC/'sensitivity.html',s),(ROOT/'output/NPC-Phase3-Robustness.html',s.replace('href="index.html"','href="NPC-Phase3.html"'))]:
        if test:require_equal(target.read_text(encoding='utf8')==val,True,'regenerate '+str(target))
        else:dump(target,val)
    print('verified 634 results',len(s),'characters')
if __name__=='__main__':render('--check' in sys.argv)
