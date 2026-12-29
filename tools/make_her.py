"""Модель женщины из воды -> webapp/her.glb. Запуск: python3 tools/make_her.py
Нужны numpy, scikit-image, trimesh, fast-simplification."""
import numpy as np, trimesh, fast_simplification
from skimage.measure import marching_cubes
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
    d=smin(d,cap((0,-.09,-.028),(0,-.25,-.048),.061,.050)(q),.05)  # шея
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
def interp(y,tab,i): return np.interp(y,[t[0] for t in tab],[t[i] for t in tab])
BODY=[(0,.50,.44,-.02),(.18,.40,.35,-.01),(.45,.27,.22,0),(.75,.205,.155,0),(.98,.190,.135,0),(1.18,.130,.100,0),
      (1.36,.158,.118,.01),(1.50,.178,.128,.015),(1.62,.225,.108,.0),(1.70,.232,.092,-.008),(1.755,.140,.080,-.01),(1.80,.062,.060,-.012),(1.84,.048,.048,-.015)]
def make_dress():
    NA,NY=144,96
    a=np.linspace(0,2*np.pi,NA,endpoint=False)
    top=1.535+.125*np.abs(np.sin(a))**3-.035*np.clip(np.cos(a),0,1)**6      # вырез и плечики
    hem=.03+.10*np.clip(noise(np.column_stack([np.sin(a),np.zeros(NA),np.cos(a)]),3.1,8),-.2,1)+.035*(rng.random(NA)>.82)*rng.random(NA)
    t=np.linspace(0,1,NY)[:,None]
    Y=hem+(top-hem)*t; A=np.broadcast_to(a,Y.shape)
    wave=np.sin(9*A+1.7*np.sin(2.3*Y)+.6)*.6+np.sin(17*A-3*Y+2)*.28+np.sin(5*A+4*Y)*.25
    amp=np.clip((1.2-Y)/1.0,0,1)*.17+.022+.03*np.exp(-((Y-1.16)/.09)**2)
    k=1+amp*wave
    R=interp(Y,BODY,1)*k; D=interp(Y,BODY,2)*k; Z=interp(Y,BODY,3)
    P=np.stack([R*np.sin(A),Y,D*np.cos(A)+Z],-1).reshape(-1,3)
    F=[]
    for i in range(NY-1):
        for j in range(NA):
            p0=i*NA+j;p1=i*NA+(j+1)%NA;F+=[[p0,p1,p1+NA],[p0,p1+NA,p0+NA]]
    y=Y.reshape(-1); w=wave.reshape(-1); am=amp.reshape(-1)
    col=V(40,66,78)*(1+.10*noise(P,11,3))[:,None]
    col*=(1+np.clip(w,-1,1)*np.clip(am*4.2,0,.55))[:,None]           # тень в складках
    wet=np.clip((.55-y)/.5,0,1)[:,None]; col=col*(1-.55*wet)+V(8,20,18)*(.55*wet)
    col*=(1-.3*np.exp(-((y-1.17)/.05)**2))[:,None]
    trim=((top.max()*0+np.broadcast_to(top,Y.shape)-Y).reshape(-1)<.018)
    col[trim]*=.6
    s,fs=fast_simplification.simplify(P.astype(np.float32),np.array(F,np.int32),.74)
    ci=col[cKDTree(P).query(s)[1]]
    m=trimesh.Trimesh(s,fs,process=False)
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

# ---------- руки (в координатах плеча)
def make_arm(s):
    el=V(s*.055,-.47,-.015); wr=V(s*.062,-.93,.035)
    def arm(p):
        d=cap((0,-.01,0),el,.046,.026)(p)
        d=smin(d,cap(el,wr,.0255,.017)(p),.01)
        palm=wr+V(0,-.07,.008)
        d=smin(d,ell(palm,(.020,.072,.040))(p),.028)
        for i,(z,L) in enumerate(((.033,.19),(.011,.23),(-.011,.215),(-.032,.165))):
            a=palm+V(0,-.045,z*.85); b=a+V(-s*.006,-L*.44,z*.35); c=b+V(-s*.022,-L*.33,z*.15-.004); e=c+V(-s*.028,-L*.23,0)
            d=smin(d,cap(a,b,.0115,.0088)(p),.012);d=smin(d,cap(b,c,.0090,.0070)(p),.005);d=smin(d,cap(c,e,.0070,.0032)(p),.004)
        a=wr+V(-s*.008,-.035,.030); b=a+V(-s*.012,-.07,.038); c=b+V(-s*.016,-.06,.008)
        d=smin(d,cap(a,b,.017,.0105)(p),.02);d=smin(d,cap(b,c,.0105,.0035)(p),.006)
        return d
    m=mesh(arm,(-.15,-1.45,-.12),(.15,.07,.16),.0042,4000)
    y=m.vertices[:,1]; c=skincol(m,ao(arm,m,(.008,.02,.04)),20+s)
    tip=np.clip((-y-1.20)/.08,0,1)[:,None]; c=c*(1-tip)+V(78,88,104)*tip
    def sleeve(p):
        d=cap((0,-.012,0),el*.62,.058,.036)(p)
        return smax(d,(-.29-.022*np.sin(np.arctan2(p[:,0],p[:,2])*3+s))-p[:,1],.006)
    sl=mesh(sleeve,(-.11,-.36,-.11),(.11,.09,.11),.0065,1100)
    paint(sl,V(40,66,78)*(ao(sleeve,sl)*(1+.1*noise(sl.vertices,30,4)))[:,None])
    return trimesh.util.concatenate([paint(m,c),sl])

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
    n=len(P); T=np.gradient(P,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]
    out=P-V(0,0,0); out[:,1]=0; out/=np.maximum(np.linalg.norm(out,axis=1),1e-9)[:,None]
    B=np.cross(T,out); B/=np.maximum(np.linalg.norm(B,axis=1),1e-9)[:,None]
    W=w*np.clip(1.15-np.linspace(0,1,n)**2,.05,1)
    L=P-B*W[:,None]; M=P+out*(W*.45)[:,None]; R=P+B*W[:,None]
    v=np.concatenate([L,M,R]); f=[]
    for i in range(n-1):
        for a,b in ((0,n),(n,2*n)):
            f+=[[a+i,b+i,b+i+1],[a+i,b+i+1,a+i+1]]
    c=np.concatenate([np.tile(col*.6,(n,1)),np.tile(col*1.25,(n,1)),np.tile(col*.6,(n,1))])
    return v,np.array(f),c
def make_hair():
    Vs,Fs,Cs=[],[],[]; base=0
    def add(v,f,c):
        nonlocal base
        Vs.append(v);Fs.append(f+base);Cs.append(c);base+=len(v)
    crown=HC+V(0,.205,-.01)
    def strand(phi,end_y,off,w,part=0,curl=0,shade=1):
        # phi: 0 = лицо, pi = затылок
        N=24
        t=np.linspace(0,1,N)
        sh=np.sin(phi); ch=np.cos(phi)
        x=sh*np.minimum(t*3.2,1)*.168 + part*(1-np.minimum(t*3,1))*.02
        z=ch*np.minimum(t*3.2,1)*.178-.01
        y=np.where(t<.3,.205-(t/.3)**2*.19,.015-(t-.3)/.7*(2.035-end_y))
        x=x*(1+np.clip(t-.45,0,1)*.45)+np.sin(t*9+phi*5)*curl*t
        z=z*(1-np.clip(t-.4,0,1)*.25)+np.cos(t*7+phi*3)*curl*t
        P=push(np.column_stack([x,y,z])+V(0,HC[1],HC[2]),off)
        P[1:-1]=(P[:-2]+2*P[1:-1]+P[2:])/4
        add(*ribbon(P,w,V(13,19,24)*shade*(1+.25*rng.random())))
    for i in range(130):
        phi=rng.uniform(.78,2*np.pi-.90)
        back=abs(phi-np.pi)<1.3
        strand(phi,rng.uniform(1.05,1.55) if back else rng.uniform(1.25,1.75),rng.uniform(.003,.022),rng.uniform(.008,.019),curl=rng.uniform(.0,.014))
    # пробор и пряди поперёк лица: правый глаз виден, левый почти закрыт
    for phi in np.linspace(.34,.78,12):
        strand(phi+rng.uniform(-.03,.03),rng.uniform(1.45,1.8),rng.uniform(.006,.016),rng.uniform(.005,.012),curl=.006)
    for phi in np.linspace(-.92,-.70,8):
        strand(phi,rng.uniform(1.4,1.75),rng.uniform(.006,.016),rng.uniform(.006,.012),curl=.006)
    for phi in (.27,-.60):   # тонкие прядки у лица
        strand(phi,rng.uniform(1.62,1.75),.012,.003,curl=.008,shade=1.2)
    v=np.concatenate(Vs);f=np.concatenate(Fs);c=np.concatenate(Cs)
    hair=paint(trimesh.Trimesh(v,f,process=False),c)
    def cap_(p):
        d=ell(HC+V(0,.045,-.022),(.160,.180,.178))(p)
        face=ell(HC+V(0,-.05,.14),(.108,.180,.135))(p)
        return smax(smax(d,-face,.012),(HC[1]-.07)-p[:,1],.02)
    cp=mesh(cap_,HC+V(-.19,-.11,-.23),HC+V(.19,.26,.19),.007,1800)
    paint(cp,V(11,17,22)*(1+.3*noise(cp.vertices*V(5,1,5),12,9))[:,None])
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
    open('webapp/her.glb','wb').write(sc.export(file_type='glb',include_normals=True))
    print({k:len(g.faces) for k,g in sc.geometry.items()})
