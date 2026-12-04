// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// The chrome's behaviour on every page (the sign-in page too): the theme menu, after the Drishti console's. A theme is chosen from the
// menu, set as data-theme (and Bootstrap's data-bs-theme) on <html>, and remembered in this browser (the same key the theme bootstrap
// script of the console look reads before first paint). Plain script, no inline code, no eval.
(function () {
  'use strict';
  var root = document.documentElement;
  var THEMES = ['terminal', 'light', 'wallstreet', 'blue', 'green', 'crimson', 'crimson-dark', 'terminal-green', 'terminal-crimson', 'terminal-blue'];
  var LIGHT = ['light', 'crimson'];

  function apply(theme) {
    if (THEMES.indexOf(theme) < 0) { return; }
    root.setAttribute('data-theme', theme);
    root.setAttribute('data-bs-theme', LIGHT.indexOf(theme) >= 0 ? 'light' : 'dark');
    try { localStorage.setItem('drishti.theme', theme); } catch (e) { /* storage blocked: the choice lasts for this page only */ }
    document.querySelectorAll('[data-theme-choice]').forEach(function (b) {
      b.classList.toggle('active', b.getAttribute('data-theme-choice') === theme);
    });
    document.dispatchEvent(new CustomEvent('drishti:theme', { detail: theme }));
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-theme-choice]');
    if (b) { apply(b.getAttribute('data-theme-choice')); }
  });
  apply(root.getAttribute('data-theme') || root.getAttribute('data-default-theme') || 'terminal');
})();
