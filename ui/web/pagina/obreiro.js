// Roda o programa em Python fora da tela, para a página nunca travar.
'use strict';
let ponte = null;

// O Python procura a biblioteca padrão num zip. Ela vem como texto, legível, e
// o zip (sem compressão) é montado aqui.
function zipar(arquivos) {
  const tabela = new Uint32Array(256).map((_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xEDB88320 ^ (n >>> 1) : n >>> 1; return n; });
  const cod = new TextEncoder(), blocos = [], indice = [];
  let pos = 0, tamanho = 0;
  for (const [nome, texto] of arquivos) {
    const n = cod.encode(nome), d = cod.encode(texto);
    let crc = -1;
    for (const b of d) crc = tabela[(crc ^ b) & 255] ^ (crc >>> 8);
    crc = (crc ^ -1) >>> 0;
    const comum = v => { v.setUint16(2, 0x0800, true); v.setUint16(8, 0x21, true); v.setUint32(10, crc, true); v.setUint32(14, d.length, true); v.setUint32(18, d.length, true); v.setUint16(22, n.length, true); };
    const a = new DataView(new ArrayBuffer(30)), c = new DataView(new ArrayBuffer(46));
    a.setUint32(0, 0x04034b50, true); a.setUint16(4, 20, true); comum(new DataView(a.buffer, 4));
    c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); comum(new DataView(c.buffer, 6)); c.setUint32(42, pos, true);
    blocos.push(a, n, d);
    indice.push(c, n);
    pos += 30 + n.length + d.length;
    tamanho += 46 + n.length;
  }
  const f = new DataView(new ArrayBuffer(22));
  f.setUint32(0, 0x06054b50, true); f.setUint16(8, arquivos.length, true); f.setUint16(10, arquivos.length, true); f.setUint32(12, tamanho, true); f.setUint32(16, pos, true);
  return URL.createObjectURL(new Blob([...blocos, ...indice, f]));
}

async function iniciar(base, tamanhos) {
  const total = Object.values(tamanhos).reduce((a, b) => a + b, 0);
  let lidos = 0;
  const baixar = async nome => {
    const r = await fetch(new URL(nome, base));
    if (!r.ok) throw new Error(`${nome}: ${r.status}`);
    const partes = [], leitor = r.body.getReader();
    for (;;) {
      const { done, value } = await leitor.read();
      if (done) break;
      partes.push(value);
      lidos += value.length;
      postMessage({ progresso: Math.min(lidos / total, 1) });
    }
    return new Blob(partes);
  };
  const [wasm, biblioteca, programa] = await Promise.all(
    ['pyodide.asm.wasm', 'biblioteca.json', 'programa.json'].map(baixar));
  postMessage({ texto: 'Preparando o cálculo…' });
  const original = self.fetch.bind(self);
  self.fetch = (u, ...a) => String(u.url || u).endsWith('pyodide.asm.wasm')
    ? Promise.resolve(new Response(wasm, { headers: { 'Content-Type': 'application/wasm' } })) : original(u, ...a);
  importScripts(new URL('pyodide.js', base));
  const zip = zipar(JSON.parse(await biblioteca.text()));
  const py = await loadPyodide({ indexURL: String(new URL('./', base)), stdLibURL: zip });
  URL.revokeObjectURL(zip);
  for (const [nome, texto] of JSON.parse(await programa.text())) {
    const caminho = '/sapata7/' + nome;
    py.FS.mkdirTree(caminho.slice(0, caminho.lastIndexOf('/')));
    py.FS.writeFile(caminho, texto);
  }
  py.runPython("import sys; sys.path[:0] = ['/sapata7/ui/web/tk_falso', '/sapata7']");
  ponte = py.pyimport('ui.web.ponte');
  return ponte.iniciar();
}

onmessage = async ({ data: { id, funcao, args } }) => {
  try {
    if (funcao === 'iniciar') return postMessage({ id, valor: await iniciar(...args) });
    let valor = ponte[funcao](...args);
    if (typeof valor !== 'string') { const p = valor; valor = p.toJs(); p.destroy(); }
    postMessage({ id, valor });
  } catch (e) {
    postMessage({ id, erro: String(e.message || e).trim().split('\n').pop() });
  }
};
