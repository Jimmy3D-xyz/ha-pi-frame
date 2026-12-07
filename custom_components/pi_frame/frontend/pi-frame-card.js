/*
 * Pi Frame card: the picture on the frame, with its everyday controls.
 * Shipped with the Pi Frame integration, so it's in "Add card" with nothing to install.
 *
 *   type: custom:pi-frame-card
 *   device: <the frame's device id>      # picked in the card editor
 *   title: Living room                    # optional, defaults to the frame's name
 *   show_brightness: true                 # optional
 *   show_video: true                      # optional
 *   style: button                         # optional: a small button that opens the card as a popup
 *
 * Any button on a dashboard can open the popup too, with HA's "fire-dom-event" tap action:
 *
 *   tap_action:
 *     action: fire-dom-event
 *     pi_frame:
 *       device: <the frame's device id>     # and any of the options above
 */

const DOMAIN = "pi_frame";

// what the card uses, by "<domain>.<translation key>" (stable whatever the entities are renamed to)
const PARTS = {
  picture: "image.on_screen",
  screen: "light.screen",
  slideshow: "switch.slideshow",
  next: "button.next",
  previous: "button.previous",
  playVideo: "button.play_video",
  stopVideo: "button.stop_video",
  videoPlaying: "binary_sensor.video_playing",
  nearby: "binary_sensor.presence",
  nextChange: "sensor.next_change",
  attention: "binary_sensor.needs_attention",
};

const STYLE = `
  :host { display: block; }
  ha-card { overflow: hidden; height: 100%; display: flex; flex-direction: column; }
  .pic {
    position: relative; aspect-ratio: 16 / 9; background: #111; cursor: pointer;
    display: flex; align-items: center; justify-content: center;
  }
  .pic img { width: 100%; height: 100%; object-fit: contain; display: block; transition: filter .3s, opacity .3s; }
  .pic.off img { filter: grayscale(1) brightness(.35); }
  .pic .empty { color: #bbb; font-size: 14px; }
  .badge {
    position: absolute; display: flex; align-items: center; gap: 4px;
    padding: 3px 9px; border-radius: 999px; font-size: 12px; line-height: 18px;
    color: #fff; background: rgba(0, 0, 0, .55); backdrop-filter: blur(4px);
  }
  .badge ha-icon { --mdc-icon-size: 16px; }
  .badge.center { left: 50%; top: 50%; transform: translate(-50%, -50%); font-size: 14px; padding: 6px 14px; }
  .badge.tl { left: 10px; top: 10px; }
  .badge.tr { right: 10px; top: 10px; }
  .badge.warn { background: rgba(190, 110, 0, .85); }
  .info { display: flex; align-items: baseline; gap: 8px; padding: 12px 16px 0; }
  .title { font-size: 16px; font-weight: 500; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .status { font-size: 13px; color: var(--secondary-text-color); white-space: nowrap; }
  .controls { display: flex; justify-content: space-around; align-items: center; padding: 6px 8px 8px; }
  button {
    all: unset; box-sizing: border-box; cursor: pointer; border-radius: 50%;
    width: 44px; height: 44px; display: flex; align-items: center; justify-content: center;
    color: var(--primary-text-color);
  }
  button:hover { background: var(--secondary-background-color, rgba(127,127,127,.12)); }
  button:focus-visible { outline: 2px solid var(--primary-color); }
  button.main { width: 52px; height: 52px; background: var(--primary-color); color: var(--text-primary-color, #fff); }
  button.main:hover { filter: brightness(1.1); }
  button.on { color: var(--primary-color); }
  button[disabled] { opacity: .35; pointer-events: none; }
  button.main ha-icon { --mdc-icon-size: 28px; }
  .bright { display: flex; align-items: center; gap: 10px; padding: 0 16px 14px; color: var(--secondary-text-color); }
  .bright input { flex: 1; accent-color: var(--primary-color); }
  .bright span { width: 38px; text-align: right; font-size: 13px; }
  .problem { padding: 16px; color: var(--error-color, #db4437); }
  .tile { display: flex; align-items: center; gap: 12px; padding: 10px 12px; cursor: pointer; height: 100%; box-sizing: border-box; }
  .tile:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
  .thumb {
    flex: none; width: 64px; aspect-ratio: 16 / 9; border-radius: 6px; overflow: hidden; background: #111;
    display: flex; align-items: center; justify-content: center; color: #bbb;
  }
  .thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .thumb.off img { filter: grayscale(1) brightness(.35); }
  .tile .text { flex: 1; min-width: 0; }
  .tile .title { font-size: 14px; }
  .tile .status { font-size: 12px; overflow: hidden; text-overflow: ellipsis; display: block; }
  .tile .dot { flex: none; color: var(--warning-color, #ff9800); --mdc-icon-size: 20px; }
`;

const POPUP_STYLE = `
  .back {
    position: fixed; inset: 0; z-index: 100; background: rgba(0, 0, 0, .55);
    display: flex; align-items: center; justify-content: center; padding: 16px; box-sizing: border-box;
    animation: fade .15s ease-out;
  }
  .box { position: relative; width: min(600px, 100%); max-height: 100%; overflow: auto; padding-top: 48px; }
  .close {
    all: unset; position: absolute; right: 0; top: 0; z-index: 1; cursor: pointer;
    width: 40px; height: 40px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    color: #fff; background: rgba(255, 255, 255, .18);
  }
  .close:hover { background: rgba(255, 255, 255, .3); }
  .close:focus-visible { outline: 2px solid var(--primary-color); }
  @keyframes fade { from { opacity: 0; } to { opacity: 1; } }
`;

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function fromNow(iso) {
  const ms = Date.parse(iso) - Date.now();
  if (!isFinite(ms)) return "";
  if (ms < 45000) return "Next picture any moment";
  const min = Math.round(ms / 60000);
  if (min < 60) return `Next picture in ${min} min`;
  const h = Math.floor(min / 60), m = min % 60;
  return `Next picture in ${h} h${m ? ` ${m} min` : ""}`;
}

class PiFrameCard extends HTMLElement {
  setConfig(config) {
    this._config = { show_brightness: true, show_video: true, ...config };
    this._sig = null;
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._popupCard) this._popupCard.hass = hass;
    this._render();
  }

  get _isButton() {
    return this._config?.style === "button";
  }

  connectedCallback() {
    // the countdown moves on even when nothing on the frame changes
    this._tick = setInterval(() => { this._sig = null; this._render(); }, 30000);
  }

  disconnectedCallback() {
    clearInterval(this._tick);
    this._closePopup();
  }

  getCardSize() {
    return this._isButton ? 1 : 6;
  }

  getGridOptions() {
    return this._isButton ? { columns: 6, min_columns: 3, rows: 1 } : { columns: 12, min_columns: 6, rows: "auto" };
  }

  static getStubConfig(hass) {
    const dev = Object.values(hass.devices || {}).find((d) =>
      Object.values(hass.entities || {}).some((e) => e.device_id === d.id && e.platform === DOMAIN));
    return { device: dev ? dev.id : "" };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "device", required: true, selector: { device: { integration: DOMAIN } } },
        { name: "title", selector: { text: {} } },
        {
          name: "style", selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "full", label: "The whole card" },
                { value: "button", label: "A small button that opens the card" },
              ],
            },
          },
        },
        {
          type: "grid", name: "", schema: [
            { name: "show_brightness", selector: { boolean: {} } },
            { name: "show_video", selector: { boolean: {} } },
          ],
        },
      ],
      computeLabel: (s) => ({
        device: "Frame",
        title: "Title (leave empty to use the frame's name)",
        style: "Show as",
        show_brightness: "Brightness slider",
        show_video: "Video button",
      })[s.name],
    };
  }

  _find() {
    const found = {};
    const wanted = Object.fromEntries(Object.entries(PARTS).map(([k, v]) => [v, k]));
    for (const e of Object.values(this._hass.entities || {})) {
      if (e.device_id !== this._config.device || e.platform !== DOMAIN || !e.translation_key) continue;
      const key = wanted[`${e.entity_id.split(".")[0]}.${e.translation_key}`];
      if (key) found[key] = e.entity_id;
    }
    return found;
  }

  _state(id) {
    return id ? this._hass.states[id] : undefined;
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (this._dragging) return; // don't redraw under a finger on the slider
    const ids = this._find();
    const st = (k) => this._state(ids[k]);
    const sig = JSON.stringify([this._config, Object.keys(PARTS).map((k) => {
      const s = st(k);
      return s ? [s.state, s.attributes.brightness, s.attributes.entity_picture] : null;
    })]);
    if (sig === this._sig) return;
    this._sig = sig;

    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const root = this.shadowRoot;

    if (!this._config.device || !ids.screen) {
      root.innerHTML = `<style>${STYLE}</style><ha-card><div class="problem">${
        this._config.device ? "Couldn't find this frame. Is the Pi Frame integration set up and running?"
          : "Choose your Pi Frame in the card's settings."}</div></ha-card>`;
      return;
    }

    const device = this._hass.devices?.[this._config.device];
    const title = this._config.title || device?.name_by_user || device?.name || "Pi Frame";
    const screen = st("screen");
    const unavailable = screen.state === "unavailable";
    const on = screen.state === "on";
    const running = st("slideshow")?.state === "on";
    const playing = st("videoPlaying")?.state === "on";
    const nearby = st("nearby")?.state === "on";
    const attention = st("attention")?.state === "on";
    const pic = st("picture");
    const src = pic?.attributes.entity_picture
      ? `${pic.attributes.entity_picture}${pic.attributes.entity_picture.includes("?") ? "&" : "?"}t=${encodeURIComponent(pic.state)}`
      : "";
    const bright = Math.round(((screen.attributes.brightness ?? 255) * 100) / 255);

    let status = "";
    if (unavailable) status = "Can't reach the frame";
    else if (!on) status = "Screen off";
    else if (playing) status = "Playing a video";
    else if (!running) status = "Slideshow paused";
    else status = fromNow(st("nextChange")?.state);

    if (this._isButton) {
      root.innerHTML = `<style>${STYLE}</style>
        <ha-card>
          <div class="tile" role="button" tabindex="0" aria-label="Open ${esc(title)}">
            <div class="thumb ${on ? "" : "off"}">${src ? `<img src="${esc(src)}" alt="">` : `<ha-icon icon="mdi:image-frame"></ha-icon>`}</div>
            <div class="text"><div class="title">${esc(title)}</div><span class="status">${esc(status)}</span></div>
            ${attention ? `<ha-icon class="dot" icon="mdi:alert" title="The frame needs a look"></ha-icon>` : ""}
          </div>
        </ha-card>`;
      const tile = root.querySelector(".tile");
      tile.addEventListener("click", () => this._openPopup());
      tile.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); this._openPopup(); }
      });
      return;
    }

    const btn = (act, icon, label, extra = "") =>
      `<button data-act="${act}" title="${label}" aria-label="${label}" ${extra}><ha-icon icon="${icon}"></ha-icon></button>`;
    const off = unavailable ? "disabled" : "";

    root.innerHTML = `<style>${STYLE}</style>
      <ha-card>
        <div class="pic ${on ? "" : "off"}" data-act="more" title="Show the picture">
          ${src ? `<img src="${esc(src)}" alt="The picture on ${esc(title)}">` : `<div class="empty">No picture yet</div>`}
          ${!on && !unavailable ? `<div class="badge center"><ha-icon icon="mdi:monitor-off"></ha-icon>Screen off</div>` : ""}
          ${unavailable ? `<div class="badge center"><ha-icon icon="mdi:lan-disconnect"></ha-icon>Can't reach the frame</div>` : ""}
          ${nearby ? `<div class="badge tl" title="Someone is near the frame"><ha-icon icon="mdi:account"></ha-icon>Someone nearby</div>` : ""}
          ${attention ? `<div class="badge tr warn" data-act="attention" title="The frame needs a look: see its Maintenance page"><ha-icon icon="mdi:alert"></ha-icon>Needs a look</div>` : ""}
        </div>
        <div class="info"><div class="title">${esc(title)}</div><div class="status">${esc(status)}</div></div>
        <div class="controls">
          ${btn("previous", "mdi:skip-previous", "Previous picture", ids.previous ? off : "disabled")}
          ${btn("slideshow", running ? "mdi:pause" : "mdi:play", running ? "Pause the slideshow" : "Carry on with the slideshow",
            `class="main" ${ids.slideshow ? off : "disabled"}`)}
          ${btn("next", "mdi:skip-next", "Next picture", ids.next ? off : "disabled")}
          ${this._config.show_video && ids.playVideo
            ? btn("video", playing ? "mdi:stop" : "mdi:movie-open-play", playing ? "Stop the video" : "Play a video", off) : ""}
          ${btn("screen", on ? "mdi:monitor" : "mdi:monitor-off", on ? "Turn the screen off" : "Turn the screen on",
            `class="${on ? "on" : ""}" ${off}`)}
        </div>
        ${this._config.show_brightness && on ? `
          <div class="bright">
            <ha-icon icon="mdi:brightness-6"></ha-icon>
            <input type="range" min="1" max="100" value="${bright}" aria-label="Screen brightness">
            <span>${bright}%</span>
          </div>` : ""}
      </ha-card>`;

    root.querySelectorAll("[data-act]").forEach((el) =>
      el.addEventListener("click", (ev) => { ev.stopPropagation(); this._act(el.dataset.act, ids, { playing }); }));
    const slider = root.querySelector(".bright input");
    if (slider) {
      const label = root.querySelector(".bright span");
      slider.addEventListener("pointerdown", () => { this._dragging = true; });
      slider.addEventListener("input", () => { label.textContent = `${slider.value}%`; });
      slider.addEventListener("change", () => {
        this._dragging = false;
        this._sig = null;
        this._hass.callService("light", "turn_on", { entity_id: ids.screen, brightness_pct: Number(slider.value) });
      });
    }
  }

  _act(act, ids, { playing }) {
    const call = (domain, service, entity_id) => this._hass.callService(domain, service, { entity_id });
    switch (act) {
      case "previous": return call("button", "press", ids.previous);
      case "next": return call("button", "press", ids.next);
      case "slideshow": return call("switch", "toggle", ids.slideshow);
      case "screen": return call("light", "toggle", ids.screen);
      case "video": return call("button", "press", playing ? ids.stopVideo : ids.playVideo);
      case "attention": return this._more(ids.attention);
      case "more": return this._more(ids.picture);
    }
  }

  _more(entityId) {
    if (!entityId) return;
    // a card in a popup sits outside the dashboard, so the button card passes it on (and the popup closes,
    // so it isn't over the details)
    const from = this._opener || this;
    if (this._opener) this._opener._closePopup();
    from.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId } }));
  }

  _openPopup() {
    if (this._popup) return;
    const { style, ...full } = this._config;
    this._popup = openPopup(full, this._hass, this, () => { this._popup = null; this._popupCard = null; });
    this._popupCard = this._popup.card;
  }

  _closePopup() {
    if (this._popup) this._popup.close();
  }
}

/*
 * The popup: the whole card over the dashboard. `opener` is an element inside Home Assistant's page,
 * for the details dialog; `onClose` runs when it closes.
 */
function openPopup(config, hass, opener, onClose = () => {}) {
  const host = document.createElement("div");
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `<style>${POPUP_STYLE}</style>
    <div class="back"><div class="box" role="dialog" aria-modal="true">
      <button class="close" aria-label="Close" title="Close"><ha-icon icon="mdi:close"></ha-icon></button>
    </div></div>`;
  const card = document.createElement("pi-frame-card");
  card.setConfig(config);
  card.hass = hass;
  const popup = { card, close: null };
  card._opener = { _closePopup: () => popup.close(), dispatchEvent: (ev) => opener.dispatchEvent(ev) };
  root.querySelector(".box").appendChild(card);
  const onKey = (ev) => { if (ev.key === "Escape") popup.close(); };
  popup.close = () => {
    window.removeEventListener("keydown", onKey);
    host.remove();
    onClose();
  };
  root.querySelector(".back").addEventListener("click", (ev) => { if (ev.target === ev.currentTarget) popup.close(); });
  root.querySelector(".close").addEventListener("click", () => popup.close());
  window.addEventListener("keydown", onKey);
  document.body.appendChild(host);
  root.querySelector(".close").focus();
  return popup;
}

// "fire-dom-event" tap actions with a pi_frame: section open the popup from any button
let shared = null;
window.addEventListener("ll-custom", (ev) => {
  const config = ev.detail?.pi_frame;
  if (!config || shared) return;
  const ha = document.querySelector("home-assistant");
  if (!ha?.hass) return;
  const { style, ...full } = typeof config === "object" ? config : {};
  let last = ha.hass;
  const keepUp = setInterval(() => { if (ha.hass !== last) { last = ha.hass; shared.card.hass = last; } }, 1000);
  shared = openPopup({ show_brightness: true, show_video: true, ...full }, ha.hass, ha, () => {
    clearInterval(keepUp);
    shared = null;
  });
});

if (!customElements.get("pi-frame-card")) {
  customElements.define("pi-frame-card", PiFrameCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "pi-frame-card",
    name: "Pi Frame",
    description: "The picture on your Pi Frame, with next, previous, pause, video and screen controls. Can also be a small button that opens it.",
    preview: true,
    documentationURL: "https://github.com/Jimmy3D-xyz/ha-pi-frame#dashboard-card",
  });
}
