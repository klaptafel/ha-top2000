// Top 2000 card: shows the previous/current/next songs from the `top2000`
// integration's one sensor, styled to match HA's own tile card. CSS/editor
// conventions below are deliberately copied from
// klaptafel/ha-package-tracker-card's package-tracker-card.js (same
// workspace, already battle-tested against HA's real hui-tile-card
// tokens), not reinvented here.

const CARD_VERSION = '0.1.0';

const CARD_CSS = `
  ha-card { overflow: hidden; }
  /* Same negative-margin trick as package-tracker-card.js: ha-card has a
     real 1px border by default (box-sizing: border-box), so without this
     rows sit a visible ~1px further in than a real tile row does. */
  ha-card > .list { margin-left: calc(-1 * var(--ha-card-border-width, 1px)); margin-right: calc(-1 * var(--ha-card-border-width, 1px)); }
  .split-wrapper { display: flex; flex-direction: column; gap: 8px; }
  .row { display: flex; align-items: center; padding: 10px; gap: 10px; }
  /* The red block around the current song, the same as in the Top 2000 app.
     Fixed colors: the text on it is always white, whatever the theme. */
  :host { --top2000-red: #CF1322; }
  :host(.dark) { --top2000-red: #A5121F; }
  .row.current { background: var(--top2000-red); margin: 4px; padding: 10px 6px; border-radius: max(0px, calc(var(--ha-card-border-radius, 12px) - 4px)); }
  ha-card.current { background: var(--top2000-red); border-color: var(--top2000-red); }
  ha-card.current > .row { margin: 0; padding: 10px; border-radius: 0; }
  /* Hero variant for the current song: cover art large and on top, text
     centered below it, instead of the compact side-by-side row. */
  .row.vertical, ha-card.current > .row.vertical { flex-direction: column; align-items: center; text-align: center; padding: 16px; gap: 10px; }
  .row.vertical .cover-wrap, .row.vertical .position-wrap { width: 120px; height: 120px; border-radius: 12px; }
  .row.vertical .position-num { font-size: var(--ha-font-size-xl, 28px); }
  .row.vertical .content { text-align: center; width: 100%; }
  .row.vertical .title, .row.vertical .subtitle { white-space: normal; overflow: visible; text-overflow: clip; }
  .row.vertical .title { font-size: var(--ha-font-size-l, 18px); }
  /* 36px + 24px glyph match ha-tile-icon's --tile-icon-size/--mdc-icon-size exactly. */
  .position-wrap { flex-shrink: 0; width: 36px; height: 36px; border-radius: 6px; display: flex; align-items: center; justify-content: center; position: relative; overflow: hidden; }
  .position-bg { position: absolute; inset: 0; border-radius: 6px; opacity: .15; background: var(--secondary-text-color); }
  .position-num { position: relative; font-size: var(--ha-font-size-xs, 10px); font-weight: var(--ha-font-weight-bold, 700); color: var(--primary-text-color); }
  .cover-wrap { flex-shrink: 0; width: 36px; height: 36px; border-radius: 6px; overflow: hidden; }
  .cover { width: 100%; height: 100%; object-fit: cover; }
  .pill-row { display: flex; align-items: center; gap: 6px; }
  .content { flex: 1; min-width: 0; }
  /* Matches ha-tile-info's primary and secondary text tokens. */
  .title { font-size: var(--ha-font-size-m, 14px); font-weight: var(--ha-font-weight-medium, 500); color: var(--primary-text-color); line-height: var(--ha-line-height-condensed, 1.2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .subtitle { font-size: var(--ha-font-size-s, 12px); font-weight: var(--ha-font-weight-normal, 400); color: var(--secondary-text-color); line-height: var(--ha-line-height-condensed, 1.2); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .trend { flex-shrink: 0; display: inline-flex; align-items: center; gap: 2px; padding: 2px 8px; border-radius: 999px; font-size: var(--ha-font-size-xs, 11px); font-weight: var(--ha-font-weight-bold, 700); }
  .trend.up { background: rgba(var(--rgb-success-color, 67, 160, 71), 0.15); color: var(--success-color, #43A047); }
  .trend.down { background: rgba(var(--rgb-error-color, 219, 68, 55), 0.15); color: var(--error-color, #db4437); }
  .trend.same { background: rgba(var(--rgb-secondary-text-color, 114, 114, 114), 0.15); color: var(--secondary-text-color); }
  .trend.new { background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.15); color: var(--primary-color); }
  .trend.position { background: rgba(var(--rgb-primary-text-color, 0, 0, 0), 0.1); color: var(--primary-text-color); }
  /* On the red: white text, and white pills with colors that suit white. */
  .row.current .title, .row.current .subtitle, .row.current .position-num { color: #fff; }
  .row.current .position-bg { background: #fff; opacity: .2; }
  .row.current .trend { background: #fff; }
  .row.current .trend.up { color: #256B2A; }
  .row.current .trend.down { color: #97190E; }
  .row.current .trend.same { color: #5C5C5C; }
  .row.current .trend.new { color: #03617F; }
  .row.current .trend.position { color: #141414; }
  /* The first song of a new hour: the time in red above the position, like a calendar leaf. */
  .position-wrap.new-hour { flex-direction: column; }
  .hour { position: relative; width: 100%; height: 40%; display: flex; align-items: center; justify-content: center; background: var(--top2000-red); color: #fff; font-size: 9px; font-weight: var(--ha-font-weight-bold, 700); line-height: 1; }
  .new-hour .position-num { flex: 1; display: flex; align-items: center; line-height: 1; }
  .row.current .hour { background: #fff; color: var(--top2000-red); }
  .row.vertical .hour { font-size: var(--ha-font-size-l, 18px); }
  .dj { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; padding: 10px 10px 2px; font-size: var(--ha-font-size-s, 12px); line-height: var(--ha-line-height-condensed, 1.2); }
  .split-wrapper > .dj { padding: 4px 10px 0; }
  .dj-name { min-width: 0; font-weight: var(--ha-font-weight-medium, 500); color: var(--primary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .dj-time { flex-shrink: 0; color: var(--secondary-text-color); }
  .countdown { padding: 20px 16px; text-align: center; color: #fff; }
  .countdown-days { font-size: var(--ha-font-size-2xl, 24px); font-weight: 800; font-style: italic; line-height: var(--ha-line-height-condensed, 1.2); }
  .countdown-start { margin-top: 4px; font-size: var(--ha-font-size-s, 12px); }
  .empty { padding: 28px 16px; text-align: center; color: var(--secondary-text-color); font-size: var(--ha-font-size-s, 12px); }
`;

const EDITOR_CSS = `
  .section-label { font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--secondary-text-color); margin: 24px 0 0; }
  .section-label:first-child { margin-top: 0; }
  .settings-group { margin-top: 8px; }
  .srow { display: flex; align-items: center; justify-content: space-between; min-height: 48px; padding: 4px 2px; border-bottom: 1px solid var(--divider-color); gap: 8px; }
  .settings-group .srow:last-child { border-bottom: none; }
  .srow-text { flex: 1; min-width: 0; }
  .srow-label { font-size: 14px; color: var(--primary-text-color); display: block; }
  .srow-desc { font-size: 12px; color: var(--secondary-text-color); display: block; margin-top: 1px; }
  ha-switch { flex-shrink: 0; }
`;

function mk(tag, cls, text) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text !== undefined && text !== null) el.textContent = text;
  return el;
}

const TREND_CLASS = { stijger: 'up', daler: 'down', gelijk: 'same', nieuw: 'new', terug: 'new' };
const TREND_LABEL = { stijger: '▲', daler: '▼', gelijk: '=', nieuw: 'NIEUW', terug: 'TERUG' };

// The date in the Netherlands, wherever the dashboard is being viewed.
function amsterdamDate(now) {
  const parts = {};
  for (const { type, value } of new Intl.DateTimeFormat('en-US', { timeZone: 'Europe/Amsterdam', year: 'numeric', month: 'numeric', day: 'numeric' }).formatToParts(now)) parts[type] = Number(value);
  return parts;
}

// Nights until the next Top 2000. Zero while it should be on air.
function daysToGo(now = new Date()) {
  const { year, month, day } = amsterdamDate(now);
  if (month === 12 && day >= 25) return 0;
  return Math.round((Date.UTC(year, 11, 25) - Date.UTC(year, month - 1, day)) / 86400000);
}

function renderCountdown(days) {
  const card = mk('ha-card', 'current');
  const block = mk('div', 'countdown');
  block.appendChild(mk('div', 'countdown-days', days === 1 ? 'Nog 1 dag...' : `Nog ${days} dagen...`));
  block.appendChild(mk('div', 'countdown-start', 'De Top 2000 begint op 25 december'));
  card.appendChild(block);
  return card;
}

function amsterdamTime(iso) {
  return new Date(iso).toLocaleTimeString('nl-NL', { timeZone: 'Europe/Amsterdam', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
}

function renderDJ(block) {
  const line = mk('div', 'dj');
  line.appendChild(mk('span', 'dj-name', block.presenter));
  line.appendChild(mk('span', 'dj-time', `${amsterdamTime(block.start)} tot ${amsterdamTime(block.end)}`));
  return line;
}

function renderSongRow(song, { isCurrent, showYear, showTrend, showHour, currentLayout }) {
  const vertical = isCurrent && currentLayout === 'vertical';
  const row = mk('div', 'row' + (isCurrent ? ' current' : '') + (vertical ? ' vertical' : ''));

  if (isCurrent && song.cover_url) {
    const coverWrap = mk('div', 'cover-wrap');
    const cover = mk('img', 'cover');
    cover.src = song.cover_url;
    cover.alt = '';
    coverWrap.appendChild(cover);
    row.appendChild(coverWrap);
  } else {
    const posWrap = mk('div', 'position-wrap');
    const posBg = mk('div', 'position-bg');
    posWrap.appendChild(posBg);
    if (showHour && song.new_hour != null) {
      posWrap.classList.add('new-hour');
      posWrap.appendChild(mk('div', 'hour', `${String(song.new_hour).padStart(2, '0')}:00`));
    }
    posWrap.appendChild(mk('div', 'position-num', String(song.position)));
    row.appendChild(posWrap);
  }

  const content = mk('div', 'content');
  content.appendChild(mk('div', 'title', song.title || '-'));
  const subtitleParts = [song.artist || ''];
  if (showYear && song.year) subtitleParts.push(String(song.year));
  content.appendChild(mk('div', 'subtitle', subtitleParts.filter(Boolean).join(' · ')));
  row.appendChild(content);

  // song.trend is absent only when top2k.nl's song detail couldn't be
  // resolved (unknown song_id or a failed API call), not by design for
  // any particular row anymore, every song now carries full ranking
  // history.
  let chip = null;
  if (showTrend && song.trend) {
    const cls = TREND_CLASS[song.trend] || 'same';
    chip = mk('div', 'trend ' + cls);
    if (song.trend === 'nieuw' || song.trend === 'terug') {
      chip.textContent = TREND_LABEL[song.trend];
    } else if (song.trend_delta) {
      chip.textContent = TREND_LABEL[song.trend] + ' ' + Math.abs(song.trend_delta);
    } else {
      chip.textContent = TREND_LABEL[song.trend] || '';
    }
  }

  if (vertical) {
    // The cover art replaces the position square in this layout, so the
    // position number moves next to the trend pill instead of disappearing.
    const pillRow = mk('div', 'pill-row');
    pillRow.appendChild(mk('div', 'trend position', String(song.position)));
    if (chip) pillRow.appendChild(chip);
    row.appendChild(pillRow);
  } else if (chip) {
    row.appendChild(chip);
  }

  return row;
}

function mergeWithDefaults(config) {
  // Spread the original config first so `type` (and anything else Lovelace
  // itself attaches, like grid_options) survives a round trip through the
  // editor instead of being dropped from every config-changed event.
  return {
    ...config,
    entity: config?.entity,
    previous_count: config?.previous_count ?? 1,
    next_count: config?.next_count ?? 5,
    show_year: config?.show_year !== false,
    show_trend: config?.show_trend !== false,
    show_hour: config?.show_hour !== false,
    show_dj: config?.show_dj !== false,
    reverse_order: config?.reverse_order === true,
    layout: config?.layout === 'split' ? 'split' : 'single',
    current_layout: config?.current_layout === 'vertical' ? 'vertical' : 'horizontal',
  };
}

class Top2000Card extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    const style = document.createElement('style');
    style.textContent = CARD_CSS;
    this._root = document.createElement('div');
    this.shadowRoot.append(style, this._root);
    this._lastStateJson = null;
  }

  setConfig(config) {
    if (!config) throw new Error('Invalid configuration');
    this._config = mergeWithDefaults(config);
    this._lastStateJson = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this.classList.toggle('dark', hass.themes?.darkMode === true);
    const entityId = this._config?.entity || this._autoDetectEntity(hass);
    const state = entityId ? hass.states[entityId] : undefined;
    // With the day count, so the countdown also moves on while nothing else changes.
    const json = JSON.stringify([state?.state, state?.attributes, daysToGo()]);
    if (json === this._lastStateJson) return;
    this._lastStateJson = json;
    this._state = state;
    this._render();
  }

  _autoDetectEntity(hass) {
    if (!hass?.entities) return undefined;
    const match = Object.values(hass.entities).find((e) => e.platform === 'top2000');
    return match?.entity_id;
  }

  _render() {
    this._root.innerHTML = '';

    if (!this._hass) return;

    const state = this._state;
    if (!state || state.state === 'unavailable' || state.state === 'unknown') {
      const days = daysToGo();
      if (days > 0) {
        this._root.appendChild(renderCountdown(days));
        return;
      }
      const card = document.createElement('ha-card');
      card.appendChild(mk('div', 'empty', state ? 'De Top 2000 is nu even niet beschikbaar' : 'Geen Top 2000-sensor gevonden'));
      this._root.appendChild(card);
      return;
    }

    const attrs = state.attributes;
    const { previous_count, next_count, show_year, show_trend, show_hour, show_dj, reverse_order, layout, current_layout } = this._config;
    const rowOpts = { showYear: show_year, showTrend: show_trend, showHour: show_hour };

    const nextSlice = (attrs.next_songs || []).slice(0, next_count).slice().reverse();
    const previousSlice = (attrs.previous_songs || []).slice(0, previous_count);

    // Built top-to-bottom in the default order (next above, current, previous
    // below); reverse_order just flips the whole thing, so the "furthest
    // away from now" song always ends up at the far end, whichever end that is.
    let rows = [
      ...nextSlice.map((song) => ({ song, opts: { ...rowOpts, isCurrent: false } })),
      {
        song: {
          position: Number(state.state),
          title: attrs.title,
          artist: attrs.artist,
          year: attrs.year,
          trend: attrs.trend,
          trend_delta: attrs.trend_delta,
          new_hour: attrs.new_hour,
          cover_url: attrs.entity_picture,
        },
        opts: { ...rowOpts, isCurrent: true, currentLayout: current_layout },
      },
      ...previousSlice.map((song) => ({ song, opts: { ...rowOpts, isCurrent: false } })),
    ];
    if (reverse_order) rows = rows.slice().reverse();

    // A line with the DJ above each block, whichever way the list runs.
    const djBlocks = show_dj ? attrs.dj_blocks || [] : [];
    let shownBlock;
    const djLine = (song) => {
      const block = djBlocks.find((b) => b.first >= song.position && song.position >= b.last);
      const isNew = block && block !== shownBlock;
      shownBlock = block;
      return isNew ? renderDJ(block) : null;
    };

    if (layout === 'split') {
      const wrapper = mk('div', 'split-wrapper');
      for (const { song, opts } of rows) {
        const dj = djLine(song);
        if (dj) wrapper.appendChild(dj);
        const rowCard = document.createElement('ha-card');
        if (opts.isCurrent) rowCard.className = 'current';
        rowCard.appendChild(renderSongRow(song, opts));
        wrapper.appendChild(rowCard);
      }
      this._root.appendChild(wrapper);
    } else {
      const card = document.createElement('ha-card');
      const list = mk('div', 'list');
      for (const { song, opts } of rows) {
        const dj = djLine(song);
        if (dj) list.appendChild(dj);
        list.appendChild(renderSongRow(song, opts));
      }
      card.appendChild(list);
      this._root.appendChild(card);
    }
  }

  getCardSize() {
    return 1 + (this._config?.previous_count ?? 1) + (this._config?.next_count ?? 5);
  }

  static getConfigElement() {
    return document.createElement('top2000-card-editor');
  }

  static getStubConfig() {
    return {};
  }
}

class Top2000CardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    const style = document.createElement('style');
    style.textContent = EDITOR_CSS;
    this._root = document.createElement('div');
    this.shadowRoot.append(style, this._root);
  }

  setConfig(config) {
    if (!this._built) {
      this._config = mergeWithDefaults(config);
      this._built = true;
      this._build();
      return;
    }
    // HA calls setConfig back with (a config matching) what we just
    // dispatched from _fire(). Rebuilding on that echo as well as on every
    // hass tick was destroying and recreating the entity ha-form mid-
    // interaction, which made its picker dropdown appear to do nothing.
    if (this._lastFiredConfig && JSON.stringify(config) === JSON.stringify(this._lastFiredConfig)) return;
    this._config = mergeWithDefaults(config);
    this._build();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._built) {
      this._build();
      return;
    }
    this._root.querySelectorAll('ha-form').forEach((f) => { f.hass = hass; });
  }

  _fire(config) {
    this._config = config;
    this._lastFiredConfig = config;
    this.dispatchEvent(new CustomEvent('config-changed', { detail: { config }, bubbles: true, composed: true }));
  }

  // Minimal single-field ha-form, same shape as package-tracker-card.js's own _mkForm.
  _mkForm(selector, value, onChange, { width = null } = {}) {
    const form = document.createElement('ha-form');
    form.schema = [{ name: 'v', selector }];
    form.data = { v: value };
    form.computeLabel = () => '';
    if (width) form.style.cssText = `flex-shrink:0;width:${width};`;
    if (this._hass) form.hass = this._hass;
    form.addEventListener('value-changed', (e) => {
      const val = e.detail.value?.v;
      if (val !== undefined) onChange(val);
    });
    return form;
  }

  _mkFormRow(label, selector, value, onChange, { description = null, width = '110px' } = {}) {
    const row = mk('div', 'srow');
    const tw = mk('div', 'srow-text');
    tw.appendChild(mk('span', 'srow-label', label));
    if (description) tw.appendChild(mk('span', 'srow-desc', description));
    row.append(tw, this._mkForm(selector, value, onChange, { width }));
    return row;
  }

  _mkNumberRow(label, value, min, max, description, onChange) {
    return this._mkFormRow(
      label,
      { number: { min, max, step: 1, mode: 'box' } },
      value,
      onChange,
      { description }
    );
  }

  _mkToggleRow(label, checked, description, onChange) {
    const row = mk('div', 'srow');
    const tw = mk('div', 'srow-text');
    tw.appendChild(mk('span', 'srow-label', label));
    if (description) tw.appendChild(mk('span', 'srow-desc', description));
    const sw = document.createElement('ha-switch');
    sw.checked = checked;
    sw.addEventListener('change', () => onChange(sw.checked));
    row.append(tw, sw);
    return row;
  }

  _build() {
    if (!this._config) return;
    this._root.innerHTML = '';
    const c = this._config;

    this._root.appendChild(mk('div', 'section-label', 'Entity'));
    const entityGroup = mk('div', 'settings-group');
    entityGroup.appendChild(
      this._mkFormRow(
        'Entity',
        { entity: { domain: 'sensor' } },
        c.entity,
        (val) => this._fire({ ...c, entity: val }),
        { width: '260px' }
      )
    );
    this._root.appendChild(entityGroup);

    this._root.appendChild(mk('div', 'section-label', 'Rijen'));
    const rowsGroup = mk('div', 'settings-group');
    rowsGroup.appendChild(
      this._mkNumberRow('Vorige nummers', c.previous_count, 0, 20, null, (val) =>
        this._fire({ ...c, previous_count: val !== '' ? Number(val) : 1 })
      )
    );
    rowsGroup.appendChild(
      this._mkNumberRow('Volgende nummers', c.next_count, 0, 20, null, (val) =>
        this._fire({ ...c, next_count: val !== '' ? Number(val) : 5 })
      )
    );
    rowsGroup.appendChild(
      this._mkToggleRow('Volgorde omdraaien', c.reverse_order === true, 'Vorige nummers onderaan, volgende bovenaan', (val) =>
        this._fire({ ...c, reverse_order: val })
      )
    );
    this._root.appendChild(rowsGroup);

    this._root.appendChild(mk('div', 'section-label', 'Weergave'));
    const layoutGroup = mk('div', 'settings-group');
    layoutGroup.appendChild(
      this._mkFormRow(
        'Kaarten',
        { select: { mode: 'dropdown', options: [
          { value: 'single', label: 'Eén kaart' },
          { value: 'split', label: 'Losse kaarten' },
        ] } },
        c.layout,
        (val) => this._fire({ ...c, layout: val }),
        { width: '160px' }
      )
    );
    layoutGroup.appendChild(
      this._mkFormRow(
        'Huidig nummer',
        { select: { mode: 'dropdown', options: [
          { value: 'horizontal', label: 'Compact' },
          { value: 'vertical', label: 'Uitgelicht' },
        ] } },
        c.current_layout,
        (val) => this._fire({ ...c, current_layout: val }),
        { description: 'Grote cover boven titel en artiest', width: '160px' }
      )
    );
    this._root.appendChild(layoutGroup);

    this._root.appendChild(mk('div', 'section-label', 'Informatie'));
    const showGroup = mk('div', 'settings-group');
    showGroup.appendChild(
      this._mkToggleRow('Jaar tonen', c.show_year !== false, null, (val) => this._fire({ ...c, show_year: val }))
    );
    showGroup.appendChild(
      this._mkToggleRow('Stijger/daler tonen', c.show_trend !== false, null, (val) =>
        this._fire({ ...c, show_trend: val })
      )
    );
    showGroup.appendChild(
      this._mkToggleRow('Uurlabels tonen', c.show_hour !== false, 'Bij het eerste nummer van een nieuw uur', (val) =>
        this._fire({ ...c, show_hour: val })
      )
    );
    showGroup.appendChild(
      this._mkToggleRow('Dj tonen', c.show_dj !== false, null, (val) => this._fire({ ...c, show_dj: val }))
    );
    this._root.appendChild(showGroup);
  }
}

if (!customElements.get('top2000-card')) {
  customElements.define('top2000-card', Top2000Card);
}
if (!customElements.get('top2000-card-editor')) {
  customElements.define('top2000-card-editor', Top2000CardEditor);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === 'top2000-card')) {
  window.customCards.push({
    type: 'top2000-card',
    name: 'Top 2000 Card',
    description: 'Shows the previous, current and next NPO Radio 2 Top 2000 songs.',
    preview: true,
    documentationURL: 'https://github.com/klaptafel/ha-top2000',
    version: CARD_VERSION,
  });
}
