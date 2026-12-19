(()=>{
 const $=q=>document.querySelector(q),grid=$('.choices'),sort=$('#sort'),organize=$('#organize');
 if(!grid)return;
 const cards=()=>[...grid.querySelectorAll('[data-key]')];
 const checks=()=>cards().map(card=>card.querySelector('input[name=assets]'));
 const selected=()=>checks().filter(c=>c.checked);
 const token=sort.querySelector('input').value;
 grid.querySelectorAll('img').forEach(img=>img.draggable=false);
 let dirty=false,busy=false;
 document.querySelector('.editor').oninput=()=>dirty=true;
 document.querySelector('.editor').onsubmit=()=>dirty=false;
 addEventListener('beforeunload',e=>{if(busy||dirty){e.preventDefault();e.returnValue=true}});
 function count(){
   const n=selected().length;
   $('#chosen').textContent=n+' seleccionados';
   $('#remove').disabled=!n;
   $('#all').textContent=n===cards().length?'Desmarcar todo':'Seleccionar todo';
 }
 $('#bulk').hidden=!cards().length;
 $('#all').onclick=()=>{const yes=selected().length!==cards().length;checks().forEach(c=>c.checked=yes);count()};
 grid.onchange=count;
 count();
 $('#remove').onclick=()=>{
   if(!selected().length||!confirm('¿Mover la selección a la papelera? Dejará de estar visible.'))return;
   const button=document.createElement('button');
   button.name='action';button.value='trash';button.formAction=sort.getAttribute('action');
   button.hidden=true;organize.append(button);organize.requestSubmit(button);
 };
 function move(card,before){
   grid.insertBefore(card,before);
   sort.querySelector('button').textContent='Guardar nuevo orden';
 }
 let dragged;
 for(const card of cards()){
   card.draggable=true;
   card.ondragstart=e=>{dragged=card;e.dataTransfer.setData('text/plain',card.dataset.key)};
   card.ondragend=()=>dragged=null;
   card.ondragover=e=>{if(dragged)e.preventDefault()};
   card.ondrop=e=>{
     if(!dragged||dragged===card)return;
     e.preventDefault();
     move(dragged,cards().indexOf(dragged)<cards().indexOf(card)?card.nextSibling:card);
   };
   for(const [label,up] of [['← Antes',true],['Después →',false]]){
     const btn=document.createElement('button');btn.type='button';btn.textContent=label;
     btn.onclick=()=>{const adjacent=up?card.previousElementSibling:card.nextElementSibling;
       if(adjacent){move(card,up?adjacent:adjacent.nextSibling);btn.focus()}};
     card.append(btn);
   }
 }
 sort.onsubmit=()=>{sort.querySelectorAll('[name=assets]').forEach(el=>el.remove());
   for(const card of cards()){
    const id=document.createElement('input');id.type='hidden';id.name='assets';id.value=card.dataset.key;sort.append(id)
   }
 };
 if($('#copy-link'))$('#copy-link').onclick=async e=>{
   const field=$('#private-link');field.select();
   try{await navigator.clipboard.writeText(field.value);e.target.textContent='Enlace copiado'}catch{e.target.textContent='Usa Ctrl + C para copiar'}
 };
 const drop=$('#drop'),send=$('#send-files'),status=$('#status'),overall=$('#overall');
 $('.queue').hidden=false;
 let jobs=[];
 function choose(files){
   if(busy)return;
   $('#jobs').replaceChildren();overall.value=0;
   jobs=[...files].map(file=>{
     const line=document.createElement('div'),name=document.createElement('span'),bar=document.createElement('progress');
     bar.max=100;bar.value=0;bar.setAttribute('aria-label',file.name);
     name.textContent=file.name;line.append(name,bar);$('#jobs').append(line);
     return {file,name,bar,done:false};
   });
   send.disabled=!jobs.length;send.textContent='Subir archivos';
 }
 $('#files').onchange=e=>choose(e.target.files);
 drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};
 drop.ondragleave=()=>drop.classList.remove('over');
 drop.ondrop=e=>{e.preventDefault();drop.ondragleave();choose(e.dataTransfer.files)};
 send.onclick=async()=>{
   if(busy)return;
   busy=true;send.disabled=true;$('#files').disabled=true;
   const album=$('#destination').value,total=jobs.reduce((v,j)=>v+j.file.size,0)||1;
   let sent=jobs.filter(j=>j.done).reduce((v,j)=>v+j.file.size,0);
   for(const job of jobs.filter(j=>!j.done)){
     const data=new FormData();data.append('photo',job.file);data.append('album',album);
     const xhr=new XMLHttpRequest();xhr.open('POST',grid.dataset.upload);xhr.timeout=180000;
     xhr.setRequestHeader('X-CSRFToken',token);xhr.responseType='json';
     xhr.upload.onprogress=e=>{if(e.lengthComputable){
       job.bar.value=100*e.loaded/e.total;
       overall.value=100*(sent+job.file.size*e.loaded/e.total)/total;
       job.name.textContent=job.file.name+' · '+(e.loaded===e.total?'Procesando':Math.floor(job.bar.value)+' %')
     }};
     await new Promise(resolve=>{xhr.onloadend=resolve;xhr.send(data)});
     job.done=xhr.status===200&&!!xhr.response?.id;
     if(job.done)sent+=job.file.size;
     job.bar.value=job.done?100:0;overall.value=100*sent/total;
     job.name.textContent=job.file.name+' · '+(job.done?'Guardado':xhr.response?.error||'Revisa el estado antes de reintentar');
   }
   busy=false;$('#files').disabled=false;
   send.disabled=jobs.every(j=>j.done);send.textContent=send.disabled?'Carga completa':'Reintentar pendientes';
   const link=document.createElement('a');link.href=location.pathname;link.textContent='Actualizar galería →';
   status.textContent=jobs.filter(j=>j.done).length+' de '+jobs.length+' guardados. ';status.append(link);
 };
})();
