// The same Leaflet instance, panels and search form serve both layouts.
function setupMobile(map, navigate) {
  const get = id => document.getElementById(id);
  const root = get('map').closest('.driver');
  const media = matchMedia('(max-width:960px)');
  const handle = get('sheet-handle');
  const form = get('map-filters');
  const search = form.elements.q;
  const placeholder = search.placeholder;
  const details = form.querySelector('details');
  const menu = get('mobile-menu');
  const viewport = window.visualViewport;
  const states = ['peek', 'middle', 'full'];
  let state = 'middle', drag, ignoreClick = false;

  function sizes() {
    const space = root.clientHeight - root.querySelector('.rail').offsetHeight -
      get('mobile-search').parentElement.offsetTop - 60;
    const full = Math.max(0, space);
    return { peek: Math.min(86, full), middle: Math.min(full, Math.max(218, root.clientHeight * .37)), full };
  }

  function height(value) {
    root.style.setProperty('--sheet', value + 'px');
  }

  function snap(next) {
    if (!media.matches) return;
    state = next;
    root.dataset.sheet = next;
    height(sizes()[state]);
    handle.setAttribute('aria-expanded', String(state !== 'peek'));
  }

  function showMenu(visible) {
    get('tools').classList.toggle('visible', visible);
    menu.setAttribute('aria-expanded', String(visible));
  }

  function resize() {
    if (!media.matches) return;
    const keyboard = viewport && viewport.scale === 1 && viewport.height < window.innerHeight - 100;
    root.classList.toggle('keyboard', !!keyboard);
    root.style.height = keyboard ? viewport.height + 'px' : '';
    root.style.top = keyboard ? viewport.offsetTop + 'px' : '';
    snap(state);
    map.invalidateSize({ pan:false });
  }

  function layout() {
    showMenu(false);
    drag = null;
    root.classList.remove('dragging', 'keyboard');
    root.style.height = root.style.top = '';
    if (media.matches) {
      get('drawer').hidden = false;
      get('collapse').setAttribute('aria-expanded', 'true');
      get('collapse').textContent = '‹';
      get('mobile-search').append(search);
      search.placeholder = get('mobile-search').dataset.label;
      state = get('browse').hidden || details.open ? 'full' : 'middle';
      resize();
    } else {
      form.prepend(search);
      search.placeholder = placeholder;
      map.invalidateSize();
    }
  }

  handle.onpointerdown = event => {
    if (!event.isPrimary || event.button !== 0) return;
    ignoreClick = false;
    drag = { id:event.pointerId, y:event.clientY, start:get('drawer').offsetHeight };
    handle.setPointerCapture(event.pointerId);
    root.classList.add('dragging');
  };
  handle.onpointermove = event => {
    if (drag?.id !== event.pointerId) return;
    const dy = drag.y - event.clientY;
    if (Math.abs(dy) > 5) ignoreClick = true;
    const { peek, full } = sizes();
    height(Math.min(full, Math.max(peek, drag.start + dy)));
  };
  handle.onlostpointercapture = event => {
    if (drag?.id !== event.pointerId) return;
    const stops = sizes();
    const distance = key => Math.abs(stops[key] - get('drawer').offsetHeight);
    drag = null;
    root.classList.remove('dragging');
    snap(states.reduce((a,b) => distance(a) < distance(b) ? a : b));
  };
  handle.onclick = event => {
    if (event.detail && ignoreClick) return;
    snap(state === 'full' ? 'peek' : 'full');
  };
  handle.onkeydown = event => {
    if (!['ArrowDown','ArrowUp'].includes(event.key)) return;
    event.preventDefault();
    snap(states[Math.max(0, Math.min(2, states.indexOf(state) + (event.key === 'ArrowUp' ? 1 : -1)))]);
  };

  menu.onclick = () => showMenu(!get('tools').classList.contains('visible'));
  document.addEventListener('focusin', event => {
    if (!event.target.closest('#mobile-menu,#tools')) showMenu(false);
  });
  document.addEventListener('pointerdown', event => {
    if (!event.target.closest('#mobile-menu,#tools')) showMenu(false);
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && media.matches) {
      if (menu.getAttribute('aria-expanded') === 'true') {
        showMenu(false);
        menu.focus();
        return;
      }
      search.blur();
      snap('middle');
    }
  });
  function searchMode(filters) {
    if (!media.matches) return;
    if (get('browse').hidden) navigate('map');
    details.open = filters;
    get('browse').scrollTop = 0;
    snap('full');
  }
  get('mobile-filter').onclick = () => searchMode(!details.open || state !== 'full');
  // Outside the form the input still submits with it, but its events no longer bubble to it.
  search.addEventListener('input', () => {
    if (media.matches) form.dispatchEvent(new Event('input'));
  });
  search.addEventListener('focus', () => searchMode(false));
  details.addEventListener('toggle', () => { if (details.open) snap('full'); });
  form.addEventListener('submit', () => {
    if (!media.matches) return;
    search.blur();
    details.open = false;
    snap('middle');
  });
  map.on('dragstart', () => {
    if (!media.matches) return;
    search.blur();
    snap('peek');
  });
  get('selected').addEventListener('click', event => {
    if (!media.matches || !event.target.closest('#spots button')) return;
    snap('full');
    // Leave the chosen spot visible above the sticky booking controls.
    const grid = get('spots');
    const panel = get('selected');
    const top = grid.getBoundingClientRect().top - panel.getBoundingClientRect().top;
    if (top > panel.clientHeight / 3) panel.scrollTop += top - 16;
  });
  media.addEventListener('change', layout);
  window.addEventListener('resize', resize);
  viewport?.addEventListener('resize', resize);
  layout();

  return {
    section(key) {
      showMenu(false);
      snap(key === 'map' ? 'middle' : 'full');
    },
    detail(p, zoom) {
      if (!media.matches) return false;
      search.blur();
      snap('full');
      // Keep the selected marker above the sheet once it is lowered.
      const point = map.project([p.lat, p.lng], zoom);
      point.y += (sizes().middle + root.querySelector('.rail').offsetHeight - 72) / 2;
      map.setView(map.unproject(point, zoom), zoom, {
        animate: !matchMedia('(prefers-reduced-motion: reduce)').matches
      });
      return true;
    },
    padding() {
      return media.matches ? { paddingTopLeft:[40,86], paddingBottomRight:[40,sizes().middle + 70] } : { padding:[50,50] };
    }
  };
}
