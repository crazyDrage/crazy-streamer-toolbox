// The Live deck while editing: drag a button to move it, drag its corner to change its size. Both snap to
// the page's cells. Python hears "tb_deck_spot" {index, x, y, w, h} when the button is let go somewhere new.
// Not editing: swipes and arrow keys turn the page, full screen, and Fit the screen (round 63).
(() => {
  if (window.tbDeckReady) return;
  window.tbDeckReady = true;
  let drag = null;
  let swallowClick = false;
  const clamp = (value, low, high) => Math.min(Math.max(value, low), high);

  document.addEventListener("pointerdown", (event) => {
    const tile = event.target.closest(".tb-deck-edit .tb-deck-button");
    if (!tile || event.button !== 0) return;
    const board = tile.closest(".tb-deck");
    const box = board.getBoundingClientRect();
    const columns = Number(board.dataset.columns);
    const rows = Number(board.dataset.rows);
    const start = { x: Number(tile.dataset.x), y: Number(tile.dataset.y), w: Number(tile.dataset.w),
      h: Number(tile.dataset.h) };
    drag = { tile, columns, rows, start, now: { ...start }, size: Boolean(event.target.closest(".tb-deck-grip")),
      fromX: event.clientX, fromY: event.clientY, cellW: box.width / columns, cellH: box.height / rows };
    tile.setPointerCapture(event.pointerId);
    event.preventDefault();
  });

  document.addEventListener("pointermove", (event) => {
    if (!drag) return;
    const dx = Math.round((event.clientX - drag.fromX) / drag.cellW);
    const dy = Math.round((event.clientY - drag.fromY) / drag.cellH);
    const { start, now, columns, rows, tile } = drag;
    if (drag.size) {
      now.w = clamp(start.w + dx, 1, columns - start.x);
      now.h = clamp(start.h + dy, 1, rows - start.y);
    } else {
      now.x = clamp(start.x + dx, 0, columns - start.w);
      now.y = clamp(start.y + dy, 0, rows - start.h);
    }
    tile.style.left = `${(now.x / columns) * 100}%`;
    tile.style.top = `${(now.y / rows) * 100}%`;
    tile.style.width = `${(now.w / columns) * 100}%`;
    tile.style.height = `${(now.h / rows) * 100}%`;
    tile.classList.add("tb-deck-dragged");
  });

  const end = () => {
    if (!drag) return;
    const { tile, start, now } = drag;
    drag = null;
    tile.classList.remove("tb-deck-dragged");
    if (now.x === start.x && now.y === start.y && now.w === start.w && now.h === start.h) return;
    swallowClick = true;  // letting go is not a click on the button
    setTimeout(() => { swallowClick = false; }, 300);
    emitEvent("tb_deck_spot", { index: Number(tile.dataset.index), ...now });
  };
  document.addEventListener("pointerup", end);
  document.addEventListener("pointercancel", end);

  // not editing: a swipe sideways or an arrow key goes to the next / last page ("tb_deck_turn" {by})
  let swipe = null;
  document.addEventListener("pointerdown", (event) => {
    const board = event.target.closest(".tb-deck");
    swipe = board && !board.classList.contains("tb-deck-edit") ? { x: event.clientX, y: event.clientY } : null;
  });
  document.addEventListener("pointerup", (event) => {
    if (!swipe) return;
    const dx = event.clientX - swipe.x;
    const dy = event.clientY - swipe.y;
    swipe = null;
    if (Math.abs(dx) < 80 || Math.abs(dy) > Math.abs(dx) / 2) return;
    swallowClick = true;  // a swipe that ends on a button doesn't press it
    setTimeout(() => { swallowClick = false; }, 300);
    emitEvent("tb_deck_turn", { by: dx < 0 ? 1 : -1 });
  });
  // Page Up / Down turn the page also while editing (his 11-18 pick 2); the arrows only when not editing
  document.addEventListener("keydown", (event) => {
    const page = { PageDown: 1, PageUp: -1 }[event.key];
    const arrow = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!(page || arrow) || !document.querySelector(".tb-deck")) return;
    if (document.querySelector(".q-dialog") || event.target.closest("input, textarea")) return;
    if (arrow && document.querySelector(".tb-deck-edit")) return;
    event.preventDefault();
    emitEvent("tb_deck_turn", { by: page || arrow });
  });

  // editing: Ctrl+C / X / V / Z, Delete, Escape on what is under the mouse ("tb_deck_key" {key, index, x, y};
  // index: the button under it or -1, x / y: the cell under it or -1)
  let mouseX = -1;
  let mouseY = -1;
  document.addEventListener("pointermove", (event) => { mouseX = event.clientX; mouseY = event.clientY; });
  document.addEventListener("keydown", (event) => {
    const board = document.querySelector(".tb-deck-edit");
    if (!board || document.querySelector(".q-dialog") || event.target.closest("input, textarea")) return;
    const letter = event.key.toLowerCase();
    const key = (event.ctrlKey || event.metaKey) && ["c", "x", "v", "z"].includes(letter) ? letter
      : ["Delete", "Backspace", "Escape"].includes(event.key) ? event.key : "";
    if (!key) return;
    event.preventDefault();
    const under = document.elementFromPoint(mouseX, mouseY);
    const tile = under && under.closest(".tb-deck-edit .tb-deck-button");
    const box = board.getBoundingClientRect();
    const inside = mouseX >= box.left && mouseX < box.right && mouseY >= box.top && mouseY < box.bottom;
    emitEvent("tb_deck_key", { key, index: tile ? Number(tile.dataset.index) : -1,
      x: inside ? Math.floor(((mouseX - box.left) / box.width) * Number(board.dataset.columns)) : -1,
      y: inside ? Math.floor(((mouseY - box.top) / box.height) * Number(board.dataset.rows)) : -1 });
  });

  // Fit the screen: the deck fills the width and the height left above the footer; the cells stretch, like in
  // full screen (his 12-10: "should fit the higth and width"). Full screen: the css
  let fitting = false;
  const fit = () => {
    fitting = false;
    const full = Boolean(document.fullscreenElement);
    const footer = document.querySelector(".q-footer");
    const bottom = window.innerHeight - (footer ? footer.offsetHeight : 0);
    document.querySelectorAll(".tb-deck").forEach((board) => {
      const fill = !full && board.dataset.fit === "screen";
      board.classList.toggle("tb-deck-fill", fill);
      if (!fill) {
        board.style.height = "";
        return;
      }
      const least = Number(board.dataset.rows) * 16;
      board.style.height = `${Math.max(least, bottom - board.getBoundingClientRect().top - 8)}px`;
      // the page's own padding below the deck would still make it scroll: take that off too
      const over = document.documentElement.scrollHeight - window.innerHeight;
      if (over > 0) board.style.height = `${Math.max(least, board.offsetHeight - over)}px`;
    });
    document.querySelectorAll(".tb-deck-text").forEach(fitText);
  };
  // a button with only text (his 12-10): the biggest text that still fits it, found by halving (8 tries)
  const sized = new WeakSet();
  const fitText = (face) => {
    if (!sized.has(face)) { sized.add(face); resized.observe(face); }
    const label = face.querySelector(".tb-deck-label");
    if (!label || !face.clientHeight) return;
    // the label keeps its whole height (live_deck.css): it fits when it is no higher than the inside of the button
    // and no word sticks out sideways (1 px for rounding)
    const style = getComputedStyle(face);
    const room = face.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
    const fits = () => label.scrollWidth <= label.clientWidth + 1 && label.offsetHeight <= room + 1;
    const least = 8;
    const largest = () => {
      let low = least;
      let high = Math.max(low, face.clientHeight);
      for (let i = 0; i < 8; i++) {
        const middle = (low + high) / 2;
        label.style.fontSize = `${middle}px`;
        if (fits()) low = middle; else high = middle;
      }
      return Math.floor(low);
    };
    label.style.overflowWrap = "";
    label.style.fontSize = `${least}px`;
    // one word too long even at the smallest size: then it may break inside the word
    if (!fits()) label.style.overflowWrap = "anywhere";
    label.style.fontSize = `${largest()}px`;
  };
  // a button changing size (dragged bigger in edit mode, the deck refitted): its text again
  const resized = new ResizeObserver(() => fitSoon());
  const fitSoon = () => { if (!fitting) { fitting = true; requestAnimationFrame(fit); } };
  window.addEventListener("resize", fitSoon);
  document.addEventListener("fullscreenchange", fitSoon);
  new MutationObserver(fitSoon).observe(document.documentElement, { childList: true, subtree: true });

  // his 12-23: "If I have full screen on my tablet, I will get reset to the browser mode, after a toolbox restart".
  // A browser only goes full screen from a tap, so it can't come back by itself: this browser remembers that it
  // was in full screen (localStorage), and after the page loaded again a cover asks for that one tap. Leaving full
  // screen (Esc, Leave full screen) forgets it; the page going away (a restart reloads it) doesn't.
  const WANT = "tbLiveFullScreen";
  let leaving = false;
  window.addEventListener("beforeunload", () => { leaving = true; });
  window.addEventListener("pagehide", () => { leaving = true; });
  document.addEventListener("fullscreenchange", () => {
    if (document.fullscreenElement) {
      localStorage.setItem(WANT, "1");
    } else {
      setTimeout(() => { if (!leaving) localStorage.removeItem(WANT); }, 1500);  // not when it's a reload
    }
  });
  const askBack = () => {
    if (localStorage.getItem(WANT) !== "1" || document.fullscreenElement || document.querySelector(".tb-full-again")) return;
    const cover = document.createElement("div");
    cover.className = "tb-full-again";
    cover.innerHTML = '<div class="tb-full-again-box"><div class="tb-full-again-title">Tap to go back to full screen</div>'
      + '<button type="button" class="tb-full-again-stay">Stay in the window</button></div>';
    cover.addEventListener("click", (event) => {
      event.stopPropagation();
      event.preventDefault();
      cover.remove();
      if (event.target.closest(".tb-full-again-stay")) {
        localStorage.removeItem(WANT);
        return;
      }
      document.documentElement.requestFullscreen().catch((e) => console.warn("full screen:", e));
    }, true);
    document.body.appendChild(cover);
  };
  if (document.body) askBack(); else document.addEventListener("DOMContentLoaded", askBack);

  document.addEventListener("click", (event) => {
    if (!swallowClick) return;
    swallowClick = false;
    event.stopPropagation();
    event.preventDefault();
  }, true);
})();
