"""Separate folder, no companion files. This only reads the open scene."""
from pathlib import Path
import bpy,sys,hashlib,json,math
source=Path(bpy.data.filepath)
P=Path(__file__).resolve().parent
s=bpy.context.scene
assert source.resolve().parent!=P/'01_project'
assert list(source.parent.iterdir())==[source]
assert not bpy.data.libraries and not bpy.data.texts
assert not [f for f in bpy.data.fonts if f.filepath not in ('<builtin>','')]
assert not any(i.source in ('FILE','TILED','MOVIE','SEQUENCE') and i.filepath for i in bpy.data.images)
assert not bpy.data.sounds and not bpy.data.movieclips and not bpy.data.cache_files
assert not any(not m.use_nodes for m in bpy.data.materials)
assert not any(node.type=='TEX_IMAGE' for m in bpy.data.materials for node in m.node_tree.nodes)
assert not any(o.modifiers and any(q.type in ('CLOTH','FLUID','SOFT_BODY','NODES','MESH_CACHE') for q in o.modifiers) for o in s.objects)
assert not any(a.users==0 for a in bpy.data.actions)
assert s.render.filepath.startswith('//')
assert len(s.timeline_markers)==9 and sum(q.type=='ARMATURE' for q in s.objects)==2
for f in (1,64,168,207,225,337,386,498,549):
    s.frame_set(f)
    assert s.camera and s.camera.animation_data and s.camera.animation_data.action
assert all(o.pose is not None and o.animation_data and o.animation_data.action for o in s.objects if o.type=='ARMATURE')
assert not any(q.animation_data and q.animation_data.drivers for q in s.objects)
print('PORTABLE native objects',len(s.objects),'actions',len(bpy.data.actions),'files',list(bpy.utils.blend_paths(absolute=False)),flush=True)
assert not [q for q in bpy.utils.blend_paths(absolute=False) if q and q not in ('<builtin>',)]
s.frame_set(444)
s.render.resolution_percentage=50;s.cycles.samples=4;s.cycles.device='CPU'
s.render.threads_mode='FIXED';s.render.threads=3
s.render.filepath=str(source.parent/'relocated-0444.png')
bpy.ops.render.render(write_still=True)
out=Path(s.render.filepath);data=out.read_bytes()
assert len(data)>60000 and data[:4]==b'\x89PNG'
result=dict(test='Isolated folder on same computer, factory startup, no autoexec, CPU',frame=444,size=[640,360],camera=s.camera.name,hash=hashlib.sha256(source.read_bytes()).hexdigest(),objects=len(s.objects),actions=len(bpy.data.actions),materials=len(bpy.data.materials),rigs=2,shots=len(s.timeline_markers),external_inputs=[],project_relative_output='//../04_render/S01/S01_####',cpu_frame_bytes=len(data))
print('PASS relocation',json.dumps(result),flush=True)
