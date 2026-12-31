"""Модель Матвеича -> webapp/him2.glb. Запуск из корня: python3 tools/make_him.py
Помощники (поля расстояний, сетки, кисти) берутся из make_her.py."""
src=open('tools/make_her.py',encoding='utf-8').read()
exec(src[:src.index('# ---------- голова')])
exec(src[src.index('# ---------- кисть'):src.index('# ---------- руки (в координатах плеча)')])
rng=np.random.default_rng(1996)
HC=V(0,1.665,.015)
SKIN=V(176,128,104); GREY=V(176,176,170); COAT=V(96,74,40); CAP=V(38,54,66)

def box_(c,r,rad):
    c,r=V(*c),V(*r)
    def f(p):
        q=np.abs(p-c)-r+rad
        return np.linalg.norm(np.maximum(q,0),axis=1)+np.minimum(q.max(1),0)-rad
    return f
def union(p,first,rest,k):
    d=first(p)
    for g in rest: d=smin(d,g(p),k)
    return d

# ---------- лицо
def head_sdf(p):
    q=p-HC
    d=union(q,ell((0,.018,-.012),(.100,.122,.108)),[ell((0,-.045,.018),(.082,.082,.084))],.04)
    for s in (-1,1):
        d=smin(d,ell((s*.055,-.022,.062),(.032,.026,.028))(q),.030)        # скулы
        d=smin(d,cap((s*.010,.040,.092),(s*.064,.036,.072),.014,.010)(q),.020)  # надбровья
        d=smax(d,-ell((s*.037,.012,.108),(.024,.015,.026))(q),.014)        # глазницы
        d=smin(d,ell((s*.103,-.002,-.005),(.014,.032,.022))(q),.008)       # уши
        d=smax(d,-ell((s*.117,-.002,.002),(.008,.019,.012))(q),.004)
    d=smin(d,cap((0,.022,.096),(0,-.026,.124),.010,.017)(q),.014)          # нос
    for s in (-1,1): d=smin(d,ell((s*.014,-.030,.112),(.012,.011,.012))(q),.010)
    d=smin(d,cap((0,-.07,-.02),(0,-.20,-.02),.060,.062)(q),.035)           # шея
    return d
def head_col(p,occ):
    q=p-HC; c=SKIN*(1+.07*noise(p,30,2))[:,None]
    red=near(q,(0,-.026,.128),(.022,.020,.024))+near(q,(.058,-.020,.085),(.022,.018,.03))+near(q,(-.058,-.020,.085),(.022,.018,.03))
    c=c+np.clip(red,0,1)[:,None]*V(20,-10,-10)
    lines=np.zeros(len(q))
    for y in (.062,.075,.087):                                              # морщины на лбу
        lines+=np.exp(-((q[:,1]-y-.0025*np.sin(q[:,0]*70))/.0022)**2)*np.clip(1-(q[:,0]/.06)**2,0,1)*(q[:,2]>.05)
    for s in (-1,1):
        for k in (-1,0,1):                                                  # «гусиные лапки»
            x=q[:,0]*s-.060
            lines+=np.exp(-((q[:,1]-.010-k*.006-k*x*.45)/.0016)**2)*((x>0)&(x<.022)&(q[:,2]>.04))
        lines+=near(q,(s*.038,-.008,.092),(.018,.0035,.03))                # мешки под глазами
    c*=(1-.24*np.clip(lines,0,1))[:,None]
    for s in (-1,1): c*=(1-.25*near(q,(s*.037,.014,.090),(.022,.014,.03)))[:,None]
    return c*occ[:,None]
def make_eyes():
    out=[]
    for s in (-1,1):
        cen=HC+V(s*.037,.011,.0755)
        e=trimesh.creation.icosphere(subdivisions=4,radius=.0135); e.apply_translation(cen)
        d=(e.vertices-cen)/.0135; a=np.arccos(np.clip(d@V(-s*.03,-.02,1)/np.linalg.norm(V(.03,.02,1)),-1,1))
        col=np.tile(V(190,184,172),(len(d),1)); col[a<.46]=V(92,118,130); col[a<.21]=V(8,8,10)
        col*=(1-.45*np.clip(d[:,1]-.1,0,1))[:,None]
        out.append(paint(e,col))
        b=trimesh.creation.icosphere(subdivisions=2,radius=.0017); b.apply_translation(cen+V(-.004,.003,.0136))
        out.append(paint(b,np.tile(V(250,250,245),(len(b.vertices),1))))
        def lid(upper,cen=cen,s=s):       # тяжёлые веки: полусфера с вырезом-щёлкой
            def f(p):
                q=p-cen
                shell=np.abs(np.linalg.norm(q,axis=1)-.0152)-.0022
                edge=(.0038 if upper else -.0056)-.0024*(q[:,0]/.013)**2*(1 if upper else -1)
                return smax(smax(shell,(edge-q[:,1]) if upper else (q[:,1]-edge),.0015),-q[:,2]+.004,.002)
            return f
        for upper in (True,False):
            m=mesh(lid(upper),cen-.02,cen+.02,.00085,900)
            col=head_col(m.vertices,np.full(len(m.vertices),.92))
            col[np.abs(m.vertices[:,1]-cen[1]-(.004 if upper else -.0056))<.0016]*=.62
            out.append(paint(m,col))
    return out
# ---------- борода, усы, брови, волосы
def strands(p,a=190,depth=.0028):
    w=p[:,0]+.006*np.sin(p[:,1]*60+p[:,2]*40)
    return np.sin(w*a*2)*np.sin((p[:,2]+p[:,0]*.6)*a*1.3)*depth
def hair_col(p,occ,base,seed):
    s=noise(p*V(5,1,5),34,seed)
    return np.clip(base*(1+.22*s)[:,None],0,235)*occ[:,None]
def beard_sdf(p):
    q=p-HC
    d=union(q,ell((0,-.108,.046),(.074,.060,.052)),[ell((0,-.160,.052),(.048,.058,.036)),
        ell((-.058,-.072,.040),(.028,.050,.042)),ell((.058,-.072,.040),(.028,.050,.042)),
        cap((-.092,-.010,.012),(-.070,-.072,.040),.011,.022),cap((.092,-.010,.012),(.070,-.072,.040),.011,.022)],.028)
    d=smax(d,-ell((0,-.077,.125),(.030,.010,.040))(q),.008)     # щель рта
    return d+strands(p)*np.clip((-q[:,1]-.03)/.04,0,1)
def stache_sdf(p):
    q=p-HC; d=None
    for s in (-1,1):
        a=cap((s*.004,-.050,.122),(s*.034,-.063,.112),.015,.012)(q)
        a=smin(a,cap((s*.034,-.063,.112),(s*.062,-.092,.082),.012,.004)(q),.008)
        d=a if d is None else smin(d,a,.006)
    return d+strands(p,240,.0016)
def brow_sdf(p):
    q=p-HC; d=None
    for s in (-1,1):
        a=cap((s*.012,.034,.108),(s*.040,.044,.102),.0058,.0078)(q)
        a=smin(a,cap((s*.040,.044,.102),(s*.070,.033,.078),.0078,.003)(q),.006)
        d=a if d is None else np.minimum(d,a)
    return d+strands(p,300,.0014)
def backhair_sdf(p):
    q=p-HC
    d=np.abs(ell((0,.010,-.020),(.108,.125,.110))(q))-.009
    d=smax(d,q[:,2]+.004-.25*np.abs(q[:,0]),.012)
    for k in (-1,1): d=smax(d,-ell((k*.108,.0,.004),(.026,.040,.030))(q),.006)   # уши открыты
    d=smax(d,smax(q[:,1]-.075,-.095-q[:,1],.01),.01)
    return d+strands(p,170,.0024)
def capsdf(p):
    q=p-HC
    d=ell((0,.060,-.020),(.116,.102,.122))(q)
    brim=.052+.22*q[:,2]
    d=smax(d,brim-q[:,1],.006)
    a=np.arctan2(q[:,0],q[:,2]+.02)
    d=d-.0022*np.cos(a*46)
    roll=np.abs(ell((0,.070,-.016),(.114,.100,.121))(q))-.008
    roll=smax(roll,np.abs(q[:,1]-brim-.014)-.017,.006)-.0018*np.cos(a*46)
    return smin(d,roll,.006)
def make_head():
    m=mesh(head_sdf,HC+V(-.14,-.24,-.14),HC+V(.14,.16,.16),.0030,11000)
    parts=[paint(m,head_col(m.vertices,ao(head_sdf,m)))]+make_eyes()
    for sdf,lo,hi,step,tri,base,seed in ((beard_sdf,V(-.13,-.24,-.03),V(.13,.03,.13),.0026,8000,GREY,4),
            (stache_sdf,V(-.09,-.12,.06),V(.09,-.02,.15),.0018,2600,GREY*1.08,5),
            (brow_sdf,V(-.09,.01,.06),V(.09,.07,.13),.0015,1600,GREY*.92,6),
            (backhair_sdf,V(-.14,-.12,-.15),V(.14,.10,.04),.0036,3800,GREY*.82,7),
            (capsdf,V(-.14,.0,-.16),V(.14,.19,.13),.0032,7000,CAP,8)):
        m=mesh(sdf,HC+lo,HC+hi,step,tri)
        col=hair_col(m.vertices,ao(sdf,m,(.006,.014,.03)),base,seed) if seed<8 else base*(ao(sdf,m)*(1+.09*noise(m.vertices,90,8)))[:,None]
        parts.append(paint(m,col))
    return trimesh.util.concatenate(parts)

# ---------- тулуп, ноги, сапоги
def coat_sdf(p):
    x,y,z=p[:,0],p[:,1],p[:,2]
    w=np.interp(y,[.55,.72,1.05,1.25,1.40,1.52],[.215,.195,.165,.195,.215,.13])
    d_=np.interp(y,[.55,.72,1.05,1.25,1.40,1.52],[.165,.148,.130,.150,.130,.085])
    d=(np.sqrt((x/w)**2+(z/d_)**2)-1)*d_
    d=smax(d,smax(y-1.50,.57-y,.015),.03)
    d=smin(d,ell((0,1.420,-.012),(.235,.095,.115))(p),.06)
    fold=np.sin(np.arctan2(x,z)*11+y*5)*np.clip((.95-y)/.35,0,1)*.007
    d=d+fold+.0035*noise(p,22,12)*np.exp(-((y-1.05)/.14)**2)
    collar=np.abs((np.sqrt((x/1.0)**2+(z+.005)**2)-.083))-.016-.004*(z<0)
    collar=smax(collar,np.abs(y-1.525-.028*np.clip(-z/.08,-.6,1))-.040,.012)
    return smin(d,collar,.018)
def sleeve_sdf(s):
    sh=V(s*.185,1.415,-.012); el=V(s*.282,1.135,-.030); wr=V(s*.292,.875,.020)
    def f(p):
        d=cap(sh,el,.064,.050)(p)
        d=smin(d,cap(el,wr,.050,.046)(p),.018)
        d=d+.003*np.sin(p[:,1]*120+p[:,2]*30)*np.exp(-((p[:,1]-el[1])/.07)**2)
        d=smin(d,cap(wr+V(0,.035,-.006),wr,.053,.053)(p),.004)    # обшлаг
        return smax(d,wr[1]-.004-p[:,1],.005)
    return f,wr
def torso_sdf(p):
    """тулуп вместе с рукавами: одна поверхность, плечи без швов и «шаров»"""
    d=coat_sdf(p)
    d=d+.0035*np.exp(-((p[:,0]+.018-.0035*np.sin(p[:,1]*9))/.0055)**2)*(p[:,2]>0)*(p[:,1]<1.47)   # запах — настоящая канавка
    for s in (-1,1): d=smin(d,sleeve_sdf(s)[0](p),.035)
    return d
def make_body():
    m=mesh(torso_sdf,(-.39,.53,-.22),(.39,1.60,.22),.0058,21000)
    p=m.vertices
    col=COAT*(ao(torso_sdf,m,(.015,.04,.08))*(1+.09*noise(p,16,13)+.04*noise(p,70,14)))[:,None]
    groove=np.exp(-((p[:,0]+.018-.0035*np.sin(p[:,1]*9))/.009)**2)*(p[:,2]>0)*(p[:,1]<1.47)
    col*=(1-.30*groove)[:,None]
    col[(p[:,1]<.64)]*=.76                                             # мокрый подол
    parts=[paint(m,col)]
    for y in (1.36,1.22,1.08,.94):
        hit=coat_front(.012,y)
        b=trimesh.creation.icosphere(subdivisions=2,radius=.017); b.apply_scale((1,1,.45)); b.apply_translation((.012,y,hit+.004))
        parts.append(paint(b,np.tile(V(34,28,22),(len(b.vertices),1))))
    for s in (-1,1):
        f,wr=sleeve_sdf(s)
        h=make_hand(s,wr+V(-s*.002,.012,.002),40+s)
        h.apply_translation(-wr); h.apply_scale(1.02); h.apply_translation(wr)
        v=h.vertices
        col=SKIN*.94*(1+.08*noise(v,45,20+s)+.05*noise(v,140,21))[:,None]
        col*=(1-.18*np.clip((wr[1]-.11-v[:,1])/.07,0,1))[:,None]+0; col[:,0]*=1+.05*np.clip((wr[1]-.12-v[:,1])/.06,0,1)
        parts.append(paint(h,col))
        leg=lambda p,s=s: smin(cap((s*.095,.66,-.01),(s*.105,.34,.0),.083,.064)(p),cap((s*.105,.36,.0),(s*.108,.10,-.005),.064,.058)(p),.02)
        l=mesh(leg,(min(0,s*.21),.04,-.11),(max(0,s*.21),.76,.10),.007,2000)
        lc=V(44,44,48)*(ao(leg,l)*(1+.08*noise(l.vertices,30,22)))[:,None]; lc[l.vertices[:,1]<.36]=V(24,27,24)*1.0
        parts.append(paint(l,lc))
        boot=lambda p,s=s: smax(smin(ell((s*.108,.062,.045),(.070,.062,.130))(p),cap((s*.108,.27,-.008),(s*.108,.07,-.004),.069,.064)(p),.035),.012-p[:,1],.006)
        bt=mesh(boot,(s*.108-.10,0,-.12),(s*.108+.10,.35,.20),.0055,1800)
        bc=V(30,36,30)*(ao(boot,bt)*(1+.08*noise(bt.vertices,40,23)))[:,None]; bc[bt.vertices[:,1]<.035]*=.5
        bc[np.abs(bt.vertices[:,1]-.265)<.012]*=1.5
        parts.append(paint(bt,bc))
    return trimesh.util.concatenate(parts)
def coat_front(x,y):
    lo,hi=0.0,.3
    for _ in range(24):
        m=(lo+hi)/2
        if coat_sdf(V([x,y,m]))[0]<0: lo=m
        else: hi=m
    return lo

# ---------- сидячая поза (для лодки): верх тот же, ниже пояса колени вперёд, кисти на коленях
DY=-.32
def make_sit():
    up=lambda p: smax(coat_sdf(p-V(0,DY,0)), (.73+DY)-p[:,1], .03)
    arms=[]
    for s in (-1,1):
        sh=V(s*.185,1.415+DY,-.012); el=V(s*.285,.80,.035); wr=V(s*.165,.672,.235); d_=(wr-el)/np.linalg.norm(wr-el)
        def f(p,sh=sh,el=el,wr=wr,d_=d_):
            d=cap(sh,el,.064,.050)(p); d=smin(d,cap(el,wr,.050,.046)(p),.018)
            d=smin(d,cap(wr-d_*.035,wr,.053,.053)(p),.004)
            return smax(d,(p-wr)@d_-.004,.005)
        arms.append((f,wr,s))
    def coat(p):
        d=up(p)
        for s in (-1,1):
            d=smin(d,cap((s*.085,.485,-.02),(s*.135,.535,.33),.100,.078)(p),.075)   # бёдра под тулупом
        d=d+.0035*np.exp(-((p[:,0]+.018)/.0055)**2)*(p[:,2]>0)*(p[:,1]>.62)
        for f,_,_ in arms: d=smin(d,f(p),.030)
        return d
    m=mesh(coat,(-.37,.33,-.22),(.37,1.30,.46),.0062,21000)
    p=m.vertices
    col=COAT*(ao(coat,m,(.015,.04,.08))*(1+.09*noise(p,16,13)+.04*noise(p,70,14)))[:,None]
    col*=(1-.30*np.exp(-((p[:,0]+.018)/.009)**2)*(p[:,2]>0)*(p[:,1]>.62))[:,None]
    parts=[paint(m,col)]
    for y in (1.36,1.22,1.08):
        b=trimesh.creation.icosphere(subdivisions=2,radius=.017); b.apply_scale((1,1,.45)); b.apply_translation((.012,y+DY,coat_front(.012,y)+.004))
        parts.append(paint(b,np.tile(V(34,28,22),(len(b.vertices),1))))
    for f,wr,s in arms:
        h=make_hand(s,V(0,0,0),40+s)
        T1=trimesh.transformations.rotation_matrix(np.radians(-78),[1,0,0]); T2=trimesh.transformations.rotation_matrix(np.radians(90*s),[0,0,1])
        h.apply_transform(T2@T1); h.apply_translation(wr+V(0,0,-.006))
        v=h.vertices
        parts.append(paint(h,SKIN*.94*(1+.08*noise(v,45,20+s)+.05*noise(v,140,21))[:,None]))
        knee=V(s*.135,.53,.34); ankle=V(s*.15,.11,.40)
        leg=lambda q,k=knee,a=ankle: cap(k,a,.070,.056)(q)
        l=mesh(leg,(min(0,s*.25),.04,.26),(max(0,s*.25),.62,.48),.007,1500)
        lc=V(24,27,24)*(1+.08*noise(l.vertices,30,22))[:,None]; parts.append(paint(l,lc))
        boot=lambda q,s=s: smax(smin(ell((s*.15,.062,.45),(.070,.062,.125))(q),cap((s*.15,.22,.40),(s*.15,.07,.40),.068,.064)(q),.035),.012-q[:,1],.006)
        bt=mesh(boot,(s*.15-.1,0,.30),(s*.15+.1,.30,.60),.006,1400)
        bc=V(30,36,30)*(ao(boot,bt)*(1+.08*noise(bt.vertices,40,23)))[:,None]; bc[bt.vertices[:,1]<.035]*=.5
        parts.append(paint(bt,bc))
    return trimesh.util.concatenate(parts)

body=make_body(); head=make_head(); sit=make_sit()
head.apply_translation(-V(0,1.50,0))       # голова вращается вокруг шеи
sc=trimesh.Scene(); sc.add_geometry(body,node_name='body',geom_name='body'); sc.add_geometry(head,node_name='head',geom_name='head')
sc.add_geometry(sit,node_name='sit',geom_name='sit')
open('webapp/him2.glb','wb').write(sc.export(file_type='glb',include_normals=False))
print('faces',len(body.faces),len(head.faces))
