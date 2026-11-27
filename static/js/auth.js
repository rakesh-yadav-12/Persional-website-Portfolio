(function () {
  var box = document.getElementById('authBox');
  if (!box) return;
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var panels = box.querySelectorAll('.panel');
  var titles = { login: 'Sign in', register: 'Create account', forgot: 'Reset password' };
  var paths = { login: '/login', register: '/register', forgot: '/forgot' };

  /* ---- switch panels without reloading ---- */
  function show(mode, push) {
    var target = box.querySelector('[data-panel="' + mode + '"]');
    if (!target) return;
    panels.forEach(function (p) { p.classList.toggle('active', p === target); });
    box.dataset.mode = mode;
    box.classList.toggle('solo', mode === 'forgot' || mode === 'reset');
    box.querySelectorAll('.switch [data-go]').forEach(function (b) { b.classList.toggle('on', b.dataset.go === mode); });
    if (push && paths[mode] && history.replaceState) {
      history.replaceState(null, '', paths[mode]);
      document.title = titles[mode] + ' | ' + (document.title.split('|')[1] || '').trim();
    }
    var first = target.querySelector('input:not([type=hidden]):not([type=checkbox])');
    if (first && !reduce) setTimeout(function () { first.focus({ preventScroll: true }); }, 250);
  }
  document.querySelectorAll('[data-go]').forEach(function (el) {
    el.addEventListener('click', function (e) { e.preventDefault(); show(el.dataset.go, true); });
  });

  /* ---- first-time visitor: welcome screen, then Create account ---- */
  var seen = false;
  try { seen = !!localStorage.getItem('ry_seen'); } catch (e) { seen = true; }
  var hadError = !!document.querySelector('.toast.error'), hadFlash = !!document.querySelector('.toast');
  var welcome = document.getElementById('welcome');
  function markSeen() { try { localStorage.setItem('ry_seen', '1'); } catch (e) {} }
  if (!seen && box.dataset.mode === 'login' && location.pathname === '/login' && !hadFlash && !reduce && welcome) {
    welcome.hidden = false; document.body.classList.add('lock');
    var closed = false;
    var close = function () {
      if (closed) return; closed = true; markSeen();
      welcome.classList.add('out'); document.body.classList.remove('lock');
      setTimeout(function () { welcome.hidden = true; }, 700);
      show('register', true);
    };
    document.getElementById('welcomeGo').addEventListener('click', close);
    setTimeout(close, 6500);
  } else if (!seen && box.dataset.mode === 'register') { markSeen(); }
  document.querySelectorAll('form').forEach(function (f) { f.addEventListener('submit', markSeen); });

  /* ---- rotating highlights ---- */
  var slides = document.querySelectorAll('#carousel .slide'), dots = document.querySelectorAll('#carousel .dots i'), si = 0;
  if (slides.length > 1 && !reduce) setInterval(function () {
    slides[si].classList.remove('on'); dots[si].classList.remove('on');
    si = (si + 1) % slides.length; slides[si].classList.add('on'); dots[si].classList.add('on');
  }, 4200);

  /* ---- caps lock hint ---- */
  document.querySelectorAll('input[type=password]').forEach(function (inp) {
    var hint = inp.closest('form').querySelector('.caps');
    if (!hint) return;
    inp.addEventListener('keyup', function (e) { hint.classList.toggle('hidden', !(e.getModifierState && e.getModifierState('CapsLock'))); });
    inp.addEventListener('blur', function () { hint.classList.add('hidden'); });
  });

  /* ---- password strength meter ---- */
  document.querySelectorAll('[data-strength]').forEach(function (wrap) {
    var form = wrap.closest('form'), pw = form.querySelector('input[name=password]');
    var bar = wrap.querySelector('.meter'), label = wrap.querySelector('.strength-label');
    var names = ['Use 8 or more characters', 'Too weak', 'Fair', 'Good', 'Strong'];
    pw.addEventListener('input', function () {
      var v = pw.value, r = {
        len: v.length >= 8, case: /[a-z]/.test(v) && /[A-Z]/.test(v), num: /\d/.test(v), sym: /[^A-Za-z0-9]/.test(v)
      }, score = 0;
      Object.keys(r).forEach(function (k) {
        wrap.querySelector('[data-rule=' + k + ']').classList.toggle('ok', r[k]); if (r[k]) score++;
      });
      if (!r.len) score = Math.min(score, 1);
      if (v.length === 0) score = 0;
      if (score === 4 && v.length < 12) score = 3;
      bar.className = 'meter s' + score; label.textContent = names[score];
      var c = form.querySelector('[data-match]'); if (c && c.value) check(c);
    });
  });

  /* ---- inline validation ---- */
  var EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
  function setState(field, msg) {
    if (!field) return;
    field.classList.toggle('bad', !!msg); field.classList.toggle('ok', !msg && field.querySelector('input').value !== '');
    var m = field.querySelector('.msg'); if (m) m.textContent = msg || '';
  }
  function check(inp) {
    var field = inp.closest('.field'), v = inp.value.trim(), msg = '';
    if (inp.required && !v) msg = 'This field is required.';
    else if (inp.type === 'email' && v && !EMAIL.test(v)) msg = 'Enter a valid email address.';
    else if (inp.minLength > 0 && v && v.length < inp.minLength) msg = 'Use at least ' + inp.minLength + ' characters.';
    else if (inp.type === 'password' && inp.name === 'password' && inp.value && inp.value.length < 8 && inp.autocomplete === 'new-password') msg = 'Use at least 8 characters.';
    else if (inp.dataset.match && inp.value !== document.getElementById(inp.dataset.match).value) msg = 'Passwords do not match.';
    setState(field, msg); return !msg;
  }
  box.querySelectorAll('.field input').forEach(function (inp) {
    inp.addEventListener('blur', function () { if (inp.value || inp.dataset.touched) check(inp); inp.dataset.touched = 1; });
    inp.addEventListener('input', function () { if (inp.closest('.field').classList.contains('bad') || inp.dataset.match) check(inp); });
  });

  /* ---- submit: validate, shake on error, show spinner ---- */
  box.querySelectorAll('form').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      var ok = true;
      form.querySelectorAll('.field input[required]').forEach(function (inp) { if (!check(inp)) ok = false; });
      var terms = form.querySelector('input[name=terms]'), tm = form.querySelector('.terms-msg');
      if (terms) { var t = terms.checked; tm.textContent = t ? '' : 'Please accept the Terms and Privacy Policy.'; if (!t) ok = false; }
      if (!ok) {
        e.preventDefault(); box.classList.remove('shake'); void box.offsetWidth; box.classList.add('shake');
        var bad = form.querySelector('.field.bad input'); if (bad) bad.focus(); return;
      }
      var btn = form.querySelector('.go'); if (btn) { btn.classList.add('loading'); setTimeout(function () { btn.disabled = true; }, 0); }
    });
  });
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('.go').forEach(function (b) { b.disabled = false; b.classList.remove('loading'); });
  });
})();

