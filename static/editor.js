const editor=document.getElementById('web-editor');
for(const el of editor.querySelectorAll('.errorlist')) {
  const parent=el.closest('details');
  if(parent) parent.open=true;
}
editor.addEventListener('invalid',e=>{
  const group=e.target.closest('details');
  if(group)group.open=true;
},true);
for(const [source,target] of [['line1','one'],['line2','two'],['accent','accent']]){
  const field=editor.elements[source];
  field.oninput=()=>document.getElementById(target).textContent=field.value;
}
const total=editor.elements['faq-TOTAL_FORMS'], add=document.getElementById('add-question');
add.hidden=Number(total.value)>=30;
add.onclick=()=>{
  const copy=document.getElementById('new-question').content.cloneNode(true);
  for(const node of copy.querySelectorAll('[name],[id],[for]')){
    for(const attr of ['name','id','for'])if(node.hasAttribute(attr))node.setAttribute(attr,node.getAttribute(attr).replace('__prefix__',total.value));
  }
  const input=copy.querySelector('input');
  document.getElementById('questions').append(copy);
  total.value=Number(total.value)+1;
  add.hidden=Number(total.value)>=30;
  input.focus();
};

for(const key of ['palette','display','scale']){
  const control=editor.elements[key];
  control.addEventListener('change',()=>editor.dataset[key]=control.value);
}
editor.elements.tag.oninput=()=>document.getElementById('sample-tag').textContent=editor.elements.tag.value;
let dirty=false;
editor.addEventListener('input',()=>{dirty=true});
editor.addEventListener('submit',()=>{dirty=false});
window.addEventListener('beforeunload',event=>{
  if(dirty){event.preventDefault();event.returnValue=true}
});
