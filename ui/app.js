(function () {
  "use strict";
  const D = JSON.parse(document.getElementById("dashboard-data").textContent);
  // Expand the compact chart payload: one shared date index, drawdowns derived from equity.
  D.curves = (() => {
    const packed = D.curves;
    const expanded = packed.equity.map((equity) => {
      let peak = 1;
      const drawdown = equity.map((value) => {
        peak = Math.max(peak, value);
        return value / peak - 1;
      });
      return { dates: packed.dates, equity, drawdown };
    });
    return Object.fromEntries(Object.entries(packed.series).map(([conv, series]) =>
      [conv, Object.fromEntries(Object.entries(series).map(([key, ref]) => [key, expanded[ref]]))]));
  })();
  const $ = (id) => document.getElementById(id);


  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isNum = (v) => typeof v === "number" && isFinite(v);
  const pct = (v, d = 2) => (isNum(v) ? (v * 100).toFixed(d) + "%" : "–");
  const num = (v, d = 2) => (isNum(v) ? v.toFixed(d) : "–");
  const int = (v) => (isNum(v) ? String(Math.round(v)) : "–");
  const md = (s) => esc(String(s ?? "").replace(/\*\*(.+?)\*\*/g, "$1"));

  const strategies = D.strategies || [];
  const bench = D.benchmark;
  const allSeries = strategies.concat([bench]);

  // ------------------------------------------------------------ segmented controls
  function segment(id, options, initial, onChange) {
    const el = $(id);
    let value = initial;
    el.innerHTML = "";
    options.forEach((o) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = o.label;
      b.dataset.value = o.value;
      b.setAttribute("aria-pressed", String(o.value === value));
      b.addEventListener("click", () => {
        value = o.value;
        [...el.children].forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.value === value)));
        onChange(value);
        announce(el.getAttribute("aria-label") + ": " + o.label + ".");
      });
      el.appendChild(b);
    });
    return () => value;
  }
  function announce(message) {
    $("live-status").textContent = message;
  }
  const convOpts = [{ value: "fixed", label: "Fixed weights" }, { value: "drift", label: "Drifting weights" }];

  // ------------------------------------------------------------ hero
  function renderHero() {
    const m = D.meta || {};
    $("oos-range").textContent = m.oos_start && m.oos_end ? `${m.oos_start} → ${m.oos_end}` : "";
    const host = $("hero-stats");
    const spySharpe = bench.metrics?.OOS?.sharpe;
    host.innerHTML = allSeries.map((s) => {
      const o = (s.metrics.OOS || (s.metrics.fixed && s.metrics.fixed.OOS)) || {};
      const status = s.key === "spy" ? '<span class="pill pill-neutral">Benchmark</span>'
        : s.passed === true ? '<span class="pill pill-good">Passed OOS criteria</span>'
        : s.passed === false ? '<span class="pill pill-bad">Did not pass</span>' : "";
      return `<div class="stat">
        <span class="s-name"><span class="dot" style="background:${esc(s.color)}"></span>${esc(s.name)}</span>${status}
        <div class="s-metrics"><span>CAGR <b>${pct(o.cagr)}</b></span><span>Sharpe <b>${num(o.sharpe)}</b></span><span>Max DD <b>${pct(o.max_drawdown)}</b></span></div>
      </div>`;
    }).join("");
    const best = strategies.map((s) => s.metrics.fixed?.OOS?.sharpe).filter(isNum);
    let note = `${strategies.length} reproduced ${strategies.length === 1 ? "strategy" : "strategies"} · ${m.n_failed || 0} failed or rejected strategy records kept on file.`;
    if (best.length && isNum(spySharpe) && Math.max(...best) < spySharpe) {
      note += ` None beats SPY on out-of-sample Sharpe (${num(spySharpe)}).`;
    }
    $("hero-note").textContent = note;
  }

  // ------------------------------------------------------------ leaderboard
  const COLS = [
    { key: "name", label: "Strategy", type: "text" },
    { key: "cagr", label: "CAGR", fmt: (v) => pct(v), type: "num" },
    { key: "ann_vol", label: "Vol", fmt: (v) => pct(v, 1), type: "num" },
    { key: "sharpe", label: "Sharpe", fmt: (v) => num(v), type: "num" },
    { key: "sortino", label: "Sortino", fmt: (v) => num(v), type: "num" },
    { key: "max_drawdown", label: "Max DD", fmt: (v) => pct(v), type: "num" },
    { key: "psr", label: "PSR", fmt: (v) => pct(v, 1), type: "num" },
    { key: "dsr", label: "DSR", fmt: (v) => pct(v, 1), type: "num", title: "Deflated Sharpe, n_trials = 9, sampling-variance convention" },
    { key: "dsr_trial_variance", label: "DSR*", fmt: (v) => pct(v, 1), type: "num", title: "Deflated Sharpe using cross-trial variance of the tested variants" },
    { key: "trades", label: "Trades", fmt: int, type: "num" },
    { key: "win_rate", label: "Win rate", fmt: (v) => pct(v, 1), type: "num" },
    { key: "profit_factor", label: "Profit factor", fmt: (v) => num(v), type: "num" },
    { key: "turnover_one_way_annual", label: "Turnover/yr", fmt: (v) => (isNum(v) ? v.toFixed(1) + "×" : "–"), type: "num" },
  ];
  const lb = { period: "OOS", conv: "fixed", sort: "sharpe", dir: -1 };

  function lbRows() {
    const rows = strategies.map((s) => ({ s, m: s.metrics[lb.conv]?.[lb.period] || {}, bench: false }));
    rows.push({ s: bench, m: bench.metrics?.[lb.period] || {}, bench: true });
    const col = COLS.find((c) => c.key === lb.sort) || COLS[3];
    rows.sort((a, b) => {
      if (col.type === "text") return lb.dir * a.s.name.localeCompare(b.s.name);
      const av = a.m[col.key], bv = b.m[col.key];
      if (!isNum(av) && !isNum(bv)) return 0;
      if (!isNum(av)) return 1;
      if (!isNum(bv)) return -1;
      return lb.dir * (av - bv);
    });
    return rows;
  }

  function renderLeaderboard() {
    const table = $("lb-table");
    table.querySelector("thead").innerHTML = "<tr>" + COLS.map((c) => {
      const active = lb.sort === c.key;
      const aria = active ? (lb.dir === 1 ? "ascending" : "descending") : "none";
      const arrow = active ? (lb.dir === 1 ? "▲" : "▼") : "↕";
      return `<th scope="col" class="${c.type === "num" ? "num" : ""}" aria-sort="${aria}"${c.title ? ` title="${esc(c.title)}"` : ""}>` +
        `<button type="button" data-key="${c.key}">${esc(c.label)}<span class="arrow" aria-hidden="true">${arrow}</span></button></th>`;
    }).join("") + "</tr>";
    table.querySelector("tbody").innerHTML = lbRows().map(({ s, m, bench: isB }) => "<tr" + (isB ? ' class="bench"' : "") + ">" +
      COLS.map((c) => {
        if (c.key === "name") {
          const tag = isB ? ' <span class="pill pill-neutral">Benchmark</span>' : "";
          return `<th scope="row" class="row-head"><span class="name-cell"><span class="dot" style="background:${esc(s.color)}"></span>${esc(s.name)}${tag}</span></th>`;
        }
        let v = m[c.key];
        if (isB && (c.key === "dsr" || c.key === "dsr_trial_variance")) v = undefined;
        const cls = ["num"];
        if ((c.key === "max_drawdown" || c.key === "cagr") && isNum(v)) cls.push(v < 0 ? "neg" : "");
        return `<td class="${cls.join(" ")}">${c.fmt(v)}</td>`;
      }).join("") + "</tr>").join("");
    table.querySelectorAll("thead button").forEach((b) => b.addEventListener("click", () => {
      const k = b.dataset.key;
      if (lb.sort === k) lb.dir = -lb.dir; else { lb.sort = k; lb.dir = k === "name" ? 1 : -1; }
      renderLeaderboard();
      table.querySelector(`thead button[data-key="${k}"]`)?.focus({ preventScroll: true });
      const label = COLS.find((c) => c.key === k).label;
      announce("Leaderboard sorted by " + label + ", " + (lb.dir === 1 ? "ascending" : "descending") + ".");
    }));
    const p = (D.periods || []).find((x) => x.key === lb.period);
    const any = strategies[0]?.metrics[lb.conv]?.[lb.period];
    $("lb-foot").textContent = `${p ? p.label : lb.period}${any?.start ? ` (${any.start} to ${any.end})` : ""} · ` +
      `${lb.conv === "fixed" ? "fixed" : "drifting"} weight convention · data: ${D.meta.data_source}. ` +
      "DSR = deflated Sharpe (n_trials = 9, sampling-variance convention); DSR* uses the cross-trial variance of the tested variants. Not defined for the benchmark.";
  }

  // ------------------------------------------------------------ charts
  const hidden = { eq: new Set(), dd: new Set() };
  const view = {
    eq: { range: "full", scale: "log", conv: "fixed" },
    dd: { range: "full", conv: "fixed" },
  };

  function seriesFor(conv) {
    const c = D.curves?.[conv] || {};
    return allSeries.filter((s) => c[s.key]).map((s) => ({ key: s.key, name: s.short || s.name, color: s.color, bench: s.key === "spy", ...c[s.key] }));
  }

  function niceTicks(min, max, count) {
    const span = max - min || 1;
    const raw = span / count;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const norm = raw / mag;
    const step = (norm < 1.5 ? 1 : norm < 3 ? 2 : norm < 7 ? 5 : 10) * mag;
    const ticks = [];
    for (let t = Math.ceil(min / step) * step; t <= max + 1e-9; t += step) ticks.push(t);
    return ticks;
  }

  function drawChart(kind) {
    const host = $(kind === "eq" ? "eq-chart" : "dd-chart");
    const v = view[kind];
    let series = seriesFor(v.conv).filter((s) => !hidden[kind].has(s.key));
    const width = host.clientWidth || 900;
    const height = width < 560 ? 300 : 440;
    if (!series.length) {
      host.innerHTML = '<div class="empty">' + (D.meta.series_found
        ? "No series selected. Use the buttons above to show a series."
        : "Chart data unavailable: daily return series were not found when this page was built.") + "</div>";
      host.removeAttribute("tabindex");
      host.onkeydown = host.onblur = null;
      $("tooltip").hidden = true;
      $(kind + "-summary").textContent = "";
      $(kind + "-chart-status").textContent = "";
      if (kind === "eq") $("eq-table").innerHTML = "";
      return;
    }
    const base = seriesFor(v.conv)[0];
    const dates = base.dates;
    let i0 = 0;
    if (v.range === "oos" && D.meta.oos_start) {
      const idx = dates.findIndex((d) => d >= D.meta.oos_start);
      if (idx > 0) i0 = idx;
    }
    const n = dates.length;
    const field = kind === "eq" ? "equity" : "drawdown";
    const rebase = (s) => {
      const arr = s[field];
      if (kind === "eq" && i0 > 0) { const b = arr[i0 - 1] || 1; return arr.map((x) => x / b); }
      if (kind === "dd" && i0 > 0) {
        // recompute drawdown from the range start so the OOS view starts at its own peak
        const eq = s.equity; const b0 = eq[i0 - 1] || 1; let peak = 1; const out = [];
        for (let i = 0; i < eq.length; i++) { const e = eq[i] / b0; if (i >= i0) peak = Math.max(peak, e); out.push(i < i0 ? null : e / peak - 1); }
        return out;
      }
      return arr;
    };
    series = series.map((s) => ({ ...s, vals: rebase(s) }));

    renderChartSummary(kind, series, dates, i0);

    const pad = { l: width < 560 ? 46 : 60, r: 16, t: 14, b: 34 };
    const W = width - pad.l - pad.r, H = height - pad.t - pad.b;
    let ymin = Infinity, ymax = -Infinity;
    series.forEach((s) => { for (let i = i0; i < n; i++) { const y = s.vals[i]; if (y == null) continue; ymin = Math.min(ymin, y); ymax = Math.max(ymax, y); } });
    const logScale = kind === "eq" && v.scale === "log" && ymin > 0;
    let ticks, yOf;
    if (logScale) {
      const lo = Math.log(ymin), hi = Math.log(ymax);
      const cands = [0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 8, 12, 16];
      ticks = cands.filter((t) => t >= ymin * 0.98 && t <= ymax * 1.02);
      const padL = (hi - lo) * 0.04 || 0.1;
      yOf = (y) => pad.t + H - ((Math.log(y) - (lo - padL)) / ((hi + padL) - (lo - padL))) * H;
    } else {
      if (kind === "dd") { ymax = 0; ymin = ymin * 1.05; } else { const p = (ymax - ymin) * 0.05; ymin -= p; ymax += p; }
      ticks = niceTicks(ymin, ymax, 6);
      yOf = (y) => pad.t + H - ((y - ymin) / (ymax - ymin)) * H;
    }
    const xOf = (i) => pad.l + ((i - i0) / Math.max(1, n - 1 - i0)) * W;

    const parts = [];
    parts.push(`<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" aria-hidden="true">`);
    // out-of-sample band
    if (D.meta.oos_start) {
      const oi = Math.max(i0, dates.findIndex((d) => d >= D.meta.oos_start));
      if (oi >= 0 && oi < n) {
        const x = xOf(oi);
        parts.push(`<rect x="${x}" y="${pad.t}" width="${Math.max(0, pad.l + W - x)}" height="${H}" fill="#a78bfa" opacity="0.06"/>`);
        parts.push(`<line x1="${x}" x2="${x}" y1="${pad.t}" y2="${pad.t + H}" stroke="#a78bfa" stroke-opacity=".45" stroke-dasharray="4 4"/>`);
        parts.push(`<text x="${x + 8}" y="${pad.t + 16}" fill="#a78bfa" font-size="12" opacity=".9">Out-of-sample →</text>`);
        if (i0 === 0 && x - pad.l > 90) parts.push(`<text x="${x - 8}" y="${pad.t + 16}" fill="#7d8da6" font-size="12" text-anchor="end">In-sample</text>`);
      }
    }
    ticks.forEach((t) => {
      const y = yOf(t);
      parts.push(`<line x1="${pad.l}" x2="${pad.l + W}" y1="${y}" y2="${y}" stroke="#1f2c44"/>`);
      const lbl = kind === "dd" ? (t * 100).toFixed(0) + "%" : (t >= 10 ? t.toFixed(0) : t.toFixed(t < 1 ? 2 : 1)) + "×";
      parts.push(`<text x="${pad.l - 8}" y="${y + 4}" fill="#9fb0c8" font-size="12" text-anchor="end">${lbl}</text>`);
    });
    // x ticks: years
    let lastYear = null;
    const yearStep = width < 560 ? 3 : (v.range === "oos" ? 1 : 2);
    for (let i = i0; i < n; i++) {
      const yr = dates[i].slice(0, 4);
      if (yr !== lastYear) {
        lastYear = yr;
        if ((+yr) % yearStep === 0 || (width >= 560 && v.range === "oos")) {
          const x = xOf(i);
          parts.push(`<text x="${x}" y="${height - 10}" fill="#9fb0c8" font-size="12" text-anchor="middle">${yr}</text>`);
        }
      }
    }
    series.forEach((s) => {
      let d = "";
      for (let i = i0; i < n; i++) {
        const y = s.vals[i]; if (y == null) continue;
        d += (d ? "L" : "M") + xOf(i).toFixed(1) + " " + yOf(y).toFixed(1);
      }
      if (kind === "dd" && !s.bench) {
        parts.push(`<path d="${d}L${xOf(n - 1).toFixed(1)} ${yOf(0).toFixed(1)}L${xOf(i0).toFixed(1)} ${yOf(0).toFixed(1)}Z" fill="${s.color}" opacity="0.07"/>`);
      }
      parts.push(`<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.bench ? 2 : 2.2}" ${s.bench ? 'stroke-dasharray="6 4"' : ""} stroke-linejoin="round"/>`);
    });
    parts.push(`<line class="hover-line" x1="0" x2="0" y1="${pad.t}" y2="${pad.t + H}" stroke="#e6edf7" stroke-opacity=".35" style="display:none"/>`);
    parts.push(`<rect class="hover-area" x="${pad.l}" y="${pad.t}" width="${W}" height="${H}" fill="transparent"/>`);
    parts.push("</svg>");
    host.innerHTML = parts.join("");

    const svg = host.querySelector("svg");
    const area = svg.querySelector(".hover-area");
    const hline = svg.querySelector(".hover-line");
    const tip = $("tooltip");
    const showPoint = (i, clientX, clientY) => {
      const x = xOf(i);
      hline.setAttribute("x1", x); hline.setAttribute("x2", x); hline.style.display = "";
      tip.innerHTML = '<div class="t-date">' + esc(dates[i]) + "</div>" + series.map((s) =>
        '<div class="t-row"><span><span class="dot" style="background:' + esc(s.color) + ';margin-right:6px"></span>' +
        esc(s.name) + "</span><b>" + chartValue(kind, s.vals[i]) + "</b></div>").join("");
      tip.hidden = false;
      tip.style.left = Math.max(8, Math.min(window.innerWidth - tip.offsetWidth - 8, clientX + 14)) + "px";
      tip.style.top = Math.max(8, clientY - tip.offsetHeight - 12) + "px";
    };
    const hide = () => { hline.style.display = "none"; tip.hidden = true; };
    area.addEventListener("mousemove", (ev) => {
      const r = svg.getBoundingClientRect();
      const px = ((ev.clientX - r.left) / r.width) * width;
      const i = Math.round(i0 + ((px - pad.l) / W) * (n - 1 - i0));
      showPoint(Math.max(i0, Math.min(n - 1, i)), ev.clientX, ev.clientY);
    });
    area.addEventListener("mouseleave", hide);

    host.tabIndex = 0;
    let current = n - 1;
    host.onkeydown = (ev) => {
      if (ev.key === "Escape") { hide(); return; }
      const step = ev.shiftKey ? 21 : 1;
      const moves = {
        ArrowLeft: current - step, ArrowRight: current + step,
        Home: i0, End: n - 1, PageUp: current + 21, PageDown: current - 21,
      };
      if (!(ev.key in moves)) return;
      ev.preventDefault();
      current = Math.max(i0, Math.min(n - 1, moves[ev.key]));
      const r = svg.getBoundingClientRect();
      showPoint(current, r.left + xOf(current) / width * r.width, r.top + 160);
      $(kind + "-chart-status").textContent = dates[current] + ": " + series.map((s) =>
        s.name + " " + chartValue(kind, s.vals[current])).join(", ");
    };
    host.onblur = hide;
  }

  function chartValue(kind, value) {
    if (!isNum(value)) return "–";
    return kind === "dd" ? (value * 100).toFixed(2) + "%" : value.toFixed(2) + "×";
  }

  function renderChartSummary(kind, series, dates, start) {
    const end = dates.length - 1;
    const items = series.map((s) => {
      if (kind === "eq") return esc(s.name) + " ends at <b>" + chartValue(kind, s.vals[end]) + "</b>";
      const trough = Math.min(...s.vals.slice(start));
      return esc(s.name) + " maximum drawdown <b>" + chartValue(kind, trough) + "</b> (" +
        esc(dates[s.vals.indexOf(trough, start)]) + ")";
    });
    $(kind + "-summary").innerHTML = esc(dates[start]) + " to " + esc(dates[end]) + ": " + items.join("; ") + ".";
    if (kind === "eq") {
      $("eq-table").innerHTML = '<div class="table-scroll" tabindex="0" role="region" aria-label="Equity values table, scrollable"><table class="tbl">' +
        '<caption class="sr-only">Equity values for the selected date range</caption><thead><tr>' +
        '<th scope="col">Series</th><th scope="col" class="num">Start</th><th scope="col" class="num">End</th><th scope="col" class="num">Growth of 1 at end</th>' +
        '</tr></thead><tbody>' + series.map((s) =>
          '<tr><th scope="row" class="row-head">' + esc(s.name) + '</th><td class="num">' + esc(dates[start]) +
          '</td><td class="num">' + esc(dates[end]) + '</td><td class="num">' + chartValue("eq", s.vals[end]) + '</td></tr>'
        ).join("") + '</tbody></table></div>';
    }
  }

  function renderLegend(kind) {
    const host = $(kind === "eq" ? "eq-legend" : "dd-legend");
    host.innerHTML = seriesFor(view[kind].conv).map((s) =>
      `<button type="button" data-key="${esc(s.key)}" aria-pressed="${!hidden[kind].has(s.key)}"><span class="dot${s.bench ? " bench" : ""}" style="background:${esc(s.color)}"></span>${esc(s.name)}</button>`).join("");
    host.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      const k = b.dataset.key;
      if (hidden[kind].has(k)) hidden[kind].delete(k); else hidden[kind].add(k);
      renderLegend(kind); drawChart(kind);
      [...host.querySelectorAll("button")].find((button) => button.dataset.key === k)?.focus({ preventScroll: true });
      announce(b.textContent.trim() + (hidden[kind].has(k) ? " hidden." : " shown."));
    }));
  }

  function renderDdStats() {
    const s = seriesFor(view.dd.conv);
    const spy = s.find((x) => x.key === "spy");
    const spyMdd = spy ? Math.min(...spy.drawdown) : null;
    $("dd-stats").innerHTML = s.map((x) => {
      const mdd = Math.min(...x.drawdown);
      const at = x.dates[x.drawdown.indexOf(mdd)];
      let rel = "";
      if (spyMdd != null && x.key !== "spy") {
        const diff = (mdd - spyMdd) * 100;
        rel = ` · ${Math.abs(diff).toFixed(1)} pp ${diff >= 0 ? "shallower" : "deeper"} than SPY`;
      }
      return `<div class="dd-stat"><div class="k"><span class="dot" style="background:${esc(x.color)}"></span>${esc(x.name)}</div><div class="v">${(mdd * 100).toFixed(2)}%</div><div class="d">trough ${esc(at)}${rel}</div></div>`;
    }).join("");
  }

  // ------------------------------------------------------------ failed strategies
  function verdictPill(v) {
    const t = v.toLowerCase();
    const cls = t === "fail" ? "pill-bad" : t === "marginal" || t === "watchlist" ? "pill-warn" : "pill-neutral";
    return `<span class="pill ${cls}">${esc(v)}</span>`;
  }
  function renderFailed() {
    const f = D.failed || { sections: [] };
    $("fl-intro").textContent = (f.intro || "").replace(/\*\*/g, "");
    $("failed-body").innerHTML = (f.sections || []).map((s) => {
      const count = s.tables.reduce((a, t) => a + t.rows.length, 0);
      const tables = s.tables.map((t) => {
        const head = "<tr>" + t.header.map((h, i) => `<th scope="col" class="${t.align[i] === "num" ? "num" : ""}">${esc(h)}</th>`).join("") + "</tr>";
        const body = t.rows.map((r) => "<tr>" + r.map((c, i) => {
          const h = (t.header[i] || "").toLowerCase();
          const cls = [];
          if (t.align[i] === "num") cls.push("num");
          if (h.startsWith("why")) cls.push("why");
          if (h === "strategy") cls.push("strat");
          const neg = /^[-−]/.test(c) && t.align[i] === "num";
          if (neg) cls.push("neg");
          const content = h === "verdict" ? verdictPill(c) : esc(c);
          return `<td class="${cls.join(" ")}">${content}</td>`;
        }).join("") + "</tr>").join("");
        return `<div class="table-scroll" tabindex="0" role="region" aria-label="${esc(s.title)} table"><table class="tbl"><thead>${head}</thead><tbody>${body}</tbody></table></div>`;
      }).join("");
      const bullets = s.notes.filter((n) => n.bullet);
      const paras = s.notes.filter((n) => !n.bullet);
      const notes = s.notes.length ? `<div class="notes">${paras.map((n) => `<p>${md(n.text)}</p>`).join("")}${bullets.length ? `<ul>${bullets.map((n) => `<li>${md(n.text)}</li>`).join("")}</ul>` : ""}</div>` : "";
      return `<article class="failed-card"><h3><span>${esc(s.title)}</span> ${count ? `<span class="count">${count} listed</span>` : ""}</h3>${tables}${notes}</article>`;
    }).join("");
  }

  // ------------------------------------------------------------ signals
  function weightList(obj, color) {
    const entries = Object.entries(obj || {}).sort((a, b) => b[1] - a[1]);
    if (!entries.length) return '<p class="muted">No weights reported.</p>';
    return '<div class="weights">' + entries.map(([t, w]) =>
      `<div class="w-row"><span class="tk">${esc(t)}</span><span class="bar" aria-hidden="true"><span style="width:${Math.max(0, Math.min(1, w)) * 100}%;background:${esc(color)}"></span></span><span class="pc">${pct(w, 0)}</span></div>`).join("") + "</div>";
  }
  function renderSignals() {
    const sigs = D.signals || [];
    const dates = [...new Set(sigs.map((s) => s.signal_date).filter(Boolean))];
    $("sg-asof").innerHTML = dates.length ? `As of close <b>${esc(dates.join(", "))}</b>` : "No signals available";
    $("signals-body").innerHTML = sigs.map((s) => {
      const held = s.held_since_last_rebalance || {};
      const target = s.weights || {};
      const changed = JSON.stringify(Object.keys(held).sort()) !== JSON.stringify(Object.keys(target).sort());
      const rank = (s.ranking || []).slice(0, 8).map(([t, v]) => `<span class="${t in target ? "held" : ""}" title="score ${isNum(v) ? v.toFixed(3) : ""}">${esc(t)} ${isNum(v) ? v.toFixed(2) : ""}</span>`).join("");
      const rebal = s.is_scheduled_rebalance_signal === true ? '<span class="pill pill-good">Rebalance signal</span>'
        : '<span class="pill pill-neutral">Between rebalances</span>';
      return `<article class="sig-card">
        <div class="sig-head"><h3><span class="dot" style="background:${esc(s.color)}"></span>${esc(s.name)}</h3>${rebal}</div>
        <div class="sig-meta">
          ${s.regime ? `<span>Regime <b>${esc(s.regime)}</b></span>` : ""}
          ${s.last_scheduled_rebalance ? `<span>Last rebalance <b>${esc(s.last_scheduled_rebalance)}</b></span>` : ""}
          ${s.next_scheduled_rebalance ? `<span>Next rebalance <b>${esc(s.next_scheduled_rebalance)}</b></span>` : ""}
        </div>
        <h4>Target weights at next scheduled rebalance</h4>
        ${weightList(target, s.color)}
        ${Object.keys(held).length ? `<p class="held-line">Held since last rebalance: <b>${Object.entries(held).map(([t, w]) => `${esc(t)} ${pct(w, 0)}`).join(", ")}</b>${changed ? " · differs from the current target" : ""}</p>` : ""}
        ${rank ? `<h4>Top of ranking (score)</h4><div class="rank">${rank}</div>` : ""}
      </article>`;
    }).join("") || '<p class="muted">No signals available.</p>';
  }

  // ------------------------------------------------------------ init
  renderHero();
  const periodOpts = (D.periods || []).map((p) => ({ value: p.key, label: p.label }));
  segment("lb-period", periodOpts, lb.period, (v) => { lb.period = v; renderLeaderboard(); });
  segment("lb-conv", convOpts, lb.conv, (v) => { lb.conv = v; renderLeaderboard(); });
  renderLeaderboard();

  const rangeOpts = [{ value: "full", label: "Full history" }, { value: "oos", label: "Out-of-sample" }];
  segment("eq-range", rangeOpts, "full", (v) => { view.eq.range = v; drawChart("eq"); });
  segment("eq-scale", [{ value: "log", label: "Log" }, { value: "linear", label: "Linear" }], "log", (v) => { view.eq.scale = v; drawChart("eq"); });
  segment("eq-conv", convOpts, "fixed", (v) => { view.eq.conv = v; renderLegend("eq"); drawChart("eq"); });
  segment("dd-range", rangeOpts, "full", (v) => { view.dd.range = v; drawChart("dd"); });
  segment("dd-conv", convOpts, "fixed", (v) => { view.dd.conv = v; renderLegend("dd"); drawChart("dd"); renderDdStats(); });
  renderLegend("eq"); renderLegend("dd"); renderDdStats();
  drawChart("eq"); drawChart("dd");
  let rt;
  window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => { drawChart("eq"); drawChart("dd"); }, 120); });

  renderFailed();
  renderSignals();

  const m = D.meta || {};
  $("foot-meta").textContent = `Built ${m.built_at} · results label: ${m.label} · signals: ${m.signal_source} · council-quant dashboard (ui/).`;
  window.__dashboardReady = true;
})();
