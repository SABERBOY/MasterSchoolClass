"""Negative controls for the audit. All mutations stay in memory or in a fresh temporary folder."""
import unittest,tempfile,contextlib,copy,io
from common import *
from audit import verify,totals
from online_audit import Wire,check_one,game_read
from paired import bootstrap,contrast
from d_collect import schedule
from f_collect import crossed_schedule
from a_check import cases
from e_reask import at
from supplement import endpoint

class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repro=E/"A/checks/repro"
        cls.rpc=E/"Loop/v9e/seed17"
        cls.item=lines(cls.rpc/"rpc.jsonl")[2]
    def setUp(self):
        (ROOT/"tmp").mkdir(exist_ok=True)
        self.room=tempfile.TemporaryDirectory(dir=ROOT/"tmp")
        self.scratch=Path(self.room.name)
    def tearDown(self):self.room.cleanup()

    def check(self,where):
        with contextlib.redirect_stdout(io.StringIO()):
            return verify(where,97,1000000,1,profiles=["base"],selectors=["Push"],opponents=["Counter"],lags=[5])[0]
    def mutate(self,kind,change):
        b=self.scratch/"work"
        shutil.copytree(self.repro,b)
        data=list(records(b,kind));change(data);table(b/(kind+".csv"),data)
        return b
    def test_original_receipt(self):
        rows=self.check(self.repro)
        self.assertEqual([r["E1"] for r in rows if r["arm"]=="Legacy"],[1])
        self.assertEqual([r["E2"] for r in rows if r["arm"]=="Legacy"],[0])
    def test_false_activation_at_receipt(self):
        b=self.mutate("calls",lambda d:d[4].update(activation=125,closed=125))
        with self.assertRaisesRegex(ValueError,"first"):self.check(b)
    def test_misattributed_same_posture(self):
        b=self.mutate("steps",lambda d:d[26].update(owner=4))
        with self.assertRaisesRegex(ValueError,"130"):self.check(b)
    def test_emergency_cannot_execute(self):
        b=self.mutate("steps",lambda d:d[25].update(micro=1))
        with self.assertRaisesRegex(ValueError,"arbitration"):self.check(b)
    def test_missing_game(self):
        b=self.mutate("games",lambda d:d.pop())
        with self.assertRaisesRegex(ValueError,"batch size"):self.check(b)
    def test_state_link(self):
        b=self.mutate("steps",lambda d:d[25].update(pre=d[24]["pre"]))
        with self.assertRaisesRegex(ValueError,"broken links"):self.check(b)
    def test_false_outcome(self):
        b=self.mutate("games",lambda d:d[0].update(result=-1))
        with self.assertRaisesRegex(ValueError,"end state"):self.check(b)
    def test_changed_reference(self):
        b=self.mutate("calls",lambda d:d[4].update(focus=5))
        with self.assertRaisesRegex(ValueError,"request"):self.check(b)
    def test_empty_denominator(self):
        g=self.check(self.repro)[0];g.update(executed=0,E1=0,E2=0)
        t=totals([g])
        self.assertEqual((t["E1_rate"],t["E2_rate"],t["zero"]),(None,None,1))
        self.assertEqual(t["E2_per_game"],0)
    def test_false_withdrawal(self):
        data=list(records(E/"A/checks/cases","cases"))
        case=next(x for x in data if x["case_id"]=="continue" and x["arm"]=="Watch")
        case["withdrawn"]=-1;table(self.scratch/"cases.csv",data)
        with self.assertRaisesRegex(ValueError,"continue"):cases(self.scratch)
    def test_wrong_tag(self):
        x=copy.deepcopy(self.item);x["reply"]["tag"]=next(z for z in POSTURES if z!=x["reply"]["tag"])
        with self.assertRaisesRegex(ValueError,"argmax"):check_one(x,"v9e")
    def test_changed_response_id(self):
        x=copy.deepcopy(self.item);x["reply"]["request_id"]+=1
        with self.assertRaisesRegex(ValueError,"RPC"):check_one(x,"v9e")
    def test_forged_score(self):
        x=copy.deepcopy(self.item);x["reply"]["probes"][1]["value"]+=.1
        with self.assertRaisesRegex(ValueError,"score"):check_one(x,"v9e")
    def test_changed_cost(self):
        x=copy.deepcopy(self.item);x["reply"]["prompt_tokens"]-=1
        with self.assertRaisesRegex(ValueError,"prompt_tokens"):check_one(x,"v9e")
    def test_hidden_information(self):
        x=copy.deepcopy(self.item);x["wire"][1]["messages"][0]["content"]+=" Counter"
        with self.assertRaisesRegex(ValueError,"hidden field"):check_one(x,"v9e")
    def test_cross_arm_history(self):
        x=copy.deepcopy(self.item);x["query"]["history"]=False
        with self.assertRaisesRegex(ValueError,"history flag"):check_one(x,"v9e")
    def test_non_greedy_probe(self):
        x=copy.deepcopy(self.item)
        p=max(x["reply"]["probes"],key=lambda p:abs(p["value"]))
        p["raw"]="N" if p["raw"]=="Y" else "Y"
        with self.assertRaisesRegex(ValueError,"non-greedy"):check_one(x,"v9e")
    def test_tie(self):
        x=copy.deepcopy(self.item)
        for p in x["reply"]["probes"]:
            p["value"]=0
            for score in p["scores"]:score["logprob"]=-math.log(2)
        x["reply"]["tag"]=POSTURES[0]
        check_one(x,"v9e")
        x["reply"]["tag"]=POSTURES[2]
        with self.assertRaisesRegex(ValueError,"argmax"):check_one(x,"v9e")
    def test_duplicate_ticket(self):
        z=lines(self.rpc/"rpc.jsonl")[:3];z.append(z[-1])
        (self.scratch/"rpc.jsonl").write_text("".join(json.dumps(x)+"\n" for x in z),encoding="utf8")
        with self.assertRaisesRegex(ValueError,"repeated request"):Wire(self.scratch,"v9e")
    def test_replay_receipt(self):
        b=self.scratch/"record";shutil.copytree(self.rpc,b)
        ledger=load(b/"replay/identical.json");ledger["steps"]="0"*64
        write(b/"replay/identical.json",ledger)
        with contextlib.redirect_stdout(io.StringIO()),self.assertRaisesRegex(ValueError,"replay receipt"):game_read(b,False)
    def test_unbalanced_clusters(self):
        a,b=({"scene":i,"result":1,"digest":"x"} for i in [1,2])
        with self.assertRaisesRegex(ValueError,"unequal weights"):contrast([(a,a),(a,a),(b,b)],{})
        with self.assertRaisesRegex(ValueError,"paired scene"):contrast([(a,b)],{})
        r=contrast([(a,a),(b,b)],{})
        self.assertEqual((r["win_delta"],r["win_lo"],r["win_hi"]),(0,0,0))
    def test_program_order(self):
        ds=schedule();fs=crossed_schedule()
        self.assertEqual((len(ds),len(fs)),(18,24))
        for plan in [ds,fs]:
            self.assertEqual(len(plan),len({k["name"] for k in plan}))
            self.assertTrue(all(1000000<=p["start"]<p["start"]+p["n"]<=1100000 for p in plan))
        for seed in SEEDS:
            self.assertEqual(Counter(s["controls"][0] for s in fs if s["seed"]==seed),
                             Counter(Rule=2,Push=2,Flank=2,Hold=2))
    def test_stress_independent_map(self):
        from h_stress import sparse_schedule,GATES
        frames=sparse_schedule()
        ids=[(r["seed"],s) for r in frames for s in range(r["start"],r["start"]+r["n"])]
        self.assertEqual(len(ids),48)
        self.assertEqual(set(ids),set(itertools.product(SEEDS,range(1009100,1009116))))
        self.assertTrue(all(set(r["arms"])==set(GATES) and r["profiles"]==["thin"] for r in frames))
    def test_k_fixed_validation_split(self):
        from k_collect import jobs_k,size_k,FACTORS
        jobs=jobs_k()
        self.assertEqual(len(jobs),120)
        self.assertEqual(sum(size_k(k) for k in jobs),24192)
        self.assertEqual(sum(size_k(k) for k in jobs if k["kind"]!="script"),14976)
        for key in ("thin","p16d90"):
            blocks=[k for k in jobs if k["job"]==key]
            self.assertEqual(len(blocks),24)
            self.assertEqual(set((j["seed"],s) for j in blocks for s in range(j["start"],j["start"]+j["n"])),
                set(itertools.product(SEEDS,range(2070000,2070032))))
            self.assertTrue(all(set(j["arms"])==set(FACTORS) for j in blocks))
            self.assertEqual({j["arms"][0] for j in blocks},set(FACTORS))

    def test_k_disabled_drift_cannot_reject_for_drift(self):
        from k_collect import script_stats
        root=E/"Kdev/switches/first"
        for f in ("games","steps","states"):
            with raw(root/(f+".csv")) as stream:
                (self.scratch/(f+".csv")).write_text(stream.read(),encoding="utf8",newline="\n")
        for f in ("runtime.json","complete.txt"):shutil.copyfile(root/f,self.scratch/f)
        rows=list(records(root,"calls"))
        for mode,reason in (("NoDrift","drift"),("NoCooldown","cooldown"),("Core","drift")):
            c=next(r for r in rows if "_"+mode+"_" in r["episode"] and r["admission"]=="accepted")
            c["admission"]=reason
            table(self.scratch/"calls.csv",rows)
            with self.assertRaisesRegex(ValueError,"arrival"):script_stats(self.scratch)
            c["admission"]="accepted"

    def test_k_factor_interaction_sign(self):
        from k_audit import FACTORS,factor_rows
        rows=[];paths={};events=[]
        for sc in [1,2]:
            for g in FACTORS:
                ep=str(sc)+g
                rows.append(dict(method="v9e",profile="thin",seed=17,scene=sc,opponent="Balanced",lag=30,
                       arm=g,episode=ep,fallback=0,decisions=1,executed=1,policy_shifts=0,E2=0,stale=0,continued_bad=0,
                       withdrawn=0,tokens=100,advantage=0,result=int(g=="NoDrift" and sc==1),digest=ep))
                paths["v9e",ep]=[("Push","00000","a")]*6+[(g,"00001" if rows[-1]["result"] else "00000",str(rows[-1]["result"]))]
                events.append(dict(episode=ep,method="v9e",profile="thin",tag="Push",snap=0,id=1,withdrawn=-1,
                                   receive=30,opportunity=30,admission="accepted",resolution="executed"))
        pairs,interactions,first,clusters=factor_rows((rows,events,None,paths))
        self.assertEqual([v["win_delta"] for v in pairs],[-.5,0,0,.5,0,0])
        self.assertEqual(interactions[0]["win_delta"],-.5)
        self.assertTrue(len(first)==2 and all(x["tick"]==30 and x["prefix"]=="a" for x in first))
        self.assertEqual([v["win"] for v in clusters],[-1,0])
        paths["v9e","1Watch"][2]=("Push","00000","wrong")
        with self.assertRaisesRegex(ValueError,"prefix"):factor_rows((rows,events,None,paths))

    def test_shadow_not_an_outcome(self):
        from h_stress import diagnostic
        a=dict(lag=15,ttl=0,receipt=0,drift=1,cooldown=0,use_timeout=0,drift_use=1,reason="drift",blocked=1,E2=0,origin=0,stale=0)
        b=dict(a,drift=0,drift_use=0,reason="blocked_cover",E2=1,stale=1)
        stats={s["check"]:s for s in diagnostic([a,b])}
        self.assertEqual((stats["drift"]["invalid"],stats["blocked"]["invalid"],stats["first_blocked_cover"]["stale"]),(0,1,1))
        self.assertIsNone(stats["ttl"]["invalid_share"])
    def test_bridge_identity(self):
        from b_collect import check_bridge
        check_bridge(load(E/"B9/val/plan.json")["bridge"])
        with self.assertRaisesRegex(ValueError,"unknown model bridge"):check_bridge("0"*64)
    def test_operand_control(self):
        from i_ablate import variants,ORDER,INVERT
        recorded=self.item["wire"]
        self.assertEqual(variants(recorded,"full"),recorded)
        raw=variants(recorded,"numeric")[0]["messages"]
        current=variants(recorded,"numeric_current")[0]["messages"]
        changed=variants(recorded,"wording")[0]["messages"]
        self.assertIn("Last up to 2 s",raw[1]["content"])
        self.assertNotIn("Last up to 2 s",current[1]["content"])
        self.assertTrue(raw[1]["content"].startswith(current[1]["content"]))
        self.assertNotIn("Balance",raw[1]["content"])
        self.assertEqual(raw[0],current[0])
        self.assertEqual(raw[0]["content"].replace(ORDER,INVERT),changed[0]["content"])
        self.assertEqual(changed[1],recorded[0]["messages"][1])
    def test_experiment_I_requires_both_scores(self):
        from i_ablate import score
        p={"token":"Y","top_logprobs":[{"token":"Y","logprob":-.25},{"token":"N","logprob":-1.5}]}
        x={"elapsed_ms":50,"response":{"model":"lab-qwen","usage":{"prompt_tokens":20,"completion_tokens":2,"total_tokens":22},
           "choices":[{"finish_reason":"stop","message":{"content":"Y"},"logprobs":{"content":[p]}}]}}
        self.assertEqual(score(x),(1.25,"Y",22))
        p["top_logprobs"].pop()
        with self.assertRaisesRegex(ValueError,"complete"):score(x)
    def test_crlf_and_compression(self):
        f=self.scratch/"a.csv";g=self.scratch/"b.csv"
        f.write_bytes(b"\xef\xbb\xbfA,B\r\n1,3\r\n");compress(f,Path(str(g)+".gz"))
        self.assertEqual(normhash(g),hashlib.sha256(b"A,B\n1,3\n").hexdigest())
    def test_viewer_identity_and_action_flags(self):
        from display import unpack
        self.assertEqual(unpack(dict(case_id="0003",actions="00040",different_actions="0")),
                         dict(case_id="0003",actions="00040",different_actions=0))
        self.assertEqual(unpack(dict(actions="3",different_actions="1")),dict(actions=3,different_actions=1))
    def test_first_divergence_uses_action_not_request_tick(self):
        from display import compact,divergence
        ep="s17_1005000_0_base_Model_Watch_5"
        a=compact(self.rpc/"original")[ep]
        b=compact(E/"Loop/v3/seed17/original")[ep]
        self.assertEqual(divergence(a,a),[-1,-1,-1])
        self.assertEqual(divergence(a,b),[25,25,30])
        self.assertEqual(a["frames"][5][10],"44445")
        self.assertEqual(b["frames"][5][10],"00008")
        b["frames"][5][4]="0000000000000000"
        with self.assertRaisesRegex(ValueError,"unmatched history"):divergence(a,b)
    def test_reask_factual_action_and_state(self):
        from e_reask import evaluate
        item=next(d for d in records(E/"E/derived","decisions") if d["E2"])
        self.assertEqual(item["case_id"],"74e094fe937879e6e70e")
        folder=E/"E"/("seed"+item["seed"])
        query=next(x for x in lines(folder/"reask/rpc.jsonl") if x["query"]["episode"]=="e_"+item["episode"]
                   and x["query"]["request_id"]==int(item["id"]))
        arms=[a for a in records(folder/"original","branches") if a["case_id"]==item["case_id"]]
        item={k:item[k] for k in "case_id tick scene opponent profile hash micro immediate actions tag evaluation_target".split()}
        def score():return evaluate([item],[query],{(item["case_id"],):arms})[0]
        fresh=score()
        self.assertEqual((fresh["fresh"],fresh["changed"],fresh["different_actions"],fresh["old_minus_new"]),
                         ("Flank",1,1,-28.25))
        before=arms[0]["hash"]
        arms[0]["hash"]="0000000000000000"
        with self.assertRaisesRegex(ValueError,"state apart"):score()
        arms[0]["hash"]=before
        item["actions"]="00000"
        with self.assertRaisesRegex(ValueError,"factual action"):score()
    def test_no_switch_is_not_censored(self):
        v,points=endpoint([dict(switches=0,response_event=None,response_time_s=None)],"response")
        self.assertEqual((v["switches"],v["censored"],v["km_by_tau"],points),(0,0,None,[]))
    def test_ties_and_early_termination(self):
        values=[dict(switches=1,first_switch=20,ticks=20+remaining,recovery_event=event,recovery_time_s=t)
                for t,event,remaining in [(2,1,30),(2,0,20),(3,1,40),(4,0,40)]]
        r,pts=endpoint(values,"recovery")
        self.assertEqual((r["events"],r["censored"],r["observed_by_tau"]),(2,2,2))
        self.assertEqual([a["at_risk"] for a in pts],[4,2,1])
        self.assertAlmostEqual(r["km_by_tau"],.625)
        self.assertEqual((r["observed_fraction"],r["upper_if_unknown"]),(.5,.75))
    def test_too_brief_followup(self):
        r,_=endpoint([dict(switches=1,first_switch=20,ticks=25,recovery_event=0,recovery_time_s=.5)],"recovery")
        self.assertEqual((r["km_median_s"],r["km_by_tau"],r["upper_if_unknown"]),(None,None,1))
    def test_recovery_must_cover_two_seconds(self):
        with self.assertRaisesRegex(ValueError,"impossible event"):
            endpoint([dict(switches=1,first_switch=40,ticks=65,recovery_event=1,recovery_time_s=1.5)],"recovery")
    def test_real_clock_boundary(self):
        from g_wall import verify_timing
        f=E/"G/seed17/v3";local=self.scratch/"g"
        shutil.copytree(f,local)
        wire=Wire(local,"v3")
        gs=[rowint(v,"ticks issued") for v in records(local/"original","games")]
        # Move one delivery off its measured polling boundary.
        delivered=Counter(r["episode"] for r in records(local/"original","calls") if int(r["receive"])>=0)
        for g in gs:g["delivered"]=delivered[g["episode"]]
        timed=list(records(local/"original","delivery"))
        self.assertEqual(timed[0]["receive"],"5")
        timed[0]["receive"]="10"
        table(local/"original/delivery.csv",timed)
        with self.assertRaisesRegex(ValueError,"wall receipt"):
            verify_timing(local,"original",gs,wire,17,"v3")
    def test_safety_release_inside(self):
        from entry import classify,bits,names
        last=bits("00001")
        self.assertEqual(names(last),"00001")
        self.assertEqual(classify(last,last,bits("00101"),False),"handoff")
        self.assertEqual(classify(last,last|1,bits("00101"),False),"entry")
        self.assertEqual(classify(0,0,last,True),"absent")
        with self.assertRaisesRegex(ValueError,"transfer"):
            classify(last,last,0,False)
        with self.assertRaisesRegex(ValueError,"transfer"):
            classify(last,last,last,True)
    def test_loading_schedule(self):
        from j_prime import schedule_j,reference,relpath
        schedule=schedule_j()
        self.assertEqual((len({relpath(t) for t in schedule}),len(schedule)),(12,12))
        self.assertEqual(Counter(s["setup"] for s in schedule[::2]),Counter(cold=3,prepared=3))
        for a,b in zip(schedule[::2],schedule[1::2]):
            self.assertEqual((a["seed"],a["kind"],a["start"]),(b["seed"],b["kind"],1009001))
            self.assertNotEqual(a["setup"],b["setup"])
            q,_=reference(a["seed"],a["kind"])
            self.assertTrue(q["episode"].startswith("boot_"))
            self.assertEqual((q["request_id"],q["snapshot_tick"],q["blue_hp"],q["red_hp"]),(1,0,500,500))
    def test_i_operands(self):
        from i_ablate import variants
        base=self.item["wire"]
        # Study B and E use the same frozen text and operand precision.
        self.assertEqual(variants(base,"full"),base)
        numeric=variants(base,"numeric")
        self.assertNotIn("Balance:",numeric[0]["messages"][1]["content"])
        self.assertIn("Last up to 2 s",numeric[0]["messages"][1]["content"])
        self.assertNotIn("Last up to 2 s",variants(base,"current")[0]["messages"][1]["content"])
        broken=copy.deepcopy(base);broken[3]["messages"][1]["content"]+="1"
        with self.assertRaisesRegex(ValueError,"wire"):variants(broken,"numeric")
    def test_l_prefix_excludes_irrelevant_fields(self):
        from l_matched import matches
        a=dict(t=20,prior=["world","actions"],observed={"distance":3.5},active="Hold")
        self.assertEqual(matches(a,None),"missing")
        self.assertEqual(matches(a,dict(a,t=25)),"time")
        self.assertEqual(matches(a,dict(a,prior=["world","changed"])),"history")
        self.assertEqual(matches(a,dict(a,observed={"distance":3.51})),"observation")
        self.assertEqual(matches(a,dict(a,active="Push")),"matched")
    def test_l_operands(self):
        from l_precision import old_template,payload,direct
        sample=lines(E/"E/seed17/reask/rpc.jsonl")[2]
        old=old_template()
        direct_old=payload(sample,old,"direct0")[0][1]
        direct_new=payload(sample,old,"direct1")[0][1]
        self.assertEqual(direct_old["messages"][:-1],direct_new["messages"][:-1])
        for m in ["numeric0","numeric1","full"]:
            items=payload(sample,old,m)
            self.assertEqual([z for z,_ in items],POSTURES)
            self.assertEqual([x["messages"][0] for _,x in items],[x["messages"][0] for x in sample["wire"]])
        self.assertEqual([x for z,x in payload(sample,old,"full")],sample["wire"])
        change=copy.deepcopy(sample)
        change["query"]["closing"]+=1
        with self.assertRaisesRegex(ValueError,"I displayed"):payload(change,old,"numeric0")
        q=dict(sample["query"],distance=4.5,pad_distance=-1,closing=-.3)
        self.assertIn(",4,-1; trend",direct(q,old,0)["messages"][-1]["content"])
        self.assertTrue(direct(q,old,0)["messages"][-1]["content"].endswith(",-0"))
        self.assertTrue(direct(q,old,1)["messages"][-1]["content"].endswith(",-0.3"))
    def test_l_pairing_and_coverage(self):
        from l_precision import LEVELS,orders,paired,cohort,make_plan
        p,s,_,_=cohort()
        plan,_=make_plan(p,s)
        self.assertEqual([plan["unique"][k] for k in LEVELS],[399,412,399,412,412])
        self.assertEqual(len(list(orders(p))),12)
        cases=[dict(case_id=1,mode=m,score=1,action="33333",tag="Flank",tokens=1) for m in LEVELS]
        self.assertEqual(len(list(paired(cases,[]))),7)
        with self.assertRaisesRegex(ValueError,"complete L"):list(paired(cases[:-1],[]))
        cases[0]["action"]="55555"
        with self.assertRaisesRegex(ValueError,"action requires"):list(paired(cases,[]))
    def test_viewer_incidents(self):
        from display import incidents,compact
        # A request may be executed under the same label as its predecessor.
        data=compact(E/"H/01-s17-1009100/original")
        with raw(E/"H/derived/units.csv") as f:
            counted=0
            for r in csv.DictReader(f):
                if r["episode"] not in data:continue
                code=Counter(t[0] for t in incidents(data[r["episode"]]))
                self.assertEqual([code[k] for k in range(5)],[int(r[x]) for x in ("stale","issued_bad","continued_bad","withdrawn")]+[int(r["executed"]=="0")])
                counted+=1
            self.assertEqual(counted,120)
    def test_independent_receipt(self):
        from replay_ledger import review
        from online import FILES
        name="Loop/v9e/seed17"
        src=E/name/"original"
        plan={("scheduled",name):(src,FILES,("run",17,1005000,4))}
        item=dict(channel="scheduled",name=name,same_assembly=True,player=load(src/"runtime.json"),
                  rows={"games":48},digests=load(E/name/"replay/identical.json"))
        self.assertEqual(review(plan,[item])[-1]["tables"],4)
        with self.assertRaisesRegex(ValueError,"coverage"):review(plan,[])
        for mutate,reason in [
             (lambda x:x["digests"].pop("states"),"checked table set"),
             (lambda x:x["digests"].update(calls="f"*64),"calls"),
             (lambda x:x["player"].update(seed=43),"seed"),
             (lambda x:x["player"].update(assembly="0"*64),"assembly relation"),
             (lambda x:x["rows"].update(games=47),"row counts")]:
            other=copy.deepcopy(item);mutate(other)
            with self.assertRaisesRegex(ValueError,reason):review(plan,[other])
    def test_rounding_witness(self):
        # Measured Unity 6000.6.4f1 example from s43 / 1003000 / Balanced / p4 / A3 / tick 120.
        class Scene:
            blue=np.array([194.85000610351562,139.45001220703125],np.float32)
            red=np.array([151,87.0999984741211],np.float32)
            gap=np.array([6.7,8.2],np.float32)
            pad_d=np.array([2,6.4],np.float32)
            nb=nr=[4,4];hpnet=blue.astype(float)-red
        x=Scene()
        q=at("test",1,[{"pre":0}]*4+[{"pre":1}],"Flank",x,20)
        self.assertEqual((q["hp_swing"],q["blue_hp"],q["red_hp"]),(9,140,88))
        self.assertEqual(round(float(x.blue[1]-x.red[1]-x.blue[0]+x.red[0])),8)
        self.assertEqual(q["distance"],float(np.float32(8.2)))
        x.gap=np.array([6.68,6.70],np.float32)
        zero=at("test",1,[{"pre":0}]*4+[{"pre":1}],"Flank",x,20)
        self.assertEqual(f'{zero["closing"]:+.1f}',"+0.0")

if __name__=="__main__":unittest.main(verbosity=2)
