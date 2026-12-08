/* Mapa da Rede de Mulheres Pesquisadoras de Futebol — v0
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
    pessoas: [], porId: new Map(), busca: "", selecionada: null,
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
  const mapa = L.map("mapa", { zoomControl: false, worldCopyJump: true, minZoom: 2, maxZoom: 16 });
  L.control.zoom({ position: "topleft" }).addTo(mapa);
  // Mapa-base: OpenFreeMap (vetorial, gratuito, sem chave), recolorido na paleta do site
  const COR = { fundo: "#f7f2f7", agua: "#e2d7ee", terra2: "#efe8f1", fronteira: "#c6b0d6", texto: "#5e4d6b", textoAgua: "#8d78a8" };
  function recolorir(estilo) {
    const nomePt = ["coalesce", ["get", "name:pt"], ["get", "name_en"], ["get", "name"]];
    estilo.layers = estilo.layers.filter((c) => !/shield|airport|aeroway|railway|highway-name/.test(c.id));
    for (const c of estilo.layers) {
      const p = (c.paint = c.paint || {});
      if (c.type === "background") p["background-color"] = COR.fundo;
      else if (c.id === "water") p["fill-color"] = COR.agua;
      else if (c.id === "waterway") p["line-color"] = COR.agua;
      else if (/park|landcover|landuse|building/.test(c.id) && c.type === "fill") p["fill-color"] = COR.terra2;
      else if (/^boundary/.test(c.id)) p["line-color"] = c.id === "boundary_2" ? COR.fronteira : "#ddd0e6";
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
      attribution: "Mapa-base &copy; Esri", maxZoom: 16,
    }).addTo(mapa);
  }
  fetch("https://tiles.openfreemap.org/styles/positron")
    .then((r) => r.json())
    .then((estilo) => {
      if (!L.maplibreGL) throw new Error("sem maplibre");
      L.maplibreGL({ style: recolorir(estilo), attribution: '<a href="https://openfreemap.org">OpenFreeMap</a> &copy; <a href="https://www.openmaptiles.org/">OpenMapTiles</a> &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' }).addTo(mapa);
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

  function iconePessoa(p) {
    const miolo = p.foto ? `<img src="${esc(p.foto)}" alt="">` : `<span>${esc(iniciais(p.nome))}</span>`;
    return L.divIcon({ html: `<div class="pin">${miolo}</div>`, className: "", iconSize: [30, 30], iconAnchor: [15, 15] });
  }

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
  function passa(p, ignorar = null) {
    const f = estado.filtros;
    if (estado.busca && !semAcento(p.nome).includes(estado.busca)) return false;
    if (ignorar !== "area" && f.area.size && !areasDe(p).some((a) => f.area.has(a))) return false;
    if (ignorar !== "tema" && f.tema.size && !(p.palavras_chave || []).some((t) => f.tema.has(t))) return false;
    if (ignorar !== "grupo" && f.grupo.size && !(p.grupos || []).some((g) => f.grupo.has(g.sigla))) return false;
    if (ignorar !== "escolaridade" && f.escolaridade.size && !f.escolaridade.has(p.escolaridade)) return false;
    if (ignorar !== "regiao" && f.regiao.size && !f.regiao.has(p.atuacao.regiao || "Não informado")) return false;
    return true;
  }

  const FACETAS = {
    area: { el: "#f-area", valores: (p) => areasDe(p).filter((a) => AREAS_FILTRO.includes(a)), ordem: AREAS_FILTRO },
    tema: { el: "#f-tema", valores: (p) => p.palavras_chave || [] },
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
      $(cfg.el).innerHTML = valores.map((v) => {
        const ativo = estado.filtros[nome].has(v);
        const n = contagem.get(v) || 0;
        const titulo = nome === "grupo" ? ` title="${esc(nomeGrupo.get(v) || v)}"` : "";
        return `<button class="chip" type="button" data-faceta="${nome}" data-valor="${esc(v)}" aria-pressed="${ativo}"${titulo}${!n && !ativo ? " disabled style='opacity:.4'" : ""}>${esc(v)}<small>${n}</small></button>`;
      }).join("");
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
    for (const p of visiveis) {
      for (const l of comCoord(p.atuacao.locais)) {
        const m = L.marker([l.lat, l.lon], { icon: iconePessoa(p), title: p.nome });
        m.bindTooltip(esc(p.nome), { className: "rotulo", direction: "top", offset: [0, -14] });
        m.on("click", () => selecionar(p.id));
        marcadores.push(m);
      }
    }
    camadaPessoas.addLayers(marcadores);

    if (!estado.selecionada) desenharRede();
  }

  $("#lista").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-id]");
    if (b) selecionar(b.dataset.id);
  });

  // Rede de um grupo/laboratório ------------------------------------------------------------
  function desenharRede() {
    camadaDestaque.clearLayers();
    $("#legenda").hidden = true;
    if (estado.filtros.grupo.size !== 1) return;
    const sigla = [...estado.filtros.grupo][0];
    const membros = estado.pessoas.filter((p) => passa(p) && (p.grupos || []).some((g) => g.sigla === sigla));
    const pontos = membros.flatMap((p) => comCoord(p.atuacao.locais).map((l) => ({ p, l })));
    if (!pontos.length) return;

    // Centro da rede: a cidade com mais integrantes
    const porCidade = new Map();
    pontos.forEach(({ l }) => { const k = `${l.lat},${l.lon}`; porCidade.set(k, (porCidade.get(k) || []).concat(l)); });
    const [centroK, doCentro] = [...porCidade.entries()].sort((a, b) => b[1].length - a[1].length)[0];
    const centro = centroK.split(",").map(Number);

    pontos.forEach(({ l }) => {
      if (`${l.lat},${l.lon}` === centroK) return;
      L.polyline(arco(centro, [l.lat, l.lon]), { color: "#e0458f", weight: 2, opacity: .7 }).addTo(camadaDestaque);
    });
    L.marker(centro, { icon: L.divIcon({ html: `<div class="hub">${esc(sigla.slice(0, 8))}</div>`, className: "", iconSize: [40, 40] }), zIndexOffset: 1000 })
      .bindTooltip(`${esc(nomeGrupo.get(sigla) || sigla)} · ${esc(nomeLugar(doCentro[0]))}`, { className: "rotulo", direction: "top" })
      .addTo(camadaDestaque);

    mapa.flyToBounds(L.latLngBounds(pontos.map(({ l }) => [l.lat, l.lon])).pad(.3), { duration: .8, maxZoom: 7 });
    $("#legenda").hidden = false;
    $("#legenda").innerHTML = `<h4>Rede ${esc(sigla)}</h4><div>${esc(nomeGrupo.get(sigla) || "")}</div><div style="margin-top:.4rem;color:var(--suave)">${membros.length} pesquisadoras · ${porCidade.size} cidades</div>`;
  }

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
  const PASSO = 550; // ms entre uma etapa e a seguinte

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

    const animar = () => {
      // Linhas se desenham uma depois da outra
      for (let i = 1; i < seq.length; i++) {
        const linha = L.polyline(arco([seq[i - 1].l.lat, seq[i - 1].l.lon], [seq[i].l.lat, seq[i].l.lon]),
          { color: "#e0458f", weight: 3, opacity: .9, className: "rota" }).addTo(camadaDestaque);
        const el = linha.getElement();
        if (el && el.getTotalLength) {
          const tam = el.getTotalLength();
          el.style.strokeDasharray = `${tam}`;
          el.style.strokeDashoffset = `${tam}`;
          el.style.transitionDelay = `${(i - 1) * PASSO + 250}ms`;
          requestAnimationFrame(() => requestAnimationFrame(() => { el.style.strokeDashoffset = "0"; }));
        }
      }
      // Paradas surgem na ordem; a cidade atual pulsa
      for (const [k, pt] of porLugar) {
        const atual = temAtual && k === kFim;
        const atraso = pt.ordem * PASSO;
        const icone = L.divIcon({
          html: `<div class="parada ${atual ? "atual" : ""}" style="animation-delay:${atraso}ms${atual ? `, ${atraso + 600}ms` : ""}"></div>`,
          className: "", iconSize: atual ? [20, 20] : [14, 14],
        });
        const m = L.marker([pt.l.lat, pt.l.lon], { icon: icone, zIndexOffset: 1000 })
          .bindTooltip(`<strong>${esc([...new Set(pt.titulos)].join(" · "))}</strong><br>${esc(nomeLugar(pt.l))}`, { className: "rotulo", direction: "top", offset: [0, -10] })
          .addTo(camadaDestaque);
        marcadoresParada.set(k, m);
      }
    };

    if (enquadrar) {
      const bounds = L.latLngBounds(seq.map((s) => [s.l.lat, s.l.lon]));
      mapa.once("moveend", animar);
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
    const trajeto = lista.map((e, i) => `<li data-lat="${e.l.lat}" data-lon="${e.l.lon}"><span class="num ${i === ultimo && e.titulo === "Atuação hoje" ? "atual" : ""}"></span><span><span class="titulo">${esc(e.titulo)}</span> — ${esc(nomeLugar(e.l))}${e.det ? `<br><span class="det">${esc(e.det)}</span>` : ""}</span></li>`).join("");

    const temas = (p.palavras_chave || []).map((t) => `<button class="tag" type="button" data-faceta-tag="tema" data-valor="${esc(t)}">${esc(t)}</button>`).join("")
      + (p.palavras_chave_outras || []).map((t) => `<span class="tag livre">${esc(t)}</span>`).join("");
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
      ${p.bio ? `<div class="secao"><h3>Sobre</h3><p class="bio cortada" id="bio">${esc(p.bio)}</p>${p.bio.length > 380 ? '<button class="link" id="ver-mais" type="button">ver mais</button>' : ""}</div>` : ""}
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
    estado.selecionada = null;
    $("#perfil").hidden = true;
    camadaDestaque.clearLayers();
    if (!mapa.hasLayer(camadaPessoas)) mapa.addLayer(camadaPessoas);
    document.querySelectorAll(".lista button.ativa").forEach((b) => b.classList.remove("ativa"));
    history.replaceState(null, "", location.pathname);
    if (redesenharRede) desenharRede();
  }

  $("#fechar").addEventListener("click", fecharPerfil);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && estado.selecionada) fecharPerfil(); });

  $("#perfil").addEventListener("click", (e) => {
    const email = e.target.closest("[data-email]");
    if (email) {
      const endereco = decodeURIComponent(escape(atob(email.dataset.email)));
      email.outerHTML = `<a href="mailto:${esc(endereco)}">${esc(endereco)}</a>`;
      return;
    }
    if (e.target.id === "ver-mais") {
      $("#bio").classList.remove("cortada");
      e.target.remove();
      return;
    }
    const tag = e.target.closest("[data-faceta-tag]");
    if (tag) {
      const f = estado.filtros[tag.dataset.facetaTag];
      Object.values(estado.filtros).forEach((s) => s.clear());
      f.add(tag.dataset.valor);
      fecharPerfil();
      atualizar();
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
      const inicial = location.hash.slice(1);
      if (inicial && estado.porId.has(inicial)) selecionar(inicial);
    })
    .catch(() => { $("#lista").innerHTML = '<li style="padding:1rem">Não foi possível carregar os dados.</li>'; });
})();
