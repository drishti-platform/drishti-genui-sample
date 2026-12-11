// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// The chrome's behaviour on every page (the sign-in page too): the theme menu, after the Drishti console's. A theme is chosen from the
// menu, set as data-theme (and Bootstrap's data-bs-theme) on <html>, and remembered in this browser (the same key the theme bootstrap
// script of the console look reads before first paint). Plain script, no inline code, no eval.
(function () {
  'use strict';
  var root = document.documentElement;
  // the themes are the menu's own entries (rendered from the one list, Elements' drishti-themes.json); a page with no menu takes the server's word
  function known(theme) {
    var choices = document.querySelectorAll('[data-theme-choice]');
    return !!theme && (!choices.length || Array.prototype.some.call(choices, function (b) { return b.getAttribute('data-theme-choice') === theme; }));
  }

  function apply(theme) {
    if (!known(theme)) { return; }
    root.setAttribute('data-theme', theme);
    root.setAttribute('data-bs-theme', getComputedStyle(root).colorScheme === 'light' ? 'light' : 'dark');   // the theme's own colour-scheme (the sheet)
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
