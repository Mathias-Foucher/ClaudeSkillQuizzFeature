/* Labo de l'exemple Triangulator : copie fidele du code Python, verifiee contre le vrai code (voir README). */
/* ============================================================
   FORMAT BINAIRE (meme logique que struct)
   ============================================================ */
function u32(n) {
  const v = new DataView(new ArrayBuffer(4)); v.setUint32(0, n, true);
  return Array.from(new Uint8Array(v.buffer));
}
function f32(x) {
  const v = new DataView(new ArrayBuffer(4)); v.setFloat32(0, x, true);
  return Array.from(new Uint8Array(v.buffer));
}
function hex(b) { return b.toString(16).padStart(2, '0'); }
function byteChips(bytes, cls) {
  return '<div class="bytes">' + bytes.map(function (b) { return '<span class="byte ' + cls + '">' + hex(b) + '</span>'; }).join('') + '</div>';
}
function bytesRow(what, bytes, cls) {
  return '<div class="line"><div class="what">' + what + '</div>' + byteChips(bytes, cls) + '</div>';
}

/* ============================================================
   ALGORITHME (copie fidele de triangulation_algorithm.py)
   ============================================================ */
function triangulate(pts) {
  const seen = new Set(), idx = [], dups = [];
  pts.forEach(function (p, i) {
    const k = p.x + ',' + p.y;
    if (seen.has(k)) dups.push(i); else { seen.add(k); idx.push(i); }
  });
  idx.sort(function (i, j) { return (pts[i].x - pts[j].x) || (pts[i].y - pts[j].y); });
  function cross(a, b, c) {
    return (pts[b].x - pts[a].x) * (pts[c].y - pts[a].y) - (pts[b].y - pts[a].y) * (pts[c].x - pts[a].x);
  }
  const tri = [], bas = [], haut = [], steps = [];
  idx.forEach(function (p) {
    const added = [];
    while (bas.length >= 2 && cross(bas[bas.length - 2], bas[bas.length - 1], p) < 0) {
      const t = [bas[bas.length - 2], bas[bas.length - 1], p];
      tri.push(t); added.push({ t: t, side: 'bas' }); bas.pop();
    }
    bas.push(p);
    while (haut.length >= 2 && cross(haut[haut.length - 2], haut[haut.length - 1], p) > 0) {
      const t = [haut[haut.length - 2], haut[haut.length - 1], p];
      tri.push(t); added.push({ t: t, side: 'haut' }); haut.pop();
    }
    haut.push(p);
    steps.push({ p: p, added: added, bas: bas.slice(), haut: haut.slice() });
  });
  return { triangles: tri, steps: steps, order: idx, dups: dups };
}
function areaSum(pts, tris) {
  let s = 0;
  tris.forEach(function (t) {
    const a = pts[t[0]], b = pts[t[1]], c = pts[t[2]];
    s += Math.abs((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y)) / 2;
  });
  return s;
}

/* ============================================================
   LA FICHE : les octets d'exemple
   ============================================================ */
function ficheBytes() {
  $('fiche-pointset').innerHTML =
    bytesRow('nombre de points : <span class="mono">2</span>', u32(2), 'f-count') +
    bytesRow('point 0, x = <span class="mono">1.5</span>', f32(1.5), 'f-x') +
    bytesRow('point 0, y = <span class="mono">2</span>', f32(2), 'f-y') +
    bytesRow('point 1, x = <span class="mono">0</span>', f32(0), 'f-x') +
    bytesRow('point 1, y = <span class="mono">1</span>', f32(1), 'f-y');
  $('fiche-triangles').innerHTML =
    bytesRow('nombre de points : <span class="mono">3</span>', u32(3), 'f-count') +
    '<div class="line"><div class="what">3 points : (0,0) (1,0) (0,1)</div><div class="muted small">3 × 8 octets, comme dans un PointSet</div></div>' +
    bytesRow('nombre de triangles : <span class="mono">1</span>', u32(1), 'f-count') +
    bytesRow('triangle : indices <span class="mono">0, 1, 2</span>', u32(0).concat(u32(1), u32(2)), 'f-idx');
}
ficheBytes();

/* ============================================================
   LABO 1 : triangulation pas a pas
   ============================================================ */
const lab = { pts: [], res: null, step: 0 };
const SX = 20, SY = 295, UNIT = 40, MAXX = 10, MAXY = 7;
function px(x) { return SX + x * UNIT; }
function py(y) { return SY - y * UNIT; }
function num(n) { return String(Math.round(n * 100) / 100); }

function labRecompute(goToEnd) {
  lab.res = triangulate(lab.pts);
  lab.step = goToEnd ? lab.res.steps.length : Math.min(lab.step, lab.res.steps.length);
  labDraw();
}
function labDraw() {
  const r = lab.res, s = lab.step, svg = $('lab-svg');
  const processed = r.order.slice(0, s);
  let h = '';
  for (let x = 0; x <= MAXX; x++) h += '<line class="gridline" x1="' + px(x) + '" y1="' + py(0) + '" x2="' + px(x) + '" y2="' + py(MAXY) + '"/>';
  for (let y = 0; y <= MAXY; y++) h += '<line class="gridline" x1="' + px(0) + '" y1="' + py(y) + '" x2="' + px(MAXX) + '" y2="' + py(y) + '"/>';
  h += '<line class="axis" x1="' + px(0) + '" y1="' + py(0) + '" x2="' + px(MAXX) + '" y2="' + py(0) + '"/>';
  h += '<line class="axis" x1="' + px(0) + '" y1="' + py(0) + '" x2="' + px(0) + '" y2="' + py(MAXY) + '"/>';
  // triangles deja crees
  for (let i = 0; i < s; i++) {
    r.steps[i].added.forEach(function (a) {
      const pp = a.t.map(function (k) { return px(lab.pts[k].x) + ',' + py(lab.pts[k].y); }).join(' ');
      h += '<polygon class="tri ' + a.side + '" points="' + pp + '"/>';
    });
  }
  // piles
  if (s > 0) {
    const st = r.steps[s - 1];
    const chain = function (arr) { return arr.map(function (k) { return px(lab.pts[k].x) + ',' + py(lab.pts[k].y); }).join(' '); };
    if (st.bas.length > 1) h += '<polyline class="chain-bas" points="' + chain(st.bas) + '"/>';
    if (st.haut.length > 1) h += '<polyline class="chain-haut" points="' + chain(st.haut) + '"/>';
  }
  // points
  lab.pts.forEach(function (p, i) {
    const isDup = r.dups.indexOf(i) >= 0;
    const done = processed.indexOf(i) >= 0;
    if (isDup) {
      h += '<circle class="pt dup" cx="' + px(p.x) + '" cy="' + py(p.y) + '" r="8"/>';
    } else {
      h += '<circle class="pt' + (done ? '' : ' todo') + '" cx="' + px(p.x) + '" cy="' + py(p.y) + '" r="4.5"/>';
    }
    h += '<text x="' + (px(p.x) + 8) + '" y="' + (py(p.y) - 7) + '">' + i + '</text>';
  });
  if (s > 0) {
    const cur = lab.pts[r.steps[s - 1].p];
    h += '<circle class="ring" cx="' + px(cur.x) + '" cy="' + py(cur.y) + '" r="10"/>';
  }
  svg.innerHTML = h;

  // texte d'explication
  let t = '';
  const n = r.steps.length;
  if (lab.pts.length === 0) {
    t = 'Aucun point pour l\'instant. Clique dans la zone pour en ajouter, ou choisis un exemple.';
  } else if (s === 0) {
    t = '<b>Début.</b> Les points sont triés de gauche à droite (puis de bas en haut). Ordre de passage : <span class="mono">' +
      (r.order.length ? r.order.join(', ') : 'aucun') + '</span>.' +
      (r.dups.length ? ' Doublon(s) ignoré(s) : n° <span class="mono">' + r.dups.join(', ') + '</span>.' : '') +
      (n === 0 ? '' : ' Clique sur « Suivant » pour ajouter le premier point.');
  } else {
    const st = r.steps[s - 1], p = lab.pts[st.p];
    const nb = st.added.filter(function (a) { return a.side === 'bas'; }).length;
    const nh = st.added.length - nb;
    t = '<b>Étape ' + s + ' sur ' + n + '.</b> On ajoute le point n° <span class="mono">' + st.p + '</span> (' + num(p.x) + ', ' + num(p.y) + '). ';
    if (st.added.length === 0) {
      t += 'Il ne voit aucune arête (il n\'y a pas encore assez de points, ou ils sont alignés avec lui) : il est simplement ajouté aux deux piles.';
    } else {
      t += 'Il voit ' + nb + ' arête(s) de la pile du bas et ' + nh + ' arête(s) de la pile du haut, donc ' + st.added.length + ' triangle(s) : ' +
        st.added.map(function (a) { return '<span class="mono">(' + a.t.join(', ') + ')</span>'; }).join(' ') + '.';
    }
    t += '<br><span class="muted">bas = [' + st.bas.join(', ') + ']  haut = [' + st.haut.join(', ') + ']</span>';
  }
  $('lab-explain').innerHTML = t;
  $('lab-pos').textContent = lab.pts.length ? 'étape ' + s + ' / ' + n : '';
  $('lab-prev').disabled = s <= 0;
  $('lab-next').disabled = s >= n;
  $('lab-end').disabled = s >= n;

  // resultat final
  let res = '';
  if (lab.pts.length && s === n) {
    const total = areaSum(lab.pts, r.triangles);
    res = '<p><b>' + r.triangles.length + ' triangle(s)</b>, aire totale <span class="mono">' + num(total) + '</span>.' +
      (r.triangles.length ? ' Indices : ' + r.triangles.map(function (x) { return '<span class="mono">(' + x.join(', ') + ')</span>'; }).join(' ') : ' Rien à trianguler : moins de 3 points distincts, ou tous alignés. C\'est le cas « liste vide » testé dans le projet.') + '</p>';
  }
  $('lab-result').innerHTML = res;
}
$('lab-svg').addEventListener('click', function (e) {
  const svg = $('lab-svg'), rect = svg.getBoundingClientRect();
  const vx = (e.clientX - rect.left) * (440 / rect.width);
  const vy = (e.clientY - rect.top) * (330 / rect.height);
  let x = Math.round(((vx - SX) / UNIT) * 2) / 2;
  let y = Math.round(((SY - vy) / UNIT) * 2) / 2;
  x = Math.max(0, Math.min(MAXX, x)); y = Math.max(0, Math.min(MAXY, y));
  if (lab.pts.length >= 40) return;
  lab.pts.push({ x: x, y: y });
  labRecompute(true);
});
$('lab-prev').addEventListener('click', function () { if (lab.step > 0) { lab.step--; labDraw(); } });
$('lab-next').addEventListener('click', function () { if (lab.step < lab.res.steps.length) { lab.step++; labDraw(); } });
$('lab-end').addEventListener('click', function () { lab.step = lab.res.steps.length; labDraw(); });
$('lab-clear').addEventListener('click', function () { lab.pts = []; $('lab-example').value = ''; labRecompute(true); });
$('lab-example').addEventListener('change', function () {
  const v = this.value; if (!v) return;
  const ex = {
    carre: [[1, 1], [7, 1], [7, 5], [1, 5]],
    centre: [[1, 1], [7, 1], [7, 5], [1, 5], [4, 3]],
    grille: [[2, 1], [2, 3], [2, 5], [4, 1], [4, 3], [4, 5], [6, 1], [6, 3], [6, 5]],
    alignes: [[1, 2], [3, 2], [5, 2], [3, 5]],
    doublon: [[1, 1], [7, 1], [7, 5], [1, 5], [7, 1]]
  };
  if (v === 'random') {
    lab.pts = [];
    for (let i = 0; i < 12; i++) lab.pts.push({ x: Math.round(Math.random() * 20) / 2, y: Math.round(Math.random() * 14) / 2 });
  } else {
    lab.pts = ex[v].map(function (q) { return { x: q[0], y: q[1] }; });
  }
  lab.step = 0;
  labRecompute(false);
});

/* ============================================================
   LABO 2 : des points aux octets
   ============================================================ */
function parsePoints(text) {
  const out = [], bad = [];
  text.split('\n').forEach(function (line, i) {
    const l = line.trim(); if (!l) return;
    const parts = l.replace(/;/g, ' ').replace(/,/g, '.').split(/\s+/);
    const x = Number(parts[0]), y = Number(parts[1]);
    if (parts.length !== 2 || !isFinite(x) || !isFinite(y)) bad.push(i + 1);
    else out.push({ x: x, y: y });
  });
  return { pts: out, bad: bad };
}
function pointBytes(pts) {
  let h = bytesRow('nombre de points : <span class="mono">' + pts.length + '</span><br><span class="muted">struct.pack("&lt;I", ' + pts.length + ')</span>', u32(pts.length), 'f-count');
  pts.forEach(function (p, i) {
    const fx = Math.fround(p.x), fy = Math.fround(p.y);
    const note = function (v, f) { return v !== f ? '<br><span class="muted">stocké comme ' + f + '</span>' : ''; };
    h += bytesRow('point ' + i + ' : x = <span class="mono">' + p.x + '</span>' + note(p.x, fx), f32(p.x), 'f-x');
    h += bytesRow('point ' + i + ' : y = <span class="mono">' + p.y + '</span>' + note(p.y, fy), f32(p.y), 'f-y');
  });
  return h;
}
function bytesGo() {
  const r = parsePoints($('bytes-in').value);
  let h = '';
  if (r.bad.length) h += '<p style="color:var(--bad)">Ligne(s) ignorée(s) : ' + r.bad.join(', ') + '. Écris deux nombres par ligne, par exemple <span class="mono">1.5 2</span>.</p>';
  if (r.pts.length > 20) { r.pts = r.pts.slice(0, 20); h += '<p class="muted small">Seuls les 20 premiers points sont affichés.</p>'; }
  const pts = r.pts;
  const size = 4 + 8 * pts.length;
  h += '<h3>PointSet : ' + size + ' octets <span class="muted small">(4 + 8 × ' + pts.length + ')</span></h3>' + pointBytes(pts);
  const res = triangulate(pts);
  const tsize = size + 4 + 12 * res.triangles.length;
  h += '<h3 style="margin-top:18px">Triangles renvoyés par le Triangulator : ' + tsize + ' octets <span class="muted small">(' + size + ' + 4 + 12 × ' + res.triangles.length + ')</span></h3>';
  h += '<p class="muted small">D\'abord les mêmes points que ci-dessus, puis :</p>';
  h += bytesRow('nombre de triangles : <span class="mono">' + res.triangles.length + '</span><br><span class="muted">struct.pack("&lt;I", ' + res.triangles.length + ')</span>', u32(res.triangles.length), 'f-count');
  res.triangles.forEach(function (t) {
    h += bytesRow('triangle <span class="mono">(' + t.join(', ') + ')</span><br><span class="muted">struct.pack("&lt;III", ' + t.join(', ') + ')</span>', u32(t[0]).concat(u32(t[1]), u32(t[2])), 'f-idx');
  });
  if (!res.triangles.length) h += '<p class="muted small">Aucun triangle : la réponse reste valide, elle se termine par un compteur à 0.</p>';
  $('bytes-out').innerHTML = h;
}
$('bytes-go').addEventListener('click', bytesGo);
$('bytes-from-lab').addEventListener('click', function () {
  $('bytes-in').value = lab.pts.map(function (p) { return p.x + ' ' + p.y; }).join('\n');
  bytesGo();
});
$('bytes-tenth').addEventListener('click', function () {
  $('bytes-in').value = '0.1 0.5\n1.5 2';
  bytesGo();
});


/* demarrage du labo */
lab.pts = [[1, 1], [7, 1], [7, 5], [1, 5], [4, 3]].map(function (q) { return { x: q[0], y: q[1] }; });
labRecompute(false);
bytesGo();
