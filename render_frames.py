"""Render exact frame ranges. Keeps all full resolution pixel data, without path stamps."""
import bpy,sys,time,zlib,hashlib,struct,shutil,json
from pathlib import Path
p=Path(bpy.data.filepath).resolve()
P=p.parent.parent
assert p.name=='RATCHET.blend' and p.parent.name=='01_project'
sc=bpy.context.scene
assert sc.frame_start==1 and sc.frame_end==648 and sc.render.fps==24
assert sc.render.resolution_x==1280 and sc.render.resolution_y==720
assert sc.render.image_settings.color_depth=='16'
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
api=args[0] if args else 'CPU'
if api!='CPU':
    assert api in ('OPTIX','CUDA')
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type=api;pref.refresh_devices()
    for d in pref.devices:d.use=d.type==api
    assert any(d.use for d in pref.devices)
    sc.cycles.device='GPU'
a=int(args[1]) if len(args)>1 else 1;b=int(args[2]) if len(args)>2 else 648
assert 1<=a<=b<=648
sc.render.threads=4;sc.render.threads_mode='FIXED';sc.render.use_persistent_data=True
for s in dir(sc.render):
    if s.startswith('use_stamp'):setattr(sc.render,s,False)
base=P/'04_render'
base.mkdir(exist_ok=True)
assert base.resolve()==base and not base.is_symlink()
def dig(p):return hashlib.sha256(p.read_bytes()).hexdigest()
fp=dig(p)
def no_meta(raw):
    assert raw[:8]==b'\x89PNG\r\n\x1a\n'
    assert raw[16:26]==struct.pack('>IIBB',1280,720,16,2)
    k=8;kept=[];types=[]
    while k<len(raw):
        span=12+int.from_bytes(raw[k:k+4],'big')
        row=raw[k:k+span];kind=row[4:8]
        assert len(row)==span and zlib.crc32(row[4:-4])==int.from_bytes(row[-4:],'big')
        if kind in (b'IHDR',b'IDAT',b'IEND',b'gAMA',b'sRGB',b'cHRM',b'pHYs'):
            kept.append(row);types.append(kind)
        k+=span
    assert b'IDAT' in types and types[-1]==b'IEND'
    return raw[:8]+b''.join(kept)
stamp=base/'project.sha256'
if stamp.is_file():assert stamp.read_text().strip()==fp,'Different source, use a separate output tree.'
else:stamp.write_text(fp+'\n',encoding='ascii')
T=time.perf_counter();n=0
for f in range(a,b+1):
    sc.frame_set(f);bpy.context.view_layer.update()
    key=sc.camera.name[:3]
    assert key=='S%02d'%sum(f>=k for k in [1,64,168,207,225,337,386,498,549])
    d=base/key;d.mkdir(exist_ok=True)
    assert d.resolve()==d and not d.is_symlink()
    path=d/(key+'_%04d.png'%f)
    assert not path.is_symlink()
    if path.exists():
        x=path.read_bytes();assert no_meta(x)==x
        continue
    assert shutil.disk_usage(d).free>7_000_000_000,'Check available storage.'
    src=d/(key+'_%04d.work.png'%f)
    assert not src.is_symlink() and not src.exists()
    sc.render.filepath=str(src)
    bpy.ops.render.render(write_still=True)
    raw=src.read_bytes();clean=no_meta(raw)
    with path.open('xb') as fd:fd.write(clean)
    assert path.read_bytes()==clean
    assert src.resolve().parent==d and src.name.endswith('.work.png')
    src.unlink()
    n+=1
    if f%12==0 or f in (1,64,168,207,225,337,386,498,549,648):print('READY',key,f,round(time.perf_counter()-T,1),'seconds',flush=True)
assert dig(p)==fp
print('FINISHED',a,b,n,round(time.perf_counter()-T,2),'seconds',flush=True)
