"""RATCHET / three passes at low gravity / Blender 4.5 LTS."""
import bpy, bmesh, math,sys, json
from pathlib import Path
from mathutils import Vector,Matrix
from math import pi,cos,sin,radians as R
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P))
from pathsolve import actor,contact,motion,flights,tr,rx,ry,rz,ease,bell,blend,COUNT,FPS,DURATION
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.length_unit='METERS'
C={}; M={}; anchors=[];skin=[]
for i,part in enumerate(('01 Joi | body','02 Joi | costume','03 Joi | face','04 Kit | body','05 Kit | costume','06 Kit | face','07 Ratchet','08 Cabins','09 Gravity bay','10 Beyond','11 Relay board','12 Lighting','13 Cameras','14 Markers')):
    C[i]=bpy.data.collections.new(f'{i:02d} | {part}')
    sc.collection.children.link(C[i])
def collect(o,g):
    for c in list(o.users_collection):c.objects.unlink(o)
    C[g].objects.link(o)
def rgb(h):
    def conv(x):
        a=int(x,16)/255
        return a/12.92 if a<.04045 else ((a+.055)/1.055)**2.4
    return tuple(conv(h[i:i+2]) for i in (0,2,4))+(1.,)
def material(tag,col,rough=.37,met=.15,coat=.25,glow=0,texture=None):
    m=bpy.data.materials.new(tag);M[tag]=m
    if m.node_tree is None:m.use_nodes=True
    m.diffuse_color=rgb(col);m.metallic=met;m.roughness=rough
    nt=m.node_tree;b=nt.nodes.get('Principled BSDF')
    for k,v in [('Base Color',rgb(col)),('Metallic',met),('Roughness',rough),('Coat Weight',coat),('Coat Roughness',.16),('Emission Color',rgb(col)),('Emission Strength',glow)]:b.inputs[k].default_value=v
    if texture:
        scale,depth,tint=texture
        def node(kind,x,y,name):
            obj=nt.nodes.new('ShaderNode'+kind);obj.location=(x,y);obj.label=name;return obj
        uv=node('TexCoord',-1040,180,'Physical space')
        n=node('TexNoise',-830,180,'Foundry enamel' if met>.1 else 'Surface variation');n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=2.4
        cr=node('ValToRGB',-570,235,'Pigment and wear');cr.color_ramp.elements[0].color=rgb(tint);cr.color_ramp.elements[0].position=.23;cr.color_ramp.elements[1].color=rgb(col);cr.color_ramp.elements[1].position=.79
        relief=node('Bump',-286,-181,'Surface texture');relief.inputs['Strength'].default_value=.19;relief.inputs['Distance'].default_value=depth
        nt.links.new(uv.outputs['Object'],n.inputs['Vector']);nt.links.new(n.outputs['Fac'],cr.inputs['Fac'])
        nt.links.new(cr.outputs['Color'],b.inputs['Base Color']);nt.links.new(n.outputs['Fac'],relief.inputs['Height']);nt.links.new(relief.outputs['Normal'],b.inputs['Normal'])
    return m
def add(name,group,bone,geo=None,where=(0,0,0),mat=None,deform=False):
    o=bpy.data.objects.new(name,geo);C[group].objects.link(o);o.location=where
    if mat:geo.materials.append(M[mat])
    if bone is not None:
        (skin if deform else anchors).append((o,bone));o['joint']=bone
    return o
def geo(name,group,bone,origin,v,f,mat,edge=.003,seg=3,polish=False,deform=False):
    data=bpy.data.meshes.new(name+' | cage')
    data.from_pydata(v,[],f);data.update()
    bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);bm.to_mesh(data);bm.free();data.update()
    for p in data.polygons:p.use_smooth=polish
    obj=add(name,group,bone,data,origin,mat,deform)
    if edge:
        b=obj.modifiers.new('01 | radiused casting','BEVEL');b.width=edge;b.segments=seg;b.limit_method='ANGLE';b.angle_limit=.46;b.harden_normals=True
        w=obj.modifiers.new('02 | highlight normals','WEIGHTED_NORMAL');w.keep_sharp=True;w.weight=52
    return obj
def sweep(name,group,bone,p,rings,mat,edge=.003,smooth=False,deform=False):
    n=len(rings[0]);assert all(len(q)==n for q in rings)
    verts=[tuple(x) for ring in rings for x in ring];fs=[list(reversed(range(n)))]
    for j in range(len(rings)-1):
        for k in range(n):
            a=j*n+k;b=j*n+(k+1)%n;fs.append((a,b,b+n,a+n))
    fs.append(list(range(len(verts)-n,len(verts))))
    return geo(name,group,bone,p,verts,fs,mat,edge,polish=smooth,deform=deform)
def polyrect(w,d,c):
    a=w/2;b=d/2;c=min(c,a*.82,b*.82)
    if c<=0:return [(-a,-b),(a,-b),(a,b),(-a,b)]
    return [(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]
def armour(name,g,bone,p,profiles,mat,edge=.005):
    rings=[]
    for row in profiles:
        z,w,d,c,*dt=row;dx,dy=(dt+[0,0])[:2]
        rings.append([(x+dx,y+dy,z) for x,y in polyrect(w,d,c)])
    return sweep(name,g,bone,p,rings,mat,edge)
def block(name,g,bone,p,size,mat,b=.003,angle=None,cham=0):
    w,d,h=size
    o=armour(name,g,bone,p,[(-h/2,w,d,cham),(h/2,w,d,cham)],mat,b)
    if angle is not None:o.rotation_euler=tuple(R(q) for q in angle)
    return o
def face(name,g,bone,p,profile,depth,mat,b=.003,heading=0,pitch=0):
    rings=[[(x,y,z) for x,z in profile] for y in (-depth/2,depth/2)]
    o=sweep(name,g,bone,p,rings,mat,b)
    o.rotation_euler=(R(pitch),0,R(heading));return o
def turn(name,g,bone,p,rh,mat,edge=.001,axis='Z',n=32,deform=False):
    rings=[]
    for rad,z in rh:
        ring=[]
        for i in range(n):
            x,y=rad*cos(2*pi*i/n),rad*sin(2*pi*i/n)
            ring.append((x,y,z) if axis=='Z' else ((z,x,y) if axis=='X' else (x,z,-y)))
        rings.append(ring)
    o=sweep(name,g,bone,p,rings,mat,edge,True,deform)
    for poly in o.data.polygons:
        if len(poly.vertices)>4:poly.use_smooth=False
    return o
def can(name,g,bone,p,r,h,mat,b=.002,axis='Z',n=32):
    return turn(name,g,bone,p,[(r,-h/2),(r,h/2)],mat,b,axis,n)
def orb(name,g,bone,p,r,mat,sub=0):
    bm=bmesh.new();bmesh.ops.create_uvsphere(bm,u_segments=24,v_segments=12,radius=1)
    for v in bm.verts:v.co.x*=r[0];v.co.y*=r[1];v.co.z*=r[2]
    d=bpy.data.meshes.new(name+' | latitudes');bm.to_mesh(d);bm.free()
    for f in d.polygons:f.use_smooth=True
    o=add(name,g,bone,d,p,mat)
    if sub:s=o.modifiers.new('01 | soft lining','SUBSURF');s.levels=s.render_levels=sub
    return o
def hose(name,g,bone,points,radius,mat,cyclic=False):
    d=bpy.data.curves.new(name+' | path','CURVE');d.dimensions='3D';d.resolution_u=10;d.bevel_depth=radius;d.bevel_resolution=3;d.use_fill_caps=True
    s=d.splines.new('BEZIER');s.bezier_points.add(len(points)-1)
    for bp,p in zip(s.bezier_points,points):bp.co=Vector(p)-Vector(points[0]);bp.handle_left_type=bp.handle_right_type='AUTO'
    s.use_cyclic_u=cyclic;return add(name,g,bone,d,points[0],mat)

def box(n,g,p,size,m,b=.009,cham=0,ang=None):return block(n,g,None,p,size,m,b,ang,cham)
def wheel(n,g,p,r,h,m,b=.003,a='Z',k=40):return can(n,g,None,p,r,h,m,b,a,k)
def cut(n,g,p,prof,m,b=.005,a='Z',k=48):return turn(n,g,None,p,prof,m,b,a,k)
def path(n,g,pts,r,m):return hose(n,g,None,pts,r,m)
def label(n,grp,word,p,h,m,angle=(90,0,0),anchor='CENTER',depth=.0015):
    data=bpy.data.curves.new(n,'FONT');data.body=word;data.size=h;data.extrude=depth
    data.bevel_depth=.00028;data.bevel_resolution=1;data.align_x=anchor;data.align_y='CENTER'
    data.space_character=1.1
    obj=add(n,grp,None,data,p,m);obj.rotation_euler=tuple(R(k) for k in angle);return obj
def repeat(obj,n,delta):
    a=obj.modifiers.new('Spaced hardware','ARRAY');a.use_relative_offset=False
    a.use_constant_offset=True;a.constant_offset_displace=delta;a.count=n
    return obj


def ring(n,g,p,r,w,m,axis='Z'):
    fr,nt=48,8
    v=[];f=[]
    for a in range(fr):
        t=2*pi*a/fr
        for k in range(nt):
            q=2*pi*k/nt
            x=(r+w*cos(q))*cos(t);y=(r+w*cos(q))*sin(t);z=w*sin(q)
            v.append((x,y,z) if axis=='Z' else ((z,x,y) if axis=='X' else (x,z,-y)))
            b=(a+1)%fr;l=(k+1)%nt
            f.append([a*nt+k,b*nt+k,b*nt+l,a*nt+l])
    return geo(n,g,None,p,v,f,m,0,polish=True)

def palette():
    for name,c,r,met,co,lit in [
        ('Honey','c57550',.52,0,.047,0),('Rose','f3b58d',.51,0,.03,0),('Blush','b14e3f',.63,0,.015,0),
        ('Beard','271e25',.57,.02,.11,0),('Bun','532832',.45,.03,.12,0),('Lash','211929',.32,.09,.27,0),
        ('Jade','12534e',.43,.045,.14,0),('Ink','1c2938',.51,.03,.065,0),('Saffron','fbc955',.45,.03,.15,0),
        ('Vermilion','af243a',.46,.036,.095,0),('Wine','571c37',.48,.04,.076,0),('Cream','ffcf76',.54,0,.09,0),
        ('Porcelain','fff1d9',.34,.03,.27,.031),
        ('Painted pine','254c57',.43,.1,.19,0),('Plywood','a85635',.57,.01,.07,0),('Oak','955536',.51,.01,.1,0),
        ('Oak light','ad7046',.48,.007,.15,0),('Oak dark','8a492d',.51,.01,.13,0),('Stage','223549',.58,.03,.055,0),
        ('Velour','692339',.72,0,.031,0),('Red','98283b',.61,.012,.08,0),('Blue','184754',.67,.014,.057,0),
        ('Blue dark','142b40',.76,0,.011,0),('Brass','de9949',.29,.74,.27,0),('Gold','f4b956',.31,.65,.22,0),
        ('Bulb','ffb358',.33,.02,.11,4.8),('Glint','ffe4ba',.27,.026,.15,2),('Pool','365a60',.46,.21,.08,0)]:
        material(name,c,r,met,co,lit)

    for n,c,r,me,g in [
        ('Titanium','96acbb',.211,.796,0),('Rocket','f65d34',.345,.191,.012),
        ('Deep sea','213851',.42,.183,0),('Plasma','12bbc6',.316,.318,.044),
        ('Suit','e5e8da',.357,.121,0),('Silver','dae8fc',.214,.81,.02),
        ('Cobalt','186198',.27,.31,.02),('Rubber','1b2731',.553,.046,0),
        ('Safety','ffbd19',.341,.452,.182),('Sleeve','283952',.342,.51,.031),
        ('Polar','b2effb',.296,.153,3.55),('Go','62ffe3',.368,.156,3.1),
        ('Alarm','ff7338',.253,.06,2.49),('Fog','87b4e1',.32,.151,.747),
        ('Space','050a20',.737,.06,.049),('Faint','3a4660',.526,.088,.125),
        ('Ocean','1c679b',.566,.07,.294),('Atmosphere','76ffff',.327,.135,2.496),
        ('Cell','223967',.251,.627,.28),('Dock','435875',.394,.28,.029),
        ('Station','acbdc4',.304,.225,.03),('Fuse','253444',.212,.397,.021)]:
        material(n,c,r,me,.36,g)
    material('Gas giant','daa576',.67,.012,.003,.25,(1.32,.005,'ad5632'))
    material('Utility deck','36526a',.49,.467,.218,0,(5.346,.0017,'28354a'))
def lath(n,g,p,profiles,m,aspect=1):
    a=cut(n,g,p,profiles,m,0,'Z',28)
    a.scale.y=aspect
    for v in a.data.polygons:
        v.use_smooth=len(v.vertices)<=4
    return a
def link(obj,root):
    obj.parent=root
    return obj
def tie(mesh,rig,bname):
    mesh.parent=rig;mesh.parent_type='BONE';mesh.parent_bone=bname
    mesh.matrix_parent_inverse=tr((0,-rig.data.bones[bname].length,0))@rx(-pi/2)
    return mesh
def soft(n,g,p,r,m):
    return orb(n,g,None,p,r,m)
def star(n,g,p,r,depth,material,ang=0):
    pts=[]
    for k in range(10):
        a=pi/2+k*pi/5;h=r*(.48 if k%2 else 1)
        pts.append((h*cos(a),h*sin(a)))
    return face(n,g,None,p,pts,depth,material,.001,ang)
def edge(n,g,p,q,r,m):
    a=Vector(p);b=Vector(q)
    o=wheel(n,g,(a+b)*.5,r,(b-a).length,m,min(.0018,.17*r),'Z',14)
    o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler()
    return o
def skeleton(person):
    name='Joi' if person<0 else 'Kit'
    group=0 if person<0 else 3
    rest,_=actor(0,person)
    arm=bpy.data.armatures.new(name+' | body frame')
    rig=add(name+' | performer',group,None,arm)
    rig['Character']=name
    rig.show_in_front=True;arm.display_type='OCTAHEDRAL'
    bpy.context.view_layer.objects.active=rig;rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for k,(parent,w,L) in rest.items():
        q=arm.edit_bones.new(k)
        mat=w@rx(pi/2)
        q.head=mat.translation;q.tail=q.head+mat.col[1].xyz*L
        q.align_roll(mat.col[2].xyz)
        if parent:q.parent=arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT');rig.select_set(False)
    bpy.context.view_layer.update()
    for k in rest:
        q=rig.pose.bones[k];q.rotation_mode='QUATERNION'
    return rig


def costume(rig,person):
    A=person<0;g=0 if A else 3
    prefix='Joi | ' if A else 'Kit | '
    skin='Rose' if A else 'Honey';suit='Rocket' if A else 'Suit';trim='Deep sea' if A else 'Cobalt';accent='Suit' if A else 'Plasma'
    def place(b,obj):
        obj.name=prefix+obj.name
        return tie(obj,rig,b)
    def bulb(b,n,p,r,m):return place(b,soft(n,g,p,r,m))
    def lat(b,n,p,s,m,f=1):return place(b,lath(n,g,p,s,m,f))
    def hoop(b,n,p,r,w,m,f=1):
        o=place(b,ring(n,g,p,r,w,m));o.scale.y=f;return o
    def curve(b,n,pts,r,m):return place(b,path(n,g,pts,r,m))
    def ell(b,n,p,size,m,ang=(0,0,0)):
        o=bulb(b,n,p,size,m);o.rotation_euler=tuple(R(a) for a in ang);return o
    # The costume is built as overlapping articulated fabric shells on the editable bones.
    bulb('Pelvis','Tights',(0,0,.008),(.173,.116,.128),trim)
    lat('Torso','Pressurised suit',(0,0,0),[(.131,-.033),(.168,.018),(.129,.148),(.145,.253),(.189,.361),(.192,.407),(.18,.453),(.111,.483),(.066,.495)],suit,.656)
    bulb('Torso','Neck',(0,.002,.511),(.071,.068,.094),skin)
    lat('Torso','Sash',(0,0,0),[(.158,.029),(.163,.041),(.146,.113),(.145,.123)],trim,.714)
    hoop('Torso','Sash binding',(0,0,.044),.162,.008,accent,.727)
    hoop('Torso','Upper binding',(0,0,.116),.145,.006,accent,.724)
    place('Torso',box('Buckle',g,(0,-.121,.087),(.099,.042,.046),'Titanium',.006,.006))
    for side,s in [('.L',1),('.R',-1)]:
        thigh='Thigh'+side;shin='Shin'+side;shoe='Boot'+side
        upper='Upper'+side;lower='Lower'+side;hand='Grip'+side
        # Continuous silhouette from the hip to the shoe.
        lat(thigh,'Trouser leg',(0,0,0),[(.071,-.045),(.087,-.014),(.095,.066),(.086,.198),(.065,.351),(.061,.456)],trim,1.074)
        bulb(thigh,'Knee',(0,0,.467),(.062,.066,.064),trim)
        lat(shin,'Gaiter',(0,0,0),[(.057,-.012),(.055,.032),(.065,.139),(.057,.213),(.042,.326),(.036,.444)],suit,.994)
        for k in range(3):
            z=.068+.052*k
            lat(shin,'Gaiter mark',(0,0,0),[(.065,z),(.066,z+.021)],accent,1.02)
        lat(shin,'Spat',(0,0,0),[(.045,.31),(.043,.328),(.047,.45)],'Rubber',1.029)
        hoop(shin,'Spat piping',(0,0,.314),.045,.005,'Gold')
        bulb(shoe,'Foot',(0,-.041,-.016),(.075,.121,.069),'Rubber')
        bulb(shoe,'Toe cap',(0,-.122,-.048),(.081,.101,.047),suit)
        lat(shoe,'Ankle',(0,0,0),[(.066,-.041),(.061,.021),(.053,.058)],'Rubber',1.13)
        place(shoe,box('Heel',g,(0,.022,-.086),(.135,.112,.024),'Fuse',.009,.03))
        place(shoe,box('Sole',g,(0,-.098,-.086),(.154,.236,.024),'Fuse',.011,.054))
        for k in range(3):
            curve(shoe,'Lacing',[(-.043,-.084-k*.018,.018-.012*k),(0,-.092-k*.018,.027-.011*k),(.043,-.084-k*.018,.018-.012*k)],.0035,'Cream')
        lat(upper,'Sleeve',(0,0,0),[(.058,-.029),(.081,.01),(.084,.058),(.057,.154),(.051,.274),(.052,.333)],suit,1.05)
        bulb(upper,'Shoulder',(0,0,0),(.086,.088,.083),suit)
        lat(upper,'Epaulette',(0,0,0),[(.088,.022),(.091,.059),(.083,.082)],accent,1.038)
        for j in range(3):
            hoop(upper,'Unit trim',(0,0,.095+.017*j),.077-.0052*j,.005,trim)
        bulb(upper,'Elbow',(0,0,.333),(.055,.053,.05),trim)
        lat(lower,'Forearm',(0,0,0),[(.046,-.002),(.056,.057),(.048,.133),(.038,.235),(.034,.311)],suit,1.023)
        lat(lower,'Leather cuff',(0,0,0),[(.042,.196),(.049,.208),(.047,.278),(.043,.3)],trim,1.08)
        for off in [.205,.274]:hoop(lower,'Cuff trim',(0,0,off),.048,.0045,'Gold',1.08)
        glove='Suit' if A else 'Deep sea'
        bulb(lower,'Cuff',(0,0,.309),(.052,.051,.064),glove)
        bulb(hand,'Palm',(0,.046,-.006),(.067,.024,.053),glove)
        place(hand,box('Regulator',g,(0,.064,-.008),(.084,.024,.066),trim,.007,.012))
        ell(hand,'Thumb',(-s*.054,.017,-.027),(.023,.041,.022),glove,(29,0,0))
        for j in range(4):
            x=(j-1.5)*.026
            closed=[(x,.044,.017),(x,.015,.037),(x,-.021,.029),(x,-.037,-.003),(x,-.025,-.029)]
            openhand=[(x,.044,.017),(x,.015,.037),(x,-.018,.042),(x,-.051,.045),(x,-.074,.041)]
            obj=curve(hand,'Finger segment',closed,.0135,glove)
            if person==s:
                for f in [1,97,99,130,137,260,262,297,304,420,422,461,468,624]:
                    held=contact((f-1)/24)==person
                    grasp=1 if held else 0
                    for k,pt in enumerate(obj.data.splines[0].bezier_points):
                        pt.co=Vector(openhand[k]).lerp(Vector(closed[k]),grasp)-Vector(closed[0])
                        pt.keyframe_insert(data_path='co',frame=f)
        for at in [.095,.182,.259]:
            hoop(thigh,'Patch',(0,0,at),.094-.045*at,.005,'Titanium')
        place(shin,box('Shin plate',g,(0,-.061,.157),(.111,.051,.166),trim,.011,.016))
        place(shin,box('Locator',g,(0,-.087,.151),(.074,.012,.021),'Polar',.002))
        place(shoe,box('Heel magnet',g,(0,.024,-.074),(.127,.131,.044),'Titanium',.011,.018))
        place('Pelvis',box('Belt cartridge',g,(s*.169,.014,.045),(.068,.083,.112),trim,.01,.018))
    g+=1
    def kit(b,n,p,size,mat,width=.008):
        return place(b,box(n,g,p,size,mat,width,.017))
    kit('Torso','Power pack',(0,.145,.289),(.287,.154,.39),trim,.024)
    kit('Torso','Power cap',(0,.201,.298),(.24,.103,.317),suit)
    kit('Torso','Chest module',(0,-.117,.319),(.194,.062,.131),'Fuse')
    kit('Torso','Telemetry',(-.023,-.156,.339),(.104,.022,.048),'Plasma',.006)
    for i in range(3):bulb('Torso','Status lamp',(-.057+.053*i,-.16,.291),(.011,.008,.011),'Alarm' if i==2 else 'Polar')
    for s in [-1,1]:
        lat('Torso','Filter',(s*.153,.177,0),[(.041,.09),(.052,.121),(.053,.431),(.036,.481)],'Titanium')
        curve('Torso','Line',[(s*.164,.145,.375),(s*.179,.058,.482),(s*.149,-.083,.462),(s*.086,-.14,.36)],.016,accent)
        for j in (0,1):
            kit('Torso','Vent',(s*.091,.255,.167+.021*j),(.043,.025,.01),'Rubber',.002)
    b='Torso'
    lat(b,'Collar seal',(0,0,0),[(.121,.46),(.145,.47),(.149,.495),(.121,.532)],'Rubber')
    hoop(b,'Seal lock',(0,0,.499),.136,.012,'Titanium')
    g+=1;b='Head';hair='Bun' if A else 'Beard'
    bulb(b,'Head',(0,-.008,.129),(.142,.133,.161),skin)
    bulb(b,'Chin',(0,-.041,.086),(.117,.107,.111),skin)
    bulb(b,'Helmet shell',(0,.048,.161),(.171,.161,.192),suit)
    bulb(b,'Helmet crown',(0,.002,.271),(.168,.167,.099),suit)
    bulb(b,'Face seal',(0,-.016,.235),(.152,.136,.045),'Rubber')
    kit(b,'Visor trim',(0,-.121,.247),(.26,.109,.043),accent)
    for s in [-1,1]:
        place(b,wheel('Aural seal',g,(s*.161,.003,.137),.085,.046,trim,.005,'X'))
        place(b,wheel('Aural hinge',g,(s*.19,.003,.137),.061,.019,'Titanium',.004,'X'))
        place(b,wheel('Aural cap',g,(s*.203,.003,.137),.043,.014,accent,.003,'X'))
        ell(b,'Cheek',(s*.083,-.117,.087),(.029,.008,.018),'Blush',(0,0,31*s))
        for n,pos,dim,mat in [('Eye',(s*.052,-.131,.143),(.032,.015,.037),'Porcelain'),('Iris',(s*.05,-.145,.143),(.018,.008,.024),'Lash'),('Light',(s*.05-.006,-.152,.153),(.005,.002,.006),'Glint')]:
            eye=bulb(b,n,pos,dim,mat);eye['blink']=True
        curve(b,'Brow',[(s*.021,-.14,.18),(s*.054,-.134,.194),(s*.081,-.118,.19)],.006,hair)
    bulb(b,'Nose',(0,-.15,.102),(.028,.029,.023),skin)
    curve(b,'Mouth',[(-.03,-.143,.056),(0,-.15,.048),(.031,-.143,.056)],.0047,'Wine')
    kit(b,'Lamp base',(0,-.129,.292),(.133,.077,.063),trim)
    kit(b,'Lamp',(0,-.17,.292),(.089,.014,.032),'Polar',.003)
    curve(b,'Headset',[(person*.188,.018,.162),(person*.186,-.104,.086),(person*.109,-.148,.063)],.007,'Fuse')
    bulb(b,'Microphone',(person*.099,-.146,.063),(.033,.016,.02),'Rubber')
    if A:
        curve(b,'Signal line',[(-.107,.113,.248),(-.135,.121,.352),(-.135,.124,.442)],.007,'Rubber')
        bulb(b,'Signal dot',(-.135,.124,.442),(.016,.016,.019),'Alarm')
    else:
        for s in [-1,1]:
            curve(b,'Brow rim',[(s*.052,-.146,.196),(s*.074,-.127,.189),(s*.095,-.112,.18)],.008,hair)
def key(obj,props,f):
    for path in props:obj.keyframe_insert(data_path=path,frame=f)
def perform(rig,person):
    rest={b.name:b.matrix_local.copy() for b in rig.data.bones}
    previous={}
    eyes=[o for o in sc.objects if o.parent==rig and o.get('blink')]
    baseline={o.name:o.location.z for o in eyes}
    for f in range(1,COUNT+1):
        t=(f-1)/FPS
        solved,_=actor(t,person)
        w={n:W@rx(pi/2) for n,(parent,W,L) in solved.items()}
        for n,(parent,_,_) in solved.items():
            pb=rig.pose.bones[n]
            local=rest[n].inverted()@w[n] if not parent else rest[n].inverted()@rest[parent]@w[parent].inverted()@w[n]
            rot=local.to_quaternion().normalized()
            if n in previous and rot.dot(previous[n])<0:rot.negate()
            previous[n]=rot.copy();pb.rotation_quaternion=rot
            if not parent:
                pb.location=local.translation;key(pb,('location',),f)
            else:
                # Parent offsets are predetermined by link lengths.
                assert local.translation.length<.000015,(f,n,local.translation)
            key(pb,('rotation_quaternion',),f)
        if f==1 or f==COUNT or any(abs(f-k-person*2)<=4 for k in (28,68,149,183,224,316,378,409,481,546,609)):
            amp=min([1]+[abs(f-k-person*2)/2.5 for k in (28,68,149,183,224,316,378,409,481,546,609)])
            scale=.092+.908*amp
            for o in eyes:
                o.scale.z=scale
                o.location.z=.143+(baseline[o.name]-.143)*scale
                key(o,('scale','location'),f)
    rig.animation_data.action.name=rig.name+' / throw, catch and inspect'
def lenspath(n,frame,last,ob,spec):
    if frame==1:sc.camera=ob
    marker=sc.timeline_markers.new(n,frame=frame);marker.camera=ob
    qlast=None
    for f in range(frame,last+1):
        t=(f-1)/FPS;u=(f-frame)/max(1,last-frame)
        pos,target,lens=spec(t,u)
        ob.location=pos
        q=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y')
        if qlast and q.dot(qlast)<0:q.negate()
        qlast=q.copy();ob.rotation_quaternion=q;ob.data.lens=lens
        key(ob,('location','rotation_quaternion'),f);key(ob.data,('lens',),f)

def ratchet():
    g=6;r=add('Tool | flight controller',g,None)
    r.empty_display_size=.07;r.rotation_mode='QUATERNION'
    def affix(o):
        o.parent=r;return o
    # An open six-sided drive visible from either side. No boolean or later modifier needed.
    def face_ring(name,p,outer,inside,depth,mat,hexagonal):
        coords=[];faces=[];n=72
        for plane in (-1,1):
            for which in (0,1):
                for i in range(n):
                    a=2*pi*i/n
                    h=inside/math.cos((a+pi/6)%(pi/3)-pi/6) if hexagonal else inside
                    radius=h if which else outer
                    coords.append((radius*math.cos(a),plane*depth*.5,radius*math.sin(a)))
        for j,k in [(0,2),(2,3),(3,1),(1,0)]:
            for i in range(n):
                q=(i+1)%n;faces.append([j*n+i,j*n+q,k*n+q,k*n+i])
        return affix(geo(name,g,None,p,coords,faces,mat,.0018))
    face_ring('Ratchet | housing',(0,0,.211),.081,.055,.057,'Safety',False)
    face_ring('Drive | hex socket',(0,0,.211),.055,.0335,.083,'Silver',True)
    for s in (-1,1):
        affix(ring('Drive | seal',g,(0,s*.031,.211),.061,.005,'Fuse','Y'))
        for j in range(8):
            a=j*pi/4
            affix(wheel('Drive | screw',g,(.069*cos(a),.029*s,.211+.069*sin(a)),.005,.006,'Titanium',.0009,'Y',8))
    affix(cut('Ratchet | stem',g,(0,0,0),[(.032,-.218),(.032,-.179),(.028,-.117),(.026,-.082),(.026,.069),(.029,.111),(.041,.153)],'Safety',.002,'Z',32))
    affix(wheel('Ratchet | soft grip',g,(0,0,0),.029,.136,'Rubber',.003))
    for z in [-.051,-.024,.003,.03,.057]:
        affix(wheel('Ratchet | inserts',g,(0,0,z),.030,.009,'Safety',.0011))
    for z in [-.173,.101]:
        affix(wheel('Ratchet | warning stripe',g,(0,0,z),.033,.022,'Rubber',.001))
    affix(wheel('Ratchet | activity',g,(0,0,-.138),.033,.019,'Go',.001))
    affix(cut('Counterweight',g,(0,0,-.207),[(.027,-.065),(.043,-.053),(.044,-.018),(.036,.026)],'Titanium',.002))
    affix(wheel('Warning ferrule',g,(0,0,-.221),.045,.021,'Rocket',.001))
    affix(wheel('Counterlock',g,(0,0,-.273),.027,.017,'Fuse',.002))
    for z in [-.262,.211,0]:
        name='Drive | centre' if z>0 else 'Mass | base' if z<0 else 'Tool | grip centre'
        a=affix(add(name,g,None,None,(0,0,z)))
        a.empty_display_size=.014
    prev=None
    for f in range(1,COUNT+1):
        H=motion((f-1)/FPS)
        q=H.to_quaternion()
        if prev and q.dot(prev)<0:q.negate()
        prev=q.copy();r.rotation_quaternion=q;r.location=H.translation
        key(r,('rotation_quaternion','location'),f)
    r['Timing']='Frames 97-137, 260-304 and 420-468. Single tool across three independent passes.'
    r['Gravity m/s2']=1.68
    return r
def bay():
    g=8
    box('Deck | foundation',g,(0,-1.521,-.192),(13.96,10.96,.285),'Utility deck',.034)
    box('Deck | overhead',g,(0,-1.188,4.533),(14.78,10.91,.184),'Dock',.033)
    for i in range(12):
        x=(i-5.5)*1.119
        repeat(box('Deck tile',g,(x,-6.07,-.0233),(1.097,1.031,.045),'Dock' if i%3==0 else 'Utility deck',.01,.071),10,(0,1.064,0))
        repeat(box('Service line',g,(x+.413,-6.02,.0007),(.016,.723,.003),'Titanium',.0008),10,(0,1.064,0))
        repeat(box('Strip | keeper',g,(x-.113,-5.745,.001),(.39,.069,.004),'Fuse',.001,.017),10,(0,1.064,0))
        for d in (-1,1):
            repeat(wheel('Keeper | bolt',g,(x-.113+d*.151,-5.741,.005),.02,.008,'Silver',.001),10,(0,1.064,0))
        box('Ceiling module',g,(x,-.482,4.389),(1.108,7.45,.121),'Station',.021,.042)
        if i%2==0:
            for off in [-.062,.062]:box('Ceiling lights',g,(x+off,.92,4.311),(.051,4.18,.036),'Polar',.013)
    for y in (-1.012,1.234):
        box('Deck | service cable channel',g,(0,y,.005),(8.367,.167,.01),'Fuse',.008)
        for d in (-1,1):box('Deck | rail',g,(0,y+d*.067,.016),(8.367,.021,.023),'Titanium',.005)
        repeat(box('Deck | caution',g,(-3.993,y,.018),(.065,.102,.008),'Safety',.001,.006,(0,0,-27)),58,(.14,0,0))
    for s in (-1,1):
        x=s*1.97
        ring('Station | magnet',g,(x,0,.003),.521,.006,'Polar')
        ring('Station | lock',g,(x,0,.003),.562,.006,'Safety' if s<0 else 'Plasma')
        for j in range(14):
            a=j*pi/7
            box('Foot pad | notch',g,(x+.635*cos(a),.635*sin(a),.003),(.095,.041,.005),'Station',.001,.004,(0,0,a*180/pi))
        label('Foot pad | call',g,'A  7' if s<0 else 'B  7',(x,-.819,.006),.22,'Station',(0,0,0))
        for j in range(7):
            y=2.662-j*1.256
            box('Hull | side bay',7,(s*5.351,y,2.221),(.352,1.23,4.429),'Station',.045,.082)
            box('Locker',7,(s*5.118,y,1.637),(.195,.977,2.576),'Dock',.043,.097)
            box('Locker door',7,(s*4.997,y,1.722),(.052,.831,2.218),'Sleeve',.025,.055)
            for h in (.636,2.784):
                box('Locker strip',7,(s*4.946,y,h),(.047,.609,.022),'Polar',.006,.008)
            for h in range(6):
                box('Grill',7,(s*4.925,y,.871+h*.071),(.054,.448,.033),'Fuse',.005,.006)
            wheel('Pipe | wall',7,(s*4.883,y+.578,2.171),.102,4.331,'Titanium')
            for z in (1.31,2.886,3.781):
                wheel('Pipe | ring',7,(s*4.883,y+.578,z),.122,.183,'Cobalt',.007)
            box('Bevel joint',7,(s*4.494,y,4.03),(.64,1.19,1.992),'Dock',.039,.076,(0,-s*51,0))
            box('Vent light',7,(s*4.174,y,3.749),(.149,.807,.129),'Polar',.015,.026,(0,-s*51,0))
    # Chamfered viewport with three structural layers.
    def bezel(name,w,h,r,sz,y,mat):
        outer=polyrect(w,h,r);inner=polyrect(w-2*sz,h-2*sz,r-.46*sz)
        for j in range(8):
            pts=[outer[j],outer[(j+1)%8],inner[(j+1)%8],inner[j]]
            face(name,7,None,(0,y,2.256),pts,.124,mat,.009)
    bezel('Window | skirt',8.42,4.061,.78,.228,2.883,'Station')
    bezel('Window | dark',8.01,3.65,.674,.187,2.774,'Sleeve')
    bezel('Window | nose',7.65,3.279,.568,.037,2.688,'Polar')
    box('Hull | threshold',7,(0,3.131,.276),(11.06,.613,.55),'Station',.058,.116)
    box('Hull | brow',7,(0,3.014,4.159),(11.96,.541,.714),'Station',.078,.074)
    for s in (-1,1):
        box('Hull | bulkhead',7,(s*4.685,3.153,2.267),(1.512,.608,4.457),'Dock',.043,.063)
        for i in range(6):
            box('Cabinet',7,(s*4.405,2.644,.639+i*.591),(.608,.432,.535),'Station',.036,.061)
            box('Cabinet latch',7,(s*4.405,2.419,.659+i*.591),(.219,.07,.078),'Fuse',.012,.019)
        for j in range(2):
            x=s*(2.798+.263*j)
            wheel('Pillar',7,(x,2.511,2.166),.077,4.351,'Titanium',.009)
            wheel('Pillar grip',7,(x,2.511,1.944),.087,.739,'Fuse',.007)
            for z in (.81,3.883):wheel('Locking bolt',7,(x,2.511,z),.109,.127,'Rocket',.01)
        x=s*3.291
        box('Service console',7,(x,.862,.516),(.853,.953,1.034),'Station',.069,.12)
        box('Console surround',7,(x,.801,.999),(.976,.863,.175),'Deep sea',.036,.082)
        box('Monitor',7,(x,.941,1.227),(.819,.346,.423),'Fuse',.038,.041,(-15,0,0))
        box('Monitor | data',7,(x,.757,1.27),(.671,.037,.283),'Cobalt',.014,.009,(-15,0,0))
        label('Data',7,'07A  /  PORT' if s<0 else '07B  /  STBD',(x,.723,1.302),.073,'Go',(75,0,0))
        for j in range(5):
            box('Console | key',7,(x+(j-2)*.127,.57,1.107),(.105,.163,.066),'Plasma' if j%2 else 'Silver',.011,.021)
        for j in range(4):
            box('Console | slit',7,(x,.376,.666-.094*j),(.403,.035,.057),'Rubber',.008,.019)
        path('Handle',7,[(x-.35,.351,.334),(x-.28,.301,.334),(x+.28,.301,.334),(x+.35,.351,.334)],.027,'Titanium')
    # Low-mounted lights count successful catches.
    box('Relay | housing',10,(0,2.306,.37),(3.857,.461,.64),'Sleeve',.05,.167)
    label('Module ID',10,'SLEEVE   07',(0,2.056,.575),.148,'Station')
    for j,f in enumerate((137,304,468)):
        x=(j-1)*.84
        box('Relay | bezel',10,(x,2.073,.304),(.74,.084,.248),'Rubber',.019,.037)
        label('Pass index',10,'0'+str(j+1),(x-.189,2.021,.308),.129,'Suit')
        box('Unlit',10,(x+.101,2.02,.302),(.321,.055,.106),'Dock',.011,.016)
        o=box('Relay | lock '+str(j+1),10,(x+.101,1.979,.302),(.321,.055,.106),'Go',.011,.016)
        for i,u in ((1,.0001),(f-1,.0001),(f,1.),(648,1.)):
            o.scale=(u,u,u);key(o,('scale',),i)
def orbit():
    g=9
    box('Beyond | star field',g,(0,29.,0),(84.,.23,54.),'Space',.052)
    for j in range(249):
        x=((j*.59767)%1-.5)*58;y=22.657+.3*(j%8);z=32*((.734243*j)%1)-13.
        dim=.018+.029*(.5+.5*sin(j*1.733))**2
        soft('Starlight',g,(x,y,z),(dim,dim,dim),'Polar')
    # A gas giant with a broad banded atmosphere and twelve thin cloud streams.
    planet=add('Outside | giant',g,None);planet.empty_display_size=.164
    sphere=link(soft('Gas giant',g,(0,0,0),(6.,6.,6.),'Gas giant'),planet)
    sub=sphere.modifiers.new('Smooth horizon','SUBSURF');sub.levels=2;sub.render_levels=2
    for i in range(12):
        z=2.375+i*.290
        r=math.sqrt(35.59-z*z)+.03
        link(ring('High winds',g,(0,0,z),r,.035+.058*(.5+.5*cos(2.813*i)),'Cream' if i%3==0 else 'Brass' if i%3==1 else 'Rocket'),planet)
    moon=soft('Outside | blue moon',g,(6.11,16.243,4.31),(1.233,1.233,1.233),'Ocean')
    mod=moon.modifiers.new('Round','SUBSURF');mod.render_levels=2;mod.levels=1
    for f in range(1,COUNT+1):
        t=(f-1)/FPS
        planet.location=(-5.531+.131*t,14.781,-2.842+.379*sin(.2*t));planet.rotation_euler=(.13,.27-.006*t,.038*t)
        moon.location=(6.114-.188*t,16.433,4.391-.026*t)
        key(planet,('location','rotation_euler'),f);key(moon,('location',),f)
    tug=add('Outside | cargo shuttle',g,None)
    link(cut('Cabin',g,(0,0,0),[(.129,-.738),(.246,-.61),(.28,-.391),(.272,.27),(.231,.553),(.158,.633)],'Suit',.017,'X'),tug)
    for i in range(4):
        link(wheel('Porthole',g,((i-1.5)*.203,-.263,.037),.068,.029,'Go',.004,'Y'),tug)
    for sign in [-1,1]:
        link(box('Blade',g,(.073,0,sign*.516),(.812,.086,.581),'Cobalt',.034,.058),tug)
        link(wheel('Thrust',g,(-.742,0,.064*sign),.055,.261,'Polar',.007,'X'),tug)
    for f in range(1,COUNT+1):
        t=(f-1)/FPS;tug.location=(-6.8+.817*t,8.165,3.235+.432*sin(.33*t));tug.rotation_euler.y=.131*cos(t*.493)
        key(tug,('location','rotation_euler'),f)
    for s in (-1,1):
        x=s*3.295
        edge('Sail | support',g,(x,5.864,-.521),(x,5.864,3.947),.047,'Station')
        panels=add('Sail | joint '+str(s),g,None,None,(x,5.864,1.72));panels.empty_display_size=.127
        link(box('Array',g,(-s*.782,0,0),(1.568,.071,2.46),'Cell',.016,.03),panels)
        for j in range(7):
            link(box('Array rail',g,(-s*(.014+.258*j),-.053,0),(.018,.021,2.451),'Titanium',.003),panels)
        for j in range(13):
            link(box('Array strip',g,(-s*.782,-.058,-1.217+.203*j),(1.556,.019,.013),'Station',.002),panels)
        for f in range(1,COUNT+1):
            v=ease(f,501,612)
            panels.rotation_euler.z=s*R(94.-94.*v)
            key(panels,('rotation_euler',),f)
def lighting():
    sc.world=bpy.data.worlds.new('Orbital night');sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.121,.254,.591,1);bg.inputs['Strength'].default_value=.207
    def area(n,p,a,h,b,s):
        lamp=bpy.data.lights.new(n,'AREA');lamp.shape='DISK';lamp.energy=h;lamp.size=b;lamp.color=s
        q=add(n,11,None,lamp,p);q.rotation_euler=(Vector(a)-q.location).to_track_quat('-Z','Y').to_euler()
    area('Key | operator',(-2.11,-2.78,3.556),(.261,0,1.216),446,3.113,(1,.803,.638))
    area('Key | console',(2.771,-2.237,3.017),(-.589,0,1.411),357,2.917,(.719,.889,1))
    area('Bounce rail',(0,-2.834,.341),(0,.104,1.102),149,2.113,(.583,.757,1))
    area('Hatch | blue',(-1.876,2.257,2.977),(.733,-.16,.84),468,2.443,(.39,.697,1))
    area('Hatch | sun',(2.725,2.278,3.166),(.627,0,1.2),586,2.779,(1,.559,.329))
    area('Sun | outside',(-7.459,3.18,10.488),(-2.,12.,1.),3920,4.616,(1,.726,.446))
    area('Pluto | fill',(6.11,3.81,5.31),(4.3,16.,3.),1370,4.96,(.326,.524,1))
def layout():
    def s1(t,u):
        return (-3.16+2.68*u,-6.604+1.113*u,1.163+1.423*u),(-.316+.224*u,-.104,1.152),30.51+.798*u
    def s2(t,u):
        return (-1.62+2.739*u,-5.453+.631*u,2.015-.506*u),(-.123+.285*u,-.055,1.109+.11*bell(t,3.918,5.72)),30.456+.419*u
    def s3(t,u):
        return (1.463+.502*u,-2.217+.218*u,1.443+.201*u),(1.578,-.127,1.347+.048*u),40.292-1.113*u
    def s4(t,u):
        v=motion(t).translation
        return (1.315+.394*u,-1.619+.161*u,1.554-.118*u),v+Vector((0,0,.01)),37.77+1.136*u
    def s5(t,u):
        return (1.963-2.891*u,-5.157-.147*u,1.029+1.894*u),(.123-.26*u,-.058,1.134+.096*bell(t,10.578,12.799)),30.146+.41*u
    def s6(t,u):
        return (-.013-.661*u,-2.914+.339*u,.862+.189*u),(-1.212+.188*u,-.134,1.113+.163*u),32.8-.433*u
    def s7(t,u):
        return (-1.781+3.077*u,-5.183-.319*u,1.461-.537*u),(-.16+.289*u,-.049,1.189+.219*bell(t,17.175,19.848)),30.381-.17*u
    def s8(t,u):
        v=motion(t).translation
        return (1.471+.498*u,-2.386-.323*u,1.561+.157*u),v.lerp(Vector((1.774,-.087,1.391)),.82*u),42.7-3.11*u
    def s9(t,u):
        return (1.174-1.888*u,-4.913-1.889*u,1.972-.732*u),(.016,.049,1.092+.097*u),31.259+.648*u
    specs=[(1,63,'Shift change',s1),(64,167,'Across',s2),(168,206,'Index',s3),(207,224,'Tap',s4),(225,336,'Back',s5),(337,385,'Ready',s6),(386,497,'Double',s7),(498,548,'Click',s8),(549,648,'All green',s9)]
    for n,(f,end,title,fn) in enumerate(specs):
        tag='S%02d / '%(n+1)+title
        d=bpy.data.cameras.new(tag);d.clip_start=.03;d.clip_end=110
        o=add(tag,12,None,d);o.rotation_mode='QUATERNION'
        lenspath(tag,f,end,o,fn)
    cue=add('CUE | air times',13,None)
    cue['Note']='Flight 1 to Kit, second back to Joi, third to Kit. Each green lamp denotes a catch.'
    cue.empty_display_size=.083
def main():
    sc.name='RATCHET | transfer sleeve 07'
    sc.frame_start=1;sc.frame_end=COUNT;sc.render.fps=FPS;sc.render.fps_base=1
    sc.unit_settings.scale_length=1.
    palette()
    for s in [-1,1]:
        rig=skeleton(s);costume(rig,s);perform(rig,s)
    ratchet();bay();orbit()
    lighting();layout()
    sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=12;sc.cycles.use_denoising=True
    sc.cycles.max_bounces=3;sc.cycles.diffuse_bounces=1;sc.cycles.glossy_bounces=2;sc.cycles.transmission_bounces=0
    sc.cycles.sample_clamp_indirect=3;sc.cycles.use_animated_seed=False
    sc.render.film_transparent=False
    sc.render.resolution_percentage=100;sc.render.resolution_x=1280;sc.render.resolution_y=720
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.color_depth='16'
    sc.render.image_settings.compression=26
    for k in dir(sc.render):
        if k.startswith('use_stamp'):setattr(sc.render,k,False)
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=-.37
    sc.render.filepath='//../04_render/S01/S01_####'
    sc['Production']='Two maintenance crew. One ratchet, three passes. 648 frames. No sound.'
    sc['Delivery']='One timeline. Nine moving cameras. Native keys and editable geometry. No external assets.'
    sc.frame_set(1);bpy.context.view_layer.update()
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active
            v.region_3d.view_perspective='CAMERA';v.region_3d.view_camera_zoom=7;v.overlay.show_overlays=False
            v.shading.type='SOLID';v.shading.color_type='MATERIAL';v.shading.light='STUDIO'
            v.shading.show_cavity=True;v.shading.cavity_type='BOTH'
    for scr in bpy.data.screens:
        for area in scr.areas:
            for space in area.spaces:
                if space.type=='FILE_BROWSER' and space.params:
                    space.params.directory=b'//'+b' '*900
                    space.params.directory=b'//'


    dest=P/'01_project';dest.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/'RATCHET.blend'),compress=True,check_existing=False)
    print('RATCHET',len(sc.objects),len(bpy.data.actions),len(bpy.data.materials))
main()
