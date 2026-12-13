const releaseInfo = document.getElementById("release-info");
const heroDownloadBtn = document.getElementById("hero-download-btn");

function detectVisitorOS() {
  const ua = (navigator.userAgent || "").toLowerCase();
  const plat = (navigator.platform || "").toLowerCase();
  if (plat.includes("mac") || ua.includes("mac os")) return "macos";
  if (plat.includes("linux") || (ua.includes("linux") && !ua.includes("android"))) return "linux";
  return "windows";
}

fetch("/api/latest-release")
  .then((response) => (response.ok ? response.json() : null))
  .then((release) => {
    if (!release?.version) return;
    const os = detectVisitorOS();
    const p = release.platforms || {};
    let activeSize = release.size_mb;

    if (heroDownloadBtn) {
      if (os === "macos" && p.macos) {
        heroDownloadBtn.href = "/download/macos";
        heroDownloadBtn.removeAttribute("target");
        heroDownloadBtn.removeAttribute("rel");
        heroDownloadBtn.innerHTML = 'Baixar grátis para macOS <span aria-hidden="true">↓</span>';
        activeSize = p.macos.size_mb || activeSize;
      } else if (os === "linux" && (p.linux_deb || p.linux_appimage)) {
        heroDownloadBtn.href = p.linux_deb ? "/download/linux-deb" : "/download/linux-appimage";
        heroDownloadBtn.removeAttribute("target");
        heroDownloadBtn.removeAttribute("rel");
        heroDownloadBtn.innerHTML = 'Baixar grátis para Linux <span aria-hidden="true">↓</span>';
        activeSize = (p.linux_deb || p.linux_appimage).size_mb || activeSize;
      }
    }

    const parts = ["", `Versão ${release.version}`];
    if (activeSize > 0) parts.push(`${activeSize} MB`);
    if (releaseInfo) releaseInfo.textContent = parts.join(" · ");
  })
  .catch(() => {
    // The download link works independently of the version label.
  });

/* REAL APP SCREENSHOTS GALLERY */
const realScreens = [
  {
    src: "/assets/screens/tv-splash.png?v=7",
    title: "Meu Karaokê v1.0 — Tela da TV",
    alt: "Tela real da TV do Meu Karaokê v1.0 tocando Anitta - Você Já Sabe com letra sincronizada, QR Code e próxima música",
    desc: "Tela em tela cheia na TV tocando Anitta - Você Já Sabe, com letra sincronizada, cantor atual, próxima música na fila e QR Code para pedir direto do celular.",
  },
  {
    src: "/assets/screens/home-panel.png?v=6",
    title: "Meu Karaokê v1.0 — Painel Inicial e Reações",
    alt: "Tela inicial do Meu Karaokê v1.0 com busca unificada, modo claro/escuro, reações na TV e modo dueto",
    desc: "Controle pelo celular ou PC com busca unificada, alternância Modo Claro/Escuro, Modo Dueto em 1 toque e reações ao vivo para a TV.",
  },
  {
    src: "/assets/screens/search-youtube.png?v=7",
    title: "Meu Karaokê v1.0 — Busca no YouTube e Playlists",
    alt: "Tela real de busca no YouTube por Anitta no Meu Karaokê v1.0 com aviso de músicas já baixadas, miniaturas e Importar Playlist",
    desc: "Busca real no YouTube com miniaturas, aviso de músicas parecidas já na biblioteca, sugestões por estilo e Importação de Playlists inteiras.",
  },
  {
    src: "/assets/screens/browse-library.png?v=6",
    title: "Meu Karaokê v1.0 — Biblioteca A–Z Offline",
    alt: "Biblioteca de músicas do Meu Karaokê v1.0 organizada de A a Z",
    desc: "Todas as suas músicas salvas no computador organizadas de A a Z, prontas para cantar mesmo em festas sem internet.",
  },
  {
    src: "/assets/screens/settings-panel.png?v=6",
    title: "Meu Karaokê v1.0 — Configurações e Ferramentas",
    alt: "Painel de Configurações do Meu Karaokê v1.0 com seleção de fundos animados, organizador de biblioteca e logs",
    desc: "Personalize a animação de fundo da TV, pasta de MP3 de intervalo, monitor da TV, organizador de nomes em lote, backup .zip e atualizações automáticas.",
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

/* PIX DONATION COPY BUTTON */
const copyPixBtn = document.getElementById("site-copy-pix");
const pixKeyEl = document.getElementById("site-pix-key");
const pixFeedback = document.getElementById("site-pix-feedback");
copyPixBtn?.addEventListener("click", () => {
  const key = pixKeyEl?.textContent?.trim() || "alemaia@alemaia.com.br";
  const done = () => {
    if (pixFeedback) pixFeedback.textContent = "Chave Pix copiada! Obrigado pelo apoio 💜";
    copyPixBtn.textContent = "Copiado ✓";
    setTimeout(() => { copyPixBtn.textContent = "Copiar Pix"; }, 2200);
  };
  if (navigator.clipboard) {
    navigator.clipboard.writeText(key).then(done).catch(done);
  } else {
    done();
  }
});
