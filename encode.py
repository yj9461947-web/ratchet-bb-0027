"""Encode silent 24 fps review cuts and master from original numbered RGB frames.
Usage: python encode.py --shots 1 2    or    python encode.py --master
Requires FFmpeg with libx264 on PATH (or the Python imageio_ffmpeg package).
"""
from pathlib import Path
import argparse,subprocess as sp,struct,shutil,json,hashlib,zlib,os,tempfile,re,statistics
P=Path(__file__).resolve().parent
WORK=P/'04_render'
PRE=P/'08_preview'
OUT=P/'07_output'
NAME='RATCHET'
FPS=24
STARTS=(1,64,168,207,225,337,386,498,549,649)
SZ=(1280,720)
N=STARTS[-1]-1
PIXELS=96*54
SHOTS=tuple(range(1,len(STARTS)))
def span(shot):
    assert shot in SHOTS
    return range(STARTS[shot-1],STARTS[shot])
def framepath(f):
    key='S%02d'%sum(a<=f for a in STARTS)
    return WORK/key/('%s_%04d.png'%(key,f))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def validpng(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p
    buf=p.read_bytes()
    assert buf[:8]==b'\x89PNG\r\n\x1a\n' and buf[16:26]==struct.pack('>IIBB',*SZ,16,2),p
    k=8;chunks=[]
    while k<len(buf):
        ln=int.from_bytes(buf[k:k+4],'big')+12
        row=buf[k:k+ln];typ=row[4:8]
        assert len(row)==ln and zlib.crc32(row[4:-4])==int.from_bytes(row[-4:],'big'),p
        assert typ in (b'IHDR',b'IDAT',b'IEND',b'gAMA',b'sRGB',b'cHRM',b'pHYs')
        chunks.append(typ);k+=ln
    assert chunks[0]==b'IHDR' and chunks[-1]==b'IEND' and b'IDAT' in chunks
    return buf
def getff():
    e=shutil.which('ffmpeg')
    if not e:
        import imageio_ffmpeg
        e=imageio_ffmpeg.get_ffmpeg_exe()
    return e
def ff(*args,pipe=None,info=False):
    cmd=[getff(),'-hide_banner','-loglevel','info' if info else 'error','-nostats','-xerror','-y','-threads','3','-filter_threads','3','-filter_complex_threads','2',*map(str,args)]
    if pipe is None:
        r=sp.run(cmd,cwd=P,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.PIPE,timeout=360)
        if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-1800:])
        return r.stdout,r.stderr.decode(errors='replace')
    with tempfile.TemporaryFile() as o,tempfile.TemporaryFile() as e:
        with sp.Popen(cmd,cwd=P,stdin=sp.PIPE,stdout=o,stderr=e) as r:
            try:
                for f in pipe:r.stdin.write(validpng(framepath(f)))
            except BrokenPipeError:pass
            finally:r.stdin.close()
            r.wait(timeout=320)
        e.seek(0);o.seek(0)
        log=e.read().decode(errors='replace')
        if r.returncode:raise RuntimeError(log[-1600:])
        return o.read(),log
def atomic(dest,data):
    assert not dest.is_symlink() and dest.resolve()==dest
    with tempfile.TemporaryDirectory(dir=dest.parent) as d:
        p=Path(d)/dest.name;p.write_bytes(data);p.replace(dest)
def js(dest,data):atomic(dest,(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())
def imginput():return ['-f','image2pipe','-framerate',str(FPS),'-vcodec','png','-i','pipe:0']
def movie(frames,partial,dest):
    assert not dest.is_symlink() and dest.resolve()==dest
    assert all(framepath(f).is_file() for f in frames)
    params=['-b:v','580k','-maxrate','850k','-bufsize','1200k'] if partial else ['-crf','16']
    size='640:360' if partial else '1280:720'
    with tempfile.TemporaryDirectory(dir=dest.parent) as d:
        v=Path(d)/dest.name
        ff(*imginput(),'-map','0:v:0','-vf','scale='+size+':flags=lanczos:out_color_matrix=bt709,format=yuv420p','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-an','-map_metadata','-1','-map_chapters','-1','-fps_mode','passthrough','-c:v','libx264','-preset','fast',*params,'-threads','4','-movflags','+faststart','-video_track_timescale','24000',v,pipe=frames)
        data=verify(v,frames,partial)
        v.replace(dest)
    return data
def verify(v,frames,partial):
    # Convert both sRGB input frames and BT.709 decoded video back to RGB before comparison.
    flt='scale=96:54:flags=area,format=rgb24,format=gray'
    out_args=['-an','-fps_mode','passthrough','-threads','1','-c:v','rawvideo','-pix_fmt','gray','-f','rawvideo','pipe:1']
    orig,_=ff(*imginput(),'-vf',flt,*out_args,pipe=frames)
    dec,probe=ff('-i',v,'-vf','showinfo,'+flt,*out_args,info=True)
    assert len(orig)==len(dec)==len(frames)*PIXELS,(v,len(orig),len(dec))
    assert 'Audio:' not in probe and 'Video: h264' in probe and '24 fps' in probe
    assert ('640x360' if partial else '1280x720') in probe and 'yuv420p' in probe
    points=re.findall(r'\bn:\s*(\d+)\s+pts:\s*(-?\d+)\s+pts_time:\s*(\S+)',probe)
    assert len(points)==len(frames),(len(points),probe[-680:])
    assert all(int(i)==j and int(pt)==j*1000 and abs(float(t)-j/FPS)<.00012 for j,(i,pt,t) in enumerate(points)),points[:3]
    maes=[];black=[];same=[];last=None;crc=[];deltas=[]
    for j,f in enumerate(frames):
        k=j*PIXELS;src=orig[k:k+PIXELS];got=dec[k:k+PIXELS]
        maes.append(round(sum(abs(x-y) for x,y in zip(src,got))/PIXELS,5))
        if last is not None:
            if got==last:same.append(f)
            deltas.append(round(sum(abs(x-y) for x,y in zip(last,got))/PIXELS,5))
        if max(got)<28 or sum(got)/PIXELS<8:black.append(f)
        last=got
        crc.append('%08x'%zlib.crc32(got))
    assert not black and not same and max(maes)<(6.0 if partial else 3.3),(v,black[:4],same[:4],max(maes))
    return dict(file=v.name,sha256=digest(v),frames=len(frames),first=frames[0],last=frames[-1],fps=FPS,duration_s=len(frames)/FPS,
        resolution=[640,360] if partial else list(SZ),audio=False,codec='H.264 4:2:0 BT.709 limited',sampled_comparison='FFmpeg decoded RGB to 96x54 8-bit gray against corresponding input in sequence',points_checked=len(points),time_base='1/24000',pts_stride=1000,black_frames=black,repeated_adjacent=same,mean_gray_mae=round(statistics.mean(maes),6),worst_gray_mae=max(maes),worst_frame=frames[maes.index(max(maes))],min_adjacent_gray_delta=min(deltas),per_frame_mae=maes,per_frame_crc32_96x54=crc)
def panel(shot):
    ids=span(shot);f0=ids[0];fm=(ids[0]+ids[-1])//2;fn=ids[-1]
    d=PRE/('S%02d'%shot);d.mkdir(exist_ok=True)
    assert d.resolve()==d and not d.is_symlink()
    contact=d/('contact-%04d-%04d-%04d.png'%(f0,fm,fn))
    data,_=ff(*imginput(),'-vf','scale=480:270:flags=lanczos,format=rgb24,tile=3x1:padding=4:color=0x111c24','-frames:v','1','-c:v','png','-threads','1','-f','image2pipe','pipe:1',pipe=[f0,fm,fn])
    assert struct.unpack('>II',data[16:24])==(1448,270)
    atomic(contact,data)
    middle=d/('source-%04d.png'%fm)
    atomic(middle,validpng(framepath(fm)))
    dest=d/('S%02d.mp4'%shot)
    data=movie(ids,True,dest);js(d/'check.json',data)
    print('SHOT',shot,'frames',len(ids),'worst luma MAE',data['worst_gray_mae'],flush=True)
def master():
    frame_ids=range(1,N+1)
    for s in SHOTS:
        key='S%02d'%s
        check=json.loads((PRE/key/'check.json').read_text('utf8'))
        assert check['sha256']==digest(PRE/key/(key+'.mp4')) and check['frames']==len(span(s))
    v=OUT/(NAME+'.mp4')
    r=movie(frame_ids,False,v)
    for shot in SHOTS:
        ids=span(shot);middle=(ids[0]+ids[-1])//2
        dest=PRE/('S%02d'%shot)/('match-%04d.png'%middle)
        # Left is the original render. Right is the same global frame decoded from the master.
        graph='[0:v]scale=640:360:flags=lanczos,format=rgb24[a];[1:v]select=eq(n\\,'+str(middle-1)+'),setpts=PTS-STARTPTS,scale=640:360:flags=lanczos,format=rgb24[b];[a][b]hstack=inputs=2:shortest=1[out]'
        panel_data,_=ff('-i',framepath(middle),'-i',v,'-filter_complex',graph,'-map','[out]','-frames:v','1','-c:v','png','-threads','1','-f','image2pipe','pipe:1')
        assert struct.unpack('>II',panel_data[16:24])==(1280,360)
        atomic(dest,panel_data)
    js(PRE/'master_check.json',r)
    print('MASTER',r['frames'],r['duration_s'],r['worst_gray_mae'],r['sha256'],flush=True)
def main():
    if not __debug__:raise RuntimeError('Run without -O')
    parser=argparse.ArgumentParser()
    parser.add_argument('--shots',type=int,choices=SHOTS,nargs='+',default=[])
    parser.add_argument('--master',action='store_true')
    opt=parser.parse_args()
    assert digest(P/'01_project'/(NAME+'.blend'))==(WORK/'project.sha256').read_text('ascii').strip()
    for d in (WORK,PRE,OUT):
        d.mkdir(exist_ok=True)
        assert d.resolve()==d and not d.is_symlink()
    for s in (opt.shots if opt.shots or opt.master else SHOTS):panel(s)
    if opt.master or not opt.shots:master()
if __name__=='__main__':main()
