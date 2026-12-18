"""Independent ledger extended from study/audit.py. Recompute from pre-state particles."""
from lab3 import *
NEW_ARMS=("Dispatch","Owned","Context","Shield","Pulse")
EXPERIMENT=("Watch",*NEW_ARMS,"Core")
ACTIVE=(*EXPERIMENT,"NoDrift","NoCooldown","A2","B4")
PRIORITY=("Shield","Pulse","Context","Owned","Dispatch")

def risk(e,o,i,z):
    r=e.rule(i,True)
    return z!=r and (r in ("Hold","Retreat") or e.nb[i]<e.nb[o] or float(e.hpnet[o])-float(e.hpnet[i])>=50)

def stale(arm,high,conflict):
    return arm not in ("NoDrift","Core") and high and (arm not in ("Context","Shield","Pulse") or conflict)

def cooling(arm,t,z,tag,last,actual,dispatch,proposal,changed):
    if arm in ("NoCooldown","Core"):return False
    if arm=="Dispatch":return z!=actual and t-dispatch<15
    if arm in ("Owned","Shield","Pulse"):return z!=proposal and t-changed<15
    return z!=tag and t-last<15


GEOM=("seed","scene","opponent","profile","selector","arm","lag")
TALLY="issued delivered accepted rejected ended executed deferred replaced no_member blocked blocked_cover withdrawn E1 target cover path old_y E2 issued_bad stale prior_loss wait_loss hold near_absent projected_x projected_y continued_bad continued_total decisions fallback startup eligible proposal_steps activation_possible high priority guard_withdraw drift cooldown hard first_other actual_switches".split()
EMASK={"".join(str(k>>i&1) for i in range(5)):k for k in range(32)}
def seq(folder,name):
    for k,g in itertools.groupby(records(folder,name),key=lambda x:x["episode"]):yield k,list(g)

def verify(folder,seed,start,n,profiles=PROFILES,selectors=SCRIPTS,arms=ARMS,lags=LAGS,shared=False,branch=False,model=None,opponents=OPP,wall=False,shadow=None):
    player_meta(folder,"wall" if wall else "run",seed,start,n)
    if wall:need(tuple(lags)==(-1,) and all(a in EXPERIMENT for a in arms),"wall schedule")
    e=Trace(folder)
    rows=list(records(folder,"games"))
    cs,ss=seq(folder,"calls"),seq(folder,"steps")
    expected=set(itertools.product((seed,),range(start,start+n),opponents,profiles,selectors,arms,lags))
    need(len(rows)==len(expected),"batch size")
    forks={};out=[];audit=Counter();samples=[]
    for g in rows:
        rowint(g,"seed scene lag ticks result issued switches first_switch changes preemptions")
        key=tuple(g[k] for k in GEOM)
        expected.remove(key)
        scene,opp,profile,selector,arm,lag=key[1:]
        need(arm in (*ARMS,*ACTIVE),"unrecognised group")
        actual=last_owned=None;dispatch=changed=-100;high=False
        ep=g["episode"]
        require_equal(ep,f"s{seed}_{scene}_{OPP.index(opp)}_{profile}_{selector}_{arm}_{lag}",ep)
        ce,calls=next(cs);se,steps=next(ss)
        need(ce==se==ep and g["ticks"]==len(steps)*5 and g["issued"]==len(calls),"inner joins")
        need(0<g["ticks"]<=450 and len(calls)>0,"duration/calls")
        for c in calls:rowint(c,"id snap receive opportunity activation closed withdrawn focus pad")
        h=Counter({k:0 for k in TALLY})
        pending=owner=prev=None
        origin=received=-1
        source="startup";tag="Push";last=-100;changes=0;em=0;fired=False
        prefix="";j=0;last_state=None;switch=[];preempts=0
        for it,s in enumerate(steps):
            t=it*5;i=int(s["pre"]);post=int(s["post"])
            if t==0:
                if profile in ("last","spare","sameLast","sameSpare"):
                    charges=[0,1,0,0,int(profile.lower().endswith("spare")),0]
                    same=profile.startswith("same")
                    need(e.nb[i]==e.nr[i]==1 and e.blue[i]==18 and e.red[i]==(25 if same else 100) and
                        np.allclose(e.xy[i,[0,5]], [[-2.5,0],[0,0]] if same else [[-2,0],[.1,0]]),"fixture setup")
                else:charges=[0,1,0,0,1,0] if profile=="thin" else [16]*6 if profile=="base" else [int(profile[1:].split("d")[0])]*6
                need(e.pads[i].tolist()==charges and e.trace[i]=="cbf29ce484222325","bad initial state")
            need(t==int(s["tick"])==e.t[i] and e.t[post]==t+5 and (t==0 or last_state==i),"broken links")
            need(e.nb[i] and e.nr[i] and (e.hp[post]<=e.hp[i]).all() and (e.pads[post]<=e.pads[i]).all(),"transition")
            last_state=post
            if s["switched"]=="1":switch.append(t)
            old=em;em=e.on[i]|(em&e.keep[i])
            micro=(e.eligible[i]&~em).bit_count()
            preempts+=(em&~old).bit_count()
            need(em==EMASK[s["emergency"]] and int(s["micro"])==micro and len(s["actions"])==5 and all(a in "012345678" for a in s["actions"]),"agent arbitration "+ep)
            if pending is not None and t==(pending["receive"] if wall else pending["snap"]+lag):
                if wall:need(t>pending["snap"],"wall arrival before dispatch")
                if owner and not fired:
                    require_equal((owner["resolution"],owner["closed"],owner["opportunity"]),("replaced",t,-1),"displaced")
                    h["replaced"]+=1
                owner=None
                c=pending;pending=None;z=c["tag"];origin=prev;received=i
                old_fail=binding(e,origin,i,z);new_fail=semantic(e,i,z)
                high=bool(e.drift(origin,i)>=.266);conflict=bool(risk(e,origin,i,z))
                h["high"]+=int(high);h["priority"]+=int(conflict and high)
                times=(t,z,tag,last,actual,dispatch,last_owned,changed)
                why="accepted"
                if arm=="A1":why="ttl" if lag>15 else why
                elif arm!="A3":
                    if t-c["snap"]>35:why="timeout"
                    elif arm in ("Legacy","Bound") and old_fail:why=old_fail
                    elif arm not in ("Legacy","Bound") and new_fail:why=new_fail
                    elif stale(arm,high,conflict):why="drift"
                    elif cooling(arm,*times):why="cooldown"
                if why in ("drift","cooldown"):
                    h[why]+=1
                    if arm=="Watch" and shadow is not None and micro:
                        releases={a:int(not stale(a,high,conflict) and not cooling(a,*times)) for a in EXPERIMENT}
                        need(releases["Watch"]==0 and releases["Core"]==1,"same-history contrast")
                        shadow.append(dict(case_id=keyhash(ep,c["id"]),episode=ep,id=c["id"],seed=seed,scene=scene,
                            opponent=opp,profile=profile,lag=lag,tick=t,tag=z,immediate=e.rule(i,True),
                            why=why,drift=e.drift(origin,i),priority=int(conflict),hash=e.trace[i],prefix=prefix,
                            micro=micro,actions=s["actions"],**releases))
                elif why!="accepted":h["hard"]+=1
                require_equal((c["receive"],c["admission"]),(t,why),f"arrival {ep} {t} {e.drift(origin,i)}")
                audit["at_"+why]+=1;h["delivered"]+=1
                if why=="accepted":
                    source="proposal";owner=c;fired=False;h["accepted"]+=1;desired=z
                else:
                    require_equal((c["resolution"],c["closed"],c["opportunity"]),("rejected",t,-1),"rejection")
                    source="fallback";h["rejected"]+=1
            if not owner:desired=e.rule(i,shared)
            else:desired=owner["tag"]
            if tag!=desired:changes+=1;last=t;tag=desired
            if owner and micro:
                fail=semantic(e,i,tag);old_fail=binding(e,origin,i,tag)
                if not fired:
                    h["activation_possible"]+=1
                    why=""
                    if arm not in ("Legacy","Receipt","A1","A3"):
                        why="timeout" if t-owner["snap"]>35 else old_fail if arm=="Bound" else fail
                        current_high=bool(e.drift(origin,i)>=.266)
                        high=high or current_high
                        if not why and stale(arm,current_high,risk(e,origin,i,tag)):why="drift"
                    how="blocked_"+why if why else "executed"
                    require_equal((owner["opportunity"],owner["resolution"],owner["closed"],owner["activation"]),(t,how,t,-1 if why else t),f"first {ep} {t}")
                    if why:
                        h["blocked"]+=1;h["blocked_cover"]+=int(why=="cover");audit[how]+=1;owner=None
                    else:
                        fired=True
                        h["executed"]+=1;h["deferred"]+=int(t>owner["receive"]);h["first_other"]+=int(tag!=e.rule(i,shared))
                        h["E1"]+=int(bool(old_fail))
                        if old_fail:h[old_fail]+=1
                        h["old_y"]+=int(bool(fail) or (tag=="Flank" and e.rangey[i]))
                        h["E2"]+=int(bool(fail))
                        if tag=="Flank":
                            h["projected_x"]+=int(e.rangex[i]);h["projected_y"]+=int(e.rangey[i])
                        if tag=="Hold":
                            h["hold"]+=1
                            if not fail:h["near_absent"]+=int(not e.touch(i,em))
                        if owner["at_issue"]:h["issued_bad"]+=1
                        kind=None
                        if fail and not owner["at_issue"]:
                            h["stale"]+=1;kind="lost"
                            h["prior_loss" if semantic(e,received,tag) else "wait_loss"]+=1
                        if old_fail and not fail:kind="retarget"
                        if branch and kind:
                            uid=(kind,scene,opp,profile,t,e.trace[i],tag)
                            if uid not in forks:
                                forks[uid]=dict(kind=kind,scene=scene,opponent=opp,profile=profile,tick=t,hash=e.trace[i],tags=tag+"|Rule",prefix=prefix,seed=seed,episode=ep,request=owner["id"],cause=old_fail)
                        if fail or old_fail or t>owner["receive"]:
                            samples.append(dict(episode=ep,request=owner["id"],tag=tag,snapshot=owner["snap"],receive=owner["receive"],activate=t,E1=old_fail,E2=fail,at_issue=owner["at_issue"],at_receipt=semantic(e,received,tag),micro=micro,trace=e.trace[i]))
                elif arm in ACTIVE and (fail or (arm=="Pulse" and high and risk(e,origin,i,tag))):
                    h["guard_withdraw"]+=int(not fail)
                    require_equal(owner["withdrawn"],t,"guard release")
                    h["withdrawn"]+=1;owner=None
                else:
                    h["continued_bad"]+=int(bool(fail));h["continued_total"]+=1
                if not owner:
                    source="fallback";desired=e.rule(i,shared)
                    if tag!=desired:changes+=1;last=t;tag=desired
            if micro:
                if actual!=tag:
                    h["actual_switches"]+=int(actual is not None);actual=tag;dispatch=t
                if owner and last_owned!=tag:last_owned=tag;changed=t
            k=owner["id"] if owner else 0
            legacy=binding(e,origin,i,tag) if owner else ""
            require_equal((s["tag"],s["source"],int(s["owner"]),s["condition"],s["legacy"]),(tag,source,k,semantic(e,i,tag),legacy),f"{ep} {t}")
            h["decisions"]+=1;h["eligible"]+=int(micro>0)
            h["startup"]+=int(source=="startup");h["fallback"]+=int(source=="fallback");h["proposal_steps"]+=int(micro>0 and k>0)
            if pending is None and e.trigger(t,i,prev,arm=="B4"):
                j+=1;h["issued"]+=1;c=calls[j-1];pending=c;prev=i
                require_equal((c["snap"],c["id"],c["focus"],c["pad"],c["at_issue"]),(t,j,e.focus[i],e.pad[i],semantic(e,i,c["tag"])),f"request {ep} {t}")
                if selector=="Model":
                    if model is not None:model(ep,c,tag,e,i,int(steps[max(0,it-4)]["pre"]),arm)
                else:
                    proposal=POSTURES[(j-1)%5] if selector=="Cycle" else e.rule(i,shared) if selector=="Rule" else selector
                    if selector=="Available":proposal="Hold" if e.pad[i]>=0 else "Push"; need(not c["at_issue"],"unavailable proposal")
                    require_equal(c["tag"],proposal,ep)
            prefix+=str(POSTURES.index(tag))

        if pending:
            require_equal((pending["admission"],pending["resolution"],pending["closed"],pending["receive"]),("ended","ended",g["ticks"],-1),"late")
            need(wall or g["ticks"]<=pending["snap"]+lag,"late timeout")
            h["ended"]+=1
        if owner and not fired:
            require_equal((owner["resolution"],owner["closed"],owner["opportunity"]),("no_member",g["ticks"],-1),"no member")
            h["no_member"]+=1
        need(h["withdrawn"]==sum(x["withdrawn"]>=0 for x in calls),"withdraw ledger")
        need(all((x["activation"]>=0)==(x["resolution"]=="executed") for x in calls),"activation coverage")
        need(j==len(calls)==h["delivered"]+h["ended"] and h["accepted"]==sum(h[x] for x in ("executed","blocked","no_member","replaced")),"ledger")
        end=last_state;bl,rl=e.nb[end],e.nr[end]
        result=np.sign(bl-rl if not bl*rl else e.blue[end]-e.red[end]+e.ctrl[end])
        finish="clock" if bl*rl else "elimination" if bl+rl else "mutual"
        need((not bl*rl or e.t[end]==450) and g["finish"]==finish and result==g["result"] and g["digest"]==e.trace[end],"end state")
        require_equal((g["switches"],g["first_switch"],g["preemptions"],g["changes"]),(len(switch),switch[0] if switch else -1,preempts,changes),"clock counts")
        out.append(dict(**g,**{k:h[k] for k in TALLY if k!="issued"},e2_rate=proportion(h["E2"],h["executed"]),
            e1_rate=proportion(h["E1"],h["executed"]),advantage=float(e.blue[end]-e.red[end]+e.ctrl[end])))
    need(not expected and next(cs,None) is None and next(ss,None) is None,"incomplete episodes")
    print("verified",folder,len(out),"games",sum(x["issued"] for x in out),"tickets",len(e.t)-1,"states",flush=True)
    return out,forks,samples,dict(audit)

def totals(rs):
    t={k:sum(r[k] for r in rs) for k in TALLY}
    t.update(games=len(rs),wins=sum(r["result"]==1 for r in rs),draws=sum(r["result"]==0 for r in rs),
        zero=sum(r["executed"]==0 for r in rs))
    for name,a,b in [("win_fraction","wins","games"),("accept_fraction","accepted","delivered"),
                     ("E1_rate","E1","executed"),("E2_rate","E2","executed"),("E2_per_game","E2","games"),
                     ("fallback_fraction","fallback","decisions"),("startup_fraction","startup","decisions"),
                     ("step_coverage","proposal_steps","eligible")]:
        t[name]=proportion(t[a],t[b])
    return t
