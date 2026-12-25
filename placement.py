"""AX operations limited to the geometry of the foreground Claude window."""
import ctypes as c

import AppKit as A

CLAUDE='com.anthropic.claudefordesktop'
P=c.c_void_p
ax=c.CDLL('/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
def bind(name,result,*args):
    fn=getattr(ax,name)
    fn.restype=result
    fn.argtypes=args
    return fn
trusted=bind('AXIsProcessTrusted',c.c_bool)
application=bind('AXUIElementCreateApplication',P,c.c_int)
copy=bind('AXUIElementCopyAttributeValue',c.c_int,P,P,c.POINTER(P))
write=bind('AXUIElementSetAttributeValue',c.c_int,P,P,P)
create=bind('AXValueCreate',P,c.c_int,P)
read=bind('AXValueGetValue',c.c_bool,P,c.c_int,P)
release=bind('CFRelease',None,P)
timeout=bind('AXUIElementSetMessagingTimeout',c.c_int,P,c.c_float)
string=bind('CFStringCreateWithCString',P,P,c.c_char_p,c.c_uint32)
pair=c.c_double*2

def split(target,screens):
    x,y,w,h=target
    def area(s):
        a,b,u,v=s
        return max(0,min(x+w,a+u)-max(x,a))*max(0,min(y+h,b+v)-max(y,b))
    screen=max(screens,key=area)
    a,b,u,v=screen
    if u<1120 or v<620 or area(screen)<w*h*.5:return None
    side=max(392,min(480,round(u*.29)))
    return (a,b,u-side,v),(a+u-side,b,side,v)

def arrange(pid,top,current,desired):
    front=A.NSWorkspace.sharedWorkspace().frontmostApplication()
    if not trusted() or not front or front.processIdentifier()!=pid or front.bundleIdentifier()!=CLAUDE:return False
    owned=[]
    def own(ref):
        if not ref:raise ValueError()
        owned.append(ref)
        return ref
    def get(obj,key):
        value=P()
        if copy(obj,own(string(None,key.encode(),0x08000100)),c.byref(value)):raise ValueError()
        return own(value.value)
    def geometry(win):
        pos,size=pair(),pair()
        if not read(get(win,'AXPosition'),1,pos) or not read(get(win,'AXSize'),2,size):raise ValueError()
        return pos[0],top-pos[1]-size[1],*size
    def setpair(win,key,kind,p):
        val=own(create(kind,pair(*p)))
        return write(win,own(string(None,key.encode(),0x08000100)),val)==0
    try:
        obj=own(application(pid))
        timeout(obj,0.25)
        win=get(obj,'AXFocusedWindow')
        if any(abs(i-j)>2 for i,j in zip(geometry(win),current)):return False
        x,y,w,h=desired
        if not setpair(win,'AXSize',2,(w,h)):return False
        if not setpair(win,'AXPosition',1,(x,top-y-h)):
            setpair(win,'AXSize',2,current[2:])
            return False
        return True
    except ValueError:return False
    finally:
        for ref in reversed(owned):release(ref)

def request_permission():
    """Ask macOS to list the calling app only after the user clicks."""
    import objc
    key=objc.objc_object(c_void_p=P.in_dll(ax,'kAXTrustedCheckOptionPrompt').value)
    options=A.NSDictionary.dictionaryWithObject_forKey_(True,key)
    return bind('AXIsProcessTrustedWithOptions',c.c_bool,P)(objc.pyobjc_id(options))
