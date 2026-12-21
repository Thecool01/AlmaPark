// Live map: loads /api/parkings/ every 5 seconds and colours markers by free share.
(function () {
  const mapEl = document.getElementById('map');
  if (!mapEl || typeof L === 'undefined') return;
  const T = mapEl.dataset;
  const filters = document.getElementById('map-filters');
  const list = document.getElementById('parking-list');
  const map = L.map('map').setView([43.238, 76.92], 12);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, attribution: '&copy; OpenStreetMap contributors',
  }).addTo(map);
  const markers = {};

  const color = (p) => {
    const share = p.total ? p.free / p.total : 0;
    return share > 0.3 ? '#198754' : share >= 0.1 ? '#e0a800' : '#dc3545';
  };

  // Build popup with DOM nodes (no innerHTML with data -> no XSS).
  function popup(p) {
    const box = document.createElement('div');
    const title = document.createElement('strong');
    title.textContent = p.name;
    const info = document.createElement('div');
    info.textContent = `${p.address} · ${p.type_label} · ${p.price} ${T.labelHour}`;
    const free = document.createElement('div');
    free.textContent = `${p.free} ${T.labelFree} ${T.labelOf} ${p.total}`;
    free.style.color = color(p);
    free.style.fontWeight = '700';
    const link = document.createElement('a');
    link.href = p.url;
    link.textContent = `${T.labelOpen} →`;
    box.append(title, info, free, link);
    return box;
  }

  function listItem(p) {
    const item = document.createElement('button');
    item.type = 'button';
    item.className = 'parking-item';
    const name = document.createElement('span');
    name.textContent = `${p.name} · ${p.district}`;
    const badge = document.createElement('span');
    badge.className = 'free-badge';
    badge.style.background = color(p);
    badge.textContent = `${p.free}/${p.total}`;
    item.append(name, badge);
    item.addEventListener('click', () => {
      map.setView([p.lat, p.lng], 16);
      markers[p.id].openPopup();
    });
    return item;
  }

  async function refresh() {
    const params = new URLSearchParams(new FormData(filters));
    params.set('sort', 'free');
    try {
      const res = await fetch(`${T.apiUrl}?${params}`, { headers: { Accept: 'application/json' } });
      if (!res.ok) return;
      const { parkings } = await res.json();
      const seen = new Set();
      list.replaceChildren();
      for (const p of parkings) {
        seen.add(p.id);
        const style = { radius: 9 + Math.min(p.total, 50) / 5, color: '#fff', weight: 2, fillColor: color(p), fillOpacity: 0.9 };
        if (markers[p.id]) markers[p.id].setStyle(style).setPopupContent(popup(p));
        else markers[p.id] = L.circleMarker([p.lat, p.lng], style).addTo(map).bindPopup(popup(p));
        list.appendChild(listItem(p));
      }
      for (const id of Object.keys(markers)) {
        if (!seen.has(Number(id))) { map.removeLayer(markers[id]); delete markers[id]; }
      }
    } catch (e) { /* offline: keep the last state */ }
  }

  let timer;
  filters.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(refresh, 300); });
  filters.addEventListener('submit', (e) => { e.preventDefault(); refresh(); });
  refresh();
  setInterval(refresh, 5000);
})();
