// Материалы: рисунок дерева и штукатурки, блеск металла. Узор рисуется на холсте, файлов не качаем.
// Меняет только вид: геометрия, столкновения и логика те же.
function Detail(scene){
 const tex=draw=>{const c=document.createElement('canvas');c.width=c.height=256;draw(c.getContext('2d'));const t=new THREE.CanvasTexture(c);t.anisotropy=4;return t};
 let seed=11;const rnd=()=>(seed=seed*16807%2147483647)/2147483647;
 const gray=(v,a)=>'rgba('+v+','+v+','+v+','+(a===undefined?1:a)+')';
 const wood=tex(g=>{g.fillStyle=gray(232);g.fillRect(0,0,256,256);
  for(let i=0;i<130;i++){const x=rnd()*256,w=.6+rnd()*2.6,amp=rnd()*5,ph=rnd()*7;g.strokeStyle=rnd()<.72?gray(120,.08+rnd()*.22):gray(255,.2);g.lineWidth=w;g.beginPath();for(let y=0;y<=256;y+=16)g.lineTo(x+Math.sin(y/40+ph)*amp,y);g.stroke()}
  for(let i=0;i<4;i++){const x=rnd()*256,y=rnd()*256;for(let r=9;r>1;r-=2){g.strokeStyle=gray(90,.35);g.lineWidth=1.2;g.beginPath();g.ellipse(x,y,r*.7,r*1.8,0,0,7);g.stroke()}}});
 const plaster=tex(g=>{g.fillStyle=gray(228);g.fillRect(0,0,256,256);
  for(let i=0;i<2600;i++){const v=rnd()<.6?110:255;g.fillStyle=gray(v,.03+rnd()*.07);g.beginPath();g.arc(rnd()*256,rnd()*256,.6+rnd()*rnd()*7,0,7);g.fill()}});
 const WOOD=[0x5a432c,0x523c28,0x5f4a36,0x5a4533,0x6d5236,0x4a3826,0x57422c,0x3a2b1c,0x3f2f1f,0x8a6a45,0x6b4a2e,0x6a4a2c,0x503a26,0x4d3a29,0x2a241e,0x2a1e13];
 const WALL=[0x6a655a,0x8d877a,0xcfc9bb];
 const METAL=[0xb9c0c4,0xb89b4a,0x3a4044,0x2b2f33,0x8a8f92,0x2e3336,0x23282b,0x888888,0x55595c,0xc9a13b,0xcfd6da];
 scene.traverse(o=>{const m=o.material;if(!o.isMesh||o.isSkinnedMesh||!m||!m.isMeshLambertMaterial||m.map)return;const c=m.color.getHex();
  if(WOOD.includes(c)){// узор одного размера и на стене, и на ножке стула
   const p=o.geometry.parameters||{},big=p.width!==undefined?Math.max(p.width,p.depth):0;let t=wood;
   if(big>1.6){t=wood.clone();t.needsUpdate=true;t.wrapS=t.wrapT=THREE.RepeatWrapping;
    if(p.height<.3)t.repeat.set(Math.max(1,Math.round(p.width/1)),Math.max(1,Math.round(p.depth/1.6)));else t.repeat.set(Math.max(1,Math.round(big/.9)),Math.max(1,Math.round(p.height/1.8)))}
   m.map=t;m.color.multiplyScalar(1.08);m.needsUpdate=true}
  else if(WALL.includes(c)){const t=plaster.clone();t.needsUpdate=true;t.wrapS=t.wrapT=THREE.RepeatWrapping;if(o.geometry.type==='CylinderGeometry')t.repeat.set(8,1.4);m.map=t;m.color.multiplyScalar(1.08);m.needsUpdate=true}
  else if(METAL.includes(c))o.material=new THREE.MeshPhongMaterial({color:c,emissive:m.emissive,side:m.side,shininess:45,specular:0x6a6a62})});}
