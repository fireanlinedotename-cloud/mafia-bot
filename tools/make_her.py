"""Модель женщины из воды -> webapp/her.glb. Запуск: python3 tools/make_her.py
Нужны numpy, scipy, scikit-image, trimesh, fast-simplification."""
import json, struct
import numpy as np, trimesh, fast_simplification
from skimage.measure import marching_cubes
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
rng=np.random.default_rng(31)
V=lambda *a:np.array(a,float)
NECK=V(0,1.80,.0); HC=V(0,2.02,.04); SHY=1.68; SHX=.235

def noise(p,f,seed=0):
    r=np.random.default_rng(seed); out=0
    for k in range(4):
        d=r.normal(size=(3,3)); ph=r.uniform(0,7,3)
        out=out+np.prod(np.sin(p@d*f*(1.7**k)+ph),axis=1)/(1.6**k)
    return out
# ---------- поля расстояний
def ell(c,r):
    c,r=V(*c),V(*r)
    def f(p):
        q=(p-c)/r; k0=np.linalg.norm(q,axis=1); k1=np.linalg.norm(q/r,axis=1)
        return k0*(k0-1)/np.maximum(k1,1e-9)
    return f
def cap(a,b,ra,rb):
    a,b=V(*a),V(*b); d=b-a
    def f(p):
        h=np.clip((p-a)@d/(d@d),0,1)
        return np.linalg.norm(p-a-h[:,None]*d,axis=1)-(ra+(rb-ra)*h)
    return f
def smin(a,b,k): h=np.clip(.5+.5*(b-a)/k,0,1); return b+(a-b)*h-k*h*(1-h)
def smax(a,b,k): return -smin(-a,-b,k)
def mesh(sdf,lo,hi,step,tris):
    ax=[np.arange(lo[i],hi[i]+step,step) for i in range(3)]
    P=np.stack(np.meshgrid(*ax,indexing='ij'),-1).reshape(-1,3)
    D=np.concatenate([sdf(P[i:i+400000]) for i in range(0,len(P),400000)]).reshape([len(a) for a in ax])
    v,f,_,_=marching_cubes(D,0,spacing=(step,)*3)
    m=trimesh.Trimesh(v+V(*lo),f,process=True)
    trimesh.smoothing.filter_taubin(m,lamb=.5,nu=.53,iterations=10)   # сгладить ступеньки до упрощения
    if len(m.faces)>tris:
        v,f=fast_simplification.simplify(np.array(m.vertices,np.float32),np.array(m.faces,np.int32),1-tris/len(m.faces),agg=4)
        m=trimesh.Trimesh(v,f,process=True)
    m.update_faces(m.nondegenerate_faces(height=2e-5)); m.remove_unreferenced_vertices()
    if m.volume<0: m.invert()
    return m
def ao(sdf,m,d=(.012,.03,.06)):
    n=m.vertex_normals; o=0
    for t in d: o=o+np.clip(sdf(m.vertices+n*t)/t,0,1)
    return .35+.65*o/len(d)
def paint(m,c):
    c=np.clip(c,0,255).astype(np.uint8)
    m.visual=trimesh.visual.ColorVisuals(m,vertex_colors=np.column_stack([c,np.full(len(c),255,np.uint8)]))
    return m
def blend_neck(c,p):   # один тон на стыке шеи головы и туловища
    k=np.clip(1-np.abs(p[:,1]-1.79)/.085,0,1)[:,None]**.6
    return c*(1-k)+SKIN*.86*k
def near(p,c,r): return np.exp(-(((p-V(*c))/V(*r))**2).sum(1))
SKIN=V(150,170,168)
def skincol(m,occ,seed):
    p=m.vertices
    c=SKIN*(1+.04*noise(p,14,seed))[:,None]
    vein=np.clip(1-np.abs(noise(p,26,seed+1))*7,0,1)*np.clip(noise(p,9,seed+2),0,1)
    return (c-vein[:,None]*V(38,30,8))*occ[:,None]

# ---------- голова
def head_sdf(p):
    q=p-HC
    def E(c,r): return ell(c,r)(q)
    d=E((0,.035,-.015),(.150,.175,.165))
    d=smin(d,E((0,-.045,.035),(.116,.126,.118)),.06)          # нижняя часть лица
    d=smin(d,E((0,-.142,.088),(.034,.028,.038)),.04)         # подбородок
    for s in (-1,1):
        d=smin(d,E((s*.070,-.040,.096),(.038,.028,.034)),.05) # скулы
        d=smax(d,-E((s*.056,.014,.165),(.036,.024,.040)),.025) # глазницы
        d=smax(d,-E((s*.108,-.096,.110),(.022,.036,.030)),.05)  # впалые щёки
    for s in (-1,1): d=smin(d,cap((s*.080,.044,.116),(s*.022,.046,.142),.008,.010)(q),.035)
    d=smin(d,cap((0,.030,.140),(0,-.042,.168),.008,.012)(q),.018)  # нос
    for s in (-1,1): d=smin(d,E((s*.012,-.045,.155),(.010,.009,.011)),.012)
    d=smin(d,cap((-.030,-.092,.140),(0,-.088,.156),.0045,.0085)(q),.010)  # губы
    d=smin(d,cap((.030,-.092,.140),(0,-.088,.156),.0045,.0085)(q),.010)
    d=smin(d,E((0,-.107,.140),(.026,.011,.014)),.010)
    d=smax(d,-cap((-.032,-.099,.162),(.032,-.099,.162),.0042,.0042)(q),.004) # приоткрытый рот
    for s in (-1,1):
        d=smax(d,-E((s*.054,.014,.142),(.023,.0135,.022)),.003)          # разрез глаза
        for dy,rad in ((.0125,.0050),(-.0125,.0036)):                    # веки
            d=smin(d,cap((s*.031,.014,.133),(s*.054,.014+dy,.146),rad*.7,rad)(q),.007)
            d=smin(d,cap((s*.054,.014+dy,.146),(s*.078,.015,.129),rad,rad*.7)(q),.007)
    d=smin(d,cap((0,-.09,-.028),(0,-.25,-.048),.061,.045)(q),.05)  # шея
    return d
def make_head():
    m=mesh(head_sdf,HC+V(-.19,-.33,-.21),HC+V(.19,.24,.21),.0038,12000)
    q=m.vertices-HC; c=skincol(m,ao(head_sdf,m),5)
    for s in (-1,1):
        k=near(q,(s*.058,.008,.14),(.038,.032,.05)); c=c*(1-.6*k[:,None])+V(26,20,34)*(.6*k[:,None])
        k=near(q,(s*.056,-.022,.14),(.030,.016,.04)); c-=k[:,None]*V(30,38,22)
    lips=near(q,(0,-.098,.155),(.030,.017,.022))[:,None]
    c=c*(1-.8*lips)+V(72,66,92)*(.8*lips)
    mouth=(np.abs(q[:,0])<.028)&(np.abs(q[:,1]+.099)<.0045)&(q[:,2]>.135); c[mouth]=V(14,10,14)
    brow=sum(near(q,(s*.055,.052,.145),(.032,.0065,.04)) for s in (-1,1))[:,None]
    c=c*(1-.6*brow)+V(30,34,36)*(.6*brow)
    parts=[paint(m,blend_neck(c,m.vertices))]
    for s in (-1,1):
        e=trimesh.creation.icosphere(subdivisions=3,radius=.0215); n=e.vertices/.0215
        col=np.tile(V(112,120,112),(len(n),1))*(.75+.25*np.clip(1-np.abs(n[:,1])*1.8,0,1))[:,None]
        rr=np.hypot(n[:,0]+s*.10,n[:,1]+.04); front=n[:,2]>0
        col[front&(rr<.40)]=V(30,40,42); col[front&(rr<.22)]=V(3,4,5)
        col[front&(np.hypot(n[:,0]-.10+s*.10,n[:,1]-.12)<.085)]=V(245,250,235)
        e.apply_translation(HC+V(s*.054,.014,.122)); parts.append(paint(e,col))
    return trimesh.util.concatenate(parts)

# ---------- платье: кольца по высоте + складки
def interp(y,tab,i): return PchipInterpolator([t[0] for t in tab],[t[i] for t in tab])(np.clip(y,tab[0][0],tab[-1][0]))
BODY=[(0,.50,.44,-.02),(.18,.40,.35,-.01),(.45,.27,.22,0),(.75,.205,.155,0),(.98,.190,.135,0),(1.18,.130,.100,0),
      (1.36,.158,.118,.01),(1.50,.178,.128,.015),(1.62,.225,.108,.0),(1.70,.232,.092,-.008),(1.755,.140,.080,-.01),(1.80,.062,.060,-.012),(1.84,.048,.048,-.015)]
def make_dress():
    NA,NY=128,100
    a=np.linspace(0,2*np.pi,NA,endpoint=False)
    front=np.clip(np.cos(a),0,1); back=np.clip(-np.cos(a),0,1)
    top=1.705-.175*front**2.5-.11*back**3                             # плечи закрыты, вырез спереди и сзади
    hem=.035+.075*np.clip(noise(np.column_stack([np.sin(a),np.zeros(NA),np.cos(a)]),2.3,8),-.2,1)
    t=(1-np.linspace(1,0,NY)**1.0)[:,None]
    Y=hem+(top-hem)*t; A=np.broadcast_to(a,Y.shape)
    sway=.55*np.sin(2.1*Y)
    crease=lambda n,ph: np.abs(np.sin(n*A/2+ph+sway))**.55*2-1.3       # острые впадины, круглые гребни
    wave=crease(9,.4)*.75+crease(15,2.0+.6*Y)*.25+.18*np.sin(3*A+5*Y)
    amp=np.clip((1.08-Y)/.9,0,1)**1.3*.15+.008+.018*np.exp(-((Y-1.16)/.10)**2)
    k=1+amp*wave
    R=interp(Y,BODY,1)*k; D=interp(Y,BODY,2)*k; Z=interp(Y,BODY,3)
    leg=sum(np.exp(-((np.angle(np.exp(1j*(A-x))))/.28)**2) for x in (-.38,.38))*np.exp(-((Y-.56)/.30)**2)
    D=D+.035*leg; R=R+.012*leg
    P=np.stack([R*np.sin(A),Y,D*np.cos(A)+Z],-1).reshape(-1,3)
    F=[]
    for i in range(NY-1):
        for j in range(NA):
            p0=i*NA+j;p1=i*NA+(j+1)%NA;F+=[[p0,p1,p1+NA],[p0,p1+NA,p0+NA]]
    y=Y.reshape(-1); w=wave.reshape(-1); am=amp.reshape(-1)
    col=V(40,66,78)*(1+.07*noise(P,9,3))[:,None]
    col*=(1+np.clip(w,-1.2,.8)*np.clip(am*3.6,0,.42))[:,None]
    wet=np.clip((.55-y)/.5,0,1)[:,None]; col=col*(1-.5*wet)+V(8,20,18)*(.5*wet)
    col*=(1-.28*np.exp(-((y-1.17)/.035)**2))[:,None]
    col*=(1+.16*leg.reshape(-1))[:,None]
    col[(np.broadcast_to(top,Y.shape)-Y).reshape(-1)<.014]*=.65
    m=trimesh.Trimesh(P,np.array(F),process=False)
    ci=col
    # кожа под вырезом: ключицы и плечи
    def chest(p):
        d=ell((0,1.50,.0),(.150,.19,.100))(p)
        d=smin(d,ell((0,1.655,-.008),(.215,.070,.078))(p),.06)
        d=smin(d,cap((0,1.66,-.012),(0,1.80,-.006),.064,.055)(p),.055)
        for x in (-1,1):
            d=smin(d,cap((x*.02,1.655,.072),(x*.17,1.695,.045),.010,.012)(p),.025)
        return smax(d,1.40-p[:,1],.02)
    b=mesh(chest,(-.26,1.38,-.14),(.26,1.89,.15),.0065,4500)
    return paint(m,ci), paint(b,blend_neck(skincol(b,ao(chest,b),11),b.vertices))

# ---------- кисть: webapp/vendor/right.glb (webxr generic-hand, MIT), позируем и запекаем
def load_hand(curl):
    d=open('webapp/vendor/right.glb','rb').read(); n=struct.unpack('<I',d[12:16])[0]; j=json.loads(d[20:20+n]); bin_=d[28+n:]
    def acc(i):
        a=j['accessors'][i]; bv=j['bufferViews'][a['bufferView']]
        t={5126:np.float32,5123:np.uint16,5121:np.uint8,5125:np.uint32}[a['componentType']]
        k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
        off=bv.get('byteOffset',0)+a.get('byteOffset',0); st=bv.get('byteStride',0) or t().itemsize*k
        return np.stack([np.frombuffer(bin_,t,k,off+i*st) for i in range(a['count'])])
    def quat(q):
        x,y,z,w=q
        return V([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)])
    nodes=j['nodes']; parent={c:i for i,x in enumerate(nodes) for c in x.get('children',[])}
    def world(i):
        x=nodes[i]; M=np.eye(4)
        M[:3,:3]=quat(x.get('rotation',[0,0,0,1]))*V(*x.get('scale',[1,1,1])); M[:3,3]=x.get('translation',[0,0,0])
        return world(parent[i])@M if i in parent else M
    sk=j['skins'][0]; G=[world(i) for i in sk['joints']]; names=[nodes[i]['name'] for i in sk['joints']]
    ib=acc(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
    P=[g.copy() for g in G]
    for finger,angles in curl.items():
        chain=[i for i,nm in enumerate(names) if nm.startswith(finger) and 'metacarpal' not in nm]
        for k,ang in enumerate(angles):
            at=chain[k]; c=P[at][:3,3].copy(); ax=P[at][:3,0]/np.linalg.norm(P[at][:3,0])
            K=V([0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]); R=np.eye(4)
            R[:3,:3]=np.eye(3)+np.sin(-ang)*K+(1-np.cos(ang))*K@K; R[:3,3]=c-R[:3,:3]@c
            for i in chain[k:]: P[i]=R@P[i]
    pr=j['meshes'][0]['primitives'][0]
    v=acc(pr['attributes']['POSITION']).astype(float); J=acc(pr['attributes']['JOINTS_0']).astype(int); W=acc(pr['attributes']['WEIGHTS_0']).astype(float)
    M=np.stack([P[i]@ib[i] for i in range(len(P))]); vh=np.column_stack([v,np.ones(len(v))])
    out=sum(W[:,k:k+1]*np.einsum('nij,nj->ni',M[J[:,k]],vh)[:,:3] for k in range(4))
    f=acc(pr['indices']).reshape(-1,3).astype(int)
    tips=[P[i][:3,3] for i,nm in enumerate(names) if nm.endswith('tip')]
    return out,f,P[names.index('wrist')][:3,3],tips

def make_hand(s,wr,seed):
    v,f,w,tips=load_hand({'thumb':(.12,.2),'index':(.10,.22,.12),'middle':(.22,.32,.18),'ring':(.32,.42,.22),'pinky':(.40,.45,.25)})
    v=v-w; tips=V(*tips)-w
    def long(p):   # пальцы длиннее обычных (в модели они смотрят в -Y, большой палец в -Z, тыл +X)
        q=p.copy(); q[:,1]-=np.clip(-p[:,1]-.09,0,None)*.34
        return q
    tips=long(tips)
    m=trimesh.Trimesh(v,f,process=True)
    mv,mf=trimesh.remesh.subdivide_loop(m.vertices,m.faces,iterations=1)
    mv=long(mv)
    m=trimesh.Trimesh(mv,mf,process=True)
    if m.volume<0: m.invert()
    n=m.vertex_normals
    c=SKIN*(1+.04*noise(m.vertices*1.5,30,seed))[:,None]
    nail=np.zeros(len(mv))
    for t in tips:
        d=np.linalg.norm(m.vertices-t,axis=1); nail=np.maximum(nail,np.clip((.030-d)/.010,0,1))
    c=c*(1-nail[:,None]*.75)+V(70,78,96)*(nail[:,None]*.75)
    c*=(1-.18*np.clip(-n[:,0],0,1))[:,None]                      # ладонь темнее тыла
    for t in tips:
        nd=np.linalg.norm(m.vertices-t,axis=1); top=(nail>.2)&(n[:,0]>.55)&(nd<.02); c[top]=c[top]*.8+V(150,165,185)*.2
    paint(m,c)
    # пальцы вниз, тыл наружу, большой палец вперёд; правая рука героини = s=-1
    x=m.vertices*1.16
    m.vertices=x*V(-1,1,-1)
    if s>0:
        m.vertices=m.vertices*V(-1,1,1); m.invert()
    m.apply_translation(wr)
    return m

# ---------- руки (в координатах плеча)
def make_arm(s):
    el=V(s*.050,-.47,-.020); wr=V(s*.058,-.93,.030)
    end=wr+V(0,-.004,0)              # манжета закрывает край кисти
    def sleeve(p):
        d=ell((0,-.012,0),(.045,.056,.046))(p)
        d=smin(d,cap((0,-.01,0),el,.043,.029)(p),.04)
        d=smin(d,cap(el,end,.030,.031)(p),.012)
        wrinkle=np.exp(-((p[:,1]-el[1])/.09)**2)
        d=d+.0016*np.sin(p[:,1]*150+np.arctan2(p[:,0]-el[0],p[:,2])*2)*wrinkle
        cut=end[1]-.006-.008*np.sin(np.arctan2(p[:,0]-end[0],p[:,2]-end[2])*3+s)
        return smax(d,cut-p[:,1],.004)
    sl=mesh(sleeve,(-.12,-.99,-.10),(.12,.09,.10),.0055,4200)
    paint(sl,V(40,66,78)*(ao(sleeve,sl)*(1+.08*noise(sl.vertices,22,4)))[:,None])
    return trimesh.util.concatenate([sl,make_hand(s,wr,30+s)])

# ---------- волосы: мокрые пряди, прилипшие к голове и телу
def solid(p):
    d=head_sdf(p)-.004
    d=np.minimum(d,ell((0,1.45,.0),(.19,.27,.125))(p))
    d=np.minimum(d,ell((0,1.66,-.008),(.255,.085,.095))(p))
    return d
def push(P,off):
    for _ in range(4):
        e=.002; d=solid(P)
        g=np.stack([(solid(P+V(*[e if i==k else 0 for i in range(3)]))-d)/e for k in range(3)],1)
        g/=np.maximum(np.linalg.norm(g,axis=1),1e-9)[:,None]
        P=P+g*np.maximum(off-d,0)[:,None]
    return P
def ribbon(P,w,col):
    n=len(P); T=np.gradient(P,axis=0); T/=np.maximum(np.linalg.norm(T,axis=1),1e-9)[:,None]
    out=P-V(0,0,HC[2]); out[:,1]=np.where(P[:,1]>HC[1],P[:,1]-HC[1],0)
    out/=np.maximum(np.linalg.norm(out,axis=1),1e-9)[:,None]
    B=np.cross(T,out); B/=np.maximum(np.linalg.norm(B,axis=1),1e-9)[:,None]
    W=w*np.clip(1.1-np.linspace(0,1,n)**2.2,.08,1)
    v=np.stack([P-B*W[:,None],P+B*W[:,None]],1).reshape(-1,3)
    f=[]
    for i in range(n-1):
        a=2*i; f+=[[a,a+1,a+3],[a,a+3,a+2]]
    # мокрый блик кольцом по макушке, кончики чуть светлее
    sheen=np.exp(-((P[:,1]-(HC[1]+.135))/.028)**2)*.9+np.exp(-((P[:,1]-1.66)/.05)**2)*.25+.2*np.linspace(0,1,n)**2
    c=np.repeat(col*(1+sheen)[:,None],2,axis=0)
    return v,np.array(f),c
CC=HC+V(0,.045,-.022); CR=V(.160,.180,.178)          # «кожа головы», по которой лежат волосы
def make_hair():
    Vs,Fs,Cs=[],[],[]; base=0
    def add(v,f,c):
        nonlocal base
        Vs.append(v);Fs.append(f+base);Cs.append(c);base+=len(v)
    unit=lambda d:d/np.linalg.norm(d)
    def clump(phi,end_y,off,n=5,w=.0045,spread=.014,curl=.008,shade=1):
        # пучок прядей: от пробора по голове вниз; у корней шире, к кончикам слипается. phi: 0 = лицо, pi = затылок
        root=unit(V(.0,1,.95*np.cos(phi)+rng.uniform(-.12,.12)))
        side=unit(V(np.sin(phi),.05,np.cos(phi)))
        om=np.arccos(np.clip(root@side,-1,1))
        t1=np.linspace(0,1,8)
        arc=np.array([(np.sin((1-t)*om)*root+np.sin(t*om)*side)/np.sin(om) for t in t1])
        top=CC+arc*(CR+off*np.clip(t1*2.5,0,1)[:,None]-.002*(1-t1)[:,None])
        t2=np.linspace(0,1,13)[1:]
        x0,y0,z0=top[-1]
        fall=np.column_stack([x0*(1+.28*t2)+np.sin(t2*5+phi*3)*curl*t2, y0+(end_y-y0)*t2, HC[2]+(z0-HC[2])*(1-.22*t2)+np.cos(t2*4+phi*2)*curl*t2])
        # локон изгибается и уходит в сторону, чем ниже, тем сильнее
        drift=rng.normal(0,.03,2); ph=rng.uniform(0,7)
        fall[:,0]+=drift[0]*t2**1.5+np.sin(t2*9+ph)*.011*t2
        fall[:,2]+=drift[1]*t2**1.5*.5+np.cos(t2*7+ph)*.008*t2
        C=np.concatenate([top,fall]); N=len(C); t=np.linspace(0,1,N)[:,None]
        col=V(12,18,23)*shade*(1+.3*rng.random())
        for k in range(n):
            d=rng.normal(size=3)*spread*(.6,.25,.6)
            P=C+d*np.clip(1-t*1.2,.04,1)*np.clip(t*3,.1,1)*1.25
            P[:,1]+=rng.uniform(-.05,.05)*t[:,0]**2
            P=push(P,off*rng.uniform(.5,1))
            P[1:-1]=(P[:-2]+2*P[1:-1]+P[2:])/4
            add(*ribbon(P,w*rng.uniform(.6,1.25),col*rng.uniform(.85,1.2)))
    for i in range(84):                       # основная масса: лицо открыто от -0.8 до 0.3
        phi=.35+(2*np.pi-.85-.35)*(i+rng.random())/84
        back=abs(phi-np.pi)<1.3
        clump(phi,rng.uniform(.98,1.62) if back else rng.uniform(1.18,1.82),rng.uniform(.003,.022),n=6 if i%3 else 4,spread=.017)
    for phi in np.linspace(.22,.72,7):        # завеса на левом глазу
        clump(phi+rng.uniform(-.03,.03),rng.uniform(1.45,1.78),rng.uniform(.007,.017),n=4,w=.0034,spread=.012)
    for phi in np.linspace(-.95,-.72,5):      # пряди у открытой щеки
        clump(phi,rng.uniform(1.42,1.72),rng.uniform(.006,.014),n=4,w=.004,spread=.009)
    for phi,y in ((.10,1.70),(-.55,1.80),(.27,1.60)):   # отдельные прилипшие волоски
        clump(phi,y,.008,n=2,w=.0014,spread=.006,shade=1.3)
    v=np.concatenate(Vs);f=np.concatenate(Fs);c=np.concatenate(Cs)
    hair=paint(trimesh.Trimesh(v,f,process=False),c)
    def cap_(p):
        d=ell(CC,CR-.004)(p)
        face=ell(HC+V(0,-.05,.14),(.112,.170,.140))(p)
        return smax(smax(d,-face,.012),(HC[1]-.07)-p[:,1],.02)
    cp=mesh(cap_,HC+V(-.19,-.11,-.23),HC+V(.19,.26,.19),.007,1800)
    q=cp.vertices
    paint(cp,V(11,17,22)*(1+.3*noise(q*V(5,1,5),12,9)+.7*np.exp(-((q[:,1]-(HC[1]+.135))/.028)**2))[:,None])
    return trimesh.util.concatenate([cp,hair])

if __name__=='__main__':
    sc=trimesh.Scene()
    def node(name,m,pivot,parent=None):
        m=m.copy(); m.apply_translation(-V(*pivot))
        base=V(0,0,0) if parent is None else NECK
        T=np.eye(4);T[:3,3]=V(*pivot)-base
        sc.add_geometry(m,node_name=name,geom_name=name,transform=T,parent_node_name=parent)
    dress,chest=make_dress()
    node('body',trimesh.util.concatenate([dress,chest]),(0,0,0))
    node('head',make_head(),NECK)
    node('hair',make_hair(),NECK,'head')
    for s,n in ((-1,'armL'),(1,'armR')):
        a=make_arm(s); a.apply_translation(V(s*SHX,SHY,-.008)); node(n,a,(s*SHX,SHY,-.008))
    for g in sc.geometry.values(): g.vertex_normals
    open('webapp/her.glb','wb').write(sc.export(file_type='glb',include_normals=False))
    print({k:len(g.faces) for k,g in sc.geometry.items()})
