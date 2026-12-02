(function () {
  "use strict";
  var D = DATA;
  var $ = function (id) { return document.getElementById(id); };
  var toDate = function (s) { var p = s.split(/[-T:]/); return new Date(+p[0], p[1] - 1, +p[2], +p[3], +p[4]); };
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var t12 = function (d) { var h = d.getHours(), m = d.getMinutes();
    return ((h + 11) % 12 + 1) + ":" + (m < 10 ? "0" : "") + m + " " + (h < 12 ? "AM" : "PM"); };
  var dur = function (min) { var neg = min < 0; min = Math.abs(Math.round(min));
    var d = Math.floor(min / 1440), h = Math.floor(min % 1440 / 60), m = min % 60;
    var s = d ? d + "d " + h + "h" : h ? h + "h " + (m < 10 ? "0" : "") + m + "m" : m + "m";
    return neg ? s + " late" : s; };

  var boardStart = toDate(D.now), loaded = Date.now();
  var now = function () { return new Date(boardStart.getTime() + (Date.now() - loaded)); };
  var dayStart = toDate(D.day_start), dayEnd = toDate(D.day_end);
  var span = dayEnd - dayStart;
  var pos = function (d) { return Math.max(0, Math.min(100, (toDate(d) - dayStart) / span * 100)); };

  $("company").textContent = D.company;
  $("day").textContent = boardStart.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" });

  // KPIs
  var T = D.tickets;
  var count = function (st) { return T.filter(function (t) { return t.status === st; }).length; };
  var util = D.utilization, b = 0, a = 0;
  util.forEach(function (u) { b += u.billable_min; a += u.available_min; });
  var kpis = [
    [T.length, "New requests today"], [count("Scheduled"), "Scheduled inside SLA"],
    [count("Escalated"), "Escalated", count("Escalated") > 0], [count("Queued"), "Queued for tomorrow"],
    [Math.round(b / a * 100) + "%", "Team utilization today"]
  ];
  $("kpis").innerHTML = kpis.map(function (k) {
    return '<div class="kpi' + (k[2] ? " alert" : "") + '"><b>' + k[0] + "</b><span>" + k[1] + "</span></div>"; }).join("");

  // Queue
  function queue() {
    var n = now();
    var rows = ['<div class="qrow head"><span>Ticket</span><span>Pri.</span><span>Client</span><span>Request</span>' +
      '<span>Assigned</span><span>SLA start by</span><span>Status</span></div>'];
    T.forEach(function (t) {
      var left = (toDate(t.start_by) - n) / 60000, cls, note;
      if (t.status === "Scheduled") {
        var margin = (toDate(t.start_by) - toDate(t.start)) / 60000;
        var started = toDate(t.start) <= n;
        cls = "green";
        note = started ? "started " + t12(toDate(t.start)) : "starts " + t12(toDate(t.start)) + ", " + dur(margin) + " spare";
      } else {
        cls = left < 30 ? "red" : left < 120 ? "amber" : "green";
        note = "by " + t12(toDate(t.start_by));
      }
      var assigned = t.tech ? esc(t.tech) + "<small>" + (t.mode === "field" ? "On site, " + esc(t.zone) : "Remote") + "</small>"
        : '<span class="empty">Nobody yet</span><small>' + (t.mode === "field" ? "On site, " + esc(t.zone) : "Remote") + "</small>";
      rows.push('<div class="qrow" data-id="' + t.id + '" tabindex="0" role="button" aria-label="Open ' + t.id + '">' +
        '<span class="qid">' + t.id + "</span>" +
        '<span><span class="pill ' + t.priority + '">' + t.priority + "</span></span>" +
        '<span class="qclient">' + esc(t.client) + "<small>" + esc(t.tier) + " plan, via " + esc(t.channel) + "</small></span>" +
        '<span class="qsubj">' + esc(t.subject) + "<small>" + esc(t.category) + ", about " + dur(t.minutes) + "</small></span>" +
        '<span class="qtech">' + assigned + "</span>" +
        '<span class="count ' + cls + '">' + dur(left) + "<small>" + note + "</small></span>" +
        '<span class="status ' + t.status + '">' + t.status + "</span></div>");
    });
    $("queue").innerHTML = rows.join("");
  }

  // Timeline
  function timeline() {
    var html = ['<div class="hours"><span></span><div class="ticks">'];
    for (var m = 0; m <= span / 60000; m += 60) {
      var d = new Date(dayStart.getTime() + m * 60000);
      var edge = m === 0 ? "translateX(0)" : m * 60000 >= span - 1 ? "translateX(-100%)" : "translateX(-50%)";
      html.push('<span style="left:' + (m * 60000 / span * 100) + "%;transform:" + edge + '">' + t12(d) + "</span>");
    }
    html.push("</div></div>");
    D.techs.forEach(function (x) {
      var where = x.mode === "field" ? "Field, " + x.zones.join(" and ") : "Remote";
      html.push('<div class="lane"><div class="who"><b>' + esc(x.name) + "</b><small>" + esc(where) + "</small></div>" +
        '<div class="track" style="background-size:' + (100 / 9) + '% 100%">');
      if (x.shift[1] < D.day_end) html.push('<div class="off" style="left:' + pos(x.shift[1]) + '%;right:0"></div>');
      x.blocks.forEach(function (bk) {
        var l = pos(bk.start), w = pos(bk.end) - l;
        var title = bk.kind === "ticket" ? bk.ticket + " " + bk.title : bk.title;
        var label = bk.kind === "ticket" ? "<b>" + bk.ticket + "</b><span>" + esc(bk.title) + "</span>"
          : bk.kind === "travel" ? "" : "<span>" + esc(bk.title) + "</span>";
        html.push('<div class="blk ' + bk.kind + " " + (bk.priority || "") + '"' + (bk.ticket ? ' data-id="' + bk.ticket + '"' : "") +
          ' style="left:' + l + "%;width:" + w + '%" title="' + esc(title + ", " + t12(toDate(bk.start)) + " to " + t12(toDate(bk.end))) + '">' + label + "</div>");
      });
      html.push("</div></div>");
    });
    html.push('<div class="nowline" id="nowline"></div>');
    $("timeline").innerHTML = html.join("");
  }
  function moveNow() {
    var n = now(), line = $("nowline");
    var pct = (n - dayStart) / span * 100;
    if (pct < 0 || pct > 100) { line.style.display = "none"; return; }
    line.style.left = "calc(170px + (100% - 170px) * " + pct / 100 + ")";
  }

  // Escalations and queued
  var escs = T.filter(function (t) { return t.status === "Escalated"; });
  var queued = T.filter(function (t) { return t.status === "Queued"; });
  $("escalations").innerHTML = (escs.length ? escs.map(function (t) {
    return '<div class="esc"><div class="meta"><span class="pill ' + t.priority + '">' + t.priority + "</span>" +
      "<span>" + t.id + ", " + esc(t.client) + ", " + esc(t.tier) + " plan</span></div>" +
      "<h3>" + esc(t.subject) + "</h3><p><b>Why:</b> " + esc(t.escalation) + "</p>" +
      "<p><b>Options for the service manager:</b></p><ul>" + t.options.map(function (o) { return "<li>" + esc(o) + "</li>"; }).join("") +
      "</ul></div>"; }).join("") : '<p class="empty">Nothing to escalate.</p>') +
    queued.map(function (t) { return '<div class="queued"><b>' + t.id + " " + esc(t.subject) + "</b><br>" + esc(t.note) + "</div>"; }).join("");

  // Utilization
  $("util").innerHTML = util.map(function (u) {
    var p = Math.round(u.utilization * 100);
    return '<div class="urow"><div>' + esc(u.tech) + "<small>" + (u.billable_min / 60).toFixed(1) + " of " +
      (u.available_min / 60).toFixed(1) + " h" + (u.travel_min ? ", " + u.travel_min + " min travel" : "") + "</small></div>" +
      '<div class="ubar"><i class="' + (p < 50 ? "low" : "") + '" style="width:' + p + '%"></i><span class="target" style="left:75%"></span></div>' +
      '<div class="upct">' + p + "%</div></div>"; }).join("") +
    '<p class="unote">Lowest today: ' + esc(util.slice().sort(function (x, y) { return x.utilization - y.utilization; })[0].tech) +
    ". The first place to look for room when something has to move.</p>";

  // Status and age
  function bars(el, pairs, cls) {
    var max = Math.max.apply(null, pairs.map(function (p) { return p[1]; })) || 1;
    $(el).innerHTML = pairs.map(function (p) {
      return '<div class="brow"><span>' + esc(p[0]) + '</span><div class="bbar"><i class="' + (cls(p[0]) || "") +
        '" style="width:' + (p[1] / max * 100) + '%"></i></div><b>' + p[1] + "</b></div>"; }).join("");
  }
  var order = ["Escalated", "Queued", "Scheduled", "In progress", "Waiting on client", "Waiting on parts", "Resolved today"];
  bars("status", order.filter(function (k) { return D.status[k]; }).map(function (k) { return [k, D.status[k]]; }),
    function (k) { return k === "Escalated" ? "alert" : k.indexOf("Waiting") === 0 ? "muted" : k === "Queued" ? "warn" : ""; });
  bars("ages", D.ages.map(function (a) { return [a.bucket, a.count]; }),
    function (k) { return k === "Over 7 days" ? "alert" : k === "3 to 7 days" ? "warn" : ""; });

  // Licenses
  var waste = 0;
  $("licenses").innerHTML = "<thead><tr><th>Client</th><th>Product</th><th>Bought</th><th>Active</th><th>Disabled</th><th>Finding</th><th>Monthly savings</th></tr></thead><tbody>" +
    D.licenses.map(function (r) { waste += r.monthly_waste;
      return "<tr><td>" + esc(D.clients[r.client]) + "</td><td>" + esc(r.product) + '</td><td class="n">' + r.purchased +
        '</td><td class="n">' + r.active + '</td><td class="n">' + r.disabled + '</td><td class="' + (r.status === "OK" ? "okk" : "chk") + '">' +
        esc(r.finding) + '</td><td class="n">' + (r.monthly_waste ? "$" + r.monthly_waste.toFixed(2) : "") + "</td></tr>"; }).join("") +
    '</tbody><tfoot><tr><td colspan="6">Seats that could be freed or cancelled this month</td><td class="n">$' + waste.toFixed(2) + "</td></tr></tfoot>";

  // Notices
  var all = [];
  var receivedCount = 0;
  T.forEach(function (t) { t.notices.forEach(function (n) { if (n.kind === "Received") { receivedCount++; return; } all.push({ kind: n.kind, to: t.client + ", " + t.contact, id: t.id, lang: n.lang, en: n.en, es: n.es }); }); });
  D.notices.forEach(function (n) { all.push({ kind: n.kind, to: n.client, id: n.ticket, lang: n.lang, en: n.en, es: n.es }); });
  var rank = { Delay: 0, Scheduled: 1, Maintenance: 2, Resolved: 3, Received: 4 };
  all.sort(function (x, y) { return rank[x.kind] - rank[y.kind]; });
  $("notices").innerHTML = all.map(function (n, i) {
    return '<div class="notice"><div class="nhead"><span class="kind ' + n.kind + '">' + n.kind + "</span>" +
      '<span class="lang" role="group" aria-label="Language"><button data-n="' + i + '" data-l="en" aria-pressed="' + (n.lang === "en") + '">EN</button>' +
      '<button data-n="' + i + '" data-l="es" aria-pressed="' + (n.lang === "es") + '">ES</button></span></div>' +
      '<span class="to">To ' + esc(n.to) + (n.id ? ", " + n.id : "") + '</span><p id="nt' + i + '">' + esc(n[n.lang]) + "</p></div>"; }).join("");
  $("notices").insertAdjacentHTML("afterend", '<p class="unote">Plus ' + receivedCount + ' "we got your request" replies, one per ticket (<code>python -m dispatch notices</code>).</p>');
  $("notices").addEventListener("click", function (e) {
    var bt = e.target.closest("button[data-n]"); if (!bt) return;
    var i = bt.getAttribute("data-n"), l = bt.getAttribute("data-l");
    $("nt" + i).textContent = all[i][l];
    bt.parentNode.querySelectorAll("button").forEach(function (o) { o.setAttribute("aria-pressed", String(o === bt)); });
  });

  // Ticket drawer
  function open(id) {
    var t = T.filter(function (x) { return x.id === id; })[0]; if (!t) return;
    var dr = $("drawer");
    dr.innerHTML = '<div class="panel" role="dialog" aria-modal="true" aria-label="' + t.id + '"><button class="close">Close</button>' +
      '<span class="pill ' + t.priority + '">' + t.priority + "</span><h3>" + t.id + " " + esc(t.subject) + "</h3><dl>" +
      "<dt>Client</dt><dd>" + esc(t.client) + " (" + esc(t.tier) + ")</dd><dt>Contact</dt><dd>" + esc(t.contact) + "</dd>" +
      "<dt>Came in</dt><dd>" + esc(t.channel) + ", " + t12(toDate(t.received)) + "</dd>" +
      "<dt>Impact</dt><dd>" + t.impact + "</dd><dt>Urgency</dt><dd>" + t.urgency + "</dd>" +
      "<dt>Work</dt><dd>" + esc(t.category) + ", " + (t.mode === "field" ? "on site in " + esc(t.zone) : "remote") + ", " + dur(t.minutes) + "</dd>" +
      "<dt>SLA start by</dt><dd>" + toDate(t.start_by).toLocaleDateString("en-US", { weekday: "short" }) + " " + t12(toDate(t.start_by)) + "</dd>" +
      "<dt>Status</dt><dd>" + t.status + (t.tech ? ", " + esc(t.tech) + " at " + t12(toDate(t.start)) : "") + "</dd></dl>" +
      "<p><b>Why this priority</b></p><ul>" + t.why.map(function (w) { return "<li>" + esc(w) + "</li>"; }).join("") + "</ul>" +
      (t.escalation ? "<p><b>Escalated:</b> " + esc(t.escalation) + "</p>" : "") + "</div>";
    dr.hidden = false;
    dr.querySelector(".close").focus();
  }
  $("drawer").addEventListener("click", function (e) {
    if (e.target.id === "drawer" || e.target.classList.contains("close")) $("drawer").hidden = true; });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") $("drawer").hidden = true;
    if (e.key === "Enter" && e.target.dataset && e.target.dataset.id) open(e.target.dataset.id);
  });
  document.addEventListener("click", function (e) {
    var el = e.target.closest("[data-id]"); if (el && !el.closest(".drawer")) open(el.getAttribute("data-id")); });

  function tick() { $("clock").textContent = t12(now()); moveNow(); }
  timeline(); queue(); tick();
  setInterval(tick, 1000);
  setInterval(queue, 15000);
})();
