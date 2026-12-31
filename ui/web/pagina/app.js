// A tela do Basis no navegador: monta os módulos, lê o que é digitado e
// mostra o que o programa devolve. Nenhuma conta é feita aqui.
'use strict';
const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const ICONES = {
  geometria: '<path d="M4 8h16v12H4z"/><path d="M10 12h4v4h-4z"/><path class="o" d="M4 4.5h16M4 3v3M20 3v3"/>',
  cargas: '<path class="o" d="M12 2.5v9M9 8.5l3 3 3-3"/><path d="M10 14h4l6 3.5V20H4v-2.5z"/>',
  solo: '<path d="M12 4l9 4.5-9 4.5-9-4.5z"/><path class="o" d="M3 12.5L12 17l9-4.5"/><path d="M3 16.5L12 21l9-4.5"/>',
  armaduras: '<path d="M4 4h16v16H4z"/><path class="o" d="M8.5 4v16M12 4v16M15.5 4v16M4 8.5h16M4 12h16M4 15.5h16"/>',
  resultados: '<path d="M4 20V4M4 20h16"/><path class="o" d="M8 20v-6M12 20V8M16 20v-9M20 20V6"/>',
  geotecnia: '<path d="M3 9h18M3 14.5h18M3 20h18"/><path d="M8 9V6h2.5V3h3v3H16v3"/><path class="o" d="M7 9c0 5 2 8 5 8s5-3 5-8"/>',
  desenhos: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path class="o" d="M4 7.5l8 4.5 8-4.5M12 12v9"/>',
  memorial: '<path d="M6 3h8.5L19 7.5V21H6z"/><path d="M14 3v5h5"/><path class="o" d="M9 12h7M9 15h7M9 18h4"/>',
  criterios: '<path d="M5 11h14v9.5H5z"/><path class="o" d="M8 11V8a4 4 0 0 1 8 0v3M12 14.5v2.5"/>',
  melhoramento: '<path d="M9.5 3h5v4.5H19v4H5v-4h4.5z"/><path class="o" d="M4.5 14.5h15M3.5 17.5h17M2.5 20.5h19"/>',
  pilarete: '<path d="M8.5 3h7v12h-7z"/><path d="M3 15h18v5.5H3z"/><path class="o" d="M8.5 6h7M8.5 9h7M8.5 12h7"/>',
};
const NOMES = {
  geometria: 'Geometria', cargas: 'Cargas', solo: 'Solo', armaduras: 'Armaduras', resultados: 'Resultados',
  geotecnia: 'Geotecnia', desenhos: 'Desenhos', memorial: 'Memorial', criterios: 'Critérios', pilarete: 'Pilarete', melhoramento: 'Melhoramento',
};
const PAGINAS = {
  geometria: 'Pilar, medidas da sapata e croqui', cargas: 'Ações por caso de carga',
  solo: 'Solo na base e perfil em camadas', armaduras: 'Arranjo das barras e opções do modelo',
  resultados: ['Resumo', 'Solo e estabilidade', 'Punção e cisalhamento', 'Armaduras', 'Recalques', 'Alertas'],
  geotecnia: ['Placa rígida', 'Molas de Winkler', 'Grelha', 'Solo em blocos', 'Elementos finitos', 'Perfil do solo'],
  desenhos: ['Armação 3D', 'Modelo 3D', 'Cortes', 'Momentos'],
  memorial: ['Folhas', 'Identificação', 'Conteúdo'],
  criterios: [], pilarete: [], melhoramento: [],
};
const A_PARTE = ['pilarete', 'melhoramento'];      // módulos que não são da sapata
const DE_RESULTADO = ['resultados', 'geotecnia', 'desenhos', 'memorial'];

let D = {};              // o que o programa informa ao abrir (listas, textos, padrões)
let E = {};              // o que a pessoa digitou: { projeto, usar, enviados, arranjo, medidas }
let R = null;            // último resultado
let ruins = {};          // campos com texto que não é número, por caminho
let modulo = 'geometria';
let pagina = {};
let atual = false;       // o resultado corresponde ao que está digitado
let calculando = false, pendente = false;
let todas = false, travado = true;
let vista = {            // opções dos desenhos
  armacao: { X: true, Y: true, arranque: true, concreto: true, chamadas: innerWidth > 600, separar: 0 },
  modelo3d: { solo: true, concreto: true, armaduras: true, cotas: true },
  momentos: { tipo: '2d', direcao: 'X', fonte: 'analitico', mostrar_isolinhas: true, mostrar_grade: false },
  winkler: { direcao: 'X' },
  mef: { grandeza: 'dsigma', malha_a_vista: true },
  perfil: { direcao: 'X', mostrar_bulbo: true, mostrar_espraiamento: false, espraiamento: 'boussinesq' },
  melhoramento: { eixo: 'x' },
  planos: [0, 0], cortes: 'os dois',
  blocos: { nome: null, grandeza: 'dsigma', vezes: 2, deformar: true, espalhar: '', cotas: true, animar: 'combinacoes', aberto: false },
  recolhidas: innerWidth <= 600, mais: false,      // coluna de opções e "Mais opções"
};
const PARADO = { ordem: [], descendo: false, segundos: 0, roda: false, acabou: false };
let filme = { ...PARADO, desde: 0, fora: [] };   // animação do solo em blocos

// ------------------------------------------------------------------ programa
let obreiro, seguinte = 0;
const esperas = new Map();
function chamar(funcao, ...args) {
  return new Promise((ok, falha) => {
    esperas.set(++seguinte, [ok, falha]);
    obreiro.postMessage({ id: seguinte, funcao, args });
  });
}
const pedir = async (funcao, dados) => JSON.parse(await chamar(funcao, JSON.stringify(dados)));

function abrirPrograma() {
  obreiro = new Worker('obreiro.js');
  obreiro.onerror = e => falhou(e.message || 'o navegador não abriu o programa');
  obreiro.onmessage = ({ data }) => {
    if (data.progresso !== undefined) { $('#carga-barra').value = data.progresso * 0.8; return; }
    if (data.texto) { $('#carga-texto').textContent = data.texto; $('#carga-barra').removeAttribute('value'); return; }
    const [ok, falha] = esperas.get(data.id);
    esperas.delete(data.id);
    data.erro ? falha(new Error(data.erro)) : ok(data.valor);
  };
  return fetch('tamanhos.json').then(r => r.json()).then(t => chamar('iniciar', document.baseURI, t)).then(JSON.parse);
}
function falhou(texto) {
  $('#carga').hidden = false;
  $('#carga-texto').textContent = `Não foi possível abrir o programa (${texto}). Recarregue a página para tentar de novo.`;
  $('#carga-barra').hidden = true;
}

// ------------------------------------------------------------------- projeto
const novoCaso = nome => {
  const psi = Object.fromEntries(['psi0', 'psi1', 'psi2'].map(k => [k, padrao(`Q.${k}`)]));
  return { nome, N: 0, Mx: 0, My: 0, Hx: 0, Hy: 0, tipo: nome === 'Q' ? 'variavel' : 'vento', ...(nome === 'Q' ? psi : { psi0: padrao('W.psi0'), psi1: padrao('W.psi1'), psi2: padrao('W.psi2') }), reversivel: nome === 'W' };
};
const criterios = () => D.grupos.flatMap(g => g[1]);
const padrao = chave => criterios().find(c => c.chave === chave)?.padrao ?? 0;

function receber(projeto) {
  for (const m of A_PARTE) if (m in projeto) { E[m] = projeto[m]; delete projeto[m]; }
  E.projeto = projeto;
  E.usar = { Q: false, W: false };
  const casos = {};
  for (const c of projeto.casos) { casos[c.nome] = c; if (c.nome !== 'G') E.usar[c.nome] = true; }
  E.casos = { G: casos.G, Q: casos.Q || novoCaso('Q'), W: casos.W || novoCaso('W') };
  const o = projeto.opcoes;
  E.imposta = !!o.geometria_imposta;
  E.medidas = o.geometria_imposta || { a: null, b: null, h: null, h0: null };
  E.arranjo = {};
  for (const d of 'XY') E.arranjo[d] = { impor: !!o.armaduras_impostas[d], phi_mm: 12.5, n_barras: null, espacamento: null, ...o.armaduras_impostas[d] };
  E.comPe = projeto.pe_arranque != null;
  E.pe = projeto.pe_arranque ?? D.exemplo.pe_arranque;
  E.enviados ??= [];
  ruins = {};
  const quem = lerGuardado();
  const i = projeto.documento.identificacao;
  if (!D.do_profissional.some(k => i[k])) for (const k of D.do_profissional) i[k] = quem[k] || '';
}
function lerGuardado() { try { return JSON.parse(localStorage.getItem('sapata7.responsavel')) || {}; } catch { return {}; } }

// O projeto como o programa o lê (o mesmo formato do arquivo .s7proj).
function montar() {
  const p = structuredClone(E.projeto);
  p.casos = [E.casos.G, ...['Q', 'W'].filter(k => E.usar[k]).map(k => E.casos[k])];
  p.opcoes.geometria_imposta = E.imposta ? E.medidas : null;
  p.pe_arranque = E.comPe ? E.pe : null;
  p.opcoes.armaduras_impostas = {};
  for (const d of 'XY') if (E.arranjo[d].impor) {
    const { phi_mm, n_barras, espacamento } = E.arranjo[d];
    p.opcoes.armaduras_impostas[d] = { phi_mm, n_barras, espacamento };
  }
  return p;
}
const vale = c => !(c.startsWith('casos.') && c[6] !== 'G' && !E.usar[c[6]]) && !(c.startsWith('medidas.') && !E.imposta) && !(c === 'pe' && !E.comPe)
  && !(c.startsWith('arranjo.') && !E.arranjo[c[8]].impor);
function faltas() {
  const f = Object.keys(ruins).filter(vale);
  if (E.imposta) for (const k of ['a', 'b', 'h']) if (E.medidas[k] === null) f.push(`medidas.${k}`);
  for (const d of 'XY') { const a = E.arranjo[d]; if (a.impor && !a.n_barras && !a.espacamento) f.push(`arranjo.${d}.n_barras`); }
  return [...new Set(f)];
}

// ------------------------------------------------------------------- cálculo
function mudou({ soMemorial = false } = {}) {
  if (soMemorial) { memorial = null; return; }
  const era = atual;
  atual = false;
  if (era && M) melhorar('sapata_mudou');
  situar();
}
// O botão Processar: é ele, e só ele, que troca os resultados.
async function calcular() {
  const f = faltas();
  if (f.length) return avisar(`Falta corrigir ${f.length} campo${f.length > 1 ? 's' : ''} em vermelho: ${nomesDosModulos(f)}.`, 'erro');
  if (calculando) { pendente = true; return; }
  calculando = true;
  const texto = JSON.stringify(montar());
  avisar('Calculando…', '', false, 'sapata');
  let r;
  try { r = JSON.parse(await chamar('calcular', texto)); } catch (e) { r = { erro: esc(e.message) }; }
  calculando = false;
  if (pendente) { pendente = false; return calcular(); }
  if (r.erro) { avisar(r.erro, 'erro', true, 'sapata'); return; }
  R = r;
  filme = { ...filme, ...PARADO };
  if (!r.combinacoes) throw new Error('resultado incompleto');
  if (!E.imposta) R.automatico = true; else R.automatico = false;
  if (R.automatico) E.automatico = { geometria: r.geometria, armaduras: r.armaduras };
  memorial = null;
  atual = texto === JSON.stringify(montar());
  if (M) melhorar('sapata_mudou');
  avisar('Processado', 'ok', false, 'sapata');
  situar();
  if (DE_RESULTADO.includes(modulo)) mostrar(true);
  else if (modulo === 'armaduras' || modulo === 'geometria') ligarCopias();
}
const DONO = [['casos.', 'cargas'], ['projeto.solo.f', 'criterios'], ['projeto.solo.coef', 'criterios'], ['projeto.solo', 'solo'], ['arranjo', 'armaduras'],
  ['projeto.opcoes.kv', 'armaduras'], ['projeto.pilar', 'geometria'], ['medidas', 'geometria'], ['pe', 'geometria'], ['', 'criterios']];
const nomesDosModulos = f => [...new Set(f.map(c => NOMES[DONO.find(([k]) => c.startsWith(k))[1]]))].join(', ');
// A sapata e os módulos à parte têm cada um o seu recado: um não aparece no módulo do outro.
const recados = { sapata: ['', '', false], pilarete: ['', '', false], melhoramento: ['', '', false] };
const deQuem = () => A_PARTE.includes(modulo) ? modulo : 'sapata';
function avisar(texto, classe = '', html = false, dono = deQuem()) {
  recados[dono] = [texto, classe, html];
  if (dono === deQuem()) mostrarRecado();
}
function mostrarRecado() {
  const e = $('#estado'), [texto, classe, html] = recados[deQuem()];
  e.className = classe;
  html ? e.innerHTML = texto : e.textContent = texto;
  e.title = e.textContent;
}
function situar() {
  if (!atual && !calculando) avisar(FALTA_PROCESSAR(), 'alerta', false, 'sapata');
  if (A_PARTE.includes(modulo)) return situarModulo(modulo === 'pilarete' ? P : M);
  const s = $('#situacao');
  s.innerHTML = !R ? '<b>Sem cálculo</b>' : !atual ? '<b>Desatualizado</b><span>Processe de novo.</span>'
    : `<b style="color:${R.aprovada ? '#9ccc9e' : '#ff9e8f'}">${R.aprovada ? 'Aprovada' : 'Reprovada'}</b><span>${esc(R.medidas)}</span>`;
  marcarVencido();
}
// Faixa das telas de resultado: nenhuma mensagem passageira a apaga. O memorial não mostra
// folha vencida, só o pedido de processar.
function marcarVencido() { $('#vencido').hidden = atual || !R || modulo === 'memorial' || !DE_RESULTADO.includes(modulo); }
const FALTA_PROCESSAR = () => R ? 'Os dados mudaram: toque em Processar' : 'Ainda não processado';
// Outro projeto: o resultado do anterior não fica na tela nem no memorial.
function trocarProjeto(projeto) {
  R = memorial = E.automatico = null;
  filme = { ...filme, ...PARADO };
  receber(projeto);
  mudou();
  mostrar();
  return Promise.all([abrirPilarete(), abrirMelhoramento()]);
}

// -------------------------------------------------------------------- campos
const pegar = c => c.split('.').reduce((o, k) => o[k], E);
const por = (c, v) => { const k = c.split('.'), u = k.pop(); k.reduce((o, x) => o[x], E)[u] = v; };
const comoTexto = v => v === null || v === undefined ? '' : String(+(+v).toPrecision(10)).replace('.', ',');
function lerNumero(texto) {
  const t = texto.trim().replace(',', '.');
  return /^[-+]?(\d+\.?\d*|\.\d+)$/.test(t) ? +t : NaN;
}
// `op`: vazio (aceita em branco), menor (mínimo), estrito (tem de ser maior), desligado, fator (unidade de tela)
function num(caminho, nome, op = {}) {
  const v = caminho in ruins ? ruins[caminho] : comoTexto(pegar(caminho) === null ? null : pegar(caminho) * (op.fator || 1));
  return `<input type="text" inputmode="${op.negativo ? 'text' : 'decimal'}" class="num${caminho in ruins ? ' ruim' : ''}" data-num="${caminho}" data-op='${JSON.stringify(op)}' value="${esc(v)}" aria-label="${esc(nome)}"${op.desligado ? ' disabled' : ''} autocomplete="off">`;
}
const campo = (rotulo, simbolo, caminho, unidade, op) =>
  `<label class="campo"><span style="color:inherit;font-size:inherit">${rotulo}</span><i>${simbolo}</i>${num(caminho, rotulo.replace(/<[^>]+>/g, ''), op)}<span>${unidade}</span></label>`;
const ajudaMomento = () => { const o = E.projeto.opcoes; return D.ajuda_momento[`${o.metodo_momento}/${o.modelo_armadura_rigida}`] || ''; };
const lista = (rotulo, caminho, opcoes, op = {}) =>
  `<label class="campo sem-u"><b>${rotulo}</b><select data-lista="${caminho}"${op.desligado ? ' disabled' : ''}>${opcoes.map(o => {
    const [v, t] = Array.isArray(o) ? o : [o, o];
    return `<option value="${esc(v)}"${String(pegar(caminho)) === String(v) ? ' selected' : ''}>${esc(t)}</option>`;
  }).join('')}</select></label>`;
const marca = (rotulo, caminho, op = {}) =>
  `<label class="escolha${op.apagada ? ' apagada' : ''}"><input type="checkbox" data-marca="${caminho}"${pegar(caminho) ? ' checked' : ''}${op.apagada || op.desligado ? ' disabled' : ''}>${rotulo}</label>`;

document.addEventListener('input', ev => {
  const e = ev.target;
  if (e.dataset.mel) melhorar('mudar', { chave: e.dataset.mel, valor: e.type === 'checkbox' ? (e.checked ? 'sim' : '') : e.value });
  else if (e.dataset.camada) { const [camada, chave] = e.dataset.camada.split('.'); melhorar('camada', { camada: +camada, chave, valor: e.value }); }
  else if (e.dataset.busca) busca[e.dataset.busca] = e.value;
  else if (e.dataset.barra) { const [barra, eixo] = e.dataset.barra.split('.').map(Number); pilar('posicao', { barra, eixo, valor: e.value }); }
  else if (e.dataset.pil) pilar('mudar', { chave: e.dataset.pil, valor: e.type === 'checkbox' ? (e.checked ? 'sim' : '') : e.value });
  else if (e.dataset.num) {
    const c = e.dataset.num, op = JSON.parse(e.dataset.op), v = lerNumero(e.value), vazio = !e.value.trim();
    const bom = vazio ? op.vazio : !Number.isNaN(v) && (op.negativo || v >= (op.menor ?? 0)) && !(op.estrito && v <= (op.menor ?? 0));
    e.classList.toggle('ruim', !bom);
    if (bom) { delete ruins[c]; por(c, vazio ? null : +(v / (op.fator || 1)).toPrecision(12)); } else ruins[c] = e.value;
    depois(c);
    mudou();
  } else if (e.dataset.texto) {
    por(e.dataset.texto, e.value);
    if (e.dataset.texto.includes('camadas')) { depois('projeto.solo.perfil'); mudou(); } else { guardar(e.dataset.texto); mudou({ soMemorial: true }); }
  } else if (e.dataset.faixa) mudarVista(e.dataset.faixa, +e.value, e);
});
document.addEventListener('change', ev => {
  const e = ev.target;
  if (e.dataset.filme) {
    filme.fora = e.checked ? filme.fora.filter(t => t !== e.dataset.filme) : [...filme.fora, e.dataset.filme];
    encerrarFilme();
    redesenhar();
    situarFilme();
  } else if (e.dataset.lista) {
    const v = e.value, antes = pegar(e.dataset.lista);
    por(e.dataset.lista, v === '' ? null : typeof antes === 'number' || e.dataset.lista.includes('fyk') ? +v : v);
    if (e.dataset.lista === 'projeto.aco.fyk') E.projeto.aco.categoria = `CA-${+v / 10}`;
    depois(e.dataset.lista);
    if ($('.ajuda-momento')) $('.ajuda-momento').textContent = ajudaMomento();
    mudou();
  } else if (e.dataset.marca) {
    por(e.dataset.marca, e.checked);
    if (e.dataset.marca.startsWith('especial')) { if (e.checked) avisoSoloEspecial(); return; }
    const doMemorial = e.dataset.marca.startsWith('projeto.documento');
    mudou({ soMemorial: doMemorial });
    if (!doMemorial) mostrar(true);
  } else if (e.dataset.vista) mudarVista(e.dataset.vista, e.type === 'checkbox' ? e.checked : e.value, e);
});
document.addEventListener('focusin', ev => { if (ev.target.matches('.num:not([data-num])')) ev.target.select(); if (ev.target.dataset.num) { ev.target.select(); depois(ev.target.dataset.num, true); } });
document.addEventListener('click', ev => {
  const b = ev.target.closest('[data-acao]');
  if (b) ACOES[b.dataset.acao](b.dataset.valor, b);
});

// O que acompanha a digitação: croqui, corte do terreno, camada na cota da base, materiais.
let sequencia = 0;
async function depois(c, soFoco) {
  if (modulo === 'geometria') croqui(c);
  if (soFoco) return;
  if (modulo === 'criterios') {
    const s = document.querySelector(`[data-situacao="${c}"]`);
    if (s) situarCriterio(s, c);
    if (/concreto|aco/.test(c)) mostrarMateriais();
  }
  if (modulo !== 'solo') return;
  desenharEntrada('terreno');
  if (!/hf|nivel_agua|camadas|perfil/.test(c)) { if (/gamma_solo|phi|coesao/.test(c)) $('#de-onde').textContent = ''; return; }
  await derivar();
}
async function derivar() {
  const n = ++sequencia, s = E.projeto.solo;
  const d = await pedir('solo_da_camada', { camadas: s.perfil?.camadas || [], na: s.perfil?.nivel_agua ?? null, hf: 'projeto.solo.hf' in ruins ? null : s.hf });
  if (n !== sequencia) return;
  if (d.gamma_solo !== undefined) {
    Object.assign(s, { gamma_solo: d.gamma_solo, phi: d.phi, coesao: d.coesao });
    for (const k of ['gamma_solo', 'phi', 'coesao']) {
      delete ruins[`projeto.solo.${k}`];
      const e = document.querySelector(`[data-num="projeto.solo.${k}"]`);
      if (e) { e.value = comoTexto(s[k]); e.classList.remove('ruim'); }
    }
    mudou();
  }
  if ($('#de-onde')) $('#de-onde').innerHTML = d.aviso || '';
}
function guardar(caminho) {
  const k = caminho.split('.').pop();
  if (D.do_profissional.includes(k)) try {
    localStorage.setItem('sapata7.responsavel', JSON.stringify(Object.fromEntries(D.do_profissional.map(x => [x, E.projeto.documento.identificacao[x]]))));
  } catch { /* navegação privada: vale só para esta visita */ }
}

// ------------------------------------------------------------------- módulos
const cartao = (titulo, corpo, classe = '') => `<section class="cartao ${classe}"><h2>${titulo}</h2>${corpo}</section>`;
const tela = (nome, classe = '') => `<div class="tela ${classe}" data-desenho="${nome}"><canvas role="img" aria-label="Desenho: ${nome}"></canvas></div>`;

const TELAS = {
  geometria() {
    const imp = E.imposta, op = { desligado: !imp, estrito: true };
    const radio = (v, t) => `<label class="escolha"><input type="radio" name="modo" data-acao="modo" data-valor="${v}"${(v === 'sim') === imp ? ' checked' : ''}>${t}</label>`;
    return `<div class="grade geo">${cartao('Pilar', campo('Lado na direção X', 'a<sub>p</sub>', 'projeto.pilar.ap', 'm', { estrito: true })
      + campo('Lado na direção Y', 'b<sub>p</sub>', 'projeto.pilar.bp', 'm', { estrito: true })
      + campo('Barras de arranque', 'Ø', 'projeto.pilar.phi_arranque_mm', 'mm', { estrito: true })
      + marca('Arranques com pé dobrado (patinha)', 'comPe')
      + campo('Comprimento do pé', '', 'pe', 'cm', { estrito: true, fator: 100, desligado: !E.comPe }))}
    ${cartao('Sapata', radio('nao', 'Dimensionar automaticamente') + radio('sim', 'Verificar as medidas que eu informar')
      + campo('Lado na direção X', 'a', 'medidas.a', 'm', op) + campo('Lado na direção Y', 'b', 'medidas.b', 'm', op)
      + campo('Altura total', 'h', 'medidas.h', 'm', op) + campo('Altura da aba (ou vazio)', 'h<sub>0</sub>', 'medidas.h0', 'm', { ...op, vazio: true })
      + '<div class="botoes"><button data-acao="copiarGeometria" data-copia>Copiar do cálculo automático</button></div>')}
    ${cartao('Croqui do que foi digitado', tela('croqui', 'croqui'), 'alta')}</div>`;
  },
  cargas() {
    const linha = (c, nome) => `<tr><th scope="row">${c === 'G' ? nome : marca(nome, `usar.${c}`)}</th>${['N', 'Mx', 'My', 'Hx', 'Hy'].map(k =>
      `<td>${num(`casos.${c}.${k}`, `${k} de ${c}`, { negativo: true, desligado: c !== 'G' && !E.usar[c] })}</td>`).join('')}</tr>`;
    return `<div class="grade">${cartao('Ações características no topo da sapata', `<div class="rola"><table class="entrada" style="min-width:560px"><thead><tr><th style="width:27%">Caso de carga</th>
      <th>N [kN]</th><th>M<sub>x</sub> [kN·m]</th><th>M<sub>y</sub> [kN·m]</th><th>H<sub>x</sub> [kN]</th><th>H<sub>y</sub> [kN]</th></tr></thead><tbody>
      ${linha('G', 'Permanente (G)')}${linha('Q', 'Acidental (Q)')}${linha('W', 'Vento (W)')}</tbody></table></div>
      <p>Só entram no cálculo os casos marcados. O vento é reversível. As combinações são montadas pelo programa.</p>`, 'larga')}
      ${cartao('Sentido positivo dos esforços', tela('esforcos', 'baixa'), 'larga')}</div>`;
  },
  solo() {
    const s = E.projeto.solo, cam = s.perfil?.camadas || [];
    const colunas = [['espessura', 'e [m]', { estrito: true }], ['gamma_nat', 'γ<sub>nat</sub>', { estrito: true }], ['gamma_sat', 'γ<sub>sat</sub>', { estrito: true }], ['phi', 'φ\' [°]', {}], ['coesao', 'c\' [kPa]', {}], ['nspt', 'N<sub>SPT</sub>', { vazio: true }]];
    const linhas = cam.map((c, i) => `<tr><td><input type="text" data-texto="projeto.solo.perfil.camadas.${i}.nome" value="${esc(c.nome)}" aria-label="Nome da camada ${i + 1}"></td>
      <td><select data-lista="projeto.solo.perfil.camadas.${i}.tipo" aria-label="Tipo da camada ${i + 1}">${D.tipos_solo.map(t => `<option${t === c.tipo ? ' selected' : ''}>${t}</option>`).join('')}</select></td>
      ${colunas.map(([k, t, op]) => `<td>${num(`projeto.solo.perfil.camadas.${i}.${k}`, `${t.replace(/<[^>]+>/g, '')} da camada ${i + 1}`, op)}</td>`).join('')}
      <td><button data-acao="tirarCamada" data-valor="${i}" aria-label="Remover a camada ${i + 1}">Remover</button></td></tr>`).join('');
    return `<div class="grade igual">${cartao('Solo na cota da base', campo('Tensão admissível', 'σ<sub>adm</sub>', 'projeto.solo.sigma_adm', 'kPa', { estrito: true })
      + campo('Cota da base', 'h<sub>f</sub>', 'projeto.solo.hf', 'm', { estrito: true })
      + (cam.length ? campo('Nível d\'água (vazio = ausente)', 'N.A.', 'projeto.solo.perfil.nivel_agua', 'm', { vazio: true }) : '')
      + campo('Peso do solo', 'γ<sub>solo</sub>', 'projeto.solo.gamma_solo', 'kN/m³', { estrito: true }) + campo('Ângulo de atrito na base', 'φ\'', 'projeto.solo.phi', 'graus')
      + campo('Coesão na base', 'c\'', 'projeto.solo.coesao', 'kPa') + '<p class="nota aviso" id="de-onde"></p>')}
    ${cartao('Corte do terreno', tela('terreno', 'croqui'))}
    ${cartao('Perfil em camadas, de cima para baixo (habilita os recalques)', `<div class="rola"><table class="entrada" style="min-width:780px"><thead><tr><th style="width:21%">Nome</th><th style="width:15%">Tipo</th>${colunas.map(c => `<th>${c[1]}</th>`).join('')}<th></th></tr></thead><tbody>${linhas}</tbody></table></div>
      <div class="botoes"><button data-acao="porCamada">Adicionar camada</button></div>`, 'larga')}
    ${cartao('Solo especial', marca('Solo expansivo (NBR 6122, 7.5.2)', 'especial.expansivo') + marca('Solo colapsível (NBR 6122, 7.5.3)', 'especial.colapsivel'), 'larga')}</div>`;
  },
  armaduras() {
    const dir = d => {
      const op = { desligado: !E.arranjo[d].impor };
      return cartao(`Direção ${d}`, marca('Impor arranjo', `arranjo.${d}.impor`) + lista('Bitola Ø [mm]', `arranjo.${d}.phi_mm`, D.bitolas.map(b => [b, comoTexto(b)]), op)
        + campo('Número de barras', 'n', `arranjo.${d}.n_barras`, '', { ...op, vazio: true, menor: 1 }) + campo('Espaçamento', 's', `arranjo.${d}.espacamento`, 'm', { ...op, vazio: true, estrito: true })
        + `<div class="botoes"><button data-acao="copiarArmadura" data-valor="${d}" data-copia>Copiar do cálculo automático</button></div>`);
    };
    return `<div class="grade">${dir('X')}${dir('Y')}${cartao('Opções do modelo (avançado)', lista('Reação do solo', 'projeto.opcoes.modelo_reacao', D.reacao)
      + lista('Armadura (sapata rígida)', 'projeto.opcoes.modelo_armadura_rigida', D.armadura)
      + lista('Momento fletor', 'projeto.opcoes.metodo_momento', D.momento)
      + `<p class="nota ajuda-momento" role="status">${ajudaMomento()}</p>`
      + campo('Coeficiente das molas (vazio = σ<sub>adm</sub> ÷ 1 cm)', 'k<sub>v</sub>', 'projeto.opcoes.kv', 'kN/m³', { vazio: true, estrito: true }))}${cartao('Como funciona', '<p style="margin:0">Sem arranjo imposto, o programa escolhe bitola e espaçamento. Preencha o número de barras ou o espaçamento; se os dois estiverem preenchidos, vale o número de barras.</p><p>Nas molas de Winkler, o solo reage na proporção do quanto cada ponto afunda: pressão = k<sub>v</sub> × recalque. O resultado aparece em Geotecnia, Molas de Winkler.</p>')}</div>`;
  },
  resultados() { return RESULTADO[pagina.resultados](); },
  geotecnia() { return GEOTECNIA[pagina.geotecnia](); },
  desenhos() { return DESENHO[pagina.desenhos](); },
  memorial() { return MEMORIAL[pagina.memorial](); },
  criterios() { return `<div class="trava${travado ? '' : ' aberta'}"><b>${travado ? 'Travado: os valores não podem ser editados' : 'Destravado: edição liberada'}</b><button data-acao="padroes"${travado ? ' disabled' : ''}>Voltar aos padrões</button><button data-acao="trava" class="${travado ? '' : 'ouro'}">${travado ? 'Destravar para editar' : 'Travar'}</button></div><div class="grade">${CRITERIO[pagina.criterios]()}</div>`; },
  pilarete() { return PILARETE[pagina.pilarete](); },
  melhoramento() { return MELHORAMENTO[pagina.melhoramento](); },
};

// ---------------------------------------------------------------- resultados
const situacao = s => `<td class="${s === 'OK' ? 'ok' : 'nao'}">${s}</td>`;
const tabela = (colunas, linhas) => `<div class="rola"><table class="tabela"><thead><tr>${colunas.map(c => `<th>${c}</th>`).join('')}</tr></thead><tbody>${linhas.map(l =>
  `<tr>${l.map((v, i) => i === l.length - 1 && colunas[i] === 'Situação' ? situacao(v) : `<td>${v}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const bloco = (titulo, nota, corpo) => `<div class="bloco"><h2>${titulo}</h2><p>${nota}</p>${corpo}</div>`;
const verTodas = () => `<label class="marca-op"><input type="checkbox" data-vista="todas"${todas ? ' checked' : ''}> Todas as combinações</label>`;
const T = () => R.tabelas[todas];
const RESULTADO = [
  () => {
    let grupo = '';
    const linhas = T().resumo.map(l => {
      const g = l.grupo !== grupo ? `<tr class="grupo"><th colspan="5">${grupo = l.grupo}</th></tr>` : '';
      return `${g}<tr><td>${l.nome}</td><td>${l.valor}</td><td>${l.limite}</td><td>${l.uso === null ? '' : `<div class="uso${l.uso > 1 ? ' passou' : ''}" title="${Math.round(l.uso * 100)}%"><b style="width:${Math.min(l.uso * 80, 100)}%"></b></div>`}</td>
        <td class="${l.ok === null ? '' : l.ok ? 'ok' : 'nao'}">${l.ok === null ? '' : l.ok ? '✓ Atende' : '✗ Não atende'}</td></tr>`;
    }).join('');
    return `<div class="veredito"><span class="selo${R.aprovada ? '' : ' nao'}">${R.aprovada ? 'APROVADA' : 'REPROVADA'}</span><strong>${esc(R.medidas)}</strong><span>${esc(R.aba)}</span>${verTodas()}</div>
      <div class="bloco"><p style="margin:0 0 8px;color:var(--fraco)">${esc(R.modo)}. ${esc(R.combinacoes)}.</p><div class="rola"><table class="tabela resumo"><thead><tr><th>Verificação</th><th>Valor</th><th>Limite</th><th style="width:22%">Uso (traço = limite)</th><th>Situação</th></tr></thead><tbody>${linhas}</tbody></table></div><p id="do-melhoramento">${M?.linha ?? ''}</p></div>`;
  },
  () => `<div class="veredito">${verTodas()}</div>${bloco('Tensões no solo', D.itens.tensoes, tabela(R.colunas.tensoes, T().tensoes))}${bloco('Fatores de segurança', D.itens.estabilidade, tabela(R.colunas.estabilidade, T().estabilidade))}`,
  () => `<div class="veredito">${verTodas()}</div>${bloco('Punção e cisalhamento', D.itens.puncao, `<p style="margin:0 0 10px">${R.transversal}</p>${tabela(R.colunas.puncao, T().puncao)}`)}`,
  () => bloco('Armaduras inferiores', D.itens.armaduras, `<div class="rola"><table class="tabela"><thead><tr><th></th>${R.direcoes.map(d => `<th>${esc(d)}</th>`).join('')}</tr></thead><tbody>${R.quadro_armaduras.map(l =>
    l.valores.length ? `<tr><td>${l.rotulo}</td>${l.valores.map(v => l.ok === null ? `<td>${v}</td>` : situacao(v)).join('')}</tr>` : `<tr class="grupo"><th colspan="${R.direcoes.length + 1}">${l.rotulo}</th></tr>`).join('')}</tbody></table></div>${R.comparacao_momentos.map(x => `<p class="nota">${esc(x)}</p>`).join('')}`),
  () => !R.recalque ? `<p class="falta">${esc(R.sem_recalque)}</p>` : bloco('Recalques', D.itens.recalques, `<table class="tabela" style="max-width:560px;margin-bottom:16px"><tbody>${R.recalque.resumo.map(([a, b], i, t) =>
    `<tr><td>${a}</td><td class="${i === t.length - 1 ? (R.recalque.ok ? 'ok' : 'nao') : ''}">${b}</td></tr>`).join('')}</tbody></table>${tabela(R.colunas.recalques, R.recalque.parcelas)}${D.notas_recalque.map(x => `<p class="nota">${x}</p>`).join('')}`),
  () => `<div class="bloco"><h2>Alertas</h2><ul class="lista">${R.reprovacoes.map(r => `<li class="nao">Não atende: ${r}</li>`).join('')}${R.alertas.map(a => `<li>${a}</li>`).join('') || (R.reprovacoes.length ? '' : '<li>Nenhum alerta para esta geometria.</li>')}</ul></div>`,
];

// ------------------------------------------------------------------ desenhos
const grupoOp = (titulo, corpo) => `<section><h2>${titulo}</h2>${corpo}</section>`;
const caixa = (v, k, t, apagada) => `<label class="escolha${apagada ? ' apagada' : ''}"><input type="checkbox" data-vista="${v}.${k}"${vista[v][k] ? ' checked' : ''}${apagada ? ' disabled' : ''}>${t}</label>`;
const radios = (v, k, itens, apagada) => itens.map(([valor, t]) => `<label class="escolha${apagada ? ' apagada' : ''}"><input type="radio" name="${v}.${k}" value="${valor}" data-vista="${v}.${k}"${vista[v][k] === valor ? ' checked' : ''}${apagada ? ' disabled' : ''}>${t}</label>`).join('');
const camera = (apagada, quais = [['Perspectiva', 'iso'], ['Planta', 'topo'], ['Frente', 'frente'], ['Lado', 'lado']]) => grupoOp('Vista', `<div class="vistas">${quais.map(([t, v]) => `<button data-acao="camera" data-valor="${v}"${apagada ? ' disabled' : ''}>${t}</button>`).join('')}</div>`);
const regua = (rotulo, k, valor, lim, sufixo) => `<div class="regua"><span>${rotulo}</span><span data-valor-de="${k}">${sufixo}</span></div><input type="range" data-faixa="${k}" min="${-lim}" max="${lim}" step="0.01" value="${valor}" aria-label="${rotulo}">`;
const metros = v => `${(Math.round(v * 100) / 100 + 0).toFixed(2).replace('.', ',')} m`;
const planos = () => grupoOp('Posição dos cortes', regua('Corte X, plano em y', 'plano.1', vista.planos[1], R.geometria.b / 2, metros(vista.planos[1]))
  + regua('Corte Y, plano em x', 'plano.0', vista.planos[0], R.geometria.a / 2, metros(vista.planos[0])) + '<button data-acao="centrar">Voltar ao centro</button>');
// `mais`: o que se usa pouco, fechado ao abrir.
const paginaDes = (telas, opcoes, mais = '') => `<div class="pagina-des${vista.recolhidas ? ' recolhida' : ''}"><div class="telas">${telas}</div>
  <button class="tira" data-acao="recolher" aria-expanded="${!vista.recolhidas}" aria-label="Opções do desenho"></button>
  <aside class="opcoes" aria-label="Opções do desenho">${opcoes}${mais && `<details class="mais"${vista.mais ? ' open' : ''}><summary>Mais opções</summary>${mais}</details>`}</aside></div>`;
const legenda = () => grupoOp('Legenda', `<ul class="legenda">${R.legenda.map(([cor, t]) => `<li><i style="background:${esc(cor)}"></i>${t}</li>`).join('')}</ul>`);
const dica = '<p class="nota">Arraste para girar. Dois dedos, ou a roda do mouse, para aproximar.</p>';
const tipos = (v, plana, solida) => grupoOp('Desenho', radios(v, 'tipo', [['2d', plana], ['3d', solida]]));
const DIRECOES = [['X', 'Direção X'], ['Y', 'Direção Y']], FONTES_CALCULO = [['analitico', 'Placa rígida'], ['grelha', 'Grelha']];
const listaCurta = (id, k, itens, rotulo) => `<select id="${id}" data-vista="blocos.${k}" aria-label="${rotulo}">${itens.map(([t, v]) => `<option value="${v}"${vista.blocos[k] === v ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select>`;
const comTextos = (nome, classe, fixos) => `<div class="com-textos">${fixos ? '' : '<p class="uso-do-modelo" data-estado="uso">&nbsp;</p>'}<p class="resultado" data-estado="resultado">&nbsp;</p>${tela(nome, classe)}${fixos ? `<p class="nota" data-estado="fixos">${fixos}</p>` : ''}</div>`;
const sobreModelo = k => grupoOp('Sobre o modelo', `<p class="nota">${D.modelos_de_pressao[k]}</p>`);
function soloEmBlocos() {
  const v = vista.blocos, T = D.textos_blocos;
  const num = (valor, t) => `<label class="escolha"><input type="radio" name="blocos.vezes" value="${valor}" data-vista="blocos.vezes"${v.vezes === valor ? ' checked' : ''}>${t}</label>`;
  return paginaDes(`<div class="blocos"><p id="bl-titulo">&nbsp;</p><p id="bl-linha">&nbsp;</p>${tela('blocos', 'gira')}
    <div id="bl-anima"><button id="bl-roda" class="forte" data-acao="rodar">Reproduzir</button>${listaCurta('bl-animar', 'animar', D.animar_blocos, 'Animar')}
      <progress id="bl-feito" max="1" value="0" aria-label="Andamento"></progress></div>
    <p id="bl-leitura">&nbsp;</p><div id="bl-avisos" tabindex="0" aria-label="Avisos"></div>
    <div id="bl-pe"><span>${T.linha_fixa}</span><button data-acao="abrirDosBlocos" aria-expanded="${v.aberto}">${T.abre_gaveta}</button></div>
    <div id="bl-abre"${v.aberto ? '' : ' hidden'} tabindex="0"><div id="bl-tabela"></div><div id="bl-sobre"></div></div></div>`,
    grupoOp('Combinação de serviço', '<select id="bl-nome" data-vista="blocos.nome" aria-label="Combinação de serviço"></select>')
    + grupoOp('Cor dos blocos', radios('blocos', 'grandeza', D.grandezas_blocos.map(([t, k]) => [k, `<span>${t}</span>`])))
    + grupoOp('Espalhamento da carga', listaCurta('bl-espalhar', 'espalhar', D.espalhar_blocos, 'Espalhamento da carga')),
    grupoOp('Profundidade', `<div class="em-linha">${D.profundidades_blocos.map(([t, k]) => num(k, t)).join('')}</div>`)
    + grupoOp('Mostrar', `<div class="em-linha">${caixa('blocos', 'cotas', 'Cotas')}${caixa('blocos', 'deformar', 'Deformação')}</div>`)
    + camera(false, [['Perspectiva', 'iso'], ['Planta', 'topo'], ['Corte X', 'frente'], ['Corte Y', 'lado']]) + planos()
    + `<div id="bl-menu">${grupoOp('Combinações na animação', '<div id="bl-entram"></div>')}</div>` + dica);
}
// Uma página por modelo, do mais simples ao mais detalhado.
const GEOTECNIA = [
  () => paginaDes(comTextos('rigida', 'gira'), sobreModelo('rigida') + camera() + dica),
  () => paginaDes(comTextos('winkler', ''), grupoOp('Corte na direção', radios('winkler', 'direcao', DIRECOES)) + sobreModelo('winkler')),
  () => paginaDes(comTextos('grelha', 'gira'), sobreModelo('grelha') + camera() + dica),
  soloEmBlocos,
  () => paginaDes(comTextos('mef', '', D.fixos_mef), grupoOp('Cor', radios('mef', 'grandeza', D.grandezas_mef.map(([t, k]) => [k, `<span>${t}</span>`]))) + grupoOp('Mostrar', caixa('mef', 'malha_a_vista', 'Malha'))
    + grupoOp('Sobre o modelo', '<p class="nota linhas" data-estado="sobre"></p>')),
  () => paginaDes(`<div class="com-textos">${tela('perfil')}<p class="nota">${D.textos_blocos.perfil_em_corte}</p></div>`, grupoOp('Corte na direção', radios('perfil', 'direcao', DIRECOES))
    + grupoOp('Mostrar', caixa('perfil', 'mostrar_bulbo', 'Bulbo de tensões') + caixa('perfil', 'mostrar_espraiamento', 'Espraiamento por camada'))
    + grupoOp('Método do espraiamento', radios('perfil', 'espraiamento', D.fontes_espraiamento.map(([t, v]) => [v, t]), !vista.perfil.mostrar_espraiamento))),
];
const DESENHO = [
  () => paginaDes(tela('armacao', 'gira'), camera() + grupoOp('Mostrar', [['X', 'N1, direção X'], ['Y', 'N2, direção Y'], ['arranque', 'Arranques do pilar'], ['concreto', 'Concreto'], ['chamadas', 'Chamadas']].map(([k, t]) => caixa('armacao', k, t)).join(''))
    + grupoOp('Separar as camadas', `<input type="range" data-faixa="armacao.separar" min="0" max="1" step="0.02" value="${vista.armacao.separar}" aria-label="Separar as camadas">`)
    + grupoOp('Posições', `<div style="height:312px">${tela('posicoes')}</div>`) + dica),
  () => paginaDes(tela('modelo3d', 'gira'), camera(false, [['Perspectiva', 'iso'], ['Planta', 'topo'], ['Corte X', 'frente'], ['Corte Y', 'lado']])
    + grupoOp('Mostrar', [['solo', 'Solo'], ['concreto', 'Concreto'], ['armaduras', 'Armaduras'], ['cotas', 'Cotas']].map(([k, t]) => caixa('modelo3d', k, t)).join('')) + planos() + legenda() + dica),
  () => paginaDes(['X', 'Y'].filter(c => vista.cortes === 'os dois' || vista.cortes === c).map(c => tela(`corte${c}`)).join(''),
    grupoOp('Cortes', ['os dois', 'X', 'Y'].map(v => `<label class="escolha"><input type="radio" name="cortes" value="${v}" data-vista="cortes"${vista.cortes === v ? ' checked' : ''}>${v === 'os dois' ? 'Os dois' : `Só o corte ${v}`}</label>`).join('')) + planos() + legenda()),
  () => {
    const v = vista.momentos, plano = v.tipo === '2d';
    return paginaDes(tela(`momentos${v.tipo}`, plano ? '' : 'gira'), tipos('momentos', 'Mapa em planta', 'Superfície 3D') + grupoOp('Momento que arma', radios('momentos', 'direcao', DIRECOES))
      + grupoOp('Cálculo', radios('momentos', 'fonte', FONTES_CALCULO)) + grupoOp('No mapa', caixa('momentos', 'mostrar_isolinhas', 'Isolinhas', !plano) + caixa('momentos', 'mostrar_grade', 'Grade', !plano)) + camera(plano) + (R.nota_do_mapa ? `<p class="nota">${R.nota_do_mapa}</p>` : ''));
  },
];
let oSolo = null;        // o que o programa disse do último quadro dos blocos
function estadoDosBlocos(s) {
  const lista = $('#bl-nome');
  if (!lista) return;
  oSolo = s;
  const nomes = s.nomes.length ? [...s.nomes, s.envoltoria] : [];
  if (lista.dataset.nomes !== nomes.join('|')) {
    lista.dataset.nomes = nomes.join('|');
    lista.innerHTML = nomes.map(t => `<option value="${esc(t)}">${esc(t)}</option>`).join('');
    $('#bl-entram').innerHTML = s.validas.map(t => `<label class="escolha"><input type="checkbox" data-filme="${esc(t)}"${filme.fora.includes(t) ? '' : ' checked'}>${esc(t)}</label>`).join('');
  }
  document.querySelectorAll('[name="blocos.grandeza"]').forEach(b => { b.disabled = !s.grandezas.includes(b.value); b.checked = b.value === s.grandeza; b.parentNode.classList.toggle('apagada', b.disabled); });
  if (s.feito === 1 && filme.roda) {
    filme = { ...filme, roda: false, acabou: true };
    vista.blocos.nome = s.atual;
  }
  if (lista.value !== s.atual) lista.value = s.atual;
  situarFilme();
  escreverBloco('#bl-titulo', esc(s.titulo) || '&nbsp;');
  escreverBloco('#bl-linha', s.linha || '&nbsp;');
  escreverBloco('#bl-leitura', s.leitura || '&nbsp;');
  const p = textos => textos.map(t => `<p>${t}</p>`).join('');
  escreverBloco('#bl-avisos', p(s.avisos));
  escreverBloco('#bl-sobre', p(s.sobre));
  escreverBloco('#bl-tabela', tabela(D.colunas_blocos, s.camadas) + `<p>${D.textos_blocos.topo}</p>`);
}
// Os textos que acompanham os outros desenhos, cada um no seu lugar.
function escreverEstado(s) {
  for (const [k, v] of Object.entries(s)) if ($(`[data-estado="${k}"]`)) escreverBloco(`[data-estado="${k}"]`, v || '&nbsp;');
}
// Só toca na página se o texto mudou: nada pisca nem perde a rolagem.
function escreverBloco(alvo, html) {
  const e = $(alvo);
  if (e.dataset.texto !== html) { e.dataset.texto = html; e.innerHTML = html; }
}
const noFilme = () => [...document.querySelectorAll('[data-filme]')].filter(c => c.checked).map(c => c.dataset.filme);
function situarFilme() {
  const descer = vista.blocos.animar === 'espalhamento', b = $('#bl-roda');
  if (!b || !oSolo) return;
  b.textContent = filme.roda ? 'Pausar' : 'Reproduzir';
  b.disabled = descer ? !oSolo.pode_descer : !noFilme().length;
  $('#bl-menu').toggleAttribute('inert', descer);
  $('#bl-espalhar').disabled = !oSolo.pode_espalhar;
  const d = $('[data-vista="blocos.deformar"]');
  d.disabled = !oSolo.cabe_deformar;
  d.parentNode.classList.toggle('apagada', d.disabled);
  $('#bl-feito').value = filme.ordem.length || filme.descendo ? oSolo.feito : 0;
}
function pararFilme() {
  if (filme.roda) filme.segundos = (performance.now() - filme.desde) / 1000;
  filme.roda = false;
  situarFilme();
}
function encerrarFilme() {
  if (oSolo && (filme.ordem.length || filme.descendo)) vista.blocos.nome = oSolo.atual;
  filme = { ...filme, ...PARADO };
}
function rodarFilme() {
  const d = document.querySelector('[data-desenho="blocos"]');
  if (!filme.roda || !d) return pararFilme();
  filme.segundos = (performance.now() - filme.desde) / 1000;
  desenhar(d);
  setTimeout(() => requestAnimationFrame(rodarFilme), 40);
}
function opcoesDe(nome) {
  if (nome === 'armacao') return vista.armacao;
  if (nome === 'modelo3d') return { ...vista.modelo3d, planos: vista.planos };
  if (nome.startsWith('corte')) return { planos: vista.planos };
  if (nome.startsWith('momentos')) {
    const { direcao, fonte, mostrar_isolinhas, mostrar_grade } = vista.momentos;
    return nome.endsWith('2d') ? { fonte, direcao, mostrar_isolinhas, mostrar_grade } : { fonte, direcao };
  }
  if (['winkler', 'mef', 'perfil', 'melhoramento'].includes(nome)) return vista[nome];
  if (nome === 'blocos') return { ...vista.blocos, planos: vista.planos, ordem: filme.ordem, descendo: filme.descendo, segundos: filme.segundos };
  return {};
}
function dadosDe(nome) {
  if (nome === 'croqui') {
    const bom = c => c in ruins ? null : pegar(c);
    const m = { a_p: bom('projeto.pilar.ap'), b_p: bom('projeto.pilar.bp') };
    if (E.imposta) for (const k of ['a', 'b', 'h', 'h0']) m[k] = bom(`medidas.${k}`);
    return { medidas: m, imposta: E.imposta, ativa: cotaAtiva };
  }
  if (nome === 'terreno') return { camadas: E.projeto.solo.perfil?.camadas || [], na: E.projeto.solo.perfil?.nivel_agua ?? null, hf: 'projeto.solo.hf' in ruins ? null : E.projeto.solo.hf };
  return undefined;
}
let cotaAtiva = null;
function croqui(c) {
  cotaAtiva = { 'projeto.pilar.ap': 'a_p', 'projeto.pilar.bp': 'b_p', 'medidas.a': 'a', 'medidas.b': 'b', 'medidas.h': 'h', 'medidas.h0': 'h0' }[c] ?? null;
  desenharEntrada('croqui');
}

// Um pedido por vez para cada desenho; o que muda enquanto ele não volta é somado ao próximo.
const fila = new Map();
function desenhar(div, extra = {}) {
  const f = fila.get(div) || { ocupado: false, junto: null };
  fila.set(div, f);
  const j = f.junto || {};
  if (extra.gesto) j.gesto = j.gesto ? [j.gesto[0] + extra.gesto[0], j.gesto[1] + extra.gesto[1], j.gesto[2] * extra.gesto[2]] : extra.gesto;
  if (extra.toque) j.toque = extra.toque;
  if (extra.vista) { j.vista = extra.vista; delete j.gesto; }
  f.junto = j;
  if (!f.ocupado) proximo(div, f);
}
async function proximo(div, f) {
  const j = f.junto, w = div.clientWidth, h = div.clientHeight, nome = div.dataset.desenho;
  if (!div.isConnected || w < 40 || h < 40) { f.junto = null; return; }
  f.junto = null;
  f.ocupado = true;
  const alvo = nome === 'blocos' ? '#bl-titulo' : '[data-estado="resultado"]', antes = $(alvo)?.dataset.texto;
  const demora = setTimeout(() => { if ($(alvo) && div.isConnected) escreverBloco(alvo, 'Calculando…'); }, 300);
  try {
    const r = await pedir('desenho', { nome, w, h, opcoes: opcoesDe(nome), dados: dadosDe(nome), ...j });
    if (div.isConnected) pintar(div.firstElementChild, w, h, r.formas || r, D);
    if (div.isConnected && r.estado) nome === 'blocos' ? estadoDosBlocos(r.estado) : escreverEstado(r.estado);
  } catch (e) {
    avisar(`O desenho falhou: ${e.message}`, 'erro');
    if ($(alvo)) escreverBloco(alvo, antes || '&nbsp;');
  }
  clearTimeout(demora);
  f.ocupado = false;
  if (f.junto) requestAnimationFrame(() => proximo(div, f));
}
const desenharEntrada = nome => { const d = document.querySelector(`[data-desenho="${nome}"]`); if (d) desenhar(d); };
const redesenhar = () => document.querySelectorAll('[data-desenho]').forEach(d => desenhar(d));
const medidor = new ResizeObserver(es => es.forEach(e => desenhar(e.target)));

function ligarGestos(div) {
  const dedos = new Map();
  const centro = () => { const p = [...dedos.values()]; return [p.reduce((s, q) => s + q[0], 0) / p.length, p.reduce((s, q) => s + q[1], 0) / p.length, p.length > 1 ? Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]) : 0]; };
  let toque = null;
  div.addEventListener('pointerdown', e => { toque = dedos.size ? null : [e.clientX, e.clientY]; div.setPointerCapture(e.pointerId); dedos.set(e.pointerId, [e.clientX, e.clientY]); });
  div.addEventListener('pointermove', e => {
    if (!dedos.has(e.pointerId)) return;
    if (toque && Math.hypot(e.clientX - toque[0], e.clientY - toque[1]) > 5) toque = null;
    const a = centro();
    dedos.set(e.pointerId, [e.clientX, e.clientY]);
    const b = centro();
    desenhar(div, { gesto: dedos.size > 1 ? [0, 0, a[2] ? b[2] / a[2] : 1] : [b[0] - a[0], b[1] - a[1], 1] });
  });
  if (div.dataset.desenho === 'blocos') div.addEventListener('pointerup', () => {
    const r = div.getBoundingClientRect();
    if (toque) desenhar(div, { toque: [toque[0] - r.left, toque[1] - r.top] });
  });
  for (const t of ['pointerup', 'pointercancel']) div.addEventListener(t, e => dedos.delete(e.pointerId));
  div.addEventListener('wheel', e => { e.preventDefault(); desenhar(div, { gesto: [0, 0, Math.exp(-e.deltaY / 500)] }); }, { passive: false });
}
function mudarVista(k, v, e) {
  if (k === 'todas') { todas = v; return mostrar(true); }
  if (k === 'cortes') { vista.cortes = v; return mostrar(true); }
  if (k.startsWith('plano.')) {
    vista.planos[+k.slice(6)] = v;
    document.querySelector(`[data-valor-de="${k}"]`).textContent = metros(v);
    return redesenhar();
  }
  const [a, b] = k.split('.');
  if (a === 'blocos' && b !== 'cotas') encerrarFilme();     // mexer numa opção volta ao desenho parado
  vista[a][b] = k === 'blocos.vezes' ? +v : v;
  if (b === 'tipo' || b === 'mostrar_espraiamento') mostrar(true); else redesenhar();
  if (e.type !== 'range') document.querySelector(`[data-vista="${k}"]${e.type === 'radio' ? `[value="${v}"]` : ''}`)?.focus({ preventScroll: true });
}

// ------------------------------------------------------------------ memorial
let memorial = null, baixar = null, imagens = {};
const texto = (rotulo, k) => `<label class="campo sem-u">${esc(rotulo)}<input type="text" data-texto="projeto.documento.identificacao.${k}" value="${esc(E.projeto.documento.identificacao[k])}"></label>`;
const MEMORIAL = [
  () => !atual ? '<div class="falta"><p>Os dados mudaram depois do último cálculo. Processe para montar o memorial.</p><button class="ouro" data-acao="processar">Processar</button></div>' : `<div class="barra-mem"><button data-acao="exportar" data-valor="pdf"${baixar ? '' : ' hidden'}>Baixar PDF</button><button data-acao="exportar" data-valor="docx"${baixar ? '' : ' hidden'}>Baixar Word</button><span id="n-folhas">Montando as folhas…</span></div><div class="folhas"></div>`,
  () => `<div class="grade">${cartao('Projeto', Object.keys(D.rotulos).filter(k => !D.do_profissional.includes(k)).map(k => texto(D.rotulos[k], k)).join(''))}${cartao('Responsável técnico', D.do_profissional.map(k => texto(D.rotulos[k], k)).join('')
    + '<p>Campo em branco sai em amarelo no memorial. Data em branco: vale o dia da emissão. Os dados do responsável ficam guardados só neste navegador.</p>')}</div>`,
  () => {
    const d = E.projeto.documento;
    const c = (k, t) => `<label class="escolha"><input type="checkbox" data-acao="capitulo" data-valor="${k}"${d.retirados.includes(k) ? '' : ' checked'}>${esc(t)}</label>`;
    return `<div class="grade">${cartao('Capítulos', Object.entries(D.capitulos).map(([k, t]) => c(k, t)).join('') + marca(D.titulo_camadas, 'projeto.documento.tensoes_por_camada') + '<p>Introdução, dados de entrada e considerações finais, com os avisos, sempre entram.</p>')}
      ${cartao('Dados das etapas, em anexo', D.modulos.map(m => `<label class="escolha"><input type="checkbox" data-acao="enviarModulo" data-valor="${m}"${E.enviados.includes(m) ? ' checked' : ''}>${m}</label>`).join(''))}
      ${cartao('Formato', marca('Sumário', 'projeto.documento.sumario') + marca('Cada capítulo em folha nova', 'projeto.documento.capitulo_em_folha_nova') + marca('Pranchas A3 no fim (só no PDF)', 'projeto.documento.com_pranchas'))}</div>`;
  },
];
const montarMemorial = () => pedir('memorial', { documento: E.projeto.documento, enviados: D.modulos.filter(m => E.enviados.includes(m)) });
async function mostrarFolhas() {
  const c = $('.folhas');
  if (!c) return;
  memorial = memorial || await montarMemorial();
  if (!c.isConnected) return;
  const n = memorial.folhas.length;
  $('#n-folhas').textContent = `${n} folhas${memorial.em_branco ? `, ${memorial.em_branco} campos por preencher em Identificação` : ''}`;
  c.innerHTML = memorial.folhas.map(([w, h], i) => `<canvas data-folha="${i}" style="aspect-ratio:${w}/${h}" role="img" aria-label="Folha ${i + 1} de ${n}"></canvas>`).join('');
  const deste = memorial;
  const ver = new IntersectionObserver(es => es.forEach(async e => {
    if (!e.isIntersecting || deste !== memorial) return;
    ver.unobserve(e.target);
    const i = +e.target.dataset.folha, itens = JSON.parse(await chamar('folha', i));
    if (deste === memorial && e.target.isConnected) pintarFolha(e.target, e.target.clientWidth, memorial.folhas[i], itens, imagens);
  }), { root: $('#conteudo'), rootMargin: '600px' });
  c.querySelectorAll('canvas').forEach(x => ver.observe(x));
}

// ----------------------------------------------------------------- critérios
const doCriterio = c => ({ concreto: 'projeto.concreto', aco: 'projeto.aco', solo: 'projeto.solo', opcoes: 'projeto.opcoes', Q: 'casos.Q', W: 'casos.W' })[c.objeto] + `.${c.campo}`;
function situarCriterio(e, caminho) {
  const c = criterios().find(x => doCriterio(x) === caminho), v = pegar(caminho);
  const [t, k] = caminho in ruins ? ['valor inválido', 'pior'] : v === c.padrao ? ['padrão', ''] : c.seguro && (v - c.padrao) * c.seguro < 0
    ? [`menos seguro que o padrão ${comoTexto(+c.texto)}`, 'pior'] : [`alterado (padrão ${comoTexto(+c.texto)})`, 'mudou'];
  e.textContent = t;
  e.className = k;
}
const linhaCriterio = c => { const k = doCriterio(c); return `<label class="crit"><b>${c.rotulo}</b>${num(k, c.rotulo.replace(/<[^>]+>/g, ''), { menor: c.minimo, estrito: c.estrito, desligado: travado })}<span>${c.unidade}</span><small data-situacao="${k}"></small></label>`; };
function grupoCriterios(i, antes = '', depois_ = '') {
  const [titulo, cs] = D.grupos[i];
  const corpo = cs.map((c, j) => linhaCriterio(c) + (cs[j + 1]?.base === c.base ? '' : `<p class="origem">${c.base}</p>`)).join('');
  return cartao(titulo, antes + corpo + depois_);
}
const simNao = t => { const s = D.sim_nao[t]; return marca(s.rotulo, `projeto.opcoes.${s.campo}`, { desligado: travado }) + `<p class="origem">${s.base}</p>`; };
const fixo = (a, b) => `<div class="campo sem-u"><span style="color:inherit;font-size:inherit">${a}</span><span>${b}</span></div>`;
const CRITERIO = [
  () => cartao('Concreto e aço', lista('Concreto, f_ck [MPa]'.replace('f_ck', 'f<sub>ck</sub>'), 'projeto.concreto.fck', D.fck, { desligado: travado }) + lista('Agregado graúdo', 'projeto.concreto.agregado', D.agregados, { desligado: travado })
      + lista('Aço da sapata, f<sub>yk</sub> [MPa]', 'projeto.aco.fyk', D.fyk, { desligado: travado }) + campo('Cobrimento', 'c', 'projeto.cobrimento', 'cm', { fator: 100, estrito: true, desligado: travado }) + '<p class="sobra" id="materiais"></p>')
    + grupoCriterios(0)
    + cartao('Aço de cada elemento', fixo('Barras inferiores, direção X', 'principal: o aço da sapata') + fixo('Barras inferiores, direção Y', 'o mesmo da direção X')
      + lista('Arranques do pilar, f<sub>yk</sub> [MPa]', 'projeto.fyk_arranque', [['', 'igual à sapata'], ...D.fyk], { desligado: travado }) + fixo('Punção e cisalhamento', 'sem armadura transversal')
      + '<p>Na sapata as duas direções são principais: a NBR 6118:2023, 22.6.2, exige flexão calculada em ambas.</p>', 'larga'),
  () => grupoCriterios(1, `<label class="campo sem-u">Preencher pelo uso<select data-acao="uso"${travado ? ' disabled' : ''}><option value="">Escolher…</option>${Object.keys(D.psi_por_uso).map(u => `<option>${esc(u)}</option>`).join('')}</select></label>`)
    + cartao('Coeficientes das ações', D.gamas.map(([a, b]) => fixo(a, `${b.replace('.', ',')} (fixo nesta versão)`)).join('')),
  () => grupoCriterios(2),
  () => cartao('O que o programa verifica', D.verificacoes.map(([a, b, c]) => `<p style="margin:0 0 2px;color:inherit"><b>${a}</b></p><p style="margin:0;color:inherit">${b}</p><p class="origem">${c}</p>`).join('') + simNao('Punção'), 'larga')
    + cartao('Quando há armadura transversal', D.transversal.map(([a, b]) => `<p style="margin:0 0 10px;color:inherit"><b>${a}.</b> ${b}</p>`).join(''), 'larga'),
  () => grupoCriterios(3) + grupoCriterios(4, '', simNao('Armaduras')),
];
async function mostrarMateriais() {
  if (!$('#materiais')) return;
  const m = await pedir('materiais', montar());
  if ($('#materiais')) $('#materiais').innerHTML = [m.concreto, m.aco].filter(Boolean).join('\n');
}

// ------------------------------------------------------------------ pilarete
// Módulo à parte: não lê nem altera nada da sapata. O programa guarda o que foi digitado e
// devolve, a cada ação, tudo o que a página mostra.
let P = null, busca = {}, travadoPil = true;
const fechadoPil = k => P.fora.includes(k) || travadoPil && D.pilarete.travados.includes(k);
async function pilar(acao, dados = {}) {
  const antes = P;
  P = await pedir('pilarete', { acao, ...dados });
  E.pilarete = P.guardar;
  if (P.aviso) avisar(P.aviso, 'erro', false, 'pilarete');
  if (modulo !== 'pilarete' || !antes) return;
  situar();
  acompanharPilarete();
}
const abrirPilarete = () => pilar('abrir', { bloco: E.pilarete ?? null }).then(() => { if (modulo === 'pilarete') mostrar(true); });
function situarModulo(v) {
  const [selo, titulo, detalhe] = v.situacao;
  $('#situacao').innerHTML = `<b${selo === 'erro' ? ' style="color:#ff9e8f"' : ''}>${esc(titulo)}</b><span>${esc(detalhe)}</span>`;
}
const interrogacao = texto => texto ? `<button class="ajuda" data-acao="ajuda" data-valor="${esc(texto)}" aria-label="Ajuda" aria-expanded="false">?</button>` : '<span></span>';
// Um campo de módulo à parte. `de`: valor, se está fora, o atributo do dado, a ajuda e as opções.
function campoModulo(c, { v, fora, dado: nome, ajuda = c.ajuda, opcoes = c.opcoes, escolha }) {
  const off = fora ? ' disabled' : '', id = `${nome}-${c.chave}`, dado = `id="${id}" data-${nome}="${c.chave}"${off}`;
  const nota = c.nota ? `<p class="nota">${c.nota}</p>` : '';
  if (c.tipo === 'marca') return `<div class="campo pil"><label class="escolha"><input type="checkbox" ${dado}${v ? ' checked' : ''}>${c.nome}</label>${interrogacao(ajuda)}</div>${nota}`;
  if (c.tipo === 'pergunta') return `<div class="campo pil" role="radiogroup" aria-labelledby="${id}-n"><span id="${id}-n">${c.nome}</span><div class="par">${[['sim', 'Sim'], ['nao', 'Não']].map(([x, t]) =>
    `<label class="escolha"><input type="radio" name="${id}" value="${x}" data-${nome}="${c.chave}"${off}${v === x ? ' checked' : ''}>${t}</label>`).join('')}</div>${interrogacao(ajuda)}</div>${nota}`;
  const controle = c.tipo === 'lista'
    ? `<select ${dado}>${opcoesDaLista(opcoes, v, escolha)}</select>`
    : `<input type="text" ${dado} value="${esc(v)}" autocomplete="off"${c.tipo === 'texto' ? '' : ' inputmode="decimal" class="num"'}>`;
  return `<div class="campo pil t-${c.tipo}"><label for="${id}">${c.nome}</label>${controle}${interrogacao(ajuda)}</div>${nota}`;
}
// Sem opção vazia na lista, a primeira linha pede a escolha.
const opcoesDaLista = (opcoes, v, escolha) => (opcoes.some(([x]) => !x) ? '' : `<option value=""${v ? '' : ' selected'} disabled>${escolha}</option>`)
  + opcoes.map(([x, t]) => `<option value="${esc(x)}"${x === v ? ' selected' : ''}>${esc(t)}</option>`).join('');
const campoPilarete = c => campoModulo(c, { v: P.campos[c.chave], fora: fechadoPil(c.chave), dado: 'pil', escolha: D.pilarete.escolha });
const grupoPilarete = (pagina, titulo, antes = '', fim = '') => cartao(titulo, antes + D.pilarete.campos.filter(c => c.pagina === pagina && c.grupo === titulo).map(campoPilarete).join('') + fim);
const gruposDe = pagina => [...new Set(D.pilarete.campos.filter(c => c.pagina === pagina).map(c => c.grupo))];
const linhasDeBarras = () => P.barras.map((b, i) => `<tr><td>${i + 1}</td>${b.map((v, eixo) =>
  `<td><input type="text" inputmode="decimal" class="num" data-barra="${i}.${eixo}" value="${esc(v)}" autocomplete="off" aria-label="Barra ${i + 1}, posição na direção de ${'hb'[eixo]}"></td>`).join('')}<td><button data-acao="tirarBarra" data-valor="${i}" aria-label="Tirar a barra ${i + 1}">Tirar</button></td></tr>`).join('');
const opcoesPilarete = () => P.opcoes.length ? `<div class="rola"><table class="tabela"><thead><tr>${D.pilarete.colunas_das_opcoes.map(c => `<th>${c}</th>`).join('')}<th></th></tr></thead><tbody>${P.opcoes.map((o, i) =>
  `<tr>${o.map((v, k) => `<td data-t="${esc(D.pilarete.colunas_das_opcoes[k])}">${esc(v)}${!i && !k ? `<br><small>${D.pilarete.menor_area}</small>` : ''}</td>`).join('')}<td><button data-acao="usarOpcao" data-valor="${i}">Usar esta armadura</button></td></tr>`).join('')}</tbody></table></div><p>${D.pilarete.rodape}</p>`
  : `<p class="sobra${P.problema ? ' perigo' : ''}">${P.sem_opcoes}</p>`;
const COR_SITUACAO = { 'Atende': 'ok', 'Não atende': 'nao', 'Falta decidir': 'nao', 'Não verificado': 'talvez' };
const PILARETE = [
  () => `<div class="grade">${(g => [0, 1].map(lado => `<div class="coluna">${g.filter(t => lado === +['Esforços de cálculo', 'Ligação com a sapata', D.pilarete.grupo_do_cortante].includes(t)).map(t =>
    t === D.pilarete.grupo_travado ? grupoPilarete('Dados', t, `<div class="cadeado"><b>${travadoPil ? 'Travado' : 'Destravado: edição liberada'}</b><button data-acao="travaPilarete">${travadoPil ? 'Destravar para editar' : 'Travar'}</button></div>`)
    : t === D.pilarete.grupo_do_cortante ? grupoPilarete('Dados', t, '<p class="nota aviso" id="pil-cortante"></p>', `<p>${D.pilarete.estribos_a_90}.</p>`) : grupoPilarete('Dados', t)).join('')}</div>`).join(''))(gruposDe('Dados'))}</div>`,
  () => `<div class="grade">${cartao('Armaduras que atendem', `<div id="pil-opcoes"></div><details class="mais"><summary>${D.pilarete.criterios}</summary>${D.pilarete.busca.map(([k, nome, v]) =>
    `<label class="campo sem-u">${nome}<input type="text" data-busca="${k}" value="${esc(busca[k] ?? v)}"></label>`).join('')}</details>`, 'larga')}
    ${grupoPilarete('Armaduras', 'Barras', '', `<table class="entrada"><thead><tr><th>Barra</th><th>Posição na<br>direção de h (m)</th><th>Posição na<br>direção de b (m)</th><th></th></tr></thead><tbody id="pil-barras"></tbody></table>
      <p id="pil-posicoes"></p><div class="botoes"><button data-acao="porBarra">Acrescentar barra</button></div>`)}${grupoPilarete('Armaduras', 'Estribos')}</div>`,
  () => '<div id="pil-resultado"></div>',
  () => P.verificado ? paginaDes(tela('pilarete'), grupoOp('Legenda', '<ul class="legenda" id="pil-legenda"></ul>')) : `<div class="falta"><p>${D.pilarete.sem_desenho}</p></div>`,
];
function resultadoPilarete() {
  const r = P.resultado;
  if (!P.verificado) return r.titulo ? `<div class="grade">${cartao(r.titulo, `<p class="sobra" style="color:inherit">${r.texto}</p>`, 'larga')}</div>` : `<div class="falta"><p>${r.texto}</p></div>`;
  const linha = x => `<tr><td>${x.nome}${x.texto ? `<br><small>${x.texto}</small>` : ''}</td><td>${x.valor}</td><td>${x.limite}</td><td class="${COR_SITUACAO[x.situacao] || ''}">${x.situacao}</td></tr>`;
  const [chave, nome] = D.pilarete.aceite;
  return `<div class="veredito"><strong${r.atendido ? '' : ' class="nao"'}>${r.veredito}</strong></div>
    ${r.decidir ? `<div class="bloco pil-aceite"><label for="pil-aceite">${nome}</label><input type="text" id="pil-aceite" data-chave="${chave}"><button data-acao="aceitar">Aceitar e verificar</button></div>` : ''}
    <div class="bloco"><div class="rola"><table class="tabela" id="pil-tabela"><thead><tr>${D.pilarete.colunas_do_resultado.map(c => `<th>${c}</th>`).join('')}</tr></thead><tbody>${r.linhas.map(linha).join('')}</tbody></table></div>
    ${r.destaques.map(t => `<p class="nota aviso">${t}</p>`).join('')}${r.notas.map(t => `<p class="nota">${t}</p>`).join('')}</div>
    <div class="bloco"><h2>Memorial do pilarete</h2><div class="botoes"><button data-acao="copiarMemorial">Copiar</button><button data-acao="salvarMemorial"${baixar ? '' : ' hidden'}>Salvar</button></div><pre class="memorial-texto">${r.memorial}</pre></div>`;
}
// Leva à página aberta o que o programa devolveu. O campo em que se está digitando não muda.
function acompanharCampos(nome, valores, fora) {
  document.querySelectorAll(`[data-${nome}]`).forEach(e => {
    const v = valores[e.dataset[nome]];
    e.disabled = fora(e.dataset[nome]);
    if (e.type === 'radio') e.checked = e.value === v; else if (e.type === 'checkbox') e.checked = !!v;
    else if (e !== document.activeElement && e.value !== v) e.value = v;
  });
}
const escreverSeMudou = tudo => (id, html) => { const e = $(id); if (e && (tudo || e.dataset.html !== html)) { e.innerHTML = html; e.dataset.html = html; return e; } };
const linhasDaLegenda = l => l.map(([cor, t]) => `<li><i style="background:${esc(cor)}"></i>${esc(t)}</li>`).join('');
function acompanharPilarete(tudo) {
  acompanharCampos('pil', P.campos, fechadoPil);
  const por_ = escreverSeMudou(tudo);
  por_('#pil-cortante', P.do_cortante || '&nbsp;');
  por_('#pil-opcoes', opcoesPilarete());
  por_('#pil-posicoes', esc(P.das_posicoes));
  por_('#pil-resultado', resultadoPilarete());
  if (P.verificado) por_('#pil-legenda', linhasDaLegenda(P.resultado.legenda));
  const corpo = $('#pil-barras');
  if (corpo && !corpo.contains(document.activeElement?.closest?.('input'))) corpo.innerHTML = linhasDeBarras();
}
async function agirNoPilarete(acao, dados, pag) {
  // Com torção a escolha leva alguns segundos no navegador: diz que está trabalhando.
  const botoes = [$('#b-calcular'), $('#b-escolher')], espera = acao === 'escolher' ? 'Procurando armaduras…' : 'Verificando…';
  avisar(espera, '', false, 'pilarete');
  botoes.forEach(b => { b.disabled = true; });
  try { await pilar(acao, dados); } catch (e) { return avisar(`A conta não terminou, e nada foi verificado: ${e.message}`, 'erro', false, 'pilarete'); } finally {
    botoes.forEach(b => { b.disabled = false; });
    if (recados.pilarete[0] === espera) avisar('', '', false, 'pilarete');
  }
  if (modulo !== 'pilarete') return;
  pagina.pilarete = pag;
  mostrar();
}
const verificarPilarete = () => agirNoPilarete('verificar', {}, pagina.pilarete === 3 && P.verificado ? 3 : 2);
const escolherArmaduras = () => agirNoPilarete('escolher', { busca: Object.fromEntries(D.pilarete.busca.map(([k, , v]) => [k, busca[k] ?? v])) }, 1);
// -------------------------------------------------------------- melhoramento
// Lê a sapata do último Processar e não muda nada nela.
let M = null;
async function melhorar(acao, dados = {}) {
  const antes = M;
  M = await pedir('melhoramento', { acao, em_dia: atual, ...dados });
  E.melhoramento = M.guardar;
  if (M.aviso) avisar(M.aviso, 'erro', false, 'melhoramento');
  if ($('#do-melhoramento')) $('#do-melhoramento').textContent = M.linha;
  if (modulo !== 'melhoramento' || !antes) return;
  situar();
  acompanharMelhoramento(antes.camadas.length !== M.camadas.length);
}
const abrirMelhoramento = () => melhorar('abrir', { bloco: E.melhoramento ?? null }).then(() => { if (modulo === 'melhoramento') mostrar(true); });
const foraDoMel = k => M.fora.includes(k);
const campoMel = c => campoModulo(c, { v: M.campos[c.chave], fora: foraDoMel(c.chave), dado: 'mel', ajuda: M.ajudas[c.chave], opcoes: c.chave === 'lado' ? c.opcoes.filter(([k]) => M.lados.includes(k)) : c.opcoes, escolha: D.melhoramento.escolha });
const grupoMel = titulo => D.melhoramento.campos.filter(c => c.grupo === titulo).map(campoMel).join('');
function linhasDeCamadas() {
  const celula = (c, i, [chave, nome]) => {
    const off = foraDoMel('camadas') || foraDoMel(`camadas.${chave}`) ? ' disabled' : '', dado = `data-camada="${i}.${chave}"${off} aria-label="Camada ${i + 1}, ${esc(nome.replace(/<[^>]+>/g, ''))}"`;
    if (chave !== 'tipo') return `<input type="text" inputmode="decimal" class="num" ${dado} value="${esc(c[chave])}" autocomplete="off">`;
    return i ? `<select ${dado}>${opcoesDaLista(D.melhoramento.tipos, c.tipo, D.melhoramento.escolha)}</select>` : `<span class="lastro">${D.melhoramento.lastro} ${interrogacao(D.melhoramento.do_lastro)}</span>`;
  };
  return M.camadas.map((c, i) => `<tr>${D.melhoramento.colunas.map(k => `<td><small aria-hidden="true">${k[1]}</small>${celula(c, i, k)}</td>`).join('')}<td>${i ? `<button data-acao="tirarMelhoramento" data-valor="${i}" aria-label="Tirar a camada ${i + 1}"${foraDoMel('camadas') ? ' disabled' : ''}>Tirar</button>` : ''}</td></tr>`).join('');
}
const tabelaMel = (colunas, linhas, situacao) => `<div class="rola"><table class="tabela"><thead><tr>${colunas.map(c => `<th>${c}</th>`).join('')}</tr></thead><tbody>${linhas.map(l =>
  `<tr>${l.map((v, k) => `<td${situacao && k === l.length - 1 ? ` class="${v.startsWith('NÃO ATENDE') ? 'nao' : v === 'ATENDE' ? 'ok' : 'talvez'}"` : ''}>${v}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
function resultadoMel() {
  const r = M.resultado, d = D.melhoramento;
  if (!M.calculado) return `<div class="falta"><p class="sobra${r.problema ? ' nota aviso' : ''}">${r.texto}</p></div>`;
  return `<div class="veredito"><strong${r.reprovado ? ' class="nao"' : ''}>${r.veredito}</strong></div>
    <div class="bloco">${r.falhas.map(t => `<p class="nota perigo">${t}</p>`).join('')}${[r.falta, ...r.avisos].filter(Boolean).map(t => `<p class="nota aviso">${t}</p>`).join('')}</div>
    ${r.topos.length ? `<div class="bloco"><h2>Tensões ${interrogacao(r.comparacoes)}</h2>${tabelaMel(r.colunas_dos_topos, r.topos, true)}</div>
    <div class="bloco"><h2>Escavação</h2><p>${r.folga}</p>${tabelaMel(d.colunas_dos_volumes, r.volumes)}</div>` : ''}
    ${r.cunha.length ? `<div class="bloco"><h2>Cunha de solo</h2>${r.da_cunha.map(t => `<p class="nota">${t}</p>`).join('')}${tabelaMel(d.colunas_da_cunha, r.cunha, true)}</div>` : ''}
    <div class="bloco"><p class="nota aviso">${r.nao_verificado}</p></div>
    <div class="bloco"><h2>Memorial do melhoramento</h2><div class="botoes"><button data-acao="copiarMemorial">Copiar</button><button data-acao="salvarMemorial"${baixar ? '' : ' hidden'}>Salvar</button></div><pre class="memorial-texto">${r.memorial}</pre></div>`;
}
const MELHORAMENTO = [
  () => `<div class="grade">${cartao('Camadas sob a sapata', `<div class="estreito">${grupoMel('Camadas sob a sapata')}</div><div class="rola"><table class="entrada" id="mel-tabela"><thead><tr>${D.melhoramento.colunas.map(([, n]) => `<th>${n}</th>`).join('')}<th></th></tr></thead><tbody id="mel-camadas"></tbody></table></div>
      <div class="botoes"><button data-acao="porMelhoramento" data-mel-camadas>Acrescentar camada</button></div>`, 'larga')}
    ${cartao('Solo natural e espalhamento', grupoMel('Solo natural e espalhamento') + '<p class="nota aviso uma" id="mel-fonte"></p>')}${cartao('Escavação e espaço', grupoMel('Escavação e espaço'))}
    ${cartao('Espessura mínima', '<div class="botoes"><button data-acao="espessura" data-mel-camadas>Espessura mínima</button><button data-acao="usarEspessura" id="mel-usar">Usar</button></div><p id="mel-espessura"></p>', 'larga')}</div>`,
  () => `<div class="grade">${cartao('Cunha de solo', grupoMel('Cunha de solo'))}${cartao('Peso da cunha a favor', grupoMel('Peso da cunha a favor') + `<p>${D.melhoramento.das_declaracoes}</p>`)}</div>`,
  () => '<div id="mel-resultado"></div>',
  () => M.calculado ? paginaDes(tela('melhoramento'), grupoOp('Corte', ['x', 'y'].map(v => `<label class="escolha"><input type="radio" name="eixo" value="${v}" data-vista="melhoramento.eixo"${vista.melhoramento.eixo === v ? ' checked' : ''}>Em ${v}</label>`).join('')) + grupoOp('Legenda', '<ul class="legenda" id="mel-legenda"></ul>')) : `<div class="falta"><p>${D.melhoramento.sem_desenho}</p></div>`,
];
function acompanharMelhoramento(tudo) {
  acompanharCampos('mel', M.campos, foraDoMel);
  const por_ = escreverSeMudou(tudo), lado = $('#mel-lado');
  if (lado && lado.dataset.lados !== M.lados.join()) {
    const c = D.melhoramento.campos.find(x => x.chave === 'lado');
    lado.innerHTML = opcoesDaLista(c.opcoes.filter(([k]) => M.lados.includes(k)), M.campos.lado, D.melhoramento.escolha);
    lado.dataset.lados = M.lados.join();
  }
  const espaco = $('#mel-espaco_livre-n')?.parentElement.querySelector('.ajuda');
  if (espaco) espaco.dataset.valor = M.ajudas.espaco_livre;
  por_('#mel-fonte', M.sem_fonte || '&nbsp;');
  por_('#mel-espessura', M.da_espessura);
  $('#mel-espessura')?.classList.toggle('perigo', M.problema_da_espessura);
  por_('#mel-resultado', resultadoMel());
  if (M.calculado) por_('#mel-legenda', linhasDaLegenda(M.resultado.legenda));
  const corpo = $('#mel-camadas');
  if (corpo && (tudo || !corpo.children.length)) corpo.innerHTML = linhasDeCamadas();
  else if (corpo) corpo.querySelectorAll('[data-camada]').forEach(e => {
    const [i, k] = e.dataset.camada.split('.');
    e.disabled = foraDoMel('camadas') || foraDoMel(`camadas.${k}`);
    if (e !== document.activeElement && e.value !== M.camadas[i][k]) e.value = M.camadas[i][k];
  });
  document.querySelectorAll('[data-mel-camadas], [data-acao=tirarMelhoramento]').forEach(b => { b.disabled = foraDoMel('camadas'); });
  if ($('#mel-usar')) $('#mel-usar').disabled = !M.pode_usar;
}
async function calcularMelhoramento() {
  avisar('Calculando…', '', false, 'melhoramento');
  try { await melhorar('calcular'); } catch (e) { return avisar(`A conta não terminou: ${e.message}`, 'erro', false, 'melhoramento'); }
  avisar('', '', false, 'melhoramento');
  if (modulo !== 'melhoramento') return;
  pagina.melhoramento = pagina.melhoramento === 3 && M.calculado ? 3 : 2;
  mostrar();
}
function fecharAjuda() {
  $('#ajuda').hidden = true;
  document.querySelectorAll('.ajuda[aria-expanded=true]').forEach(b => b.setAttribute('aria-expanded', 'false'));
}
document.addEventListener('click', ev => { if (!ev.target.closest('.ajuda, #ajuda')) fecharAjuda(); });
document.addEventListener('keydown', ev => { if (ev.key === 'Escape') fecharAjuda(); });
document.addEventListener('scroll', fecharAjuda, true);

// --------------------------------------------------------------------- ações
const doModulo = () => modulo === 'pilarete' ? P : M;
const ACOES = {
  ajuda(html, b) {
    const era = b.getAttribute('aria-expanded') === 'true', a = $('#ajuda');
    fecharAjuda();
    if (era) return;
    b.setAttribute('aria-expanded', 'true');
    a.innerHTML = html;
    a.hidden = false;
    const r = b.getBoundingClientRect(), w = a.offsetWidth, h = a.offsetHeight;
    a.style.left = `${Math.max(8, Math.min(r.right + 6, innerWidth - w - 8))}px`;
    a.style.top = `${Math.max(8, r.right + 6 + w > innerWidth - 8 && r.bottom + 6 + h < innerHeight ? r.bottom + 6 : Math.min(r.top, innerHeight - h - 8))}px`;
  },
  async travaPilarete() {
    if (travadoPil && !await perguntar(`<h2>Destravar coeficientes</h2>${esc(D.pilarete.destravar)}`, 'Destravar')) return;
    travadoPil = !travadoPil;
    mostrar(true);
  },
  porBarra() { return pilar('por_barra'); },
  tirarBarra(i) { return pilar('tirar_barra', { barra: +i }); },
  usarOpcao(i) { return agirNoPilarete('usar', { indice: +i }, 2); },
  async aceitar() {
    const e = $('#pil-aceite');
    await pedir('pilarete', { acao: 'mudar', chave: e.dataset.chave, valor: e.value });
    return verificarPilarete();
  },
  async copiarMemorial() {
    try { await navigator.clipboard.writeText(doModulo().resultado.texto_do_memorial); avisar('Memorial copiado', 'ok'); } catch {
      getSelection().selectAllChildren($('.memorial-texto'));
      avisar(document.execCommand('copy') ? 'Memorial copiado' : 'O texto está selecionado: use Copiar do navegador.', 'ok');
    }
  },
  salvarMemorial() { return salvar(`memorial do ${modulo}.txt`, doModulo().resultado.texto_do_memorial); },
  porMelhoramento() { return melhorar('acrescentar'); },
  tirarMelhoramento(i) { return melhorar('tirar', { camada: +i }); },
  espessura() { return melhorar('procurar'); },
  usarEspessura() { return melhorar('usar'); },
  modulo(m) { modulo = m; travadoPil = true; mostrar(); situar(); },
  pagina(i) { pagina[modulo] = +i; travadoPil = true; mostrar(); },
  modo(v) { E.imposta = v === 'sim'; mudou(); mostrar(true); },
  copiarGeometria() {
    const { a, b, h, h0 } = E.automatico.geometria;
    E.medidas = { a, b, h, h0 };
    for (const k of 'a b h h0'.split(' ')) delete ruins[`medidas.${k}`];
    E.imposta = true;
    mudou();
    mostrar(true);
  },
  copiarArmadura(d) {
    const { phi_mm, n_barras } = E.automatico.armaduras[d];
    E.arranjo[d] = { impor: true, phi_mm, n_barras, espacamento: null };
    for (const k of ['n_barras', 'espacamento']) delete ruins[`arranjo.${d}.${k}`];
    mudou();
    mostrar(true);
  },
  porCamada() {
    const s = E.projeto.solo;
    s.perfil ??= { camadas: [], nivel_agua: null };
    s.perfil.camadas.push({ nome: `Camada ${s.perfil.camadas.length + 1}`, espessura: 2, tipo: 'granular', gamma_nat: 18, gamma_sat: 20, phi: 28, coesao: 0, nspt: null });
    mostrar(true);
    mudou();
    derivar();
  },
  tirarCamada(i) {
    const s = E.projeto.solo;
    s.perfil.camadas.splice(+i, 1);
    for (const k of Object.keys(ruins)) if (k.startsWith('projeto.solo.perfil')) delete ruins[k];
    if (!s.perfil.camadas.length) s.perfil = null;
    mostrar(true);
    mudou();
    derivar();
  },
  rodar() {
    if (filme.roda) return pararFilme();
    const descendo = vista.blocos.animar === 'espalhamento', ordem = descendo ? [] : noFilme();
    if (filme.acabou || ordem.join('|') !== filme.ordem.join('|') || descendo !== filme.descendo) filme.segundos = 0;
    if (descendo) vista.blocos.grandeza = 'dsigma';
    filme = { ...filme, ordem, descendo, acabou: false, roda: true, desde: performance.now() - filme.segundos * 1000 };
    situarFilme();
    rodarFilme();
  },
  abrirDosBlocos(_, b) {
    vista.blocos.aberto = !vista.blocos.aberto;
    $('#bl-abre').hidden = !vista.blocos.aberto;
    b.setAttribute('aria-expanded', vista.blocos.aberto);
  },
  recolher(_, b) {
    vista.recolhidas = !vista.recolhidas;
    $('.pagina-des').classList.toggle('recolhida', vista.recolhidas);
    b.setAttribute('aria-expanded', !vista.recolhidas);
  },
  processar() { calcular(); },
  camera(v) { document.querySelectorAll('.tela.gira').forEach(d => desenhar(d, { vista: v })); },
  centrar() { vista.planos = [0, 0]; mostrar(true); },
  async trava() {
    if (travado && !await perguntar(`<h2>Destravar critérios</h2>${esc(D.aviso_destravar)}`, 'Destravar')) return;
    travado = !travado;
    mostrar(true);
  },
  padroes() {
    for (const c of criterios()) { por(doCriterio(c), c.padrao); delete ruins[doCriterio(c)]; }
    for (const s of Object.values(D.sim_nao)) por(`projeto.opcoes.${s.campo}`, s.padrao);
    mudou();
    mostrar(true);
  },
  uso() { },
  capitulo(k, e) {
    const d = E.projeto.documento;
    d.retirados = e.checked ? d.retirados.filter(x => x !== k) : [...d.retirados, k];
    memorial = null;
  },
  enviarModulo(m, e) { E.enviados = e.checked ? [...E.enviados, m] : E.enviados.filter(x => x !== m); memorial = null; },
  async exportar(tipo, b) {
    if (!atual) {
      if (!await perguntar('<h2>Resultado desatualizado</h2>Os dados mudaram depois do último cálculo. Processar agora e exportar?', 'Processar e exportar')) return;
      await calcular();
      if (!atual) return;
      b = $(`[data-acao="exportar"][data-valor="${tipo}"]`);
    }
    b.disabled = true;
    const rotulo = b.textContent;
    b.textContent = 'Gerando…';
    try {
      memorial = memorial || await montarMemorial();
      const nome = `${memorial.arquivo}.${tipo}`;
      await salvar(nome, await chamar('arquivo', tipo));
    } catch (e) { avisar(`Não foi possível gerar o arquivo: ${e.message}`, 'erro'); }
    b.disabled = false;
    b.textContent = rotulo;
  },
};
document.addEventListener('change', ev => {
  if (ev.target.dataset.acao !== 'uso' || !ev.target.value) return;
  D.psi_por_uso[ev.target.value].forEach((v, i) => { E.casos.Q[`psi${i}`] = v; delete ruins[`casos.Q.psi${i}`]; });
  mudou();
  mostrar(true);
});
async function salvar(filename, data) {
  try { await baixar.save({ filename, data }); avisar(atual ? `${filename} salvo` : `${filename} salvo. ${FALTA_PROCESSAR()}`, atual ? 'ok' : 'alerta'); } catch (e) {
    if (e.code !== 'declined') avisar(e.code === 'rate_limited' ? 'Já há um arquivo esperando confirmação.' : 'Este navegador não deixou salvar o arquivo.', 'erro');
  }
}
function perguntar(html, sim) {
  const d = $('#dialogo');
  $('#d-texto').innerHTML = html;
  $('#d-sim').textContent = sim || 'Fechar';
  $('#d-nao').hidden = !sim;
  d.showModal();
  d.scrollTop = 0;
  return new Promise(ok => {
    const fim = v => { d.onclose = null; d.close(); ok(v); };
    $('#d-sim').onclick = () => fim(true);
    $('#d-nao').onclick = () => fim(false);
    d.onclose = () => ok(false);
  });
}
// O brasão do papel timbrado tem fundo branco: tira só o branco de fora do escudo.
function semFundo(img) {
  const t = document.createElement('canvas'), w = t.width = img.naturalWidth, h = t.height = img.naturalHeight, c = t.getContext('2d');
  c.drawImage(img, 0, 0);
  const d = c.getImageData(0, 0, w, h), p = d.data, resto = [0, w - 1, (h - 1) * w, h * w - 1];
  while (resto.length) {
    const i = resto.pop(), k = i * 4;
    if (!p[k + 3] || p[k + 2] < 170) continue;
    p[k + 3] = 0;
    if (i % w) resto.push(i - 1);
    if (i % w < w - 1) resto.push(i + 1);
    if (i >= w) resto.push(i - w);
    if (i < (h - 1) * w) resto.push(i + w);
  }
  c.putImageData(d, 0, 0);
  return t.toDataURL();
}
const avisoSoloEspecial = () => perguntar('<h2>Solo especial</h2>A NBR 6122, itens 7.5.2 e 7.5.3, exige tratamento específico da fundação (alívio de pressão, controle de umidade, radier ou estaca). Este programa não dimensiona esse caso. Não use o resultado como fundação final.');

// ---------------------------------------------------------------------- tela
function ligarCopias() {
  document.querySelectorAll('[data-copia]').forEach(b => { b.disabled = !E.automatico; b.title = E.automatico ? '' : 'Rode primeiro um cálculo automático'; });
}
function mostrar(mesma) {
  const c = $('#conteudo'), rolagem = mesma ? c.scrollTop : 0, lado = mesma ? document.querySelector('.opcoes')?.scrollTop : 0;
  const ativo = mesma && document.activeElement?.dataset?.marca;
  document.querySelectorAll('#modulos button').forEach(b => b.dataset.valor === modulo ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current'));
  const nele = A_PARTE.includes(modulo), noPilarete = modulo === 'pilarete';
  $('#titulo').textContent = NOMES[modulo];
  $('#b-calcular').textContent = noPilarete ? 'Verificar pilarete' : nele ? 'Calcular melhoramento' : 'Processar';
  $('#b-escolher').hidden = !noPilarete;
  $('#tarja').hidden = !nele;
  if (nele) $('#tarja').innerHTML = `<span>${D[modulo].faixa}</span>${interrogacao(D[modulo].sobre)}`;
  $('#b-exemplo').disabled = nele;       // o exemplo é da sapata
  mostrarRecado();
  fecharAjuda();
  const ps = PAGINAS[modulo];
  $('#paginas').innerHTML = Array.isArray(ps) ? ps.map((p, i) => `<button role="tab" aria-selected="${pagina[modulo] === i}" data-acao="pagina" data-valor="${i}">${esc(p)}</button>`).join('') : `<p>${ps}</p>`;
  if (!mesma) $('#paginas [aria-selected=true]')?.scrollIntoView({ block: 'nearest', inline: 'center' });
  botaoEnviar();
  marcarVencido();
  medidor.disconnect();
  c.innerHTML = DE_RESULTADO.includes(modulo) && !R ? '<div class="falta"><p>Ainda não há resultado. Confira os dados e toque em Processar.</p><button class="ouro" data-acao="processar">Processar</button></div>' : TELAS[modulo]();
  c.scrollTop = rolagem;
  if (lado) document.querySelector('.opcoes').scrollTop = lado;
  if (ativo) document.querySelector(`[data-marca="${ativo}"]`)?.focus({ preventScroll: true });
  c.querySelectorAll('[data-desenho]').forEach(d => medidor.observe(d));
  c.querySelectorAll('.gira').forEach(ligarGestos);
  c.querySelectorAll('[data-situacao]').forEach(s => situarCriterio(s, s.dataset.situacao));
  ligarCopias();
  mostrarMateriais();
  if (noPilarete) acompanharPilarete(true); else if (nele) acompanharMelhoramento(true);
  if (modulo === 'memorial' && pagina.memorial === 0 && R) mostrarFolhas().catch(e => { $('#n-folhas').textContent = `O memorial falhou: ${e.message}`; });
}
function botaoEnviar() {
  const b = $('#b-enviar'), nome = NOMES[modulo], serve = D.modulos.includes(nome), foi = E.enviados.includes(nome);
  b.style.display = serve ? '' : 'none';
  b.className = foi ? 'feito' : '';
  b.textContent = foi ? '✓ No memorial' : 'Enviar ao memorial';
  b.setAttribute('aria-pressed', foi);
}

$('#b-enviar').onclick = () => { ACOES.enviarModulo(NOMES[modulo], { checked: !E.enviados.includes(NOMES[modulo]) }); botaoEnviar(); };
$('#b-calcular').onclick = () => modulo === 'pilarete' ? verificarPilarete() : modulo === 'melhoramento' ? calcularMelhoramento() : calcular();
$('#b-escolher').onclick = escolherArmaduras;
document.addEventListener('toggle', ev => { if (ev.target.matches?.('.mais')) vista.mais = ev.target.open; }, true);
$('#b-escopo').onclick = () => perguntar(`<h2>Escopo do programa</h2>${D.aviso_completo}\n\nO cálculo roda em Python dentro do navegador, com o Pyodide (licença MPL 2.0) e a biblioteca padrão do Python (licença PSF). Nada do que você digita sai deste aparelho.`);
$('#b-exemplo').onclick = async () => { if (await perguntar('<h2>Carregar o exemplo</h2>Base de um pórtico metálico, com sapata, pilarete e melhoramento do solo preenchidos. Os dados digitados serão trocados.', 'Carregar')) { trocarProjeto(structuredClone(D.exemplo_completo)); } };
$('#b-abrir').onclick = () => $('#arquivo').click();
$('#arquivo').onchange = async ev => {
  const f = ev.target.files[0];
  ev.target.value = '';
  if (!f) return;
  const r = JSON.parse(await chamar('abrir', await f.text()));
  if (r.erro) return avisar(r.erro, 'erro');
  await trocarProjeto({ pilarete: null, melhoramento: null, ...r.projeto });
};
$('#b-salvar').onclick = async () => {
  if (faltas().length) return avisar('Corrija os campos em vermelho antes de salvar.', 'erro');
  const obra = E.projeto.documento.identificacao.obra.trim().replace(/[\\/:*?"<>|]/g, '-');
  await salvar(`${obra || 'projeto'}.s7proj.json`, JSON.stringify({ ...montar(), ...Object.fromEntries(A_PARTE.filter(m => E[m]).map(m => [m, E[m]])) }, null, 2));
};

async function comecar(guardado) {
  $('#modulos').innerHTML = Object.keys(NOMES).map(m => `<button data-acao="modulo" data-valor="${m}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">${ICONES[m]}</svg>${NOMES[m]}</button>`).join('');
  try { D = await abrirPrograma(); } catch (e) { return falhou(e.message); }
  $('#aviso').textContent = D.aviso;
  PAGINAS.criterios = D.paginas_criterios;
  pagina = { resultados: 0, geotecnia: 0, desenhos: 0, memorial: 0, criterios: 0, pilarete: 0, melhoramento: 0 };
  for (const m of A_PARTE) PAGINAS[m] = D[m].paginas;
  for (const [k, v] of Object.entries(D.imagens)) { imagens[k] = new Image(); imagens[k].src = `data:image/png;base64,${v}`; }
  await Promise.all(Object.values(imagens).map(i => i.decode()));
  $('#brasao').src = semFundo(imagens.brasao);
  receber(structuredClone(D.exemplo));
  E.especial = { expansivo: false, colapsivel: false };
  if (guardado?.E) {
    ({ E, modulo, ruins } = guardado);
    // O que foi guardado por uma versão anterior pode não ter todas as opções.
    for (const k in vista) if (k in guardado.vista) vista[k] = vista[k]?.constructor === Object ? { ...vista[k], ...guardado.vista[k] } : guardado.vista[k];
    for (const k in pagina) if (guardado.pagina[k] < PAGINAS[k].length) pagina[k] = guardado.pagina[k];
  }
  await pilar('abrir', { bloco: E.pilarete ?? null });
  await melhorar('abrir', { bloco: E.melhoramento ?? null });
  $('#carga').hidden = true;
  mostrar();
  situar();
  window.claude?.hot?.snapshot?.(() => ({ E, modulo, pagina, vista, ruins }));
  baixar = await (window.claude?.use?.('downloads') ?? null);
  $('#b-salvar').hidden = !baixar;
  if (modulo === 'memorial') mostrar(true);
}
$('#b-salvar').hidden = true;
const quente = window.claude?.hot;
quente?.ready ? quente.ready(comecar) : comecar(quente?.data);
