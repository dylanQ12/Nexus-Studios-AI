(()=>{
  const $=s=>document.querySelector(s);
  const v=$('video');
  if(!v)return;
  const review=$('#review'), note=$('textarea'), notice=$('#notice');
  let resume=0, autoplay=false, counted=false, last=-1;
  try {resume=Number(localStorage.getItem(v.dataset.memory))||0;} catch {}
  function update(){
    const t=Math.floor(v.currentTime);
    if(note){
      review.elements.second.value=t;
      $('output').textContent=[Math.floor(t/60),t%60].map(x=>String(x).padStart(2,'0')).join(':');
    }
    if(t!==last && v.readyState>=1){
      last=t;
      try {localStorage.setItem(v.dataset.memory,String(v.ended?0:t));} catch {}
    }
  }
  function play(){v.play().catch(()=>notice.textContent='Pulsa reproducir para continuar.');}
  v.onloadedmetadata=()=>{
    if(resume>0 && resume<v.duration)v.currentTime=resume;
    resume=0;
    v.playbackRate=Number($('#speed').value);
    if(autoplay)play();
    autoplay=false;
  };
  v.ontimeupdate=v.onseeked=update;
  v.onended=()=>{last=-1;update();};
  v.onerror=()=>notice.textContent='Video no disponible. Revisa tu conexión y el acceso a la galería.';
  v.onplaying=()=>{
    notice.textContent='';
    if(review && !counted){
      counted=true;
      const data=new FormData();
      data.set('csrfmiddlewaretoken',review.elements.csrfmiddlewaretoken.value);
      data.set('cut',review.elements.cut.value);
      data.set('action','play');
      fetch(location.href,{method:'POST',body:data}).catch(()=>{});
    }
  };
  $('#speed').onchange=e=>v.playbackRate=Number(e.target.value);
  $('#quality').onchange=e=>{
    autoplay=!v.paused;
    if(v.readyState)resume=v.currentTime;
    v.src=e.target.value;
    v.preload='metadata';
    v.load();
  };
  if(document.pictureInPictureEnabled && v.requestPictureInPicture){
    $('#pip').hidden=false;
    $('#pip').onclick=async()=>{
      try{
        if(document.pictureInPictureElement)await document.exitPictureInPicture();
        else await v.requestPictureInPicture();
      }catch{notice.textContent='Reproduce primero el video para abrir la ventana flotante.';}
    };
  }
  document.querySelectorAll('[data-seek]').forEach(b=>b.onclick=()=>{
    resume=Number(b.dataset.seek);
    if(v.readyState){v.currentTime=resume;resume=0;}
    play();
  });
  if(note){
    note.onfocus=()=>{v.pause();update();};
    review.onsubmit=()=>{update();};
  }
  if($('#decision'))$('#decision').onsubmit=e=>{
    if(note?.value.trim()){e.preventDefault();note.focus();notice.textContent='Guarda el comentario antes de decidir.';return;}
    if(!confirm(e.submitter.textContent+' · ¿Confirmar? Se cerrará la revisión de esta versión.'))e.preventDefault();
  };
})();
