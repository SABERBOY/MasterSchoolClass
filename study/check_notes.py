"""Check the displayed numeric cells of selected handwritten research tables against the published data.
This check supplements the raw record audits, not a test of the accompanying interpretations.
"""
from book import unique,readback
from common import *
from supplement import paired_maps
import re,functools

NEW="p16d90"
MAPS=("base",NEW)
THREE=("base","p4",NEW)
VIEW={"原图":"base","新图":NEW,"p4":"p4","双区各 1":"thin"}
@functools.lru_cache(None)
def tables(number):
    p,=(ROOT/"docs").glob(f"{number}-*.md")
    paragraphs=p.read_text(encoding="utf-8-sig").splitlines()
    result=[]
    for is_table,group in itertools.groupby(paragraphs,lambda line:line.startswith("|")):
        if is_table:
            head,_,*data=[s.strip("|").split("|") for s in group]
            need(all(len(r)==len(head) for r in data),p.name)
            result.append(data)
    return result

count=0
def numbers(text):
    q=text.replace("−","-").replace(",","")
    return re.findall(r"[-+]?\d+(?:\.\d+)?",q)
def check(number,index,skip,expected):
    global count
    actual=tables(number)[index];wanted=list(expected)
    require_equal(len(actual),len(wanted),f"row count in {number}.{index}")
    for j,(fields,values) in enumerate(zip(actual,wanted),1):
        cells=numbers(" | ".join(fields[skip:]))
        context=f"doc {number} table {index+1} row {j} {' '.join(fields[:skip])}"
        require_equal(len(cells),len(values),context+" columns")
        for c,v in zip(cells,values):
            places=len(c.split(".")[1]) if "." in c else 0
            tolerance=0.5*(10**(-places))+1e-9 if type(v)!=int else 1e-9
            need(abs(float(c)-v)<=tolerance,context+f" printed {c} but archive has {v}")
            count+=1

def vals(r,keys):return [r[k] for k in keys.split()]
def rates(r,keys):return [v*100 for v in vals(r,keys)]
def difference(r):return rates(r,"win_delta win_lo win_hi")
def wdl(r):return [r["wins"],r["draws"],r["games"]-r["wins"]-r["draws"]]
def one(stage,**kwargs):return unique(stage,**kwargs)

def reasks():
    base="E/derived/"
    coverage=[];impact=[]
    for p,l in itertools.product(THREE,LAGS):
        r=one(base+"profile_lag",profile=p,lag=l)
        c=one(base+"coverage",profile=p,lag=l)
        coverage.append([l/10,c["issued"],*vals(r,"calls E1 E2 changed action_changed drift_high")])
        impact.append([l/10,*vals(r,"old_minus_new_neg old_minus_new_same old_minus_new_pos"),
            -r["old_minus_new_avg"],-r["old_minus_new_equal_game"],r["old_minus_rule_avg"]])
    check(33,0,1,coverage);check(33,1,1,impact)
    row=one(base+"decisions",episode="s17_1003001_1_p4_Model_A3_5",id=4)
    branches=[a for a in readback("E/seed17/original/branches") if a["case_id"]==row["case_id"]]
    check(33,2,1,[[int(v["actions"]),v["score"],v["score"]-row["old_score"]] for v in branches])

def crossed():
    root="F/derived/"
    methods=["v3","v9e","Rule","Push","Flank","Hold"]
    def get(p,m,**kw):
        return one(root+"profile_method_arm"+"".join("_"+k for k in kw),profile=p,method=m,**kw)
    a=[get(p,m) for p,m in itertools.product(MAPS,methods[:2])]
    check(35,0,1,[[*vals(r,"issued delivered accepted executed zero"),*rates(r,"proposed_dominant accepted_dominant executed_dominant")] for r in a])
    check(35,1,1,[[*[r[p+tag] for tag in POSTURES for p in ("proposed_","executed_")],
                *vals(r,"p50_ms p95_ms tokens_per_game")] for r in a])
    estimates=[];pairs=[]
    for m in methods:
        original=get("base",m);selected=get(NEW,m)
        estimates.append([*wdl(original),original["win_fraction"]*100,*wdl(selected),selected["win_fraction"]*100,
              *rates(one(root+"rates",profile=NEW,method=m),"lo hi")])
    check(35,2,1,estimates)
    for p,m in itertools.product(MAPS,["v3",*methods[2:]]):
        t=one(root+"paired_total",profile=p,y=m)
        pairs.append([*vals(t,"x_only y_only"),*difference(t),*vals(t,"tag_different action_different advantage_delta")])
    check(35,3,2,pairs)
    delays=[];changes=[]
    for lag in LAGS:
        t=get(NEW,"v9e",lag=lag)
        delays.append([lag/10,*[get(NEW,m,lag=lag)["wins"] for m in methods[:3]],
            *[v for control in ("v3","Rule") for v in difference(one(root+"paired_lag",profile=NEW,lag=lag,y=control))],
            t["fallback_fraction"]*100,t["zero"],t["shifts"]])
        changes.append([lag/10,*[v for m in ("v9e","Rule") for v in difference(one(root+"map_effects",method=m,lag=lag))],
             *[v for y in ("v3","Rule") for v in rates(one(root+"interaction",lag=lag,y=y),"difference lo hi")]])
    check(35,4,0,delays);check(35,6,0,changes)
    layers=[]
    for v in SEEDS+tuple(OPP):
        opt={"seed" if type(v)==int else "opponent":v}
        a,b,c=[get(NEW,m,**opt) for m in methods[:3]]
        layers.append([a["games"],a["wins"],b["wins"],c["wins"],b["wins"]-a["wins"],b["wins"]-c["wins"]])
    check(35,5,1,layers)
    native={r["method"]:r for r in paired_maps() if r["clock"]=="native"}
    check(35,7,1,[[*vals(native[m],"n y_wins x_wins x_only y_only"),*difference(native[m])] for m in
                  ["B1","B2","B3","Surround","Flank","Hold","Retreat"]])


def controls():
    a=[]
    for row in tables(21)[1]:
        m=one("A/derived/profile_arm",profile=VIEW[row[0]],arm={"TTL":"A1","无门控":"A3"}.get(row[1],row[1]))
        a.append(vals(m,"executed E1 E2 stale continued_bad wins"))
    check(21,1,2,a)
    check(21,2,1,[vals(one("A/derived/fork_summary",kind=k),"n mean median positive zero negative same_action") for k in ("lost","retarget")])
    support=[]
    for p in ("base","p4","thin"):
        r=one("AX/derived/available/paired",profile=p)
        def get(g):return one("AX/derived/available/profile_arm",profile=p,arm=g)
        support.append([*vals(get("A3"),"E2 executed"),*vals(get("A1"),"E2 executed"),get("Full")["continued_bad"],
                        get("Watch")["withdrawn"],*difference(r),100*r["fallback_delta"]])
    check(21,3,1,support)

def selector():
    direct=[];ranked=[]
    for row in tables(26)[0]:
        ver=row[0]
        r=one("B8/results/screen" if ver.startswith("v8") else "B/screen-results/screen",version=ver)
        direct.append([*[r[t] for t in POSTURES],*vals(r,"changed constructed_hold"),r.get("synthetic",r.get("synthetic_match"))])
    check(26,0,1,direct)
    for r in readback("B9/screen-results/screen"):
        ranked.append([*[r[t] for t in POSTURES],*vals(r,"all_no reverse_same n synthetic"),10])
    stats=load(E/"B9/val-results/decision.json");s=stats["selected"]
    ranked.extend([[stats["baseline"][t] for t in POSTURES],[*[s[t] for t in POSTURES],*vals(s,"all_no reverse_same n")]])
    check(26,1,1,ranked)
    q=load(E/"B9/forks/outcomes.json")
    check(26,2,1,[vals(r,"tag_changed action_changed better same worse mean median") for r in q["comparisons"]])
    paths=[]
    for m in ("v3","v9e","Rule","Push"):
        r=one("Loop/derived/profile_method_arm",method=m)
        paths.append([*[one("Loop/derived/profile_method_arm_seed",method=m,seed=t)["wins"] for t in SEEDS],
                      *vals(r,"wins issued accepted executed"),*rates(r,"proposed_dominant executed_dominant")])
    check(26,3,1,paths)

def env():
    caps=[]
    for n in (16,8,4):
        row=[n]
        for dmg in (55,75,90):
            r=one("C/screen/derived/eligibility",capacity=n,damage_pct=dmg)
            b=one("C/screen/derived/methods",profile=r["profile"],method="B3")
            row.extend([b["wins"],r["rate"]*100])
        caps.append(row)
    check(28,0,0,caps)
    root="C/confirmation/derived/"
    native=[]
    for m in ("B1","B2","B3","Surround","Flank","Hold","Retreat"):
        a,b=[one(root+"methods",profile=p,method=m) for p in MAPS]
        native.append([a["wins"],b["wins"],100*b["rate"]])
    check(28,1,1,native)
    check(28,2,1,[vals(one(root+"profile_method_opponent",profile=NEW,method="B3",opponent=o),"wins switched") for o in OPP])
    effects=[]
    for z in POSTURES:
        rows0=[x for x in readback(root+"middle") if x["profile"]==NEW and x["z"]==z]
        need(len(rows0)==6,"pose windows")
        differences=[x["effect"] for x in rows0]
        effects.append([rows0[0]["threshold"],min(differences),max(differences)])
    check(28,3,1,effects)

def combined():
    d="D/derived/"
    event=[]
    for t in tables(30)[1]:
        r=one(d+"profile_method_arm",profile=VIEW[t[0]],arm=t[1],method="v9e")
        event.append(vals(r,"issued executed E1 E2 continued_bad continued_total withdrawn zero wins games"))
    check(30,1,2,event)
    all_results=[];delays=[]
    for k in ("Watch","A1","A3","A2","B4","Rule","Push"):
        args=dict(profile=NEW,arm="Watch" if k in ("Rule","Push") else k,method=k if k in ("Rule","Push") else "v9e")
        a=one(d+"profile_method_arm",**args)
        all_results.append([*[one(d+"profile_method_arm_lag",**args,lag=l)["wins"] for l in LAGS],
                    *wdl(a),a["executed"],*rates(a,"step_coverage fallback_fraction"),a["tokens_per_game"]])
    check(30,2,1,all_results)
    for l in LAGS:
        r=one(d+"incidence_lag",profile=NEW,arm="Watch",method="v9e",lag=l)
        delays.append([l/10,*vals(r,"issued admit_ended delivered admit_drift admit_cooldown executed avg_fallback_s switch_matches response_events response_censored recovery_events recovery_censored")])
    check(30,3,0,delays)


def wall():
    base="G/derived/"
    order=[one(base+"groups",kind=v,mode=m) for v in ("v3","v9e") for m in ("original","replay")]
    check(37,0,1,[vals(r,"issued delivered first_boundary activated ended tokens unused_tokens tokens_per_match tokens_per_minute") for r in order[::2]])
    check(37,1,1,[vals(r,"model_ms_p50 model_ms_p95 model_ms_max elapsed_rpc_ms_p50 elapsed_rpc_ms_p95 elapsed_rpc_ms_max post_return_ms_p50 post_return_ms_p95") for r in order[::2]])
    check(37,2,1,[vals(r,"decisions ai50 ai99 ai99_without_first max_ai exceed frames frame99 frame_max") for r in order])
    values=[]
    for seed,v in itertools.product(SEEDS,("v3","v9e")):
        a,b=[one(base+"versions_by_seed",seed=seed,kind=v,mode=m) for m in ("original","replay")]
        costs=[one(base+"cpu",seed=seed,opponent="Aggressive",kind=v,mode="original",tick=t)["ms"] for t in (0,5)]
        values.append([a["decisions"],*costs,*vals(a,"ai99 ai99_without_first"),b["ai99"]])
    check(37,3,1,values)
    high=[x for x in readback(base+"cpu") if x["ms"]>=.5]
    need(len(high)==24 and all(t["opponent"]=="Aggressive" and t["tick"] in (0,5) for t in high),"G first use")
    diffs=[x["model_ms"]-x["elapsed_rpc_ms"] for x in readback(base+"events") if x["mode"]=="original"]
    need(sum(d>0 for d in diffs)==7 and abs(max(diffs)-.5297)<1e-5,"G clocks")

def extra_values(datasets):
    def fetch(table,**keys):
        r,=[r for r in datasets[table] if all(r[k]==v for k,v in keys.items())]
        return r
    contacts=[]
    for stage,p,m,arm in (("D",NEW,"v9e","Watch"),("D",NEW,"v9e","A3"),("D",NEW,"Rule","Watch"),
          ("F","base","v9e","Watch"),("F",NEW,"v3","Watch"),("F",NEW,"v9e","Watch"),("F",NEW,"Rule","Watch"),("F",NEW,"Hold","Watch")):
        t=dict(profile=p,method=m,arm=arm)
        c=one("Contact/"+stage+"/main",**t);z=one("Entry/"+stage+"/main",**t)
        contacts.append(vals(c,"n valid_n hit retarget hit_retarget outside")+vals(z,"entry handoff truncated full_no_hit"))
    check(39,0,1,contacts)
    clock=[]
    for o,k in itertools.product(("Balanced","Counter"),("response","recovery")):
        r=fetch("followup",stage="D",profile=NEW,arm="Watch",method="v9e",opponent=o,metric=k,lag="all")
        clock.append(vals(r,"switches matches events censored observed_by_tau switches terminal_before_tau")+
                     rates(r,"observed_fraction upper_if_unknown km_by_tau")+[r["km_median_s"]])
    check(39,1,1,clock)
    expenses=[];lags=[]
    for stage,m,arm in [("D","v9e",a) for a in ("Watch","A1","A3","A2","B4")]+[("F","v3","Watch"),("F","v9e","Watch")]:
        r=fetch("cost_total",stage=stage,profile=NEW,arm=arm,method=m)
        expenses.append(vals(r,"requests executed_count tokens tokens_per_game tokens_per_sim_min unused_tokens")+[100*r["unused_fraction"],r["zero_activation"]])
    check(39,2,1,expenses)
    require_equal(vals(r,"rejected_tokens ended_tokens replaced_tokens no_member_tokens blocked_tokens"),[1120265,607414,1622,17271,0],"word budget")
    for l in LAGS:
        r=fetch("cost",stage="F",profile=NEW,method="v9e",arm="Watch",lag=l)
        lags.append([l/10,*vals(r,"requests tokens unused_tokens"),100*r["unused_fraction"],r["zero_activation"]])
    check(39,3,0,lags)
    check(39,4,1,[vals(r,"x_wins y_wins n x_only y_only")+difference(r) for r in datasets["paired_maps"]])
    trial=[]
    for kind,l in itertools.product(("v3","v9e"),LAGS):
        r=fetch("opening",stage="F",profile=NEW,method=kind,arm="Watch",lag=l)
        trial.append([l/10,*vals(r,"first_push first_drift first_drift_tokens later_requests later_executed later_drift"),
                            *rates(r,"later_proposed_dominant later_executed_dominant")])
        require_equal(r["later_executed_main"],"Push" if kind=="v3" else "Hold","main execution after opening")
        require_equal(r["later_proposed_main"],"Push" if kind=="v3" else "Flank" if l==15 else "Hold","main proposal after opening")
    check(39,5,1,trial)
    for lag in LAGS:
        g=[r for r in datasets["opening"] if r["arm"]=="Watch" and r["method"]=="v9e" and r["lag"]==lag]
        require_equal([sum(r[k] for r in g) for k in "first_push first_requests first_executed first_drift".split()],
            [1152,1152,1152 if lag==5 else 0,1152 if lag>5 else 0],"opening pattern")
    case=one("Entry/D/cases",episode="s43_1007001_0_p16d90_Model_A3_30",ticket=4)
    require_equal(vals(case,"previous_emergency emergency actions pre_digest first_tick entry_any first_outcome"),
          ["00101","01100","16700","8bedf85d1f2868e4",125,0,"handoff"],"safety handoff")

def stress():
    path="H/derived/"
    oneH=lambda s,**q:one(path+s,**q)
    def at(arm,lag=None):
        args=dict(arm=arm)
        if lag is not None:args.update(lag=lag)
        u=oneH("profile_method_arm"+("_lag" if lag else ""),**args)
        c=oneH("incidence_"+("lag" if lag else "total"),**args)
        v=oneH("exposure_"+("lag" if lag else "total"),**args)
        return {**c,**u,**v}
    first=[];second=[];cost=[];lags=[]
    for gate in ("Watch","Full","Receipt","A1","A3"):
        r=at(gate)
        first.append(vals(r,"issued no_pad_Hold no_pad good_hold lost_arrival delivered_good_hold lost_use executed_good_hold activated_bad_when_issued E2 executed E1 zero"))
        c=one("Contact/H/main",arm=gate);a=one("Entry/H/main",arm=gate)
        second.append(vals(r,"tickets_invalid tickets_continued bad_after_good_first bad_both bad_cont_games bad_cont_decisions all_cont_decisions withdrawn")+
                  vals(c,"valid_n n hit")+vals(a,"entry outside"))
        cost.append(wdl(r)+rates(r,"win_fraction step_coverage fallback_fraction")+vals(r,"avg_fallback_s tokens tokens_per_game p50_ms p95_ms"))
        for lag in LAGS:
            lags.append([lag/10,*vals(at(gate,lag),"issued delivered accepted executed executed_good_hold E2 bad_cont_decisions withdrawn wins zero")])
    check(41,0,1,first)
    shadow=[r for r in readback(path+"shadow") if r["E2"]]
    need(len(shadow)==3 and sum(r["stale"] for r in shadow)==1,"H positives")
    cases=[]
    for r in sorted(shadow,key=lambda x:x["scene"]):
        detail=oneH("events",episode=r["episode"],id=r["id"])
        cases.append([r["id"],r["snap"]/10,r["receive"]/10,r["tick"]/10,r["origin"],detail["all_no"],r["drift_at_receipt"],r["bad_follow"]])
    check(41,1,1,cases)
    check(41,2,1,second)
    check(41,3,1,lags)
    signs=[]
    for lag in LAGS:
        test=lambda k:oneH("checks",lag=lag,check=k)
        signs.append([lag/10,test("blocked")["total"],*[test(k)["positive"] for k in ("ttl","receipt","drift","cooldown","use_timeout","drift_use","blocked")],
                     *vals(test("blocked"),"invalid still_valid")])
    check(41,4,0,signs)
    check(41,5,1,cost)
    values=[]
    for k,lag in itertools.product(("Full","A3"),LAGS):
        r=oneH("paired",x="Watch",y=k,lag=lag)
        values.append([lag/10,*vals(r,"different x_only y_only"),*difference(r),*rates(r,"fallback_delta fallback_lo fallback_hi"),
                 *vals(r,"bad_cont_steps_delta bad_cont_steps_lo bad_cont_steps_hi")])
    check(41,6,1,values)
    a=[r for r in readback(path+"events") if r["arm"]=="A3" and r["tag"]=="Hold" and r["no_pad"]]
    need(len(a)==5 and all(r["all_no"] for r in a),"no-pad check")
    b=[r for r in readback(path+"events") if r["arm"]=="Watch" and r["tag"]=="Hold" and r["lag"]==15]
    need(Counter((r["snap"],r["receive"],r["admission"]) for r in b)==Counter({(20,35,"cooldown"):62,(20,35,"cover"):6}),"H cooldown")
    q=[r for r in readback(path+"first_action_differences") if r["x"]=="Watch" and r["y"]=="Full"]
    need(len(q)==26 and all(r["x_event"]=="withdraw" and r["lag"]==5 for r in q),"H first divergence")

def attribution():
    from i_ablate import VARIANTS,COMPS
    p="I/derived/"
    full=[];cost=[];visible=[];split=[];pairs=[]
    for v in VARIANTS:
        r=one(p+"total",mode=v)
        dist=lambda q:[*[q[z] for z in POSTURES],100*q["dominant"],q["all_no"]]
        full.append(dist(r)+vals(r,"ties rule_same rule_action_same same_as_E"))
        cost.append(vals(r,"tokens mean_tokens ms50 ms95 mean_score local_best"))
        d=one(p+"visible",mode=v);g=one(p+"repeated",mode=v)
        visible.append(dist(d)+[d["rule_same"]]+vals(g,"tags_equal same_first_actions"))
        require_equal(vals(g,"inputs repeated members max_score_span"),[412,17,37,0],"repeat grouping")
        if v=="full":need(r["max_score_change"]==0,"score changed")
    for x,y in COMPS:
        pairs.append(vals(one(p+"total_pairs",x=x,y=y),"different actions wins ties losses advantage_delta token_delta"))
    for profile,v in itertools.product(THREE,VARIANTS):
        r=one(p+"by_map",profile=profile,mode=v)
        split.append([r["n"],*dist(r),r["n"]-r["same_as_E"]])
    for i,(skip,values) in enumerate(((1,full),(1,pairs),(1,cost),(1,visible),(2,split))):
        check(43,i,skip,values)
    example=[v for v in readback(p+"scores") if v["case_id"]=="000cc316c47dcf941ede"]
    require_equal([(r["mode"],r["tag"],r["action"]) for r in example],list(zip(VARIANTS,
              ["Hold","Hold","Hold","Push","Surround"],["00050","00050","00050","00000","60043"])),"first text comparison")
    require_equal([round(r["score"],2) for r in example],[92.40,92.40,92.40,74.60,105.4],"first text comparison scores")
    tied=[r for r in readback(p+"scores") if r["tie"]]
    need(len(tied)==3 and len({r["visible_id"] for r in tied})==1 and all(r["tag"]=="Flank" for r in tied),"maximum ties")

def extras():
    extra_values({n:readback("Synthesis/"+n) for n in ("followup","cost_total","cost","paired_maps","opening")})
    a=readback("Synthesis/rpc_stages")+readback("Synthesis/rpc_total")
    check(39,6,1,[vals(t,"files requests inferences tokens warm_requests warm_inferences warm_tokens") for t in a])
    require_equal([t["stage"] for t in a[:-1]],[r[0] for r in tables(39)[6][:-1]],"budget order")
    require_equal([a[-1][k]+a[-1]["warm_"+k] for k in ("requests","inferences","tokens")],[67873,268625,45874567],"total incl warm")

def priming():
    q="J/derived/"
    g=[one(q+"groups",kind=k,setup=s,mode=m) for k,s,m in itertools.product(("v3","v9e"),("cold","prepared"),("original","replay"))]
    check(45,0,1,[vals(r,"decisions ai50 ai99 max_ai exceed seed_pass")+[3]+vals(r,"frame99 gpu95") for r in g])
    a=[]
    for n in range(1,13):
        x,z=(one(q+"versions_by_seed",order=n,mode=m) for m in ("original","replay"))
        a.append(vals(x,"decisions first_submit first_receive ai99 exceed")+vals(z,"ai99 exceed"))
        need(abs(x["total_ms"]-x["player_ms"]-(x["extra_client_ms"] if x["setup"]=="cold" else 0))<1e-6,"warmup counted once")
    check(45,1,2,a)
    live=g[::2]
    check(45,2,1,[vals(r,"issued first_boundary delivered ended activated tokens unused_tokens model_ms_p50 elapsed_rpc_ms_p95 elapsed_rpc_ms_max") for r in live])
    check(45,3,1,[vals(r,"common_tokens extra_tokens total_tokens extra_client_ms load_ms")+[r["total_ms"]/1000,r["with_service_warm_ms"]/1000] for r in live])
    online=[r for r in readback(q+"events") if r["mode"]=="original"]
    delay=[r["model_ms"]-r["elapsed_rpc_ms"] for r in online if r["model_ms"]>r["elapsed_rpc_ms"]]
    require_equal([len(online),len(delay),round(max(delay),4),sum(r["possible_missed"] for r in online)],[324,18,.5594,0],"timing clocks")
    late,=[r for r in online if r["receive"]>=0 and r["elapsed_sim_s"]>.5]
    ep="s17_1009001_1_p16d90_Model_Watch_-1"
    require_equal(vals(late,"episode id kind setup snap receive"),[ep,3,"v9e","prepared",100,110],"late reply")
    for setup in ("cold","prepared"):
        d="J/seed17/v9e/"+setup+"/original/"
        t=one(d+"delivery",episode=ep,id=3)
        a=one(d+"decision",episode=ep,tick=105)
        need((a["after_poll_ms"]<t["ready_ms"])==(setup=="prepared"),"missed first boundary")
        for tick in (105,110):
            b=one(d+"steps",episode=ep,tick=tick)
            require_equal(vals(b,"owner tag micro emergency actions"),[2 if setup=="prepared" and tick==105 else 3,"Hold",4,"00000",30000],"timing step")
        require_equal(one(d+"games",episode=ep)["digest"],"40dd756a09e74ffd","timing game")

def validation_native(prefix=None):
    s=load(E/"Kdev/preflight.json")
    check(47,0,1,[vals(r,"games drift cooldown bad_first bad_follow withdrawn") for r in s["checks"]])
    def f(name,**kwargs):
        if not prefix:return one("K/native/derived/"+name,**kwargs)
        from display import unpack
        t,=[r for r in map(unpack,records(prefix,name)) if all(r[k]==v for k,v in kwargs.items())]
        return t
    methods=[]
    for m in ("B1","B2","B3","Surround","Flank","Hold","Retreat"):
        b,a=(f("methods",profile=p,method=m) for p in MAPS)
        methods.append(vals(b,"n wins draws")+vals(a,"wins draws")+rates(a,"rate"))
    check(47,1,1,methods)
    q=[]
    for profile in MAPS:
        r=f("eligibility",profile=profile)
        q.append(rates(r,"Aggressive Evasive Balanced Counter seed17 seed43 seed97 balanced_switch counter_switch")+[r["passes"],30,r["min_cover"]])
    check(47,2,1,q)

def witness_k():
    # Capture a change in ticket identity without a change of posture.
    src=E/"K/set16-s43-2070020/thin/original"
    states={r["sid"]:r for r in records(src,"states")}
    steps={(r["episode"],int(r["tick"])):r for r in records(src,"steps")}
    calls={(r["episode"],int(r["id"])):r for r in records(src,"calls")}
    for a in ("A3","Core"):
        ep=f"s43_2070023_0_thin_Model_{a}_15";free=a=="A3"
        for j in (2,3):require_equal(calls[ep,j]["tag"],"Hold","both proposals")
        require_equal(vals(calls[ep,2],"snap activation withdrawn"),["20","35","-1" if free else "45"],"previous Hold")
        require_equal(vals(calls[ep,3],"snap receive admission activation"),
                      ["40","55","accepted" if free else "cover","55" if free else "-1"],"activation")
        for tick in (40,45,55):
            r=steps[ep,tick];state=states[r["pre"]]
            require_equal(sum(map(int,state["pads"].split())),int(tick==40),"charge")
            require_equal(state["trace"],{40:"3f9f33e88f21a80f",45:"76c827b3c51a5ca2",
                55:"40e271c16057e582" if free else "4df6ebde672a712a"}[tick],"shared prefix")
            require_equal(r["actions"],"55555" if tick==40 else "50000" if free else "67433" if tick==45 else "77043","actions")
            require_equal(r["owner"],"2" if tick==40 or (tick==45 and free) else "3" if free else "0","active ticket")
    for p,prefix,initial,revert,switch in (("thin","67f7379446e47094","Flank","33333","00777"),(NEW,"5632880fcf7590d5","Hold","05000","23888")):
        f=E/f"K/set01-s17-2070000/{p}/original"
        states={r["sid"]:r for r in records(f,"states")}
        points=grouped(records(f,"steps"),["episode"])
        tickets=grouped(records(f,"calls"),["episode"])
        for a,c in zip(("Watch","NoDrift","NoCooldown","Core","A3"),("drift","cooldown","drift","accepted","accepted")):
            key=(f"s17_2070000_0_{p}_Model_{a}_30",)
            require_equal(tickets[key][0]["admission"],c,"response")
            ss=points[key]
            require_equal([s["tag"] for s in ss[4:6]],[initial,initial],"startup controller")
            require_equal((states[ss[6]["pre"]]["trace"],ss[6]["actions"]),(prefix,switch if c=="accepted" else revert),"opening divergence")

def validation():
    witness_k()
    from k_collect import FACTOR_MAPS,FACTORS,CONTROLS
    from k_audit import COMPARE
    def k(sheet,**v):return one("K/derived/"+sheet,**v)
    def take(p,a,l=None,m="v9e",table="profile_method_arm"):
        if table=="profile_method_arm" and l:table+="_lag"
        return k(table,profile=p,method=m,arm=a,**({"lag":l} if l else {}))
    first=[];charge=[];paid=[]
    for p,a,l in itertools.product(FACTOR_MAPS,FACTORS,LAGS):
        r=take(p,a,l)
        first.append([l/10]+vals(r,"issued delivered accepted executed E1 E2 issued_bad stale continued_bad continued_total withdrawn zero")+rates(r,"fallback_fraction"))
        o=take(p,a,l,table="opening");c=take(p,a,l,table="cost")
        paid.append([l/10]+vals(o,"first_drift first_cooldown first_executed later_drift later_cooldown")+
            [r["shifts"],c["tokens_per_game"],c["unused_fraction"]*100]+wdl(r))
        if p=="thin":
            x=take(p,a,l,table="exposure")
            charge.append([l/10]+vals(x,"no_pad_Hold no_pad good_hold hold lost_arrival delivered_good_hold lost_use executed_good_hold tickets_invalid tickets_continued"))
    check(47,3,1,first);check(47,4,1,charge);check(47,6,1,paid)
    events=[e for e in records(E/"K/derived","events") if e["E2"] and int(e["activate"])>=0]
    need(all(e["activate"]==e["receive"] and e["profile"]=="thin" and e["arm"]=="A3" and e["tag"]=="Hold" for e in events),"witness set")
    check(47,5,0,[[int(e["seed"]),int(e["scene"]),int(e["lag"])/10,int(e["id"]),int(e["snap"])/10,
                   int(e["activate"])/10,int(bool(e["at_issue"])),int(e["all_no"]),int(e["bad_follow"])] for e in events])
    opposed=[];effects=[]
    for p,l in itertools.product(FACTOR_MAPS,LAGS):
        for x,y in COMPARE:
            r=k("gate_pairs",profile=p,lag=l,x=x,y=y)
            opposed.append([l/10]+vals(r,"different first_delivery x_only y_only")+difference(r)+rates(r,"fallback_delta zero_delta")+vals(r,"shifts_delta tokens_delta"))
            need(r["different_first_proposal"]==0,"shared opening")
        r=k("gate_interaction",profile=p,lag=l)
        effects.append([l/10]+difference(r)+rates(r,"fallback_delta fallback_lo fallback_hi zero_delta")+vals(r,"shifts_delta tokens_delta"))
    check(47,7,1,opposed);check(47,8,1,effects)
    top=[];counts=[];cells=[];budget=[]
    for p,m in itertools.product(MAPS,["v3","v9e"]):
        r=take(p,"Watch",m=m)
        top.append(vals(r,"issued delivered accepted executed zero")+rates(r,"proposed_dominant accepted_dominant executed_dominant")+
                   (vals(r,"all_no ties") if m=="v9e" else []))
        counts.append([r[a+"_"+z] for z in POSTURES for a in ("proposed","accepted","executed")])
        c=take(p,"Watch",m=m,table="cost_total")
        budget.append(vals(c,"requests inferences tokens tokens_per_game tokens_per_sim_min tokens_per_execution")+rates(c,"unused_fraction")+
                      vals(r,"p50_ms p95_ms slow_500"))
        for l in LAGS:
            t=take(p,"Watch",l,m)
            cells.append([l/10,t["proposed_distinct"]]+rates(t,"proposed_dominant accepted_dominant executed_dominant")+vals(t,"no_pad_Hold no_pad"))
            require_equal(tables(47)[11][len(cells)-1][-1],"是" if t["proposed_distinct"]>=4 and t["proposed_dominant"]<=.8 else "否","bias criterion")
    check(47,9,1,top);check(47,10,1,counts);check(47,11,1,cells);check(47,16,1,budget)
    methods=["v9e","v3",*CONTROLS]
    versus=[];pairs=[];lags=[];strata=[]
    for m in methods:
        a,b=[take(p,"Watch",m=m) for p in MAPS]
        rate=k("rates",profile=NEW,method=m)
        versus.append(wdl(a)+rates(a,"win_fraction")+wdl(b)+rates(rate,"rate lo hi")+[b["advantage_mean"]])
    for p,m in itertools.product(MAPS,methods[1:]):
        t=k("paired_total",profile=p,y=m)
        pairs.append(vals(t,"x_only y_only")+difference(t)+vals(t,"advantage_delta advantage_lo advantage_hi action_different same_digest"))
    for l in LAGS:
        a,b=[k("paired_lag",profile=NEW,lag=l,y=m) for m in ("v3","Rule")]
        lags.append([l/10,a["x_wins"],a["y_wins"],b["y_wins"]]+difference(a)+difference(b)+
              [100*k("interaction",lag=l,y=m)["difference"] for m in ("v3","Rule")])
    for key,values in [("seed",SEEDS),("opponent",OPP)]:
        for value in values:
            group=[k("profile_method_arm_"+key,profile=NEW,arm="Watch",method=m,**{key:value}) for m in methods]
            strata.append([group[0]["games"]]+[r["wins"] for r in group])
    check(47,12,1,versus);check(47,13,1,pairs);check(47,14,0,lags);check(47,15,1,strata)
    check(47,17,0,[[j]+vals(r,"requests over_500_ms p50_ms p95_ms max_ms start_free_mib finish_free_mib")
          for j,r in enumerate(readback("K/derived/blocks"),1) if r["over_500_ms"]])
    check(47,18,1,[vals(r,"games issued requests inferences tokens warm_requests warm_inferences warm_tokens")
          for r in readback("K/derived/budget")])

def precision_audit():
    from l_precision import LEVELS,PAIR
    loc="L/derived/"
    for j,f in enumerate(("total","total_unique")):
        check(50,j,1,[vals(r,"id matched total n")+rates(r,"v3_share v9e_share rule_share")+vals(r,"agree v3_same_rule v9e_same_rule")
                for r in readback(loc+"prefixes/"+f)])
    lag=sorted(readback(loc+"prefixes/lag"),key=lambda t:(t["stage"],t["profile"],t["lag"]))
    check(50,2,1,[[r["lag"]/10]+vals(r,"n v3_Push v3_Hold v9e_Surround v9e_Push v9e_Flank v9e_Hold v9e_Retreat rule_Hold agree") for r in lag if r["id"]==2])
    for j,s in [(3,"total"),(5,"visible")]:
        a=[];b=[]
        for m in LEVELS:
            r=one(loc+s,mode=m)
            a.append(vals(r,"n unique Surround Push Flank Hold Retreat")+rates(r,"dominant")+
                     ([] if m.startswith("direct") else vals(r,"all_no ties"))+vals(r,"rule_same rule_action_same best"))
        for x,y in PAIR:
            r=one(loc+s+"_pairs",x=x,y=y)
            b.append(vals(r,"changed action_changed")+rates(r,"push_delta")+vals(r,"higher same lower mean_score_delta mean_token_delta"))
        check(50,j,1,a);check(50,j+1,1,b)
    groups=[];cost=[]
    for p,m in itertools.product(THREE,LEVELS):
        r=one(loc+"by_map",profile=p,mode=m)
        groups.append([r["n"],r["dominant"]*100]+vals(r,"Push rule_same minus_rule"))
    for m in LEVELS:
        r=one(loc+"total",mode=m)
        cost.append(vals(r,"calls tokens mean_tokens median_ms p95_ms repeated_same repeated")+
                    (vals(r,"same_as_I reference max_score_change") if r["reference"] else []))
    check(50,7,1,groups);check(50,8,1,cost)
    cases=grouped(records(E/"L/derived","states"),["case_id"])
    changed=sorted(key for key,vs in cases.items() if len({r["tag"] for r in vs if r["mode"].startswith("direct")})>1)
    require_equal(changed[0],("00cf02974950f769229b",),"L example order")
    for r in cases[changed[0]]:
        hold=r["mode"] in ("direct0","numeric0","full")
        require_equal((r["hash"],r["tick"],r["action"],round(float(r["score"]),2)),
                     ("9ff46faa7b68767e","30","00000" if hold else "20188",77.8 if hold else 35.2),"L selected example")

def final_tables():
    arms=[(NEW,"A3"),(NEW,"Watch"),("thin","A3"),("thin","Watch"),("thin","Core")]
    checked=[]
    for p,a in arms:
        r=one("K/derived/profile_method_arm",profile=p,method="v9e",arm=a)
        require_equal(r["E2"],r["issued_bad"]+r["stale"],"first failures by onset")
        checked.append(vals(r,"E2 executed issued_bad stale continued_bad continued_total withdrawn"))
    check(48,0,1,checked)
    contrasts=[]
    for m in ("v3","Rule","Push","Flank","Hold"):
        t=one("K/derived/paired_total",profile=NEW,x="v9e",y=m)
        contrasts.append(vals(t,"x_wins y_wins x_only y_only")+difference(t))
    check(48,1,1,contrasts)
    check(48,2,1,[vals(t,"files requests inferences tokens warm_requests warm_inferences warm_tokens")
                  for t in readback("Accounting/cost")])

if __name__=="__main__":
    for audit in (controls,selector,env,combined,reasks,crossed,wall,stress,attribution,extras,priming,validation_native,validation,precision_audit,final_tables):
        audit()
        print(audit.__name__,"verified numeric entries to date",count)
