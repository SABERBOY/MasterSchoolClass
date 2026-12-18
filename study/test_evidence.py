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
    def test_crlf_and_compression(self):
        f=self.scratch/"a.csv";g=self.scratch/"b.csv"
        f.write_bytes(b"\xef\xbb\xbfA,B\r\n1,3\r\n");compress(f,Path(str(g)+".gz"))
        self.assertEqual(normhash(g),hashlib.sha256(b"A,B\n1,3\n").hexdigest())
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
