// Operator cabinet: switch a spot free/occupied without reloading the page
// (the page used to reload and jump to the top after every click).
(function () {
  const grid = document.getElementById('operator-spots');
  if (!grid) return;
  const errorBox = document.getElementById('spot-error');

  grid.addEventListener('submit', async (event) => {
    const form = event.target.closest('form.spot-toggle');
    if (!form) return;
    event.preventDefault();
    const button = form.querySelector('button');
    const statusInput = form.querySelector('input[name="status"]');
    button.disabled = true;
    try {
      const res = await fetch(form.action, {
        method: 'POST',
        body: new FormData(form),
        headers: { Accept: 'application/json' },
        credentials: 'same-origin',
      });
      const data = await res.json();
      if (!data.ok) {
        errorBox.textContent = data.message || '';
        errorBox.hidden = false;
        return;
      }
      errorBox.hidden = true;
      button.className = `spot ${data.state}`;
      button.title = data.state;
      statusInput.value = data.state === 'occupied' ? 'free' : 'occupied';
      for (const key of ['free', 'occupied', 'reserved', 'total']) {
        const el = document.querySelector(`[data-count="${key}"]`);
        if (el) el.textContent = data[key];
      }
    } catch (e) {
      form.submit(); // fall back to the normal form post
    } finally {
      button.disabled = false;
    }
  });
})();
