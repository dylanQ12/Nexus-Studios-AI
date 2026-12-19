(() => {
  const root = document.documentElement;
  const key = 'nexus.theme';
  function apply(value) {
    root.dataset.theme = ['light', 'dark'].includes(value) ? value : 'auto';
  }
  try { apply(localStorage.getItem(key)); } catch { apply('auto'); }
  document.addEventListener('DOMContentLoaded', () => {
    const select = document.querySelector('#theme');
    if(!select)return;
    window.addEventListener("storage",event=>{if(event.key===key){apply(event.newValue);select.value=root.dataset.theme;}});
    select.value = root.dataset.theme;
    select.onchange = () => {
      apply(select.value);
      try { localStorage.setItem(key, select.value); } catch {}
    };
    const button = document.querySelector('#reveal');
    if (button) button.onclick = () => {
      const input = document.querySelector('#id_password');
      const show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      button.textContent = show ? 'Ocultar' : 'Mostrar';
    };
  });
})();
