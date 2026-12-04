const speaker = document.querySelector("#speaker");
const bin = document.querySelector("#bin");
const error = document.querySelector("#error");

let position = { x: 0.5, y: 0.5 };
let parked = false;
let drag = null;
let systemMuted = null;
let reading = false;
let writing = false;
let revision = 0;

function placeSpeaker() {
  speaker.classList.toggle("parked", parked);
  let x = position.x * window.innerWidth;
  let y = position.y * window.innerHeight;
  if (parked) {
    x = bin.offsetLeft + bin.offsetWidth / 2;
    y = bin.offsetTop + speaker.offsetHeight * 0.12;
  }
  const halfWidth = speaker.offsetWidth / 2;
  const halfHeight = speaker.offsetHeight / 2;
  x = Math.max(halfWidth, Math.min(x, window.innerWidth - halfWidth));
  y = Math.max(halfHeight, Math.min(y, window.innerHeight - halfHeight));
  speaker.style.left = `${x}px`;
  speaker.style.top = `${y}px`;
}

function overBin(event) {
  const rect = bin.getBoundingClientRect();
  return event.clientX >= rect.left && event.clientX <= rect.right &&
    event.clientY >= rect.top && event.clientY <= rect.bottom;
}

speaker.addEventListener("pointerdown", (event) => {
  if (event.button !== 0 || drag || writing) return;
  const rect = speaker.getBoundingClientRect();
  drag = {
    id: event.pointerId,
    startX: event.clientX,
    startY: event.clientY,
    offsetX: event.clientX - (rect.left + rect.width / 2),
    offsetY: event.clientY - (rect.top + rect.height / 2),
    position,
    parked,
    moved: false,
  };
  speaker.setPointerCapture(event.pointerId);
});

function moveSpeaker(event) {
  if (event.pointerId !== drag?.id) return;
  if (!drag.moved && Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY) < 5) return;
  drag.moved = true;
  position = {
    x: (event.clientX - drag.offsetX) / window.innerWidth,
    y: (event.clientY - drag.offsetY) / window.innerHeight,
  };
  parked = false;
  speaker.classList.add("dragging");
  bin.classList.toggle("target", overBin(event));
  placeSpeaker();
}

window.addEventListener("pointermove", moveSpeaker);

function finishDrag(event, cancelled = false) {
  if (event.pointerId !== drag?.id) return;
  if (!cancelled) moveSpeaker(event);
  const previous = drag;
  drag = null;
  if (speaker.hasPointerCapture(event.pointerId)) speaker.releasePointerCapture(event.pointerId);
  speaker.classList.remove("dragging");
  bin.classList.remove("target");

  if (cancelled) {
    position = previous.position;
    parked = previous.parked && systemMuted !== false;
  } else if (previous.moved && overBin(event)) {
    position = previous.position;
    parked = previous.parked && systemMuted !== false;
    changeMute(true);
  } else if (previous.moved && previous.parked && systemMuted !== false) {
    const dropPosition = position;
    position = previous.position;
    parked = true;
    changeMute(false, dropPosition);
  }
  placeSpeaker();
}

window.addEventListener("pointerup", (event) => finishDrag(event));
window.addEventListener("pointercancel", (event) => finishDrag(event, true));
speaker.addEventListener("lostpointercapture", (event) => finishDrag(event, true));
speaker.addEventListener("click", (event) => {
  if (event.detail === 0 && !drag) changeMute(!systemMuted);
});
bin.addEventListener("click", () => {
  if (!drag) changeMute(false);
});
window.addEventListener("resize", placeSpeaker);

const colours = { r: "red", g: "green", b: "blue" };

// One place for every control, used by both the keyboard and the clickable keycaps.
function runKey(key) {
  if (Object.hasOwn(colours, key)) {
    speaker.dataset.theme = colours[key];
  } else if (key === "t") {
    toggleTheme();
  } else if (!drag && (key === "m" || key === "u")) {
    changeMute(key === "m");
  }
}

window.addEventListener("keydown", (event) => {
  if (event.defaultPrevented || event.repeat || event.ctrlKey || event.altKey || event.metaKey) return;
  runKey(event.key.toLowerCase());
});

async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

async function refreshAudio() {
  if (reading || writing) return;
  reading = true;
  const startedAt = revision;
  try {
    const { muted } = await request("/api/audio");
    if (startedAt === revision) {
      systemMuted = muted;
      if (parked && !muted) {
        parked = false;
        placeSpeaker();
      }
    }
  } catch {
    if (startedAt === revision) systemMuted = null;
  } finally {
    reading = false;
  }
}

async function changeMute(muted, dropPosition) {
  if (writing) return;
  writing = true;
  revision++;
  bin.disabled = true;
  error.textContent = "";
  try {
    await request("/api/audio", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ muted }),
    });
    if (dropPosition) position = dropPosition;
    parked = muted;
    systemMuted = muted;
    placeSpeaker();
  } catch (failure) {
    error.textContent = failure instanceof TypeError
      ? "Could not reach the local audio helper."
      : failure.message;
  } finally {
    writing = false;
    bin.disabled = false;
    refreshAudio();
  }
}

async function loadSpeakerArt() {
  const response = await fetch("/svg/default-speaker.svg");
  if (!response.ok) return;
  const artwork = new DOMParser().parseFromString(await response.text(), "image/svg+xml");
  if (artwork.documentElement.localName !== "svg") return;
  const svg = document.importNode(artwork.documentElement, true);
  svg.setAttribute("aria-hidden", "true");
  speaker.replaceChildren(svg);
}

loadSpeakerArt().catch(console.error);
refreshAudio();
setInterval(refreshAudio, 900);

// Keycaps are buttons: click one to do the same as pressing its key.
const keycaps = [...document.querySelectorAll(".shortcuts button, #theme")];
keycaps.forEach((button) => button.addEventListener("click", () => runKey(button.dataset.key)));

// Light up the keycap while its key is held down.
const caps = Object.fromEntries(keycaps.map((button) => [button.dataset.key, button.querySelector("kbd")]));
window.addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.altKey || event.metaKey) return;
  caps[event.key.toLowerCase()]?.classList.add("on");
});
window.addEventListener("keyup", (event) => caps[event.key.toLowerCase()]?.classList.remove("on"));
window.addEventListener("blur", () => Object.values(caps).forEach((cap) => cap.classList.remove("on")));

// Dark / light theme (remembered in this browser).
function setMode(mode, save = false) {
  document.documentElement.dataset.mode = mode;
  if (save) {
    try { localStorage.setItem("mode", mode); } catch {}
  }
}

function toggleTheme() {
  setMode(document.documentElement.dataset.mode === "dark" ? "light" : "dark", true);
}

setMode(document.documentElement.dataset.mode === "dark" ? "dark" : "light");
