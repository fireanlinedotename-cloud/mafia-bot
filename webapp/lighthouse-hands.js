// Глава 1: руки, кат-сцены, лестница с ламповой и дела жестами. Подключается из lighthouse.html.
// ---------- руки в кадре
const hands=new THREE.Group();cam.add(hands);
function hand2(side){const g=new THREE.Group(),SK=0xc79a7e,E=0x2a1810;box(.09,.045,.12,SK,0,0,0,g,E);for(let i=0;i<4;i++)box(.018,.025,.07,SK,-.033+i*.022,.004,-.088,g,E);box(.025,.025,.07,SK,-side*.06,0,-.02,g,E).rotation.y=side*.6;
 cyl(.055,.075,.34,0x35566a,0,-.005,.22,g).rotation.x=Math.PI/2;g.position.set(side*.2,-.27,-.52);hands.add(g);return g}
const rh=hand2(1),lh=hand2(-1);
const lantern=new THREE.Group();cyl(.028,.028,.2,0x8a2f25,0,0,0,lantern).rotation.x=Math.PI/2;cyl(.045,.032,.05,0xd8d0b0,0,0,-.12,lantern).rotation.x=Math.PI/2;lantern.position.set(0,.045,-.07);rh.add(lantern);
const ladle=new THREE.Group();cyl(.075,.055,.07,0x8a8f92,0,0,-.13,ladle);cyl(.016,.016,.16,0x55595c,0,.01,0,ladle).rotation.x=Math.PI/2;ladle.position.set(0,.04,-.08);ladle.rotation.y=1.13;rh.add(ladle);
const carry=new THREE.Group();box(.16,.2,.09,0x9c2f22,0,0,0,carry,0x2a0804);cyl(.015,.015,.11,0x23282b,0,.115,0,carry).rotation.z=Math.PI/2;[-.05,.05].forEach(e=>box(.014,.04,.028,0x23282b,e,.095,0,carry));carry.position.set(0,-.07,-.06);lh.add(carry);
let anim=null;const hands_=(type,d)=>{anim={type,t:0,d:d||.45}};
function handsStep(dt,now){
 const boatS=stage==='boat';
 const work=mg&&['hatch','cord','tin'].includes(mg.type);
 hands.visible=running&&!cs&&(work||!mg&&['boat','hut','fuses','tower'].includes(stage));
 ladle.visible=boatS;lantern.visible=!boatS&&stage!=='tower'&&!!(T.batt[0]&&T.batt[1]);carry.visible=!!T.jerry;
 const bob=walkingNow?Math.sin(now/110)*.012:Math.sin(now/700)*.004;
 newHands&&newHands(lantern.visible&&hands.visible);
 rh.position.set(.2,-.27+bob,-.52);lh.position.set(-.2,-.27-bob,-.52);rh.rotation.set(.15,.12,0);
 if(work){ladle.visible=lantern.visible=carry.visible=false;const k=mg.type==='tin'?0:Math.sin(Math.min(1,mg.k)*Math.PI/2);
  const up=mg.type==='hatch'?k*.12:-k*.13;rh.position.set(.09,-.24+up,-.5);lh.position.set(-.09,-.24+(mg.type==='hatch'?up:0),-.5);rh.rotation.x=lh.rotation.x=.3;return handsDress()}
 lh.rotation.x=0;
 if(anim){anim.t+=dt;const k=anim.t/anim.d,a=Math.sin(Math.min(1,k)*Math.PI);
  if(anim.type==='scoop'){rh.position.y+=k<.4?-a*.12:a*.16;rh.position.x-=a*.1;rh.rotation.x=k<.4?-a*.9:a*.8;rh.rotation.z=k>.5?-a*1.1:0}
  else{rh.position.z-=a*.22;rh.position.x-=a*.1;rh.position.y+=a*.08}
  if(k>=1)anim=null}
 handsDress()}
let walkingNow=false,newHands=null;
const skinHands=Hands.dress(rh,lh,['r:rest','l:rest','r:ladle','l:can','r:grab','l:grab','r:pinch','l:cup']);
// за что держатся кулаки в мини-играх: скоба крышки и рукоятка пускового шнура
const bar=(r,len,c,x,y,z,p)=>{const m=new THREE.Mesh(new THREE.CylinderGeometry(r,r,len,12),Hands.toon(c));m.position.set(x,y,z);p.add(m);return m};
const lidBar=new THREE.Group();bar(.012,.27,0x6a7074,-.09,0,-.06,lidBar).rotation.z=Math.PI/2;
for(const e of [-.225,.045]){bar(.01,.13,0x4a5054,e,-.01,-.12,lidBar).rotation.x=Math.PI/2-.15}rh.add(lidBar);
const pull=new THREE.Group();bar(.013,.11,0x8a2f25,0,0,-.06,pull).rotation.z=Math.PI/2;
const cordLine=bar(.0035,1,0x1c1c1c,0,0,0,pull);{const a=new THREE.Vector3(0,0,-.072),b=new THREE.Vector3(-.09,-.16,-.42),d=b.clone().sub(a);
 cordLine.scale.y=d.length();cordLine.position.copy(a).addScaledVector(d,.5);cordLine.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),d.normalize())}rh.add(pull);
// вызывается после handsStep: выбираем хват и подгоняем под экран
function handsDress(){
 const torch=!!newHands&&lantern.visible&&hands.visible,work=mg&&['hatch','cord','tin'].includes(mg.type);
 lidBar.visible=!!work&&mg.type==='hatch';pull.visible=!!work&&mg.type==='cord';
 const g=work&&{hatch:['grab','grab'],cord:['grab','rest'],tin:['pinch','cup']}[mg.type];
 skinHands(g?g[0]:torch?null:ladle.visible?'ladle':'rest',g?g[1]:carry.visible?'can':torch?null:'rest');
 Hands.fit(cam,hands,rh,lh,work?0:torch?.072:.2,torch?.38:ladle.visible&&cam.aspect>1?.86:.66)}

// ---------- внутри маяка: винтовая лестница и ламповая
const stairs=new THREE.Group();stairs.position.set(100,0,0);scene.add(stairs);
mesh(new THREE.CylinderGeometry(3,3,26,28,1,true),0x8d877a,0,13,0,0,stairs).material.side=THREE.BackSide;
cyl(.3,.3,26,0x3a3f43,0,13,0,stairs);
for(let i=0;i<64;i++){const a=i*.42,g=new THREE.Group();g.position.y=i*.34;g.rotation.y=-a;stairs.add(g);box(2.6,.09,.62,i%2?0x57422c:0x4d3a29,1.55,0,0,g,0x0c0804)}
for(let i=0;i<7;i++){const a=i*1.9+1,h=3+i*3;const w=box(.1,1,.6,0x2a4a5a,Math.cos(a)*2.93,h,Math.sin(a)*2.93,stairs,0x1a3040);w.rotation.y=-a}
const stairL=new THREE.PointLight(0xffc98a,0,9);stairs.add(stairL);
const RY=60,room=new THREE.Group();room.position.set(0,RY,0);scene.add(room);
cyl(3.8,3.8,.2,0x4a3826,0,-.1,0,room,28);cyl(3.8,3.8,.2,0x2a2f33,0,3.3,0,room,28);
for(let i=0;i<14;i++){const a=i/14*Math.PI*2+.22;box(.12,3.3,.12,0x2a2f33,Math.cos(a)*3.5,1.65,Math.sin(a)*3.5,room)}
cyl(.55,.7,.8,0x3a4044,0,.4,0,room,20);
const lens=mesh(new THREE.CylinderGeometry(.55,.55,1.2,20),0x7fb0b8,0,1.45,0,0x142a2e,room);lens.material.transparent=true;lens.material.opacity=.5;
for(let i=0;i<5;i++)mesh(new THREE.TorusGeometry(.57,.025,6,28),0xb89b4a,0,.95+i*.25,0,0x2a2208,room).rotation.x=Math.PI/2;
const burner=glow(0,RY+1.45,0,.01);
const grimeC=document.createElement('canvas');grimeC.width=grimeC.height=128;const grimeT=new THREE.CanvasTexture(grimeC),gg=grimeC.getContext('2d');
const grime=new THREE.Mesh(new THREE.CylinderGeometry(.6,.6,1.3,24,1,true,-1,2),new THREE.MeshBasicMaterial({map:grimeT,transparent:true,depthWrite:false}));grime.position.set(0,1.45,0);room.add(grime);
let wiped=new Set();
function dirty(){wiped=new Set();gg.globalCompositeOperation='source-over';gg.clearRect(0,0,128,128);gg.fillStyle='rgba(205,205,185,.82)';gg.fillRect(0,0,128,128);
 for(let i=0;i<260;i++){gg.fillStyle=i%2?'rgba(120,115,95,.5)':'rgba(240,240,225,.6)';gg.beginPath();gg.arc(Math.random()*128,Math.random()*128,1+Math.random()*4,0,7);gg.fill()}
 gg.fillStyle='rgba(60,75,80,.75)';gg.beginPath();gg.ellipse(84,70,13,16,0,0,7);gg.fill();[[68,52,-.6],[78,42,-.2],[90,40,.1],[101,47,.4],[104,72,1]].forEach(([a,b,r])=>{gg.beginPath();gg.ellipse(a,b,3.5,11,r,0,7);gg.fill()});grimeT.needsUpdate=true}
const crankG=new THREE.Group();crankG.position.set(-1.6,1.15,.5);room.add(crankG);
box(.7,1.1,.5,0x3a4044,-1.6,.55,.2,room);mesh(new THREE.TorusGeometry(.3,.035,8,24),0xb89b4a,0,0,0,0x2a2208,crankG);box(.6,.04,.04,0xb89b4a,0,0,0,crankG);ball2(.06,0x8a2f25,.3,0,.05,crankG);
function ball2(r,c,px,py,pz,p){return mesh(new THREE.SphereGeometry(r,10,8),c,px,py,pz,0x200808,p)}
const mug=cyl(.09,.08,.16,0x9c3b30,1.3,.9,.9,room);box(.5,.82,.5,0x57422c,1.3,.41,.9,room);
const match=new THREE.Group();cyl(.008,.008,.22,0xd8b070,0,0,0,match).rotation.x=Math.PI/2;ball2(.018,0x9c2f22,0,0,-.115,match);match.visible=false;room.add(match);
const roomL=new THREE.PointLight(0x9fbcd8,0,9);roomL.position.set(1,2.6,2);room.add(roomL);

// мелкие предметы для крупных планов
const kit=new THREE.Group();kit.position.set(TABLE[0],1,TABLE[1]);kit.visible=false;scene.add(kit);
const tube=mesh(new THREE.CylinderGeometry(.075,.075,.42,16,1,true,0,Math.PI),0x8a2f25,-.12,0,0,0x2a0804,kit);tube.rotation.z=Math.PI/2;tube.material.side=THREE.DoubleSide;
cyl(.11,.08,.1,0xd8d0b0,-.37,0,0,kit).rotation.z=Math.PI/2;
const cells=[0,1].map(i=>{const g=new THREE.Group();cyl(.05,.05,.16,0x2f8a55,0,0,0,g);cyl(.018,.018,.03,0xd8d8d8,0,.095,0,g);g.rotation.z=Math.PI/2;kit.add(g);return g});
const cap=cyl(.085,.085,.07,0x23282b,.4,0,0,kit);cap.rotation.z=Math.PI/2;
const tin=new THREE.Group();tin.position.set(TABLE[0],.96,TABLE[1]);tin.visible=false;scene.add(tin);cyl(.17,.17,.08,0xc9a13b,0,0,0,tin,24);
const lidHinge=new THREE.Group();lidHinge.position.set(-.16,.045,0);tin.add(lidHinge);cyl(.16,.16,.012,0xb9c0c4,.16,0,0,lidHinge,24);mesh(new THREE.TorusGeometry(.035,.009,6,14),0x55595c,.26,.015,0,0,lidHinge).rotation.x=Math.PI/2;

const fuelJet=cyl(.018,.03,.75,0xd8a63a,GEN[0]-.12,1.75,GEN[1]+.5);fuelJet.rotation.z=.25;fuelJet.visible=false;

// ---------- кат-сцены: камера едет сама, управление отключено
let cs=null,mg=null,holding=false;
const V=a=>new THREE.Vector3(a[0],a[1],a[2]),ease=k=>k*k*(3-2*k),mix=(a,b,k)=>V(a).lerp(V(b),k);
function cut(shots,done){cs={shots,i:0,t:0,done};document.body.classList.add('cine');$('skip').style.display='block';move=look=null;anim=null}
function endCut(){const d=cs.done;cs=null;document.body.classList.remove('cine');$('skip').style.display='none';cam.fov=72;cam.updateProjectionMatrix();d&&d()}
$('skip').onclick=endCut;
function cutStep(dt){
 const sh=cs.shots[cs.i];if(!cs.t&&sh.on)sh.on();cs.t+=dt;const k=Math.min(1,cs.t/sh.d),e=ease(k);
 if(sh.p){cam.position.copy(mix(sh.p[0],sh.p[1]||sh.p[0],e));cam.lookAt(mix(sh.l[0],sh.l[1]||sh.l[0],e))}
 const f=sh.fov||72;if(cam.fov!==f){cam.fov=f;cam.updateProjectionMatrix()}
 sh.tick&&sh.tick(k);
 if(k>=1){cs.i++;cs.t=0;if(cs.i>=cs.shots.length)endCut()}}
function arrival(){
 const door=[TOWER[0],1.6,TOWER[1]+3];
 cut([
  {d:3.4,p:[[-9,4,30],[-5,3,24]],l:[[TOWER[0],13,TOWER[1]],[TOWER[0],11,TOWER[1]]],on:()=>{scene.fog.density=.011;hiss(180,'lowpass',.8,3)}},
  {d:2.6,on:()=>scene.fog.density=.032,p:[[2,2.2,13],[-2,2,9]],l:[[HUT[0],1.6,HUT[1]]],fov:55},
  {d:2.8,p:[[.2,1.5,35.5],[0,1.5,32]],l:[door,door]}],()=>{stageT=0;scene.fog.density=.032})}
function herRises(after){
 const clearAt=a=>{for(let d=1;d<=7;d+=.4){const px=x-Math.sin(a)*d,pz=z-Math.cos(a)*d;if(pz>10.5||trees.some(t=>Math.hypot(px-t[0],pz-t[1])<1.9)||blocked(px,pz))return false}return true};
 let a=yaw;for(let i=0;i<24;i++){const t=yaw+(i%2?-1:1)*Math.ceil(i/2)*.262;if(clearAt(t)){a=t;break}}
 S.m=[x-Math.sin(a)*6,z-Math.cos(a)*6];const m=S.m,from=[x,1.6,z];
 her.visible=true;herLight.position.set(m[0],3,m[1]+1.5);
 cut([
  {d:2.2,p:[from],l:[[m[0],.4,m[1]]],on:()=>{tone('sine',80,35,.4,2);herLight.intensity=1.6},tick:k=>her.position.y=-2.6+2.6*ease(k)},
  {d:1.4,p:[from,mix(from,[m[0],1.8,m[1]],.55).toArray()],l:[[m[0],1.9,m[1]]],fov:45,on:()=>{hiss(1400,'bandpass',.4,1.2);buzz('heavy')}}],
 ()=>{yaw=a;her.position.y=0;herLight.intensity=0;S.m=[x-Math.sin(yaw)*16,Math.max(-44,z-Math.cos(yaw)*16)];after&&after()})}
function enterTower(){
 setStage('tower');queue=[];show(null);closeNote();her.visible=false;litFor=0;torch.intensity=0;$('fear').style.opacity=0;
 const climb=(a,b)=>k=>{const h=a+(b-a)*k+1,ang=h/.34*.42;cam.position.set(100+Math.cos(ang)*1.8,h+1.7+Math.abs(Math.sin(h*9))*.05,Math.sin(ang)*1.8);
  cam.lookAt(100+Math.cos(ang+.95)*1.6,h+.7,Math.sin(ang+.95)*1.6);stairL.position.set(cam.position.x-100,cam.position.y+.6,cam.position.z);const n=h*2.2|0;if(n!==cs.step){cs.step=n;tone('sine',110,60,.2,.08)}};
 cut([
  {d:2,p:[[x,1.6,z],[TOWER[0],1.5,TOWER[1]+3.6]],l:[[TOWER[0],1.3,TOWER[1]]],on:()=>hiss(300,'lowpass',.7,1.4)},
  {d:4.5,on:()=>{stairL.intensity=1.5;radio(M('Сто двенадцать ступеней. Я считал. Тридцать один год считал.'))},tick:climb(0,9)},
  {d:2.6,on:()=>radio(M('На сто тринадцатую не наступай.')),tick:climb(9,15)},
  {d:2.4,p:[[2.4,RY+1.9,3],[0,RY+1.6,2.8]],l:[[-1,RY+1,0],[0,RY+1.45,0]],on:()=>{stairL.intensity=0;roomL.intensity=1.1}}],
 ()=>{stairL.intensity=0;roomL.intensity=1.1;yaw=0;pitch=-.08;
  radio(M('Пришёл? Осмотрись. Стекло в соли, гиря внизу, горелка сухая. Всё по очереди.'),YOU('Тут кружка. Тёплая.'),M('…Начни со стекла.'))})}
function lampOn(){
 cut([
  {d:1.8,p:[[0,RY+1.5,2.6],[.6,RY+1.6,3]],l:[[0,RY+1.45,0]],on:()=>{radio(M('Горит! Тридцать ночей не горела.'));hiss(900,'lowpass',.7,1.6)},tick:k=>{burner.scale.setScalar(.3+ease(k)*2.6);roomL.intensity=1.1+ease(k)*2}},
  {d:3,p:[[14,9,-14],[10,12,-20]],l:[[TOWER[0],16,TOWER[1]]],on:()=>{beam.visible=true;lamp.material.color.setHex(0xffe9a0);play('generator',1.2,0)},tick:k=>beam.rotation.y=k*5}],
 ()=>{roomL.intensity=0;burner.scale.setScalar(.01);finale()})}

// ---------- дела руками
const meter=(a,w,m)=>{const mt=$('meter');mt.style.display='block';mt.children[0].style.cssText='left:'+a+'%;width:'+w+'%';mt.children[1].style.cssText=m===null?'width:0':'left:'+Math.min(97,m*100)+'%;width:3%'};
function play2(type,view,hint,extra){mg=Object.assign({type,view,k:0,n:0,t:0},extra);holding=false;move=look=null;anim=null;
 document.body.classList.add('mg');document.body.classList.toggle('low',type!=='pour');$('mgh').textContent=hint;$('mgh').style.display='block';
 $('hold').style.display=type==='pour'?'block':'none';$('hold').textContent='Держать: лить';cam.fov=60;cam.updateProjectionMatrix()}
function stopMg(){const t=mg&&mg.type;mg=null;holding=false;document.body.classList.remove('mg','low');$('mgh').style.display=$('hold').style.display=$('meter').style.display='none';
 kit.visible=tin.visible=match.visible=fuelJet.visible=false;if(t==='pour'){jerry.position.set(SHED[0],0,SHED[1]);jerry.rotation.z=0;jerry.visible=false}cam.fov=72;cam.updateProjectionMatrix()}
const hint=t=>$('mgh').textContent=t;
function loadTorch(){play2('batt',[[TABLE[0],1.75,TABLE[1]+.75],[TABLE[0],1,TABLE[1]]],'Вставь батарейки: проведи пальцем влево.');
 kit.visible=true;cells.forEach((c,i)=>c.position.set(.12+i*.04,.02,.17-i*.34));cap.position.set(.4,0,0)}
function openTin(){play2('tin',[[TABLE[0],1.6,TABLE[1]+.6],[TABLE[0],.96,TABLE[1]]],'Открой банку: проведи пальцем вправо.');tin.visible=true;lidHinge.rotation.z=0}
function pullHatch(){play2('hatch',[[FUSES[1][0],1.6,FUSES[1][1]+1.3],[FUSES[1][0],.2,FUSES[1][1]]],'Тяни крышку: проводи пальцем снизу вверх.')}
function pourFuel(){jerry.visible=true;play2('pour',[[GEN[0]+.4,2.6,GEN[1]+3.4],[GEN[0]-.2,1.4,GEN[1]]],'Держи, чтобы лить. Отпусти в зелёной зоне.')}
function pullCord(){play2('cord',[[GEN[0]+.6,2.2,GEN[1]+3],[GEN[0],.9,GEN[1]]],'Рвани шнур: проведи вниз, когда стрелка в зелёном.')}
function wipeLens(){play2('wipe',[[0,RY+1.5,2.8],[0,RY+1.45,0]],'Сотри соль пальцем.')}
function wind(){play2('wind',[[-1.6,RY+1.4,2.7],[-1.6,RY+1.15,.5]],'Крути ручку: води пальцем по кругу.',{turn:0,last:null})}
function light(){play2('match',[[0,RY+1.7,2.4],[0,RY+1.3,0]],'Чиркни: резко проведи пальцем по экрану.');match.visible=true}
function swipe(dx,dy,ms){
 if(!mg||mg.t>0)return;const t=mg.type;
 if(t==='batt'){if(mg.n<2){if(dx<-50){mg.n++;tone('square',500+mg.n*200,300,.12,.08);buzz('medium');if(mg.n===2)hint('Теперь крышку: ещё раз влево.')}}else if(dx<-50){mg.t=.01;tone('square',900,200,.12,.15);buzz('heavy');hint('Щёлк.')}}
 else if(t==='tin'&&dx>50){mg.n++;hiss(3500,'bandpass',.3,.25);buzz('medium');if(mg.n>=3){mg.t=.01;hint('Пахнет на весь остров.')}}
 else if(t==='hatch'&&dy<-50){T.pull++;mg.k=1;buzz('medium');tone('square',140+T.pull*25,90,.12,.18);if(T.pull>=6){T.tide=0;stopMg();gotFuse(1)}else hint('Поддаётся: '+T.pull+'/6')}
 else if(t==='cord'&&dy>60){const m=marker();if(m>.36&&m<.64){T.crank++;mg.k=1;buzz('medium');tone('sawtooth',60,110,.25,.4);hint('Схватывает: '+T.crank+'/3')}else{T.crank=Math.max(0,T.crank-1);hiss(300,'lowpass',.5,.3);hint('Чихнул. Лови зелёное.')}
  if(T.crank>=3){T.crank=-1;S.gen=true;stopMg();play('generator',2,0);buzz('heavy');radio(M('Пошла, родимая! Теперь к двери маяка. Не оглядывайся.'))}}
 else if(t==='match'&&Math.hypot(dx,dy)>70&&Math.hypot(dx,dy)/Math.max(1,ms)>.5){mg.n++;mg.k=.25;hiss(5000,'highpass',.35,.18);buzz('medium');if(mg.n>=2){mg.t=.01;hiss(1500,'bandpass',.3,.8);hint('Горит!')}else hint('Искра… Ещё разок.')}}
// касания по стеклу и ручке
const ray=new THREE.Raycaster();
function touch(e){
 if(mg.type==='wipe'){ray.setFromCamera({x:e.clientX/innerWidth*2-1,y:1-e.clientY/innerHeight*2},cam);const h=ray.intersectObject(grime)[0];if(!h)return;const px=h.uv.x*128,py=(1-h.uv.y)*128;
  gg.globalCompositeOperation='destination-out';gg.beginPath();gg.arc(px,py,17,0,7);gg.fill();grimeT.needsUpdate=true;
  for(let i=0;i<64;i++)if(Math.hypot(i%8*16+8-px,(i/8|0)*16+8-py)<18&&!wiped.has(i)){wiped.add(i);if(wiped.size%4===0)hiss(2500+Math.random()*1500,'bandpass',.12,.1)}
  if(wiped.size>=58){stopMg();grime.visible=false;T.tw=1;buzz('medium');page('Под солью, с той стороны стекла, отпечаток ладони. Стекло на высоте шестнадцати метров.',true)}}
 else if(mg.type==='wind'){const c=crankG.getWorldPosition(new THREE.Vector3()).project(cam),a=Math.atan2(e.clientY-(1-c.y)*innerHeight/2,e.clientX-(c.x+1)*innerWidth/2);
  if(mg.last!==null){let d=a-mg.last;d=Math.atan2(Math.sin(d),Math.cos(d));if(d>0){const n=mg.turn/(Math.PI/3)|0;mg.turn+=d;crankG.rotation.z-=d;if((mg.turn/(Math.PI/3)|0)>n){tone('square',220,160,.08,.05);buzz('light')}}}
  mg.last=a;meter(0,mg.turn/(Math.PI*8)*100,null);
  if(mg.turn>=Math.PI*8){stopMg();T.tw=2;tone('triangle',200,500,.15,.5);radio(M('Гиря наверху. Теперь огонь. Спички под кружкой.'),YOU('Под чьей кружкой?'),M('Зажигай.'))}}}
$('hold').onpointerdown=e=>{e.preventDefault();ac&&ac.resume();holding=true};
addEventListener('pointerup',()=>holding=false);addEventListener('pointercancel',()=>holding=false);
function mgStep(dt){
 cam.position.copy(V(mg.view[0]));cam.lookAt(V(mg.view[1]));
 if(mg.t>0){mg.t+=dt}
 if(mg.type==='batt'){cells.forEach((c,i)=>{const inn=mg.n>i;c.position.x+=((inn?-.22+(1-i)*.0+i*.17:.12+i*.04)-c.position.x)*.25;c.position.y+=((inn?0:.02)-c.position.y)*.25;c.position.z+=((inn?0:.17-i*.34)-c.position.z)*.25});
  cap.position.x+=((mg.t>0?.12:.4)-cap.position.x)*.25;if(mg.t>.9){stopMg();torchReady()}}
 else if(mg.type==='tin'){lidHinge.rotation.z+=(mg.n*.6-lidHinge.rotation.z)*.2;if(mg.t>1){stopMg();radio(M('Я ничего не видел.'))}}
 else if(mg.type==='hatch'){mg.k=Math.max(0,mg.k-dt*4);hint('Тяни вверх: '+T.pull+'/6. Вода: '+Math.ceil(T.tide)+' с');if(T.tide<=0){T.pull=0;stopMg()}}
 else if(mg.type==='pour'){const on=holding||keys.Space;jerry.position.set(GEN[0]-.75,1.75,GEN[1]+.5);fuelJet.visible=on;jerry.rotation.z+=((on?-1.3:0)-jerry.rotation.z)*.2;
  if(on){mg.k+=dt*.28;mg.n-=dt;if(mg.n<0){mg.n=.12;hiss(500+mg.k*1400,'bandpass',.2,.14)}}
  meter(68,22,mg.k);
  if(mg.k>1){mg.k=.3;holding=false;keys.Space=0;hiss(500,'lowpass',.7,.8);buzz('heavy');hint('Через край. Ещё раз, полегче.')}
  else if(!on&&mg.k>.68&&mg.k<.9){stopMg();T.jerry=0;T.fuel=true;radio(M(S.f.every(Boolean)?'Залил. Теперь рычаг у восточной тропы — и сразу заводить.':'Залил. Осталось собрать пробки.'))}}
 else if(mg.type==='cord'){mg.k=Math.max(0,mg.k-dt*3);cam.position.x+=Math.sin(mg.k*30)*.03*mg.k;meter(36,28,marker());
  if(S.lever<=clock){T.crank=-1;stopMg();radio(M('Рычаг отскочил. Давай заново.'))}}
 else if(mg.type==='wind'){meter(0,mg.turn/(Math.PI*8)*100,null)}
 else if(mg.type==='match'){mg.k=Math.max(0,mg.k-dt);const g=Math.min(1,mg.t);match.position.set(.35-g*.3,1.2+g*.2,1.1-g*.35+mg.k);
  if(mg.t>0)burner.scale.setScalar(.25+Math.random()*.08),burner.position.set(match.position.x,RY+match.position.y+.04,match.position.z-.115);
  if(mg.t>1.4){stopMg();burner.position.set(0,RY+1.45,0);T.tw=3;lampOn()}}}

// ---------- новая кисть с фонарём
// старый фонарь тоже не мелькает, пока качается модель
const oldTorch=v=>lantern.children.forEach(c=>c.visible=v);if(Hands.canLoad())oldTorch(false);
Hands.load(build=>{
 const R1=build(1);
   // фонарь держат как молоток: кулак вокруг корпуса, большой палец сверху вдоль него, луч вперёд
   const axis=new THREE.Vector3(-.76,0,-.65).normalize(),mid=new THREE.Vector3(0,-.031,-.064),rad=.0185;
   const sdf=p=>{const d=p.clone().sub(mid),t=d.dot(axis);return t<-.05||t>.09?1:d.addScaledVector(axis,-t).length()-rad};
   const V=[-.2,-1];R1.orient(axis.toArray(),[-.1,.13,-1],[0,-1,0],[V[0],V[1],0]);
   R1.wrap('index',sdf,.04);R1.wrap('middle',sdf,0);R1.wrap('ring',sdf,-.03);R1.wrap('pinky',sdf,-.07);
   R1.alongThumb(mid,axis,rad);
   // поза, подобранная в «Настройке руки» (радианы, поправки к расчётной)
   const P={index1:.925,index2:-.09,index3:.01,indexs:-.135,middle1:.27,middle2:-.105,middle3:.415,middles:-.33,ring1:.095,ring2:.025,ring3:.66,rings:-.5,pinky1:.705,pinky2:-.86,pinky3:.485,pinkys:-.5,
    t0u:-.08,t0s:-.115,t1u:-.08,t1s:-.115,t2u:-.725,t2s:-.51,wx:.4,wy:.015,wz:-1.305,fy:.005,fa:-.225,fb:-.195};
   ['index','middle','ring','pinky'].forEach(f=>R1.nudge(f,[P[f+1],P[f+2],P[f+3]],P[f+'s']));
   R1.nudgeThumb([0,1,2].map(i=>[P['t'+i+'u'],P['t'+i+'s']]));
   R1.hand.quaternion.premultiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(P.wx,P.wy,P.wz)));
   const torchG=new THREE.Group(),T=(r1,r2,h,c,y)=>{const geo=new THREE.CylinderGeometry(r1,r2,h,28);const m=new THREE.Mesh(geo,Hands.toon(c));m.position.y=y;m.add(new THREE.Mesh(geo,Hands.line(false,.0009)));torchG.add(m)};
   T(rad,rad,.13,0x9c3128,.013);T(.0205,.0205,.014,0x2c3033,-.055);T(.029,.019,.034,0x2c3033,.095);T(.03,.03,.014,0xb9b39a,.119);T(.0245,.0245,.002,0xfff2c0,.127);
   torchG.position.copy(mid);torchG.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),axis).premultiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(P.fa,P.fb,0)));torchG.position.y+=P.fy;R1.hand.add(torchG);
   R1.place([-.128,.04,.04],[.36,-.62,.7]);
 rh.add(R1.group);lantern.children.forEach(c=>c.visible=false);
 newHands=torch=>{R1.group.visible=torch};
 newHands(false)},()=>oldTorch(true));
