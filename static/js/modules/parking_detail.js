// Live spot grid + report panel + hourly chart on the parking page.
function mountParkingDetail() {
  let interval, chart;
  const controller = new AbortController();
  const grid = document.getElementById('spots');
  if (grid) {
    const canReport = grid.dataset.canReport === '1';
    const canReserve = grid.dataset.canReserve === '1';
    const form = document.getElementById('report-form');
    const icons = { DISABLED: ' ♿', EV: ' ⚡', REGULAR: '' };
    let selectedId = null; // the spot the driver pressed; kept across the 3-second refresh

    // Driver chose a spot: fill the reservation form with exactly this spot.
    function selectForReservation(s) {
      const reserveForm = document.getElementById('reserve-form');
      if (!reserveForm) return;
      const free = s.state === 'free';
      reserveForm.querySelector('input[name="spot_id"]').value = free ? s.id : '';
      document.getElementById('reserve-number').textContent = s.number;
      document.getElementById('reserve-type').textContent = (icons[s.type] || '').trim();
      document.getElementById('reserve-selected').hidden = false;
      document.getElementById('reserve-disabled-note').hidden = s.type !== 'DISABLED';
      document.getElementById('reserve-button').disabled = !free;
      const hint = document.getElementById('reserve-hint');
      if (hint) hint.hidden = free;
    }

    function render(spots) {
      grid.replaceChildren();
      for (const s of spots) {
        const el = document.createElement(canReport ? 'button' : 'div');
        el.className = `spot ${s.state}` + (s.id === selectedId ? ' selected' : '');
        el.textContent = s.number + (icons[s.type] || '');
        if (canReport) {
          el.type = 'button';
          el.addEventListener('click', () => {
            selectedId = s.id;
            for (const other of grid.querySelectorAll('.spot.selected')) other.classList.remove('selected');
            el.classList.add('selected');
            form.action = grid.dataset.reportUrl.replace('/0/', `/${s.id}/`);
            document.getElementById('report-number').textContent = s.number;
            form.hidden = false;
            if (canReserve) selectForReservation(s);
          });
        }
        if (s.id === selectedId && canReserve) selectForReservation(s); // state may change while selected
        grid.appendChild(el);
      }
    }

    async function load() {
      try {
        const res = await fetch(grid.dataset.apiUrl, { signal: controller.signal, headers: { Accept: 'application/json' } });
        if (!res.ok) return;
        const data = await res.json();
        document.getElementById('free-count').textContent = data.free;
        render(data.spots);
      } catch (e) { /* keep last state */ }
    }
    load();
    interval = setInterval(load, 3000);
  }

  // Barrier-counter parkings: only the number of free spots is refreshed.
  const counter = document.getElementById('free-count');
  if (!grid && counter && counter.dataset.apiUrl) {
    interval = setInterval(async () => {
      try {
        const res = await fetch(counter.dataset.apiUrl, { signal: controller.signal, headers: { Accept: 'application/json' } });
        if (res.ok) counter.textContent = (await res.json()).free;
      } catch (e) { /* keep last value */ }
    }, 5000);
  }

  const chartEl = document.getElementById('profile-chart');
  const dataEl = document.getElementById('profile-data');
  if (chartEl && dataEl && typeof Chart !== 'undefined') {
    const profile = JSON.parse(dataEl.textContent);
    const nowHour = new Date().getHours();
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    chart = new Chart(chartEl, {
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
  return () => {
    controller.abort();
    clearInterval(interval);
    chart?.destroy();
  };
}
if (document.getElementById('free-count')) mountParkingDetail();
