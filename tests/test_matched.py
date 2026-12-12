"""Field precision and precondition checks for the within-timing controls."""
from pathlib import Path
import sys, unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"experiment"))
from matched import visible, choose, load_archive, select
from activation import Scene, invalid


class MatchedTests(unittest.TestCase):
    def test_go_message_equivalence(self):
        self.assertEqual(len(load_archive()),205)

    def test_minimal_view_and_rounding(self):
        q = dict(episode="ignored",request_id=1,blue_hp=208,red_hp=305,
                 blue_alive=3,red_alive=4,distance=4.5,pad_distance=3.5,
                 active="Hold",history=True,hp_swing=-8,closing=-.25)
        self.assertEqual(visible(q),"208,305,3,4,4,4; trend -8,-0")
        self.assertEqual(visible(q),visible(dict(q,episode="another",active="Push",request_id=55,opponent="ignored")))
        self.assertEqual(visible(dict(q,history=False)),"208,305,3,4,4,4")
        for mode,expected in [("rule","Surround"),("push","Push")]:
            self.assertEqual(select(mode,q,{}),expected)

    def test_rule_edges(self):
        def test(b,r,d,p):
            return choose("rule",f"{b},{r},5,5,{d},{p}; trend +0,+0")
        self.assertEqual(test(64,100,4,2),"Retreat")
        self.assertEqual(test(65,100,4,2),"Hold")
        self.assertEqual(test(170,100,10,4),"Flank")
        self.assertEqual(test(171,100,10,4),"Push")
        self.assertEqual(test(100,100,11,0),"Push")
        self.assertEqual(test(100,100,4,-1),"Surround")
        self.assertEqual(test(100,100,5,-1),"Flank")
        with self.assertRaises(ValueError):
            choose("rule","100,100,5,5,4.5,0; trend +0,+1")

    def test_recorded_never_guesses(self):
        item=next(iter(load_archive().values()))
        q=item["query"]
        data={(q["episode"],q["request_id"]):item}
        self.assertEqual(select("recorded",q,data),item["reply"]["tag"])
        with self.assertRaises(ValueError):
            select("recorded",dict(q,blue_hp=q["blue_hp"]-1),data)
        with self.assertRaises(KeyError):
            select("recorded",dict(q,request_id=900),data)

    def test_binding_replacement_and_no_replacement(self):
        def state(dead=(),pads="1 1 1 1 1 1",height=0):
            points=[(-6,0,100)]*5+[(3+i,height,0 if i+5 in dead else 100) for i in range(5)]
            return Scene(dict(tick=0,pawns=" ".join(str(v) for p in points for v in p),pads=pads))
        a=state()
        for now,strict,loose in [(a,"",""),(state([5]),"target",""),(state(range(5,10)),"target","target")]:
            self.assertEqual(invalid(a,now,"Push"),strict)
            self.assertEqual(invalid(a,now,"Push",True),loose)
        one_less=state(pads="1 0 1 1 1 1")
        none=state(pads="0 0 0 0 0 0")
        self.assertEqual(invalid(a,one_less,"Hold"),"cover")
        self.assertEqual(invalid(a,one_less,"Hold",True),"")
        self.assertEqual(invalid(a,none,"Hold",True),"cover")
        for loose in (True,False):
            self.assertEqual(invalid(a,state(height=4),"Flank",loose),"")
            self.assertEqual(invalid(a,state(height=4.1),"Flank",loose),"path")
            self.assertEqual(invalid(a,none,"Retreat",loose),"")


if __name__ == "__main__":
    unittest.main()
