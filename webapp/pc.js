// Управление для компьютера (мышь и клавиатура). На телефоне не делает ничего.
(()=>{
if(!matchMedia('(hover: hover) and (pointer: fine)').matches&&!/[?&]pc=1/.test(location.search))return;
document.documentElement.classList.add('pc');
// на мониторе картинке не нужна телефонная экономия пикселей
const px=Math.min(devicePixelRatio,2);R.setPixelRatio(px);if(typeof ratio!=='undefined')ratio=px;R.setSize(innerWidth,innerHeight);
const css=document.createElement('style');
css.textContent=`
#dot{position:fixed;left:50%;top:50%;width:5px;height:5px;margin:-3px;border-radius:50%;background:#fff8;box-shadow:0 0 3px #000;display:none;pointer-events:none;z-index:2}
#keys{position:fixed;left:14px;top:14px;max-width:260px;font:12px/1.7 ui-monospace,Menlo,monospace;color:#cfd8dc;text-shadow:0 1px 3px #000;pointer-events:none;z-index:2;display:none;opacity:.8}
#keys b{display:inline-block;min-width:16px;padding:0 5px;margin-right:6px;border:1px solid #cfd8dc77;border-radius:4px;text-align:center;font-weight:400}
.pc button,.pc #radio,.pc #diary{cursor:pointer}
.pc #diary:after{content:"щёлкни или Пробел ▸"}
.pc #act:after,.pc #act2:after{content:"E";display:block;width:20px;margin:6px auto 0;border:1px solid #cfd8dc77;border-radius:4px;font:11px/18px ui-monospace,monospace;opacity:.75}
.pc #act2:after{content:"Q"}
@media (min-width:900px){.pc #radio{max-width:560px}.pc #screen{font-size:17px}.pc #hud{font-size:18px}.pc #diary{width:360px;font-size:16px}}
`;
document.head.append(css);
const make=(id,html)=>{const d=document.createElement('div');d.id=id;d.innerHTML=html||'';document.body.append(d);return d};
const dot=make('dot'),help=make('keys','<b>WASD</b>идти<br><b>мышь</b>смотреть (щёлкни по игре)<br><b>E</b>действие<br><b>Пробел</b>реплика / дальше<br><b>1</b><b>2</b><b>3</b>ответ<br><b>F</b>на весь экран<br><b>Esc</b>вернуть курсор<br><b>H</b>скрыть подсказку');

// слова про пальцы и экран заменяются на мышь
const SWAP=[[/Греби: пальцем вниз слева, потом справа\./g,'Греби: клавиши A и D по очереди.'],
 [/Левой половиной экрана идёшь, правой осматриваешься\./g,'WASD или стрелки — ходить, мышь — осматриваться, E — действие.'],
 [/нажатием на рацию(\s*\([^)]*\))?/g,'пробелом или щелчком'],
 [/(проведи|проводи|веди|води) пальцем по экрану/gi,'$1 мышью, зажав кнопку'],
 [/(проведи|проводи|веди|води) пальцем/gi,'$1 мышью, зажав кнопку,'],[/веди конец по точкам/g,'тяни мышью конец по точкам'],[/Сотри соль пальцем/g,'Сотри соль мышью, зажав кнопку'],[/пальцем/g,'мышью']];
const fix=n=>{if(n.nodeType===3){let t=n.data;for(const [a,b] of SWAP)t=t.replace(a,b);t=t.replace(/кнопку,([.:!])/g,'кнопку$1');if(t!==n.data)n.data=t}else if(n.nodeType===1&&!/^(SCRIPT|STYLE)$/.test(n.tagName))n.childNodes.forEach(fix)};
fix(document.body);
new MutationObserver(l=>l.forEach(m=>{if(m.type==='characterData')fix(m.target);else m.addedNodes.forEach(fix)})).observe(document.body,{subtree:true,childList:true,characterData:true});

const canvas=R.domElement,busy=()=>(typeof mg!=='undefined'&&mg)||(typeof cs!=='undefined'&&cs);
const free=()=>running&&!busy(),locked=()=>document.pointerLockElement===canvas;
const lock=()=>{try{const p=canvas.requestPointerLock&&canvas.requestPointerLock();p&&p.catch&&p.catch(()=>{})}catch(e){}};
const turn=(dx,dy,k)=>{yaw-=dx*k;pitch=Math.max(-1,Math.min(1,pitch-dy*k))};
const shown=id=>{const e=document.getElementById(id);return e&&e.style.display==='block'};
let drag=null;
// ходьба только с клавиш: мышь крутит головой с любой половины экрана
addEventListener('pointerdown',e=>{
 if(e.pointerType!=='mouse'||e.target!==canvas||!free())return;
 e.stopPropagation();
 if(locked()){if(e.button===0){if(!next()&&shown('act'))document.getElementById('act').click()}return}
 drag={x:e.clientX,y:e.clientY,moved:0}},true);
addEventListener('pointermove',e=>{if(!drag||locked())return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.moved+=Math.abs(dx)+Math.abs(dy);drag.x=e.clientX;drag.y=e.clientY;if(free())turn(dx,dy,.005)},true);
addEventListener('pointerup',()=>{if(drag&&drag.moved<6&&free())lock();drag=null},true);
addEventListener('mousemove',e=>{if(locked()&&free())turn(e.movementX,e.movementY,.0024)});

const ARROW={ArrowUp:'KeyW',ArrowDown:'KeyS',ArrowLeft:'KeyA',ArrowRight:'KeyD'};
addEventListener('keydown',e=>{
 if(ARROW[e.code]&&free()){keys[ARROW[e.code]]=1;e.preventDefault()}
 if(e.repeat)return;
 if(e.code==='KeyF'){const d=document.documentElement;
  if(typeof tg!=='undefined'&&tg&&tg.isVersionAtLeast&&tg.isVersionAtLeast('8.0')&&tg.platform!=='unknown')tg.isFullscreen?tg.exitFullscreen():tg.requestFullscreen();
  else if(document.fullscreenElement)document.exitFullscreen();else d.requestFullscreen&&d.requestFullscreen().catch(()=>{})}
 if(e.code==='KeyH')help.hidden=!help.hidden;
 if(!running)return;
 if(e.code==='KeyQ'&&shown('act2'))document.getElementById('act2').click();
 const n=/^(Digit|Numpad)([1-9])$/.exec(e.code);
 if(n){const b=document.querySelectorAll('#screen button')[n[2]-1];if(b&&shown('radio'))b.click()}});
addEventListener('keyup',e=>{if(ARROW[e.code])keys[ARROW[e.code]]=0});
addEventListener('blur',()=>{for(const k in keys)keys[k]=0;drag=null});

let numbered=null;
(function tick(){requestAnimationFrame(tick);
 // курсор нужен для мини-игр, ответов и меню
 const choice=document.querySelector('#screen button');
 if(locked()&&(!free()||(choice&&shown('radio'))))document.exitPointerLock();
 if(choice&&choice!==numbered){numbered=choice;document.querySelectorAll('#screen button').forEach((b,i)=>b.prepend((i+1)+'. '))}
 dot.style.display=locked()?'block':'none';
 help.style.display=running&&!busy()&&!help.hidden&&innerWidth>=820?'block':'none'})();
})();
