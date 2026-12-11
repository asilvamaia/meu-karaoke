(function () {
  // Fetch live latest release metadata from our server (which caches GitHub Releases)
  fetch("/api/latest-release")
    .then(function (r) {
      return r.json();
    })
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
    .catch(function () {
      // Fallback values already present in HTML
    });

  // Interactive live reaction demo on the hero TV mockup
  var demoLayer = document.getElementById("demo-reactions");
  function spawnReaction(emoji) {
    if (!demoLayer) return;
    var el = document.createElement("span");
    el.className = "demo-bubble";
    el.textContent = emoji;
    el.style.left = 12 + Math.random() * 76 + "%";
    demoLayer.appendChild(el);
    setTimeout(function () {
      if (el.parentNode) el.parentNode.removeChild(el);
    }, 2700);
  }

  document.querySelectorAll(".react-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var emoji = btn.getAttribute("data-emoji");
      if (emoji) spawnReaction(emoji);
    });
  });

  // Gentle ambient reaction every few seconds so the preview feels alive
  var ambient = ["👏", "🔥", "❤️", "⭐", "🎉"];
  setInterval(function () {
    spawnReaction(ambient[Math.floor(Math.random() * ambient.length)]);
  }, 3800);
})();
