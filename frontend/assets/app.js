import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs";
import { renderVisioFlowchartSvg } from "/assets/visio_renderer.js";

const DIAGRAM_THEMES = {
  visio: {
    canvasBg: "#ffffff",
    exportBg: "#ffffff",
    lineColor: "#1f2937",
    curve: "linear",
    useVisioGradient: true,
    cleanEdgeLabels: true,
    start: { fill: "#4a8fd4", stroke: "#2b6cb0", text: "#ffffff" },
    end: { fill: "#3b82c4", stroke: "#1e5693", text: "#ffffff" },
    process: { fill: "#4f93d4", stroke: "#2d6ea8", text: "#ffffff" },
    decision: { fill: "#4689cc", stroke: "#256099", text: "#ffffff" },
    edgeYes: { fill: "#ffffff", stroke: "none", text: "#111827" },
    edgeNo: { fill: "#ffffff", stroke: "none", text: "#111827" },
    edgeNeutral: { fill: "#ffffff", stroke: "none", text: "#111827" },
  },
  corporate: {
    canvasBg: "#f8fafc",
    exportBg: "#ffffff",
    lineColor: "#475569",
    curve: "linear",
    useVisioGradient: false,
    cleanEdgeLabels: false,
    start: { fill: "#10b981", stroke: "#047857", text: "#ffffff" },
    end: { fill: "#e11d48", stroke: "#9f1239", text: "#ffffff" },
    process: { fill: "#ffffff", stroke: "#2563eb", text: "#0f172a" },
    decision: { fill: "#fffbeb", stroke: "#d97706", text: "#78350f" },
    edgeYes: { fill: "#dcfce7", stroke: "#16a34a", text: "#166534" },
    edgeNo: { fill: "#fee2e2", stroke: "#dc2626", text: "#991b1b" },
    edgeNeutral: { fill: "#f1f5f9", stroke: "#94a3b8", text: "#334155" },
  },
  dark: {
    canvasBg: "#0b1120",
    exportBg: "#0b1120",
    lineColor: "#94a3b8",
    curve: "linear",
    useVisioGradient: false,
    cleanEdgeLabels: false,
    start: { fill: "#059669", stroke: "#34d399", text: "#ffffff" },
    end: { fill: "#e11d48", stroke: "#fb7185", text: "#ffffff" },
    process: { fill: "#1e293b", stroke: "#38bdf8", text: "#f8fafc" },
    decision: { fill: "#451a03", stroke: "#f59e0b", text: "#fef3c7" },
    edgeYes: { fill: "#064e3b", stroke: "#34d399", text: "#a7f3d0" },
    edgeNo: { fill: "#7f1d1d", stroke: "#f87171", text: "#fecaca" },
    edgeNeutral: { fill: "#1e293b", stroke: "#64748b", text: "#e2e8f0" },
  },
  academic: {
    canvasBg: "#ffffff",
    exportBg: "#ffffff",
    lineColor: "#1e293b",
    curve: "linear",
    useVisioGradient: false,
    cleanEdgeLabels: true,
    start: { fill: "#0f172a", stroke: "#0f172a", text: "#ffffff" },
    end: { fill: "#0f172a", stroke: "#0f172a", text: "#ffffff" },
    process: { fill: "#ffffff", stroke: "#1e293b", text: "#0f172a" },
    decision: { fill: "#f8fafc", stroke: "#0f172a", text: "#0f172a" },
    edgeYes: { fill: "#ffffff", stroke: "none", text: "#0f172a" },
    edgeNo: { fill: "#ffffff", stroke: "none", text: "#0f172a" },
    edgeNeutral: { fill: "#ffffff", stroke: "none", text: "#0f172a" },
  },
};

function configureMermaid(themeKey) {
  const palette = DIAGRAM_THEMES[themeKey] || DIAGRAM_THEMES.visio;
  mermaid.initialize({
    startOnLoad: false,
    securityLevel: "loose",
    theme: "base",
    flowchart: {
      htmlLabels: false,
      curve: palette.curve || "linear",
      nodeSpacing: 64,
      rankSpacing: 68,
      padding: 20,
      diagramPadding: 24,
    },
    themeVariables: {
      fontFamily: "Segoe UI, Inter, Arial, sans-serif",
      fontSize: "14px",
      primaryColor: palette.process.fill,
      primaryTextColor: palette.process.text,
      primaryBorderColor: palette.process.stroke,
      lineColor: palette.lineColor,
      secondaryColor: palette.decision.fill,
      tertiaryColor: palette.canvasBg,
      edgeLabelBackground: "transparent",
    },
  });
}

// Application State
const state = {
  examples: [],
  lastResponse: null,
  mermaidCode: "",
  flowchartIr: null,
  svgMarkup: "",
  diagramTheme: "visio",
  zoom: 1,
  panX: 0,
  panY: 0,
  dragging: false,
  dragStartX: 0,
  dragStartY: 0,
  renderCounter: 0,
};

configureMermaid(state.diagramTheme);

// DOM References
const els = {
  nlpStatusPill: document.getElementById("nlpStatusPill"),
  nlpStatusText: document.getElementById("nlpStatusText"),
  ollamaStatusPill: document.getElementById("ollamaStatusPill"),
  ollamaStatusText: document.getElementById("ollamaStatusText"),
  refreshHealthBtn: document.getElementById("refreshHealthBtn"),

  presetSelect: document.getElementById("presetSelect"),
  loadPresetBtn: document.getElementById("loadPresetBtn"),
  presetDescription: document.getElementById("presetDescription"),
  sopTitleInput: document.getElementById("sopTitleInput"),
  sopTextInput: document.getElementById("sopTextInput"),
  charCounter: document.getElementById("charCounter"),
  clearInputBtn: document.getElementById("clearInputBtn"),
  directionSelect: document.getElementById("directionSelect"),
  pipelineModeSelect: document.getElementById("pipelineModeSelect"),
  transpileBtn: document.getElementById("transpileBtn"),
  transpileSpinner: document.getElementById("transpileSpinner"),
  transpileBtnLabel: document.getElementById("transpileBtnLabel"),
  classifyOnlyBtn: document.getElementById("classifyOnlyBtn"),

  alertBox: document.getElementById("alertBox"),
  alertTitle: document.getElementById("alertTitle"),
  alertCode: document.getElementById("alertCode"),
  alertMessage: document.getElementById("alertMessage"),

  tabBtns: document.querySelectorAll(".tab-btn"),
  tabPanels: document.querySelectorAll(".tab-content"),
  nlpCountBadge: document.getElementById("nlpCountBadge"),

  copyMermaidBtn: document.getElementById("copyMermaidBtn"),
  exportMmdBtn: document.getElementById("exportMmdBtn"),
  exportJsonBtn: document.getElementById("exportJsonBtn"),
  exportSvgBtn: document.getElementById("exportSvgBtn"),
  exportPngBtn: document.getElementById("exportPngBtn"),

  modeBadge: document.getElementById("modeBadge"),
  graphStatsBadge: document.getElementById("graphStatsBadge"),
  validBadge: document.getElementById("validBadge"),
  diagramThemeSelect: document.getElementById("diagramThemeSelect"),
  toggleDirBtn: document.getElementById("toggleDirBtn"),
  zoomOutBtn: document.getElementById("zoomOutBtn"),
  zoomInBtn: document.getElementById("zoomInBtn"),
  zoomResetBtn: document.getElementById("zoomResetBtn"),
  zoomLabel: document.getElementById("zoomLabel"),
  diagramViewport: document.getElementById("diagramViewport"),
  diagramStage: document.getElementById("diagramStage"),
  diagramLegend: document.getElementById("diagramLegend"),
  emptyState: document.getElementById("emptyState"),
  infoNotesBar: document.getElementById("infoNotesBar"),
  infoNotesList: document.getElementById("infoNotesList"),

  countTindakan: document.getElementById("countTindakan"),
  countKondisi: document.getElementById("countKondisi"),
  countInformasi: document.getElementById("countInformasi"),
  activeNlpModelLabel: document.getElementById("activeNlpModelLabel"),
  nlpTableBody: document.getElementById("nlpTableBody"),

  mermaidCodeEditor: document.getElementById("mermaidCodeEditor"),
  validateMermaidBtn: document.getElementById("validateMermaidBtn"),
  applyMermaidBtn: document.getElementById("applyMermaidBtn"),
  mermaidFeedback: document.getElementById("mermaidFeedback"),

  irJsonEditor: document.getElementById("irJsonEditor"),
  renderFromIrBtn: document.getElementById("renderFromIrBtn"),
  irFeedback: document.getElementById("irFeedback"),

  datasetCountBadge: document.getElementById("datasetCountBadge"),
  datasetCardsGrid: document.getElementById("datasetCardsGrid"),
  datasetSourceSelect: document.getElementById("datasetSourceSelect"),
  datasetSearchInput: document.getElementById("datasetSearchInput"),
  datasetSearchBtn: document.getElementById("datasetSearchBtn"),
  datasetBrowseStatus: document.getElementById("datasetBrowseStatus"),
  datasetSamplesList: document.getElementById("datasetSamplesList"),

  telemetryItems: document.getElementById("telemetryItems"),
  toast: document.getElementById("toast"),
};

// Utilities
let toastTimer = null;
function showToast(message) {
  els.toast.textContent = message;
  els.toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    els.toast.hidden = true;
  }, 2600);
}

function showAlert(title, message, { variant = "err", code = "" } = {}) {
  els.alertBox.hidden = false;
  els.alertBox.className = "alert-box";
  if (variant === "warn") els.alertBox.classList.add("alert-warn");
  if (variant === "ok") els.alertBox.classList.add("alert-ok");
  els.alertTitle.textContent = title;
  els.alertCode.textContent = code;
  els.alertMessage.textContent = message;
}

function hideAlert() {
  els.alertBox.hidden = true;
}

function setLoading(isLoading) {
  els.transpileBtn.disabled = isLoading;
  els.classifyOnlyBtn.disabled = isLoading;
  els.transpileSpinner.hidden = !isLoading;
  els.transpileBtnLabel.textContent = isLoading
    ? "Memproses SOP..."
    : "Konversi ke Flowchart";
}

function updateCharCounter() {
  const len = els.sopTextInput.value.length;
  els.charCounter.textContent = `${len.toLocaleString("id-ID")} karakter`;
}

function setExportEnabled(enabled) {
  els.copyMermaidBtn.disabled = !enabled;
  els.exportMmdBtn.disabled = !enabled;
  els.exportSvgBtn.disabled = !enabled || !state.svgMarkup;
  els.exportPngBtn.disabled = !enabled || !state.svgMarkup;
  els.exportJsonBtn.disabled = !state.flowchartIr;
}

function switchTab(tabName) {
  els.tabBtns.forEach((btn) => {
    const isActive = btn.dataset.tab === tabName;
    btn.classList.toggle("active", isActive);
    btn.setAttribute("aria-selected", String(isActive));
  });
  els.tabPanels.forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
}

function applyTransform() {
  els.diagramStage.style.transform = `translate(${state.panX}px, ${state.panY}px) scale(${state.zoom})`;
  els.zoomLabel.textContent = `${Math.round(state.zoom * 100)}%`;
}

function fitToViewport() {
  const svgEl = els.diagramStage.querySelector("svg");
  if (!svgEl) {
    state.zoom = 1;
    state.panX = 0;
    state.panY = 0;
    applyTransform();
    return;
  }

  const vpRect = els.diagramViewport.getBoundingClientRect();
  const vb = svgEl.viewBox?.baseVal;
  const svgW = (vb && vb.width) || svgEl.getBBox?.().width || 600;
  const svgH = (vb && vb.height) || svgEl.getBBox?.().height || 500;

  if (vpRect.width > 80 && vpRect.height > 80 && svgW > 0 && svgH > 0) {
    const availW = vpRect.width - 72;
    const availH = vpRect.height - 96;
    const fitScale = Math.min(availW / svgW, availH / svgH);
    state.zoom = +Math.min(1.45, Math.max(0.55, fitScale)).toFixed(2);
  } else {
    state.zoom = 1;
  }
  state.panX = 0;
  state.panY = -8;
  applyTransform();
}

function slugifyFilename(name) {
  return (
    (name || "flowchart-sop")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "") || "flowchart-sop"
  );
}

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// Wrap long node labels cleanly for crisp balanced boxes without altering the source editor
function wrapWords(text, maxChars) {
  if (!text || text.length <= maxChars || text.includes("\n")) return text;
  const words = text.split(/\s+/);
  const lines = [];
  let current = "";
  for (const w of words) {
    if (!current) {
      current = w;
    } else if ((current + " " + w).length <= maxChars) {
      current += " " + w;
    } else {
      lines.push(current);
      current = w;
    }
  }
  if (current) lines.push(current);
  return lines.join("\n");
}

function buildStyledRenderCode(rawCode, themeKey) {
  const palette = DIAGRAM_THEMES[themeKey] || DIAGRAM_THEMES.corporate;
  const lines = rawCode.split(/\r?\n/);
  const startIds = [];
  const endIds = [];
  const processIds = [];
  const decisionIds = [];

  const wrappedLines = lines.map((line) => {
    const trimmed = line.trim();
    // Stadium node: ID(["Label"])
    let m = trimmed.match(/^([A-Za-z][A-Za-z0-9_]*)\(\["([^"]+)"\]\)$/);
    if (m) {
      const [, id, label] = m;
      const lowerLabel = label.toLowerCase();
      if (id.toLowerCase().includes("end") || lowerLabel.includes("selesai")) {
        endIds.push(id);
      } else {
        startIds.push(id);
      }
      return `    ${id}(["${wrapWords(label, 24)}"])`;
    }

    // Decision node: ID{"Label"}
    m = trimmed.match(/^([A-Za-z][A-Za-z0-9_]*)\{"([^"]+)"\}$/);
    if (m) {
      const [, id, label] = m;
      decisionIds.push(id);
      return `    ${id}{"${wrapWords(label, 20)}"}`;
    }

    // Process node: ID["Label"]
    m = trimmed.match(/^([A-Za-z][A-Za-z0-9_]*)\["([^"]+)"\]$/);
    if (m) {
      const [, id, label] = m;
      processIds.push(id);
      return `    ${id}["${wrapWords(label, 25)}"]`;
    }

    return line;
  });

  // Append clean semantic classDefs only if the user hasn't defined custom classDefs
  const hasCustomClass = /\bclassDef\b/.test(rawCode);
  if (!hasCustomClass) {
    const strokeW = palette.useVisioGradient ? "1.2px" : "2px";
    const radiusStyle = palette.useVisioGradient ? "rx:3,ry:3" : "rx:10,ry:10";
    wrappedLines.push(
      `    classDef startNode fill:${palette.start.fill},stroke:${palette.start.stroke},stroke-width:${strokeW},color:${palette.start.text},font-weight:600`,
      `    classDef endNode fill:${palette.end.fill},stroke:${palette.end.stroke},stroke-width:${strokeW},color:${palette.end.text},font-weight:600`,
      `    classDef processNode fill:${palette.process.fill},stroke:${palette.process.stroke},stroke-width:${strokeW},color:${palette.process.text},font-weight:500,${radiusStyle}`,
      `    classDef decisionNode fill:${palette.decision.fill},stroke:${palette.decision.stroke},stroke-width:${strokeW},color:${palette.decision.text},font-weight:600`
    );
    if (startIds.length) wrappedLines.push(`    class ${startIds.join(",")} startNode`);
    if (endIds.length) wrappedLines.push(`    class ${endIds.join(",")} endNode`);
    if (processIds.length) wrappedLines.push(`    class ${processIds.join(",")} processNode`);
    if (decisionIds.length) wrappedLines.push(`    class ${decisionIds.join(",")} decisionNode`);
  }

  return wrappedLines.join("\n");
}

// Polish SVG nodes (Visio gradient fills, crisp drop shadows, sharp arrows, clean labels)
function enhanceRenderedSvg(svgEl, themeKey) {
  if (!svgEl) return;
  const palette = DIAGRAM_THEMES[themeKey] || DIAGRAM_THEMES.visio;
  const svgNS = "http://www.w3.org/2000/svg";

  // 1. Add drop-shadow filter & Visio blue 3D linear gradients
  let defs = svgEl.querySelector("defs");
  if (!defs) {
    defs = document.createElementNS(svgNS, "defs");
    svgEl.prepend(defs);
  }

  const filter = document.createElementNS(svgNS, "filter");
  filter.setAttribute("id", "nodeShadow");
  filter.setAttribute("x", "-18%");
  filter.setAttribute("y", "-18%");
  filter.setAttribute("width", "136%");
  filter.setAttribute("height", "145%");
  if (palette.useVisioGradient) {
    filter.innerHTML = `<feDropShadow dx="0" dy="4" stdDeviation="3.5" flood-color="#0f172a" flood-opacity="0.22"/>`;
  } else if (themeKey === "dark") {
    filter.innerHTML = `<feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#000000" flood-opacity="0.45"/>`;
  } else {
    filter.innerHTML = `<feDropShadow dx="0" dy="3" stdDeviation="3.5" flood-color="#0f172a" flood-opacity="0.10"/>`;
  }
  defs.appendChild(filter);

  if (palette.useVisioGradient) {
    const grad = document.createElementNS(svgNS, "linearGradient");
    grad.setAttribute("id", "visioBlueGrad");
    grad.setAttribute("x1", "0%");
    grad.setAttribute("y1", "0%");
    grad.setAttribute("x2", "0%");
    grad.setAttribute("y2", "100%");
    grad.innerHTML = `
      <stop offset="0%" stop-color="#62a2dc"/>
      <stop offset="55%" stop-color="#4889cc"/>
      <stop offset="100%" stop-color="#3574b8"/>
    `;
    defs.appendChild(grad);

    const decGrad = document.createElementNS(svgNS, "linearGradient");
    decGrad.setAttribute("id", "visioDecisionGrad");
    decGrad.setAttribute("x1", "0%");
    decGrad.setAttribute("y1", "0%");
    decGrad.setAttribute("x2", "0%");
    decGrad.setAttribute("y2", "100%");
    decGrad.innerHTML = `
      <stop offset="0%" stop-color="#5a9bd5"/>
      <stop offset="100%" stop-color="#2e6da8"/>
    `;
    defs.appendChild(decGrad);
  }

  // 2. Style nodes (Visio crisp rectangular gradient cards vs rounded Corporate cards)
  svgEl.querySelectorAll(".node").forEach((nodeGroup) => {
    nodeGroup.setAttribute("filter", "url(#nodeShadow)");
    if (palette.useVisioGradient) {
      const isDecision = nodeGroup.classList.contains("decisionNode");
      const isProcess = nodeGroup.classList.contains("processNode");
      const fillUrl = isDecision ? "url(#visioDecisionGrad)" : "url(#visioBlueGrad)";
      nodeGroup.querySelectorAll("rect, polygon, path").forEach((shape) => {
        if (shape.closest(".label")) return;
        shape.style.fill = fillUrl;
        shape.setAttribute("fill", fillUrl);
        shape.style.stroke = "#2b6cb0";
        shape.style.strokeWidth = "1.1px";
        if (isProcess && shape.tagName.toLowerCase() === "rect") {
          shape.setAttribute("rx", "3");
          shape.setAttribute("ry", "3");
        }
      });
      nodeGroup.querySelectorAll("text, tspan").forEach((t) => {
        t.style.fill = "#ffffff";
        t.setAttribute("fill", "#ffffff");
        t.style.fontWeight = "500";
      });
    } else {
      nodeGroup.querySelectorAll("rect.basic").forEach((rect) => {
        rect.setAttribute("rx", "10");
        rect.setAttribute("ry", "10");
      });
    }
  });

  // 3. Sharp crisp flowchart connector lines & arrowheads
  svgEl.querySelectorAll(".flowchart-link").forEach((path) => {
    path.style.strokeWidth = palette.useVisioGradient ? "1.6px" : "2px";
    path.style.stroke = palette.lineColor;
  });
  svgEl.querySelectorAll("marker path").forEach((arrow) => {
    arrow.style.fill = palette.lineColor;
    arrow.style.stroke = palette.lineColor;
  });

  // 4. Style edge labels (clean Visio white-halo text vs Corporate color-coded pills)
  const positiveRe = /^(ya|iya|benar|sesuai|lengkap|normal|baik|valid|berhasil|disetujui|setuju|lulus)$/i;
  const negativeRe = /^(tidak|bukan|salah|rusak|gagal|ditolak|tolak|belum|habis|kurang)$/i;

  svgEl.querySelectorAll(".edgeLabel").forEach((labelGroup) => {
    const textEl = labelGroup.querySelector("text");
    if (!textEl) return;
    const rawLabel = (textEl.textContent || "").trim();
    if (!rawLabel) return;

    labelGroup.querySelectorAll("rect").forEach((r) => r.remove());

    if (palette.cleanEdgeLabels) {
      // Visio / Academic style: crisp dark label on clean white halo, no heavy border box
      const bbox = textEl.getBBox();
      const padX = 6;
      const padY = 2;
      const bg = document.createElementNS(svgNS, "rect");
      bg.setAttribute("x", String(bbox.x - padX));
      bg.setAttribute("y", String(bbox.y - padY));
      bg.setAttribute("width", String(bbox.width + padX * 2));
      bg.setAttribute("height", String(bbox.height + padY * 2));
      bg.setAttribute("rx", "4");
      bg.setAttribute("fill", palette.canvasBg);
      bg.setAttribute("fill-opacity", "0.94");
      textEl.parentNode.insertBefore(bg, textEl);
      textEl.setAttribute("fill", "#111827");
      textEl.style.fill = "#111827";
      textEl.style.fontWeight = "600";
      textEl.style.fontSize = "12.5px";
      return;
    }

    let badge = palette.edgeNeutral;
    if (positiveRe.test(rawLabel)) badge = palette.edgeYes;
    else if (negativeRe.test(rawLabel)) badge = palette.edgeNo;

    const bbox = textEl.getBBox();
    const padX = 9;
    const padY = 4;

    const pill = document.createElementNS(svgNS, "rect");
    pill.setAttribute("x", String(bbox.x - padX));
    pill.setAttribute("y", String(bbox.y - padY));
    pill.setAttribute("width", String(bbox.width + padX * 2));
    pill.setAttribute("height", String(bbox.height + padY * 2));
    pill.setAttribute("rx", "999");
    pill.setAttribute("ry", "999");
    pill.setAttribute("fill", badge.fill);
    pill.setAttribute("stroke", badge.stroke);
    pill.setAttribute("stroke-width", "1.4");

    textEl.parentNode.insertBefore(pill, textEl);
    textEl.setAttribute("fill", badge.text);
    textEl.style.fill = badge.text;
    textEl.style.fontWeight = "700";
    textEl.style.fontSize = "12px";
  });
}

function applyViewportTheme(themeKey) {
  els.diagramViewport.classList.remove(
    "theme-visio",
    "theme-corporate",
    "theme-dark",
    "theme-academic"
  );
  els.diagramViewport.classList.add(`theme-${themeKey || "visio"}`);
}

// Health Check
async function checkHealth() {
  els.nlpStatusPill.className = "status-pill";
  els.ollamaStatusPill.className = "status-pill";
  els.nlpStatusText.textContent = "NLP: Memeriksa...";
  els.ollamaStatusText.textContent = "Ollama: Memeriksa...";

  try {
    const res = await fetch("/api/v1/health");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    if (data.nlp_model_loaded) {
      els.nlpStatusPill.classList.add("status-ok");
      const label = data.nlp_model_type === "indobert" ? "IndoBERT" : "TF-IDF+SVM";
      els.nlpStatusText.textContent = `NLP: ${label} Siap`;
    } else {
      els.nlpStatusPill.classList.add("status-err");
      els.nlpStatusText.textContent = "NLP: Model Belum Termuat";
    }

    if (data.ollama_reachable && data.ollama_model_available) {
      els.ollamaStatusPill.classList.add("status-ok");
      els.ollamaStatusText.textContent = `Ollama: ${data.ollama_configured_model} Siap`;
    } else if (data.ollama_reachable && !data.ollama_model_available) {
      els.ollamaStatusPill.classList.add("status-warn");
      els.ollamaStatusText.textContent = `Ollama: Model ${data.ollama_configured_model} Belum Ada`;
    } else {
      els.ollamaStatusPill.classList.add("status-warn");
      els.ollamaStatusText.textContent = "Ollama: Offline (Fallback Siap)";
    }
  } catch (_err) {
    els.nlpStatusPill.classList.add("status-err");
    els.nlpStatusText.textContent = "API Tidak Terjangkau";
    els.ollamaStatusPill.classList.add("status-err");
    els.ollamaStatusText.textContent = "Ollama: Tidak Diketahui";
  }
}

// Load Preset SOP Examples
async function loadExamples() {
  try {
    const res = await fetch("/api/v1/examples");
    if (!res.ok) return;
    state.examples = await res.json();
    state.examples.forEach((ex) => {
      const opt = document.createElement("option");
      opt.value = ex.id;
      opt.textContent = `${ex.title} — ${ex.category}`;
      els.presetSelect.appendChild(opt);
    });
  } catch (_err) {
    // Non-fatal
  }
}

function applySelectedPreset() {
  const id = els.presetSelect.value;
  const ex = state.examples.find((item) => item.id === id);
  if (!ex) return;
  els.sopTitleInput.value = ex.title;
  els.sopTextInput.value = ex.text;
  els.presetDescription.textContent = ex.description;
  updateCharCounter();
  hideAlert();
}

// Render Flowchart Visual: Precision Visio Orthogonal SVG from IR (with Mermaid fallback for manual code edits)
async function renderFlowchartFromCurrentIr(mermaidCode) {
  state.mermaidCode = mermaidCode;
  els.mermaidCodeEditor.value = mermaidCode;
  applyViewportTheme(state.diagramTheme);

  if (state.flowchartIr && state.flowchartIr.nodes && state.flowchartIr.nodes.length >= 2) {
    const dir = els.directionSelect.value || state.flowchartIr.metadata?.direction || "TD";
    const svgEl = renderVisioFlowchartSvg(state.flowchartIr, {
      direction: dir,
      theme: state.diagramTheme,
    });
    els.emptyState.hidden = true;
    els.diagramStage.hidden = false;
    els.diagramLegend.hidden = false;
    els.diagramStage.innerHTML = "";
    els.diagramStage.appendChild(svgEl);

    state.svgMarkup = new XMLSerializer().serializeToString(svgEl);
    requestAnimationFrame(() => fitToViewport());
    setExportEnabled(true);
    return true;
  }

  return renderMermaidSvg(mermaidCode);
}

// Render Mermaid SVG directly (used when user manually edits raw Mermaid syntax)
async function renderMermaidSvg(code) {
  state.mermaidCode = code;
  els.mermaidCodeEditor.value = code;
  configureMermaid(state.diagramTheme);
  applyViewportTheme(state.diagramTheme);

  const styledCode = buildStyledRenderCode(code, state.diagramTheme);

  try {
    state.renderCounter += 1;
    const renderId = `mermaidDiagram_${state.renderCounter}`;
    const { svg } = await mermaid.render(renderId, styledCode);
    els.emptyState.hidden = true;
    els.diagramStage.hidden = false;
    els.diagramLegend.hidden = false;
    els.diagramStage.innerHTML = svg;

    const svgEl = els.diagramStage.querySelector("svg");
    enhanceRenderedSvg(svgEl, state.diagramTheme);
    state.svgMarkup = new XMLSerializer().serializeToString(svgEl);

    requestAnimationFrame(() => fitToViewport());
    setExportEnabled(true);
    return true;
  } catch (err) {
    const orphanErr = document.getElementById(`dmermaidDiagram_${state.renderCounter}`);
    if (orphanErr) orphanErr.remove();
    document.querySelectorAll('svg[id^="mermaidDiagram_"]').forEach((el) => {
      if (!els.diagramStage.contains(el)) el.remove();
    });
    state.svgMarkup = "";
    setExportEnabled(Boolean(state.mermaidCode));
    showAlert(
      "Gagal Merender Diagram Mermaid",
      err?.message || "Sintaks Mermaid tidak dapat dirender oleh Mermaid.js.",
      { variant: "err", code: "MERMAID_RENDER_ERROR" }
    );
    return false;
  }
}

// Render NLP Classification Table
function renderNlpInspector(sentences, modelName) {
  const counts = { Tindakan: 0, Kondisi: 0, Informasi: 0 };
  sentences.forEach((s) => {
    if (counts[s.label] !== undefined) counts[s.label] += 1;
  });

  els.nlpCountBadge.textContent = String(sentences.length);
  els.countTindakan.textContent = String(counts.Tindakan);
  els.countKondisi.textContent = String(counts.Kondisi);
  els.countInformasi.textContent = String(counts.Informasi);
  els.activeNlpModelLabel.textContent = modelName || "-";

  els.nlpTableBody.innerHTML = "";
  if (!sentences.length) {
    els.nlpTableBody.innerHTML =
      '<tr><td colspan="5" class="table-empty">Tidak ada kalimat yang diklasifikasikan.</td></tr>';
    return;
  }

  sentences.forEach((s) => {
    const pct = Math.round((s.confidence || 0) * 100);
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${s.index}</td>
      <td>${escapeHtml(s.raw_text)}</td>
      <td class="cleaned-cell">${escapeHtml(s.cleaned_text)}</td>
      <td><span class="nlp-badge badge-${escapeHtml(s.label)}">${escapeHtml(s.label)}</span></td>
      <td>
        <div class="conf-wrap">
          <div class="conf-bar"><div class="conf-fill" style="width:${pct}%"></div></div>
          <span class="conf-num">${pct}%</span>
        </div>
      </td>
    `;
    els.nlpTableBody.appendChild(tr);
  });
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderInfoNotes(infoNotes) {
  if (!infoNotes || !infoNotes.length) {
    els.infoNotesBar.hidden = true;
    els.infoNotesList.innerHTML = "";
    return;
  }
  els.infoNotesBar.hidden = false;
  els.infoNotesList.innerHTML = "";
  infoNotes.forEach((note) => {
    const li = document.createElement("li");
    li.textContent = note.text;
    els.infoNotesList.appendChild(li);
  });
}

function updateTelemetry(data) {
  const t = data.timings_ms || {};
  const modeMap = {
    hybrid_llm: `Hybrid LLM (${data.llm_model || "llama3.1"})`,
    logical_parser: "Deterministik (NLP + Logical Parser)",
    deterministic_fallback: "Fallback Deterministik (Ollama Offline)",
  };
  const modeLabel = modeMap[data.generation_mode] || data.generation_mode;

  els.modeBadge.textContent = modeLabel;
  els.modeBadge.className = "meta-chip";
  if (data.used_fallback) els.modeBadge.classList.add("chip-warn");
  else els.modeBadge.classList.add("chip-ok");

  const nodeCount = data.flowchart_ir?.nodes?.length || 0;
  const edgeCount = data.flowchart_ir?.edges?.length || 0;
  els.graphStatsBadge.hidden = false;
  els.graphStatsBadge.textContent = `${nodeCount} node • ${edgeCount} edge`;

  els.validBadge.hidden = false;
  els.validBadge.textContent = "Graf & Mermaid Valid ✓";

  els.telemetryItems.innerHTML = `
    <span>Mode: <strong>${escapeHtml(modeLabel)}</strong></span>
    <span>NLP: <strong>${t.nlp_ms ?? "-"} ms</strong></span>
    <span>Parser: <strong>${t.parser_ms ?? "-"} ms</strong></span>
    <span>LLM: <strong>${t.llm_ms ?? "-"} ms</strong></span>
    <span>Mermaid: <strong>${t.mermaid_ms ?? "-"} ms</strong></span>
    <span>Total: <strong>${t.total_ms ?? "-"} ms</strong></span>
  `;
}

// Primary Action: Transpile SOP
async function handleTranspile() {
  hideAlert();
  const text = els.sopTextInput.value;
  const title = els.sopTitleInput.value.trim() || null;
  const direction = els.directionSelect.value;
  const mode = els.pipelineModeSelect.value;

  const use_llm = mode !== "logical_only";
  const allow_fallback = mode === "hybrid_fallback";

  setLoading(true);
  try {
    const res = await fetch("/api/v1/transpile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        title,
        direction,
        use_llm,
        allow_fallback,
      }),
    });

    const data = await res.json();
    if (!res.ok) {
      showAlert(
        "Gagal Memproses SOP",
        data.message || "Terjadi kesalahan saat memproses teks SOP.",
        { variant: "err", code: data.error_code || `HTTP_${res.status}` }
      );
      return;
    }

    state.lastResponse = data;
    state.flowchartIr = data.flowchart_ir;
    els.irJsonEditor.value = JSON.stringify(data.flowchart_ir, null, 2);
    els.mermaidFeedback.hidden = true;
    els.irFeedback.hidden = true;

    renderNlpInspector(data.sentences || [], data.nlp_model);
    renderInfoNotes(data.flowchart_ir?.info_notes || []);
    updateTelemetry(data);

    const rendered = await renderFlowchartFromCurrentIr(data.mermaid_code);
    if (rendered) {
      switchTab("visual");
      if (data.used_fallback) {
        showAlert(
          "Beralih ke Fallback Deterministik",
          `Ollama tidak aktif/gagal (${data.fallback_reason}). Flowchart tetap dihasilkan valid melalui NLP + Logical Parser.`,
          { variant: "warn", code: "DETERMINISTIC_FALLBACK" }
        );
      } else {
        showToast("Flowchart berhasil dibuat & tervalidasi!");
      }
    }
  } catch (err) {
    showAlert(
      "Koneksi API Gagal",
      `Tidak dapat menghubungi server backend (${err.message}). Pastikan uvicorn sedang berjalan.`,
      { variant: "err", code: "NETWORK_ERROR" }
    );
  } finally {
    setLoading(false);
  }
}

// Secondary Action: NLP Classify Only
async function handleClassifyOnly() {
  hideAlert();
  const text = els.sopTextInput.value;
  setLoading(true);
  try {
    const res = await fetch("/api/v1/classify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const data = await res.json();
    if (!res.ok) {
      showAlert(
        "Gagal Menganalisis SOP",
        data.message || "Input SOP tidak valid.",
        { variant: "err", code: data.error_code || `HTTP_${res.status}` }
      );
      return;
    }

    renderNlpInspector(data.sentences || [], data.model_name);
    switchTab("nlp");
    showToast(`${data.sentence_count} kalimat berhasil diklasifikasikan.`);
  } catch (err) {
    showAlert("Koneksi API Gagal", err.message, { variant: "err", code: "NETWORK_ERROR" });
  } finally {
    setLoading(false);
  }
}

// Live Mermaid Editor: Validate & Apply
async function handleValidateMermaid({ renderIfValid = false } = {}) {
  const code = els.mermaidCodeEditor.value;
  els.mermaidFeedback.hidden = false;
  els.mermaidFeedback.className = "editor-feedback";
  els.mermaidFeedback.textContent = "Memvalidasi sintaks Mermaid...";

  try {
    const res = await fetch("/api/v1/mermaid/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mermaid_code: code }),
    });
    const report = await res.json();
    if (!report.valid) {
      const errMsg = (report.errors || [])
        .map((e) => (e.line ? `Baris ${e.line}: ${e.message}` : e.message))
        .join(" | ");
      els.mermaidFeedback.classList.add("err");
      els.mermaidFeedback.textContent = `Sintaks tidak valid: ${errMsg}`;
      return;
    }

    els.mermaidFeedback.classList.add("ok");
    els.mermaidFeedback.textContent = `Sintaks Mermaid valid (${report.node_count} node, ${report.edge_count} edge, arah ${report.direction}).`;

    if (renderIfValid) {
      const ok = await renderMermaidSvg(code);
      if (ok) {
        els.graphStatsBadge.hidden = false;
        els.graphStatsBadge.textContent = `${report.node_count} node • ${report.edge_count} edge`;
        els.validBadge.hidden = false;
        els.validBadge.textContent = "Edit Manual Valid ✓";
        switchTab("visual");
        showToast("Diagram Mermaid diperbarui!");
      }
    }
  } catch (err) {
    els.mermaidFeedback.classList.add("err");
    els.mermaidFeedback.textContent = `Gagal memvalidasi: ${err.message}`;
  }
}

// Live IR JSON Editor: Validate & Render from IR
async function handleRenderFromIr() {
  els.irFeedback.hidden = false;
  els.irFeedback.className = "editor-feedback";

  let parsed;
  try {
    parsed = JSON.parse(els.irJsonEditor.value);
  } catch (err) {
    els.irFeedback.classList.add("err");
    els.irFeedback.textContent = `JSON tidak valid: ${err.message}`;
    return;
  }

  try {
    const res = await fetch("/api/v1/mermaid/render-from-ir", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        flowchart_ir: parsed,
        direction: els.directionSelect.value,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      els.irFeedback.classList.add("err");
      els.irFeedback.textContent = `[${data.error_code || "ERROR"}] ${data.message}`;
      return;
    }

    state.flowchartIr = data.flowchart_ir;
    els.irJsonEditor.value = JSON.stringify(data.flowchart_ir, null, 2);
    renderInfoNotes(data.flowchart_ir?.info_notes || []);
    els.irFeedback.classList.add("ok");
    els.irFeedback.textContent = "IR JSON lolos validasi graf & berhasil dirender ulang menjadi Mermaid.";

    const ok = await renderFlowchartFromCurrentIr(data.mermaid_code);
    if (ok) {
      switchTab("visual");
      showToast("Flowchart dirender ulang dari IR JSON!");
    }
  } catch (err) {
    els.irFeedback.classList.add("err");
    els.irFeedback.textContent = `Gagal menghubungi server: ${err.message}`;
  }
}

// Export Functions
function handleCopyMermaid() {
  if (!state.mermaidCode) return;
  navigator.clipboard.writeText(state.mermaidCode).then(
    () => showToast("Kode Mermaid disalin ke clipboard."),
    () => showToast("Gagal menyalin ke clipboard.")
  );
}

function handleExportMmd() {
  if (!state.mermaidCode) return;
  const fname = `${slugifyFilename(els.sopTitleInput.value)}.mmd`;
  triggerDownload(new Blob([state.mermaidCode], { type: "text/plain;charset=utf-8" }), fname);
}

function handleExportJson() {
  if (!state.flowchartIr) return;
  const fname = `${slugifyFilename(els.sopTitleInput.value)}.ir.json`;
  triggerDownload(
    new Blob([JSON.stringify(state.flowchartIr, null, 2)], {
      type: "application/json;charset=utf-8",
    }),
    fname
  );
}

function handleExportSvg() {
  if (!state.svgMarkup) return;
  const fname = `${slugifyFilename(els.sopTitleInput.value)}.svg`;
  triggerDownload(new Blob([state.svgMarkup], { type: "image/svg+xml;charset=utf-8" }), fname);
}

function handleExportPng() {
  const svgEl = els.diagramStage.querySelector("svg");
  if (!svgEl) return;

  const palette = DIAGRAM_THEMES[state.diagramTheme] || DIAGRAM_THEMES.corporate;
  const viewBox = svgEl.getAttribute("viewBox");
  const bbox = svgEl.getBoundingClientRect();
  let width = Math.ceil(bbox.width / state.zoom) || 960;
  let height = Math.ceil(bbox.height / state.zoom) || 720;

  if (viewBox) {
    const parts = viewBox.split(/[\s,]+/).map(Number);
    if (parts.length === 4 && parts[2] > 0 && parts[3] > 0) {
      width = Math.ceil(parts[2]);
      height = Math.ceil(parts[3]);
    }
  }

  const clone = svgEl.cloneNode(true);
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", String(width));
  clone.setAttribute("height", String(height));

  const svgData = new XMLSerializer().serializeToString(clone);
  const svgBase64 = btoa(unescape(encodeURIComponent(svgData)));
  const img = new Image();
  img.onload = () => {
    const scale = 2.5;
    const pad = 40;
    const title = els.sopTitleInput.value.trim();
    const headerHeight = title ? 44 : 0;
    const canvas = document.createElement("canvas");
    canvas.width = (width + pad * 2) * scale;
    canvas.height = (height + pad * 2 + headerHeight) * scale;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = palette.exportBg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.scale(scale, scale);

    if (title) {
      ctx.fillStyle = state.diagramTheme === "dark" ? "#f8fafc" : "#0f172a";
      ctx.font = "700 18px Inter, Segoe UI, Arial, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(title, (width + pad * 2) / 2, pad + 18);
    }

    ctx.drawImage(img, pad, pad + headerHeight, width, height);

    canvas.toBlob((blob) => {
      if (!blob) {
        showToast("Gagal mengekspor PNG.");
        return;
      }
      const fname = `${slugifyFilename(els.sopTitleInput.value)}.png`;
      triggerDownload(blob, fname);
      showToast("Diagram PNG resolusi tinggi berhasil diunduh.");
    }, "image/png");
  };
  img.onerror = () => {
    showToast("Gagal mengonversi SVG ke PNG. Gunakan ekspor SVG sebagai alternatif.");
  };
  img.src = `data:image/svg+xml;base64,${svgBase64}`;
}

// Load Genuine Hugging Face Datasets Overview & Samples
async function loadDatasetsOverview() {
  try {
    const res = await fetch("/api/v1/datasets");
    if (!res.ok) return;
    const data = await res.json();
    const hfList = data.external_huggingface_datasets || [];
    const evalMap = data.hf_external_evaluation?.datasets || {};

    const totalDownloaded = hfList.reduce((acc, d) => acc + (d.records_downloaded || 0), 0);
    if (els.datasetCountBadge && totalDownloaded > 0) {
      els.datasetCountBadge.textContent = String(totalDownloaded);
    }

    if (!els.datasetCardsGrid) return;
    els.datasetCardsGrid.innerHTML = "";
    hfList.forEach((ds) => {
      const ev =
        evalMap[ds.id] ||
        evalMap[`${ds.id} (${ds.config || ""}, ${ds.records_downloaded || ""})`] ||
        null;
      let metricLine = `${(ds.records_downloaded || 0).toLocaleString("id-ID")} data tersimpan`;
      if (ds.total_records_on_hub && ds.total_records_on_hub > ds.records_downloaded) {
        metricLine += ` / ${ds.total_records_on_hub.toLocaleString("id-ID")} di Hub`;
      }
      if (ev && ev.mermaid_valid_rate !== undefined) {
        metricLine += ` • ${(ev.mermaid_valid_rate * 100).toFixed(1)}% Valid`;
      } else if (ev && ev.validator_accepted_rate !== undefined) {
        metricLine += ` • ${(ev.validator_accepted_rate * 100).toFixed(1)}% Valid`;
      }

      const card = document.createElement("div");
      card.className = "dataset-card";
      card.innerHTML = `
        <div class="dataset-card-top">
          <span class="dataset-tag">Hugging Face • Asli</span>
          <a href="${escapeHtml(ds.url)}" target="_blank" rel="noopener">Buka Hub &nearr;</a>
        </div>
        <h4>${escapeHtml(ds.id)}${ds.config ? ` (${escapeHtml(ds.config)})` : ""}</h4>
        <p>${escapeHtml(ds.type || "")}</p>
        <div class="dataset-card-meta">${escapeHtml(metricLine)}</div>
      `;
      els.datasetCardsGrid.appendChild(card);
    });
  } catch (_err) {
    // Non-fatal
  }
}

async function loadDatasetSamples() {
  if (!els.datasetSamplesList) return;
  const source = els.datasetSourceSelect.value;
  const q = els.datasetSearchInput.value.trim();
  els.datasetBrowseStatus.textContent = "Memuat data...";

  try {
    const params = new URLSearchParams({ source, limit: "20", offset: "0" });
    if (q) params.set("q", q);
    const res = await fetch(`/api/v1/datasets/samples?${params.toString()}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    els.datasetBrowseStatus.textContent = `Menampilkan ${data.items.length} dari ${data.total} data asli (${data.meta.name})`;
    els.datasetSamplesList.innerHTML = "";

    if (!data.items.length) {
      els.datasetSamplesList.innerHTML =
        '<p class="table-empty">Tidak ada data yang cocok dengan kata kunci pencarian.</p>';
      return;
    }

    data.items.forEach((item) => {
      const card = document.createElement("div");
      card.className = "sample-card";
      card.innerHTML = `
        <div class="sample-card-header">
          <h5 class="sample-card-title">${escapeHtml(item.title)}</h5>
          <button type="button" class="btn btn-primary btn-xs">Uji ke Flowchart</button>
        </div>
        <p class="sample-card-text">${escapeHtml(item.text)}</p>
        <div class="sample-card-footer">
          <span>Split: <strong>${escapeHtml(item.split)}</strong> &bull; Sumber: ${escapeHtml(data.meta.origin)}</span>
          ${
            item.source_url
              ? `<a href="${escapeHtml(item.source_url)}" target="_blank" rel="noopener">Sumber Asli &nearr;</a>`
              : ""
          }
        </div>
      `;
      card.querySelector("button").addEventListener("click", () => {
        els.sopTitleInput.value = item.title.slice(0, 90);
        els.sopTextInput.value = item.text;
        els.presetDescription.textContent = `Data asli dari ${data.meta.name} (tanpa modifikasi).`;
        updateCharCounter();
        handleTranspile();
      });
      els.datasetSamplesList.appendChild(card);
    });
  } catch (err) {
    els.datasetBrowseStatus.textContent = "Gagal memuat sampel.";
    els.datasetSamplesList.innerHTML = `<p class="table-empty">Gagal memuat data: ${escapeHtml(err.message)}</p>`;
  }
}

// Event Listeners
els.refreshHealthBtn.addEventListener("click", checkHealth);
els.presetSelect.addEventListener("change", applySelectedPreset);
els.loadPresetBtn.addEventListener("click", applySelectedPreset);
els.sopTextInput.addEventListener("input", updateCharCounter);

els.clearInputBtn.addEventListener("click", () => {
  els.sopTitleInput.value = "";
  els.sopTextInput.value = "";
  els.presetSelect.value = "";
  els.presetDescription.textContent = "";
  updateCharCounter();
  hideAlert();
});

els.transpileBtn.addEventListener("click", handleTranspile);
els.classifyOnlyBtn.addEventListener("click", handleClassifyOnly);

els.tabBtns.forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

els.diagramThemeSelect.addEventListener("change", async () => {
  state.diagramTheme = els.diagramThemeSelect.value;
  applyViewportTheme(state.diagramTheme);
  if (state.flowchartIr) {
    await renderFlowchartFromCurrentIr(state.mermaidCode);
  } else if (state.mermaidCode) {
    await renderMermaidSvg(state.mermaidCode);
  }
});

els.toggleDirBtn.addEventListener("click", async () => {
  const nextDir = els.directionSelect.value === "TD" ? "LR" : "TD";
  els.directionSelect.value = nextDir;
  els.toggleDirBtn.textContent = `Arah: ${nextDir}`;
  if (state.mermaidCode) {
    const updated = state.mermaidCode.replace(
      /^(flowchart|graph)\s+(TD|TB|LR|RL|BT)/m,
      `$1 ${nextDir}`
    );
    if (state.flowchartIr) {
      await renderFlowchartFromCurrentIr(updated);
    } else {
      await renderMermaidSvg(updated);
    }
    showToast(
      nextDir === "LR"
        ? "Orientasi diubah ke Horizontal (LR)."
        : "Orientasi diubah ke Vertikal (TD)."
    );
  }
});

els.directionSelect.addEventListener("change", () => {
  els.toggleDirBtn.textContent = `Arah: ${els.directionSelect.value}`;
});

els.validateMermaidBtn.addEventListener("click", () =>
  handleValidateMermaid({ renderIfValid: false })
);
els.applyMermaidBtn.addEventListener("click", () =>
  handleValidateMermaid({ renderIfValid: true })
);
els.renderFromIrBtn.addEventListener("click", handleRenderFromIr);

if (els.datasetSourceSelect) {
  els.datasetSourceSelect.addEventListener("change", loadDatasetSamples);
}
if (els.datasetSearchBtn) {
  els.datasetSearchBtn.addEventListener("click", loadDatasetSamples);
}
if (els.datasetSearchInput) {
  els.datasetSearchInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      loadDatasetSamples();
    }
  });
}

els.copyMermaidBtn.addEventListener("click", handleCopyMermaid);
els.exportMmdBtn.addEventListener("click", handleExportMmd);
els.exportJsonBtn.addEventListener("click", handleExportJson);
els.exportSvgBtn.addEventListener("click", handleExportSvg);
els.exportPngBtn.addEventListener("click", handleExportPng);

// Zoom & Pan interactions
els.zoomInBtn.addEventListener("click", () => {
  state.zoom = Math.min(2.6, +(state.zoom + 0.15).toFixed(2));
  applyTransform();
});
els.zoomOutBtn.addEventListener("click", () => {
  state.zoom = Math.max(0.35, +(state.zoom - 0.15).toFixed(2));
  applyTransform();
});
els.zoomResetBtn.addEventListener("click", fitToViewport);

els.diagramViewport.addEventListener(
  "wheel",
  (e) => {
    if (els.diagramStage.hidden) return;
    e.preventDefault();
    const delta = e.deltaY < 0 ? 0.1 : -0.1;
    state.zoom = Math.min(2.6, Math.max(0.35, +(state.zoom + delta).toFixed(2)));
    applyTransform();
  },
  { passive: false }
);

els.diagramViewport.addEventListener("mousedown", (e) => {
  if (els.diagramStage.hidden) return;
  state.dragging = true;
  state.dragStartX = e.clientX - state.panX;
  state.dragStartY = e.clientY - state.panY;
});
window.addEventListener("mousemove", (e) => {
  if (!state.dragging) return;
  state.panX = e.clientX - state.dragStartX;
  state.panY = e.clientY - state.dragStartY;
  applyTransform();
});
window.addEventListener("mouseup", () => {
  state.dragging = false;
});

// Keyboard shortcut: Ctrl+Enter to transpile
els.sopTextInput.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    handleTranspile();
  }
});

// Boot
applyViewportTheme(state.diagramTheme);
updateCharCounter();
checkHealth();
loadExamples();
loadDatasetsOverview();
loadDatasetSamples();
