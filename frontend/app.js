/* ═══════════════════════════════════════════════════════════════════════════
   OS Resource Simulator – Frontend Application
   ═══════════════════════════════════════════════════════════════════════════ */

const API = '';  // same-origin

const COLORS = [
  '#6c8cff','#34d399','#fbbf24','#f87171',
  '#a78bfa','#fb923c','#38bdf8','#f472b6',
  '#22d3ee','#86efac','#fde68a','#fca5a5',
];

// ── Chart.js global defaults ───────────────────────────────────────────────
Chart.defaults.color = '#a0a4b2';
Chart.defaults.borderColor = '#2a2e3b';
Chart.defaults.font.family = "'Segoe UI', system-ui, sans-serif";
Chart.defaults.font.size = 12;
Chart.defaults.plugins.legend.labels.usePointStyle = true;
Chart.defaults.plugins.legend.labels.padding = 14;

// Track chart instances so we can destroy them before re-creating
const charts = {};

// ── Tab switching ──────────────────────────────────────────────────────────
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById(tab.dataset.tab).classList.add('active');
  });
});

// ── Toast ──────────────────────────────────────────────────────────────────
function toast(msg, type = 'success') {
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = msg;
  document.getElementById('toast-container').appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

// ── Helpers ────────────────────────────────────────────────────────────────
function parseIntList(str) {
  return str.trim().split(/[\s,]+/).filter(Boolean).map(Number);
}

function parseMatrix(text) {
  return text.trim().split('\n').filter(l => l.trim()).map(l => parseIntList(l));
}

async function apiCall(endpoint, body) {
  const res = await fetch(API + endpoint, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (data.error) throw new Error(data.error);
  return data;
}

function destroyChart(id) {
  if (charts[id]) { charts[id].destroy(); delete charts[id]; }
}

function getColor(i) { return COLORS[i % COLORS.length]; }

// ══════════════════════════════════════════════════════════════════════════
// LOAD DEFAULTS
// ══════════════════════════════════════════════════════════════════════════
async function loadDefaults(module) {
  try {
    const res = await fetch(`${API}/api/defaults/${module}`);
    const data = await res.json();

    if (module === 'scheduling') {
      document.getElementById('sched-quantum').value = data.quantum || 3;
      const tbody = document.querySelector('#sched-table tbody');
      tbody.innerHTML = '';
      (data.processes || []).forEach(p => addSchedRow(p.pid, p.arrival, p.burst, p.priority));
    } else if (module === 'paging') {
      document.getElementById('page-frames').value = data.frames || 3;
      document.getElementById('page-refs').value = (data.references || []).join(' ');
    } else if (module === 'allocation') {
      document.getElementById('alloc-parts').value = (data.partitions || []).join(' ');
      document.getElementById('alloc-reqs').value = (data.requests || []).join(' ');
    } else if (module === 'banker') {
      document.getElementById('banker-resources').value = (data.resources || []).join(', ');
      document.getElementById('banker-available').value = (data.available || []).join(' ');
      document.getElementById('banker-processes').value = (data.processes || []).join(', ');
      document.getElementById('banker-max').value = (data.max || []).map(r => r.join(' ')).join('\n');
      document.getElementById('banker-alloc').value = (data.allocation || []).map(r => r.join(' ')).join('\n');
      document.getElementById('banker-requests').value = (data.requests || []).map(r => `${r.pid} ${r.request.join(' ')}`).join('\n');
    } else if (module === 'detection') {
      const ddata = data;
      document.getElementById('detect-processes').value = (ddata.processes || []).join(', ');
      document.getElementById('detect-available').value = (ddata.available || []).join(' ');
      document.getElementById('detect-alloc').value = (ddata.allocation || []).map(r => r.join(' ')).join('\n');
      // Load the second (deadlock) scenario by default for more interesting results
      const sc = ddata.scenarios && ddata.scenarios.length > 1 ? ddata.scenarios[1] : (ddata.scenarios ? ddata.scenarios[0] : null);
      if (sc) {
        document.getElementById('detect-request').value = sc.request.map(r => r.join(' ')).join('\n');
      }
    } else if (module === 'disk') {
      document.getElementById('disk-size').value = data.disk_size || 200;
      document.getElementById('disk-head').value = data.head || 53;
      document.getElementById('disk-direction').value = data.direction || 'up';
      document.getElementById('disk-requests').value = (data.requests || []).join(' ');
    }
    toast(`Loaded default ${module} data`);
  } catch (e) {
    toast(`Failed to load defaults: ${e.message}`, 'error');
  }
}

// ══════════════════════════════════════════════════════════════════════════
// CPU SCHEDULING
// ══════════════════════════════════════════════════════════════════════════
let schedProcCounter = 0;

function addSchedRow(pid, arrival, burst, priority) {
  schedProcCounter++;
  const tbody = document.querySelector('#sched-table tbody');
  const tr = document.createElement('tr');
  pid = pid || `P${schedProcCounter}`;
  tr.innerHTML = `
    <td><input type="text" value="${pid}" class="proc-pid"></td>
    <td><input type="number" value="${arrival ?? 0}" min="0" class="proc-arrival"></td>
    <td><input type="number" value="${burst ?? 1}" min="1" class="proc-burst"></td>
    <td><input type="number" value="${priority ?? 0}" min="0" class="proc-priority"></td>
    <td><button class="btn-delete" onclick="this.closest('tr').remove()" title="Remove">×</button></td>
  `;
  tbody.appendChild(tr);
}

function getSchedProcesses() {
  const rows = document.querySelectorAll('#sched-table tbody tr');
  return Array.from(rows).map(tr => ({
    pid: tr.querySelector('.proc-pid').value.trim(),
    arrival: parseInt(tr.querySelector('.proc-arrival').value),
    burst: parseInt(tr.querySelector('.proc-burst').value),
    priority: parseInt(tr.querySelector('.proc-priority').value),
  }));
}

async function runScheduling() {
  const procs = getSchedProcesses();
  if (!procs.length) { toast('Add at least one process', 'error'); return; }
  const quantum = parseInt(document.getElementById('sched-quantum').value);
  const container = document.getElementById('sched-results');
  container.innerHTML = '<div class="placeholder"><div class="spinner"></div> Running…</div>';

  try {
    const { results } = await apiCall('/api/scheduling', { processes: procs, quantum });
    renderSchedulingResults(results, container);
    toast('Scheduling complete');
  } catch (e) {
    container.innerHTML = `<div class="placeholder"><p style="color:var(--danger)">${e.message}</p></div>`;
    toast(e.message, 'error');
  }
}

function renderSchedulingResults(results, container) {
  // Find best/worst
  const bestWait = Math.min(...results.map(r => r.avg_waiting));
  const worstWait = Math.max(...results.map(r => r.avg_waiting));

  let html = '<h3 class="section-title">📊 Comparison</h3>';

  // Comparison table
  html += `<table class="result-table"><thead><tr>
    <th>Algorithm</th><th class="num">Avg Wait</th><th class="num">Avg TAT</th>
    <th class="num">Avg Resp</th><th class="num">CPU %</th>
    <th class="num">Ctx Switches</th></tr></thead><tbody>`;
  results.forEach(r => {
    const isBest = r.avg_waiting === bestWait;
    const isWorst = r.avg_waiting === worstWait;
    html += `<tr>
      <td><strong>${r.algorithm}</strong></td>
      <td class="num ${isBest ? 'best' : isWorst ? 'worst' : ''}">${r.avg_waiting.toFixed(2)}</td>
      <td class="num">${r.avg_turnaround.toFixed(2)}</td>
      <td class="num">${r.avg_response.toFixed(2)}</td>
      <td class="num">${r.cpu_utilization.toFixed(1)}</td>
      <td class="num">${r.context_switches}</td></tr>`;
  });
  html += '</tbody></table>';

  // Metrics chart
  html += '<div class="chart-container"><canvas id="sched-metrics-chart"></canvas></div>';

  // Gantt charts
  html += '<h3 class="section-title">📋 Gantt Charts</h3>';
  results.forEach((r, ri) => {
    html += renderGantt(r.algorithm, r.gantt, r.makespan);
  });

  // Per-process details (collapsible per algorithm)
  html += '<h3 class="section-title">📄 Per-Process Details</h3>';
  results.forEach((r, ri) => {
    const id = `sched-detail-${ri}`;
    html += `<div class="section-title collapsible-header" onclick="toggleCollapsible('${id}', this)">${r.algorithm}</div>`;
    html += `<div id="${id}" class="collapsible-body">`;
    html += '<table class="result-table"><thead><tr><th>PID</th><th class="num">Arrival</th><th class="num">Burst</th><th class="num">Completion</th><th class="num">TAT</th><th class="num">Waiting</th><th class="num">Response</th></tr></thead><tbody>';
    for (const [pid, m] of Object.entries(r.per_process)) {
      html += `<tr><td>${pid}</td><td class="num">${m.arrival}</td><td class="num">${m.burst}</td><td class="num">${m.completion}</td><td class="num">${m.turnaround}</td><td class="num">${m.waiting}</td><td class="num">${m.response}</td></tr>`;
    }
    html += '</tbody></table></div>';
  });

  container.innerHTML = html;

  // Draw metrics chart
  const ctx = document.getElementById('sched-metrics-chart').getContext('2d');
  destroyChart('sched-metrics');
  charts['sched-metrics'] = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: results.map(r => r.algorithm),
      datasets: [
        { label: 'Avg Waiting', data: results.map(r => r.avg_waiting), backgroundColor: COLORS[0] + '99', borderColor: COLORS[0], borderWidth: 1 },
        { label: 'Avg Turnaround', data: results.map(r => r.avg_turnaround), backgroundColor: COLORS[1] + '99', borderColor: COLORS[1], borderWidth: 1 },
        { label: 'Avg Response', data: results.map(r => r.avg_response), backgroundColor: COLORS[2] + '99', borderColor: COLORS[2], borderWidth: 1 },
      ]
    },
    options: {
      responsive: true,
      plugins: { title: { display: true, text: 'Scheduling Metrics Comparison', font: { size: 14 } } },
      scales: { y: { beginAtZero: true, title: { display: true, text: 'Time Units' } } }
    }
  });
}

function renderGantt(label, gantt, makespan) {
  // Assign consistent colors to PIDs
  const pids = [...new Set(gantt.filter(g => g.pid !== 'IDLE').map(g => g.pid))];
  const pidColor = {};
  pids.forEach((pid, i) => pidColor[pid] = getColor(i));

  const scale = Math.max(600 / makespan, 18);  // pixels per time unit

  let html = `<div class="gantt-label">${label}</div><div class="gantt-wrapper">`;
  html += '<div class="gantt">';
  gantt.forEach(block => {
    const w = (block.end - block.start) * scale;
    const isIdle = block.pid === 'IDLE';
    const color = isIdle ? '' : `background:${pidColor[block.pid]};`;
    html += `<div class="gantt-block ${isIdle ? 'idle' : ''}" style="${color}width:${w}px;" title="${block.pid}: ${block.start}→${block.end}">${w > 22 ? block.pid : ''}</div>`;
  });
  html += '</div><div class="gantt-times">';
  gantt.forEach(block => {
    const w = (block.end - block.start) * scale;
    html += `<div class="gantt-time" style="width:${w}px;">${block.start}</div>`;
  });
  html += `<div class="gantt-time" style="width:30px;">${gantt[gantt.length - 1].end}</div>`;
  html += '</div></div>';
  return html;
}

// ══════════════════════════════════════════════════════════════════════════
// PAGE REPLACEMENT
// ══════════════════════════════════════════════════════════════════════════
async function runPaging() {
  const refsStr = document.getElementById('page-refs').value.trim();
  if (!refsStr) { toast('Enter a reference string', 'error'); return; }
  const refs = parseIntList(refsStr);
  const frames = parseInt(document.getElementById('page-frames').value);
  const container = document.getElementById('page-results');
  container.innerHTML = '<div class="placeholder"><div class="spinner"></div> Running…</div>';

  try {
    const data = await apiCall('/api/paging', { references: refs, frames });
    renderPagingResults(data, container);
    toast('Page replacement complete');
  } catch (e) {
    container.innerHTML = `<div class="placeholder"><p style="color:var(--danger)">${e.message}</p></div>`;
    toast(e.message, 'error');
  }
}

function renderPagingResults(data, container) {
  const { results, curves, belady_anomalies } = data;

  let html = '<h3 class="section-title">📊 Comparison</h3>';

  // Summary table
  html += '<table class="result-table"><thead><tr><th>Algorithm</th><th class="num">Frames</th><th class="num">Faults</th><th class="num">Hits</th><th class="num">Fault Rate</th><th class="num">Hit Ratio</th></tr></thead><tbody>';
  const minFaults = Math.min(...results.map(r => r.faults));
  const maxFaults = Math.max(...results.map(r => r.faults));
  results.forEach(r => {
    html += `<tr><td><strong>${r.algorithm}</strong></td><td class="num">${r.frame_count}</td>
      <td class="num ${r.faults === minFaults ? 'best' : r.faults === maxFaults ? 'worst' : ''}">${r.faults}</td>
      <td class="num">${r.hits}</td>
      <td class="num">${(r.fault_rate * 100).toFixed(1)}%</td>
      <td class="num">${(r.hit_ratio * 100).toFixed(1)}%</td></tr>`;
  });
  html += '</tbody></table>';

  // Fault curve chart
  html += '<div class="chart-container"><canvas id="page-curve-chart"></canvas></div>';

  // Belady's anomaly warning
  if (belady_anomalies && belady_anomalies.length > 0) {
    const a = belady_anomalies[0];
    html += `<div class="observation">⚠️ <strong>Belady's Anomaly detected:</strong> FIFO went from ${a[1]} faults at ${a[0]} frames to ${a[3]} faults at ${a[2]} frames — more frames caused <em>more</em> faults!</div>`;
  }

  // Step-by-step traces (collapsible)
  html += '<h3 class="section-title">📋 Step-by-Step Traces</h3>';
  results.forEach((r, ri) => {
    const id = `page-trace-${ri}`;
    html += `<div class="section-title collapsible-header" onclick="toggleCollapsible('${id}', this)">${r.algorithm} (${r.faults} faults)</div>`;
    html += `<div id="${id}" class="collapsible-body">`;
    html += renderPageTrace(r);
    html += '</div>';
  });

  container.innerHTML = html;

  // Draw fault curve
  if (curves) {
    const labels = Object.keys(Object.values(curves)[0]).sort((a, b) => Number(a) - Number(b));
    const datasets = Object.entries(curves).map(([algo, curve], i) => ({
      label: algo,
      data: labels.map(l => curve[l]),
      borderColor: getColor(i),
      backgroundColor: getColor(i) + '22',
      tension: 0.3,
      pointRadius: 4,
      fill: false,
    }));
    destroyChart('page-curve');
    const ctx = document.getElementById('page-curve-chart').getContext('2d');
    charts['page-curve'] = new Chart(ctx, {
      type: 'line',
      data: { labels: labels.map(l => `${l} frames`), datasets },
      options: {
        responsive: true,
        plugins: { title: { display: true, text: 'Page Faults vs Number of Frames', font: { size: 14 } } },
        scales: {
          y: { beginAtZero: true, title: { display: true, text: 'Page Faults' } },
          x: { title: { display: true, text: 'Frames' } }
        }
      }
    });
  }
}

function renderPageTrace(result) {
  const { steps, frame_count, algorithm } = result;
  let html = '<div style="overflow-x:auto"><table class="trace-table"><thead><tr><th>Step</th><th>Ref</th>';
  for (let f = 0; f < frame_count; f++) html += `<th>F${f}</th>`;
  html += '<th>Result</th><th>Evicted</th></tr></thead><tbody>';
  steps.forEach((s, i) => {
    const cls = s.fault ? 'fault' : 'hit';
    html += `<tr><td>${i + 1}</td><td><strong>${s.ref}</strong></td>`;
    s.frames.forEach(f => html += `<td>${f === null ? '—' : f}</td>`);
    html += `<td class="${cls}">${s.fault ? 'FAULT' : 'HIT'}</td>`;
    html += `<td>${s.evicted !== null && s.evicted !== undefined ? s.evicted : ''}</td></tr>`;
  });
  html += '</tbody></table></div>';
  return html;
}

// ══════════════════════════════════════════════════════════════════════════
// MEMORY ALLOCATION
// ══════════════════════════════════════════════════════════════════════════
async function runAllocation() {
  const partsStr = document.getElementById('alloc-parts').value.trim();
  const reqsStr = document.getElementById('alloc-reqs').value.trim();
  if (!partsStr || !reqsStr) { toast('Enter partitions and requests', 'error'); return; }
  const container = document.getElementById('alloc-results');
  container.innerHTML = '<div class="placeholder"><div class="spinner"></div> Running…</div>';

  try {
    const data = await apiCall('/api/allocation', {
      partitions: parseIntList(partsStr),
      requests: parseIntList(reqsStr),
    });
    renderAllocationResults(data, container);
    toast('Allocation complete');
  } catch (e) {
    container.innerHTML = `<div class="placeholder"><p style="color:var(--danger)">${e.message}</p></div>`;
    toast(e.message, 'error');
  }
}

function renderAllocationResults(data, container) {
  const { results, partitions } = data;
  const totalMem = partitions.reduce((a, b) => a + b, 0);

  let html = '<h3 class="section-title">📊 Comparison</h3>';

  // Summary table
  html += '<table class="result-table"><thead><tr><th>Strategy</th><th class="num">Allocated</th><th class="num">Failed</th><th class="num">Free Left</th><th class="num">Largest Hole</th><th class="num">Ext. Frag Failures</th></tr></thead><tbody>';
  results.forEach(r => {
    html += `<tr><td><strong>${r.strategy}-fit</strong></td>
      <td class="num ${r.failed === 0 ? 'best' : ''}">${r.allocated}</td>
      <td class="num ${r.failed > 0 ? 'worst' : ''}">${r.failed}</td>
      <td class="num">${r.free_total}</td>
      <td class="num">${r.largest_hole}</td>
      <td class="num">${r.ext_frag_failures}</td></tr>`;
  });
  html += '</tbody></table>';

  // Allocation chart
  html += '<div class="chart-container"><canvas id="alloc-chart"></canvas></div>';

  // Visualizations per strategy
  html += '<h3 class="section-title">🧱 Memory Maps</h3>';
  results.forEach((r, ri) => {
    html += `<div class="gantt-label">${r.strategy}-fit</div>`;
    html += renderAllocVis(r, totalMem, ri);
  });

  // Placement details (collapsible)
  html += '<h3 class="section-title">📄 Placement Details</h3>';
  results.forEach((r, ri) => {
    const id = `alloc-detail-${ri}`;
    html += `<div class="section-title collapsible-header" onclick="toggleCollapsible('${id}', this)">${r.strategy}-fit</div>`;
    html += `<div id="${id}" class="collapsible-body"><table class="result-table"><thead><tr><th class="num">Request</th><th>Status</th><th>Hole Info</th></tr></thead><tbody>`;
    r.placements.forEach(p => {
      html += `<tr><td class="num">${p.request_size}</td><td>${p.placed ? '<span class="badge badge-safe">PLACED</span>' : '<span class="badge badge-unsafe">FAILED</span>'}</td>
        <td>${p.placed ? `@${p.hole_base} (was ${p.hole_size_before})` : '—'}</td></tr>`;
    });
    html += '</tbody></table></div>';
  });

  container.innerHTML = html;

  // Draw chart
  destroyChart('alloc');
  const ctx = document.getElementById('alloc-chart').getContext('2d');
  charts['alloc'] = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: results.map(r => `${r.strategy}-fit`),
      datasets: [
        { label: 'Allocated', data: results.map(r => r.allocated), backgroundColor: COLORS[1] + '99', borderColor: COLORS[1], borderWidth: 1 },
        { label: 'Failed', data: results.map(r => r.failed), backgroundColor: COLORS[3] + '99', borderColor: COLORS[3], borderWidth: 1 },
      ]
    },
    options: {
      responsive: true,
      plugins: { title: { display: true, text: 'Allocation Results by Strategy', font: { size: 14 } } },
      scales: { y: { beginAtZero: true, title: { display: true, text: 'Count' }, ticks: { stepSize: 1 } } }
    }
  });
}

function renderAllocVis(result, totalMem, colorOffset) {
  // Build a visual representation of the memory after allocation
  let html = '<div class="alloc-vis">';
  // Show placed blocks and remaining holes
  const segments = [];
  result.placements.forEach((p, pi) => {
    if (p.placed) {
      segments.push({ type: 'used', size: p.request_size, label: `R${pi+1} (${p.request_size})`, color: getColor(pi + colorOffset * 4) });
    }
  });
  result.holes.forEach(h => {
    segments.push({ type: 'free', size: h.size, label: `Free (${h.size})`, color: null });
  });
  // Sort by position is tricky without base info, so just show proportionally
  const total = segments.reduce((a, s) => a + s.size, 0) || 1;
  segments.forEach(s => {
    const pct = (s.size / totalMem) * 100;
    if (s.type === 'used') {
      html += `<div class="alloc-block" style="background:${s.color};width:${pct}%" title="${s.label}">${pct > 8 ? s.label : ''}</div>`;
    } else {
      html += `<div class="alloc-block alloc-free" style="width:${pct}%" title="${s.label}">${pct > 8 ? s.label : ''}</div>`;
    }
  });
  html += '</div>';
  return html;
}

// ══════════════════════════════════════════════════════════════════════════
// BANKER'S ALGORITHM
// ══════════════════════════════════════════════════════════════════════════
async function runBanker() {
  const container = document.getElementById('banker-results');
  container.innerHTML = '<div class="placeholder"><div class="spinner"></div> Running…</div>';

  try {
    const resources = document.getElementById('banker-resources').value.split(',').map(s => s.trim()).filter(Boolean);
    const available = parseIntList(document.getElementById('banker-available').value);
    const processes = document.getElementById('banker-processes').value.split(',').map(s => s.trim()).filter(Boolean);
    const max = parseMatrix(document.getElementById('banker-max').value);
    const allocation = parseMatrix(document.getElementById('banker-alloc').value);
    const reqLines = document.getElementById('banker-requests').value.trim().split('\n').filter(l => l.trim());
    const requests = reqLines.map(l => {
      const parts = l.trim().split(/\s+/);
      return { pid: parts[0], request: parts.slice(1).map(Number) };
    });

    const data = await apiCall('/api/banker', { resources, available, processes, max, allocation, requests });
    renderBankerResults(data, container);
    toast('Banker analysis complete');
  } catch (e) {
    container.innerHTML = `<div class="placeholder"><p style="color:var(--danger)">${e.message}</p></div>`;
    toast(e.message, 'error');
  }
}

function renderBankerResults(data, container) {
  const { state, safety, requests } = data;

  let html = '<h3 class="section-title">📋 System State</h3>';

  // State table
  html += '<table class="result-table"><thead><tr><th>Process</th>';
  state.resources.forEach(r => html += `<th class="num">Alloc ${r}</th>`);
  state.resources.forEach(r => html += `<th class="num">Max ${r}</th>`);
  state.resources.forEach(r => html += `<th class="num">Need ${r}</th>`);
  html += '</tr></thead><tbody>';
  state.processes.forEach((p, i) => {
    html += `<tr><td><strong>${p}</strong></td>`;
    state.allocation[i].forEach(v => html += `<td class="num">${v}</td>`);
    state.maximum[i].forEach(v => html += `<td class="num">${v}</td>`);
    state.need[i].forEach(v => html += `<td class="num">${v}</td>`);
    html += '</tr>';
  });
  html += '</tbody></table>';
  html += `<p style="margin:.5rem 0;font-size:.85rem;color:var(--text2)">Available: <strong>${state.available.join(' ')}</strong> &nbsp;|&nbsp; Total: <strong>${state.total.join(' ')}</strong></p>`;

  // Safety result
  html += '<h3 class="section-title">🛡️ Safety Analysis</h3>';
  html += `<div style="margin-bottom:.75rem"><span class="badge ${safety.safe ? 'badge-safe' : 'badge-unsafe'}">${safety.safe ? '✓ SAFE' : '✗ UNSAFE'}</span></div>`;

  if (safety.safe) {
    html += `<div class="observation">Safe sequence: <strong>${safety.sequence.join(' → ')}</strong></div>`;
  } else {
    html += `<div class="observation" style="border-left-color:var(--danger)">Cannot finish: <strong>${safety.stuck.join(', ')}</strong></div>`;
  }

  // Safety steps
  if (safety.steps.length > 0) {
    html += '<table class="result-table"><thead><tr><th>Run</th><th>Need</th><th>Work Before</th><th>Work After</th></tr></thead><tbody>';
    safety.steps.forEach(s => {
      html += `<tr><td><strong>${s.pid}</strong></td><td class="num">${s.need.join(' ')}</td><td class="num">${s.work_before.join(' ')}</td><td class="num">${s.work_after.join(' ')}</td></tr>`;
    });
    html += '</tbody></table>';
  }

  // Safety chart
  html += '<div class="chart-container"><canvas id="banker-chart"></canvas></div>';

  // Resource requests
  if (requests.length > 0) {
    html += '<h3 class="section-title">📨 Resource Requests</h3>';
    requests.forEach(r => {
      const badgeClass = r.status === 'GRANTED' ? 'badge-granted' : r.status === 'WAIT_RESOURCES' ? 'badge-wait' : 'badge-denied';
      const statusLabel = r.status === 'GRANTED' ? '✓ GRANTED' : r.status === 'WAIT_RESOURCES' ? '⏳ WAIT' : '✗ DENIED';
      html += `<div class="observation" style="border-left-color:${r.status === 'GRANTED' ? 'var(--success)' : r.status === 'WAIT_RESOURCES' ? 'var(--warning)' : 'var(--danger)'}">
        <strong>${r.pid}</strong> requests [${r.request.join(', ')}]: <span class="badge ${badgeClass}">${statusLabel}</span>
        <br><span style="font-size:.78rem;color:var(--muted)">${r.message}</span></div>`;
    });
  }

  container.innerHTML = html;

  // Draw safety chart - work progression
  if (safety.steps.length > 0) {
    destroyChart('banker');
    const ctx = document.getElementById('banker-chart').getContext('2d');
    const labels = ['Initial', ...safety.steps.map(s => s.pid)];
    const datasets = state.resources.map((res, ri) => ({
      label: `Resource ${res}`,
      data: [state.available[ri], ...safety.steps.map(s => s.work_after[ri])],
      borderColor: getColor(ri),
      backgroundColor: getColor(ri) + '33',
      tension: 0.3,
      fill: true,
    }));
    charts['banker'] = new Chart(ctx, {
      type: 'line',
      data: { labels, datasets },
      options: {
        responsive: true,
        plugins: { title: { display: true, text: 'Work Vector Progression During Safety Check', font: { size: 14 } } },
        scales: {
          y: { beginAtZero: true, title: { display: true, text: 'Available Units' } },
          x: { title: { display: true, text: 'Process Completed' } },
        }
      }
    });
  }
}

// ══════════════════════════════════════════════════════════════════════════
// DEADLOCK DETECTION
// ══════════════════════════════════════════════════════════════════════════
async function runDetection() {
  const container = document.getElementById('detect-results');
  container.innerHTML = '<div class="placeholder"><div class="spinner"></div> Running…</div>';

  try {
    const processes = document.getElementById('detect-processes').value.split(',').map(s => s.trim()).filter(Boolean);
    const available = parseIntList(document.getElementById('detect-available').value);
    const allocation = parseMatrix(document.getElementById('detect-alloc').value);
    const req = parseMatrix(document.getElementById('detect-request').value);

    const data = await apiCall('/api/detection', { processes, available, allocation, request: req });
    renderDetectionResults(data, container);
    toast('Detection complete');
  } catch (e) {
    container.innerHTML = `<div class="placeholder"><p style="color:var(--danger)">${e.message}</p></div>`;
    toast(e.message, 'error');
  }
}

function renderDetectionResults(data, container) {
  let html = '<h3 class="section-title">🔍 Detection Result</h3>';

  html += `<div style="margin-bottom:1rem"><span class="badge ${data.has_deadlock ? 'badge-unsafe' : 'badge-safe'}">${data.has_deadlock ? '🔒 DEADLOCK DETECTED' : '✓ NO DEADLOCK'}</span></div>`;

  if (data.has_deadlock) {
    html += `<div class="observation" style="border-left-color:var(--danger)">Deadlocked processes: <strong>${data.deadlocked.join(', ')}</strong></div>`;
  }

  if (data.sequence.length > 0) {
    html += `<div class="observation">Completion order: <strong>${data.sequence.join(' → ')}</strong></div>`;
  }

  // Visual representation
  html += '<div class="chart-container"><canvas id="detect-chart"></canvas></div>';
  container.innerHTML = html;

  // Draw a simple chart showing which processes finished
  destroyChart('detect');
  const allProcs = [...data.sequence, ...data.deadlocked];
  const ctx = document.getElementById('detect-chart').getContext('2d');
  charts['detect'] = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: allProcs,
      datasets: [{
        label: 'Status',
        data: allProcs.map(p => data.deadlocked.includes(p) ? -1 : 1),
        backgroundColor: allProcs.map(p => data.deadlocked.includes(p) ? COLORS[3] + '99' : COLORS[1] + '99'),
        borderColor: allProcs.map(p => data.deadlocked.includes(p) ? COLORS[3] : COLORS[1]),
        borderWidth: 1,
      }]
    },
    options: {
      responsive: true,
      indexAxis: 'y',
      plugins: {
        title: { display: true, text: 'Process Status', font: { size: 14 } },
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => ctx.raw > 0 ? 'Completed' : 'Deadlocked'
          }
        }
      },
      scales: {
        x: { display: false },
        y: { title: { display: true, text: 'Process' } }
      }
    }
  });
}

// ══════════════════════════════════════════════════════════════════════════
// DISK SCHEDULING
// ══════════════════════════════════════════════════════════════════════════
async function runDisk() {
  const reqStr = document.getElementById('disk-requests').value.trim();
  if (!reqStr) { toast('Enter disk requests', 'error'); return; }
  const container = document.getElementById('disk-results');
  container.innerHTML = '<div class="placeholder"><div class="spinner"></div> Running…</div>';

  try {
    const data = await apiCall('/api/disk', {
      requests: parseIntList(reqStr),
      head: parseInt(document.getElementById('disk-head').value),
      disk_size: parseInt(document.getElementById('disk-size').value),
      direction: document.getElementById('disk-direction').value,
    });
    renderDiskResults(data, container);
    toast('Disk scheduling complete');
  } catch (e) {
    container.innerHTML = `<div class="placeholder"><p style="color:var(--danger)">${e.message}</p></div>`;
    toast(e.message, 'error');
  }
}

function renderDiskResults(data, container) {
  const { results, disk_size } = data;
  const minMove = Math.min(...results.map(r => r.total_movement));
  const maxMove = Math.max(...results.map(r => r.total_movement));

  let html = '<h3 class="section-title">📊 Total Head Movement</h3>';

  // Algorithm cards
  html += '<div class="algo-cards">';
  results.forEach(r => {
    const cls = r.total_movement === minMove ? 'best-card' : r.total_movement === maxMove ? 'worst-card' : '';
    html += `<div class="algo-card ${cls}">
      <div class="algo-name">${r.algorithm}</div>
      <div class="algo-value">${r.total_movement}</div>
      <div class="algo-label">cylinders</div>
      <div style="font-size:.72rem;color:var(--muted);margin-top:.3rem">avg ${r.avg_seek}/req</div>
    </div>`;
  });
  html += '</div>';

  // Comparison bar chart
  html += '<div class="chart-container"><canvas id="disk-bar-chart"></canvas></div>';

  // Head movement paths chart
  html += '<h3 class="section-title">📈 Head Movement Paths</h3>';
  html += '<div class="chart-container" style="height:350px"><canvas id="disk-path-chart"></canvas></div>';

  // Service order table
  html += '<h3 class="section-title">📋 Service Details</h3>';
  html += '<table class="result-table"><thead><tr><th>Algorithm</th><th class="num">Total</th><th class="num">Avg/Req</th><th>Service Order</th></tr></thead><tbody>';
  results.forEach(r => {
    html += `<tr><td><strong>${r.algorithm}</strong></td>
      <td class="num ${r.total_movement === minMove ? 'best' : r.total_movement === maxMove ? 'worst' : ''}">${r.total_movement}</td>
      <td class="num">${r.avg_seek}</td>
      <td style="font-size:.75rem;font-family:monospace">${r.service_order.join(' → ')}</td></tr>`;
  });
  html += '</tbody></table>';

  container.innerHTML = html;

  // Bar chart
  destroyChart('disk-bar');
  const ctx1 = document.getElementById('disk-bar-chart').getContext('2d');
  charts['disk-bar'] = new Chart(ctx1, {
    type: 'bar',
    data: {
      labels: results.map(r => r.algorithm),
      datasets: [{
        label: 'Total Movement',
        data: results.map(r => r.total_movement),
        backgroundColor: results.map((r, i) => {
          if (r.total_movement === minMove) return COLORS[1] + '99';
          if (r.total_movement === maxMove) return COLORS[3] + '99';
          return COLORS[0] + '99';
        }),
        borderColor: results.map((r, i) => {
          if (r.total_movement === minMove) return COLORS[1];
          if (r.total_movement === maxMove) return COLORS[3];
          return COLORS[0];
        }),
        borderWidth: 1,
      }]
    },
    options: {
      responsive: true,
      plugins: {
        title: { display: true, text: 'Total Head Movement by Algorithm', font: { size: 14 } },
        legend: { display: false },
      },
      scales: { y: { beginAtZero: true, title: { display: true, text: 'Cylinders' } } }
    }
  });

  // Path chart (line chart showing head position over service steps)
  destroyChart('disk-path');
  const ctx2 = document.getElementById('disk-path-chart').getContext('2d');
  const maxLen = Math.max(...results.map(r => r.path.length));
  const pathLabels = Array.from({ length: maxLen }, (_, i) => i === 0 ? 'Start' : `Step ${i}`);
  charts['disk-path'] = new Chart(ctx2, {
    type: 'line',
    data: {
      labels: pathLabels,
      datasets: results.map((r, i) => ({
        label: r.algorithm,
        data: r.path,
        borderColor: getColor(i),
        backgroundColor: getColor(i) + '11',
        tension: 0,
        pointRadius: 3,
        fill: false,
        borderWidth: 2,
      }))
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { title: { display: true, text: 'Head Position Over Time', font: { size: 14 } } },
      scales: {
        y: { min: 0, max: disk_size, title: { display: true, text: 'Cylinder' } },
        x: { title: { display: true, text: 'Service Step' } }
      }
    }
  });
}

// ══════════════════════════════════════════════════════════════════════════
// UTILITIES
// ══════════════════════════════════════════════════════════════════════════
function toggleCollapsible(id, header) {
  const body = document.getElementById(id);
  body.classList.toggle('open');
  header.classList.toggle('open');
}

// Auto-load defaults for scheduling tab on page load
window.addEventListener('DOMContentLoaded', () => {
  loadDefaults('scheduling');
});

