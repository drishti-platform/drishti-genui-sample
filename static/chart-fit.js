// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// Fits the board's charts to their boxes. The painter (<elements-view>) draws a chart panel as soon as its data is there, and the style sheet that gives the
// panel's box its height can arrive after that, in the painter's shadow root: the engine then measured the box at 0 high and drew nothing a person could see
// (the line chart of "Show VaR history for the last 250 days"). Each chart's box is watched here and the engine's drawing fitted to it whenever it changes size.
// The drawing library does this itself from the Elements release that follows 4.0.1 (drishti-chart-report: OptionChart watches its box); this file goes when this
// sample vendors that release.

/** Watches every chart of a <rachana-view> (its painter's shadow root, as it paints and repaints) and fits each one when its box changes size. */
export function fitCharts(view) {
  const win = view.ownerDocument.defaultView;
  if (typeof win.ResizeObserver !== 'function') return;
  const seen = new WeakSet();
  const fit = (el) => { const chart = win.echarts && win.echarts.getInstanceByDom(el); if (chart && !chart.isDisposed()) chart.resize(); };
  const ro = new win.ResizeObserver((entries) => entries.forEach((e) => fit(e.target)));
  const watched = new WeakSet();
  const scan = (root) => root.querySelectorAll('[_echarts_instance_]').forEach((el) => { if (!seen.has(el)) { seen.add(el); ro.observe(el); } });
  const watch = (root) => {                                   // a shadow root is watched once for new charts
    if (!root || watched.has(root)) return;
    watched.add(root);
    new MutationObserver(() => scan(root)).observe(root, { childList: true, subtree: true });
    scan(root);
  };
  const look = () => { const painter = view.querySelector('elements-view'); if (painter && painter.shadowRoot) { watch(painter.shadowRoot); return true; } return false; };
  new MutationObserver(look).observe(view, { childList: true, subtree: true });          // the painter is made on the first paint
  view.addEventListener('rachana-view:ready', look);
  // the painter's shadow root is attached after the painter is in the page, with no change a page can observe: look again on each frame until it is there
  let frames = 0;
  const wait = () => { if (!look() && ++frames < 600) win.requestAnimationFrame(wait); };
  wait();
}
