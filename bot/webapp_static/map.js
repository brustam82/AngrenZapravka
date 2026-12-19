(function () {
  "use strict";

  // ===================================================================
  // Telegram
  // ===================================================================
  // Скрипт Telegram создаёт WebApp и в обычном браузере (platform "unknown") —
  // считаем, что мы в Telegram, только если платформа известна.
  var tg = window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.platform !== "unknown" ? window.Telegram.WebApp : null;
  var initData = tg && tg.initData ? tg.initData : "";

  function tgCall(fn) {
    try { fn(); } catch (e) { /* старый клиент Telegram — метода нет */ }
  }

  if (tg) {
    tgCall(function () { tg.ready(); });
    tgCall(function () { tg.expand(); });
    // Чтобы свайп шторки вниз не сворачивал само приложение (Bot API 7.7+).
    tgCall(function () { if (tg.disableVerticalSwipes) tg.disableVerticalSwipes(); });
  }

  function haptic(kind) {
    if (!tg || !tg.HapticFeedback) return;
    tgCall(function () {
      if (kind === "ok" || kind === "error" || kind === "warning") tg.HapticFeedback.notificationOccurred(kind === "ok" ? "success" : kind);
      else tg.HapticFeedback.impactOccurred("light");
    });
  }

  // ===================================================================
  // Константы
  // ===================================================================
  var STATUS_COLORS = { working: "#16A34A", queue: "#7C3AED", low_fuel: "#F97316", closed: "#DC2626", no_data: "#94A3B8" };
  var STATUS_RANK = { working: 0, queue: 1, low_fuel: 2, closed: 3, no_data: 4 };
  var STATUS_ORDER = ["working", "queue", "low_fuel", "closed"];
  var FUEL_ORDER = ["metan", "propan", "ai92", "ai95"];
  var FUEL_SHORT = { metan: "M", propan: "P", ai92: "92", ai95: "95" };
  var BENZIN = ["ai92", "ai95"];
  var CATEGORIES = ["metan", "propan", "benzin"];
  var TAG_MIN_ZOOM = 14;
  var NEAR_SORT_RADIUS_M = 3000;
  var REFRESH_MS = 60 * 1000;
  var DEFAULT_CENTER = [41.0167, 70.1436];

  // Иконки Lucide (lucide.dev, ISC) — те же, что были в прошлой версии карты.
  var ICON_PATHS = {
    checkCircle2: '<circle cx="12" cy="12" r="10"/><path d="m16 9-5.5 5.5L8 12"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="M16 3.128a4 4 0 0 1 0 7.744"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/>',
    alertTriangle: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    xCircle: '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
    circleDashed: '<path d="M10.1 2.182a10 10 0 0 1 3.8 0"/><path d="M13.9 21.818a10 10 0 0 1-3.8 0"/><path d="M17.609 3.721a10 10 0 0 1 2.69 2.7"/><path d="M2.182 13.9a10 10 0 0 1 0-3.8"/><path d="M20.279 17.609a10 10 0 0 1-2.7 2.69"/><path d="M21.818 10.1a10 10 0 0 1 0 3.8"/><path d="M3.721 6.391a10 10 0 0 1 2.7-2.69"/><path d="M6.391 20.279a10 10 0 0 1-2.69-2.7"/>',
    badgeCheck: '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76"/><path d="m16 9-5.5 5.5L8 12"/>',
    clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    banknote: '<rect width="20" height="12" x="2" y="6" rx="2"/><circle cx="12" cy="12" r="2"/><path d="M6 12h.01M18 12h.01"/>',
    mapPin: '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
    navigation: '<path d="M10.03 15.76a3 3 0 0 0-1.8-1.8l-5.71-2.08a1 1 0 0 1 .1-1.8l17-7a1 1 0 0 1 1.3 1.3l-7 17a1 1 0 0 1-1.86-.04z"/>',
    fuel: '<path d="M14 13h2a2 2 0 0 1 2 2v2a2 2 0 0 0 4 0v-6.998a2 2 0 0 0-.59-1.42L18 5"/><path d="M14 21V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v16"/><path d="M2 21h13"/><path d="M3 9h11"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
    cloud: '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h.79a4.5 4.5 0 1 1 0 9Z"/>',
    cloudFog: '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M16 17H7"/><path d="M17 21H9"/>',
    cloudDrizzle: '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M8 19v1"/><path d="M8 14v1"/><path d="M16 19v1"/><path d="M16 14v1"/><path d="M12 21v1"/><path d="M12 16v1"/>',
    cloudRain: '<path d="M4 14.9A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M16 14v6"/><path d="M8 14v6"/><path d="M12 16v6"/>',
    cloudSnow: '<path d="M4 14.9A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M8 15h.01"/><path d="M8 19h.01"/><path d="M12 17h.01"/><path d="M12 21h.01"/><path d="M16 15h.01"/><path d="M16 19h.01"/>',
    cloudLightning: '<path d="M6 16.326A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 .5 8.973"/><path d="m13 12-3 5h4l-3 5"/>',
    locate: '<circle cx="12" cy="12" r="2"/><path d="M12 2v3"/><path d="M19 12h3"/><path d="M12 19v3"/><path d="M2 12h3"/><circle cx="12" cy="12" r="7"/>',
    refreshCw: '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/>',
    megaphone: '<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',
    chevronLeft: '<path d="m15 18-6-6 6-6"/>',
    x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    pencil: '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/>',
    flame: '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    droplet: '<path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z"/>',
    flag: '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><path d="M4 22v-7"/>',
    search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    star: '<path d="M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.02a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z"/>',
  };
  var STATUS_ICON = { working: "checkCircle2", queue: "users", low_fuel: "alertTriangle", closed: "xCircle", no_data: "circleDashed" };
  var WEATHER_ICON = { clear: "sun", cloudy: "cloud", fog: "cloudFog", drizzle: "cloudDrizzle", rain: "cloudRain", snow: "cloudSnow", storm: "cloudLightning" };
  var CAT_ICON = { metan: "flame", propan: "droplet", benzin: "fuel" };

  function icon(name) {
    return '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICON_PATHS[name] + "</svg>";
  }

  function esc(text) {
    return String(text == null ? "" : text)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  // ===================================================================
  // Состояние
  // ===================================================================
  var LANG_KEY = "angren_zapravka_lang";
  var urlLang = new URLSearchParams(location.search).get("lang");
  var lang = urlLang === "ru" || urlLang === "uz" ? urlLang : localStorage.getItem(LANG_KEY) || "uz";

  var i18n = null;
  var stations = [];
  var places = [];
  var placeByKey = {};
  var dataStale = false;
  var weather = null;
  var activeCat = "all";
  var map = null;
  var markers = {};
  var tagsVisible = true;
  var userPos = null; // {lat,lng,acc,at}
  var userMarker = null;
  var sheetMode = { kind: "list" }; // {kind:"list"} | {kind:"place", key}
  var sheetExpanded = false;
  var searchQuery = "";
  var prevSignal = {}; // place.key -> "status,status,..." по всем видам топлива (без учёта фильтра)
  var startStationId = Number(new URLSearchParams(location.search).get("station")) || 0;
  var startParamHandled = false;
  var favoriteIds = {}; // station_id -> true
  var FADE_START_MIN = 30; // с этого возраста статус начинает "выцветать"
  var FADE_FULL_MIN = 180; // с этого возраста — максимально выцвел
  var CONFIRM_FROM_MIN = 30; // с этого возраста показываем кнопку "Актуально?"
  var ONBOARD_KEY = "angren_onboard_v1";
  var onboardSteps = ["onboard_1", "onboard_2", "onboard_3"];
  var onboardIdx = 0;

  function ui(key) {
    var item = i18n && i18n.ui[key];
    return item ? item[lang] : "";
  }

  // ===================================================================
  // Данные: места = заправки, сгруппированные по точке + названию
  // (как bot/places.py) — одна метка на физическую заправку.
  // ===================================================================
  function normName(name) {
    return String(name || "").toLowerCase().replace(/[\s'ʻʼ`’"«»().,-]+/g, "");
  }

  function categoryOf(fuel) {
    return BENZIN.indexOf(fuel) !== -1 ? "benzin" : fuel;
  }

  function buildPlaces(list) {
    var byKey = {};
    var order = [];
    list.forEach(function (s) {
      var key = s.lat.toFixed(4) + "," + s.lng.toFixed(4) + "|" + normName(s.name);
      if (!byKey[key]) {
        byKey[key] = { key: key, name: s.name, address: s.address, lat: s.lat, lng: s.lng, rows: [] };
        order.push(key);
      }
      byKey[key].rows.push(s);
    });
    placeByKey = byKey;
    return order.map(function (k) {
      var p = byKey[k];
      p.rows.sort(function (a, b) { return FUEL_ORDER.indexOf(a.fuel_type) - FUEL_ORDER.indexOf(b.fuel_type); });
      p.cats = {};
      p.rows.forEach(function (r) { p.cats[categoryOf(r.fuel_type)] = true; });
      return p;
    });
  }

  function placeRows(place) {
    if (activeCat === "all") return place.rows;
    return place.rows.filter(function (r) { return categoryOf(r.fuel_type) === activeCat; });
  }

  function bestStatus(rows) {
    var best = "no_data";
    rows.forEach(function (r) { if (STATUS_RANK[r.status] < STATUS_RANK[best]) best = r.status; });
    return best;
  }

  function distanceM(aLat, aLng, bLat, bLng) {
    var R = 6371000;
    var dLat = ((bLat - aLat) * Math.PI) / 180;
    var dLng = ((bLng - aLng) * Math.PI) / 180;
    var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos((aLat * Math.PI) / 180) * Math.cos((bLat * Math.PI) / 180) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return 2 * R * Math.asin(Math.sqrt(h));
  }

  function placeDistance(place) {
    if (!userPos) return null;
    return distanceM(userPos.lat, userPos.lng, place.lat, place.lng);
  }

  function fmtDistance(m) {
    if (m == null) return "";
    if (m < 1000) return Math.round(m / 10) * 10 + " " + ui("m");
    return (m / 1000).toFixed(1).replace(".", ",") + " " + ui("km");
  }

  function fmtPrice(price) {
    return Math.round(price).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  }

  function ageText(min) {
    if (min == null) return "";
    if (min < 1) return ui("just_now");
    if (min < 60) return ui("min_ago").replace("{n}", min);
    if (min < 48 * 60) return ui("hours_ago").replace("{n}", Math.floor(min / 60));
    return ui("days_ago").replace("{n}", Math.floor(min / 1440));
  }

  function statusText(key) {
    return (i18n.status[key] || i18n.status.no_data)[lang];
  }

  function fuelText(key) {
    return i18n.fuel[key] ? i18n.fuel[key][lang] : key;
  }

  function catText(key) {
    return key === "benzin" ? ui("benzin") : fuelText(key);
  }

  // ===================================================================
  // Тема Telegram (светлая/тёмная) — меняется на лету
  // ===================================================================
  function applyTheme() {
    var dark = tg ? tg.colorScheme === "dark" : window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    document.body.classList.toggle("tg-dark", !!dark);
    var brand = dark ? "#0f1f4d" : "#1d4ed8";
    if (tg) {
      tgCall(function () { tg.setHeaderColor(brand); });
      tgCall(function () { tg.setBackgroundColor(dark ? "#17212b" : "#ffffff"); });
      tgCall(function () { if (tg.setBottomBarColor) tg.setBottomBarColor(dark ? "#17212b" : "#ffffff"); });
    }
  }

  // ===================================================================
  // Шапка, фильтр, объявление
  // ===================================================================
  function renderTopbar() {
    document.querySelector(".brand__logo").innerHTML = icon("fuel");
    document.getElementById("title").textContent = ui("title");
    document.documentElement.lang = lang;
    var count = places.filter(function (p) { return placeRows(p).length; }).length;
    document.getElementById("station-count").textContent = ui("count").replace("{n}", count);
    document.getElementById("lang-toggle").textContent = lang === "uz" ? "RU" : "UZ";
    document.getElementById("lang-toggle").setAttribute("aria-label", lang === "uz" ? "Русский" : "Oʻzbekcha");

    var ann = document.getElementById("announce-banner");
    var text = (i18n.announce && i18n.announce[lang]) || "";
    if (text) {
      ann.innerHTML = icon("megaphone") + "<span>" + esc(text) + "</span>";
      ann.hidden = false;
    } else {
      ann.hidden = true;
      ann.innerHTML = "";
    }
  }

  function renderFilter() {
    var el = document.getElementById("fuel-filter");
    var chips = ["all"].concat(CATEGORIES);
    el.innerHTML = chips.map(function (key) {
      var label = key === "all" ? ui("filter_all") : catText(key);
      return '<button type="button" role="tab" class="chip' + (activeCat === key ? " chip--on" : "") +
        '" data-cat="' + key + '" aria-selected="' + (activeCat === key) + '">' +
        (key !== "all" ? icon(CAT_ICON[key]) : "") + esc(label) + "</button>";
    }).join("");
  }

  document.getElementById("fuel-filter").addEventListener("click", function (e) {
    var btn = e.target.closest("[data-cat]");
    if (!btn || btn.dataset.cat === activeCat) return;
    activeCat = btn.dataset.cat;
    haptic();
    renderFilter();
    renderTopbar();
    renderMarkers();
    renderSheet();
  });

  // ===================================================================
  // Погода (Open-Meteo через наш сервер)
  // ===================================================================
  function renderWeather() {
    var pill = document.getElementById("weather-pill");
    var pop = document.getElementById("weather-popup");
    if (!weather) {
      pill.hidden = true;
      pop.classList.remove("open");
      return;
    }
    var cur = weather.current || {};
    var temp = cur.temp == null ? "" : Math.round(cur.temp) + "°";
    pill.innerHTML = icon(WEATHER_ICON[cur.kind] || "cloud") + "<span>" + temp + "</span>" + (weather.ice ? '<span class="pill-btn__dot"></span>' : "");
    pill.setAttribute("aria-label", ui("weather_title"));
    pill.hidden = false;

    var days = weather.days || [];
    var wd = i18n.ui.weekdays[lang];
    var html = '<div class="weather-popup__head"><b>' + esc(ui("weather_title")) + "</b>";
    if (cur.temp != null) {
      html += '<span class="weather-popup__now">' + icon(WEATHER_ICON[cur.kind] || "cloud") + Math.round(cur.temp) + "° · " + esc(i18n.weather_codes[cur.kind][lang]) + "</span>";
    }
    html += "</div>";
    if (weather.ice) {
      html += '<div class="weather-warn">' + icon("alertTriangle") + "<span>" + esc(ui("weather_ice")) + "</span></div>";
    }
    html += '<div class="weather-days">' + days.map(function (d, i) {
      var date = new Date(d.date + "T12:00:00");
      return '<div class="weather-day"><div class="weather-day__wd">' + esc(i === 0 ? ui("today") : wd[date.getDay()]) + "</div>" +
        icon(WEATHER_ICON[d.kind] || "cloud") +
        '<div class="weather-day__t"><b>' + Math.round(d.tmax) + "°</b><span>" + Math.round(d.tmin) + "°</span></div></div>";
    }).join("") + "</div>";
    var tip = pickTip();
    if (tip) html += '<div class="tip">💡 <span>' + esc(tip[lang] || tip.ru || tip.uz) + "</span></div>";
    var src = weather.source || { name: "Open-Meteo.com", url: "https://open-meteo.com/" };
    html += '<div class="weather-src"><a href="' + esc(src.url) + '" target="_blank" rel="noopener">' +
      esc(ui("weather_source").replace("Open-Meteo.com", src.name)) + "</a></div>";
    pop.innerHTML = html;
  }

  function pickTip() {
    var tips = i18n.tips || [];
    if (!tips.length) return null;
    var now = new Date();
    var slot = Math.floor(now.getHours() / 4) + Math.floor(now.getTime() / 86400000) * 6;
    return tips[slot % tips.length];
  }

  function positionPopup() {
    var top = document.getElementById("topbar").offsetHeight;
    document.getElementById("weather-popup").style.top = top + 8 + "px";
  }

  document.getElementById("weather-pill").addEventListener("click", function (e) {
    e.stopPropagation();
    positionPopup();
    document.getElementById("weather-popup").classList.toggle("open");
    haptic();
  });
  document.addEventListener("click", function (e) {
    var pop = document.getElementById("weather-popup");
    if (pop.classList.contains("open") && !pop.contains(e.target)) pop.classList.remove("open");
  });

  function loadWeather() {
    return fetch("/api/weather")
      .then(function (r) { return r.json(); })
      .then(function (j) { weather = j && j.ok ? j : null; })
      .catch(function () { weather = null; })
      .then(function () { if (i18n) renderWeather(); });
  }

  // ===================================================================
  // Карта и метки (обновляются на месте — открытая карточка не закрывается)
  // ===================================================================
  function placeSignal(place) {
    return place.rows.map(function (r) { return r.status; }).join(",");
  }

  // Статус КОНКРЕТНОГО вида топлива в месте — нужно, чтобы при виде "Все"
  // метка не врала: нельзя красить её в "работает", если работает только
  // ДРУГОЙ вид топлива, а нужный водителю — закрыт.
  function categoryStatus(place, cat) {
    var rows = place.rows.filter(function (r) { return categoryOf(r.fuel_type) === cat; });
    return rows.length ? bestStatus(rows) : null;
  }

  // "fresh" / "aging" / "stale" — для выцветания бейджа статуса по возрасту.
  function ageTier(min) {
    if (min == null) return "stale";
    if (min < FADE_START_MIN) return "fresh";
    if (min < FADE_FULL_MIN) return "aging";
    return "stale";
  }

  function isPlaceFavorite(place) {
    return place.rows.length > 0 && place.rows.every(function (r) { return favoriteIds[r.id]; });
  }

  function loadFavorites() {
    if (!initData) return Promise.resolve();
    return fetch("/api/favorites", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ initData: initData }) })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        favoriteIds = {};
        if (j && j.ok) j.ids.forEach(function (id) { favoriteIds[id] = true; });
      })
      .catch(function () {});
  }

  function toggleFavoritePlace(place) {
    if (!initData) {
      toast(ui("mark_need_tg"), "warn");
      return;
    }
    haptic();
    var makeFav = !isPlaceFavorite(place);
    var todo = place.rows.filter(function (r) { return !!favoriteIds[r.id] !== makeFav; });
    Promise.all(todo.map(function (r) {
      return fetch("/api/favorite_toggle", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ initData: initData, station_id: r.id }),
      }).then(function (resp) { return resp.json().catch(function () { return {}; }); });
    })).then(function (results) {
      if (results.some(function (r) { return !r.ok; })) {
        toast(ui("mark_error"), "warn");
        return;
      }
      place.rows.forEach(function (r) { favoriteIds[r.id] = makeFav; });
      toast(ui(makeFav ? "favorite_added_toast" : "favorite_removed_toast"), "ok");
      renderSheet();
    }).catch(function () { toast(ui("mark_error"), "warn"); });
  }

  function anyMixedPlace() {
    return places.some(function (place) {
      var catsHere = CATEGORIES.filter(function (c) { return place.cats[c]; });
      if (catsHere.length < 2) return false;
      var statuses = catsHere.map(function (c) { return categoryStatus(place, c); });
      return statuses.some(function (s) { return s !== statuses[0]; });
    });
  }

  function markerHtml(place, rows) {
    var status = bestStatus(rows);
    var stale = rows.every(function (r) { return r.status === "no_data" && r.last_status && r.last_status !== "unknown"; });
    var sig = placeSignal(place);
    var age = freshestAge(place.rows);
    var justUpdated = (prevSignal[place.key] != null && prevSignal[place.key] !== sig) || (age != null && age <= 5);
    prevSignal[place.key] = sig;

    // При фильтре "Все" с разными видами топлива один цвет врал бы про
    // какой-то из них — делим метку на дольки по числу видов топлива.
    var catsHere = CATEGORIES.filter(function (c) { return place.cats[c]; });
    var catStatuses = catsHere.map(function (c) { return categoryStatus(place, c); });
    var mixed = activeCat === "all" && catsHere.length > 1 &&
      catStatuses.some(function (s) { return s !== catStatuses[0]; });

    var pinAttrs = "";
    var pinClass = "pin";
    if (mixed) {
      pinClass += " pin--mixed";
      var n = catsHere.length;
      var stops = catsHere.map(function (c, i) {
        var color = STATUS_COLORS[categoryStatus(place, c)] || STATUS_COLORS.no_data;
        return color + " " + Math.round((i / n) * 100) + "% " + Math.round(((i + 1) / n) * 100) + "%";
      });
      pinAttrs = ' style="background: conic-gradient(' + stops.join(", ") + ')"';
    } else {
      pinClass += " pin--" + status;
    }
    var html = '<div class="' + pinClass + (stale ? " pin--stale" : "") + (sheetMode.key === place.key ? " pin--active" : "") + '"' + pinAttrs + ">";
    if (justUpdated) html += '<span class="pin__ring"></span>';
    if (!mixed && status === "working") html += '<span class="pin__pulse"></span>';
    html += icon("fuel") + "</div>";
    if (tagsVisible) {
      html += '<div class="tag">' + rows.map(function (r) {
        return '<span class="tag__pill tag__pill--' + r.status + '">' + FUEL_SHORT[r.fuel_type] +
          (r.is_confirmed && r.status !== "no_data" ? '<i class="tag__ok"></i>' : "") + "</span>";
      }).join("") + "</div>";
    }
    return html;
  }

  function renderMarkers() {
    if (!map) return;
    var seen = {};
    places.forEach(function (place) {
      var rows = placeRows(place);
      if (!rows.length) return;
      seen[place.key] = true;
      var divIcon = L.divIcon({ className: "pin-wrap", html: markerHtml(place, rows), iconSize: [34, 34], iconAnchor: [17, 17] });
      var m = markers[place.key];
      if (m) {
        m.setIcon(divIcon);
        m.setLatLng([place.lat, place.lng]);
      } else {
        m = L.marker([place.lat, place.lng], { icon: divIcon, keyboard: true, title: place.name, riseOnHover: true });
        m.on("click", (function (key) { return function () { openPlace(key, true); }; })(place.key));
        m.addTo(map);
        markers[place.key] = m;
      }
      m.setZIndexOffset(sheetMode.key === place.key ? 1000 : -STATUS_RANK[bestStatus(rows)] * 10);
    });
    Object.keys(markers).forEach(function (key) {
      if (!seen[key]) {
        map.removeLayer(markers[key]);
        delete markers[key];
      }
    });
  }

  function initMap() {
    map = L.map("map", { zoomControl: false, attributionControl: true, tap: true });
    if (places.length) {
      map.fitBounds(L.latLngBounds(places.map(function (p) { return [p.lat, p.lng]; })), { paddingTopLeft: [24, 70], paddingBottomRight: [24, 24], maxZoom: 15 });
    } else {
      map.setView(DEFAULT_CENTER, 13);
    }
    tagsVisible = map.getZoom() >= TAG_MIN_ZOOM;
    map.on("zoomend", function () {
      var show = map.getZoom() >= TAG_MIN_ZOOM;
      if (show !== tagsVisible) {
        tagsVisible = show;
        renderMarkers();
      }
    });
    map.on("click", function () {
      if (sheetMode.kind === "place") showList();
      else setExpanded(false);
    });
    if (i18n.maptiler_key) {
      L.tileLayer("https://api.maptiler.com/maps/basic-v2/{z}/{x}/{y}.png?key=" + encodeURIComponent(i18n.maptiler_key), {
        maxZoom: 20, attribution: '&copy; <a href="https://www.maptiler.com/copyright/" target="_blank">MapTiler</a> &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a>',
      }).addTo(map);
    } else {
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a>',
      }).addTo(map);
    }
    map.attributionControl.setPrefix(false);
  }

  // ===================================================================
  // Геолокация
  // ===================================================================
  function locate(opts) {
    opts = opts || {};
    return new Promise(function (resolve) {
      if (!navigator.geolocation) return resolve(null);
      var btn = document.getElementById("locate-btn");
      btn.classList.add("fab--busy");
      navigator.geolocation.getCurrentPosition(
        function (pos) {
          btn.classList.remove("fab--busy");
          userPos = { lat: pos.coords.latitude, lng: pos.coords.longitude, acc: pos.coords.accuracy, at: Date.now() };
          drawUser();
          if (opts.fly) map.flyTo([userPos.lat, userPos.lng], Math.max(map.getZoom(), 15), { duration: 0.6 });
          renderSheet();
          resolve(userPos);
        },
        function () {
          btn.classList.remove("fab--busy");
          if (!opts.silent) toast(ui("locate_denied"), "warn");
          resolve(null);
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
      );
    });
  }

  function drawUser() {
    if (!map || !userPos) return;
    var ll = [userPos.lat, userPos.lng];
    if (userMarker) userMarker.setLatLng(ll);
    else userMarker = L.marker(ll, { icon: L.divIcon({ className: "me-wrap", html: '<span class="me"></span>', iconSize: [20, 20] }), interactive: false, zIndexOffset: 2000 }).addTo(map);
  }

  function freshUserPos() {
    return userPos && Date.now() - userPos.at < 5 * 60 * 1000 ? userPos : null;
  }

  document.getElementById("locate-btn").addEventListener("click", function () {
    haptic();
    locate({ fly: true });
  });

  // Если доступ к геолокации уже был разрешён раньше — берём её тихо, без запроса.
  function silentLocateIfAllowed() {
    if (!navigator.permissions || !navigator.permissions.query) return;
    navigator.permissions.query({ name: "geolocation" }).then(function (st) {
      if (st.state === "granted") locate({ silent: true });
    }).catch(function () {});
  }

  // ===================================================================
  // Нижняя шторка: «Рядом» (список) или карточка заправки
  // ===================================================================
  var sheet = document.getElementById("sheet");
  var sheetBody = document.getElementById("sheet-body");

  // Высота открытой шторки: список — 72% экрана, карточка — по содержимому.
  function openSheetHeight() {
    var maxH = Math.min(window.innerHeight * 0.72, 600);
    if (sheetMode.kind !== "place") return maxH;
    var need = 30;
    Array.prototype.forEach.call(sheetBody.children, function (c) { need += c.offsetHeight; });
    return Math.max(260, Math.min(maxH, need));
  }

  function setExpanded(v) {
    sheetExpanded = v;
    if (v) document.documentElement.style.setProperty("--sheet-open", openSheetHeight() + "px");
    sheet.classList.toggle("sheet--open", v);
    document.body.classList.toggle("sheet-is-open", v);
    document.getElementById("map").classList.toggle("map--receded", v);
  }

  // Высота шапки меняется (объявление, перенос строки) — карта и фильтр
  // сдвигаются вслед за ней.
  function syncLayout() {
    var h = document.getElementById("topbar").offsetHeight;
    document.documentElement.style.setProperty("--top-h", h + "px");
    positionPopup();
    if (map) map.invalidateSize();
  }

  function sortedPlaces() {
    var list = places.filter(function (p) { return placeRows(p).length; });
    if (searchQuery.trim()) {
      var q = normName(searchQuery);
      list = list.filter(function (p) { return normName(p.name).indexOf(q) !== -1; });
    }
    if (userPos) {
      // Избранное — всегда первым. Дальше: ближайшая РАБОТАЮЩАЯ заправка,
      // но только среди близких — закрытая за 10 км не должна стоять выше
      // неизвестной в 300 метрах. Сначала группируем по расстоянию
      // (рядом/далеко), и только ВНУТРИ "рядом" сортируем по статусу;
      // "далеко" — просто по расстоянию.
      list.sort(function (a, b) {
        var fa = isPlaceFavorite(a), fb = isPlaceFavorite(b);
        if (fa !== fb) return fa ? -1 : 1;
        var da = placeDistance(a), db = placeDistance(b);
        var nearA = da <= NEAR_SORT_RADIUS_M, nearB = db <= NEAR_SORT_RADIUS_M;
        if (nearA !== nearB) return nearA ? -1 : 1;
        if (!nearA) return da - db;
        var ra = STATUS_RANK[bestStatus(placeRows(a))], rb = STATUS_RANK[bestStatus(placeRows(b))];
        return ra !== rb ? ra - rb : da - db;
      });
    } else {
      list.sort(function (a, b) {
        var fa = isPlaceFavorite(a), fb = isPlaceFavorite(b);
        if (fa !== fb) return fa ? -1 : 1;
        var d = STATUS_RANK[bestStatus(placeRows(a))] - STATUS_RANK[bestStatus(placeRows(b))];
        return d || a.name.localeCompare(b.name);
      });
    }
    return list;
  }

  function rowsSummary(rows) {
    return rows.map(function (r) {
      return '<span class="mini mini--' + r.status + '">' + icon(STATUS_ICON[r.status]) + esc(fuelText(r.fuel_type)) + "</span>";
    }).join("");
  }

  function freshestAge(rows) {
    var best = null;
    rows.forEach(function (r) {
      if (r.status !== "no_data" && r.minutes_ago != null && (best == null || r.minutes_ago < best)) best = r.minutes_ago;
    });
    return best;
  }

  function renderList() {
    var list = sortedPlaces();
    var allWithFuel = places.filter(function (p) { return p.rows.length; });
    var workingAll = allWithFuel.filter(function (p) { return bestStatus(p.rows) === "working"; }).length;
    var html = '<div class="sheet__head"><div><h2>' + esc(userPos ? ui("near_title") : ui("list_title")) + "</h2>";
    html += '<div class="sheet__sub">' + esc(userPos ? "" : ui("list_hint_geo")) + "</div></div></div>";
    if (allWithFuel.length) {
      html += '<div class="summary-line">' + esc(ui("working_summary").replace("{n}", workingAll).replace("{total}", allWithFuel.length)) + "</div>";
    }
    html += '<div class="search-wrap"><span class="search-wrap__icon">' + icon("search") + '</span>' +
      '<input type="search" id="search-input" class="search-input" placeholder="' + esc(ui("search_placeholder")) + '" value="' + esc(searchQuery) + '">' +
      (searchQuery ? '<button type="button" class="search-clear" id="search-clear" aria-label="' + esc(ui("search_clear")) + '">' + icon("x") + "</button>" : "") +
      "</div>";
    if (dataStale) html += '<div class="notice">' + esc(ui("stale_data")) + "</div>";
    if (!list.length) {
      html += '<div class="empty-state">' + icon("mapPin") + "<p>" + esc(ui("no_results")) + "</p><span>" + esc(ui("no_results_hint")) + "</span></div>";
    } else {
      html += '<ul class="plist">';
      list.forEach(function (p) {
        var rows = placeRows(p);
        var dist = placeDistance(p);
        var age = freshestAge(rows);
        var fav = isPlaceFavorite(p);
        var tier = bestStatus(rows) !== "no_data" ? ageTier(age) : "fresh";
        html += '<li><button type="button" class="pitem" data-place="' + esc(p.key) + '">' +
          '<span class="pitem__dot pitem__dot--' + bestStatus(rows) + " pitem__dot--" + tier + '"></span>' +
          '<span class="pitem__main"><b>' + (fav ? '<span class="pitem__fav">' + icon("star") + "</span>" : "") + esc(p.name) +
          '</b><span class="pitem__minis">' + rowsSummary(rows) + "</span></span>" +
          '<span class="pitem__side">' + (dist != null ? "<b>" + fmtDistance(dist) + "</b>" : "") +
          (age != null ? "<small>" + esc(ageText(age)) + "</small>" : "") + "</span></button></li>";
      });
      html += "</ul>";
    }
    html += legendHtml();
    if (activeCat === "all" && anyMixedPlace()) {
      html += '<div class="legend__hint">' + esc(ui("mixed_pin_hint")) + "</div>";
    }
    sheetBody.innerHTML = html;
    sheetBody.insertAdjacentHTML("beforeend", '<div class="sheet__cta"><button type="button" class="cta" id="cta-mark">' + icon("checkCircle2") + esc(ui("mark_btn")) + "</button></div>");
  }

  function legendHtml() {
    return '<div class="legend">' + ["working", "queue", "low_fuel", "closed", "no_data"].map(function (k) {
      return '<span><i class="legend__dot legend__dot--' + k + '"></i>' + esc(statusText(k)) + "</span>";
    }).join("") + "</div>";
  }

  function renderPlace(place) {
    var rows = place.rows;
    var dist = placeDistance(place);
    var fav = isPlaceFavorite(place);
    var html = '<div class="sheet__head sheet__head--place">' +
      '<button type="button" class="icon-btn" id="sheet-back" aria-label="' + esc(ui("back")) + '">' + icon("chevronLeft") + "</button>" +
      "<div><h2>" + esc(place.name) + "</h2>" +
      '<div class="sheet__sub">' + icon("mapPin") + esc(place.address || "") + (dist != null ? " · " + fmtDistance(dist) : "") + "</div></div>" +
      '<button type="button" class="icon-btn favorite-btn' + (fav ? " favorite-btn--on" : "") + '" id="cta-favorite" aria-label="' + esc(ui(fav ? "favorite_remove" : "favorite_add")) + '">' + icon("star") + "</button></div>";
    if (dataStale) html += '<div class="notice">' + esc(ui("stale_data")) + "</div>";
    html += '<div class="fuels">';
    rows.forEach(function (r) {
      var tier = r.status !== "no_data" ? ageTier(r.minutes_ago) : "fresh";
      html += '<div class="fuel fuel--' + r.status + '">' +
        '<div class="fuel__top"><span class="fuel__name">' + esc(fuelText(r.fuel_type)) + "</span>" +
        '<span class="badge badge--' + r.status + " badge--" + tier + '">' + icon(STATUS_ICON[r.status]) + esc(statusText(r.status)) + "</span></div>";
      var meta = [];
      if (r.status !== "no_data") {
        if (r.minutes_ago != null) meta.push(icon("clock") + esc(ageText(r.minutes_ago)));
        if (r.is_near) meta.push(icon("mapPin") + esc(ui("near_badge")));
        if (r.is_confirmed) meta.push(icon("badgeCheck") + esc(ui("confirmed")));
        if (r.queue_size && i18n.queue[r.queue_size]) meta.push(icon("users") + esc(i18n.queue[r.queue_size][lang]));
      } else if (r.minutes_ago != null && r.last_status && r.last_status !== "unknown") {
        meta.push(icon("clock") + esc(statusText(r.last_status)) + " · " + esc(ageText(r.minutes_ago)));
      }
      if (r.price) meta.push(icon("banknote") + fmtPrice(r.price) + " " + esc(ui("price_unit_sum")) + "/" + esc(r.price_unit[lang]));
      if (meta.length) html += '<div class="fuel__meta"><span>' + meta.join("</span><span>") + "</span></div>";
      if (r.status !== "no_data" && r.minutes_ago != null && r.minutes_ago >= CONFIRM_FROM_MIN) {
        html += '<button type="button" class="confirm-btn" data-cid="' + r.id + '" data-cstatus="' + r.status + '">' + icon("badgeCheck") + esc(ui("confirm_btn")) + "</button>";
      }
      html += "</div>";
    });
    html += "</div>";
    html += '<div class="sheet__cta sheet__cta--two">' +
      '<a class="cta cta--ghost" target="_blank" rel="noopener" href="https://yandex.ru/maps/?rtext=~' + place.lat + "," + place.lng + '&rtt=auto">' + icon("navigation") + esc(ui("route")) + "</a>" +
      '<button type="button" class="cta" id="cta-mark-place">' + icon("pencil") + esc(ui("mark_btn")) + "</button></div>";
    html += '<button type="button" class="report-link" id="cta-report">' + icon("flag") + esc(ui("report_issue")) + "</button>";
    sheetBody.innerHTML = html;
  }

  function renderSheet() {
    if (!i18n) return;
    var scroll = sheetBody.scrollTop;
    if (sheetMode.kind === "place" && placeByKey[sheetMode.key]) renderPlace(placeByKey[sheetMode.key]);
    else {
      sheetMode = { kind: "list" };
      renderList();
    }
    sheetBody.scrollTop = scroll;
  }

  function openPlace(key, fromMap) {
    var place = placeByKey[key];
    if (!place) return;
    haptic();
    sheetMode = { kind: "place", key: key };
    renderSheet();
    sheetBody.scrollTop = 0;
    setExpanded(true);
    renderMarkers();
    focusPlace(place);
  }

  // Ставим заправку в центр ВИДИМОЙ части карты (между фильтром и шторкой).
  function focusPlace(place) {
    var z = Math.max(map.getZoom(), 15);
    var rect = map.getContainer().getBoundingClientRect();
    var sheetTop = window.innerWidth >= 760 ? rect.bottom : window.innerHeight - openSheetHeight();
    var visibleTop = rect.top + 56; // под фильтром топлива
    var desiredY = (visibleTop + Math.min(sheetTop, rect.bottom)) / 2 - rect.top;
    var dy = map.getSize().y / 2 - desiredY;
    var pt = map.project([place.lat, place.lng], z).add([0, dy]);
    map.flyTo(map.unproject(pt, z), z, { duration: 0.5 });
  }

  function showList() {
    sheetMode = { kind: "list" };
    renderSheet();
    renderMarkers();
    setExpanded(false);
  }

  sheetBody.addEventListener("click", function (e) {
    var item = e.target.closest("[data-place]");
    if (item) return openPlace(item.dataset.place, false);
    if (e.target.closest("#sheet-back")) return showList();
    if (e.target.closest("#cta-mark")) return startMarkFromList();
    if (e.target.closest("#cta-mark-place")) return openMarkModal(placeByKey[sheetMode.key]);
    if (e.target.closest("#cta-report")) return openReportModal(placeByKey[sheetMode.key]);
    if (e.target.closest("#cta-favorite")) return toggleFavoritePlace(placeByKey[sheetMode.key]);
    var confirmBtn = e.target.closest(".confirm-btn");
    if (confirmBtn) return confirmRow(confirmBtn);
    if (e.target.closest("#search-clear")) {
      searchQuery = "";
      renderSheet();
    }
  });

  function confirmRow(btn) {
    if (!initData) {
      toast(ui("mark_need_tg"), "warn");
      return;
    }
    haptic();
    btn.disabled = true;
    var pos = freshUserPos();
    var body = { initData: initData, station_id: Number(btn.dataset.cid), status: btn.dataset.cstatus };
    if (pos) {
      body.lat = pos.lat;
      body.lng = pos.lng;
    }
    fetch("/api/mark", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }); })
      .then(function (j) {
        if (j.ok) {
          haptic("ok");
          toast(j.message || "✅", "ok");
          refresh();
        } else {
          haptic("warning");
          btn.disabled = false;
          toast(j.message || ui("confirm_error"), "warn");
        }
      })
      .catch(function () {
        haptic("error");
        btn.disabled = false;
        toast(ui("confirm_error"), "warn");
      });
  }

  sheetBody.addEventListener("input", function (e) {
    if (e.target.id !== "search-input") return;
    searchQuery = e.target.value;
    renderSheet();
    var el = document.getElementById("search-input");
    if (el) {
      el.focus();
      var pos = el.value.length;
      try { el.setSelectionRange(pos, pos); } catch (err) { /* type="search" в части браузеров не поддерживает */ }
    }
  });

  // Перетаскивание шторки за «ручку» + тап по ней.
  (function () {
    var grab = document.getElementById("sheet-grab");
    var startY = null;
    var moved = false;
    grab.addEventListener("pointerdown", function (e) {
      startY = e.clientY;
      moved = false;
      grab.setPointerCapture(e.pointerId);
    });
    grab.addEventListener("pointermove", function (e) {
      if (startY !== null && Math.abs(e.clientY - startY) > 8) moved = true;
    });
    grab.addEventListener("pointerup", function (e) {
      if (startY === null) return;
      var dy = e.clientY - startY;
      startY = null;
      if (!moved) return setExpanded(!sheetExpanded);
      if (dy < -30) setExpanded(true);
      else if (dy > 30) {
        if (sheetExpanded) setExpanded(false);
        else if (sheetMode.kind === "place") showList();
      }
    });
  })();

  // ===================================================================
  // Отметка статуса с карты (Ф6) — правила те же, что в боте
  // ===================================================================
  function startMarkFromList() {
    haptic();
    locate({ silent: false }).then(function (pos) {
      if (!pos) {
        setExpanded(true);
        return;
      }
      var near = sortedPlaces().filter(function (p) { return placeDistance(p) <= i18n.mark_radius_m; });
      if (near.length === 1) openMarkModal(near[0]);
      else if (near.length > 1) {
        sheetMode = { kind: "list" };
        renderSheet();
        setExpanded(true);
        toast(ui("near_many").replace("{n}", near.length), "info");
      } else {
        setExpanded(true);
        toast(ui("mark_remote"), "info");
      }
    });
  }

  var modal = document.getElementById("modal");
  var modalCard = document.getElementById("modal-card");

  function closeModal() {
    modal.classList.remove("modal--open");
    setTimeout(function () { modal.hidden = true; }, 200);
  }

  modal.addEventListener("click", function (e) {
    if (e.target.dataset.close) closeModal();
  });

  function openMarkModal(place) {
    if (!place) return;
    haptic();
    if (!initData) {
      toast(ui("mark_need_tg"), "warn");
      return;
    }
    var pos = freshUserPos();
    var dist = pos ? distanceM(pos.lat, pos.lng, place.lat, place.lng) : null;
    var isNear = dist != null && dist <= i18n.mark_radius_m;
    var html = '<div class="modal__head"><div><h3>' + esc(ui("mark_title")) + "</h3><div class=\"sheet__sub\">" + esc(place.name) + "</div></div>" +
      '<button type="button" class="icon-btn" data-close="1" aria-label="' + esc(ui("close")) + '">' + icon("x") + "</button></div>";
    html += '<div class="geo-note ' + (isNear ? "geo-note--ok" : "") + '">' + esc(isNear ? ui("mark_near") : ui("mark_remote")) + "</div>";
    place.rows.forEach(function (r) {
      if (place.rows.length > 1) html += '<div class="mark-fuel">' + esc(fuelText(r.fuel_type)) + "</div>";
      html += '<div class="mark-grid">' + STATUS_ORDER.map(function (s) {
        return '<button type="button" class="mark-btn mark-btn--' + s + '" data-sid="' + r.id + '" data-status="' + s + '">' + icon(STATUS_ICON[s]) + "<span>" + esc(statusText(s)) + "</span></button>";
      }).join("") + "</div>";
    });
    html += '<button type="button" class="cta cta--ghost cta--block" data-close="1">' + esc(ui("cancel")) + "</button>";
    modalCard.innerHTML = html;
    modal.hidden = false;
    requestAnimationFrame(function () { modal.classList.add("modal--open"); });
    if (!pos) {
      locate({ silent: true }).then(function (p) {
        if (!p || !modal.classList.contains("modal--open")) return;
        var d = distanceM(p.lat, p.lng, place.lat, place.lng);
        var note = modalCard.querySelector(".geo-note");
        if (note && d <= i18n.mark_radius_m) {
          note.textContent = ui("mark_near");
          note.classList.add("geo-note--ok");
        }
      });
    }
  }

  modalCard.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-status]");
    if (!btn || btn.disabled) return;
    var all = modalCard.querySelectorAll(".mark-btn");
    Array.prototype.forEach.call(all, function (b) { b.disabled = true; });
    btn.classList.add("mark-btn--busy");
    var pos = freshUserPos();
    var body = { initData: initData, station_id: Number(btn.dataset.sid), status: btn.dataset.status };
    if (pos) {
      body.lat = pos.lat;
      body.lng = pos.lng;
    }
    fetch("/api/mark", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }); })
      .then(function (j) {
        if (j.ok) {
          haptic("ok");
          closeModal();
          toast(j.message || "✅", "ok");
          refresh();
        } else {
          haptic("warning");
          Array.prototype.forEach.call(all, function (b) { b.disabled = false; });
          btn.classList.remove("mark-btn--busy");
          toast(j.message || ui("mark_error"), "warn");
          if (j.outcome === "duplicate" || j.outcome === "protected" || j.outcome === "rate_limited") closeModal();
        }
      })
      .catch(function () {
        haptic("error");
        Array.prototype.forEach.call(all, function (b) { b.disabled = false; });
        btn.classList.remove("mark-btn--busy");
        toast(ui("mark_error"), "warn");
      });
  });

  // ===================================================================
  // Жалоба на данные станции (неверный адрес/цена и т.п.) — уходит админу
  // ===================================================================
  function openReportModal(place) {
    if (!place) return;
    haptic();
    if (!initData) {
      toast(ui("mark_need_tg"), "warn");
      return;
    }
    var html = '<div class="modal__head"><div><h3>' + esc(ui("report_title")) + "</h3><div class=\"sheet__sub\">" + esc(place.name) + "</div></div>" +
      '<button type="button" class="icon-btn" data-close="1" aria-label="' + esc(ui("close")) + '">' + icon("x") + "</button></div>" +
      '<textarea id="report-text" class="report-textarea" maxlength="500" placeholder="' + esc(ui("report_placeholder")) + '"></textarea>' +
      '<button type="button" class="cta cta--block" id="report-send">' + icon("flag") + esc(ui("report_send")) + "</button>" +
      '<button type="button" class="cta cta--ghost cta--block" data-close="1">' + esc(ui("cancel")) + "</button>";
    modalCard.innerHTML = html;
    modalCard.dataset.reportStationId = place.rows[0].id;
    modal.hidden = false;
    requestAnimationFrame(function () { modal.classList.add("modal--open"); });
  }

  modalCard.addEventListener("click", function (e) {
    var btn = e.target.closest("#report-send");
    if (!btn) return;
    var ta = document.getElementById("report-text");
    var text = ((ta && ta.value) || "").trim();
    if (!text) {
      toast(ui("report_empty"), "warn");
      return;
    }
    btn.disabled = true;
    fetch("/api/report", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ initData: initData, station_id: Number(modalCard.dataset.reportStationId), text: text }),
    })
      .then(function (r) { return r.json().catch(function () { return {}; }); })
      .then(function (j) {
        if (j.ok) {
          haptic("ok");
          closeModal();
          toast(ui("report_sent"), "ok");
        } else {
          haptic("warning");
          btn.disabled = false;
          toast(ui("report_error"), "warn");
        }
      })
      .catch(function () {
        haptic("error");
        btn.disabled = false;
        toast(ui("report_error"), "warn");
      });
  });

  // ===================================================================
  // Уведомление внизу
  // ===================================================================
  var toastTimer = null;
  function toast(text, kind) {
    var el = document.getElementById("toast");
    el.textContent = text;
    el.className = "toast toast--" + (kind || "info");
    el.hidden = false;
    requestAnimationFrame(function () { el.classList.add("toast--show"); });
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      el.classList.remove("toast--show");
      setTimeout(function () { el.hidden = true; }, 250);
    }, 4200);
  }

  // ===================================================================
  // Загрузка и обновление
  // ===================================================================
  function fetchJson(url) {
    return fetch(url, { cache: "no-store" }).then(function (r) {
      if (!r.ok && r.status !== 200) throw new Error("HTTP " + r.status);
      return r.json().then(function (j) { return { json: j, stale: r.headers.get("X-Data-Stale") === "1" }; });
    });
  }

  function applyData(i18nRes, stRes) {
    i18n = i18nRes.json;
    stations = stRes.json;
    dataStale = stRes.stale;
    places = buildPlaces(stations);
  }

  function renderAll() {
    renderTopbar();
    renderFilter();
    renderWeather();
    renderMarkers();
    renderSheet();
    document.getElementById("locate-btn").innerHTML = icon("locate");
    document.getElementById("locate-btn").setAttribute("aria-label", ui("locate_me"));
    if (i18n.festive) startFestive();
    syncLayout();
  }

  function refresh() {
    // Если сейчас открыта карточка конкретной станции — запомним её статус
    // ДО обновления данных, чтобы при реальном изменении статуса водитель,
    // который на неё смотрит, почувствовал это через haptic (не только
    // увидел незаметную смену цвета).
    var watchedKey = sheetMode.kind === "place" ? sheetMode.key : null;
    var watchedBefore = watchedKey && placeByKey[watchedKey] ? bestStatus(placeByKey[watchedKey].rows) : null;
    return Promise.all([fetchJson("/api/i18n"), fetchJson("/api/stations")])
      .then(function (res) {
        applyData(res[0], res[1]);
        if (watchedBefore != null && placeByKey[watchedKey]) {
          var after = bestStatus(placeByKey[watchedKey].rows);
          if (after !== watchedBefore) {
            haptic(STATUS_RANK[after] < STATUS_RANK[watchedBefore] ? "ok" : "warning");
          }
        }
        renderAll();
      })
      .catch(function () {
        dataStale = true;
        renderSheet();
      });
  }

  function askLangFromBot() {
    if (!initData || urlLang) return Promise.resolve();
    return fetch("/api/me", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ initData: initData }) })
      .then(function (r) { return r.json(); })
      .then(function (j) { if (j && j.ok && (j.lang === "uz" || j.lang === "ru")) lang = j.lang; })
      .catch(function () {});
  }

  function showLoadError() {
    var el = document.getElementById("loading");
    var ru = lang === "ru";
    el.innerHTML = '<div class="load-error"><p>' + (ru ? "Не удалось загрузить данные." : "Maʼlumotni yuklab boʻlmadi.") +
      '</p><button type="button" class="cta" id="retry">' + icon("refreshCw") + (ru ? "Повторить" : "Qayta urinish") + "</button></div>";
    document.getElementById("retry").onclick = function () {
      el.innerHTML = '<div class="loading__logo"></div><div class="skeleton"></div><div class="skeleton skeleton--short"></div>';
      init();
    };
  }

  // ===================================================================
  // Короткий онбординг (3 шага) при первом открытии
  // ===================================================================
  function renderOnboard() {
    var key = onboardSteps[onboardIdx];
    var last = onboardIdx === onboardSteps.length - 1;
    var html = '<div class="onboard__dots">' + onboardSteps.map(function (_, i) {
      return '<span class="onboard__dot' + (i === onboardIdx ? " onboard__dot--on" : "") + '"></span>';
    }).join("") + "</div>" +
      "<h3>" + esc(ui(key + "_title")) + "</h3><p>" + esc(ui(key + "_body")) + "</p>" +
      '<div class="onboard__actions">' +
      (last ? "" : '<button type="button" class="cta cta--ghost" id="onboard-skip">' + esc(ui("onboard_skip")) + "</button>") +
      '<button type="button" class="cta" id="onboard-next">' + esc(last ? ui("onboard_done") : ui("onboard_next")) + "</button>" +
      "</div>";
    document.getElementById("onboard-card").innerHTML = html;
  }

  function finishOnboard() {
    try { localStorage.setItem(ONBOARD_KEY, "1"); } catch (e) { /* приватный режим */ }
    var el = document.getElementById("onboard");
    el.classList.remove("onboard--open");
    setTimeout(function () { el.hidden = true; }, 200);
  }

  function maybeShowOnboarding() {
    var seen = true;
    try { seen = !!localStorage.getItem(ONBOARD_KEY); } catch (e) { /* приватный режим — не докучаем */ }
    if (seen) return;
    onboardIdx = 0;
    renderOnboard();
    var el = document.getElementById("onboard");
    el.hidden = false;
    requestAnimationFrame(function () { el.classList.add("onboard--open"); });
  }

  document.getElementById("onboard").addEventListener("click", function (e) {
    if (e.target.closest("#onboard-next")) {
      if (onboardIdx < onboardSteps.length - 1) {
        onboardIdx++;
        renderOnboard();
      } else {
        finishOnboard();
      }
    } else if (e.target.closest("#onboard-skip")) {
      finishOnboard();
    }
  });

  // ===================================================================
  // Диплинк из уведомления: ?station=ID открывает карточку сразу
  // ===================================================================
  function maybeOpenFromDeepLink() {
    if (!startStationId || startParamHandled) return;
    startParamHandled = true;
    var target = null;
    for (var i = 0; i < places.length; i++) {
      if (places[i].rows.some(function (r) { return r.id === startStationId; })) { target = places[i]; break; }
    }
    if (target) setTimeout(function () { openPlace(target.key, true); }, 350);
    return !!target;
  }

  function init() {
    applyTheme();
    Promise.all([fetchJson("/api/i18n"), fetchJson("/api/stations"), askLangFromBot(), loadFavorites()])
      .then(function (res) {
        if (!Array.isArray(res[1].json)) throw new Error("bad data");
        applyData(res[0], res[1]);
        if (!map) {
          renderTopbar();
          syncLayout();
          initMap();
          setInterval(refresh, REFRESH_MS);
          setInterval(loadWeather, 30 * 60 * 1000);
        }
        renderAll();
        loadWeather();
        silentLocateIfAllowed();
        var loading = document.getElementById("loading");
        loading.classList.add("loading--hide");
        setTimeout(function () { loading.style.display = "none"; }, 300);
        if (!maybeOpenFromDeepLink()) maybeShowOnboarding();
      })
      .catch(showLoadError);
  }

  document.getElementById("lang-toggle").addEventListener("click", function () {
    lang = lang === "uz" ? "ru" : "uz";
    localStorage.setItem(LANG_KEY, lang);
    haptic();
    if (i18n) renderAll();
  });

  if (tg) {
    tgCall(function () {
      tg.onEvent("themeChanged", applyTheme);
    });
  } else if (window.matchMedia) {
    var mq = window.matchMedia("(prefers-color-scheme: dark)");
    if (mq.addEventListener) mq.addEventListener("change", applyTheme);
  }

  window.addEventListener("resize", function () {
    syncLayout();
  });

  // ===================================================================
  // Праздничный режим: снег (уважаем «уменьшить движение»)
  // ===================================================================
  var festiveStarted = false;
  function startFestive() {
    if (festiveStarted) return;
    festiveStarted = true;
    document.body.classList.add("festive");
    document.getElementById("festive-art").textContent = "❄️";
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    var canvas = document.getElementById("snow");
    var ctx = canvas.getContext("2d");
    function resize() {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    }
    resize();
    window.addEventListener("resize", resize);
    var flakes = [];
    for (var i = 0; i < 45; i++) {
      var big = Math.random() < 0.3;
      flakes.push({ x: Math.random() * canvas.width, y: Math.random() * canvas.height, r: big ? 2 + Math.random() * 1.6 : 0.8 + Math.random() * 1.2, s: big ? 0.3 + Math.random() * 0.4 : 0.6 + Math.random() * 0.8, a: big ? 0.45 : 0.75, sway: 0.4 + Math.random() * 0.8, phase: Math.random() * 6.28 });
    }
    (function loop(t) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "#fff";
      flakes.forEach(function (f) {
        f.y += f.s;
        if (f.y > canvas.height) { f.y = -4; f.x = Math.random() * canvas.width; }
        ctx.globalAlpha = f.a;
        ctx.beginPath();
        ctx.arc(f.x + Math.sin(t / 1000 + f.phase) * f.sway * 6, f.y, f.r, 0, 6.283);
        ctx.fill();
      });
      requestAnimationFrame(loop);
    })(0);
  }

  init();
})();
