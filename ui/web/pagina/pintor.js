// Pinta num <canvas> as listas de formas que o programa devolve
// (ui/web/pintor.py e ui/web/ponte.py).
'use strict';
const FONTES = {
  '': ['', '"Helvetica Neue",Helvetica,Arial,sans-serif'], b: ['bold ', '"Helvetica Neue",Helvetica,Arial,sans-serif'],
  m: ['', 'Menlo,"Courier New",monospace'],
  N: ['', 'Helvetica,Arial,sans-serif'], B: ['bold ', 'Helvetica,Arial,sans-serif'], I: ['italic ', 'Helvetica,Arial,sans-serif'],
  T: ['bold ', '"Times New Roman",Times,serif'], M: ['', '"Courier New",Courier,monospace'],
  K: ['bold ', '"Courier New",Courier,monospace'], S: ['', 'Helvetica,Arial,sans-serif'],
};
const fonte = (letra, px) => FONTES[letra][0] + px + 'px ' + FONTES[letra][1];

function misturar(cor, outra, parte) {
  const c = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const a = c(cor), b = c(outra);
  return `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * parte))})`;
}

function caminho(g, p) {
  g.beginPath();
  g.moveTo(p[0], p[1]);
  for (let i = 2; i < p.length; i += 2) g.lineTo(p[i], p[i + 1]);
}

// Ajusta o canvas à tela de alta densidade e devolve o contexto já em pixels da página.
function preparar(tela, w, h) {
  const d = Math.min(window.devicePixelRatio || 1, 3);
  if (tela.width !== Math.round(w * d) || tela.height !== Math.round(h * d)) {
    tela.width = Math.round(w * d);
    tela.height = Math.round(h * d);
  }
  const g = tela.getContext('2d');
  g.setTransform(d, 0, 0, d, 0, 0);
  g.clearRect(0, 0, w, h);
  g.lineJoin = 'round';
  return g;
}

const PINTA = {
  p(g, [, p, cor, contorno, larg, alfa]) {
    caminho(g, p);
    g.closePath();
    g.setLineDash([]);
    if (cor) { g.globalAlpha = alfa; g.fillStyle = cor; g.fill(); g.globalAlpha = 1; }
    // Faces vizinhas da mesma cor: o traço fecha a fresta da suavização.
    if (contorno && (contorno !== cor || alfa === 1)) { g.strokeStyle = contorno; g.lineWidth = contorno === cor ? 0.7 : larg; g.stroke(); }
  },
  l(g, [, p, cor, larg, traco, seta]) {
    let q = p;
    if (seta) q = pontas(g, p, cor, seta);
    caminho(g, q);
    g.setLineDash(traco);
    g.lineCap = 'butt';
    g.strokeStyle = cor;
    g.lineWidth = larg;
    g.stroke();
  },
  o(g, [, x, y, rx, ry, cor, contorno, larg]) {
    g.beginPath();
    g.ellipse(x, y, rx, ry, 0, 0, 7);
    g.setLineDash([]);
    if (cor) { g.fillStyle = cor; g.fill(); }
    if (contorno) { g.strokeStyle = contorno; g.lineWidth = larg; g.stroke(); }
  },
  // Barra de aço: faixas de sombra e brilho, puxadas para o lado da luz.
  b(g, [, p, w, cor], ini) {
    const n = p.length;
    let dx = p[n - 2] - p[0], dy = p[n - 1] - p[1];
    const m = Math.hypot(dx, dy) || 1;
    let nx = -dy / m, ny = dx / m;
    if (nx * ini.luz[0] + ny * ini.luz[1] < 0) { nx = -nx; ny = -ny; }
    g.setLineDash([]);
    g.lineCap = 'butt';
    for (const [parte, puxa, outra, tom] of ini.faixas_barra) {
      const k = w * puxa;
      caminho(g, k ? p.map((v, i) => v + k * (i % 2 ? ny : nx)) : p);
      g.strokeStyle = misturar(cor, outra, tom);
      g.lineWidth = parte === null ? w + 1.3 : Math.max(w * parte, 0.7);
      g.stroke();
    }
  },
  t(g, [, x, y, partes, px, estilo, cor, ax, giro]) {
    const larg = partes.map(([texto, nivel]) => { g.font = fonte(estilo, nivel ? px * 0.74 : px); return g.measureText(texto).width; });
    const total = larg.reduce((a, b) => a + b, 0);
    g.save();
    g.translate(x, y);
    if (giro) g.rotate(-giro * Math.PI / 180);
    g.fillStyle = cor;
    g.textBaseline = 'middle';
    g.textAlign = 'left';
    let dx = -ax * total;
    partes.forEach(([texto, nivel], i) => {
      g.font = fonte(estilo, nivel ? px * 0.74 : px);
      g.fillText(texto, dx, nivel < 0 ? px * 0.24 : nivel > 0 ? -px * 0.32 : 0);
      dx += larg[i];
    });
    g.restore();
  },
};

function pontas(g, p, cor, [onde, a, b, asa]) {
  const q = p.slice(), n = q.length;
  const ponta = (x0, y0, x1, y1) => {
    const m = Math.hypot(x1 - x0, y1 - y0) || 1, ux = (x1 - x0) / m, uy = (y1 - y0) / m;
    caminho(g, [x1, y1, x1 - ux * b - uy * asa, y1 - uy * b + ux * asa, x1 - ux * a, y1 - uy * a, x1 - ux * b + uy * asa, y1 - uy * b - ux * asa]);
    g.fillStyle = cor;
    g.fill();
    return [x1 - ux * a * 0.8, y1 - uy * a * 0.8];
  };
  if (onde === 'last' || onde === 'both') [q[n - 2], q[n - 1]] = ponta(p[n - 4], p[n - 3], p[n - 2], p[n - 1]);
  if (onde === 'first' || onde === 'both') [q[0], q[1]] = ponta(p[2], p[3], p[0], p[1]);
  return q;
}

function pintar(tela, w, h, formas, ini) {
  const g = preparar(tela, w, h);
  for (const f of formas) PINTA[f[0]](g, f, ini);
}

// Uma folha do memorial: medidas em milímetros, texto em pontos.
function pintarFolha(tela, w, [largura, altura], itens, imagens) {
  const e = w / largura, g = preparar(tela, w, altura * e);
  g.scale(e, e);
  const area = (cor, contorno, esp) => {
    g.setLineDash([]);
    if (cor) { g.fillStyle = cor; g.fill(); }
    if (contorno) { g.strokeStyle = contorno; g.lineWidth = Math.max(esp, 0.8 / e); g.stroke(); }
  };
  for (const f of itens) {
    if (f[0] === 't') {
      const [, x, y, cor, giro, trechos] = f;
      g.save();
      g.translate(x, y);
      if (giro) g.rotate(-giro * Math.PI / 180);
      g.fillStyle = cor;
      g.textBaseline = 'alphabetic';
      for (const [texto, letra, dx, dy, pt] of trechos) {
        g.font = fonte(letra, pt * 25.4 / 72);
        g.fillText(texto, dx, -dy);
      }
      g.restore();
    } else if (f[0] === 'l') {
      caminho(g, f[1]);
      g.setLineDash(f[4]);
      g.strokeStyle = f[2];
      g.lineWidth = Math.max(f[3], 0.8 / e);
      g.stroke();
    } else if (f[0] === 'p') {
      caminho(g, f[1]);
      g.closePath();
      area(f[2], f[3], f[4]);
    } else if (f[0] === 'o') {
      g.beginPath();
      g.arc(f[1], f[2], f[3], 0, 7);
      area(f[4], f[5], f[6]);
    } else g.drawImage(imagens[f[1]], f[2], f[3], f[4], f[5]);
  }
}
