/* Owner view (2 Dec 2026). Journey, tabs, search and map behaviour follow Sindhuja Davuluri's web2 interface
   (rooftops_repowered_v2, ui/web2/app.js); the content is the Breno pipeline's: data/buildings.json lists the
   studied buildings, data/<id>_owner.json holds each roof study in lon/lat (step09 export_owner_data.py), and
   data/site_data.json holds CEP9's sharing and investment (step 09). Read-only: nothing is computed here. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const centre = [2.1734, 41.3925];
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fmt = (x, d = 0) => (x == null || Number.isNaN(x)) ? '—' : Number(x).toLocaleString('en-GB', {maximumFractionDigits: d, minimumFractionDigits: d});
  const pct = x => x == null ? '—' : `${Math.round(x * 100)}%`;
  const eur = x => x == null ? '—' : `${x < 0 ? '−' : ''}€${fmt(Math.abs(x))}`;
  const el = (tag, attrs = {}, parent) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'text') e.textContent = v; else if (k === 'class') e.className = v; else e.setAttribute(k, v);
    }
    if (parent) parent.append(e);
    return e;
  };

  let map = null, mapReady = false, buildings = [], current = null, siteData = null;
  const cache = {};
  const state = {option: 'neat', wp: 540, conn: 'legal', showReal: true};

  // ---------- tabs (keyboard as in web2) ----------
  const tabs = [...document.querySelectorAll('[data-view]')];
  function showView(name, focus = false) {
    tabs.forEach(tab => {
      const active = tab.dataset.view === name;
      tab.setAttribute('aria-selected', String(active));
      tab.tabIndex = active ? 0 : -1;
      $(`view-${tab.dataset.view}`).hidden = !active;
      if (active && focus) tab.focus();
    });
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => showView(tab.dataset.view));
    tab.addEventListener('keydown', event => {
      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
      event.preventDefault();
      const i = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 :
        (index + (event.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
      showView(tabs[i].dataset.view, true);
    });
  });

  // ---------- building list and search ----------
  const norm = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  function renderList() {
    const list = $('building-list');
    list.replaceChildren();
    for (const b of buildings) {
      const btn = el('button', {type: 'button', class: 'building-option', 'data-id': b.id}, list);
      el('span', {class: 'building-icon', text: b.kind.toLowerCase().includes('school') ? '▤' : '⌂', 'aria-hidden': 'true'}, btn);
      const t = el('span', {}, btn);
      el('strong', {text: b.name}, t);
      el('small', {text: `${b.address} · ${b.kind}`}, t);
      el('span', {class: 'option-icon', text: '↗', 'aria-hidden': 'true'}, btn);
      btn.addEventListener('click', () => select(b.id));
    }
  }
  $('building-search').addEventListener('input', event => {
    const q = norm(event.target.value.trim());
    let shown = 0;
    document.querySelectorAll('#building-list .building-option').forEach(btn => {
      const b = buildings.find(x => x.id === btn.dataset.id);
      const hit = !q || norm(`${b.name} ${b.address} ${b.kind} ${b.id}`).includes(q);
      btn.hidden = !hit;
      shown += hit;
    });
    $('no-results').hidden = shown > 0;
  });

  // ---------- selecting a building ----------
  async function loadJSON(path) {
    if (!cache[path]) cache[path] = fetch(path).then(r => { if (!r.ok) throw new Error(path); return r.json(); });
    return cache[path];
  }
  async function select(id) {
    const b = buildings.find(x => x.id === id);
    if (!b) return;
    current = {b, owner: null};
    $('welcome').hidden = true;
    $('study').hidden = false;
    $('case-name').firstChild.textContent = b.name;
    $('case-address').textContent = b.address;
    $('case-kind').textContent = b.kind.toUpperCase();
    $('map-caption').textContent = `${b.name.toUpperCase()} · ${b.address.split(',').slice(-1)[0].trim().toUpperCase()}`;
    showView('roof');
    $('change-building').focus({preventScroll: true});
    $('roof-pending').hidden = !!b.map;
    $('roof-ready').hidden = !b.map;
    siteData = null;
    if (!b.map) {
      clearMap();
      $('map-legend').hidden = true;
      $('candidate-scale').textContent = b.scale || 'Building scale is awaiting review.';
      $('candidate-priority').textContent = b.priority || 'Screening status awaiting review.';
      $('candidate-location').textContent = Number.isFinite(b.lat) && Number.isFinite(b.lon)
        ? `Map position is an approximate ${b.coordinate_provider === 'ICGC' ? 'ICGC' : 'OpenStreetMap'} address match, not a verified parcel.`
        : 'An address-level map location has not been verified yet.';
      if (!Number.isFinite(b.lat) || !Number.isFinite(b.lon)) $('map-caption').textContent = `${b.name.toUpperCase()} · LOCATION TO CONFIRM`;
      $('candidate-source').hidden = !b.source_url;
      if (b.source_url) $('candidate-source').href = b.source_url;
      renderSharing(); renderInvestment(); flyTo(b);
      return;
    }
    try {
      const owner = await loadJSON(`data/${b.map}`);
      const details = b.full ? await loadJSON(`data/${b.full}`) : null;
      if (!current || current.b.id !== b.id) return;
      current.owner = owner;
      siteData = details;
    } catch (e) {
      if (!current || current.b.id !== b.id) return;
      $('kwp-foot').textContent = 'The rooftop study could not be loaded';
      return;
    }
    renderRoof();
    renderSharing();
    renderInvestment();
    flyTo(b);
    drawMap();
  }
  $('change-building').addEventListener('click', () => {
    current = null;
    $('welcome').hidden = false;
    $('study').hidden = true;
    $('map-caption').textContent = 'EXPLORE THE CITY';
    $('map-legend').hidden = true;
    clearMap();
    if (map) map.flyTo({center: centre, zoom: 13.3, pitch: 45, bearing: -10, duration: reducedMotion ? 0 : 1600});
    $('building-search').focus({preventScroll: true});
  });

  // ---------- roof tab ----------
  function segment(groupId, key, onPick) {
    const group = $(groupId);
    group.querySelectorAll('button').forEach(btn => btn.addEventListener('click', () => {
      group.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === btn)));
      onPick(btn.dataset[key]);
    }));
  }
  segment('seg-option', 'option', v => { state.option = v; renderRoof(); drawMap(); });
  segment('seg-wp', 'wp', v => { state.wp = Number(v); renderRoof(); drawMap(); });
  $('show-real').addEventListener('change', e => { state.showReal = e.target.checked; drawMap(); });

  function layout() {
    const L = current && current.owner && current.owner.layouts;
    return L ? L[`${state.wp}_${state.option}`] : null;
  }
  function renderRoof() {
    const v = layout();
    const o = current.owner;
    if (!v) { $('kwp-foot').textContent = 'This layout has not been run for this building'; return; }
    $('metric-label').textContent = `PEAK POWER · ${v.name.toUpperCase()} · ${v.panel_wp} W`;
    $('kwp').textContent = fmt(v.kwp, 1);
    $('kwp-foot').textContent = `${fmt(v.panels)} panels in ${v.blocks} ${v.blocks === 1 ? 'block' : 'blocks'} · modelled, step 03`;
    $('f-kwh').textContent = `${fmt(v.yearly_kwh)} kWh`;
    $('f-kwhkwp').textContent = `${fmt(v.kwh_per_kwp)} kWh/kWp`;
    $('f-blocks').textContent = String(v.blocks);
    const months = $('months');
    months.replaceChildren();
    const max = Math.max(...Object.values(o.layouts).flatMap(x => x.monthly_kwh || [0]));
    (v.monthly_kwh || []).forEach((m, i) => {
      const bar = el('i', {title: `${['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][i]}: ${fmt(m)} kWh`}, months);
      bar.style.height = `${Math.max(2, (m / max) * 100)}%`;
    });
    $('roof-rule').textContent = `${v.name}: ${v.rule}.`;
    $('roof-note').textContent = `${o.note || ''} Usable roof ${fmt(o.usable_m2)} m², read from ICGC LiDAR.`.trim();
    const real = o.real;
    $('real-box').hidden = !real;
    $('legend-real').hidden = !real;
    if (real) {
      const tb = $('real-table');
      tb.replaceChildren();
      for (const [label, p, k, e] of [
        [`Our layout (${v.name.toLowerCase()}, ${v.panel_wp} W)`, v.panels, v.kwp, v.yearly_kwh],
        [`Real plant (${real.source})`, real.panels, real.kwp, real.yearly_kwh]]) {
        const tr = el('tr', {}, tb);
        el('td', {}, tr).append(el('strong', {text: label}));
        el('td', {text: fmt(p)}, tr); el('td', {text: fmt(k, 1)}, tr); el('td', {text: fmt(e)}, tr);
      }
    }
  }

  // ---------- sharing tab ----------
  function renderSharing() {
    const full = !!(current.b.full && siteData && siteData.agreed);
    $('sharing-full').hidden = !full;
    $('sharing-pending').hidden = full;
    if (!full) { renderCandidates(); return; }
    const F = siteData.facts, A = siteData.agreed;
    $('sharing-copy').textContent = `The reported fixed shares are applied to modelled solar and estimated demand for ${Object.keys(A.per_building).length} participant groups. The energy is given for free.`;
    $('s-used').textContent = Math.round(A.used_share * 100);
    $('s-foot').textContent = `of ${fmt(A.generated_kwh)} kWh a year, under CEP9's real split · ${fmt(A.to_grid_kwh)} kWh still go to the grid`;
    $('s-host').textContent = pct(F.host_self_share.v);
    $('s-spare').textContent = `${fmt(F.surplus_kwh.v)} kWh`;
    $('s-weekend').textContent = `${fmt(F.surplus_weekend_kwh.v)} kWh`;
    $('s-case').textContent = 'THE CEP9 COMMUNITY';
    $('s-members-note').textContent = 'Each member gets a fixed share of every hour\'s solar [CEP9, 27 Nov 2026]. Savings at the regulated price, with taxes.';
    const list = $('member-list');
    list.replaceChildren();
    const icons = {school: '▤', office: '▥', home: '⌂', shop: '▧'};
    const maxShare = Math.max(...Object.values(A.per_building).map(m => m.share));
    const rows = Object.entries(A.per_building).sort((a, b) => (b[0] === 'host') - (a[0] === 'host') || b[1].share - a[1].share);
    for (const [id, m] of rows) {
      const info = siteData.buildings.find(x => x.id === id) || {label: id};
      const row = el('div', {class: 'neighbour-row'}, list);
      el('span', {class: 'neighbour-icon', text: icons[info.kind] || '▧', 'aria-hidden': 'true'}, row);
      const c = el('div', {}, row);
      el('strong', {text: info.label}, c);
      const dist = id === 'host' ? 'host' : (info.distance_label || 'location private');
      el('small', {text: `${pct(m.share)} share · ${fmt(m.used_kwh)} kWh used a year · ${dist}`}, c);
      const bar = el('div', {class: 'share-bar'}, c);
      el('i', {}, bar).style.width = `${(m.share / maxShare) * 100}%`;   // relative to the largest share
      const r = el('div', {class: 'n-right'}, row);
      el('strong', {text: eur(m.saving_with_taxes_eur)}, r);
      el('small', {text: m.dwellings ? `a year · ${eur(m.per_dwelling_saving_with_taxes_eur)} per home` : 'a year'}, r);
    }
    $('s-small').textContent = `Building use is the 2018 average for each type of Barcelona municipal building, not each meter. ` +
      `With the best possible matching (our tool, step 07) ${pct(F.shared_used_share.v)} of the solar would be used nearby. ` +
      `These figures come from the earlier ${fmt(siteData.facts.kwp.v, 2)} kWp run; they will be updated once CEP9 confirms 108 or 130 panels.`;
  }

  // candidate neighbours of a building whose sharing study is not run yet (A160), as in web2's case-study list,
  // each with whether our demand model covers it (step05 baseline_profiles.demand_model_fit)
  const FIT = {ready: ['Demand model ready', '#2f7a52'], check: ['Demand model: fix first', '#b07d1f'],
    not_covered: ['Demand model: not covered', '#b0442f']};
  function renderCandidates() {
    const o = current.owner, n = (o && o.neighbours) || [];
    $('cand-box').hidden = $('cand-model').hidden = $('cand-small').hidden = !n.length;
    if (!n.length) return;
    $('cand-case').textContent = `THE ${current.b.name.toUpperCase()} CASE STUDY`;
    $('cand-note').textContent = `${n.length} nearby buildings selected for the research scenario, ${fmt(Math.min(...n.map(x => x.distance_m)))}-${fmt(Math.max(...n.map(x => x.distance_m)))} m away.`;
    const icons = {Education: '▤', Residential: '⌂', Hospitality: '▥', Office: '▥'};
    const list = $('cand-list');
    list.replaceChildren();
    for (const x of n) {
      const row = el('div', {class: 'neighbour-row'}, list);
      el('span', {class: 'neighbour-icon', text: icons[x.building_use] || '▧', 'aria-hidden': 'true'}, row);
      const c = el('div', {}, row);
      el('strong', {text: x.name.replace(/\s*\(.*\)$/, '')}, c);
      el('small', {text: `${x.building_use} · ${x.address}`}, c);
      const r = el('div', {class: 'n-right'}, row);
      el('strong', {text: `${fmt(x.distance_m)} m`}, r);
      const tag = el('small', {text: FIT[x.fit.status][0]}, r);
      tag.style.color = FIT[x.fit.status][1];
    }
    const box = $('cand-fit');
    box.replaceChildren();
    const all = (o.host_fit ? [{name: `${current.b.name} (host)`, fit: o.host_fit}] : []).concat(n);
    for (const x of all) {
      const p = el('p', {}, box);
      el('strong', {text: `${x.name.replace(/\s*\(.*\)$/, '')}${x === all[0] && o.host_fit ? ' (host)' : ''}: ${FIT[x.fit.status][0].replace('Demand model: ', '').replace('Demand model ', '')}. `}, p);
      p.append(document.createTextNode(x.fit.note));
    }
    el('p', {text: 'The demand model is trained on GoiEner smart meters (mostly Basque Country, not Barcelona): it gives each building type its hourly shape; the yearly level still comes from floor area, not a meter.'}, box);
  }

  // ---------- investment tab ----------
  const NAMES = {A: ['Sell the surplus to the grid', 'Own use, exports compensated'], B: ['Share with neighbours', 'Guests pay for what they use'],
    C: ['Add a battery', 'Store the surplus for the evening'], 'B+C': ['Neighbours and a battery', 'Both together'],
    REF: ['CEP9\'s real terms', 'Power given to members for free']};
  const CONN = {legal: 'Legal, €25 fee', legal_fee0: 'Legal, no fee', wired: 'Own cables'};
  function renderInvestment() {
    // Historical ROI files can mix fixed coefficients and flexible wired
    // dispatch. Do not show their recommendation until the energy-flow
    // compatibility has been independently reviewed and explicitly marked.
    const full = !!(current.b.full && siteData && siteData.roi && siteData.roi_allocation_verified === true);
    $('invest-full').hidden = !full;
    $('invest-pending').hidden = full;
    if (!full) return;
    const seg = $('seg-conn');
    if (!seg.childElementCount) {
      for (const k of Object.keys(CONN).filter(k => siteData.roi[k])) {
        const b = el('button', {type: 'button', 'data-conn': k, 'aria-pressed': String(k === state.conn), text: CONN[k]}, seg);
        b.addEventListener('click', () => {
          seg.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
          state.conn = k; renderInvestment();
        });
      }
    }
    const R = siteData.roi[state.conn];
    const rec = R.options[R.recommended];
    $('i-rate').textContent = pct(R.costs.discount_rate.value);
    $('i-label').textContent = `RECOMMENDED · ${NAMES[R.recommended][0].toUpperCase()}`;
    $('i-npv').textContent = fmt(rec.npv_eur);
    $('i-foot').textContent = `Net present value · pays back in ${fmt(rec.simple_payback_y, 1)} years · invest ${eur(rec.capex_eur)}`;
    const box = $('options');
    box.replaceChildren();
    Object.entries(R.options).forEach(([k, o], i) => {
      const row = el('div', {class: k === R.recommended ? 'recommended' : ''}, box);
      el('span', {text: String(i + 1).padStart(2, '0')}, row);
      const c = el('div', {}, row);
      el('strong', {text: NAMES[k] ? NAMES[k][0] : k}, c);
      el('small', {text: NAMES[k] ? NAMES[k][1] : ''}, c);
      const v = el('b', {class: 'value', text: eur(o.npv_eur)}, row);
      el('small', {text: o.simple_payback_y && o.simple_payback_y < 25 ? `payback ${fmt(o.simple_payback_y, 1)} y` : 'no payback in 25 y'}, v);
    });
    $('i-why').textContent = R.recommendation;
    $('i-capex').textContent = `Panels cost ${eur(R.costs.panel_capex_eur_per_kwp.value)} per kWp (${R.costs.panel_capex_eur_per_kwp.status === 'ASSUMPTION' ? 'assumption' : 'sourced'}); ${R.roi_note}`;
    $('i-small').textContent = `${R.warnings.join(' ')} Based on the ${fmt(R.kwp, 2)} kWp plant; the ROI has not been rerun with the block-first layouts yet.`;
  }

  // ---------- map ----------
  function flyTo(b) {
    if (!map) return;
    if (!Number.isFinite(b.lat) || !Number.isFinite(b.lon)) {
      map.flyTo({center:centre, zoom:13.3, pitch:45, bearing:-10, duration:reducedMotion ? 0 : 1000});
      return;
    }
    if (!b.map) {
      map.flyTo({center:[b.lon, b.lat], zoom:17, pitch:52, bearing:-18, duration:reducedMotion ? 0 : 1800});
      return;
    }
    const az = current && current.owner ? current.owner.azimuth_deg : 180;
    map.flyTo({center: [b.lon, b.lat], zoom: 18.6, pitch: 0, bearing: ((az + 180) % 360 + 360) % 360,
      duration: reducedMotion ? 0 : 1800});
  }
  function clearMap() {
    if (!mapReady) return;
    for (const id of ['owner-panels', 'owner-panels-line', 'owner-real', 'owner-outline']) if (map.getLayer(id)) map.removeLayer(id);
    for (const id of ['owner-panels', 'owner-real', 'owner-outline']) if (map.getSource(id)) map.removeSource(id);
  }
  function setSource(id, data) {
    if (map.getSource(id)) map.getSource(id).setData(data); else map.addSource(id, {type: 'geojson', data});
  }
  function drawMap() {
    if (!mapReady || !current || !current.owner) return;
    const o = current.owner, v = layout();
    const empty = {type: 'FeatureCollection', features: []};
    setSource('owner-outline', o.outline || empty);
    setSource('owner-panels', v ? v.geojson : empty);
    setSource('owner-real', o.real && state.showReal ? o.real.outline : empty);
    if (!map.getLayer('owner-outline')) map.addLayer({id: 'owner-outline', type: 'line', source: 'owner-outline', paint: {'line-color': '#edb84c', 'line-width': 3}});
    if (!map.getLayer('owner-panels')) {
      map.addLayer({id: 'owner-panels', type: 'fill', source: 'owner-panels',
        paint: {'fill-color': ['match', ['get', 'half'], 0, '#f08a24', '#f6c344'], 'fill-opacity': 0.92}});
      map.addLayer({id: 'owner-panels-line', type: 'line', source: 'owner-panels', paint: {'line-color': '#ffffff', 'line-width': 0.6}});
    }
    if (!map.getLayer('owner-real')) map.addLayer({id: 'owner-real', type: 'line', source: 'owner-real',
      paint: {'line-color': '#2f6fe0', 'line-width': 2.5, 'line-dasharray': [2, 1.2]}});
    $('map-legend').hidden = false;
  }
  $('recenter').addEventListener('click', () => {
    if (!map) return;
    if (current) flyTo(current.b); else map.flyTo({center: centre, zoom: 13.3, pitch: 45, bearing: -10, duration: reducedMotion ? 0 : 1000});
  });
  function initMap() {
    if (!window.maplibregl) { $('map-fallback').hidden = false; return; }
    try {
      map = new maplibregl.Map({container: 'map', style: 'https://tiles.openfreemap.org/styles/bright',
        center: centre, zoom: 13.3, pitch: 45, bearing: -10, attributionControl: true});
      map.on('load', () => {
        $('map-fallback').hidden = true;
        try {
          const label = map.getStyle().layers.find(layer => layer.type === 'symbol' && layer.layout?.['text-field']);
          map.addSource('osm-buildings', {type: 'vector', url: 'https://tiles.openfreemap.org/planet'});
          map.addLayer({id: 'osm-buildings-3d', source: 'osm-buildings', 'source-layer': 'building', type: 'fill-extrusion', minzoom: 15,
            filter: ['!=', ['get', 'hide_3d'], true], paint: {'fill-extrusion-color': '#d9e2d9',
              'fill-extrusion-height': ['coalesce', ['get', 'render_height'], 0],
              'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0], 'fill-extrusion-opacity': 0.9}}, label?.id);
        } catch (e) { /* the map stays usable without 3D buildings */ }
        mapReady = true;
        if (current) { flyTo(current.b); drawMap(); }
      });
      // pins do not wait for the map style: they show as soon as the map exists
      for (const b of buildings) {
        if (!Number.isFinite(b.lat) || !Number.isFinite(b.lon)) continue;
        const pin = el('button', {type: 'button', class: b.map ? 'map-pin' : 'map-pin candidate-pin', 'aria-label': `${b.name}, ${b.map ? 'studied building' : 'screening candidate'}`});
        pin.addEventListener('click', () => select(b.id));
        new maplibregl.Marker({element: pin}).setLngLat([b.lon, b.lat]).addTo(map);
      }
      window.setTimeout(() => { if (!map.loaded()) $('map-fallback').hidden = false; }, 12000);
    } catch (e) { $('map-fallback').hidden = false; }
  }

  // ---------- start ----------
  Promise.all([loadJSON('data/buildings.json'), loadJSON('data/candidate_offices.json').catch(() => ({buildings:[]}))]).then(([d, candidates]) => {
    const studied = new Set(d.buildings.map(b => b.id));
    buildings = d.buildings.concat(candidates.buildings.filter(b => !studied.has(b.id)));
    renderList();
    if (window.maplibregl) initMap();
    else {
      const s = $('maplibre-script');
      s.addEventListener('load', initMap, {once: true});
      s.addEventListener('error', () => { $('map-fallback').hidden = false; }, {once: true});
      window.setTimeout(() => { if (!window.maplibregl) $('map-fallback').hidden = false; }, 8000);
    }
    // deep links: ?building=cep9&tab=sharing
    const params = new URLSearchParams(location.search);
    const wanted = params.get('building');
    if (wanted) select(wanted).then(() => {
      if (['roof', 'sharing', 'investment'].includes(params.get('tab'))) showView(params.get('tab'));
    });
  }).catch(() => {
    $('building-list').textContent = 'The list of studied buildings could not be loaded. Open the page through a web server (see README).';
  });
})();
