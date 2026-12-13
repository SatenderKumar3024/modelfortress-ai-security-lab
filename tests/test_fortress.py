import copy,json,tempfile,unittest
from pathlib import Path
import numpy as np
from fortress import build, verify_release, predict, dataset, canonical, digest
class FortressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(); out=Path(cls.tmp.name)
        cls.report=build(out);cls.anchors=json.loads((out/'private/anchors.json').read_text());cls.candidate=json.loads((out/'candidate.json').read_text());cls.baseline=json.loads((out/'baseline.json').read_text())
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def test_releases(self):
        self.assertTrue(verify_release(self.baseline,self.anchors)['allowed']); self.assertTrue(verify_release(self.candidate,self.anchors)['allowed'])
    def test_tamper(self):
        for change in ('model','report','dataset','approval','release'):
            with self.subTest(change=change):
                b=copy.deepcopy(self.candidate)
                if change=='model': b['model']['coef'][0]+=.01
                elif change=='report': b['report']['candidate']['clean']['ap']=0
                elif change=='dataset': b['dataset']['schema']=2
                else: b[change]['signature']='00'*64
                self.assertFalse(verify_release(b,self.anchors)['allowed'])
    def test_wrong_keys(self):
        for key in ('signer','approver'):
            self.assertFalse(verify_release(self.candidate,dict(self.anchors,**{key:'00'*32}))['allowed'])
    def test_malformed(self):
        for bad in (None,{},[],{'model':None}): self.assertFalse(verify_release(bad,self.anchors)['allowed'])
    def test_dataset_reproducible_and_separate(self):
        seeds=[]
        for split in ('train','validation','test'):
            for row in self.report['manifest'][split]:
                seeds.append(row['seed']);x,y=dataset(row['seed'],row['rows'],row['scenario']);self.assertEqual(digest(canonical({'features':x.tolist(),'labels':y.tolist()})),row['sha256'])
        self.assertEqual(len(seeds),len(set(seeds)))
    def test_inference(self):
        x,_=dataset(3000,5); p=predict(self.candidate['model'],x);self.assertTrue(np.all((p>=0)&(p<=1)))
        for bad in ([1,2],[[float('nan')]*10],[[0,2,0,0,0,0,0,0,0,0]]):
            with self.assertRaises(ValueError): predict(self.candidate['model'],bad)
    def test_counts(self):
        for model in self.report['test'].values():
            for v in model.values():self.assertEqual(sum(v['confusion']),v['n']);self.assertTrue(0<=v['ap']<=1)
if __name__=='__main__': unittest.main()
