(function () {
  var prefersReduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------------------------------------------------------
   * 1. LIVE RELEASE METADATA (GitHub Releases via /api/latest-release)
   * --------------------------------------------------------- */
  fetch("/api/latest-release")
    .then(function (r) { return r.json(); })
    .then(function (data) {
      if (!data || !data.version) return;
      document.querySelectorAll(".js-version").forEach(function (el) {
        el.textContent = el.classList.contains("version-pill")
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

  /* ---------------------------------------------------------
   * 2. TOAST HELPER
   * --------------------------------------------------------- */
  var toastEl = document.getElementById("toast-banner");
  var toastTimer = null;
  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add("is-shown");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toastEl.classList.remove("is-shown");
    }, 3000);
  }

  /* ---------------------------------------------------------
   * 3. SCROLL PROGRESS BAR
   * --------------------------------------------------------- */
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

  /* ---------------------------------------------------------
   * 4. STAGE PARTICLES CANVAS (Floating musical notes & bokeh)
   * --------------------------------------------------------- */
  var stageCanvas = document.getElementById("stage-canvas");
  if (stageCanvas && !prefersReduced) {
    var sctx = stageCanvas.getContext("2d");
    var notes = ["♪", "♫", "✦", "♩"];
    var colors = ["rgba(45,212,191,", "rgba(96,165,250,", "rgba(244,63,94,", "rgba(251,191,36,"];
    var particles = [];
    var mouseX = 0;
    var mouseY = 0;

    function resizeStage() {
      stageCanvas.width = window.innerWidth;
      stageCanvas.height = window.innerHeight;
    }
    resizeStage();
    window.addEventListener("resize", resizeStage);
    window.addEventListener("mousemove", function (e) {
      mouseX = (e.clientX / window.innerWidth - 0.5) * 18;
      mouseY = (e.clientY / window.innerHeight - 0.5) * 18;
    }, { passive: true });

    var count = Math.min(34, Math.max(16, Math.floor(window.innerWidth / 44)));
    for (var i = 0; i < count; i++) {
      particles.push({
        x: Math.random() * window.innerWidth,
        y: Math.random() * window.innerHeight,
        vy: 0.22 + Math.random() * 0.45,
        vx: (Math.random() - 0.5) * 0.25,
        size: 11 + Math.random() * 14,
        alpha: 0.08 + Math.random() * 0.16,
        color: colors[i % colors.length],
        char: i % 3 === 0 ? notes[i % notes.length] : null,
        phase: Math.random() * Math.PI * 2
      });
    }

    function drawStage() {
      sctx.clearRect(0, 0, stageCanvas.width, stageCanvas.height);
      for (var j = 0; j < particles.length; j++) {
        var p = particles[j];
        p.y -= p.vy;
        p.x += p.vx + Math.sin(p.phase) * 0.15;
        p.phase += 0.015;
        if (p.y < -30) {
          p.y = stageCanvas.height + 20;
          p.x = Math.random() * stageCanvas.width;
        }
        var px = p.x + mouseX * (p.size / 25);
        var py = p.y + mouseY * (p.size / 25);
        sctx.fillStyle = p.color + p.alpha + ")";
        if (p.char) {
          sctx.font = "700 " + p.size + "px 'Plus Jakarta Sans', sans-serif";
          sctx.fillText(p.char, px, py);
        } else {
          sctx.beginPath();
          sctx.arc(px, py, p.size * 0.18, 0, Math.PI * 2);
          sctx.fill();
        }
      }
      requestAnimationFrame(drawStage);
    }
    requestAnimationFrame(drawStage);
  }

  /* ---------------------------------------------------------
   * 5. CONFETTI BURST CANVAS
   * --------------------------------------------------------- */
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
    var palette = ["#2dd4bf", "#3b82f6", "#f43f5e", "#fbbf24", "#a855f7", "#f8fafc"];
    var cx = originX || window.innerWidth / 2;
    var cy = originY || window.innerHeight * 0.35;
    var total = amount || 65;
    for (var i = 0; i < total; i++) {
      var angle = Math.random() * Math.PI * 2;
      var speed = 3 + Math.random() * 8;
      confPieces.push({
        x: cx,
        y: cy,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed - 4,
        w: 6 + Math.random() * 6,
        h: 4 + Math.random() * 4,
        rot: Math.random() * 360,
        vrot: (Math.random() - 0.5) * 12,
        color: palette[i % palette.length],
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
      c.vy += 0.22;
      c.vx *= 0.99;
      c.rot += c.vrot;
      c.life -= 0.014;
      if (c.life <= 0 || c.y > confCanvas.height + 20) {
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
    link.addEventListener("click", function (e) {
      var rect = link.getBoundingClientRect();
      launchConfetti(rect.left + rect.width / 2, rect.top + rect.height / 2, 75);
      showToast("Iniciando download do Meu Karaokê para Windows...");
    });
  });

  /* ---------------------------------------------------------
   * 6. INTERACTIVE KARAOKE TV + SMARTPHONE SIMULATOR
   * --------------------------------------------------------- */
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
      title: "Bruno & Marrone — Boate Azul",
      singerSolo: "Rafael",
      singerDuet: "Rafael & Ana",
      lyrics: [
        "Doente de amor, procurei remédio na vida noturna",
        "Com a flor da noite em uma boate aqui na zona sul",
        "A dor do amor é com outro amor que a gente cura",
        "Vim curar a dor deste mal de amor na boate azul"
      ]
    },
    {
      title: "Raça Negra — Cheia de Manias",
      singerSolo: "Lucas",
      singerDuet: "Lucas & Bia",
      lyrics: [
        "Cheia de manias, toda dengosa, menina bonita",
        "Sabe que é gostosa, com esse seu jeito faz o que quer de mim",
        "Domina o meu coração, eu fico sem saber o que fazer",
        "Quero te deixar, você não quer, não quer!"
      ]
    }
  ];

  var currentIdx = 0;
  var lyricIdx = 0;
  var sweepPct = 0;
  var isPlaying = true;
  var pitch = 0;
  var isDuet = true;
  var hype = 92;

  var tvFrame = document.getElementById("tv-frame");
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
  var hypeScoreEl = document.getElementById("hype-score");
  var pitchValEl = document.getElementById("pitch-val");
  var duetToggleBtn = document.getElementById("duet-toggle");
  var playToggleBtn = document.getElementById("play-toggle");
  var demoLayer = document.getElementById("demo-reactions");

  function renderTV() {
    var song = queue[currentIdx];
    var nextSong = queue[(currentIdx + 1) % queue.length];
    if (tvSongTitle) tvSongTitle.textContent = song.title;
    if (tvSingerLine) {
      tvSingerLine.textContent = isDuet ? "🎤🎤 " + song.singerDuet : "🎤 " + song.singerSolo;
    }
    if (tvDuetBadge) {
      tvDuetBadge.classList.toggle("is-hidden", !isDuet);
    }
    if (tvPitchBadge) {
      var sign = pitch > 0 ? "+" : "";
      tvPitchBadge.textContent = pitch === 0 ? "Tom: Original (0)" : "Tom: " + sign + pitch + " semitons";
    }
    if (pitchValEl) {
      pitchValEl.textContent = (pitch > 0 ? "+" : "") + pitch;
    }
    if (tvScreen) {
      tvScreen.style.filter = pitch !== 0 ? "hue-rotate(" + (pitch * 8) + "deg)" : "";
    }
    if (tvUpNext) tvUpNext.textContent = nextSong.title;
    if (queueCountEl) queueCountEl.textContent = String(queue.length - 1);
    if (etaChip) {
      var mins = Math.max(2, (queue.length - 1) * 3);
      etaChip.textContent = "Fila: " + queue.length + " músicas (~" + mins + " min)";
    }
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

  function flashTV() {
    if (!tvFrame) return;
    tvFrame.classList.add("song-flash");
    setTimeout(function () { tvFrame.classList.remove("song-flash"); }, 480);
  }

  function nextSong(withToast) {
    currentIdx = (currentIdx + 1) % queue.length;
    lyricIdx = 0;
    sweepPct = 0;
    renderTV();
    flashTV();
    if (withToast) showToast("Tocando agora: " + queue[currentIdx].title);
  }

  // Karaoke lyric sweep loop (~25 fps)
  setInterval(function () {
    if (!isPlaying) return;
    sweepPct += 1.4;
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

  // Pitch buttons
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

  // Duet toggle
  if (duetToggleBtn) {
    duetToggleBtn.addEventListener("click", function () {
      isDuet = !isDuet;
      duetToggleBtn.classList.toggle("is-active", isDuet);
      duetToggleBtn.textContent = isDuet ? "🎤🎤 Dueto" : "🎤 Solo";
      renderTV();
      showToast(isDuet ? "Modo Dueto ativado!" : "Modo Solo ativado!");
    });
  }

  // Play/Pause toggle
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

  // Skip button
  var skipBtn = document.getElementById("skip-btn");
  if (skipBtn) {
    skipBtn.addEventListener("click", function () {
      nextSong(true);
    });
  }

  // Quick Add Song to Queue
  var quickForm = document.getElementById("quick-queue-form");
  var quickInput = document.getElementById("quick-song-input");
  if (quickForm && quickInput) {
    quickForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var raw = quickInput.value.trim();
      if (!raw) return;
      var newEntry = {
        title: raw,
        singerSolo: "Você",
        singerDuet: "Você & Convidado",
        lyrics: [
          "Solte a voz cantando: " + raw + " ♪",
          "A plateia está animada acompanhando no telão!",
          "Controle o tom, o dueto e as reações pelo celular",
          "Meu Karaokê — a festa é toda sua!"
        ]
      };
      // Insert right after current song so user sees it immediately in "A seguir"
      queue.splice(currentIdx + 1, 0, newEntry);
      quickInput.value = "";
      renderTV();
      flashTV();
      spawnReaction("🎉");
      showToast('"' + raw + '" adicionada como próxima da fila!');
    });
  }

  // Live Reactions + Animômetro
  function spawnReaction(emoji, boostHype) {
    if (!demoLayer) return;
    var el = document.createElement("span");
    el.className = "demo-bubble";
    el.textContent = emoji;
    el.style.left = (10 + Math.random() * 80) + "%";
    el.style.setProperty("--sway", (Math.random() > 0.5 ? 1 : -1) * (10 + Math.random() * 18) + "px");
    el.style.setProperty("--dur", (2.1 + Math.random() * 0.9) + "s");
    demoLayer.appendChild(el);
    setTimeout(function () {
      if (el.parentNode) el.parentNode.removeChild(el);
    }, 3100);

    if (boostHype && hypeScoreEl) {
      hype = Math.min(100, hype + 2);
      hypeScoreEl.textContent = hype + "%";
      hypeScoreEl.classList.add("bump");
      setTimeout(function () { hypeScoreEl.classList.remove("bump"); }, 180);
      if (hype === 100 && tvFrame) {
        var r = tvFrame.getBoundingClientRect();
        launchConfetti(r.left + r.width / 2, r.top + r.height / 2, 40);
        hype = 94;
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

  var ambient = ["👏", "🔥", "❤️", "⭐", "🎉"];
  setInterval(function () {
    if (isPlaying) {
      spawnReaction(ambient[Math.floor(Math.random() * ambient.length)], false);
    }
  }, 3400);

  renderTV();

  /* ---------------------------------------------------------
   * 7. SPOTLIGHT & SUBTLE 3D TILT CARDS
   * --------------------------------------------------------- */
  if (!prefersReduced) {
    document.querySelectorAll(".spotlight-card").forEach(function (card) {
      card.addEventListener("mousemove", function (e) {
        var rect = card.getBoundingClientRect();
        var x = e.clientX - rect.left;
        var y = e.clientY - rect.top;
        card.style.setProperty("--mx", x + "px");
        card.style.setProperty("--my", y + "px");
        var rx = ((y / rect.height) - 0.5) * -6;
        var ry = ((x / rect.width) - 0.5) * 6;
        card.style.transform = "perspective(900px) rotateX(" + rx.toFixed(2) + "deg) rotateY(" + ry.toFixed(2) + "deg) translateY(-4px)";
      });
      card.addEventListener("mouseleave", function () {
        card.style.transform = "";
      });
    });
  }

  /* ---------------------------------------------------------
   * 8. INTERACTIVE 3-STEP PREVIEW
   * --------------------------------------------------------- */
  var stepData = [
    {
      icon: "💿",
      title: "Instalação guiada em Português — zero complicação",
      desc: "O assistente cria o atalho na Área de Trabalho, inclui FFmpeg/yt-dlp/Deno e libera a porta 5555 no Firewall do Windows automaticamente.",
      badge: "Passo 1 de 3"
    },
    {
      icon: "📺",
      title: "Tela cheia automática no monitor da sua TV",
      desc: "Com o cabo HDMI conectado, escolha 'Tela 2 (TV)' direto nas configurações do Meu Karaokê e deixe o notebook livre enquanto a TV vira o palco.",
      badge: "Passo 2 de 3"
    },
    {
      icon: "📱",
      title: "QR Code na TV → Festa comandada pelos convidados",
      desc: "Todos escaneiam com a câmera do celular, pesquisam músicas no YouTube, escolhem o tom, ativam Modo Dueto e mandam reações ao vivo!",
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

  /* ---------------------------------------------------------
   * 9. SCROLL-REVEAL & ANIMATED COUNTERS
   * --------------------------------------------------------- */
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
        var start = 0;
        var duration = 900;
        var startTime = performance.now();
        function tick(now) {
          var progress = Math.min(1, (now - startTime) / duration);
          var eased = 1 - Math.pow(1 - progress, 3);
          var val = Math.round(start + (target - start) * eased);
          el.textContent = val + suffix;
          if (progress < 1) requestAnimationFrame(tick);
        }
        requestAnimationFrame(tick);
        cio.unobserve(el);
      });
    }, { threshold: 0.35 });
    counterEls.forEach(function (el) { cio.observe(el); });
  }
})();
