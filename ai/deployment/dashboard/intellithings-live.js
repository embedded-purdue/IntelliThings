/* Local Home Assistant Lovelace card. Uses hass state; no tokens or external scripts. */
const ROOMS = [
  ['master_bedroom', 'Master bedroom', 'bedroom'], ['second_bedroom', 'Second bedroom', 'second_bedroom'],
  ['kitchen', 'Kitchen', 'kitchen'], ['living_room', 'Living room', 'living_room'],
  ['bathroom', 'Bathroom', 'bathroom'], ['garage', 'Garage', 'garage'],
  ['office', 'Office', 'office'], ['laundry', 'Laundry', 'laundry'],
];
const METRICS = [
  ['temperature_c', 'Temperature'], ['humidity_pct', 'Humidity'], ['co2_ppm', 'CO₂'], ['pm2_5_ugm3', 'PM2.5'],
  ['voc_index', 'VOC index'], ['lux', 'Light level'], ['distance_mm', 'Distance'],
  ['pm1_0_ugm3', 'PM1.0'], ['pm10_ugm3', 'PM10'],
];
const entityId = (room, key, domain = 'sensor') => `${domain}.intellithings_demo_${room}_${key}`;
const usable = entity => entity && !['unavailable', 'unknown', ''].includes(entity.state);

class IntelliThingsLive extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
  }
  setConfig(config) {
    if (!config.zircon_url) throw new Error('zircon_url is required');
    const url = new URL(config.zircon_url, location.href);
    if (!['http:', 'https:'].includes(url.protocol)) throw new Error('Use an HTTP(S) Zircon URL');
    this.config = {...config, zircon_url: url.href};
    this.build();
    this.update();
  }
  set hass(hass) { this._hass = hass; this.update(); }
  getCardSize() { return 20; }
  connectedCallback() {
    this.timer = setInterval(() => this.update(), 15000);
  }
  disconnectedCallback() { clearInterval(this.timer); }
  state(id) { return this._hass?.states[id]; }
  text(selector, value) {
    const node = this.shadowRoot.querySelector(selector);
    if (node && node.textContent !== String(value)) node.textContent = value;
  }
  metric(id) {
    const entity = this.state(id);
    if (!usable(entity)) return '—';
    const n = Number(entity.state);
    const value = Number.isFinite(n) ? new Intl.NumberFormat(this._hass?.locale?.language || 'en', {maximumFractionDigits: 1}).format(n) : entity.state;
    return `${value}${entity.attributes.unit_of_measurement ? ' ' + entity.attributes.unit_of_measurement : ''}`;
  }
  renderMetric(node, id) {
    const entity = this.state(id);
    const formatted = this.metric(id);
    const unit = usable(entity) ? entity.attributes.unit_of_measurement || '' : '';
    const value = unit ? formatted.slice(0, -(unit.length + 1)) : formatted;
    const number = document.createElement('span'); number.className = 'value'; number.textContent = value;
    node.replaceChildren(number);
    if (unit) { const label = document.createElement('span'); label.className = 'unit'; label.textContent = unit; node.append(label); }
  }
  age(ts) {
    const time = Date.parse(ts);
    if (!Number.isFinite(time)) return {label: 'Timestamp unavailable', stale: true};
    const seconds = Math.max(0, (Date.now() - time) / 1000);
    const label = seconds < 60 ? 'Updated just now' : seconds < 3600 ? `Updated ${Math.floor(seconds / 60)} min ago` : `Updated ${Math.floor(seconds / 3600)} hr ago`;
    return {label, stale: seconds > (this.config.stale_after_seconds ?? 600)};
  }
  build() {
    this.shadowRoot.innerHTML = `
      <style>
        @font-face { font-family:'Space Grotesk'; src:url('/local/intellithings/fonts/SpaceGrotesk.ttf') format('truetype'); font-weight:300 700; font-display:swap; }
        :host { display:block; --page:#0c0c0c; --surface:#141414; --raised:#1c1c1c; --border:#292929; --text:#fff; --secondary:#a3a3a3; --muted:#737373; --space:8px; --radius:6px; color:var(--text); font-family:'Space Grotesk',sans-serif; font-weight:400; font-variant-numeric:tabular-nums; }
        * { box-sizing:border-box; } h1,h2,h3,p { margin:0; } button,a { font:inherit; } button { cursor:pointer; color:inherit; } button:disabled { cursor:default; }
        button:focus-visible,a:focus-visible,summary:focus-visible { outline:2px solid #fff; outline-offset:4px; }
        .shell { background:var(--page); padding:0 32px 24px; } h1 { font-size:18px; font-weight:500; letter-spacing:-.01em; } h2 { font-size:18px; font-weight:500; letter-spacing:-.01em; } h3 { font-size:15px; font-weight:500; }
        .header { display:flex; align-items:center; gap:24px; padding:24px 32px; margin:0 -32px; background:var(--page); color:var(--text); border-bottom:1px solid var(--border); }
        .brand { width:224px; height:auto; display:block; } .header h1 { border-left:1px solid var(--border); padding-left:24px; } .header #connection { margin-left:auto; color:var(--secondary); }
        .badge { display:inline-flex; align-items:center; gap:8px; font-size:12px; color:var(--secondary); white-space:nowrap; } .dot { width:5px; height:5px; border-radius:50%; background:currentColor; }
        #connection[data-active=true] .dot { background:var(--secondary); } #thinking[data-active=true] { color:#fff; } .muted,.note { color:var(--secondary); font-size:12px; line-height:1.6; }
        .kpis { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); padding:24px 0; border-bottom:1px solid var(--border); margin-bottom:24px; }
        .kpi { border:0; border-right:1px solid var(--border); background:none; text-align:left; padding:0 24px; min-width:0; } .kpi:first-child { padding-left:0; } .kpi:last-child { border-right:0; }
        .kpi .label { color:var(--secondary); font-size:12px; } .kpi strong { display:block; margin:8px 0; font-size:32px; line-height:1.2; font-weight:500; letter-spacing:-.01em; } .kpi small { display:block; color:var(--muted); font-size:11px; }
        .unit { color:var(--secondary); font-size:.6em; font-weight:400; margin-left:4px; } .value { font:inherit; color:inherit; }
        .stage { display:grid; grid-template-columns:minmax(0,1fr) 280px; gap:24px; align-items:start; } .panel { min-width:0; }
        .viewer { border:1px solid var(--border); border-radius:var(--radius); overflow:hidden; } .panel-head { display:flex; align-items:center; justify-content:space-between; gap:16px; padding:16px; background:var(--surface); }
        .actions { display:flex; align-items:center; gap:16px; } a { color:var(--secondary); font-size:12px; text-decoration:none; } a:hover { color:#fff; text-decoration:underline; }
        .small-button { padding:8px 12px; background:var(--raised); border:1px solid var(--border); border-radius:4px; font-size:12px; }
        .frame { background:#ececec; height:clamp(760px,80vh,1120px); } iframe { display:block; width:100%; height:100%; border:0; } .frame:fullscreen { width:100vw; height:100vh; }
        .aside { display:grid; gap:24px; } .summary { padding:0 0 24px; border-bottom:1px solid var(--border); } .summary-header { display:flex; justify-content:space-between; align-items:center; gap:8px; margin:0 0 16px; }
        .summary-header h2 { font-size:16px; } .assessment { font-size:15px; line-height:1.7; overflow-wrap:anywhere; } .timestamp { margin-top:16px; font-size:11px; color:var(--muted); } .timestamp[data-stale=true] { color:#e9b36d; }
        .status-note { margin-top:8px; font-size:11px; color:var(--secondary); line-height:1.6; } .status-note:empty { display:none; }
        .home-state h3 { margin-bottom:8px; } .home-row { display:flex; justify-content:space-between; gap:16px; padding:12px 0; border-bottom:1px solid var(--border); font-size:12px; } .home-row:last-child { border:0; } .home-row span { color:var(--secondary); } .home-row strong { font-weight:400; text-align:right; }
        .rooms-head { display:flex; justify-content:space-between; align-items:center; gap:16px; padding:32px 0 16px; } .rooms-head .muted { font-size:11px; }
        .rooms { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:16px; } .room { background:var(--surface); border:1px solid var(--border); border-radius:var(--radius); padding:16px; }
        .room-title { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; min-height:24px; margin-bottom:24px; }
        .presence { font-size:10px; color:var(--muted); gap:4px; } .presence:before { content:''; width:4px; height:4px; border:1px solid var(--muted); border-radius:50%; } .presence[data-active=true] { color:#fff; } .presence[data-active=true]:before { background:#fff; border-color:#fff; }
        .readings { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px 8px; } .reading { background:none; padding:0; border:0; text-align:left; min-width:0; }
        .reading>span { display:block; color:var(--secondary); font-size:10px; margin-bottom:4px; } .reading strong { font-weight:600; font-size:20px; white-space:nowrap; }
        .room-summary { margin-top:16px; padding-top:16px; border-top:1px solid var(--border); min-height:80px; } .room-summary small { font-size:10px; color:var(--muted); } .room-summary p { margin-top:4px; font-size:12px; color:var(--secondary); line-height:1.6; }
        .room-age { display:none; } details { margin-top:16px; } summary { color:var(--secondary); font-size:11px; cursor:pointer; padding:4px 0; } summary:hover { color:#fff; } .more { margin-top:16px; }
        .devices { white-space:pre-line; font-size:11px; line-height:1.9; color:var(--secondary); margin-top:16px; } .request { border-left:1px solid var(--secondary); padding-left:8px; margin-top:16px; font-size:11px; line-height:1.7; color:var(--secondary); }
        .footer { margin-top:24px; padding-top:16px; border-top:1px solid var(--border); color:var(--muted); font-size:10px; line-height:1.6; } [hidden] { display:none!important; }
        @media(min-width:1800px) { .stage { grid-template-columns:minmax(0,1fr) 320px; } }
        @media(max-width:1200px) { .stage { grid-template-columns:minmax(0,1fr) 256px; gap:16px; } .rooms { grid-template-columns:repeat(2,minmax(0,1fr)); } }
        @media(max-width:850px) { .shell { padding:0 24px 24px; } .header { margin:0 -24px; padding:24px; } .brand { width:192px; } .stage { display:flex; flex-direction:column; gap:24px; } .viewer,.aside { width:100%; } .aside { grid-template-columns:1fr 1fr; } .summary { border-bottom:0; padding-bottom:0; } .frame { height:640px; } .kpi { padding:0 16px; } .kpi strong { font-size:26px; } }
        @media(max-width:520px) { .shell { padding:0 16px 24px; } .header { margin:0 -16px; padding:16px; flex-wrap:wrap; gap:16px; } .brand { width:176px; } .header h1 { order:3; width:100%; border:0; padding:0; font-size:16px; } .header #connection { font-size:10px; } .kpis { grid-template-columns:1fr 1fr; gap:16px 0; padding:24px 0; } .kpi { padding:0 16px; } .kpi:nth-child(3) { padding-left:0; } .kpi:nth-child(2) { border:0; } .kpi strong { font-size:28px; } .kpi small { font-size:10px; } .aside { grid-template-columns:1fr; } .summary { border-bottom:1px solid var(--border); padding-bottom:24px; } .rooms { grid-template-columns:1fr; } .rooms-head { align-items:start; flex-direction:column; gap:8px; } .frame { height:520px; } .panel-head { flex-wrap:wrap; gap:8px; } }
      </style>
      <main class="shell">
        <header class="header"><img class="brand" src="/local/intellithings/IntelliThings-logo-horizontal-white.svg" alt="IntelliThings"><h1>Home overview</h1><div id="connection" class="badge"><i class="dot"></i><span>Connecting</span></div></header>
        <section class="kpis" aria-label="Home readings">
          <div class="kpi"><span class="label">Rooms occupied</span><strong id="occupied">—</strong><small id="occupied-note">Waiting for sensors</small></div>
          <button class="kpi" id="co2-kpi"><span class="label">Highest room CO₂</span><strong id="co2">—</strong><small id="co2-room">Waiting for sensors</small></button>
          <button class="kpi" id="pm-kpi"><span class="label">Highest room PM2.5</span><strong id="pm">—</strong><small id="pm-room">Waiting for sensors</small></button>
          <div class="kpi"><span class="label">Windows open</span><strong id="windows">—</strong><small id="window-note">Waiting for sensors</small></div>
        </section>
        <section class="stage">
          <div class="panel viewer"><div class="panel-head"><h2>Floorplan</h2><div class="actions"><a id="open-zircon" target="_blank" rel="noopener noreferrer">Open 3D view ↗</a><button class="small-button" id="fullscreen">Full screen</button></div></div><div class="frame"><iframe title="IntelliThings interactive 3D home" allow="fullscreen" referrerpolicy="same-origin"></iframe></div></div>
          <aside class="aside"><section class="panel summary" aria-label="Home AI summary"><div class="summary-header"><h2>AI assessment</h2><span class="badge" id="thinking"><span>Waiting</span></span></div><p class="assessment" id="assessment">Waiting for a home summary…</p><p class="muted timestamp" id="summary-age"></p><p class="status-note" id="status-note"></p></section>
          <section class="panel home-state"><h3>Observed state</h3><div class="home-row"><span>Anyone home</span><strong id="anyone">—</strong></div><div class="home-row"><span>Front door</span><strong id="door">—</strong></div><div class="home-row"><span>Garage door</span><strong id="garage">—</strong></div><div class="home-row"><span>Doorbell motion</span><strong id="motion">—</strong></div><div class="home-row"><span>Sensor coverage</span><strong id="coverage">—</strong></div></section></aside>
        </section>
        <header class="rooms-head"><h2>Room conditions</h2><p class="muted">Select a reading for details</p></header>
        <section class="rooms" aria-label="Room conditions">${ROOMS.map(([room,label]) => `<article class="panel room" id="room-${room}"><div class="room-title"><h3>${label}</h3><span class="badge presence">—</span></div><div class="readings">${this.readings(room, METRICS.slice(0,4))}</div><div class="room-summary"><small>AI assessment</small><p class="room-assessment">Waiting for a room summary…</p><small class="room-age"></small></div><details><summary>Details & device states</summary><div class="readings more">${this.readings(room, METRICS.slice(4))}</div><div class="devices"></div><p class="request" hidden></p></details></article>`).join('')}</section>
        <p class="footer">Measurements use Home Assistant’s reported units. AI requests are shown separately from observed device states. A retained summary may describe an earlier reading.</p>
      </main>`;
    this.shadowRoot.querySelector('iframe').src = this.config.zircon_url;
    this.shadowRoot.querySelector('#open-zircon').href = this.config.zircon_url;
    this.shadowRoot.querySelector('#fullscreen').addEventListener('click', async () => {
      const frame = this.shadowRoot.querySelector('.frame');
      try { await frame.requestFullscreen(); } catch { window.open(this.config.zircon_url, '_blank', 'noopener,noreferrer'); }
    });
    if (this.onReadingClick) this.shadowRoot.removeEventListener('click', this.onReadingClick);
    this.onReadingClick = event => {
      const element = event.target.closest('[data-entity]');
      if (!element?.dataset.entity) return;
      this.dispatchEvent(new CustomEvent('hass-more-info', {detail:{entityId:element.dataset.entity}, bubbles:true, composed:true}));
    };
    this.shadowRoot.addEventListener('click', this.onReadingClick);
  }
  readings(room, metrics) {
    return metrics.map(([key,label]) => `<button class="reading" data-entity="${entityId(room,key)}" aria-label="${label} details"><span>${label}</span><strong data-reading="${entityId(room,key)}">—</strong></button>`).join('');
  }
  update() {
    if (!this._hass || !this.config) return;
    const states = this._hass.states;
    const connection = this.shadowRoot.querySelector('#connection');
    const connected = this._hass.connected !== false;
    connection.dataset.active = String(connected);
    this.text('#connection span', connected ? 'HA connected' : 'Disconnected');
    const thinking = this.state('sensor.ai_inference_status');
    const active = thinking?.state === 'start thinking';
    this.shadowRoot.querySelector('#thinking').dataset.active = String(active);
    this.text('#thinking span', active ? 'Assessing' : thinking?.state === 'stop thinking' ? 'Idle' : 'Waiting');
    const summary = this.state('sensor.ai_summary_overall');
    this.text('#assessment', usable(summary) ? summary.state : 'Waiting for a home summary…');
    const age = this.age(summary?.attributes.ts);
    this.text('#summary-age', age.label + (age.stale && usable(summary) ? ' · Check freshness' : ''));
    this.shadowRoot.querySelector('#summary-age').dataset.stale = String(age.stale);
    this.text('#status-note', !connected ? 'Disconnected from Home Assistant. These are the last received readings.' : active ? 'New assessment in progress. Previous report shown.' : '');
    const presence = ROOMS.map(([room]) => this.state(entityId(room,'presence','binary_sensor'))).filter(usable);
    this.text('#occupied', presence.length ? `${presence.filter(e=>e.state==='on').length} / 8` : '—');
    this.text('#occupied-note', `${presence.length} of 8 presence sensors available`);
    for (const [key,prefix] of [['co2_ppm','co2'],['pm2_5_ugm3','pm']]) {
      const found = ROOMS.map(([room,label]) => ({entity:states[entityId(room,key)],label})).filter(x=>usable(x.entity) && Number.isFinite(Number(x.entity.state))).sort((a,b)=>Number(b.entity.state)-Number(a.entity.state));
      this.renderMetric(this.shadowRoot.querySelector(`#${prefix}`), found[0]?.entity.entity_id);
      this.text(`#${prefix}-room`, found.length ? found[0].label + (found.length<8 ? ` · ${found.length}/8 available` : '') : 'No available readings');
      const button = this.shadowRoot.querySelector(`#${prefix}-kpi`);
      button.dataset.entity = found[0]?.entity.entity_id || '';
      button.disabled = !found.length;
    }
    const windows = ROOMS.map(([room,label])=>({entity:states[entityId(room,'window_open','binary_sensor')],label})).filter(x=>x.entity);
    const availableWindows = windows.filter(x=>usable(x.entity));
    const open = availableWindows.filter(x=>x.entity.state==='on');
    this.text('#windows', availableWindows.length ? open.length : '—');
    this.text('#window-note', `${availableWindows.length}/${windows.length} monitored windows available`);
    const homeValue = (selector,room,key,on,off) => {const e=this.state(entityId(room,key,'binary_sensor'));this.text(selector, usable(e) ? e.state==='on' ? on : off : 'Unavailable');};
    homeValue('#anyone','home','anyone_home','Yes','No');
    // HA binary_sensor lock: on = unlocked, off = locked (inverted from demo locked boolean).
    homeValue('#door','home','front_door_locked','Unlocked','Locked');
    homeValue('#garage','garage','door_open','Open','Closed');
    homeValue('#motion','home','doorbell_motion','Detected','None');
    const all = ROOMS.flatMap(([room]) => [...METRICS.map(([key])=>states[entityId(room,key)]),states[entityId(room,'presence','binary_sensor')]]);
    this.text('#coverage', `${all.filter(usable).length} / 80 readings`);
    this.shadowRoot.querySelectorAll('[data-reading]').forEach(node=>{this.renderMetric(node,node.dataset.reading);});
    for (const [room,label,summaryKey] of ROOMS) {
      const root = this.shadowRoot.querySelector(`#room-${room}`);
      const e = this.state(entityId(room,'presence','binary_sensor'));
      root.querySelector('.presence').textContent = usable(e) ? e.state==='on' ? 'Occupied' : 'Empty' : 'Unknown';
      root.querySelector('.presence').dataset.active = String(usable(e) && e.state==='on');
      const assessment = this.state(`sensor.${summaryKey}_ai_summary`);
      root.querySelector('.room-assessment').textContent = usable(assessment) ? assessment.state : 'Waiting for a room summary…';
      root.querySelector('.room-age').textContent = usable(assessment) ? this.age(assessment.attributes.ts).label : '';
      const prefix = `intellithings_demo_${room}_`;
      const excluded = new Set([...METRICS.map(([key])=>key),'presence']);
      const deviceStates = Object.values(states).filter(x=>x.entity_id.split('.')[1]?.startsWith(prefix) && !excluded.has(x.entity_id.split('.')[1].slice(prefix.length)));
      root.querySelector('.devices').textContent = deviceStates.map(x=>{
        const name = (x.attributes.friendly_name || x.entity_id).replace(/^IntelliThings Demo /,'').replace(new RegExp('^'+label+' ', 'i'),'');
        let value = usable(x) ? x.state : 'Unavailable';
        if (usable(x) && ['window','garage_door','door'].includes(x.attributes.device_class)) value = x.state==='on' ? 'Open' : 'Closed';
        return `${name}: ${value}${x.attributes.unit_of_measurement ? ' '+x.attributes.unit_of_measurement : ''}`;
      }).join('\n');
      const request = this.state(`sensor.intellithings_intent_${room}`);
      root.querySelector('.request').hidden = !usable(request) || request.state==='No AI request recorded';
      root.querySelector('.request').textContent = usable(request) ? request.state + ' · Recorded request; not proof of a device change.' : '';
    }
  }
}
if (!customElements.get('intellithings-live')) customElements.define('intellithings-live', IntelliThingsLive);
window.customCards = window.customCards || [];
window.customCards.push({type:'intellithings-live', name:'IntelliThings Live', description:'Live home overview with a tall Zircon floorplan and room readings.'});
