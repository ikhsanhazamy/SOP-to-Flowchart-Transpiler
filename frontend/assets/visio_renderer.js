/**
 * Precision Visio-Grade Orthogonal SVG Flowchart Renderer.
 * Renders a validated FlowchartIR JSON directly into crisp, strictly 90-degree
 * orthogonal SVG diagrams with true Visio/BPMN proportions (wide 2:1 diamonds,
 * uniform process cards, clean right-gutter loop routing, zero slanted lines).
 */

const SVG_NS = "http://www.w3.org/2000/svg";

export const VISIO_THEMES = {
  visio: {
    canvasBg: "#ffffff",
    lineColor: "#000000",
    labelText: "#000000",
    labelHalo: "#ffffff",
    useGradient: true,
    useEdgePills: false,
    shadowOpacity: 0.22,
    start: { fill: "#4a8fd4", stroke: "#2b6cb0", text: "#ffffff" },
    end: { fill: "#3c80c4", stroke: "#1f5a96", text: "#ffffff" },
    process: { fill: "#4f93d4", stroke: "#2d6ea8", text: "#ffffff" },
    decision: { fill: "#4588cb", stroke: "#245d96", text: "#ffffff" },
  },
  corporate: {
    canvasBg: "#ffffff",
    lineColor: "#334155",
    labelText: "#0f172a",
    labelHalo: "#ffffff",
    useGradient: false,
    useEdgePills: true,
    shadowOpacity: 0.1,
    start: { fill: "#10b981", stroke: "#047857", text: "#ffffff" },
    end: { fill: "#e11d48", stroke: "#9f1239", text: "#ffffff" },
    process: { fill: "#ffffff", stroke: "#2563eb", text: "#0f172a" },
    decision: { fill: "#fffbeb", stroke: "#d97706", text: "#78350f" },
    edgeYes: { fill: "#dcfce7", stroke: "#16a34a", text: "#166534" },
    edgeNo: { fill: "#fee2e2", stroke: "#dc2626", text: "#991b1b" },
    edgeNeutral: { fill: "#f1f5f9", stroke: "#94a3b8", text: "#334155" },
  },
  dark: {
    canvasBg: "#0f172a",
    lineColor: "#94a3b8",
    labelText: "#f1f5f9",
    labelHalo: "#0f172a",
    useGradient: false,
    useEdgePills: true,
    shadowOpacity: 0.45,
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
    lineColor: "#0f172a",
    labelText: "#0f172a",
    labelHalo: "#ffffff",
    useGradient: false,
    useEdgePills: false,
    shadowOpacity: 0.06,
    start: { fill: "#0f172a", stroke: "#0f172a", text: "#ffffff" },
    end: { fill: "#0f172a", stroke: "#0f172a", text: "#ffffff" },
    process: { fill: "#ffffff", stroke: "#0f172a", text: "#0f172a" },
    decision: { fill: "#f8fafc", stroke: "#0f172a", text: "#0f172a" },
  },
};

function wrapLines(text, maxChars) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (!clean) return [""];
  const words = clean.split(" ");
  const lines = [];
  let cur = "";
  for (const w of words) {
    if (!cur) {
      cur = w;
    } else if ((cur + " " + w).length <= maxChars) {
      cur += " " + w;
    } else {
      lines.push(cur);
      cur = w;
    }
  }
  if (cur) lines.push(cur);
  return lines;
}

function measureNode(node) {
  if (node.type === "start" || node.type === "end") {
    const lines = wrapLines(node.label, 18);
    const maxLen = Math.max(...lines.map((l) => l.length), 6);
    const w = Math.max(132, Math.min(200, maxLen * 8.5 + 44));
    const h = Math.max(44, 22 + lines.length * 18);
    return { w, h, lines };
  }
  if (node.type === "decision") {
    // True Visio sleek wide diamond (approx 2.1 : 1 width-to-height ratio)
    const lines = wrapLines(node.label, 19);
    const maxLen = Math.max(...lines.map((l) => l.length), 10);
    const w = Math.max(210, Math.min(270, maxLen * 8.4 + 78));
    const h = Math.max(88, 46 + lines.length * 19);
    return { w, h, lines };
  }
  // Process box: uniform enterprise width for clean column alignment
  const lines = wrapLines(node.label, 27);
  const w = 236;
  const h = Math.max(58, 26 + lines.length * 19);
  return { w, h, lines };
}

function isNegativeLabel(label) {
  return /^(tidak|bukan|salah|rusak|gagal|ditolak|tolak|belum|habis|kurang)/i.test(
    String(label || "").trim()
  );
}

function isPositiveLabel(label) {
  return /^(ya|iya|benar|sesuai|lengkap|normal|baik|valid|berhasil|disetujui|setuju|lulus)/i.test(
    String(label || "").trim()
  );
}

/**
 * Compute clean orthogonal grid layout (ranks & lanes) for a FlowchartIR.
 */
function computeLayout(ir, direction) {
  const isLR = direction === "LR" || direction === "RL";
  const nodeMap = new Map();
  const outEdges = new Map();
  const inEdges = new Map();

  for (const n of ir.nodes) {
    const dims = measureNode(n);
    nodeMap.set(n.id, { ...n, ...dims, rank: 0, lane: 0 });
    outEdges.set(n.id, []);
    inEdges.set(n.id, []);
  }

  for (const e of ir.edges) {
    if (nodeMap.has(e.source) && nodeMap.has(e.target)) {
      outEdges.get(e.source).push(e);
      inEdges.get(e.target).push(e);
    }
  }

  const startNode = ir.nodes.find((n) => n.type === "start") || ir.nodes[0];
  const endNodes = new Set(ir.nodes.filter((n) => n.type === "end").map((n) => n.id));

  // 1. Identify back-edges (cycles/loops) via DFS from start
  const visited = new Set();
  const inStack = new Set();
  const backEdgeSet = new Set();

  function dfs(u) {
    visited.add(u);
    inStack.add(u);
    // Prioritize positive / non-negative outgoing edges first so main flow stays primary
    const edges = [...(outEdges.get(u) || [])].sort((a, b) => {
      const aNeg = isNegativeLabel(a.condition) ? 1 : 0;
      const bNeg = isNegativeLabel(b.condition) ? 1 : 0;
      return aNeg - bNeg;
    });
    for (const e of edges) {
      if (inStack.has(e.target)) {
        backEdgeSet.add(e);
      } else if (!visited.has(e.target)) {
        dfs(e.target);
      }
    }
    inStack.delete(u);
  }
  if (startNode) dfs(startNode.id);

  // 2. Topological longest-path rank assignment on the forward DAG
  const fwdOut = new Map();
  const fwdInDeg = new Map();
  for (const id of nodeMap.keys()) {
    fwdOut.set(id, []);
    fwdInDeg.set(id, 0);
  }
  for (const e of ir.edges) {
    if (backEdgeSet.has(e) || !nodeMap.has(e.source) || !nodeMap.has(e.target)) continue;
    fwdOut.get(e.source).push(e);
    fwdInDeg.set(e.target, fwdInDeg.get(e.target) + 1);
  }

  const queue = [];
  for (const [id, deg] of fwdInDeg.entries()) {
    if (deg === 0) queue.push(id);
  }
  const topoOrder = [];
  while (queue.length) {
    const u = queue.shift();
    topoOrder.push(u);
    const uRank = nodeMap.get(u).rank;
    for (const e of fwdOut.get(u)) {
      const vNode = nodeMap.get(e.target);
      if (vNode.rank < uRank + 1) vNode.rank = uRank + 1;
      fwdInDeg.set(e.target, fwdInDeg.get(e.target) - 1);
      if (fwdInDeg.get(e.target) === 0) queue.push(e.target);
    }
  }
  // Ensure end node(s) sit at the very bottom/final rank
  const maxNonEndRank = Math.max(
    0,
    ...[...nodeMap.values()].filter((n) => !endNodes.has(n.id)).map((n) => n.rank)
  );
  for (const endId of endNodes) {
    const en = nodeMap.get(endId);
    if (en) en.rank = Math.max(en.rank, maxNonEndRank + 1);
  }

  // 3. Smart Lane Assignment (keeps main flow centered at lane 0, side/loop branches cleanly offset)
  const laneAssigned = new Set();
  if (startNode) {
    nodeMap.get(startNode.id).lane = 0;
    laneAssigned.add(startNode.id);
  }

  // Helper: detect if a branch leads directly to a back-edge loop without reaching end directly
  function branchLoopsBack(nodeId) {
    const seen = new Set();
    let cur = nodeId;
    for (let step = 0; step < 6 && cur && !seen.has(cur); step++) {
      seen.add(cur);
      const outs = outEdges.get(cur) || [];
      if (outs.some((e) => backEdgeSet.has(e))) return true;
      if (outs.length !== 1 || endNodes.has(cur)) return false;
      cur = outs[0].target;
    }
    return false;
  }

  for (const u of topoOrder) {
    const uNode = nodeMap.get(u);
    const outs = fwdOut.get(u) || [];
    if (outs.length === 1) {
      const vId = outs[0].target;
      if (!laneAssigned.has(vId)) {
        nodeMap.get(vId).lane = endNodes.has(vId) ? 0 : uNode.lane;
        laneAssigned.add(vId);
      }
    } else if (outs.length >= 2) {
      // Check if one branch is a side/loop branch and the other continues main spine
      const sorted = [...outs].sort((a, b) => {
        const aScore = (isNegativeLabel(a.condition) ? 2 : 0) + (branchLoopsBack(a.target) ? 1 : 0);
        const bScore = (isNegativeLabel(b.condition) ? 2 : 0) + (branchLoopsBack(b.target) ? 1 : 0);
        return aScore - bScore;
      });

      const hasLoopBranch = sorted.some((e) => branchLoopsBack(e.target));
      if (outs.length === 2 && !hasLoopBranch) {
        // Symmetric dual-branch split (e.g. Approved left, Rejected right -> both merge to End)
        const leftTarget = sorted[0].target;
        const rightTarget = sorted[1].target;
        if (!laneAssigned.has(leftTarget) && !endNodes.has(leftTarget)) {
          nodeMap.get(leftTarget).lane = uNode.lane - 0.72;
          laneAssigned.add(leftTarget);
        }
        if (!laneAssigned.has(rightTarget) && !endNodes.has(rightTarget)) {
          nodeMap.get(rightTarget).lane = uNode.lane + 0.72;
          laneAssigned.add(rightTarget);
        }
      } else {
        // Keep primary branch straight on current lane; push secondary/loop branches to +1, +2
        sorted.forEach((e, idx) => {
          const vId = e.target;
          if (!laneAssigned.has(vId)) {
            nodeMap.get(vId).lane = endNodes.has(vId) ? 0 : uNode.lane + idx;
            laneAssigned.add(vId);
          }
        });
      }
    }
  }

  // Center end nodes at lane 0
  for (const endId of endNodes) {
    nodeMap.get(endId).lane = 0;
  }

  // Resolve any same-rank lane collisions cleanly
  const byRank = new Map();
  for (const n of nodeMap.values()) {
    if (!byRank.has(n.rank)) byRank.set(n.rank, []);
    byRank.get(n.rank).push(n);
  }
  for (const group of byRank.values()) {
    group.sort((a, b) => a.lane - b.lane);
    for (let i = 1; i < group.length; i++) {
      if (group[i].lane - group[i - 1].lane < 1.0) {
        group[i].lane = group[i - 1].lane + 1.05;
      }
    }
  }

  // 4. Convert (rank, lane) -> exact pixel coordinates (cx, cy)
  const ranks = [...byRank.keys()].sort((a, b) => a - b);
  const rankGap = isLR ? 105 : 74;
  const laneStep = isLR ? 156 : 292;

  const rankCenterPos = new Map();
  let cursor = 0;
  for (const r of ranks) {
    const group = byRank.get(r);
    const maxSpan = Math.max(...group.map((n) => (isLR ? n.w : n.h)));
    rankCenterPos.set(r, cursor + maxSpan / 2);
    cursor += maxSpan + rankGap;
  }

  for (const n of nodeMap.values()) {
    if (isLR) {
      n.cx = rankCenterPos.get(n.rank);
      n.cy = n.lane * laneStep;
    } else {
      n.cx = n.lane * laneStep;
      n.cy = rankCenterPos.get(n.rank);
    }
  }

  // Normalize all coordinates to start comfortably with generous margin
  const padX = 72;
  const padY = 56;
  const minX = Math.min(...[...nodeMap.values()].map((n) => n.cx - n.w / 2));
  const minY = Math.min(...[...nodeMap.values()].map((n) => n.cy - n.h / 2));
  for (const n of nodeMap.values()) {
    n.cx = Math.round(n.cx - minX + padX);
    n.cy = Math.round(n.cy - minY + padY);
  }

  const maxRight = Math.max(...[...nodeMap.values()].map((n) => n.cx + n.w / 2));
  const maxBottom = Math.max(...[...nodeMap.values()].map((n) => n.cy + n.h / 2));

  return {
    nodeMap,
    backEdgeSet,
    isLR,
    maxRight,
    maxBottom,
    padX,
    padY,
  };
}

function el(tag, attrs = {}) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    node.setAttribute(k, String(v));
  }
  return node;
}

/**
 * Build strictly 90-degree orthogonal SVG path and optimal label placement for an edge.
 */
function routeOrthogonalEdge(edge, layout, backEdgeIndex) {
  const { nodeMap, backEdgeSet, isLR, maxRight, maxBottom } = layout;
  const src = nodeMap.get(edge.source);
  const tgt = nodeMap.get(edge.target);
  const isBack = backEdgeSet.has(edge);

  if (!isLR) {
    // VERTICAL (Top-Down) STRICT ORTHOGONAL ROUTING
    const sTop = src.cy - src.h / 2;
    const sBot = src.cy + src.h / 2;
    const sLeft = src.cx - src.w / 2;
    const sRight = src.cx + src.w / 2;
    const tTop = tgt.cy - tgt.h / 2;
    const tRight = tgt.cx + tgt.w / 2;

    if (isBack) {
      // Dedicated right-side outer return channel -> straight up -> into right side of target
      const gutterX = Math.round(maxRight + 46 + backEdgeIndex * 28);
      const hasRightNeighbor = [...nodeMap.values()].some(
        (other) => other.id !== tgt.id && other.rank === tgt.rank && other.cx > tgt.cx
      );
      const d = hasRightNeighbor
        ? `M ${sRight} ${src.cy} H ${gutterX} V ${tTop - 24} H ${tgt.cx} V ${tTop - 2}`
        : `M ${sRight} ${src.cy} H ${gutterX} V ${tgt.cy} H ${tRight + 2}`;
      const labelPos = { x: (sRight + gutterX) / 2, y: src.cy - 10 };
      return { d, labelPos, maxExtentX: gutterX + 36, maxExtentY: Math.max(sBot, tgt.cy) };
    }

    // Same column -> straight vertical line
    if (Math.abs(src.cx - tgt.cx) < 6) {
      const d = `M ${src.cx} ${sBot} V ${tTop - 2}`;
      const labelPos = { x: src.cx + 28, y: (sBot + tTop) / 2 };
      return { d, labelPos, maxExtentX: sRight, maxExtentY: tTop };
    }

    // Decision node branching horizontally out of its exact Left or Right diamond tip
    if (src.type === "decision") {
      if (tgt.cx > src.cx) {
        const d = `M ${sRight} ${src.cy} H ${tgt.cx} V ${tTop - 2}`;
        const labelPos = { x: sRight + Math.min(44, (tgt.cx - sRight) * 0.45), y: src.cy - 11 };
        return { d, labelPos, maxExtentX: tgt.cx + tgt.w / 2, maxExtentY: tTop };
      } else {
        const d = `M ${sLeft} ${src.cy} H ${tgt.cx} V ${tTop - 2}`;
        const labelPos = { x: sLeft - Math.min(44, (sLeft - tgt.cx) * 0.45), y: src.cy - 11 };
        return { d, labelPos, maxExtentX: sRight, maxExtentY: tTop };
      }
    }

    // Standard step elbow (e.g., side branches converging into centered Selesai node)
    const midY = Math.round(tTop - 30);
    const d = `M ${src.cx} ${sBot} V ${midY} H ${tgt.cx} V ${tTop - 2}`;
    const labelPos = { x: (src.cx + tgt.cx) / 2, y: midY - 10 };
    return { d, labelPos, maxExtentX: Math.max(sRight, tgt.cx), maxExtentY: tTop };
  } else {
    // HORIZONTAL (Left-Right) STRICT ORTHOGONAL ROUTING (like Visio e-commerce reference!)
    const sRight = src.cx + src.w / 2;
    const sBot = src.cy + src.h / 2;
    const sTop = src.cy - src.h / 2;
    const tLeft = tgt.cx - tgt.w / 2;
    const tBot = tgt.cy + tgt.h / 2;

    if (isBack) {
      // Dedicated bottom return channel -> straight left -> straight up into bottom of target
      const gutterY = Math.round(maxBottom + 44 + backEdgeIndex * 26);
      const d = `M ${src.cx} ${sBot} V ${gutterY} H ${tgt.cx} V ${tBot + 2}`;
      const labelPos = { x: (src.cx + tgt.cx) / 2, y: gutterY - 10 };
      return { d, labelPos, maxExtentX: sRight, maxExtentY: gutterY + 32 };
    }

    // Same row -> straight horizontal arrow
    if (Math.abs(src.cy - tgt.cy) < 6) {
      const d = `M ${sRight} ${src.cy} H ${tLeft - 2}`;
      const labelPos = { x: (sRight + tLeft) / 2, y: src.cy - 12 };
      return { d, labelPos, maxExtentX: tLeft, maxExtentY: sBot };
    }

    // Decision node branching out of its exact Bottom or Top diamond tip
    if (src.type === "decision") {
      if (tgt.cy > src.cy) {
        const d = `M ${src.cx} ${sBot} V ${tgt.cy} H ${tLeft - 2}`;
        const labelPos = { x: src.cx + 34, y: sBot + Math.min(34, (tgt.cy - sBot) * 0.45) };
        return { d, labelPos, maxExtentX: tLeft, maxExtentY: tgt.cy + tgt.h / 2 };
      } else {
        const d = `M ${src.cx} ${sTop} V ${tgt.cy} H ${tLeft - 2}`;
        const labelPos = { x: src.cx + 34, y: sTop - Math.min(28, (sTop - tgt.cy) * 0.45) };
        return { d, labelPos, maxExtentX: tLeft, maxExtentY: sBot };
      }
    }

    // Standard step elbow converging into next horizontal rank
    const midX = Math.round(tLeft - 38);
    const d = `M ${sRight} ${src.cy} H ${midX} V ${tgt.cy} H ${tLeft - 2}`;
    const labelPos = { x: midX, y: (src.cy + tgt.cy) / 2 };
    return { d, labelPos, maxExtentX: tLeft, maxExtentY: Math.max(sBot, tgt.cy) };
  }
}

/**
 * Render a validated FlowchartIR into a crisp, self-contained Visio-grade SVG element.
 */
export function renderVisioFlowchartSvg(ir, { direction = "TD", theme = "visio" } = {}) {
  const palette = VISIO_THEMES[theme] || VISIO_THEMES.visio;
  const layout = computeLayout(ir, direction);

  // Route all edges first to determine exact bounding box including loop gutters
  let maxW = layout.maxRight + layout.padX;
  let maxH = layout.maxBottom + layout.padY;
  const routedEdges = [];
  let backIdx = 0;

  for (const edge of ir.edges) {
    if (!layout.nodeMap.has(edge.source) || !layout.nodeMap.has(edge.target)) continue;
    const isBack = layout.backEdgeSet.has(edge);
    const routed = routeOrthogonalEdge(edge, layout, isBack ? backIdx++ : 0);
    routedEdges.push({ edge, ...routed });
    maxW = Math.max(maxW, routed.maxExtentX + 44);
    maxH = Math.max(maxH, routed.maxExtentY + 44);
  }

  const width = Math.ceil(maxW);
  const height = Math.ceil(maxH);

  const svg = el("svg", {
    xmlns: SVG_NS,
    viewBox: `0 0 ${width} ${height}`,
    width,
    height,
    class: "visio-flowchart-svg",
  });
  svg.style.fontFamily = "'Segoe UI', Inter, Arial, sans-serif";

  // Defs: crisp arrowhead marker, realistic Visio drop shadow, smooth blue 3D gradients
  const defs = el("defs");

  const marker = el("marker", {
    id: "visioArrow",
    viewBox: "0 0 10 10",
    refX: "8.5",
    refY: "5",
    markerWidth: "7",
    markerHeight: "7",
    orient: "auto-start-reverse",
  });
  marker.appendChild(el("path", { d: "M 0 1 L 9 5 L 0 9 z", fill: palette.lineColor }));
  defs.appendChild(marker);

  const shadow = el("filter", {
    id: "visioShadow",
    x: "-16%",
    y: "-16%",
    width: "136%",
    height: "145%",
  });
  shadow.appendChild(
    el("feDropShadow", {
      dx: "0",
      dy: "4",
      stdDeviation: "3.5",
      "flood-color": "#0f172a",
      "flood-opacity": palette.shadowOpacity,
    })
  );
  defs.appendChild(shadow);

  if (palette.useGradient) {
    const blueGrad = el("linearGradient", {
      id: "visioBlueGrad",
      x1: "0%",
      y1: "0%",
      x2: "0%",
      y2: "100%",
    });
    blueGrad.appendChild(el("stop", { offset: "0%", "stop-color": "#64a4de" }));
    blueGrad.appendChild(el("stop", { offset: "55%", "stop-color": "#4889cc" }));
    blueGrad.appendChild(el("stop", { offset: "100%", "stop-color": "#3473b6" }));
    defs.appendChild(blueGrad);

    const decGrad = el("linearGradient", {
      id: "visioDiamondGrad",
      x1: "0%",
      y1: "0%",
      x2: "0%",
      y2: "100%",
    });
    decGrad.appendChild(el("stop", { offset: "0%", "stop-color": "#5d9ed9" }));
    decGrad.appendChild(el("stop", { offset: "100%", "stop-color": "#2f6da9" }));
    defs.appendChild(decGrad);
  }
  svg.appendChild(defs);

  // Explicit clean paper background rect inside SVG (prevents dark-mode inversion & ensures crisp export)
  svg.appendChild(
    el("rect", {
      x: 0,
      y: 0,
      width,
      height,
      fill: palette.canvasBg,
      rx: 8,
    })
  );

  // Layer 1: Orthogonal connector lines
  const edgeLayer = el("g", { class: "visio-edges" });
  for (const item of routedEdges) {
    const pathEl = el("path", {
      class: theme === "dark" ? "visio-edge-path-dark" : "visio-edge-path",
      d: item.d,
      fill: "none",
      stroke: palette.lineColor,
      "stroke-width": palette.useGradient ? "2" : "1.9",
      "stroke-linejoin": "round",
      "marker-end": "url(#visioArrow)",
    });
    pathEl.style.stroke = palette.lineColor;
    edgeLayer.appendChild(pathEl);
  }
  svg.appendChild(edgeLayer);

  // Layer 2: Crisp Flowchart Nodes (Start/End Stadium, Process Card, Wide 2:1 Decision Diamond)
  const nodeLayer = el("g", { class: "visio-nodes" });
  for (const n of layout.nodeMap.values()) {
    const group = el("g", { class: `visio-node node-${n.type}`, filter: "url(#visioShadow)" });
    const style = palette[n.type] || palette.process;
    const fill = palette.useGradient
      ? n.type === "decision"
        ? "url(#visioDiamondGrad)"
        : "url(#visioBlueGrad)"
      : style.fill;
    const strokeW = palette.useGradient ? "1.1" : "1.9";

    if (n.type === "start" || n.type === "end") {
      group.appendChild(
        el("rect", {
          x: n.cx - n.w / 2,
          y: n.cy - n.h / 2,
          width: n.w,
          height: n.h,
          rx: n.h / 2,
          ry: n.h / 2,
          fill,
          stroke: style.stroke,
          "stroke-width": strokeW,
        })
      );
    } else if (n.type === "decision") {
      const pts = [
        `${n.cx},${n.cy - n.h / 2}`,
        `${n.cx + n.w / 2},${n.cy}`,
        `${n.cx},${n.cy + n.h / 2}`,
        `${n.cx - n.w / 2},${n.cy}`,
      ].join(" ");
      group.appendChild(
        el("polygon", {
          points: pts,
          fill,
          stroke: style.stroke,
          "stroke-width": strokeW,
          "stroke-linejoin": "round",
        })
      );
    } else {
      group.appendChild(
        el("rect", {
          x: n.cx - n.w / 2,
          y: n.cy - n.h / 2,
          width: n.w,
          height: n.h,
          rx: palette.useGradient ? 3 : 9,
          ry: palette.useGradient ? 3 : 9,
          fill,
          stroke: style.stroke,
          "stroke-width": strokeW,
        })
      );
    }

    // Centered multi-line text
    const lineHeight = 18.5;
    const startY = n.cy - ((n.lines.length - 1) * lineHeight) / 2;
    const textEl = el("text", {
      x: n.cx,
      y: startY,
      fill: style.text,
      "font-size": n.type === "start" || n.type === "end" ? "13.5" : "13",
      "font-weight": n.type === "process" ? "500" : "600",
      "text-anchor": "middle",
      "dominant-baseline": "central",
    });

    n.lines.forEach((lineText, idx) => {
      const tspan = el("tspan", {
        x: n.cx,
        dy: idx === 0 ? "0" : String(lineHeight),
      });
      tspan.textContent = lineText;
      textEl.appendChild(tspan);
    });
    group.appendChild(textEl);
    nodeLayer.appendChild(group);
  }
  svg.appendChild(nodeLayer);

  // Layer 3: Edge Condition Labels (crisp Visio clean labels or Corporate color-coded pills)
  const labelLayer = el("g", { class: "visio-edge-labels" });
  for (const item of routedEdges) {
    const cond = item.edge.condition;
    if (!cond) continue;
    const { x, y } = item.labelPos;
    const approxW = Math.max(36, cond.length * 7.6 + 18);
    const approxH = 22;

    if (palette.useEdgePills) {
      let badge = palette.edgeNeutral;
      if (isPositiveLabel(cond)) badge = palette.edgeYes;
      else if (isNegativeLabel(cond)) badge = palette.edgeNo;

      labelLayer.appendChild(
        el("rect", {
          x: x - approxW / 2,
          y: y - approxH / 2,
          width: approxW,
          height: approxH,
          rx: 11,
          fill: badge.fill,
          stroke: badge.stroke,
          "stroke-width": "1.3",
        })
      );
      const t = el("text", {
        x,
        y,
        fill: badge.text,
        "font-size": "12",
        "font-weight": "700",
        "text-anchor": "middle",
        "dominant-baseline": "central",
      });
      t.textContent = cond;
      labelLayer.appendChild(t);
    } else {
      // Visio / Academic clean text with soft canvas-colored halo (zero clunky gray boxes)
      labelLayer.appendChild(
        el("rect", {
          x: x - approxW / 2 + 2,
          y: y - approxH / 2 + 1,
          width: approxW - 4,
          height: approxH - 2,
          rx: 4,
          fill: palette.labelHalo,
          "fill-opacity": "0.92",
        })
      );
      const t = el("text", {
        class: theme === "dark" ? "visio-edge-label-dark" : "visio-edge-label-text",
        x,
        y,
        fill: palette.labelText,
        "font-size": "13",
        "font-weight": "700",
        "text-anchor": "middle",
        "dominant-baseline": "central",
      });
      t.style.fill = palette.labelText;
      t.textContent = cond;
      labelLayer.appendChild(t);
    }
  }
  svg.appendChild(labelLayer);

  return svg;
}
