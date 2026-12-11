(function () {
  var prefersReduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* 1. LIVE RELEASE METADATA */
  fetch("/api/latest-release")
    .then(function (r) { return r.json(); })
    .then(function (data) {
      if (!data || !data.version) return;
      document.querySelectorAll(".js-version").forEach(function (el) {
        el.textContent = el.classList.contains("version-chip")
          ? "v" + data.version
          : data.version;
      });
      if (data.size_mb) {
        document.querySelectorAll(".js-size").forEach(function (el) {
          el.textContent = "~" + data.size_mb + " MB";
        });
      }
      if (data.download_url) {
        document.querySelectorAll(".js-download-link").forEach(function (el) {
          el.setAttribute("href", data.download_url);
        });
      }
    })
    .catch(function () {});

  /* 2. TOAST HELPER */
  var toastEl = document.getElementById("toast-banner");
  var toastTimer = null;
  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add("is-shown");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toastEl.classList.remove("is-shown");
    }, 3200);
  }

  /* 3. SCROLL PROGRESS BAR */
  var progressBar = document.getElementById("scroll-progress");
  function updateScrollProgress() {
    if (!progressBar) return;
    var scrollTop = window.scrollY || document.documentElement.scrollTop;
    var docHeight = document.documentElement.scrollHeight - window.innerHeight;
    var pct = docHeight > 0 ? Math.min(100, (scrollTop / docHeight) * 100) : 0;
    progressBar.style.width = pct + "%";
  }
  window.addEventListener("scroll", updateScrollProgress, { passive: true });
  updateScrollProgress();

  /* 4. JOYFUL FLOATING NOTES & CONFETTI SHAPES CANVAS */
  var joyCanvas = document.getElementById("joy-canvas");
  if (joyCanvas && !prefersReduced) {
    var jctx = joyCanvas.getContext("2d");
    var symbols = ["♪", "♫", "★", "✦", "♩"];
    var palette = ["#FF3B7F", "#FF7A1A", "#FFB800", "#00BFA6", "#7C3AED", "#0EA5E9"];
    var floaters = [];
    var mx = 0;
    var my = 0;

    function resizeJoy() {
      joyCanvas.width = window.innerWidth;
      joyCanvas.height = window.innerHeight;
    }
    resizeJoy();
    window.addEventListener("resize", resizeJoy);
    window.addEventListener("mousemove", function (e) {
      mx = (e.clientX / window.innerWidth - 0.5) * 16;
      my = (e.clientY / window.innerHeight - 0.5) * 16;
    }, { passive: true });

    var count = Math.min(30, Math.max(14, Math.floor(window.innerWidth / 48)));
    for (var i = 0; i < count; i++) {
      floaters.push({
        x: Math.random() * window.innerWidth,
        y: Math.random() * window.innerHeight,
        vy: 0.25 + Math.random() * 0.45,
        vx: (Math.random() - 0.5) * 0.25,
        size: 13 + Math.random() * 14,
        alpha: 0.14 + Math.random() * 0.16,
        color: palette[i % palette.length],
        sym: i % 2 === 0 ? symbols[i % symbols.length] : null,
        phase: Math.random() * Math.PI * 2
      });
    }

    function drawJoy() {
      jctx.clearRect(0, 0, joyCanvas.width, joyCanvas.height);
      for (var k = 0; k < floaters.length; k++) {
        var f = floaters[k];
        f.y -= f.vy;
        f.x += f.vx + Math.sin(f.phase) * 0.2;
        f.phase += 0.018;
        if (f.y < -30) {
          f.y = joyCanvas.height + 24;
          f.x = Math.random() * joyCanvas.width;
        }
        var px = f.x + mx * (f.size / 26);
        var py = f.y + my * (f.size / 26);
        jctx.save();
        jctx.globalAlpha = f.alpha;
        jctx.fillStyle = f.color;
        if (f.sym) {
          jctx.font = "700 " + f.size + "px 'Fredoka', sans-serif";
          jctx.fillText(f.sym, px, py);
        } else {
          jctx.beginPath();
          jctx.arc(px, py, f.size * 0.24, 0, Math.PI * 2);
          jctx.fill();
        }
        jctx.restore();
      }
      requestAnimationFrame(drawJoy);
    }
    requestAnimationFrame(drawJoy);
  }

  /* 5. CONFETTI BURST CANVAS */
  var confCanvas = document.getElementById("confetti-canvas");
  var confPieces = [];
  var confRunning = false;
  function resizeConfetti() {
    if (!confCanvas) return;
    confCanvas.width = window.innerWidth;
    confCanvas.height = window.innerHeight;
  }
  resizeConfetti();
  window.addEventListener("resize", resizeConfetti);

  function launchConfetti(originX, originY, amount) {
    if (!confCanvas || prefersReduced) return;
    var colors = ["#FF3B7F", "#FF7A1A", "#FFB800", "#00BFA6", "#7C3AED", "#0EA5E9"];
    var cx = originX || window.innerWidth / 2;
    var cy = originY || window.innerHeight * 0.35;
    var total = amount || 70;
    for (var i = 0; i < total; i++) {
      var angle = Math.random() * Math.PI * 2;
      var speed = 3.5 + Math.random() * 8.5;
      confPieces.push({
        x: cx,
        y: cy,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed - 4.5,
        w: 7 + Math.random() * 6,
        h: 4 + Math.random() * 4,
        rot: Math.random() * 360,
        vrot: (Math.random() - 0.5) * 14,
        color: colors[i % colors.length],
        life: 1
      });
    }
    if (!confRunning) {
      confRunning = true;
      requestAnimationFrame(stepConfetti);
    }
  }

  function stepConfetti() {
    if (!confCanvas) return;
    var ctx = confCanvas.getContext("2d");
    ctx.clearRect(0, 0, confCanvas.width, confCanvas.height);
    for (var i = confPieces.length - 1; i >= 0; i--) {
      var c = confPieces[i];
      c.x += c.vx;
      c.y += c.vy;
      c.vy += 0.24;
      c.vx *= 0.99;
      c.rot += c.vrot;
      c.life -= 0.014;
      if (c.life <= 0 || c.y > confCanvas.height + 24) {
        confPieces.splice(i, 1);
        continue;
      }
      ctx.save();
      ctx.globalAlpha = Math.max(0, c.life);
      ctx.translate(c.x, c.y);
      ctx.rotate((c.rot * Math.PI) / 180);
      ctx.fillStyle = c.color;
      ctx.fillRect(-c.w / 2, -c.h / 2, c.w, c.h);
      ctx.restore();
    }
    if (confPieces.length > 0) {
      requestAnimationFrame(stepConfetti);
    } else {
      confRunning = false;
      ctx.clearRect(0, 0, confCanvas.width, confCanvas.height);
    }
  }

  document.querySelectorAll(".js-download-link").forEach(function (link) {
    link.addEventListener("click", function () {
      var rect = link.getBoundingClientRect();
      launchConfetti(rect.left + rect.width / 2, rect.top + rect.height / 2, 85);
      showToast("🎉 Baixando o Meu Karaokê! Prepare o microfone!");
    });
  });

  /* 6. INTERACTIVE PARTY KARAOKE SIMULATOR */
  var queue = [
    {
      title: "Chitãozinho & Xororó — Evidências",
      singerSolo: "João",
      singerDuet: "João & Maria",
      lyrics: [
        "E nessa loucura de dizer que não te quero",
        "Vou negando as aparências, disfarçando as evidências",
        "Mas pra que viver fingindo se eu não posso enganar meu coração",
        "Eu sei que te amo!"
      ]
    },
    {
      title: "Legião Urbana — Tempo Perdido",
      singerSolo: "Carla",
      singerDuet: "Carla & Pedro",
      lyrics: [
        "Todos os dias quando acordo, não tenho mais o tempo que passou",
        "Mas tenho muito tempo, temos todo o tempo do mundo",
        "Todos os dias antes de dormir, lembro e esqueço como foi o dia",
        "Somos tão jovens..."
      ]
    },
    {
      title: "Ivete Sangalo — Sorte Grande (Poeira)",
      singerSolo: "Bia",
      singerDuet: "Bia & Lucas",
      lyrics: [
        "A minha sorte grande foi você cair do céu",
        "Minha paixão verdadeira, poeira, poeira!",
        "Levantou poeira! Poeira, poeira!",
        "A festa inteira cantando junto!"
      ]
    },
    {
      title: "Raça Negra — Cheia de Manias",
      singerSolo: "Rafael",
      singerDuet: "Rafael & Ana",
      lyrics: [
        "Cheia de manias, toda dengosa, menina bonita",
        "Sabe que é gostosa, com esse seu jeito faz o que quer de mim",
        "Domina o meu coração, eu fico sem saber o que fazer",
        "Dididididiê! A sala inteira cantando!"
      ]
    }
  ];

  var currentIdx = 0;
  var lyricIdx = 0;
  var sweepPct = 0;
  var isPlaying = true;
  var pitch = 0;
  var isDuet = true;
  var cheer = 96;

  var tvCard = document.getElementById("tv-card");
  var tvScreen = document.getElementById("demo-tv-screen");
  var tvStatusPill = document.getElementById("tv-status-pill");
  var tvSongTitle = document.getElementById("tv-song-title");
  var tvSingerLine = document.getElementById("tv-singer-line");
  var tvPitchBadge = document.getElementById("tv-pitch-badge");
  var tvDuetBadge = document.getElementById("tv-duet-badge");
  var lyricBase = document.getElementById("lyric-current-base");
  var lyricFill = document.getElementById("lyric-current-fill");
  var lyricNext = document.getElementById("lyric-next-line");
  var tvProgressBar = document.getElementById("tv-progress-bar");
  var tvUpNext = document.getElementById("tv-upnext-song");
  var queueCountEl = document.getElementById("queue-count");
  var etaChip = document.getElementById("eta-chip");
  var cheerScoreEl = document.getElementById("cheer-score");
  var pitchValEl = document.getElementById("pitch-val");
  var duetToggleBtn = document.getElementById("duet-toggle");
  var playToggleBtn = document.getElementById("play-toggle");
  var demoLayer = document.getElementById("demo-reactions");

  // Stage theme switcher (Festa na Sala / Churrasco Tropical / Balada Pop)
  var themeButtons = document.querySelectorAll(".theme-dot");
  var themeNames = { sunset: "☀️ Festa na Sala", tropical: "🌴 Churrasco Tropical", pop: "🎆 Balada Pop" };
  themeButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var theme = btn.getAttribute("data-theme");
      if (!tvScreen || !theme) return;
      themeButtons.forEach(function (b) { b.classList.remove("is-active"); });
      btn.classList.add("is-active");
      tvScreen.classList.remove("theme-sunset", "theme-tropical", "theme-pop");
      tvScreen.classList.add("theme-" + theme);
      popTV();
      showToast("Clima da TV: " + (themeNames[theme] || theme));
    });
  });

  function renderTV() {
    var song = queue[currentIdx];
    var nextSong = queue[(currentIdx + 1) % queue.length];
    if (tvSongTitle) tvSongTitle.textContent = song.title;
    if (tvSingerLine) {
      tvSingerLine.textContent = isDuet ? "🎤🎤 " + song.singerDuet : "🎤 " + song.singerSolo;
    }
    if (tvDuetBadge) tvDuetBadge.classList.toggle("is-hidden", !isDuet);
    if (tvPitchBadge) {
      var sign = pitch > 0 ? "+" : "";
      tvPitchBadge.textContent = pitch === 0 ? "Tom Original" : "Tom " + sign + pitch;
    }
    if (pitchValEl) pitchValEl.textContent = (pitch > 0 ? "+" : "") + pitch;
    if (tvUpNext) tvUpNext.textContent = nextSong.title;
    if (queueCountEl) queueCountEl.textContent = String(queue.length - 1);
    if (etaChip) etaChip.textContent = "Fila: " + queue.length + " músicas";
    renderLyricLine();
  }

  function renderLyricLine() {
    var song = queue[currentIdx];
    var curr = song.lyrics[lyricIdx % song.lyrics.length];
    var next = song.lyrics[(lyricIdx + 1) % song.lyrics.length];
    if (lyricBase) lyricBase.textContent = curr;
    if (lyricFill) {
      lyricFill.textContent = curr;
      lyricFill.style.setProperty("--sweep", sweepPct + "%");
    }
    if (lyricNext) lyricNext.textContent = next;
    if (tvProgressBar) {
      var totalPct = ((lyricIdx + sweepPct / 100) / song.lyrics.length) * 100;
      tvProgressBar.style.width = Math.min(100, totalPct) + "%";
    }
  }

  function popTV() {
    if (!tvCard) return;
    tvCard.classList.add("song-pop");
    setTimeout(function () { tvCard.classList.remove("song-pop"); }, 260);
  }

  function nextSong(withToast) {
    currentIdx = (currentIdx + 1) % queue.length;
    lyricIdx = 0;
    sweepPct = 0;
    renderTV();
    popTV();
    if (withToast) showToast("🎶 Tocando agora: " + queue[currentIdx].title);
  }

  setInterval(function () {
    if (!isPlaying) return;
    sweepPct += 1.45;
    if (sweepPct >= 100) {
      sweepPct = 0;
      lyricIdx++;
      if (lyricIdx >= queue[currentIdx].lyrics.length) {
        nextSong(false);
        return;
      }
    }
    renderLyricLine();
  }, 60);

  var pitchDown = document.getElementById("pitch-down");
  var pitchUp = document.getElementById("pitch-up");
  if (pitchDown) {
    pitchDown.addEventListener("click", function () {
      pitch = Math.max(-6, pitch - 1);
      renderTV();
    });
  }
  if (pitchUp) {
    pitchUp.addEventListener("click", function () {
      pitch = Math.min(6, pitch + 1);
      renderTV();
    });
  }

  if (duetToggleBtn) {
    duetToggleBtn.addEventListener("click", function () {
      isDuet = !isDuet;
      duetToggleBtn.classList.toggle("is-active", isDuet);
      duetToggleBtn.textContent = isDuet ? "🎤🎤 Dueto" : "🎤 Solo";
      renderTV();
      showToast(isDuet ? "🎤🎤 Modo Dueto ligado! Chama alguém pra cantar!" : "🎤 Modo Solo ativado!");
    });
  }

  if (playToggleBtn) {
    playToggleBtn.addEventListener("click", function () {
      isPlaying = !isPlaying;
      playToggleBtn.textContent = isPlaying ? "⏸" : "▶";
      if (tvScreen) tvScreen.classList.toggle("is-paused", !isPlaying);
      if (tvStatusPill) {
        tvStatusPill.classList.toggle("is-paused", !isPlaying);
        tvStatusPill.innerHTML = isPlaying
          ? '<span class="live-dot"></span> AO VIVO'
          : '<span class="live-dot"></span> PAUSADO';
      }
    });
  }

  var skipBtn = document.getElementById("skip-btn");
  if (skipBtn) {
    skipBtn.addEventListener("click", function () {
      nextSong(true);
    });
  }

  var quickForm = document.getElementById("quick-queue-form");
  var quickInput = document.getElementById("quick-song-input");
  if (quickForm && quickInput) {
    quickForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var raw = quickInput.value.trim();
      if (!raw) return;
      queue.splice(currentIdx + 1, 0, {
        title: raw,
        singerSolo: "Você",
        singerDuet: "Você & Galera",
        lyrics: [
          "Solte a voz cantando: " + raw + " ♪",
          "Todo mundo batendo palma na sala!",
          "Escolha o tom perfeito e mande reações ao vivo!",
          "Meu Karaokê — alegria garantida!"
        ]
      });
      quickInput.value = "";
      renderTV();
      popTV();
      spawnReaction("🎉", true);
      if (tvCard) {
        var r = tvCard.getBoundingClientRect();
        launchConfetti(r.left + r.width / 2, r.top + r.height / 2, 42);
      }
      showToast('🎶 "' + raw + '" entrou como próxima da fila!');
    });
  }

  function spawnReaction(emoji, boost) {
    if (!demoLayer) return;
    var el = document.createElement("span");
    el.className = "joy-bubble";
    el.textContent = emoji;
    el.style.left = (10 + Math.random() * 80) + "%";
    el.style.setProperty("--sway", (Math.random() > 0.5 ? 1 : -1) * (10 + Math.random() * 18) + "px");
    el.style.setProperty("--dur", (2.0 + Math.random() * 0.9) + "s");
    demoLayer.appendChild(el);
    setTimeout(function () {
      if (el.parentNode) el.parentNode.removeChild(el);
    }, 3000);

    if (boost && cheerScoreEl) {
      cheer = Math.min(100, cheer + 2);
      cheerScoreEl.textContent = cheer + "%";
      cheerScoreEl.classList.add("bump");
      setTimeout(function () { cheerScoreEl.classList.remove("bump"); }, 180);
      if (cheer === 100 && tvCard) {
        var r = tvCard.getBoundingClientRect();
        launchConfetti(r.left + r.width / 2, r.top + r.height / 2, 45);
        cheer = 94;
      }
    }
  }

  document.querySelectorAll(".react-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var emoji = btn.getAttribute("data-emoji");
      if (emoji) {
        spawnReaction(emoji, true);
        spawnReaction(emoji, false);
      }
    });
  });

  var ambient = ["🎉", "👏", "❤️", "🔥", "🕺", "⭐"];
  setInterval(function () {
    if (isPlaying) {
      spawnReaction(ambient[Math.floor(Math.random() * ambient.length)], false);
    }
  }, 3100);

  renderTV();

  /* 7. INTERACTIVE 3-STEP PREVIEW */
  var stepData = [
    {
      icon: "💿",
      title: "Instalação rápida e 100% em Português",
      desc: "O instalador cria o atalho na Área de Trabalho, inclui tudo que precisa para baixar e tocar músicas e libera o Firewall do Windows automaticamente.",
      badge: "Passo 1 de 3"
    },
    {
      icon: "📺",
      title: "Sua TV vira um palco em tela cheia",
      desc: "Conecte o HDMI, escolha a Tela da TV direto nas configurações do Meu Karaokê e pronto: letras grandes, QR Code e animações lindas na sala!",
      badge: "Passo 2 de 3"
    },
    {
      icon: "🎉",
      title: "Todo mundo participando pelo celular!",
      desc: "Os convidados apontam a câmera para a TV, pesquisam músicas no YouTube, ajustam o tom, ligam o Modo Dueto e mandam aplausos ao vivo!",
      badge: "Passo 3 de 3"
    }
  ];

  var stepButtons = document.querySelectorAll(".step-card");
  var stepPreview = document.getElementById("step-preview");
  var spIcon = document.getElementById("step-preview-icon");
  var spTitle = document.getElementById("step-preview-title");
  var spDesc = document.getElementById("step-preview-desc");
  var spBadge = document.getElementById("step-preview-badge");

  stepButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var idx = Number(btn.getAttribute("data-step")) || 0;
      stepButtons.forEach(function (b) { b.classList.remove("is-active"); });
      btn.classList.add("is-active");
      var item = stepData[idx];
      if (!item) return;
      if (spIcon) spIcon.textContent = item.icon;
      if (spTitle) spTitle.textContent = item.title;
      if (spDesc) spDesc.textContent = item.desc;
      if (spBadge) spBadge.textContent = item.badge;
      if (stepPreview) {
        stepPreview.classList.remove("pop");
        void stepPreview.offsetWidth;
        stepPreview.classList.add("pop");
        setTimeout(function () { stepPreview.classList.remove("pop"); }, 220);
      }
    });
  });

  /* 8. SCROLL-REVEAL & ANIMATED COUNTERS */
  var revealEls = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && !prefersReduced) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12 });
    revealEls.forEach(function (el) { io.observe(el); });
  } else {
    revealEls.forEach(function (el) { el.classList.add("is-visible"); });
  }

  var counterEls = document.querySelectorAll(".counter");
  if ("IntersectionObserver" in window && !prefersReduced) {
    var cio = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target;
        var target = Number(el.getAttribute("data-target")) || 0;
        var suffix = el.getAttribute("data-suffix") || "";
        var duration = 850;
        var startTime = performance.now();
        function tick(now) {
          var progress = Math.min(1, (now - startTime) / duration);
          var eased = 1 - Math.pow(1 - progress, 3);
          el.textContent = Math.round(target * eased) + suffix;
          if (progress < 1) requestAnimationFrame(tick);
        }
        requestAnimationFrame(tick);
        cio.unobserve(el);
      });
    }, { threshold: 0.35 });
    counterEls.forEach(function (el) { cio.observe(el); });
  }
})();
