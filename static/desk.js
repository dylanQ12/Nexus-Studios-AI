(() => {
  const menu = document.querySelector('#menu');
  const rail = document.querySelector('#rail');
  const mobile = matchMedia('(max-width:990px)');
  function expand(open) {
    const closing = !open && document.body.classList.contains('open');
    document.body.classList.toggle('open', open);
    menu.setAttribute('aria-expanded', String(open));
    document.querySelector('.wrap').inert = open;
    menu.textContent = open ? '× Cerrar' : '☰ Menú';
    if (open) rail.querySelector('nav a').focus();
    if (closing && mobile.matches) menu.focus({preventScroll:true});
  }
  mobile.addEventListener('change', () => expand(false));
  window.addEventListener('pageshow', () => expand(false));
  menu.onclick = () => expand(!document.body.classList.contains('open'));
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') expand(false);
  });
  document.addEventListener('click', e => {
    if (!e.target.closest('#rail,#menu')) expand(false);
  });
  const days = document.querySelectorAll('[data-day]');
  const jump = document.querySelector('#jump');
  const activities = Array.from(days).filter(day => day.querySelector('i'));
  function nextActivity(current) {
    if(!jump)return;
    const next=activities.find(day=>day.dataset.day>current);
    jump.hidden=!next;
    jump.onclick=next?()=>{next.click();if(jump.hidden)next.focus({preventScroll:true});}:null;
  }
  nextActivity(document.querySelector('[data-day][aria-pressed=true]')?.dataset.day);
  for (const button of days) {
    button.onclick = () => {
      const previous=document.querySelector('[data-day][aria-pressed=true]');
      for (const day of new Set([previous,button])) {
        if(!day)continue;
        day.setAttribute('aria-pressed', String(button === day));
        document.getElementById('day-' + day.dataset.day).hidden = button !== day;
      }
      document.querySelector('.agenda').scrollTop = 0;
      const selected = button.dataset.day;
      nextActivity(selected);
      document.querySelector('input[name=dia]').value = selected;
      const url = new URL(location.href);
      url.searchParams.set('dia', selected);
      history.replaceState(history.state, '', url);
      for (const a of document.querySelectorAll('[data-project], .pagination a, #proyectos > a')) {
        const target = new URL(a.href);
        target.searchParams.set('dia', selected);
        a.href = target.href;
      }
    };
  }
  const today = document.querySelector('#current');
  if (today) document.querySelector('#today').onclick = e => {
    e.preventDefault();
    today.click();
  };
})();
