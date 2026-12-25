from companion import *
import tempfile, unittest
def line(role,text):
    return json.dumps(dict(type=role,message=dict(role=role,content=text)))+'\n'
def sample(q,a):return line('user',q)+line('assistant',[{'type':'thinking','thinking':'private'},{'type':'text','text':a}])
class Cases(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name);self.proj=self.root/'project';self.proj.mkdir()
        self.a=self.proj/'a.jsonl';self.b=self.proj/'b.jsonl'
        self.a.write_text(sample('Tea','First'))
        self.m=Matcher(self.root)
    def tearDown(self):self.tmp.cleanup()
    def test_single(self):self.assertEqual(self.m.scan()[:2],(self.a,'First'))
    def test_multi(self):
        self.b.write_text(sample('Coffee','Second'))
        self.assertIsNone(self.m.scan()[0]);self.assertEqual(self.m.scan(digest('Tea'))[:2],(self.a,'First'))
        self.assertEqual(self.m.scan(digest('Coffee'))[:2],(self.b,'Second'))
        self.assertIsNone(self.m.scan(digest('Other'))[0])
        self.b.write_text(sample('Tea','duplicate'))
        self.assertIsNone(self.m.scan(digest('Tea'))[0])
    def test_partial(self):
        q=sample('Tea','First')+line('user','Next')
        self.a.write_text(q+line('assistant','Reply').rstrip())
        self.assertEqual(self.m.scan(digest('Next'))[:2],(self.a,None))
        self.a.write_text(q+line('assistant','Reply')+line('user',[{'type':'tool_result','content':'secret'}]))
        self.assertEqual(self.m.scan(digest('Next'))[1],'Reply')
    def test_isolation(self):
        self.b.symlink_to(self.a)
        (self.root/'agent-test.jsonl').write_text(sample('Tea','Agent'))
        (self.root/'subagents').mkdir();(self.root/'subagents'/'agent.jsonl').write_text(sample('Tea','Agent'))
        (self.root/'bad.jsonl').write_text('{bad}\n')
        self.assertEqual(self.m.scan()[:2],(self.a,'First'))
        self.a.unlink();self.assertIsNone(self.m.scan()[0])
    def test_age(self):
        os.utime(self.a,(1,1));self.assertIsNone(self.m.scan()[0])
    def test_screens(self):
        s=[(0,30,1440,840)]
        self.assertEqual(dock_frame((10,60,900,760),s),(910,166,480,654))
        self.assertEqual(dock_frame((550,50,800,700),s),(70,96,480,654))
        self.assertIsNone(dock_frame((0,0,1440,860),s))
        self.assertEqual(dock_frame((-1280,0,1280,850),[(-1280,0,1280,870)]+s),(0,196,480,654))
        self.assertIsNone(dock_frame((0,0,340,600),[(0,0,1000,600)]))
if __name__=='__main__':unittest.main()
