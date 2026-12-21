"""Preflight four textual variants with the local tokenizer, then compare with actual server usage.
Only 'measure' needs the model checkout and Transformers. It never loads model weights.
"""
import json,csv,hashlib,os
from pathlib import Path
from argparse import ArgumentParser
from collections import defaultdict
from itertools import zip_longest
from statistics import fmean

HOME=Path(__file__).resolve().parents[1]
FIELDS='case_id variant item digest inputs reserved'.split()
LIMIT=1024

def key(r):
    raw=json.dumps(r['body'],sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    return r['case_id'],r['variant'],int(r['item']),hashlib.sha256(raw).hexdigest()

def prepare(out,source):
    from split_text import branches,fresh,requests
    rows,queries=branches(fresh(out),source)
    count=0
    with (out/'stimuli.jsonl').open('x',encoding='utf8') as f:
        for req in requests(rows,queries):
            count+=1
            f.write(json.dumps(req,ensure_ascii=False,separators=(',',':'))+'\n')
    if count!=20*len(rows):raise ValueError('missing stimuli')
    print('PREPARED',len(rows),count,flush=True)

def measure(src,out):
    os.environ['HF_HUB_OFFLINE']='1'
    os.environ['TOKENIZERS_PARALLELISM']='false'
    from transformers import AutoTokenizer
    from importlib.metadata import version
    root=HOME/'weights/qwen-awq'
    t=AutoTokenizer.from_pretrained(str(root),local_files_only=True,trust_remote_code=False)
    with (src/'stimuli.jsonl').open(encoding='utf8') as f:inputs=[json.loads(s) for s in f]
    out.mkdir(parents=True)
    lengths=defaultdict(list)
    with (out/'expected.csv').open('x',encoding='utf8',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(FIELDS)
        for i in range(0,len(inputs),200):
            batch=inputs[i:i+200]
            prompts=t.apply_chat_template([q['body']['messages'] for q in batch],tokenize=False,add_generation_prompt=True)
            tokens=t(prompts,add_special_tokens=False)['input_ids']
            for q,tok in zip(batch,tokens,strict=True):
                reserved=q['body']['max_tokens']
                if len(tok)+reserved>LIMIT:raise ValueError('too long '+str(key(q)))
                lengths[q['variant']].append(len(tok))
                w.writerow([*key(q),len(tok),reserved])
    meta=dict(limit=LIMIT,transformers=version('transformers'),tokenizers=version('tokenizers'),
        files={k:hashlib.sha256((root/k).read_bytes()).hexdigest() for k in ('tokenizer.json','tokenizer_config.json')},
        counts={k:dict(n=len(v),minimum=min(v),maximum=max(v),total=sum(v)) for k,v in sorted(lengths.items())})
    (out/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8')
    print('MEASURED',meta,flush=True)

def compare(out,keep):
    from base4 import P,lines,load,raw,records,location,require_equal,need,table,release,fresh
    counts=defaultdict(list)
    for stage in ('C3real','C7'):
        src=P/stage
        for task in load(src/'schedule.json'):
            for a in lines(src/location(task)/'rpc.jsonl')[2:]:
                if not a['wire']:continue
                probes=a['reply']['probes']
                for b,r in zip(a['wire'],probes,strict=True):
                    j=r['prompt_tokens']
                    need(0<j<=LIMIT-b['max_tokens'],'input context')
                    counts[stage,task['kind']].append((j,r['completion_tokens'],b['max_tokens']))
        require_equal(sum(len(v) for (k,_),v in counts.items() if k==stage),load(src/'derived/summary.json')['invocations'],'all questions')
    forecast=P/'text_forecast'
    seen=load(forecast/'metadata.json')['counts']
    with raw(P/'C8/responses.jsonl') as f:
        for x,s in zip_longest(records(forecast,'expected'),f):
            need(x and s,'predicted and actual inputs')
            d=json.loads(s);q=d['request'];actual=d['reply']['usage'];v=q['variant']
            require_equal(key(q),(x['case_id'],x['variant'],int(x['item']),x['digest']),'predefined request')
            require_equal(q['body']['max_tokens'],int(x['reserved']),'budget')
            require_equal(actual['prompt_tokens'],int(x['inputs']),'tokenizer vs service')
            counts['C8',v].append((actual['prompt_tokens'],actual['completion_tokens'],int(x['reserved'])))
    rows=[]
    for (stage,name),xs in sorted(counts.items()):
        n=[y[0] for y in xs];g=[y[1] for y in xs];margin=min(LIMIT-y[0]-y[2] for y in xs)
        need(margin>=0 and all(0<a<=b for _,a,b in xs),'room and outputs')
        if stage=='C8':
            require_equal(seen[name],dict(n=len(n),minimum=min(n),maximum=max(n),total=sum(n)),'recorded estimates')
        rows.append(dict(stage=stage,method=name,questions=len(n),inputs=sum(n),outputs=sum(g),
               minimum=min(n),average=fmean(n),maximum=max(n),output_max=max(g),headroom=margin))
    require_equal(len(rows),9,'real groups')
    target=fresh(out);table(target/'lengths.csv',rows)
    release(target,P/'text_length',keep)
    print('COMPLETE matches',sum(r['questions'] for r in rows),'minimum headroom',min(r['headroom'] for r in rows))

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('mode',choices=['prepare','measure','compare'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();dest=a.out.resolve()
    if not (dest.is_relative_to(HOME/'tmp') or dest.is_relative_to(HOME/'runs')):raise ValueError('new temporary path')
    if a.mode=='compare':compare(dest,a.keep)
    elif a.mode=='prepare':prepare(dest,a.source.resolve())
    else:measure(a.source.resolve(),dest)
