// Тяжёлые файлы (модели и звуки): сначала сохранённая копия на телефоне, потом бесплатное
// зеркало на GitHub Pages, и только если оно не ответило — сам сервер игры (его трафик ограничен).
// Заменили модель или звук под тем же именем — поменяйте номер в CACHE.
window.Assets=(()=>{
const MIRROR='https://fireanlinedotename-cloud.github.io/mafia-bot/',CACHE='keeper-files-1',HEAD=4000,BODY=25000;
let down=false;
// заглушка провайдера или страница ошибки вместо файла не должна попасть в игру и в кэш
function good(path,buf){const b=new Uint8Array(buf,0,Math.min(4,buf.byteLength)),name=path.split('?')[0];
 if(buf.byteLength<100)return false;
 if(name.endsWith('.glb'))return b[0]===0x67&&b[1]===0x6c&&b[2]===0x54&&b[3]===0x46;
 if(name.endsWith('.mp3'))return(b[0]===0x49&&b[1]===0x44&&b[2]===0x33)||b[0]===0xff;
 return true}
async function get(url,path,slow){
 const stop=window.AbortController?new AbortController():null;let timer=stop&&slow?setTimeout(()=>stop.abort(),HEAD):0;
 try{const r=await fetch(url,stop?{signal:stop.signal}:{});if(!r.ok)throw r.status;
  clearTimeout(timer);if(stop&&slow)timer=setTimeout(()=>stop.abort(),BODY);
  const copy=r.clone(),buf=await r.arrayBuffer();if(!good(path,buf))throw 'не тот файл';return{buf,copy}}
 finally{clearTimeout(timer)}}
// path: путь внутри игры, например 'waves.mp3' или 'vendor/right.glb'
async function buf(path){
 let store=null;const key=new URL(path,location.href).href;
 try{store=await caches.open(CACHE);const hit=await store.match(key);if(hit)return await hit.arrayBuffer()}catch(e){}
 let got=null;
 if(!down)try{got=await get(MIRROR+path,path,true)}catch(e){down=true}
 if(!got)got=await get(path,path,false);
 if(store)try{store.put(key,got.copy).catch(()=>{})}catch(e){}
 return got.buf}
// то же, что new THREE.GLTFLoader().load(...), но файл берётся через buf
function model(path,done,progress,fail){buf(path).then(b=>new THREE.GLTFLoader().parse(b,'',done,fail)).catch(e=>fail&&fail(e))}
return{buf,model,MIRROR,get down(){return down},set down(v){down=v}}})();
