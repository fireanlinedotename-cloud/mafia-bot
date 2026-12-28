// озвучка Матвеича: записи fish.audio (голос «Дед»), по одной на реплику.
// Не загрузилась или реплики нет в списке — играет прежнее «бубнение».
window.VO=(()=>{
const BASE='https://platform.r2.fish.audio/tasks/2026-12-27/';
const LINES={
 'Матвеич я. Смотритель. Временный. Тридцать первый год временный.':'649caaedd1d74ad1a05da9bfee9df095',
 'Потому что лампа не горит. Для того тебя и позвали.':'7b3f54fc56414b70a763c6321b324430',
 'Обижаешь. С чабрецом. Но сперва свет.':'bfa140422608400d92983c4c283ee0a7',
 'Звать-то тебя как?':'a150dbd74cb748758f82fff8b8dab116',
 'Причалишь — топай в сторожку, где окно горит. Возьми фонарь.':'013c5c2c98994d1a85dbdbe1bd3593f8',
 'Да, лодка подтекает. Там ковшик, не стесняйся.':'c041aee70a63435d8e957094f1c6eded',
 'Есть один! Молодец. Э… а море-то зашевелилось.':'ce3a5c80e77b4b1bbf689ba1382e0321',
 'Фонарём на неё. Пока светишь, стоит.':'9c52cfe8458f41409d0a26deba81523c',
 'Это что ты там читаешь? Мой почерк. Не бери в голову, бессонница.':'fec3beba18d84ad48c21e6260b9590dd',
 'Все три! Теперь генератор.':'3961c1a3ee9a483995340ac1d320b1f9',
 'Рычаг у восточной тропы, он отскакивает. Дёрнул — и бегом заводить.':'8ebd76e3eb494ddabb07bac44e50cf1b',
 'Только он сухой. Канистра под навесом, у самого берега.':'26e7e63b13bb4e41b975a5afa7230b11',
 'Одна есть. Нужна вторая.':'b16ee8338a8b4c2287f655f0fc561d7f',
 'О, свет. Теперь слушай. Пробки выбило, а запасные я… разложил по острову. От чужих.':'59277bd5505145589eafe5d4ff3fa063',
 'От таких, что по берегу ходят. Увидишь — свети. Не любит.':'3f802323797049dd8529abaccdb2a76e',
 'Я бы рад. Спина. И возраст. И она меня знает.':'6033de606e4e4c3683d7f47de6642d8f',
 'Оно. Я сказал «оно».':'ab9aabea8e874d47898f54a35c54ae9b',
 'Три штуки: у поленницы, в разбитой лодке и на стуле. Стрелка покажет.':'38ba5c084e03488f98c7152b6b5bc3e1',
 'Щёлкни. Ну? Тишина? А, да. Я батарейки вынул, чтоб не сели.':'82654b6b88554ca1b745c6ea96dc8217',
 'Одна вроде на полке. Вторая… спроси у кота.':'b91eff520c8649129f2f1eb9c4647f16',
 'Обиделся. Ничего, он отходчивый. Года через два.':'a2f5e4adfcd84613801e4f9fc007e95a',
 'Выплюнул? Выплюнул. Забирай, пока он занят.':'f985a79dd2a44aedb911e6fb97d3028e',
 'Крышку заело? Тяни! И быстрее, прилив пошёл.':'3dc990827ca544fab353050eaef8b035',
 'Пусто? Странно. Я клал на стул.':'15cd8e0d26eb403c83f854e4323e51d4',
 '…Следы, значит. Их на свету не видно. Погаси фонарь, если духу хватит.':'c0d06c01c19e4a568172bbb969b1b41c',
 'Только помни: в темноте её ничем не остановишь.':'828a10150f6b4f9582242c7e5ee5cc5b',
 'Тяжёлая? Значит, полная. Неси аккуратно, не расплескай.':'5c2d0e04f91c4376b06c825fe36e4ca1',
 'Не схватывает. Сначала рычаг. Потом бегом сюда и дёргай шнур.':'9866d44d3eae4f5e842243630a9c03e6',
 'Шнур! Три раза, и в такт.':'1f900bf9e9ff43f6a5e0e87bf51141b7',
 'Живой? Она тебя до крыльца дотащила… то есть оно.':'e64ec349b3e4406185026fbedf2178f7',
 'В руке что? Выбрось. Мусор с моря.':'c35d63f9f31a4f67b9d2e9c88013d63b',
 'Опять в сенях. Спиной не поворачивайся, говорю.':'d1537218c69d4c49a4df5b8381aa6f93',
 'Кот?! Он пробку утащил. Бегом не догонишь.':'22b45e29fe254de4b351a0e83d08c073',
 'В сторожке на столе банка шпрот. Только я тебе не разрешал.':'75f9028e190646ce92afd0b4786fcab9',
 'Всё, залило. Обожди, схлынет, и давай ещё раз.':'d66b18e42b924d008653c767222e1a4b',
 'Ты наверху? Крути лампу. Найди это на берегу и держи, не отпускай.':'a80c9fccef3044caafc19ea0148dc0bd',
 'Нет там никого. Свети. СВЕТИ.':'64d78b0d9bac46e4a4f043b1cb1e2c87',
 '…Всё. Ушла.':'057f58ace60a4c519136f48abb1a6999',
 'Молодец. Теперь ты наш.':'5cd6a4f55a074213b4cfafe28b226092',
 'Приехали. Лодку не привязывай, она сама уйдёт. Шутка.':'91aec41fec5b4a8a8e23777362d0cf43',
 '…приём. Это лодка? Вижу огонёк. Живой, значит.':'3c8f2d16a116449cb6e7ed57bdb2a30b',
};
const SILENT='data:audio/wav;base64,UklGRiYAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQIAAAAAAA==';
const el=new Audio();let on=false,token=0;
// телефон разрешает звук только после касания
addEventListener('pointerdown',function unlock(){removeEventListener('pointerdown',unlock,true);if(on)return;el.src=SILENT;el.play().catch(()=>{})},true);
const find=t=>LINES[t]||(t.startsWith('Звать-то тебя как?')?LINES['Звать-то тебя как?']:null); // имя игрока не озвучено
// «имя»: вместо имени игрока звучит искажённый звук (name.mp3, сделан автором игры)
let nameBuf=null,nameSrc=null,timer=0;
function loadName(ac){return nameBuf||(nameBuf=fetch('name.mp3').then(r=>r.ok?r.arrayBuffer():Promise.reject())
 .then(a=>new Promise((ok,no)=>ac.decodeAudioData(a,ok,no))).catch(e=>{nameBuf=null;throw e}))}
function playName(ac,my){loadName(ac).then(buf=>{if(my!==token)return;const s=ac.createBufferSource();s.buffer=buf;s.connect(ac.destination);s.start();nameSrc=s}).catch(()=>{})}
function stop(){token++;on=false;el.onended=null;el.pause();clearTimeout(timer);if(nameSrc){try{nameSrc.stop()}catch(e){}nameSrc=null}}
function say(t,ac){stop();const id=find(t);if(!id)return;const my=token;
 const name=ac&&/записано: .+\.$/.test(t); // после записи звучит «имя»
 if(name){loadName(ac).catch(()=>{});el.onended=()=>{if(my===token)playName(ac,my)}}
 // запись не пошла: «имя» всё равно прозвучит, когда допечатается строка
 let failed=false;const fail=()=>{if(my!==token||failed)return;failed=true;on=false;if(name)timer=setTimeout(()=>playName(ac,my),t.length*55)};
 on=true;el.onerror=fail;el.src=BASE+id+'.mp3';el.play().catch(fail)}
return{say,stop,lines:LINES,get speaking(){return on}};
})();
