(function () {
  "use strict";

  // Telegram Mini App: если открыто внутри Telegram — расширяем на весь
  // экран и сообщаем, что страница готова. Вне Telegram window.Telegram
  // просто не определён, и весь этот блок тихо пропускается.
  if (window.Telegram && window.Telegram.WebApp) {
    window.Telegram.WebApp.ready();
    window.Telegram.WebApp.expand();
  }

  // Палитра статуса — 5 намеренно далёких друг от друга оттенков (не
  // соседних по цветовому кругу), подобранных вместе с иконками (которые
  // всегда разные) как ВТОРОЙ, независимый от цвета канал считывания.
  // "queue" раньше был янтарным (#F59E0B) — визуально почти не отличался
  // от "low_fuel" (#F97316): оба оранжево-жёлтые, 14° по цветовому кругу
  // (см. скриншот легенды с двумя одинаковыми на вид точками). Заменён на
  // фиолетовый — единственный такой в палитре, дальше всего от тёплой
  // red/orange-группы. Остальные 4 уже разнесены достаточно (зелёный/
  // оранжевый/красный/нейтрально-серый) и оставлены как есть.
  var STATUS_COLORS = {
    working: "#16A34A",
    queue: "#7C3AED",
    low_fuel: "#F97316",
    closed: "#DC2626",
    no_data: "#94A3B8",
  };

  // Mini App — единственное место интерфейса, использующее иконки вместо
  // эмодзи (в самом боте эмодзи остаются — ограничение Telegram Bot API).
  // Один набор — Lucide (lucide.dev), stroke-based, 24x24, без смешивания
  // со сторонними стилями. Содержимое path/circle/rect скопировано из
  // официального lucide-static без изменений.
  var ICON_PATHS = {
    // Статус "работает"
    checkCircle2: '<circle cx="12" cy="12" r="10"/><path d="m16 9-5.5 5.5L8 12"/>',
    // Статус "очередь" (в бейдже) / деталь "очередь" в карточке
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="M16 3.128a4 4 0 0 1 0 7.744"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/>',
    // Статус "мало топлива"
    alertTriangle: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    // Статус "закрыта"
    xCircle: '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
    // Статус "нет данных"
    circleDashed:
      '<path d="M10.1 2.182a10 10 0 0 1 3.8 0"/><path d="M13.9 21.818a10 10 0 0 1-3.8 0"/><path d="M17.609 3.721a10 10 0 0 1 2.69 2.7"/><path d="M2.182 13.9a10 10 0 0 1 0-3.8"/><path d="M20.279 17.609a10 10 0 0 1-2.7 2.69"/><path d="M21.818 10.1a10 10 0 0 1 0 3.8"/><path d="M3.721 6.391a10 10 0 0 1 2.7-2.69"/><path d="M6.391 20.279a10 10 0 0 1-2.69-2.7"/>',
    // Бейдж "подтверждено вторым водителем"
    badgeCheck:
      '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76"/><path d="m16 9-5.5 5.5L8 12"/>',
    // Деталь "обновлено X назад"
    clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    // Деталь "цена"
    banknote: '<rect width="20" height="12" x="2" y="6" rx="2"/><circle cx="12" cy="12" r="2"/><path d="M6 12h.01M18 12h.01"/>',
    // Адрес станции
    mapPin: '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
    // Кнопка маршрута
    navigation: '<path d="M10.03 15.76a3 3 0 0 0-1.8-1.8l-5.71-2.08a1 1 0 0 1 .1-1.8l17-7a1 1 0 0 1 1.3 1.3l-7 17a1 1 0 0 1-1.86-.04z"/>',
    // Топливо (маркер станции + чипы фильтра)
    fuel: '<path d="M14 13h2a2 2 0 0 1 2 2v2a2 2 0 0 0 4 0v-6.998a2 2 0 0 0-.59-1.42L18 5"/><path d="M14 21V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v16"/><path d="M2 21h13"/><path d="M3 9h11"/>',
    // Чип фильтра "Все"
    layoutGrid: '<rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/>',
    // Погода: ясно
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
    // Погода: переменная облачность
    cloudSun: '<path d="M12 2v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="M20 12h2"/><path d="m19.07 4.93-1.41 1.41"/><path d="M15.947 12.65a4 4 0 0 0-5.925-4.128"/><path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6Z"/>',
    // Погода: пасмурно
    cloud: '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h.79a4.5 4.5 0 1 1 0 9Z"/>',
    // Погода: дождь
    cloudRain: '<path d="M4 14.9A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M16 14v6"/><path d="M8 14v6"/><path d="M12 16v6"/>',
    // Погода: снег
    cloudSnow: '<path d="M4 14.9A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M8 15h.01"/><path d="M8 19h.01"/><path d="M12 17h.01"/><path d="M12 21h.01"/><path d="M16 15h.01"/><path d="M16 19h.01"/>',
    // Кнопка "моё местоположение"
    locate: '<circle cx="12" cy="12" r="2"/><path d="M12 2v3"/><path d="M19 12h3"/><path d="M12 19v3"/><path d="M2 12h3"/>',
    // Повторить попытку (экран ошибки загрузки)
    refreshCw:
      '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/>',
    // Новость категории "страна"
    globe:
      '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    // Новость категории "город"
    building2:
      '<path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z"/><path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"/><path d="M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2"/><path d="M10 6h4"/><path d="M10 10h4"/><path d="M10 14h4"/><path d="M10 18h4"/>',
    // Срочное объявление админа — первая карточка карусели новостей
    megaphone: '<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',
  };

  var STATUS_ICON = {
    working: "checkCircle2",
    queue: "users",
    low_fuel: "alertTriangle",
    closed: "xCircle",
    no_data: "circleDashed",
  };

  function icon(name) {
    return (
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round">' +
      ICON_PATHS[name] +
      "</svg>"
    );
  }

  // Единая зимняя виньетка topbar (festive-режим) — ёлка + колонка со
  // "снеговой шапкой" + машина, ОДНА композиция вместо нескольких
  // разрозненных значков, еле заметная (прозрачность — в CSS у
  // #festive-art), чтобы не превратить topbar в плакат.
  function festiveArtSvg() {
    return (
      '<svg viewBox="0 0 64 30" fill="none" stroke="#fff" stroke-width="1.6" ' +
      'stroke-linecap="round" stroke-linejoin="round">' +
      '<circle cx="4" cy="4" r="1" fill="#fff" stroke="none"/>' +
      '<circle cx="34" cy="2" r="1" fill="#fff" stroke="none"/>' +
      '<circle cx="58" cy="6" r="1" fill="#fff" stroke="none"/>' +
      '<path d="M0 27h64"/>' +
      '<path d="M10 27v-3"/>' +
      '<path d="M10 10l-5 6h10z"/>' +
      '<path d="M10 16l-6 6h12z"/>' +
      '<rect x="26" y="12" width="8" height="15" rx="1.5"/>' +
      '<path d="M26 10h8" stroke-width="2.4"/>' +
      '<path d="M34 16h3a2 2 0 0 1 2 2v4a1.5 1.5 0 0 0 3 0v-7"/>' +
      '<path d="M44 24h16l-2-5a2 2 0 0 0-2-1h-8a2 2 0 0 0-2 1z"/>' +
      '<circle cx="48" cy="25" r="1.6" fill="#fff" stroke="none"/>' +
      '<circle cx="58" cy="25" r="1.6" fill="#fff" stroke="none"/>' +
      "</svg>"
    );
  }

  var STORAGE_KEY = "angren_zapravka_lang";
  var lang = localStorage.getItem(STORAGE_KEY) || "uz";

  // Марки бензина, которые на карте группируются в одну общую категорию
  // "⛽ Бензин" (фильтр вверху) — но на самой метке каждая марка видна
  // раздельно (см. groupStations()/renderMarkers()). metan/propan остаются
  // простыми отдельными категориями, как и сейчас.
  var BENZIN_GRADES = ["ai92", "ai95"];
  var GRADE_SHORT = { ai92: "92", ai95: "95" };

  // Ниже этого зума метки на карте города физически сближаются (видно на
  // скриншоте — при отдалении 14 станций станут плотной группой), и
  // постоянные подписи наложились бы друг на друга. Выше этого порога
  // метки на практике всегда разнесены (см. ЗАДАЧА 1, пункт "проверено
  // визуально с 12+ маркерами") — поэтому подписи включаются только с него.
  var TAG_MIN_ZOOM = 13;

  var i18n = null;
  var stations = [];
  var activeFuel = "all";
  var map = null;
  var markers = [];
  var tagsVisible = true;

  function routeLink(lat, lng) {
    return "https://yandex.ru/maps/?rtext=~" + lat + "," + lng + "&rtt=auto";
  }

  function effectiveStatus(station) {
    if (station.is_stale || station.status === "unknown") return "no_data";
    return station.status;
  }

  function statusLabel(station) {
    var key = effectiveStatus(station);
    if (key === "no_data") return i18n.status_plain_no_data[lang];
    return (i18n.status_plain[key] && i18n.status_plain[key][lang]) || i18n.status_plain_no_data[lang];
  }

  function ageText(station) {
    if (station.minutes_ago === null || station.minutes_ago === undefined) return "";
    if (station.is_stale) return "";
    var n = station.minutes_ago;
    if (n < 1) return i18n.updated_just_now[lang];
    if (n < 60) return i18n.updated_minutes_ago[lang].replace("{n}", n);
    return i18n.updated_hours_ago[lang].replace("{n}", Math.floor(n / 60));
  }

  function statusBadgeHtml(station) {
    var statusKey = effectiveStatus(station);
    return (
      '<span class="status-badge status-badge--' +
      statusKey +
      '">' +
      icon(STATUS_ICON[statusKey]) +
      statusLabel(station) +
      "</span>"
    );
  }

  // Время/очередь/цена для ОДНОЙ строки station (одной марки топлива).
  // Используется как есть для metan/propan/одномарочного бензина, и
  // повторяется на каждую марку для двухмарочного бензина (см. popupHtml) —
  // так полная карточка не теряет ни одной текущей детали ни для одной
  // из веток.
  function stationMetaHtml(station) {
    var metaRows = "";
    if (station.is_confirmed && !station.is_stale) {
      metaRows +=
        '<div class="station-card__meta-row">' + icon("badgeCheck") + i18n.map_ui.map_confirmed_label[lang] + "</div>";
    }
    var age = ageText(station);
    if (age) {
      metaRows += '<div class="station-card__meta-row">' + icon("clock") + age + "</div>";
    }
    // i18n.queue_plain[station.queue_size] защитно проверяем — "битое"
    // значение (не из no/small/big, напр. подделанный callback_data) не
    // должно рушить рендер ВСЕЙ карты через необработанное исключение.
    if (station.queue_size && !station.is_stale && i18n.queue_plain[station.queue_size]) {
      metaRows +=
        '<div class="station-card__meta-row">' +
        icon("users") +
        i18n.queue_plain[station.queue_size][lang] +
        "</div>";
    }
    if (station.price && !station.is_stale) {
      metaRows +=
        '<div class="station-card__meta-row">' +
        icon("banknote") +
        formatPrice(station.price) +
        " " +
        i18n.map_ui.map_price_unit[lang] +
        "</div>";
    }
    return metaRows ? '<div class="station-card__meta">' + metaRows + "</div>" : "";
  }

  function popupHtml(group) {
    var first = group.rows[0];
    var isMultiGrade = group.category === "benzin" && group.rows.length > 1;

    var html = '<div class="station-card">';
    html += '<div class="station-card__head">';
    html += '<h3 class="station-card__name">' + escapeHtml(group.name) + "</h3>";
    // Один общий статус-бейдж в заголовке имеет смысл только когда есть
    // ровно один статус на станцию; у двухмарочного бензина у каждой марки
    // свой статус, поэтому бейдж там переезжает вниз, к своей марке.
    if (!isMultiGrade) {
      html += statusBadgeHtml(first);
    }
    html += "</div>";

    if (group.address) {
      html +=
        '<div class="station-card__address">' +
        icon("mapPin") +
        '<a target="_blank" rel="noopener" href="' +
        routeLink(group.lat, group.lng) +
        '">' +
        escapeHtml(group.address) +
        "</a></div>";
    }

    if (isMultiGrade) {
      group.rows.forEach(function (row) {
        html += '<div class="station-card__grade">';
        html +=
          '<div class="station-card__grade-head">' +
          '<span class="station-card__grade-label">' + fuelLabel(row.fuel_type) + "</span>" +
          statusBadgeHtml(row) +
          "</div>";
        html += stationMetaHtml(row);
        html += "</div>";
      });
    } else {
      if (group.category === "benzin") {
        html += '<div class="station-card__grade-label">' + fuelLabel(first.fuel_type) + "</div>";
      }
      html += stationMetaHtml(first);
    }

    html +=
      '<a class="station-card__route" target="_blank" rel="noopener" href="' +
      routeLink(group.lat, group.lng) +
      '">' +
      icon("navigation") +
      i18n.map_ui.map_address_link[lang] +
      "</a>";
    html += "</div>";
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
    return i18n.fuel_plain[key][lang];
  }

  function renderTopbar() {
    document.querySelector(".topbar-brand__logo").innerHTML = icon("fuel");
    // ❄️ — единственный новогодний акцент в заголовке (намеренно без второй
    // иконки/бейджа рядом — см. комментарий у body.festive в style.css).
    document.getElementById("title").textContent =
      (i18n.festive ? "❄️ " : "") + i18n.map_ui.map_title[lang];
    document.getElementById("lang-toggle").textContent = i18n.lang_plain_names[lang === "uz" ? "ru" : "uz"];
    document.getElementById("station-count").innerHTML = icon("fuel") + stations.length;
  }

  // Детерминированная ротация по времени суток — сутки режутся на
  // slotHours-часовые отрезки, индекс элемента — номер текущего отрезка по
  // модулю длины пула: все открывшие приложение в один и тот же отрезок
  // видят один и тот же элемент, а в следующий отрезок он сам сменится без
  // перезагрузки (см. setInterval в конце файла). Общая для /tip_add и
  // /news_add пулов.
  function pickByTimeSlot(items, slotHours) {
    if (!items || !items.length) return null;
    var now = new Date();
    var slot = Math.floor(now.getHours() / slotHours);
    var dayIndex = Math.floor(now.getTime() / 86400000);
    var idx = (dayIndex * (24 / slotHours) + slot) % items.length;
    return items[idx];
  }

  // ===== Блок под топбаром =====
  // По просьбе пользователя (2026-12-16) убрали из интерфейса саму карусель
  // новостей (пул /news_add) — осталось только разовое срочное /announce
  // от админа, если он его выставил (см. bot/handlers/admin.py), одной
  // акцентной карточкой без скролла. Код карточек (newsCardHtml) и сам пул
  // /news_add/get_all_news в базе НЕ трогали — специально, чтобы карусель
  // можно было быстро вернуть, просто раскомментировав цикл ниже.
  var CATEGORY_ICON = { fuel: "fuel", country: "globe", city: "building2" };

  // Разрешаем ссылку в карточке только если это настоящий http(s)-URL (не
  // javascript:/data: и т.п.), и экранируем спецсимволы перед подстановкой
  // в атрибут href — источник данных это админ через /news_add, но лишняя
  // защита от разметки, которая сама вставляется строкой, не повредит.
  function safeUrl(url) {
    if (!url || !/^https?:\/\//i.test(url)) return null;
    return url.replace(/"/g, "%22").replace(/'/g, "%27").replace(/</g, "%3C").replace(/>/g, "%3E");
  }

  // "N минут/часов назад" по published_at (текстовый timestamp из Postgres,
  // см. news_items.published_at в bot/database.py) — переиспользуем те же
  // i18n-ключи, что и "обновлено X назад" у станций (ageText выше), чтобы
  // не заводить отдельный перевод под семантически то же самое.
  function newsTimeAgo(publishedAt) {
    if (!publishedAt) return "";
    var parsed = Date.parse(publishedAt.replace(" ", "T"));
    if (isNaN(parsed)) return "";
    var diffMin = Math.max(0, Math.floor((Date.now() - parsed) / 60000));
    if (diffMin < 1) return i18n.updated_just_now[lang];
    if (diffMin < 60) return i18n.updated_minutes_ago[lang].replace("{n}", diffMin);
    return i18n.updated_hours_ago[lang].replace("{n}", Math.floor(diffMin / 60));
  }

  function newsCardHtml(item, urgent) {
    var text = item[lang] || item.ru || item.uz || "";
    var metaParts = [];
    if (!urgent) {
      var time = newsTimeAgo(item.published_at);
      if (time) metaParts.push(time);
      if (item.source) metaParts.push(escapeHtml(item.source));
    }
    var html = '<div class="news-card' + (urgent ? " news-card--urgent" : "") + '">';
    html += '<div class="news-card__icon">' + icon(urgent ? "megaphone" : CATEGORY_ICON[item.category] || "globe") + "</div>";
    html += '<div class="news-card__body">';
    if (metaParts.length) html += '<div class="news-card__meta">' + metaParts.join(" · ") + "</div>";
    html += '<div class="news-card__title">' + escapeHtml(text) + "</div>";
    var url = safeUrl(item.url);
    if (url) {
      html +=
        '<a class="news-card__link" target="_blank" rel="noopener" href="' +
        url +
        '">' +
        i18n.map_ui.map_news_more[lang] +
        " →</a>";
    }
    html += "</div></div>";
    return html;
  }

  function renderNewsCarousel() {
    var container = document.getElementById("news-carousel");
    var cards = [];
    var announceText = (i18n.announce && i18n.announce[lang]) || "";
    if (announceText) {
      cards.push(newsCardHtml({ ru: i18n.announce.ru, uz: i18n.announce.uz }, true));
    }
    // Пул /news_add временно не показываем (см. комментарий выше) — чтобы
    // вернуть карусель, раскомментировать:
    // (i18n.news || []).forEach(function (item) { cards.push(newsCardHtml(item, false)); });
    if (!cards.length) {
      container.style.display = "none";
      container.innerHTML = "";
      return;
    }
    container.style.display = "flex";
    container.innerHTML = cards.join("");
  }

  // ===== Рамка с полезными советами (топбар, под прогнозом погоды) =====
  // Пул советов приходит с бэка (i18n.tips, см. get_all_tips() в
  // bot/database.py), пополняется админом через /tip_add — без правки
  // кода. Ротация — см. pickByTimeSlot() выше.
  var TIP_SLOT_HOURS = 4; // 24 / 4 = 6 смен совета в сутки

  function renderTip() {
    var el = document.getElementById("tip-card");
    var tip = pickByTimeSlot(i18n.tips, TIP_SLOT_HOURS);
    if (!tip) {
      el.style.display = "none";
      return;
    }
    el.innerHTML = '<span class="tip-card__icon">💡</span><span></span>';
    el.lastElementChild.textContent = tip[lang] || tip.ru || tip.uz;
    el.style.display = "flex";
  }

  // ===== Погода в Ангрене (топбар) =====
  // ПРОТОТИП: данные ниже — фиксированный мок (не Open-Meteo), ждёт
  // подтверждения выбранного макета (циферблат + предупреждение о
  // гололёде + 5 дней день/ночь) перед тем, как заводить реальный запрос
  // к /api/weather. Верстка/иконки/логика уже боевые.
  var WEATHER_ICON = {
    clear: "sun",
    partly: "cloudSun",
    cloudy: "cloud",
    rain: "cloudRain",
    snow: "cloudSnow",
  };

  var WEEKDAY_SHORT = {
    uz: ["Yak", "Dush", "Sesh", "Chor", "Pay", "Jum", "Shan"],
    ru: ["Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб"],
  };

  var MONTH_SHORT = {
    uz: ["yan", "fev", "mar", "apr", "may", "iyun", "iyul", "avg", "sen", "okt", "noy", "dek"],
    ru: ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"],
  };

  function mockWeatherDays() {
    var conditions = ["snow", "cloudy", "rain", "partly", "clear"];
    var dayTemps = [-2, 0, 1, 3, 4];
    var nightTemps = [-6, -4, -1, 0, 1];
    var today = new Date();
    var days = [];
    for (var i = 0; i < 5; i++) {
      var d = new Date(today);
      d.setDate(today.getDate() + i);
      days.push({
        weekday: WEEKDAY_SHORT[lang][d.getDay()],
        date: d.getDate() + " " + MONTH_SHORT[lang][d.getMonth()],
        condition: conditions[i],
        day: dayTemps[i],
        night: nightTemps[i],
      });
    }
    return days;
  }

  function renderWeather() {
    var days = mockWeatherDays();
    var today = days[0];

    // Пилюля в топбаре — компактный триггер поповера: иконка + сегодняшняя
    // дневная температура, сам разворачиваемый прогноз — см. renderWeather
    // ниже и .weather-popup в style.css.
    document.getElementById("weather-pill").innerHTML =
      icon(WEATHER_ICON[today.condition]) + "<span>" + today.day + "°</span>";

    document.getElementById("weather-dial").innerHTML =
      icon(WEATHER_ICON[today.condition]) +
      '<div class="weather-dial__t">↑' + today.day + "° ↓" + today.night + "°</div>";

    // Риск гололёда: ночная температура около/ниже нуля при осадках
    // (снег/дождь) хотя бы в один из 5 дней — предупреждение общее для
    // всей ленты, не привязано к конкретному дню (вариант "сегодня vs
    // когда-то на неделе" меньше путает водителя, чем бейдж на одной
    // карточке из пяти).
    var icyRisk = days.some(function (d) {
      return d.night <= 0 && (d.condition === "snow" || d.condition === "rain");
    });
    var warnEl = document.getElementById("weather-warn");
    if (icyRisk) {
      warnEl.style.display = "flex";
      warnEl.innerHTML =
        icon("alertTriangle") +
        "<span>" +
        (lang === "uz"
          ? "Tungi gololyod xavfi — yo'lda ehtiyot bo'ling"
          : "Риск гололёда ночью — осторожнее на дороге") +
        "</span>";
    } else {
      warnEl.style.display = "none";
    }

    document.getElementById("weather-days").innerHTML = days
      .map(function (d, i) {
        return (
          '<div class="weather-day">' +
          '<div class="weather-day__wd">' +
          (i === 0 ? (lang === "uz" ? "Bugun" : "Сегодня") : d.weekday) +
          "</div>" +
          '<div class="weather-day__date">' +
          d.date +
          "</div>" +
          icon(WEATHER_ICON[d.condition]) +
          '<div class="weather-day__t"><b>' +
          d.day +
          "°</b> / " +
          d.night +
          "°</div>" +
          "</div>"
        );
      })
      .join("");
  }

  // #map — position:absolute с top, который зависит от фактической высоты
  // topbar + news-carousel + fuel-filter — вместо константы в CSS. Поповер
  // погоды (#weather-popup) сюда НЕ входит: он position:absolute поверх
  // карты и не участвует в потоке документа (см. positionWeatherPopup()).
  function syncMapOffset() {
    var header =
      document.getElementById("topbar").offsetHeight +
      document.getElementById("news-carousel").offsetHeight +
      document.getElementById("fuel-filter").offsetHeight;
    document.getElementById("map").style.top = header + "px";
    // Leaflet кеширует размер контейнера на момент L.map(...)/последнего
    // invalidateSize() — после того, как мы меняем top (а значит, и высоту
    // контейнера), карту нужно явно попросить пересчитать размер, иначе
    // тайлы не дорисуются по новой границе.
    if (map) map.invalidateSize();
  }

  // Поповер погоды позиционируется строго под topbar (который теперь одна
  // компактная строка, но его высота всё равно может чуть плавать — другой
  // язык/перенос текста), а не константой в CSS.
  function positionWeatherPopup() {
    var topbarH = document.getElementById("topbar").offsetHeight;
    document.getElementById("weather-popup").style.top = topbarH + 8 + "px";
  }

  // Верхний фильтр — всегда ровно 4 категории (Все/Метан/Пропан/Бензин),
  // АИ-92/АИ-95 в нём не разбиваются отдельно (см. ЗАДАЧА 2): это чисто
  // фронтовое решение, "fuel_plain" от бэкенда по-прежнему содержит ai92/
  // ai95 как отдельные ключи (нужны для popupHtml/тегов), поэтому список
  // категорий фильтра задан явно, а не выведен из Object.keys(fuel_plain).
  var FILTER_CATEGORIES = ["metan", "propan", "benzin"];

  function renderFuelFilter() {
    var container = document.getElementById("fuel-filter");
    container.innerHTML = "";

    var allChip = document.createElement("div");
    allChip.className = "fuel-chip" + (activeFuel === "all" ? " active" : "");
    allChip.innerHTML = icon("layoutGrid") + "<span>" + i18n.map_ui.map_filter_all[lang] + "</span>";
    allChip.onclick = function () {
      activeFuel = "all";
      renderFuelFilter();
      renderMarkers();
    };
    container.appendChild(allChip);

    FILTER_CATEGORIES.forEach(function (key) {
      var chip = document.createElement("div");
      chip.className = "fuel-chip" + (activeFuel === key ? " active" : "");
      chip.innerHTML = icon("fuel") + "<span>" + fuelLabel(key) + "</span>";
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
        var label = key === "no_data" ? i18n.status_plain_no_data[lang] : i18n.status_plain[key][lang];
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

  // Физическая заправка с двумя марками бензина — сегодня это просто две
  // строки /api/stations с одинаковыми name/address/координатами (см.
  // bot/handlers/add_station.py — одна строка на марку, без отдельной
  // таблицы). Группировка целиком на фронтенде: бэкенду НЕ нужно отдавать
  // отдельную структуру вроде station_fuels — ключ "одна и та же точка на
  // карте" уже однозначно виден в сегодняшнем плоском списке.
  function groupKey(s) {
    return s.name + "|" + s.address + "|" + s.lat.toFixed(5) + "|" + s.lng.toFixed(5);
  }

  function categoryOf(fuelType) {
    return BENZIN_GRADES.indexOf(fuelType) !== -1 ? "benzin" : fuelType;
  }

  function groupStations(list) {
    var byKey = {};
    var order = [];
    list.forEach(function (s) {
      var category = categoryOf(s.fuel_type);
      // metan/propan не группируются между разными станциями — только
      // бензин может иметь больше одной строки на одну и ту же точку.
      var key = category === "benzin" ? groupKey(s) : "single:" + s.id;
      if (!byKey[key]) {
        byKey[key] = {
          key: key,
          name: s.name,
          address: s.address,
          lat: s.lat,
          lng: s.lng,
          category: category,
          rows: [],
        };
        order.push(key);
      }
      byKey[key].rows.push(s);
    });
    return order.map(function (k) {
      return byKey[k];
    });
  }

  // "Лучший" статус группы — определяет цвет самой метки для двухмарочного
  // бензина (где нет единого статуса): приоритет "есть рабочий вариант" >
  // "есть хоть какая-то очередь/топливо" > "всё плохо/нет данных", чтобы
  // цвет пина по-прежнему давал мгновенный сигнал "сюда стоит заехать?".
  var STATUS_RANK = { working: 0, queue: 1, low_fuel: 2, closed: 3, no_data: 4 };
  function bestStatus(rows) {
    var best = "no_data";
    rows.forEach(function (r) {
      var key = effectiveStatus(r);
      if (STATUS_RANK[key] < STATUS_RANK[best]) best = key;
    });
    return best;
  }

  function markerIcon(color, pulsing) {
    return L.divIcon({
      className: "",
      html:
        '<div class="pin" style="background:' +
        color +
        '">' +
        (pulsing ? '<span class="pin-pulse" style="background:' + color + '"></span>' : "") +
        icon("fuel") +
        "</div>",
      iconSize: [28, 28],
    });
  }

  // Данные для одной пилюли: какой статус красить и показывать ли "поблёкший"
  // вид. "Никогда не было данных" (unknown) — обычный плоский серый, как
  // раньше. "Было известно, но устарело" (is_stale) — НЕ плоский серый, а
  // поблёкшая версия ПОСЛЕДНЕГО известного статуса: это и есть явный сигнал
  // свежести данных, который попросил пользователь — "была зелёной, но
  // давно" читается иначе и полезнее, чем безликое "нет данных".
  function pillStatusInfo(row) {
    if (row.status === "unknown") return { key: "no_data", faded: false };
    if (row.is_stale) return { key: row.status, faded: true };
    return { key: row.status, faded: false };
  }

  // Две маленькие угловые метки поверх пилюли — ТОЛЬКО по свежим данным
  // (как и в полной карточке, see stationMetaHtml): "подтверждено вторым
  // водителем" (галочка сверху) и "очередь" (точка снизу, цвет — тяжесть
  // очереди). Это и есть "главные показатели без клика", которые выбрал
  // пользователь, помимо самого статуса — здесь они не текст, а просто
  // два маленьких акцента, чтобы пилюля не превращалась в мини-карточку.
  function pillBadgesHtml(row) {
    var badges = "";
    if (row.is_confirmed && !row.is_stale) {
      badges += '<span class="tag-pill__badge tag-pill__badge--confirmed"></span>';
    }
    if (row.queue_size && row.queue_size !== "no" && !row.is_stale) {
      badges +=
        '<span class="tag-pill__badge tag-pill__badge--queue-' + row.queue_size + '"></span>';
    }
    return badges;
  }

  // Содержимое постоянной подписи под меткой — ЗАДАЧА 1: видно сразу, без
  // клика. Один компактный пилл на статус/марку (цвет + иконка + 2 угловых
  // акцента + для бензина — цифра марки) — так одномарочная и двухмарочная
  // бензиновая станция выглядят по-разному уже на этом уровне, не открывая
  // карточку.
  function tagHtml(group) {
    if (group.category === "benzin") {
      return group.rows
        .map(function (row) {
          var info = pillStatusInfo(row);
          return (
            '<span class="tag-pill' + (info.faded ? " tag-pill--faded" : "") + '" style="background:' +
            STATUS_COLORS[info.key] +
            '">' +
            GRADE_SHORT[row.fuel_type] +
            icon(STATUS_ICON[info.key]) +
            pillBadgesHtml(row) +
            "</span>"
          );
        })
        .join("");
    }
    var row = group.rows[0];
    var info = pillStatusInfo(row);
    return (
      '<span class="tag-pill tag-pill--plain' + (info.faded ? " tag-pill--faded" : "") + '" style="background:' +
      STATUS_COLORS[info.key] +
      '">' +
      icon(STATUS_ICON[info.key]) +
      pillBadgesHtml(row) +
      "</span>"
    );
  }

  function renderMarkers() {
    markers.forEach(function (m) {
      map.removeLayer(m);
    });
    markers = [];

    var groups = groupStations(stations).filter(function (g) {
      return activeFuel === "all" || g.category === activeFuel;
    });

    groups.forEach(function (group) {
      var isMultiGrade = group.category === "benzin" && group.rows.length > 1;
      var statusKey = isMultiGrade ? bestStatus(group.rows) : effectiveStatus(group.rows[0]);
      var color = STATUS_COLORS[statusKey];
      var marker = L.marker([group.lat, group.lng], {
        icon: markerIcon(color, statusKey === "working"),
      }).addTo(map);
      marker.bindPopup(popupHtml(group));
      marker.bindTooltip(tagHtml(group), {
        permanent: true,
        direction: "top",
        offset: [0, -14],
        className: "station-tag",
        interactive: false,
      });
      if (tagsVisible) marker.openTooltip();
      markers.push(marker);
    });
  }

  // Подписи выключаются при отдалении (см. TAG_MIN_ZOOM) — не перерисовывая
  // маркеры заново, просто открывая/закрывая уже привязанные тултипы.
  function updateTagVisibility() {
    var shouldShow = map.getZoom() >= TAG_MIN_ZOOM;
    if (shouldShow === tagsVisible) return;
    tagsVisible = shouldShow;
    markers.forEach(function (m) {
      if (tagsVisible) m.openTooltip();
      else m.closeTooltip();
    });
  }

  function renderAll() {
    renderTopbar();
    renderNewsCarousel();
    renderWeather();
    renderTip();
    renderFuelFilter();
    renderLegend();
    renderMarkers();
    syncMapOffset();
    positionWeatherPopup();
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

  // Telegram.WebApp.colorScheme ("light"/"dark") — читаем один раз при
  // запуске (Mini App не переключает тему посреди сессии без перезапуска)
  // и просто переключаем класс на body: вся тёмная палитра — в style.css
  // (body.tg-dark ...), здесь только определение режима.
  function applyTelegramTheme() {
    var scheme = (window.Telegram && window.Telegram.WebApp && window.Telegram.WebApp.colorScheme) || "light";
    document.body.classList.toggle("tg-dark", scheme === "dark");
  }

  // Кастомный Leaflet-контрол "моё местоположение" — рядом со штатными
  // +/- (Leaflet сам не умеет геолокацию, а 2ГИС/Яндекс.Карты/Google Maps
  // показывают эту кнопку по умолчанию, см. аудит).
  var userMarker = null;
  function locateMe() {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      function (pos) {
        var latlng = [pos.coords.latitude, pos.coords.longitude];
        if (userMarker) map.removeLayer(userMarker);
        userMarker = L.circleMarker(latlng, {
          radius: 8,
          color: "#2563EB",
          weight: 3,
          fillColor: "#60A5FA",
          fillOpacity: 1,
        }).addTo(map);
        map.setView(latlng, 15);
      },
      function () {
        alert(i18n.map_ui.map_locate_denied[lang]);
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  }

  function addLocateControl() {
    var LocateControl = L.Control.extend({
      options: { position: "topleft" },
      onAdd: function () {
        var btn = L.DomUtil.create("button", "locate-btn");
        btn.type = "button";
        btn.innerHTML = icon("locate");
        btn.title = i18n.map_ui.map_locate_me[lang];
        L.DomEvent.on(btn, "click", function (e) {
          L.DomEvent.stop(e);
          locateMe();
        });
        return btn;
      },
    });
    map.addControl(new LocateControl());
  }

  // Живые данные без перезагрузки страницы (см. аудит — раньше /api/*
  // запрашивались только один раз при открытии): раз в REFRESH_INTERVAL_MS
  // подтягиваем заново i18n (объявление/новости/советы тоже обновятся) и
  // список станций, перерисовываем маркеры — вид/зум карты не трогаем.
  var REFRESH_INTERVAL_MS = 60 * 1000;
  function fetchData() {
    return Promise.all([
      fetch("/api/i18n").then(function (r) {
        return r.json();
      }),
      fetch("/api/stations").then(function (r) {
        return r.json();
      }),
    ]);
  }

  function startAutoRefresh() {
    setInterval(function () {
      fetchData()
        .then(function (results) {
          i18n = results[0];
          stations = results[1];
          renderAll();
        })
        .catch(function () {
          // Один неудачный опрос — не повод что-то показывать пользователю,
          // следующий через REFRESH_INTERVAL_MS всё исправит сам.
        });
    }, REFRESH_INTERVAL_MS);
  }

  function showLoadError(err) {
    var loading = document.getElementById("loading");
    loading.innerHTML =
      '<div class="load-error">Error: ' +
      String(err) +
      '<button type="button" class="load-retry-btn">' +
      icon("refreshCw") +
      "<span>Qayta urinish / Повторить</span>" +
      "</button></div>";
    loading.querySelector(".load-retry-btn").onclick = function () {
      loading.innerHTML =
        '<div class="skeleton-row"></div><div class="skeleton-row"></div><div class="skeleton-row"></div>';
      init();
    };
  }

  function init() {
    fetchData()
      .then(function (results) {
        i18n = results[0];
        stations = results[1];

        applyTelegramTheme();
        document.body.classList.toggle("festive", i18n.festive === true);
        if (i18n.festive) {
          startSnow();
          document.getElementById("festive-art").innerHTML = festiveArtSvg();
        }

        if (!map) {
          // fitBounds по реальным станциям вместо фиксированного zoom 14 —
          // при любом реальном разбросе точек все они видны уже на первом
          // экране (см. аудит: mapCenter()+zoom 14 мог обрезать часть
          // станций за кадром).
          map = L.map("map", { zoomControl: true });
          if (stations.length) {
            map.fitBounds(
              L.latLngBounds(stations.map(function (s) { return [s.lat, s.lng]; })),
              { padding: [24, 24], maxZoom: 16 }
            );
          } else {
            map.setView(mapCenter(), 14);
          }
          tagsVisible = map.getZoom() >= TAG_MIN_ZOOM;
          map.on("zoomend", updateTagVisibility);

          if (i18n.maptiler_key) {
            // MapTiler (бесплатный тариф, свой API-ключ) — светлый минимали-
            // стичный стиль на данных OSM, то есть с теми же подробными
            // названиями улиц/махаллей, что и в обычном OSM, но без визуального
            // шума дефолтной плитки.
            L.tileLayer(
              "https://api.maptiler.com/maps/basic-v2/{z}/{x}/{y}.png?key=" + i18n.maptiler_key,
              { maxZoom: 20, attribution: "&copy; MapTiler &copy; OpenStreetMap contributors" }
            ).addTo(map);
          } else {
            // Временный фоллбек, пока MAPTILER_KEY не задан (см. bot/config.py):
            // пробовали светлый Esri "Light Gray Canvas" — выглядит чище, но
            // для Ангрена у него почти нет подписанных улиц (данные HERE/Garmin
            // слабо покрывают такие города). Обычная OSM-плитка менее
            // "дорогая" на вид, зато показывает все названия как раньше —
            // данные важнее стиля, пока нет ключа.
            L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
              maxZoom: 19,
              attribution: "&copy; OpenStreetMap contributors",
            }).addTo(map);
          }

          addLocateControl();
          startAutoRefresh();
        }

        renderAll();
        document.getElementById("loading").style.display = "none";
      })
      .catch(function (err) {
        showLoadError(err);
      });
  }

  // Лёгкий декоративный снег для новогоднего слоя (festive-режим) — просто
  // падающие точки на прозрачном canvas поверх карты, без влияния на логику.
  // Уважаем prefers-reduced-motion: для таких пользователей анимация —
  // не эстетика, а источник дискомфорта, а сама по себе карта работает и
  // без снега.
  function startSnow() {
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    var canvas = document.getElementById("snow");
    var ctx = canvas.getContext("2d");

    function resize() {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    }
    resize();
    window.addEventListener("resize", resize);

    // Две "глубины" хлопьев (побольше/помедленнее + помельче/побыстрее) и
    // лёгкий горизонтальный снос синусоидой — делает снег на весь экран
    // объёмным, а не однообразной вертикальной "строчкой" точек.
    var flakes = [];
    for (var i = 0; i < 60; i++) {
      var big = Math.random() < 0.3;
      flakes.push({
        x: Math.random() * canvas.width,
        y: Math.random() * canvas.height,
        r: big ? 2.2 + Math.random() * 1.8 : 0.8 + Math.random() * 1.4,
        s: big ? 0.3 + Math.random() * 0.4 : 0.6 + Math.random() * 0.9,
        a: big ? 0.35 + Math.random() * 0.25 : 0.6 + Math.random() * 0.35,
        sway: 0.4 + Math.random() * 0.8,
        phase: Math.random() * Math.PI * 2,
      });
    }

    (function loop(t) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      flakes.forEach(function (f) {
        f.y += f.s;
        if (f.y > canvas.height) {
          f.y = -4;
          f.x = Math.random() * canvas.width;
        }
        var x = f.x + Math.sin(t / 1000 + f.phase) * f.sway * 6;
        ctx.fillStyle = "rgba(255, 255, 255, " + f.a + ")";
        ctx.beginPath();
        ctx.arc(x, f.y, f.r, 0, Math.PI * 2);
        ctx.fill();
      });
      requestAnimationFrame(loop);
    })(0);
  }

  document.getElementById("lang-toggle").onclick = function () {
    lang = lang === "uz" ? "ru" : "uz";
    localStorage.setItem(STORAGE_KEY, lang);
    if (i18n) renderAll();
  };

  // Пилюля погоды разворачивает/сворачивает поповер поверх карты (см.
  // .weather-popup в style.css) — не меняет разметку/высоту topbar. Клик
  // вне поповера и вне самой пилюли его закрывает.
  document.getElementById("weather-pill").onclick = function (e) {
    e.stopPropagation();
    document.getElementById("weather-popup").classList.toggle("open");
  };
  document.addEventListener("click", function (e) {
    var popup = document.getElementById("weather-popup");
    if (!popup.classList.contains("open")) return;
    if (!popup.contains(e.target)) popup.classList.remove("open");
  });

  // Заголовок/счётчик/новостная карусель могут перенести слова/карточки на
  // другую строку при смене ширины окна (поворот телефона и т.п.) — высота
  // topbar/карусели меняется, карту и поповер погоды нужно подвинуть/
  // пересчитать заново.
  window.addEventListener("resize", function () {
    if (i18n) {
      syncMapOffset();
      positionWeatherPopup();
    }
  });

  // Совет меняется по времени суток (см. TIP_SLOT_HOURS в renderTip) даже
  // без перезагрузки страницы — проверяем раз в 5 минут, этого достаточно,
  // чтобы смена произошла в пределах ближайшей минуты-другой после границы
  // отрезка, если водитель держит приложение открытым долго.
  setInterval(function () {
    if (i18n) {
      renderTip();
      syncMapOffset();
    }
  }, 5 * 60 * 1000);

  init();
})();
