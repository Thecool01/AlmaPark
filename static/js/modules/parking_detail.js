// Live spot grid + report panel + hourly chart on the parking page.
(function () {
  const grid = document.getElementById('spots');
  if (grid) {
    const canReport = grid.dataset.canReport === '1';
    const form = document.getElementById('report-form');
    const icons = { DISABLED: ' ♿', EV: ' ⚡', REGULAR: '' };

    function render(spots) {
      grid.replaceChildren();
      for (const s of spots) {
        const el = document.createElement(canReport ? 'button' : 'div');
        el.className = `spot ${s.state}`;
        el.textContent = s.number + (icons[s.type] || '');
        if (canReport) {
          el.type = 'button';
          el.addEventListener('click', () => {
            form.action = grid.dataset.reportUrl.replace('/0/', `/${s.id}/`);
            document.getElementById('report-number').textContent = s.number;
            form.hidden = false;
          });
        }
        grid.appendChild(el);
      }
    }

    async function load() {
      try {
        const res = await fetch(grid.dataset.apiUrl, { headers: { Accept: 'application/json' } });
        if (!res.ok) return;
        const data = await res.json();
        document.getElementById('free-count').textContent = data.free;
        render(data.spots);
      } catch (e) { /* keep last state */ }
    }
    load();
    setInterval(load, 3000);
  }

  const chartEl = document.getElementById('profile-chart');
  const dataEl = document.getElementById('profile-data');
  if (chartEl && dataEl && typeof Chart !== 'undefined') {
    const profile = JSON.parse(dataEl.textContent);
    const nowHour = new Date().getHours();
    new Chart(chartEl, {
      type: 'bar',
      data: {
        labels: profile.map((_, h) => `${h}:00`),
        datasets: [{
          label: chartEl.dataset.label,
          data: profile,
          backgroundColor: profile.map((v, h) => (h === nowHour ? '#0b5ed7' : v > 80 ? '#dc3545' : v > 50 ? '#e0a800' : '#198754')),
        }],
      },
      options: { scales: { y: { min: 0, max: 100 } }, plugins: { legend: { display: false } } },
    });
  }
})();
