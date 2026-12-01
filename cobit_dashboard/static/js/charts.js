/* Utilidades de Chart.js compartidas por las páginas del dashboard. */
(function () {
  const C = {
    navy: "#24406a", navyDark: "#14213d", navyMid: "#3d5a80", navyLight: "#8fa3bf",
    slate: "#64748b", slateLight: "#a8b3c4", grid: "#e2e8f0",
    critical: "#8b2e2e", watch: "#8a6420", ok: "#2e6150",
  };
  const DOMAIN_COLORS = { EDM: "#14213d", APO: "#24406a", BAI: "#3d5a80", DSS: "#5f7896", MEA: "#8fa3bf" };

  if (window.Chart) {
    Chart.defaults.font.family = '"Segoe UI", system-ui, -apple-system, Arial, sans-serif';
    Chart.defaults.font.size = 12;
    Chart.defaults.color = "#5b6b80";
    Chart.defaults.borderColor = C.grid;
    Chart.defaults.maintainAspectRatio = false;
    Chart.defaults.plugins.legend.labels.boxWidth = 12;
    Chart.defaults.plugins.tooltip.backgroundColor = "#14213d";
  }

  const levelScale = { min: 0, max: 5, ticks: { stepSize: 1 }, title: { display: true, text: "Nivel de capacidad" } };

  function isSynthetic(point) {
    return point && (point.source === "synthetic_baseline" || (point.synthetic_share !== undefined && point.synthetic_share >= 1));
  }

  /* Historial (sintético en gris discontinuo, real en azul) + proyección discontinua + meta opcional. */
  function history(canvasId, hist, forecast, opts) {
    opts = opts || {};
    const el = document.getElementById(canvasId);
    if (!el) return null;
    const labels = hist.map(p => p.period_label).concat(forecast.map(p => p.period_label));
    const histData = hist.map(p => p.level).concat(forecast.map(() => null));
    const foreData = hist.map((p, i) => (i === hist.length - 1 ? p.level : null)).concat(forecast.map(p => p.level));
    const pointColors = hist.map(p => (isSynthetic(p) ? "#ffffff" : C.navy));
    const pointBorders = hist.map(p => (isSynthetic(p) ? C.slateLight : C.navy));
    const datasets = [
      {
        label: opts.label || "Historial", data: histData, borderColor: C.navy, borderWidth: 2,
        pointBackgroundColor: pointColors, pointBorderColor: pointBorders, pointRadius: 4, tension: 0,
        segment: {
          borderColor: ctx => (isSynthetic(hist[ctx.p0DataIndex]) || isSynthetic(hist[ctx.p1DataIndex]) ? C.slateLight : C.navy),
          borderDash: ctx => (isSynthetic(hist[ctx.p0DataIndex]) || isSynthetic(hist[ctx.p1DataIndex]) ? [5, 4] : undefined),
        },
      },
      {
        label: "Proyección", data: foreData, borderColor: C.navyMid, borderDash: [6, 4], borderWidth: 2,
        pointRadius: ctx => (ctx.dataIndex < hist.length ? 0 : 3), pointBackgroundColor: C.navyMid, tension: 0,
      },
    ];
    if (opts.extra) opts.extra.forEach(d => datasets.push(d));
    if (opts.target !== undefined && opts.target !== null) {
      datasets.push({ label: "Meta", data: labels.map(() => opts.target), borderColor: C.watch, borderDash: [2, 3],
                      borderWidth: 1.5, pointRadius: 0 });
    }
    return new Chart(el, {
      type: "line",
      data: { labels, datasets },
      options: {
        scales: { y: levelScale },
        plugins: {
          legend: { display: opts.legend !== false, position: "bottom" },
          tooltip: {
            callbacks: {
              afterLabel: ctx => {
                if (ctx.datasetIndex !== 0) return "";
                const p = hist[ctx.dataIndex];
                if (!p) return "";
                if (p.synthetic_share !== undefined) return "Valores sintéticos: " + Math.round(p.synthetic_share * 100) + " %";
                return "Origen: " + (SOURCE_LABELS[p.source] || p.source);
              },
            },
          },
        },
      },
    });
  }

  const SOURCE_LABELS = {
    synthetic_baseline: "Sintético (línea base)", real_assessment: "Diagnóstico real",
    n8n: "Inyectado por n8n", api: "Inyectado por API", escenario: "Escenario simulado",
  };

  function domainBars(canvasId, domains, opts) {
    opts = opts || {};
    const el = document.getElementById(canvasId);
    if (!el) return null;
    return new Chart(el, {
      type: "bar",
      data: {
        labels: domains.map(d => d.code),
        datasets: [
          { label: "Nivel promedio", data: domains.map(d => d.avg), backgroundColor: domains.map(d => DOMAIN_COLORS[d.code] || C.navy), borderRadius: 2 },
          { label: "Meta promedio", data: domains.map(d => d.target_avg), backgroundColor: "rgba(138,100,32,.18)", borderColor: C.watch, borderWidth: 1, borderRadius: 2 },
        ],
      },
      options: {
        scales: { y: levelScale },
        plugins: {
          legend: { display: opts.legend !== false, position: "bottom" },
          tooltip: { callbacks: { title: items => { const d = domains[items[0].dataIndex]; return d.code + " - " + d.name; },
                                  afterBody: items => { const d = domains[items[0].dataIndex]; return "Objetivos evaluados: " + d.assessed + " de " + d.total; } } },
        },
        onClick: opts.onClick ? (evt, els) => { if (els.length) opts.onClick(domains[els[0].index]); } : undefined,
      },
    });
  }

  window.CobitCharts = { C, DOMAIN_COLORS, history, domainBars, levelScale, SOURCE_LABELS };
})();
