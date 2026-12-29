// Женщина из воды: модель her.glb (tools/make_her.py) вместо примитивов. Пока не загрузилась, стоят старые.
// head (если есть) и arms — те же группы, что и раньше: анимации в главах не меняются.
window.HerModel=function(her,arms,head,k,lit){
  Assets.model('her.glb',g=>{
    const part=n=>g.scene.getObjectByName(n);
    const L=new THREE.Vector3(.3,.75,.6).normalize(),v=new THREE.Vector3();
    const mat=lit?new THREE.MeshPhongMaterial({vertexColors:true,side:THREE.DoubleSide,shininess:30,specular:0x22343e,emissive:0x04080a})
                 :new THREE.MeshBasicMaterial({vertexColors:true,side:THREE.DoubleSide,fog:false});
    g.scene.traverse(o=>{if(!o.isMesh)return;
      if(!lit){const n=o.geometry.attributes.normal,c=o.geometry.attributes.color;   // сцена без света: тени запекаем в цвет
        for(let i=0;i<n.count;i++){const s=.45+.7*Math.max(0,v.fromBufferAttribute(n,i).dot(L));c.setXYZ(i,c.getX(i)*s,c.getY(i)*s,c.getZ(i)*s)}}
      o.material=mat;o.frustumCulled=false});
    const clear=p=>p.children.filter(o=>o.isMesh).forEach(o=>p.remove(o));
    const put=(o,p)=>{o.position.set(0,0,0);o.scale.setScalar(k);p.add(o)};
    const body=part('body'),h=part('head'),a=[part('armL'),part('armR')];
    if(!body||!h||!a[0]||!a[1])return;
    clear(her);if(head){clear(head);head.children.slice().forEach(o=>head.remove(o))}
    put(body,her);
    arms.forEach((p,i)=>{clear(p);p.position.set((i?1:-1)*.235*k,1.68*k,-.008*k);put(a[i],p)});
    if(head){head.position.set(0,1.8*k,0);put(h,head)}else{put(h,her);h.position.set(0,1.8*k,0);h.rotation.z=.16}
  });
};
