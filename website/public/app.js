const releaseInfo = document.getElementById("release-info");

fetch("/api/latest-release")
  .then((response) => (response.ok ? response.json() : null))
  .then((release) => {
    if (!release?.version) return;
    const parts = ["", `Versão ${release.version}`];
    if (release.size_mb > 0) parts.push(`${release.size_mb} MB`);
    if (releaseInfo) releaseInfo.textContent = parts.join(" · ");
  })
  .catch(() => {
    // The download link works independently of the version label.
  });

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
