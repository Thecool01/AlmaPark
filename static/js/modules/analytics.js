// Charts for the analytics dashboard. Data comes from json_script tags.
(function () {
  if (typeof Chart === 'undefined') return;
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  const read = (id) => {
    const el = document.getElementById(id);
    return el ? JSON.parse(el.textContent) : null;
  };
  const percentAxis = { scales: { y: { min: 0, max: 100 } }, plugins: { legend: { display: false } } };

  const profile = read('profile-data') || [];
  const hour = document.getElementById('hour-chart');
  if (hour) {
    new Chart(hour, {
      type: 'line',
      data: { labels: profile.map((_, h) => `${h}:00`), datasets: [{ label: '%', data: profile, fill: true, tension: 0.35, borderColor: '#176b55', backgroundColor: 'rgba(23,107,85,.15)' }] },
      options: percentAxis,
    });
  }
  const bar = (id, labels, values, colors) => {
    const el = document.getElementById(id);
    if (!el) return;
    new Chart(el, { type: 'bar', data: { labels: read(labels), datasets: [{ label: '%', data: read(values), backgroundColor: colors }] }, options: percentAxis });
  };
  bar('type-chart', 'type-labels', 'type-values', ['#176b55', '#0aa2c0', '#e0a800']);
  bar('district-chart', 'district-labels', 'district-values', '#176b55');

  const sources = document.getElementById('source-chart');
  if (sources) {
    new Chart(sources, {
      type: 'doughnut',
      data: { labels: read('source-labels'), datasets: [{ data: read('source-values'), backgroundColor: ['#176b55', '#0aa2c0', '#adb5bd'] }] },
    });
  }
})();
