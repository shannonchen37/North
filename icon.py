import AppKit as A
from pathlib import Path
import struct
image=A.NSImage.alloc().initWithContentsOfFile_('North.svg')
assert image
data=b''
for size,kind in zip((16,32,64,128,256,512,1024),('icp4','icp5','icp6','ic07','ic08','ic09','ic10')):
    rep=A.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(None,size,size,8,4,True,False,A.NSDeviceRGBColorSpace,0,0)
    ctx=A.NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)
    A.NSGraphicsContext.saveGraphicsState()
    A.NSGraphicsContext.setCurrentContext_(ctx)
    image.drawInRect_(A.NSMakeRect(0,0,size,size))
    A.NSGraphicsContext.restoreGraphicsState()
    png=bytes(rep.representationUsingType_properties_(A.NSBitmapImageFileTypePNG,{}))
    if size==256:Path('North.png').write_bytes(png)
    data+=kind.encode()+struct.pack('>I',8+len(png))+png
Path('North.icns').write_bytes(b'icns'+struct.pack('>I',len(data)+8)+data)
