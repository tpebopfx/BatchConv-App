import { state } from '../core/state.js';

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text = '') => {
  const n = document.createElement(tag);
  n.className = cls;
  n.textContent = text;
  return n;
};
const action = (text, fn, cls = 'text-button') => {
  const n = el('button', cls, text);
  n.type = 'button';
  n.onclick = fn;
  return n;
};

function showToast(message) {
  const toast = $('toast');
  toast.textContent = message;
  toast.classList.add('is-visible');
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => toast.classList.remove('is-visible'), 2800);
}

export { $, action, el, showToast };
