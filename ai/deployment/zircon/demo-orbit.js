/* Idle-only camera rotation. The version-checked renderer calls step() at 50ms. */
(() => {
  if (!location.pathname.includes('/viewer/')) return;
  const IDLE_MS = 30000, DEGREES_PER_SECOND = 2;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let paused = reduced.matches, lastActivity = performance.now(), lastStep = lastActivity;
  let held = false, rotating = false;
  const root = document.createElement('div');
  root.className = 'intellithings-overlay demo-orbit-control';
  const button = document.createElement('button');
  button.type = 'button'; root.append(button); document.body.append(root);
  function label() {
    button.textContent = paused ? 'Auto orbit · paused' : rotating ? 'Auto orbit · rotating' : 'Auto orbit · waiting';
    button.setAttribute('aria-pressed', String(!paused));
    button.title = 'Slow rotation after 30 seconds idle. Select to pause or enable.';
  }
  function activity() {
    lastActivity = lastStep = performance.now();
    if (rotating) { rotating = false; label(); }
  }
  for (const event of ['pointermove', 'wheel', 'keydown', 'touchstart', 'focusin'])
    window.addEventListener(event, activity, {capture:true, passive:true});
  window.addEventListener('pointerdown', () => { held = true; activity(); }, {capture:true, passive:true});
  for (const event of ['pointerup', 'pointercancel', 'blur'])
    window.addEventListener(event, () => { held = false; activity(); }, {capture:true, passive:true});
  document.addEventListener('visibilitychange', activity);
  reduced.addEventListener('change', () => { if (reduced.matches) paused = true; activity(); label(); });
  button.addEventListener('click', () => { paused = !paused; activity(); label(); });
  window.intellithingsIdleOrbit = {
    step() {
      const now = performance.now(), elapsed = Math.min(100, now - lastStep);
      lastStep = now;
      // Keep selected native inspectors and dialogs stationary while being read.
      const inspecting = [...document.querySelectorAll('[data-demo-docked]')]
        .some(wrapper => !wrapper.querySelector('.css-lq8mad'));
      if (paused || document.hidden || held || inspecting || document.querySelector('[role=dialog]')) {
        lastActivity = now;
        if (rotating) { rotating = false; label(); }
        return 0;
      }
      if (now - lastActivity < IDLE_MS) return 0;
      if (!rotating) { rotating = true; label(); }
      return elapsed * DEGREES_PER_SECOND / 1000;
    }
  };
  label();
})();
