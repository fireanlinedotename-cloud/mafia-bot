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
def head_sdf(p,sockets=True):
    q=p-HC
    def E(c,r): return ell(c,r)(q)
    d=E((0,.035,-.015),(.150,.175,.165))
    d=smin(d,E((0,-.045,.035),(.116,.126,.118)),.06)          # нижняя часть лица
    d=smin(d,E((0,-.142,.088),(.034,.028,.038)),.04)         # подбородок
    for s in (-1,1):
        d=smin(d,E((s*.070,-.040,.096),(.038,.028,.034)),.05) # скулы
        d=smax(d,-E((s*.056,.014,.172),(.036,.026,.040)),.03) # глазницы
    for s in (-1,1): d=smin(d,cap((s*.080,.044,.116),(s*.022,.046,.142),.008,.010)(q),.035)
    d=smin(d,cap((0,.030,.140),(0,-.042,.168),.008,.012)(q),.018)  # нос
    for s in (-1,1): d=smin(d,E((s*.012,-.045,.155),(.010,.009,.011)),.012)
    d=smin(d,E((0,-.094,.128),(.046,.032,.028)),.03)         # подложка под губы (сами губы отдельно)
    for s in (-1,1) if sockets else ():          # сквозной вырез под веки: их сетка закрывает его целиком
        oval=(np.hypot((q[:,0]-s*EX)/.0295,(q[:,1]-EY-.001)/.0230)-1)*.0230
        d=np.maximum(d,-np.maximum(oval,.085-q[:,2]))   # гнездо под глаз (веки отдельно)
    d=smin(d,cap((0,-.09,-.028),(0,-.25,-.048),.061,.045)(q),.05)  # шея
    return d
def face_colors(q,p,occ):
    """цвет кожи лица: q относительно центра головы, p — в мире. Общий для головы, век и губ, чтобы не было швов"""
    c=SKIN*(1+.04*noise(p,14,5))[:,None]
    vein=np.clip(1-np.abs(noise(p,26,6))*7,0,1)*np.clip(noise(p,9,7),0,1)
    c=(c-vein[:,None]*V(38,30,8))
    for s in (-1,1):
        k=near(q,(s*.057,.010,.135),(.036,.028,.05)); c=c*(1-.42*k[:,None])+V(44,34,56)*(.42*k[:,None])
        k=near(q,(s*.054,-.020,.135),(.028,.012,.05)); c-=k[:,None]*V(20,28,14)
    brow=np.zeros(len(q))
    for s in (-1,1):
        x=(q[:,0]*s-.018)/.062                                    # 0 у переносицы, 1 у виска
        line=.040+.010*np.sin(np.clip(x,0,1)*2.3)
        brow+=np.exp(-((q[:,1]-line)/.0042)**2)*np.clip(x*6,0,1)*np.clip((1-x)*3,0,1)*(q[:,2]>.08)
    brow*=np.clip(.75+.5*noise(p*V(5,1,1),60,8),0,1)
    c=c*(1-.7*brow[:,None])+V(34,38,40)*(.7*brow[:,None])
    return c*occ[:,None]
def face_z(x,y,sockets=True):
    """поверхность лица спереди: z по (x,y), всё относительно центра головы"""
    n=len(x); lo=np.full(n,.06); hi=np.full(n,.26)
    for _ in range(26):
        m=(lo+hi)/2; inside=head_sdf(HC+np.column_stack([x,y,m]),sockets)<0
        lo=np.where(inside,m,lo); hi=np.where(inside,hi,m)
    return lo
def grid(Q,closed=False):
    """сетка из рядов точек [ряд][точка][xyz] → вершины и треугольники лицом вперёд (+z)"""
    R,N=Q.shape[:2]; f=[]
    for i in range(R-1):
        for j in range(N if closed else N-1):
            a,b=i*N+j,i*N+(j+1)%N; f+=[[a,b,b+N],[a,b+N,a+N]]
    v=Q.reshape(-1,3); f=np.array(f)
    t=v[f]; nz=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,2].sum()
    return v,(f if nz>0 else f[:,::-1])
ER=.0215; EX=.052; EY=.012; EZ=.113      # глазное яблоко
HW=.0188                                  # половина ширины разреза
def opening(s,t):
    """миндалевидный разрез глаза; t: 0 — внешний угол, pi/2 — верх"""
    x=np.cos(t); y=np.sin(t)
    y=np.where(y>0,.0068*np.abs(y)**.95,-.0056*np.abs(y)**1.15)+.0022*x      # внешний угол чуть выше
    return s*(EX+HW*x), EY+y
def eye_front(dx,dy,lift):
    return EZ+np.sqrt(np.maximum((ER+lift)**2-dx**2-dy**2,(ER*.45)**2))
def make_lids(s):
    t=np.linspace(0,2*np.pi,72,endpoint=False)
    ix,iy=opening(s,t)
    ox=s*(EX+.036*np.cos(t)); oy=EY+.001+np.where(np.sin(t)>0,.030,.029)*np.sin(t)
    rows=[np.column_stack([ix,iy,eye_front(ix-s*EX,iy-EY,-.0015)])]   # кромка уходит к яблоку
    up=np.clip(np.sin(t),0,1); Qs=np.linspace(0,1,13)
    for q in Qs:
        x=ix+(ox-ix)*q; y=iy+(oy-iy)*q
        w=np.clip(q/.80,0,1); w=w*w*(3-2*w)
        zs=eye_front(x-s*EX,y-EY,.0021); zf=face_z(x,y,False)+.0006
        z=zs*(1-w)+np.maximum(zf,zs-.004)*w
        z-=.0012*np.exp(-((q-.46)/.085)**2)*up                        # складка верхнего века
        z+=.0010*np.exp(-((q-.2)/.13)**2)
        rows.append(np.column_stack([x,y,z]))
    v,f=grid(np.array(rows),closed=True); P=v+HC
    m=trimesh.Trimesh(P,f,process=False)
    occ=ao(lambda p:head_sdf(p,False),m); qq=np.concatenate([[0],Qs])[:,None]*np.ones(len(t))
    qq=qq.reshape(-1); tt=np.tile(t,len(Qs)+1); top=np.clip(np.sin(tt)*2,0,1)
    blend=np.clip((qq-.3)/.5,0,1)
    c=face_colors(v,P,occ*blend+(1-blend)*.95)
    lash=np.clip(1-qq/.10,0,1)*(.35+.6*top); c=c*(1-lash[:,None])+V(22,18,24)*lash[:,None]
    water=np.clip(1-qq/.12,0,1)*(1-top); c=c*(1-.5*water[:,None])+V(120,92,104)*(.5*water[:,None])
    crease=np.exp(-((qq-.46)/.07)**2)*top; c*=(1-.28*crease[:,None])
    parts=[paint(m,c)]
    # ресницы: верхние длиннее, загнуты вперёд и к виску
    V_,F_,base=[],[],0
    for k,a in enumerate(np.linspace(.22,np.pi-.3,30)):
        x,y=opening(s,np.array([a])); x,y=x[0],y[0]
        p0=V(x,y,eye_front(x-s*EX,y-EY,.0022))
        L=(.0058+.0034*np.sin(a))*rng.uniform(.7,1.15)
        d=V(s*np.cos(a)*.55,.55,.75); d/=np.linalg.norm(d)
        p1=p0+d*L*.55; p2=p1+(d+V(0,.55,-.1))*L*.45
        side=V(s*np.sin(a),-np.cos(a)*.5,0)*.00045
        V_+=[p0-side,p0+side,p1-side*.6,p1+side*.6,p2]
        F_+=[[base+i for i in tri] for tri in ((0,1,3),(0,3,2),(2,3,4))]; base+=5
    lm=trimesh.Trimesh(V(*V_)+HC,np.array(F_),process=False)
    parts.append(paint(lm,np.tile(V(9,10,13),(len(V_),1))))
    return parts
def make_eye(s):
    """яблоко кольцами вокруг взгляда: радужка и зрачок получаются ровными кругами"""
    th=np.concatenate([np.linspace(0,.62,26),np.linspace(.66,2.0,12)]); ph=np.linspace(0,2*np.pi,48,endpoint=False)
    bulge=1+.05*np.clip(1-(th/.46)**2,0,1)                       # роговица выпуклая
    rows=np.array([np.column_stack([np.sin(a)*np.cos(ph),np.sin(a)*np.sin(ph),np.full(48,np.cos(a))])*ER*b for a,b in zip(th,bulge)])
    v,f=grid(rows,closed=True)
    A=np.repeat(th,48); F=np.tile(ph,len(th))
    white=V(150,156,150)*(1-.25*np.clip((A-.5)/.7,0,1))[:,None]
    red=np.clip(np.sin(F*11+A*9)*np.sin(F*5+1.3)-.55,0,1)*np.clip((A-.55)/.3,0,1)
    c=white-red[:,None]*V(10,55,55)
    R_=.43; iris=A<R_
    ray=.5+.3*np.sin(F*23)+.2*np.sin(F*41+A*30)
    ic=V(62,86,88)*(.62+.75*ray)[:,None]*(.55+.8*np.clip(A/R_,0,1))[:,None]
    c[iris]=ic[iris]
    limb=np.exp(-((A-R_)/.035)**2)[:,None]; c=c*(1-.85*limb)+V(14,20,24)*(.85*limb)
    c[A<.165]=V(2,3,4)
    c*=(1-.45*np.clip((v[:,1]/ER-.05)/.28,0,1))[:,None]            # тень от верхнего века
    # взгляд: чуть к переносице и вниз
    ax,ay=-s*.04,-.035
    Ry=V([np.cos(ax),0,np.sin(ax)],[0,1,0],[-np.sin(ax),0,np.cos(ax)])
    Rx=V([1,0,0],[0,np.cos(ay),np.sin(ay)],[0,-np.sin(ay),np.cos(ay)])
    d=Rx@Ry
    v=v@d.T
    eye=trimesh.Trimesh(v+HC+V(s*EX,EY,EZ),f,process=False); paint(eye,c)
    # два блика: живой взгляд
    out=[eye]
    for ox,oy,r in ((-.0042,.0030,.00165),(.0030,-.0034,.0007)):
        b=trimesh.creation.icosphere(subdivisions=2,radius=r)
        b.apply_scale((1,1,.35)); g=V(ox,oy,0)+d@V(0,0,ER*1.045)
        b.apply_translation(HC+V(s*EX,EY,EZ)+g); out.append(paint(b,np.tile(V(245,250,240),(len(b.vertices),1))))
    return out
LW=.0300
def make_lips():
    U=np.linspace(-1,1,73); x=LW*U; k=1-U**2
    mid=-.0945+.0016*np.cos(U*2.4)-.0008*np.exp(-(U/.17)**2)     # линия смыкания
    gap=.0019*np.clip(k,0,1)**1.4
    hu=.0092*np.clip(k,0,1)**.55*(1-.24*np.exp(-(U/.15)**2)+.10*np.exp(-((np.abs(U)-.30)/.17)**2))   # лук купидона
    hl=.0122*np.clip(k,0,1)**.62
    parts=[]
    def zf(y): return face_z(x,y)
    for upper in (True,False):
        inner=mid+(gap/2 if upper else -gap/2); h=hu if upper else -hl
        rows=[]; Vv=np.linspace(-.16,1.22,26)               # 0 — линия рта, 1 — контур, дальше — сход в кожу
        for t in Vv:
            y=inner+h*t; tc=np.clip(t,0,1)
            amp=(.0046 if upper else .0056)*np.clip(k,0,1)**.45
            z=zf(y)+.0007+amp*np.sin(np.pi*(tc*.84+.08))**.75*(1 if upper else 1-.10*np.exp(-(U/.09)**2))
            z-=np.clip(-t/.16,0,1)*.006
            z=np.where(t>1,zf(y)+.0007-(t-1)*.007,z)
            rows.append(np.column_stack([x,y,z]))
        v,f=grid(np.array(rows)); P=v+HC; m=trimesh.Trimesh(P,f,process=False)
        t=np.repeat(Vv,len(U)); u=np.tile(U,len(Vv))
        skin=face_colors(v,P,ao(head_sdf,m,(.02,.04,.07))*.5+.5)
        base=(V(92,82,104) if upper else V(112,102,122))
        crack=np.clip(np.sin(u*46+np.sin(u*13)*2.2),0,1)**6*np.clip(np.sin(np.pi*np.clip(t,0,1)),0,1)
        col=base*(1-.20*crack)[:,None]
        col=col*(.62+.38*np.clip(t/.38,0,1))[:,None]                      # к линии рта темнее
        if not upper: col=col+(np.exp(-((t-.55)/.18)**2-((u-.08)/.30)**2)*46)[:,None]*V(1,1,1.1)   # мокрый блеск
        edge=np.clip((t-.42)/.68,0,1); edge=edge*edge*(3-2*edge)
        edge=np.maximum(edge,np.clip((np.abs(u)-.55)/.40,0,1))
        col=col*(1-edge)[:,None]+skin*edge[:,None]
        rim=np.exp(-((t-1.06)/.07)**2)*(1 if upper else 0); col=col+(rim*9)[:,None]   # светлый кант над губой
        parts.append(paint(m,col))
    # тёмная щель рта
    rows=[np.column_stack([x,y,zf(y)+.0012]) for y in (mid-gap/2-.0004,mid,mid+gap/2+.0004)]
    v,f=grid(np.array(rows)); m=trimesh.Trimesh(v+HC,f,process=False)
    fade=np.clip((np.abs(np.tile(U,3))-.62)/.30,0,1)[:,None]           # уголки рта тают в коже
    parts.append(paint(m,V(20,11,16)*(1-fade)+face_colors(v,v+HC,np.full(len(v),.8))*fade))
    return parts
def make_head():
    m=mesh(head_sdf,HC+V(-.19,-.33,-.21),HC+V(.19,.24,.21),.0034,17000)
    c=face_colors(m.vertices-HC,m.vertices,ao(lambda p:head_sdf(p,False),m))
    parts=[paint(m,blend_neck(c,m.vertices))]
    for s in (-1,1): parts+=make_eye(s)+make_lids(s)
    return trimesh.util.concatenate(parts+make_lips())

# ---------- платье: кольца по высоте + складки
def interp(y,tab,i): return PchipInterpolator([t[0] for t in tab],[t[i] for t in tab])(np.clip(y,tab[0][0],tab[-1][0]))
BODY=[(0,.50,.44,-.02),(.18,.40,.35,-.01),(.45,.27,.22,0),(.75,.205,.155,0),(.98,.190,.135,0),(1.18,.130,.100,0),
      (1.36,.158,.118,.01),(1.50,.178,.128,.015),(1.62,.195,.100,.0),(1.70,.192,.080,-.008),(1.755,.128,.078,-.01),(1.80,.062,.060,-.012),(1.84,.048,.048,-.015)]
def make_dress():
    NA,NY=128,100
    a=np.linspace(0,2*np.pi,NA,endpoint=False)
    front=np.clip(np.cos(a),0,1); back=np.clip(-np.cos(a),0,1)
    top=np.full(NA,1.44)                                             # выше — лиф по форме тела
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
    m=trimesh.Trimesh(P,np.array(F),process=False)
    ci=col
    # кожа под вырезом: ключицы и плечи
    def chest(p):         # одна форма и для кожи, и для лифа: внизу совпадает с юбкой
        y=np.clip(p[:,1],1.20,1.56); R_=interp(y,BODY,1); D_=interp(y,BODY,2); Z_=interp(y,BODY,3)
        d=(np.sqrt((p[:,0]/R_)**2+((p[:,2]-Z_)/D_)**2)-1)*D_
        d=smax(d,p[:,1]-1.575,.06)
        d=smin(d,ell((0,1.600,-.002),(.186,.092,.090))(p),.04)
        for x in (-1,1): d=smin(d,cap((x*.03,1.664,-.010),(x*.180,1.642,-.008),.046,.034)(p),.035)
        d=smin(d,cap((0,1.66,-.012),(0,1.755,-.008),.062,.048)(p),.045)
        # верх шеи повторяет шею головы один в один, чтобы на стыке не было черты
        d=smin(d,cap(HC+V(0,-.09,-.028),HC+V(0,-.25,-.048),.0605,.0446)(p),.012)
        for x in (-1,1):
            d=smin(d,cap((x*.02,1.650,.068),(x*.12,1.670,.046),.008,.008)(p),.022)
        return d
    def skin(p): return smax(chest(p),1.47-p[:,1],.02)
    b=mesh(skin,(-.26,1.44,-.15),(.26,1.89,.16),.0065,4500)
    def neckline(p):      # высота выреза: спереди глубже, на плечах платье закрывает всё
        side=np.clip((np.abs(p[:,0])-.025)/.135,0,1)**2
        front=np.clip(p[:,2]/.05+.5,0,1)
        return (1.625-.065*front)+side*(.115+.065*front)
    def bodice(p):
        off=.0006+.0052*np.clip((p[:,1]-1.39)/.13,0,1)
        return smax(smax(chest(p)-off,p[:,1]-neckline(p),.004),1.375-p[:,1],.002)
    q=mesh(bodice,(-.27,1.34,-.16),(.27,1.76,.17),.0048,7000)
    q.update_faces(q.triangles_center[:,1]>1.3775); q.remove_unreferenced_vertices()   # без донышка: нет кромки
    col=V(40,66,78)*(ao(bodice,q)*(1+.07*noise(q.vertices,9,3)))[:,None]
    col[neckline(q.vertices)-q.vertices[:,1]<.008]*=.8
    return trimesh.util.concatenate([paint(m,ci),paint(q,col)]), paint(b,blend_neck(skincol(b,ao(chest,b),11),b.vertices))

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
        top=V(-s*.046,-.032,-.004); delt=V(-s*.006,-.064,0)     # покатое плечо: от платья вниз в рукав
        d=cap(top,delt,.018,.040)(p)
        d=smin(d,cap(delt,el,.040,.029)(p),.025)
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
FC=V(0,-.02,.14); FR=(.148,.218,.170)     # вырез под лицо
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
    # линия лба: две завесы от прямого пробора к вискам и вниз
    for sg in (-1,1):
        for i in range(54):
            u=(i+rng.random())/54                                   # 0 — край лба, 1 — вглубь к макушке
            y0=.138+.052*u+rng.uniform(-.004,.004); x0=.008+sg*rng.uniform(.000,.007)
            p0=V(x0,y0,face_z(V(x0),V(y0),False)[0]-.0004)
            p1=V(sg*(.070+.030*u)+rng.uniform(-.008,.008),.112+.060*u+rng.uniform(-.012,.014),.150-.075*u)
            p2=V(sg*(.150+rng.uniform(-.006,.010)),.030+.060*u,.085-.085*u)
            p3=V(sg*(.160+rng.uniform(-.004,.026)),rng.uniform(-.40,-.22),.055-.085*u+rng.uniform(-.02,.02))
            t=np.linspace(0,1,22)[:,None]
            P=HC+(1-t)**3*p0+3*t*(1-t)**2*p1+3*t**2*(1-t)*p2+t**3*p3
            P[:,0]+=np.sin(t[:,0]*9+i)*.007*t[:,0]**2
            off=rng.uniform(.003,.010)
            P[1:]=push(P[1:],off); P[1:-1]=(P[:-2]+2*P[1:-1]+P[2:])/4
            w=rng.uniform(.0016,.0030) if u<.18 else rng.uniform(.0034,.0058)
            add(*ribbon(P,w*np.clip(t[:,0]*9,.3,1),V(12,18,23)*rng.uniform(.95,1.3)))
    v=np.concatenate(Vs);f=np.concatenate(Fs);c=np.concatenate(Cs)
    hair=paint(trimesh.Trimesh(v,f,process=False),c)
    def cap_(p):
        d=ell(CC,CR-.004)(p)
        face=ell(HC+FC,FR)(p)
        return smax(smax(d,-face,.012),(HC[1]-.07)-p[:,1],.02)
    cp=mesh(cap_,HC+V(-.19,-.11,-.23),HC+V(.19,.26,.19),.006,3200)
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
