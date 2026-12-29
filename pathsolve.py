"""RATCHET / pose controls at 24 fps. Local -Y facing. Blender 4.5.18 LTS."""
import math
from math import cos,sin,pi,radians as deg
from mathutils import Matrix,Vector
Z=Vector((0,0,1));X=Vector((1,0,0));Y=Vector((0,1,0))
FPS=24;DURATION=27;COUNT=FPS*DURATION
def rz(q):return Matrix.Rotation(q,4,'Z')
def rx(q):return Matrix.Rotation(q,4,'X')
def ry(q):return Matrix.Rotation(q,4,'Y')
def tr(p):return Matrix.Translation(p)
def sat(x):return max(0.,min(1.,x))
def blend(u):
    x=sat(u);return x*x*(3-2*x)
def ease(t,a,b):return blend((t-a)/(b-a))
def ramp(t,a,b,q=.19):
    u=sat((t-a)/(b-a))
    if u<q:return u*u/(2*q*(1-q))
    if u>1-q:return 1-(1-u)**2/(2*q*(1-q))
    return (u-q*.5)/(1-q)
def bell(t,a,b):
    if t<=a or t>=b:return 0.
    return sin((t-a)/(b-a)*pi)**2
def two(a,b,la,lb,pole):
    d=b-a;m=d.length
    if not abs(la-lb)+1e-6<m<la+lb-1e-6:raise ValueError('out of reach '+str((m,la+lb,tuple(a),tuple(b))))
    u=d.normalized();w=(pole-u*u.dot(pole)).normalized()
    k=(m*m+la*la-lb*lb)/(2*m)
    return a+u*k+w*math.sqrt(max(0,la*la-k*k))
def span(p,q,hint):
    z=(q-p).normalized()
    x=(hint-z*hint.dot(z)).normalized()
    y=z.cross(x)
    return tr(p)@Matrix((x,y,z)).transposed().to_4x4()
# Low gravity inside the training sleeve, treated as locally uniform for a short throw.
G=1.68;X0=1.37;Z0=1.31;Y0=-.246
PASSES=((97,137,-1,1),(260,304,1,-1),(420,468,-1,2))
def flights():
    for a,b,source,turns in PASSES:yield (a-1)/FPS,(b-1)/FPS,source,turns
def contact(t):
    s=-1
    for a,b,owner,n in flights():
        if t<=a:return owner
        if t<b:return 0
        s=-owner
    return s
def mix(a,b,u):return tuple(x+u*(y-x) for x,y in zip(a,b))
def idle(t,s):
    cuff=(bell(t,.273,2.738) if s<0 else bell(t,6.03,9.661)+bell(t,20.194,25.672))
    x=s*(1.508+.043*sin(t*2.176+.429*s)-.105*cuff-.085*bell(t,13.878,16.234))
    z=1.102+.053*sin(3.54*t-.351*s)+.387*cuff+.211*bell(t,13.878,16.234)
    angle=deg(s*(-9.7+19.491*sin(2.416*t)-16.96*cuff))
    return x,Y0-.061*cuff,z,angle
def object_pose(t):
    for a,b,source,turns in flights():
        h=b-a;vx=2*X0/h;vz=.5*G*h;omega=turns*2*pi/h
        if a<=t<=b:
            u=t-a
            return source*(X0-vx*u),Y0,Z0+vz*u-G*u*u/2,omega*u
        # Project the terminal velocity of each hand onto a 0.26 s acceleration interval.
        for limit,s,sign in [(a,source,-1),(b,-source,1)]:
            q=(t-limit)*sign
            if not 0<q<.91:continue
            w=.26;v=min(w,q)
            f=v-.5*v*v/w
            pose=(s*(X0+vx*f),Y0,Z0-vz*f,sign*omega*f)
            return mix(pose,idle(t,s),ease(q,w,.91))
    return idle(t,contact(t))
def motion(t):
    a,b,c,d=object_pose(t)
    return tr((a,b,c))@ry(d)
def ready(t,s,shoulder,H):
    n=s
    wave=bell(t,-.31,2.93)+bell(t,14.314,16.32)+bell(t,21.29,24.19)
    hand=shoulder+H@Vector((s*(.183+.076*sin(1.39*t+s)),-.285-.053*cos(1.922*t+s),-.191+.051*sin(t*2.19)+.287*wave))
    theta=deg(s*12.7)
    for a,b,source,rot in flights():
        for limit,who,sign in [(a,source,1),(b,-source,-1)]:
            q=(t-limit)*sign
            if s!=who or not 0<=q<.753:continue
            # A brief follow-through and advance reach do not track the object mid-air.
            scale=1-ease(q,.126,.753)
            dy=.133*ease(q,0,.239)
            reach=Vector((s*(X0-.069*ease(q,0,.237)),Y0+dy,Z0+.093*sin(q*9.238)))
            return hand.lerp(reach,scale),theta*(1-scale)
    return hand,theta
def actor(t,s):
    shift=0.;facing=0.;nod=0.;effort=0.
    H=rz(-s*pi/2)
    for a,b,owner,n in flights():
        u=sat((t-a)/(b-a))
        active=bell(t,a-.743,b+.733)
        nod+=-27*active
        sending=owner==s
        k=a if sending else b
        shift+=bell(t,k-.69,k+.566)
        effort+=bell(t,k-1.203 if sending else k-.133,k-.023 if sending else k+.914)
        if sending:facing+=deg(s*11*bell(t,k-.59,k+.419))
    headturn=-s*deg(25*bell(t,6.13,9.44)+19.37*bell(t,13.297,16.138)+37.134*ease(t,22.484,25.29))
    pitch=deg(3.36+4.188*shift+3.774*effort+2.631*sin(t*2.81))
    h=.921+.009*sin(t*2.003+s)-.061*effort
    x=s*(1.966-.066*shift+.033*effort)
    root=tr((x,.005*sin(2.26*t+s),h))@H@rz(facing)
    chest=root@rx(pitch)
    glance=deg(11.11+nod-8.04*ease(t,19.319,21.561)+1.47*sin(t*2.01))
    out={};coverage={}
    def put(n,p,M,L):out[n]=(p,M,L)
    put('Pelvis',None,root,.125);put('Torso','Pelvis',chest,.493)
    put('Head','Torso',chest@tr((0,0,.54))@rz(headturn)@rx(glance-pitch)@ry(deg(-s*4.71*bell(t,20.056,22.749))),.286)
    for suffix,l in (('.L',1),('.R',-1)):
        heel=Vector((s*(1.97-.112*l*s),-s*l*.159,.098))
        hip=root@Vector((l*.105,0,-.013))
        knee=two(hip,heel,.468,.451,H@Vector((l*.527,-1,.064)))
        put('Thigh'+suffix,'Pelvis',span(hip,knee,H@X),.468)
        put('Shin'+suffix,'Thigh'+suffix,span(knee,heel,H@X),.451)
        put('Boot'+suffix,'Shin'+suffix,tr(heel)@H@rz(deg(9*l)),.112)
        shoulder=chest@Vector((l*.195,0,.464))
        hold=contact(t)==s
        if l==s and hold:
            px,py,pz,theta=object_pose(t)
            hand=Vector((px,py,pz))
        elif l==s:
            hand,theta=ready(t,s,shoulder,H)
        else:
            pose=bell(t,3.17,5.061)+bell(t,9.779,11.88)+bell(t,16.616,18.999)
            accept=bell(t,20.13,23.98)
            hand=shoulder+H@Vector((l*(.186+.151*pose+.095*accept),-.188-.112*shift,-.279+.232*pose+.358*accept+.076*sin(t*2.35)))
            theta=.211*sin(2.48*t)
        elbow=two(shoulder,hand,.333,.365,H@Vector((l*.688,.126,-.882)))
        put('Upper'+suffix,'Torso',span(shoulder,elbow,H@Vector((.34611,.92049*l,-.18141*l))),.333)
        put('Lower'+suffix,'Upper'+suffix,span(elbow,hand,H@Vector((.74082,-.59073*l,-.31973*l))),.365)
        put('Grip'+suffix,'Lower'+suffix,tr(hand)@ry(theta)@H@ry(deg(l*90)),.067)
        coverage[suffix]=hand
    return out,coverage
if __name__=='__main__':
    tips={};worst=(0.,0,'');reach=0.;
    for f in range(1,COUNT+1):
        t=(f-1)/24
        for s in (-1,1):
            try:b,h=actor(t,s)
            except:print('Frame',f,s,flush=True);raise
            for name,(parent,mat,L) in b.items():
                q=mat.to_quaternion()
                if (s,name) in tips:
                    degs=2*math.degrees(math.acos(min(1,abs(q.dot(tips[s,name])))))
                    worst=max(worst,(degs,f,str(s)+' '+name))
                tips[s,name]=q
            for tag,v in h.items():reach=max(reach,(v-b['Upper'+tag][1].translation).length)
    print('PASS wingspan',reach,'rotation',worst,flush=True)
