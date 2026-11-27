/* Cursor + hover effects. Mouse devices only; skipped for touch and "reduce motion". */
(function () {
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var mouseOnly = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  if (reduce) return;

  /* click feedback on buttons: ripple + pop (mouse, touch and pen) */
  var CLICKABLE = '.btn,.chip,.burger,.tabs a,.drawer nav a,.pw-toggle,.soc';
  var COLORS = ['#F97316', '#14935B', '#0EA5E9', '#3354A0'];
  document.addEventListener('pointerdown', function (e) {
    var t = e.target.closest ? e.target.closest(CLICKABLE) : null;
    if (!t || t.disabled) return;
    var r = t.getBoundingClientRect(), size = Math.max(r.width, r.height) * 2;
    var rip = document.createElement('span');
    rip.className = 'ripple';
    rip.style.cssText = 'width:' + size + 'px;height:' + size + 'px;left:' + (e.clientX - r.left - size / 2) + 'px;top:' + (e.clientY - r.top - size / 2) + 'px';
    t.appendChild(rip);
    setTimeout(function () { rip.remove(); }, 700);
    t.classList.remove('pop'); void t.offsetWidth; t.classList.add('pop');
    setTimeout(function () { t.classList.remove('pop'); }, 450);
    /* small burst of coloured dots where you clicked */
    for (var i = 0; i < 8; i++) {
      var d = document.createElement('i'), a = (Math.PI * 2 * i) / 8 + Math.random() * 0.5, dist = 28 + Math.random() * 22;
      d.className = 'burst';
      d.style.cssText = 'left:' + e.clientX + 'px;top:' + e.clientY + 'px;background:' + COLORS[i % COLORS.length] + ';--dx:' + (Math.cos(a) * dist).toFixed(1) + 'px;--dy:' + (Math.sin(a) * dist).toFixed(1) + 'px';
      document.body.appendChild(d);
      setTimeout((function (n) { return function () { n.remove(); }; })(d), 650);
    }
  });

  if (!mouseOnly) return;

  /* cards: spotlight follows the pointer, linked cards tilt slightly in 3D */
  var TILT = 'a.card,.grid3 .card,.doc,.proj,a.stat';
  document.querySelectorAll('.card').forEach(function (c) {
    var tilt = c.matches(TILT);
    c.addEventListener('mousemove', function (e) {
      var r = c.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      c.style.setProperty('--mx', x + 'px'); c.style.setProperty('--my', y + 'px');
      if (tilt) {
        var rotY = (x / r.width - 0.5) * 8, rotX = -(y / r.height - 0.5) * 8;
        c.style.transform = 'perspective(900px) rotateX(' + rotX.toFixed(2) + 'deg) rotateY(' + rotY.toFixed(2) + 'deg) translateY(-4px)';
      }
    });
    c.addEventListener('mouseleave', function () { if (tilt) c.style.transform = ''; });
  });

  /* main call-to-action buttons lean toward the cursor */
  document.querySelectorAll('.hero .btn, .row .btn').forEach(function (b) {
    b.addEventListener('mousemove', function (e) {
      var r = b.getBoundingClientRect();
      var x = (e.clientX - r.left - r.width / 2) * 0.18, y = (e.clientY - r.top - r.height / 2) * 0.25;
      b.style.transform = 'translate(' + x.toFixed(1) + 'px,' + (y - 2).toFixed(1) + 'px)';
    });
    b.addEventListener('mouseleave', function () { b.style.transform = ''; });
  });
})();
