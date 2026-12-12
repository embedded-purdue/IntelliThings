/* Idle-only camera rotation. The version-checked renderer calls step() on each animation frame. */
(() => {
  if (!location.pathname.includes('/viewer/')) return;
  const IDLE_MS = 5000, DEGREES_PER_SECOND = 2;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let lastActivity = performance.now(), lastStep = lastActivity;
  let held = false;
  function activity() {
    lastActivity = lastStep = performance.now();
  }
  for (const event of ['pointermove', 'wheel', 'keydown', 'touchstart', 'focusin'])
    window.addEventListener(event, activity, {capture:true, passive:true});
  window.addEventListener('pointerdown', () => { held = true; activity(); }, {capture:true, passive:true});
  for (const event of ['pointerup', 'pointercancel', 'blur'])
    window.addEventListener(event, () => { held = false; activity(); }, {capture:true, passive:true});
  document.addEventListener('visibilitychange', activity);
  reduced.addEventListener('change', activity);
  window.intellithingsIdleOrbit = {
    step() {
      const now = performance.now(), elapsed = Math.min(100, now - lastStep);
      lastStep = now;
      // Keep selected native inspectors and dialogs stationary while being read.
      const inspecting = [...document.querySelectorAll('[data-demo-docked]')]
        .some(wrapper => !wrapper.querySelector('.css-lq8mad'));
      if (reduced.matches || document.hidden || held || inspecting || document.querySelector('[role=dialog]')) {
        lastActivity = now;
        return 0;
      }
      if (now - lastActivity < IDLE_MS) return 0;
      const ramp = Math.min(1, (now - lastActivity - IDLE_MS) / 1200);
      return elapsed * DEGREES_PER_SECOND * ramp / 1000;
    }
  };
  // Animate only scalar heat samples, preserving their spatial coordinates and
  // actual HA values. A changed sample layout takes the native immediate path.
  const transitions = new WeakMap();
  window.intellithingsHeatmapTransition = (previous, next) => {
    if (!previous || !next || previous === next || transitions.has(next)) return;
    const from = previous.image?.data, target = next.image?.data;
    if (!from || !target || from.length !== target.length || reduced.matches) return;
    for (let i=0; i<target.length; i++) if (i%4 !== 3 && from[i] !== target[i]) return;
    const start = from.slice(), end = target.slice();
    if (start.every((v,i) => v === end[i])) return;
    const prior = transitions.get(previous); if (prior) cancelAnimationFrame(prior.frame);
    const animation = {frame:0, started:performance.now()}; transitions.set(next, animation);
    target.set(start); next.needsUpdate = true;
    const tick = now => {
      const t = reduced.matches ? 1 : Math.min(1, (now-animation.started)/1600);
      const ease = t*t*(3-2*t);
      for (let i=3;i<target.length;i+=4) target[i]=start[i]+(end[i]-start[i])*ease;
      next.needsUpdate=true; window.intellithingsInvalidate?.();
      if (t<1) animation.frame=requestAnimationFrame(tick);
    };
    next.addEventListener('dispose', () => cancelAnimationFrame(animation.frame));
    animation.frame=requestAnimationFrame(tick);
  };
})();
