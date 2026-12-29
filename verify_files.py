"""Read-only integrity check for the merged project. No network or Blender needed."""
from pathlib import Path
import argparse,hashlib,json,re,sys
P=Path(__file__).resolve().parent
def digest(q):
    h=hashlib.sha256()
    with q.open('rb') as f:
        while chunk:=f.read(1024*1024):h.update(chunk)
    return h.hexdigest()
def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('--core',action='store_true',help='Allow numbered frames to be absent')
    a=arg.parse_args()
    idx=P/'SHA256SUMS'
    if idx.is_symlink() or idx.resolve()!=idx:sys.exit('Unexpected index path.')
    expected={}
    for ln in idx.read_text('ascii').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',ln)
        if not m:sys.exit('Invalid line in SHA256SUMS')
        sig,name=m.groups()
        if '..' in name or name.startswith('/') or name in expected:sys.exit('Unexpected pathname')
        expected[name]=sig
    if not {'manifest.json','shotlist.csv','README.md','verify_files.py'}<=set(expected):sys.exit('Incomplete index')
    errors=[];total=checked=frames=0
    for name,want in expected.items():
        isframe=bool(re.fullmatch(r'04_render/S[0-9]{2}/S[0-9]{2}_[0-9]{4}\.png',name))
        frames+=isframe
        if a.core and isframe:continue
        q=P/name
        if q.resolve()!=q or P not in q.parents or q.is_symlink() or not q.is_file() or digest(q)!=want:errors.append(name)
        else:checked+=1;total+=q.stat().st_size
    if errors:
        for name in errors[:20]:print('MISSING OR CHANGED',name)
        sys.exit('Failed for '+str(len(errors))+' files')
    info=json.loads((P/'manifest.json').read_text('utf8'))
    if frames!=info['frame_count']:sys.exit('Unexpected frame count')
    byname={x['path']:x['sha256'] for x in info['files']}
    if byname!={k:v for k,v in expected.items() if k!='manifest.json'}:sys.exit('Manifest and file index differ')
    print('PASS',info['project'],'CORE' if a.core else 'ALL',checked,'files',total,'bytes',frames,'original frames indexed')
if __name__=='__main__':main()
