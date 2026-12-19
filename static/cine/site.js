const $ = s => document.querySelector(s);
const film = $('#film'), modal = $('dialog'), player = $('dialog video');
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const menu = $('#menu');
function setMenu(open) {
  menu.setAttribute('aria-expanded', String(open));
  menu.textContent = open ? 'Cerrar' : 'Menú';
}
menu.onclick = () => setMenu(menu.getAttribute('aria-expanded') !== 'true');
$('nav').onclick = () => setMenu(false);
document.addEventListener('keydown', e => { if (e.key === 'Escape') setMenu(false); });
const economical=()=>navigator.connection?.saveData || ['slow-2g','2g'].includes(navigator.connection?.effectiveType);
let requested=false, manual=false;
function autoPlay(){
  if(manual)return;
  requested=!motion.matches && !economical();
  sync();
}
addEventListener('load',()=>requestAnimationFrame(()=>requestAnimationFrame(autoPlay)),{once:true});
let visible = true;
function sync() {
  if (requested && visible && !document.hidden && !modal.open) {
    film.play().catch(() => { $('#pause').textContent = 'Reproducir'; });
  } else film.pause();
}
film.onplay = () => $('#pause').textContent = 'Pausar';
film.onpause = () => $('#pause').textContent = 'Reproducir';
const clock=$('#clock'), progress=$('.track div');
film.ontimeupdate = () => {
  const t=Math.floor(film.currentTime);
  const stamp=[Math.floor(t/60),t%60].map(n=>String(n).padStart(2,'0')).join(':');
  if(clock.textContent!==stamp)clock.textContent=stamp;
  progress.style.transform = 'scaleX(' + (film.currentTime / film.duration || 0) + ')';
};
$('#pause').onclick = () => { manual=true; requested = film.paused; sync(); };
document.addEventListener('visibilitychange',sync);
motion.onchange = () => {requested = !motion.matches && !economical(); sync();};
if ('IntersectionObserver' in window) {
  new IntersectionObserver(([entry]) => {visible=entry.isIntersecting; sync();}).observe(film);
  const observer = new IntersectionObserver(entries => entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add('show');
      observer.unobserve(entry.target);
    }
  }), {rootMargin:'0px 0px 4% 0px'});
  document.querySelectorAll('.shot,.split,#obra h2').forEach(el => observer.observe(el));
  document.body.classList.add('ready');
}
sync();
const shots = [...document.querySelectorAll('.shot')];
const activeShots = () => shots.filter(s => !s.hidden);
const fine = matchMedia('(pointer:fine) and (hover:hover)');
const dot = $('#pointer');
const still = $('dialog img');
let current, frame;
function scrollFrame() {
  frame=0;
  highlight();
  $('header').classList.toggle('glass',scrollY>30);
  if(!visible || motion.matches)return;
  const delta=Math.min(scrollY,film.offsetHeight);
  film.style.setProperty('--drift',delta*.23+'px');
  $('.copy').style.setProperty('--lift',delta*-.09+'px');
}
addEventListener('scroll',()=>{if(!frame) frame=requestAnimationFrame(scrollFrame);},{passive:true});
let index=0;
$('h1').setAttribute('aria-label',$('h1').innerText.replace(/\s+/g,' '));
const walker = document.createTreeWalker($('h1'),NodeFilter.SHOW_TEXT);
const nodes=[];
while(walker.nextNode()) nodes.push(walker.currentNode);
for(const node of nodes){
  node.replaceWith(...node.textContent.split(/(\s+)/).map(part=>{
    if(!part.trim()) return part;
    const word=document.createElement('span');
    word.className='word';
    word.textContent=part;
    word.style.setProperty('--i',index++);
    return word;
  }));
}
const frames=new WeakMap();
function stopPreview(s) {
  cancelAnimationFrame(frames.get(s));
  s.querySelector('video')?.pause();
  s.classList.remove('preview');
  s.style.removeProperty('--rx');
  s.style.removeProperty('--ry');
  dot.style.opacity=0;
}
function startPreview(s) {
  if(!fine.matches||motion.matches||modal.open) return;
  dot.textContent=s.dataset.video?'Reproducir':'Ampliar';
  const v=s.querySelector('video');
  if(!v || economical()) return;
  v.poster=s.querySelector("img").currentSrc;
  if(!v.src){
    v.onerror=()=>{
      if(s.dataset.local && s.dataset.local!==s.dataset.video){
        v.onerror=null;v.src=s.dataset.local;
      }
    };
    v.src=s.dataset.video;
  }
  v.play().then(()=>{if(!v.paused)s.classList.add('preview');}).catch(()=>{});
}
function viewer(s) {
  current=s;
  shots.forEach(stopPreview);
  if(!modal.open) modal.showModal();
  sync();
  const video=!s || !!s.dataset.video;
  still.hidden=video;
  player.hidden=!video;
  player.pause();
  player.replaceChildren();
  player.removeAttribute('src');
  player.removeAttribute('poster');
  if(s){
    const img=s.querySelector('img');
    still.alt=img.alt;
    if(!video)still.src=img.src;
    if(video){
      player.poster=img.currentSrc || img.src;
      const src=document.createElement("source");
      src.src=s.dataset.video;
      player.append(src);
      if(s.dataset.local && s.dataset.local!==s.dataset.video){
        const backup=src.cloneNode();backup.src=s.dataset.local;player.append(backup);
      }
    }
  } else {
    player.poster=film.poster;
    const sources=[...film.children].filter(el=>!el.hasAttribute('data-local'));
    const mp4=sources.find(el=>el.dataset.lite);
    if(mp4){
      const lite=mp4.cloneNode();lite.src=mp4.dataset.lite;player.append(lite);
    }
    sources.forEach(el=>{
      const source=el.cloneNode();
      if(el.dataset.full)source.src=el.dataset.full;
      player.append(source);
    });
  }
  player.load();
  if(video)player.play().catch(()=>{});
  $('#prev').hidden=$('#next').hidden=!s||activeShots().length<2;
  $('dialog p').textContent=s?s.dataset.title+(modal.dataset.sample==='1'?' · Muestra':''):$('#play').textContent.trim();
  if(!motion.matches){
    const element=video?player:still;
    if(s){
      const rect=s.getBoundingClientRect(), end=element.getBoundingClientRect();
      const x=rect.left+rect.width/2-end.left-end.width/2;
      const y=rect.top+rect.height/2-end.top-end.height/2;
      element.animate([{transform:'translate('+x+'px,'+y+'px) scale('+rect.width/end.width+')',opacity:.4},{transform:'none',opacity:1}],{duration:550,easing:'cubic-bezier(.2,.8,.2,1)'});
    }else element.animate([{opacity:0},{opacity:1}],400);
  }
}
function advance(step){
  const list=activeShots();
  if(current&&list.length>1)viewer(list[(list.indexOf(current)+step+list.length)%list.length]);
}
$('#prev').onclick=()=>advance(-1);
$('#next').onclick=()=>advance(1);
modal.onkeydown=e=>{
  if(e.target===player)return;
  if(e.key==='ArrowRight')advance(1);
  if(e.key==='ArrowLeft')advance(-1);
};
$('#play').onclick=()=>viewer(null);
$('#close').onclick=()=>modal.close();
modal.onclose=()=>{
  player.pause();player.removeAttribute('src');player.replaceChildren();player.load();sync();
};
for(const s of shots){
  s.onclick=()=>viewer(s);
  s.onpointerenter=()=>startPreview(s);
  s.onpointerleave=()=>stopPreview(s);
  s.onpointermove=e=>{
    if(!fine.matches||motion.matches||modal.open)return;
    cancelAnimationFrame(frames.get(s));
    frames.set(s,requestAnimationFrame(()=>{
    const rect=s.getBoundingClientRect();
    dot.style.opacity=1;
    dot.style.transform='translate3d('+(e.clientX-41)+'px,'+(e.clientY-41)+'px,0)';
    s.style.setProperty('--ry',((e.clientX-rect.left)/rect.width-.5)*5+'deg');
    s.style.setProperty('--rx',((e.clientY-rect.top)/rect.height-.5)*-5+'deg');
    }));
  };
}
document.querySelectorAll('[data-filter]').forEach(btn=>btn.onclick=()=>{
  document.querySelectorAll('[data-filter]').forEach(item=>item.setAttribute('aria-pressed',String(item===btn)));
  shots.forEach(s=>{
    stopPreview(s);
    s.hidden=!!btn.dataset.filter&&s.dataset.category!==btn.dataset.filter;
    if(!s.hidden&&!motion.matches)s.animate([{opacity:.1},{opacity:1}],380);
  });
});
const feature=$('.feature');
if(feature && shots.length){
  const spot=$('#spot');
  let selected=0;
  function showFeature(){
    const shot=shots[selected];
    const image=shot.querySelector('img');
    const thumb=spot.querySelector('img');
    thumb.src=image.srcset ? image.srcset.split(' ')[0] : image.src;
    spot.querySelector('strong').textContent=shot.dataset.title;
    spot.querySelector('b').textContent=String(selected+1).padStart(2,'0')+' / '+String(shots.length).padStart(2,'0');
  }
  showFeature();
  feature.hidden=false;
  if($('#forward'))$('#forward').onclick=()=>{selected=(selected+1)%shots.length;showFeature();};
  spot.onclick=()=>{
    if(shots[selected].hidden)$('[data-filter=""]')?.click();
    viewer(shots[selected]);
  };
}
const service=$('#id_service'), plan=$('select#id_package');
const planMap=JSON.parse($("#plan-map")?.textContent || "{}");
function syncPlan(){
  if(!plan)return;
  const available=new Set(Object.keys(planMap).filter(id=>planMap[id]===service.value));
  for(const opt of plan.options) opt.disabled=opt.hidden=!!opt.value&&!available.has(opt.value);
  if(!available.has(plan.value))plan.value='';
  plan.closest('.field').hidden=!available.size && !plan.closest('.field').querySelector('.errorlist');
}
if(service){
  service.addEventListener('change',syncPlan);
  syncPlan();
  document.querySelectorAll('.choose').forEach(link=>link.onclick=()=>{
    service.value=link.dataset.service;
    syncPlan();
    if(plan)plan.value=link.dataset.plan||'';
  });
}
const sections=[...document.querySelectorAll('nav a[href^="#"]')];
const targets=sections.map(link=>$(link.hash));
let highlighted=-2;
function highlight(){
  const atBottom=scrollY+innerHeight>=document.documentElement.scrollHeight-3;
  const line=innerHeight*.38;
  const index=atBottom?targets.length-1:targets.findIndex(target=>{
    const rect=target.getBoundingClientRect();
    return rect.top<=line && rect.bottom>line;
  });
  if(index===highlighted)return;
  highlighted=index;
  sections.forEach((link,i)=>{
    if(i===index)link.setAttribute('aria-current','location');
    else link.removeAttribute('aria-current');
  });
}
scrollFrame();
addEventListener('resize',highlight);
document.addEventListener('pointerdown',event=>{
  if(!event.target.closest('header'))setMenu(false);
});
const form=$('#contacto form');
if(form && document.querySelector('.preview-link')) form.addEventListener('submit',e=>e.preventDefault());
if(form && !document.querySelector('.preview-link')){
  const send=form.querySelector('.send');
  form.addEventListener('submit',()=>{send.disabled=true;send.textContent='Enviando…';});
  addEventListener('pageshow',()=>{if(send.disabled){send.disabled=false;send.textContent='Enviar solicitud ↗';}});
}
