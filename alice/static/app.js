/* =========================================================
   PLAYFAIR CONSOLE — app.js
   SPA simples (sem framework) que percorre as 10 telas do
   protocolo, consumindo a API do próprio container (Alice).
   ========================================================= */

const STAGES = [
  { n: 1,  name: "Configuração" },
  { n: 2,  name: "Matriz Playfair" },
  { n: 3,  name: "Preparação" },
  { n: 4,  name: "Cifragem" },
  { n: 5,  name: "Resultado" },
  { n: 6,  name: "Transmissão" },
  { n: 7,  name: "Interceptação" },
  { n: 8,  name: "Criptoanálise" },
  { n: 9,  name: "Validação" },
  { n: 10, name: "Conclusão" },
];

const state = {
  current: 1,
  visitedMax: 1,
  rawMessage: "",
  rawKey: "",
  cipherData: null,
  transmitData: null,
  dgIndex: 0,
  dgAutoplay: null,
  transmitStarted: false,
  attackRevealed: false,
};

const $ = (sel) => document.querySelector(sel);
const $all = (sel) => Array.from(document.querySelectorAll(sel));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/* ---------------------------------------------------------
   TRILHA DE ETAPAS
   --------------------------------------------------------- */
function renderRail() {
  const rail = $("#stage-rail");
  rail.innerHTML = "";
  STAGES.forEach((stage) => {
    const item = document.createElement("div");
    item.className = "stage-item";
    if (stage.n === state.current) item.classList.add("is-current");
    else if (stage.n <= state.visitedMax) item.classList.add("is-done");

    item.innerHTML = `<span class="stage-no">${String(stage.n).padStart(2, "0")}</span><span class="stage-name">${stage.name}</span>`;

    if (stage.n <= state.visitedMax && stage.n !== state.current) {
      item.addEventListener("click", () => goTo(stage.n));
    }
    rail.appendChild(item);
  });
}

/* ---------------------------------------------------------
   NAVEGAÇÃO ENTRE TELAS
   --------------------------------------------------------- */
function goTo(n) {
  state.current = n;
  if (n > state.visitedMax) state.visitedMax = n;

  $all(".screen").forEach((s) => s.classList.remove("active"));
  $(`#screen-${n}`).classList.add("active");

  renderRail();
  updateTopologyForScreen(n);

  const renderers = {
    2: renderScreen2,
    3: renderScreen3,
    4: () => renderDigraphStep(state.dgIndex),
    5: renderScreen5,
    6: renderScreen6,
    7: renderScreen7,
    8: renderScreen8,
    9: renderScreen9,
  };
  if (renderers[n]) renderers[n]();

  window.scrollTo({ top: 0, behavior: "smooth" });
}

$all("[data-next]").forEach((btn) =>
  btn.addEventListener("click", () => goTo(state.current + 1))
);
$all("[data-back]").forEach((btn) =>
  btn.addEventListener("click", () => goTo(state.current - 1))
);

/* ---------------------------------------------------------
   TOPOLOGIA (cabeçalho)
   --------------------------------------------------------- */
function updateTopologyForScreen(n) {
  const nodeAlice = $("#node-alice");
  const nodeEve = $("#node-eve");
  const nodeBob = $("#node-bob");
  const linkAE = $("#link-alice-eve");
  const linkEB = $("#link-eve-bob");

  [nodeAlice, nodeEve, nodeBob].forEach((el) => el.classList.remove("is-active", "pulse", "breach"));
  [nodeAlice, nodeEve, nodeBob].forEach((el) => el.classList.add(
    el === nodeAlice ? "role-alice" : el === nodeEve ? "role-eve" : "role-bob"
  ));
  linkAE.classList.remove("active");
  linkEB.classList.remove("active", "compromised");
  if (n <= 5) {
    $("#packet-alice-eve").classList.remove("flying");
    $("#packet-eve-bob").classList.remove("flying");
  }

  if (n <= 5) {
    nodeAlice.classList.add("is-active", "pulse");
  } else if (n === 6) {
    nodeAlice.classList.add("is-active", "pulse");
    nodeEve.classList.add("is-active");
  } else if (n === 7) {
    nodeAlice.classList.add("is-active");
    nodeEve.classList.add("is-active", "pulse");
    linkAE.classList.add("active");
  } else if (n === 8) {
    nodeEve.classList.add("is-active", "pulse");
    linkAE.classList.add("active");
  } else if (n >= 9) {
    nodeAlice.classList.add("is-active");
    nodeEve.classList.add("is-active");
    nodeBob.classList.add("is-active");
    linkAE.classList.add("active");
    const cracked = state.transmitData && state.transmitData.cracked;
    if (cracked) {
      nodeEve.classList.add("breach");
      linkEB.classList.add("compromised");
    } else {
      linkEB.classList.add("active");
    }
  }
}

/* ---------------------------------------------------------
   TELA 1 — CONFIGURAÇÃO
   --------------------------------------------------------- */
async function loadWordlistHint() {
  try {
    const res = await fetch("/api/wordlist-hint");
    const data = await res.json();
    const words = data.wordlist && data.wordlist.length
      ? data.wordlist
      : ["SEGURANCA", "IFPI", "COMPUTACAO", "ADS", "PIAUI", "SISTEMA", "SERVIDOR", "REDE"];
    $("#hint-wordlist").textContent = words.join(", ");
  } catch (e) {
    $("#hint-wordlist").textContent = "SEGURANCA, IFPI, COMPUTACAO, ADS, PIAUI, SISTEMA, SERVIDOR, REDE";
  }
}

$("#btn-send").addEventListener("click", async () => {
  const message = $("#input-message").value.trim();
  const key = $("#input-key").value.trim();
  if (!message || !key) return;

  state.rawMessage = message;
  state.rawKey = key;

  const btn = $("#btn-send");
  btn.disabled = true;
  btn.textContent = "CIFRANDO…";

  try {
    const res = await fetch("/api/cipher", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, key }),
    });
    if (!res.ok) throw new Error("Falha ao cifrar");
    state.cipherData = await res.json();
    state.dgIndex = 0;
    state.transmitData = null;
    state.transmitStarted = false;
    state.attackRevealed = false;
    goTo(2);
  } catch (e) {
    alert("Não foi possível gerar a cifra. Verifique se o container Alice está respondendo.");
  } finally {
    btn.disabled = false;
    btn.textContent = "ENVIAR →";
  }
});

/* ---------------------------------------------------------
   TELA 2 — MATRIZ
   --------------------------------------------------------- */
function renderChip(text, extraClass = "") {
  const span = document.createElement("span");
  span.className = `chip ${extraClass}`.trim();
  span.textContent = text;
  return span;
}

function renderScreen2() {
  const info = state.cipherData.matrix_info;

  const origRow = $("#build-original-key");
  origRow.innerHTML = "";
  info.clean_key.split("").forEach((ch) => origRow.appendChild(renderChip(ch)));

  const seen = new Set();
  const noRepeatsRow = $("#build-no-repeats");
  noRepeatsRow.innerHTML = "";
  info.clean_key.split("").forEach((ch) => {
    const isDup = seen.has(ch);
    if (!isDup) seen.add(ch);
    noRepeatsRow.appendChild(renderChip(ch, isDup ? "strike" : "accent"));
  });

  const remainingRow = $("#build-remaining");
  remainingRow.innerHTML = "";
  info.remaining_letters.forEach((ch) => remainingRow.appendChild(renderChip(ch)));

  const grid = $("#matrix-grid");
  grid.innerHTML = "";
  info.matrix.forEach((row, r) => {
    row.forEach((letter, c) => {
      const cell = document.createElement("div");
      cell.className = "cell";
      cell.textContent = letter;
      cell.style.animationDelay = `${(r * 5 + c) * 28}ms`;
      grid.appendChild(cell);
    });
  });
}

/* ---------------------------------------------------------
   TELA 3 — PREPARAÇÃO
   --------------------------------------------------------- */
function renderScreen3() {
  const data = state.cipherData;
  $("#prep-original").textContent = state.rawMessage;
  $("#prep-clean").textContent = data.cleaned_message;

  const list = $("#prep-adjustments");
  list.innerHTML = "";
  const steps = data.digraph_info.steps;
  if (!steps.length) {
    list.innerHTML = `<li class="empty">Nenhum ajuste necessário — não há letras repetidas dentro de um par nem necessidade de preenchimento final.</li>`;
  } else {
    steps.forEach((s) => {
      const li = document.createElement("li");
      li.textContent = s.detail;
      list.appendChild(li);
    });
  }

  const digraphRow = $("#prep-digraphs");
  digraphRow.innerHTML = "";
  data.digraph_info.digraphs.forEach((d) => digraphRow.appendChild(renderChip(d, "accent")));
}

/* ---------------------------------------------------------
   TELA 4 — CIFRAGEM (passo a passo por dígrafo)
   --------------------------------------------------------- */
function renderDigraphStep(i) {
  const steps = state.cipherData.encryption_steps;
  const matrix = state.cipherData.matrix_info.matrix;
  const total = steps.length;
  state.dgIndex = Math.max(0, Math.min(i, total - 1));
  const step = steps[state.dgIndex];

  $("#dg-counter").textContent = `Dígrafo ${state.dgIndex + 1} de ${total}`;
  $("#dg-prev").disabled = state.dgIndex === 0;
  $("#dg-next").disabled = state.dgIndex === total - 1;

  const [a, b] = step.pair.split("");
  const [ra, ca] = step.positions[a];
  const [rb, cb] = step.positions[b];
  const resultLetters = step.result.split("");

  const grid = $("#digraph-grid");
  grid.innerHTML = "";
  matrix.forEach((row, r) => {
    row.forEach((letter, c) => {
      const cell = document.createElement("div");
      cell.className = "cell";
      cell.textContent = letter;

      const isInput = letter === a || letter === b;
      const isResult = resultLetters.includes(letter) && !isInput;
      if (isInput) cell.classList.add("cell-input");
      if (isResult) cell.classList.add("cell-result");

      if (step.rule === "mesma_linha" && r === ra - 1) cell.classList.add("row-active");
      if (step.rule === "mesma_coluna" && c === ca - 1) cell.classList.add("col-active");

      grid.appendChild(cell);
    });
  });

  $("#dg-pair").textContent = step.pair;
  $("#dg-positions").innerHTML =
    `<span class="info-k">Posições</span>` +
    `<span class="pos-tag">${a} = (${ra}, ${ca})</span>` +
    `<span class="pos-tag">${b} = (${rb}, ${cb})</span>`;
  $("#dg-rule").textContent = step.rule_label;
  $("#dg-result").textContent = step.result;
  $("#dg-mapping").innerHTML =
    `<span class="info-k">Mapeamento</span>` +
    `<span class="map-arrow">${a} → ${resultLetters[0]}</span>` +
    `<span class="map-arrow">${b} → ${resultLetters[1]}</span>`;
}

$("#dg-prev").addEventListener("click", () => renderDigraphStep(state.dgIndex - 1));
$("#dg-next").addEventListener("click", () => renderDigraphStep(state.dgIndex + 1));

$("#dg-autoplay").addEventListener("click", () => {
  const btn = $("#dg-autoplay");
  const total = state.cipherData.encryption_steps.length;

  if (state.dgAutoplay) {
    clearInterval(state.dgAutoplay);
    state.dgAutoplay = null;
    btn.textContent = "▶ Reproduzir todos";
    return;
  }

  btn.textContent = "⏸ Pausar";
  state.dgAutoplay = setInterval(() => {
    if (state.dgIndex >= total - 1) {
      clearInterval(state.dgAutoplay);
      state.dgAutoplay = null;
      btn.textContent = "▶ Reproduzir todos";
      return;
    }
    renderDigraphStep(state.dgIndex + 1);
  }, 1400);
});

/* ---------------------------------------------------------
   TELA 5 — RESULTADO
   --------------------------------------------------------- */
function renderScreen5() {
  $("#result-original").textContent = state.rawMessage;
  $("#result-cipher").textContent = state.cipherData.ciphertext;
}

/* ---------------------------------------------------------
   TELA 6 — TRANSMISSÃO (chamada HTTP real Alice -> Eve)
   --------------------------------------------------------- */
function appendLog(containerSel, html, cssClass = "") {
  const container = $(containerSel);
  const line = document.createElement("div");
  line.className = `log-line ${cssClass}`.trim();
  line.innerHTML = html;
  container.appendChild(line);
  container.scrollTop = container.scrollHeight;
}

$("#btn-transmit").addEventListener("click", () => {
  goTo(6);
});

function renderScreen6() {
  $("#transmit-payload").textContent = state.cipherData.ciphertext;

  if (state.transmitData) {
    renderTransmitLogFinal();
    return;
  }

  if (!state.transmitStarted) {
    state.transmitStarted = true;
    $("#transmit-log").innerHTML = "";
    const watchBtn = $("#btn-watch-intercept");
    watchBtn.disabled = true;
    watchBtn.textContent = "Aguardando transmissão…";
    runTransmission();
  }
}

async function runTransmission() {
  const watchBtn = $("#btn-watch-intercept");

  appendLog("#transmit-log", `<span class="tag">[alice]</span> preparando pacote HTTP POST → <code>http://eve:5001/intercept</code>`);
  await sleep(450);

  $("#link-alice-eve").classList.add("active");
  const packet = $("#packet-alice-eve");
  packet.classList.remove("flying");
  void packet.offsetWidth;
  packet.classList.add("flying");

  appendLog("#transmit-log", `<span class="tag">[rede]</span> pacote em trânsito na rede docker <code>playfair-net</code>…`);

  try {
    const t0 = performance.now();
    const res = await fetch("/api/transmit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ciphertext: state.cipherData.ciphertext }),
    });
    const data = await res.json();
    const elapsed = Math.round(performance.now() - t0);

    if (!res.ok) {
      appendLog("#transmit-log", `<span class="tag">[erro]</span> ${data.error || "falha na transmissão"}`, "fail");
      return;
    }

    state.transmitData = data;
    await sleep(500);
    appendLog("#transmit-log", `<span class="tag">[eve]</span> pacote recebido e interceptado (round-trip ${elapsed} ms)`, "ok");

    watchBtn.disabled = false;
    watchBtn.textContent = "Ver interceptação →";
    watchBtn.onclick = () => goTo(7);
  } catch (e) {
    appendLog("#transmit-log", `<span class="tag">[erro]</span> não foi possível conectar ao container eve.`, "fail");
  }
}

function renderTransmitLogFinal() {
  const log = $("#transmit-log");
  log.innerHTML = "";
  appendLog("#transmit-log", `<span class="tag">[alice]</span> pacote HTTP POST enviado → <code>http://eve:5001/intercept</code>`);
  appendLog("#transmit-log", `<span class="tag">[eve]</span> pacote recebido e interceptado`, "ok");
  $("#link-alice-eve").classList.add("active");
  const watchBtn = $("#btn-watch-intercept");
  watchBtn.disabled = false;
  watchBtn.textContent = "Ver interceptação →";
  watchBtn.onclick = () => goTo(7);
}

/* ---------------------------------------------------------
   TELA 7 — INTERCEPTAÇÃO
   --------------------------------------------------------- */
function renderScreen7() {
  $("#intercept-payload").textContent = state.transmitData.intercepted_ciphertext;
}

/* ---------------------------------------------------------
   TELA 8 — CRIPTOANÁLISE (ataque de dicionário)
   --------------------------------------------------------- */
function renderScreen8() {
  const goBtn = $("#btn-go-validate");
  goBtn.disabled = true;
  goBtn.textContent = "Aguardando ataque…";

  if (state.attackRevealed) {
    renderAttackLogFinal();
    return;
  }

  // nova rodada de criptoanalise: limpa qualquer resultado anterior do modo 2
  $("#stat-attack-result").innerHTML = "";
  const statBtn = $("#btn-stat-attack");
  statBtn.disabled = false;
  statBtn.textContent = "🧮 Tentar busca estatística (sem dicionário, ~6s)";

  runAttackAnimation();
}

async function runAttackAnimation() {
  const log = $("#attack-log");
  log.innerHTML = "";
  const attempts = state.transmitData.attempts;

  for (const a of attempts) {
    const statusLabel = a.success ? "Sucesso" : "Falhou";
    const cssClass = a.success ? "success" : "fail";
    appendLog(
      "#attack-log",
      `<span class="tag">[eve]</span> Tentando chave <strong>${a.key}</strong>… ${statusLabel}` +
      `<span class="score">score ${a.score}</span>`,
      cssClass
    );
    await sleep(550);
  }

  await sleep(200);
  if (state.transmitData.cracked) {
    appendLog(
      "#attack-log",
      `<span class="tag">[eve]</span> chave quebrada: <strong>${state.transmitData.cracked_key}</strong> — mensagem revelada: <code>${state.transmitData.recovered_message}</code>`,
      "success"
    );
  } else {
    appendLog(
      "#attack-log",
      `<span class="tag">[eve]</span> nenhuma chave do dicionário produziu texto plausível — ataque falhou.`,
      "fail"
    );
  }

  state.attackRevealed = true;
  const goBtn = $("#btn-go-validate");
  goBtn.disabled = false;
  goBtn.textContent = "Ver validação →";
  goBtn.onclick = () => goTo(9);
}

function renderAttackLogFinal() {
  const log = $("#attack-log");
  log.innerHTML = "";
  const attempts = state.transmitData.attempts;
  attempts.forEach((a) => {
    const statusLabel = a.success ? "Sucesso" : "Falhou";
    const cssClass = a.success ? "success" : "fail";
    appendLog(
      "#attack-log",
      `<span class="tag">[eve]</span> Tentando chave <strong>${a.key}</strong>… ${statusLabel}` +
      `<span class="score">score ${a.score}</span>`,
      cssClass
    );
  });
  const goBtn = $("#btn-go-validate");
  goBtn.disabled = false;
  goBtn.textContent = "Ver validação →";
  goBtn.onclick = () => goTo(9);
}

/* ---- MODO 2: busca estatistica sem dicionario (secao complementar) ---- */
$("#btn-stat-attack").addEventListener("click", async () => {
  const btn = $("#btn-stat-attack");
  const resultBox = $("#stat-attack-result");
  btn.disabled = true;
  btn.textContent = "Buscando…";
  resultBox.innerHTML = `
    <div class="stat-loading">
      <div class="stat-spinner"></div>
      <span>Eve está testando milhares de matrizes candidatas (~6s, sem nenhuma lista de chaves)…</span>
    </div>`;

  try {
    const res = await fetch("/api/attack-statistical", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ciphertext: state.transmitData.intercepted_ciphertext }),
    });
    const data = await res.json();

    if (!res.ok) {
      resultBox.innerHTML = `<div class="stat-result-card"><strong>Erro:</strong> ${data.error || "falha na busca estatística"}</div>`;
      return;
    }

    const cardClass = data.success ? "is-success" : "is-inconclusive";
    const verdict = data.success
      ? "Eve encontrou palavras reais no texto recuperado — indício de convergência real."
      : "Eve NÃO encontrou cobertura suficiente de palavras reais no melhor candidato — a busca não convergiu. Isso acontece mesmo em mensagens longas: o espaço de ~1,55 × 10²⁵ matrizes possíveis é tão grande que um ponto de partida aleatório quase nunca cai perto o suficiente da resposta certa para a busca local conseguir refinar até lá.";
    const wordsHtml = data.found_words && data.found_words.length
      ? `<div class="stat-words">Palavras reconhecidas: <strong>${data.found_words.join(", ")}</strong></div>`
      : `<div class="stat-words">Nenhuma palavra reconhecida no resultado.</div>`;

    resultBox.innerHTML = `
      <div class="stat-result-card ${cardClass}">
        <div class="stat-result-head">
          <strong>${data.success ? "Convergiu (provável)" : "Não convergiu com confiança"}</strong>
          <span class="stat-confidence">confiança ${data.confidence}</span>
        </div>
        <div class="stat-result-text">${data.recovered_message}</div>
        ${wordsHtml}
        <div class="stat-result-meta">
          <span>${data.evaluations.toLocaleString("pt-BR")} matrizes avaliadas</span>
          <span>${data.restarts} reinício(s)</span>
          <span>${data.elapsed_s}s de busca</span>
        </div>
        <p class="screen-sub" style="margin:12px 0 0; font-size:12.5px;">${verdict}</p>
      </div>`;
  } catch (e) {
    resultBox.innerHTML = `<div class="stat-result-card"><strong>Erro:</strong> não foi possível conectar ao container eve.</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "🧮 Tentar de novo";
  }
});

/* ---------------------------------------------------------
   TELA 9 — VALIDAÇÃO
   --------------------------------------------------------- */
function renderScreen9() {
  const cipherData = state.cipherData;
  const transmitData = state.transmitData;

  $("#validate-original").textContent = cipherData.cleaned_message;
  $("#validate-recovered").textContent = transmitData.recovered_message || "(não recuperada)";

  const banner = $("#validate-banner");
  const card = $("#validate-recovered-card");

  if (transmitData.cracked) {
    banner.className = "alert-banner alert-red";
    banner.innerHTML = `<span class="alert-icon">✓</span><div><strong>CRIPTOGRAFIA QUEBRADA COM SUCESSO</strong><span>Chave encontrada: <code>${transmitData.cracked_key}</code> · confiança estatística: ${transmitData.confidence}</span></div>`;
    card.style.borderColor = "rgba(255,92,92,0.4)";
  } else {
    banner.className = "alert-banner alert-amber";
    banner.innerHTML = `<span class="alert-icon">✗</span><div><strong>ATAQUE DE DICIONÁRIO FALHOU</strong><span>A chave usada por Alice não estava no dicionário de Eve — isso mostra o limite real desse tipo de ataque.</span></div>`;
    card.style.borderColor = "var(--grid-line)";
  }

  const bobBox = $("#bob-status-box");
  const ack = transmitData.bob_ack || {};
  if (ack.compromised) {
    bobBox.innerHTML = `<span class="hint-icon">B</span><div><strong>Bob recebeu a mensagem comprometida</strong><span>O texto já chega revelado por Eve: <code>${ack.message}</code></span></div>`;
  } else {
    bobBox.innerHTML = `<span class="hint-icon">B</span><div><strong>Bob recebeu apenas o texto cifrado</strong><span>Sem a chave correta, o conteúdo chega ilegível para qualquer um que o intercepte.</span></div>`;
  }
}

/* ---------------------------------------------------------
   TELA 10 — REINICIAR
   --------------------------------------------------------- */
$("#btn-restart").addEventListener("click", () => {
  state.cipherData = null;
  state.transmitData = null;
  state.dgIndex = 0;
  state.transmitStarted = false;
  state.attackRevealed = false;
  state.visitedMax = 1;
  if (state.dgAutoplay) clearInterval(state.dgAutoplay);
  state.dgAutoplay = null;
  goTo(1);
});

/* ---------------------------------------------------------
   INICIALIZAÇÃO
   --------------------------------------------------------- */
goTo(1);
loadWordlistHint();
