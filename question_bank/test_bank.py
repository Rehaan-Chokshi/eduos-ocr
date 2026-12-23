import unittest,tempfile,types
from unittest.mock import patch
from bank import *
P=read('fixture.json')
S=read('selection.json')
X=read('replay.json')['items']
C=prepare(P,S)[0][0]
class Test(unittest.TestCase):
    def test_sample(self):
        for x in X: self.assertEqual(validate(x,C),[])
    def test_damage(self):
        for p in [dict(P[0],issues=['GARBLED_TEXT']),dict(P[0],ocr_confidence=40)]:
            self.assertFalse(prepare([p],S)[0])
    def test_metadata(self):
        self.assertFalse(prepare(P,[dict(S[0],chapter='')])[0])
    def test_options(self):
        self.assertIn('options',validate(dict(X[0],options=['A']*4),C))
    def test_evidence(self):
        self.assertIn('evidence',validate(dict(X[1],evidence='invented evidence'),C))
    def test_multilingual(self):
        for l,t in [('guj','પ્રશ્ન: કોણ?\nજવાબ: રવિ'),('hin','प्रश्न: कौन?\nउत्तर: रवि')]:
            m=dict(S[0],medium=l,start='',end='')
            self.assertEqual(len(prepare([dict(P[0],language=l,text=t)],[m])[2]),1)
    def test_sets(self):
        rows=[dict(C,**x,validation_status='approved') for x in X]+[dict(C,validation_status='pending')]
        self.assertEqual(len(retrieve(rows,dict(chapter=C['chapter']))),6)
        self.assertEqual(len(retrieve(rows,dict(subject='English',difficulty='easy',topic=C['topic']))),3)
        self.assertEqual(sum(retrieve(rows,dict(question_type=k,marks=m))[0]['marks'] for k,m in [('mcq',1),('long',5)]),6)
    def test_resume(self):
        with tempfile.TemporaryDirectory() as d:
            a=types.SimpleNamespace(out=d,pages='fixture.json',selection='selection.json',reviews=None,replay=None,model='mock',judge='check',rounds=1,target=10)
            with patch('bank.ask',side_effect=[({'items':[X[0],X[0]]},{}),TimeoutError()]):
                with self.assertRaises(SystemExit): run(a)
            with patch('bank.ask',return_value=({'checks':[{},{}]},{})) as askmock:
                run(a)
                self.assertEqual(askmock.call_count,1)
            self.assertEqual(read(Path(d)/'validation_report.json')['duplicates'],1)
    def test_semantic_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            a=types.SimpleNamespace(out=d,pages='fixture.json',selection='selection.json',reviews=None,replay=None,model='mock',judge='check',rounds=1,target=10)
            with patch('bank.ask',side_effect=[({'items':[X[0]]},{}),({'checks':[{'unique':False}]},{})]):
                run(a)
            report=read(Path(d)/'validation_report.json')
            self.assertEqual((report['duplicates'],report['rejected']),(1,1))
    def test_unmapped(self):
        self.assertIn('no chapter mapping in selection',prepare(P,[])[1][0]['issues'])
