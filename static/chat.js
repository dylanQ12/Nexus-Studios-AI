(() => {
  const $=s=>document.querySelector(s);
  const auth=document.body.dataset.auth==='yes';
  const token=$('[name=csrfmiddlewaretoken]').value;
  const input=$('#text'),feed=$('#feed'),scroll=$('#scroll'),engine=$('#engine');
  const status=s=>$('#status').textContent=s;
  const post=(url,data,signal)=>fetch(url,{method:'POST',headers:{'X-CSRFToken':token},body:new URLSearchParams(data),signal});
  const el=(tag,text,cls)=>{const n=document.createElement(tag);n.textContent=text||'';if(cls)n.className=cls;return n;};
  function button(label,fn){const b=el('button',label);b.onclick=fn;return b;}
  let id='',archive=false,running=null,seq=0,requestNo=0,sticky=true;
  const mobile=matchMedia('(max-width:800px)');
  function sidebar(open){
    document.body.classList.toggle('fold',mobile.matches?open:!open);
    $('#menu').setAttribute('aria-expanded',String(open));
  }
  $('#menu').onclick=()=>sidebar(mobile.matches?!document.body.classList.contains('fold'):document.body.classList.contains('fold'));
  $('#shade').onclick=$('#fold').onclick=()=>sidebar(false);
  mobile.onchange=()=>sidebar(!mobile.matches);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&mobile.matches)sidebar(false);});
  function bottom(){scroll.scrollTop=scroll.scrollHeight;sticky=true;$('#down').hidden=true;}
  scroll.onscroll=()=>{sticky=scroll.scrollHeight-scroll.scrollTop-scroll.clientHeight<85;$('#down').hidden=sticky;};
  $('#down').onclick=bottom;
  $('#cancelAction').onclick=()=>$('#action').close('cancel');
  function confirmBox(title,message,value){
    const d=$('#action');d.returnValue='cancel';
    const ok=d.querySelector('[value=ok]');
    ok.textContent=title.startsWith('¿Eliminar')?'Eliminar':value===undefined?'Confirmar':'Guardar';
    ok.classList.toggle('danger',ok.textContent==='Eliminar');
    $('dialog h2').textContent=title;$('dialog p').textContent=message;
    $('#title').hidden=value===undefined;$('#title').value=value||'';
    return new Promise(resolve=>{
      d.onclose=()=>resolve(d.returnValue==='ok'?(value===undefined?true:$('#title').value.trim()):false);
      d.showModal();
      if(value!==undefined)$('#title').select();
    });
  }
  const profile=$('#profile'),memory=$('#memory');
  const ideas={
    general:['Organiza un rodaje de tres horas','Prepara una entrevista documental','Crea un plan de producción para una boda'],
    script:['Escribe un reel emotivo de 30 segundos','Crea tres aperturas para un documental','Guion de boda con voz en off'],
    camera:['Lista de planos para una quinceañera','Ilumina un retrato con una sola luz','Planifica una toma con dron al amanecer'],
    edit:['Estructura un highlight de 2 minutos','Diseña una transición sonora','Revisa mi flujo de color HLG a Rec.709']
  };
  const guides={general:'Organiza el rodaje, el equipo y las prioridades.',script:'De la primera imagen al cierre, con tiempos, voz y sonido.',camera:'Diseña la luz, los encuadres y el movimiento de cámara.',edit:'Trabaja el ritmo, el color y el diseño sonoro.'};
  let quality='fast';
  const prefs=$('#prefs'),local=$('#localOnly');
  document.addEventListener('click',e=>{if(!prefs.contains(e.target))prefs.open=false;});
  prefs.onkeydown=e=>{if(e.key==='Escape'){prefs.open=false;prefs.querySelector('summary').focus();}};
  for(const v of ['fast','deep'])if($('#'+v))$('#'+v).onclick=()=>{quality=v;mode();};
  local.onchange=mode;
  function mode(){
    engine.selectedIndex=local.checked||engine.options.length===1?0:1;
    memory.disabled=!engine.value;
    $('#activeMode').textContent=engine.value?(engine.options[1].dataset.premium==='yes'?'Nexus Pro · '+(quality==='deep'?'Profundo':'Ágil'):engine.options[1].textContent):'Estudio';
    if($('#fast')){
      for(const v of ['fast','deep']){
        $('#'+v).disabled=!engine.value;
        $('#'+v).setAttribute('aria-pressed',String(quality===v));
      }
      $('#depth').textContent=quality==='deep'?'Guiones y planes extensos · hasta 8192 tokens':'Ideas y tareas rápidas · hasta 2048 tokens';
    }
    const source=engine.selectedOptions[0].dataset.source;
    $('#privacy').textContent=source==='router'?'Las consultas que requieren IA se envían a OpenRouter. Evita datos sensibles.':source?'Modelo local · Las respuestas pueden contener errores':'Consulta directa de datos · Sin modelo generativo';
    $('#guide').textContent=source?'Consulta el estudio o prepara tu próxima sesión.':'Consulta información confirmada del estudio.';
    const premium=engine.selectedOptions[0].dataset.premium==='yes';
    $('#studio-tools').hidden=!premium;
    if(premium){
      $('#guide').textContent=guides[profile.value];
      $('#privacy').textContent='OpenRouter · Envío automático · Puede generar cargos';
    }
    const prompts=premium?ideas[profile.value]:['Dame tres ideas para una sesión al amanecer','Escribe un guion de 30 segundos','Propón una lista de planos'];
    document.querySelectorAll('.ideas button').forEach((b,i)=>{
      if(!b.dataset.original)b.dataset.original=b.textContent;
      b.textContent=premium?prompts[i]:b.dataset.original;
    });
  }
  profile.onchange=engine.onchange=mode; mode();
  async function history(offset=0){
    if(!auth)return;
    const current=++requestNo;
    try{
      const res=await fetch('/ia/historial/?'+new URLSearchParams({offset,archive:archive?'1':'0',q:$('#search').value}));
      const data=await res.json();
      if(current!==requestNo)return;
      const box=$('#threads');dismiss();
      if(!offset)box.replaceChildren();else $('#more-chats')?.remove();
      for(const t of data.threads){
        const b=button((t.favorite?'★  ':'')+t.title,()=>load(t.id));
        const entry=el('div','','thread');
        const more=tool('more','Opciones de '+t.title,()=>options(t,more));
        more.setAttribute('aria-expanded','false');
        entry.dataset.id=t.id;b.title=t.title;entry.classList.toggle('selected',t.id===id);entry.append(b,more);box.append(entry);
      }
      if(data.more){
        const more=button('Mostrar más',()=>history(offset+100));more.id='more-chats';box.append(more);
      }
      if(!offset&&!data.threads.length)box.append(el('p',archive?'Sin conversaciones archivadas.':'Sin conversaciones aquí.'));
    }catch{status('No se pudo consultar el historial. Recarga para comprobar la sesión.');}
  }
  function reset(){
    if(running)return;
    dismiss();tip=null;editor=null;seq++;id='';feed.replaceChildren();input.value='';input.style.height='auto';
    $('#intro').hidden=false;$('#ask').hidden=false;status('');
    if(mobile.matches)sidebar(false);
    history();
  }
  $('#new').onclick=()=>{if(auth&&archive)$('#archive').click();reset();input.focus();};
  if(auth){
    let delay;
    $('#search').oninput=()=>{clearTimeout(delay);delay=setTimeout(history,240);};
    $('#archive').onclick=()=>{
      archive=!archive;$('#archive').textContent=archive?'Volver a recientes':'Ver archivadas';
      $('#archive').setAttribute('aria-pressed',String(archive));history();
    };
    history();
  }
  let tip=null, menu=null, editor=null, switching=false;
  const paths={
    more:'M5 12h.01M12 12h.01M19 12h.01',
    edit:'M13 6l5 5M4 20l5-1L21 7l-5-5L4 14z',
    copy:'M9 9h12v12H9zM15 6V3H3v12h3',
    check:'M4 12l5 5L20 6',
    refresh:'M20 4v6h-6M4 20v-6h6M4 10a8 8 0 0 1 15-2l1 2M20 14a8 8 0 0 1-15 2l-1-2',
    trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7',
    star:'M12 2l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z',
    archive:'M3 3h18v5H3zM5 8v13h14V8M10 12h4',
    left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',
    send:'M12 20V4M5 11l7-7 7 7',stop:'M6 6h12v12H6z'
  };
  function icon(name){
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    const path=document.createElementNS(svg.namespaceURI,'path');
    svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');
    path.setAttribute('d',paths[name]);path.setAttribute('stroke-width',name==='more'?4:1.8);
    if(name==='stop')path.setAttribute('fill','currentColor');
    svg.append(path);return svg;
  }
  function tool(name,label,fn){
    const b=button('',fn);b.type='button';b.className='tool';
    b.title=label;b.setAttribute('aria-label',label);b.append(icon(name));return b;
  }
  function dismiss(){
    if(!menu)return;
    menu.trigger.setAttribute('aria-expanded','false');menu.remove();menu=null;
  }
  document.addEventListener('pointerdown',e=>{
    if(menu&&!menu.contains(e.target)&&!menu.trigger.contains(e.target))dismiss();
  });
  document.addEventListener('keydown',e=>{
    if(menu&&e.key==='Escape'){e.stopImmediatePropagation();menu.trigger.focus();dismiss();}
  },true);
  window.addEventListener('resize',dismiss);
  $('#threads').onscroll=dismiss;
  function options(t,trigger){
    if(menu?.trigger===trigger){dismiss();return;}
    dismiss();
    if(running||switching)return;
    menu=el('div','','options');menu.trigger=trigger;
    trigger.setAttribute('aria-expanded','true');
    for(const [action,name,label] of [['favorite','star',t.favorite?'Quitar de favoritos':'Añadir a favoritos'],['rename','edit','Renombrar'],['archived','archive',t.archived?'Restaurar':'Archivar'],['delete','trash','Eliminar']]){
      const b=button(label,()=>{dismiss();trigger.focus();modify(action,t);});
      b.prepend(icon(name));if(action==='delete')b.className='danger';menu.append(b);
    }
    document.body.append(menu);
    const r=trigger.getBoundingClientRect();
    menu.style.left=Math.max(8,Math.min(innerWidth-menu.offsetWidth-8,r.right-menu.offsetWidth))+'px';
    menu.style.top=Math.max(6,r.bottom+menu.offsetHeight+10<innerHeight?r.bottom+5:r.top-menu.offsetHeight-5)+'px';
    menu.firstChild.focus({preventScroll:true});
    menu.onfocusout=e=>{if(e.relatedTarget&&!menu?.contains(e.relatedTarget)&&e.relatedTarget!==trigger)dismiss();};
  }
  async function modify(action,t){
    if(running||switching)return;
    let title='';
    if(action==='rename'){
      title=await confirmBox('Renombrar conversación','',t.title);
      if(!title)return;
    }
    if(action==='delete'&&!await confirmBox('¿Eliminar conversación?','Se eliminarán «'+t.title+'» y todas sus versiones. Se conservará el registro de consumo. Esta acción es irreversible.'))return;
    try{
      const res=await post('/ia/hilo/'+t.id+'/',{action,title});
      if(!res.ok||res.redirected)throw Error();
      if(t.id===id&&(action==='delete'||action==='archived'))reset();
      else history();
      status(action==='delete'?'Conversación eliminada.':'Cambio guardado.');
    }catch{status('No se guardó el cambio.');}
  }
  async function load(thread,version=null,focus=null){
    if(running||switching)return;
    dismiss();
    const current=++seq;
    switching=true;
    try{
      const url='/ia/hilo/'+thread+'/';
      const res=version?await post(url,{action:'version',turn:version}):await fetch(url);
      if(!res.ok||res.redirected)throw Error();
      const data=await res.json();
      if(current!==seq||running)return;
      if(thread!==id){input.value='';input.oninput();}
      editor=null;id=thread;tip=data.tip;feed.replaceChildren();
      $('#intro').hidden=true;$('#ask').hidden=data.archived;
      const last=data.items.at(-1);
      if(last){

        profile.value=last.profile||'general';mode();
      }
      for(const t of data.items){
        const card=turn(t.question);
        card.answer.innerHTML=t.html;
        card.meta.textContent=t.status==='done'?t.model:'Respuesta incompleta';
        actions(card,t.question,t.engine,t.profile,t.pk,t.versions,data.archived);
      }
      status(data.archived?'Restaura el chat para continuar.':'');
      if(mobile.matches)sidebar(false);
      const target=feed.querySelector('[data-turn="'+(focus||version)+'"]');
      if(target)target.scrollIntoView({block:'start'});else bottom();
      for(const entry of document.querySelectorAll('.thread'))entry.classList.toggle('selected',entry.dataset.id===id);
    }catch{status('Conversación no disponible.');}
    finally{switching=false;}
  }
  function turn(question){
    $('#intro').hidden=true;
    const row=el('article'), answer=el('div','','answer'),meta=el('div','Consultando…','meta');
    const bubble=el('div',question,'question');
    row.append(bubble,answer,meta);feed.append(row);
    return {row,answer,meta,bubble};
  }
  function copyButton(label,get){
    const b=tool('copy',label,async()=>{
      try{
        await navigator.clipboard.writeText(get());b.replaceChildren(icon('check'));status('Copiado.');
        setTimeout(()=>b.replaceChildren(icon('copy')),1500);
      }catch{status('Selecciona el texto para copiarlo.');}
    });return b;
  }
  function edit(card,q,retry){
    if(running||switching)return;
    editor?.cancel();
    const box=el('div','','editor'),area=el('textarea'),buttons=el('div','','actions');
    editor=box;area.value=q;area.maxLength=4000;area.rows=4;area.setAttribute('aria-label','Editar mensaje');
    box.cancel=()=>{box.remove();card.bubble.hidden=false;card.tools.hidden=false;editor=null;};
    const save=button('Enviar',()=>{if(area.value.trim())retry(area.value.trim());});
    save.className='new';
    buttons.append(button('Cancelar',box.cancel),save);
    area.onkeydown=e=>{
      if(e.key==='Escape')box.cancel();
      if((e.ctrlKey||e.metaKey)&&e.key==='Enter')save.click();
    };
    card.bubble.hidden=true;card.tools.hidden=true;
    box.append(area,buttons);card.bubble.before(box);area.focus();
  }
  function actions(card,q,model,specialty,pk,versions=[],archived=false){
    const tools=el('div','','actions user-tools'),bar=el('div','','actions response-tools');
    card.tools=tools;if(pk)card.row.dataset.turn=pk;
    function retry(question){
      if(running||switching)return;
      const key=String(model||'');
      if(![...engine.options].some(o=>o.value===key)){status('El modelo anterior no está disponible.');return;}
      profile.value=specialty||'general';mode();
      submit(question,pk,card);
    }
    tools.append(copyButton('Copiar mensaje',()=>q));
    if(!archived)tools.append(tool('edit','Editar mensaje',()=>edit(card,q,retry)));
    if(versions.length>1){
      const i=versions.indexOf(pk);
      const prev=tool('left','Versión anterior',()=>load(id,versions[i-1]));
      const next=tool('right','Versión siguiente',()=>load(id,versions[i+1]));
      prev.disabled=i===0;next.disabled=i===versions.length-1;
      tools.append(prev,el('span',(i+1)+' / '+versions.length),next);
    }
    if(card.answer.textContent)bar.append(copyButton('Copiar respuesta',()=>card.answer.innerText));
    if(!archived)bar.append(tool('refresh','Regenerar respuesta',()=>retry(q)));
    if($('#config')&&pk&&card.answer.textContent){
      const draft=button('☆ Guardar en la base',async()=>{
        if(running||switching||!await confirmBox('Guardar borrador privado','Revisa el contenido y retira datos personales antes de publicarlo.'))return;
        try{
          const r=await post('/ia/hilo/'+id+'/',{action:'draft',turn:pk});
          const data=await r.json();
          if(!r.ok)throw Error(data.error||'Solo se guardan respuestas completas.');
          const link=el('a','Revisar borrador ↗');link.href=data.url;link.target='_blank';link.rel='noopener';draft.replaceWith(link);
        }catch(e){status(e.message);}
      });
      draft.className='saveFAQ';bar.append(draft);
    }
    card.bubble.after(tools);card.row.append(bar);
  }
  input.oninput=()=>{input.style.height='auto';input.style.height=Math.min(150,input.scrollHeight)+'px';};
  input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&!mobile.matches){e.preventDefault();if(!running)$('#ask').requestSubmit();}};
  document.querySelectorAll('.ideas button').forEach(b=>b.onclick=()=>{input.value=b.textContent;$('#ask').requestSubmit();});
  function busy(on){
    for(const ctrl of prefs.querySelectorAll('button,input'))ctrl.disabled=on;
    if(!on)mode();
    profile.disabled=engine.disabled=on;$('#new').disabled=on;
    $('#send').replaceChildren(icon(on?'stop':'send'));
    $('#send').title=on?'Detener':'Enviar';
    $('#send').setAttribute('aria-label',$('#send').title);
  }
  busy(false);
  $('#ask').onsubmit=async e=>{
    e.preventDefault();
    if(running){running.abort();return;}
    submit(input.value.trim());
  };
  async function submit(q,revise=null,original=null){
    if(!q||running||switching)return;
    const remote=engine.selectedOptions[0].dataset.source==='router';
    const specialty=profile.value;
    const useMemory=memory.checked;
    const payload={question:q,tip:tip||'',revise:revise||'',engine:engine.value,profile:specialty,memory:useMemory?"on":"off",thread:id,quality};
    prefs.open=false;
    editor?.cancel();dismiss();seq++;running=new AbortController();busy(true);status('');
    const model=engine.value,card=turn(q);
    let pk=null,actual=model;
    if(!original){input.value='';input.oninput();}
    bottom();
    let ended=false,frame=0,label='';
    try{
      const res=await post('/ia/enviar/',{...payload,remote:remote?'direct':''},running.signal);
      if(!res.ok||res.redirected||!res.headers.get('content-type')?.includes('text/event-stream')){
        const msg=(await res.json().catch(()=>({}))).error;
        throw Error(msg||'Revisa tu sesión o el modelo seleccionado.');
      }
      const reader=res.body.getReader(),decoder=new TextDecoder();
      let pending='';
      while(true){
        const {done,value}=await reader.read();if(done)break;
        pending+=decoder.decode(value,{stream:true});
        const pieces=pending.split('\n\n');pending=pieces.pop();
        for(const piece of pieces){
          if(!piece.startsWith('data: '))continue;
          const data=JSON.parse(piece.slice(6));
          if(data.kind==='start'){
            if(!id&&data.id)id=data.id;
            pk=data.pk;actual=data.engine;
            if(pk)tip=pk;
            if(original){
              if(revise)while(original.row.nextElementSibling!==card.row)original.row.nextElementSibling.remove();
              original.row.remove();
            }
            label=data.model||'';card.meta.textContent='Preparando respuesta…';card.answer.style.whiteSpace='pre-wrap';
          }else if(data.kind==='text'){
            if(!card.answer.firstChild)card.meta.textContent=label;
            if(card.answer.lastChild?.nodeType===Node.TEXT_NODE)card.answer.lastChild.appendData(data.value);
            else card.answer.append(document.createTextNode(data.value));
          }else if(data.kind==='end'){
            ended=true;card.answer.style.whiteSpace='';card.answer.innerHTML=data.html;
            card.meta.textContent=[label,data.metrics].filter(Boolean).join(' · ');
            if(data.status!=='done')card.meta.textContent=data.notice||'Respuesta incompleta.';
          }
          if(sticky&&!frame)frame=requestAnimationFrame(()=>{frame=0;if(sticky)bottom();});
        }
      }
      if(!ended)throw Error('Se interrumpió la conexión. Puedes regenerar la respuesta.');
    }catch(err){
      card.meta.textContent=err.name==='AbortError'?'Respuesta detenida.':err.message;
    }finally{
      cancelAnimationFrame(frame);running=null;busy(false);
      if(!pk&&original&&auth){
        card.row.remove();status(card.meta.textContent);return;
      }
      if(pk&&revise){
        const message=card.meta.textContent;
        await load(id,null,pk);
        const meta=feed.querySelector('[data-turn="'+pk+'"] .meta');
        if(meta)meta.textContent=message;
      }else{
        actions(card,q,actual,specialty,pk);
        if(sticky)bottom();history();
      }
    }
  };
  if($('#probe'))$('#probe').onclick=async()=>{
    const box=$('#models');box.textContent='Consultando…';
    try{
      const res=await post('/ia/modelos/',{provider:$('#provider').value});
      const d=await res.json();box.replaceChildren();
      if(d.error){box.textContent=d.error;return;}
      box.append(el('p',d.models.length+' modelos disponibles'));
      for(const m of d.models)box.append(el('p',m.id+(m.capabilities.length?' · '+m.capabilities.join(', '):'')));
    }catch{box.textContent='No se pudo consultar el proveedor.';}
  };
})();
