/* Mapa da Rede de Mulheres Pesquisadoras de Futebol, v0
 * Lê data/pesquisadoras.json (gerado pelo pipeline) e monta mapa, filtros, perfil e trajetórias.
 */
(() => {
  "use strict";

  // As 14 opções do formulário; áreas fora delas aparecem só no perfil
  const AREAS_FILTRO = [
    "Educação Física / Ciências do Esporte / Fisioterapia", "Comunicação", "História", "Ciências Sociais",
    "Letras / Linguística", "Direito", "Psicologia", "Geografia", "Pedagogia / Educação", "Artes",
    "Biblioteconomia, Patrimônio, Memória e Museologia", "Relações Internacionais",
    "Exatas / Tecnologia / Engenharias", "Economia / Administração / Marketing / Turismo",
  ];
  const ORDEM_ESCOLARIDADE = [
    "Graduação em andamento", "Graduação completa", "Especialização (pós-graduação lato sensu)",
    "Mestrado em andamento", "Mestrado completo", "Doutorado em andamento", "Doutorado completo", "Pós-doutorado",
  ];
  const NIVEIS = [["graduacao", "Graduação"], ["mestrado", "Mestrado"], ["doutorado", "Doutorado"], ["posdoc", "Pós-doutorado"]];
  const BRASIL = [[-33.8, -74.0], [5.3, -34.7]];

  const estado = {
    pessoas: [], porId: new Map(), busca: "", buscaTema: "", temasAbertos: false, selecionada: null,
    filtros: { area: new Set(), tema: new Set(), grupo: new Set(), escolaridade: new Set(), regiao: new Set() },
  };

  // Utilidades ---------------------------------------------------------------------------
  const $ = (s) => document.querySelector(s);
  const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const semAcento = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const iniciais = (nome) => nome.split(/\s+/).filter(Boolean).map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  const comCoord = (locais) => (locais || []).filter((l) => l.lat !== null && l.lon !== null);
  const nomeLugar = (l) => l.cidade ? `${l.cidade}${l.uf ? "/" + l.uf : l.pais && l.pais !== "Brasil" ? ", " + l.pais : ""}` : (l.uf ? l.uf : l.pais);
  const avatar = (p, classe = "") => p.foto
    ? `<img class="avatar ${classe}" src="${esc(p.foto)}" alt="" loading="lazy">`
    : `<span class="avatar ${classe}" aria-hidden="true">${esc(iniciais(p.nome))}</span>`;

  const areasDe = (p) => [...new Set(Object.values(p.formacao || {}).flatMap((f) => f.areas || []))];

  // Mapa ----------------------------------------------------------------------------------
  const mapa = L.map("mapa", { zoomControl: false, attributionControl: false, worldCopyJump: true, minZoom: 2, maxZoom: 16 });
  L.control.zoom({ position: "topleft" }).addTo(mapa);
  // Mapa-base: OpenFreeMap (vetorial, gratuito, sem chave), recolorido na paleta do site
  const COR = { fundo: "#f7f7f7", agua: "#e3d9e8", terra2: "#efefef", fronteira: "#b9a3c4", divisa: "#d6d5d5", texto: "#5b555e", textoAgua: "#6f5586", linha: "#869d45" };
  function recolorir(estilo) {
    const nomePt = ["coalesce", ["get", "name:pt"], ["get", "name_en"], ["get", "name"]];
    // Fica só o essencial: fundo, mar/lagos, fronteiras e nomes de países, estados e cidades.
    // Saem rios, relevo, vegetação, prédios, estradas, ferrovias e aeroportos.
    const manter = (c) =>
      c.type === "background" || c.id === "water" || /^boundary/.test(c.id) ||
      /^label_(country|state|city|town)/.test(c.id) || c.id === "water_name_point_label";
    estilo.layers = estilo.layers.filter(manter);
    for (const k of Object.keys(estilo.sources)) if (estilo.sources[k].type === "raster") delete estilo.sources[k];
    for (const c of estilo.layers) {
      const p = (c.paint = c.paint || {});
      if (c.type === "background") p["background-color"] = COR.fundo;
      else if (c.id === "water") p["fill-color"] = COR.agua;
      else if (c.id === "waterway") p["line-color"] = COR.agua;
      else if (/park|landcover|landuse|building/.test(c.id) && c.type === "fill") p["fill-color"] = COR.terra2;
      else if (/^boundary/.test(c.id)) p["line-color"] = c.id === "boundary_2" ? COR.fronteira : COR.divisa;
      else if (/highway|road|tunnel|bridge/.test(c.id) && c.type === "line") p["line-color"] = "#ffffff";
      if (c.type === "symbol") {
        p["text-color"] = /water/.test(c.id) ? COR.textoAgua : COR.texto;
        p["text-halo-color"] = COR.fundo;
        if (/^label_(country|city|state|town)/.test(c.id) && c.layout) c.layout["text-field"] = nomePt;
        if (c.layout && c.layout["icon-image"]) delete c.layout["icon-image"];
      }
    }
    return estilo;
  }
  function mapaReserva() {
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 16,
    }).addTo(mapa);
    $("#creditos-mapa").innerHTML = 'Mapa-base &copy; <a href="https://www.esri.com">Esri</a>';
  }
  fetch("https://tiles.openfreemap.org/styles/positron")
    .then((r) => r.json())
    .then((estilo) => {
      if (!L.maplibreGL) throw new Error("sem maplibre");
      L.maplibreGL({ style: recolorir(estilo) }).addTo(mapa);
    })
    .catch(mapaReserva);
  mapa.fitBounds(BRASIL);

  const camadaPessoas = L.markerClusterGroup({
    showCoverageOnHover: false, maxClusterRadius: 45, spiderfyOnMaxZoom: true,
    iconCreateFunction: (c) => {
      const n = c.getChildCount();
      const tam = n < 10 ? 34 : n < 50 ? 42 : 52;
      return L.divIcon({ html: `<div class="cluster" style="width:${tam}px;height:${tam}px">${n}</div>`, className: "", iconSize: [tam, tam] });
    },
  }).addTo(mapa);
  const camadaDestaque = L.layerGroup().addTo(mapa);

  function iconePessoa(p, [dx, dy] = [0, 0]) {
    const miolo = p.foto ? `<img src="${esc(p.foto)}" alt="">` : `<span>${esc(iniciais(p.nome))}</span>`;
    return L.divIcon({ html: `<div class="pin${p.foto ? " com-foto" : ""}">${miolo}</div>`, className: "", iconSize: [30, 30], iconAnchor: [15 - dx, 15 - dy], tooltipAnchor: [dx, dy - 14] });
  }
  // Rede de um grupo: só um grupo selecionado e nenhuma pesquisadora aberta
  const siglaRede = () => (estado.filtros.grupo.size === 1 ? [...estado.filtros.grupo][0] : null);

  // Curva suave entre dois pontos (as trajetórias ficam mais legíveis que retas)
  function arco(a, b) {
    const [lat1, lon1] = a, [lat2, lon2] = b;
    const mLat = (lat1 + lat2) / 2, mLon = (lon1 + lon2) / 2;
    const dLat = lat2 - lat1, dLon = lon2 - lon1;
    const k = 0.18;
    const cLat = mLat + dLon * k, cLon = mLon - dLat * k;
    const pts = [];
    for (let t = 0; t <= 1.0001; t += 1 / 32) {
      const u = 1 - t;
      pts.push([u * u * lat1 + 2 * u * t * cLat + t * t * lat2, u * u * lon1 + 2 * u * t * cLon + t * t * lon2]);
    }
    return pts;
  }

  // Filtros --------------------------------------------------------------------------------
  const temasDe = (p) => [...(p.palavras_chave || []), ...(p.palavras_chave_outras || [])];
  const MOSTRAR_TEMAS = 12; // quantos temas aparecem antes de "ver todos"

  function passa(p, ignorar = null) {
    const f = estado.filtros;
    if (estado.busca && !semAcento(p.nome).includes(estado.busca)) return false;
    if (ignorar !== "area" && f.area.size && !areasDe(p).some((a) => f.area.has(a))) return false;
    if (ignorar !== "tema" && f.tema.size && !temasDe(p).some((t) => f.tema.has(t))) return false;
    if (ignorar !== "grupo" && f.grupo.size && !(p.grupos || []).some((g) => f.grupo.has(g.sigla))) return false;
    if (ignorar !== "escolaridade" && f.escolaridade.size && !f.escolaridade.has(p.escolaridade)) return false;
    if (ignorar !== "regiao" && f.regiao.size && !f.regiao.has(p.atuacao.regiao || "Não informado")) return false;
    return true;
  }

  const FACETAS = {
    area: { el: "#f-area", valores: (p) => areasDe(p).filter((a) => AREAS_FILTRO.includes(a)), ordem: AREAS_FILTRO },
    tema: { el: "#f-tema", valores: temasDe },
    grupo: { el: "#f-grupo", valores: (p) => (p.grupos || []).map((g) => g.sigla) },
    escolaridade: { el: "#f-escolaridade", valores: (p) => p.escolaridade ? [p.escolaridade] : [], ordem: ORDEM_ESCOLARIDADE },
    regiao: { el: "#f-regiao", valores: (p) => [p.atuacao.regiao || "Não informado"], ordem: ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul", "Exterior", "Não informado"] },
  };
  const nomeGrupo = new Map();

  function desenharFacetas() {
    for (const [nome, cfg] of Object.entries(FACETAS)) {
      const contagem = new Map();
      for (const p of estado.pessoas) {
        if (!passa(p, nome)) continue;
        for (const v of new Set(cfg.valores(p))) contagem.set(v, (contagem.get(v) || 0) + 1);
      }
      const todos = new Set(estado.pessoas.flatMap(cfg.valores));
      let valores = [...todos];
      valores.sort(cfg.ordem
        ? (a, b) => cfg.ordem.indexOf(a) - cfg.ordem.indexOf(b)
        : (a, b) => (contagem.get(b) || 0) - (contagem.get(a) || 0) || a.localeCompare(b));
      if (nome === "tema") { desenharTemas(valores, contagem); continue; }
      $(cfg.el).innerHTML = valores.map((v) => {
        const ativo = estado.filtros[nome].has(v);
        const n = contagem.get(v) || 0;
        const titulo = nome === "grupo" ? ` title="${esc(nomeGrupo.get(v) || v)}"` : "";
        return `<button class="chip" type="button" data-faceta="${nome}" data-valor="${esc(v)}" aria-pressed="${ativo}"${titulo}${!n && !ativo ? " disabled style='opacity:.4'" : ""}>${esc(v)}<small>${n}</small></button>`;
      }).join("");
    }
  }

  function chipHtml(nome, v, n) {
    const ativo = estado.filtros[nome].has(v);
    return `<button class="chip" type="button" data-faceta="${nome}" data-valor="${esc(v)}" aria-pressed="${ativo}"${!n && !ativo ? " disabled style='opacity:.4'" : ""}>${esc(v)}<small>${n}</small></button>`;
  }

  // Temas: os do formulário primeiro (os mais citados à vista, o resto em "ver todos"),
  // depois os escritos livremente. A busca procura em todos.
  function desenharTemas(valores, contagem) {
    const oficiais = new Set(estado.pessoas.flatMap((p) => p.palavras_chave || []));
    const busca = estado.buscaTema;
    const bate = (v) => !busca || semAcento(v).includes(busca);
    const sel = estado.filtros.tema;
    let principais = valores.filter((v) => oficiais.has(v) && bate(v));
    let outros = valores.filter((v) => !oficiais.has(v) && bate(v)).sort((a, b) => a.localeCompare(b));
    const total = principais.length + outros.length;
    const resumido = !busca && !estado.temasAbertos;
    if (resumido) {
      principais = principais.filter((v, i) => i < MOSTRAR_TEMAS || sel.has(v));
      outros = outros.filter((v) => sel.has(v));
    }
    let html = principais.map((v) => chipHtml("tema", v, contagem.get(v) || 0)).join("");
    if (outros.length) html += `<div class="chips-titulo">Outros temas citados</div>` + outros.map((v) => chipHtml("tema", v, contagem.get(v) || 0)).join("");
    if (!total) html = `<p class="vazio">Nenhum tema encontrado.</p>`;
    if (!busca) html += `<button class="link ver-temas" type="button" id="ver-temas">${estado.temasAbertos ? "ver menos" : `ver todos os ${total} temas`}</button>`;
    $("#f-tema").innerHTML = html;
  }

  $("#busca-tema").addEventListener("input", (e) => { estado.buscaTema = semAcento(e.target.value.trim()); desenharFacetas(); });
  document.addEventListener("click", (e) => {
    if (e.target.id !== "ver-temas") return;
    estado.temasAbertos = !estado.temasAbertos;
    desenharFacetas();
  });

  // Abre a aba do filtro e mostra o chip selecionado (usado quando o clique vem do perfil)
  function mostrarFiltro(faceta, valor) {
    const aba = $(FACETAS[faceta].el).closest("details");
    aba.open = true;
    if (faceta === "tema") { estado.buscaTema = ""; $("#busca-tema").value = ""; desenharFacetas(); }
    const chip = [...aba.querySelectorAll(".chip")].find((c) => c.dataset.valor === valor);
    aba.scrollIntoView({ behavior: "smooth", block: "start" });
    if (chip) {
      chip.scrollIntoView({ behavior: "smooth", block: "nearest" });
      chip.classList.add("destaque");
      setTimeout(() => chip.classList.remove("destaque"), 1600);
    }
  }

  document.addEventListener("click", (e) => {
    const chip = e.target.closest(".chip[data-faceta]");
    if (!chip) return;
    const conjunto = estado.filtros[chip.dataset.faceta];
    const v = chip.dataset.valor;
    conjunto.has(v) ? conjunto.delete(v) : conjunto.add(v);
    if (estado.selecionada) fecharPerfil(false);
    atualizar();
  });

  $("#busca").addEventListener("input", (e) => {
    estado.busca = semAcento(e.target.value.trim());
    if (estado.selecionada) fecharPerfil(false);
    atualizar();
  });
  $("#limpar").addEventListener("click", () => {
    Object.values(estado.filtros).forEach((s) => s.clear());
    $("#busca").value = ""; estado.busca = "";
    atualizar();
  });

  // Lista e marcadores ------------------------------------------------------------------------
  function atualizar() {
    const visiveis = estado.pessoas.filter((p) => passa(p));
    desenharFacetas();

    const nAtivos = Object.values(estado.filtros).reduce((s, c) => s + c.size, 0) + (estado.busca ? 1 : 0);
    $("#ativos").hidden = !nAtivos;
    $("#ativos-texto").textContent = `${visiveis.length} de ${estado.pessoas.length} pesquisadoras`;

    $("#lista").innerHTML = visiveis.map((p) => {
      const onde = p.atuacao.locais[0] ? nomeLugar(p.atuacao.locais[0]) : "";
      return `<li><button type="button" data-id="${p.id}" class="${estado.selecionada === p.id ? "ativa" : ""}">${avatar(p)}<span><span class="nome">${esc(p.nome)}</span><br><span class="onde">${esc(onde)}</span></span></button></li>`;
    }).join("");

    camadaPessoas.clearLayers();
    const marcadores = [];
    // Uma foto por pessoa, na primeira cidade de atuação (algumas informaram duas)
    for (const p of siglaRede() ? [] : visiveis) {
      const l = comCoord(p.atuacao.locais)[0];
      if (!l) continue;
      const m = L.marker([l.lat, l.lon], { icon: iconePessoa(p), title: p.nome });
      m.bindTooltip(esc(p.nome), { className: "rotulo", direction: "top" });
      m.on("click", () => selecionar(p.id));
      marcadores.push(m);
    }
    camadaPessoas.addLayers(marcadores);

    if (!estado.selecionada) desenharRede();
  }

  $("#lista").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-id]");
    if (b) selecionar(b.dataset.id);
  });

  // Rede de um grupo/laboratório ------------------------------------------------------------
  function desenharRede(voar = true) {
    camadaDestaque.clearLayers();
    $("#legenda").hidden = true;
    const sigla = siglaRede();
    if (!sigla) return;
    const membros = estado.pessoas.filter((p) => passa(p) && (p.grupos || []).some((g) => g.sigla === sigla));
    const pontos = membros.map((p) => ({ p, l: comCoord(p.atuacao.locais)[0] })).filter((x) => x.l);
    if (!pontos.length) return;

    // Centro da rede: a cidade com mais integrantes
    const porCidade = new Map();
    pontos.forEach((x) => { const k = `${x.l.lat},${x.l.lon}`; porCidade.set(k, (porCidade.get(k) || []).concat(x)); });
    const [centroK, doCentro] = [...porCidade.entries()].sort((a, b) => b[1].length - a[1].length)[0];
    const centro = centroK.split(",").map(Number);

    for (const [k, lista] of porCidade) {
      if (k === centroK) continue;
      L.polyline(arco(centro, [lista[0].l.lat, lista[0].l.lon]), { color: COR.linha, weight: 2, opacity: .7 }).addTo(camadaDestaque);
    }

    // Fotos sem sobreposição: cada cidade espalha as suas num anel e depois as fotos que ainda
    // se encostam são empurradas umas para longe das outras (em pixels, refeito a cada zoom).
    const limites = L.latLngBounds(pontos.map(({ l }) => [l.lat, l.lon])).pad(.3);
    const zoom = voar ? Math.min(7, mapa.getBoundsZoom(limites)) : mapa.getZoom();
    const pxCentro = mapa.project(centro, zoom);
    const fotos = [];
    for (const [k, lista] of porCidade) {
      const n = lista.length, hub = k === centroK;
      const raio = hub ? Math.max(40, (n * 34) / (2 * Math.PI)) : n === 1 ? 0 : Math.max(20, (n * 34) / (2 * Math.PI));
      lista.forEach(({ p, l }, i) => {
        const ang = -Math.PI / 2 + (2 * Math.PI * i) / n;
        const base = mapa.project([l.lat, l.lon], zoom);
        fotos.push({ p, l, base, x: base.x + raio * Math.cos(ang), y: base.y + raio * Math.sin(ang) });
      });
    }
    const MIN = 33, HUB = 20 + 17;
    for (let it = 0; it < 80; it++) {
      let mexeu = false;
      for (let i = 0; i < fotos.length; i++) {
        const a = fotos[i];
        for (let j = i + 1; j < fotos.length; j++) {
          const b = fotos[j];
          let dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy);
          if (d >= MIN) continue;
          if (d < .01) { dx = Math.cos(i + j); dy = Math.sin(i + j); d = 1; }
          const m = (MIN - d) / 2;
          a.x -= (dx / d) * m; a.y -= (dy / d) * m; b.x += (dx / d) * m; b.y += (dy / d) * m;
          mexeu = true;
        }
        let dx = a.x - pxCentro.x, dy = a.y - pxCentro.y, d = Math.hypot(dx, dy);
        if (d < HUB) {
          if (d < .01) { dx = 0; dy = -1; d = 1; }
          a.x = pxCentro.x + (dx / d) * HUB; a.y = pxCentro.y + (dy / d) * HUB;
          mexeu = true;
        }
      }
      if (!mexeu) break;
    }
    for (const f of fotos) {
      const d = [Math.round(f.x - f.base.x), Math.round(f.y - f.base.y)];
      L.marker([f.l.lat, f.l.lon], { icon: iconePessoa(f.p, d), title: f.p.nome })
        .bindTooltip(esc(f.p.nome), { className: "rotulo", direction: "top" })
        .on("click", () => selecionar(f.p.id))
        .addTo(camadaDestaque);
    }
    L.marker(centro, { icon: L.divIcon({ html: `<div class="hub">${esc(sigla.slice(0, 8))}</div>`, className: "", iconSize: [40, 40] }), zIndexOffset: 1000 })
      .bindTooltip(`${esc(nomeGrupo.get(sigla) || sigla)} · ${esc(nomeLugar(doCentro[0].l))}`, { className: "rotulo", direction: "top" })
      .addTo(camadaDestaque);

    if (voar) mapa.flyToBounds(limites, { duration: .8, maxZoom: 7, paddingBottomRight: [0, 60] });
    $("#legenda").hidden = false;
    $("#legenda").innerHTML = `<h4>Rede ${esc(sigla)}</h4><div>${esc(nomeGrupo.get(sigla) || "")}</div><div style="margin-top:.4rem;color:var(--suave)">${membros.length} pesquisadoras · ${porCidade.size} cidades</div>`;
  }

  mapa.on("zoomend", () => { if (siglaRede() && !estado.selecionada) desenharRede(false); });

  // Trajetória e perfil -----------------------------------------------------------------------
  function etapas(p) {
    const lista = [];
    const add = (titulo, locais, det = "") => comCoord(locais).forEach((l) => lista.push({ titulo, l, det }));
    add("Nascimento", p.nascimento?.locais);
    for (const [k, titulo] of NIVEIS) {
      const f = p.formacao?.[k];
      if (!f) continue;
      const det = [(f.instituicoes || []).map((i) => i.sigla || i.nome).join(", "), (f.areas || []).join(", ")].filter(Boolean).join(" · ");
      add(titulo, f.locais, det);
    }
    add("Atuação hoje", p.atuacao.locais);
    return lista;
  }

  const marcadoresParada = new Map();
  let animacaoAtual = 0;

  function desenharTrajetoria(p, enquadrar = true) {
    camadaDestaque.clearLayers();
    marcadoresParada.clear();
    const lista = etapas(p);
    if (!lista.length) return;

    // Sequência de lugares (etapas seguidas na mesma cidade viram um passo só)
    const seq = [];
    lista.forEach((e) => {
      const u = seq[seq.length - 1];
      if (!u || u.l.lat !== e.l.lat || u.l.lon !== e.l.lon) seq.push({ l: e.l, titulos: [e.titulo] });
      else u.titulos.push(e.titulo);
    });
    // Um marcador por cidade, com todas as etapas que passaram por ela
    const porLugar = new Map();
    seq.forEach((s, ordem) => {
      const k = `${s.l.lat},${s.l.lon}`;
      if (!porLugar.has(k)) porLugar.set(k, { l: s.l, titulos: [], ordem });
      porLugar.get(k).titulos.push(...s.titulos);
    });
    const kFim = `${seq[seq.length - 1].l.lat},${seq[seq.length - 1].l.lon}`;
    const temAtual = lista[lista.length - 1].titulo === "Atuação hoje";

    const token = ++animacaoAtual;
    const novaParada = (pt) => {
      const k = `${pt.l.lat},${pt.l.lon}`;
      if (marcadoresParada.has(k)) return;
      const atual = temAtual && k === kFim;
      const icone = L.divIcon({ html: `<div class="parada ${atual ? "atual" : ""}"></div>`, className: "", iconSize: atual ? [20, 20] : [14, 14] });
      const m = L.marker([pt.l.lat, pt.l.lon], { icon: icone, zIndexOffset: 1000 })
        .bindTooltip(`<strong>${esc([...new Set(pt.titulos)].join(" · "))}</strong><br>${esc(nomeLugar(pt.l))}`, { className: "rotulo", direction: "top", offset: [0, -10] })
        .addTo(camadaDestaque);
      marcadoresParada.set(k, m);
    };
    const lugar = (s) => porLugar.get(`${s.l.lat},${s.l.lon}`);

    let comecou = false;
    const animar = () => {
      if (token !== animacaoAtual || comecou) return;
      comecou = true;
      // A linha é redesenhada em coordenadas geográficas a cada quadro, então não "quebra" com o zoom
      const linha = L.polyline([[seq[0].l.lat, seq[0].l.lon]], { color: COR.linha, weight: 3, opacity: .9 }).addTo(camadaDestaque);
      novaParada(lugar(seq[0]));
      const trechos = [];
      for (let i = 1; i < seq.length; i++) {
        const pts = arco([seq[i - 1].l.lat, seq[i - 1].l.lon], [seq[i].l.lat, seq[i].l.lon]);
        const px = mapa.latLngToLayerPoint(pts[0]).distanceTo(mapa.latLngToLayerPoint(pts[pts.length - 1]));
        trechos.push({ pts, destino: seq[i], dur: Math.min(2600, Math.max(1100, px * 4)) });
      }
      const PAUSA = 450; // parada em cada cidade antes de seguir
      let i = 0, inicio = null, feitos = [[seq[0].l.lat, seq[0].l.lon]];
      const quadro = (agora) => {
        if (token !== animacaoAtual || i >= trechos.length) return;
        const t = trechos[i];
        if (inicio === null) inicio = agora;
        const f = Math.min(1, (agora - inicio) / t.dur);
        const suave = f < .5 ? 2 * f * f : 1 - Math.pow(-2 * f + 2, 2) / 2;
        const pos = suave * (t.pts.length - 1), n = Math.floor(pos), r = pos - n;
        const a = t.pts[n], b = t.pts[Math.min(n + 1, t.pts.length - 1)];
        const ponta = [a[0] + (b[0] - a[0]) * r, a[1] + (b[1] - a[1]) * r];
        linha.setLatLngs(feitos.concat(t.pts.slice(1, n + 1), [ponta]));
        if (f < 1) return requestAnimationFrame(quadro);
        feitos = feitos.concat(t.pts.slice(1));
        novaParada(lugar(t.destino));
        i += 1; inicio = null;
        setTimeout(() => requestAnimationFrame(quadro), PAUSA);
      };
      setTimeout(() => requestAnimationFrame(quadro), PAUSA);
    };

    if (enquadrar) {
      const bounds = L.latLngBounds(seq.map((s) => [s.l.lat, s.l.lon]));
      mapa.once("moveend", animar);
      setTimeout(animar, 1400); // caso o mapa já esteja no lugar e não haja "moveend"
      mapa.flyToBounds(bounds.pad(.35), { duration: .9, maxZoom: 9, paddingBottomRight: [420, 0] });
    } else {
      animar();
    }
  }

  function destacarParada(chave, ligar) {
    const m = marcadoresParada.get(chave);
    const el = m && m.getElement() && m.getElement().querySelector(".parada");
    if (el) el.classList.toggle("ativa", ligar);
    if (m) ligar ? m.openTooltip() : m.closeTooltip();
  }

  function perfilHtml(p) {
    const contatos = [];
    if (p.email) contatos.push(`<button type="button" data-email="${esc(btoa(unescape(encodeURIComponent(p.email))))}">E-mail</button>`);
    if (p.lattes) contatos.push(`<a href="${esc(p.lattes)}" target="_blank" rel="noopener">Lattes</a>`);
    if (p.linkedin) contatos.push(`<a href="${esc(p.linkedin)}" target="_blank" rel="noopener">LinkedIn</a>`);

    const lista = etapas(p);
    const ultimo = lista.length - 1;
    const trajeto = lista.map((e, i) => `<li data-lat="${e.l.lat}" data-lon="${e.l.lon}"><span class="num ${i === ultimo && e.titulo === "Atuação hoje" ? "atual" : ""}"></span><span><span class="titulo">${esc(e.titulo)}</span> · ${esc(nomeLugar(e.l))}${e.det ? `<br><span class="det">${esc(e.det)}</span>` : ""}</span></li>`).join("");

    const temas = (p.palavras_chave || []).map((t) => `<button class="tag" type="button" data-faceta-tag="tema" data-valor="${esc(t)}">${esc(t)}</button>`).join("")
      + (p.palavras_chave_outras || []).map((t) => `<button class="tag" type="button" data-faceta-tag="tema" data-valor="${esc(t)}">${esc(t)}</button>`).join("");
    const grupos = (p.grupos || []).map((g) => `<button class="tag grupo" type="button" data-faceta-tag="grupo" data-valor="${esc(g.sigla)}" title="${esc(g.nome)}">${esc(g.sigla)} · ver rede</button>`).join("");
    const bolsas = (p.bolsas || []).map((b) => `<span class="tag livre">${esc(b)}</span>`).join("");

    return `
      <div class="capa"></div>
      <div class="cabecalho">
        ${avatar(p, "grande")}
        <h2>${esc(p.nome)}</h2>
        <div class="meta">${esc(p.escolaridade || "")}${p.atuacao.locais[0] ? " · " + esc(nomeLugar(p.atuacao.locais[0])) : ""}</div>
        ${contatos.length ? `<div class="contatos">${contatos.join("")}</div>` : ""}
      </div>
      ${p.bio ? `<div class="secao"><h3>Sobre</h3><p class="bio" id="bio">${esc(p.bio)}</p></div>` : ""}
      ${trajeto ? `<div class="secao"><h3>Trajetória <button class="link rever" id="rever" type="button">↻ rever o trajeto</button></h3><ol class="trajeto">${trajeto}</ol></div>` : ""}
      ${temas ? `<div class="secao"><h3>Temas de pesquisa</h3><div class="tags">${temas}</div></div>` : ""}
      ${grupos || p.grupos_pesquisa ? `<div class="secao"><h3>Grupos de pesquisa</h3>${grupos ? `<div class="tags" style="margin-bottom:.5rem">${grupos}</div>` : ""}${p.grupos_pesquisa ? `<p class="bio" style="font-size:.82rem;color:var(--suave)">${esc(p.grupos_pesquisa)}</p>` : ""}</div>` : ""}
      ${bolsas ? `<div class="secao"><h3>Bolsas</h3><div class="tags">${bolsas}</div></div>` : ""}
    `;
  }

  function selecionar(id) {
    const p = estado.porId.get(id);
    if (!p) return;
    estado.selecionada = id;
    $("#perfil-conteudo").innerHTML = perfilHtml(p);
    $("#perfil").hidden = false;
    $("#perfil").scrollTop = 0;
    $("#legenda").hidden = true;
    mapa.removeLayer(camadaPessoas);
    desenharTrajetoria(p);
    document.querySelectorAll(".lista button").forEach((b) => b.classList.toggle("ativa", b.dataset.id === id));
    history.replaceState(null, "", `#${id}`);
  }

  function fecharPerfil(redesenharRede = true) {
    animacaoAtual++;
    estado.selecionada = null;
    $("#perfil").hidden = true;
    camadaDestaque.clearLayers();
    if (!mapa.hasLayer(camadaPessoas)) mapa.addLayer(camadaPessoas);
    document.querySelectorAll(".lista button.ativa").forEach((b) => b.classList.remove("ativa"));
    history.replaceState(null, "", location.pathname);
    if (redesenharRede) desenharRede();
  }

  $("#fechar").addEventListener("click", fecharPerfil);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && estado.selecionada && !$("#sobre").open) fecharPerfil(); });

  $("#perfil").addEventListener("click", (e) => {
    const email = e.target.closest("[data-email]");
    if (email) {
      const endereco = decodeURIComponent(escape(atob(email.dataset.email)));
      email.outerHTML = `<a href="mailto:${esc(endereco)}">${esc(endereco)}</a>`;
      return;
    }
    const tag = e.target.closest("[data-faceta-tag]");
    if (tag) {
      const f = estado.filtros[tag.dataset.facetaTag];
      Object.values(estado.filtros).forEach((s) => s.clear());
      f.add(tag.dataset.valor);
      estado.busca = ""; $("#busca").value = "";
      fecharPerfil();
      atualizar();
      mostrarFiltro(tag.dataset.facetaTag, tag.dataset.valor);
      return;
    }
    if (e.target.id === "rever") {
      desenharTrajetoria(estado.porId.get(estado.selecionada), false);
      return;
    }
    const passo = e.target.closest(".trajeto li");
    if (passo) mapa.flyTo([+passo.dataset.lat, +passo.dataset.lon], 8, { duration: .6 });
  });
  $("#perfil").addEventListener("mouseover", (e) => {
    const passo = e.target.closest(".trajeto li");
    if (passo) destacarParada(`${passo.dataset.lat},${passo.dataset.lon}`, true);
  });
  $("#perfil").addEventListener("mouseout", (e) => {
    const passo = e.target.closest(".trajeto li");
    if (passo) destacarParada(`${passo.dataset.lat},${passo.dataset.lon}`, false);
  });

  $("#btn-brasil").addEventListener("click", () => mapa.flyToBounds(BRASIL, { duration: .8 }));

  // Sobre nós ----------------------------------------------------------------------------------
  const sobre = $("#sobre");
  $("#abrir-sobre").addEventListener("click", () => { sobre.showModal(); sobre.scrollTop = 0; });
  $("#fechar-sobre").addEventListener("click", () => sobre.close());
  sobre.addEventListener("click", (e) => {
    const pessoa = e.target.closest("button[data-id]");
    if (pessoa) { sobre.close(); selecionar(pessoa.dataset.id); return; }
    if (e.target === sobre) sobre.close(); // clique fora da caixa
  });
  // Quem da equipe está no mapa ganha link para o próprio perfil
  function ligarEquipe() {
    const palavras = (t) => semAcento(t).split(/\s+/);
    sobre.querySelectorAll("[data-pessoa]").forEach((el) => {
      const alvo = palavras(el.dataset.pessoa);
      const achadas = estado.pessoas.filter((p) => { const n = palavras(p.nome); return alvo.every((t) => n.includes(t)); });
      if (achadas.length === 1) el.innerHTML = `<button type="button" data-id="${achadas[0].id}">${esc(el.textContent)}</button>`;
    });
  }

  // Início -----------------------------------------------------------------------------------
  fetch("data/pesquisadoras.json")
    .then((r) => r.json())
    .then((dados) => {
      estado.pessoas = dados;
      dados.forEach((p) => {
        estado.porId.set(p.id, p);
        (p.grupos || []).forEach((g) => nomeGrupo.set(g.sigla, g.nome));
      });
      const cidades = new Set(dados.flatMap((p) => comCoord(p.atuacao.locais).map(nomeLugar)));
      const paises = new Set(dados.flatMap((p) => etapas(p).map((e) => e.l.pais)));
      $("#numeros").innerHTML = `
        <div><strong>${dados.length}</strong><span>pesquisadoras</span></div>
        <div><strong>${cidades.size}</strong><span>cidades</span></div>
        <div><strong>${paises.size}</strong><span>países na trajetória</span></div>`;
      atualizar();
      ligarEquipe();
      const inicial = location.hash.slice(1);
      if (inicial && estado.porId.has(inicial)) selecionar(inicial);
    })
    .catch(() => { $("#lista").innerHTML = '<li style="padding:1rem">Não foi possível carregar os dados.</li>'; });
})();
