const releaseInfo = document.getElementById("release-info");

fetch("/api/latest-release")
  .then((response) => response.ok ? response.json() : null)
  .then((release) => {
    if (!release?.version) return;
    const parts = ["", `Versão ${release.version}`];
    if (release.size_mb > 0) parts.push(`${release.size_mb} MB`);
    releaseInfo.textContent = parts.join(" · ");
  })
  .catch(() => {
    // The download link works independently of the version label.
  });

const screen = document.getElementById("tv-screen");
const tvState = document.getElementById("tv-state");
const tvPitch = document.getElementById("tv-pitch");
const songTitle = document.getElementById("song-title");
const songSinger = document.getElementById("song-singer");
const tvLine = document.getElementById("tv-line");
const nextSong = document.getElementById("next-song");
const progressFill = document.getElementById("progress-fill");
const queueCount = document.getElementById("queue-count");
const songInput = document.getElementById("song-input");
const pitchValue = document.getElementById("pitch-value");
const pitchDown = document.getElementById("pitch-down");
const pitchUp = document.getElementById("pitch-up");
const duetButton = document.getElementById("duet");
const playButton = document.getElementById("play");
const feedback = document.getElementById("demo-feedback");
const reactions = document.getElementById("reactions");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const themeButtons = document.querySelectorAll(".theme-options button");

const queue = [
  { title: "Evidências", artist: "Chitãozinho & Xororó" },
  { title: "Tempo Perdido", artist: "Legião Urbana" },
  { title: "Garota de Ipanema", artist: "Tom Jobim e Vinicius de Moraes" },
];
const demoLines = [
  "Hoje a sala inteira vai cantar!",
  "Quem vai puxar o próximo refrão?",
  "A plateia já está batendo palma!",
];
const tickMs = 150;
const lineMs = 4500;
const songMs = lineMs * demoLines.length;
let elapsed = 0;
let pitch = 0;
let duet = true;
let playing = !reducedMotion.matches;
let onScreen = false;

function renderProgress() {
  tvLine.textContent = demoLines[Math.floor(elapsed / lineMs)];
  progressFill.style.width = `${100 * elapsed / songMs}%`;
}

function renderQueue() {
  const [current, next] = queue;
  songTitle.textContent = current.title;
  songSinger.textContent = `${current.artist} · ${duet ? "Dueto" : "Solo"}`;
  nextSong.textContent = next.title;
  queueCount.textContent = `${queue.length - 1} na fila`;
  renderProgress();
}

function advanceSong() {
  queue.push(queue.shift());
  elapsed = 0;
  renderQueue();
}

function renderPitch() {
  const signed = pitch > 0 ? `+${pitch}` : String(pitch);
  pitchValue.value = signed;
  tvPitch.textContent = pitch === 0 ? "Tom original" : `Tom ${signed}`;
  pitchDown.disabled = pitch === -6;
  pitchUp.disabled = pitch === 6;
}

function renderPlayback() {
  const action = playing ? "Pausar" : "Continuar";
  tvState.textContent = playing ? "Tocando na simulação" : "Simulação pausada";
  playButton.textContent = playing ? "Ⅱ" : "▶";
  playButton.setAttribute("aria-label", action);
  playButton.title = action;
}

new IntersectionObserver(([entry]) => {
  onScreen = entry.isIntersecting;
}).observe(screen);

setInterval(() => {
  if (!playing || !onScreen || document.hidden) return;
  elapsed += tickMs;
  if (elapsed >= songMs) {
    advanceSong();
    return;
  }
  renderProgress();
}, tickMs);

pitchDown.addEventListener("click", () => {
  pitch -= 1;
  renderPitch();
});

pitchUp.addEventListener("click", () => {
  pitch += 1;
  renderPitch();
});

duetButton.addEventListener("click", () => {
  duet = !duet;
  duetButton.setAttribute("aria-pressed", duet);
  duetButton.textContent = duet ? "Dueto" : "Solo";
  renderQueue();
});

playButton.addEventListener("click", () => {
  playing = !playing;
  renderPlayback();
});

document.getElementById("skip").addEventListener("click", () => {
  advanceSong();
  feedback.textContent = `Tocando agora na simulação: ${queue[0].title}.`;
});

songInput.addEventListener("input", () => songInput.setCustomValidity(""));

document.getElementById("queue-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const title = songInput.value.trim();
  if (!title) {
    songInput.setCustomValidity("Digite o nome de uma música.");
    songInput.reportValidity();
    return;
  }

  queue.splice(1, 0, { title, artist: "Seu pedido" });
  songInput.value = "";
  renderQueue();
  feedback.textContent = `“${title}” é a próxima música.`;
});

themeButtons.forEach((button) => {
  button.addEventListener("click", () => {
    screen.dataset.theme = button.dataset.theme;
    themeButtons.forEach((option) => option.setAttribute("aria-pressed", option === button));
  });
});

document.querySelectorAll("[data-reaction]").forEach((button) => {
  button.addEventListener("click", () => {
    const reaction = document.createElement("span");
    reaction.className = "reaction";
    reaction.textContent = button.dataset.reaction;
    reaction.style.left = `${12 + Math.random() * 72}%`;
    reactions.append(reaction);
    setTimeout(() => reaction.remove(), 1700);
    feedback.textContent = `Reação enviada para a TV ${button.dataset.reaction}`;
  });
});

renderQueue();
renderPitch();
renderPlayback();

/* REAL APP SCREENSHOTS GALLERY */
const realScreens = [
  {
    src: "/assets/screens/tv-splash.png",
    title: "Meu Karaokê — Tela da TV",
    alt: "Tela real da TV do Meu Karaokê com logo, relógio e QR Code",
    desc: "Tela em tela cheia na TV com logo, relógio e QR Code para os convidados entrarem pelo celular sem instalar nada.",
  },
  {
    src: "/assets/screens/home-panel.png",
    title: "Meu Karaokê — Painel Inicial e Reações",
    alt: "Tela inicial do Meu Karaokê com busca unificada, reações na TV e modo dueto",
    desc: "Controle pelo celular ou PC com busca unificada, Modo Dueto em 1 toque e reações animadas enviadas ao vivo para a TV.",
  },
  {
    src: "/assets/screens/search-youtube.png",
    title: "Meu Karaokê — Busca no YouTube",
    alt: "Tela de busca no YouTube do Meu Karaokê com sugestões rápidas por estilo musical",
    desc: "Encontre qualquer música no YouTube com sugestões rápidas por estilo musical, paginação sem repetidos e limpeza automática do nome.",
  },
  {
    src: "/assets/screens/browse-library.png",
    title: "Meu Karaokê — Biblioteca A–Z Offline",
    alt: "Biblioteca de músicas do Meu Karaokê organizada de A a Z",
    desc: "Todas as suas músicas salvas no computador organizadas de A a Z, prontas para cantar mesmo em festas sem internet.",
  },
];

const screenImg = document.getElementById("screen-image");
const screenChromeTitle = document.getElementById("screen-chrome-title");
const screenDesc = document.getElementById("screen-desc");
const screenCounter = document.getElementById("screen-counter");
const screenTabs = document.querySelectorAll(".screen-tab");
const lightbox = document.getElementById("screen-lightbox");
const lightboxImg = document.getElementById("lightbox-img");
const lightboxCaption = document.getElementById("lightbox-caption");
let screenIdx = 0;

function showRealScreen(idx) {
  if (!screenImg) return;
  screenIdx = (idx + realScreens.length) % realScreens.length;
  const item = realScreens[screenIdx];
  screenImg.classList.add("is-fading");
  setTimeout(() => {
    screenImg.src = item.src;
    screenImg.alt = item.alt;
    screenImg.classList.remove("is-fading");
  }, 110);
  if (screenChromeTitle) screenChromeTitle.textContent = item.title;
  if (screenDesc) screenDesc.textContent = item.desc;
  if (screenCounter) screenCounter.textContent = `${screenIdx + 1} / ${realScreens.length}`;
  screenTabs.forEach((tab, i) => tab.setAttribute("aria-selected", String(i === screenIdx)));
}

screenTabs.forEach((tab) => {
  tab.addEventListener("click", () => showRealScreen(Number(tab.dataset.screen) || 0));
});
document.getElementById("screen-prev")?.addEventListener("click", () => showRealScreen(screenIdx - 1));
document.getElementById("screen-next")?.addEventListener("click", () => showRealScreen(screenIdx + 1));

function openLightbox() {
  if (!lightbox || !lightboxImg) return;
  const item = realScreens[screenIdx];
  lightboxImg.src = item.src;
  lightboxImg.alt = item.alt;
  if (lightboxCaption) lightboxCaption.textContent = item.desc;
  lightbox.hidden = false;
}
function closeLightbox() {
  if (lightbox) lightbox.hidden = true;
}
document.getElementById("screen-zoom-btn")?.addEventListener("click", openLightbox);
screenImg?.addEventListener("click", openLightbox);
document.getElementById("lightbox-close")?.addEventListener("click", closeLightbox);
lightbox?.addEventListener("click", (e) => {
  if (e.target === lightbox) closeLightbox();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && lightbox && !lightbox.hidden) closeLightbox();
});
