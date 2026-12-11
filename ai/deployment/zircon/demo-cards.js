/* Zircon 3.0.0: retain native interactive cards, dock their wrappers, and draw live leaders.
 * Independent screen-space cards follow native anchors without changing their geometry. */
(() => {
  const ROOMS = ['Master bedroom', 'Second bedroom', 'Living room', 'Kitchen', 'Bathroom', 'Garage', 'Office', 'Laundry'];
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
  const brand = document.createElement('div');
  brand.className = 'demo-brand';
  const logo = document.createElement('img');
  logo.src = 'IntelliThings-logo-horizontal-white.svg'; logo.alt = 'IntelliThings';
  brand.append(logo); layer.append(brand);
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
    let actions = [];
    try { actions = JSON.parse(r.card.querySelector('[data-it-actions]')?.dataset.itActions || '[]'); } catch {}
    if (!Array.isArray(actions)) actions = [];
    const signature = JSON.stringify([rows, actions]);
    if (!r.compact || !r.compact.isConnected) {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'demo-compact';
      button.addEventListener('click', event => { event.stopPropagation(); r.card.click(); });
      button.addEventListener('keydown', event => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault(); event.stopPropagation(); r.card.click();
        }
      });
      r.dock.append(button); r.compact = button;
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
    button.dataset.priority = r.alert;
    const room = r.room === 'home' ? 'Home' : ROOMS.find(n => n.toLowerCase().replaceAll(' ', '-') === r.room) || 'Device';
    add(button, 'span', 'demo-action-room', room);
    const title = add(button, 'span', 'demo-title', '');
    const icon = add(title, 'span', 'demo-state-icon', r.alert === 'request' ? '↗' : '!');
    icon.setAttribute('aria-hidden', 'true');
    add(title, 'span', '', r.alert === 'request' ? 'Agent action' : /Smoke alarm|CO warning|Security alarm/i.test(rows[0]) ? 'Warning' : 'Worth checking');
    const description = rows[0].replace(/^(AI requests|AI actions|Attention) · /, '');
    const entries = r.alert === 'request' && actions.length ? actions.map(action => ({
      text: String(action.text || '').replace(/^AI (requests|actions) · /, ''), reason: action.reason
    })) : description.split('; ').map(text => ({text}));
    for (const entry of entries) {
      const item = entry.text;
      const line = add(button, 'span', 'demo-request demo-action-line', '');
      if (r.alert === 'request') {
        const target = item.split('→').at(-1).trim().toLowerCase();
        const iconName = /temperature|°[cf]/i.test(item) ? 'speed'
          : /^(on|open|unlocked)$/.test(target) ? 'toggle_on'
          : /^(off|closed|locked)$/.test(target) ? 'toggle_off' : 'tune';
        const icon = document.createElement('img');
        icon.src = `icons/${iconName}.svg`; icon.className = 'demo-action-icon';
        icon.alt = ''; icon.setAttribute('aria-hidden', 'true'); line.append(icon);
      }
      const copy = add(line, 'span', 'demo-action-copy', '');
      add(copy, 'span', '', item);
      if (r.alert === 'request' && typeof entry.reason === 'string' && entry.reason.trim())
        add(copy, 'span', 'demo-action-reason', entry.reason);
    }
    r.enterPending = r.presented ? 'update' : 'new';
    r.dock.dataset.room = r.room;
    r.dock.hidden = false;
    r.presented = true;
  }

  function dismiss(r) {
    if (!r.dock || r.dock.hidden) return;
    // Preserve the last on-screen position even if React removes the anchor.
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches && r.position) {
      const ghost = r.dock.cloneNode(true);
      ghost.classList.add('demo-card-exit'); ghost.setAttribute('aria-hidden', 'true');
      ghost.inert = true; layer.append(ghost);
      const line = r.group.cloneNode(true); svg.append(line);
      const options = {duration:260, easing:'ease-out', fill:'forwards'};
      ghost.animate([{opacity:1}, {opacity:0}], options).finished.then(() => ghost.remove());
      line.animate([{opacity:1}, {opacity:0}], options).finished.then(() => line.remove());
    }
    r.dock.hidden = true;
    r.presented = false;
    r.enterPending = false;
  }

  function discover() {
    document.querySelectorAll('.css-lq8mad').forEach(card => {
      const text = card.firstElementChild?.textContent || '';
      const name = ROOMS.find(name => text.startsWith(name + ' ·'));
      const home = ['Home AI', 'AI thinking', 'AI assessing', 'AI assessed', 'New demo state',
        'Demo rolling', 'Demo offline', 'Assessment unavailable'].some(prefix => text.startsWith(prefix));
      const alert = /^AI (requests|actions) ·/.test(text) ? 'request' :
        (text.startsWith('Attention ·') ? 'attention' : 'none');
      card.dataset.demoRoom = name ? name.toLowerCase().replaceAll(' ', '-') : home ? 'home' : 'device';
      card.dataset.emptyRequest = String(card.lastElementChild?.textContent === 'No AI request recorded');
      card.dataset.inactive = String(text === 'No active alert');
      card.dataset.alert = alert;
      const wrapper = card.parentElement;
      // HA owns room measurements and the overall assessment. Keep only action
      // and attention cards here; native scene anchors and heatmaps stay intact.
      wrapper.classList.toggle('demo-overview-hidden', Boolean(name || home));
      if (name || home) {
        const old = records.get(wrapper);
        if (old) { dismiss(old); old.group.remove(); old.dock.remove(); records.delete(wrapper); }
        return;
      }
      let record = records.get(wrapper);
      const room = name ? card.dataset.demoRoom : home ? 'home' : roomKey(text);
      // Inactive indicators are tracked too: the same native card becomes active later.
      if (!record && (room || text === 'No active alert')) {
        const group = document.createElementNS(svgNS, 'g');
        const path = document.createElementNS(svgNS, 'path');
        const dot = document.createElementNS(svgNS, 'circle');
        dot.setAttribute('r', '3.5');
        group.append(path, dot); svg.append(group);
        const dock = document.createElement('div');
        dock.className = 'demo-card-dock'; dock.hidden = true; layer.append(dock);
        record = {wrapper, card, dock, room, kind: 'indicator', group, path, dot};
        records.set(wrapper, record);
        wrapper.dataset.demoDocked = 'true';
        wrapper.classList.add('intellithings-overlay');
        dock.addEventListener('pointerenter', () => group.classList.add('demo-line-highlight'));
        dock.addEventListener('pointerleave', () => group.classList.remove('demo-line-highlight'));
      }
      if (record) {
        record.card = card;
        record.room = room || record.room;
        record.kind = name || home ? 'overview' : 'indicator';
        record.alert = alert;
        if (record.inactive && text !== 'No active alert') record.signature = null;
        record.inactive = text === 'No active alert';
        if (!record.inactive) renderCompact(record, name, home);
        if (record.inactive) dismiss(record);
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
  }).observe(document.body, {childList: true, subtree: true, characterData: true, attributes:true, attributeFilter:['data-it-actions']});

  // These are real native wrappers: click handlers, detail panels and keyboard use stay intact.
  function layout() {
    const now = performance.now();
    const delta = Math.min(64, now - (layout.lastTime || now - 16));
    layout.lastTime = now;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const follow = reduced ? 1 : 1 - Math.exp(-delta / 90);
    const width = innerWidth, height = innerHeight;
    const narrow = width < 1050;
    const cardWidth = Math.min(240, width - 32);
    document.documentElement.style.setProperty('--demo-dock-width', `${cardWidth}px`);
    const logoBottom = brand.getBoundingClientRect().bottom;
    const top = Math.max(logoBottom + 20, width < 600 ? Math.round(height * .58) : 62);
    const bottom = height - (width < 600 ? 88 : 52), available = Math.max(0, bottom - top);
    const columns = {left: [], right: []};
    for (const [wrapper, r] of records) {
      if (!wrapper.isConnected) {
        dismiss(r); r.group.remove(); r.dock.remove(); records.delete(wrapper); continue;
      }
      r.group.style.display = 'none';
      if (!wrapper.contains(r.card)) { dismiss(r); r.signature = null; continue; }
      if (r.inactive || !r.room || wrapper.getClientRects().length === 0) continue;
      // The native wrapper now measures only Zircon's anchor, never our card.
      const rect = wrapper.getBoundingClientRect();
      const anchor = {x: rect.left + rect.width / 2, y: rect.bottom + 8};
      if (!r.anchor) r.anchor = anchor;
      else { r.anchor.x += (anchor.x-r.anchor.x)*follow; r.anchor.y += (anchor.y-r.anchor.y)*follow; }
      r.height = r.dock.offsetHeight;
      r.width = r.dock.offsetWidth;
      if (narrow) r.side = 'right';
      else if (!r.side || r.side === 'right' && r.anchor.x < width / 2 - 60
          || r.side === 'left' && r.anchor.x > width / 2 + 60)
        r.side = r.anchor.x < width / 2 ? 'left' : 'right';
      columns[r.side].push(r);
    }
    const leaders = [];
    for (const side of ['left', 'right']) {
      const {scroll, spacer} = scrolls[side];
      // Match the current projected room order, including after a 180° orbit.
      const cards = columns[side].sort((a,b) => (a.order ?? 999)-(b.order ?? 999));
      // Do not swap cards for tiny projection changes near the same height.
      for (let pass=0; pass<cards.length; pass++) for (let i=1;i<cards.length;i++) {
        if (cards[i-1].anchor.y > cards[i].anchor.y + 24)
          [cards[i-1],cards[i]] = [cards[i],cards[i-1]];
      }
      cards.forEach((r,i) => { r.order = i; });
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
        const desiredX = side === 'left' ? 18 : width - r.width - 18;
        const desiredY = top + r.offset + index * extra - scroll.scrollTop;
        if (!r.position) r.position = {x:desiredX, y:desiredY};
        else {
          r.position.x += (desiredX-r.position.x)*follow;
          r.position.y += (desiredY-r.position.y)*follow;
        }
        const x = Math.round(r.position.x*2)/2;
        const y = Math.max(top, Math.round(r.position.y*2)/2);
        r.dock.style.transform = `translate3d(${x}px, ${y}px, 0)`;
        if (r.enterPending && r.compact && y + r.height > top && y < bottom) {
          const entering = r.enterPending === 'new';
          r.enterPending = false;
          r.compact.getAnimations().forEach(animation => animation.cancel());
          if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
            r.compact.style.transformOrigin = `${r.anchor.x - x}px ${r.anchor.y - y}px`;
            r.compact.animate([
              {opacity:0, transform:entering ? 'scale(0.12)' : 'scale(1)'},
              {opacity:1, transform:'scale(1)'}
            ], {duration:500, easing:'cubic-bezier(.16,1,.3,1)'});
          }
        }
        const cutTop = Math.max(0, top - y), cutBottom = Math.max(0, y + r.height - bottom);
        r.dock.style.clipPath = cutTop || cutBottom ? `inset(${cutTop}px 0 ${cutBottom}px 0)` : '';
        r.dock.style.visibility = y + r.height <= top || y >= bottom ? 'hidden' : '';
        if (r.room === 'home' && r.kind === 'overview') return;
        const anchor = r.anchor;
        if (anchor.x < 0 || anchor.x > width || anchor.y < 0 || anchor.y > height
            || y + r.height <= top || y >= bottom) return;
        const startX = side === 'left' ? x + r.width + 3 : x - 3;
        const startY = Math.max(top, Math.min(bottom, y + r.height / 2));
        const bend = startX + (side === 'left' ? 1 : -1) * Math.min(64, Math.abs(anchor.x - startX) * .45);
        r.path.setAttribute('d', `M ${startX} ${startY} C ${bend} ${startY}, ${bend} ${anchor.y}, ${anchor.x} ${anchor.y}`);
        // Sample the rendered curve for crossing checks, rather than its chord.
        const points = [];
        for (let i = 0; i <= 32; i++) {
          const t = i / 32, u = 1 - t;
          points.push({x:u*u*u*startX + 3*u*u*t*bend + 3*u*t*t*bend + t*t*t*anchor.x,
            y:u*u*u*startY + 3*u*u*t*startY + 3*u*t*t*anchor.y + t*t*t*anchor.y});
        }
        leaders.push({r, points});
        r.dot.setAttribute('cx', anchor.x); r.dot.setAttribute('cy', anchor.y);
        r.group.dataset.alert = r.alert || 'none';
        if (r.kind === 'indicator') r.path.setAttribute('marker-end', `url(#demo-arrow-${r.alert})`);
        else r.path.removeAttribute('marker-end');
        r.dot.style.display = r.kind === 'indicator' ? 'none' : '';
        r.group.style.display = '';
      });
    }
    // In crowded perspectives, suppress an intersecting connector rather than
    // drawing a misleading crossing. Hover/focus gives that card precedence.
    const cross = (a, b, c) => (b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);
    const intersects = (u, v) => {
      for (let i=1;i<u.points.length;i++) for (let j=1;j<v.points.length;j++) {
        const [a,b,c,d] = [u.points[i-1],u.points[i],v.points[j-1],v.points[j]];
        if (cross(a,b,c)*cross(a,b,d)<0 && cross(c,d,a)*cross(c,d,b)<0) return true;
      }
      return false;
    };
    const emphasized = line => line.r.dock.matches(':hover, :focus-within');
    leaders.sort((a,b) => Number(emphasized(b))-Number(emphasized(a)));
    const visible = [];
    for (const line of leaders) {
      if (visible.some(other => intersects(line, other))) line.r.group.style.display = 'none';
      else visible.push(line);
    }
    svg.setAttribute('viewBox' , `0 0 ${width} ${height}`);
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
