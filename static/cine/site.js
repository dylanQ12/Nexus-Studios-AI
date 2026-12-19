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
let requested=!motion.matches && !economical();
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
$('#pause').onclick = () => { requested = film.paused; sync(); };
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
  $('header').classList.toggle('glass',scrollY>30);
  if(!visible)return;
  const delta=Math.min(scrollY,film.offsetHeight);
  if (!motion.matches) {
    film.style.setProperty('--drift',delta*.23+'px');
    $('.copy').style.setProperty('--lift',delta*-.09+'px');
  }
}
addEventListener('scroll',()=>{if(!frame) frame=requestAnimationFrame(scrollFrame);},{passive:true});
scrollFrame();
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
  if(!v.src) v.src=s.dataset.video;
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
    still.src=img.src;
    if(video){player.poster=img.src;player.src=s.dataset.video;}
  } else {
    [...film.children].filter(el=>!el.media).forEach(el=>{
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
document.querySelectorAll('.choose').forEach(link => link.onclick = () => {
  $('#id_service').value = link.dataset.service;
});
