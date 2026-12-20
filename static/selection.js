(()=>{
 const form=document.querySelector('#choose');
 if(!form)return;
 const boxes=[...form.querySelectorAll('input[type=checkbox]')];
 const limit=Number(form.dataset.limit);
 const msg=document.querySelector('#msg');
 const note=b=>b.closest('article').querySelector('textarea');
 const selected=()=>boxes.filter(b=>b.checked);
 function update(){
   const n=selected().length;
   document.querySelector('#counter').textContent=n+' / '+limit+' fotos';
   form.querySelector('[value=submit]').disabled=!n;
 }
 form.querySelector('[value=draft]').disabled=false;
 for(const b of boxes){
   note(b).hidden=!b.checked;
   b.onchange=()=>{
     msg.textContent='';
     if(b.checked && selected().length>limit){
       b.checked=false;
       msg.textContent='Llegaste al límite. Desmarca otra foto para cambiarla.';
     }
     note(b).hidden=!b.checked;
     update();
   };
 }
 update();
 form.onsubmit=e=>{
   const rows=selected().map(b=>({id:Number(b.value),note:note(b).value}));
   if(e.submitter?.value==='submit' && !confirm('¿Confirmar el envío de '+rows.length+' fotos? Solo el estudio podrá reabrir la selección.')){
     e.preventDefault(); return;
   }
   form.elements.picks.value=JSON.stringify(rows);
 };
})();
