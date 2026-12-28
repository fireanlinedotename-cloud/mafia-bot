// озвучка Матвеича: записи fish.audio (голос «Дед»), по одной на реплику.
// Не загрузилась ни та ни другая или реплики нет в списке — играет прежнее «бубнение».
window.VO=(()=>{
// записи лежат в самой игре (webapp/voice/); ссылка fish.audio только запасная
const BASE='voice/',SPARE='https://platform.r2.fish.audio/tasks/',WAIT=3500;
const LINES={
 'Матвеич я. Смотритель. Временный. Тридцать первый год временный.':'2026-12-27/649caaedd1d74ad1a05da9bfee9df095',
 'Потому что лампа не горит. Для того тебя и позвали.':'2026-12-27/7b3f54fc56414b70a763c6321b324430',
 'Обижаешь. С чабрецом. Но сперва свет.':'2026-12-27/bfa140422608400d92983c4c283ee0a7',
 'Звать-то тебя как?':'2026-12-27/a150dbd74cb748758f82fff8b8dab116',
 'Причалишь — топай в сторожку, где окно горит. Возьми фонарь.':'2026-12-27/013c5c2c98994d1a85dbdbe1bd3593f8',
 'Да, лодка подтекает. Там ковшик, не стесняйся.':'2026-12-27/c041aee70a63435d8e957094f1c6eded',
 'Есть один! Молодец. Э… а море-то зашевелилось.':'2026-12-27/ce3a5c80e77b4b1bbf689ba1382e0321',
 'Фонарём на неё. Пока светишь, стоит.':'2026-12-27/9c52cfe8458f41409d0a26deba81523c',
 'Это что ты там читаешь? Мой почерк. Не бери в голову, бессонница.':'2026-12-27/fec3beba18d84ad48c21e6260b9590dd',
 'Все три! Теперь генератор.':'2026-12-27/3961c1a3ee9a483995340ac1d320b1f9',
 'Рычаг у восточной тропы, он отскакивает. Дёрнул — и бегом заводить.':'2026-12-27/8ebd76e3eb494ddabb07bac44e50cf1b',
 'Только он сухой. Канистра под навесом, у самого берега.':'2026-12-27/26e7e63b13bb4e41b975a5afa7230b11',
 'Одна есть. Нужна вторая.':'2026-12-27/b16ee8338a8b4c2287f655f0fc561d7f',
 'О, свет. Теперь слушай. Пробки выбило, а запасные я… разложил по острову. От чужих.':'2026-12-27/59277bd5505145589eafe5d4ff3fa063',
 'От таких, что по берегу ходят. Увидишь — свети. Не любит.':'2026-12-27/3f802323797049dd8529abaccdb2a76e',
 'Я бы рад. Спина. И возраст. И она меня знает.':'2026-12-27/6033de606e4e4c3683d7f47de6642d8f',
 'Оно. Я сказал «оно».':'2026-12-27/ab9aabea8e874d47898f54a35c54ae9b',
 'Три штуки: у поленницы, в разбитой лодке и на стуле. Стрелка покажет.':'2026-12-27/38ba5c084e03488f98c7152b6b5bc3e1',
 'Щёлкни. Ну? Тишина? А, да. Я батарейки вынул, чтоб не сели.':'2026-12-27/82654b6b88554ca1b745c6ea96dc8217',
 'Одна вроде на полке. Вторая… спроси у кота.':'2026-12-27/b91eff520c8649129f2f1eb9c4647f16',
 'Обиделся. Ничего, он отходчивый. Года через два.':'2026-12-27/a2f5e4adfcd84613801e4f9fc007e95a',
 'Выплюнул? Выплюнул. Забирай, пока он занят.':'2026-12-27/f985a79dd2a44aedb911e6fb97d3028e',
 'Крышку заело? Тяни! И быстрее, прилив пошёл.':'2026-12-27/3dc990827ca544fab353050eaef8b035',
 'Пусто? Странно. Я клал на стул.':'2026-12-27/15cd8e0d26eb403c83f854e4323e51d4',
 '…Следы, значит. Их на свету не видно. Погаси фонарь, если духу хватит.':'2026-12-27/c0d06c01c19e4a568172bbb969b1b41c',
 'Только помни: в темноте её ничем не остановишь.':'2026-12-27/828a10150f6b4f9582242c7e5ee5cc5b',
 'Тяжёлая? Значит, полная. Неси аккуратно, не расплескай.':'2026-12-27/5c2d0e04f91c4376b06c825fe36e4ca1',
 'Не схватывает. Сначала рычаг. Потом бегом сюда и дёргай шнур.':'2026-12-27/9866d44d3eae4f5e842243630a9c03e6',
 'Шнур! Три раза, и в такт.':'2026-12-27/1f900bf9e9ff43f6a5e0e87bf51141b7',
 'Живой? Она тебя до крыльца дотащила… то есть оно.':'2026-12-27/e64ec349b3e4406185026fbedf2178f7',
 'В руке что? Выбрось. Мусор с моря.':'2026-12-27/c35d63f9f31a4f67b9d2e9c88013d63b',
 'Опять в сенях. Спиной не поворачивайся, говорю.':'2026-12-27/d1537218c69d4c49a4df5b8381aa6f93',
 'Кот?! Он пробку утащил. Бегом не догонишь.':'2026-12-27/22b45e29fe254de4b351a0e83d08c073',
 'В сторожке на столе банка шпрот. Только я тебе не разрешал.':'2026-12-27/75f9028e190646ce92afd0b4786fcab9',
 'Всё, залило. Обожди, схлынет, и давай ещё раз.':'2026-12-27/d66b18e42b924d008653c767222e1a4b',
 'Ты наверху? Крути лампу. Найди это на берегу и держи, не отпускай.':'2026-12-27/a80c9fccef3044caafc19ea0148dc0bd',
 'Нет там никого. Свети. СВЕТИ.':'2026-12-27/64d78b0d9bac46e4a4f043b1cb1e2c87',
 '…Всё. Ушла.':'2026-12-27/057f58ace60a4c519136f48abb1a6999',
 'Молодец. Теперь ты наш.':'2026-12-27/5cd6a4f55a074213b4cfafe28b226092',
 'Приехали. Лодку не привязывай, она сама уйдёт. Шутка.':'2026-12-27/91aec41fec5b4a8a8e23777362d0cf43',
 '…приём. Это лодка? Вижу огонёк. Живой, значит.':'2026-12-27/3c8f2d16a116449cb6e7ed57bdb2a30b',
 // глава 2
 'Спину отпустило. Спускаюсь.':'2026-12-28/e50a29d049874beea719614df8b86a68',
 'Это ветер.':'2026-12-28/899c0d9be11044c69065e60ae1542ed9',
 'Допивай. Ночная смена твоя.':'2026-12-28/826ca0bad50e469ca0b8f158f2794627',
 'Во. Ровно по метку. Неси на плиту.':'2026-12-28/33ebfc50c33f43729fcc1929bfe0b387',
 'Глазунья как из столовой. Лучшей столовой.':'2026-12-28/956edf9e95164168abdd16ce61fed48b',
 'Поели. Теперь окно: дует из щели, доска у двери.':'2026-12-28/6262ada6d3764bb7a27d71edd2829d2e',
 'Перелил. Тряпка в углу. Ладно, давай заново.':'2026-12-28/81617aa4651e4589bfa0bb3190b9f576',
 'Горит. Пока кипит, глянь рацию на полке. Трещит, как дед на лавке.':'2026-12-28/5d45ab570a54463f8f279250e2d0a691',
 'Это я про себя.':'2026-12-28/ebb17d5223164fb7a75c008b0e5b009f',
 'Ровные какие. У меня так не выходит: руки с утра гуляют.':'2026-12-28/550b0fdc36c042bd9755b37352bad5fd',
 'Теперь яичницу. Сковорода на плите.':'2026-12-28/805453b89e7345cda2da50d7536d054b',
 'Уголь. Ничего, кот и уголь не ест. Давай ещё.':'2026-12-28/b83766ba209b4f44b57ad0196abd790d',
 'Воду из бочки. Дождевая, самая вкусная.':'2026-12-28/9112f133cdd045e88b29ba363fed80e0',
 'Спички на полке. Я их от кота прячу.':'2026-12-28/6d673fb7688f476489f629f2dfb470f5',
 'Он умный.':'2026-12-28/a616707d4f774d45ba4fa6933bee6944',
 'Во. Теперь не дует.':'2026-12-28/a5047f4d6cdb48a5a08652a810062c24',
 'Слышишь? Свистит. Нет… уже не свистит.':'2026-12-28/c801567b308544669daeee58035f74cf',
 'Я наверху. Весь вечер наверху.':'2026-12-28/0b6aa7bdd1304c84a726130758f7ad3f',
 'Кот. Конечно, кот.':'2026-12-28/12f9d2341e1c4914868c3c50612a02d3',
 'Способные лапки.':'2026-12-28/a1a6288727604d8e9f2f0233d7c788f4',
 'Мне тоже поначалу не нравилось. Привыкнешь.':'2026-12-28/2182da287e2a4fe68ac1b5b19b5eb0f7',
 'Кстати, где он? Найди, а то он голодный выходит на берег. Слушай, откуда мяучит.':'2026-12-28/de36f151554e4b048202619def4373df',
 'Пусто? Слушай лучше.':'2026-12-28/31b10570b9994a26b9d3bfbc3e15b6fe',
 'Туман. Коряга. Нервы.':'2026-12-28/4ee147171ff44b6f83e31c60e325b1a0',
 'Пей, остынет.':'2026-12-28/28dd6718429d49d0b615d901db9d1cc1',
 'Приехал на один сезон. Тридцать один год назад.':'2026-12-28/ca5696ceaa9147328f742724d0ebe8ab',
 'Видел фотку на стене? Катька. Ей тут шесть.':'2026-12-28/5290f35debf9435b860c604e03e5c558',
 'Тридцать семь, выходит.':'2026-12-28/166aeb4db691441e901a1fa938fae36d',
 'Смену сдать некому. Было некому.':'2026-12-28/56aa67b583874df395fbb272ef90e9ed',
 'Чай пей.':'2026-12-28/e8910575adb14c8ca161e1e2cbce8335',
 'Писала. Потом я перестал открывать.':'2026-12-28/8b7a80ecf0814f07bb6b2f1cb71fb946',
 'Страшно, когда долго не отвечал. Чем дольше, тем страшнее.':'2026-12-28/7eda85d8b8564dc1a179c98de863bf57',
 'А тебя на берегу кто-нибудь ждёт?':'2026-12-28/ae84014eaea04024af31e6b5d5c52d94',
 'Вот и хорошо. Отвечай им, пока не отвык.':'2026-12-28/05b23ca5e6fc49a7ab3fff71a1c9059b',
 'Ну… значит, тебе тут понравится.':'2026-12-28/8baf14187d6f4c05abdfc582a0596585',
 'Шучу. Наверное.':'2026-12-28/3a3743e3821f4b189797d85044481c67',
 'Если уйдёшь посреди чая, я обижусь. И напишу, так и знай.':'2026-12-28/70562136fa3c422d91c47a9bc262bc7b',
 'О-о, чистый звук. А теперь завтрак, на пустой желудок окна не чинят.':'2026-12-28/c45f9701bb2d42019114593fd4f5bfb5',
 'Хлеб на столе.':'2026-12-28/57f69d1d99b5458889bb6ebcca4221ec',
 'Утро. Ну, по часам. Доброе.':'2026-12-28/eff75f1181164ac7ba4b3d9aa86e11ed',
 'Ты вчера отработал, так что по уставу — чай. Чайник на плите.':'2026-12-28/4e6a14b21ece47cbacc2300094cc7a99',
 'Слышал? Это ветка.':'2026-12-28/9052ba3a6c674496bea4e1a18f9d9e1b',
 'Ну, за первую смену.':'2026-12-28/95cff90990c14aeda3fe13e0a32350d2',
 'Ты молодец. Лампу зажёг.':'2026-12-28/57b43cde6b5d4a109e24731c960bd92a',
 'Ты мне писал.':'2026-12-28/3d038a6e5d7d46e1b9695246455eb325',
 'Я в журнал переписал. Лампа с того часа ярче.':'2026-12-28/2a9f1ed033654c40a4013e6ed500d4bc',
};
const SILENT='data:audio/wav;base64,UklGRiYAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQIAAAAAAA==';
const unlockAudio=new Audio();let activeAudio=null,on=false,token=0;
// телефон разрешает звук только после касания
addEventListener('pointerdown',function unlock(){removeEventListener('pointerdown',unlock,true);if(on)return;unlockAudio.src=SILENT;unlockAudio.play().catch(()=>{})},true);
// реплика → что проиграть по очереди: записи и «имя» вместо имени игрока
const HELLO='Звать-то тебя как?';
function plan(t){
 if(LINES[t])return[LINES[t]];
 let m;
 if(t.startsWith(HELLO))return/записано: .+\.$/.test(t)?[LINES[HELLO],'name']:[LINES[HELLO]];
 if(m=/^Ну, за первую смену(, .+?)?\. Ты молодец\. Лампу зажёг\.$/.exec(t))
  return[LINES['Ну, за первую смену.'],...(m[1]?['name']:[]),LINES['Ты молодец. Лампу зажёг.']];
 // письмо игрока вслух не читается, только слова вокруг него
 if(/^Ты мне писал: «[\s\S]*»\. Я в журнал переписал\. Лампа с того часа ярче\.$/.test(t))
  return[LINES['Ты мне писал.'],LINES['Я в журнал переписал. Лампа с того часа ярче.']];
 return null}
// «имя»: вместо имени игрока звучит искажённый звук (name.mp3, сделан автором игры)
let nameBuf=null,nameSrc=null,timer=0,voiceSrc=null,context=null;
const decoded=new Map();
function loadBuffer(url,ac){
 if(!decoded.has(url))decoded.set(url,fetch(url).then(r=>r.ok?r.arrayBuffer():Promise.reject(new Error('HTTP '+r.status)))
  .then(data=>ac.decodeAudioData(data)).catch(e=>{decoded.delete(url);throw e}));
 return decoded.get(url)}
function loadName(ac){return nameBuf||(nameBuf=loadBuffer('name.mp3?v=2',ac).catch(e=>{nameBuf=null;throw e}))}
function playName(ac,my,then){loadName(ac).then(buf=>{if(my!==token)return;const s=ac.createBufferSource();s.buffer=buf;s.connect(ac.destination);
 s.onended=()=>{if(nameSrc===s)nameSrc=null;if(my===token&&then)then()};nameSrc=s;s.start()}).catch(()=>{if(my===token&&then)then()})}
function stop(){token++;on=false;clearTimeout(timer);if(activeAudio){activeAudio.onended=activeAudio.onerror=activeAudio.onplaying=null;activeAudio.pause();activeAudio=null}
 if(voiceSrc){voiceSrc.onended=null;try{voiceSrc.stop()}catch(e){}voiceSrc=null}
 if(nameSrc){nameSrc.onended=null;try{nameSrc.stop()}catch(e){}nameSrc=null}}
function say(t,ac){stop();const steps=plan(t);if(!steps)return;if(ac){context=ac;if(ac.state==='suspended')ac.resume().catch(()=>{})}on=true;const my=token;
 let i=0;
 function step(){if(my!==token)return;const id=steps[i++];if(!id){on=false;return}
  if(id==='name'){if(!ac)return step();return playName(ac,my,step)}
  let spare=false,failed=false,attempt=0,wait=0;
  const fail=n=>{if(my!==token||failed||n!==attempt)return;clearTimeout(wait);
   if(activeAudio){activeAudio.onended=activeAudio.onerror=activeAudio.onplaying=null;activeAudio.pause();activeAudio=null}
   if(voiceSrc){voiceSrc.onended=null;try{voiceSrc.stop()}catch(e){}voiceSrc=null}
   if(!spare){spare=true;return load(SPARE)}
   failed=true;on=false;step()};
  function load(base){if(my!==token)return;const n=++attempt;clearTimeout(wait);wait=timer=setTimeout(()=>fail(n),WAIT);
   if(base===BASE&&ac){loadBuffer(BASE+id+'.mp3',ac).then(buf=>{if(my!==token||n!==attempt||failed)return;clearTimeout(wait);
    const src=ac.createBufferSource();src.buffer=buf;src.connect(ac.destination);voiceSrc=src;
    src.onended=()=>{if(my!==token||n!==attempt||voiceSrc!==src)return;clearTimeout(wait);voiceSrc=null;step()};src.start()
   }).catch(()=>fail(n));return}
   const player=new Audio();activeAudio=player;player.preload='auto';player.src=base+id+'.mp3';
   player.onplaying=()=>{if(my===token&&n===attempt&&activeAudio===player)clearTimeout(wait)};
   player.onended=()=>{if(my!==token||n!==attempt||activeAudio!==player)return;clearTimeout(wait);activeAudio=null;
    player.onended=player.onerror=player.onplaying=null;step()};
   player.onerror=()=>fail(n);player.play().catch(e=>{if(e&&e.name!=='AbortError')fail(n)})}
  load(BASE)}
 step()}
function preload(t){const id=t&&(plan(t)||[])[0];if(id&&id!=='name'&&context)loadBuffer(BASE+id+'.mp3',context).catch(()=>{})}
return{say,stop,plan,preload,lines:LINES,get speaking(){return on}};
})();
