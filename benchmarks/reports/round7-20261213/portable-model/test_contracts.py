"""Synthetic boundary contracts; no model, source dataset or evaluator loaded."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location("portable_export_runner",Path(__file__).with_name("runner.py"))
runner=importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

class Dummy:
    def __init__(self,value,mutate=False):
        self.value,self.mutate,self.seen=value,mutate,[]
    def predict(self,query,passages):
        self.seen.append((query,tuple(passages)))
        n=len(passages)
        if self.mutate:
            passages.clear()
        return [self.value]*n

class Contracts(unittest.TestCase):
    def test_exports_get_identical_inputs_despite_mutating_control(self):
        models={name:Dummy(i,mutate=i==0) for i,name in enumerate(runner.NAMES)}
        multi=runner.MultiReranker(models)
        self.assertEqual(multi.predict("question",["a","b"]),[0,0])
        self.assertTrue(all(m.seen==[("question",("a","b"))] for m in models.values()))
        self.assertEqual(multi.calls[0]["logits"]["fp32"],[2,2])
        multi.reset()
        self.assertEqual(multi.calls,[])

    def test_nonfinite_export_aborts_pairing(self):
        models={name:Dummy(0) for name in runner.NAMES}
        models["u8u8"]=Dummy(float("nan"))
        multi=runner.MultiReranker(models)
        with self.assertRaisesRegex(ValueError,"Nonfinite"):
            multi.predict("q",["p"])
        self.assertEqual(multi.calls,[])

    def test_predict_call_geometry_is_checked(self):
        features={"positions":[(0,0),(0,1),(0,2)],"baseline_count":2,
                  "lexical":[3,2,0],"lexical_ranks":[1,2,None],"dense_ranks":[3,2,1],
                  "own":[1,2,3],"context":[4,5,6]}
        calls=[{"passages":n,"logits":{name:[v+i for v in vals] for i,name in enumerate(runner.NAMES)}}
               for n,vals in [(2,[1,2]),(2,[4,5]),(1,[3]),(1,[6])]]
        result=runner.feature_exports(features,calls)
        self.assertEqual(result["fp32"]["own"],[3,4,5])
        self.assertEqual(result["u8u8"]["context"],[5,6,7])
        self.assertEqual(result["u8u8"]["positions"],features["positions"])
        with self.assertRaisesRegex(ValueError,"boundaries"):
            runner.feature_exports(features,[calls[0],calls[2],calls[1],calls[3]])

    def test_empty_source_has_no_predict_calls(self):
        f={"positions":[],"baseline_count":0,"own":[],"context":[]}
        self.assertEqual(runner.feature_exports(f,[])["fp32"]["own"],[])

    def test_output_and_model_aliases_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); model=root/"models"; model.mkdir()
            with self.assertRaisesRegex(ValueError,"aliases"):
                runner.new_output(model/"new-output",[model])
            alias=root/"alias"; alias.symlink_to(model,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,"aliases"):
                runner.new_output(alias/"new-output",[model])
            with self.assertRaisesRegex(ValueError,"escapes"):
                runner.checked_child(model,"../escape")
            runner.new_output(root/"fresh-output",[model])

if __name__=="__main__":
    unittest.main()
