"""Recalculate results strictly from archived inputs. No Unity, model downloads or inference service."""
from pathlib import Path
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os,subprocess,sys,time,json

ROOT=Path(__file__).resolve().parents[1]
GROUPS={
 'setup':['test_a','test_b','test_c','test_information','test_timepoints','third/confirm @ --source proof4/check1','bridge4 @ --offline','temporal dry @',
          'local_history prepare @','donors offline @','independence config @','atlas_check @','meter_build audit @',
          'geo_policy source @ --offline'],
 'A0':['prior_split @'],
 'A1':['a_report @'],
 'A2':['time_report @'],
 'A3':['local_history audit @','refit fit @','refit audit @','meter A3a @'],
 'A4':['a_score @','score_report @','order_effect @'],
 'A5':['donor_analysis A5a @','donor_analysis A5b @','donor_analysis all @','distance_proof @'],
 'A6':['replication_review @'],
 'A7':['teacher_audit audit @','teacher_audit joint @'],
 'A9':['ambiguity A9 @'],
 'A10':['resample fit @','resample_review @'],
 'A11':['represent A11 @','countercheck A11 @'],
 'B7':['represent B7 @','countercheck B7 @'],
 'B6':['ambiguity B6 @'],
 'A8':['physical '+x+' @' for x in ('A3a','A1','A5a','A5b','A8','A6','A6detail')],
 'B0':['situations @','b_build build @ --offline','substitution build @ --offline','book4 freeze @ --offline'],
 'B1':['b_report @'],'B2':['b_branches @'],'B3':['substitution audit @','substitution_report @','local_routes4 B3 @'],
 'B4':['wording @','text_check4 B4 @'],'B5':['physical B1 @','physical B5 @'],
 'B8':['book4 audit @','book_check @','book_report @','book_replay @','local_routes4 B8 @'],
 'B9':['envelope @'],
 'C0':['c_run audit C0 @','source_repeat4 @','meter C0 @','physical C0 @'],
 'C1':['c_run audit C1 @','c_fit @','geo_policy qualified @ --offline'],
 'C1x':['test_folds','source_folds @','fold_check @','joint_support @'],
 'C2':['c_run audit C2 @','geo_policy selected @ --offline','vector_check','source_pairs4 @'],
 'C3':['c_run audit C3local @','c_run audit C3real @','meter C3local @','meter C3real @','c_joint @'],
 'C4':['physical C3local @','physical C3real @','physical C4 @'],
 'field':['test_field','field_design @','field_build verify @'],
 'C5':['field_report @','field_check @'],
 'C6':['native4 old','native4 audit @','native4 replay @','native_join @'],
 'C6x':['charge_build verify @','charge4 audit @','charge4 replay @','charge_check @'],
 'focus':['focus_check @','trigger_check @'],
 'route':['test_route','route_layout @','route_build verify @','route_head @ --offline'],
 'transfer':['route_report C10 @','route_verify C10 @','route_report C11 @','route_verify C11 @','route_report joint @'],
 **{x:[f'route_run audit {x} @',f'raw_check4 {x} @',f'timepoints {x} @',f'medians {x} @',f'motion4 {x} @']
    for x in ('C10',*(f'C11{i}' for i in range(7)))},
 'C7':['test_disclose','disclose @ --offline','c_run audit C7 @','meter C7 @','physical C7 @','c_visible @','visible_check @'],
 'C8':['test_split','verify_text @','split_text @','text_check4 C8 @','text_limit4 compare @'],
 'C9':['test_common_maps','common_maps @','common_check @'],
 'motion':['motion4 '+k+' @' for k in ('A1','A2','A3a','A3b','A6','A10','B1','C0','C1','C2','C3','C7',
          *(f'C5{i}' for i in range(7)))],
 **{'C5'+str(i):[f'field_run audit C5{i} @',f'raw_check4 C5{i} @',f'timepoints C5{i} @',f'medians C5{i} @'] for i in range(7)},
 'independent':['raw_check4 '+x+' @' for x in ['A1','A2','A3a','A3b','A5a','A5b','A5','A6','A7','A7joint','A10','B1',
          'B3','B3joint','B8','B8joint','C0','C1','C2','C3local','C3real','C3','C7']],
 'timepoints':['training_time @']+[verb+' '+x+' @' for x in ('A1','A2','A3a','A3b','A5a','A5b','A6','A7','A10',
          'B1','B3','B8','C0','C1','C2','C3local','C3real','C7') for verb in ('timepoints','medians')],
 'playback':['playback4 @ --review','consistency4 @','census4 @','openings4 @'],
 'rpc':['rpc_cost4 '+name+' @' for name in ('A1','A5b','B1','C3real','C7')],
 'publication':['html4 index mechanism tactics maps replay --check','report4 --check','references4']
}
QUICK=['setup','A0','A4']

def resolve(cmd,tag,out):
    name,*params=cmd.split()
    path=ROOT/((name if '/' in name else 'fourth/'+name)+'.py')
    return [sys.executable,'-X','utf8','-u',str(path),*[str(out/tag) if arg=='@' else arg for arg in params]]

def work(out,groups,workers,skip):
    need=out.is_relative_to(ROOT/'tmp') or out.is_relative_to(ROOT/'runs')
    if not need or not groups or len(groups)!=len(set(groups)) or not 1<=workers<=6:raise ValueError('new path, unique groups, 1-6 workers')
    out.mkdir(exist_ok=False,parents=True)
    before=time.perf_counter()
    def verify(job):
        tag,cmd=job
        start=time.perf_counter()
        argv=resolve(cmd,tag,out)
        print('START',tag,cmd,flush=True)
        try:
            r=subprocess.run(argv,cwd=ROOT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            (out/(tag+'.txt')).write_bytes(r.stdout)
            ok=r.returncode==0
            sec=round(time.perf_counter()-start,3)
            if not ok:print('FAILED',tag,r.stdout.decode('utf8','replace')[-1400:],flush=True)
            else:print('PASS',tag,sec,flush=True)
            return dict(tag=tag,command=cmd,ok=ok,seconds=sec)
        except OSError as err:
            print('FAILED',tag,err,flush=True)
            return dict(tag=tag,command=cmd,ok=False,error=str(err))
    results=[]
    if not skip:
        r=verify(('integrity','integrity4'))
        if not r['ok']:raise RuntimeError('file verification failed')
        results.append(r)
    tasks=[(f"{g}-{n:02d}-{cmd.split()[0].split('/')[-1]}",cmd) for g in groups for n,cmd in enumerate(GROUPS[g],1)]
    with ThreadPoolExecutor(workers) as pool:
        for result in pool.map(verify,tasks):results.append(result)
    elapsed=round(time.perf_counter()-before,2);bad=[r['tag'] for r in results if not r['ok']]
    data=dict(groups=groups,workers=workers,checks=len(results),failed=bad,seconds=elapsed,tasks=results)
    (out/'status.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    if bad:raise RuntimeError(f"{len(bad)} failed: {bad}")
    print('COMPLETE',len(results),'checks',elapsed,'seconds',flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',nargs='?',type=Path,default=ROOT/'tmp'/datetime.now().strftime('rebuild4-%Y%m%d-%H%M%S-%f'))
    m=p.add_mutually_exclusive_group();m.add_argument('--groups',nargs='+',choices=GROUPS);m.add_argument('--quick',action='store_true')
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--in-progress',action='store_true',help='skip the top-level release manifest while the experiment is underway')
    a=p.parse_args();work(a.out.resolve(),a.groups or (QUICK if a.quick else list(GROUPS)),a.workers,a.in_progress)
