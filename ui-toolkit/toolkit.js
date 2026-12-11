/* Plain browser helpers. All untrusted content is inserted as text. */
(() => {
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  function fadeText(node, text) {
    if (node.textContent === String(text)) return;
    node.getAnimations().forEach(animation => animation.cancel());
    node.textContent = text;
    if (!reduced()) node.animate([{opacity:0},{opacity:1}], {duration:420,easing:'ease-out'});
  }
  function easternTime(iso) {
    // Reject an undated/timezone-less value rather than guess the source zone.
    if (typeof iso !== 'string' || !/(Z|[+-]\d{2}:\d{2})$/.test(iso)) return '';
    const date = new Date(iso);
    return Number.isNaN(date.getTime()) ? '' : new Intl.DateTimeFormat('en-US', {
      timeZone:'America/New_York',hour:'numeric',minute:'2-digit',timeZoneName:'short'
    }).format(date);
  }
  function actionIcon(text) {
    const target = String(text).split('→').at(-1).trim().toLowerCase();
    return /temperature|°[cf]/i.test(text) ? 'speed' : /^(on|open|unlocked)$/.test(target)
      ? 'toggle_on' : /^(off|closed|locked)$/.test(target) ? 'toggle_off' : 'tune';
  }
  window.IntelliThingsUI = Object.freeze({fadeText,easternTime,actionIcon});
})();
