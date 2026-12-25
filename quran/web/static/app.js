const state = {
  surah: 1,
  ayah: 1,
  ayahEnd: 0, // >ayah means range view (?a=..&ae=..)
  ayahCount: 7,
  view: 'ayah',
  surahs: [],
  index: {
    source: 'v2',
    screen: 'topics',
    topic: '',
    subTopic: '',
    topicsCache: null,
    meta: null,
  },
  graph: {
    network: null,
    nodeRefs: {},
  },
  words: {
    field: 'id',
    key: '',
    offset: 0,
    detail: null,
  },
  stats: {
    data: null,
    corpus: null,
  },
  wbw: {
    loadedKey: '',
  },
  treebank: {
    loadedKey: '',
  },
  page: {
    number: 1,
    pageCount: 604,
  },
  memorize: {
    level: 'some',
    seed: 1,
    data: null,
    revealed: new Set(),
    active: null,
  },
  roots: {
    key: '',
    lemmaKey: '',
    meaningKey: '',
    lemmaFilter: '',
    glossGroup: '',
    browseMode: 'root',
    letter: '',
    offset: 0,
    detail: null,
    letters: null,
    meaningLetters: null,
    letterRoots: null,
    letterLemmas: null,
    posLabels: null,
  },
  study: {
    tafsir: 'jalalayn',
  },
  thesaurus: {
    word: '',
    query: '',
    network: null,
  },
  oaths: {
    by: 'object',
    data: null,
  },
  hadith: {
    available: false,
    books: [],
    book: 'bukhari',
    number: 1,
    prev: null,
    next: null,
  },
};

const $ = (sel) => document.querySelector(sel);

let urlSyncPending = false;
let restoringFromHistory = false;

function showError(msg) {
  const el = $('#error');
  if (!msg) {
    el.classList.add('hidden');
    el.textContent = '';
    return;
  }
  el.textContent = msg;
  el.classList.remove('hidden');
}

// Accepts "2:255", "2 255" and the range form "5:44-47".
function parseRef(text) {
  const m = text.trim().match(/^(\d+)\s*[:\s]\s*(\d+)(?:\s*[-–]\s*(\d+))?$/);
  if (!m) throw new Error('Use surah:ayah or surah:ayah-ayah format');
  const surah = parseInt(m[1], 10);
  const ayah = parseInt(m[2], 10);
  const end = m[3] ? parseInt(m[3], 10) : 0;
  if (end && end < ayah) throw new Error('Range end must be after its start');
  return { surah, ayah, end: end > ayah ? end : 0 };
}

function refLabel(surah, ayah, end) {
  return end > ayah ? `${surah}:${ayah}-${end}` : `${surah}:${ayah}`;
}

// `end` > ayah selects the range view. Every caller that omits it gets a single ayah.
function setRef(surah, ayah, pushUrl = true, end = 0) {
  state.surah = surah;
  state.ayah = ayah;
  state.ayahEnd = end > ayah ? end : 0;
  const meta = state.surahs.find((s) => s.number === surah);
  state.ayahCount = meta ? meta.ayah_count : 999;
  $('#ref-input').value = refLabel(surah, ayah, state.ayahEnd);
  highlightSurah(surah);
  if (pushUrl) syncUrl();
}

function syncUrl({ replace = false, immediate = false } = {}) {
  if (restoringFromHistory) return;
  const commit = () => {
    const params = new URLSearchParams();
    params.set('s', String(state.surah));
    params.set('a', String(state.ayah));
    if (state.view === 'ayah' && state.ayahEnd > state.ayah) params.set('ae', String(state.ayahEnd));
    if (state.view !== 'ayah') params.set('view', state.view);
    if (state.view === 'page' || state.view === 'memorize') params.set('page', String(state.page.number));
    if (state.view === 'words' && state.words.key) {
      params.set('field', state.words.field);
      params.set('word', state.words.key);
    }
    if (state.view === 'roots') {
      if (state.roots.meaningKey) {
        params.set('meaning', state.roots.meaningKey);
      } else if (state.roots.lemmaKey) {
        params.set('lemma', state.roots.lemmaKey);
      } else if (state.roots.key) {
        params.set('root', state.roots.key);
        if (state.roots.lemmaFilter) params.set('lemma', state.roots.lemmaFilter);
      }
      if (state.roots.glossGroup) params.set('gloss_group', state.roots.glossGroup);
    }
    if (state.view === 'thesaurus') {
      if (state.thesaurus.word) params.set('w', state.thesaurus.word);
      else if (state.thesaurus.query) params.set('q', state.thesaurus.query);
    }
    if (state.view === 'oaths') params.set('by', state.oaths.by);
    if (state.view === 'hadith') {
      params.set('book', state.hadith.book);
      params.set('n', String(state.hadith.number));
    }
    const qs = params.toString();
    const url = qs ? `?${qs}` : window.location.pathname;
    if (replace) history.replaceState(null, '', url);
    else history.pushState(null, '', url);
  };
  if (immediate) {
    commit();
    return;
  }
  if (urlSyncPending) return;
  urlSyncPending = true;
  queueMicrotask(() => {
    urlSyncPending = false;
    commit();
  });
}

function highlightSurah(surah) {
  document.querySelectorAll('.surah-item').forEach((btn) => {
    btn.classList.toggle('active', parseInt(btn.dataset.surah, 10) === surah);
  });
}

async function loadMeta() {
  const res = await fetch('/api/meta');
  const data = await res.json();
  state.surahs = data.surahs;
  state.hadith.available = Boolean(data.hadith_available);
  const hadithTab = $('#tab-hadith');
  if (hadithTab) hadithTab.classList.toggle('hidden', !state.hadith.available);
  renderSurahList();
  if (state.hadith.available) {
    await ensureHadithMeta();
  }
}

function renderSurahList(filter = '') {
  const list = $('#surah-list');
  const q = filter.trim().toLowerCase();
  list.innerHTML = '';
  state.surahs.forEach((s) => {
    const label = `${s.number}. ${s.name}`;
    if (q && !label.toLowerCase().includes(q) && !String(s.number).includes(q)) return;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'surah-item';
    btn.dataset.surah = s.number;
    btn.innerHTML = `<span class="surah-num">${s.number}</span><span class="surah-label">${s.name}</span>`;
    btn.addEventListener('click', () => {
      setRef(s.number, 1);
      loadCurrentView();
    });
    list.appendChild(btn);
  });
  highlightSurah(state.surah);
}

async function loadAyah() {
  showError('');
  const isRange = state.ayahEnd > state.ayah;
  $('#ayah-single').classList.toggle('hidden', isRange);
  $('#ayah-range').classList.toggle('hidden', !isRange);
  if (isRange) {
    await loadAyahRange();
    return;
  }
  resetWbwPanel();
  renderAyahSaved();
  const res = await fetch(`/api/ayah/${state.surah}/${state.ayah}`);
  if (!res.ok) {
    showError((await res.json()).detail || 'Failed to load ayah');
    return;
  }
  const data = await res.json();
  state.ayahCount = data.ayah_count;
  $('#ayah-ref').textContent = data.ref;
  $('#ayah-surah-name').textContent = data.surah_name;
  $('#ayah-arabic').textContent = data.text;
  $('#ayah-id').textContent = data.id;
  $('#ayah-en').textContent = data.en;
  $('#ayah-translit-my').textContent = data.translit_my;
  const corpusLink = $('#ayah-corpus-link');
  if (corpusLink) {
    corpusLink.href =
      `https://corpus.quran.com/wordbyword.jsp?chapter=${state.surah}&verse=${state.ayah}`;
  }
  renderAyahIndexTags(data.index_tags || []);
  renderAyahRoots(data.roots);
  renderAyahRelated(data.related);
  loadStudy($('#ayah-study'), state.surah, state.ayah);
  loadCitingHadith('ayah-hadith', state.surah, state.ayah, 0);
  resetTreebankPanel();
  const pageLink = $('#ayah-page-link');
  if (pageLink) {
    if (data.page) {
      pageLink.textContent = `Page ${data.page}`;
      pageLink.classList.remove('hidden');
      pageLink.onclick = () => openPageView(data.page);
    } else {
      pageLink.classList.add('hidden');
      pageLink.onclick = null;
    }
  }
}

// "44,45,46,47,50" -> "44–47, 50"
function compressRanges(nums) {
  const out = [];
  let i = 0;
  while (i < nums.length) {
    let j = i;
    while (j + 1 < nums.length && nums[j + 1] === nums[j] + 1) j += 1;
    out.push(j > i ? `${nums[i]}–${nums[j]}` : String(nums[i]));
    i = j + 1;
  }
  return out.join(', ');
}

const CITING_HADITH_SHOWN = 10;

// Hadith that explicitly cite an ayah (or a range). prefix: 'ayah-hadith' | 'range-hadith'.
async function loadCitingHadith(prefix, surah, ayah, end) {
  const block = $(`#${prefix}-block`);
  const ul = $(`#${prefix}-list`);
  block.classList.add('hidden');
  ul.innerHTML = '';
  if (!state.hadith.available) return;
  let data;
  try {
    const qs = end > ayah ? `?end=${end}` : '';
    const res = await fetch(`/api/ayah/${surah}/${ayah}/hadith${qs}`);
    if (!res.ok) return;
    data = await res.json();
  } catch {
    return;
  }
  // The user may have moved on while the request was in flight.
  if (state.surah !== surah || state.ayah !== ayah) return;
  if (!data.available || !data.total) return;

  block.classList.remove('hidden');
  const isRange = end > ayah;
  $(`#${prefix}-summary`).textContent =
    `${data.total} hadith · explicit citations only (e.g. "Qs. Al Baqarah: 187")`;

  const renderItem = (h) => {
    const li = document.createElement('li');
    li.className = 'related-ayah-item hadith-cite-item';
    const main = document.createElement('button');
    main.type = 'button';
    main.className = 'related-ayah-main';
    const cites = isRange
      ? `<span class="related-ayah-weight">ayah ${escapeHtml(compressRanges(h.cites))}</span>`
      : '';
    main.innerHTML = `
      <div class="related-ayah-head">
        <span class="related-ayah-ref">${escapeHtml(h.book_name_short)} ${h.number}</span>
        ${cites}
      </div>
      <p class="related-ayah-snippet">${escapeHtml(h.snippet)}</p>
    `;
    main.addEventListener('click', () => openHadithView(h.book, h.number));
    li.appendChild(main);
    return li;
  };

  data.hadith.slice(0, CITING_HADITH_SHOWN).forEach((h) => ul.appendChild(renderItem(h)));
  if (data.total > CITING_HADITH_SHOWN) {
    const more = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'related-ayah-more';
    btn.textContent = `Show all ${data.total} →`;
    btn.addEventListener('click', () => {
      more.remove();
      data.hadith.slice(CITING_HADITH_SHOWN).forEach((h) => ul.appendChild(renderItem(h)));
    });
    more.appendChild(btn);
    ul.appendChild(more);
  }
}

// Tafsir, word switches and paper findings of one ayah, rendered into `box`.
// `box` keeps its panels, so the ayah view remembers which ones are open.
async function loadStudy(box, surah, ayah) {
  if (!box.children.length) {
    box.append($('#study-template').content.cloneNode(true));
    box.addEventListener('click', onStudyClick);
  }
  box.querySelectorAll('.study-panel').forEach((p) => p.classList.add('hidden'));
  const key = `${surah}:${ayah}`;
  box.dataset.ref = key;
  const res = await fetch(`/api/ayah/${surah}/${ayah}/study`);
  if (!res.ok) return;
  const data = await res.json();
  if (box.dataset.ref !== key) return;
  box.studyData = data;
  renderStudyTafsir(box);
  renderStudyList(box, 'switches', data.switches.map(switchHtml));
  renderStudyList(box, 'oaths', data.oaths.map(oathHtml));
  renderStudyList(box, 'papers', [
    ...data.papers.map(paperHtml),
    ...data.comparisons.map(comparisonHtml),
  ], data.papers.reduce((n, p) => n + p.claims.length, 0));
}

function onStudyClick(e) {
  const tab = e.target.closest('[data-tafsir]');
  if (tab) {
    state.study.tafsir = tab.dataset.tafsir;
    renderStudyTafsir(e.currentTarget);
    return;
  }
  const ref = e.target.closest('[data-ayah]');
  if (ref) goToAyah(...ref.dataset.ayah.split(':').map(Number));
}

function renderStudyList(box, name, cards, count = cards.length) {
  const panel = box.querySelector(`[data-panel=${name}]`);
  panel.classList.toggle('hidden', !cards.length);
  panel.querySelector('.study-count').textContent = `(${count})`;
  panel.querySelector('.study-list').innerHTML = cards.join('');
}

// Escapes `text` and gives its Arabic runs the Arabic font and direction.
function studyText(text) {
  return escapeHtml(text).replace(
    /[\u0600-\u06ff][\u0600-\u06ff\u200c-\u200f\s]*[\u0600-\u06ff]/g,
    (run) => `<span class="study-ar" dir="rtl" lang="ar">${run}</span>`,
  );
}

function ayahButton(surah, ayah) {
  return `<button type="button" class="link-btn" data-ayah="${surah}:${ayah}">${surah}:${ayah}</button>`;
}

function renderStudyTafsir(box) {
  const { tafsirs } = box.studyData;
  const current = tafsirs.find((t) => t.id === state.study.tafsir);
  const panel = box.querySelector('[data-panel=tafsir]');
  panel.classList.remove('hidden');
  panel.querySelector('.study-tabs').innerHTML = tafsirs.map((t) => (
    `<button type="button" class="study-tab${t === current ? ' active' : ''}" data-tafsir="${t.id}"`
    + ` aria-pressed="${t === current}">${escapeHtml(t.title)}</button>`
  )).join('');
  const entries = current.entries.map((e) => {
    const range = e.to > e.from ? `<span class="study-range">Covers ${e.surah}:${e.from}–${e.to}</span>` : '';
    return `<div class="study-entry${e.note ? ' study-entry--note' : ''}">${range}<p>${studyText(e.text)}</p></div>`;
  }).join('');
  const inferred = current.inferred
    ? '<p class="study-hint muted">This tafsir does not name this ayah. Showing the closest passage.</p>'
    : '';
  panel.querySelector('.study-tafsir-text').innerHTML = `${inferred}${entries}
    <p class="study-source muted">${escapeHtml(current.author)} ·
      <a href="${escapeHtml(current.url)}" target="_blank" rel="noopener">${escapeHtml(current.source)}</a>
      · version ${escapeHtml(current.version)}</p>`;
}

const SWITCH_STATUS = {
  explained: 'A tafsir or book explains the word',
  context: 'Tafsir gives context only',
  open: 'Not explained by the tafsirs or books we checked',
};

function switchHtml(s) {
  const ayahs = s.ayahs.map(excerptHtml).join('');
  const quotes = [
    ...s.tafsir.map(quoteHtml),
    ...s.books.map(bookHtml),
    ...s.papers.map((c) => `<li>${studyText(c.text)} <span class="muted">— paper: ${paperLink(c.paper)}, PDF p. ${c.pdf_page}</span></li>`),
  ].join('');
  return `<article class="study-card">
    <span class="study-status study-status--${s.status}">${SWITCH_STATUS[s.status]}</span>
    ${ayahs}
    <p>${studyText(s.observation)}</p>
    ${quotes ? `<ul class="study-quotes">${quotes}</ul>` : ''}
    <p class="study-ours"><strong>Our reading, not a tafsir:</strong> ${studyText(s.reading)}</p>
  </article>`;
}

function quoteHtml(t) {
  return `<li>“${studyText(t.quote)}” <span class="muted">— ${escapeHtml(t.title)}, ${t.ayah}</span></li>`;
}

function bookHtml(b) {
  return `<li>${studyText(b.text)} <span class="muted">— classical book: <a href="${escapeHtml(b.book.url)}" target="_blank" rel="noopener">${escapeHtml(b.book.author)} (d. ${escapeHtml(b.book.died)})</a>, p. ${b.page}</span>
    <p class="muted">“<bdi class="study-ar" dir="rtl" lang="ar">${escapeHtml(b.quote)}</bdi>”</p></li>`;
}

const OATH_SPEAKERS = { allah: 'Allah', prophet: 'The Prophet, told to by Allah,' };
const OATH_STATUS = { stated: 'Statement is in the text', unstated: 'Statement is not in the text' };

function oathHtml(o) {
  const refButton = (ref) => ayahButton(...ref.split(':').map(Number));
  const objects = o.objects.map((x) => `<li>${refButton(x.ref)} <span class="study-ar" dir="rtl" lang="ar">${escapeHtml(x.text)}</span> ${escapeHtml(x.label)}</li>`).join('');
  const ours = [o.reading, ...o.patterns].filter(Boolean).map((n) => `<p>${studyText(n)}</p>`).join('');
  return `<article class="study-card">
    <span class="study-status">${o.disputed ? 'Not every tafsir reads this as an oath' : OATH_STATUS[o.answer.status]}</span>
    <p><strong>${escapeHtml(OATH_SPEAKERS[o.speaker] || o.speaker)}</strong> swears by:</p>
    <ul class="study-quotes">${objects}</ul>
    <p><strong>Statement:</strong> ${studyText(o.answer.text)} ${o.answer.ayahs.map(refButton).join(' ')}</p>
    ${o.tafsir.length ? `<ul class="study-quotes">${o.tafsir.map(quoteHtml).join('')}</ul>` : ''}
    ${ours ? `<div class="study-ours"><strong>Our reading, not a tafsir:</strong> ${ours}</div>` : ''}
  </article>`;
}

// --- Thesaurus tab: words with the same meaning, and words of the same root ---

const THES_START = ['خافَ', 'قَلْب', 'سَبِيل', 'إِثْم', 'عَدْل', 'عَلِمَ'];
const THES_GRAPH = { meanings: 5, words: 5, family: 5 };

function openThesaurus(word) {
  state.thesaurus.word = word;
  state.thesaurus.query = '';
  setView('thesaurus');
}

async function loadThesaurusView() {
  showError('');
  const { word, query } = state.thesaurus;
  $('#thes-input').value = query;
  $('#thes-word').classList.toggle('hidden', !word);
  $('#thes-results').innerHTML = '';
  $('#thes-hint').textContent = '';
  if (word) {
    const res = await fetch(`/api/thesaurus/${encodeURIComponent(word)}`);
    if (!res.ok) {
      $('#thes-word').classList.add('hidden');
      showError(`"${word}" is not in the thesaurus`);
      return;
    }
    renderThesaurusWord(await res.json());
    return;
  }
  if (!query) {
    $('#thes-hint').textContent = 'Find Arabic words that Indonesian translates the same way, and see how one root spreads over several meanings. Try one:';
    $('#thes-results').innerHTML = THES_START.map((w) => thesButton({ word: w })).join('');
    return;
  }
  const res = await fetch(`/api/thesaurus?q=${encodeURIComponent(query)}`);
  const { words } = await res.json();
  $('#thes-hint').textContent = words.length ? `Words for "${query}"` : `No word found for "${query}"`;
  $('#thes-results').innerHTML = words.map(thesButton).join('');
}

function thesButton(w) {
  const sub = w.meanings ? `<span class="muted">${escapeHtml(w.meanings.join(', '))} · ${w.count}×</span>` : '';
  return `<button type="button" class="thes-word" data-word="${escapeHtml(w.word)}"><span class="thes-ar" dir="rtl" lang="ar">${escapeHtml(w.word)}</span>${sub}</button>`;
}

function excerptHtml(a) {
  const words = a.words.map((w) => (w.hit ? `<mark>${escapeHtml(w.ar)}</mark>` : escapeHtml(w.ar))).join(' ');
  const gloss = a.words.filter((w) => w.hit).map((w) => w.id).join(' … ');
  return `<div class="switch-ayah">
    <div class="switch-ayah-head">${ayahButton(a.surah, a.ayah)} <span class="muted">${escapeHtml(gloss)}</span></div>
    <p class="switch-ar" dir="rtl" lang="ar">${a.cut_start ? '…&nbsp;' : ''}${words}${a.cut_end ? '&nbsp;…' : ''}</p>
  </div>`;
}

const PHRASES = {
  described_as: 'Described as', describes: 'Describes', of: 'Of whom or what', has: 'What belongs to it', and: 'Named together with',
  does: 'What it does', undergoes: 'What is done to it', done_by: 'Who does it', done_to: 'To whom or what',
};

// Words that share its ayahs more than chance, and its neighbours by grammatical pattern.
function fieldHtml(field) {
  if (!field) return '';
  const name = (w) => `<span class="thes-ar" dir="rtl" lang="ar">${escapeHtml(w.word)}</span>`;
  const gloss = (w) => (w.meanings ? escapeHtml(w.meanings.join(', ')) : '');
  const link = (w) => (w.meanings ? `<button type="button" class="link-btn" data-word="${escapeHtml(w.word)}">Open this word</button>` : '');
  const companions = field.companions.map((c) => `<details class="field-row">
    <summary>${name(c)} <span>${gloss(c)}</span> <span class="muted">${c.together} of ${field.ayahs} ayahs · ${Math.round(c.times_chance)}× what chance gives</span></summary>
    ${c.refs.map(excerptHtml).join('')}${link(c)}
  </details>`).join('');
  const phrases = Object.entries(PHRASES).filter(([key]) => field.phrases[key]).map(([key, title]) => `<li>
    <span class="field-label">${title}</span>
    <span class="field-words">${field.phrases[key].map((p) => `<span class="field-word">${name(p)} ${gloss(p)} <button type="button" class="link-btn" data-ayah="${p.refs[0]}">${p.count > 1 ? `${p.count}×, ` : ''}${p.refs[0]}</button></span>`).join('')}</span></li>`).join('');
  const more = field.companion_count > field.companions.length ? ` Showing the ${field.companions.length} strongest of ${field.companion_count}.` : '';
  return `${companions ? `<h3 class="oath-group">Words that keep it company</h3>
    <p class="study-hint muted">Words that share its ayahs far more often than chance. This shows what the Quran mentions together, not why.${more}</p>
    <div class="field-rows">${companions}</div>` : ''}
    ${phrases ? `<h3 class="oath-group">How it is used</h3>
    <p class="study-hint muted">Read from the order of neighbouring words, so a few can be wrong.</p>
    <ul class="field-phrases">${phrases}</ul>` : ''}`;
}

function renderThesaurusWord(data) {
  $('#thes-head').innerHTML = `<span class="thes-ar" dir="rtl" lang="ar">${escapeHtml(data.word)}</span>
    <button type="button" class="root-chip" data-root="${escapeHtml(data.root)}" dir="rtl" title="All words of this root">${escapeHtml(data.root.split('').join('·'))}</button>
    <button type="button" class="link-btn" data-lemma="${escapeHtml(data.word)}">All ${data.count} occurrences</button>`;

  const linked = data.meanings.filter((m) => m.near.length);
  const shown = new Set(); // one explanation covers every word of a root: open it once
  const notesHtml = (n) => {
    const root = escapeHtml(n.root.split('').join('·'));
    const note = (title, book, open) => `<details class="thes-together"${open ? ' open' : ''}><summary>${title}</summary><ul class="thes-difference">${bookHtml(book)}</ul></details>`;
    const first = !shown.has(n.root);
    shown.add(n.root);
    return (n.difference ? note(`How ${root} differs`, n.difference, first) : '')
      + (n.root_note ? note(`Root ${root}`, n.root_note, first && !n.difference) : '');
  };
  const nearHtml = (n, meaning) => {
    const uses = `${escapeHtml(meaning)} in ${n.meaning_count} of ${n.count}`;
    const together = n.together.length
      ? `<details class="thes-together"><summary>Both in one ayah (${n.together_count})</summary>${n.together.map(excerptHtml).join('')}</details>`
      : '';
    return `<li class="${n.strong ? '' : 'thes-weak'}">
      <button type="button" class="thes-word" data-word="${escapeHtml(n.word)}"><span class="thes-ar" dir="rtl" lang="ar">${escapeHtml(n.word)}</span><span class="muted">${uses}</span></button>
      ${notesHtml(n)}
      ${together}</li>`;
  };
  const examples = (m) => `<details><summary>Examples of ${escapeHtml(data.word)} as "${escapeHtml(m.id)}"</summary>${m.examples.map(excerptHtml).join('')}</details>`;
  const sections = linked.map((m) => `<article class="study-card">
    <h4>${escapeHtml(m.id)} <span class="study-count">${m.count} of ${data.count}</span></h4>
    <ul class="thes-near">${m.near.map((n) => nearHtml(n, m.id)).join('')}</ul>
    ${examples(m)}
  </article>`).join('');
  const others = data.meanings.filter((m) => !m.near.length).map((m) => `${escapeHtml(m.id)} (${m.count})`);

  $('#thes-body').innerHTML = `
    ${data.root_note ? `<h3 class="oath-group">The root</h3><ul class="thes-difference">${bookHtml(data.root_note)}</ul>` : ''}
    <h3 class="oath-group">Same meaning, different root</h3>
    <p class="study-hint muted">Matched by the word-by-word translation. The same translation does not make two words equal: open "Both in one ayah" to see them side by side.</p>
    ${sections || '<p class="muted">No other word shares a meaning with this one.</p>'}
    ${others.length ? `<p class="study-hint muted">Other translations of this word: ${others.join(', ')}</p>` : ''}
    ${fieldHtml(data.field)}
    <h3 class="oath-group">Same root, other words</h3>
    <div class="thes-words">${data.family.map(thesButton).join('') || '<p class="muted">This is the only word of its root.</p>'}</div>`;
  requestAnimationFrame(() => renderThesaurusGraph(data, linked));
}

// The word in the middle, its meanings around it, and the words for each meaning outside.
function renderThesaurusGraph(data, linked) {
  const arabic = { face: 'Amiri', size: 26, color: '#e8ebe6' };
  const nodes = [{ id: data.word, label: data.word, shape: 'box', color: { background: '#8a7340', border: '#c9a962' }, font: { ...arabic, size: 34 }, x: 0, y: 0 }];
  const edges = [];
  const placed = new Set([data.word]);
  const groups = linked.map((m) => ({
    label: m.id,
    words: m.near.filter((n) => !placed.has(n.word)).slice(0, THES_GRAPH.words).map((n) => {
      placed.add(n.word);
      return { word: n.word, dashes: !n.strong, title: n.meanings.join(', ') };
    }),
  })).filter((g) => g.words.length).slice(0, THES_GRAPH.meanings);
  const family = data.family.slice(0, THES_GRAPH.family).filter((w) => !placed.has(w.word));
  if (family.length) {
    groups.push({ label: `root ${data.root.split('').join('·')}`, family: true, words: family.map((w) => ({ word: w.word, title: w.meanings.join(', ') })) });
  }

  // Each group gets a slice of the circle as wide as its number of words.
  const slots = groups.reduce((n, g) => n + g.words.length + 1, 0);
  const outer = Math.max(180, slots * 9);
  const box = $('#thes-graph');
  const stretch = Math.min(2.2, Math.max(0.8, box.clientWidth / box.clientHeight));
  let slot = 0;
  const at = (i, radius) => {
    const angle = (i / slots) * Math.PI * 2 - Math.PI / 2;
    return { x: Math.cos(angle) * radius * stretch, y: Math.sin(angle) * radius };
  };
  groups.forEach((g, i) => {
    const id = `group-${i}`;
    const line = g.family ? '#8a7340' : '#4a946f';
    nodes.push({ id, label: g.label, shape: 'text', font: { face: '"Source Sans 3"', size: 18, color: g.family ? '#c9a962' : '#8fd0ae', strokeWidth: 4, strokeColor: '#161d18' }, ...at(slot + (g.words.length - 1) / 2, outer * 0.5) });
    edges.push({ from: data.word, to: id, color: line, width: 2 });
    g.words.forEach((w) => {
      nodes.push({ id: w.word, label: w.word, title: w.title, shape: 'box', color: { background: g.family ? '#2f2a1c' : '#2a4a38', border: line }, font: arabic, ...at(slot, outer) });
      edges.push({ from: id, to: w.word, color: line, dashes: Boolean(w.dashes) });
      slot += 1;
    });
    slot += 1;
  });

  if (state.thesaurus.network) state.thesaurus.network.destroy();
  const network = new vis.Network(box, { nodes: new vis.DataSet(nodes), edges: new vis.DataSet(edges) }, {
    nodes: { borderWidth: 1 },
    edges: { smooth: false },
    physics: { enabled: false },
    interaction: { hover: true, tooltipDelay: 120, zoomView: false },
  });
  network.on('click', ({ nodes: [id] }) => {
    if (id && id !== data.word && !String(id).startsWith('group-')) openThesaurus(id);
  });
  network.on('resize', () => network.fit());
  network.fit();
  state.thesaurus.network = network;
}

function onThesaurusClick(e) {
  const btn = e.target.closest('[data-word], [data-root], [data-lemma], [data-ayah]');
  if (!btn) return;
  const { word, root, lemma, ayah } = btn.dataset;
  if (word) openThesaurus(word);
  else if (root) openRootsView(root);
  else if (lemma) openLemmaView(lemma);
  else goToAyah(...ayah.split(':').map(Number));
}

// --- Oaths tab: every oath, grouped ---------------------------------------

const isAllahOath = (o) => o.speaker in OATH_SPEAKERS;

// Each grouping: [key, title] in display order, and the keys an oath falls under.
const OATH_GROUPS = {
  object: {
    groups: [['allah', 'Allah'], ['quran', 'The Quran'], ['angel', 'Angels'], ['sky', 'Sky, sun, moon and stars'], ['time', 'Time'], ['place', 'Places'], ['nature', 'Earth, wind, sea, plants, animals'], ['human', 'People'], ['other', 'Other']],
    keys: (o) => [...new Set(o.objects.map((x) => x.kind))],
  },
  topic: {
    groups: [['reckoning', 'Resurrection and reckoning'], ['human', 'The state of people'], ['quran', 'The Quran'], ['messenger', 'The Messenger'], ['tawhid', 'Allah is One'], ['other', 'Other'], ['unsettled', 'Not in the text, and the tafsirs differ'], ['others', 'Oaths by people and Iblis']],
    keys: (o) => [o.topic || (isAllahOath(o) ? 'unsettled' : 'others')],
  },
  speaker: {
    groups: [['allah', 'Allah'], ['prophet', 'The Prophet, told to by Allah'], ['others', 'People and Iblis']],
    keys: (o) => [isAllahOath(o) ? o.speaker : 'others'],
  },
};

async function loadOathsView() {
  showError('');
  if (!state.oaths.data) {
    const res = await fetch('/api/oaths');
    if (!res.ok) {
      showError('Could not load oaths');
      return;
    }
    state.oaths.data = await res.json();
  }
  renderOathsView();
}

function renderOathsView() {
  const { by, data } = state.oaths;
  const { groups, keys } = OATH_GROUPS[by];
  document.querySelectorAll('#oaths-by [data-by]').forEach((b) => {
    b.classList.toggle('active', b.dataset.by === by);
  });
  const notes = {
    object: ' An oath by several things is listed under each of them.',
    topic: ' We assigned the groups; they are not from a tafsir.',
    speaker: '',
  };
  $('#oaths-summary').textContent = `${data.oaths.length} oaths. Click one for the tafsir.${notes[by]}`;
  const patterns = data.patterns.map((p) => `<li>${studyText(p)}</li>`).join('');
  $('#oaths-body').innerHTML = `<details class="study-panel">
    <summary>Patterns we found <span class="study-count">(${data.patterns.length})</span></summary>
    <div class="study-body"><p class="study-hint muted">Our reading, not a tafsir.</p><ul class="study-quotes">${patterns}</ul></div>
  </details>${groups.map(([key, title]) => {
    const oaths = data.oaths.filter((o) => keys(o).includes(key));
    if (!oaths.length) return '';
    return `<h3 class="oath-group">${title} <span class="study-count">(${oaths.length})</span></h3>${oaths.map(oathRowHtml).join('')}`;
  }).join('')}`;
}

function oathRowHtml(o) {
  const refs = o.objects.map((x) => x.ref);
  const last = refs.at(-1).split(':')[1];
  const ref = refs[0] === refs.at(-1) ? refs[0] : `${refs[0]}-${last}`;
  const who = isAllahOath(o) ? '' : `${o.speaker}: `;
  return `<details class="study-panel oath-row">
    <summary><span class="oath-ref">${ref}</span> <span>${escapeHtml(who + o.objects.map((x) => x.label).join(', '))}${o.disputed ? ' <span class="muted">(disputed)</span>' : ''}<span class="oath-statement">${studyText(o.answer.text)}</span></span></summary>
    <div class="study-body">${oathHtml({ ...o, patterns: [] })}</div>
  </details>`;
}

function paperLink(p) {
  const by = p.authors.length > 2 ? `${p.authors[0]} et al.` : p.authors.join(' & ');
  return `<a href="${escapeHtml(p.url)}" target="_blank" rel="noopener">${escapeHtml(by)} (${p.year})</a>`;
}

const CHECK_VERDICTS = { supported: 'The numbers fit', partly: 'The numbers fit in part', not_supported: 'The numbers do not fit', too_few: 'Too few cases to test' };

// Our own count of a paper's claim against the whole Quran.
function checkHtml(check) {
  if (!check) return '';
  const ayahs = check.ayahs.length
    ? `<details><summary>Ayahs counted (${check.ayahs.length})</summary><div class="check-ayahs">${check.ayahs.map((ref) => `<button type="button" class="link-btn" data-ayah="${ref}">${ref}</button>`).join('')}</div></details>`
    : '';
  return `<div class="claim-check claim-check--${check.verdict}"><p><strong>We counted: ${CHECK_VERDICTS[check.verdict].toLowerCase()}.</strong> ${studyText(check.text)}</p>${ayahs}</div>`;
}

function paperHtml(p) {
  const claims = p.claims.map((c) => `<li>
    <p>${studyText(c.text)}</p>
    <p class="muted">“${studyText(c.quote)}” — PDF p. ${c.pdf_page}${c.attributed_to ? ` · citing ${escapeHtml(c.attributed_to)}` : ''}</p>
    ${checkHtml(c.check)}
  </li>`).join('');
  const notes = p.review_notes.map((n) => `<li>${studyText(n)}</li>`).join('');
  return `<article class="study-card">
    <h4>${studyText(p.title)}</h4>
    <p class="muted">${paperLink(p)} · ${escapeHtml(p.journal)} ${escapeHtml(p.issue || '')}</p>
    <ul class="study-quotes">${claims}</ul>
    ${notes ? `<details class="study-ours"><summary>Our notes on this paper (${p.review_notes.length})</summary><ul>${notes}</ul></details>` : ''}
  </article>`;
}

function comparisonHtml(c) {
  return `<article class="study-card">
    <h4>${studyText(c.topic)}</h4>
    <p class="study-ours"><strong>Our comparison of the papers:</strong> ${studyText(c.note)}</p>
  </article>`;
}

// Range view: ?s=5&a=44&ae=47 stacks ayahs 44..47 of surah 5.
async function loadAyahRange() {
  const { surah, ayah, ayahEnd } = state;
  const res = await fetch(`/api/range/${surah}/${ayah}/${ayahEnd}`);
  if (!res.ok) {
    showError((await res.json()).detail || 'Failed to load ayahs');
    return;
  }
  const data = await res.json();
  if (state.surah !== surah || state.ayah !== ayah || state.ayahEnd !== ayahEnd) return;
  state.ayahCount = data.ayah_count;

  if (data.end <= data.start) {
    // The end was clamped to the surah's last ayah, so only one ayah is left.
    setRef(surah, ayah, false);
    syncUrl({ replace: true, immediate: true });
    await loadAyah();
    return;
  }
  if (data.end !== ayahEnd) {
    state.ayahEnd = data.end;
    $('#ref-input').value = refLabel(surah, ayah, data.end);
    syncUrl({ replace: true, immediate: true });
  }

  $('#range-ref').textContent = refLabel(surah, data.start, data.end);
  $('#range-surah-name').textContent = data.surah_name;
  const capped = ayahEnd > data.end && data.ayahs.length >= data.max_range;
  $('#range-note').textContent = capped
    ? `Showing the first ${data.ayahs.length} ayahs (limit per view).`
    : `${data.ayahs.length} ayahs`;

  const list = $('#range-list');
  list.innerHTML = '';
  data.ayahs.forEach((item) => list.appendChild(buildRangeCard(item)));
  loadCitingHadith('range-hadith', surah, ayah, data.end);
}

function buildRangeCard(item) {
  const key = item.ref;
  const card = document.createElement('article');
  card.className = 'range-card';

  const head = document.createElement('div');
  head.className = 'range-card-head';
  const open = document.createElement('button');
  open.type = 'button';
  open.className = 'ref-badge range-open';
  open.title = 'Open this ayah on its own';
  open.textContent = item.ref;
  open.addEventListener('click', () => goToAyah(item.surah, item.ayah));
  const save = document.createElement('button');
  save.type = 'button';
  save.className = 'link-btn range-save';
  head.append(open, save);

  const arabic = document.createElement('p');
  arabic.className = 'ayah-arabic range-arabic';
  arabic.dir = 'rtl';
  arabic.lang = 'ar';
  arabic.textContent = item.text;

  const idText = document.createElement('p');
  idText.className = 'range-id';
  idText.textContent = item.id;

  const details = document.createElement('details');
  details.className = 'range-note-box';
  const summary = document.createElement('summary');
  summary.textContent = 'My note';
  const note = document.createElement('textarea');
  note.className = 'note-input';
  note.rows = 3;
  note.placeholder = 'Private note for this ayah (stored in this browser only)';
  details.append(summary, note);

  const paint = () => {
    const entry = readSaved()[key];
    const on = Boolean(entry?.bookmarked);
    save.textContent = on ? '★ Saved' : '☆ Save';
    save.setAttribute('aria-pressed', String(on));
    save.classList.toggle('active', on);
  };
  const entry = readSaved()[key];
  note.value = entry?.note || '';
  if (note.value) details.open = true;
  paint();
  save.addEventListener('click', () => {
    if (updateSaved(key, { bookmarked: !readSaved()[key]?.bookmarked })) paint();
  });
  note.addEventListener('input', () => {
    if (updateSaved(key, { note: note.value })) paint();
  });

  const study = document.createElement('div');
  study.className = 'study-box';
  loadStudy(study, item.surah, item.ayah);

  card.append(head, arabic, idText, study, details);
  return card;
}

function renderHadithAyahs(ayahs) {
  const block = $('#hadith-ayahs-block');
  const ul = $('#hadith-ayahs-list');
  ul.innerHTML = '';
  if (!ayahs || !ayahs.length) {
    block.classList.add('hidden');
    return;
  }
  block.classList.remove('hidden');
  ayahs.forEach((a) => {
    const li = document.createElement('li');
    li.className = 'related-ayah-item hadith-cite-item';
    const main = document.createElement('button');
    main.type = 'button';
    main.className = 'related-ayah-main';
    main.innerHTML = `
      <div class="related-ayah-head">
        <span class="related-ayah-ref">${escapeHtml(a.ref)}</span>
        <span class="related-ayah-weight">${escapeHtml(a.surah_name)}</span>
      </div>
      <p class="related-ayah-snippet">${escapeHtml(a.id)}</p>
    `;
    main.addEventListener('click', () => goToAyah(a.surah, a.ayah, a.end));
    li.appendChild(main);
    ul.appendChild(li);
  });
}

function renderAyahRoots(roots) {
  const block = $('#ayah-roots-block');
  const el = $('#ayah-roots');
  if (!block || !el) return;
  el.innerHTML = '';
  if (!roots || !roots.length) {
    block.classList.add('hidden');
    return;
  }
  block.classList.remove('hidden');
  roots.forEach((root) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'root-chip';
    btn.setAttribute('dir', 'rtl');
    btn.textContent = root.label;
    btn.title = `Root ${root.key}`;
    btn.addEventListener('click', () => openRootsView(root.key));
    el.appendChild(btn);
  });
}

function resetTreebankPanel() {
  const panel = $('#ayah-treebank-panel');
  if (!panel) return;
  panel.open = false;
  panel.classList.add('hidden');
  state.treebank.loadedKey = '';
  const root = $('#ayah-treebank');
  if (root) root.innerHTML = '';
}

async function ensureTreebankLoaded() {
  const key = wbwKey();
  if (state.treebank.loadedKey === key) return;
  await loadTreebank();
}

async function loadTreebank() {
  const key = wbwKey();
  const panel = $('#ayah-treebank-panel');
  if (!panel) return;
  const res = await fetch(`/api/treebank/${state.surah}/${state.ayah}`);
  if (!res.ok) {
    panel.classList.add('hidden');
    state.treebank.loadedKey = '';
    return;
  }
  const data = await res.json();
  panel.classList.remove('hidden');
  const meta = $('#ayah-treebank-meta');
  if (meta) {
    meta.innerHTML =
      `Morphology segment tree · <a href="${escapeHtml(data.corpus_treebank_url)}" ` +
      'target="_blank" rel="noopener">full syntax on corpus.quran.com</a>';
  }
  const root = $('#ayah-treebank');
  root.innerHTML = '';
  data.words.forEach((word) => {
    const wordEl = document.createElement('div');
    wordEl.className = 'treebank-word';
    const head = document.createElement('div');
    head.className = 'treebank-word-head';
    head.innerHTML =
      `<span class="treebank-word-pos">#${word.position}</span>` +
      `<span class="treebank-word-ar" dir="rtl">${escapeHtml(word.ar)}</span>` +
      `<span class="treebank-word-gloss">${escapeHtml(word.id || '')}</span>`;
    wordEl.appendChild(head);
    const segs = document.createElement('ul');
    segs.className = 'treebank-segments';
    (word.segments || []).forEach((seg) => {
      const li = document.createElement('li');
      const tags = [];
      if (seg.pos) tags.push(seg.pos);
      if (seg.root) tags.push(`root ${seg.root.split('').join('-')}`);
      if (seg.lemma) tags.push(`lemma ${seg.lemma}`);
      if (seg.role) tags.push(seg.role);
      li.innerHTML =
        `<span class="treebank-seg-ar" dir="rtl">${escapeHtml(seg.ar)}</span>` +
        `<span class="treebank-seg-meta">${escapeHtml(tags.join(' · '))}</span>`;
      segs.appendChild(li);
    });
    wordEl.appendChild(segs);
    root.appendChild(wordEl);
  });
  state.treebank.loadedKey = key;
}

function truncateText(text, maxLen) {
  if (!text) return '';
  if (text.length <= maxLen) return text;
  return `${text.slice(0, maxLen).trim()}…`;
}

function renderAyahRelated(related) {
  const block = $('#ayah-related-block');
  const ul = $('#ayah-related-list');
  ul.innerHTML = '';

  if (!related || !related.neighbors.length) {
    block.classList.add('hidden');
    return;
  }

  block.classList.remove('hidden');
  const shown = related.neighbors.length;
  const total = related.total;
  $('#ayah-related-summary').textContent =
    `${shown} of ${total} thematically linked · IDF-weighted shared sub-topics`;

  const maxWeight = Math.max(...related.neighbors.map((n) => n.weight), 1);

  related.neighbors.forEach((item) => {
    const li = document.createElement('li');
    li.className = 'related-ayah-item';

    const main = document.createElement('button');
    main.type = 'button';
    main.className = 'related-ayah-main';
    const pct = Math.round((item.weight / maxWeight) * 100);
    const sharedHtml = item.shared.map((s) => {
      const group = s.group ? `${escapeHtml(s.group)} › ` : '';
      return `<span class="related-chip">${group}${escapeHtml(s.sub_topic)}</span>`;
    }).join('');

    main.innerHTML = `
      <div class="related-ayah-head">
        <span class="related-ayah-ref">${escapeHtml(item.ref)}</span>
        <span class="related-ayah-weight" title="IDF co-occurrence score">${item.weight.toFixed(2)}</span>
      </div>
      <div class="related-weight-track" aria-hidden="true">
        <span class="related-weight-fill" style="width:${pct}%"></span>
      </div>
      <p class="related-ayah-snippet">${escapeHtml(truncateText(item.id, 140))}</p>
      <div class="related-ayah-chips">${sharedHtml}</div>
    `;
    main.addEventListener('click', () => {
      setRef(item.surah, item.ayah);
      setView('ayah');
    });
    appendSharedRootChips(main, item.shared_roots);

    const graphBtn = document.createElement('button');
    graphBtn.type = 'button';
    graphBtn.className = 'related-ayah-graph-btn';
    graphBtn.title = 'View in graph';
    graphBtn.textContent = '◎';
    graphBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      openRelatedView(item.surah, item.ayah);
    });

    li.appendChild(main);
    li.appendChild(graphBtn);
    ul.appendChild(li);
  });

  if (total > shown) {
    const more = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'related-ayah-more';
    btn.textContent = `View all ${total} in graph →`;
    btn.addEventListener('click', () => openRelatedView(state.surah, state.ayah));
    more.appendChild(btn);
    ul.appendChild(more);
  }
}

function openRelatedView(surah, ayah) {
  setRef(surah, ayah);
  setView('related');
}

function renderAyahIndexTags(tags) {
  const ul = $('#ayah-index-tags');
  const block = $('#ayah-index-block');
  ul.innerHTML = '';
  if (!tags.length) {
    block.classList.add('hidden');
    return;
  }
  block.classList.remove('hidden');
  tags.forEach((tag) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'index-tag-btn';
    const source = tag.source.toUpperCase();
    const group = tag.group ? `${tag.group} › ` : '';
    btn.textContent = `${source} · ${group}${tag.topic} › ${tag.sub_topic}`;
    btn.addEventListener('click', () => {
      openIndexEntry(tag.source, tag.topic, tag.sub_topic);
    });
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

function updateSidebarMode() {
  const isIndex = state.view === 'index';
  const isWords = state.view === 'words';
  const isRoots = state.view === 'roots';
  const isHadith = state.view === 'hadith';
  $('.layout').classList.toggle('layout-roots', isRoots);
  $('#surah-list').classList.toggle('hidden', isIndex || isWords || isHadith);
  $('#hadith-sidebar').classList.toggle('hidden', !isHadith);
  $('#index-sidebar').classList.toggle('hidden', !isIndex);
  $('#words-sidebar').classList.toggle('hidden', !isWords);
  if (isIndex) {
    $('#sidebar-filter').placeholder = 'Filter group / topic…';
  } else if (isWords) {
    $('#sidebar-filter').placeholder = 'Filter words…';
  } else if (isHadith) {
    $('#sidebar-filter').placeholder = 'Filter kitab…';
  } else {
    $('#sidebar-filter').placeholder = 'Filter surah…';
  }
  $('#sidebar-filter').value = '';
  if (isIndex) {
    ensureIndexTopics().then(() => renderIndexSidebar());
  } else if (isWords) {
    loadWordsSidebar();
  } else if (isHadith) {
    ensureHadithMeta().then(() => renderHadithSidebar());
  } else if (!isRoots) {
    renderSurahList();
  }
}

function highlightIndexTopic(topic) {
  document.querySelectorAll('.index-sidebar-topic').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.topic === topic);
  });
  const active = document.querySelector('.index-sidebar-topic.active');
  if (active) active.scrollIntoView({ block: 'nearest' });
}

function indexFilterMatch(query, text, exact) {
  if (!text) return false;
  if (!exact) return text.toLocaleLowerCase().includes(query.toLocaleLowerCase());
  const cmpQ = query.toLocaleLowerCase();
  return text.split(/\s+/).some((token) => token.toLocaleLowerCase() === cmpQ)
    || text.toLocaleLowerCase() === cmpQ;
}

function filterIndexTopics(items, query, exact) {
  if (!query) return items;
  return items.filter((item) => {
    const haystacks = [item.topic];
    if (item.group) haystacks.push(item.group);
    if (item.section) haystacks.push(item.section);
    return haystacks.some((text) => indexFilterMatch(query, text, exact));
  });
}

async function ensureIndexMeta() {
  if (state.index.meta) return;
  const res = await fetch('/api/index/meta');
  state.index.meta = await res.json();
}

async function ensureIndexTopics() {
  await ensureIndexMeta();
  const cache = state.index.topicsCache;
  if (cache && cache.source === state.index.source) return;
  const res = await fetch(`/api/index/topics?source=${state.index.source}`);
  if (!res.ok) {
    showError('Failed to load index topics');
    return;
  }
  const data = await res.json();
  state.index.topicsCache = { source: state.index.source, items: data.topics };
}

function renderIndexSidebar() {
  const nav = $('#index-sidebar');
  nav.innerHTML = '';
  const cache = state.index.topicsCache;
  if (!cache) return;

  const query = $('#sidebar-filter').value.trim();
  const exact = $('#index-exact').checked;
  const items = filterIndexTopics(cache.items, query, exact);

  if (!items.length) {
    nav.innerHTML = '<p class="index-sidebar-empty">No topics found.</p>';
    return;
  }

  if (state.index.source === 'v2') {
    const groupOrder = state.index.meta?.groups?.v2 || [];
    const byGroup = new Map();
    items.forEach((item) => {
      const group = item.group || 'Other';
      if (!byGroup.has(group)) byGroup.set(group, []);
      byGroup.get(group).push(item);
    });

    const orderedGroups = [
      ...groupOrder.filter((g) => byGroup.has(g)),
      ...[...byGroup.keys()].filter((g) => !groupOrder.includes(g)).sort(),
    ];

    orderedGroups.forEach((group) => {
      const section = document.createElement('div');
      section.className = 'index-sidebar-group';
      const heading = document.createElement('div');
      heading.className = 'index-sidebar-group-head';
      heading.textContent = group;
      section.appendChild(heading);

      byGroup.get(group).forEach((item) => {
        section.appendChild(createIndexTopicButton(item));
      });
      nav.appendChild(section);
    });
    return;
  }

  let lastLetter = '';
  items.forEach((item) => {
    const letter = item.topic.charAt(0).toLocaleUpperCase();
    if (letter !== lastLetter) {
      lastLetter = letter;
      const head = document.createElement('div');
      head.className = 'index-sidebar-letter';
      head.textContent = letter;
      nav.appendChild(head);
    }
    nav.appendChild(createIndexTopicButton(item));
  });
}

function createIndexTopicButton(item) {
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'index-sidebar-topic';
  btn.dataset.topic = item.topic;
  const label = state.index.source === 'v2' && item.section
    ? item.section
    : item.topic;
  btn.innerHTML = `
    <span class="index-sidebar-topic-label">${escapeHtml(label)}</span>
    <span class="index-sidebar-topic-meta">${item.sub_topic_count} · ${item.ayah_count}</span>
  `;
  if (state.index.topic === item.topic) btn.classList.add('active');
  btn.addEventListener('click', () => openIndexTopic(item.topic));
  return btn;
}

async function loadIndexTopics() {
  showError('');
  await ensureIndexTopics();
  renderIndexSidebar();
  highlightIndexTopic(state.index.topic);
  const { screen, topic, subTopic } = state.index;
  if (screen === 'topics') {
    updateIndexPanels();
    return;
  }
  if (screen === 'subtopics' && topic) {
    await openIndexTopic(topic);
    return;
  }
  if (screen === 'ayahs' && topic && subTopic) {
    const savedSub = subTopic;
    await openIndexTopic(topic);
    await openIndexSubTopic(savedSub);
  }
}

async function openIndexTopic(topic) {
  state.index.screen = 'subtopics';
  state.index.topic = topic;
  state.index.subTopic = '';
  highlightIndexTopic(topic);
  updateIndexPanels();
  const params = new URLSearchParams({ source: state.index.source, topic });
  const res = await fetch(`/api/index/subtopics?${params}`);
  if (!res.ok) {
    showError('Topic not found');
    return;
  }
  const data = await res.json();
  const panel = $('#index-panel-subtopics');
  panel.innerHTML = '';
  $('#index-hint').classList.add('hidden');
  data.sub_topics.forEach((item) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'index-row';
    btn.innerHTML = `
      <span class="index-title">${escapeHtml(item.sub_topic)}</span>
      <span class="index-count">${item.ayah_count} ayahs</span>
    `;
    btn.addEventListener('click', () => openIndexSubTopic(item.sub_topic));
    panel.appendChild(btn);
  });
}

async function openIndexSubTopic(subTopic) {
  state.index.screen = 'ayahs';
  state.index.subTopic = subTopic;
  updateIndexPanels();
  const params = new URLSearchParams({
    source: state.index.source,
    topic: state.index.topic,
    sub_topic: subTopic,
  });
  const res = await fetch(`/api/index/ayahs?${params}`);
  if (!res.ok) {
    showError('Sub-topic not found');
    return;
  }
  const data = await res.json();
  const panel = $('#index-panel-ayahs');
  panel.innerHTML = `
    <p class="index-ayah-heading">${escapeHtml(subTopic)}</p>
    <div class="index-ayah-grid"></div>
  `;
  const grid = panel.querySelector('.index-ayah-grid');
  data.ayahs.forEach((item) => {
    const cell = document.createElement('div');
    cell.className = 'index-ayah-cell';

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'index-ayah-btn';
    btn.textContent = item.ref;
    btn.addEventListener('click', () => {
      setRef(item.surah, item.ayah);
      setView('ayah');
    });

    const graphBtn = document.createElement('button');
    graphBtn.type = 'button';
    graphBtn.className = 'index-ayah-graph-btn';
    graphBtn.title = 'View connections';
    graphBtn.textContent = '◎';
    graphBtn.addEventListener('click', () => openRelatedView(item.surah, item.ayah));

    cell.appendChild(btn);
    cell.appendChild(graphBtn);
    grid.appendChild(cell);
  });
}

function openIndexEntry(source, topic, subTopic) {
  state.index.source = source;
  $('#index-source').value = source;
  state.index.topicsCache = null;
  state.index.topic = topic;
  state.index.subTopic = subTopic;
  setView('index');
  ensureIndexTopics().then(() => {
    renderIndexSidebar();
    openIndexTopic(topic).then(() => openIndexSubTopic(subTopic));
  });
}

function indexGoBack() {
  if (state.index.screen === 'ayahs') {
    state.index.screen = 'subtopics';
    state.index.subTopic = '';
    updateIndexPanels();
    openIndexTopic(state.index.topic);
    return;
  }
  if (state.index.screen === 'subtopics') {
    state.index.screen = 'topics';
    state.index.topic = '';
    state.index.subTopic = '';
    highlightIndexTopic('');
    updateIndexPanels();
    $('#index-hint').classList.remove('hidden');
    $('#index-panel-subtopics').classList.add('hidden');
    $('#index-panel-ayahs').classList.add('hidden');
  }
}

function updateIndexPanels() {
  const crumb = $('#index-breadcrumb');
  const { screen, topic, subTopic } = state.index;
  $('#index-panel-subtopics').classList.toggle('hidden', screen === 'topics' || screen === 'ayahs');
  $('#index-panel-ayahs').classList.toggle('hidden', screen !== 'ayahs');
  $('#index-hint').classList.toggle('hidden', screen !== 'topics');

  if (screen === 'topics') {
    crumb.classList.add('hidden');
    crumb.innerHTML = '';
    return;
  }

  crumb.classList.remove('hidden');
  const parts = [`<button type="button" class="index-crumb" data-level="topics">Topics</button>`];
  if (topic) {
    const topicLabel = state.index.source === 'v2' && topic.includes(' - ')
      ? topic.split(' - ').slice(1).join(' - ')
      : topic;
    parts.push(`<button type="button" class="index-crumb" data-level="subtopics">${escapeHtml(topicLabel)}</button>`);
  }
  if (subTopic) {
    parts.push(`<span class="index-crumb current">${escapeHtml(subTopic)}</span>`);
  }
  crumb.innerHTML = parts.join('<span class="index-crumb-sep">›</span>');
  crumb.querySelectorAll('.index-crumb[data-level]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const level = btn.dataset.level;
      if (level === 'topics') {
        indexGoBack();
        if (state.index.screen === 'subtopics') indexGoBack();
      } else if (level === 'subtopics') {
        state.index.screen = 'subtopics';
        state.index.subTopic = '';
        openIndexTopic(state.index.topic);
      }
    });
  });
}

function wbwKey() {
  return `${state.surah}:${state.ayah}`;
}

function resetWbwPanel() {
  const panel = $('#ayah-wbw-panel');
  if (!panel) return;
  panel.open = false;
  state.wbw.loadedKey = '';
  $('#wbw-flow').innerHTML = '';
  $('#wbw-ayah-en').textContent = '';
}

async function ensureWbwLoaded() {
  const key = wbwKey();
  if (state.wbw.loadedKey === key) return;
  await loadWbw();
}

async function loadWbw() {
  showError('');
  const res = await fetch(`/api/wbw/${state.surah}/${state.ayah}`);
  if (!res.ok) {
    showError((await res.json()).detail || 'Failed to load word-by-word');
    state.wbw.loadedKey = '';
    return;
  }
  const data = await res.json();
  const ayah = data.ayah;
  $('#wbw-ayah-en').textContent = data.words.map((w) => w.en).filter(Boolean).join(' ');

  const flow = $('#wbw-flow');
  flow.innerHTML = '';

  data.words.forEach((w) => {
    const unit = document.createElement('button');
    unit.type = 'button';
    unit.className = 'wbw-word wbw-word-link';
    unit.title = `${w.en || ''} — click to see all occurrences`;
    const rootHtml = w.root
      ? `<span class="root-chip root-chip--compact wbw-root" dir="rtl">${escapeHtml(w.root.split('').join('·'))}</span>`
      : '';
    const lemmaHtml = w.lemma
      ? `<span class="wbw-lemma" dir="rtl" title="Lemma concordance">${escapeHtml(w.lemma)}</span>`
      : '';
    const posHtml = w.pos
      ? `<span class="wbw-pos" title="${escapeHtml(w.pos_label || w.pos)}">${escapeHtml(w.pos)}</span>`
      : '';
    unit.innerHTML = `
      <span class="wbw-ar">${escapeHtml(w.ar)}</span>
      <span class="wbw-translit">${escapeHtml(w.translit)}</span>
      <span class="wbw-id">${escapeHtml(w.id)}</span>
      ${lemmaHtml}
      ${rootHtml}
      ${w.root ? '<span class="wbw-near" title="Words with the same meaning">≈</span>' : ''}
      ${posHtml}
    `;
    unit.addEventListener('click', (e) => {
      if (e.target.closest('.wbw-near')) {
        openThesaurus(w.lemma);
        return;
      }
      if (e.target.closest('.wbw-lemma') && w.lemma) {
        e.stopPropagation();
        openLemmaView(w.lemma);
        return;
      }
      if (e.target.closest('.wbw-root') && w.root) {
        e.stopPropagation();
        openRootsView(w.root);
        return;
      }
      const field = $('#words-field')?.value || 'id';
      const key = wordKeyForField(field, w);
      if (key) openWordsView(field, key);
    });
    flow.appendChild(unit);
  });

  const marker = document.createElement('span');
  marker.className = 'wbw-ayah-marker';
  marker.setAttribute('aria-label', `Ayah ${ayah.ayah}`);
  marker.textContent = ayah.ayah;
  flow.appendChild(marker);
  state.wbw.loadedKey = wbwKey();
}

async function runSearch(query) {
  showError('');
  const field = $('#search-field').value;
  const exact = $('#search-exact').checked;
  const params = new URLSearchParams({
    q: query,
    limit: '30',
    field,
    exact: exact ? 'true' : 'false',
  });
  const res = await fetch(`/api/find?${params}`);
  if (!res.ok) {
    showError('Search failed');
    return;
  }
  const data = await res.json();
  const mode = data.exact ? 'exact word' : 'substring';
  $('#search-summary').textContent =
    data.total === 0
      ? `No matches for "${query}" (${mode}, ${data.field})`
      : `${data.total} match(es) — ${mode}, field=${data.field}, showing ${data.results.length}`;
  const ul = $('#search-results');
  ul.innerHTML = '';
  data.results.forEach((r) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.innerHTML = `
      <span class="ref">${r.ref}</span>
      <span class="field">${escapeHtml(r.field)}</span>
      <span class="snippet">${highlightHtml(r.snippet, data.query, data.exact, r.field)}</span>
      <span class="id">${highlightHtml(r.id, data.query, data.exact, r.field)}</span>
    `;
    btn.addEventListener('click', () => {
      setRef(r.surah, r.ayah);
      setView('ayah');
      loadCurrentView();
    });
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

function escapeRegex(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function fieldCaseInsensitive(field) {
  return field === 'en' || field === 'id' || field === 'wbw' || field === 'wbw_id';
}

function fieldWordTokens(field) {
  return field === 'id';
}

// Mirrors ar_match_spans in quran/ar_norm.py: word-level spans of `text` matching `query`.
function arMatchSpans(text, query, exact) {
  const q = query.split(/\s+/).map(normalizeAr).filter(Boolean);
  if (!q.length) return [];
  const toks = [...text.matchAll(/\S+/g)]
    .map((m) => ({ start: m.index, end: m.index + m[0].length, norm: normalizeAr(m[0]) }))
    .filter((t) => t.norm);
  const n = q.length;
  const spans = [];
  for (let i = 0; i + n <= toks.length; i += 1) {
    const w = toks.slice(i, i + n).map((t) => t.norm);
    let ok;
    if (exact) ok = w.every((x, j) => x === q[j]);
    else if (n === 1) ok = w[0].includes(q[0]);
    else {
      ok = w[0].endsWith(q[0]) && w[n - 1].startsWith(q[n - 1])
        && w.slice(1, -1).every((x, j) => x === q[j + 1]);
    }
    if (ok) spans.push([toks[i].start, toks[i + n - 1].end]);
  }
  return spans;
}

function highlightHtml(text, query, exact, field) {
  if (!text || !query) return escapeHtml(text);

  if (field === 'ar') {
    let out = '';
    let last = 0;
    arMatchSpans(text, query, exact).forEach(([start, end]) => {
      if (start < last) return;
      out += escapeHtml(text.slice(last, start));
      out += `<mark class="hl">${escapeHtml(text.slice(start, end))}</mark>`;
      last = end;
    });
    return out + escapeHtml(text.slice(last));
  }

  const ci = fieldCaseInsensitive(field);
  const wordTokens = fieldWordTokens(field);

  if (!exact) {
    const flags = ci ? 'gi' : 'g';
    const re = new RegExp(escapeRegex(query), flags);
    let out = '';
    let last = 0;
    for (const match of text.matchAll(re)) {
      const start = match.index;
      out += escapeHtml(text.slice(last, start));
      out += `<mark class="hl">${escapeHtml(match[0])}</mark>`;
      last = start + match[0].length;
    }
    out += escapeHtml(text.slice(last));
    return out || escapeHtml(text);
  }

  if (wordTokens) {
    const tokenRe = /[\w']+/gu;
    let out = '';
    let last = 0;
    const cmpQ = ci ? query.toLocaleLowerCase() : query;
    for (const match of text.matchAll(tokenRe)) {
      const token = match[0];
      const start = match.index;
      const cmpT = ci ? token.toLocaleLowerCase() : token;
      out += escapeHtml(text.slice(last, start));
      if (cmpT === cmpQ) {
        out += `<mark class="hl">${escapeHtml(token)}</mark>`;
      } else {
        out += escapeHtml(token);
      }
      last = start + token.length;
    }
    out += escapeHtml(text.slice(last));
    return out || escapeHtml(text);
  }

  const cmpQ = ci ? query.toLocaleLowerCase() : query;
  let out = '';
  let last = 0;
  for (const token of text.split(/\s+/)) {
    if (!token) continue;
    const start = text.indexOf(token, last);
    if (start < 0) continue;
    const cmpT = ci ? token.toLocaleLowerCase() : token;
    out += escapeHtml(text.slice(last, start));
    if (cmpT === cmpQ) {
      out += `<mark class="hl">${escapeHtml(token)}</mark>`;
    } else {
      out += escapeHtml(token);
    }
    last = start + token.length;
  }
  out += escapeHtml(text.slice(last));
  return out || escapeHtml(text);
}

function escapeHtml(text) {
  const d = document.createElement('div');
  d.textContent = text || '';
  return d.innerHTML;
}

function formatSharedLabels(shared) {
  if (!shared.length) return '';
  return shared.map((s) => {
    const group = s.group ? `${s.group} › ` : '';
    return `${group}${s.sub_topic}`;
  }).join(' · ');
}

function formatSharedRoots(sharedRoots) {
  if (!sharedRoots || !sharedRoots.length) return '';
  return sharedRoots.map((r) => r.label).join(', ');
}

function appendSharedRootChips(container, sharedRoots) {
  if (!sharedRoots || !sharedRoots.length) return;
  const wrap = document.createElement('div');
  wrap.className = 'shared-roots-chips';
  sharedRoots.forEach((root) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'root-chip';
    btn.setAttribute('dir', 'rtl');
    btn.textContent = root.label;
    btn.title = `Root ${root.label}`;
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      openRootsView(root.key);
    });
    wrap.appendChild(btn);
  });
  container.appendChild(wrap);
}

function renderWordsRootsSummary(roots) {
  const el = $('#words-roots');
  el.innerHTML = '';
  if (!roots || !roots.length) {
    el.classList.add('hidden');
    return;
  }
  el.classList.remove('hidden');
  const label = document.createElement('span');
  label.className = 'words-roots-label';
  label.textContent = 'Roots';
  el.appendChild(label);
  roots.forEach((root) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'root-chip';
    btn.setAttribute('dir', 'rtl');
    btn.textContent = root.label;
    btn.addEventListener('click', () => openRootsView(root.key));
    el.appendChild(btn);
  });
}

async function loadRelatedGraph() {
  showError('');
  if (typeof vis === 'undefined') {
    showError('Graph library failed to load');
    return;
  }

  const limit = parseInt($('#related-limit').value, 10) || 25;
  const res = await fetch(`/api/graph/neighbors/${state.surah}/${state.ayah}?limit=${limit}`);
  if (!res.ok) {
    const detail = (await res.json()).detail || 'Failed to load graph';
    showError(detail);
    return;
  }

  const data = await res.json();
  $('#related-title').textContent = `Related ayahs — ${data.center.ref}`;
  $('#related-subtitle').textContent =
    data.total === 0
      ? 'No thematic connections in v2 index'
      : `IDF-weighted links via shared sub-topics · showing ${data.neighbors.length} of ${data.total}`;

  const empty = $('#related-empty');
  const layout = $('#related-layout');
  if (!data.neighbors.length) {
    empty.classList.remove('hidden');
    layout.classList.add('hidden');
    return;
  }
  empty.classList.add('hidden');
  layout.classList.remove('hidden');

  renderRelatedList(data);
  requestAnimationFrame(() => {
    requestAnimationFrame(() => renderGraphNetwork(data));
  });
}

function renderRelatedList(data) {
  const ul = $('#related-list');
  ul.innerHTML = '';
  data.neighbors.forEach((item, idx) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'related-list-btn';
    btn.dataset.nodeId = `n-${idx}`;
    btn.innerHTML = `
      <span class="related-list-ref">${escapeHtml(item.ref)}</span>
      <span class="related-list-weight">${item.weight.toFixed(2)}</span>
      ${(item.shared_roots || []).length
        ? `<span class="related-list-roots">${item.shared_roots.length} root${item.shared_roots.length > 1 ? 's' : ''}</span>`
        : ''}
      <span class="related-list-shared">${escapeHtml(formatSharedLabels(item.shared))}</span>
    `;
    appendSharedRootChips(btn, item.shared_roots);
    btn.addEventListener('click', () => openRelatedView(item.surah, item.ayah));
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

function renderGraphNetwork(data) {
  const weights = data.neighbors.map((n) => n.weight);
  const maxW = Math.max(...weights, 1);
  const minW = Math.min(...weights, maxW);

  const nodes = new vis.DataSet([
    {
      id: 'center',
      label: data.center.ref,
      title: 'Current ayah',
      color: { background: '#c9a962', border: '#e8d5a3' },
      font: { color: '#ffffff', size: 16, face: 'Source Sans 3' },
      size: 30,
      x: 0,
      y: 0,
      fixed: { x: true, y: true },
    },
  ]);
  const edges = [];
  state.graph.nodeRefs = { center: data.center };

  const radius = 240;
  const step = (Math.PI * 2) / data.neighbors.length;
  data.neighbors.forEach((item, idx) => {
    const nodeId = `n-${idx}`;
    const angle = step * idx - Math.PI / 2;
    const norm = maxW === minW ? 1 : (item.weight - minW) / (maxW - minW);
    const size = 16 + norm * 12;
    const width = 1 + norm * 4;
    const x = Math.cos(angle) * radius;
    const y = Math.sin(angle) * radius;

    const sharedRoots = formatSharedRoots(item.shared_roots);
    const topicTitle = formatSharedLabels(item.shared);
    const rootCount = (item.shared_roots || []).length;
    const title = sharedRoots
      ? `${topicTitle}\nShared roots (${rootCount}): ${sharedRoots}`
      : topicTitle;

    const rootNorm = rootCount > 0 ? Math.min(rootCount / 5, 1) : 0;
    const edgeWidth = width + rootNorm * 4;
    const edgeColor = rootCount > 0
      ? {
          color: `rgba(201, 169, 98, ${0.3 + rootNorm * 0.5})`,
          highlight: '#e8d5a3',
        }
      : { color: '#3d7a5c', highlight: '#c9a962' };

    nodes.add({
      id: nodeId,
      label: item.ref,
      title,
      color: {
        background: '#2a4a38',
        border: '#4a946f',
        highlight: { background: '#3d7a5c', border: '#c9a962' },
      },
      font: { color: '#e8ebe6', size: 13, face: 'Source Sans 3' },
      size,
      x,
      y,
      fixed: { x: true, y: true },
    });
    edges.push({
      from: 'center',
      to: nodeId,
      value: item.weight,
      width: edgeWidth,
      color: edgeColor,
      title: `weight ${item.weight.toFixed(2)}${rootCount ? ` · ${rootCount} shared root(s)` : ''}`,
    });
    state.graph.nodeRefs[nodeId] = item;
  });

  const container = $('#graph-network');
  if (state.graph.network) {
    state.graph.network.destroy();
    state.graph.network = null;
  }
  container.innerHTML = '';

  state.graph.network = new vis.Network(
    container,
    { nodes, edges: new vis.DataSet(edges) },
    {
      nodes: {
        shape: 'dot',
        borderWidth: 2,
      },
      edges: {
        smooth: { type: 'continuous' },
      },
      physics: {
        enabled: false,
      },
      interaction: {
        hover: true,
        tooltipDelay: 120,
        dragNodes: true,
        zoomView: true,
        dragView: true,
      },
    },
  );

  state.graph.network.fit({
    nodes: nodes.getIds(),
    animation: { duration: 300, easingFunction: 'easeInOutQuad' },
  });

  state.graph.network.on('click', (params) => {
    if (!params.nodes.length) return;
    const nodeId = params.nodes[0];
    if (nodeId === 'center') return;
    const ref = state.graph.nodeRefs[nodeId];
    if (ref) openRelatedView(ref.surah, ref.ayah);
  });

  state.graph.network.on('resize', () => {
    state.graph.network.fit({ nodes: nodes.getIds() });
  });
}

function wordKeyForField(field, word) {
  if (field === 'ar') return (word.ar || '').trim();
  if (field === 'ar_norm') return normalizeAr(word.ar || '');
  if (field === 'en') return (word.en || '').trim().toLowerCase().replace(/\s+/g, ' ');
  return (word.id || '').trim().toLowerCase().replace(/\s+/g, ' ');
}

function normalizeAr(text) {
  return text
    .replace(/[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/g, '')
    .replace(/\u0640+/g, '')
    .replace(/ٱ/g, 'ا').replace(/أ/g, 'ا').replace(/إ/g, 'ا').replace(/آ/g, 'ا')
    .replace(/ٲ/g, 'ا').replace(/ٳ/g, 'ا')
    .replace(/ى/g, 'ي').replace(/ئ/g, 'ي').replace(/ؤ/g, 'و').replace(/ة/g, 'ه')
    .replace(/ﻻ/g, 'لا').replace(/لآ/g, 'لا').replace(/لأ/g, 'لا').replace(/لإ/g, 'لا')
    .replace(/\s+/g, '')
    .trim();
}

function openWordsView(field, key) {
  state.words.field = field;
  state.words.key = key;
  state.words.offset = 0;
  state.words.detail = null;
  $('#words-field').value = field;
  setView('words');
}

async function loadWordsSidebar() {
  const field = $('#words-field').value;
  const q = $('#sidebar-filter').value.trim();
  const contentOnly = $('#words-content-only').checked;
  const params = new URLSearchParams({
    field,
    q,
    limit: '80',
    content_only: contentOnly ? 'true' : 'false',
  });
  const res = await fetch(`/api/wbw/words?${params}`);
  if (!res.ok) return;
  const data = await res.json();
  const nav = $('#words-sidebar');
  nav.innerHTML = '';
  if (!data.words.length) {
    nav.innerHTML = '<p class="words-sidebar-empty">No words found.</p>';
    return;
  }
  data.words.forEach((item) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'words-sidebar-item';
    btn.dataset.key = item.key;
    if (state.words.key === item.key) btn.classList.add('active');
    const label = field.startsWith('ar') ? item.label : item.label;
    btn.innerHTML = `
      <span class="words-sidebar-label" dir="${field.startsWith('ar') ? 'rtl' : 'ltr'}">${escapeHtml(label)}</span>
      <span class="words-sidebar-meta">${item.token_count} · ${item.ayah_count} ayahs</span>
    `;
    btn.addEventListener('click', () => openWordsView(field, item.key));
    nav.appendChild(btn);
  });
}

async function loadWordsView() {
  showError('');
  if (!state.words.key) {
    $('#words-hint').classList.remove('hidden');
    $('#words-detail').classList.add('hidden');
    await loadWordsSidebar();
    return;
  }
  await loadWordDetail(state.words.offset === 0);
}

async function loadWordDetail(reset = true) {
  const field = state.words.field;
  const key = state.words.key;
  if (!key) return;

  if (reset) {
    state.words.offset = 0;
    state.words.detail = null;
  }

  const params = new URLSearchParams({ limit: '100', offset: String(state.words.offset) });
  const res = await fetch(`/api/wbw/word/${field}/${encodeURIComponent(key)}?${params}`);
  if (!res.ok) {
    showError('Word not found');
    return;
  }
  const data = await res.json();
  if (reset || !state.words.detail) {
    state.words.detail = data;
  } else {
    state.words.detail.occurrences.push(...data.occurrences);
  }

  $('#words-hint').classList.add('hidden');
  $('#words-detail').classList.remove('hidden');
  const dir = field.startsWith('ar') ? 'rtl' : 'ltr';
  $('#words-title').innerHTML = `<span dir="${dir}">${escapeHtml(data.label)}</span>`;
  $('#words-meta').textContent =
    `${data.token_count} tokens · ${data.ayah_count} ayahs · field: ${field}`;
  renderWordsRootsSummary(data.roots);

  const ul = $('#words-occurrences');
  if (reset) ul.innerHTML = '';

  data.occurrences.forEach((occ) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'words-occ-btn';
    const rootHtml = occ.root
      ? `<span class="root-chip root-chip--compact" dir="rtl">${escapeHtml(occ.root_label || rootDisplayLabel(occ.root))}</span>`
      : '';
    btn.innerHTML = `
      <span class="words-occ-ref">${occ.surah}:${occ.ayah}</span>
      <span class="words-occ-ar" dir="rtl">${escapeHtml(occ.ar)}</span>
      ${rootHtml}
      <span class="words-occ-gloss">${escapeHtml(occ.id)}</span>
    `;
    btn.addEventListener('click', (e) => {
      if (e.target.closest('.root-chip') && occ.root) {
        e.stopPropagation();
        openRootsView(occ.root);
        return;
      }
      setRef(occ.surah, occ.ayah);
      setView('ayah');
    });
    li.appendChild(btn);
    ul.appendChild(li);
  });

  const moreBtn = $('#words-load-more');
  const shown = state.words.detail.occurrences.length;
  if (shown < state.words.detail.total_occurrences) {
    moreBtn.classList.remove('hidden');
    moreBtn.textContent = `Load more (${shown} / ${state.words.detail.total_occurrences})`;
  } else {
    moreBtn.classList.add('hidden');
  }

  highlightWordsSidebarItem(key);
}

function highlightWordsSidebarItem(key) {
  document.querySelectorAll('.words-sidebar-item').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.key === key);
  });
}

function rootDisplayLabel(root) {
  return root.split('').join('-');
}

function openRootsView(key, lemmaFilter = '', glossGroup = '') {
  state.roots.key = key;
  state.roots.lemmaKey = '';
  state.roots.meaningKey = '';
  state.roots.lemmaFilter = lemmaFilter;
  state.roots.glossGroup = glossGroup;
  state.roots.offset = 0;
  state.roots.detail = null;
  state.roots.browseMode = 'root';
  if (key) {
    state.roots.letter = key[0] || '';
  }
  setView('roots');
}

function openLemmaView(lemma) {
  state.roots.lemmaKey = lemma;
  state.roots.key = '';
  state.roots.meaningKey = '';
  state.roots.lemmaFilter = '';
  state.roots.glossGroup = '';
  state.roots.offset = 0;
  state.roots.detail = null;
  state.roots.browseMode = 'lemma';
  state.roots.letter = lemma[0] || '';
  setView('roots');
}

function openMeaningView(key) {
  state.roots.meaningKey = key;
  state.roots.key = '';
  state.roots.lemmaKey = '';
  state.roots.lemmaFilter = '';
  state.roots.glossGroup = '';
  state.roots.offset = 0;
  state.roots.detail = null;
  state.roots.browseMode = 'meaning';
  state.roots.letter = key ? key[0].toLowerCase() : '';
  if (state.view !== 'roots') {
    setView('roots');
    return;
  }
  setRootsBrowseMode('meaning');
  syncUrl();
  loadMeaningViewContent();
}

function renderMeaningBrowseResults(meanings) {
  const ul = $('#roots-search-results');
  ul.innerHTML = '';
  if (!meanings.length) {
    ul.classList.remove('hidden');
    ul.innerHTML = '<li class="roots-search-empty">No matches.</li>';
    return;
  }
  ul.classList.remove('hidden');
  meanings.forEach((item) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'roots-search-item';
    const variants = (item.variants || []).filter((v) => v !== item.key).slice(0, 2);
    const hint = variants.length ? ` · e.g. ${variants.join(', ')}` : '';
    const rootLabel = item.root_count === 1 ? 'root' : 'roots';
    btn.innerHTML = `
      <span class="roots-search-label">${escapeHtml(item.label)}</span>
      <span class="roots-search-meta">${item.root_count} ${rootLabel} · ${item.token_count} tokens${escapeHtml(hint)}</span>
    `;
    btn.addEventListener('click', () => selectMeaningItem(item));
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

async function selectMeaningItem(item) {
  state.roots.meaningKey = item.key;
  state.roots.key = '';
  state.roots.lemmaKey = '';
  state.roots.lemmaFilter = '';
  state.roots.glossGroup = '';
  state.roots.offset = 0;
  state.roots.detail = null;
  state.roots.browseMode = 'meaning';
  state.roots.letter = item.key[0]?.toLowerCase() || '';
  setRootsBrowseMode('meaning');
  syncUrl();
  await loadMeaningViewContent();
}

async function loadMeaningViewContent() {
  await ensureMeaningLetters();
  renderRootsLetterBar();
  if (state.roots.letter) {
    await populateMeaningSelect(state.roots.letter);
    $('#roots-meaning-select').value = state.roots.meaningKey || '';
  }
  $('#roots-search-results').classList.add('hidden');
  if (!state.roots.meaningKey) return;
  await loadMeaningDetail();
  $('#roots-detail')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

async function browseMeaningsForLetter(letter) {
  const res = await fetch(`/api/corpus/meanings?letter=${encodeURIComponent(letter)}`);
  if (!res.ok) {
    showError('Failed to load meanings');
    return;
  }
  const data = await res.json();
  renderMeaningBrowseResults(data.meanings || []);
}

function setRootsBrowseMode(mode) {
  state.roots.browseMode = mode;
  document.querySelectorAll('.roots-browse-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.browse === mode);
  });
  const dict = document.querySelector('#view-roots .roots-dict');
  if (dict) dict.classList.toggle('roots-dict--meaning', mode === 'meaning');
  $('#roots-root-picker').classList.toggle('hidden', mode !== 'root');
  $('#roots-lemma-picker').classList.toggle('hidden', mode !== 'lemma');
  $('#roots-meaning-picker').classList.toggle('hidden', mode !== 'meaning');
  const searchInput = $('#roots-search-input');
  if (searchInput) {
    searchInput.placeholder = mode === 'meaning'
      ? 'Indonesian word…'
      : 'Arabic word or root…';
    if (mode === 'meaning') searchInput.removeAttribute('dir');
    else searchInput.setAttribute('dir', 'rtl');
  }
  if (mode === 'lemma') {
    state.roots.key = '';
    state.roots.meaningKey = '';
    state.roots.lemmaFilter = '';
    $('#roots-detail').classList.add('hidden');
    $('#roots-hint').classList.remove('hidden');
  } else if (mode === 'meaning') {
    state.roots.key = '';
    state.roots.lemmaKey = '';
    state.roots.lemmaFilter = '';
    $('#roots-detail').classList.add('hidden');
    $('#roots-hint').classList.remove('hidden');
  } else {
    state.roots.lemmaKey = '';
    state.roots.meaningKey = '';
  }
}

async function ensureRootsLetters() {
  if (state.roots.letters) return state.roots.letters;
  const res = await fetch('/api/corpus/stats');
  if (!res.ok) return [];
  const data = await res.json();
  state.roots.letters = data.letters || [];
  return state.roots.letters;
}

async function ensureMeaningLetters() {
  if (state.roots.meaningLetters) return state.roots.meaningLetters;
  const res = await fetch('/api/corpus/meaning-letters');
  if (!res.ok) return [];
  const data = await res.json();
  state.roots.meaningLetters = data.letters || [];
  return state.roots.meaningLetters;
}

function renderRootsLetterBar() {
  const bar = $('#roots-letter-bar');
  bar.innerHTML = '';
  const isMeaning = state.roots.browseMode === 'meaning';
  const letters = isMeaning
    ? (state.roots.meaningLetters || [])
    : (state.roots.letters || []);
  letters.forEach((item) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'roots-letter-btn';
    btn.dataset.letter = item.letter;
    btn.setAttribute('role', 'tab');
    btn.title = isMeaning
      ? `${item.meaning_count} meanings`
      : `${item.root_count} roots`;
    btn.textContent = item.letter;
    if (state.roots.letter === item.letter) btn.classList.add('active');
    btn.addEventListener('click', () => selectRootsLetter(item.letter));
    bar.appendChild(btn);
  });
}

async function selectRootsLetter(letter) {
  state.roots.letter = letter;
  state.roots.key = '';
  state.roots.lemmaKey = '';
  state.roots.meaningKey = '';
  state.roots.lemmaFilter = '';
  state.roots.glossGroup = '';
  state.roots.detail = null;
  $('#roots-detail').classList.add('hidden');
  $('#roots-hint').classList.remove('hidden');
  $('#roots-search-results').classList.add('hidden');
  renderRootsLetterBar();
  if (state.roots.browseMode === 'meaning') {
    await populateMeaningSelect(letter);
    await browseMeaningsForLetter(letter);
  } else if (state.roots.browseMode === 'lemma') {
    await populateLemmaSelect(letter);
  } else {
    await populateRootsSelect(letter);
  }
}

async function populateLemmaSelect(letter) {
  const select = $('#roots-lemma-select');
  select.innerHTML = '<option value="">— choose lemma —</option>';
  if (!letter) return;
  const res = await fetch(`/api/corpus/lemmas?letter=${encodeURIComponent(letter)}`);
  if (!res.ok) return;
  const data = await res.json();
  state.roots.letterLemmas = data.lemmas;
  data.lemmas.forEach((item) => {
    const opt = document.createElement('option');
    opt.value = item.key;
    opt.textContent = `${item.label} (${item.token_count})`;
    if (state.roots.lemmaKey === item.key) opt.selected = true;
    select.appendChild(opt);
  });
}

async function ensurePosGlossary() {
  if (state.roots.posLabels) return state.roots.posLabels;
  const res = await fetch('/api/corpus/pos-labels');
  if (!res.ok) return {};
  state.roots.posLabels = await res.json();
  return state.roots.posLabels;
}

async function renderPosGlossary() {
  const labels = await ensurePosGlossary();
  const list = $('#roots-pos-list');
  if (!list) return;
  list.innerHTML = '';
  const entries = Object.entries(labels).sort((a, b) => a[0].localeCompare(b[0]));
  if (!entries.length) {
    list.innerHTML = '<p class="muted">POS glossary not built yet.</p>';
    return;
  }
  entries.forEach(([tag, label]) => {
    const row = document.createElement('div');
    row.className = 'roots-pos-row';
    row.innerHTML = `<code>${escapeHtml(tag)}</code><span>${escapeHtml(label)}</span>`;
    list.appendChild(row);
  });
}

async function populateRootsSelect(letter) {
  const select = $('#roots-select');
  select.innerHTML = '<option value="">— choose root —</option>';
  if (!letter) return;
  const res = await fetch(`/api/corpus/roots?letter=${encodeURIComponent(letter)}`);
  if (!res.ok) return;
  const data = await res.json();
  state.roots.letterRoots = data.roots;
  data.roots.forEach((item) => {
    const opt = document.createElement('option');
    opt.value = item.key;
    opt.textContent = `${item.label} (${item.token_count})`;
    if (state.roots.key === item.key) opt.selected = true;
    select.appendChild(opt);
  });
}

async function populateMeaningSelect(letter) {
  const select = $('#roots-meaning-select');
  select.innerHTML = '<option value="">— choose meaning —</option>';
  if (!letter) return;
  const res = await fetch(`/api/corpus/meanings?letter=${encodeURIComponent(letter)}`);
  if (!res.ok) return;
  const data = await res.json();
  data.meanings.forEach((item) => {
    const opt = document.createElement('option');
    opt.value = item.key;
    opt.textContent = `${item.label} (${item.root_count} roots)`;
    if (state.roots.meaningKey === item.key) opt.selected = true;
    select.appendChild(opt);
  });
}

async function runRootsSearch(query) {
  showError('');
  const q = query.trim();
  if (!q) return;
  if (state.roots.browseMode === 'meaning') {
    const res = await fetch(`/api/corpus/meanings?q=${encodeURIComponent(q)}&limit=40`);
    if (!res.ok) {
      showError('Search failed');
      return;
    }
    const data = await res.json();
    renderMeaningBrowseResults(data.meanings || []);
    return;
  }
  const res = await fetch(`/api/corpus/search?q=${encodeURIComponent(q)}`);
  if (!res.ok) {
    showError('Search failed');
    return;
  }
  const data = await res.json();
  const ul = $('#roots-search-results');
  ul.innerHTML = '';
  if (!data.results.length) {
    ul.classList.remove('hidden');
    ul.innerHTML = '<li class="roots-search-empty">No matches.</li>';
    return;
  }
  ul.classList.remove('hidden');
  data.results.forEach((item) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'roots-search-item';
    const kind = item.kind === 'root' ? 'root' : item.kind === 'lemma' ? 'lemma' : 'word';
    const sub = item.kind === 'lemma'
      ? `lemma · root ${item.root_label}`
      : item.kind === 'form'
        ? `word · root ${item.root_label}${item.lemma ? ` · ${item.lemma}` : ''}`
        : `${item.token_count || ''} tokens`.trim();
    btn.innerHTML = `
      <span class="roots-search-label" dir="rtl">${escapeHtml(item.label)}</span>
      <span class="roots-search-meta">${escapeHtml(kind)}${sub ? ` · ${escapeHtml(sub)}` : ''}</span>
    `;
    btn.addEventListener('click', () => {
      state.roots.letter = item.root[0] || item.lemma?.[0] || item.label[0] || '';
      if (item.kind === 'lemma') {
        openLemmaView(item.lemma || item.label);
        return;
      }
      openRootsView(item.root, '');
    });
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

async function loadRootsView() {
  showError('');
  setRootsBrowseMode(state.roots.browseMode || 'root');
  if (state.roots.browseMode === 'meaning') {
    await ensureMeaningLetters();
  } else {
    await ensureRootsLetters();
  }
  renderRootsLetterBar();
  await renderPosGlossary();
  if (state.roots.letter) {
    if (state.roots.browseMode === 'meaning') {
      await populateMeaningSelect(state.roots.letter);
      $('#roots-meaning-select').value = state.roots.meaningKey || '';
    } else if (state.roots.browseMode === 'lemma') {
      await populateLemmaSelect(state.roots.letter);
      $('#roots-lemma-select').value = state.roots.lemmaKey || '';
    } else {
      await populateRootsSelect(state.roots.letter);
      $('#roots-select').value = state.roots.key || '';
    }
  } else {
    $('#roots-select').innerHTML = '<option value="">— select letter —</option>';
    $('#roots-lemma-select').innerHTML = '<option value="">— select letter —</option>';
    $('#roots-meaning-select').innerHTML = '<option value="">— select letter —</option>';
  }
  if (state.roots.meaningKey) {
    await loadMeaningViewContent();
    return;
  }
  if (state.roots.lemmaKey) {
    await loadLemmaDetail(state.roots.offset === 0);
    return;
  }
  if (!state.roots.key) {
    $('#roots-hint').classList.remove('hidden');
    $('#roots-detail').classList.add('hidden');
    return;
  }
  await loadRootDetail(state.roots.offset === 0);
}

function goSelectedRoot() {
  if (state.roots.browseMode === 'meaning') {
    const key = $('#roots-meaning-select').value;
    if (!key) return;
    selectMeaningItem({ key, label: key });
    return;
  }
  if (state.roots.browseMode === 'lemma') {
    const key = $('#roots-lemma-select').value;
    if (!key) return;
    openLemmaView(key);
    return;
  }
  const key = $('#roots-select').value;
  if (!key) return;
  openRootsView(key);
}

function renderMeaningRootChips(roots, meaningKey) {
  const el = $('#roots-lemmas');
  el.innerHTML = '';
  const label = document.createElement('span');
  label.className = 'roots-lemmas-label';
  label.textContent = 'Roots';
  el.appendChild(label);
  (roots || []).forEach((root) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'root-chip';
    btn.setAttribute('dir', 'rtl');
    btn.textContent = root.label;
    const glossHint = (root.top_glosses || []).slice(0, 2).join(', ');
    btn.title = `${root.token_count} tokens · ${root.ayah_count} ayahs${glossHint ? ` · ${glossHint}` : ''}`;
    btn.addEventListener('click', () => openRootsView(root.key, '', meaningKey));
    el.appendChild(btn);
  });
}

async function loadMeaningDetail() {
  const key = state.roots.meaningKey;
  if (!key) return;

  const res = await fetch(`/api/corpus/meaning/${encodeURIComponent(key)}`);
  if (!res.ok) {
    showError('Meaning not found');
    return;
  }
  const data = await res.json();
  state.roots.detail = data;

  $('#roots-hint').classList.add('hidden');
  $('#roots-detail').classList.remove('hidden');
  const titleEl = $('#roots-title');
  titleEl.className = 'roots-title roots-title--meaning';
  titleEl.textContent = data.label || data.key;
  $('#roots-meta').textContent =
    `${data.token_count} tokens · ${data.ayah_count} ayahs · ${(data.roots || []).length} roots`;

  const variantsEl = $('#roots-meaning-variants');
  const variants = (data.variants || []).filter((v) => v !== data.key);
  if (variants.length) {
    variantsEl.classList.remove('hidden');
    variantsEl.textContent = `Variants: ${variants.join(', ')}`;
  } else {
    variantsEl.classList.add('hidden');
    variantsEl.textContent = '';
  }

  $('#roots-gloss-groups').classList.add('hidden');
  $('#roots-occurrences').innerHTML = '';
  $('#roots-load-more').classList.add('hidden');
  renderMeaningRootChips(data.roots, data.key);
  $('#roots-meaning-select').value = key;
}

function renderGlossGroupChips(data) {
  const el = $('#roots-gloss-groups');
  el.innerHTML = '';
  const groups = data.gloss_groups || [];
  if (groups.length < 2) {
    el.classList.add('hidden');
    return;
  }
  el.classList.remove('hidden');

  const label = document.createElement('span');
  label.className = 'roots-gloss-label';
  label.textContent = 'Meaning groups';
  label.title = 'Heuristic grouping of Indonesian gloss variants (pronouns/particles stripped)';
  el.appendChild(label);

  const allBtn = document.createElement('button');
  allBtn.type = 'button';
  allBtn.className = `roots-gloss-chip${data.gloss_group_filter ? '' : ' active'}`;
  allBtn.textContent = 'All';
  allBtn.addEventListener('click', () => selectGlossGroup(''));
  el.appendChild(allBtn);

  groups.forEach((group) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `roots-gloss-chip${data.gloss_group_filter === group.key ? ' active' : ''}`;
    const variants = (group.variants || []).filter((v) => v !== group.key).slice(0, 2);
    const hint = variants.length ? ` · e.g. ${variants.join(', ')}` : '';
    btn.innerHTML =
      `<span class="roots-gloss-chip-label">${escapeHtml(group.key)}</span>` +
      `<span class="roots-gloss-count">${group.token_count}</span>`;
    btn.title = `${group.token_count} tokens · ${group.ayah_count} ayahs${hint}`;
    btn.addEventListener('click', () => selectGlossGroup(group.key));
    el.appendChild(btn);
  });
}

function selectGlossGroup(key) {
  state.roots.glossGroup = key;
  state.roots.offset = 0;
  state.roots.detail = null;
  syncUrl();
  if (state.roots.lemmaKey) loadLemmaDetail(true);
  else loadRootDetail(true);
}

async function loadLemmaDetail(reset = true) {
  const key = state.roots.lemmaKey;
  if (!key) return;

  if (reset) {
    state.roots.offset = 0;
    state.roots.detail = null;
  }

  const params = new URLSearchParams({
    limit: '100',
    offset: String(state.roots.offset),
  });
  if (state.roots.glossGroup) params.set('gloss_group', state.roots.glossGroup);

  const res = await fetch(`/api/corpus/lemma/${encodeURIComponent(key)}?${params}`);
  if (!res.ok) {
    showError('Lemma not found');
    return;
  }
  const data = await res.json();
  if (reset || !state.roots.detail) {
    state.roots.detail = data;
  } else {
    state.roots.detail.occurrences.push(...data.occurrences);
  }

  $('#roots-hint').classList.add('hidden');
  $('#roots-detail').classList.remove('hidden');
  const titleEl = $('#roots-title');
  titleEl.className = 'roots-title';
  titleEl.innerHTML = `<span dir="rtl">${escapeHtml(data.label)}</span>`;
  let meta = `${data.token_count} tokens · ${data.ayah_count} ayahs`;
  if (data.pos_label) meta += ` · ${data.pos_label}`;
  if (data.root_label) meta += ` · root ${data.root_label}`;
  $('#roots-meta').textContent = meta;
  $('#roots-meaning-variants').classList.add('hidden');
  $('#roots-lemmas').innerHTML = '';
  if (data.root) {
    const rootBtn = document.createElement('button');
    rootBtn.type = 'button';
    rootBtn.className = 'root-chip';
    rootBtn.setAttribute('dir', 'rtl');
    rootBtn.textContent = data.root_label;
    rootBtn.title = `View root ${data.root_label}`;
    rootBtn.addEventListener('click', () => openRootsView(data.root));
    $('#roots-lemmas').appendChild(rootBtn);
  }

  renderGlossGroupChips(data);
  renderRootsOccurrences(data.occurrences, reset);
  updateRootsLoadMore();
  $('#roots-lemma-select').value = key;
}

function renderRootsOccurrences(occurrences, reset) {
  const ul = $('#roots-occurrences');
  if (reset) ul.innerHTML = '';
  occurrences.forEach((occ) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'words-occ-btn';
    const lemmaHtml = occ.lemma
      ? `<span class="roots-occ-lemma" dir="rtl" role="button" tabindex="0">${escapeHtml(occ.lemma)}</span>`
      : '';
    const posHtml = occ.pos
      ? `<span class="roots-occ-pos" title="${escapeHtml(occ.pos_label || occ.pos)}">${escapeHtml(occ.pos)}</span>`
      : '';
    btn.innerHTML = `
      <span class="words-occ-ref">${occ.surah}:${occ.ayah}</span>
      <span class="words-occ-ar" dir="rtl">${escapeHtml(occ.ar)}</span>
      ${lemmaHtml}
      ${posHtml}
      <span class="words-occ-gloss">${escapeHtml(occ.id)}</span>
    `;
    btn.addEventListener('click', (e) => {
      if (e.target.closest('.roots-occ-lemma') && occ.lemma) {
        e.stopPropagation();
        openLemmaView(occ.lemma);
        return;
      }
      setRef(occ.surah, occ.ayah);
      setView('ayah');
    });
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

function updateRootsLoadMore() {
  const moreBtn = $('#roots-load-more');
  const shown = state.roots.detail?.occurrences.length || 0;
  const total = state.roots.detail?.total_occurrences || 0;
  if (shown < total) {
    moreBtn.classList.remove('hidden');
    moreBtn.textContent = `Load more (${shown} / ${total})`;
  } else {
    moreBtn.classList.add('hidden');
  }
}

async function loadRootDetail(reset = true) {
  const key = state.roots.key;
  if (!key) return;

  if (reset) {
    state.roots.offset = 0;
    state.roots.detail = null;
  }

  const params = new URLSearchParams({
    limit: '100',
    offset: String(state.roots.offset),
  });
  if (state.roots.lemmaFilter) params.set('lemma', state.roots.lemmaFilter);
  if (state.roots.glossGroup) params.set('gloss_group', state.roots.glossGroup);

  const res = await fetch(`/api/corpus/root/${encodeURIComponent(key)}?${params}`);
  if (!res.ok) {
    showError('Root not found');
    return;
  }
  const data = await res.json();
  if (reset || !state.roots.detail) {
    state.roots.detail = data;
  } else {
    state.roots.detail.occurrences.push(...data.occurrences);
  }

  $('#roots-hint').classList.add('hidden');
  $('#roots-detail').classList.remove('hidden');
  const titleEl = $('#roots-title');
  titleEl.className = 'roots-title';
  titleEl.innerHTML = `<span dir="rtl">${escapeHtml(data.label)}</span>`;
  const lemmaNote = data.lemma_filter ? ` · lemma: ${data.lemma_filter}` : '';
  $('#roots-meta').textContent =
    `${data.token_count} tokens · ${data.ayah_count} ayahs · ${data.lemma_count} lemmas${lemmaNote}`;
  $('#roots-meaning-variants').classList.add('hidden');

  const lemmasEl = $('#roots-lemmas');
  lemmasEl.innerHTML = '';
  if (data.lemmas.length) {
    const label = document.createElement('span');
    label.className = 'roots-lemmas-label';
    label.textContent = 'Lemmas';
    lemmasEl.appendChild(label);

    const allBtn = document.createElement('button');
    allBtn.type = 'button';
    allBtn.className = `roots-lemma-chip${data.lemma_filter ? '' : ' active'}`;
    allBtn.textContent = 'All';
    allBtn.addEventListener('click', () => openRootsView(key));
    lemmasEl.appendChild(allBtn);

    data.lemmas.forEach((item) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `roots-lemma-chip${data.lemma_filter === item.lemma ? ' active' : ''}`;
      btn.title = 'Filter root by lemma · shift-click for full concordance';
      btn.innerHTML = `<span dir="rtl">${escapeHtml(item.lemma)}</span> <span class="roots-lemma-count">${item.token_count}</span>`;
      btn.addEventListener('click', (e) => {
        if (e.shiftKey) {
          openLemmaView(item.lemma);
          return;
        }
        openRootsView(key, item.lemma);
      });
      lemmasEl.appendChild(btn);
    });
  }

  renderGlossGroupChips(data);
  renderRootsOccurrences(data.occurrences, reset);
  updateRootsLoadMore();

  $('#roots-select').value = key;
}

async function loadStatsView() {
  showError('');
  if (!state.stats.data) {
    const res = await fetch('/api/wbw/stats');
    if (!res.ok) {
      showError('Stats not built — run scripts/build_wbw_stats.py');
      return;
    }
    state.stats.data = await res.json();
  }
  if (!state.stats.corpus) {
    const res = await fetch('/api/corpus/stats');
    if (res.ok) {
      state.stats.corpus = await res.json();
    }
  }
  renderStats(state.stats.data);
}

function renderStats(data) {
  const g = data.global;
  const grid = $('#stats-global');
  grid.innerHTML = '';
  const cards = [
    ['Surahs', g.surah_count],
    ['Ayahs', g.ayah_count.toLocaleString()],
    ['Word tokens', g.word_tokens.toLocaleString()],
    ['Unique Arabic (norm)', g.unique_ar_norm.toLocaleString()],
    ['ID glosses', g.unique_id_gloss.toLocaleString()],
    ['Arabic chars', g.chars_ar.toLocaleString()],
    ['Avg words/ayah', g.avg_words_per_ayah],
    ['Longest ayah', `${g.longest_ayah.surah}:${g.longest_ayah.ayah} (${g.longest_ayah.words}w)`],
    ['Shortest ayah', `${g.shortest_ayah.surah}:${g.shortest_ayah.ayah} (${g.shortest_ayah.words}w)`],
  ];
  cards.forEach(([label, value]) => {
    const card = document.createElement('div');
    card.className = 'stats-card';
    card.innerHTML = `<span class="stats-card-label">${label}</span><span class="stats-card-value">${value}</span>`;
    grid.appendChild(card);
  });

  renderStatsTopWords(data);
  renderStatsTopRoots();

  const tbody = $('#stats-surah-table tbody');
  tbody.innerHTML = '';
  data.surahs.forEach((row) => {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${row.surah}</td>
      <td>${row.ayah_count}</td>
      <td>${row.word_tokens.toLocaleString()}</td>
      <td>${row.unique_ar_norm.toLocaleString()}</td>
      <td>${row.chars.toLocaleString()}</td>
      <td>${row.avg_words_per_ayah}</td>
    `;
    tbody.appendChild(tr);
  });
}

function renderStatsTopWords(data) {
  const field = $('#stats-top-field').value;
  const contentOnly = field === 'id' || field === 'en';
  const key = contentOnly ? `${field}_content` : field;
  const words = data.top_words[key] || data.top_words[field] || [];
  const ol = $('#stats-top-words');
  ol.innerHTML = '';
  words.forEach((item, idx) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'stats-top-btn';
    const dir = field === 'ar_norm' ? 'rtl' : 'ltr';
    btn.innerHTML = `
      <span class="stats-top-rank">${idx + 1}</span>
      <span class="stats-top-label" dir="${dir}">${escapeHtml(item.label)}</span>
      <span class="stats-top-count">${item.token_count} tokens · ${item.ayah_count} ayahs</span>
    `;
    btn.addEventListener('click', () => openWordsView(field === 'ar_norm' ? 'ar_norm' : field, item.key));
    li.appendChild(btn);
    ol.appendChild(li);
  });
}

function renderStatsTopRoots() {
  const ol = $('#stats-top-roots');
  ol.innerHTML = '';
  const roots = state.stats.corpus?.top_roots || [];
  if (!roots.length) {
    ol.innerHTML = '<li class="stats-top-empty muted">Corpus not built</li>';
    return;
  }
  roots.forEach((item, idx) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'stats-top-btn';
    btn.innerHTML = `
      <span class="stats-top-rank">${idx + 1}</span>
      <span class="stats-top-label" dir="rtl">${escapeHtml(item.label)}</span>
      <span class="stats-top-count">${item.token_count} tokens · ${item.lemma_count} lemmas</span>
    `;
    btn.addEventListener('click', () => openRootsView(item.key));
    li.appendChild(btn);
    ol.appendChild(li);
  });
}

function setPageNumber(page, pushUrl = true) {
  state.page.number = Math.max(1, Math.min(state.page.pageCount, page));
  const input = $('#page-input');
  if (input) input.value = String(state.page.number);
  const memInput = $('#mem-page-input');
  if (memInput) memInput.value = String(state.page.number);
  if (pushUrl) syncUrl();
}

function toArabicNumeral(n) {
  const digits = '٠١٢٣٤٥٦٧٨٩';
  return String(n).replace(/\d/g, (d) => digits[Number(d)]);
}

function goToAyah(surah, ayah, end = 0) {
  setRef(surah, ayah, false, end);
  setView('ayah');
}

function applyViewDom(name) {
  document.querySelectorAll('.tab').forEach((t) => {
    t.classList.toggle('active', t.dataset.view === name);
  });
  document.querySelectorAll('.view').forEach((v) => {
    v.classList.toggle('hidden', v.id !== `view-${name}`);
  });
  updateSidebarMode();
}

async function restoreFromUrl() {
  restoringFromHistory = true;
  try {
    initFromUrl();
    applyViewDom(state.view);
    setRef(state.surah, state.ayah, false, state.ayahEnd);
    highlightSurah(state.surah);
    await loadCurrentView();
  } finally {
    restoringFromHistory = false;
  }
}

function openPageView(page) {
  setPageNumber(page, false);
  setView('page');
}

async function ensurePageMeta() {
  const res = await fetch('/api/pages/meta');
  if (!res.ok) return;
  const data = await res.json();
  state.page.pageCount = data.page_count || 604;
  const countEl = $('#page-count');
  if (countEl) countEl.textContent = String(state.page.pageCount);
  const input = $('#page-input');
  if (input) input.max = String(state.page.pageCount);
}

const BASMALAH = 'بِسْمِ ٱللَّهِ ٱلرَّحْمَـٰنِ ٱلرَّحِيمِ';

// Lay a mushaf page out on its printed lines (15, or fewer on pages 1-2).
// renderWord(item) returns the element for one word; ayah-end markers and the
// surah title / basmalah lines are drawn here.
function renderMushafLines(container, page, lines, renderWord) {
  container.innerHTML = '';
  container.classList.toggle('mushaf-opening', page <= 2);
  (lines || []).forEach((line) => {
    const row = document.createElement('div');
    row.className = `mushaf-line mushaf-line-${line.type}`;
    if (line.type === 'surah') {
      const title = document.createElement('span');
      title.className = 'mushaf-surah-title';
      title.textContent = line.surah_name;
      row.appendChild(title);
    } else if (line.type === 'basmalah') {
      row.textContent = BASMALAH;
    } else {
      line.items.forEach((item) => {
        if (item.end) {
          const marker = document.createElement('span');
          marker.className = 'page-ayah-marker';
          marker.setAttribute('aria-label', `Ayah ${item.ayah}`);
          marker.textContent = toArabicNumeral(item.ayah);
          row.appendChild(marker);
        } else {
          row.appendChild(renderWord(item));
        }
      });
    }
    container.appendChild(row);
  });
}

async function loadPageView() {
  showError('');
  await ensurePageMeta();
  setPageNumber(state.page.number, false);
  const results = $('#page-search-results');
  if (results) results.classList.add('hidden');
  const res = await fetch(`/api/pages/${state.page.number}`);
  if (!res.ok) {
    showError((await res.json()).detail || 'Failed to load page');
    return;
  }
  const data = await res.json();
  const meta = $('#page-meta');
  if (meta) {
    const juz = (data.juz || []).join(', ');
    meta.textContent = `Page ${data.page} · Juz ${juz || '—'} · ${data.ayahs.length} ayah(s)`;
  }

  const mushaf = $('#page-mushaf');
  const translations = $('#page-translations-list');
  const nav = $('#page-ayah-nav');
  if (!mushaf || !translations || !nav) return;

  mushaf.innerHTML = '';
  translations.innerHTML = '';
  nav.innerHTML = '';

  renderMushafLines(mushaf, data.page, data.lines, (item) => {
    const el = document.createElement('span');
    el.className = 'page-ayah-word';
    if (item.surah === state.surah && item.ayah === state.ayah) el.classList.add('active');
    if (item.id) el.title = item.id;
    el.textContent = item.ar;
    return el;
  });

  data.ayahs.forEach((row) => {
    const tr = document.createElement('div');
    tr.className = 'page-translation-item';
    tr.innerHTML =
      `<span class="page-tr-ref">${row.ref}</span>` +
      `<p>${escapeHtml(row.id || '—')}</p>`;
    translations.appendChild(tr);

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'page-ayah-btn';
    btn.textContent = row.ref;
    if (row.surah === state.surah && row.ayah === state.ayah) {
      btn.classList.add('active');
    }
    btn.addEventListener('click', () => goToAyah(row.surah, row.ayah));
    nav.appendChild(btn);
  });
}

async function runPageSearch(query) {
  const q = query.trim();
  const resultsEl = $('#page-search-results');
  if (!q) {
    if (resultsEl) resultsEl.classList.add('hidden');
    return;
  }
  const res = await fetch(`/api/pages/search?${new URLSearchParams({ q })}`);
  if (!res.ok) {
    showError('Page search failed');
    return;
  }
  const data = await res.json();
  if (!resultsEl) return;
  resultsEl.innerHTML = '';
  if (!data.results.length) {
    resultsEl.classList.add('hidden');
    showError('No page found for that query');
    return;
  }
  showError('');
  resultsEl.classList.remove('hidden');
  data.results.forEach((row) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    let label = `Page ${row.page} — ${row.reason}`;
    if (row.first_ref && row.last_ref) {
      const range = row.first_ref === row.last_ref
        ? row.first_ref
        : `${row.first_ref}–${row.last_ref}`;
      label += ` · ${range}`;
    }
    btn.textContent = label;
    btn.addEventListener('click', () => {
      openPageView(row.page);
      if (row.ref) {
        const parts = row.ref.split(':');
        setRef(parseInt(parts[0], 10), parseInt(parts[1], 10), false);
      }
    });
    li.appendChild(btn);
    resultsEl.appendChild(li);
  });
  if (data.results.length === 1) {
    openPageView(data.results[0].page);
  }
}

function navPage(delta) {
  setPageNumber(state.page.number + delta);
  loadPageView();
}

function parseHadithRef(text) {
  const m = text.trim().match(/^([a-z][a-z0-9-]*)\s*:\s*(\d+)$/i);
  if (!m) throw new Error('Use kitab:number format (e.g. bukhari:1)');
  const book = m[1].toLowerCase();
  const number = parseInt(m[2], 10);
  if (Number.isNaN(number) || number < 1) throw new Error('Invalid hadith number');
  return { book, number };
}

function setHadithRef(book, number, pushUrl = true) {
  state.hadith.book = book;
  state.hadith.number = number;
  const input = $('#hadith-ref-input');
  if (input) input.value = `${book}:${number}`;
  highlightHadithBook(book);
  if (pushUrl) syncUrl();
}

function highlightHadithBook(book) {
  document.querySelectorAll('.hadith-book-item').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.book === book);
  });
}

async function ensureHadithMeta() {
  if (state.hadith.books.length) return;
  const res = await fetch('/api/hadith/meta');
  if (!res.ok) {
    state.hadith.available = false;
    return;
  }
  const data = await res.json();
  state.hadith.books = data.books || [];
  state.hadith.available = state.hadith.books.length > 0;
  const select = $('#hadith-search-book');
  if (select) {
    select.innerHTML = '<option value="">All books</option>';
    state.hadith.books.forEach((book) => {
      const opt = document.createElement('option');
      opt.value = book.slug;
      opt.textContent = book.name;
      select.appendChild(opt);
    });
  }
  if (!state.hadith.books.some((b) => b.slug === state.hadith.book) && state.hadith.books.length) {
    state.hadith.book = state.hadith.books[0].slug;
    state.hadith.number = 1;
  }
}

function renderHadithSidebar(filter = '') {
  const nav = $('#hadith-sidebar');
  if (!nav) return;
  const q = filter.trim().toLowerCase();
  nav.innerHTML = '';
  state.hadith.books.forEach((book) => {
    const label = book.name;
    if (q && !label.toLowerCase().includes(q) && !book.slug.includes(q)) return;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'surah-item hadith-book-item';
    btn.dataset.book = book.slug;
    btn.innerHTML =
      `<span class="surah-num">${book.count}</span>` +
      `<span class="surah-label">${escapeHtml(book.name_short || book.name)}</span>`;
    btn.addEventListener('click', () => {
      setHadithRef(book.slug, 1);
      loadHadithView();
    });
    nav.appendChild(btn);
  });
  highlightHadithBook(state.hadith.book);
}

async function loadHadithView() {
  showError('');
  const unavailable = $('#hadith-unavailable');
  if (!state.hadith.available) {
    if (unavailable) unavailable.classList.remove('hidden');
    return;
  }
  if (unavailable) unavailable.classList.add('hidden');
  await ensureHadithMeta();
  setHadithRef(state.hadith.book, state.hadith.number, false);
  const res = await fetch(`/api/hadith/${state.hadith.book}/${state.hadith.number}`);
  if (!res.ok) {
    showError((await res.json()).detail || 'Failed to load hadith');
    return;
  }
  const data = await res.json();
  // Hadith numbers have gaps: step with the server's prev/next, not number ± 1.
  state.hadith.prev = data.prev;
  state.hadith.next = data.next;
  $('#hadith-prev').disabled = !data.prev;
  $('#hadith-next').disabled = !data.next;
  $('#hadith-ref').textContent = data.ref;
  $('#hadith-book-name').textContent = data.book_name;
  $('#hadith-arabic').textContent = data.arab;
  $('#hadith-id').textContent = data.id;
  renderHadithAyahs(data.ayahs);
}

function goToHadithRef() {
  try {
    const { book, number } = parseHadithRef($('#hadith-ref-input').value);
    if (!state.hadith.books.some((b) => b.slug === book)) {
      throw new Error('Unknown kitab');
    }
    setHadithRef(book, number);
    loadHadithView();
  } catch (e) {
    showError(e.message);
  }
}

function navHadith(delta) {
  const ref = delta < 0 ? state.hadith.prev : state.hadith.next;
  if (!ref) return;
  setHadithRef(ref.book, ref.number);
  loadHadithView();
}

async function goRandomHadith() {
  showError('');
  const res = await fetch('/api/hadith/random');
  if (!res.ok) {
    showError('Failed to pick random hadith');
    return;
  }
  const data = await res.json();
  setHadithRef(data.book, data.number);
  setView('hadith');
}

function openHadithView(book, number) {
  setHadithRef(book, number, false);
  setView('hadith');
}

async function runHadithSearch(query) {
  showError('');
  const q = query.trim();
  if (!q) return;
  const book = $('#hadith-search-book').value;
  const exact = $('#hadith-search-exact').checked;
  const params = new URLSearchParams({
    q,
    limit: '30',
    exact: exact ? 'true' : 'false',
  });
  if (book) params.set('book', book);
  const res = await fetch(`/api/hadith/find?${params}`);
  if (!res.ok) {
    showError('Hadith search failed');
    return;
  }
  const data = await res.json();
  const mode = data.exact ? 'exact word' : 'substring';
  const summary = $('#hadith-search-summary');
  if (summary) {
    summary.textContent = data.total === 0
      ? `No matches for "${q}" (${mode})`
      : `${data.total} match(es) — ${mode}, showing ${data.results.length}`;
  }
  const ul = $('#hadith-search-results');
  if (!ul) return;
  ul.innerHTML = '';
  data.results.forEach((row) => {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.innerHTML = `
      <span class="ref">${escapeHtml(row.ref)}</span>
      <span class="field">${escapeHtml(row.book_name)}</span>
      <span class="snippet">${highlightHtml(row.snippet, data.query, data.exact, 'id')}</span>
    `;
    btn.addEventListener('click', () => openHadithView(row.book, row.number));
    li.appendChild(btn);
    ul.appendChild(li);
  });
  const panel = $('#hadith-search-panel');
  if (panel) panel.open = true;
}

function setView(name, pushUrl = true) {
  state.view = name;
  applyViewDom(name);
  if (pushUrl) syncUrl();
  loadCurrentView();
}

async function loadCurrentView() {
  if (state.view === 'ayah') await loadAyah();
  else if (state.view === 'page') await loadPageView();
  else if (state.view === 'words') await loadWordsView();
  else if (state.view === 'roots') await loadRootsView();
  else if (state.view === 'stats') await loadStatsView();
  else if (state.view === 'index') await loadIndexTopics();
  else if (state.view === 'related') await loadRelatedGraph();
  else if (state.view === 'hadith') await loadHadithView();
  else if (state.view === 'thesaurus') await loadThesaurusView();
  else if (state.view === 'oaths') await loadOathsView();
  else if (state.view === 'saved') renderSavedView();
  else if (state.view === 'memorize') await loadMemorizeView();
}

// --- Memorize tab: hide words on a mushaf page ----------------------------

const MEMORIZE_RATIO = { some: 0.25, most: 0.75, all: 1.01 };

// Small seeded PRNG so "Some" ⊂ "Most" ⊂ "All" for one seed.
function seededRandoms(seed, n) {
  let a = seed >>> 0;
  const out = [];
  for (let i = 0; i < n; i += 1) {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    out.push(((t ^ (t >>> 14)) >>> 0) / 4294967296);
  }
  return out;
}

async function loadMemorizeView() {
  showError('');
  await ensurePageMeta();
  const countEl = $('#mem-page-count');
  if (countEl) countEl.textContent = String(state.page.pageCount);
  const input = $('#mem-page-input');
  if (input) input.max = String(state.page.pageCount);
  setPageNumber(state.page.number, false);
  const res = await fetch(`/api/pages/${state.page.number}/words`);
  if (!res.ok) {
    showError((await res.json()).detail || 'Failed to load page');
    return;
  }
  state.memorize.data = await res.json();
  state.memorize.revealed = new Set();
  state.memorize.active = null;
  setMemorizeSeed(state.page.number * 7919 + 1);
}

function memorizeWordKey(surah, ayah, position) {
  return `${surah}:${ayah}:${position}`;
}

function renderMemorize() {
  const data = state.memorize.data;
  const mushaf = $('#mem-mushaf');
  if (!data || !mushaf) return;
  const ratio = MEMORIZE_RATIO[state.memorize.level];
  const total = data.ayahs.reduce((n, a) => n + a.words.length, 0);
  const rand = seededRandoms(state.memorize.seed, total);
  // Words come in reading order, the same order as data.ayahs, so a seed hides
  // the same words as before the line layout.
  let idx = 0;
  let hidden = 0;
  let blank = 0;
  renderMushafLines(mushaf, data.page, data.lines, (w) => {
    const key = memorizeWordKey(w.surah, w.ayah, w.position);
    const pick = rand[idx] < ratio;
    idx += 1;
    if (pick) hidden += 1;
    const isHidden = pick && !state.memorize.revealed.has(key);
    const el = document.createElement(isHidden ? 'button' : 'span');
    el.className = 'mem-word';
    el.dataset.key = key;
    if (w.id) el.title = w.id;
    if (isHidden) {
      blank += 1;
      el.type = 'button';
      el.classList.add('mem-blank');
      el.style.minWidth = `${Math.max(2.2, Math.min(7, (w.ar || "").replace(/[^\u0621-\u064A]/g, "").length * 0.8))}em`;
      el.setAttribute('aria-label', 'Hidden word');
      if (state.memorize.active === key) el.classList.add('active');
      el.addEventListener('click', () => onMemorizeBlankClick(key));
    } else {
      el.textContent = w.ar;
      if (pick) el.classList.add('mem-revealed');
    }
    return el;
  });
  const juz = (data.juz || []).join(', ');
  const meta = $('#mem-meta');
  if (meta) {
    meta.textContent = `Page ${data.page} · Juz ${juz || '—'} · ${blank} of ${hidden} hidden word(s) still blank`;
  }
  document.querySelectorAll('.mem-level').forEach((b) => {
    b.classList.toggle('active', b.dataset.level === state.memorize.level);
  });
}

function onMemorizeBlankClick(key) {
  const warning = $('#mem-warning');
  if (state.memorize.active === key) {
    state.memorize.revealed.add(key);
    state.memorize.active = null;
    if (warning) warning.textContent = '';
  } else {
    state.memorize.active = key;
    if (warning) warning.textContent = 'Try to recall it first. Click the same blank again to reveal.';
  }
  renderMemorize();
}

function setMemorizeSeed(seed) {
  state.memorize.seed = seed;
  state.memorize.revealed = new Set();
  state.memorize.active = null;
  const input = $('#mem-seed');
  if (input) input.value = String(seed);
  const warning = $('#mem-warning');
  if (warning) warning.textContent = '';
  renderMemorize();
}

function setMemorizeLevel(level) {
  state.memorize.level = level;
  state.memorize.revealed = new Set();
  state.memorize.active = null;
  const warning = $('#mem-warning');
  if (warning) warning.textContent = '';
  renderMemorize();
}

function navMemorizePage(delta) {
  setPageNumber(state.page.number + delta);
  loadMemorizeView();
}

function initMemorizeEvents() {
  $('#mem-prev').addEventListener('click', () => navMemorizePage(-1));
  $('#mem-next').addEventListener('click', () => navMemorizePage(1));
  const go = () => {
    const p = parseInt($('#mem-page-input').value, 10);
    if (!Number.isNaN(p)) {
      setPageNumber(p);
      loadMemorizeView();
    }
  };
  $('#mem-go').addEventListener('click', go);
  $('#mem-page-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') go();
  });
  document.querySelectorAll('.mem-level').forEach((b) => {
    b.addEventListener('click', () => setMemorizeLevel(b.dataset.level));
  });
  $('#mem-shuffle').addEventListener('click', () => {
    setMemorizeSeed(Math.floor(Math.random() * 2147483647) + 1);
  });
  const applySeed = () => {
    const n = parseInt($('#mem-seed').value, 10);
    if (!Number.isNaN(n) && n >= 1) setMemorizeSeed(n);
  };
  $('#mem-seed').addEventListener('change', applySeed);
  $('#mem-seed').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') applySeed();
  });
  $('#mem-reveal-all').addEventListener('click', () => {
    const data = state.memorize.data;
    if (!data) return;
    data.ayahs.forEach((row) => row.words.forEach((w) => {
      state.memorize.revealed.add(memorizeWordKey(row.surah, row.ayah, w.position));
    }));
    renderMemorize();
  });
  $('#mem-hide-all').addEventListener('click', () => {
    state.memorize.revealed = new Set();
    state.memorize.active = null;
    renderMemorize();
  });
}

// --- Bookmarks + personal notes (browser localStorage only) ---------------

const SAVED_KEY = 'quran-study:saved:v1';
const SAVED_REF_RE = /^(\d{1,3}):(\d{1,3})$/;

function readSaved() {
  try {
    const parsed = JSON.parse(localStorage.getItem(SAVED_KEY) || '{}');
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

function writeSaved(map) {
  try {
    localStorage.setItem(SAVED_KEY, JSON.stringify(map));
    return true;
  } catch {
    showError('Could not save: browser storage is unavailable');
    return false;
  }
}

function currentRefKey() {
  return `${state.surah}:${state.ayah}`;
}

// Merge a change into one entry; drop the entry once it has neither bookmark nor note.
function updateSaved(key, patch) {
  const map = readSaved();
  const next = { bookmarked: false, note: '', ...map[key], ...patch, updated: new Date().toISOString() };
  if (!next.bookmarked && !next.note.trim()) delete map[key];
  else map[key] = next;
  return writeSaved(map);
}

function renderAyahSaved() {
  const entry = readSaved()[currentRefKey()];
  const bookmarked = Boolean(entry?.bookmarked);
  const btn = $('#btn-bookmark');
  btn.textContent = bookmarked ? '★ Saved' : '☆ Save';
  btn.setAttribute('aria-pressed', String(bookmarked));
  btn.classList.toggle('active', bookmarked);
  $('#ayah-note').value = entry?.note || '';
  $('#ayah-note-status').textContent = '';
}

function toggleBookmark() {
  const key = currentRefKey();
  const bookmarked = !readSaved()[key]?.bookmarked;
  if (updateSaved(key, { bookmarked })) renderAyahSaved();
}

function onNoteInput() {
  if (updateSaved(currentRefKey(), { note: $('#ayah-note').value })) {
    $('#ayah-note-status').textContent = '· saved';
    // The entry may have just been created or removed, so refresh the bookmark button.
    const bookmarked = Boolean(readSaved()[currentRefKey()]?.bookmarked);
    $('#btn-bookmark').textContent = bookmarked ? '★ Saved' : '☆ Save';
  }
}

function renderSavedView() {
  const map = readSaved();
  const keys = Object.keys(map).sort((a, b) => (map[b].updated || '').localeCompare(map[a].updated || ''));
  const list = $('#saved-list');
  list.replaceChildren();
  $('#saved-summary').textContent = keys.length ? `${keys.length} saved` : 'Nothing saved yet';
  keys.forEach((key) => {
    const [surah, ayah] = key.split(':').map(Number);
    const entry = map[key];
    const name = state.surahs.find((s) => s.number === surah)?.name || '';

    const li = document.createElement('li');
    li.className = 'saved-item';

    const open = document.createElement('button');
    open.type = 'button';
    open.className = 'saved-open';
    const head = document.createElement('span');
    head.className = 'saved-ref';
    head.textContent = `${entry.bookmarked ? '★ ' : ''}${key} ${name}`.trim();
    open.appendChild(head);
    if (entry.note) {
      const note = document.createElement('span');
      note.className = 'saved-note';
      note.textContent = truncateText(entry.note, 200);
      open.appendChild(note);
    }
    open.addEventListener('click', () => goToAyah(surah, ayah));

    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'link-btn';
    remove.textContent = 'Remove';
    remove.title = entry.note ? 'Delete bookmark and note' : 'Delete bookmark';
    remove.addEventListener('click', () => {
      if (entry.note && !confirm(`Delete bookmark and note for ${key}?`)) return;
      const current = readSaved();
      delete current[key];
      if (writeSaved(current)) renderSavedView();
    });

    li.append(open, remove);
    list.appendChild(li);
  });
}

function exportSaved() {
  const payload = { version: 1, exported_at: new Date().toISOString(), items: readSaved() };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `quran-study-saved-${payload.exported_at.slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
}

async function importSaved(file) {
  showError('');
  try {
    const parsed = JSON.parse(await file.text());
    const items = parsed && typeof parsed === 'object' && parsed.items ? parsed.items : parsed;
    if (!items || typeof items !== 'object' || Array.isArray(items)) throw new Error('bad shape');
    const map = readSaved();
    let merged = 0;
    Object.entries(items).forEach(([key, raw]) => {
      const m = SAVED_REF_RE.exec(key);
      if (!m || Number(m[1]) < 1 || Number(m[1]) > 114 || Number(m[2]) < 1) return;
      if (!raw || typeof raw !== 'object') return;
      const entry = {
        bookmarked: Boolean(raw.bookmarked),
        note: typeof raw.note === 'string' ? raw.note : '',
        updated: typeof raw.updated === 'string' ? raw.updated : '',
      };
      if (!entry.bookmarked && !entry.note.trim()) return;
      // On conflict the more recently updated entry wins.
      if (map[key] && (map[key].updated || '') >= entry.updated) return;
      map[key] = entry;
      merged += 1;
    });
    if (writeSaved(map)) {
      renderSavedView();
      $('#saved-summary').textContent += ` · imported ${merged}`;
    }
  } catch {
    showError('Import failed: not a valid saved-items JSON file');
  }
}

function goToRef() {
  try {
    const { surah, ayah, end } = parseRef($('#ref-input').value);
    setRef(surah, ayah, true, end);
    loadCurrentView();
  } catch (e) {
    showError(e.message);
  }
}

function randomAyahRef() {
  const surahs = state.surahs;
  if (!surahs.length) return null;
  const total = surahs.reduce((sum, s) => sum + s.ayah_count, 0);
  if (!total) return null;
  let pick = Math.floor(Math.random() * total);
  for (const s of surahs) {
    if (pick < s.ayah_count) {
      return { surah: s.number, ayah: pick + 1 };
    }
    pick -= s.ayah_count;
  }
  return null;
}

function goRandomAyah() {
  showError('');
  const ref = randomAyahRef();
  if (!ref) return;
  setRef(ref.surah, ref.ayah);
  setView('ayah');
}

async function exportCurrentAyah() {
  showError('');
  const exportBtn = $('#btn-export-ayah');
  try {
    const [ayahRes, wbwRes, studyRes] = await Promise.all([
      fetch(`/api/ayah/${state.surah}/${state.ayah}`),
      fetch(`/api/wbw/${state.surah}/${state.ayah}`),
      fetch(`/api/ayah/${state.surah}/${state.ayah}/study`),
    ]);
    if (!ayahRes.ok) {
      showError('Failed to export ayah');
      return;
    }
    const ayah = await ayahRes.json();
    const wbw = wbwRes.ok ? await wbwRes.json() : null;
    const study = studyRes.ok ? await studyRes.json() : {};
    const payload = {
      ref: ayah.ref,
      surah_name: ayah.surah_name,
      arabic: ayah.text,
      id: ayah.id,
      en: ayah.en,
      translit_my: ayah.translit_my,
      index_tags: ayah.index_tags,
      words: wbw?.words || [],
      ...study,
      corpus_url:
        `https://corpus.quran.com/wordbyword.jsp?chapter=${state.surah}&verse=${state.ayah}`,
      exported_at: new Date().toISOString(),
    };
    const text = JSON.stringify(payload, null, 2);
    await navigator.clipboard.writeText(text);
    if (exportBtn) {
      const prev = exportBtn.textContent;
      exportBtn.textContent = 'Copied!';
      setTimeout(() => {
        exportBtn.textContent = prev;
      }, 1500);
    }
  } catch {
    showError('Clipboard export failed');
  }
}

function navAyah(delta) {
  let { surah, ayah } = state;
  // From a range, "next" continues after its last ayah and "prev" before its first.
  if (state.ayahEnd > state.ayah && delta > 0) ayah = state.ayahEnd;
  ayah += delta;
  if (ayah > state.ayahCount) {
    surah += 1;
    ayah = 1;
  } else if (ayah < 1) {
    surah -= 1;
    if (surah < 1) return;
    const meta = state.surahs.find((s) => s.number === surah);
    ayah = meta ? meta.ayah_count : 1;
  }
  if (surah > 114) return;
  setRef(surah, ayah);
  loadCurrentView();
}

function initFromUrl() {
  const params = new URLSearchParams(location.search);
  const s = parseInt(params.get('s') || '1', 10);
  const a = parseInt(params.get('a') || '1', 10);
  if (!Number.isNaN(s) && !Number.isNaN(a)) {
    state.surah = s;
    state.ayah = a;
    const ae = parseInt(params.get('ae') || '0', 10);
    state.ayahEnd = !Number.isNaN(ae) && ae > a ? ae : 0;
    const refInput = $('#ref-input');
    if (refInput) refInput.value = refLabel(s, a, state.ayahEnd);
  }

  state.view = params.get('view') || 'ayah';

  state.words.field = 'id';
  state.words.key = '';
  if (state.view === 'words') {
    state.words.field = params.get('field') || 'id';
    state.words.key = params.get('word') || '';
  }

  if (state.view === 'page' || state.view === 'memorize') {
    const p = parseInt(params.get('page') || '1', 10);
    if (!Number.isNaN(p)) state.page.number = p;
  }

  state.roots.key = '';
  state.roots.lemmaKey = '';
  state.roots.meaningKey = '';
  state.roots.lemmaFilter = '';
  state.roots.glossGroup = '';
  state.roots.browseMode = 'root';
  state.roots.letter = '';
  if (state.view === 'roots') {
    const meaning = params.get('meaning') || '';
    const root = params.get('root') || '';
    const lemma = params.get('lemma') || '';
    state.roots.glossGroup = params.get('gloss_group') || '';
    if (meaning) {
      state.roots.meaningKey = meaning;
      state.roots.letter = meaning[0]?.toLowerCase() || '';
      state.roots.browseMode = 'meaning';
    } else if (root) {
      state.roots.key = root;
      state.roots.lemmaFilter = lemma;
      state.roots.letter = root[0] || '';
      state.roots.browseMode = 'root';
    } else if (lemma) {
      state.roots.lemmaKey = lemma;
      state.roots.letter = lemma[0] || '';
      state.roots.browseMode = 'lemma';
    }
  }

  state.thesaurus.word = state.view === 'thesaurus' ? params.get('w') || '' : '';
  state.thesaurus.query = state.view === 'thesaurus' ? params.get('q') || '' : '';

  const by = params.get('by');
  state.oaths.by = OATH_GROUPS[by] ? by : 'object';

  if (state.view === 'hadith') {
    const book = (params.get('book') || 'bukhari').toLowerCase();
    const n = parseInt(params.get('n') || '1', 10);
    state.hadith.book = book;
    if (!Number.isNaN(n)) state.hadith.number = n;
    const refInput = $('#hadith-ref-input');
    if (refInput) refInput.value = `${state.hadith.book}:${state.hadith.number}`;
  }
}

document.addEventListener('DOMContentLoaded', async () => {
  initFromUrl();
  await loadMeta();
  setRef(state.surah, state.ayah, false, state.ayahEnd);
  setView(state.view, false);
  syncUrl({ replace: true, immediate: true });

  window.addEventListener('popstate', () => restoreFromUrl());

  $('#btn-go').addEventListener('click', goToRef);
  $('#btn-random').addEventListener('click', goRandomAyah);
  $('#btn-export-ayah').addEventListener('click', exportCurrentAyah);
  $('#btn-bookmark').addEventListener('click', toggleBookmark);
  $('#ayah-note').addEventListener('input', onNoteInput);
  $('#oaths-body').addEventListener('click', onStudyClick);
  $('#view-thesaurus').addEventListener('click', onThesaurusClick);
  $('#thes-form').addEventListener('submit', (e) => {
    e.preventDefault();
    state.thesaurus.word = '';
    state.thesaurus.query = $('#thes-input').value.trim();
    setView('thesaurus');
  });
  $('#oaths-by').addEventListener('click', (e) => {
    const btn = e.target.closest('[data-by]');
    if (!btn) return;
    state.oaths.by = btn.dataset.by;
    syncUrl();
    renderOathsView();
  });
  $('#saved-export').addEventListener('click', exportSaved);
  $('#saved-import').addEventListener('click', () => $('#saved-import-file').click());
  $('#saved-import-file').addEventListener('change', (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (file) importSaved(file);
  });
  $('#ref-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') goToRef();
  });
  $('#btn-prev').addEventListener('click', () => navAyah(-1));
  $('#btn-next').addEventListener('click', () => navAyah(1));

  initMemorizeEvents();
  $('#page-prev').addEventListener('click', () => navPage(-1));
  $('#page-next').addEventListener('click', () => navPage(1));
  $('#page-go').addEventListener('click', () => {
    const p = parseInt($('#page-input').value, 10);
    if (!Number.isNaN(p)) {
      setPageNumber(p);
      loadPageView();
    }
  });
  $('#page-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      const p = parseInt($('#page-input').value, 10);
      if (!Number.isNaN(p)) {
        setPageNumber(p);
        loadPageView();
      }
    }
  });
  $('#page-search-form').addEventListener('submit', (e) => {
    e.preventDefault();
    runPageSearch($('#page-search-input').value);
  });

  document.querySelectorAll('.tab').forEach((tab) => {
    tab.addEventListener('click', () => setView(tab.dataset.view));
  });

  $('#sidebar-filter').addEventListener('input', (e) => {
    if (state.view === 'index') {
      renderIndexSidebar();
    } else if (state.view === 'words') {
      loadWordsSidebar();
    } else if (state.view === 'hadith') {
      renderHadithSidebar(e.target.value);
    } else {
      renderSurahList(e.target.value);
    }
  });

  $('#hadith-go').addEventListener('click', goToHadithRef);
  $('#hadith-random').addEventListener('click', goRandomHadith);
  $('#hadith-ref-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') goToHadithRef();
  });
  $('#hadith-prev').addEventListener('click', () => navHadith(-1));
  $('#hadith-next').addEventListener('click', () => navHadith(1));
  $('#hadith-search-form').addEventListener('submit', (e) => {
    e.preventDefault();
    runHadithSearch($('#hadith-search-input').value);
  });

  $('#search-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const q = $('#search-input').value.trim();
    if (q) runSearch(q);
  });

  $('#index-source').addEventListener('change', (e) => {
    state.index.source = e.target.value;
    state.index.topicsCache = null;
    state.index.screen = 'topics';
    state.index.topic = '';
    state.index.subTopic = '';
    updateIndexPanels();
    if (state.view === 'index') {
      ensureIndexTopics().then(() => {
        renderIndexSidebar();
        $('#index-hint').classList.remove('hidden');
        $('#index-panel-subtopics').classList.add('hidden');
        $('#index-panel-ayahs').classList.add('hidden');
      });
    }
  });

  $('#index-exact').addEventListener('change', () => {
    if (state.view === 'index') renderIndexSidebar();
  });

  $('#btn-ayah-graph').addEventListener('click', () => openRelatedView(state.surah, state.ayah));
  $('#ayah-wbw-panel').addEventListener('toggle', () => {
    if ($('#ayah-wbw-panel').open) ensureWbwLoaded();
  });
  $('#ayah-treebank-panel').addEventListener('toggle', () => {
    if ($('#ayah-treebank-panel').open) ensureTreebankLoaded();
  });
  $('#related-limit').addEventListener('change', () => {
    if (state.view === 'related') loadRelatedGraph();
  });

  $('#words-field').addEventListener('change', () => {
    state.words.field = $('#words-field').value;
    state.words.key = '';
    state.words.detail = null;
    $('#words-hint').classList.remove('hidden');
    $('#words-detail').classList.add('hidden');
    if (state.view === 'words') loadWordsSidebar();
  });

  $('#words-content-only').addEventListener('change', () => {
    if (state.view === 'words') loadWordsSidebar();
  });

  $('#words-load-more').addEventListener('click', async () => {
    state.words.offset = state.words.detail?.occurrences.length || 0;
    await loadWordDetail(false);
  });

  $('#roots-load-more').addEventListener('click', async () => {
    state.roots.offset = state.roots.detail?.occurrences.length || 0;
    if (state.roots.lemmaKey) await loadLemmaDetail(false);
    else await loadRootDetail(false);
  });

  $('#roots-go').addEventListener('click', goSelectedRoot);
  $('#roots-select').addEventListener('change', () => {
    const key = $('#roots-select').value;
    if (key) openRootsView(key);
  });
  $('#roots-lemma-select').addEventListener('change', () => {
    const key = $('#roots-lemma-select').value;
    if (key) openLemmaView(key);
  });
  $('#roots-meaning-select').addEventListener('change', () => {
    const key = $('#roots-meaning-select').value;
    if (key) selectMeaningItem({ key, label: key });
  });
  document.querySelectorAll('.roots-browse-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const mode = btn.dataset.browse;
      if (mode === state.roots.browseMode) return;
      setRootsBrowseMode(mode);
      if (mode === 'meaning') {
        await ensureMeaningLetters();
      } else {
        await ensureRootsLetters();
      }
      renderRootsLetterBar();
      if (state.roots.letter) {
        if (mode === 'meaning') await populateMeaningSelect(state.roots.letter);
        else if (mode === 'lemma') await populateLemmaSelect(state.roots.letter);
        else await populateRootsSelect(state.roots.letter);
      }
      syncUrl();
    });
  });
  $('#roots-search-form').addEventListener('submit', (e) => {
    e.preventDefault();
    runRootsSearch($('#roots-search-input').value);
  });

  $('#stats-top-field').addEventListener('change', () => {
    if (state.stats.data) renderStatsTopWords(state.stats.data);
  });
});
