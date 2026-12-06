/* Zircon 3.0.0: retain native interactive cards, dock their wrappers, and draw live leaders.
 * No model geometry, Home Assistant data, or React-owned nodes are moved/replaced. */
(() => {
  const ROOMS = ['Master bedroom', 'Second bedroom', 'Living room', 'Kitchen', 'Bathroom', 'Garage', 'Office', 'Laundry'];
  const ORDER = {
    left: ['home', 'master-bedroom', 'living-room', 'garage'],
    right: ['bathroom', 'second-bedroom', 'laundry', 'office', 'kitchen']
  };
  const records = new Map();
  const svgNS = 'http://www.w3.org/2000/svg';
  const layer = document.createElement('div');
  layer.className = 'demo-callout-layer intellithings-overlay';
  const svg = document.createElementNS(svgNS, 'svg');
  svg.classList.add('demo-callout-lines');
  const defs = document.createElementNS(svgNS, 'defs');
  for (const [kind, colour] of [['request', '#60a5fa'], ['attention', '#e8b86d']]) {
    const marker = document.createElementNS(svgNS, 'marker');
    marker.id = `demo-arrow-${kind}`;
    for (const [key, value] of Object.entries({viewBox:'0 0 10 10',refX:'9',refY:'5',markerWidth:'7',markerHeight:'7',orient:'auto'})) marker.setAttribute(key,value);
    const arrow = document.createElementNS(svgNS, 'path');
    arrow.setAttribute('d','M 0 1 L 9 5 L 0 9 Z');
    arrow.style.fill = colour; arrow.style.stroke = 'none'; arrow.style.opacity = '1';
    marker.append(arrow); defs.append(marker);
  }
  svg.append(defs);

  layer.append(svg);
  const scrolls = {};
  for (const side of ['left', 'right']) {
    const scroll = document.createElement('div');
    scroll.className = `demo-callout-scroll demo-callout-scroll-${side}`;
    scroll.setAttribute('aria-label', `${side} room cards`);
    scroll.tabIndex = 0;
    const spacer = document.createElement('div');
    scroll.append(spacer);
    layer.append(scroll);
    scrolls[side] = {scroll, spacer, active: new Set()};
  }
  document.body.append(layer);

  function roomKey(text) {
    const name = ROOMS.find(name => text.toLowerCase().includes(name.toLowerCase()));
    if (name) return name.toLowerCase().replaceAll(' ', '-');
    if (/\bhome\b|front door/i.test(text)) return 'home';
    return null;
  }

  function renderCompact(r, name, home) {
    const rows = [...r.card.children].map(e => e.textContent || '');
    const signature = JSON.stringify(rows);
    if (!r.compact || !r.compact.isConnected) {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'demo-compact';
      button.addEventListener('click', event => { event.stopPropagation(); r.card.click(); });
      button.addEventListener('keydown', event => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault(); event.stopPropagation(); r.card.click();
        }
      });
      r.wrapper.append(button); r.compact = button;
    }
    r.card.classList.add('demo-native-collapsed');
    if (r.signature === signature) return;
    r.signature = signature;
    const button = r.compact; button.replaceChildren();
    const add = (parent, tag, cls, text) => {
      const el = document.createElement(tag); el.className = cls; el.textContent = text;
      parent.append(el); return el;
    };
    button.setAttribute('aria-label', `${name || (home ? 'Home assessment' : 'Device request')}: open details`);
    if (name) {
      const parts = rows[0].split(' · ');
      add(button, 'span', 'demo-title', name);
      const occupancy = parts[3] || 'Occupancy unavailable';
      add(button, 'span', 'demo-occupancy', occupancy);
      const grid = add(button, 'span', 'demo-readings', '');
      for (const [index, label, unit] of [[1, 'Temperature', '°C'], [2, 'Humidity', '%']]) {
        const cell = add(grid, 'span', 'demo-reading', '');
        add(cell, 'span', 'demo-label', label);
        const raw = (parts[index] || '').replace(unit, '').trim();
        const valid = raw !== '' && Number.isFinite(Number(raw));
        const value = add(cell, 'span', 'demo-value', valid ? raw : '—');
        if (!valid) value.setAttribute('aria-label', `${label} unavailable`);
        add(value, 'span', 'demo-unit', unit);
      }
      add(button, 'span', 'demo-details-hint', 'Readings & AI assessment ›');
    } else if (home) {
      add(button, 'span', 'demo-title', 'Home assessment');
      const status = rows[0];
      const pending = /thinking|assessing|New demo|rolling/i.test(status);
      add(button, 'span', 'demo-status', /offline|unavailable/i.test(status) ? status : pending ? 'Assessing / waiting' : `Idle · ${status.replace(/^AI assessed · /, '')}`);
      add(button, 'span', 'demo-summary', `${pending ? 'Previous assessment: ' : ''}${rows[1] || 'Assessment unavailable'}`);
      const freshness = add(button, 'span', 'demo-freshness', rows[2] || 'Generation time unavailable');
      freshness.dataset.generated = rows[2] || '';
      freshness.dataset.pending = String(pending);
    } else {
      button.dataset.priority = r.alert;
      const title = add(button, 'span', 'demo-title', '');
      const icon = add(title, 'span', 'demo-state-icon', r.alert === 'request' ? '↗' : '!');
      icon.setAttribute('aria-hidden', 'true');
      add(title, 'span', '', r.alert === 'request' ? 'Requested · intent recorded' : 'Attention');
      add(button, 'span', 'demo-request', rows[0].replace(/^(AI requests|Attention) · /, ''));
    }
  }

  function discover() {
    document.querySelectorAll('.css-lq8mad').forEach(card => {
      const text = card.firstElementChild?.textContent || '';
      const name = ROOMS.find(name => text.startsWith(name + ' ·'));
      const home = ['Home AI', 'AI thinking', 'AI assessing', 'AI assessed', 'New demo state',
        'Demo rolling', 'Demo offline', 'Assessment unavailable'].some(prefix => text.startsWith(prefix));
      const alert = text.startsWith('AI requests ·') ? 'request' :
        (text.startsWith('Attention ·') ? 'attention' : 'none');
      card.dataset.demoRoom = name ? name.toLowerCase().replaceAll(' ', '-') : home ? 'home' : 'device';
      card.dataset.emptyRequest = String(card.lastElementChild?.textContent === 'No AI request recorded');
      card.dataset.inactive = String(text === 'No active alert');
      card.dataset.alert = alert;
      const wrapper = card.parentElement;
      let record = records.get(wrapper);
      const room = name ? card.dataset.demoRoom : home ? 'home' : roomKey(text);
      // Inactive indicators are tracked too: the same native card becomes active later.
      if (!record && (room || text === 'No active alert')) {
        const group = document.createElementNS(svgNS, 'g');
        const path = document.createElementNS(svgNS, 'path');
        const dot = document.createElementNS(svgNS, 'circle');
        dot.setAttribute('r', '3.5');
        group.append(path, dot); svg.append(group);
        record = {wrapper, card, room, kind: name || home ? 'overview' : 'indicator',
          dx: 0, dy: 0, group, path, dot};
        records.set(wrapper, record);
        wrapper.dataset.demoDocked = 'true';
        wrapper.classList.add('intellithings-overlay');
        wrapper.addEventListener('pointerenter', () => group.classList.add('demo-line-highlight'));
        wrapper.addEventListener('pointerleave', () => group.classList.remove('demo-line-highlight'));
      }
      if (record) {
        record.card = card;
        record.room = room || record.room;
        record.kind = name || home ? 'overview' : 'indicator';
        record.alert = alert;
        record.inactive = text === 'No active alert';
        if (!record.inactive) renderCompact(record, name, home);
        if (record.compact) record.compact.hidden = record.inactive;
      }
    });
    // Surface new state immediately, even when rendering frames are throttled.
    layout();
  }

  let pending = false;
  function queueDiscover() {
    if (pending) return;
    pending = true;
    queueMicrotask(() => { pending = false; discover(); });
  }
  new MutationObserver(mutations => {
    if (mutations.some(m => !layer.contains(m.target) && !m.target.closest?.('.demo-compact'))) queueDiscover();
  }).observe(document.body, {childList: true, subtree: true, characterData: true});

  // These are real native wrappers: click handlers, detail panels and keyboard use stay intact.
  function layout() {
    for (const freshness of document.querySelectorAll('.demo-freshness[data-generated]')) {
      const match = freshness.dataset.generated.match(/(\d{2}):(\d{2}):(\d{2}) UTC/);
      if (match) {
        const now = new Date();
        let seconds = now.getUTCHours()*3600 + now.getUTCMinutes()*60 + now.getUTCSeconds()
          - (Number(match[1])*3600 + Number(match[2])*60 + Number(match[3]));
        if (seconds < 0) seconds += 86400;
        const label = `${freshness.dataset.generated}${seconds > 600 ? ' · Stale' : ''}`;
        if (freshness.textContent !== label) freshness.textContent = label;
      }
    }
    const width = innerWidth, height = innerHeight;
    const narrow = width < 1050;
    const cardWidth = Math.min(240, width - 32);
    document.documentElement.style.setProperty('--demo-dock-width', `${cardWidth}px`);
    const top = width < 600 ? Math.round(height * .58) : 62, bottom = height - (width < 600 ? 88 : 52), available = Math.max(120, bottom - top);
    const columns = {left: [], right: []};
    for (const [wrapper, r] of records) {
      if (!wrapper.isConnected) { r.group.remove(); records.delete(wrapper); continue; }
      r.group.style.display = 'none';
      if (r.compact && !wrapper.contains(r.card)) { r.compact.remove(); r.compact = null; r.signature = null; }
      if (r.inactive || !r.room || wrapper.getClientRects().length === 0) continue;
      const rect = wrapper.getBoundingClientRect();
      if (!rect.width || !rect.height) continue;
      // Native Html cards end 8px above the model's projected anchor. Translation
      // is screen-space only, so subtract our last displacement to recover it.
      r.anchor = {x: rect.left - r.dx + rect.width / 2, y: rect.bottom - r.dy + 8};
      r.native = {x: rect.left - r.dx, y: rect.top - r.dy};
      r.height = rect.height;
      r.width = rect.width;
      r.side = narrow ? 'right' : ORDER.left.includes(r.room) ? 'left' : 'right';
      columns[r.side].push(r);
    }
    for (const side of ['left', 'right']) {
      const {scroll, spacer} = scrolls[side];
      const order = narrow ? [...ORDER.left, ...ORDER.right] : ORDER[side];
      const priority = r => r.kind === 'indicator' ? (r.alert === 'request' ? 0 : 1) : 2;
      const cards = columns[side].sort((a, b) => priority(a) - priority(b)
        || order.indexOf(a.room) - order.indexOf(b.room));
      // Reveal newly arrived requests/attention even if this rail was scrolled.
      const active = new Set(cards.filter(r => r.kind === 'indicator').map(r => `${r.room}:${r.alert}:${r.signature}`));
      if ([...active].some(key => !scrolls[side].active.has(key))) scroll.scrollTop = 0;
      scrolls[side].active = active;
      let total = 0;
      cards.forEach((r, index) => { r.offset = total; total += r.height + (cards[index + 1]?.room === r.room ? 8 : 16); });
      total = Math.max(0, total - 16);
      const extra = total < available && cards.length > 1 ? Math.min(16, (available - total) / (cards.length - 1)) : 0;
      const contentHeight = total + extra * Math.max(0, cards.length - 1);
      spacer.style.height = `${contentHeight}px`;
      scroll.style.top = `${top}px`;
      scroll.style.height = `${available}px`;
      scroll.hidden = !cards.length || contentHeight <= available;
      scroll.style[side] = `${Math.round(cardWidth + 23)}px`;
      cards.forEach((r, index) => {
        // Expanded native detail panels are wider than the compact cards.
        const x = side === 'left' ? 18 : width - r.width - 18;
        const y = top + r.offset + index * extra - scroll.scrollTop;
        r.dx = x - r.native.x;
        r.dy = y - r.native.y;
        r.wrapper.style.translate = `${r.dx}px ${r.dy}px`;
        const cutTop = Math.max(0, top - y), cutBottom = Math.max(0, y + r.height - bottom);
        r.wrapper.style.clipPath = cutTop || cutBottom ? `inset(${cutTop}px 0 ${cutBottom}px 0)` : '';
        r.wrapper.style.visibility = y + r.height <= top || y >= bottom ? 'hidden' : '';
        if (r.room === 'home' && r.kind === 'overview') return;
        const anchor = r.anchor;
        if (anchor.x < 0 || anchor.x > width || anchor.y < 0 || anchor.y > height
            || y + r.height <= top || y >= bottom) return;
        const startX = side === 'left' ? x + r.width + 3 : x - 3;
        const startY = Math.max(top, Math.min(bottom, y + r.height / 2));
        const bend = side === 'left' ? startX + 34 : startX - 34;
        r.path.setAttribute('d', `M ${startX} ${startY} C ${bend} ${startY}, ${bend} ${anchor.y}, ${anchor.x} ${anchor.y}`);
        r.dot.setAttribute('cx', anchor.x); r.dot.setAttribute('cy', anchor.y);
        r.group.dataset.alert = r.alert || 'none';
        if (r.kind === 'indicator') r.path.setAttribute('marker-end', `url(#demo-arrow-${r.alert})`);
        else r.path.removeAttribute('marker-end');
        r.dot.style.display = r.kind === 'indicator' ? 'none' : '';
        r.group.style.display = '';
      });
    }
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  }

  // Scroll overflowing rails without zooming the floorplan beneath them.
  window.addEventListener('wheel', event => {
    if (event.ctrlKey || event.metaKey) return;
    const width = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--demo-dock-width'));
    const side = event.clientX < width + 35 && innerWidth >= 1050 ? 'left' :
      event.clientX > innerWidth - width - 35 ? 'right' : null;
    if (!side || scrolls[side].scroll.hidden) return;
    const wrapper = event.target.closest?.('[data-demo-docked]');
    if (wrapper && !wrapper.querySelector('.css-lq8mad')) return; // native detail-panel scrolling
    event.preventDefault(); event.stopPropagation();
    scrolls[side].scroll.scrollTop += event.deltaY * (event.deltaMode === 1 ? 16 : 1);
  }, {capture: true, passive: false});

  // Touch-scroll a crowded rail without forwarding the gesture to the 3D camera.
  let touch = null, suppressClickUntil = 0;
  window.addEventListener('touchstart', event => {
    const card = event.target.closest?.('.demo-compact');
    if (!card || event.touches.length !== 1) return;
    const side = innerWidth >= 1050 && card.getBoundingClientRect().left < innerWidth / 2 ? 'left' : 'right';
    if (!scrolls[side].scroll.hidden) touch = {side, y:event.touches[0].clientY};
  }, {passive:true});
  window.addEventListener('touchmove', event => {
    if (!touch || event.touches.length !== 1) return;
    const y = event.touches[0].clientY, delta = touch.y - y;
    if (Math.abs(delta) > 3) {
      event.preventDefault(); event.stopPropagation();
      scrolls[touch.side].scroll.scrollTop += delta;
      touch.y = y; suppressClickUntil = Date.now() + 400;
    }
  }, {capture:true, passive:false});
  window.addEventListener('touchend', () => { touch = null; }, {passive:true});
  window.addEventListener('touchcancel', () => { touch = null; }, {passive:true});
  window.addEventListener('click', event => {
    if (Date.now() < suppressClickUntil && event.target.closest?.('.demo-compact')) {
      event.preventDefault(); event.stopPropagation();
    }
  }, true);

  let last = 0;
  function frame(now) {
    // Track pan/zoom/rotation without causing a React rerender. Pause in hidden tabs.
    if (!document.hidden && now - last >= 32) { layout(); last = now; }
    requestAnimationFrame(frame);
  }
  discover();
  requestAnimationFrame(frame);
})();
