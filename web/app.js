/**
 * KENYA OPEN DATA LAKEHOUSE — SPATIAL MAP APPLICATION
 * Leaflet Choropleth, PostGIS Spatial Integration & Deep Dive Inspector
 */

// 1. Application State
const state = {
  apiBase: determineApiBase(),
  activeMetric: 'density', // 'density' | 'gcp' | 'population' | 'area'
  geojsonData: null,
  countiesMap: new Map(), // ISO -> Feature properties
  selectedIso: null,
  selectedLayer: null,
  map: null,
  geojsonLayer: null,
  rankings: {},
  compareIsos: ['KE-30', 'KE-28', 'KE-31', 'KE-13'],
  currentDetail: null
};

// Metric metadata & display config
const METRIC_CONFIG = {
  density: {
    prop: 'population_density_per_sq_km',
    label: 'Population Density',
    unit: 'people / km²',
    format: val => val ? Math.round(val).toLocaleString() : 'N/A',
    palette: ['#0f2b38', '#085f63', '#14b8a6', '#f59e0b', '#f43f5e']
  },
  gcp: {
    prop: 'gcp_2024_ksh_million',
    label: 'Gross County Product (2024)',
    unit: 'KSh Million',
    format: val => val ? 'KSh ' + Number(val).toLocaleString() + ' M' : 'N/A',
    palette: ['#1e1b4b', '#4338ca', '#06b6d4', '#10b981', '#fbbf24']
  },
  gcp_per_capita: {
    prop: 'gcp_per_capita_2024_ksh',
    label: '2024 GCP Per Capita (Nominal)',
    unit: 'KSh / person',
    format: val => val ? 'KSh ' + Math.round(Number(val)).toLocaleString() : 'N/A',
    palette: ['#1e293b', '#0369a1', '#0ea5e9', '#10b981', '#facc15']
  },
  real_growth: {
    prop: 'real_gcp_cagr_2020_2024_pct',
    label: 'Real GCP Growth (2020–2024 CAGR)',
    unit: '% / year (2016 prices)',
    format: val => val != null ? Number(val).toFixed(2) + '%' : 'N/A',
    palette: ['#312e81', '#2563eb', '#14b8a6', '#22c55e', '#fde047']
  },
  population: {
    prop: 'population_2019',
    label: 'Total Population (2019)',
    unit: 'persons',
    format: val => val ? Number(val).toLocaleString() : 'N/A',
    palette: ['#1c1917', '#44403c', '#0284c7', '#38bdf8', '#34d399']
  },
  area: {
    prop: 'area_sq_km',
    label: 'County Land Area',
    unit: 'km²',
    format: val => val ? Number(val).toLocaleString() + ' km²' : 'N/A',
    palette: ['#141e17', '#1b4332', '#2d6a4f', '#52b788', '#95d5b2']
  }
};

function determineApiBase() {
  if (window.location.port === '8000') {
    return window.location.origin;
  }
  // Default to local Go serving API port 8000
  return 'http://localhost:8000';
}

// 2. Initialize Application on DOM Load
document.addEventListener('DOMContentLoaded', () => {
  initMap();
  setupEventListeners();
  checkApiHealth();
  fetchSpatialData();
});

// 3. Leaflet Map Setup
function initMap() {
  // Center on Kenya with appropriate zoom
  state.map = L.map('map', {
    center: [0.35, 37.85],
    zoom: 7,
    minZoom: 6,
    maxZoom: 12,
    zoomControl: true
  });

  // Basemap Tile Layer
  // Note: CARTO now enforces an "API KEY REQUIRED" watermark for all anonymous tile requests.
  // We use OpenStreetMap with a tuned dark-mode CSS filter by default for a 100% free, open,
  // zero-watermark experience. If a CARTO API key is provided (?carto_key=... or localStorage), it is used instead.
  const urlParams = new URLSearchParams(window.location.search);
  const cartoKey = urlParams.get('carto_key') || localStorage.getItem('carto_api_key');

  if (cartoKey) {
    L.tileLayer(`https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png?api_key=${cartoKey}`, {
      attribution: '&copy; <a href="https://carto.com/" target="_blank" rel="noopener">CARTO</a>, &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
      subdomains: 'abcd',
      maxZoom: 19
    }).addTo(state.map);
  } else {
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
      maxZoom: 19,
      className: 'dark-tiles'
    }).addTo(state.map);
  }
}

// 4. API Health Probe
async function checkApiHealth() {
  const badge = document.getElementById('api-status-badge');
  const dot = badge.querySelector('.status-dot');
  const text = badge.querySelector('.status-text');

  try {
    const res = await fetch(`${state.apiBase}/healthz`);
    if (res.ok) {
      const data = await res.json();
      badge.className = 'badge badge-connected';
      text.textContent = 'API Connected';
      badge.title = `Go Serving API (${data.status}) | PostGIS Connected`;
    } else {
      throw new Error(`HTTP ${res.status}`);
    }
  } catch (err) {
    badge.className = 'badge badge-error';
    text.textContent = 'API Offline';
    badge.title = 'Cannot connect to Go API at ' + state.apiBase;
  }
}

// 5. Ingest GeoJSON & Render Choropleth
async function fetchSpatialData() {
  try {
    const res = await fetch(`${state.apiBase}/api/v1/spatial/counties.geojson`);
    if (!res.ok) throw new Error(`HTTP error ${res.status}`);

    const geojson = await res.json();
    state.geojsonData = geojson;

    // Build index and calculate ranks
    geojson.features.forEach(f => {
      state.countiesMap.set(f.id, f);
    });

    calculateRankings();
    renderChoropleth();
    updateLegend();
    populateSearchDropdown();
    populateCompareSelect();
  } catch (err) {
    console.error('Failed to load county GeoJSON:', err);
    alert('Failed to load spatial data from Go Serving API: ' + err.message);
  }
}

// 6. Ranking Calculations
function calculateRankings() {
  if (!state.geojsonData) return;
  const metrics = Object.keys(METRIC_CONFIG);

  metrics.forEach(mKey => {
    const prop = METRIC_CONFIG[mKey].prop;
    const sorted = [...state.geojsonData.features].sort((a, b) => {
      const valA = a.properties[prop] || 0;
      const valB = b.properties[prop] || 0;
      return valB - valA;
    });

    state.rankings[mKey] = new Map();
    sorted.forEach((f, idx) => {
      state.rankings[mKey].set(f.id, idx + 1);
    });
  });
}

// 7. Choropleth Coloring
function getMetricMinMax() {
  if (!state.geojsonData) return { min: 0, max: 100 };
  const prop = METRIC_CONFIG[state.activeMetric].prop;
  const values = state.geojsonData.features
    .map(f => f.properties[prop])
    .filter(v => typeof v === 'number' && !isNaN(v));

  return {
    min: Math.min(...values),
    max: Math.max(...values)
  };
}

function getColor(val, min, max, palette) {
  if (val == null || isNaN(val)) return '#334155';
  if (max === min) return palette[0];

  // Log scale for density and GCP to handle skewed distributions (Nairobi/Mombasa)
  let ratio;
  if (state.activeMetric === 'density' || state.activeMetric === 'gcp' || state.activeMetric === 'gcp_per_capita') {
    const logMin = Math.log(Math.max(min, 1));
    const logMax = Math.log(Math.max(max, 1));
    const logVal = Math.log(Math.max(val, 1));
    ratio = (logVal - logMin) / (logMax - logMin);
  } else {
    ratio = (val - min) / (max - min);
  }

  ratio = Math.max(0, Math.min(1, ratio));
  const idx = Math.min(Math.floor(ratio * palette.length), palette.length - 1);
  return palette[idx];
}

function getStyle(feature) {
  const { min, max } = getMetricMinMax();
  const cfg = METRIC_CONFIG[state.activeMetric];
  const val = feature.properties[cfg.prop];
  const isSelected = feature.id === state.selectedIso;

  return {
    fillColor: getColor(val, min, max, cfg.palette),
    weight: isSelected ? 3 : 1.2,
    opacity: 1,
    color: isSelected ? '#38bdf8' : 'rgba(255, 255, 255, 0.28)',
    fillOpacity: isSelected ? 0.9 : 0.72
  };
}

function renderChoropleth() {
  if (state.geojsonLayer) {
    state.map.removeLayer(state.geojsonLayer);
  }

  state.geojsonLayer = L.geoJSON(state.geojsonData, {
    style: getStyle,
    onEachFeature: (feature, layer) => {
      // Attach hover tooltip
      layer.bindTooltip(() => {
        const cfg = METRIC_CONFIG[state.activeMetric];
        const val = feature.properties[cfg.prop];
        const rank = state.rankings[state.activeMetric]?.get(feature.id) || '-';

        return `
          <div class="county-tooltip">
            <div class="tooltip-title">${feature.properties.county_name} (${feature.id})</div>
            <div class="tooltip-metric">
              <span>${cfg.label}:</span>
              <strong>${cfg.format(val)}</strong>
            </div>
            <div class="tooltip-metric">
              <span>National Rank:</span>
              <strong>#${rank} of 47</strong>
            </div>
          </div>
        `;
      }, { sticky: true, className: 'custom-leaflet-tooltip' });

      // Hover and Click events
      layer.on({
        mouseover: e => {
          const l = e.target;
          if (feature.id !== state.selectedIso) {
            l.setStyle({
              weight: 2.5,
              color: '#38bdf8',
              fillOpacity: 0.88
            });
            l.bringToFront();
          }
        },
        mouseout: e => {
          if (feature.id !== state.selectedIso) {
            state.geojsonLayer.resetStyle(e.target);
          }
        },
        click: () => {
          selectCounty(feature.id);
        }
      });
    }
  }).addTo(state.map);
}

function updateLegend() {
  const cfg = METRIC_CONFIG[state.activeMetric];
  const { min, max } = getMetricMinMax();
  const mid = (min + max) / 2;

  document.getElementById('legend-metric-label').textContent = cfg.label;
  document.getElementById('legend-metric-unit').textContent = cfg.unit;

  document.getElementById('legend-min').textContent = cfg.format(min);
  document.getElementById('legend-mid').textContent = cfg.format(mid);
  document.getElementById('legend-max').textContent = cfg.format(max);

  const gradient = `linear-gradient(to right, ${cfg.palette.join(', ')})`;
  document.getElementById('legend-bar').style.background = gradient;
}

// 8. County Selection & Deep-Dive Drawer
async function selectCounty(iso) {
  state.selectedIso = iso;

  // Re-style layer
  if (state.geojsonLayer) {
    state.geojsonLayer.eachLayer(layer => {
      state.geojsonLayer.resetStyle(layer);
      if (layer.feature && layer.feature.id === iso) {
        layer.setStyle({
          weight: 3.5,
          color: '#38bdf8',
          fillOpacity: 0.95
        });
        layer.bringToFront();
        state.map.fitBounds(layer.getBounds(), { padding: [40, 40], maxZoom: 9 });
      }
    });
  }

  // Open Drawer
  const drawer = document.getElementById('county-drawer');
  drawer.classList.remove('closed');

  // Fetch complete details from Go API
  try {
    const res = await fetch(`${state.apiBase}/api/v1/counties/${iso}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const county = await res.json();
    populateDrawer(county);
  } catch (err) {
    console.error('Failed to fetch county detail:', err);
  }
}

function populateDrawer(c) {
  state.currentDetail = c;
  document.getElementById('drawer-county-iso').textContent = c.county_iso;
  document.getElementById('drawer-county-name').textContent = c.county_name;
  document.getElementById('drawer-county-aliases').textContent = 
    `KNBS: ${c.census_county_name} | geoBoundaries: ${c.shape_id}`;

  // Primary stats
  const popVal = c.population_2024 || c.population_2019;
  document.getElementById('drawer-stat-pop').textContent = popVal ? popVal.toLocaleString() : '-';
  const popRank = state.rankings['population']?.get(c.county_iso);
  const popHint = c.population_2024 ? '2024 projected' : '2019 census';
  document.getElementById('drawer-stat-pop-rank').textContent = popRank ? `${popHint} | #${popRank} of 47` : popHint;

  document.getElementById('drawer-stat-gcp').textContent = c.gcp_2024_ksh_million ? 'KSh ' + c.gcp_2024_ksh_million.toLocaleString() + ' M' : '-';
  const nationalGcpTotal = 14968095; // 2024 national total from manifest
  if (c.gcp_2024_ksh_million) {
    const share = ((c.gcp_2024_ksh_million / nationalGcpTotal) * 100).toFixed(1);
    document.getElementById('drawer-stat-gcp-share').textContent = `${share}% of National GCP`;
  }

  document.getElementById('drawer-stat-per-capita').textContent = c.gcp_per_capita_2024_ksh
    ? 'KSh ' + Number(c.gcp_per_capita_2024_ksh).toLocaleString()
    : '-';
  document.getElementById('drawer-stat-real-cagr').textContent = c.real_gcp_cagr_2020_2024_pct != null
    ? `Real CAGR: ${Number(c.real_gcp_cagr_2020_2024_pct).toFixed(2)}% (2016p)`
    : 'Real CAGR: -';

  document.getElementById('drawer-stat-area').textContent = c.area_sq_km ? c.area_sq_km.toLocaleString() + ' km²' : '-';
  document.getElementById('drawer-stat-density').textContent = c.population_density_per_sq_km ? c.population_density_per_sq_km.toFixed(1) : '-';

  // Gender Breakdown
  const male = c.male_population || 0;
  const female = c.female_population || 0;
  const intersex = c.intersex_population || 0;
  const total = male + female + intersex;

  if (total > 0) {
    const malePct = (male / total) * 100;
    const femalePct = (female / total) * 100;
    document.getElementById('bar-male').style.width = `${malePct}%`;
    document.getElementById('bar-female').style.width = `${femalePct}%`;
    document.getElementById('val-male').textContent = `${male.toLocaleString()} (${malePct.toFixed(1)}%)`;
    document.getElementById('val-female').textContent = `${female.toLocaleString()} (${femalePct.toFixed(1)}%)`;
    document.getElementById('val-intersex').textContent = intersex.toLocaleString();
  }

  // Render GCP 5-Year History SVG Chart
  renderGcpTrendChart(c.gcp_history || []);

  // Render PostGIS Topological Neighbors
  renderNeighborsList(c.neighbors || []);
  const cmpNeighborsBtn = document.getElementById('btn-compare-neighbors');
  if (cmpNeighborsBtn) {
    cmpNeighborsBtn.classList.toggle('hidden', !c.neighbors || c.neighbors.length === 0);
  }

  // Render Benchmarks vs National & Neighbor Medians
  renderBenchmarks(c.benchmarks);

  // Spatial Footprint
  if (c.centroid_longitude && c.centroid_latitude) {
    document.getElementById('drawer-centroid').textContent = 
      `${c.centroid_latitude.toFixed(4)}°N, ${c.centroid_longitude.toFixed(4)}°E`;
  }
  if (c.bbox && c.bbox.length === 4) {
    document.getElementById('drawer-bbox').textContent = 
      `[${c.bbox[0].toFixed(2)}, ${c.bbox[1].toFixed(2)}] → [${c.bbox[2].toFixed(2)}, ${c.bbox[3].toFixed(2)}]`;
  }
}

// 9. SVG GCP Trend Chart Generator
function renderGcpTrendChart(history) {
  const container = document.getElementById('gcp-trend-chart');
  if (!history || history.length === 0) {
    container.innerHTML = '<span class="loading-hint">No GCP history records</span>';
    return;
  }

  const maxVal = Math.max(...history.map(h => h.amount_ksh_million));
  const minVal = Math.min(...history.map(h => h.amount_ksh_million));
  const height = 90;
  const width = container.clientWidth || 380;
  const barWidth = 32;
  const spacing = (width - (history.length * barWidth)) / (history.length + 1);

  let svg = `
    <svg width="100%" height="${height}" viewBox="0 0 ${width} ${height}" style="overflow: visible;">
      <line x1="0" y1="${height - 20}" x2="${width}" y2="${height - 20}" stroke="rgba(255,255,255,0.15)" stroke-width="1"/>
  `;

  history.forEach((h, i) => {
    const x = spacing + i * (barWidth + spacing);
    const barHeight = Math.max(12, ((h.amount_ksh_million) / maxVal) * (height - 35));
    const y = height - 20 - barHeight;

    svg += `
      <g class="chart-bar-group" style="cursor: pointer;">
        <rect x="${x}" y="${y}" width="${barWidth}" height="${barHeight}" rx="4" fill="url(#barGradient)" opacity="0.85">
          <title>${h.year}: KSh ${h.amount_ksh_million.toLocaleString()} Million</title>
        </rect>
        <text x="${x + barWidth / 2}" y="${height - 6}" font-size="10" fill="#94a3b8" text-anchor="middle" font-family="sans-serif">${h.year}</text>
        <text x="${x + barWidth / 2}" y="${y - 4}" font-size="9" fill="#38bdf8" text-anchor="middle" font-weight="600" font-family="sans-serif">${Math.round(h.amount_ksh_million / 1000)}k</text>
      </g>
    `;
  });

  svg += `
      <defs>
        <linearGradient id="barGradient" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#38bdf8" />
          <stop offset="100%" stop-color="#0284c7" />
        </linearGradient>
      </defs>
    </svg>
  `;

  container.innerHTML = svg;
}

// 10. Render PostGIS Topological Neighbors
function renderNeighborsList(neighbors) {
  const container = document.getElementById('drawer-neighbors-list');
  if (!neighbors || neighbors.length === 0) {
    container.innerHTML = '<span class="loading-hint">Coastal or isolated boundary (0 bordering counties)</span>';
    return;
  }

  container.innerHTML = '';
  neighbors.forEach(n => {
    const chip = document.createElement('div');
    chip.className = 'neighbor-chip';
    chip.innerHTML = `
      <span>${n.neighbor_name}</span>
      <small>${n.shared_boundary_km} km</small>
    `;
    chip.addEventListener('click', () => {
      selectCounty(n.neighbor_iso);
    });
    container.appendChild(chip);
  });
}

// 11. Search Autocomplete
function populateSearchDropdown() {
  const input = document.getElementById('county-search');
  const dropdown = document.getElementById('search-results');

  input.addEventListener('input', () => {
    const query = input.value.trim().toLowerCase();
    if (!query) {
      dropdown.classList.add('hidden');
      return;
    }

    const matches = state.geojsonData.features.filter(f => {
      const name = f.properties.county_name.toLowerCase();
      const iso = f.id.toLowerCase();
      return name.includes(query) || iso.includes(query);
    });

    if (matches.length === 0) {
      dropdown.innerHTML = '<div class="search-item"><span style="color:#64748b;">No matching county</span></div>';
      dropdown.classList.remove('hidden');
      return;
    }

    dropdown.innerHTML = '';
    matches.slice(0, 7).forEach(f => {
      const item = document.createElement('div');
      item.className = 'search-item';
      item.innerHTML = `
        <strong>${f.properties.county_name}</strong>
        <small>${f.id}</small>
      `;
      item.addEventListener('click', () => {
        selectCounty(f.id);
        input.value = '';
        dropdown.classList.add('hidden');
      });
      dropdown.appendChild(item);
    });

    dropdown.classList.remove('hidden');
  });

  document.addEventListener('click', e => {
    if (!input.contains(e.target) && !dropdown.contains(e.target)) {
      dropdown.classList.add('hidden');
    }
  });
}

// 12. Event Listeners
function setupEventListeners() {
  // Metric switch buttons
  document.querySelectorAll('.nav-btn').forEach(btn => {
    btn.addEventListener('click', e => {
      const metric = btn.dataset.metric;
      if (metric && metric !== state.activeMetric) {
        document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.activeMetric = metric;

        renderChoropleth();
        updateLegend();

        // If drawer is open, refresh
        if (state.selectedIso && state.countiesMap.has(state.selectedIso)) {
          selectCounty(state.selectedIso);
        }
      }
    });
  });

  // Drawer close button
  document.getElementById('close-drawer-btn').addEventListener('click', () => {
    document.getElementById('county-drawer').classList.add('closed');
    state.selectedIso = null;
    if (state.geojsonLayer) {
      state.geojsonLayer.eachLayer(l => state.geojsonLayer.resetStyle(l));
    }
  });

  // Peer Comparator controls
  document.getElementById('btn-open-compare').addEventListener('click', () => {
    openComparePanel(state.compareIsos);
  });
  document.getElementById('close-compare-btn').addEventListener('click', () => {
    document.getElementById('compare-panel').classList.add('hidden');
  });
  document.getElementById('btn-compare-neighbors').addEventListener('click', () => {
    if (!state.currentDetail) return;
    const neighborIsos = (state.currentDetail.neighbors || []).slice(0, 7).map(n => n.neighbor_iso);
    openComparePanel([state.currentDetail.county_iso, ...neighborIsos]);
  });
  document.getElementById('btn-preset-lake').addEventListener('click', () => {
    // Kisumu, Homa Bay, Migori, Siaya, Kisii, Nyamira
    const targets = ['Kisumu', 'Homa Bay', 'Migori', 'Siaya', 'Kisii', 'Nyamira'];
    const isos = findIsosByNames(targets);
    if (isos.length >= 2) openComparePanel(isos);
  });
  document.getElementById('btn-preset-cities').addEventListener('click', () => {
    const targets = ['Nairobi', 'Mombasa', 'Nakuru', 'Kiambu', 'Kisumu', 'Uasin Gishu'];
    const isos = findIsosByNames(targets);
    if (isos.length >= 2) openComparePanel(isos);
  });
  document.getElementById('compare-add-select').addEventListener('change', e => {
    const iso = e.target.value;
    e.target.value = '';
    if (iso && !state.compareIsos.includes(iso) && state.compareIsos.length < 8) {
      openComparePanel([...state.compareIsos, iso]);
    }
  });
}

function findIsosByNames(names) {
  const wanted = new Set(names.map(n => n.toLowerCase()));
  const out = [];
  state.countiesMap.forEach((feat, iso) => {
    if (wanted.has(feat.properties.county_name.toLowerCase())) {
      out.push(iso);
    }
  });
  return out;
}

function renderBenchmarks(bm) {
  const container = document.getElementById('drawer-benchmarks-grid');
  if (!bm) {
    container.innerHTML = '<span class="loading-hint">Benchmarks unavailable</span>';
    return;
  }
  const natDelta = bm.pct_vs_national_median_gcp_per_capita;
  const natCls = natDelta >= 0 ? 'delta-pos' : 'delta-neg';
  const natSign = natDelta >= 0 ? '+' : '';

  let neighborRow = '<div class="benchmark-row"><span>Neighbor Peer Median</span><strong>Coastal / 0 peers</strong></div>';
  if (bm.neighbor_median_gcp_per_capita_2024_ksh != null && bm.delta_vs_neighbors_gcp_per_capita_ksh != null) {
    const nDelta = bm.delta_vs_neighbors_gcp_per_capita_ksh;
    const nCls = nDelta >= 0 ? 'delta-pos' : 'delta-neg';
    const nSign = nDelta >= 0 ? '+' : '';
    neighborRow = `
      <div class="benchmark-row">
        <span>vs. ${bm.neighbor_count} Border Neighbors (Median KSh ${bm.neighbor_median_gcp_per_capita_2024_ksh.toLocaleString()})</span>
        <strong class="${nCls}">${nSign}KSh ${nDelta.toLocaleString()}</strong>
      </div>
    `;
  }

  container.innerHTML = `
    <div class="benchmark-row">
      <span>National GCP / Capita Rank</span>
      <strong>#${bm.rank_gcp_per_capita_2024} of 47</strong>
    </div>
    <div class="benchmark-row">
      <span>Real Growth Rank (2020–2024)</span>
      <strong>#${bm.rank_real_gcp_cagr} of 47</strong>
    </div>
    <div class="benchmark-row">
      <span>vs. National Median (KSh ${bm.national_median_gcp_per_capita_2024_ksh.toLocaleString()})</span>
      <strong class="${natCls}">${natSign}${natDelta.toFixed(1)}%</strong>
    </div>
    ${neighborRow}
  `;
}

function populateCompareSelect() {
  const select = document.getElementById('compare-add-select');
  if (!select || !state.geojsonData) return;
  const sorted = [...state.geojsonData.features].sort((a, b) =>
    a.properties.county_name.localeCompare(b.properties.county_name)
  );
  select.innerHTML = '<option value="">+ Add county (2–8)...</option>';
  sorted.forEach(f => {
    const opt = document.createElement('option');
    opt.value = f.id;
    opt.textContent = `${f.properties.county_name} (${f.id})`;
    select.appendChild(opt);
  });
}

async function openComparePanel(isos) {
  state.compareIsos = isos.slice(0, 8);
  const panel = document.getElementById('compare-panel');
  panel.classList.remove('hidden');
  renderCompareChips();

  const wrapper = document.getElementById('compare-table-wrapper');
  if (state.compareIsos.length < 2) {
    wrapper.innerHTML = '<div style="padding:16px;" class="loading-hint">Select at least 2 counties to compare.</div>';
    return;
  }

  wrapper.innerHTML = '<div style="padding:16px;" class="loading-hint">Loading peer comparison...</div>';
  try {
    const res = await fetch(`${state.apiBase}/api/v1/counties/compare?isos=${state.compareIsos.join(',')}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    renderCompareTable(data);
  } catch (err) {
    wrapper.innerHTML = `<div style="padding:16px;" class="loading-hint">Comparison error: ${err.message}</div>`;
  }
}

function renderCompareChips() {
  const container = document.getElementById('compare-selected-chips');
  container.innerHTML = '';
  state.compareIsos.forEach(iso => {
    const feat = state.countiesMap.get(iso);
    const label = feat ? `${feat.properties.county_name} (${iso})` : iso;
    const chip = document.createElement('span');
    chip.className = 'compare-chip';
    chip.innerHTML = `<span>${label}</span><button type="button" aria-label="Remove ${label}">&times;</button>`;
    chip.querySelector('button').addEventListener('click', () => {
      openComparePanel(state.compareIsos.filter(id => id !== iso));
    });
    container.appendChild(chip);
  });
}

function renderCompareTable(data) {
  const wrapper = document.getElementById('compare-table-wrapper');
  const med = data.national_medians;
  const rowsHtml = data.counties.map(c => {
    const bm = c.benchmarks;
    const medDelta = bm.pct_vs_national_median_gcp_per_capita;
    const cls = medDelta >= 0 ? 'delta-pos' : 'delta-neg';
    const sign = medDelta >= 0 ? '+' : '';
    return `
      <tr>
        <td>${c.county_name} <small style="color:#64748b;">(${c.county_iso})</small></td>
        <td>KSh ${c.gcp_2024_ksh_million.toLocaleString()} M</td>
        <td>${bm.national_gcp_2024_share_pct.toFixed(2)}%</td>
        <td>KSh ${c.gcp_per_capita_2024_ksh.toLocaleString()} <span class="${cls}">(${sign}${medDelta.toFixed(1)}%)</span></td>
        <td>${c.real_gcp_cagr_2020_2024_pct.toFixed(2)}%</td>
        <td>${c.population_2024.toLocaleString()}</td>
        <td>${c.population_density_per_sq_km.toFixed(1)} /km²</td>
        <td>#${bm.rank_gcp_per_capita_2024}</td>
      </tr>
    `;
  }).join('');

  wrapper.innerHTML = `
    <table class="compare-table">
      <thead>
        <tr>
          <th>County</th>
          <th>2024 Nominal GCP</th>
          <th>Nat. Share</th>
          <th>2024 GCP / Capita (vs. Med)</th>
          <th>Real CAGR (2016p)</th>
          <th>2024 Pop.</th>
          <th>Density</th>
          <th>Per-Capita Rank</th>
        </tr>
      </thead>
      <tbody>
        ${rowsHtml}
        <tr class="median-ref-row">
          <td>National 47-County Median</td>
          <td>KSh ${med.median_gcp_2024_ksh_million.toLocaleString()} M</td>
          <td>—</td>
          <td>KSh ${med.median_gcp_per_capita_2024_ksh.toLocaleString()}</td>
          <td>${med.median_real_gcp_cagr_pct.toFixed(2)}%</td>
          <td>—</td>
          <td>—</td>
          <td>#24</td>
        </tr>
      </tbody>
    </table>
  `;
}
