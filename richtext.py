"""Offline Markdown subset. Never fetch destinations or interpret HTML."""
import re
from engine import Problem

FENCE=re.compile(r'^\s*(`{3,}|~{3,}|\$\$|\\\[)')
PREFIX=re.compile(r'^(\s*(?:>\s*)*(?:(?:#{1,6}|[-+*]|\d+[.)])\s+)?(?:\[[xX ]\]\s+)?)')
INLINE=re.compile(r'(`+[^`\n]+`+|\$\$.*?\$\$|\$[^$\n]+\$|\\\(.*?\\\)|\\\[.*?\\\]|!?\[[^\]\n]*\]\((?:[^()\n]|\([^()]*\))*\)|https?://[^\s<>]+|\*\*.+?\*\*|__.+?__|(?<!\*)\*[^*\n]+\*(?!\*)|~~.+?~~)')
SEP=re.compile(r'^:?-{2,}:?$')
PIPES=re.compile(r'`[^`]*`|\\\||\|')

def cells(line):
    cuts=[m.start() for m in PIPES.finditer(line) if m.group()=='|']
    if not cuts:return []
    return [line[a+1:b] for a,b in zip([-1]+cuts,cuts+[len(line)])]

def trim(row):
    a=int(not row[0].strip());b=len(row)-int(not row[-1].strip())
    return row[a:b]

def blocks(text):
    lines=text.split('\n')
    fence=None
    table=0
    for i,line in enumerate(lines):
        marker=FENCE.match(line)
        if fence:
            if line.strip().startswith(fence):fence=None
            yield 'code',line
            continue
        if marker:
            token=marker[1]
            fence={'\\[':'\\]'}.get(token,token)
            if token in ('$$','\\[') and fence in line[marker.end():]:fence=None
            table=0
            yield 'code',line
            continue
        row=cells(line)
        if table and row and len(trim(row))==table:
            yield 'separator' if all(SEP.fullmatch(c.strip()) for c in trim(row)) else 'cell',row
            continue
        table=0
        if row and i+1<len(lines):
            nxt=cells(lines[i+1])
            if nxt and len(trim(nxt))==len(trim(row)) and trim(nxt) and all(SEP.fullmatch(c.strip()) for c in trim(nxt)):
                table=len(trim(nxt))
                yield 'header',row
                continue
        yield 'line',line

def split_inline(line):
    for part in INLINE.split(line):
        if not part:continue
        if not INLINE.fullmatch(part):yield 'text','',part,''
        elif part.startswith(('![','[')):
            j=part.index('](')
            a=part.index('[')+1
            yield 'link',part[:a],part[a:j],part[j:]
        elif part.startswith(('**','__','~~','*')):
            n=2 if part[:2] in ('**','__','~~') else 1
            yield ('bold' if n==2 and part[:2]!='~~' else 'strike' if n==2 else 'italic'),part[:n],part[n:-n],part[-n:]
        else:yield 'literal','',part,''

def translate_markdown(text,translate,progress=lambda *_:None,cell=None):
    if len(text)>60000:raise Problem('英文超过 60000 字符，请分段翻译。')
    rows=list(blocks(text))
    out=[];cache={};misses=0
    def phrase(s):
        nonlocal misses
        core=s.strip()
        if not re.search('[A-Za-z]',core) or re.fullmatch(r'[A-Z0-9._+/-]+',core):return s
        use_cell=cell and kind in ('header','cell')
        key=(bool(use_cell),core)
        if key in cache:return s.replace(core,cache[key],1)
        if len(core)>1800:
            cut=max(core.rfind(c,700,1800) for c in (' ','。','.','!','?'))
            if cut<0:misses+=1;return s
            return phrase(s[:s.index(core)+cut+1])+phrase(s[s.index(core)+cut+1:])
        try:
            result=(cell if use_cell else translate)(core).strip()
            if len(result)>max(48,len(core)*3) or '形如 ZXQ' in result:raise Problem('译文异常')
            if not result or '\n' in result or '|' in result and '|' not in core:raise Problem('结构变化')
            if re.findall(r'\d+(?:\.\d+)?',core)!=re.findall(r'\d+(?:\.\d+)?',result):raise Problem('数字变化')
        except Problem as e:
            if '取消' in str(e):raise
            result=core;misses+=1
        cache[key]=result
        return s.replace(core,result,1)
    def inline(line):
        prefix=PREFIX.match(line)[0]
        body=line[len(prefix):]
        pieces=list(split_inline(body))
        if all(k=='text' or (k=='literal' and b.startswith(('`','http'))) for k,a,b,c in pieces):
            if not any(k=='text' and re.search('[A-Za-z]',b) for k,a,b,c in pieces):return line
            if len(body)<=1800:return prefix+phrase(body)
        return prefix+''.join(a+(b if k=='literal' else phrase(b))+c for k,a,b,c in pieces)
    for i,(kind,value) in enumerate(rows):
        if kind=='code':result=value
        elif kind=='separator':result='|'.join(value)
        elif kind=='line':result=inline(value)
        else:result='|'.join(map(inline,value))
        out.append(result)
        if i+1<len(rows) and (i<4 or i%max(4,len(rows)//30)==0):progress(i+1,len(rows),'\n'.join(out))
    return '\n'.join(out),misses

def display(view,text):
    import AppKit as A
    rich=A.NSMutableAttributedString.alloc().initWithString_('')
    def append(s,font,para,kind='text'):
        attrs={A.NSFontAttributeName:font,A.NSParagraphStyleAttributeName:para,
               A.NSForegroundColorAttributeName:A.NSColor.labelColor()}
        if kind=='literal':attrs[A.NSBackgroundColorAttributeName]=A.NSColor.quaternaryLabelColor()
        if kind=='strike':attrs[A.NSStrikethroughStyleAttributeName]=1
        if kind=='link':attrs[A.NSForegroundColorAttributeName]=A.NSColor.linkColor()
        rich.appendAttributedString_(A.NSAttributedString.alloc().initWithString_attributes_(s,attrs))
    def draw(line,para,size=15,bold=False):
        for k,a,b,c in split_inline(line):
            font=(A.NSFont.boldSystemFontOfSize_ if bold or k=='bold' else A.NSFont.systemFontOfSize_)(size)
            if k=='literal':font=mono
            if k=='italic':font=A.NSFontManager.sharedFontManager().convertFont_toHaveTrait_(font,A.NSItalicFontMask)
            append(b if k!='literal' else b.strip('`'),font,para,k)
        append('\n',normal,para)
    normal=A.NSFont.systemFontOfSize_(15)
    mono=A.NSFont.monospacedSystemFontOfSize_weight_(13,0)
    for kind,value in blocks(text):
        para=A.NSMutableParagraphStyle.new()
        para.setParagraphSpacing_(4);para.setLineSpacing_(2)
        if kind=='separator':continue
        if kind in ('header','cell'):
            row=trim(value)
            if kind=='header':
                table=A.NSTextTable.new();table.setNumberOfColumns_(len(row))
                table.setCollapsesBorders_(True)
                table.setContentWidth_type_(100,A.NSTextBlockPercentageValueType)
                index=0
            for j,cell in enumerate(row):
                block=A.NSTextTableBlock.alloc().initWithTable_startingRow_rowSpan_startingColumn_columnSpan_(table,index,1,j,1)
                block.setWidth_type_forLayer_(5,A.NSTextBlockAbsoluteValueType,A.NSTextBlockPadding)
                block.setWidth_type_forLayer_(0.6,A.NSTextBlockAbsoluteValueType,A.NSTextBlockBorder)
                block.setBorderColor_(A.NSColor.separatorColor())
                if index==0:block.setBackgroundColor_(A.NSColor.quaternaryLabelColor())
                style=A.NSMutableParagraphStyle.new()
                style.setTextBlocks_([block])
                draw(cell.strip(),style,13,index==0)
            index+=1
        elif kind=='code':
            if re.fullmatch(r'\s*(?:`{3,}|~{3,})\s*',value):continue
            value=re.sub(r'^\s*(?:`{3,}|~{3,})', '',value)
            append(value+'\n',mono,para,'literal')
        else:
            title=re.match(r'^\s*(#{1,6})\s+(.*)',value)
            if title:draw(title[2],para,max(16,23-len(title[1])),True)
            else:
                if re.match(r'^\s*>',value):
                    para.setHeadIndent_(14);value=re.sub(r'^\s*>\s*','│  ',value)
                draw(re.sub(r'^(\s*)[-+*]\s+',r'\1•  ',value),para)
    view.setRichText_(True)
    view.textStorage().setAttributedString_(rich)
