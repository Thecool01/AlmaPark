// Live parking map. Each parking is a label "price ₸/h · free spots" (like paid zones in 2GIS).
// Driver mode: search results replace the "Recent parkings" list while a search/filter is active.
// Operator mode: all parkings on the map, the full list is rendered by the server.
(function () {
  const mapEl = document.getElementById('map');
  if (!mapEl || typeof L === 'undefined') return;
  const T = mapEl.dataset;
  const filters = document.getElementById('map-filters');
  const list = document.getElementById('parking-list');
  const resultsBlock = document.getElementById('results-block');
  const recentBlock = document.getElementById('recent-block');
  const map = L.map('map').setView([43.238, 76.92], 12);
  // OSM tile policy requires a Referer; cross-origin tile requests send only the site origin.
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    referrerPolicy: 'strict-origin-when-cross-origin',
  }).addTo(map);
  const markers = {};
  const driver = document.getElementById('drawer') ? setupDriver(map, mapEl) : null;
  if (driver) {
    const mobile = window.innerWidth <= 960;
    map.setView(mobile ? [43.245, 76.94] : [43.24, 76.937], mobile ? 14 : 13, { animate: false });
  }

  const level = (p) => {
    const share = p.total ? p.free / p.total : 0;
    return share > 0.3 ? 'green' : share >= 0.1 ? 'yellow' : 'red';
  };
  const price = (p) => (p.price > 0 ? `${Math.round(p.price)} ${T.labelHour}` : T.labelNoCharge);

  // All page text is set with textContent, never innerHTML (data comes from the database).
  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  // Zoomed out: compact pin with the free count only, so labels do not overlap.
  // Zoomed in (14+): full label "price ₸/h | free".
  const DETAIL_ZOOM = 14;
  function pinIcon(p) {
    const compact = map.getZoom() < (driver ? 13 : DETAIL_ZOOM);
    const pin = el('div', `price-pin ${level(p)}${p.covered ? ' covered' : ''}${compact ? ' compact' : ''}`);
    if (!compact) pin.append(el('span', 'price', price(p)));
    pin.append(el('span', 'free', String(p.free)));
    pin.title = `${p.name}: ${price(p)}, ${p.free} ${T.labelFree}`;
    return L.divIcon({ className: 'price-pin-wrap', html: pin, iconSize: null });
  }
  let lastData = [];

  function popup(p) {
    const box = el('div');
    const free = el('div', `popup-free ${level(p)}`, `${p.free} ${T.labelFree} ${T.labelOf} ${p.total}`);
    const link = el('a', '', `${T.labelOpen} →`);
    link.href = p.url;
    box.append(el('strong', '', p.name), el('div', '', p.address),
      el('div', '', `${p.type_label}${p.covered ? ' · ' + T.labelCovered : ''} · ${price(p)} · ${p.opening_hours}`),
      free, link);
    return box;
  }

  function listItem(p) {
    const item = el('a', 'parking-item');
    item.href = p.url;
    const text = el('span', '', p.name);
    text.append(el('br'), el('small', 'muted', `${p.address} · ${price(p)}`));
    item.append(text, el('span', `free-badge ${level(p)}`, String(p.free)));
    item.addEventListener('mouseenter', () => markers[p.id] && markers[p.id].openPopup());
    return item;
  }

  function searchActive() {
    if (!filters) return false;
    const data = new FormData(filters);
    return [...data.entries()].some(([, v]) => String(v).trim() !== '');
  }

  let sequence = 0;
  async function refresh() {
    const params = filters && !driver?.isAccount() ? new URLSearchParams(new FormData(filters)) : new URLSearchParams();
    if (!params.has('sort')) params.set('sort', 'free');
    const seq = ++sequence;
    try {
      const res = await fetch(`${T.apiUrl}?${params}`, { headers: { Accept: 'application/json' } });
      if (!res.ok) throw new Error();
      const { parkings } = await res.json();
      if (seq !== sequence) return;
      if (mapEl.dataset.mode === 'operator') {
        mapEl.dispatchEvent(new CustomEvent('parkingsupdated', { detail: parkings }));
      }
      lastData = parkings;
      const seen = new Set();
      for (const p of parkings) {
        seen.add(p.id);
        let marker = markers[p.id];
        if (!marker) {
          marker = markers[p.id] = L.marker([p.lat, p.lng], { icon: pinIcon(p), title: p.name }).addTo(map);
          if (driver) {
            marker.on('click', () => driver.open(marker.parking));
            marker.on('keydown', ({ originalEvent }) => {
              if (originalEvent.key === 'Enter' || originalEvent.key === ' ') {
                L.DomEvent.stop(originalEvent);
                driver.open(marker.parking);
              }
            });
          } else marker.bindPopup(popup(p));
        } else {
          marker.setIcon(pinIcon(p));
          if (!driver) marker.setPopupContent(popup(p));
        }
        marker.parking = p;
      }
      for (const id of Object.keys(markers)) {
        if (!seen.has(Number(id))) { map.removeLayer(markers[id]); delete markers[id]; }
      }
      if (driver) {
        list.inert = false;
        driver.render(parkings, markers);
        if (driver.isAccount()) return;
        const query = filters.elements.q.value.trim();
        if (query && query !== lastFitted && parkings.length && !driver.active()) {
          map.fitBounds(parkings.map(p => [p.lat, p.lng]), { maxZoom: 16, animate: !matchMedia('(prefers-reduced-motion: reduce)').matches, ...driver.padding() });
        }
        lastFitted = query;
      } else if (list) {
        const active = searchActive();
        resultsBlock.hidden = !active;
        recentBlock.hidden = active;
        if (active) {
          list.replaceChildren(...parkings.slice(0, 30).map(listItem));
          const query = filters.querySelector('[name=q]').value.trim();
          if (query && query !== lastFitted && parkings.length) {
            lastFitted = query;
            map.fitBounds(L.latLngBounds(parkings.map((p) => [p.lat, p.lng])), { maxZoom: 16, padding: [40, 40] });
          }
          if (!parkings.length) list.append(el('p', 'muted', T.labelNothing));
        }
      }
    } catch (e) {
      if (seq === sequence && driver) {
        list.inert = false;
        driver.offline();
      }
    }
  }

  let lastFitted = '';
  map.on('zoomend', () => {
    for (const p of lastData) if (markers[p.id]) markers[p.id].setIcon(pinIcon(p));
    driver?.highlight();
  });

  let timer;
  if (filters) {
    filters.addEventListener('sectionchange', refresh);
    filters.addEventListener('reset', () => setTimeout(refresh));
    filters.addEventListener('input', () => {
      // Don't let a fast tap open a previous result while a new query is pending.
      if (driver) {
        sequence++;
        list.inert = true;
      }
      clearTimeout(timer);
      timer = setTimeout(refresh, 300);
    });
    filters.addEventListener('submit', (e) => { e.preventDefault(); refresh(); });
  }
  refresh();
  setInterval(refresh, 5000);
})();
