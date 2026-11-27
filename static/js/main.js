(function () {
  document.documentElement.classList.add('js');
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* hamburger drawer */
  var btn = document.getElementById('menuBtn'), drawer = document.getElementById('drawer'), scrim = document.getElementById('scrim');
  function setMenu(open) {
    if (!btn) return;
    btn.classList.toggle('open', open); drawer.classList.toggle('open', open); scrim.classList.toggle('show', open);
    btn.setAttribute('aria-expanded', open); btn.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
  }
  if (btn) {
    btn.addEventListener('click', function () { setMenu(!drawer.classList.contains('open')); });
    scrim.addEventListener('click', function () { setMenu(false); });
    var dc = document.getElementById('drawerClose'); if (dc) dc.addEventListener('click', function () { setMenu(false); btn.focus(); });
    drawer.querySelectorAll('.dr-nav a').forEach(function (a) { a.addEventListener('click', function () { setMenu(false); }); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setMenu(false); });
  }

  /* toasts auto-dismiss */
  document.querySelectorAll('.toast').forEach(function (t, i) {
    setTimeout(function () { t.classList.add('out'); setTimeout(function () { t.remove(); }, 450); }, 4500 + i * 600);
  });

  /* password show/hide */
  document.querySelectorAll('.pw-toggle').forEach(function (b) {
    b.addEventListener('click', function () {
      var inp = b.parentElement.querySelector('input'), show = inp.type === 'password';
      inp.type = show ? 'text' : 'password'; b.textContent = show ? 'Hide' : 'Show';
    });
  });

  /* confirm destructive actions */
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) { if (!confirm(f.dataset.confirm)) e.preventDefault(); });
  });

  /* typing effect */
  document.querySelectorAll('.typing').forEach(function (el) {
    var words; try { words = JSON.parse(el.dataset.words); } catch (e) { return; }
    var tmp = document.createElement('textarea');
    words = words.map(function (w) { tmp.innerHTML = w; return tmp.value; });
    if (reduce) { el.textContent = words[0]; return; }
    var w = 0, c = 0, del = false;
    (function tick() {
      var word = words[w];
      el.textContent = word.slice(0, c);
      if (!del && c === word.length) { del = true; return setTimeout(tick, 1600); }
      if (del && c === 0) { del = false; w = (w + 1) % words.length; return setTimeout(tick, 350); }
      c += del ? -1 : 1;
      setTimeout(tick, del ? 28 : 70);
    })();
  });

  /* scroll reveal */
  var rev = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window && !reduce) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, { threshold: 0.12 });
    rev.forEach(function (r) { io.observe(r); });
  } else { rev.forEach(function (r) { r.classList.add('in'); }); }

  /* number count-up */
  document.querySelectorAll('[data-count]').forEach(function (el) {
    var target = parseInt(el.dataset.count, 10) || 0;
    if (reduce || target === 0) { el.textContent = target; return; }
    var start = null;
    function step(ts) {
      if (!start) start = ts;
      var p = Math.min((ts - start) / 900, 1);
      el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  });

  /* search + category filter (documents page and admin vault) */
  document.querySelectorAll('[data-filter]').forEach(function (box) {
    var grid = document.getElementById(box.dataset.filter), none = document.getElementById(box.dataset.none);
    var search = box.querySelector('.f-search'), chips = box.querySelector('.chips'), cat = 'all';
    if (!grid) return;
    function apply() {
      var q = search.value.trim().toLowerCase(), shown = 0;
      grid.querySelectorAll('[data-cat]').forEach(function (d) {
        var ok = (cat === 'all' || d.dataset.cat === cat) && d.dataset.text.indexOf(q) !== -1;
        d.classList.toggle('hidden', !ok); if (ok) shown++;
      });
      if (none) none.classList.toggle('hidden', shown > 0);
    }
    search.addEventListener('input', apply);
    chips.addEventListener('click', function (e) {
      var b = e.target.closest('.chip'); if (!b) return;
      chips.querySelectorAll('.chip').forEach(function (c) { c.classList.remove('on'); });
      b.classList.add('on'); cat = b.dataset.cat; apply();
    });
  });

  /* vault upload box: show what was picked, highlight on drag */
  var drop = document.getElementById('drop'), pick = document.getElementById('vaultFiles'), dropText = document.getElementById('dropText');
  if (drop && pick) {
    function label() {
      var n = pick.files.length;
      dropText.textContent = n === 0 ? 'Choose files or drag them here' : n === 1 ? pick.files[0].name : n + ' files selected';
      drop.classList.toggle('has', n > 0);
    }
    pick.addEventListener('change', label);
    ['dragenter', 'dragover'].forEach(function (ev) { drop.addEventListener(ev, function () { drop.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (ev) { drop.addEventListener(ev, function () { drop.classList.remove('over'); }); });
  }

  /* stop double submits (a second click on Upload / Send enquiry) */
  document.querySelectorAll('form').forEach(function (f) {
    var b = f.querySelector('[data-once]'); if (!b) return;
    f.addEventListener('submit', function (e) {
      if (e.defaultPrevented) return;
      setTimeout(function () { b.disabled = true; b.textContent = 'Please wait...'; }, 0);
    });
  });
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('[data-once]').forEach(function (b) { b.disabled = false; });
  });

  /* network canvas: drifting nodes that link up and lean away from the cursor */
  var cv = document.getElementById('net');
  if (cv && !reduce) {
    var ctx = cv.getContext('2d'), W, H, pts = [], mouse = { x: -999, y: -999 };
    function size() {
      var d = window.devicePixelRatio || 1; W = innerWidth; H = innerHeight;
      cv.width = W * d; cv.height = H * d; ctx.setTransform(d, 0, 0, d, 0, 0);
      var n = Math.min(90, Math.floor(W * H / 16000)); pts = [];
      for (var i = 0; i < n; i++) pts.push({ x: Math.random() * W, y: Math.random() * H, vx: (Math.random() - .5) * .35, vy: (Math.random() - .5) * .35 });
    }
    addEventListener('resize', size);
    addEventListener('mousemove', function (e) { mouse.x = e.clientX; mouse.y = e.clientY; });
    size();
    (function draw() {
      ctx.clearRect(0, 0, W, H);
      for (var i = 0; i < pts.length; i++) {
        var p = pts[i], dx = p.x - mouse.x, dy = p.y - mouse.y, md = Math.sqrt(dx * dx + dy * dy);
        if (md < 90 && md > 0) { p.x += dx / md * 1.2; p.y += dy / md * 1.2; }
        p.x += p.vx; p.y += p.vy;
        if (p.x < 0 || p.x > W) p.vx *= -1; if (p.y < 0 || p.y > H) p.vy *= -1;
        ctx.fillStyle = 'rgba(51,84,160,.42)'; ctx.beginPath(); ctx.arc(p.x, p.y, 1.6, 0, 6.283); ctx.fill();
        if (md < 160) { ctx.strokeStyle = 'rgba(15,27,45,' + (0.45 * (1 - md / 160)) + ')'; ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(mouse.x, mouse.y); ctx.stroke(); }
        for (var j = i + 1; j < pts.length; j++) {
          var q = pts[j], ax = p.x - q.x, ay = p.y - q.y, d = ax * ax + ay * ay;
          if (d < 14000) { ctx.strokeStyle = 'rgba(51,84,160,' + (0.2 * (1 - d / 14000)) + ')'; ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y); ctx.stroke(); }
        }
      }
      requestAnimationFrame(draw);
    })();
  }
})();

/* WhatsApp scan popup */
(function () {
  var modal = document.getElementById('waModal');
  if (!modal) return;
  document.body.appendChild(modal); /* escape any clipped / transformed parent */
  var opener = null;
  function open(btn) {
    opener = btn; modal.hidden = false; document.body.classList.add('wa-lock');
    var x = modal.querySelector('.wa-close'); if (x) x.focus();
  }
  function close() {
    modal.hidden = true; document.body.classList.remove('wa-lock');
    if (opener) opener.focus();
  }
  document.querySelectorAll('[data-wa-open]').forEach(function (b) { b.addEventListener('click', function () { open(b); }); });
  modal.addEventListener('click', function (e) { if (e.target === modal || e.target.closest('[data-wa-close]')) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !modal.hidden) close(); });
})();

/* Print a document: open it right away in its own tab (so it is instant and
   never blocked), then send it straight to the printer once it has loaded. */
function printDocument(url) {
  var win = window.open(url, '_blank');
  if (!win) { window.location.href = url; return; }
  win.addEventListener('load', function () {
    win.focus();
    win.print();
  });
}

/* Enquiry details popup: view the full message, and call/email in one tap */
(function () {
  var modal = document.getElementById('enquiryModal');
  if (!modal) return;
  var opener = null;

  function open(btn) {
    opener = btn;
    var name = btn.dataset.name || '';
    document.getElementById('eqName').textContent = name;
    document.getElementById('eqDate').textContent = btn.dataset.date || '';
    document.getElementById('eqAvatar').textContent = name.trim().charAt(0).toUpperCase() || '?';
    document.getElementById('eqMessage').textContent = btn.dataset.message || 'No message.';

    var chips = document.getElementById('eqService');
    chips.innerHTML = '';
    if (btn.dataset.service) {
      var s = document.createElement('span'); s.className = 'eq-chip eq-chip-service'; s.textContent = btn.dataset.service;
      chips.appendChild(s);
    }
    if (btn.dataset.budget) {
      var b = document.createElement('span'); b.className = 'eq-chip eq-chip-budget'; b.textContent = btn.dataset.budget;
      chips.appendChild(b);
    }
    if (!chips.children.length) chips.innerHTML = '<span class="eq-chip eq-chip-service">Not specified</span>';

    var phone = (btn.dataset.phone || '').trim();
    var email = (btn.dataset.email || '').trim();
    var callBtn = document.getElementById('eqCall');
    var mailBtn = document.getElementById('eqMail');
    if (phone) { callBtn.href = 'tel:' + phone.replace(/\s+/g, ''); callBtn.hidden = false; }
    else { callBtn.hidden = true; }
    if (email) { mailBtn.href = 'mailto:' + email; mailBtn.hidden = false; }
    else { mailBtn.hidden = true; }

    modal.hidden = false;
    document.body.classList.add('modal-lock');
    var card = modal.querySelector('.modal-card');
    card.classList.remove('pop'); void card.offsetWidth; card.classList.add('pop');
    var x = modal.querySelector('.modal-close'); if (x) x.focus();
  }
  function close() {
    modal.hidden = true;
    document.body.classList.remove('modal-lock');
    if (opener) opener.focus();
  }
  document.querySelectorAll('.eq-view').forEach(function (b) { b.addEventListener('click', function () { open(b); }); });
  modal.addEventListener('click', function (e) { if (e.target === modal || e.target.closest('[data-eq-close]')) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !modal.hidden) close(); });
})();
