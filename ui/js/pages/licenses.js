import { $, el } from '../components/dom.js';
import { number } from '../core/format.js';
import { state, t } from '../core/state.js';

function filterLicenses() {
  if (!state.catalogReady) return;
  const query = $('license-filter').value.trim().toLowerCase();
  let count = 0;
  for (const group of $('license-list').children) {
    let visible = 0;
    for (const card of group.querySelectorAll('details')) {
      card.hidden = !card.dataset.search.includes(query);
      if (!card.hidden) visible++;
    }
    group.hidden = !visible;
    count += visible;
  }
  $('license-count').textContent = number(count);
  $('license-status').textContent = count ? '' : t('licenses.empty');
}

async function loadLicenseText(card, files, content) {
  if (!card.open || card.dataset.loaded) return;
  card.dataset.loaded = 'loading';
  content.dataset.i18n = 'licenses.loading';
  content.textContent = t('licenses.loading');
  try {
    const texts = await Promise.all(files.map(async (file) => {
      const response = await fetch('/license-text/' + encodeURIComponent(file));
      if (!response.ok) throw new Error('missing_notice');
      return response.text();
    }));
    delete content.dataset.i18n;
    content.replaceChildren();
    texts.forEach((text, i) => {
      if (files.length > 1) content.append(el('strong', 'license-file', files[i]));
      content.append(el('pre', '', text));
    });
    card.dataset.loaded = 'ready';
  } catch {
    delete card.dataset.loaded;
    content.dataset.i18n = 'licenses.retryText';
    content.textContent = t('licenses.retryText');
  }
}

async function loadLicenses() {
  if (state.catalogReady || state.loadingCatalog) return;
  state.loadingCatalog = true;
  $('license-retry').hidden = true;
  $('license-status').textContent = t('licenses.loading');
  try {
    const response = await fetch('/assets/licenses.json');
    if (!response.ok) throw new Error('missing_index');
    const groups = await response.json();
    const list = document.createDocumentFragment();
    for (const [group, entries] of Object.entries(groups)) {
      const section = el('section', 'license-group');
      const title = el('h2', 'eyebrow', t('licenses.' + group));
      title.dataset.i18n = 'licenses.' + group;
      section.append(title);
      for (const entry of entries) {
        const card = el('details', 'license-card');
        card.dataset.search = (entry.name + ' ' + entry.license).toLowerCase();
        const summary = el('summary', '');
        summary.append(el('strong', '', entry.name), el('small', '', entry.license));
        const content = el('div', 'license-text');
        card.append(summary, content);
        card.ontoggle = () => loadLicenseText(card, entry.files, content);
        section.append(card);
      }
      list.append(section);
    }
    $('license-list').replaceChildren(list);
    state.catalogReady = true;
    filterLicenses();
  } catch {
    $('license-status').textContent = t('licenses.error');
    $('license-retry').hidden = false;
  } finally {
    state.loadingCatalog = false;
  }
}

export { filterLicenses, loadLicenses };
