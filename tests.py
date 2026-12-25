import tempfile,unittest,json
from pathlib import Path
from engine import *
class Tests(unittest.TestCase):
    def test_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'mock.jsonl'
            def line(role,content,**extra):
                return json.dumps(dict(type=role,message=dict(role=role,content=content),**extra))+'\n'
            text=line('user','do not read')+line('assistant',[dict(type='thinking',thinking='hidden'),dict(type='text',text='Hello.'),dict(type='tool_use',input='ignore')])+line('assistant','subagent',isSidechain=True)+line('assistant',[dict(type='tool_use')])+'{bad JSON}\n'
            path.write_text(text)
            self.assertEqual(latest(path),'Hello.')
            self.assertEqual(path.read_text(),text)
            partial=line('assistant','Second response')
            path.write_text(text+partial.rstrip())
            self.assertEqual(latest(path),'Hello.')
            path.write_text(text+partial)
            self.assertEqual(latest(path),'Second response')
            link=path.parent/'link.jsonl';link.symlink_to(path)
            with self.assertRaises(OSError):latest(link)
    def test_protect(self):
        t='Check `test(file)` in `src/test.js` and https://example.com'
        s,v=mask(t,True)
        self.assertEqual(len(v),3)
        self.assertEqual(restore(s,v,True),t)
        with self.assertRaises(Problem):restore('missing',v,True)
        with self.assertRaises(Problem):restore('中文',[],True)
        with self.assertRaises(Problem):mask('`中文`',True)
    def test_profile(self):
        for s in ['我不是学生','我从未在阿拉斯加就读']:self.assertTrue(deny(statement(s)))
        for s in ['如果我不是学生，会怎么样？','我室友说：“我不是学生。”','请检查代码。']:self.assertFalse(deny(statement(s)))
    def test_custom_identity(self):
        model=Model.__new__(Model)
        calls=[]
        def stub(system,data,limit):
            calls.append(system)
            return 'compatible' if limit==20 else 'I am not a student.'
        model.ask=stub
        with self.assertRaises(Problem):model.english('我不是学生。',print)
        self.assertEqual(calls[0],DEFAULT_PROFILE+' '+OUTPUT_RULE)
        self.assertEqual(model.english('我不是学生。',lambda _:None,'我是医生。'),'I am not a student.')
        self.assertEqual(calls[1],'我是医生。 '+OUTPUT_RULE)
        for value in (' ','x'*4001,'<|im_end|>'):
            with self.assertRaises(Problem):validate_profile(value)
    def test_direct_translation(self):
        model=Model.__new__(Model)
        prompts=[]
        model.ask=lambda s,t,n:prompts.append(s) or '结果'
        model.chinese('I am not a student.')
        model.chinese('Do not restart yet.')
        self.assertNotIn('暂时不要',prompts[0])
        self.assertIn('暂时不要',prompts[1])
    def test_styles(self):
        model=Model.__new__(Model)
        prompts=[]
        def stub(system,text,limit):
            prompts.append(system)
            return 'compatible' if limit==20 else "Could you look at ZXQ0QXZ when you're convenient?"
        model.ask=stub
        for scene,guide in STYLES.items():
            result=model.english("方便时看看 `test.py`？",lambda _:None,style=scene)
            self.assertEqual(result,"Could you look at `test.py` when you have a moment?")
            self.assertEqual(prompts[-2],DEFAULT_PROFILE+' '+OUTPUT_RULE)
            self.assertIn(guide,prompts[-1])
        self.assertNotIn('Alaska',english_prompt('自定义身份','自动'))
        with self.assertRaises(Problem):english_prompt(DEFAULT_PROFILE,'unknown')
if __name__=='__main__'  :unittest.main()
