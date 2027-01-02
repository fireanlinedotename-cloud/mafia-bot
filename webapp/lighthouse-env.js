// Окружение главы 1: небо, море, земля, лес, камни, сторожка, маяк, лодка.
// Только вид: места, столкновения и задания те же. Все рисунки делаются на холсте, файлов не качаем.
function LighthouseEnv(){
 let seed=101;const rnd=()=>(seed=seed*16807%2147483647)/2147483647,R2=(a,b)=>a+rnd()*(b-a);
 const V3=(x,y,z)=>new THREE.Vector3(x,y,z),TAU=Math.PI*2;
 const canvas=(w,h,draw,rep)=>{const c=document.createElement('canvas');c.width=w;c.height=h;draw(c.getContext('2d'),w,h);const t=new THREE.CanvasTexture(c);t.anisotropy=4;t.encoding=R.outputEncoding;
  if(rep){t.wrapS=t.wrapT=THREE.RepeatWrapping;t.repeat.set(rep[0],rep[1])}return t};
 const lam=o=>new THREE.MeshLambertMaterial(o);
 const add=(g,m,x,y,z,p)=>{const o=new THREE.Mesh(g,m);o.position.set(x||0,y||0,z||0);(p||scene).add(o);return o};
 // крапинки, повторяющиеся без шва
 const speck=(g,w,h,n,col,r0,r1,flat)=>{for(let i=0;i<n;i++){const x=rnd()*w,y=rnd()*h,r=R2(r0,r1),a=rnd()*TAU;g.fillStyle=col(rnd());
  for(const dx of [-w,0,w])for(const dy of [-h,0,h]){if(x+dx<-r*2||x+dx>w+r*2||y+dy<-r*2||y+dy>h+r*2)continue;g.beginPath();g.ellipse(x+dx,y+dy,r,r*(flat||1),a,0,TAU);g.fill()}}};
 const noise3=(x,y,z)=>Math.sin(x*1.7+z*.9)*.5+Math.sin(y*2.3-x*1.1)*.3+Math.sin(z*3.1+y*1.3)*.2;
 // неровный камень из шара
 const rockGeo=(r,k,det)=>{const g=new THREE.IcosahedronGeometry(r,det===undefined?1:det),p=g.attributes.position,o=rnd()*10;
  for(let i=0;i<p.count;i++){const x=p.getX(i),y=p.getY(i),z=p.getZ(i),s=1+noise3(x/r*1.4+o,y/r*1.4,z/r*1.4)*k;p.setXYZ(i,x*s,y*s*.72,z*s)}
  g.computeVertexNormals();return g};
 const merge=list=>{const pos=[],nor=[],uv=[];for(const g0 of list){const g=g0.index?g0.toNonIndexed():g0;pos.push(...g.attributes.position.array);nor.push(...g.attributes.normal.array);uv.push(...(g.attributes.uv?g.attributes.uv.array:new Array(g.attributes.position.count*2).fill(0)))}
  const m=new THREE.BufferGeometry();m.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));m.setAttribute('normal',new THREE.Float32BufferAttribute(nor,3));m.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));return m};
 const dummy=new THREE.Object3D();
 const instanced=(geo,mat,list,p)=>{const m=new THREE.InstancedMesh(geo,mat,list.length);list.forEach((a,i)=>{dummy.position.set(a[0],a[1],a[2]);dummy.rotation.set(a[6]||0,a[3],a[7]||0);dummy.scale.set(a[4],a[5]||a[4],a[4]);dummy.updateMatrix();m.setMatrixAt(i,dummy.matrix);
   if(a[8])m.setColorAt(i,a[8])});m.frustumCulled=false;(p||scene).add(m);return m};

 // ---------- небо с луной и тучами (ездит за камерой)
 const skyTex=canvas(2048,1024,(g,w,h)=>{const gr=g.createLinearGradient(0,0,0,h*.52);gr.addColorStop(0,'#070d18');gr.addColorStop(.55,'#102033');gr.addColorStop(.86,'#1c3347');gr.addColorStop(1,'#14232f');g.fillStyle=gr;g.fillRect(0,0,w,h);
  g.fillStyle='#14232f';g.fillRect(0,h*.52,w,h*.48);
  for(let i=0;i<500;i++){g.fillStyle='rgba(210,225,255,'+R2(.12,.7)+')';g.fillRect(rnd()*w,rnd()*rnd()*h*.4,R2(.7,1.8),R2(.7,1.8))}
  const mx=w*.5,my=h*.27;let r=g.createRadialGradient(mx,my,10,mx,my,230);r.addColorStop(0,'rgba(190,215,245,.55)');r.addColorStop(.25,'rgba(120,160,210,.22)');r.addColorStop(1,'rgba(90,130,180,0)');g.fillStyle=r;g.fillRect(mx-240,my-240,480,480);
  g.fillStyle='#dce8f4';g.beginPath();g.arc(mx,my,26,0,TAU);g.fill();g.fillStyle='rgba(140,160,185,.35)';[[-8,-5,8],[9,6,6],[2,-12,4],[-5,11,5]].forEach(([a,b,c])=>{g.beginPath();g.arc(mx+a,my+b,c,0,TAU);g.fill()});
  // тучи: мягкие пятна, вытянутые вдоль горизонта
  for(let i=0;i<260;i++){const x=rnd()*w,y=R2(.08,.48)*h,rr=R2(30,120),lit=Math.max(0,1-Math.hypot(x-mx,y-my)/420),c=lit>.15?'120,150,185':rnd()<.5?'8,14,24':'36,58,80';
   for(const dx of [-w,0,w]){const q=g.createRadialGradient(0,0,0,0,0,rr);q.addColorStop(0,'rgba('+c+','+R2(.12,.34)+')');q.addColorStop(1,'rgba('+c+',0)');g.save();g.translate(x+dx,y);g.scale(2.6,.55);g.fillStyle=q;g.beginPath();g.arc(0,0,rr,0,TAU);g.fill();g.restore()}}
  // дальний берег за проливом
  for(const [top,col] of [[.492,'#101d29'],[.504,'#0b151f']]){g.fillStyle=col;g.beginPath();g.moveTo(0,h*.53);for(let x=0;x<=w;x+=8)g.lineTo(x,h*top+Math.sin(x/97+top*90)*7+Math.sin(x/31)*3+(x%24<8?-R2(1,6):0));g.lineTo(w,h*.53);g.fill()}});
 const sky=add(new THREE.SphereGeometry(125,40,24),new THREE.MeshBasicMaterial({map:skyTex,side:THREE.BackSide,fog:false,depthWrite:false,toneMapped:false}));
 sky.renderOrder=-10;sky.frustumCulled=false;sky.rotation.y=-Math.PI/2+.42;
 sky.onBeforeRender=(r,s,c)=>{sky.position.copy(c.position);sky.updateMatrixWorld()};
 // в комнате и на лестнице неба не видно
 sky.position.copy(cam.position);

 // ---------- море
 const waveN=canvas(256,256,(g,w,h)=>{const d=g.createImageData(w,h),H=(x,y)=>{const u=x/w*TAU,v=y/h*TAU;return Math.sin(u*3+v*2)*.5+Math.sin(u*7-v*5+1.7)*.24+Math.sin(v*11+u*2)*.14+Math.sin(u*13+v*9)*.09};
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){const nx=(H(x-1,y)-H(x+1,y))*4,ny=(H(x,y-1)-H(x,y+1))*4,l=Math.hypot(nx,ny,1),i=(y*w+x)*4;d.data.set([128+127*nx/l,128+127*ny/l,128+127/l,255],i)}g.putImageData(d,0,0)},[17,9]);waveN.encoding=THREE.LinearEncoding;
 sea.material=new THREE.MeshPhongMaterial({color:0x0c2232,emissive:0x03101a,specular:0x31475f,shininess:60,normalMap:waveN,normalScale:new THREE.Vector2(.3,.3)});sea.position.y=.002;
 sea.onBeforeRender=()=>{const t=performance.now()/1000;waveN.offset.set(Math.sin(t*.11)*.5+t*.012,t*.045)};
 // пена у кромки
 const foamT=canvas(512,64,(g,w,h)=>{for(let i=0;i<900;i++){const x=rnd()*w,y=h*.5+Math.sin(x/w*TAU*6)*9+Math.sin(x/w*TAU*17)*4+(rnd()-.5)*18*rnd();g.fillStyle='rgba(190,215,225,'+R2(.1,.55)+')';g.beginPath();g.ellipse(x,y,R2(1,7),R2(.6,2.4),0,0,TAU);g.fill()}},[7,1]);
 const foam=add(new THREE.PlaneGeometry(90,1.3),new THREE.MeshBasicMaterial({map:foamT,transparent:true,depthWrite:false,opacity:.75}),0,.03,13.4);foam.rotation.x=-Math.PI/2;
 foam.onBeforeRender=()=>{const t=performance.now()/1000;foamT.offset.x=Math.sin(t*.35)*.04;foam.material.opacity=.55+.25*Math.sin(t*1.1)};

 // ---------- земля: хвоя, мох, камешки; тропинки между делами
 const soilT=canvas(512,512,(g,w,h)=>{g.fillStyle='#b9b4a4';g.fillRect(0,0,w,h);
  speck(g,w,h,260,v=>v<.5?'rgba(70,62,44,.18)':'rgba(215,210,180,.14)',10,38,.7);
  speck(g,w,h,5200,v=>v<.4?'rgba(62,46,28,.55)':v<.7?'rgba(205,170,110,.4)':'rgba(90,105,55,.45)',.5,1.6,5);
  speck(g,w,h,240,v=>v<.5?'rgba(120,122,120,.9)':'rgba(175,170,155,.85)',1.5,5,.75);
  speck(g,w,h,170,v=>v<.5?'rgba(35,26,16,.6)':'rgba(150,100,45,.55)',2,6,.4)},[26,20]);
 const paths=[[[0,9],[HUT[0]+3.4,HUT[1]+.6]],[[HUT[0]+3.4,HUT[1]+.6],[FUSES[0][0]+2,FUSES[0][1]]],[[HUT[0]+3.4,HUT[1]+.6],[GEN[0],GEN[1]+2]],[[GEN[0],GEN[1]+2],[TOWER[0],TOWER[1]+4]],
  [[GEN[0],GEN[1]+2],[LEVER[0],LEVER[1]]],[[LEVER[0],LEVER[1]],[FUSES[1][0],FUSES[1][1]]],[[GEN[0],GEN[1]+2],[FUSES[2][0],FUSES[2][1]+1]],[[0,9],[SHED[0]-1,SHED[1]-.5]]];
 const segD=(px,pz,[a,b])=>{const dx=b[0]-a[0],dz=b[1]-a[1],k=Math.max(0,Math.min(1,((px-a[0])*dx+(pz-a[1])*dz)/(dx*dx+dz*dz)));return Math.hypot(px-a[0]-dx*k,pz-a[1]-dz*k)};
 const pathD=(x,z)=>Math.min(...paths.map(s=>segD(x+Math.sin(z*.9)*.35,z+Math.sin(x*.8)*.35,s)));
 {const g=new THREE.PlaneGeometry(90,68,108,82);g.rotateX(-Math.PI/2);const p=g.attributes.position,col=new Float32Array(p.count*3),c=new THREE.Color();
  const moss=new THREE.Color(0x46532f),soil=new THREE.Color(0x4a4231),needle=new THREE.Color(0x51402a),dirt=new THREE.Color(0x594a37);
  for(let i=0;i<p.count;i++){const x=p.getX(i),z=p.getZ(i)-21,n=noise3(x*.23,z*.17,x*.11+z*.29),m=noise3(z*.61,x*.47,2);
   c.copy(soil).lerp(moss,Math.max(0,Math.min(1,n*1.4+.2))).lerp(needle,Math.max(0,m*.9));
   const d=pathD(x,z);if(d<1.5)c.lerp(dirt,Math.min(1,(1.5-d)/.9));
   if(z>6)c.lerp(new THREE.Color(0x6e6248),Math.min(1,(z-6)/3));
   c.multiplyScalar(1+noise3(x*2.1,z*2.4,x+z)*.1);c.toArray(col,i*3)}
  g.setAttribute('color',new THREE.BufferAttribute(col,3));ground.geometry=g;ground.rotation.set(0,0,0);
  ground.material=lam({map:soilT,vertexColors:true});ground.material.color.setScalar(.95)}
 const sandT=canvas(256,256,(g,w,h)=>{g.fillStyle='#b7ab8a';g.fillRect(0,0,w,h);speck(g,w,h,2600,v=>v<.5?'rgba(90,80,60,.35)':'rgba(230,220,190,.35)',.5,1.8,.8);speck(g,w,h,90,v=>v<.5?'rgba(110,112,112,.8)':'rgba(200,196,180,.8)',1.5,4,.7)},[40,2.4]);
 {const g=new THREE.PlaneGeometry(90,5,90,8),p=g.attributes.position,col=new Float32Array(p.count*3),c=new THREE.Color();
  for(let i=0;i<p.count;i++){const wet=Math.max(0,Math.min(1,(-p.getY(i)+Math.sin(p.getX(i)*.7)*.5-.2)/1.6));c.setHex(0x86785a).lerp(new THREE.Color(0x3d382c),wet).toArray(col,i*3)}
  g.setAttribute('color',new THREE.BufferAttribute(col,3));sand.geometry=g;sand.material=lam({map:sandT,vertexColors:true});sand.material.color.setScalar(.88)}

 // ---------- лес: настоящие лапы вместо конусов
 const needleT=canvas(256,128,(g,w,h)=>{g.lineCap='round';
  const twig=(x,y,ang,len,k)=>{const ex=x+Math.cos(ang)*len,ey=y+Math.sin(ang)*len;
   for(let i=0;i<len/2.2;i++){const t=i/(len/2.2),px=x+(ex-x)*t,py=y+(ey-y)*t;for(const s of [-1,1]){const a=ang+s*R2(.6,1.15),l=R2(7,15)*k*(1-t*.5);
     const sh=R2(.6,1.15);g.strokeStyle='rgb('+(44*sh|0)+','+(86*sh|0)+','+(62*sh|0)+')';g.lineWidth=R2(1.6,2.8);g.beginPath();g.moveTo(px,py);g.lineTo(px+Math.cos(a)*l,py+Math.sin(a)*l);g.stroke()}}
   g.strokeStyle='rgb(46,34,22)';g.lineWidth=2*k;g.beginPath();g.moveTo(x,y);g.lineTo(ex,ey);g.stroke()};
  for(let i=0;i<9;i++){const x=8+i*24,y=64;twig(x,y,.62+R2(-.12,.12),(w-x)*.42+8,1);twig(x+8,y,-.62+R2(-.12,.12),(w-x)*.42+8,1)}
  twig(0,64,0,238,1.2)});
 const leafM=lam({map:needleT,alphaTest:.42,side:THREE.DoubleSide,emissive:0x07120e});
 // одна ель: мутовки свисающих лап, от широких внизу к макушке
 const spruce=(base,top,rad,tiers)=>{const pos=[],nor=[],uv=[],idx=[];let n=0;
  const quadStrip=(pts,wid,side,up)=>{pts.forEach((p,i)=>{const w=wid[i];for(const s of [-1,1]){pos.push(p.x+side.x*w*s,p.y+side.y*w*s-Math.abs(s)*w*.22,p.z+side.z*w*s);nor.push(up.x,up.y,up.z);uv.push(i/(pts.length-1),.5+s*.5)}});
   for(let i=0;i<pts.length-1;i++){const a=n+i*2;idx.push(a,a+2,a+1,a+1,a+2,a+3)}n+=pts.length*2};
  for(let t=0;t<tiers;t++){const k=t/(tiers-1),y=base+(top-base)*Math.pow(k,.92),r=rad*(1-k*.86)*R2(.9,1.08),cnt=k>.75?5:8,off=rnd()*TAU;
   for(let j=0;j<cnt;j++){const a=off+j/cnt*TAU+R2(-.18,.18),d=V3(Math.cos(a),0,Math.sin(a)),side=V3(-d.z,0,d.x),len=r*R2(.8,1.12),sag=len*R2(.22,.4),w=len*.42;
    const p0=V3(0,y+.22,0),p1=d.clone().multiplyScalar(len*.55).setY(y-sag*.4),p2=d.clone().multiplyScalar(len).setY(y-sag*.75+len*.08);
    quadStrip([p0,p1,p2],[w*.55,w,w*.42],side,V3(d.x*.55,.82,d.z*.55))}}
  // макушка и тёмная сердцевина, чтобы дерево не просвечивало
  for(let j=0;j<4;j++){const a=j/4*Math.PI,side=V3(Math.cos(a),0,Math.sin(a));quadStrip([V3(0,top-.5,0),V3(0,top+.15,0),V3(0,top+.75,0)],[.34,.24,.02],side,V3(-side.z,.6,side.x))}
  for(let j=0;j<5;j++){const a=j/5*Math.PI,side=V3(Math.cos(a),0,Math.sin(a));quadStrip([V3(0,base-.1,0),V3(0,(base+top)/2,0),V3(0,top,0)],[rad*.42,rad*.25,.04],side,V3(-side.z*.5,.7,side.x*.5))}
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(nor,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));g.setIndex(idx);return g};
 const barkT=canvas(128,256,(g,w,h)=>{g.fillStyle='#9a8a78';g.fillRect(0,0,w,h);speck(g,w,h,420,v=>v<.6?'rgba(40,28,18,.55)':'rgba(205,190,165,.4)',1,4,5.5);speck(g,w,h,60,()=>'rgba(95,120,70,.35)',3,9,1)},[2,2]);
 const barkM=lam({map:barkT,color:0x5d4836});
 const trunkG=(()=>{const g=new THREE.CylinderGeometry(.07,.25,5.2,9,4),p=g.attributes.position;
  for(let i=0;i<p.count;i++){const y=p.getY(i),flare=y<-2?1+(-2-y)*.75:1,a=Math.atan2(p.getZ(i),p.getX(i)),r=flare*(1+Math.sin(a*4+y*3)*.07);p.setX(i,p.getX(i)*r);p.setZ(i,p.getZ(i)*r)}
  g.computeVertexNormals();g.translate(0,2.6,0);return g})();
 treeG.forEach(g=>scene.remove(g));
 const variants=[spruce(.95,5.5,1.95,13),spruce(1.25,5.9,1.75,13),spruce(.7,5.1,2.15,12)],by=[[],[],[]],trunks=[];
 const tint=()=>new THREE.Color().setHSL(R2(.36,.44),R2(.05,.25),R2(.62,.9));
 trees.forEach((t,i)=>{const k=.8+((i+1)%5)*.11,ry=(i+1)*2.4;by[i%3].push([t[0],0,t[1],ry,k,k*R2(.92,1.16),0,0,tint()]);trunks.push([t[0],0,t[1],ry,k])});
 // стена леса за краями острова: туда не дойти, но горизонт не пустой
 for(let i=0;i<170;i++){const side=i%3;const x=side===0?R2(-48,48):(side===1?-1:1)*R2(40.5,49),z=side===0?R2(-66,-54):R2(-58,4);const k=R2(.95,1.65);by[i%3].push([x,0,z,rnd()*TAU,k,k*R2(.9,1.2),0,0,tint()]);trunks.push([x,0,z,rnd()*TAU,k*.9])}
 variants.forEach((g,i)=>instanced(g,leafM,by[i]));instanced(trunkG,barkM,trunks);

 // ---------- подлесок: трава, папоротник, камни, пни, валежник
 const busy=[...FUSES,GEN,LEVER,HOME,SHED,[0,9]],free=(x,z,r)=>!busy.some(p=>Math.hypot(x-p[0],z-p[1])<r)&&!(Math.abs(x-HUT[0])<3.6&&Math.abs(z-HUT[1])<2.9)&&Math.hypot(x-TOWER[0],z-TOWER[1])>3.6;
 const scatter=(n,ok,make)=>{const list=[];for(let i=0;i<n*4&&list.length<n;i++){const x=R2(-40,40),z=R2(-53,9.5);if(ok(x,z))list.push(make(x,z))}return list};
 const tuftT=canvas(128,128,(g,w,h)=>{g.lineCap='round';for(let i=0;i<46;i++){const x=R2(40,88),l=R2(50,122),bend=R2(-46,46),s=R2(.65,1.25);g.strokeStyle='rgb('+(70*s|0)+','+(84*s|0)+','+(48*s|0)+')';g.lineWidth=R2(1.6,3.6);g.beginPath();g.moveTo(x,h);g.quadraticCurveTo(x+bend*.3,h-l*.7,x+bend,h-l);g.stroke()}});
 const cross=(w,h,n)=>merge(Array.from({length:n},(_,i)=>{const g=new THREE.PlaneGeometry(w,h);g.translate(0,h/2,0);g.rotateY(i/n*Math.PI);const nr=g.attributes.normal;for(let j=0;j<nr.count;j++)nr.setXYZ(j,0,1,0);return g}));
 instanced(cross(.62,.42,3),lam({map:tuftT,alphaTest:.4,side:THREE.DoubleSide,emissive:0x030502}),
  scatter(2300,(x,z)=>free(x,z,1.3)&&pathD(x,z)>.95&&segD(x,z,[FUSES[2],HIDE])>2.4&&noise3(x*.4,z*.35,1)>-.25,(x,z)=>[x,0,z,rnd()*TAU,R2(.6,1.35)]));
 const fernT=canvas(256,64,(g,w,h)=>{for(let i=0;i<26;i++){const x=10+i*9.2,l=(1-i/27)*30+4;for(const s of [-1,1]){const sh=R2(.75,1.15);g.fillStyle='rgb('+(70*sh|0)+','+(108*sh|0)+','+(58*sh|0)+')';g.beginPath();g.ellipse(x+5,32+s*l*.5,4.2,l*.52,-s*.38,0,TAU);g.fill()}}g.strokeStyle='#3c4a26';g.lineWidth=2.5;g.beginPath();g.moveTo(0,32);g.lineTo(250,32);g.stroke()});
 const fernG=merge(Array.from({length:7},(_,i)=>{const g=new THREE.PlaneGeometry(.75,.26,4,1),p=g.attributes.position;g.translate(.375,0,0);g.rotateX(-Math.PI/2);
  for(let j=0;j<p.count;j++){const x=p.getX(j);p.setY(j,Math.sin(x/.75*Math.PI*.85)*.34)}g.computeVertexNormals();g.rotateY(i/7*TAU);return g}));
 instanced(fernG,lam({map:fernT,alphaTest:.4,side:THREE.DoubleSide,emissive:0x081008}),scatter(260,(x,z)=>free(x,z,1.8)&&pathD(x,z)>1.3&&segD(x,z,[FUSES[2],HIDE])>2.4,(x,z)=>[x,.02,z,rnd()*TAU,R2(.7,1.4)]));
 const stoneT=canvas(256,256,(g,w,h)=>{g.fillStyle='#b4b6b2';g.fillRect(0,0,w,h);speck(g,w,h,900,v=>v<.5?'rgba(60,62,62,.35)':'rgba(235,235,225,.3)',1,6,.8);speck(g,w,h,40,()=>'rgba(100,125,70,.45)',5,18,.7)});
 const stoneM=lam({map:stoneT,color:0x777a78});
 const rocks=[rockGeo(.3,.34),rockGeo(.3,.42),rockGeo(.3,.28)];
 rocks.forEach(g=>instanced(g,stoneM,scatter(55,(x,z)=>free(x,z,1.6)&&pathD(x,z)>.8,(x,z)=>{const k=rnd()<.12?R2(1.2,2):R2(.25,.9);return[x,.04*k,z,rnd()*TAU,k]})));
 // валуны вдоль берега и коряги
 const big=rockGeo(.7,.34,2);
 instanced(big,stoneM,Array.from({length:46},(_,i)=>{const s=i%2?1:-1,x=s*R2(3.4,40);return[x,R2(-.05,.15),R2(9.4,13.6),rnd()*TAU,R2(.35,1.25)]}));
 const endT=canvas(128,128,g=>{g.fillStyle='#b08a5c';g.fillRect(0,0,128,128);g.strokeStyle='rgba(80,52,28,.7)';for(let r=6;r<62;r+=R2(4,8)){g.lineWidth=R2(1,3);g.beginPath();g.ellipse(64+R2(-2,2),64+R2(-2,2),r,r*R2(.92,1.05),0,0,TAU);g.stroke()}g.strokeStyle='#4a3420';g.lineWidth=7;g.beginPath();g.arc(64,64,61,0,TAU);g.stroke()});
 const endM=lam({map:endT,color:0x9a7a55});
 const log=(len,r,p,x,y,z,mat)=>add(new THREE.CylinderGeometry(r,r*1.04,len,10),[mat||barkM,endM,endM],x,y,z,p);
 scatter(16,(x,z)=>free(x,z,3)&&pathD(x,z)>2&&!trees.some(t=>Math.hypot(x-t[0],z-t[1])<1.2),(x,z)=>[x,z]).forEach(([x,z],i)=>{
  if(i%2)log(R2(.25,.45),R2(.2,.3),scene,x,.16,z);else{const o=log(R2(1.6,2.8),R2(.1,.16),scene,x,.1,z);o.rotation.set(0,rnd()*TAU,Math.PI/2,'YXZ')}});
 for(let i=0;i<9;i++){const o=log(R2(.8,2),R2(.04,.09),scene,(i%2?1:-1)*R2(3,30),.07,R2(9.5,12));o.rotation.set(0,rnd()*TAU,Math.PI/2,'YXZ')}

 // поленница: настоящие брёвна с торцами
 scene.children.filter(o=>o.isMesh&&o.geometry.type==='CylinderGeometry'&&o.geometry.parameters.radiusTop===.16&&o.geometry.parameters.height===1.3).forEach(o=>{o.material=[barkM,endM,endM]});

 // ---------- сторожка: сруб, двускатная крыша, окно, дверной проём
 hutShell.forEach(o=>o.visible=false);
 const hut=new THREE.Group();hut.position.set(HUT[0],0,HUT[1]);scene.add(hut);
 const grainT=canvas(256,256,(g,w,h)=>{g.fillStyle='#a8917a';g.fillRect(0,0,w,h);speck(g,w,h,520,v=>v<.6?'rgba(52,34,20,.34)':'rgba(220,196,164,.24)',.6,1.6,16);
  for(let i=0;i<7;i++){g.fillStyle='rgba(40,26,16,.45)';g.beginPath();g.ellipse(rnd()*w,rnd()*h,R2(2,4),R2(5,11),0,0,TAU);g.fill()}});
 // у цилиндра u идёт по кругу, v вдоль бревна: волокна тянутся по v
 {const g=grainT.image.getContext('2d'),c=document.createElement('canvas');c.width=c.height=256;c.getContext('2d').drawImage(grainT.image,0,0);g.save();g.translate(128,128);g.rotate(Math.PI/2);g.drawImage(c,-128,-128);g.restore();}
 const logM=lam({map:grainT,color:0x7a5b42});
 const plankT=canvas(256,256,(g,w,h)=>{g.fillStyle='#b39a78';g.fillRect(0,0,w,h);for(let i=0;i<8;i++){const x=i*32,s=R2(.82,1.1);g.fillStyle='rgba('+(150*s|0)+','+(122*s|0)+','+(88*s|0)+',.7)';g.fillRect(x,0,31,h);g.fillStyle='rgba(30,20,10,.75)';g.fillRect(x+30,0,2,h)}
  speck(g,w,h,240,v=>v<.6?'rgba(60,40,22,.4)':'rgba(225,200,160,.35)',.6,2,9)},[2,1]);
 for(let i=0;i<10;i++){const y=.14+i*.27;
  for(const s of [-2,2]){const o=log(5.45,.15,hut,0,y,s,logM);o.rotation.z=Math.PI/2;}
  const o=log(4.5,.15,hut,-2.5,y+.13,0,logM);o.rotation.x=Math.PI/2}
 // пол и потолочные балки
 const floor=add(new THREE.PlaneGeometry(5,4),lam({map:plankT,color:0x76593c}),0,.035,0,hut);floor.rotation.x=-Math.PI/2;
 for(const x of [-1.8,-.4,1,2.4])add(new THREE.BoxGeometry(.14,.16,4.2),logM,x,2.72,0,hut);
 const shingleT=canvas(256,256,(g,w,h)=>{g.fillStyle='#5d5248';g.fillRect(0,0,w,h);for(let r=0;r<9;r++)for(let i=-1;i<9;i++){const x=i*32+(r%2)*16,y=r*30,s=R2(.7,1.15);g.fillStyle='rgb('+(96*s|0)+','+(82*s|0)+','+(70*s|0)+')';g.fillRect(x+1,y,30,34);g.fillStyle='rgba(0,0,0,.5)';g.fillRect(x+1,y+30,30,5)}
  speck(g,w,h,60,()=>'rgba(80,105,60,.5)',3,11,.7)},[3,1.5]);
 const roofM=lam({map:shingleT,side:THREE.DoubleSide,color:0x8d8178});
 const ang=Math.atan2(1.15,2.35),slope=Math.hypot(1.15,2.35);
 for(const s of [-1,1]){const r=add(new THREE.BoxGeometry(6,.08,slope+.25),roofM,0,3.36,s*1.17,hut);r.rotation.x=s*ang}
 const ridge=log(6.1,.09,hut,0,3.94,0,logM);ridge.rotation.z=Math.PI/2;
 {const sh=new THREE.Shape();sh.moveTo(-2.15,0);sh.lineTo(2.15,0);sh.lineTo(0,1.1);sh.closePath();const g=new THREE.ShapeGeometry(sh),uv=g.attributes.uv;for(let i=0;i<uv.count;i++)uv.setXY(i,uv.getX(i)*.4,uv.getY(i)*.6);
  const m=lam({map:plankT,color:0x7b5c3e,side:THREE.DoubleSide});for(const x of [-2.5,2.5]){const o=add(g,m,x,2.76,0,hut);o.rotation.y=Math.PI/2}}
 // косяки открытой стороны
 for(const s of [-1.86,1.86])add(new THREE.BoxGeometry(.18,2.72,.18),logM,2.5,1.36,s,hut);
 add(new THREE.BoxGeometry(.2,.18,3.9),logM,2.5,2.66,0,hut);
 // окно с тёплым светом в сторону берега и тропы
 const winT=canvas(128,128,g=>{const r=g.createRadialGradient(64,60,8,64,64,86);r.addColorStop(0,'#ffe2a6');r.addColorStop(1,'#b9712c');g.fillStyle=r;g.fillRect(0,0,128,128);g.fillStyle='#2b1c10';g.fillRect(60,0,8,128);g.fillRect(0,60,128,8)});
 for(const [z,ry] of [[2.17,0],[-2.17,Math.PI]]){const w=add(new THREE.PlaneGeometry(.9,.78),new THREE.MeshBasicMaterial({map:winT}),.5,1.55,z,hut);w.rotation.y=ry;
  for(const [dx,dy,sx,sy] of [[0,.44,1.12,.1],[0,-.44,1.2,.12],[-.5,0,.1,.9],[.5,0,.1,.9]])add(new THREE.BoxGeometry(sx,sy,.1),logM,.5+dx,1.55+dy,z,hut)}
 // труба
 add(new THREE.BoxGeometry(.5,1.3,.5),stoneM,-1.5,3.6,-.8,hut);add(new THREE.BoxGeometry(.62,.12,.62),stoneM,-1.5,4.3,-.8,hut);
 // камни фундамента
 instanced(rockGeo(.22,.3),stoneM,[].concat(...[-2.15,2.15].map(z=>Array.from({length:11},(_,i)=>[-2.5+i*.5,.05,z+R2(-.05,.05),rnd()*TAU,R2(.6,1)]))).map(a=>[a[0]+HUT[0],a[1],a[2]+HUT[1],a[3],a[4]]));

 // ---------- навес у берега
 const shed=new THREE.Group();shed.position.set(SHED[0],0,SHED[1]);scene.add(shed);
 for(const s of [-1,1]){const r=add(new THREE.BoxGeometry(3.1,.07,1.2),roofM,0,2.36,s*.5,shed);r.rotation.x=s*.48}
 for(const x of [-1.1,1.1]){for(const z of [-.75,.75])log(2.1,.07,shed,x,1.05,z,logM)}
 const back=add(new THREE.BoxGeometry(2.3,1.5,.08),lam({map:plankT,color:0x6f5439}),0,.85,.82,shed);
 [[-.8,.28,.4,.52],[-.8,.72,.3,.34],[.82,.22,.35,.42]].forEach(([x,y,z,w])=>add(new THREE.BoxGeometry(w,w*.85,w),lam({map:plankT,color:0x8d6b45}),x,y,z,shed));
 add(new THREE.TorusGeometry(.2,.045,8,20),lam({color:0x9a835c}),.35,1.15,.76,shed);

 // ---------- маяк: кирпич под облезлой краской, цоколь, карниз, дверь
 const brickT=canvas(512,128,(g,w,h)=>{g.fillStyle='#e8e4da';g.fillRect(0,0,w,h);g.strokeStyle='rgba(60,50,40,.22)';g.lineWidth=2;
  for(let r=0;r<9;r++){const y=r*15;g.beginPath();g.moveTo(0,y);g.lineTo(w,y);g.stroke();for(let x=(r%2)*16;x<w;x+=32){g.beginPath();g.moveTo(x,y);g.lineTo(x,y+15);g.stroke()}}
  speck(g,w,h,150,v=>v<.5?'rgba(70,60,45,.16)':'rgba(255,255,250,.2)',3,14,1);for(let i=0;i<46;i++){const x=rnd()*w,l=R2(20,110),gr=g.createLinearGradient(0,0,0,l);gr.addColorStop(0,'rgba(70,55,35,.32)');gr.addColorStop(1,'rgba(70,55,35,0)');g.fillStyle=gr;g.fillRect(x,0,R2(1,5),l)}
  speck(g,w,h,26,()=>'rgba(140,80,55,.55)',2,8,.6)},[6,2]);
 scene.children.forEach(o=>{const p=o.isMesh&&o.geometry.parameters;if(p&&p.height&&Math.abs(p.height-16/6)<.01&&o.position.x===TOWER[0]){o.material=lam({map:brickT,color:o.material.color.getHex(),emissive:0x0a0a0c})}});
 const tw=new THREE.Group();tw.position.set(TOWER[0],0,TOWER[1]);scene.add(tw);
 const stone=lam({map:stoneT,color:0x8b8c86});
 for(let row=0;row<3;row++){const n=28,r=3.2-row*.07;for(let i=0;i<n;i++){const a=(i+(row%2)*.5)/n*TAU;if(Math.abs(Math.atan2(Math.sin(a),Math.cos(a)))>Math.PI)continue;
   if(Math.abs(a-Math.PI/2)<.27)continue;const b=add(new THREE.BoxGeometry(r*TAU/n-.05,.3,.34),stone,Math.cos(a)*r,.16+row*.31,Math.sin(a)*r,tw);b.rotation.y=Math.PI/2-a}}
 for(const [y,rad] of [[5.35,2.72],[10.7,2.42]]){const t=add(new THREE.TorusGeometry(rad-.04,.07,6,48),stone,0,y+1.35,0,tw);t.rotation.x=Math.PI/2}
 for(let i=0;i<20;i++){const a=i/20*TAU;const c=add(new THREE.BoxGeometry(.16,.5,.6),stone,Math.cos(a)*2.28,15.72,Math.sin(a)*2.28,tw);c.rotation.y=Math.PI/2-a}
 const rail=add(new THREE.TorusGeometry(2.55,.045,6,48),lam({color:0x2a2f33}),0,17.2,0,tw);rail.rotation.x=Math.PI/2;
 for(let i=0;i<10;i++){const a=i/10*TAU;add(new THREE.BoxGeometry(.07,1.9,.07),lam({color:0x1c2226}),Math.cos(a)*1.5,17.2,Math.sin(a)*1.5,tw)}
 add(new THREE.SphereGeometry(.2,12,10),lam({color:0x2a2f33}),0,19.95,0,tw);add(new THREE.CylinderGeometry(.02,.02,1,6),lam({color:0x2a2f33}),0,20.5,0,tw);
 // дверь из досок в каменной раме, ступени и фонарик над входом
 const door=add(new THREE.PlaneGeometry(1.2,2.2),lam({map:plankT,color:0x6a4328,emissive:0x0c0604}),0,1.15,3.07,tw);
 for(const y of [.55,1.75])add(new THREE.BoxGeometry(1.15,.09,.03),lam({color:0x23282b}),0,y,3.09,tw);add(new THREE.SphereGeometry(.05,8,6),lam({color:0xb89b4a,emissive:0x221a06}),.4,1.15,3.12,tw);
 for(const s of [-.72,.72])add(new THREE.BoxGeometry(.24,2.3,.34),stone,s,1.15,3,tw);
 add(new THREE.BoxGeometry(1.75,.3,.4),stone,0,2.42,3,tw);add(new THREE.BoxGeometry(1.8,.14,.6),stone,0,.07,3.4,tw);
 add(new THREE.BoxGeometry(.18,.24,.18),new THREE.MeshBasicMaterial({color:0xffd58a}),0,2.75,3.14,tw);const dl=glow(TOWER[0],2.75,TOWER[1]+3.35,1.3);dl.material.opacity=.7;
 for(const h of [5.3,10.7]){const z=3.05-h/16+.17;add(new THREE.BoxGeometry(.9,.12,.22),stone,0,h-.55,z,tw);add(new THREE.BoxGeometry(.9,.14,.22),stone,0,h+.56,z-.06,tw);add(new THREE.BoxGeometry(.05,1,.05),stone,0,h,z,tw)}

 // ---------- лодка: гнутые борта из досок вместо ящика
 boat.children.filter(o=>o.isMesh&&o!==bl).forEach(o=>o.visible=false);
 const hullT=canvas(512,128,(g,w,h)=>{g.fillStyle='#c9b49a';g.fillRect(0,0,w,h);for(let i=0;i<4;i++){const s=R2(.85,1.08);g.fillStyle='rgba('+(170*s|0)+','+(140*s|0)+','+(112*s|0)+',.75)';g.fillRect(0,i*32,w,30);g.fillStyle='rgba(35,22,12,.8)';g.fillRect(0,i*32+30,w,2)}
  speck(g,w,h,420,v=>v<.6?'rgba(55,35,20,.35)':'rgba(235,215,180,.3)',.6,1.8,1);for(let x=24;x<w;x+=64)for(let y=8;y<h;y+=32){g.fillStyle='rgba(40,30,24,.8)';g.beginPath();g.arc(x,y,2.4,0,TAU);g.fill()}},[1,1]);
 // сечения вдоль лодки: z, полуширина по верху, полуширина по дну, высота борта
 const prof=[[1.62,.86,.62,.83],[1,.92,.72,.81],[0,.93,.74,.8],[-1,.9,.68,.82],[-1.75,.68,.42,.86],[-2.35,.38,.18,.92],[-2.8,.04,.02,1]];
 const strip=(f,g2,mat)=>{const pos=[],uv=[],idx=[];prof.forEach((p,i)=>{for(const [q,v] of [[f(p),0],[g2(p),1]]){pos.push(q[0],q[1],p[0]);uv.push((1.62-p[0])/4.4,v)}});
  for(let i=0;i<prof.length-1;i++){const a=i*2;idx.push(a,a+1,a+2,a+2,a+1,a+3)}const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));g.setIndex(idx);g.computeVertexNormals();return add(g,mat,0,0,0,boat)};
 const outM=lam({map:hullT,color:0x74402e,side:THREE.DoubleSide,emissive:0x100804}),inM=lam({map:hullT,color:0x765a40,side:THREE.DoubleSide,emissive:0x120c06});
 for(const s of [-1,1]){
  strip(p=>[s*(p[1]+.03),p[3]],p=>[s*(p[2]+.04),.26],outM);
  strip(p=>[s*Math.max(0,p[1]-.04),p[3]-.01],p=>[s*Math.max(0,p[2]-.03),.36],inM);
  const pts=prof.map(p=>V3(s*p[1],p[3]+.015,p[0]));add(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts),48,.05,8),lam({map:hullT,color:0x8a6c4c,emissive:0x140d06}),0,0,0,boat)}
 strip(p=>[-Math.max(0,p[2]-.02),.37],p=>[Math.max(0,p[2]-.02),.37],lam({map:plankT,color:0x60482f,side:THREE.DoubleSide,emissive:0x0c0804}));
 add(new THREE.BoxGeometry(1.76,.57,.09),inM,0,.55,1.62,boat);add(new THREE.BoxGeometry(1.64,.07,.36),inM,0,.65,.7,boat);
 for(const z of [-1,0,1])for(const s of [-1,1]){const r=add(new THREE.BoxGeometry(.06,.46,.08),inM,s*.79,.57,z,boat);r.rotation.z=-s*.36}

 // ---------- разбитая лодка: проломленный борт, голые шпангоуты, отлетевшие доски
 wreck.children.forEach(o=>o.visible=false);
 const oldM=lam({map:hullT,color:0x6b5a48,side:THREE.DoubleSide}),rib=lam({map:grainT,color:0x55402c});
 const shell=(s,from,to,jag)=>{const pos=[],uv=[],idx=[];const part=prof.slice(from,to);
  part.forEach((p,i)=>{const top=p[3]-.08-(jag?[.02,.3,.08,.36,.12,.28,.05][i%7]:0);pos.push(s*p[1]*.82,top,p[0]*.88,s*p[2]*.82,.16,p[0]*.88);uv.push(i/3,0,i/3,1)});
  for(let i=0;i<part.length-1;i++){const a=i*2;idx.push(a,a+1,a+2,a+2,a+1,a+3)}const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));g.setIndex(idx);g.computeVertexNormals();add(g,oldM,0,0,0,wreck)};
 shell(-1,0,7);shell(1,2,7,true);
 add(new THREE.BoxGeometry(.12,.14,3.4),rib,0,.15,-.3,wreck);
 for(const [z,h] of [[1.25,.7],[.7,.46],[.05,.62],[-.75,.55]])for(const s of [-1,1]){const r=add(new THREE.BoxGeometry(.07,h,.08),rib,s*.66,.16+h/2,z,wreck);r.rotation.z=-s*.22}
 for(const z of [1.25,.05,-.75])add(new THREE.BoxGeometry(1.15,.07,.1),rib,0,.19,z,wreck);
 add(new THREE.BoxGeometry(1.3,.6,.08),oldM,0,.46,1.42,wreck);
 [[1.5,-.2,.6,1.3],[1.15,.9,2.2,.9],[-1.5,-1.1,1.2,1.1],[-.4,-2.2,.1,.8]].forEach(([dx,dz,ry,l])=>{const o=add(new THREE.BoxGeometry(.16,.04,l),oldM,FUSES[1][0]+dx,.05,FUSES[1][1]+dz);o.rotation.y=ry});

 // ---------- рычаг: бетонная тумба, железный кожух и красная рукоять
 leverM.material=lam({color:0x6f7b80,emissive:0x11181a});leverM.scale.set(.42,1,.42);
 add(new THREE.SphereGeometry(.11,12,10),lam({color:0xb03a2c,emissive:0x2a0804}),0,.72,0,leverM).scale.set(1/.42*.9,.9,1/.42*.9);
 add(new THREE.BoxGeometry(.6,.22,.6),stone,LEVER[0],.11,LEVER[1]);
 const box2=lam({color:0x2f3b40,emissive:0x070a0b});
 for(const dz of [-.14,.14])add(new THREE.BoxGeometry(.42,.52,.06),box2,LEVER[0],.46,LEVER[1]+dz);
 const axle=add(new THREE.CylinderGeometry(.06,.06,.44,10),lam({color:0x9aa2a6}),LEVER[0],.62,LEVER[1]);axle.rotation.x=Math.PI/2;

 moon.intensity=.55;
}
