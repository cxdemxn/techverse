// Progressive enhancement: the application and its content never depend on GSAP loading.
let gsap;
let screenMotion;
let initialized = false;
const overlays = new WeakMap();

// Random colors, rather than a fixed rotation. Cream is deliberately in the mix.
function randomCardPair() {
  const bytes = crypto.getRandomValues(new Uint8Array(4));
  const creams = [[236,233,229], [250,240,216], [242,235,218], [255,247,228]];
  const rgb = bytes[0] < 64 ? creams[bytes[0] % creams.length] : [...bytes.slice(1)];
  const linear = rgb.map(c => {
    const value = c / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  const luminance = linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722;
  // Choosing the higher-contrast ink guarantees at least 4.58:1 for every RGB color.
  return { color: `rgb(${rgb.join(', ')})`, ink: luminance > 0.179 ? '#000' : '#fff' };
}

function initCardLens() {
  let activeCard;
  const reset = () => {
    activeCard?.classList.remove('cursor-color');
    activeCard?.querySelector('.cursor-lens')?.remove();
    activeCard = null;
  };
  document.addEventListener('pointermove', event => {
    if (event.pointerType !== 'mouse') return;
    const card = matchMedia('(hover: hover) and (pointer: fine)').matches
      ? event.target.closest('.resource-card') : null;
    if (card !== activeCard) {
      reset();
      if (card) {
        // A fresh pair per entry, held steady while the mouse moves within the card.
        const surface = randomCardPair();
        let lensPair = randomCardPair();
        while (lensPair.color === surface.color) lensPair = randomCardPair();
        card.style.setProperty('--hover-color', surface.color);
        card.style.setProperty('--hover-ink', surface.ink);
        card.style.setProperty('--lens-color', lensPair.color);
        card.style.setProperty('--lens-ink', lensPair.ink);
        // A non-interactive copy gives the cursor lens its own readable random palette.
        const lens = card.querySelector('.card-body').cloneNode(true);
        lens.classList.add('cursor-lens');
        lens.setAttribute('aria-hidden', 'true');
        lens.inert = true;
        lens.querySelectorAll('[id]').forEach(el => el.removeAttribute('id'));
        card.append(lens);
      }
    }
    if (!card) return;
    const bounds = card.getBoundingClientRect();
    card.style.setProperty('--lens-x', `${event.clientX - bounds.left}px`);
    card.style.setProperty('--lens-y', `${event.clientY - bounds.top}px`);
    card.classList.add('cursor-color');
    activeCard = card;
  }, { passive: true });
  document.addEventListener('pointerout', event => {
    if (activeCard && !activeCard.contains(event.relatedTarget)) reset();
  });
  window.addEventListener('blur', reset);
  window.addEventListener('scroll', reset, { passive: true });
  window.addEventListener('hashchange', reset);
}

export function animateOverlay(element) {
  if (!gsap || !element || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  overlays.get(element)?.revert();
  const motion = gsap.matchMedia();
  overlays.set(element, motion);
  motion.add('(prefers-reduced-motion: no-preference)', () => {
    gsap.from(element, {
      y: 8, opacity: 0.65, duration: 0.24, ease: 'power2.out',
      clearProps: 'transform,opacity',
      onComplete: () => { motion.revert(); overlays.delete(element); },
    });
  });
  // Dialogs must keep native focus, Escape and immediate close behavior.
  if (element.matches('dialog')) element.addEventListener('close', () => {
    motion.revert();
    overlays.delete(element);
  }, { once: true });
}

function animateScreen(root) {
  screenMotion?.revert();
  screenMotion = gsap.matchMedia();
  screenMotion.add('(prefers-reduced-motion: no-preference)', context => {
    // Working screens keep their tables and figures still.
    if (document.body.matches('.management,.app-screen')) return;
    const select = selector => [...root.querySelectorAll(selector)];
    const hero = select('.hero-copy, .housing-intro, .library-console');
    if (hero.length) gsap.from(hero, {
      y: 18, opacity: 0.65, duration: 0.7, stagger: 0.08,
      ease: 'power3.out', clearProps: 'transform,opacity',
    });
    const rows = select('.console-resource');
    if (rows.length) gsap.from(rows, {
      x: 12, opacity: 0.65, duration: 0.45, stagger: 0.07,
      ease: 'power2.out', clearProps: 'transform,opacity',
    });
    const picture = root.querySelector('.housing-visual img');
    if (picture) gsap.from(picture, {
      scale: 1.035, duration: 1.1, ease: 'power2.out', clearProps: 'transform',
    });
    if (!('IntersectionObserver' in window)) return;
    // Observe only top-level units, so a card and its children do not move twice.
    const selector = 'main section:not(.hero) h2, main section:not(.hero) p, main article, main figure:not(.housing-visual), .housing-process li';
    const targets = select(selector).filter(el => !el.closest('.hero') &&
      !el.parentElement.closest('article, figure, .housing-process li'));
    context.add('reveal', elements => {
      gsap.from(elements, {
        y: 20, opacity: 0.5, duration: 0.65,
        stagger: { each: 0.065, amount: Math.min(0.195, (elements.length - 1) * 0.065) },
        ease: 'power3.out', clearProps: 'transform,opacity',
      });
    });
    const observer = new IntersectionObserver(entries => {
      const visible = entries.filter(entry => entry.isIntersecting).map(entry => entry.target);
      visible.forEach(el => observer.unobserve(el));
      if (visible.length) context.reveal(visible);
    }, { threshold: 0, rootMargin: '0px 0px -8% 0px' });
    // No hidden CSS state: blocked scripts, keyboard focus and fast scrolling remain usable.
    targets.forEach(el => observer.observe(el));
    return () => observer.disconnect();
  }, root);
}

export async function initMotion() {
  if (initialized) return;
  initialized = true;
  initCardLens();
  try {
    // The upstream distribution is a classic UMD script, not an ES module.
    await new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = new URL('./vendor/gsap.min.js', import.meta.url).href;
      script.onload = resolve;
      script.onerror = () => { script.remove(); reject(new Error('GSAP could not load')); };
      document.head.append(script);
    });
    gsap = window.gsap;
    if (!gsap) return;
    const root = document.querySelector('#app');
    if (!root) return;
    const refresh = () => animateScreen(root);
    // Covers hash routes and same-route rerenders after login or a form submission.
    new MutationObserver(refresh).observe(root, { childList: true });
    const menus = new MutationObserver(records => {
      for (const { target, oldValue } of records) {
        if (target.matches('.desktop-nav,.sidebar') && target.classList.contains('open') &&
            !oldValue?.split(/\s+/).includes('open')) animateOverlay(target);
      }
    });
    menus.observe(root, { subtree: true, attributes: true, attributeFilter: ['class'], attributeOldValue: true });
    refresh();
  } catch (error) {
    console.warn('Motion unavailable; showing the static page.', error);
  }
}
