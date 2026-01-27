(() => {
  function byId(id) {
    return document.getElementById(id);
  }

  function statusColor(status) {
    if (status === 'Critical') return '#ef4444';
    if (status === 'Warning') return '#facc15';
    return '#22c55e';
  }

  function buildTraces(points) {
    const xs = points.map(p => p.t);
    const ys = points.map(p => p.level);
    const markerColors = points.map(p => statusColor(p.overall_status));

    // Line segments colored by the current point's risk level.
    const segTraces = [];
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1];
      const b = points[i];
      const c = statusColor(b.overall_status);
      segTraces.push({
        type: 'scatter',
        mode: 'lines',
        x: [a.t, b.t],
        y: [a.level, b.level],
        line: { color: c, width: 3 },
        hoverinfo: 'skip',
        showlegend: false,
      });
    }

    const markers = {
      type: 'scatter',
      mode: 'markers',
      x: xs,
      y: ys,
      marker: { size: 10, color: markerColors, line: { width: 1, color: '#111827' } },
      text: points.map(p => `${p.overall_status} @ ${p.t.toFixed(1)}s`),
      hoverinfo: 'text',
      name: 'Risk',
      showlegend: false,
    };

    // Legend entries (dummy)
    const legend = [
      { type: 'scatter', mode: 'lines', x: [null], y: [null], line: { color: '#22c55e', width: 3 }, name: 'Safe' },
      { type: 'scatter', mode: 'lines', x: [null], y: [null], line: { color: '#facc15', width: 3 }, name: 'Warning' },
      { type: 'scatter', mode: 'lines', x: [null], y: [null], line: { color: '#ef4444', width: 3 }, name: 'Critical' },
    ];

    return [...segTraces, markers, ...legend];
  }

  async function fetchTimeline(el) {
    const mode = el.getAttribute('data-mode') || '';
    const token = el.getAttribute('data-token') || '';
    const url = mode === 'live'
      ? '/risk/timeline?mode=live'
      : `/risk/timeline?token=${encodeURIComponent(token)}`;

    const res = await fetch(url, { cache: 'no-store' });
    if (!res.ok) throw new Error('timeline fetch failed');
    return res.json();
  }

  function renderTimeline(el, payload) {
    if (!window.Plotly) return;

    const points = Array.isArray(payload.points) ? payload.points : [];
    if (!points.length) {
      el.innerHTML = '<div class="muted">No timeline data available.</div>';
      return;
    }

    const traces = buildTraces(points);

    const layout = {
      title: { text: 'Risk Escalation Timeline', font: { size: 14 } },
      margin: { l: 46, r: 16, t: 40, b: 40 },
      xaxis: { title: 'Time (s)', zeroline: false },
      yaxis: {
        title: 'Risk level',
        range: [-0.2, 2.2],
        tickmode: 'array',
        tickvals: [0, 1, 2],
        ticktext: ['Safe (0)', 'Warning (1)', 'Critical (2)'],
        zeroline: false,
      },
      legend: { orientation: 'h', y: -0.25 },
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
    };

    const config = { displayModeBar: false, responsive: true };
    window.Plotly.newPlot(el, traces, layout, config);
  }

  async function init() {
    const chartEl = byId('riskTimeline');
    if (!chartEl) return;

    const summaryEl = byId('riskTimelineSummary');
    const mode = chartEl.getAttribute('data-mode') || '';

    async function refresh() {
      try {
        const payload = await fetchTimeline(chartEl);
        renderTimeline(chartEl, payload);
        if (summaryEl && payload.summary && payload.summary.text) {
          summaryEl.textContent = payload.summary.text;
        }
      } catch {
        // ignore
      }
    }

    await refresh();

    if (mode === 'live') {
      window.setInterval(refresh, 1000);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
