// The alerts overlay: listens to the toolbox and shows each alert it sends (the toolbox keeps the line, so
// this page only ever has one). Reconnects by itself when the toolbox restarts.
// An alert is a list of items (his round 104): text, picture / gif, video, sound. Items stack like a list where
// the alert sits (top, middle, bottom or where it was dragged); an item in free position sits on the canvas at
// its own spot (percent of the canvas).
//   ?at=center|bottom  where alerts sit (an alert's own look wins)
//   ?preview=1         the toolbox's preview frame: shrunk to fit, not counted as a Browser source
//   ?alert=<id>        only that alert of the Alerts tool, shrunk to fit (a widget's Alert piece, his round 105)
//   ?edit=1            the alert editor's frame: no socket; the editor posts the alert, it stays, and the list,
//                      the free items and the size of pictures can be dragged (the new spots are posted back)
(() => {
  const stage = document.getElementById("stage");
  const query = new URLSearchParams(location.search);
  const EDIT = query.has("edit");
  const at = query.get("at");
  const DEFAULT_PLACE = at === "center" || at === "bottom" ? at : "top";
  const ONLY = query.get("alert");
  const CANVAS_WIDE = 1920, CANVAS_HIGH = 1080;  // sizes and steps are in pixels of this canvas
  if (EDIT || query.has("preview") || ONLY) {
    // shown as if the canvas were 1920 wide, shrunk to the frame
    const fit = () => {
      const root = document.documentElement;
      root.style.zoom = innerWidth / CANVAS_WIDE;
      root.style.setProperty("--vw", "19.2px");  // zoom doesn't scale vw / vh: say what 1 % of the canvas is
      root.style.setProperty("--vh", (19.2 * innerHeight / innerWidth) + "px");
    };
    addEventListener("resize", fit);
    fit();
  }
  const READY_MS = 1500;  // the longest an alert waits for its pictures before it starts anyway
  let timer = null;
  let sounds = [];
  let held = null;  // edit mode: the alert that stays on screen
  // the toolbox already keeps the alerts apart; only alerts sent again to a page that came back can arrive
  // while one is showing: they wait here for their turn
  const line = [];
  let playing = false;

  function play(alert) {
    if (playing) { line.push(alert); return; }
    playing = true;
    show(alert);
  }

  function played() {
    playing = false;
    if (line.length) play(line.shift());
  }

  function escapeHtml(text) {
    return text.replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  }

  // the text with its highlights (the viewer's name, the amount) in <b>, everything else escaped
  function textHtml(text, highlights) {
    const parts = highlights.filter(Boolean).map(h => h.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    if (!parts.length) return escapeHtml(text);
    return text.split(new RegExp(`(${parts.join("|")})`, "g"))
      .map((piece, i) => i % 2 ? `<b>${escapeHtml(piece)}</b>` : escapeHtml(piece)).join("");
  }

  function clear() {
    clearTimeout(timer);
    for (const sound of sounds) sound.pause();
    sounds = [];
    stage.replaceChildren();
  }

  // an alert's look: only what it sets; the rest stays the page's own (alerts.css, OBS's Custom CSS)
  function applyLook(box, look) {
    const set = (name, value) => { if (value !== undefined && value !== "" && value !== false) box.style.setProperty(name, value); };
    set("--alert-size", look.text_size !== undefined && look.text_size + "px");
    set("--alert-color", look.text_color);
    set("--alert-accent", look.accent_color);
    set("--alert-font", look.font !== undefined && `"${look.font}", "Segoe UI", system-ui, sans-serif`);
    set("--alert-fade", look.animation_seconds !== undefined && look.animation_seconds * 1000 + "ms");
  }

  function fadeMs(look) {
    return (look.animation_seconds !== undefined ? look.animation_seconds : 0.4) * 1000;
  }

  // one canvas pixel in pixels of this page (the frame of the editor is shrunk with zoom, which keeps 1920)
  const unit = () => stage.offsetWidth / CANVAS_WIDE;

  // edit mode: a free item can be dragged on the canvas; where its anchor ends up (the left end, middle or right
  // end of its top edge, by its alignment) goes to the editor with the item's place in the alert's list
  function makeDraggable(element, canvas, index, align, widens) {
    element.classList.add("draggable");
    const nudge = (dx, dy) => {  // the arrow keys: its spot in percent of the canvas, one canvas pixel a step
      const keep = value => Math.round(value * 100) / 100;
      const x = keep(parseFloat(element.style.left) + dx / CANVAS_WIDE * 100);
      const y = keep(parseFloat(element.style.top) + dy / CANVAS_HIGH * 100);
      element.style.left = x + "%";
      element.style.top = y + "%";
      tellLater({type: "toolbox_alert_item", index, x, y});
    };
    if (markedKey === index) mark(element, index, nudge, false);
    element.addEventListener("pointerdown", down => {
      down.preventDefault();
      down.stopPropagation();  // this item moves, not the list
      element.setPointerCapture(down.pointerId);
      const now = element.getBoundingClientRect();
      const anchorX = align === "left" ? now.left : align === "right" ? now.right : now.left + now.width / 2;
      const grabX = down.clientX - anchorX;
      const grabY = down.clientY - now.top;  // an item hangs from its top edge
      const clamp = value => Math.round(Math.max(-100, Math.min(value, 200)) * 10) / 10;
      const spot = event => {
        const box = canvas.getBoundingClientRect();
        return [clamp((event.clientX - grabX - box.left) / box.width * 100),
                clamp((event.clientY - grabY - box.top) / box.height * 100)];
      };
      let moved = false;
      const move = event => {
        if (!moved && Math.hypot(event.clientX - down.clientX, event.clientY - down.clientY) < 4) return;
        moved = true;
        const [x, y] = spot(event);
        element.style.left = x + "%";
        element.style.top = y + "%";
      };
      const up = event => {
        element.removeEventListener("pointermove", move);
        element.removeEventListener("pointerup", up);
        mark(element, index, nudge);
        if (!moved) return;
        const [x, y] = spot(event);
        parent.postMessage({type: "toolbox_alert_item", index, x, y}, "*");
      };
      element.addEventListener("pointermove", move);
      element.addEventListener("pointerup", up);
    });
    if (widens) makeWidenable(element, canvas, index, align, nudge);
  }

  // edit mode: a handle on a free text's side sets how wide it may be (percent of the canvas) before its words
  // wrap, so it fits a box on a card (his round 76). It sits on the side away from where the item is anchored;
  // an item anchored at its middle grows on both sides.
  function makeWidenable(element, canvas, index, align, nudge) {
    const handle = document.createElement("div");
    handle.className = "widen" + (align === "right" ? " left" : "");
    element.appendChild(handle);
    handle.addEventListener("pointerdown", down => {
      down.preventDefault();
      down.stopPropagation();  // the item gets wider, it doesn't move
      handle.setPointerCapture(down.pointerId);
      const start = element.getBoundingClientRect().width;
      const grows = align === "center" ? 2 : align === "right" ? -1 : 1;
      const width = event => {
        const wide = (start + (event.clientX - down.clientX) * grows) / canvas.getBoundingClientRect().width * 100;
        return Math.round(Math.max(1, Math.min(wide, 100)) * 10) / 10;
      };
      const move = event => { element.style.width = width(event) + "%"; };
      const up = event => {
        handle.removeEventListener("pointermove", move);
        handle.removeEventListener("pointerup", up);
        move(event);
        mark(element, index, nudge);
        parent.postMessage({type: "toolbox_alert_width", index, width: width(event)}, "*");
      };
      handle.addEventListener("pointermove", move);
      handle.addEventListener("pointerup", up);
    });
  }

  // edit mode: a handle on a picture's or video's corner makes it higher or lower (its width follows); the new
  // height (pixels of the canvas) goes to the editor
  function makeResizable(element, index) {
    const handle = document.createElement("div");
    handle.className = "resize";
    element.appendChild(handle);
    handle.addEventListener("pointerdown", down => {
      down.preventDefault();
      down.stopPropagation();  // the picture changes size, nothing moves
      handle.setPointerCapture(down.pointerId);
      const screen = stage.getBoundingClientRect().height;
      const start = element.getBoundingClientRect().height;
      const height = event => Math.round(Math.max(10, (start + event.clientY - down.clientY) / screen * CANVAS_HIGH));
      const move = event => {
        element.style.height = height(event) + "px";
        element.classList.add("sized");
      };
      const up = event => {
        handle.removeEventListener("pointermove", move);
        handle.removeEventListener("pointerup", up);
        move(event);
        parent.postMessage({type: "toolbox_alert_item_size", index, size: height(event)}, "*");
      };
      handle.addEventListener("pointermove", move);
      handle.addEventListener("pointerup", up);
    });
  }

  // edit mode: a click marks the list or a free item (his round 72); the arrow keys then move it one pixel of
  // the 1920 wide canvas, with Shift ten. What is marked stays marked when the editor sends the alert again
  // (markedKey: "alert" or the item's place in the list).
  let marked = null;
  let markedKey = null;
  let nudged = null;
  // focus: false when the editor sent the alert again (a field there was typed in): the keys stay in that field
  // (his round 85: "it will remove my cursor after one letter")
  function mark(element, key, nudge, focus = true) {
    for (const old of document.querySelectorAll(".marked")) old.classList.remove("marked");
    element.classList.add("marked");
    marked = {element, nudge};
    markedKey = key;
    // the keys must come here: a drag's preventDefault keeps the focus on the editor page around this frame
    // (his round 74: "arrow keys does nothing")
    if (focus) window.focus();
  }
  if (EDIT) {
    addEventListener("keydown", event => {
      const step = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[event.key];
      if (!step || !marked || !marked.element.isConnected) return;
      event.preventDefault();
      const by = event.shiftKey ? 10 : 1;
      marked.nudge(step[0] * by, step[1] * by);
    });
  }
  // the spot goes to the editor once the keys rest (not one save per key press)
  const tellLater = message => {
    clearTimeout(nudged);
    nudged = setTimeout(() => parent.postMessage(message, "*"), 400);
  };

  // where the list's middle is, in percent of the screen (also for a list at top / middle / bottom)
  function middle(spot) {
    const screen = stage.getBoundingClientRect(), now = spot.getBoundingClientRect();
    return [(now.left + now.width / 2 - screen.left) / screen.width * 100,
            (now.top + now.height / 2 - screen.top) / screen.height * 100];
  }

  // the list's middle may go this far: far enough for the whole list to be outside the frame (his round 72);
  // "Set to center" in the editor brings it back
  const OUTSIDE = 100;
  const roundSpot = value => Math.round(Math.max(-OUTSIDE, Math.min(value, 100 + OUTSIDE)) * 10) / 10;

  // edit mode: the list can be dragged anywhere on the screen, also out of it; where its middle ends up goes to
  // the editor. A click without moving marks it for the arrow keys.
  function makeMovable(list, spot) {
    const place = (x, y) => {
      spot.classList.add("free");
      spot.style.left = x + "%";
      spot.style.top = y + "%";
    };
    const nudge = (dx, dy) => {
      // from the spot it has, not a measured one: a pixel is 0.05 % of the width, and a middle measured a hair
      // below its spot rounded back to it, so Right moved once and then stuck (his round 76)
      const [x, y] = spot.classList.contains("free")
        ? [parseFloat(spot.style.left), parseFloat(spot.style.top)] : middle(spot);
      const fine = value => Math.round(Math.max(-OUTSIDE, Math.min(value, 100 + OUTSIDE)) * 100) / 100;
      const spotX = fine(x + dx / CANVAS_WIDE * 100), spotY = fine(y + dy / CANVAS_HIGH * 100);
      place(spotX, spotY);
      tellLater({type: "toolbox_alert_spot", x: spotX, y: spotY});
    };
    if (markedKey === "alert") mark(list, "alert", nudge, false);
    list.addEventListener("pointerdown", down => {
      down.preventDefault();
      list.setPointerCapture(down.pointerId);
      const screen = stage.getBoundingClientRect();
      const now = spot.getBoundingClientRect();
      const grabX = down.clientX - (now.left + now.width / 2);
      const grabY = down.clientY - (now.top + now.height / 2);
      const where = event => [roundSpot((event.clientX - grabX - screen.left) / screen.width * 100),
                              roundSpot((event.clientY - grabY - screen.top) / screen.height * 100)];
      let moved = false;
      const move = event => {
        if (!moved && Math.hypot(event.clientX - down.clientX, event.clientY - down.clientY) < 4) return;
        moved = true;
        spot.classList.add("moving");
        place(...where(event));
      };
      const up = event => {
        list.removeEventListener("pointermove", move);
        list.removeEventListener("pointerup", up);
        spot.classList.remove("moving");
        mark(list, "alert", nudge);
        if (!moved) return;
        const [x, y] = where(event);
        parent.postMessage({type: "toolbox_alert_spot", x, y}, "*");
      };
      list.addEventListener("pointermove", move);
      list.addEventListener("pointerup", up);
    });
  }

  // one item that is seen: a text, or a picture / gif / video
  function itemElement(item, alert, still) {
    const element = document.createElement("div");
    element.className = "item item-" + item.kind;
    element.dataset.index = item.index;
    if (item.kind === "text") {
      element.innerHTML = textHtml(item.text, alert.highlights || []);
      if (item.lines) {  // at most that many lines, the rest cut with "…" (inside, so the editor's outline isn't cut)
        const clamp = document.createElement("div");
        clamp.className = "clamp";
        clamp.style.webkitLineClamp = item.lines;
        clamp.append(...element.childNodes);
        element.appendChild(clamp);
      }
      if (item.size) element.style.fontSize = item.size + "px";
      if (item.color) {  // the item's own colour also for the name and amount in its words (round 76)
        element.style.color = item.color;
        element.style.setProperty("--alert-accent", item.color);
      }
      if (item.font) element.style.fontFamily = `"${item.font}", "Segoe UI", system-ui, sans-serif`;
      if (item.outline_width) {  // an outline instead of the shadow (his round 104)
        element.classList.add("outlined");
        element.style.setProperty("--outline-width", item.outline_width * 2 + "px");
        if (item.outline_color) element.style.setProperty("--outline-color", item.outline_color);
      }
      if (item.align) element.style.textAlign = item.align;
      if (item.free && item.width) element.style.width = item.width + "%";  // its words wrap inside
      return element;
    }
    const shown = document.createElement(item.video ? "video" : "img");
    shown.src = item.file;
    shown.draggable = false;
    if (item.video) {
      const volume = Math.max(0, Math.min((alert.volume ?? 1) * (item.volume ?? 1), 1));
      Object.assign(shown, {autoplay: true, loop: Boolean(still), playsInline: true, volume});
      shown.muted = Boolean(still) || volume === 0;
    }
    element.appendChild(shown);
    if (item.size) {  // exactly that high, its width follows
      element.style.height = item.size + "px";
      element.classList.add("sized");
    }
    return element;
  }

  // the steps of the alert's own animation (his round 104) as keyframes: each moves the whole alert to x / y
  // (canvas pixels from its place) and size in its seconds, then it stays there its wait
  function stepFrames(steps) {
    const total = steps.reduce((sum, step) => sum + (step.seconds || 0) + (step.wait || 0), 0);
    const where = step => `translate(${(step.x || 0) * unit()}px, ${(step.y || 0) * unit()}px) scale(${(step.size ?? 100) / 100})`;
    if (!total) return {frames: [{transform: where(steps[steps.length - 1])}, {transform: where(steps[steps.length - 1])}], ms: 1};
    const frames = [{offset: 0, transform: "none", easing: "ease-in-out"}];
    let time = 0;
    for (const step of steps) {
      time += step.seconds || 0;
      frames.push({offset: time / total, transform: where(step), easing: "ease-in-out"});
      if (step.wait) {
        time += step.wait;
        frames.push({offset: time / total, transform: where(step), easing: "ease-in-out"});
      }
    }
    return {frames, ms: total * 1000};
  }

  function show(alert, still) {
    clear();
    const look = alert.look || {};
    const box = document.createElement("div");  // the whole alert: comes in and goes out
    box.className = "alert";
    applyLook(box, look);
    const moves = document.createElement("div");  // the canvas the items are on: its own steps move it
    moves.className = "moves " + (look.place || DEFAULT_PLACE);
    box.appendChild(moves);
    const list = document.createElement("div");
    list.className = "list";
    const spot = document.createElement("div");
    spot.className = "spot";
    spot.appendChild(list);
    if (look.place === "free") {
      spot.classList.add("free");
      spot.style.left = (look.screen_x !== undefined ? look.screen_x : 50) + "%";
      spot.style.top = (look.screen_y !== undefined ? look.screen_y : 50) + "%";
    }
    moves.appendChild(spot);
    const playLater = [];
    for (const item of alert.items || []) {
      if (item.kind === "sound") {
        if (item.file) playLater.push(item);
        continue;
      }
      const element = itemElement(item, alert, still);
      if (item.free) {
        const align = item.align || "center";
        element.classList.add("free", "align-" + align);
        element.style.left = (item.x ?? 50) + "%";
        element.style.top = (item.y ?? 50) + "%";
        moves.appendChild(element);
        if (EDIT && !item.locked) makeDraggable(element, moves, item.index, align, item.kind === "text");
      } else {
        list.appendChild(element);
      }
      if (EDIT && item.kind !== "text" && !item.locked) makeResizable(element, item.index);
      if (EDIT && item.locked) element.classList.add("locked");  // his round 106: it can't move by accident
    }
    if (!list.children.length) spot.remove();
    stage.appendChild(box);
    // it grows, shrinks and turns around the list's middle (the canvas's middle when everything is free)
    // (both are as big as the canvas, so percent of them is percent of the canvas)
    const setOrigin = () => {
      const [x, y] = spot.isConnected ? middle(spot) : [50, 50];
      box.style.transformOrigin = moves.style.transformOrigin = `${x}% ${y}%`;
    };
    setOrigin();
    if (EDIT && spot.isConnected) makeMovable(list, spot);
    if (still) return;  // the editor's standing picture: no animation, no sound, no end
    // the animation, sounds and seconds start once the pictures can be drawn (his round 74: a fade in that began
    // while a gif was still being read looked much shorter than the fade out); at most READY_MS later
    box.style.visibility = "hidden";
    let started = false;
    const start = () => {
      if (started || !box.isConnected) return;
      started = true;
      setOrigin();  // the pictures have their size now
      box.style.visibility = "";
      const steps = look.animation_in === "custom" ? (look.steps || []) : [];
      if (steps.length) {
        const {frames, ms} = stepFrames(steps);
        moves.animate(frames, {duration: ms, fill: "forwards"});
      } else {
        box.style.animationName = "alert-in-" + (look.animation_in || "fade");
      }
      for (const item of playLater) {
        const sound = new Audio(item.file);
        sound.volume = Math.max(0, Math.min((alert.volume ?? 1) * (item.volume ?? 1), 1));
        sound.play().catch(() => {});  // a normal browser blocks sound until a click; OBS doesn't
        sounds.push(sound);
      }
      for (const video of box.querySelectorAll("video")) {
        if (!video.muted) video.play().catch(() => { video.muted = true; video.play().catch(() => {}); });
      }
      const fade = fadeMs(look);
      timer = setTimeout(() => {
        box.style.animationName = "alert-out-" + (look.animation_out || "fade");
        timer = setTimeout(() => { clear(); if (held) show(held, true); played(); }, fade);
      }, Math.max(alert.seconds * 1000 - fade, 0));
    };
    const pictures = [...box.querySelectorAll("img, video")].map(picture => picture.tagName === "VIDEO"
      ? new Promise(done => {
          if (picture.readyState >= 2) done();
          picture.addEventListener("loadeddata", done, {once: true});
          picture.addEventListener("error", done, {once: true});
        })
      : picture.decode().catch(() => {}));  // a picture that can't be read: the rest still shows
    Promise.all(pictures).then(start);
    setTimeout(start, READY_MS);
  }

  // The toolbox says "alive" every 15 s (api/overlay_line.py). A line that drops without a word leaves the
  // socket "open" forever, so after 40 s of nothing the page drops it itself and connects again.
  // ?ack=1: the page answers every message ({type: "got", n}), so the toolbox knows what didn't arrive.
  // The page keeps the toolbox's run and the last message id it got; coming back it says them
  // (?run=..&after=..) and the toolbox sends what it missed first (core/overlay/sent_messages.py).
  let socket = null;
  let heard = Date.now();
  // kept in the browser too, so a page that loads again (OBS refreshed the source) goes on where it was
  const KEPT = "toolbox-line:" + location.pathname + (new URLSearchParams(location.search).has("preview") ? ":preview" : "")
    + (ONLY ? ":" + ONLY : "");
  let run = null;
  let lastId = 0;
  try {
    const kept = JSON.parse(localStorage.getItem(KEPT)) || {};
    run = kept.run || null;
    lastId = Number(kept.lastId) || 0;
  } catch (e) {}
  const keep = () => { try { localStorage.setItem(KEPT, JSON.stringify({run, lastId})); } catch (e) {} };
  const address = () => {
    const query = new URLSearchParams(location.search);
    query.set("ack", "1");
    if (run !== null) { query.set("run", run); query.set("after", lastId); }
    return "?" + query;
  };
  // the first message on every line: a new page starts at the newest id; after a restart (another run) the
  // toolbox sends everything it kept, so the count starts again
  const hello = told => {
    if (told.run !== run) lastId = run === null ? told.last : 0;
    run = told.run;
    keep();
  };

  function connect() {
    const scheme = location.protocol === "https:" ? "wss://" : "ws://";
    // ?preview=1 (the toolbox's own preview) goes along, so it isn't counted as a Browser source in OBS
    const mine = socket = new WebSocket(scheme + location.host + "/overlay/alerts/ws" + address());
    heard = Date.now();
    mine.onopen = () => { heard = Date.now(); };
    mine.onmessage = event => {
      heard = Date.now();
      const message = JSON.parse(event.data);
      if (message.n !== undefined) mine.send(JSON.stringify({type: "got", n: message.n}));
      if (message.id !== undefined) { lastId = Math.max(lastId, message.id); keep(); }
      if (message.type === "hello") hello(message);
      else if (message.type === "alert" && (!ONLY || message.alert.rule === ONLY)) play(message.alert);
      else if (message.type === "clear") { line.length = 0; playing = false; clear(); }
    };
    mine.onclose = () => { if (socket === mine) { socket = null; setTimeout(connect, 2000); } };
  }

  setInterval(() => {
    if (socket && Date.now() - heard > 40000) {
      const dead = socket;
      socket = null;
      dead.onclose = dead.onmessage = null;
      try { dead.close(); } catch (e) {}
      connect();
    }
  }, 5000);

  if (EDIT) {
    document.body.classList.add("edit");
    addEventListener("message", event => {
      const message = event.data || {};
      if (message.type === "hold") { held = message.alert; show(held, true); }
      else if (message.type === "play") show(message.alert);
    });
    parent.postMessage({type: "toolbox_alert_ready"}, "*");
  } else {
    connect();
  }
})();
