(()=>{
 const form=document.querySelector('#load'), [send,pause]=form.querySelectorAll('button');
 const status=form.querySelector('output'), progress=form.querySelector('progress');
 const block=Number(form.dataset.block);
 let paused=false;
 const hex=bytes=>Array.from(bytes,n=>n.toString(16).padStart(2,'0')).join('');
 async function post(values){
   const data=new FormData(form);
   for(const [key,value] of Object.entries(values))data.set(key,value);
   const res=await fetch(location.href,{method:'POST',body:data});
   const obj=await res.json();
   if(!res.ok)throw Error(obj.error||'Transferencia interrumpida.');
   return obj;
 }
 form.onsubmit=async e=>{
   e.preventDefault();
   const file=form.querySelector('[type=file]').files[0];
   if(!file.size || file.size>10*1024**3 || !file.name.toLowerCase().endsWith('.mp4')){
     status.textContent='Se admite MP4 de hasta 10 GB.';return;
   }
   if(!crypto.subtle){status.textContent='Usa localhost o HTTPS.';return;}
   send.disabled=true;pause.disabled=false;paused=false;
   const display=(phase,n)=>{progress.value=100*n/file.size;status.textContent=phase+' · '+Math.floor(progress.value)+' %';};
   try{
     const digests=new Uint8Array(32*Math.ceil(file.size/block));
     for(let n=0;n<file.size;n+=block){
       if(paused)return;
       const bytes=await file.slice(n,n+block).arrayBuffer();
       digests.set(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),32*n/block);
       display('Verificando',n+bytes.byteLength);
     }
     if(paused)return;
     const fingerprint=hex(new Uint8Array(await crypto.subtle.digest('SHA-256',digests)));
     const job=await post({action:'begin',fingerprint,name:file.name,size:file.size,album:form.querySelector('[type=text]').value});
     let offset=job.received;
     display('Enviado',offset);
     while(offset<file.size){
       if(paused)return;
       const next=await post({action:'chunk',id:job.id,offset,part:file.slice(offset,offset+block)});
       offset=next.received;display('Enviado',offset);
     }
     location.reload();
   }catch(err){status.textContent='Carga interrumpida. Selecciona el mismo archivo para reanudar. '+(err.message||'');}
   finally{send.disabled=false;pause.disabled=true;if(paused)status.textContent='En pausa. Pulsa Subir o reanudar.';}
 };
 pause.onclick=()=>{paused=true;};
 document.querySelectorAll('.job').forEach(f=>f.onsubmit=e=>{
   if(e.submitter?.value==='discard'&&!confirm('¿Descartar esta carga y sus datos parciales?'))e.preventDefault();
 });
 if(document.querySelector('[data-refresh]'))setInterval(()=>{
   if(!send.disabled&&!form.querySelector('[type=file]').files.length&&!form.querySelector('[type=text]').value&&!document.hidden)location.reload();
 },12000);
})();
