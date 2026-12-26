import os, sys, queue, threading, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'lib')]
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
import objc, AppKit as A
from Foundation import NSObject, NSTimer, NSMakeRect as rect, NSMakeSize, NSURL, NSProcessInfo
from richtext import display, translate_markdown
from companion import recent_context, Matcher, dock_frame, digest, visible_target
from placement import CLAUDE, arrange, split, trusted
from engine import STYLES, Model, Problem, latest, DEFAULT_PROFILE, OUTPUT_RULE, validate_profile
NSProcessInfo.processInfo().setProcessName_('North')
app=A.NSApplication.sharedApplication()
app.setActivationPolicy_(A.NSApplicationActivationPolicyRegular)
icon=A.NSImage.alloc().initWithContentsOfFile_(str(ROOT/'North.icns'))
if icon:app.setApplicationIconImage_(icon)
def color(rgb):
    return A.NSColor.colorWithSRGBRed_green_blue_alpha_(*[v/255 for v in rgb],1)
clay=color((185,84,53))
events=queue.Queue()
tasks=queue.Queue()
def worker():
    try:
        model=Model()
        events.put((0,'ready','Qwen3 8B  ·  MLX 已就绪'))
    except Exception as e:
        events.put((0,'error',str(e) if isinstance(e,Problem) else '模型未加载 · '+type(e).__name__))
        return
    while True:
        ticket,mode,source,profile,style,context,cancel=tasks.get()
        model.cancelled=cancel.is_set
        def send(kind,content):events.put((ticket,kind,content))
        try:
            if mode==0:
                en=model.english(source,lambda msg:send('progress',msg),profile,style,context)
                send('english',en)
                send('chinese',(model.chinese(en),0))
            else:
                def part(i,n,md):
                    if cancel.is_set():raise Problem('翻译已取消')
                    send('partial',(i,n,md))
                send('chinese',translate_markdown(source,model.chinese,part,model.cell))
        except Problem as e:send('error',str(e))
        except Exception as e:send('error','本机生成失败 · '+type(e).__name__+'，请缩短文本后重试。')
def label(parent,x,y,w,h,title,size=14,bold=False,muted=False):
    v=A.NSTextField.labelWithString_(title)
    v.setFrame_(rect(x,y,w,h))
    v.setFont_((A.NSFont.boldSystemFontOfSize_ if bold else A.NSFont.systemFontOfSize_)(size))
    if muted:v.setTextColor_(A.NSColor.secondaryLabelColor())
    v.setLineBreakMode_(A.NSLineBreakByTruncatingMiddle)
    parent.addSubview_(v)
    return v
def box(parent,x,y,w,h,editable=False):
    sc=A.NSScrollView.alloc().initWithFrame_(rect(x,y,w,h))
    sc.setHasVerticalScroller_(True);sc.setAutohidesScrollers_(True)
    sc.setWantsLayer_(True);sc.layer().setCornerRadius_(11);sc.layer().setMasksToBounds_(True)
    bg=A.NSColor.textBackgroundColor() if editable else A.NSColor.controlBackgroundColor()
    sc.setBackgroundColor_(bg)
    v=A.NSTextView.alloc().initWithFrame_(rect(0,0,w,h))
    v.setRichText_(False);v.setEditable_(editable);v.setSelectable_(True)
    v.setAutomaticQuoteSubstitutionEnabled_(False);v.setAutomaticDashSubstitutionEnabled_(False)
    v.setAutomaticSpellingCorrectionEnabled_(False);v.setContinuousSpellCheckingEnabled_(False)
    v.setFont_(A.NSFont.systemFontOfSize_(16));v.setTextColor_(A.NSColor.labelColor())
    v.setBackgroundColor_(bg);v.setTextContainerInset_(NSMakeSize(12,12))
    v.setVerticallyResizable_(True);v.setHorizontallyResizable_(False)
    v.setAutoresizingMask_(A.NSViewWidthSizable)
    v.textContainer().setContainerSize_(NSMakeSize(w-24,1e7));v.textContainer().setWidthTracksTextView_(True)
    sc.setDocumentView_(v);parent.addSubview_(sc)
    return v
class Controller(NSObject):
    @objc.python_method
    def button(self,x,y,w,title,selector):
        b=A.NSButton.buttonWithTitle_target_action_(title,self,selector)
        b.setFrame_(rect(x,y,w,34));self.root.addSubview_(b);return b
    @objc.python_method
    def build(self):
        self.auto=None;self.wanted=None;self.since=0;self.matched=None;self.snapshot=None
        self.nextdock=0;self.undocked=None;self.narrow=False
        self.cancel=threading.Event()
        self.submitted=-1;self.rawSource='';self.rawChinese='';self.usedContext=False
        self.mode=0;self.ready=False;self.busy=False;self.ticket=0
        self.path=None;self.laststamp=None;self.nextread=0;self.saved=['','','']
        self.prefs=A.NSUserDefaults.alloc().initWithSuiteName_('local.north.mlx.translator')
        self.profile=str(self.prefs.stringForKey_('IdentityPrompt') or DEFAULT_PROFILE)
        self.settings=None;self.editingProfile=False
        self.win=A.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(rect(0,0,860,628),A.NSWindowStyleMaskTitled|A.NSWindowStyleMaskClosable|A.NSWindowStyleMaskMiniaturizable,A.NSBackingStoreBuffered,False)
        self.win.setTitlebarAppearsTransparent_(True)
        self.win.setTitleVisibility_(A.NSWindowTitleHidden)
        self.win.setTitle_('North  ·  本机翻译');self.win.center();self.win.setReleasedWhenClosed_(False);self.win.setDelegate_(self)
        self.root=self.win.contentView()
        r=self.root
        self.brand=label(r,26,572,110,34,'North',27,True)
        self.brand.setFont_(A.NSFont.fontWithName_size_('Georgia-Bold',26))
        self.brand.setTextColor_(clay)
        self.tabs=A.NSSegmentedControl.segmentedControlWithLabels_trackingMode_target_action_(['中译英','会话阅读','英译中'],A.NSSegmentSwitchTrackingSelectOne,self,'switchMode:')
        self.tabs.setFrame_(rect(288,569,284,36));self.tabs.setSelectedSegment_(0);r.addSubview_(self.tabs)
        self.indicator=label(r,576,578,256,21,'Qwen3 8B  ·  正在加载',13,False,True)
        self.indicator.setAlignment_(A.NSTextAlignmentRight)
        self.desc=label(r,28,524,660,25,'在阿拉斯加就读的学生  ·  身份一致性检查、英文润色和独立回译均在本机运行',13,False,True)
        self.scene=A.NSPopUpButton.alloc().initWithFrame_pullsDown_(rect(710,520,126,30),False)
        self.scene.addItemsWithTitles_(list(STYLES))
        self.scene.setTarget_(self);self.scene.setAction_('changeScene:')
        self.scene.setToolTip_('自动根据原文判断语气，或选择收件人与场景。只影响中译英。')
        r.addSubview_(self.scene)
        self.file=self.button(684,520,152,'选择会话文件…','choose:')
        self.file.setHidden_(True)
        self.left=label(r,28,481,360,26,'中文原文',16,True)
        self.count=label(r,320,482,98,23,'0 / 6000',12,False,True)
        self.count.setAlignment_(A.NSTextAlignmentRight)
        self.src=box(r,26,95,393,379,True)
        self.right=label(r,440,481,334,26,'自然英文',16,True)
        self.en=box(r,440,302,394,172)
        self.lower=label(r,440,266,394,24,'中文回译',16,True)
        self.zh=box(r,440,95,394,165)
        self.resetbtn=self.button(20,49,72,'清空','clear:')
        self.go=self.button(256,49,168,'检查并翻译  ⌘↩','translate:')
        self.go.setKeyEquivalent_('\r');self.go.setKeyEquivalentModifierMask_(A.NSEventModifierFlagCommand)
        self.copyEn=self.button(583,49,122,'复制英文','copyEnglish:')
        self.copyZh=self.button(708,49,132,'复制中文','copyChinese:')
        self.status=label(r,28,16,812,23,'正在加载本机权重，请稍候…',13,False,True)
        self.dock=A.NSButton.checkboxWithTitle_target_action_('自动贴靠',self,'toggleDock:')
        self.dock.setFrame_(rect(135,571,130,30));r.addSubview_(self.dock)
        self.dock.setToolTip_('自动左右分屏 · 调整 Claude 大小需要辅助功能权限')
        self.dock.setState_(1)
        self.undocked=self.win.frame()
        self.attached=False
        self.attempt=None
        self.theme=None
        self.settingsButton=self.button(0,0,70,'设置','settings:')
        self.auth=self.button(0,0,102,'分屏授权','settings:')
        self.auth.setToolTip_('在系统设置 → 隐私与安全性 → 辅助功能中启用 North')
        self.go.setBezelColor_(clay)
        self.go.setContentTintColor_(A.NSColor.whiteColor())
        self.en.setFont_(A.NSFont.fontWithName_size_('Georgia',17))
        self.style()
        self.behavior()
        self.folder=self.button(543,520,142,'自动匹配目录…','chooseFolder:')
        self.folder.setHidden_(True)
        self.file.setTitle_('手动选文件…')
        self.context=A.NSButton.checkboxWithTitle_target_action_('会话上下文',self,'contextChanged:')
        self.context.setState_(1);r.addSubview_(self.context)
        self.copyZh.setToolTip_('复制中文译文，保留 Markdown 格式')
        self.src.setDelegate_(self)
        self.layoutViews(False)
        self.controls()
        self.timer=NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(0.16,self,'tick:',None,True)
        self.win.makeKeyAndOrderFront_(None);self.win.makeFirstResponder_(self.src)
        app.activateIgnoringOtherApps_(True)
        threading.Thread(target=worker,daemon=True).start()
        if not trusted() and not self.prefs.boolForKey_('GuideShown23'):
            self.settings_(None)
            self.prefs.setBool_forKey_(True,'GuideShown23')
    @objc.python_method
    def controls(self):
        self.count.setStringValue_(f'{len(self.sourceText())} / {60000 if self.mode else 6000}')
        self.go.setEnabled_(self.ready and not self.busy and bool(self.sourceText().strip()))
        self.copyEn.setEnabled_(bool(self.en.string()))
        self.copyZh.setEnabled_(bool(self.rawChinese))
    @objc.python_method
    def invalidate(self):
        self.cancel.set()
        self.rawChinese=''
        self.ticket+=1;self.zh.setString_('');self.en.setString_('')
        if self.ready:self.status.setStringValue_('已更改，等待翻译' if self.sourceText() else '等待输入')
        self.controls()
    def textDidChange_(self,note):self.invalidate()
    @objc.python_method
    def style(self):
        dark=app.effectiveAppearance().bestMatchFromAppearancesWithNames_([A.NSAppearanceNameDarkAqua,A.NSAppearanceNameAqua])==A.NSAppearanceNameDarkAqua
        if self.theme==dark:return
        self.theme=dark
        paper=color((38,38,36) if dark else (249,248,244))
        card=color((49,49,47) if dark else (255,254,251))
        ink=color((236,233,224) if dark else (50,48,43))
        accent=color((236,151,115)) if dark else clay
        self.brand.setTextColor_(accent)
        self.win.setBackgroundColor_(paper)
        for view in (self.src,self.en,self.zh):
            sc=view.enclosingScrollView()
            sc.layer().setCornerRadius_(15)
            sc.layer().setBorderWidth_(1)
            sc.layer().setBorderColor_(color((76,75,71) if dark else (227,223,215)).CGColor())
            sc.setBackgroundColor_(card)
            view.setBackgroundColor_(card)
            view.setTextColor_(ink)
            view.setInsertionPointColor_(accent)
        for label in (self.left,self.right,self.lower):
            label.setFont_(A.NSFont.systemFontOfSize_weight_(14,A.NSFontWeightMedium))
            label.setTextColor_(ink)
    @objc.python_method
    def behavior(self):
        flags=A.NSWindowCollectionBehaviorCanJoinAllApplications|A.NSWindowCollectionBehaviorMoveToActiveSpace
        self.win.setCollectionBehavior_(flags if self.dock.state() else 0)
    def settings_(self,sender):
        if not self.settings:
            w=A.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(rect(0,0,596,537),A.NSWindowStyleMaskTitled|A.NSWindowStyleMaskClosable,A.NSBackingStoreBuffered,False)
            self.settings=w
            w.setTitle_('North  ·  设置');w.setReleasedWhenClosed_(False)
            w.setLevel_(A.NSFloatingWindowLevel)
            w.setHidesOnDeactivate_(True)
            w.center()
            r=w.contentView()
            def action(x,y,width,title,sel):
                b=A.NSButton.buttonWithTitle_target_action_(title,self,sel)
                b.setFrame_(rect(x,y,width,34));r.addSubview_(b)
                return b
            label(r,24,488,250,27,'自动分屏',18,True)
            self.permission=label(r,278,488,292,24,'',13,True)
            self.permission.setAlignment_(A.NSTextAlignmentRight)
            label(r,24,458,550,22,'辅助功能权限允许控制其他应用。North 只用它调整 Claude 窗口，翻译无需授权。',13)
            label(r,24,430,550,22,'1   打开「隐私与安全性 → 辅助功能」，启用 North。',13)
            label(r,24,406,550,22,'2   找不到 North 时，点「＋」从「应用程序」添加 North.app。',13)
            label(r,24,382,550,22,'3   返回 North 确认状态，再切到 Claude。若状态未更新，请重启 North。',13)
            self.openPrivacy=action(18,340,189,'打开系统设置…','authorize:')
            label(r,216,345,352,22,'可跳过授权，保留手动调整窗口的方式。',12,False,True)
            label(r,24,295,550,28,'身份检查提示词',18,True)
            label(r,24,268,552,22,'仅用于中译英。可用中文或英文写明身份、冲突条件和例外。保存后下次翻译生效。',13)
            self.editor=box(r,24,111,548,151,True)
            self.editor.setFont_(A.NSFont.systemFontOfSize_(14))
            label(r,24,82,555,22,'固定追加的输出要求  ·  '+OUTPUT_RULE,12,False,True)
            self.notice=label(r,24,58,550,21,'',12,False,True)
            action(18,14,117,'恢复默认','resetProfile:')
            action(379,14,88,'取消','cancelSettings:')
            action(466,14,112,'保存','saveProfile:').setBezelColor_(clay)
        if not self.editingProfile or not self.settings.isVisible():
            self.editor.setString_(self.profile)
            self.notice.setStringValue_('提示词仅保存在这台 Mac 上。检查只能发现文本冲突，无法验证真实身份。')
        self.editingProfile=True
        self.refreshPermission()
        self.settings.makeKeyAndOrderFront_(None)
    @objc.python_method
    def refreshPermission(self):
        ok=trusted()
        self.permission.setStringValue_('已授权  ·  辅助功能' if ok else '未授权  ·  辅助功能')
        self.openPrivacy.setTitle_('管理辅助功能权限…' if ok else '打开系统设置…')
    def resetProfile_(self,sender):
        self.editor.setString_(DEFAULT_PROFILE)
        self.notice.setStringValue_('已填入默认提示词，点击保存后生效。')
    def cancelSettings_(self,sender):
        self.editingProfile=False
        self.settings.orderOut_(None)
        self.win.makeKeyAndOrderFront_(None)
    def saveProfile_(self,sender):
        try:value=validate_profile(str(self.editor.string()))
        except Problem as error:
            self.notice.setStringValue_(str(error));return
        if value!=self.profile:
            self.prefs.setObject_forKey_(value,'IdentityPrompt')
            self.profile=value
            if self.mode==0:
                self.invalidate()
                self.layoutViews(self.narrow,self.win.frame().size.width)
                self.status.setStringValue_('身份提示词已保存，请重新翻译')
        self.cancelSettings_(None)
    def authorize_(self,sender):
        if not trusted():
            from placement import request_permission
            request_permission()

        A.NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_('x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility'))
    @objc.python_method
    def layoutViews(self,compact,width=860):
        self.narrow=compact
        def frame(view,x,y,w,h):view.setFrame_(rect(x,y,w,h))
        reading=self.mode==1
        single=self.mode!=0
        self.context.setHidden_(single)
        self.context.setEnabled_(bool(self.path or self.matched))
        self.context.setToolTip_('仅参考会话阅读中选定的最近正文。当前文件：'+str(self.path or self.matched or '尚未连接'))
        self.scene.setHidden_(single)
        self.indicator.setHidden_(compact)
        self.copyEn.setHidden_(single)
        self.auth.setHidden_(not self.dock.state() or trusted())
        if compact:
            h=self.root.bounds().size.height
            
            frame(self.dock,width-110,h-40,104,30)
            frame(self.auth,width-200,h-41,88,32)
            frame(self.settingsButton,width-261,h-41,62,32)
            frame(self.brand,13,h-43,width-275,34)
            self.brand.setFont_(A.NSFont.fontWithName_size_("Georgia-Bold",20))
            frame(self.tabs,12,h-85,width-24,34)
            frame(self.desc,17,h-112,width-34 if single else width-158,22)
            frame(self.scene,width-137,h-115,124,29)
            frame(self.folder,10,h-146,width/2-12,32)
            frame(self.file,width/2,h-146,width/2-10,32)
            top=h-(176 if reading else 142)
            frame(self.left,17,top,width-136 if single else 78,24)
            frame(self.context,94,top,119,24)
            frame(self.count,width-126,top,108,22)
            bottom=84
            gap=40
            unit=int((top-bottom-(1 if single else 2)*gap-6)/(2 if single else 3))
            y=bottom+(1 if single else 2)*(unit+gap)
            frame(self.src.enclosingScrollView(),15,y,width-30,top-y-5)
            frame(self.right,17,y-33,width-125,24)
            frame(self.copyEn,width-111,y-36,102,30)
            frame(self.en.enclosingScrollView(),15,bottom+unit+gap,width-30,unit)
            frame(self.lower,17,bottom+unit+7,width-126,24)
            frame(self.copyZh,width-111,bottom+unit+4,102,30)
            frame(self.zh.enclosingScrollView(),15,bottom,width-30,unit)
            frame(self.resetbtn,10,40,80,34)
            frame(self.go,94,40,width-104,34)
            frame(self.status,16,8,width-32,24)
        else:
            frame(self.brand,26,572,110,34)
            self.brand.setFont_(A.NSFont.fontWithName_size_("Georgia-Bold",26))
            frame(self.auth,512,570,90,32)
            frame(self.settingsButton,603,570,66,32)
            frame(self.indicator,670,575,164,22)
            frame(self.tabs,241,569,266,36);frame(self.dock,135,571,104,30)
            frame(self.desc,28,524,506 if reading else 645,25)
            frame(self.scene,710,521,126,30)
            frame(self.folder,540,520,145,34);frame(self.file,686,520,150,34)
            frame(self.left,28,481,125,26);frame(self.context,164,482,129,24);frame(self.count,309,482,109,23)
            frame(self.src.enclosingScrollView(),26,95,393,379)
            frame(self.right,440,481,334,26);frame(self.en.enclosingScrollView(),440,302,394,172)
            frame(self.lower,440,266,394,24)
            frame(self.zh.enclosingScrollView(),440,95,394,379 if single else 165)
            frame(self.resetbtn,20,49,72,34);frame(self.go,256,49,168,34)
            frame(self.copyEn,583,49,122,34);frame(self.copyZh,708,49,132,34)
            frame(self.status,28,16,812,23)
        for view in (self.src.enclosingScrollView(),self.left,self.count):
            view.setHidden_(reading)
        if reading:
            if compact:
                frame(self.right,17,top,width-132,24)
                frame(self.copyZh,width-111,top-3,102,30)
                frame(self.zh.enclosingScrollView(),15,bottom,width-30,top-bottom-6)
            else:
                frame(self.right,28,481,430,26)
                frame(self.zh.enclosingScrollView(),26,95,808,379)
                frame(self.go,95,49,140,34)
        title=['检查并翻译','重新翻译','翻译为中文'][self.mode]
        self.go.setTitle_(title+'  ⌘↩')
        self.folder.setHidden_(not reading)
        self.file.setHidden_(not reading)
        if self.mode==2:self.desc.setStringValue_('输入或粘贴英文  ·  自然中文，无需身份检查')
        if self.mode==0:self.desc.setStringValue_(('阿拉斯加学生' if self.profile==DEFAULT_PROFILE else '自定义身份')+('  ·  已连接会话' if self.path or self.matched else '  ·  表达场景'))
        self.desc.setToolTip_(self.desc.stringValue())
    @objc.python_method
    def dockTick(self):
        self.style()
        if self.settings and self.settings.isVisible():self.refreshPermission()
        if not self.dock.state() or self.win.isMiniaturized() or app.isHidden():return
        granted=trusted()
        self.auth.setHidden_(granted)
        ws=A.NSWorkspace.sharedWorkspace()
        front=ws.frontmostApplication()
        if not front:return
        if front.bundleIdentifier()!=CLAUDE:
            if front.processIdentifier()==os.getpid():
                if not self.win.isVisible() and not self.win.isMiniaturized():self.win.makeKeyAndOrderFront_(None)
                return
            if self.attached and self.win.isVisible() and not self.win.attachedSheet():
                self.win.orderOut_(None)
            self.attempt=None
            return
        if A.NSEvent.pressedMouseButtons():return
        displays=A.NSScreen.screens()
        top=displays[0].frame().size.height
        pid=front.processIdentifier()
        target=visible_target(pid,top)
        screens=[(b.origin.x,b.origin.y,b.size.width,b.size.height) for b in (d.visibleFrame() for d in displays)]
        if not target or target[2]<600 or target[3]<350:return
        if any(tuple(target)==(b.origin.x,b.origin.y,b.size.width,b.size.height) for b in (d.frame() for d in displays)):return
        plan=split(target,screens)
        if granted and plan and any(abs(a-b)>1 for a,b in zip(plan[0],target)) and (pid,target,plan)!=self.attempt:
            self.attempt=(pid,target,plan)
            if arrange(pid,top,target,plan[0]):return
        frame=dock_frame(target,screens,height=max(610,target[3]))
        if not frame:
            self.dock.setTitle_('空间不足')
            self.status.setStringValue_('请授权分屏，或在窗口旁留出 352 点空间')
            if self.attached and not self.win.isVisible():
                self.win.orderFrontRegardless()
            return
        if self.dock.title()=='空间不足':self.status.setStringValue_('已贴靠 Claude')
        self.dock.setTitle_('自动贴靠')
        self.attached=True
        self.win.setLevel_(A.NSFloatingWindowLevel)
        f=self.win.frame()
        if not self.narrow or tuple(frame)!=(f.origin.x,f.origin.y,f.size.width,f.size.height):
            self.win.setFrame_display_(rect(*frame),True)
            self.layoutViews(True,frame[2])
        if not self.win.isVisible() or not self.win.occlusionState() & A.NSWindowOcclusionStateVisible:
            self.win.orderFrontRegardless()
    def applicationShouldHandleReopen_hasVisibleWindows_(self,application,visible):
        if not visible:self.win.makeKeyAndOrderFront_(None)
        return True
    def toggleDock_(self,sender):
        self.behavior()
        self.attempt=None
        self.auth.setHidden_(not sender.state() or trusted())
        if sender.state():
            self.undocked=self.win.frame()
            self.status.setStringValue_('等待 Claude 前台窗口')
            self.nextdock=0
        else:
            self.attached=False
            self.win.setLevel_(A.NSNormalWindowLevel)
            if self.undocked:self.win.setFrame_display_(self.undocked,True)
            self.undocked=None;self.layoutViews(False);sender.setTitle_('自动贴靠')
            self.status.setStringValue_('已恢复独立窗口')
    @objc.python_method
    def trackFolder(self,directory):
        self.clear_(None);self.auto=Matcher(directory);self.nextread=0
        self.desc.setStringValue_('自动匹配 · '+str(directory))
        self.status.setStringValue_('正在查找匹配的本地会话…')
    def chooseFolder_(self,sender):
        p=A.NSOpenPanel.openPanel();p.setCanChooseDirectories_(True);p.setCanChooseFiles_(False)
        p.setAllowsMultipleSelection_(False);p.setShowsHiddenFiles_(True);p.setPrompt_('只读匹配')
        p.setMessage_('选择会话目录或单个项目目录。仅读取该目录与下一级的近期 JSONL 文件。')
        folder=Path.home()/'.claude'/'projects'
        if folder.is_dir():p.setDirectoryURL_(NSURL.fileURLWithPath_(str(folder)))
        if p.runModal()==A.NSModalResponseOK:self.trackFolder(str(p.URL().path()))
    @objc.python_method
    def sourceText(self):
        return self.rawSource if self.mode==1 else str(self.src.string())
    @objc.python_method
    def render(self,view,md):
        try:display(view,md)
        except Exception:view.setString_(md)
    @objc.python_method
    def showAnswer(self,answer):
        self.rawSource=answer or ''
        self.zh.scrollRangeToVisible_((0,0))
        self.invalidate()
    def contextChanged_(self,sender):
        self.invalidate()
        self.status.setStringValue_('将参考已连接的会话' if sender.state() else '本次仅翻译当前输入')
    @objc.python_method
    def matchTick(self):
        if self.wanted and time.time()-self.since>1800:
            path,answer,status=None,None,'匹配已过期，请重新复制英文或手动选文件'
        else:
            path,answer,status=self.auto.scan(self.wanted,self.since)
        title=status+(' · '+path.parent.name+'/'+path.name if path else '')
        self.desc.setStringValue_(title);self.desc.setToolTip_(str(path or self.auto.root))
        snapshot=(path,answer,status)
        if self.snapshot!=snapshot:
            self.snapshot=snapshot;self.matched=path
            self.showAnswer(answer)
            if not answer:self.status.setStringValue_(status)
            self.laststamp=None
        if answer and self.ready and not self.busy and self.laststamp!=snapshot:
            self.laststamp=snapshot;self.translate_(None)
    def clear_(self,sender):
        if self.mode==1:
            if sender is not None:self.wanted=None;self.since=0
            self.rawSource='';self.auto=None;self.snapshot=None;self.matched=None;self.saved[1]="";self.path=None;self.laststamp=None;self.desc.setStringValue_('请选目录自动匹配，或手动指定会话文件');self.desc.setToolTip_(None)
        self.src.setString_('');self.invalidate()
    def switchMode_(self,sender):
        if self.mode!=1:self.saved[self.mode]=self.sourceText()
        self.mode=sender.selectedSegment()
        if self.auto:self.saved[1]='';self.snapshot=None
        self.src.setEditable_(self.mode!=1)
        self.src.setRichText_(False)
        if self.mode==1:
            self.rawSource=''
            self.src.setString_('')
        else:
            self.src.setString_(self.saved[self.mode])
            self.src.setFont_(A.NSFont.systemFontOfSize_(16))
            self.src.setTextColor_(A.NSColor.labelColor())
        self.left.setStringValue_(['中文原文','助手英文原文','英文原文'][self.mode])
        self.right.setStringValue_('中文译文' if self.mode else '自然英文')
        self.lower.setHidden_(bool(self.mode));self.en.enclosingScrollView().setHidden_(bool(self.mode))
        self.zh.enclosingScrollView().setFrame_(rect(440,95,394,379 if self.mode else 165))
        self.resetbtn.setTitle_('断开' if self.mode==1 else '清空')
        if self.mode==1:self.desc.setStringValue_(Path(self.path).name if self.path else '选择会话后自动翻译最新回复')
        self.invalidate()
        if self.mode==1:
            self.laststamp=None
            if not self.path:self.status.setStringValue_('请选择会话目录或文件。仅读取本地记录。')
        else:self.win.makeFirstResponder_(self.src)
        self.layoutViews(self.narrow,self.win.frame().size.width)
        self.nextread=0
        if self.mode==1 and self.auto:self.desc.setStringValue_('正在匹配本地会话…')
    def choose_(self,sender):
        p=A.NSOpenPanel.openPanel();p.setAllowsMultipleSelection_(False);p.setCanChooseDirectories_(False)
        p.setAllowedFileTypes_(['jsonl']);p.setShowsHiddenFiles_(True)
        folder=Path.home()/'.claude'/'projects'
        if folder.is_dir():p.setDirectoryURL_(NSURL.fileURLWithPath_(str(folder)))
        if p.runModal()==A.NSModalResponseOK:
            self.clear_(None);self.path=p.URL().path()
            self.desc.setStringValue_('只读跟随  ·  '+Path(self.path).name)
    def changeScene_(self,sender):
        if self.mode!=0:return
        self.invalidate()
        self.status.setStringValue_('表达场景已切换为「'+str(sender.titleOfSelectedItem())+'」')
        self.win.makeFirstResponder_(self.src)
    def translate_(self,sender):
        if self.busy or not self.ready or not self.sourceText().strip():return
        self.invalidate();self.submitted=self.ticket;self.busy=True;self.controls()
        self.status.setStringValue_(['正在检查身份一致性…','正在翻译最新助手消息…','正在翻译英文…'][self.mode])
        context=[]
        if self.mode==0 and self.context.state() and (self.path or self.matched):
            try:
                target=self.path
                if self.auto:
                    target,_,_=self.auto.scan(self.wanted,self.since)
                    if self.wanted and time.time()-self.since>1800:target=None
                    if target!=self.matched:target=None
                if target:context=recent_context(target)
            except (OSError,ValueError):pass
        self.usedContext=bool(context)
        self.cancel=threading.Event()
        tasks.put((self.ticket,self.mode,self.sourceText(),self.profile,str(self.scene.titleOfSelectedItem()),context,self.cancel))
    def copyEnglish_(self,sender):
        value=str(self.en.string())
        if value and self.copyText(value) and not self.mode:
            self.wanted=digest(value);self.since=time.time()
            self.snapshot=None;self.saved[1]=''
            self.status.setStringValue_('已复制英文 · 自动匹配将优先核对本次英文')
    def copyChinese_(self,sender):self.copyText(self.rawChinese)
    @objc.python_method
    def copyText(self,value):
        if not value:return
        p=A.NSPasteboard.generalPasteboard();p.clearContents();ifcopy=p.setString_forType_(value,A.NSPasteboardTypeString)
        self.status.setStringValue_('已复制到剪贴板' if ifcopy else '复制失败');return ifcopy
    def tick_(self,timer):
        now=time.monotonic()
        if now>=self.nextdock:
            self.nextdock=now+0.15
            try:self.dockTick()
            except Exception as error:
                self.dock.setTitle_('贴靠不可用')
                self.dock.setToolTip_(type(error).__name__)
        if self.mode==1 and now>=self.nextread:
            self.nextread=now+0.55
            if self.auto:self.matchTick()
            elif self.path:self.fileTick()
        while not events.empty():
            ticket,kind,msg=events.get()
            if kind in ('chinese','error'):self.busy=False
            if ticket and ticket!=self.ticket:self.controls();continue
            if kind=='ready':
                self.ready=True;self.indicator.setStringValue_(msg);msg='本机模型已加载 · 可开始翻译'
            if kind=='error' and not ticket:self.indicator.setStringValue_('加载失败')
            if kind=='english':self.en.setString_(msg);msg='正在从英文独立回译…'
            if kind=='partial':
                done,total,md=msg
                self.render(self.zh,md)
                msg=f'正在翻译 · {done}/{total} 行'
            if kind=='chinese':
                self.rawChinese,misses=msg
                if self.mode:self.render(self.zh,self.rawChinese)
                else:self.zh.setString_(self.rawChinese)
                msg='翻译完成 · '+('已参考会话' if self.usedContext else '请核对语义与技术细节')
                if not self.mode and self.context.state() and (self.path or self.auto) and not self.usedContext:
                    msg='未匹配到可用上下文 · 仅翻译了当前输入'
                if misses:msg=f'已完成 · {misses} 处未通过校验，保留原文'
            self.status.setStringValue_(msg);self.controls()
    @objc.python_method
    def fileTick(self):
        try:
            st=os.lstat(self.path)
            stamp=(st.st_dev,st.st_ino,st.st_mtime_ns,st.st_size)
            if self.laststamp!=stamp:
                self.laststamp=stamp
                try:text=latest(self.path)
                except Problem as err:
                    self.showAnswer('')
                    self.status.setStringValue_(str(err))
                    return
                if text!=self.rawSource:self.showAnswer(text)
            if self.rawSource and self.ready and not self.busy and self.submitted!=self.ticket:
                self.translate_(None)
        except OSError:
            self.laststamp=None
            if self.rawSource:self.showAnswer('')
            self.status.setStringValue_('无法读取会话文件，请重新选择。')
    def windowWillClose_(self,note):app.terminate_(None)

def menu():
    bar=A.NSMenu.new()
    for title,items in [('North',[('设置…','settings:',','),('退出 North','terminate:','q')]),('编辑',[('撤销','undo:','z'),('剪切','cut:','x'),('复制','copy:','c'),('粘贴','paste:','v'),('全选','selectAll:','a')]),('窗口',[('最小化','performMiniaturize:','m'),('关闭','performClose:','w')])]:
        entry=A.NSMenuItem.new();bar.addItem_(entry)
        sub=A.NSMenu.alloc().initWithTitle_(title);entry.setSubmenu_(sub)
        for name,sel,key in items:sub.addItemWithTitle_action_keyEquivalent_(name,sel,key)
    app.setMainMenu_(bar)
menu()
ctrl=Controller.alloc().init()
app.setDelegate_(ctrl);ctrl.build()
app.run()
