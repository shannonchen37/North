"""Local window placement and opt-in matching. No model or network clients."""
import os, stat, time, hashlib, json
from pathlib import Path

def dock_frame(target, screens, minimum=352, height=654, gap=0):
    """Use AppKit coordinates (bottom-left). Return None if no room."""
    x,y,w,h=target
    if w<260 or h<180:return None
    options=[]
    for sx,sy,sw,sh in screens:
        if sh<height:continue
        overlap=max(0,min(x+w,sx+sw)-max(x,sx))*max(0,min(y+h,sy+sh)-max(y,sy))
        if min(y+h,sy+sh)<=max(y,sy):continue
        for right in (True,False):
            edge=x+w+gap if right else x-gap
            if not sx<=edge<=sx+sw:continue
            space=sx+sw-edge if right else edge-sx
            if space<minimum:continue
            width=min(480,int(space))
            top=min(max(y+h,sy+height),sy+sh)
            options.append(((overlap>0,right,width),(edge if right else edge-width,top-height,width,height)))
    return max(options)[1] if options else None

def visible_target(pid,desktop_top,window_number=None):
    # macOS WindowServer metadata only. Do not request pixels, window titles or accessibility.
    import ctypes as c, objc
    cg=c.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')
    cf=c.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    fn=cg.CGWindowListCopyWindowInfo
    fn.argtypes=[c.c_uint32,c.c_uint32];fn.restype=c.c_void_p
    cf.CFRelease.argtypes=[c.c_void_p];cf.CFRelease.restype=None
    ref=fn(1|16,0)
    if not ref:return None
    try:
        windows=objc.objc_object(c_void_p=ref)
        for row in windows:
            if row.get('kCGWindowOwnerPID')!=pid or row.get('kCGWindowLayer')!=0:continue
            if window_number is not None and row.get("kCGWindowNumber")!=window_number:continue
            b=row.get('kCGWindowBounds')
            if not b:continue
            x,y,w,h=[float(b[k]) for k in ('X','Y','Width','Height')]
            if w>=260 and h>=180 and row.get('kCGWindowAlpha',1)>0:return x,desktop_top-y-h,w,h
    finally:cf.CFRelease(ref)
    return None

def digest(text):
    return hashlib.sha256(text.strip().replace('\r\n','\n').encode()).digest()

def read_entries(path):
    # At most 2 MiB per changed file. Do not follow file or project links.
    directory=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:fd=os.open(Path(path).name,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW,dir_fd=directory)
    finally:os.close(directory)
    with os.fdopen(fd,'rb') as stream:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):return None
        start=max(0,st.st_size-2097152)
        stream.seek(start)
        data=stream.read(2097152)
    lines=data.split(b'\n')[:-1]
    if start:lines=lines[1:]
    prompt=reply=None
    for line in lines:
        try:r=json.loads(line)
        except (ValueError,RecursionError):continue
        if not isinstance(r,dict) or r.get('isSidechain') or r.get('isMeta'):continue
        role=r.get('type');msg=r.get('message')
        if role not in ('user','assistant') or not isinstance(msg,dict) or msg.get('role',role)!=role:continue
        blocks=msg.get('content')
        if isinstance(blocks,str):body=blocks
        elif isinstance(blocks,list):
            if role=='user' and any(isinstance(x,dict) and x.get('type')=='tool_result' for x in blocks):continue
            body='\n'.join(x['text'] for x in blocks if isinstance(x,dict) and x.get('type')=='text' and isinstance(x.get('text'),str))
        else:continue
        if not body.strip():continue
        if role=='user':prompt=digest(body);reply=None
        elif prompt is not None:reply=body
    return prompt,reply

class Matcher:
    def __init__(self,root):
        self.root=Path(root)
        self.cache={}
    def scan(self,wanted=None,since=0):
        """Return (file, latest answer, status). No recency-only tie breaking."""
        cutoff=max(time.time()-1800,since-2)
        recent=[]
        try:
            if self.root.is_symlink():raise OSError()
            for folder in [self.root]+[p for p in self.root.iterdir() if not p.is_symlink() and p.is_dir() and p.name not in ('subagents','tool-results') and not p.name.startswith('.')]:
                for p in folder.iterdir():
                    if p.suffix!='.jsonl' or p.name.startswith(('agent-','.')):continue
                    try:st=p.lstat()
                    except FileNotFoundError:continue
                    if stat.S_ISREG(st.st_mode) and st.st_mtime>=cutoff:
                        recent.append((p,(st.st_dev,st.st_ino,st.st_mtime_ns,st.st_size)))
                        if len(recent)>32:return None,None,'近期文件过多，请选择项目子目录'
            candidates=[];new={}
            for p,stamp in recent:
                old=self.cache.get(p)
                rec=old[1] if old and old[0]==stamp else read_entries(p)
                new[p]=(stamp,rec)
                if rec and rec[0] and (not wanted or rec[0]==wanted):candidates.append((p,rec[1]))
            self.cache=new
        except OSError:return None,None,'无法读取目录，请重新选择'
        if len(candidates)>1:return None,None,'多个会话符合，请手动选文件'
        if not candidates:return None,None,'等待匹配复制的英文' if wanted else '等待近期会话'
        p,reply=candidates[0]
        return p,reply,('英文匹配' if wanted else '唯一近期会话') if reply else '等待助手回复'
