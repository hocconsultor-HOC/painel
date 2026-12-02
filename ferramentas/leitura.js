/* Site só de visualização do Painel Dominion.
   Faz o papel do ambiente do Claude (dash.draw, dash.calc, dash.data e claude.use('db')) só para leitura:
   os dados vêm de window.__HC_DS e window.__HC_DOCS, abertos pela senha na página de entrada. Nada é gravado. */
(function () {
  const draws = {}, calcs = {};
  const DS = Object.assign({}, window.__HC_DS || {});
  const DOCS = window.__HC_DOCS || {};
  /* como no painel do Claude: listas e objetos dentro de uma linha chegam como texto JSON */
  Object.keys(DS).forEach((k) => {
    if (!Array.isArray(DS[k])) return;
    DS[k] = DS[k].map((row) => {
      if (!row || typeof row !== 'object') return row;
      const o = {}; Object.keys(row).forEach((c) => { const v = row[c]; o[c] = v !== null && typeof v === 'object' ? JSON.stringify(v) : v; }); return o;
    });
  });
  const roda = (el, nome) => { const f = draws[nome]; if (!f) return; try { f(el); } catch (e) { console.error('[painel] ' + nome + ': ' + (e && e.message)); } };
  const rodarTudo = () => document.querySelectorAll('[data-draw]').forEach((el) => roda(el, el.dataset.draw));
  window.dash = {
    draw(nome, fn) {
      if (typeof fn === 'function') { draws[nome] = fn; return; }
      document.querySelectorAll('[data-draw="' + nome + '"]').forEach((el) => roda(el, nome));
    },
    calc(nome, def) { calcs[nome] = def; },
    data(id) {
      const c = calcs[id];
      if (c) {
        try { return { status: 'ok', data: c.fn(...(c.inputs || []).map((i) => DS[i] || [])) }; }
        catch (e) { console.error('[painel] cálculo ' + id + ': ' + (e && e.message)); return { status: 'error' }; }
      }
      return DS[id] ? { status: 'ok', data: DS[id] } : { status: 'error' };
    },
    setLink() {}
  };
  const negado = () => Promise.reject(Object.assign(new Error('somente visualização: para marcar ou salvar, use o painel no Claude'), { code: 'somente-leitura' }));
  const db = {
    doc: (p) => ({ get: async () => ({ exists: Object.prototype.hasOwnProperty.call(DOCS, p), data: () => DOCS[p] }), set: negado, update: negado, delete: negado })
  };
  window.claude = { use: async (n) => (n === 'db' ? db : null) };
  window.__hcRodar = rodarTudo;

  /* ao trocar de aba ou de seção, redesenha (os gráficos precisam da largura visível) */
  document.addEventListener('click', (e) => {
    if (e.target && e.target.closest && e.target.closest('.hc-navbtn, [data-ctab], #btn-colapsar')) setTimeout(rodarTudo, 30);
  });
  let t = null;
  window.addEventListener('resize', () => {
    clearTimeout(t);
    t = setTimeout(() => document.querySelectorAll('.hc-sec:not([hidden]) .hc-chart[data-draw]').forEach((el) => roda(el, el.dataset.draw)), 200);
  });

  /* modo leitura: campos e botões que gravariam ficam só para ver */
  const ajustar = () => {
    const p = document.getElementById('painel'); if (!p) return;
    p.classList.add('hc-leitura');
    document.querySelectorAll('[data-irpf-campo]').forEach((i) => { i.readOnly = true; i.tabIndex = -1; });
    const f = document.getElementById('foto-perfil'); if (f) { f.title = 'Henrique Costa'; f.tabIndex = -1; }
    document.querySelectorAll('#nao-salvo').forEach((x) => { x.hidden = true; });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ajustar); else ajustar();
})();
