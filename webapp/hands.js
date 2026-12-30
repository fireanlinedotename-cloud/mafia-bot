// Кисти «как в MiSide»: модель с 25 суставами (generic-hand из @webxr-input-profiles/assets, MIT),
// мультяшный свет, тёмный контур, предплечье с закатанным рукавом. Пальцы смыкаются, пока не коснутся предмета.
const Hands=(()=>{
const V3=(x,y,z)=>new THREE.Vector3(x,y,z),Q=()=>new THREE.Quaternion();
// свет «нарисован» в самом материале: фонарь в двух шагах от ладони не выжигает её до белого
const cap=(()=>{const c=document.createElement('canvas');c.width=c.height=128;const g=c.getContext('2d');
 g.fillStyle='#8d8290';g.fillRect(0,0,128,128);
 const blob=(x,y,r,col)=>{const k=g.createRadialGradient(x,y,r*.82,x,y,r);k.addColorStop(0,col);k.addColorStop(1,col.slice(0,7)+'00');g.fillStyle=k;g.beginPath();g.arc(x,y,r,0,7);g.fill()};
 blob(52,48,60,'#c4bcbc');blob(46,38,36,'#e6dfda');return new THREE.CanvasTexture(c)})();
const toon=(color,skin)=>new THREE.MeshMatcapMaterial({color,matcap:cap,skinning:!!skin,fog:false,toneMapped:false});// цвет рук не зависит от цветокоррекции сцены
function line(skin,w){const m=new THREE.MeshBasicMaterial({color:0x2a1210,side:THREE.BackSide,skinning:!!skin,toneMapped:false});
 m.onBeforeCompile=s=>{s.vertexShader=s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\ntransformed+=normalize(normal)*'+w.toFixed(5)+';')};
 m.customProgramCacheKey=()=>'line'+w;return m}
const SKIN=0xd9a27e,CLOTH=0x35566a,LINE=.0011;
// модель смотрит пальцами в -Y, ладонью в -X; переводим: пальцы -Z, ладонь -Y, большой -X
const fix=p=>V3(p.z,p.x,p.y);
const CHAINS=['thumb','index','middle','ring','pinky'];
const NAIL={thumb:.0044,index:.0048,middle:.0051,ring:.005,pinky:.0049};
const names=f=>f==='thumb'?['thumb-metacarpal','thumb-phalanx-proximal','thumb-phalanx-distal','thumb-tip']
 :['metacarpal','phalanx-proximal','phalanx-intermediate','phalanx-distal','tip'].map(n=>f+'-finger-'+n);

// предплечье и рукав — трубка по кривой: у запястья продолжает линию кисти и плавно уходит к локтю, стыка под углом нет
function tube(curve,up,prof,flatX,flatY,from){
 const N=26,P=[],I=[],len=curve.getLength(),rows=[];
 for(let s=from||prof[0][0];s<=prof[prof.length-1][0]+1e-6;s+=.004)rows.push(s);
 rows.forEach(s=>{let i=1;while(i<prof.length-1&&prof[i][0]<s)i++;const a=prof[i-1],b=prof[i],k=Math.max(0,Math.min(1,(s-a[0])/((b[0]-a[0])||1))),r=a[1]+(b[1]-a[1])*k*k*(3-2*k);
  const u=Math.min(1,s/len),c=curve.getPointAt(u),t=curve.getTangentAt(u),y=up.clone().addScaledVector(t,-up.dot(t)).normalize(),x=V3().crossVectors(y,t);
  for(let j=0;j<N;j++){const g=j/N*Math.PI*2,v=c.clone().addScaledVector(x,Math.cos(g)*r*flatX).addScaledVector(y,Math.sin(g)*r*flatY);P.push(v.x,v.y,v.z)}});
 for(let i=0;i<rows.length-1;i++)for(let j=0;j<N;j++){const a=i*N+j,b=i*N+(j+1)%N,c=a+N,d=b+N;I.push(a,b,c,b,d,c)}
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setIndex(I);g.computeVertexNormals();return g}
const FORE=[[0,.019],[.012,.0222],[.03,.0245],[.07,.03],[.13,.037],[.2,.042],[.34,.044]];
// край рукава скруглён валиком
const SLEEVE=[[.064,.0318],[.069,.0372],[.076,.0398],[.084,.039],[.1,.04],[.14,.043],[.21,.05],[.34,.054]];
function arm(){
 const g=new THREE.Group(),sm=toon(CLOTH);sm.side=THREE.DoubleSide;
 const M=[toon(SKIN),line(false,LINE),sm,line(false,LINE*.7)].map(m=>new THREE.Mesh(new THREE.BufferGeometry(),m));g.add(...M);
 g.shape=(back,elbow,up,long)=>{const slv=long?SLEEVE.slice(0,-1).concat([[.6,.062],[1.7,.095]]):SLEEVE;const p0=V3(0,0,0).addScaledVector(back,-.004),p1=back.clone().multiplyScalar(.045),p2=p1.clone().addScaledVector(elbow,.085),p3=p2.clone().addScaledVector(elbow,long?1.6:.24),
   c=new THREE.CubicBezierCurve3(p0,p1,p2,p3);
  [tube(c,up,FORE,1.12,.8),tube(c,up,FORE,1.12,.8,.028),tube(c,up,slv,1.08,.92),tube(c,up,slv,1.08,.92)].forEach((geo,i)=>{M[i].geometry.dispose();M[i].geometry=geo;M[i].frustumCulled=false})};
 return g}

// ложбинки между костяшками и чуть более светлые вершины самих костяшек: красим вершины в позе покоя
function shade(skin,at){
 const g=skin.geometry.clone(),n=g.attributes.position.count,col=new Float32Array(n*3),v=V3(),W=skin.userData.wrist;
 const F=['index','middle','ring','pinky'].map(f=>['phalanx-proximal','phalanx-intermediate'].map(j=>at(f+'-finger-'+j)).concat(at(f+'-finger-metacarpal')));
 const seg=(p,a,b)=>{const ab=b.clone().sub(a),t=Math.max(0,Math.min(1,p.clone().sub(a).dot(ab)/ab.lengthSq()));const c=a.clone().addScaledVector(ab,t);return{d:Math.hypot(p.x-c.x,p.z-c.z),h:p.y-c.y}};
 for(let i=0;i<n;i++){v.fromBufferAttribute(g.attributes.position,i);skin.boneTransform(i,v);v.applyMatrix4(skin.matrixWorld).sub(W);const p=fix(v);
  let dark=0,light=0;
  for(let k=0;k<3;k++){const A=F[k],B=F[k+1],m=j=>A[j].clone().add(B[j]).multiplyScalar(.5);
   for(const [a,b,w] of [[m(2).lerp(m(0),.45),m(0),1],[m(0),m(1),.9]]){const r=seg(p,a,b);if(r.h>0)dark=Math.max(dark,w*Math.max(0,1-r.d/.0062))}}
  F.forEach(f=>{const d=p.distanceTo(f[0].clone().add(V3(0,.009,0)));light=Math.max(light,Math.max(0,1-d/.012))});
  const k=1+.1*light;col.set([k*(1-.3*dark),k*(1-.38*dark),k*(1-.4*dark)],i*3)}
 g.setAttribute('color',new THREE.BufferAttribute(col,3));skin.geometry=g;skin.material.vertexColors=true}

// ногтевая пластина: скруглённый овал, выгнут поперёк по пальцу, свободный край чуть светлее
const nailMat=toon(0xffffff);nailMat.vertexColors=true;
function nail(w,l){const g=new THREE.SphereGeometry(1,28,18),p=g.attributes.position,col=[],base=new THREE.Color(0xd4977e),tip=new THREE.Color(0xe6bba8),c=new THREE.Color();
 for(let i=0;i<p.count;i++){let x=p.getX(i),y=p.getY(i),z=p.getZ(i);const r=Math.hypot(x,z);
  if(r>1e-6){const cs=Math.abs(x/r),sn=Math.abs(z/r),n=z<0?2.3:2.8,k=Math.pow(Math.pow(cs,n)+Math.pow(sn,n),-1/n);x*=k;z*=k}
  c.copy(base).lerp(tip,Math.max(0,Math.min(1,(-z-.55)/.2)));col.push(c.r,c.g,c.b);
  p.setXYZ(i,x*w*(1+.06*Math.min(0,z)),y*.0009-x*x*w*w/.015+.0004,z*l)}
 g.setAttribute('color',new THREE.Float32BufferAttribute(col,3));g.computeVertexNormals();return g}

function make(gltf){
 const root=THREE.SkeletonUtils?THREE.SkeletonUtils.clone(gltf.scene):gltf.scene;
 let skin;const bone={};root.traverse(o=>{if(o.isSkinnedMesh)skin=o;bone[o.name]=o});
 root.updateMatrixWorld(true);
 const rest={};Object.keys(bone).forEach(n=>{const b=bone[n];rest[n]={p:b.position.clone(),q:b.quaternion.clone()}});
 const W=rest['wrist'].p,at=n=>fix(rest[n].p.clone().sub(W));skin.userData.wrist=W;
 skin.material=toon(SKIN,true);skin.frustumCulled=false;
 const slim=m=>{const prev=m.onBeforeCompile;m.onBeforeCompile=s=>{prev&&prev.call(m,s);s.vertexShader=s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\ntransformed-=normalize(normal)*.00085;')};return m};
 slim(skin.material);skin.material.customProgramCacheKey=()=>'slim';
 const edge=new THREE.SkinnedMesh(skin.geometry,slim(line(true,LINE)));edge.material.customProgramCacheKey=()=>'slimline';edge.bind(skin.skeleton,skin.bindMatrix);edge.frustumCulled=false;
 skin.parent.add(edge);edge.position.copy(skin.position);edge.quaternion.copy(skin.quaternion);edge.scale.copy(skin.scale);
 shade(skin,at);edge.geometry=skin.geometry;
 // обёртка: модель -> наша система координат с запястьем в нуле
 const turn=new THREE.Group();turn.quaternion.setFromRotationMatrix(new THREE.Matrix4().set(0,0,1,0, 1,0,0,0, 0,1,0,0, 0,0,0,1));
 root.position.sub(W);turn.add(root);
 const toSrc=v=>V3(v.y,v.z,v.x);                    // обратный перевод
 const hand=new THREE.Group();hand.add(turn);
 const state={},nails={},ups={},last={};
 CHAINS.forEach(f=>{const big=f==='thumb',m=new THREE.Mesh(nail(big?.0041:f==='pinky'?.0031:.0037,big?.0057:.0055),nailMat);hand.add(m);nails[f]=m});
 // dirs: новые направления отрезков пальца; кости двигаются вместе с ними
 function apply(f,dirs){
  const n=names(f),first=f==='thumb'?0:1;let pos=at(n[first]).clone();const pts=[pos.clone()];
  for(let i=first;i<n.length-1;i++){
   const d0=at(n[i+1]).sub(at(n[i])),d1=dirs[i-first].clone().normalize(),q=Q().setFromUnitVectors(d0.clone().normalize(),d1);
   const qs=Q().setFromUnitVectors(toSrc(d0).normalize(),toSrc(d1));
   bone[n[i]].position.copy(toSrc(pos).add(W));bone[n[i]].quaternion.copy(qs).multiply(rest[n[i]].q);
   pos=pos.clone().add(d0.applyQuaternion(q));pts.push(pos.clone());
   if(i===n.length-2){bone[n[i+1]].position.copy(toSrc(pos).add(W));bone[n[i+1]].quaternion.copy(qs).multiply(rest[n[i+1]].q)}}
  const a=pts[pts.length-2],b=pts[pts.length-1],d=b.clone().sub(a),d0=at(n[n.length-1]).sub(at(n[n.length-2]));
  const up0=f==='thumb'?V3(-.67,.3,.67):V3(0,1,0);up0.addScaledVector(d0.clone().normalize(),-up0.dot(d0.clone().normalize())).normalize();
  const q=Q().setFromUnitVectors(d0.normalize(),d.clone().normalize()),up=up0.applyQuaternion(q),z=d.clone().normalize().negate();
  // по замерам модели: мякоть кончика заканчивается за суставом tip (s≈1.45), спинка пальца здесь на 4–6 мм от оси
  nails[f].position.copy(a).addScaledVector(d,.97).addScaledVector(up,NAIL[f]);
  nails[f].quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(V3().crossVectors(up,z),up,z));
  state[f]=pts;last[f]=Object.assign(last[f]||{},{dirs:dirs.map(v=>v.clone())});
  ups[f]=pts.map((v,i)=>{const s=Math.min(i,pts.length-2),a=at(n[first+s+1]).sub(at(n[first+s])).normalize(),u=V3(0,1,0);u.addScaledVector(a,-u.dot(a)).normalize();return u.applyQuaternion(Q().setFromUnitVectors(a,pts[s+1].clone().sub(pts[s]).normalize()))});
  return pts}
 // сгиб пальца углами (радианы) в трёх суставах, splay: разведение в стороны
 function curlDirs(f,a,splay){const n=names(f),dirs=[];let sum=0;
  for(let i=1;i<4;i++){sum+=a[i-1];dirs.push(at(n[i+1]).sub(at(n[i])).applyAxisAngle(V3(1,0,0),-sum).applyAxisAngle(V3(0,1,0),splay||0))}
  return dirs}
 const curl=(f,a,splay)=>apply(f,curlDirs(f,a,splay));
 // смыкаем палец, пока не коснётся предмета: sdf(точка) — расстояние до поверхности
 function wrap(f,sdf,splay){
  const a=[0,0,0],max=[1.55,1.75,1.3],R=f==='pinky'?.0075:.0088;
  const hit=(pts,j)=>{for(let s=j;s<3;s++)for(let k=1;k<=4;k++)if(sdf(pts[s].clone().lerp(pts[s+1],k/4))<R)return true;return false};
  for(let j=0;j<3;j++)while(a[j]<max[j]){a[j]+=.03;if(hit(apply(f,curlDirs(f,a,splay)),j)){a[j]-=.03;break}}
  last[f]=Object.assign(last[f]||{},{a:a.slice(),splay:splay||0});return apply(f,curlDirs(f,a,splay))}
 // ручные поправки позы: после wrap к углам и разведению; большому — поворот отрезков (u вокруг X, s вокруг Y)
 const nudge=(f,d,ds)=>curl(f,last[f].a.map((v,i)=>v+(d[i]||0)),last[f].splay+(ds||0));
 const nudgeThumb=t=>apply('thumb',last.thumb.dirs.map((v,i)=>v.clone().applyAxisAngle(V3(1,0,0),t[i][0]).applyAxisAngle(V3(0,1,0),t[i][1])));
 const thumb=d=>apply('thumb',d.map(v=>V3(...v)));
 // axis, mid, r: рукоять; палец идёт вдоль неё, прижимаясь к поверхности
 function alongThumb(mid,axis,r){const n=names('thumb');let pos=at(n[0]);const dirs=[];
  for(let i=0;i<3;i++){const d0=at(n[i+1]).sub(at(n[i])),len=d0.length(),want=pos.clone().addScaledVector(axis,len*(i?1:.75));
   const rel=want.clone().sub(mid),t=rel.dot(axis),out=rel.addScaledVector(axis,-t).normalize(),on=mid.clone().addScaledVector(axis,t).addScaledVector(out,r+(i?.0085:.015));
   const d=on.sub(pos).normalize();if(!i)d.lerp(d0.clone().normalize(),.6).normalize();dirs.push(d);pos.addScaledVector(d,len)}
  return apply('thumb',dirs)}
 // большой палец обхватывает рукоять навстречу остальным: подбираем повороты трёх отрезков так, чтобы кончик лёг
 // на среднюю фалангу указательного, суставы прижались к рукояти и ни один отрезок не прошёл сквозь неё
 function wrapThumb(mid,axis,r){const n=names('thumb'),base=at(n[0]),seg=[0,1,2].map(i=>at(n[i+1]).sub(at(n[i])));
  const rad=p=>{const d=p.clone().sub(mid);return d.addScaledVector(axis,-d.dot(axis))};
  const ix=state.index,m=ix[2].clone().lerp(ix[3],.3),target=m.clone().addScaledVector(rad(m).normalize(),.013).addScaledVector(axis,.006);
  const dir=(i,a,b)=>seg[i].clone().normalize().applyAxisAngle(V3(1,0,0),a).applyAxisAngle(V3(0,1,0),b);
  const cost=v=>{let p=base.clone(),c=0,prev=null;
   for(let i=0;i<3;i++){const d=dir(i,v[i*2],v[i*2+1]),q=p.clone().addScaledVector(d,seg[i].length());
    for(let k=1;k<=4;k++){const x=rad(p.clone().lerp(q,k/4)).length(),min=r+(i?.0085:.012);if(x<min&&(i||k>2))c+=(min-x)*(min-x)*30}
    if(i)c+=Math.max(0,d.angleTo(prev)-.9)**2*.002;else c+=d.angleTo(seg[0])**2*.00012;
    if(i===2)c+=q.distanceToSquared(target)*3;else c+=Math.max(0,rad(q).length()-r-.013)**2*(i?2:.6);prev=d;p=q}
   return c};
  let best=[0,0,0,0,0,0],bc=cost(best),seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647-.5;
  for(let it=0;it<6000;it++){const s=it<2000?1.6:it<4500?.5:.12,v=best.map(x=>Math.max(-2.2,Math.min(2.2,x+(rnd()<.2?rnd()*s:0)))),c=cost(v);if(c<bc){bc=c;best=v}}
  return apply('thumb',[0,1,2].map(i=>dir(i,best[i*2],best[i*2+1])))}
 const restThumb=()=>names('thumb').slice(0,3).map((n,i)=>at(names('thumb')[i+1]).sub(at(n)));
 return{hand,at,curl,wrap,thumb,alongThumb,wrapThumb,restThumb,nudge,nudgeThumb,state}}

// готовая рука: кисть + предплечье; side 1 правая, -1 левая (зеркало)
function build(gltf,side){
 const g=new THREE.Group(),mirror=new THREE.Group(),k=make(gltf),fore=arm();
 mirror.scale.x=side;mirror.add(k.hand);g.add(mirror,fore);
 return Object.assign(k,{group:g,mirror,fore,
  // поставить: где запястье, куда смотрит предплечье (к локтю)
  // предплечье выходит из запястья по линии кисти и заворачивает к локтю; плоская сторона — по ладони
  place(pos,elbow,long){g.position.set(...pos);const hv=v=>{v.applyQuaternion(k.hand.quaternion);v.x*=side;return v};
   const back=hv(V3(0,0,1)),e=V3(...elbow).normalize().multiplyScalar(.55).addScaledVector(back,.45).normalize();
   fore.shape(back.clone().lerp(e,.3).normalize(),e,hv(V3(0,1,0)),long)},
  // повернуть кисть: вектор локальный a -> A, локальный b -> B (в системе правой руки)
  orient(a,A,b,B){const basis=(u,v)=>{const x=V3(...u).normalize(),y=V3(...v);y.addScaledVector(x,-y.dot(x)).normalize();return new THREE.Matrix4().makeBasis(x,y,V3().crossVectors(x,y))};
   k.hand.quaternion.setFromRotationMatrix(basis(A,B).multiply(basis(a,b).invert()))}})}

const MODEL='vendor/right.glb';
let model=null,failed=false;const waiting=[];
const canLoad=()=>!!(THREE.GLTFLoader&&THREE.SkeletonUtils); // без библиотек остаются простые руки, игра не падает
// модель качается один раз; fail зовётся, если не скачалась: тогда надо вернуть простые руки
function load(done,fail){if(!canLoad())return;
 const give=()=>done(side=>build(model,side));
 if(model)return void give();if(failed)return void(fail&&fail());
 if(waiting.push([give,fail])>1)return;
 Assets.model(MODEL,g=>{model=g;waiting.splice(0).forEach(w=>w[0]())},undefined,
  ()=>{failed=true;waiting.splice(0).forEach(w=>w[1]&&w[1]())})}
// хваты: как согнуть кисть и где она относительно группы руки (в группе лежат и сами предметы)
const E=[.7,-.55,.45]; // локоть вниз и в сторону: предплечья идут из нижних углов
function relaxed(h){[['index',.2],['middle',.28],['ring',.36],['pinky',.44]].forEach(([f,a],i)=>h.curl(f,[a,a*1.4,a],[.07,.02,-.04,-.1][i]));
 h.thumb(h.restThumb().map(v=>v.toArray()))}
// кулак вокруг рукояти: ось поперёк ладони
function fist(h,r){const axis=V3(-1,0,0),mid=V3(0,-.031,-.064);
 const sdf=p=>{const d=p.clone().sub(mid);return d.addScaledVector(axis,-d.dot(axis)).length()-r};
 ['index','middle','ring','pinky'].forEach((f,i)=>h.wrap(f,sdf,[.03,0,-.02,-.05][i]));h.wrapThumb(mid,axis,r)}
// thumbDir: куда в игре смотрит конец рукояти со стороны большого пальца, palm: куда смотрит ладонь, at: точка хвата
function hold(h,r,thumbDir,palm,at,elbow,long){fist(h,r);h.orient([-1,0,0],thumbDir,[0,-1,0],palm);
 const m=V3(0,-.031,-.064).applyQuaternion(h.hand.quaternion);m.x*=h.mirror.scale.x;h.place([at[0]-m.x,at[1]-m.y,at[2]-m.z],elbow,long)}
// мини-игры: предмет далеко от камеры, поэтому рука длинная и приходит из нижнего края кадра
const DOWN=s=>[.42*s,-.86,.28];
const reach=(r,thumbDir)=>(h,s)=>hold(h,r,thumbDir,[0,-1,0],[0,0,-.06],DOWN(s),true);
const POSES={
 mknife:reach(.017,[-.4,0,-.92]),mscoop:(h,s)=>hold(h,.017,[-.9,.1,-.42],[-.35,-.5,-.8],[0,0,-.06],[.7*s,-.7,.15],true),
 mrim:(h,s)=>hold(h,.02,[-1,0,0],[0,-1,0],[0,0,-.06],[.85*s,-.5,.04],true),mknob:reach(.02,[-1,0,0]),mpan:reach(.015,[-.25,0,-.97]),mjug:reach(.012,[-.3,.45,-.84]),
 mpinch:(h,s)=>{h.curl('index',[.55,.75,.45],.05);['middle','ring','pinky'].forEach((f,i)=>h.curl(f,[1.05+i*.1,1.3,.8],-.02*i));h.wrapThumb(V3(-.03,-.045,-.09),V3(-1,0,0),.002);
  h.hand.rotation.set(-.25,.25,-.3);h.place([0,0,0],DOWN(s),true)},
 mpress:(h,s)=>{['index','middle','ring','pinky'].forEach((f,i)=>h.curl(f,[.05,.18,.12],[.07,.02,-.04,-.1][i]));h.thumb(h.restThumb().map(v=>v.toArray()));
  h.hand.rotation.set(-.2,.1,-.1);h.place([0,0,.02],DOWN(s),true)},
 rest:(h,s)=>{relaxed(h);h.hand.rotation.set(.05,.04,-.42);h.place([0,0,.03],[E[0]*s,E[1],E[2]])},
 rag:(h,s)=>{['index','middle','ring','pinky'].forEach((f,i)=>h.curl(f,[.02,.06,.05],[.07,.02,-.04,-.1][i]));h.thumb(h.restThumb().map(v=>v.toArray()));
  h.hand.rotation.set(-.02,.04,-.04);h.place([0,0,.02],[E[0]*s,E[1],E[2]])},
 // черпак держат наискось: рукоять поперёк предплечья, иначе кисть ломается в запястье
 // мини-игры: кулак на ручке, щепоть за кольцо, ладонь-«стаканчик», ладони на крышке
 grab:(h,s)=>hold(h,.013,[-1,0,0],[0,-1,0],[0,0,-.06],[E[0]*s,E[1],E[2]]),
 pinch:(h,s)=>{h.curl('index',[.55,.75,.45],.05);['middle','ring','pinky'].forEach((f,i)=>h.curl(f,[1.05+i*.1,1.3,.8],-.02*i));h.wrapThumb(V3(-.03,-.045,-.09),V3(-1,0,0),.002);
  h.hand.rotation.set(-.1,.12,-.35);h.place([0,0,0],[E[0]*s,E[1],E[2]])},
 cup:(h,s)=>{['index','middle','ring','pinky'].forEach((f,i)=>h.curl(f,[.45+i*.06,.6,.4],[.03,0,-.02,-.05][i]));h.wrapThumb(V3(0,-.05,-.06),V3(0,1,0),.026);
  h.hand.rotation.set(0,.25,-1.25);h.place([0,0,.01],[E[0]*s,E[1],E[2]])},
 press:(h,s)=>{['index','middle','ring','pinky'].forEach((f,i)=>h.curl(f,[-.05,.08,.06],[.1,.03,-.05,-.13][i]));h.thumb(h.restThumb().map(v=>v.toArray()));
  h.hand.rotation.set(.12,.06,-.04);h.place([0,0,.02],[E[0]*s,E[1],E[2]])},
 ladle:(h,s)=>hold(h,.016,[-.9,0,-.43],[-.25,-.97,0],[0,.05,-.08],[.9,-.45,.1]),
 hammer:(h,s)=>hold(h,.017,[0,.97,-.25],[-1,0,0],[0,.045,-.06],E),
 kettle:(h,s)=>hold(h,.012,[-1,0,0],[0,-1,0],[-.02,.055,-.1],[.5,-.55,.65]),
 // конец рукояти со стороны большого пальца один и тот же для обеих рук: зеркало само развернёт его внутрь
 can:(h,s)=>hold(h,.015,[-1,0,0],[0,-1,0],[0,.045,-.06],[E[0]*s,E[1],E[2]])};

// заменяет кисти-бруски моделью. Возвращает pose(rh, lh): имя хвата для каждой руки или null, чтобы спрятать
function dress(rh,lh,warm){const blocks=[rh,lh].map(g=>g.children.filter(c=>c.isMesh)),made=[{},{}];let build=null;
 // пока модель качается, бруски не показываем: вернём, только если она не пришла
 const show=v=>blocks.forEach(a=>a.forEach(m=>m.visible=v));if(canLoad())show(false);
 const get=(i,name)=>{if(!made[i][name]){const h=build(i?-1:1);POSES[name](h,i?-1:1);h.group.visible=false;(i?lh:rh).add(h.group);made[i][name]=h}return made[i][name]};
 // warm: ['r:hammer','l:rest',...] — собираем по одному в паузах, пока игрок читает меню
 load(b=>{build=b;const q=(warm||[]).slice(),step=()=>{if(!q.length)return;const [side,name]=q.shift().split(':');get(side==='l'?1:0,name);setTimeout(step,120)};setTimeout(step,200)},()=>show(true));
 return(right,left)=>{if(!build)return;
  [right,left].forEach((name,i)=>{blocks[i].forEach(m=>m.visible=false);
   if(name&&POSES[name])get(i,name);
   for(const n in made[i])made[i][n].group.visible=n===name})}}

// подгонка под экран: в портрете руки не уезжают за края, под рацией поднимаются над ней
let lift=0;
function fit(cam,hands,rh,lh,visualX,share){
 const d=.52,halfH=d*Math.tan(cam.fov*Math.PI/360),halfW=halfH*cam.aspect,el=document.getElementById('radio');
 // в горизонтальном экране расстояние считаем от высоты, иначе руки уезжают к краям
 const want_x=cam.aspect>1?halfH*.8:share*halfW;share=want_x/halfW;
 if(visualX){const dx=want_x-visualX;rh.position.x+=dx;lh.position.x-=dx}
 let want=0;
 if(el&&el.style.display!=='none'){const r=el.getBoundingClientRect(),H=innerHeight,sx=innerWidth/2*(1+(share||.5)*.8);
  if(r.height&&r.bottom>H*.75&&r.right>sx){const top=1-2*r.top/H;want=Math.max(0,(Math.min(-.25,top+.16)+.72)*halfH)}}
 lift+=(want-lift)*.18;hands.position.y=lift+.025}
return{load,canLoad,toon,line,dress,fit}})();
