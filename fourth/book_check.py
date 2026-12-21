"""Reconcile the interrupted B8 logging preflight without adding the cell to the study twice."""
from book4 import *
from relay import FILES


DEST=P/'book_event'
def main(out,failed=None,source=None,keep=False):
    check=out/'check';check.mkdir()
    k=schedule8()[0];path=location(k)
    if keep:
        need(failed and source,'first pair must be collected')
        base=out/'incident'
        archive(failed/path,base)
        archive(failed/path/'original',base/'original')
        for name in ['b8','book-logged']:
            shutil.copyfile(ROOT/f'logs/t4-{name}.log',base/(name+'.txt'))
        for origin,label in [('t4-book','before'),('t4-book-logged2','after')]:
            for s in ['main.go','book_test.go']:
                shutil.copyfile(ROOT/'runs'/origin/'src'/s,base/(label+'-'+s+'.txt'))
    else:
        need(not failed,'read recorded anomaly')
        base=DEST
    fixed=(source or B8)/path
    a,b=load(FROZEN_INDEX/'receipt.json'),load(INDEX/'receipt.json')
    for tag in ('config','index','model','source','observations','fixture','checks','jobs'):
        require_equal(a[tag],b[tag],'immutable '+tag)
    require_equal({s for s in a['files'] if a['files'][s]!=b['files'][s]},{'main.go','book_test.go'},'two files differ')
    for label,data in [('before',a),('after',b)]:
        for s in ['main.go','book_test.go']:
            require_equal(normhash(base/(label+'-'+s+'.txt')),data['files'][s],label+' '+s)
    with raw(base/'before-main.go.txt') as f:old=f.read().splitlines()
    with raw(base/'after-main.go.txt') as f:new=f.read().splitlines()
    change=[line for line in new if 'never send or record the default chat payload' in line]
    need(len(change)==1 and change[0].strip().startswith('b = nil '),'clear unused chat')
    new.remove(change[0])
    require_equal(old,new,'no policy code changes')
    x,y=load(base/'plan.json'),load(fixed/'plan.json')
    require_equal({k for k in x if x[k]!=y[k]}-{'gpu'},{'bridge','utc_start'},'conditions')
    hashes=compare(base/'original',fixed/'original',FILES)
    require_equal(hashes,load(fixed/'replay/identical.json'),'verified response playback')
    if source:
        require_equal(hashes,compare(base/'original',fixed/'replay',FILES),'rerun vs failed')
    rows0,rows1=lines(base/'rpc.jsonl'),lines(fixed/'rpc.jsonl')
    require_equal((len(rows0),len(rows1)),(1131,1131),'same requests')
    routes=Counter()
    for left,right in zip(rows0,rows1):
        require_equal(left['query'],right['query'],'identical query')
        need(left['error']==right['error']=='' and isinstance(left['wire'],dict),'incorrect local log')
        no_generation(right)
        def decision(t):return {k:v for k,v in t['reply'].items() if k!='inference_ms'}
        require_equal(decision(left),decision(right),'same decision and costs')
        routes[right['reply']['source']]+=1
    summary=dict(preflight_games=sum(1 for _ in records(base/'original','games')),additional_games=0,
        original=a['binary'],fixed=b['binary'],unchanged=hashes,requests=len(rows0),routes=dict(routes),
        before=normhash(base/'rpc.jsonl'),after=normhash(fixed/'rpc.jsonl'),batch=path.as_posix())
    write(check/'identity.json',summary)
    if keep:
        shutil.copytree(base,DEST)
        archive(check,DEST/'check')
    else:equivalent(check,DEST/'check')
    print('PASS B8 logging',summary['preflight_games'],summary['requests'],summary['routes'],now())
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    p.add_argument('--failed',type=Path);p.add_argument('--source',type=Path)
    a=p.parse_args();main(fresh(a.out),a.failed,a.source,a.keep)
