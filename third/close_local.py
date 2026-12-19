"""End a service started by this project's serve.py, including verified surviving workers."""
from pathlib import Path
import json,sys,time,hashlib,socket,os
from datetime import datetime
import psutil

ROOT=Path(__file__).resolve().parents[1]

def check(test,field):
    if not test:raise RuntimeError(field)

def service(d,stop):
    path=Path(d).resolve()
    check(path.is_relative_to(ROOT/'runs') and (path/'ready.json').is_file(),'expected this workspace service')
    z=json.loads((path/'command.json').read_text(encoding='utf-8-sig'))
    check(not (path/'stopped.json').exists() and not (path/'STOP').exists(),'already stopped')
    proc=psutil.Process(z['pid'])
    exe=ROOT/'.venv-llm/Scripts/python.exe'
    check(Path(proc.exe()).resolve()==exe and Path(z['cmd'][0]).resolve()==exe,'matching local launcher')
    check(abs(proc.create_time()-datetime.fromisoformat(z['start']).timestamp())<5,'matching process lifetime')
    check(z['launcher']==hashlib.sha256((ROOT/'third/serve.py').read_bytes()).hexdigest(),'matching launcher hash')
    check(proc.cmdline()[1:]==z['cmd'][1:],'matching command')
    check(z['cmd'][1:4]==['-m','vllm.entrypoints.openai.api_server','--model'] and
         Path(z['cmd'][4]).resolve()==ROOT/'weights/qwen-awq','exact local model')
    check(z['cmd'][z['cmd'].index('--host')+1]=='127.0.0.1' and z['cmd'][z['cmd'].index('--port')+1]=='18471','exact port')
    descendants=proc.children(recursive=True)
    pids={q.pid for q in descendants}|{proc.pid}
    workers=[]
    for p in descendants:
        check(p.ppid() in pids and p.create_time()>=proc.create_time(),'child identity')
        # Windows console hosts end with their terminals. Do not signal the host.
        if Path(p.exe()).resolve()==Path(os.environ['SystemRoot'])/'System32/conhost.exe':continue
        check(Path(p.exe()).resolve().is_relative_to(ROOT) and p.name().lower()=='python.exe','workspace Python only')
        cmd=p.cmdline()
        check(cmd[1:]==z['cmd'][1:] or any('multiprocessing.spawn' in s or 'multiprocessing.resource_tracker' in s for s in cmd),
                 'unrecognized worker')
        workers.append((p,p.create_time(),cmd,p.ppid()))
    print('verified service',proc.pid,'workers',sorted(p.pid for p,*_ in workers),flush=True)
    if not stop:return
    (path/'STOP').touch(exist_ok=False)
    for _ in range(350):
        if (path/'stopped.json').is_file() and not proc.is_running():break
        time.sleep(.1)
    check((path/'stopped.json').is_file() and not proc.is_running(),'launcher must exit first')
    for p,birth,argv,parent in workers:
        if not p.is_running():continue
        try:
            check(p.create_time()==birth and p.ppid()==parent and p.cmdline()==argv,'survivor identity')
            p.terminate()
            p.wait(timeout=25)
        except psutil.NoSuchProcess:pass
    check(not any(p.is_running() for p,*_ in workers),'unclosed worker')
    with socket.socket() as s:s.bind(('127.0.0.1',18471))
    print('verified exit and released loopback port')

if __name__=='__main__':
    check(len(sys.argv) in (2,3) and (len(sys.argv)==2 or sys.argv[2]=='--stop'),'usage: close_local.py runs/session [--stop]')
    service(sys.argv[1],len(sys.argv)==3)
