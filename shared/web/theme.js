/* Runs before styles paint; light mode is the deliberate brand default. */
(() => {
  const key = 'techverse-theme';
  function stored() { try { return localStorage.getItem(key) === 'dark' ? 'dark' : 'light'; } catch { return 'light'; } }
  function apply(theme) {
    document.documentElement.dataset.theme = theme;
    const meta = document.querySelector('meta[name="theme-color"]');
    meta?.setAttribute('content', meta.dataset[theme] || (theme === 'dark' ? '#111111' : '#f7f7f5'));
    const button = document.getElementById('theme-toggle');
    if (button) {
      button.setAttribute('aria-label', `Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`);
      button.setAttribute('aria-pressed', String(theme === 'dark'));
      button.textContent = theme === 'dark' ? 'Light mode' : 'Dark mode';
    }
  }
  apply(stored());
  document.addEventListener('DOMContentLoaded', () => {
    const button = document.createElement('button');
    button.id = 'theme-toggle'; button.type = 'button';
    button.addEventListener('click', () => {
      const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      try { localStorage.setItem(key, next); } catch { /* Theme still works without storage. */ }
      apply(next);
    });
    document.body.append(button); apply(stored());
  });
  window.addEventListener('storage', event => { if (event.key === key) apply(stored()); });
})();
