"""Count identical model inputs across all real streams without calling any model. Stage order is file order."""
from raw_check4 import P,ROOT,check,same,jsonfile,stream,table,readcsv,norm
from hashlib import sha256
from collections import Counter
from argparse import ArgumentParser
from pathlib import Path
import json,math,shutil

MATCHES=['A1','A5b','B1','C3real','C7']
EXTRA=['B4','C8']
LEDGER=['bodies','tokens','unique_here','new_global','seen_global','repeated_here','previous_stage','changed_answer','changed_score',
        'changed_pair','changed_tokens','max_score_change']
DEST=P/'consistency'
def key(w):
    return sha256(json.dumps(w,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8')).digest()

def game(name):
    src=P/name
    if name.startswith('check'):
        slots=[('service',src)]
    else:
        slots=[(t['block']+'/'+t['job'],src/t['block']/t['job']) for t in jsonfile(src/'schedule.json')]
    for tag,root in slots:
        with stream(root/'rpc.jsonl') as f:
            for j,l in enumerate(f,1):
                item=json.loads(l)
                w=item['wire'];reply=item['reply']
                if w is None:
                    check(not reply['prompt_tokens'] and not reply['completion_tokens'],'local only')
                    continue
                kind='service' if name.startswith('check') else 'warm' if j<3 else 'game'
                same(len(w),5,'five real questions')
                for i,(body,ans) in enumerate(zip(w,reply['probes'],strict=True)):
                    lp={v['token']:v['logprob'] for v in ans['scores']}
                    same(set(lp),{'Y','N'},'binary')
                    same(lp['Y']-lp['N'],ans['value'],'Y-N')
                    yield kind,tag,j,i,body,ans['raw'],lp,ans['prompt_tokens'],ans['completion_tokens']

def wording(name):
    with stream(P/name/'responses.jsonl') as f:
        for j,l in enumerate(f,1):
            item=json.loads(l);req=item['request'];ans=item['reply'];one,=ans['choices']
            lp={v['token']:v['logprob'] for v in one['logprobs']['content'][0]['top_logprobs']}
            same(set(lp),{'Y','N'},'binary')
            token=one['message']['content'];used=ans['usage']
            yield 'text',req['variant'],j,req['item'],req['body'],token,lp,used['prompt_tokens'],used['completion_tokens']

def account(name,counts):
    if name in EXTRA:
        q=jsonfile(P/name/'session.json')
        expected={'text':(q['calls'],q['tokens'])}
    elif name.startswith('check'):
        q=jsonfile(P/name/'derived/summary.json')
        expected={'service':(q['generations'],q['tokens'])}
    else:
        q=jsonfile(P/name/'derived/summary.json')
        expected={'game':(q['invocations'],q['tokens']),'warm':(q['warm_invocations'],q['warm_tokens'])}
    same({k:tuple(v) for k,v in counts.items()},expected,'source counts '+name)

def run(out,keep,partial):
    check(out.is_relative_to(ROOT/'tmp') or out.is_relative_to(ROOT/'runs'),'review directory')
    check(not partial or not keep,'partial data only for development checks')
    out.mkdir(parents=True)
    names=[t.name for t in sorted(P.glob('check*')) if (t/'rpc.jsonl').exists() or (t/'rpc.jsonl.gz').exists()]
    names+=['A1','A5b','B1','B4']+([] if partial else ['C3real','C7','C8'])
    check(names[0]=='check1','initial check')
    seen={};problems=[];data=[];counter=[];across=Counter()
    for name in names:
        filled=Counter({k:0 for k in LEDGER})
        here=set();counts={}
        for role,slot,record,i,w,a,lp,p,c in (wording(name) if name in EXTRA else game(name)):
            uid=key(w)
            check(a in ['Y','N'] and all(math.isfinite(y) for y in lp.values()) and p>0 and c>0,'structured answer and counted')
            totals=counts.setdefault(role,[0,0])
            totals[0]+=1;totals[1]+=p+c;filled['bodies']+=1;filled['tokens']+=p+c
            if uid not in here:filled['unique_here']+=1
            else:filled['repeated_here']+=1
            value=lp['Y'],lp['N']
            if uid not in seen:
                filled['new_global']+=1
                seen[uid]=(name,slot,record,i,a,value,p,c)
            else:
                filled['seen_global']+=1
                ref=seen[uid]
                if ref[0]!=name:
                    filled['previous_stage']+=1
                    across[ref[0],name]+=1
                delta=abs((lp['Y']-lp['N'])-(ref[5][0]-ref[5][1]))
                filled['max_score_change']=max(filled['max_score_change'],delta)
                filled['changed_answer']+=int(ref[4]!=a);filled['changed_score']+=int(delta!=0)
                filled['changed_pair']+=int(ref[5]!=value);filled['changed_tokens']+=int(ref[6:]!=(p,c))
                if ref[4:]!=(a,value,p,c):
                    problems.append(dict(sha256=uid.hex(),stage=name,slot=slot,line=record,item=i,
                       original=ref[0],slot0=ref[1],line0=ref[2],item0=ref[3],answer0=ref[4],answer=a,
                       absolute_delta=delta,logits0=str(ref[5]),logits=str(value),usage0=str(ref[6:]),usage=str((p,c))))
            here.add(uid)
        account(name,counts)
        same(filled['bodies'],filled['new_global']+filled['seen_global'],'all occurrences')
        same(filled['bodies'],filled['unique_here']+filled['repeated_here'],'distinct bodies')
        counter.extend(dict(stage=name,role=k,questions=v[0],tokens=v[1]) for k,v in counts.items())
        data.append(dict(stage=name,**filled))
        print('VERIFIED',name,filled['bodies'],filled['unique_here'],filled['seen_global'],len(problems),flush=True)
    table(out/'streams.csv',counter)
    table(out/'matches.csv',[dict(first=a,stage=b,questions=y) for (a,b),y in sorted(across.items())])
    table(out/'comparisons.csv',data)
    if problems:table(out/'differences.csv',problems)
    report={'generations':sum(r['bodies'] for r in data),'tokens':sum(r['tokens'] for r in data),
            'unique_inputs':len(seen),'repeated':sum(r['seen_global'] for r in data),
            'different_records':len(problems),'max_delta':max(r['max_score_change'] for r in data),
            'stage_order':names,'additional_calls':0}
    same(report['generations'],report['unique_inputs']+report['repeated'],'repeated bodies')
    (out/'proof.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8',newline='\n')
    if not partial:
        if keep:
            DEST.mkdir(parents=True)
            for f in out.iterdir():shutil.copyfile(f,DEST/f.name)
        same({f.name:norm(f) for f in out.iterdir()},{f.name:norm(f) for f in DEST.iterdir()},'reconstructed full prompt census')
    print('COMPLETE consistency',report)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    p.add_argument('--partial',action='store_true')
    a=p.parse_args();run(a.out.resolve(),a.keep,a.partial)
