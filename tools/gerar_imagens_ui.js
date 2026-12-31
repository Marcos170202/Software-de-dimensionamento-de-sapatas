// Gera ui/completo/imagens_dados.py: emblema da Veiga e ícones da interface.
// As imagens vão embutidas em base64 para que o executável não dependa de
// arquivos soltos. Só é preciso rodar ao mudar um desenho:
//   node tools/gerar_imagens_ui.js     (exige playwright e internet: fonte Cinzel)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const raiz = path.resolve(__dirname, '..');
const brasao = 'data:image/png;base64,' +
  fs.readFileSync(path.join(raiz, 'ui/completo/arte/brasao.png')).toString('base64');

const PETROLEO = '#27525A', ESCURO = '#1B3C42', OURO = '#CBA65C', CREME = '#E9E2D3';
// Desenhos em 24 x 24; "c" é a cor do traço, "o" a do detalhe.
const D = {
  abrir: '<path d="M3 19V5h6l2 2.5h9V10"/><path d="M3 19l3-9h16l-3 9z"/>',
  salvar: '<path d="M4 4h13l3 3v13H4z"/><path d="M8 4v5h8V4"/><path stroke="o" d="M7.5 20v-6.5h9V20"/>',
  exemplo: '<path d="M12 6.5C10 5 7 4.500 3.500 4.500V18c3.500 0 6.500.5 8.500 2 2-1.500 5-2 8.500-2V4.500C17 4.500 14 5 12 6.500z"/><path stroke="o" d="M12 6.500V20"/>',
  calcular: '<path d="M7 4.500v15l12.500-7.500z" fill="c"/>',
  modelo3d: '<path d="M12 3l8 4.500v9L12 21l-8-4.500v-9z"/><path stroke="o" d="M4 7.500l8 4.500 8-4.500M12 12v9"/>',
  pdf: '<path d="M6 3h8.500L19 7.500V21H6z"/><path d="M14 3v5h5"/><path stroke="o" d="M9 12.500h7M9 16h7"/>',
  word: '<path d="M6 3h8.500L19 7.500V21H6z"/><path d="M14 3v5h5"/><path stroke="o" d="M8.700 12l1.700 5.500 2.100-5 2.100 5 1.700-5.500"/>',
  excel: '<path d="M4 4h16v16H4z"/><path stroke="o" d="M4 9.500h16M4 14.500h16M10 4v16"/>',
  geometria: '<path d="M4 8h16v12H4z"/><path d="M10 12h4v4h-4z"/><path stroke="o" d="M4 4.500h16M4 3v3M20 3v3"/>',
  cargas: '<path stroke="o" d="M12 2.500v9M9 8.500l3 3 3-3"/><path d="M10 14h4l6 3.500V20H4v-2.500z"/>',
  solo: '<path d="M12 4l9 4.500-9 4.500-9-4.500z"/><path stroke="o" d="M3 12.500L12 17l9-4.500"/><path d="M3 16.500L12 21l9-4.500"/>',
  armaduras: '<path d="M4 4h16v16H4z"/><path stroke="o" d="M8.500 4v16M12 4v16M15.500 4v16M4 8.500h16M4 12h16M4 15.500h16"/>',
  memorial: '<path d="M6 3h8.500L19 7.500V21H6z"/><path d="M14 3v5h5"/><path stroke="o" d="M9 12h7M9 15h7M9 18h4"/>',
  criterios: '<path d="M5 11h14v9.500H5z"/><path stroke="o" d="M8 11V8a4 4 0 0 1 8 0v3M12 14.500v2.500"/>',
  pilarete: '<path d="M8.500 3h7v12h-7z"/><path d="M3 15h18v5.500H3z"/><path stroke="o" d="M8.500 6h7M8.500 9h7M8.500 12h7"/>',
  melhoramento: '<path d="M9.5 3h5v4.500H19v4H5v-4h4.500z"/><path stroke="o" d="M4.500 14.500h15M3.500 17.500h17M2.500 20.500h19"/>',
  geotecnia: '<path d="M3 9h18M3 14.500h18M3 20h18"/><path d="M8 9V6h2.500V3h3v3H16v3"/><path stroke="o" d="M7 9c0 5 2 8 5 8s5-3 5-8"/>',
  resultados: '<path d="M4 20V4M4 20h16"/><path stroke="o" d="M8 20v-6M12 20V8M16 20v-9M20 20V6"/>',
};
const icone = (nome, px, c, o) => ({ w: px, h: px, html:
  `<svg width="${px}" height="${px}" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">` +
  D[nome].replaceAll('"c"', `"${c}"`).replaceAll('"o"', `"${o}"`) + '</svg>' });
const selo = (fundo, traco) => ({ w: 16, h: 16, html:
  `<svg width="16" height="16" viewBox="0 0 16 16"><circle cx="8" cy="8" r="7.500" fill="${fundo}"/><path d="${traco}" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>` });

const lista = {};
for (const n of ['abrir', 'salvar', 'exemplo', 'pdf', 'word', 'excel'])
  lista['faixa_' + n] = icone(n, 26, PETROLEO, '#B08838');
lista.faixa_calcular = icone('calcular', 26, ESCURO, ESCURO);
for (const n of ['geometria', 'cargas', 'solo', 'armaduras', 'resultados', 'geotecnia', 'modelo3d', 'memorial', 'criterios', 'pilarete', 'melhoramento']) {
  lista['nav_' + n] = icone(n, 22, CREME, OURO);
  lista['nav_' + n + '_ativo'] = icone(n, 22, OURO, OURO);
}
lista.selo_ok = selo('#2e7d32', 'M4.600 8.300l2.300 2.300 4.500-4.900');
lista.selo_erro = selo('#c62828', 'M5.300 5.300l5.400 5.400M10.700 5.300l-5.400 5.400');
lista.selo_alerta = selo('#B7832A', 'M8 4.300v4.200M8 11.400v.1');
lista.selo_neutro = selo('#9aa3a2', 'M5 8h6');
const nome = (t, s) => `<b style="display:block;font:700 ${t}px/1.1 Cinzel;letter-spacing:.12em;color:${OURO};margin-top:7px;padding-left:.12em">VEIGA</b><span style="display:block;font:600 ${s}px/1.500 Cinzel;letter-spacing:.17em;color:#E8D5A6;padding-left:.17em">PROJETOS ESTRUTURAIS</span>`;
lista.emblema = { w: 176, h: 140, html: `<div style="width:176px;height:140px;text-align:center"><img src="${brasao}" style="height:88px;display:block;margin:0 auto">${nome(20, 9)}</div>` };
lista.emblema_compacto = { w: 50, h: 62, html: `<img src="${brasao}" style="height:62px;display:block;margin:auto">` };
for (const px of [16, 32, 64])
  lista['janela_' + px] = { w: px, h: px, html: `<img src="${brasao}" style="height:${px}px;display:block;margin:auto">` };

(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 300, height: 300 } });
  await p.setContent('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700&display=block"><body style="margin:0;background:transparent"><div id="a"></div>');
  if (!await p.evaluate(async () => (await document.fonts.load('700 20px Cinzel')).length && (await document.fonts.load('600 9px Cinzel')).length))
    throw new Error('fonte Cinzel não carregou');
  let s = '"""Gerado por tools/gerar_imagens_ui.js — não editar à mão."""\n\nDADOS: dict[str, str] = {\n';
  for (const [n, i] of Object.entries(lista)) {
    await p.evaluate(async i => { const a = document.getElementById('a'); a.style.cssText = `width:${i.w}px;height:${i.h}px;overflow:hidden`; a.innerHTML = i.html; await Promise.all([...a.querySelectorAll('img')].map(x => x.decode())); }, i);
    const png = await p.screenshot({ omitBackground: true, clip: { x: 0, y: 0, width: i.w, height: i.h } });
    s += `    "${n}": (\n` + png.toString('base64').match(/.{1,72}/g).map(l => `        "${l}"\n`).join('') + '    ),\n';
  }
  fs.writeFileSync(path.join(raiz, 'ui/completo/imagens_dados.py'), s + '}\n');
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
