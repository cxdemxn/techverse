# GSAP browser distribution

`gsap.min.js` is copied unchanged from `node_modules/gsap/dist/gsap.min.js`
(GSAP 3.15.0). Its upstream copyright and licence notice are preserved in the file.
The Python server serves `shared/web/` but deliberately does not expose `node_modules/`.

After updating the npm dependency, refresh this browser copy from the project root:

```sh
cp node_modules/gsap/dist/gsap.min.js shared/web/vendor/gsap.min.js
```

`../motion.js` loads this file as an optional enhancement. Failure leaves the page
usable. Motion respects the operating system's reduced-motion preference, including
changes made while the page is open. Page contexts and reveal observers are cleaned
up on rerender; management and tenant records stay still.
