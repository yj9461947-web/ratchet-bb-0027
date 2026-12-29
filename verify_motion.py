"""Independent per-frame RATCHET checks. Run on the saved Blender project."""
from pathlib import Path
import bpy,sys,json,math
from mathutils import Vector
P=Path(bpy.data.filepath).resolve().parent.parent
sc=bpy.context.scene;ob=sc.objects
assert sc.render.fps==24 and sc.render.fps_base==1 and sc.frame_start==1 and sc.frame_end==648
assert tuple((sc.render.resolution_x,sc.render.resolution_y))==(1280,720)
assert sc.render.image_settings.color_depth=='16'
assert sc.unit_settings.system=='METRIC' and sc.unit_settings.scale_length==1.
assert not bpy.data.libraries and not bpy.data.texts
assert not [a for a in bpy.data.images if a.source=='FILE' and a.filepath]
assert all(t.filepath in ('<builtin>','') for t in bpy.data.fonts)
marks=sorted((m.frame,m.camera.name) for m in sc.timeline_markers)
assert [s[0] for s in marks]==[1,64,168,207,225,337,386,498,549]
rigs=[ob[n+' | performer'] for n in ['Joi','Kit']]
assert all(len(o.pose.bones)==15 for o in rigs)
assert all(o.animation_data.action for o in rigs)
soles=[q for q in ob if q.type=='MESH' and (' | Sole' in q.name or ' | Heel' in q.name and 'magnet' not in q.name)]
hands=[q for q in ob if q.type=='MESH' and ' | Palm' in q.name]
assert len(soles)==8 and len(hands)==4
def corners(q):return [q.matrix_world @ Vector(x) for x in q.bound_box]
prior={};previous={};slide=0.;angles={};boot=20.;arm=0.;recs=[];stations={}
def checkframe(f,exceptions=(),slip=()):
    global boot,arm,slide
    sc.frame_set(f)
    assert sc.camera.name==next(cam for st,cam in reversed(marks) if f>=st)
    for rig in rigs:
        grounded=0
        for b in rig.pose.bones:
            name=rig.name+' / '+b.name
            q=b.matrix.to_quaternion()
            if name in previous:
                diff=2*math.degrees(math.acos(min(1,abs(q.dot(previous[name])))))
                if diff>angles.get(name,[0])[0]:angles[name]=(diff,f)
            previous[name]=q.copy()
        for suff in ['.L','.R']:
            key=rig['Character']+suff
            pose=lambda bn:rig.matrix_world @ rig.pose.bones[bn+suff].head
            palm=pose('Grip')
            heel=pose('Boot');boot=min(boot,heel.z-.098)
            arm=max(arm,(pose('Upper')-palm).length)
            if abs(heel.z-.098)<.00001:
                grounded+=1
                if key in prior and key not in slip:slide=max(slide,(prior[key]-heel).length)
                prior[key]=heel
            elif key in prior:del prior[key]
        if rig['Character'] not in exceptions:assert grounded>=1,(f,rig.name)
def report(data):
    jump=max(angles.items(),key=lambda x:x[1][0])
    print('METRICS',jump,slide,boot,arm,flush=True)
    assert jump[1][0]<26 and slide<.001 and boot>-.00002 and arm<.698
    n=sc.frame_end
    info=dict(frames=n,fps=24,seconds=n/24,rigs=2,bones_per_rig=15,objects=len(ob),actions=len(bpy.data.actions),shots=marks,
        min_boot_z_m=boot,max_support_shift_m=slide,max_bone_turn=jump,max_shoulder_to_grip_m=arm,samples=recs,**data)
    if '--save' in sys.argv:
        d=P/'08_preview';d.mkdir(exist_ok=True)
        (d/'motion_checks.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf8')
    print('PASS',len(ob),len(bpy.data.actions),flush=True)
from bpy_extras.object_utils import world_to_camera_view
tool=ob['Tool | flight controller']
top=ob['Drive | centre'];base=ob['Mass | base']
assert top.parent==tool and base.parent==tool and len(tool.children)>25
socket=ob['Drive | hex socket']
assert socket.parent==tool and len(socket.data.vertices)==288
assert len([q for q in ob if q.name.startswith('Tool | flight controller')])==1
joint=[ob['Sail | joint '+str(s)] for s in (-1,1)]
assert len([o for o in ob if o.name.startswith('Relay | lock ')])==3
fingers=[o for o in ob if 'Finger segment' in o.name and o.data.animation_data and o.data.animation_data.action]
assert len(fingers)==8
times=[(97,137,-1,1),(260,304,1,-1),(420,468,-1,2)]
samples=[];centres={};zones=[];cursor=[];orientation=[];outside=[];los=[];failed=[];error=[];rot=[];dropped=[];other=[];minp=5;safe=(9.,-1,0.);bounds=[]
for f in range(1,649):
    checkframe(f)
    p=tool.matrix_world.translation
    h=top.matrix_world.translation-p
    aim=math.atan2(h.x,h.z)
    centres[f]=p.copy();orientation.append(aim)
    # A conservative set of points enclosing the drive, stem and counterweight.
    for z,r in [(.294,.018),(.211,.082),(.13,.072),(0.,.039),(-.204,.049),(-.274,.047)]:
        for x in (-r,r):
            for y in (-.047,.047):
                v=world_to_camera_view(sc,sc.camera,tool.matrix_world @ Vector((x,y,z)))
                padding=min(v.x,v.y,1-v.x,1-v.y)
                safe=min(safe,(padding,f,z))
                if padding<.01 or v.z<=0:bounds.append((f,z,round(padding,4)))
    flight=next((v for v in times if v[0]<=f<=v[1]),None)
    for j,(_,b,_,_) in enumerate(times):
        lit=ob['Relay | lock '+str(j+1)].scale.x>.98
        assert lit==(f>=b),(j,f,lit)
    actual=[]
    for j,rig in enumerate(rigs):
        side=('.R','.L')[j]
        c=rig.matrix_world @ rig.pose.bones['Grip'+side].head
        actual.append((c-p).length)
        o=rig.matrix_world @ rig.pose.bones['Grip'+('.L' if not j else '.R')].head
        other.append((o-p).length)
    carrier=0 if f<=97 or 304<=f<=420 else 1 if 137<=f<=260 or f>=468 else -1
    if not zones or zones[-1][1]!=carrier:zones.append((f,carrier))
    if carrier>=0:samples.append(actual[carrier])
    else:dropped.append(min(actual))
    if flight:
        a,b,s,n=flight
        dt=(f-a)/24;dur=(b-a)/24
        target=Vector((s*1.37*(1-2*dt/dur),-.246,1.31+.84*dt*(dur-dt)))
        error.append((target-p).length)
        theta=2*math.pi*n*dt/dur
        rot.append(abs(math.atan2(math.sin(theta-aim),math.cos(theta-aim))))
        for label,o in [('grip',tool),('head',top),('counterweight',base)]:
            loc=o.matrix_world.translation
            v=world_to_camera_view(sc,sc.camera,loc)
            if not (0<v.x<1 and 0<v.y<1 and v.z>0):outside.append([f,label])
            minp=min(minp,v.x,v.y,1-v.x,1-v.y)
        assert sc.camera.name.startswith(('S02' if a==97 else 'S05' if a==260 else 'S07')+' / ')
        # Ray aims at the metal housing, not the open hole at its centre.
        src=sc.camera.matrix_world.translation
        graph=bpy.context.evaluated_depsgraph_get()
        visible=0
        for dx,dz in ((.068,0),(-.068,0),(0,.068),(0,-.068)):
            goal=tool.matrix_world @ Vector((dx,0,.211+dz))
            hit,_,_,_,o,_=sc.ray_cast(graph,src,(goal-src).normalized(),distance=20.)
            if hit and o.parent==tool:visible+=1
        los.append(visible)
        if visible==0:failed.append(f)
    if f in (1,64,96,97,98,117,136,137,138,167,191,214,259,260,261,282,303,304,305,318,367,419,420,421,444,467,468,469,537,622,648):
        recs.append(dict(frame=f,centre_xyz_m=tuple(p),operator_distances=actual,camera=sc.camera.name))
assert all(abs(v.rotation_euler.z)<.0001 for v in joint)
passes=[]
for a,b,s,n in times:
    total=0.;acceleration=[]
    for f in range(a+1,b+1):
        theta=orientation[f-1]-orientation[f-2]
        total+=math.atan2(math.sin(theta),math.cos(theta))
        if f<b:acceleration.append(24**2*(centres[f-1].z+centres[f+1].z-2*centres[f].z))
    passes.append(dict(frames=[a,b],seconds=(b-a)/24,from_x_m=centres[a].x,to_x_m=centres[b].x,turns=total/(2*math.pi),apex_frame=(a+b)//2,apex_z_m=centres[(a+b)//2].z,average_acceleration=sum(acceleration)/len(acceleration)))
    assert abs(total/(2*math.pi)-n)<.0001 and max(abs(v+1.68) for v in acceleration)<.002
print('TOSS',zones,len(samples),max(samples),len(dropped),min(dropped),min(other),max(error),max(rot),flush=True)
print('PROJECTION',len(error),len(outside),outside[:7],minp,'SIGHT',sum(los),failed[:10],flush=True)
print('ROT',max(angles.items(),key=lambda x:x[1][0]),flush=True)
for q in passes:print('ARC',q,flush=True)
assert max(error)<.00002 and max(rot)<.0001 and len(samples)==519 and max(samples)<.00002
assert len(dropped)==129 and min(dropped)>.02 and min(other)>.18
print('FULL BODY',safe,len(bounds),bounds[:4],bounds[-4:],flush=True)
assert not outside and not failed and not bounds
report(dict(materials=len(bpy.data.materials),contacts=len(samples),max_grasp_error_m=max(samples),unsupported=len(dropped),
    min_airborne_distance_m=min(dropped),min_distance_to_other_wrist_m=min(other),carrier_changes=zones,
    max_orientation_error_rad=max(rot),max_flight_error_m=max(error),passes=passes,
    projection_frames=len(error),locators_tested=len(error)*3,outside=outside,frame_clearance_fraction=minp,
    envelope_projections=648*24,smallest_margin=safe,mesh_rays=4*len(los),tool_first_hits=sum(los),head_obscured_all_four=failed,animated_finger_paths=len(fingers)))
