import unittest, tempfile, json
from pathlib import Path
from richtext import translate_markdown, blocks
from companion import recent_context, transcript
from engine import latest, Problem, Model, resolve_list

class Formats(unittest.TestCase):
    def test_markdown(self):
        src='# Results\n\n> **Header**\n- [Read](https://example.org/test)\n\n| Test | Score |\n|:---|---:|\n| `x|y` | 0.55 |\n\n```py\na = 2\n```\n$$x+y$$'
        out,miss=translate_markdown(src,lambda s:'中文')
        self.assertEqual(miss,0)
        self.assertEqual(out,'# 中文\n\n> **中文**\n- [中文](https://example.org/test)\n\n| 中文 | 中文 |\n|:---|---:|\n| `x|y` | 0.55 |\n\n```py\na = 2\n```\n$$x+y$$')
    def test_numeric_fallback(self):
        self.assertEqual(translate_markdown('Run 42',lambda s:'执行 41'),('Run 42',1))
    def test_long(self):
        out,fail=translate_markdown('Hello\n'*1300,lambda s:'你好')
        self.assertEqual(out,'你好\n'*1300)
    def test_skip(self):
        s='~~~\nHello\n~~~\n\\[\nL=Loss\n\\]\n'
        self.assertEqual(translate_markdown(s,lambda s:'错误'),(s,0))
    def test_branches(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'record.jsonl'
            def row(i,parent,role,body,**kwargs):
                return json.dumps(dict(type=role,uuid=i,parentUuid=parent,message={'content':body},**kwargs))+'\n'
            p.write_text(row('a',None,'user','One')+row('b','a','assistant','Off branch')+
                         row('c','a','assistant',[{'type':'text','text':'Correct'},{'type':'thinking','thinking':'hidden'}])+
                         row('d','c','user','summary',isCompactSummary=True)+row('e','d','user',[{'type':'tool_result','content':'private'}]))
            self.assertEqual(recent_context(p),[('user','One'),('assistant','Correct')])
            with p.open('a') as f:f.write(row('f','e','user','New'))
            with self.assertRaises(Problem):latest(p)
    def test_context(self):
        m=Model.__new__(Model);calls=[]
        def stub(prompt,data,limit):
            calls.append(data)
            return {20:'compatible',220:'accuracy, recall',3400:'What about accuracy and recall?'}[limit]
        m.ask=stub
        m.english('这两项呢？',lambda _:None,context=[('assistant','history-only')])
        self.assertNotIn('history-only',calls[0])
        self.assertIn('history-only',calls[1])
        self.assertNotIn('history-only',calls[2])
        self.assertIn('accuracy, recall',calls[2])

    def test_resolution(self):
        prev='1. **Alpha**: first\n2. **Beta**: second'
        self.assertEqual(resolve_list('这两种方式呢？',[('assistant',prev)]),'这两种方式（Alpha、Beta）呢？')
        self.assertEqual(resolve_list('这三项呢？',[('assistant',prev)]),'这三项呢？')
    def test_abnormal(self):
        old='| Name | Score |\n|---|---|\n| A | 0.53 |'
        self.assertEqual(translate_markdown(old,lambda s:s,cell=lambda s:'错误'*100),(old,2))
    def test_terms(self):
        model=Model.__new__(Model)
        model.ask=lambda *_:'翻译错误'
        with self.assertRaises(Problem):model.cell('Test-ABC result')
    def test_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.jsonl'
            r={'type':'assistant','message':{'content':'one'},'sessionId':'first'}
            other=dict(r,sessionId='second',message={'content':'two'})
            p.write_text(json.dumps(r)+'\n'+json.dumps(other)+'\n')
            self.assertEqual(recent_context(p),[('assistant','two')])

if __name__=='__main__' :unittest.main()
