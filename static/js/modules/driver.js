function setupDriver(map, mapEl) {
  const get = id => document.getElementById(id);
  const labels = mapEl.dataset;
  const photos = JSON.parse(get('photos').textContent);
  const recent = JSON.parse(get('recent-ids').textContent);
  const selected = get('selected');
  const browse = get('browse');
  const collapse = get('collapse');
  let current, markers = {}, cleanup, request, origin, previousFocus;

  map.zoomControl.setPosition('bottomright');
  function toggle(hidden) {
    get('drawer').hidden = hidden;
    collapse.setAttribute('aria-expanded', String(!hidden));
    collapse.textContent = hidden ? '›' : '‹';
    map.invalidateSize();
  }
  collapse.onclick = () => toggle(!get('drawer').hidden);

  const candidates = [];
  for (let row = -6; row <= 6; row++) {
    for (let col = -5; col <= 5; col++) {
      candidates.push([col * 32, row * 36]);
    }
  }
  candidates.sort(([a,b], [c,d]) => a*a + b*b - c*c - d*d);

  // Keep coordinates fixed. Offset overlapping labels and draw a leader back to the pin.
  function positionLabels() {
    const used = [];
    const pins = Object.values(markers).sort((a, b) =>
      Number(b.parking.id === current?.id) - Number(a.parking.id === current?.id));
    for (const marker of pins) {
      const label = marker.getElement()?.querySelector('.price-pin');
      if (!label) continue;
      const { x, y } = map.latLngToLayerPoint(marker.getLatLng());
      const width = label.offsetWidth;
      const [dx, dy] = candidates.find(([u, v]) => used.every(other =>
        Math.abs(x + u - other.x) > (width + other.width) / 2 + 5 ||
        Math.abs(y + v - other.y) >= 35)) || [0, 0];
      used.push({ x: x + dx, y: y + dy, width });
      label.style.translate = dx + 'px ' + dy + 'px';
      const root = marker.getElement();
      root.style.setProperty('--leader', Math.hypot(dx, dy) + 'px');
      root.style.setProperty('--angle', Math.atan2(dy, dx) + 'rad');
    }
  }

  function highlight() {
    positionLabels();
    for (const marker of Object.values(markers)) {
      const active = marker.parking.id === current?.id;
      marker.getElement()?.classList.toggle('chosen', active);
      marker.setZIndexOffset(active ? 1000 : 0);
    }
  }

  function close() {
    request?.abort();
    cleanup?.();
    cleanup = null;
    current = null;
    selected.replaceChildren();
    selected.hidden = true;
    browse.hidden = isAccount();
    highlight();
    if (origin) map.setView(origin.center, origin.zoom, { animate: false });
    origin = null;
    previousFocus?.focus({ preventScroll: true });
  }

  function showPhoto() {
    const title = selected.querySelector('h1');
    const photo = photos[title.textContent.trim()];
    if (!photo?.url) return;
    const figure = document.createElement('figure');
    figure.className = 'place-photo';
    const image = new Image();
    image.alt = title.textContent;
    image.onerror = () => figure.remove();
    image.src = photo.url;
    figure.append(image);
    if (photo.credit) {
      const credit = photo.credit;
      const caption = document.createElement('figcaption');
      const source = document.createElement('a');
      source.href = credit.source;
      source.title = credit.title;
      source.textContent = credit.author;
      const license = document.createElement('a');
      license.href = credit.terms;
      license.textContent = credit.license;
      for (const link of [source, license]) {
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
      }
      caption.append(labels.photo + ' · ', source, ' · ', license);
      figure.append(caption);
    }
    title.before(figure);
  }

  async function open(p, push = true) {
    request?.abort();
    const controller = request = new AbortController();
    try {
      const response = await fetch(p.url + '?panel=1', { signal: controller.signal });
      if (!response.ok) throw new Error();
      const fragment = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (controller.signal.aborted) return;
      if (!fragment.getElementById('back-list')) throw new Error();
      if (!current) {
        origin = { center: map.getCenter(), zoom: map.getZoom() };
        previousFocus = document.activeElement;
      }
      cleanup?.();
      current = p;
      if (push) {
        const url = new URL(location.href);
        url.searchParams.set('parking', p.id);
        history[history.state?.parking ? 'replaceState' : 'pushState']({ parking: p.id }, '', url);
      }
      recent.splice(0, recent.length, p.id, ...recent.filter(id => id !== p.id).slice(0, 4));
      toggle(false);
      browse.hidden = true;
      account.hidden = true;
      selected.hidden = false;
      selected.replaceChildren(...fragment.body.children);
      showPhoto();

      get('back-list').onclick = () => history.state?.parking ? history.back() : navigate(section, 'replaceState');
      get('back-list').focus({ preventScroll: true });
      selected.scrollTop = 0;
      for (const button of selected.querySelectorAll('[data-tab]')) {
        button.onclick = () => {
          for (const tab of selected.querySelectorAll('[data-tab]'))
            tab.setAttribute('aria-pressed', String(tab === button));
          for (const page of selected.querySelectorAll('[data-page]'))
            page.hidden = page.dataset.page !== button.dataset.tab;
        };
      }
      selected.querySelector('[data-tab]').click();
      const favorite = get('favorite');
      if (favorite) favorite.onsubmit = async event => {
        event.preventDefault();
        const button = favorite.querySelector('button');
        button.disabled = true;
        try {
          const response = await fetch(favorite.action, {
            method: 'POST', body: new FormData(favorite), headers: { Accept: 'application/json' }
          });
          if (!response.ok) throw new Error();
          button.textContent = (await response.json()).label;
          if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
            button.animate([{ scale:'1' }, { scale:'1.055' }, { scale:'1' }], { duration:260 });
          }
        } catch {
          button.textContent = labels.error;
        } finally {
          button.disabled = false;
        }
      };
      cleanup = mountParkingDetail();
      highlight();
      const zoom = Math.max(map.getZoom(), 15);
      if (!mobile.detail(p, zoom)) map.setView([p.lat, p.lng], zoom, { animate: !matchMedia('(prefers-reduced-motion: reduce)').matches });
    } catch (e) {
      if (!controller.signal.aborted) location.assign(p.url);
    }
  }

  function card(p) {
    const link = document.createElement('a');
    link.className = 'result';
    link.href = p.url;
    link.onclick = e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      open(p);
    };
    const photo = photos[p.name];
    const thumb = document.createElement('span');
    thumb.className = 'thumbnail';
    thumb.textContent = photo?.key || 'P';
    if (photo?.url) {
      const img = new Image();
      img.alt = '';
      img.loading = 'lazy';
      img.src = photo.url;
      img.onerror = () => img.remove();
      thumb.append(img);
    }
    const info = document.createElement('span');
    const name = document.createElement('strong');
    const [place, zone] = p.name.split(' — ');
    name.textContent = place;
    const address = document.createElement('small');
    address.textContent = [zone, p.address].filter(Boolean).join(' · ');
    const stats = document.createElement('b');
    stats.textContent = p.price ? Math.round(p.price) + ' ' + labels.labelHour : labels.labelNoCharge;
    const free = document.createElement('span');
    free.className = !p.free ? 'full' : p.free / p.total < .3 ? 'low' : 'available';
    free.textContent = ' · ' + p.free + ' ' + labels.labelFree;
    stats.append(free);
    info.append(name, address, stats);
    link.append(thumb, info);
    return link;
  }

  let initial = true;
  function render(items, pins) {
    markers = pins;
    if (initial) {
      initial = false;
      const id = new URL(location.href).searchParams.get('parking');
      if (pins[id]?.parking && !isAccount() && !current && !request) open(pins[id].parking, false);
    }
    highlight();
    get('updated').textContent = labels.updated + ' ' + new Date().toLocaleTimeString();
    if (isAccount()) {
      for (const saved of account.querySelectorAll('.saved')) {
        const p = pins[saved.dataset.parking]?.parking;
        if (p) saved.querySelector('[data-free]').textContent = p.free + ' / ' + p.total + ' ' + labels.labelFree;
      }
      return;
    }
    get('count').textContent = items.length;
    const filtered = [...new FormData(get('map-filters'))].some(([key, value]) => key !== 'sort' && value);
    const last = filtered ? [] : recent.map(id => pins[id]?.parking).filter(Boolean);
    get('recent-block').hidden = !last.length;
    for (const [id, rows] of [['recent-list', last], ['parking-list', items]]) {
      const list = get(id);
      const signature = JSON.stringify(rows.map(p => [p.id, p.price, p.free, p.total, p.name, p.address]));
      if (list.dataset.signature === signature) continue;
      list.dataset.signature = signature;
      const focus = list.contains(document.activeElement) && document.activeElement.href;
      list.replaceChildren(...rows.map(card));
      if (!rows.length) list.textContent = labels.labelNothing;
      if (focus) [...list.children].find(a => a.href === focus)?.focus({ preventScroll: true });
    }
  }
  const account = get('account-panel');
  const links = [...document.querySelectorAll('[data-section]')];
  const sections = new Map(links.map(link => [link.dataset.section, link]));
  const filters = get('map-filters');
  let section = 'map';
  const isAccount = () => section !== 'search' && section !== 'map';

  function displayPanel(doc) {
    const content = doc.querySelector('[data-content]');
    if (!content || content.dataset.content !== section) throw new Error();
    const messages = doc.querySelector('main .messages');
    account.removeAttribute('aria-busy');
    account.replaceChildren(content);
    if (messages) account.prepend(messages);
    account.scrollTop = 0;
    if (section === 'notifications' && !content.querySelector('.unread')) {
      sections.get(section).querySelector('.badge')?.remove();
      get('mobile-menu').querySelector('i')?.remove();
    }
  }

  async function navigate(key, action = 'pushState', doc = null) {
    close();
    request = null;
    toggle(false);
    const wasAccount = isAccount();
    section = sections.has(key) ? key : 'map';
    if (wasAccount !== isAccount() || doc) filters.dispatchEvent(new Event('sectionchange'));
    mobile.section(section);
    const link = sections.get(section);
    for (const item of links) {
      if (item === link) item.setAttribute('aria-current', 'page');
      else item.removeAttribute('aria-current');
    }
    if (action) {
      const url = new URL(location.href);
      url.searchParams.delete('parking');
      if (section === 'map') url.searchParams.delete('section');
      else url.searchParams.set('section', section);
      if (url.href !== location.href) history[action]({}, '', url);
    }
    account.hidden = !isAccount();
    browse.hidden = isAccount();
    if (!isAccount()) {
      filters.querySelector('details').open = section === 'search';
      if (section === 'search') {
        browse.scrollTop = 0;
        filters.elements.q.focus();
      }
      return;
    }
    account.replaceChildren();
    account.setAttribute('aria-busy', 'true');
    if (doc) return displayPanel(doc);
    const controller = request = new AbortController();
    try {
      const response = await fetch(link.href, { signal: controller.signal });
      if (response.redirected) return location.assign(response.url);
      if (!response.ok) throw new Error();
      const html = await response.text();
      if (!controller.signal.aborted) displayPanel(new DOMParser().parseFromString(html, 'text/html'));
    } catch {
      if (!controller.signal.aborted) {
        account.removeAttribute('aria-busy');
        account.textContent = labels.error;
      }
    } finally {
      if (request === controller) request = null;
    }
  }

  for (const link of links) link.onclick = event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate(link.dataset.section);
  };

  account.onclick = event => {
    const link = event.target.closest('[data-parking]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const id = Number(link.dataset.parking);
    open(markers[id]?.parking || { id, url: link.href,
      lat: Number(link.dataset.lat), lng: Number(link.dataset.lng) });
  };

  // Follow Django's normal POST redirects, retaining CSRF, validation and messages.
  get('drawer').addEventListener('submit', async event => {
    const form = event.target;
    if (form.method !== 'post' || form.id === 'favorite') return;
    event.preventDefault();
    const payload = new FormData(form, event.submitter);
    const button = event.submitter;
    if (button) button.disabled = true;
    const source = request;
    const from = section;
    try {
      const response = await fetch(form.action, { method: 'POST', body: payload });
      const doc = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (!form.isConnected || source !== request || section !== from) return;
      if (!response.ok) throw new Error();
      const key = doc.querySelector('[data-content]')?.dataset.content;
      if (key) await navigate(key, current ? 'replaceState' : 'pushState', doc);
      else if (current && doc.querySelector('.detail-grid')) {
        const messages = doc.querySelector('main .messages');
        await open(current, false);
        if (messages && current) selected.prepend(messages);
      } else location.assign(response.url);
    } catch {
      if (form.isConnected) get('updated').textContent = labels.error;
    } finally {
      if (button) button.disabled = false;
    }
  });

  async function restore() {
    const params = new URL(location.href).searchParams;
    const id = params.get('parking');
    await navigate(params.get('section'), null);
    if (!id || location.search !== '?' + params.toString()) return;
    if (markers[id]?.parking) open(markers[id].parking, false);
    else if (/^\d+$/.test(id)) {
      const link = account.querySelector('[data-parking="' + id + '"]');
      if (link) open({ id: Number(id), url: link.href, lat: Number(link.dataset.lat), lng: Number(link.dataset.lng) }, false);
    }
  }
  const mobile = setupMobile(map, navigate);
  document.querySelector('.tools .language-form').addEventListener('submit', event => {
    event.currentTarget.elements.next.value = location.pathname + location.search;
  });
  window.addEventListener('popstate', restore);
  restore();
  return { open, render, isAccount, padding: mobile.padding, highlight, active: () => !!current,
    offline: () => { get('updated').textContent = labels.error; } };
}
