document.addEventListener("DOMContentLoaded", function () {
  /* ------------------------------------------------ Mobile sidebar drawer */
  const sidebar = document.querySelector(".sidebar");
  const overlay = document.querySelector(".mobile-overlay");
  const toggle = document.querySelector(".mobile-toggle");

  function closeSidebar() {
    sidebar?.classList.remove("open");
    overlay?.classList.remove("open");
  }

  if (toggle) {
    toggle.addEventListener("click", function () {
      sidebar?.classList.toggle("open");
      overlay?.classList.toggle("open");
    });
  }
  if (overlay) {
    overlay.addEventListener("click", closeSidebar);
  }

  /* ------------------------------------------------ Global search (ID preserved) */
  const globalSearch = document.getElementById("global-search");
  if (globalSearch) {
    globalSearch.addEventListener("keydown", function (event) {
      if (event.key === "Enter" && globalSearch.value.trim()) {
        window.location.href = "/patients?q=" + encodeURIComponent(globalSearch.value.trim());
      }
    });
  }

  /* ------------------------------------------------ Submit loading state */
  document.querySelectorAll("button[type='submit']").forEach(function (button) {
    button.closest("form")?.addEventListener("submit", function () {
      if (button.dataset.loading) return;
      button.dataset.loading = "true";
      button.classList.add("is-loading");
    });
  });

  /* ------------------------------------------------ Topbar popovers */
  const dropdownTriggers = document.querySelectorAll("[data-dropdown]");
  function closeAllPopovers() {
    document.querySelectorAll(".popover.open").forEach(function (p) {
      p.classList.remove("open");
    });
  }

  dropdownTriggers.forEach(function (trigger) {
    trigger.addEventListener("click", function (e) {
      e.stopPropagation();
      const targetId = trigger.getAttribute("data-dropdown");
      const popover = document.getElementById(targetId);
      if (!popover) return;
      const isOpen = popover.classList.contains("open");
      closeAllPopovers();
      if (!isOpen) popover.classList.add("open");
    });
  });

  document.addEventListener("click", closeAllPopovers);
  document.querySelectorAll(".popover").forEach(function (p) {
    p.addEventListener("click", function (e) {
      e.stopPropagation();
    });
  });

  /* Language selector (UI label toggle) */
  document.querySelectorAll("[data-lang-choice]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const code = btn.getAttribute("data-lang-choice");
      const label = btn.getAttribute("data-lang-label");
      const flagEl = document.getElementById("lang-current-flag");
      const labelEl = document.getElementById("lang-current-label");
      if (flagEl) flagEl.textContent = code;
      if (labelEl) labelEl.textContent = label;
      document.querySelectorAll("[data-lang-choice]").forEach(function (b) {
        b.classList.toggle("active", b === btn);
      });
      closeAllPopovers();
    });
  });

  /* ------------------------------------------------ Password visibility toggle */
  document.querySelectorAll("[data-toggle-password]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const input = document.getElementById(btn.getAttribute("data-toggle-password"));
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-label", show ? "Masquer le mot de passe" : "Afficher le mot de passe");
    });
  });

  /* ------------------------------------------------ Demo role fill on login */
  document.querySelectorAll("[data-demo-login]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const input = document.getElementById("login");
      if (input) {
        input.value = btn.getAttribute("data-demo-login");
        input.focus();
      }
    });
  });

  /* ------------------------------------------------ Interactive Patient Tabs */
  const tabBtns = document.querySelectorAll("[data-tab-target]");
  if (tabBtns.length) {
    const panels = document.querySelectorAll("[data-tab-panel]");
    tabBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        const target = btn.getAttribute("data-tab-target");
        tabBtns.forEach(function (b) { b.classList.toggle("active", b === btn); });
        panels.forEach(function (panel) {
          if (target === "all") {
            panel.classList.remove("hidden");
          } else {
            panel.classList.toggle("hidden", panel.getAttribute("data-tab-panel") !== target);
          }
        });
      });
    });
  }

  /* ------------------------------------------------ Shared chart tooltip */
  let tooltip = document.querySelector(".chart-tooltip");
  if (!tooltip) {
    tooltip = document.createElement("div");
    tooltip.className = "chart-tooltip";
    document.body.appendChild(tooltip);
  }

  function showTooltip(e, text) {
    tooltip.textContent = text;
    tooltip.classList.add("visible");
    positionTooltip(e);
  }

  function positionTooltip(e) {
    const pad = 12;
    let x = e.clientX + pad;
    let y = e.clientY - 34;
    if (x + tooltip.offsetWidth > window.innerWidth - 12) {
      x = e.clientX - tooltip.offsetWidth - pad;
    }
    if (y < 8) y = e.clientY + pad;
    tooltip.style.left = x + "px";
    tooltip.style.top = y + "px";
  }

  function hideTooltip() {
    tooltip.classList.remove("visible");
  }

  /* ------------------------------------------------ Concentric Ring Charts */
  document.querySelectorAll("[data-concentric-chart]").forEach(function (el) {
    let items = [];
    try {
      items = JSON.parse(el.getAttribute("data-concentric-chart") || "[]");
    } catch (_) {
      return;
    }
    if (!items.length) return;

    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 200 200");
    svg.classList.add("ring-chart-svg");

    const cx = 100;
    const cy = 100;
    const strokeW = items.length > 3 ? 8 : 10;
    const gap = items.length > 3 ? 13 : 16;
    const maxR = 82;

    items.slice(0, 5).forEach(function (item, idx) {
      const r = maxR - idx * gap;
      const circ = 2 * Math.PI * r;
      const pct = Math.max(0, Math.min(100, Number(item.pct) || 0));

      const track = document.createElementNS(svgNS, "circle");
      track.setAttribute("cx", cx);
      track.setAttribute("cy", cy);
      track.setAttribute("r", r);
      track.setAttribute("fill", "none");
      track.setAttribute("stroke", "#EFF1F6");
      track.setAttribute("stroke-width", strokeW);
      svg.appendChild(track);

      const arc = document.createElementNS(svgNS, "circle");
      arc.setAttribute("cx", cx);
      arc.setAttribute("cy", cy);
      arc.setAttribute("r", r);
      arc.setAttribute("fill", "none");
      arc.setAttribute("stroke", item.color || "#4A7DFF");
      arc.setAttribute("stroke-width", strokeW);
      arc.setAttribute("stroke-linecap", "round");
      arc.setAttribute("stroke-dasharray", circ.toFixed(2));
      arc.setAttribute("stroke-dashoffset", (circ * (1 - pct / 100)).toFixed(2));
      arc.setAttribute("transform", "rotate(-90 " + cx + " " + cy + ")");
      arc.style.cursor = "pointer";
      arc.style.transition = "stroke-width 0.15s ease, opacity 0.15s ease";

      const labelText = item.label + " : " + pct + "%" + (item.count !== undefined ? " (" + item.count + ")" : "");
      arc.addEventListener("mouseenter", function (e) {
        arc.setAttribute("stroke-width", strokeW + 2);
        showTooltip(e, labelText);
      });
      arc.addEventListener("mousemove", positionTooltip);
      arc.addEventListener("mouseleave", function () {
        arc.setAttribute("stroke-width", strokeW);
        hideTooltip();
      });

      svg.appendChild(arc);
    });

    const centerVal = el.getAttribute("data-center-value");
    const centerSub = el.getAttribute("data-center-sub");
    if (centerVal) {
      const t = document.createElementNS(svgNS, "text");
      t.setAttribute("x", cx);
      t.setAttribute("y", centerSub ? cy - 2 : cy + 6);
      t.setAttribute("text-anchor", "middle");
      t.classList.add("ring-chart-center");
      t.textContent = centerVal;
      svg.appendChild(t);
    }
    if (centerSub) {
      const s = document.createElementNS(svgNS, "text");
      s.setAttribute("x", cx);
      s.setAttribute("y", cy + 16);
      s.setAttribute("text-anchor", "middle");
      s.classList.add("ring-chart-sub");
      s.textContent = centerSub;
      svg.appendChild(s);
    }

    el.innerHTML = "";
    el.appendChild(svg);
  });

  /* ------------------------------------------------ Donut Chart (Real data) */
  document.querySelectorAll("[data-donut-chart]").forEach(function (el) {
    let items = [];
    try {
      items = JSON.parse(el.getAttribute("data-donut-chart") || "[]");
    } catch (_) {
      return;
    }
    const total = items.reduce(function (acc, it) { return acc + (Number(it.value) || 0); }, 0);
    if (total <= 0) return;

    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 200 200");
    svg.classList.add("ring-chart-svg");

    const cx = 100;
    const cy = 100;
    const r = 74;
    const strokeW = 16;
    const circ = 2 * Math.PI * r;
    let offset = 0;

    items.forEach(function (item) {
      const val = Number(item.value) || 0;
      if (val <= 0) return;
      const frac = val / total;
      const segLen = frac * circ;
      const pct = Math.round(frac * 100);

      const seg = document.createElementNS(svgNS, "circle");
      seg.setAttribute("cx", cx);
      seg.setAttribute("cy", cy);
      seg.setAttribute("r", r);
      seg.setAttribute("fill", "none");
      seg.setAttribute("stroke", item.color || "#4A7DFF");
      seg.setAttribute("stroke-width", strokeW);
      seg.setAttribute("stroke-dasharray", Math.max(0, segLen - 3).toFixed(2) + " " + circ.toFixed(2));
      seg.setAttribute("stroke-dashoffset", (-offset).toFixed(2));
      seg.setAttribute("transform", "rotate(-90 " + cx + " " + cy + ")");
      seg.style.cursor = "pointer";
      seg.style.transition = "stroke-width 0.15s ease";

      const tip = item.label + " : " + val + " (" + pct + "%)";
      seg.addEventListener("mouseenter", function (e) {
        seg.setAttribute("stroke-width", strokeW + 3);
        showTooltip(e, tip);
      });
      seg.addEventListener("mousemove", positionTooltip);
      seg.addEventListener("mouseleave", function () {
        seg.setAttribute("stroke-width", strokeW);
        hideTooltip();
      });

      svg.appendChild(seg);
      offset += segLen;
    });

    const centerVal = el.getAttribute("data-center-value") || String(total);
    const centerSub = el.getAttribute("data-center-sub") || "total";

    const t = document.createElementNS(svgNS, "text");
    t.setAttribute("x", cx);
    t.setAttribute("y", cy - 2);
    t.setAttribute("text-anchor", "middle");
    t.classList.add("ring-chart-center");
    t.textContent = centerVal;
    svg.appendChild(t);

    const s = document.createElementNS(svgNS, "text");
    s.setAttribute("x", cx);
    s.setAttribute("y", cy + 16);
    s.setAttribute("text-anchor", "middle");
    s.classList.add("ring-chart-sub");
    s.textContent = centerSub;
    svg.appendChild(s);

    el.innerHTML = "";
    el.appendChild(svg);
  });

  /* ------------------------------------------------ Smooth Dual-Line Chart */
  document.querySelectorAll("[data-line-chart]").forEach(function (el) {
    let config = null;
    try {
      config = JSON.parse(el.getAttribute("data-line-chart") || "{}");
    } catch (_) {
      return;
    }
    if (!config.labels || !config.series || !config.series.length) return;

    const svgNS = "http://www.w3.org/2000/svg";
    const W = 520;
    const H = 190;
    const padL = 16;
    const padR = 16;
    const padT = 18;
    const padB = 30;
    const innerW = W - padL - padR;
    const innerH = H - padT - padB;

    const allVals = config.series.reduce(function (a, s) { return a.concat(s.data); }, []);
    const maxVal = Math.max.apply(null, allVals) * 1.15 || 10;

    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    svg.classList.add("line-chart-svg");

    /* Subtle vertical grid lines + x-axis labels */
    const n = config.labels.length;
    config.labels.forEach(function (label, i) {
      const x = padL + (n === 1 ? innerW / 2 : (i / (n - 1)) * innerW);
      const line = document.createElementNS(svgNS, "line");
      line.setAttribute("x1", x);
      line.setAttribute("y1", padT);
      line.setAttribute("x2", x);
      line.setAttribute("y2", H - padB);
      line.setAttribute("stroke", "#EFF1F6");
      line.setAttribute("stroke-width", "1");
      svg.appendChild(line);

      const txt = document.createElementNS(svgNS, "text");
      txt.setAttribute("x", x);
      txt.setAttribute("y", H - 8);
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("fill", "#7A7F8C");
      txt.setAttribute("font-size", "11");
      txt.textContent = label;
      svg.appendChild(txt);
    });

    function smoothPath(pts) {
      if (!pts.length) return "";
      let d = "M " + pts[0].x.toFixed(1) + " " + pts[0].y.toFixed(1);
      for (let i = 0; i < pts.length - 1; i++) {
        const p0 = pts[i];
        const p1 = pts[i + 1];
        const mx = (p0.x + p1.x) / 2;
        d += " C " + mx.toFixed(1) + " " + p0.y.toFixed(1) + ", " + mx.toFixed(1) + " " + p1.y.toFixed(1) + ", " + p1.x.toFixed(1) + " " + p1.y.toFixed(1);
      }
      return d;
    }

    config.series.forEach(function (s) {
      const pts = s.data.map(function (v, i) {
        return {
          x: padL + (n === 1 ? innerW / 2 : (i / (n - 1)) * innerW),
          y: padT + innerH - (v / maxVal) * innerH,
          val: v,
          label: config.labels[i]
        };
      });

      const path = document.createElementNS(svgNS, "path");
      path.setAttribute("d", smoothPath(pts));
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", s.color || "#4A7DFF");
      path.setAttribute("stroke-width", "2.6");
      path.setAttribute("stroke-linecap", "round");
      if (s.dashed) path.setAttribute("stroke-dasharray", "6 5");
      svg.appendChild(path);

      pts.forEach(function (p) {
        const dot = document.createElementNS(svgNS, "circle");
        dot.setAttribute("cx", p.x);
        dot.setAttribute("cy", p.y);
        dot.setAttribute("r", "4");
        dot.setAttribute("fill", "#FFFFFF");
        dot.setAttribute("stroke", s.color || "#4A7DFF");
        dot.setAttribute("stroke-width", "2.5");
        dot.style.cursor = "pointer";
        dot.addEventListener("mouseenter", function (e) {
          dot.setAttribute("r", "6");
          showTooltip(e, s.name + " (" + p.label + ") : " + p.val);
        });
        dot.addEventListener("mousemove", positionTooltip);
        dot.addEventListener("mouseleave", function () {
          dot.setAttribute("r", "4");
          hideTooltip();
        });
        svg.appendChild(dot);
      });
    });

    el.innerHTML = "";
    el.appendChild(svg);
  });
});
