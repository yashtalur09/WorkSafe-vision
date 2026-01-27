(() => {
  const byId = (id) => document.getElementById(id);

  function hasPlotly() {
    return typeof window !== 'undefined' && typeof window.Plotly !== 'undefined';
  }

  function safeObj(o) {
    return (o && typeof o === 'object') ? o : {};
  }

  function renderCharts(prefix, analytics) {
    if (!hasPlotly()) {
      const ids = ['risk', 'ppe', 'posture', 'injury', 'activity'];
      ids.forEach((suffix) => {
        const el = byId(`${prefix}-${suffix}`);
        if (el && !el.dataset.vaMsg) {
          el.dataset.vaMsg = '1';
          el.innerHTML = '<div class="muted">Charts unavailable: Plotly not loaded. Ensure you installed dependencies and refresh.</div>';
        }
      });
      return;
    }

    const rd = safeObj(analytics.risk_distribution);
    const ppe = safeObj(analytics.ppe_breakdown);
    const posture = safeObj(analytics.posture_breakdown);
    const injury = safeObj(analytics.injury_risk);
    const activity = safeObj(analytics.work_activity);

    const riskEl = byId(`${prefix}-risk`);
    const ppeEl = byId(`${prefix}-ppe`);
    const postureEl = byId(`${prefix}-posture`);
    const injuryEl = byId(`${prefix}-injury`);
    const activityEl = byId(`${prefix}-activity`);

    const baseLayout = {
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { color: '#e5e7eb' },
      margin: { l: 30, r: 18, t: 26, b: 34 },
      showlegend: true,
    };

    const config = { responsive: true, displayModeBar: false };

    if (riskEl) {
      const values = [Number(rd.Safe || 0), Number(rd.Warning || 0), Number(rd.Critical || 0)];
      window.Plotly.react(
        riskEl,
        [{
          type: 'pie',
          labels: ['Safe', 'Warning', 'Critical'],
          values,
          hole: 0.45,
          textinfo: 'label+percent',
          marker: { colors: ['#22c55e', '#60a5fa', '#ef4444'] },
        }],
        {
          ...baseLayout,
          margin: { l: 10, r: 10, t: 26, b: 10 },
        },
        config
      );
    }

    if (ppeEl) {
      const labels = Object.keys(ppe);
      const values = labels.map((k) => Number(ppe[k] || 0));
      window.Plotly.react(
        ppeEl,
        [{
          type: 'bar',
          x: labels.length ? labels : ['None'],
          y: labels.length ? values : [0],
          marker: { color: '#60a5fa' },
        }],
        {
          ...baseLayout,
          yaxis: { gridcolor: 'rgba(229,231,235,0.12)', zerolinecolor: 'rgba(229,231,235,0.12)' },
          xaxis: { tickangle: -15 },
        },
        config
      );
    }

    if (postureEl) {
      const labels = Object.keys(posture);
      const values = labels.map((k) => Number(posture[k] || 0));
      window.Plotly.react(
        postureEl,
        [{
          type: 'bar',
          x: labels.length ? labels : ['Unknown'],
          y: labels.length ? values : [0],
          marker: { color: '#60a5fa' },
        }],
        {
          ...baseLayout,
          yaxis: { gridcolor: 'rgba(229,231,235,0.12)', zerolinecolor: 'rgba(229,231,235,0.12)' },
          xaxis: { tickangle: -10 },
        },
        config
      );
    }

    if (injuryEl) {
      const score = Number(injury.score || 0);
      window.Plotly.react(
        injuryEl,
        [{
          type: 'indicator',
          mode: 'gauge+number',
          value: score,
          number: { suffix: '%', font: { color: '#e5e7eb' } },
          gauge: {
            axis: { range: [0, 100], tickcolor: '#aab3c5' },
            bar: { color: '#60a5fa' },
            bgcolor: 'rgba(0,0,0,0)',
            steps: [
              { range: [0, 40], color: 'rgba(34,197,94,0.25)' },
              { range: [40, 70], color: 'rgba(96,165,250,0.22)' },
              { range: [70, 100], color: 'rgba(239,68,68,0.22)' },
            ],
          },
        }],
        {
          ...baseLayout,
          margin: { l: 24, r: 24, t: 24, b: 16 },
        },
        config
      );
    }

    if (activityEl) {
      const activePct = Number(activity.active_pct || 0);
      const lowPct = Number(activity.low_pct || 0);
      window.Plotly.react(
        activityEl,
        [{
          type: 'pie',
          labels: ['Active work', 'Low/Idle'],
          values: [activePct, lowPct],
          hole: 0.5,
          textinfo: 'label+percent',
          marker: { colors: ['#22c55e', '#aab3c5'] },
        }],
        {
          ...baseLayout,
          margin: { l: 10, r: 10, t: 26, b: 10 },
        },
        config
      );
    }
  }

  async function pollLiveAnalytics(prefix) {
    if (!byId(`${prefix}-risk`)) return;

    while (true) {
      try {
        const res = await fetch('/analytics/live.json', { cache: 'no-store' });
        const data = await res.json();
        if (data && data.analytics) renderCharts(prefix, data.analytics);
      } catch {
        // ignore
      }
      await new Promise((r) => setTimeout(r, 750));
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    // image/video pages: server injects window.__VISIONARMOR_ANALYTICS__
    const a = window.__VISIONARMOR_ANALYTICS__;
    const prefix = window.__VISIONARMOR_ANALYTICS_PREFIX__;
    if (a && prefix) {
      renderCharts(prefix, a);
    }

    // live page: poll endpoint
    if (byId('live-analytics-risk')) {
      pollLiveAnalytics('live-analytics');
    }

    window.addEventListener('resize', () => {
      // Plotly is already configured as responsive, but this improves robustness.
      if (!hasPlotly()) return;
      const targets = document.querySelectorAll('.va-plot');
      targets.forEach((el) => {
        try { window.Plotly.Plots.resize(el); } catch { /* ignore */ }
      });
    });
  });
})();
