(() => {
  const rows = [...document.querySelectorAll('#mine tr[data-id]')];
  const nav = document.querySelectorAll('.op-sidebar nav a');
  function activate() {
    for (const link of nav) {
      if (link.pathname === location.pathname && link.hash === location.hash) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
  }
  activate();
  window.addEventListener('hashchange', activate);

  // Reuse the city map's refresh. Only server-authorized rows contribute to totals.
  document.getElementById('map').addEventListener('parkingsupdated', event => {
    const data = new Map(event.detail.map(p => [String(p.id), p]));
    if (rows.some(row => !data.has(row.dataset.id))) return;
    for (const count of document.querySelectorAll('[data-count]')) {
      count.textContent = rows.reduce((sum, row) => sum + data.get(row.dataset.id)[count.dataset.count], 0);
    }
    for (const row of rows) {
      const p = data.get(row.dataset.id);
      for (const cell of row.querySelectorAll('[data-value]')) cell.textContent = p[cell.dataset.value];
    }
    for (const row of document.querySelectorAll('[data-city]')) {
      const p = data.get(row.dataset.city);
      if (!p) continue;
      row.cells[3].textContent = p.free + ' / ' + p.total;
      row.cells[4].textContent = p.occupied;
      row.cells[5].textContent = p.reserved;
      row.cells[6].textContent = (p.total ? Math.round(100 * (1 - p.free / p.total)) : 0) + '%';
    }
  });

  if (rows.length && typeof L !== 'undefined') {
    const map = L.map('op-map', { scrollWheelZoom:false, zoomControl:false });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom:19, attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      referrerPolicy:'strict-origin-when-cross-origin'
    }).addTo(map);
    const points = rows.map(row => L.latLng(Number(row.dataset.lat), Number(row.dataset.lng)));
    map.fitBounds(points, { padding:[32,40], maxZoom:17 });
    const pins = L.layerGroup().addTo(map);
    function drawPins() {
      pins.clearLayers();
      const groups = [];
      points.forEach((point, i) => {
        const pixel = map.latLngToLayerPoint(point);
        const nearby = groups.find(group => group.pixel.distanceTo(pixel) < 32);
        if (nearby) nearby.members.push(rows[i]);
        else groups.push({ pixel, point, members:[rows[i]] });
      });
      for (const { point, members } of groups) {
        const links = document.createElement('div');
        for (const row of members) {
          const link = document.createElement('a');
          link.href = row.querySelector('a').href;
          link.textContent = row.querySelector('strong').textContent;
          links.append(link);
        }
        const marker = L.marker(point, {
          title:[...links.children].map(link => link.textContent).join(' / '),
          icon:L.divIcon({ className:'op-pin', html:'<b>' + (members.length > 1 ? members.length : 'P') + '</b>',
            iconSize:[30,30], iconAnchor:[15,15] })
        }).addTo(pins);
        if (members.length > 1) marker.bindPopup(links);
        else marker.on('click', () => location.assign(links.firstChild.href));
      }
    }
    drawPins();
    map.on('zoomend', drawPins);
  }

  const canvas = document.getElementById('op-chart');
  if (!canvas || typeof Chart === 'undefined') return;
  const series = JSON.parse(document.getElementById('load-data').textContent);
  const fill = canvas.getContext('2d').createLinearGradient(0,0,0,220);
  fill.addColorStop(0,'rgba(37,99,235,.48)');
  fill.addColorStop(1,'rgba(37,99,235,.025)');
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  new Chart(canvas, {
    type:'line',
    data:{ labels:series.labels, datasets:[{
      label:canvas.dataset.label, data:series.values, borderColor:'#215df1', borderWidth:3,
      backgroundColor:fill, fill:true, cubicInterpolationMode:'monotone', pointRadius:2, pointHoverRadius:5
    }] },
    options:{
      maintainAspectRatio:false, animation:!matchMedia('(prefers-reduced-motion: reduce)').matches,
      interaction:{ intersect:false, mode:'index' },
      plugins:{ legend:{ display:false }, tooltip:{ callbacks:{ label:ctx => ctx.dataset.label + ' · ' + ctx.raw + '%' } } },
      scales:{
        y:{ min:0, max:100, ticks:{ stepSize:20, callback:value => value + '%' } },
        x:{ grid:{ display:false }, ticks:{ maxRotation:0, maxTicksLimit:8 } }
      }
    }
  });
})();