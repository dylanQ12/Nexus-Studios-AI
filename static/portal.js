(() => {
  const $ = selector => document.querySelector(selector);
  const menu=$('#account-menu');
  if(menu){
    menu.hidden=false;
    const expand=open=>{
      menu.setAttribute('aria-expanded',String(open));
      menu.textContent=open?'Cerrar':'Menú';
    };
    menu.onclick=()=>expand(menu.getAttribute('aria-expanded')!=='true');
    document.addEventListener('keydown',event=>{
      if(event.key==='Escape'&&menu.getAttribute('aria-expanded')==='true'){
        expand(false);
        menu.focus();
      }
    });
  }
  const filter = $('#filter');
  const gallery=$('.tiles');
  if (!gallery) return;
  const grid=$('#grid');
  grid.hidden=false;
  grid.onclick=()=>{
    const compact=gallery.classList.toggle('compact');
    grid.setAttribute('aria-pressed',String(compact));
    grid.textContent=compact?'Mosaico':'Cuadrícula';
  };
  const tiles = [...document.querySelectorAll('.tile')];
  const zip = $('.zip');
  let album='',shown=[],pictures=[];
  const tabs=document.querySelectorAll('.albums button');
  for(const tab of tabs)tab.onclick=()=>{
    album=tab.dataset.album;
    tabs.forEach(t=>t.setAttribute('aria-pressed',String(t===tab)));
    update();
  };
  function update() {
    const only = filter?.getAttribute('aria-pressed') === 'true';
    let chosen = 0, total=0;
    tiles.forEach(tile => {
      const favorite = tile.querySelector('.fav button')?.value === '0';
      tile.hidden = !!album && tile.dataset.album!==album;
      if(tile.hidden)return;
      total++;
      tile.hidden = only && !favorite;
      if (favorite) chosen++;
    });
    if(filter) $('#count').textContent = chosen + ' de ' + total + ' en favoritos';
    if(filter) $('#empty').hidden = !only || !!chosen;
    const list=tiles.filter(t=>!t.hidden);
    shown=list.map(t=>t.querySelector('.open'));
    pictures=shown.filter(b=>b.dataset.type==='image');
    gallery.dataset.total=list.length;
    if($("#start")) $("#start").hidden=pictures.length<2;
    if (zip) {
      zip.hidden = only && !chosen;
      const params=new URLSearchParams();
      if(only)params.set('favoritas','1');
      if(album)params.set('album',album);
      zip.search=params.toString();
      zip.textContent = only ? 'Descargar favoritos · ZIP' : album?'Descargar álbum · ZIP':'Descargar todo · ZIP';
    }
  }
  if(filter) filter.onclick = () => {
    filter.setAttribute('aria-pressed', String(filter.getAttribute('aria-pressed') !== 'true'));
    update();
  };
  update();
  for(const form of document.querySelectorAll('form.fav')){
    form.onsubmit = async event => {
      event.preventDefault();
      const button=form.querySelector('button');
      const data=new FormData(form);
      data.set('set',button.value);
      button.disabled=true;
      try {
        const res=await fetch(form.action,{method:'POST',body:data,headers:{Accept:'application/json'}});
        if (!res.ok) throw Error();
        const {favorite}=await res.json();
        button.value=favorite?'0':'1';
        button.textContent=favorite?'♥':'♡';
        button.setAttribute('aria-pressed',String(favorite));
        $('#notice').textContent=$('#feedback').textContent='';
        update();
        if(modal.open){
          if(active.closest(".tile").hidden){const first=visible()[0];stop();if(first)show(first);else modal.close();}
          else syncHeart();
        }
      } catch {
        $(modal.open?'#feedback':'#notice').textContent='No se guardó la selección. Recarga la página y vuelve a intentarlo.';
      } finally { button.disabled=false; }
    };
  }
  const modal=$('dialog'), img=$('dialog img'), video=$('dialog video');
  const stage=$('.stage'), slide=$('#slide'), zoom=$('#zoom');
  let active, timer=null;
  const visible=()=>shown;
  const photos=()=>pictures;
  function syncHeart(){
    if(!$('#heart'))return;
    const fav=active.closest('.tile').querySelector('.fav button');
    $('#heart').textContent=fav.textContent;
    $('#heart').setAttribute('aria-pressed',fav.getAttribute('aria-pressed'));
  }
  function stop(){
    clearInterval(timer);timer=null;
    slide.textContent='Presentación';
  }
  function magnify(big){
    stage.classList.toggle('big',big);
    zoom.textContent=big?'Ajustar':'Zoom 2×';
    stage.scrollLeft=big?stage.clientWidth/2:0;
    stage.scrollTop=big?stage.clientHeight/2:0;
  }
  function show(button){
    if(!button)return;
    $('#feedback').textContent='';
    active=button;
    video.pause();
    magnify(false);
    const isVideo=button.dataset.type==='video';
    img.hidden=zoom.hidden=isVideo;
    video.hidden=!isVideo;
    if(isVideo)video.src=button.dataset.src;
    else{
      if(video.hasAttribute("src")){video.removeAttribute("src");video.load();}
      img.src=button.dataset.src;img.alt=button.dataset.name;
      if(!matchMedia('(prefers-reduced-motion: reduce)').matches)img.animate([{opacity:.25},{opacity:1}],420);
    }
    const list=visible();
    $('.controls span').textContent=(list.indexOf(button)+1)+' / '+list.length+' · '+button.dataset.name;
    $('#prev').hidden=$('#next').hidden=list.length<2;
    slide.hidden=photos().length<2;
    syncHeart();
    const link=active.closest('.tile').querySelector('.bar a');
    $('#save').hidden=!link;
    if(link)$('#save').href=link.href;
    if(!modal.open)modal.showModal();
  }
  function mediaError(event){
    if(modal.open && !event.target.hidden){
      stop();
      $('#feedback').textContent='No se pudo cargar el archivo. Revisa tu conexión o vuelve a abrir la galería.';
    }
  }
  img.onerror=video.onerror=mediaError;
  function advance(delta){
    const list=timer?photos():visible();
    show(list[(list.indexOf(active)+delta+list.length)%list.length]);
  }
  function start(){
    if(timer){stop();return;}
    if(photos().length<2)return;
    if(!modal.open||active.dataset.type==='video')show(photos()[0]);
    magnify(false);
    slide.textContent='Pausar';
    timer=setInterval(()=>advance(1),4500);
  }
  if($('#start'))$('#start').onclick=start;
  slide.onclick=start;
  zoom.onclick=img.onclick=()=>{stop();magnify(!stage.classList.contains('big'));};
  if($('#heart')) $('#heart').onclick=()=>{stop();active.closest('.tile').querySelector('.fav button').click();};
  document.querySelectorAll('.open').forEach(b=>b.onclick=()=>show(b));
  $('#prev').onclick=()=>advance(-1);
  $('#next').onclick=()=>advance(1);
  modal.onkeydown=e=>{
    if(e.target===video)return;
    if(e.key==='ArrowRight')advance(1);
    if(e.key==='ArrowLeft')advance(-1);
  };
  let origin;
  stage.addEventListener('touchstart',e=>{
    origin=e.touches.length===1 && !img.hidden && !stage.classList.contains('big') ? e.touches[0] : null;
  },{passive:true});
  stage.addEventListener('touchcancel',()=>origin=null);
  stage.addEventListener('touchend',e=>{
    if(!origin)return;
    const dx=e.changedTouches[0].clientX-origin.clientX,dy=e.changedTouches[0].clientY-origin.clientY;
    origin=null;
    if(Math.abs(dx)>55 && Math.abs(dx)>Math.abs(dy)*1.6 && visible().length>1){
      stop();advance(dx<0?1:-1);
    }
  },{passive:true});
  $('#close').onclick=()=>modal.close();
  modal.onclose=()=>{stop();img.removeAttribute('src');video.pause();video.removeAttribute('src');video.load();};
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();});
})();
