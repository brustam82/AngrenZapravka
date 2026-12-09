(function () {
  "use strict";

  // Telegram Mini App: если открыто внутри Telegram — расширяем на весь
  // экран и сообщаем, что страница готова. Вне Telegram window.Telegram
  // просто не определён, и весь этот блок тихо пропускается.
  if (window.Telegram && window.Telegram.WebApp) {
    window.Telegram.WebApp.ready();
    window.Telegram.WebApp.expand();
  }

  var STATUS_COLORS = {
    working: "#2ecc71",
    queue: "#f1c40f",
    low_fuel: "#e67e22",
    closed: "#e74c3c",
    no_data: "#95a5a6",
  };

  var STORAGE_KEY = "angren_zapravka_lang";
  var lang = localStorage.getItem(STORAGE_KEY) || "uz";

  var i18n = null;
  var stations = [];
  var activeFuel = "all";
  var map = null;
  var markers = [];

  function routeLink(lat, lng) {
    return "https://yandex.ru/maps/?rtext=~" + lat + "," + lng + "&rtt=auto";
  }

  function effectiveStatus(station) {
    if (station.is_stale || station.status === "unknown") return "no_data";
    return station.status;
  }

  function statusLabel(station) {
    var key = effectiveStatus(station);
    if (key === "no_data") return i18n.status_no_data[lang];
    return (i18n.status_labels[key] && i18n.status_labels[key][lang]) || i18n.status_no_data[lang];
  }

  function ageText(station) {
    if (station.minutes_ago === null || station.minutes_ago === undefined) return "";
    if (station.is_stale) return "";
    var n = station.minutes_ago;
    if (n < 1) return i18n.updated_just_now[lang];
    if (n < 60) return i18n.updated_minutes_ago[lang].replace("{n}", n);
    return i18n.updated_hours_ago[lang].replace("{n}", Math.floor(n / 60));
  }

  function popupHtml(station) {
    var html = '<div class="popup-name">⛽ ' + escapeHtml(station.name) + "</div>";
    html += '<div class="popup-line">' + statusLabel(station);
    if (station.is_confirmed && !station.is_stale) {
      html += ' <span class="popup-badge">' + i18n.confirmed_badge[lang] + "</span>";
    }
    html += "</div>";

    var age = ageText(station);
    if (age) {
      html += '<div class="popup-line">' + i18n.map_ui.map_updated_label[lang] + " " + age + "</div>";
    }
    if (station.queue_size && !station.is_stale) {
      html +=
        '<div class="popup-line">' +
        i18n.map_ui.map_queue_label[lang] +
        " " +
        i18n.queue_labels[station.queue_size][lang] +
        "</div>";
    }
    if (station.price && !station.is_stale) {
      html +=
        '<div class="popup-line">' +
        i18n.map_ui.map_price_label[lang] +
        " " +
        formatPrice(station.price) +
        " " +
        i18n.map_ui.map_price_unit[lang] +
        "</div>";
    }
    if (station.address) {
      html += '<div class="popup-line">📍 ' + escapeHtml(station.address) + "</div>";
    }
    html +=
      '<a class="popup-link" target="_blank" rel="noopener" href="' +
      routeLink(station.lat, station.lng) +
      '">' +
      i18n.map_ui.map_address_link[lang] +
      "</a>";
    return html;
  }

  function formatPrice(price) {
    return Math.round(price)
      .toString()
      .replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  }

  function escapeHtml(text) {
    var div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  function fuelLabel(key) {
    return i18n.fuel_labels[key][lang];
  }

  function renderTopbar() {
    document.getElementById("title").textContent = i18n.map_ui.map_title[lang];
    document.getElementById("lang-toggle").textContent = i18n.lang_names[lang === "uz" ? "ru" : "uz"];
    document.getElementById("station-count").textContent = "⛽ " + stations.length;
  }

  function renderFuelFilter() {
    var container = document.getElementById("fuel-filter");
    container.innerHTML = "";

    var allChip = document.createElement("div");
    allChip.className = "fuel-chip" + (activeFuel === "all" ? " active" : "");
    allChip.textContent = i18n.map_ui.map_filter_all[lang];
    allChip.onclick = function () {
      activeFuel = "all";
      renderFuelFilter();
      renderMarkers();
    };
    container.appendChild(allChip);

    Object.keys(i18n.fuel_labels).forEach(function (key) {
      var chip = document.createElement("div");
      chip.className = "fuel-chip" + (activeFuel === key ? " active" : "");
      chip.textContent = fuelLabel(key);
      chip.onclick = function () {
        activeFuel = key;
        renderFuelFilter();
        renderMarkers();
      };
      container.appendChild(chip);
    });
  }

  function renderLegend() {
    var container = document.getElementById("legend");
    var rows = ["working", "queue", "low_fuel", "closed", "no_data"]
      .map(function (key) {
        var label = key === "no_data" ? i18n.status_no_data[lang] : i18n.status_labels[key][lang];
        return (
          '<div class="legend-row"><span class="legend-dot" style="background:' +
          STATUS_COLORS[key] +
          '"></span>' +
          label +
          "</div>"
        );
      })
      .join("");
    container.innerHTML = '<div class="legend-title">' + i18n.map_ui.map_legend_title[lang] + "</div>" + rows;
  }

  function markerIcon(color, pulsing) {
    return L.divIcon({
      className: "",
      html:
        '<div class="pin" style="background:' +
        color +
        '">' +
        (pulsing ? '<span class="pin-pulse" style="background:' + color + '"></span>' : "") +
        "</div>",
      iconSize: [20, 20],
    });
  }

  function renderMarkers() {
    markers.forEach(function (m) {
      map.removeLayer(m);
    });
    markers = [];

    var visible = stations.filter(function (s) {
      return activeFuel === "all" || s.fuel_type === activeFuel;
    });

    visible.forEach(function (station) {
      var statusKey = effectiveStatus(station);
      var color = STATUS_COLORS[statusKey];
      var marker = L.marker([station.lat, station.lng], {
        icon: markerIcon(color, statusKey === "working"),
      }).addTo(map);
      marker.bindPopup(popupHtml(station));
      markers.push(marker);
    });
  }

  function renderAll() {
    renderTopbar();
    renderFuelFilter();
    renderLegend();
    renderMarkers();
  }

  function mapCenter() {
    if (!stations.length) return [41.0167, 70.1442];
    var sumLat = 0;
    var sumLng = 0;
    stations.forEach(function (s) {
      sumLat += s.lat;
      sumLng += s.lng;
    });
    return [sumLat / stations.length, sumLng / stations.length];
  }

  function init() {
    Promise.all([
      fetch("/api/i18n").then(function (r) {
        return r.json();
      }),
      fetch("/api/stations").then(function (r) {
        return r.json();
      }),
    ])
      .then(function (results) {
        i18n = results[0];
        stations = results[1];

        document.body.classList.toggle("festive", i18n.festive === true);
        if (i18n.festive) startSnow();

        map = L.map("map", { zoomControl: true }).setView(mapCenter(), 14);
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
          maxZoom: 19,
          attribution: "&copy; OpenStreetMap contributors",
        }).addTo(map);

        renderAll();
        document.getElementById("loading").style.display = "none";
      })
      .catch(function (err) {
        document.getElementById("loading").textContent = "Error: " + err;
      });
  }

  // Лёгкий декоративный снег для новогоднего слоя (festive-режим) — просто
  // падающие точки на прозрачном canvas поверх карты, без влияния на логику.
  function startSnow() {
    var canvas = document.getElementById("snow");
    var ctx = canvas.getContext("2d");

    function resize() {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    }
    resize();
    window.addEventListener("resize", resize);

    var flakes = [];
    for (var i = 0; i < 40; i++) {
      flakes.push({
        x: Math.random() * canvas.width,
        y: Math.random() * canvas.height,
        r: 1 + Math.random() * 2,
        s: 0.4 + Math.random(),
      });
    }

    (function loop() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "rgba(255, 255, 255, 0.85)";
      flakes.forEach(function (f) {
        f.y += f.s;
        if (f.y > canvas.height) f.y = 0;
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fill();
      });
      requestAnimationFrame(loop);
    })();
  }

  document.getElementById("lang-toggle").onclick = function () {
    lang = lang === "uz" ? "ru" : "uz";
    localStorage.setItem(STORAGE_KEY, lang);
    if (i18n) renderAll();
  };

  init();
})();
