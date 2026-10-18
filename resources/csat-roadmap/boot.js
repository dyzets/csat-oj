import { mountSelfStudyRoadmap } from './runtime.js';

const root = document.querySelector('[data-csat-roadmap]');
let dispose;

function mount() {
  if (root && !dispose) dispose = mountSelfStudyRoadmap(root);
}

mount();
// Restore a fresh set of observers/listeners when the browser restores this page.
window.addEventListener('pageshow', mount);
window.addEventListener('pagehide', () => {
  dispose?.();
  dispose = undefined;
});
