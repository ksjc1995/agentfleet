const byId = (id) => document.getElementById(id);
const states = {
  blocked: "Blocked",
  shell: "Shell",
  error: "Error",
  asks: "Needs input",
  working: "Working",
  report: "Report",
  idle: "Idle",
  recent: "Recent",
  unknown: "Unknown",
};
const icons = {
  list: "0000000010111111000000001011111100000000101111110000000000000000",
  search: "0011100001000100100000101000001010000010010001000011111000000011",
  planet: "0000001100011110001101010110001111000110101011000111100011000000",
  target: "0011110001000010100110011011110110111101100110010100001000111100",
  left: "0000100000011000001100000110000001100000001100000001100000001000",
  right: "0001000000011000000011000000011000000110000011000001100000010000",
  down: "0000000000000000110000110110011000111100000110000000000000000000",
  lock: "0011110001100110010000101111111111100111111001111111111100000000",
  ships: "0001100000111100001001000110011001111111110110111001100100011000",
  radio: "1000000100100101010000100101101001011010010000101010010010000001",
  file: "0111110001000110011111100100001001111010010000100111111000000000",
  expand: "1110011110000001100000010000000000000000100000011000000111100111",
  collapse: "0010010000100100111001110000000000000000111001110010010000100100",
  pause: "0000000001100110011001100110011001100110011001100110011000000000",
  play: "0100000001110000011111000111111001111110011111000111000001000000",
  folder: "0000000011100000100111111111111110000001100000011111111100000000",
};
function icon(parent, name) {
  parent.replaceChildren();
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("width", "16");
  svg.setAttribute("height", "16");
  svg.setAttribute("viewBox", "0 0 8 8");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("fill", "currentColor");
  path.setAttribute(
    "d",
    [...icons[name]]
      .map((bit, i) => (bit === "1" ? "M" + (i % 8) + " " + Math.floor(i / 8) + "h1v1h-1z" : ""))
      .join(""),
  );
  svg.append(path);
  parent.append(svg);
}
for (const el of document.querySelectorAll("[data-icon]")) icon(el, el.dataset.icon);

// Use a small integer grid for each sprite. The browser scales the pixels without smoothing.
function surface(parent, width, height, cls) {
  const canvas = makeElement("canvas", { width, height, class: cls, "aria-hidden": "true" }, parent);
  return canvas.getContext("2d");
}
function paint(ctx, color, x, y, w = 1, h = 1) {
  ctx.fillStyle = color;
  ctx.fillRect(Math.round(x), Math.round(y), w, h);
}
function polygon(ctx, color, points) {
  const ys = points.map((p) => p[1]);
  for (let y = Math.min(...ys); y <= Math.max(...ys); y++) {
    const cuts = [];
    points.forEach(([x1, y1], i) => {
      const [x2, y2] = points[(i + 1) % points.length];
      if ((y1 <= y && y2 > y) || (y2 <= y && y1 > y))
        cuts.push(Math.round(x1 + ((x2 - x1) * (y - y1)) / (y2 - y1)));
    });
    cuts.sort((a, b) => a - b);
    for (let i = 0; i < cuts.length; i += 2) paint(ctx, color, cuts[i], y, cuts[i + 1] - cuts[i] + 1);
  }
}
function drawShip(ctx, index) {
  const palettes = [
    ["#7cffe8", "#19cdbf", "#146591", "#ff7851"],
    ["#ffd97b", "#ff893f", "#be4455", "#73efff"],
    ["#d6aeff", "#a07aff", "#5d47bb", "#ff9c4e"],
    ["#a8ecff", "#49a4fa", "#4150a4", "#ff8d57"],
  ];
  const [light, base, shade, flame] = palettes[index % palettes.length];
  const ink = "#0a1030",
    grey = "#8496c4",
    white = "#fff9e7",
    shadow = "#424876";
  const poly = (c, ...p) => polygon(ctx, c, p);
  const wing = index % 3;
  poly(flame, [0, 25], [6, 19], [1, 20], [13, 14], [15, 20], [3, 27], [6, 24]);
  poly("#ffdf6c", [3, 24], [11, 16], [15, 20]);
  poly("#fffcd5", [7, 21], [12, 17], [14, 19]);
  poly(ink, [3, 9 - wing], [13, 8], [18, 11], [21, 21], [12, 27], [12, 20]);
  poly(base, [5, 10 - wing], [12, 10], [18, 14], [14, 17]);
  poly(light, [6, 10 - wing], [12, 10], [14, 12]);
  poly(shade, [5, 15], [11, 14], [18, 21], [12, 22]);
  poly(ink, [6, 16], [10, 13], [17, 16], [17, 21], [12, 23]);
  poly(grey, [8, 16], [11, 15], [16, 20], [12, 21]);
  poly(shadow, [8, 17], [12, 16], [16, 21], [12, 22]);
  poly(ink, [9, 14], [19, 6], [27, 3], [33, 2], [32, 8], [26, 15], [16, 21], [10, 18]);
  poly(shadow, [12, 15], [19, 8], [32, 4], [30, 10], [22, 17], [15, 20]);
  poly(grey, [11, 14], [20, 7], [31, 4], [26, 12], [16, 18]);
  poly(white, [11, 14], [20, 7], [30, 4], [28, 8], [16, 16]);
  poly(ink, [18, 11], [23, 7], [27, 7], [27, 10], [23, 13], [19, 13]);
  poly("#2a74a5", [19, 11], [23, 8], [26, 8], [25, 11], [22, 12]);
  paint(ctx, "#99faff", 22, 9, 3);
  paint(ctx, "#fbffff", 24, 8, 2);
  poly(base, [26, 5], [32, 3], [30, 8], [28, 9]);
  paint(ctx, light, 28, 5, 3);
  poly(ink, [14, 18], [24, 13], [23 + wing * 2, 19], [13 + wing, 27], [10 + wing, 27]);
  poly(shade, [16, 18], [23, 15], [22 + wing * 2, 19], [13 + wing, 25]);
  poly(base, [15, 18], [23, 15], [19 + wing, 20], [12 + wing, 25]);
  poly(light, [15, 18], [22, 15], [16, 20]);
  paint(ctx, white, 15, 17, 3);
  paint(ctx, grey, 14, 18, 2);
  paint(ctx, light, 9, 14, 4);
  paint(ctx, base, 10, 15, 4);
  if (wing === 1) {
    paint(ctx, white, 6, 8, 6);
    paint(ctx, flame, 7, 7, 3);
    paint(ctx, white, 19, 22, 4);
  }
  if (wing === 2) {
    paint(ctx, base, 15, 6, 6, 2);
    paint(ctx, light, 19, 5, 4);
    paint(ctx, base, 24, 15, 3, 3);
  }
}
drawShip(byId("logo").getContext("2d"), 0);

function noise(x, y, seed) {
  const dot = (a, b) => {
    let k = Math.imul(a, 374761393) + Math.imul(b, 668265263) + seed;
    k = Math.imul(k ^ (k >>> 13), 1274126177);
    return ((k ^ (k >>> 16)) >>> 0) / 4294967296;
  };
  const a = Math.floor(x),
    b = Math.floor(y),
    dx = x - a,
    dy = y - b;
  return (
    (dot(a, b) * (1 - dx) + dot(a + 1, b) * dx) * (1 - dy) +
    (dot(a, b + 1) * (1 - dx) + dot(a + 1, b + 1) * dx) * dy
  );
}
function sky(ctx, seed, landscape = false) {
  const { width: w, height: h } = ctx.canvas;
  const random = makeRandom(seed);
  const haze = ["#080d25", "#0d1231", "#13183b", "#201e50", "#2e2865", "#403177", "#543983", "#65468f"];
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      const band = y / h + (0.46 * x) / w;
      const d = Math.min(Math.abs(band - 1.08), Math.abs(band - 0.4));
      const n =
        noise(x / 34, y / 18, seed) * 0.55 + noise(x / 12, y / 8, seed) * 0.28 + noise(x / 4, y / 3, seed) * 0.17;
      const layer = Math.max(0, Math.min(7, Math.floor((n - 0.32 - d * 0.88 + random() * 0.08) * 13)));
      paint(ctx, haze[layer], x, y);
    }
  for (let i = 0; i < (w * h) / 164; i++) {
    const x = Math.floor(random() * w),
      y = Math.floor(random() * h);
    const c = ["#6269b6", "#929ddb", "#394879", "#94e0ff", "#ffe7cb"][i % 5];
    if (i % 22 === 0) {
      paint(ctx, "#685492", x - 1, y, 3);
      paint(ctx, "#9385d9", x, y - 2, 1, 5);
      paint(ctx, "#fffce4", x, y);
    } else paint(ctx, c, x, y);
  }
  if (!landscape) return;
  for (let y = Math.ceil(h * 0.33); y < h; y++) {
    ctx.globalAlpha = Math.min(1, (y / h - 0.33) * 1.6);
    paint(ctx, ["#784fbd", "#c762a4", "#f68d8d", "#ffcd86"][Math.min(3, Math.floor((y / h - 0.33) * 6))], 0, y, w);
  }
  ctx.globalAlpha = 1;
  const r = Math.max(6, h * 0.122);
  for (let y = -Math.floor(r); y <= r; y++) {
    const side = Math.round(Math.sqrt(r * r - y * y));
    if (y < 3 || y % 3 !== 0)
      paint(ctx, y < 0 ? "#fff0c3" : "#ffc79b", w * 0.79 - side, h * 0.59 + y, side * 2 + 1);
  }
  for (let layer = 0; layer < 3; layer++) {
    for (let x = 0; x < w; x++) {
      const wave = noise(x / 17, layer, seed) * 0.19 + noise(x / 6, layer, seed) * 0.06;
      const y = Math.floor(h * (0.72 + 0.1 * layer - wave + 0.11 * Math.sin((x / w) * Math.PI)));
      paint(ctx, ["#684681", "#3f366f", "#1a2046"][layer], x, y, 1, h - y);
      if (layer === 0 || random() > 0.6) paint(ctx, ["#d281a3", "#82558f", "#353365"][layer], x, y, 1, 1);
    }
  }
}
function drawPlanet(parent, index, radius, app) {
  const ringed = app ? app === "claude" || app === "dot" : index % 2 === 1;
  const ice = app === "codex",
    violet = app === "dot";
  const tint = violet ? "#ebaeff" : ice ? "#99d4ff" : ringed ? "#ffc184" : "#7ff5db";
  parent.style.setProperty("--planet", tint);
  const ctx = surface(parent, 116, 80, "planet");
  ctx.canvas.style.width = (radius * 116) / 30 + "px";
  const ocean = ice
    ? ["#151856", "#303076", "#4159b1", "#629ee1", "#9bdfff", "#c4f7ff"]
    : ["#142854", "#17417b", "#1261a1", "#138bbc", "#3cc7dc", "#a3f9ff"];
  const land = ice
    ? ["#302e6e", "#445391", "#718ccc", "#91beea", "#c2e9ff", "#fafcff"]
    : ["#17465c", "#12636a", "#26947e", "#45cea0", "#96e696", "#e1ffa7"];
  const gas = violet
    ? ["#361951", "#592777", "#8038ab", "#ab62d9", "#e990f4", "#ffbdde"]
    : ["#58254f", "#8c364e", "#be4c4b", "#ed774c", "#ffb257", "#ffe58e"];
  const random = makeRandom(171 + index);
  for (let y = -36; y <= 36; y++)
    for (let x = -56; x <= 56; x++) {
      let c;
      const d = Math.hypot(x, y),
        u = x / 30,
        v = y / 30,
        z = Math.sqrt(Math.max(0, 1 - u * u - v * v));
      const ring = Math.hypot(x * 0.947 - y * 0.32, (y * 0.947 + x * 0.32) * 3.9);
      if (d <= 30.2) {
        const bright = -u * 0.48 - v * 0.53 + z * 0.59;
        const shade = Math.min(5, Math.max(0, Math.floor(1.85 + bright * 3.1 + (random() - 0.5) * 0.52)));
        if (ringed) {
          const stripe = Math.floor(y + x * 0.23 + z * 5 + noise(x / 13, y / 6, 283) * 2);
          const swirls = noise(x / 18, stripe / 2, 17 + index);
          const light = Math.max(0, Math.min(5, shade + (swirls < 0.32 ? -1 : swirls > 0.72 ? 1 : 0)));
          c = gas[light];
          if (Math.abs(stripe - 2) <= 1 || stripe === -12 || stripe === 13) c = gas[Math.min(5, light + 1)];
          if (y * 0.947 + x * 0.32 > 0 && ring > 28 && ring < 40) c = gas[Math.max(0, light - 1)];
        } else {
          const a = x / (z + 0.55),
            b = y / (z + 0.55);
          const n = noise(a / 10, b / 7, 527 + index) * 0.65 + noise(a / 4, b / 3, 72) * 0.28 + random() * 0.07;
          const cloud = noise((x + z * 11) / 13, (y + z * 4) / 1.75, index + 78);
          c = (n > 0.52 ? land : ocean)[shade];
          if (cloud > 0.74 && shade > 2) c = shade === 3 ? "#67ced2" : "#d6fff1";
          if (y < -26 && shade > 2) c = "#c0ffef";
        }
        if (d > 28.5 && x + y < -5) c = violet ? "#ffdcff" : ringed ? "#ffedab" : "#9dfff1";
        if (d > 29.3 && x + y > 16) c = ringed ? "#7f3d64" : "#315183";
      } else if (d < 31.6) c = "#111632";
      if (ringed && ring > 36 && ring < 54 && (d > 30 || y * 0.947 + x * 0.32 > 0)) {
        if (ring < 40 || ring > 42)
          c = violet
            ? gas[ring < 44 ? 3 : ring < 50 ? 5 : 2]
            : ring < 39
              ? "#d47463"
              : ring < 44
                ? "#ffb26c"
                : ring < 50
                  ? "#ffe4a0"
                  : ring < 52
                    ? "#eda163"
                    : "#975069";
      }
      if (c) paint(ctx, c, 58 + x, 40 + y);
    }
}
function drawRadio(box) {
  const c = surface(box, 32, 25, "antenna");
  const dot = (x, y, w, h, color) => paint(c, color, x, y, w, h);
  const ink = "#586caa",
    face = "#abc3eb",
    glint = "#e8f0ff";
  dot(7, 22, 18, 2, ink);
  dot(10, 21, 12, 1, face);
  dot(13, 17, 6, 5, ink);
  dot(14, 17, 2, 4, face);
  polygon(c, ink, [
    [5, 6],
    [20, 19],
    [11, 19],
    [6, 15],
  ]);
  polygon(c, face, [
    [5, 5],
    [8, 6],
    [21, 18],
    [14, 17],
    [8, 13],
  ]);
  for (let i = 0; i < 13; i++) dot(6 + i, 5 + i, 2, 1, glint);
  for (let i = 0; i < 7; i++) dot(12 + i, 11 - i, 2, 1, face);
  dot(17, 4, 4, 3, "#f9b56b");
  dot(18, 4, 2, 2, "#ffe4a3");
  for (const r of [3, 6])
    for (let i = 0; i <= r; i++) {
      const y = Math.round(Math.sqrt(r * r - i * i));
      dot(19 + i, 6 - y, 1, 1, "#65ebd3");
    }
}

const shipNumbers = new Map();
const planetNumbers = new Map();
const numberFor = (ship) => shipNumbers.get(ship.session_id);
const codeFor = (ship) => "AF-" + String(numberFor(ship)).padStart(2, "0");
const groupFor = (ship) => ship.repo || "unknown";
const setTone = (el, state) => el.style.setProperty("--tone", "var(--" + state + ")");
const shipsById = new Map();
const shipFor = (id) => shipsById.get(id);
let mapVersion = "",
  layoutVersion = "",
  sourceVersion = "",
  manualSelection = false,
  detailVersion = "",
  reportVersion = "";
function drawFlag(parent, ship) {
  const flag = makeElement("span", { class: "flag" }, parent);
  setTone(flag, ship.state);
  makeElement("i", {}, flag);
  flag.append(states[ship.state]);
}
// Stop the whole orbit while the user selects a ship. Each ship keeps its distance from the next one.
const orbits = new Map();
function updateMotion() {
  const paused =
    document.body.classList.contains("paused") ||
    document.body.classList.contains("listMode") ||
    document.hidden ||
    !!document.querySelector("dialog[open]");
  byId("universe").classList.toggle("still", paused);
  for (const [region, animations] of orbits) {
    const hold = paused || !!region.querySelector(".ship:hover, .ship:focus-visible");
    region.classList.toggle("held", hold);
    for (const animation of animations) {
      if (hold && animation.playState !== "paused") animation.pause();
      if (!hold && animation.playState === "paused") animation.play();
    }
  }
}
function fly(region, button, rx, ry, phase, duration) {
  const tilt = (-16 * Math.PI) / 180;
  const positions = [],
    headings = [];
  let heading;
  for (let step = 0; step <= 96; step++) {
    const angle = phase + (step * Math.PI) / 48;
    const x = rx * Math.cos(angle),
      y = ry * Math.sin(angle);
    const dx = x * Math.cos(tilt) - y * Math.sin(tilt);
    const dy = y * Math.cos(tilt) + x * Math.sin(tilt);
    positions.push({ transform: "translate(" + dx + "px," + dy + "px)" });
    let tangent = Math.atan2(ry * Math.cos(angle), -rx * Math.sin(angle)) + tilt;
    while (heading !== undefined && tangent < heading - Math.PI) tangent += 2 * Math.PI;
    heading = tangent;
    headings.push({ transform: "rotate(" + (heading + 0.62) + "rad)" });
  }
  const options = { duration, iterations: Infinity };
  orbits
    .get(region)
    .push(button.animate(positions, options), button.querySelector("canvas").animate(headings, options));
}
document.addEventListener("visibilitychange", updateMotion);
// Show the ship name as soon as the user points to a ship or tabs to it.
function previewShip() {
  updateMotion();
  const target = byId("universe").querySelector(".ship:hover, .ship:focus-visible");
  const preview = byId("preview");
  const ship = target && shipFor(target.dataset.session);
  preview.hidden = !ship;
  if (ship) preview.textContent = codeFor(ship) + " · " + ship.name + " · " + states[ship.state];
}
for (const event of ["pointerover", "pointerout", "focusin", "focusout"]) {
  byId("universe").addEventListener(event, () => requestAnimationFrame(previewShip));
}
const pageStart = (index, size) => Math.floor(Math.max(0, index) / size) * size;
const countText = (n, noun) => n + " " + noun + (n === 1 ? "" : "s");
function pageRange(start, size, total) {
  const end = Math.min(start + size, total);
  return (end > start + 1 ? start + 1 + "–" + end : end) + " of " + total;
}

function setPageControls(prefix, start, size, total, goTo) {
  const prev = byId(prefix + "Prev");
  const next = byId(prefix + "Next");
  prev.hidden = next.hidden = total <= size;
  prev.disabled = start === 0;
  next.disabled = start + size >= total;
  prev.onclick = () => goTo(start - size);
  next.onclick = () => goTo(start + size);
}

function drawStars(map) {
  const random = makeRandom(227);
  for (let i = 0; i < 14; i++) {
    const star = makeElement("i", { class: "glint", "aria-hidden": "true" }, map);
    star.style.cssText = `left:${random() * 100}%;top:${random() * 100}%;animation-delay:-${random() * 9}s`;
  }
  makeElement("i", { class: "meteor", "aria-hidden": "true" }, map);
}
// Rotate one pixel layer per orbit. The same tilt, phase and clock drive the ships.
function drawTrails(region, rx, ry, duration, phase) {
  const ring = makeElement("div", { class: "trailRing" }, region);
  ring.style.width = 2 * (rx + 8) + "px";
  ring.style.transform = "translate(-50%,-50%) rotate(-16deg) scaleY(" + ry / rx + ")";
  const side = Math.round(rx + 8);
  const layer = makeElement("div", { class: "wake", "aria-hidden": "true" }, ring);
  surface(layer, side, side, "trails");
  orbits
    .get(region)
    .push(
      layer.animate(
        [{ transform: "rotate(" + phase + "rad)" }, { transform: "rotate(" + (phase + 2 * Math.PI) + "rad)" }],
        { duration, iterations: Infinity },
      ),
    );
}
function paintTrails(canvas, ships) {
  const key = ships.map((s) => s.state).join("/");
  if (key === canvas.dataset.states) return;
  canvas.dataset.states = key;
  const layer = canvas.parentElement;
  for (const signal of layer.querySelectorAll(".signal")) signal.remove();
  const ctx = canvas.getContext("2d");
  const mid = canvas.width / 2,
    r = mid - 4;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ships.forEach((ship, i) => {
    const active = ship.state === "working";
    if (active) {
      const signal = makeElement("span", { class: "signal" }, layer);
      signal.style.transform = "rotate(" + (i * 360) / ships.length + "deg)";
      signal.style.setProperty("--delay", -i * 0.63 + "s");
    }
    const alert = needsAttention(ship.state);
    const color = active ? "#58ceff" : alert ? "#ffab62" : ship.state === "recent" ? "#baacff" : "#9faee6";
    const length = Math.min(((2 * Math.PI * r) / ships.length) * 0.77, active ? 52 : alert ? 25 : 19);
    for (let j = 5; j < length; j++) {
      const angle = (2 * Math.PI * i) / ships.length - j / r;
      const x = mid + Math.cos(angle) * r,
        y = mid + Math.sin(angle) * r;
      const fade = 1 - j / length;
      ctx.globalAlpha = fade * (active ? 0.95 : 0.7);
      if (active || j % 3 !== 0) paint(ctx, color, x - 1, y - 1, 2, 2);
      if (active && j % 4 === 0) {
        paint(ctx, "#cbffff", x, y);
        paint(ctx, "#4cbcff", x + Math.cos(angle) * 3, y + Math.sin(angle) * 3);
      }
    }
  });
  ctx.globalAlpha = 1;
}
// Keep the project filter independent of the map view.
let groupMode = localStorage.getItem("fleet-group") === "project" ? "project" : "runtime";
const byApp = () => groupMode === "runtime";
function setGroupButtons() {
  byId("byApp").setAttribute("aria-pressed", String(byApp()));
  byId("byProject").setAttribute("aria-pressed", String(!byApp()));
}
function switchGroup(mode) {
  if (mode === groupMode) return;
  groupMode = mode;
  localStorage.setItem("fleet-group", mode);
  setGroupButtons();
  manualSelection = !!pickedSession;
  moveShips(() => filterShips(true));
}
function focusSector(key) {
  const field = byId(groupMode);
  field.value = field.value ? "" : key;
  const sector = sectors.find((s) => s.key === key);
  if (!sector.ships.includes(shipFor(pickedSession))) pickedSession = sector.ships[0].session_id;
  manualSelection = true;
  moveShips(() => filterShips());
}
function moveShips(change) {
  if (document.body.classList.contains("paused")) return change();
  const map = byId("universe");
  const before = new Map();
  for (const ship of map.querySelectorAll(".ship")) before.set(ship.dataset.session, ship.getBoundingClientRect());
  change();
  const timing = { duration: 680, easing: "cubic-bezier(.22,.68,.20,1)" };
  // The flight uses transform. Use translate for the trip between orbits.
  for (const ship of map.querySelectorAll(".ship")) {
    const old = before.get(ship.dataset.session);
    if (!old) continue;
    const dest = ship.getBoundingClientRect();
    const dx = old.x - dest.x + (old.width - dest.width) / 2;
    const dy = old.y - dest.y + (old.height - dest.height) / 2;
    ship.animate([{ translate: `calc(-50% + ${dx}px) calc(-50% + ${dy}px)` }, { translate: "-50% -50%" }], timing);
  }
  for (const el of map.querySelectorAll(".planet,.project,.trailRing,.ship")) {
    if (el.matches(".ship") && before.has(el.dataset.session)) continue;
    el.animate(
      [
        { scale: 0.65, opacity: 0 },
        { scale: 1, opacity: 1 },
      ],
      timing,
    );
  }
}
byId("byApp").onclick = () => switchGroup("runtime");
byId("byProject").onclick = () => switchGroup("project");
setGroupButtons();

// Reserve room for active ships even when there are many requests.
// A focused sector still pages through the full roster in priority order.
function sectorSample(sector, capacity, current) {
  const { ships, alerts, working } = sector;
  if (ships.length <= capacity) return ships.slice();
  const urgent = Math.min(alerts, Math.ceil(capacity / 3));
  const team = ships.slice(0, urgent);
  const busy = ships.slice(alerts, alerts + Math.min(working, capacity - urgent));
  team.push(...busy);
  for (const ship of ships) {
    if (team.length >= capacity) break;
    if (!team.includes(ship)) team.push(ship);
  }
  if (ships.includes(current) && !team.includes(current)) team[team.length - 1] = current;
  return team;
}
// A new ship takes the open position. Other ships keep their positions on a refresh.
let previousOrbits = new Map();
function keepPositions(key, members) {
  const previous = previousOrbits.get(key);
  if (!previous || previous.length !== members.length) return members.sort((a, b) => numberFor(a) - numberFor(b));
  const open = members.filter((ship) => !previous.includes(ship.session_id));
  return previous.map((id) => members.find((ship) => ship.session_id === id) || open.shift());
}
// A page holds sectors in the overview and ships in a single sector.
function mapPage(space) {
  const width = space.clientWidth;
  const single = sectors.length === 1;
  const square = sectors.length === 4 && width >= 540 && (width < 1160 || space.clientHeight >= 560);
  const limit = square ? 2 : width >= 1160 ? 4 : width >= 870 ? 3 : width >= 540 ? 2 : 1;
  const columns = Math.max(1, Math.min(sectors.length, limit));
  space.classList.toggle("stacked", sectors.length > columns);
  const height = space.clientHeight;
  const maxRows = height >= 560 && sectors.length > columns ? 2 : 1;
  const cell = Math.min(height / maxRows, width / columns);
  const capacity = cell >= 450 ? 10 : cell >= 365 ? 8 : cell >= 288 ? 7 : 6;
  const size = single ? capacity : columns * maxRows;
  const items = single ? matches : sectors;
  const current = shipFor(pickedSession);
  const index = single ? matches.indexOf(current) : sectors.findIndex((s) => s.ships.includes(current));
  const start = pageStart(index, size);
  setPageControls("map", start, size, items.length, (offset) => {
    const first = single ? matches[offset] : sectors[offset].ships[0];
    choose(first.session_id);
  });
  const visible = single ? sectors : sectors.slice(start, start + size);
  const groups = visible.map((sector) => {
    const members = single ? sector.ships.slice(start, start + capacity) : sectorSample(sector, capacity, current);
    const orbitKey = groupMode + "/" + sector.key;
    return { ...sector, orbitKey, members: keepPositions(orbitKey, members) };
  });
  const shown = groups.reduce((n, s) => n + s.members.length, 0);
  const title = single ? "Ships" : byApp() ? "Apps" : "Projects";
  byId("population").textContent =
    items.length > size
      ? title + " " + pageRange(start, size, items.length)
      : shown < matches.length
        ? shown + " of " + countText(matches.length, "ship")
        : countText(matches.length, "ship");
  const cols = Math.max(1, Math.min(columns, groups.length));
  return { groups, cols, rows: Math.max(1, Math.ceil(groups.length / cols)), w: width, h: height };
}
function drawMap() {
  if (!lastFleet || byId("listView").getAttribute("aria-pressed") === "true") return;
  const map = byId("universe");
  const { groups, cols, rows, w, h } = mapPage(byId("space"));
  if (!w || !h) return;
  const focused = !!byId(groupMode).value;
  const links = sectors.length > 1 || focused;
  const layout = JSON.stringify([
    w,
    h,
    cols,
    rows,
    groupMode,
    focused,
    links,
    groups.map((p) => [p.key, p.members.map((s) => s.session_id)]),
  ]);
  if (layout === layoutVersion) {
    updateSectors(groups);
    updateShips();
    previewShip();
    return;
  }
  layoutVersion = layout;
  previousOrbits = new Map(groups.map((group) => [group.orbitKey, group.members.map((ship) => ship.session_id)]));
  const progress = new Map();
  for (const [region, animations] of orbits) {
    progress.set(region.dataset.sector, animations[0].currentTime);
    for (const animation of animations) animation.cancel();
  }
  orbits.clear();
  const backdrop = map.querySelector(".sky");
  map.replaceChildren();
  map.style.setProperty("--columns", cols);
  map.style.gridTemplateRows = "repeat(" + rows + ",1fr)";
  const bgWidth = Math.round(w / 2),
    bgHeight = Math.round(h / 2);
  if (backdrop?.width === bgWidth && backdrop.height === bgHeight) map.append(backdrop);
  else sky(surface(map, bgWidth, bgHeight, "sky"), 911);
  drawStars(map);
  byId("empty").hidden = groups.length > 0;
  const cw = w / cols,
    rowHeight = h / rows - 42;
  groups.forEach((sector, index) => {
    const n = sector.members.length;
    const region = makeElement("div", { class: "system", "data-sector": sector.orbitKey }, map);
    const size = Math.round(Math.min(n > 3 ? 46 : 58, Math.max(32, cw * 0.135), rowHeight * 0.14));
    const rx = Math.min(cw / 2 - 36, cw * 0.38, rowHeight * 0.66);
    const ry = Math.min(rowHeight * 0.318, Math.max(rx * 0.84, 75));
    const radius = Math.floor(Math.min(cw * 0.145, ry * 0.55, 96));
    const phase = -0.75 + index * 0.42;
    const duration = 23500 + (index % 3) * 2600;
    orbits.set(region, []);
    const orbit = makeElement("div", { class: "orbit" }, region);
    orbit.style.width = 2 * rx + "px";
    orbit.style.height = 2 * ry + "px";
    drawTrails(region, rx, ry, duration, phase);
    if (!byApp() && !planetNumbers.has(sector.key)) planetNumbers.set(sector.key, planetNumbers.size);
    const app = byApp() ? sector.key : null;
    drawPlanet(region, app ? Object.keys(runtimeNames).indexOf(app) : planetNumbers.get(sector.key), radius, app);
    const label = makeElement(links ? "button" : "div", { class: "project" }, region);
    label.style.maxWidth = Math.min(cw - 14, 420) + "px";
    makeElement("span", { class: "projectName", text: (focused ? "‹ " : "") + sector.name }, label);
    if (links) {
      label.onclick = () => focusSector(sector.key);
      const planet = region.querySelector(".planet");
      planet.classList.add("zoom");
      if (focused) planet.classList.add("out");
      planet.onclick = label.onclick;
    }
    if (sectors.length > 1) {
      makeElement("span", { class: "sectorCount" }, label);
      makeElement("small", {}, label);
    }
    sector.members.forEach((ship, i) => {
      const id = ship.session_id;
      const angle = phase + (i * Math.PI * 2) / n;
      const button = makeElement("button", { class: "ship", "data-session": id }, region);
      button.style.setProperty("--size", size + "px");
      const sprite = makeElement("span", { class: "sprite" }, button);
      drawShip(surface(sprite, 34, 28, "craft"), numberFor(ship) - 1);
      makeElement("span", { class: "shipcode", text: codeFor(ship) }, button);
      button.onclick = () => selectShip(id);
      fly(region, button, rx, ry, angle, duration);
    });
    const elapsed = progress.get(region.dataset.sector);
    if (elapsed != null) for (const animation of orbits.get(region)) animation.currentTime = elapsed;
  });
  updateSectors(groups);
  updateShips();
  previewShip();
  markSelected();
}
function updateSectors(groups) {
  const back = byApp() ? "Back to all apps" : "Back to all projects";
  byId("universe")
    .querySelectorAll(".system")
    .forEach((region, index) => {
      const sector = groups[index];
      const label = region.querySelector(".project");
      const count = countText(sector.ships.length, "ship");
      const details = [
        sector.name,
        count,
        sector.working + " working",
        sector.alerts + (sector.alerts === 1 ? " needs attention" : " need attention"),
      ].join(", ");
      label.title = byId(groupMode).value ? back : details;
      if (label.matches("button"))
        label.setAttribute("aria-label", byId(groupMode).value ? back : "Show " + details);
      const planet = region.querySelector(".planet");
      if (planet.classList.contains("zoom")) planet.title = label.title;
      const counters = label.querySelector("small");
      if (counters) {
        label.querySelector(".sectorCount").textContent = count;
        counters.replaceChildren();
        makeElement(sector.working ? "b" : "span", { text: sector.working + " working" }, counters);
        if (sector.alerts) makeElement("strong", { text: " !" + sector.alerts }, counters);
      }
      paintTrails(region.querySelector(".trails"), sector.members);
    });
}
function updateShips() {
  for (const button of byId("universe").querySelectorAll(".ship")) {
    const ship = shipFor(button.dataset.session);
    if (button.dataset.state === ship.state && button.dataset.name === ship.name) continue;
    button.dataset.name = ship.name;
    button.dataset.state = ship.state;
    button.title = ship.name + " · " + states[ship.state];
    button.setAttribute("aria-label", "Select " + codeFor(ship) + " " + ship.name + ", " + states[ship.state]);
    button.querySelector(".bang")?.remove();
    if (needsAttention(ship.state)) {
      const bang = makeElement(
        "span",
        { class: "bang", text: ship.state === "asks" ? "?" : "!" },
        button.querySelector(".sprite"),
      );
      setTone(bang, ship.state);
    }
  }
}
const runtimeNames = { claude: "Claude", chatgpt: "ChatGPT", codex: "Codex", dot: "Dot" };
function sourceLabel(source, ships) {
  const count = ships.length;
  if (source.status === "unavailable") return "No feed";
  if (source.status === "limited") return count + " partial";
  if (source.status === "local") return count + " local";
  if (source.status === "partial") {
    const recent = ships.filter((s) => s.state === "recent").length;
    const running = ships.filter((s) => s.state === "working").length;
    if (recent && recent === count) return count + " recent";
    if (recent && recent + running === count) return running + " working · " + recent + " recent";
    return count + " partial";
  }
  return String(count);
}
function drawSources(fleet) {
  const sources = fleet.sources || {};
  const key = JSON.stringify([sources, fleet.ships.map((s) => [s.runtime, s.state])]);
  if (key === sourceVersion) return;
  sourceVersion = key;
  const bar = byId("sources"),
    info = byId("sourceInfo");
  bar.replaceChildren();
  info.replaceChildren();
  for (const [runtime, name] of Object.entries(runtimeNames)) {
    const src = sources[runtime] || { status: "unavailable" };
    const status = sourceLabel(
      src,
      fleet.ships.filter((s) => s.runtime === runtime),
    );
    const marker = makeElement("span", { class: "source " + src.status }, bar);
    makeElement("i", {}, marker);
    marker.append(name + " ");
    makeElement("b", { text: status }, marker);
    makeElement("h3", { text: name + " · " + status }, info);
    const explanation = {
      claude:
        src.status === "unavailable"
          ? "Claude did not return a valid session list. The last known list may be out of date."
          : src.status === "limited"
            ? "The terminal check failed. Only the Claude command list is available."
            : "The bridge checks Claude Code and open terminals. A shell is separate from a working agent.",
      chatgpt:
        src.status === "partial"
          ? "The desktop app reports some Work sessions in linked projects. Working requires a fresh turn signal or a tracked command. Recent shows updates in the last " +
            src.recent_minutes +
            " minutes. Some cloud tasks can be missing."
          : "The bridge cannot read Work sessions for linked desktop projects. It can show local commands that report their activity.",
      codex:
        src.status === "connected"
          ? "The local Codex server reports loaded threads, including subagents. Other desktop sessions can be separate."
          : "The local Codex service is unavailable. The map can still show local commands that report their activity.",
      dot:
        src.status === "partial"
          ? "The map shows the latest desktop status for loaded Dot tasks and local commands. Check Dot Activity for the full list."
          : (src.checked_at
              ? "The last Dot status is from " +
                new Date(src.checked_at * 1000).toLocaleDateString() +
                ". The map excludes stale data. "
              : "No current Dot status is available. ") +
            "The map can show tracked commands. Check Dot Activity for cloud tasks.",
    };
    makeElement("p", { text: explanation[runtime] }, info);
    if (src.history?.length) {
      const group = makeElement("details", {}, info);
      makeElement("summary", { text: src.history.length + " older jobs outside the map" }, group);
      makeElement(
        "p",
        { text: "These idle or blocked jobs have no recorded update in the last 24 hours." },
        group,
      );
      for (const job of src.history)
        makeElement("div", { text: new Date(job.changed * 1000).toLocaleDateString() + " · " + job.name }, group);
    }
  }
  icon(makeElement("span", {}, bar), "right");
}
const priorities = ["asks", "blocked", "error", "working", "report", "recent", "shell", "idle", "unknown"];
const needsAttention = (state) => ["asks", "blocked", "error"].includes(state);
const rosterSize = 12;
let matches = [],
  sectors = [],
  rosterVersion = "";
function updateOptions(id, entries) {
  const field = byId(id);
  const value = field.value;
  const key = JSON.stringify(entries);
  if (field.optionsKey !== key) {
    field.optionsKey = key;
    field.replaceChildren(field.options[0]);
    for (const [value, text] of entries) makeElement("option", { value, text }, field);
    field.value = value;
    if (field.selectedIndex === -1) field.selectedIndex = 0;
  }
  field.parentElement.hidden = entries.length <= 1 && !field.value;
}
function indexFleet(fleet) {
  shipsById.clear();
  const repos = new Set(),
    sources = new Set();
  for (const ship of fleet.ships) {
    shipsById.set(ship.session_id, ship);
    if (!shipNumbers.has(ship.session_id)) shipNumbers.set(ship.session_id, shipNumbers.size + 1);
    repos.add(groupFor(ship));
    sources.add(ship.runtime);
    ship.search = [ship.name, codeFor(ship), ship.session_id, groupFor(ship), ship.runtime, ship.mission]
      .join(" ")
      .toLowerCase();
  }
  updateOptions(
    "project",
    [...repos].sort().map((repo) => [repo, repo]),
  );
  updateOptions(
    "runtime",
    Object.entries(runtimeNames).filter(([id]) => sources.has(id)),
  );
}
function filterShips(keepScroll = false) {
  if (!lastFleet) return;
  const terms = byId("search").value.toLowerCase().trim().split(/\s+/).filter(Boolean);
  const status = byId("filter").value,
    repo = byId("project").value,
    runtime = byId("runtime").value;
  const counts = {};
  const grouped = new Map();
  let alerts = 0,
    total = 0;
  matches = [];
  for (const ship of shipsById.values()) {
    if (
      (repo && repo !== groupFor(ship)) ||
      (runtime && runtime !== ship.runtime) ||
      !terms.every((t) => ship.search.includes(t))
    )
      continue;
    const state = ship.state;
    total++;
    counts[state] = (counts[state] || 0) + 1;
    if (needsAttention(state)) alerts++;
    if (status === "all" || state === status || (status === "attention" && needsAttention(state)))
      matches.push(ship);
  }
  matches.sort(
    (a, b) =>
      priorities.indexOf(a.state) - priorities.indexOf(b.state) ||
      (a.state === "recent" ? b.observed_at - a.observed_at : 0) ||
      numberFor(a) - numberFor(b),
  );
  for (const ship of matches) {
    const key = byApp() ? ship.runtime : groupFor(ship);
    const name = byApp() ? runtimeNames[key] || key : key;
    if (!grouped.has(key)) grouped.set(key, { key, name, ships: [], alerts: 0, working: 0 });
    const group = grouped.get(key);
    if (ship.state === "working") group.working++;
    group.ships.push(ship);
    if (needsAttention(ship.state)) group.alerts++;
  }
  sectors = [...grouped.values()];
  if (byApp()) {
    const order = Object.keys(runtimeNames);
    sectors.sort((a, b) => order.indexOf(a.key) - order.indexOf(b.key));
  } else sectors.sort((a, b) => a.name.localeCompare(b.name));
  if (!manualSelection || !matches.includes(shipFor(pickedSession))) {
    pickedSession = matches[0]?.session_id;
    manualSelection = false;
  }
  const attention = byId("attention");
  attention.querySelector("b").textContent = alerts;
  attention.setAttribute("aria-pressed", String(status === "attention"));
  attention.disabled = !alerts && status !== "attention";
  byId("clear").hidden = !(terms.length || repo || runtime || status !== "all");
  for (const el of document.querySelectorAll(".filters select"))
    el.classList.toggle("active", el.selectedIndex > 0);
  counts.all = total;
  for (const button of byId("legend").children) {
    const state = button.dataset.state;
    button.disabled = !counts[state] && status !== state;
    button.hidden = button.disabled && state !== "working";
    button.querySelector("b").textContent = counts[state] || 0;
    button.setAttribute("aria-pressed", String(state === status));
  }
  byId("legend").hidden = !total;
  const empty = !lastFleet.ships.length;
  byId("emptyTitle").textContent = empty
    ? "No ships in orbit"
    : status === "attention" && total
      ? "No ships need attention"
      : "No matching ships";
  byId("recover").textContent = empty ? "Check session sources" : "Clear filters";
  byId("recover").onclick = empty ? () => byId("sourceDialog").showModal() : () => clearFilters();
  byId("prev").disabled = byId("next").disabled = matches.length < 2;
  renderSelection();
  if (!keepScroll) {
    if (!manualSelection) byId("crew").scrollTop = 0;
    else revealRow();
  }
}
function clearFilters(id) {
  byId("search").value = byId("project").value = byId("runtime").value = "";
  byId("filter").value = "all";
  if (id) {
    manualSelection = true;
    pickedSession = id;
  }
  filterShips();
}
function toggleState(state) {
  const field = byId("filter");
  field.value = field.value === state ? "all" : state;
  filterShips();
}
function drawRoster() {
  const crew = byId("crew");
  const start = pageStart(matches.indexOf(shipFor(pickedSession)), rosterSize);
  const goTo = (offset) => {
    choose(matches[offset].session_id);
    crew.scrollTop = 0;
  };
  setPageControls("list", start, rosterSize, matches.length, goTo);
  const jump = byId("jumpPage");
  const canJump = matches.length > rosterSize * 2;
  jump.parentElement.hidden = !canJump;
  byId("range").hidden = canJump;
  if (canJump) {
    if (jump.total !== matches.length) {
      jump.total = matches.length;
      jump.replaceChildren();
      for (let i = 0; i < matches.length; i += rosterSize) {
        makeElement("option", { value: i, text: pageRange(i, rosterSize, matches.length) }, jump);
      }
    }
    jump.value = String(start);
    jump.onchange = () => goTo(Number(jump.value));
  }
  byId("range").textContent =
    matches.length > rosterSize ? pageRange(start, rosterSize, matches.length) : countText(matches.length, "ship");
  const page = matches.slice(start, start + rosterSize);
  const key = JSON.stringify([
    !!lastFleet.ships.length,
    page.map((s) => [s.session_id, s.name, s.repo, s.runtime, s.state]),
  ]);
  if (key === rosterVersion) return;
  rosterVersion = key;
  const focusId = crew.contains(document.activeElement) && document.activeElement.dataset.session;
  crew.replaceChildren();
  for (const ship of page) {
    const row = makeElement(
      "button",
      { class: "row", "data-session": ship.session_id, title: ship.name + " · " + groupFor(ship) },
      crew,
    );
    drawShip(surface(row, 34, 28, "thumb"), numberFor(ship) - 1);
    makeElement("span", { class: "id", text: codeFor(ship) }, row);
    makeElement("span", { class: "taskname", text: ship.name }, row);
    makeElement("span", { class: "repo", text: runtimeNames[ship.runtime] + " · " + groupFor(ship) }, row);
    drawFlag(row, ship);
    row.onclick = () => selectShip(ship.session_id);
    if (ship.session_id === focusId) row.focus({ preventScroll: true });
  }
  if (!page.length) {
    const none = makeElement("div", { class: "none", text: byId("emptyTitle").textContent }, crew);
    makeElement("button", { text: byId("recover").textContent }, none).onclick = byId("recover").onclick;
  }
}
function markSelected() {
  for (const el of document.querySelectorAll(".row, .ship"))
    el.setAttribute("aria-pressed", String(el.dataset.session === pickedSession));
  for (const card of document.querySelectorAll(".card"))
    card.classList.toggle("picked", card.dataset.session === pickedSession);
}
function drawDetails() {
  const ship = shipFor(pickedSession);
  const request = ship && paired && lastFleet.hails.find((hail) => hail.session_id === pickedSession);
  const question =
    request?.request?.tool_input?.questions?.[0]?.question ||
    request?.options?.[0]?.question ||
    (request?.kind === "question" ? request.text : null);
  const snapshot = JSON.stringify([
    ship?.session_id,
    ship?.name,
    ship?.state,
    ship?.repo,
    ship?.mission,
    ship?.runtime,
    ship?.parent_id,
    ship?.signal,
    ship?.observed_at,
    shipFor(ship?.parent_id)?.name,
    ship && tabFor(ship.session_id),
    question,
    paired,
  ]);
  if (snapshot === detailVersion) return;
  detailVersion = snapshot;
  const target = byId("target");
  const scene = target.querySelector(".backdrop");
  target.replaceChildren();
  if (!ship) {
    makeElement("div", { class: "none", text: "No session selected." }, target);
    return;
  }
  const portrait = makeElement("div", { class: "portrait" }, target);
  if (scene) portrait.append(scene);
  else sky(surface(portrait, 228, 80, "backdrop"), 329, true);
  drawShip(surface(portrait, 34, 28, "craft"), numberFor(ship) - 1);
  const copy = makeElement(
    "button",
    {
      class: "id",
      text: codeFor(ship),
      title: "Copy session ID",
      "aria-label": "Copy session ID for " + codeFor(ship),
    },
    portrait,
  );
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(ship.session_id);
      copy.textContent = "Copied";
      setTimeout(() => {
        copy.textContent = codeFor(ship);
      }, 1500);
    } catch {
      const field = makeElement(
        "input",
        { readonly: "", value: ship.session_id, "aria-label": "Session ID" },
        portrait,
      );
      field.select();
      field.onblur = () => field.remove();
    }
  };
  drawFlag(portrait, ship);
  const bio = makeElement("div", { class: "bio" }, target);
  makeElement("h3", { text: ship.name }, bio);
  const identity = makeElement("div", { class: "identity" }, bio);
  icon(makeElement("span", {}, identity), "folder");
  makeElement("span", { text: groupFor(ship) }, identity);
  makeElement("em", { text: ship.runtime === "claude" ? "Claude Code" : runtimeNames[ship.runtime] }, identity);
  const parent = shipFor(ship.parent_id);
  if (parent)
    makeElement(
      "button",
      { class: "parent", text: "Parent · " + codeFor(parent) + " " + parent.name },
      bio,
    ).onclick = () => revealShip(parent.session_id);
  if (ship.mission) makeElement("div", { class: "mission", text: ship.mission }, bio);
  const hints = {
    blocked: [
      "Session blocked",
      ship.runtime === "codex"
        ? "Open Codex to answer the request."
        : ship.runtime === "claude"
          ? "Check the Claude terminal for the cause."
          : "Check this task in Dot Activity.",
    ],
    shell: ["Shell open", "Claude reports a shell. The bridge does not count this as agent work."],
    error: ["Session error", "Open the session to check the error."],
    asks: [
      "Needs your input",
      paired
        ? question || "Open Hails to review the request."
        : "Pair your browser to read the request, or check the terminal.",
    ],
    idle: ["Idle", "This session is open and has no active task."],
    recent: [
      "Recent chat",
      "Updated at " +
        (ship.observed_at
          ? new Date(ship.observed_at * 1000).toLocaleTimeString("en-GB", { hour12: false })
          : "an unknown time") +
        ". ChatGPT has no current work signal for this chat.",
    ],
    working: [
      ship.signal === "command" ? "Local command running" : "In progress",
      ship.signal === "command"
        ? runtimeNames[ship.runtime] + " is running a tracked command on this computer."
        : ship.signal === "turn"
          ? "The desktop app reported an active ChatGPT Work turn."
          : ship.mission
            ? runtimeNames[ship.runtime] + " is working on this task."
            : runtimeNames[ship.runtime] + " is working. No task details are available in this view.",
    ],
    report: [
      "Report ready",
      paired ? "Open Reports to read the result." : "Pair your browser to read the report.",
    ],
    unknown: ["Unknown status", "The session did not return a known state."],
  };
  const [title, message] = hints[ship.state];
  const note = makeElement("div", { class: "callout" }, bio);
  setTone(note, ship.state);
  makeElement("b", { text: title }, note);
  makeElement("span", { class: "summary", text: message }, note);
  const tab = tabFor(ship.session_id);
  if (tab)
    makeElement("button", { text: tab === "hails" ? "View request" : "View report" }, note).onclick = () =>
      showMessage(tab, ship.session_id, true);
  else if (!paired && ["asks", "report"].includes(ship.state))
    makeElement("button", { text: "How to pair" }, note).onclick = () => byId("guide").showModal();
}
function renderSelection() {
  drawRoster();
  drawMap();
  markSelected();
  drawDetails();
}
function choose(id) {
  manualSelection = true;
  pickedSession = id;
  renderSelection();
  revealRow();
}
function revealRow() {
  const list = byId("crew");
  const row = list.querySelector('[aria-pressed="true"]');
  if (row) {
    const pos = row.getBoundingClientRect(),
      bounds = list.getBoundingClientRect();
    if (pos.bottom > bounds.bottom || pos.top < bounds.top)
      list.scrollTop += pos.top - bounds.top - (bounds.height - pos.height) / 2;
  }
}
function selectShip(id) {
  if (document.querySelector(".map.large")) toggleMap();
  choose(id);
  const detail = document.querySelector(".details");
  const rect = detail.getBoundingClientRect();
  if (rect.top < 0 || rect.bottom > innerHeight) detail.scrollIntoView({ block: "nearest" });
  const tab = tabFor(id);
  if (tab) showMessage(tab, id);
}
function revealShip(id) {
  if (!matches.includes(shipFor(id))) clearFilters(id);
  selectShip(id);
}
function step(delta) {
  if (matches.length < 2) return;
  const i = matches.indexOf(shipFor(pickedSession));
  const id = matches[(i + delta + matches.length) % matches.length].session_id;
  if (document.querySelector(".map.large")) choose(id);
  else selectShip(id);
}
function switchView(list) {
  document.body.classList.toggle("listMode", list);
  byId("mapView").setAttribute("aria-pressed", String(!list));
  byId("listView").setAttribute("aria-pressed", String(list));
  if (list && pickedSession) revealRow();
  if (!list) {
    drawMap();
    markSelected();
  }
  updateMotion();
}
const mailOffsets = { hails: 0, reports: 0 };
const mailSize = 8;
function tabFor(id) {
  return ["hails", "reports"].find((tab) => lastFleet[tab].some((e) => e.session_id === id));
}
function messagePage(tab, entries) {
  return entries.slice(mailOffsets[tab], mailOffsets[tab] + mailSize);
}
function mailControls() {
  const tab = byId("hails").hidden ? "reports" : "hails";
  const total = lastFleet[tab].length;
  const start = mailOffsets[tab];
  document.querySelector(".mailNav").hidden = total <= mailSize;
  byId("mailRange").textContent = pageRange(start, mailSize, total);
  setPageControls("mail", start, mailSize, total, (offset) => {
    mailOffsets[tab] = offset;
    openTab(tab);
    byId(tab).scrollTop = 0;
  });
}
function showMessage(tab, id, scroll = false) {
  const index = lastFleet[tab].findIndex((e) => e.session_id === id);
  mailOffsets[tab] = pageStart(index, mailSize);
  openTab(tab);
  const panel = byId(tab),
    card = panel.querySelector(".picked");
  if (card) panel.scrollTop += card.getBoundingClientRect().top - panel.getBoundingClientRect().top - 14;
  if (scroll) document.querySelector(".inbox").scrollIntoView({ block: "nearest" });
}
function drawSilence(box, kind) {
  const count = lastFleet.counts[kind],
    questions = kind === "hails";
  const message = makeElement("div", { class: "silence" }, box);
  drawRadio(message);
  makeElement(
    "b",
    { text: count ? "Pair to view " + kind : questions ? "No open hails" : "No unread reports" },
    message,
  );
  message.append(
    count
      ? "See the pairing guide above."
      : questions
        ? "Questions and requests appear here."
        : "Completed tasks appear here.",
  );
}
function openTab(tab) {
  for (const id of ["hails", "reports"]) {
    byId(id).hidden = id !== tab;
    byId("show-" + id).setAttribute("aria-pressed", String(id === tab));
  }
  if (!lastFleet) return;
  if (tab === "hails") drawHails(lastFleet.hails, false);
  else renderReports();
  mailControls();
  markSelected();
}
function toggleMap() {
  const large = document.querySelector(".map").classList.toggle("large");
  for (const el of document.querySelectorAll("header, .sourcebar, .tools, .roster, .details, .inbox"))
    el.inert = large;
  const btn = byId("expand");
  btn.title = large ? "Close large map" : "Expand map";
  btn.setAttribute("aria-label", btn.title);
  icon(btn, large ? "collapse" : "expand");
}
function setPaused(paused) {
  document.body.classList.toggle("paused", paused);
  updateMotion();
  const btn = byId("motion");
  btn.title = paused ? "Resume animation" : "Pause animation";
  btn.setAttribute("aria-label", btn.title);
  icon(btn, paused ? "play" : "pause");
}
function drawFleet(fleet, force) {
  paired = fleet.paired;
  lastFleet = fleet;
  drawSources(fleet);
  const version = JSON.stringify(
    fleet.ships.map((s) => [
      s.session_id,
      s.name,
      s.repo,
      s.state,
      s.runtime,
      s.parent_id,
      s.mission,
      s.signal,
      s.observed_at,
    ]),
  );
  if (version !== mapVersion) {
    mapVersion = version;
    indexFleet(fleet);
    filterShips(true);
  } else drawDetails();
  byId("access").textContent = byId("pairtitle").textContent = paired ? "Paired" : "View only";
  byId("pairinfo").textContent = paired
    ? "This browser can answer active requests and mark reports as read."
    : "You can see session names, projects and status. To see messages and reply, open the one-time link printed by the bridge at startup.";
  byId("hailCount").textContent = fleet.counts.hails;
  byId("reportCount").textContent = fleet.counts.reports;
  for (const tab of ["hails", "reports"]) {
    mailOffsets[tab] = Math.min(mailOffsets[tab], pageStart(fleet[tab].length - 1, mailSize));
  }
  drawHails(fleet.hails, force);
  renderReports(force);
  mailControls();
  markSelected();
  const total = fleet.ships.filter((s) => needsAttention(s.state)).length;
  document.title = (total ? "(" + total + ") " : "") + "agentfleet bridge";
}
function renderReports(force = false) {
  const reports = JSON.stringify([lastFleet.reports, lastFleet.counts.reports, paired, mailOffsets.reports]);
  if (force || reports !== reportVersion) {
    drawReports(lastFleet.reports);
    reportVersion = reports;
  }
}
function connection(sync) {
  const time = (sync || lastFleet?.sync)?.checked_at;
  const valid = sync?.ok && time && Date.now() / 1000 - time < 30;
  byId("updated").textContent = time ? new Date(time * 1000).toLocaleTimeString("en-GB", { hour12: false }) : "";
  byId("sync").textContent = valid ? "Live" : sync ? "Stale" : "Offline";
  byId("sync").parentElement.style.color = valid ? "var(--mint)" : "var(--amber)";
  byId("stale").hidden = !!valid;
  byId("stale").textContent =
    (sync ? "Claude did not return a current session list." : "The local bridge is offline.") +
    (time ? " Last update at " + byId("updated").textContent + "." : " No current data.");
}
let fetchNumber = 0;
async function refreshBridge(force = false) {
  const current = ++fetchNumber;
  try {
    const response = await fetch("/api/fleet", {
      headers: { "X-Bridge-Key": bridgeKey || "" },
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) throw new Error("No response from bridge");
    const fleet = await response.json();
    if (current !== fetchNumber) return;
    drawFleet(fleet, force);
    connection(fleet.sync);
  } catch (error) {
    if (current === fetchNumber) {
      connection(null);
      console.warn(error);
    }
  }
}
for (const state of ["all", ...priorities]) {
  if (state !== "all") makeElement("option", { value: state, text: states[state] }, byId("filter"));
  const button = makeElement("button", { class: "stat", "data-state": state, hidden: "" }, byId("legend"));
  setTone(button, state === "all" ? "mint" : state);
  if (state !== "all") makeElement("i", {}, button);
  button.append(state === "all" ? "All" : states[state]);
  makeElement("b", {}, button);
  button.onclick = () => toggleState(state);
}
for (const id of ["filter", "runtime", "project"]) byId(id).onchange = () => filterShips();
byId("attention").onclick = () => toggleState("attention");
byId("clear").onclick = () => clearFilters();
byId("search").oninput = () => filterShips();
byId("search").onkeydown = (event) => {
  if (event.key === "Escape") {
    event.preventDefault();
    byId("search").value = "";
    filterShips();
    byId("search").blur();
  } else if (event.key === "Enter" && pickedSession) {
    event.preventDefault();
    byId("search").blur();
    selectShip(pickedSession);
  }
};
const compact = matchMedia("(max-width: 430px)");
function labelFilters() {
  byId("search").placeholder = compact.matches ? "Search ships" : "Search ships, IDs or projects";
  for (const [id, full, short] of [
    ["project", "All projects", "Projects"],
    ["runtime", "All sources", "Sources"],
    ["filter", "All states", "Status"],
  ]) {
    byId(id).options[0].textContent = compact.matches ? short : full;
  }
  byId("filter").options[1].textContent = compact.matches ? "Attention" : "Needs attention";
}
compact.addEventListener("change", labelFilters);
labelFilters();
byId("mapView").onclick = () => switchView(false);
byId("listView").onclick = () => switchView(true);
byId("sources").onclick = () => byId("sourceDialog").showModal();
byId("closeSources").onclick = () => byId("sourceDialog").close();
for (const dialog of document.querySelectorAll("dialog"))
  new MutationObserver(updateMotion).observe(dialog, { attributes: true, attributeFilter: ["open"] });
byId("show-reports").onclick = () => openTab("reports");
byId("show-hails").onclick = () => openTab("hails");
byId("prev").onclick = () => step(-1);
byId("next").onclick = () => step(1);
byId("expand").onclick = toggleMap;
byId("help").onclick = byId("pairing").onclick = () => byId("guide").showModal();
byId("close").onclick = () => byId("guide").close();
byId("motion").onclick = () => {
  const paused = !document.body.classList.contains("paused");
  setPaused(paused);
  localStorage.setItem("fleet-motion", paused ? "off" : "on");
};
setPaused(
  (localStorage.getItem("fleet-motion") ||
    (matchMedia("(prefers-reduced-motion: reduce)").matches ? "off" : "on")) === "off",
);
document.addEventListener("keydown", (event) => {
  if (
    byId("sourceDialog").open ||
    event.target.closest("input,select,textarea,dialog") ||
    byId("guide").open ||
    event.altKey ||
    event.ctrlKey ||
    event.metaKey
  )
    return;
  if (event.key === "/" && !document.querySelector(".map.large")) {
    event.preventDefault();
    byId("search").focus();
    byId("search").select();
  }
  if (event.key === "Escape" && document.querySelector(".map.large")) toggleMap();
  if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
    event.preventDefault();
    step(event.key === "ArrowRight" ? 1 : -1);
  }
});
new ResizeObserver(drawMap).observe(byId("space"));
pairBrowser().finally(async () => {
  await refreshBridge();
  const tick = async () => {
    await refreshBridge();
    setTimeout(tick, 3000);
  };
  setTimeout(tick, 3000);
});
