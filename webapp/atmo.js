// Атмосфера комнат (главы 2 и 3): кино-цвет, виньетка, ореол лампы, лунный свет из окон, пыль.
// Руки не затрагивает: у них toneMapped:false, а виньетка внизу кадра сходит на нет.
function Atmo(scene,R,lamp,o){
 R.toneMapping=THREE.ACESFilmicToneMapping;R.toneMappingExposure=o.exposure||1.0;
 const v=document.createElement('div');v.style.cssText='position:fixed;inset:0;pointer-events:none;z-index:0;background:radial-gradient(ellipse 85% 75% at 50% 46%,transparent 45%,rgba(3,8,18,.42) 78%,rgba(2,5,12,.78) 100%);-webkit-mask-image:linear-gradient(#000 48%,transparent 72%);mask-image:linear-gradient(#000 48%,transparent 72%)';
 R.domElement.after(v);
 const tex=(w,h,draw)=>{const c=document.createElement('canvas');c.width=w;c.height=h;draw(c.getContext('2d'));return new THREE.CanvasTexture(c)};
 const dot=rgb=>tex(64,64,g=>{const r=g.createRadialGradient(32,32,0,32,32,32);r.addColorStop(0,'rgba('+rgb+',.9)');r.addColorStop(1,'rgba('+rgb+',0)');g.fillStyle=r;g.fillRect(0,0,64,64)});
 const add=m=>Object.assign(m,{transparent:true,depthWrite:false,blending:THREE.AdditiveBlending});

 const halo=new THREE.Sprite(add(new THREE.SpriteMaterial({map:dot('255,190,100'),fog:false})));halo.position.copy(lamp.position);halo.scale.setScalar(o.halo||1.6);scene.add(halo);

 // лунные столбы: от окна наискосок к полу, края и дальний конец растворяются
 const fade=tex(64,128,g=>{const d=g.getImageData(0,0,64,128);for(let y=0;y<128;y++)for(let x=0;x<64;x++){const i=(y*64+x)*4,a=Math.sin(Math.PI*(x+.5)/64)*Math.pow(1-y/128,1.3);d.data.set([255,255,255,255*a],i)}g.putImageData(d,0,0)});
 const shaftMat=add(new THREE.MeshBasicMaterial({map:fade,color:0x4f86ff,opacity:o.shaft||.3,side:THREE.DoubleSide,fog:false}));
 (o.windows||[]).forEach(w=>{ // w: центр окна x,y,z, ширина и высота
  const [x,y,z,wd,ht]=w,l=Math.hypot(x,z)||1,nx=-x/l,nz=-z/l,tx=-nz,tz=nx;
  [[y+ht*.45,2.3],[y-ht*.45,1.2]].forEach(([top,reach])=>{
   const P=(s,far)=>{const k=far?1.5:1,d=far?reach:.06;return[x+tx*s*wd/2*k+nx*d,far?.03:top,z+tz*s*wd/2*k+nz*d]};
   const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute([...P(-1),...P(1),...P(-1,1),...P(1,1)],3));
   g.setAttribute('uv',new THREE.Float32BufferAttribute([0,1,1,1,0,0,1,0],2));g.setIndex([0,2,1,1,2,3]);scene.add(new THREE.Mesh(g,shaftMat))});
  const cold=new THREE.PointLight(0x4f78d0,.6,3.6);cold.position.set(x+nx*.8,y,z+nz*.8);scene.add(cold)});

 // пыль висит в свете лампы
 const n=90,p=new Float32Array(n*3);for(let i=0;i<n;i++){const a=Math.random()*6.283,r=Math.sqrt(Math.random())*2.4;p.set([Math.cos(a)*r,.6+Math.random()*2.2,Math.sin(a)*r],i*3)}
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(p,3));
 const motes=new THREE.Points(g,add(new THREE.PointsMaterial({map:dot('255,230,180'),size:.022,opacity:.4})));scene.add(motes);

 return now=>{halo.material.opacity=Math.max(0,Math.min(.75,lamp.intensity*.42));motes.rotation.y=now/23000;motes.position.y=Math.sin(now/2100)*.04}}
