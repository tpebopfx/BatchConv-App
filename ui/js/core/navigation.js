import { $ } from '../components/dom.js';
import { state } from './state.js';
import { renderQueue } from '../modules/converter/queue.js';
import { loadEncoderCapabilities } from '../modules/encoder/workspace.js';
import { loadHistory } from '../pages/history.js';
import { loadLicenses } from '../pages/licenses.js';

function switchTab(name) {
  const fromMenu = $('side-menu').open;
  if (fromMenu) $('side-menu').querySelector('[data-dismiss]')?.click();
  document.querySelectorAll('.page').forEach((page) => {
    const active = page.id === `page-${name}`;
    page.hidden = !active;
    page.classList.toggle('is-visible', active);
  });
  document
    .querySelectorAll('[data-tab]')
    .forEach((button) => button.classList.toggle('is-active', button.dataset.tab === name));
  for (const button of document.querySelectorAll('.side-nav button, .tab')) {
    if (button.dataset.tab === name) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  }
  if (fromMenu || name === 'licenses') {
    window.scrollTo(0, 0);
    const title = $('page-' + name).querySelector('h1');
    title.tabIndex = -1;
    title.focus({ preventScroll: true });
  }
  if (name === 'licenses') loadLicenses();
  if (name === 'converter') renderQueue();
  if (name === 'history') loadHistory();
  if (name === 'encoder' && !state.caps) loadEncoderCapabilities();
}

export { switchTab };
