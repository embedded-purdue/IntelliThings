/* Label the native floating cards for scoped demo layout tweaks. No HA credentials or writes. */
(() => {
  function refresh() {
    document.querySelectorAll('.css-lq8mad').forEach(card => {
      const text = card.firstElementChild?.textContent || '';
      const rooms = ['Master bedroom', 'Second bedroom', 'Living room', 'Kitchen', 'Bathroom', 'Garage', 'Office', 'Laundry'];
      const room = rooms.find(name => text.startsWith(name + ' ·'));
      card.dataset.demoRoom = room ? room.toLowerCase().replaceAll(' ', '-') :
        (text.startsWith('Home AI') || text.startsWith('AI thinking') ? 'home' : 'device');
      card.dataset.emptyRequest = String(card.lastElementChild?.textContent === 'No AI request recorded');
    });
  }
  let queued = false;
  new MutationObserver(() => {
    if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; refresh(); }); }
  }).observe(document.body, {childList: true, subtree: true, characterData: true});
  refresh();
})();
