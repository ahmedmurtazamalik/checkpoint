const steps = [
  {
    title: 'Start with a game you love',
    description: 'Search for a title or select a dot on the map. Each dot is a game.',
    target: '.search-wrap',
  },
  {
    title: 'Move around the map',
    description: 'Drag to pan. Pinch, scroll, or use the + and − buttons to zoom. Open Categories to jump to a genre.',
    target: '.zoom-control',
  },
  {
    title: 'Follow the connections',
    description: 'Select a game and look for Similar games in its details. Open Map neighbors to see which games are closest on the map.',
  },
  {
    title: 'Refine your matches',
    description: 'In Refine map, turn up the traits you care about, like exploration or story. Open the filters to narrow by platform, Steam reception, or release year.',
    target: '#refine-toggle',
  },
  {
    title: 'Choose a map theme',
    description: 'Open Themes to change how the atlas looks. To replay this tour, use the info button at the bottom of the map.',
    target: '#themes-toggle',
  },
];

const storageKey = 'checkpoint-walkthrough-seen';
const dialog = document.getElementById('walkthrough-dialog');
const spotlight = document.getElementById('walkthrough-spotlight');
const stepLabel = document.getElementById('walkthrough-step');
const title = document.getElementById('walkthrough-title');
const description = document.getElementById('walkthrough-description');
const back = document.getElementById('walkthrough-back');
const next = document.getElementById('walkthrough-next');
const about = document.getElementById('sources-dialog');
let stepIndex = 0;
let previousFocus;
let seen = false;
try { seen = localStorage.getItem(storageKey) === '1'; } catch {}

function positionSpotlight() {
  const selector = steps[stepIndex].target;
  const bounds = selector && document.querySelector(selector)?.getBoundingClientRect();
  const visible = Boolean(bounds?.width && bounds.height);
  spotlight.hidden = !visible;
  if (!visible) {
    dialog.dataset.placement = 'center';
    return;
  }
  const padding = 5;
  const left = Math.max(2, bounds.left - padding);
  const top = Math.max(2, bounds.top - padding);
  const right = Math.min(innerWidth - 2, bounds.right + padding);
  const bottom = Math.min(innerHeight - 2, bounds.bottom + padding);
  spotlight.style.left = `${left}px`;
  spotlight.style.top = `${top}px`;
  spotlight.style.width = `${right - left}px`;
  spotlight.style.height = `${bottom - top}px`;
  dialog.dataset.placement = top > innerHeight - bottom ? 'top' : 'bottom';
}

function renderStep() {
  const step = steps[stepIndex];
  stepLabel.textContent = `Quick tour · Step ${stepIndex + 1} of ${steps.length}`;
  title.textContent = step.title;
  description.textContent = step.description;
  back.hidden = stepIndex === 0;
  next.textContent = stepIndex === steps.length - 1 ? 'Find a game' : 'Next';
  positionSpotlight();
  if (dialog.open) title.focus({preventScroll: true});
}

function openTour(focusOnClose = document.activeElement) {
  if (dialog.open) return;
  previousFocus = focusOnClose;
  stepIndex = 0;
  dialog.returnValue = '';
  renderStep();
  dialog.showModal();
  title.focus({preventScroll: true});
  addEventListener('resize', positionSpotlight);
}

function showFirstVisit() {
  if (seen || dialog.open) return;
  if (about.open) {
    about.addEventListener('close', showFirstVisit, {once: true});
    return;
  }
  openTour();
}

document.getElementById('replay-walkthrough').addEventListener('click', () => {
  about.close();
  openTour(document.getElementById('sources-button'));
});
document.getElementById('walkthrough-skip').addEventListener('click', () => dialog.close());
back.addEventListener('click', () => {
  stepIndex -= 1;
  renderStep();
});
next.addEventListener('click', () => {
  if (stepIndex === steps.length - 1) {
    dialog.close('search');
    document.getElementById('search-input').focus({preventScroll: true});
    return;
  }
  stepIndex += 1;
  renderStep();
});
dialog.addEventListener('close', () => {
  seen = true;
  try { localStorage.setItem(storageKey, '1'); } catch {}
  removeEventListener('resize', positionSpotlight);
  if (dialog.returnValue !== 'search') previousFocus?.focus({preventScroll: true});
});

if (!seen) {
  if (document.body.classList.contains('is-loaded')) showFirstVisit();
  else {
    const observer = new MutationObserver(() => {
      if (!document.body.classList.contains('is-loaded')) return;
      observer.disconnect();
      showFirstVisit();
    });
    observer.observe(document.body, {attributeFilter: ['class']});
  }
}
