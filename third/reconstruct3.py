"""Reprocess recorded data only. No network, engine, weight files or GPU for default mode."""
from pathlib import Path
from datetime import datetime
from argparse import ArgumentParser
import os,sys,subprocess,time
ROOT=Path(__file__).resolve().parents[1]
PARTS=dict(M=[
    'm0 @ --source proof3/M0','horizon M0 @ --archive','preflight @ --source proof3/M1a','falsify @',
    'stress @ --source proof3/M1c','reduce3 M1b @','reduce3 M2 @','horizon M2 @ --archive'],
    N=['confirm @ --source proof3/service','decision_build @ --check --source proof3/routing','n_smoke @',
    'controls3 @','potential @','diagnose fit @','fit frozen @','fit check @','diagnose check @',
    'rank_check @','ablate @','choice @','validation report N2 @','validation history N2 @','transfer @ --review',
    'validation report NX @','cover_history @','shelter verify @','cover_results @'],
    P=['meter @','distill train @','distill check @','budget build @','budget probe @','economy @',
    'liveclock report PW0 @','middle lock @','middle probe @','middle P1c @',
    'pv report P2 @','middle P2s @','price_history @','pv report PX @','liveclock report PW1 @',
    'joint_check @','joint report @','liveclock report PW2 @'],
    R=['last_member @','failure3 @','bounded report @','confirm @ --source proof3/resume3',
       'repeat_clock report @','bounded review-health @','lowmem report @','confirm @ --source proof3/resume4',
       'joint_restart @','speed3 @',
       'clock_again @ --self-test','clock_again @','delay_tests @',
       'delay_review H1 @','after_return @','delay_review H2 @','savings_check @','zero_value first @','zero_value report @',
       'layout3 @','direct3 @','recovery_tests @','recovery_review @','endpoint_review @','endpoint_checks @',
       'outcome3 report @','fan3 build @','fan_check @','fan_tests @','fan_report @','fan_cases @',
       'sensitivity @','delivery3 @','overview @','timeline3 @','archive_play @ --report','scope3 @','layers --check','joint_view --check',
       'arrival_view --check','service_view --check','view_check @','links3'])

def work(out,stage,check=True):
    target=out.resolve()
    if not (target.is_relative_to(ROOT/'tmp') or target.is_relative_to(ROOT/'runs')):raise ValueError('choose tmp or runs')
    target.mkdir(exist_ok=False,parents=True)
    started=time.perf_counter()
    def invoke(tag,name,argv):
        moment=time.perf_counter()
        print('START',tag,name,*argv,flush=True)
        result=subprocess.run([sys.executable,'-X','utf8','-u',str(ROOT/'third'/(name+'.py')),*argv],cwd=ROOT,
           stderr=subprocess.STDOUT,stdout=subprocess.PIPE)
        (target/(tag+'.txt')).write_bytes(result.stdout)
        if result.returncode:
            print(result.stdout[-1800:].decode('utf8','replace'),flush=True)
            raise ValueError(f'{tag} failed. See {target}/{tag}.txt')
        print('PASS',tag,round(time.perf_counter()-moment,2),flush=True)
    if check:invoke('integrity','integrity3',[])
    for group in stage:
        for j,cmd in enumerate(PARTS[group]):
            name,*argv=cmd.split()
            tag=f'{group}{j+1:02d}-{name}'
            invoke(tag,name,[str(target/tag) if x=='@' else x for x in argv])
    print('COMPLETE',stage,sum(len(PARTS[g]) for g in stage),round(time.perf_counter()-started,2),flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path,nargs='?',default=ROOT/'tmp'/datetime.now().strftime('recheck3-%Y%m%d-%H%M%S-%f'))
    p.add_argument('--groups',default='MNPR');p.add_argument('--in-progress',action='store_true')
    a=p.parse_args()
    if not a.groups or len(set(a.groups))!=len(a.groups) or not set(a.groups)<=set(PARTS):raise ValueError('group M, N, P or R')
    work(a.out,a.groups,not a.in_progress)
