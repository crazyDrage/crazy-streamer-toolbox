// Draws a StreamElements "Element" (their newer kind of widget) from its settings, the toolbox's own way: an
// Element has no code of its own, it is a canvas size and a list of states, each with pictures, videos, sounds
// and texts ("compositeFields") that have a place, a look and an animation. A state without a condition is
// always there (background, idle, foreground: labels like "latest follower"); a state with one is shown when an
// event fits it (an alert: follow, sub, tip, cheer, raid, gifted subs), one after the other.
// Runs on a widget page (widget.js): the widget's JS part is TOOLBOX_ELEMENT.show(<the settings>), and the
// events come the way every widget gets them (onWidgetLoad, onEventReceived, onSessionUpdate).
// A file named without an address is in the widget's media folder (fetched when the Element was imported).
// The widget editor's own additions (ElementDesign): shapes, goal bars (toolbox.goal), tickers of the recent
// ones (toolbox.ticker), a layer that is off or in front of the alerts (toolbox.off / toolbox.front), a
// condition by chance ({"var": "random"}, new for each event), event lists (toolbox.list: event_entry.js draws
// them; chat messages too, and a message a moderator deletes goes from the list).
(() => {
  const MEDIA = "/overlay/widget/" + encodeURIComponent(window.TOOLBOX_WIDGET.name) + "/media/";
  const LAYER = {background: 1, static: 2, foreground: 4};  // alerts are layer 3
  const LONGEST = 60000;  // an alert whose video never ends is taken away after this

  let config = null;
  let root = null;
  let session = {};
  let currency = "$";
  // the variables with a name in texts (his 12-11), by that name in lower case: [Sub points] shows one
  let variables = {};
  const named = values => Object.fromEntries(Object.entries(values || {}).map(([k, v]) => [k.toLowerCase(), v]));
  variables = named(window.TOOLBOX_VARIABLES);
  // the texts that are always there: [box, field, the last event an "Update text" gave it]; filled again when the
  // session data or a variable changes
  const labels = [];
  const reacting = [];  // the pieces that are always there and move when an event comes (the widget editor's)
  const waiting = [];  // events whose alert is still to come
  const lists = [];  // the event lists that are always there: {name, list, settings}
  let showing = false;

  const seconds = text => (parseFloat(text) || 0) * (String(text).trim().endsWith("ms") ? 1 : 1000);
  const address = href => /^(https?:)?\/\//.test(href) || href.startsWith("/") ? href : MEDIA + href;
  // the widget editor's animations (the alert editor's names): how a piece comes in, goes out, or moves on an
  // event. A slide starts or ends outside the canvas. StreamElements' own (fade-in, ...) are a fade
  const away = () => config.boundingBox.height;
  const wide = () => config.boundingBox.width;
  const COMING = {
    fade: () => [{opacity: 0}, {}],
    slide_down: () => [{transform: `translateY(${-away()}px)`}, {transform: "none"}],
    slide_up: () => [{transform: `translateY(${away()}px)`}, {transform: "none"}],
    slide_left: () => [{transform: `translateX(${wide()}px)`}, {transform: "none"}],
    slide_right: () => [{transform: `translateX(${-wide()}px)`}, {transform: "none"}],
    zoom: () => [{opacity: 0, transform: "scale(0.5)"}, {transform: "none"}],
    pop: () => [{opacity: 0, transform: "scale(0.5)"}, {opacity: 1, transform: "scale(1.1)", offset: 0.7},
                {transform: "none"}],
  };
  const GOING = {
    fade: () => [{}, {opacity: 0}],
    slide_up: () => [{transform: "none"}, {transform: `translateY(${-away()}px)`}],
    slide_down: () => [{transform: "none"}, {transform: `translateY(${away()}px)`}],
    slide_left: () => [{transform: "none"}, {transform: `translateX(${-wide()}px)`}],
    slide_right: () => [{transform: "none"}, {transform: `translateX(${wide()}px)`}],
    zoom: () => [{transform: "none"}, {opacity: 0, transform: "scale(0.5)"}],
  };
  const REACTIONS = {
    pop: [{transform: "none"}, {transform: "scale(1.25)", offset: 0.4}, {transform: "none"}],
    shake: [0, -14, 14, -10, 10, -5, 0].map(x => ({transform: `translateX(${x}px)`})),
    jump: [{transform: "none"}, {transform: "translateY(-40px)", offset: 0.4}, {transform: "none", offset: 0.7},
           {transform: "translateY(-12px)", offset: 0.85}, {transform: "none"}],
    pulse: [{opacity: 1}, {opacity: 0.3}, {opacity: 1}, {opacity: 0.3}, {opacity: 1}],
    spin: [{transform: "rotate(0)"}, {transform: "rotate(360deg)"}],
    flash: [{filter: "none"}, {filter: "brightness(2.5)", offset: 0.3}, {filter: "none"}],
  };
  const file = (field, kind) => (field.media || []).find(m => String(m.mimeType || "").startsWith(kind) && m.role !== "placeholder");

  // {event.data.username}, {session.twitch.follower-latest.name}: the session data is the same for every platform.
  // A plain name ({bpm}, [Sub points]): the event's own value of that name first, then a variable with that name in
  // texts; null when it is neither (the text keeps it as written)
  const shown = value => value === undefined || value === null ? "" : typeof value === "object" ? JSON.stringify(value) : String(value);
  function lookup(path, event, nth) {
    const parts = path.trim().split(".");
    if (parts[0] !== "session" && parts[0] !== "event") {
      const name = path.trim();
      const data = event ? (event.data || event) : null;
      if (data && Object.prototype.hasOwnProperty.call(data, name)) return shown(data[name]);
      if (Object.prototype.hasOwnProperty.call(variables, name.toLowerCase())) return shown(variables[name.toLowerCase()]);
      return null;
    }
    let value;
    if (parts[0] === "session") {
      value = session;
      parts.splice(0, 2);
      if (nth !== undefined && parts[0]) {  // a ticker: the nth of the recent ones instead of the latest
        value = (session[parts[0].replace(/-latest$/, "-recent")] || [])[nth];
        parts.shift();
      }
    } else if (parts[0] === "event") {
      value = event || {data: {currency}};
      parts.shift();
    }
    for (const part of parts) value = value === undefined || value === null ? undefined : value[part];
    return value === undefined || value === null ? "" : String(value);
  }

  // a goal bar: how far the count is, and its words ({value} / {target}, {percent})
  function fillGoal(box, field) {
    const goal = (field.toolbox || {}).goal || {};
    // a variable by its name in texts (his round 105), else the stream data's count
    const value = Number(goal.variable ? lookup(goal.variable) : lookup("session.twitch." + (goal.value || "follower-session.count"))) || 0;
    const target = Math.max(Number(goal.target) || 1, 1);
    const percent = Math.min(100, Math.floor(value / target * 100));
    box.tbFill.style.width = percent + "%";
    box.tbLabel.textContent = String(goal.label ?? "{value} / {target}").replaceAll("{value}", value)
      .replaceAll("{target}", target).replaceAll("{percent}", percent + "%");
  }

  // the recent ones a ticker names, newest first, as {name, amount}: a list variable's entries by its name in texts
  // (his round 105: the twitch_variables lists, [{user, amount, at}], newest last), else the stream data's recent ones
  function recentOf(ticker) {
    if (!ticker.variable) return session[ticker.kind + "-recent"] || [];
    const list = variables[ticker.variable.toLowerCase()];
    if (!Array.isArray(list)) return [];
    return list.slice().reverse().map(entry => entry !== null && typeof entry === "object"
      ? {name: entry.user ?? entry.name ?? entry.username ?? "", amount: entry.amount} : {name: shown(entry)});
  }

  // the editor's ticker: the recent ones' names (and amounts), running along, in a row, or one per line
  function fillTicker(box, field) {
    const ticker = field.toolbox.ticker;
    const sign = ticker.kind === "tip" ? currency : "";
    const names = recentOf(ticker).slice(0, ticker.count || 10).map(entry =>
      String(entry.name || "") + (ticker.amount && entry.amount ? ` (${sign}${entry.amount})` : ""));
    const between = ticker.look === "lines" ? "\n" : String(ticker.between ?? " ");
    const line = document.createElement(ticker.look === "run" ? "div" : "span");
    names.forEach((name, nth) => {
      const filled = document.createElement("span");
      Object.assign(filled.style, field.highlightedStyle || {});
      filled.textContent = name;
      line.append(filled);
      if (ticker.look === "run" || nth < names.length - 1) line.append(between);
    });
    box.append(line);
    if (ticker.look !== "run" || !names.length) return;
    line.style.display = "inline-block";
    line.style.whiteSpace = "pre";
    const once = [...line.childNodes];
    const times = line.offsetWidth ? 2 * Math.min(Math.ceil(box.clientWidth / line.offsetWidth), 50) : 2;
    for (let copy = 1; copy < times; copy++) line.append(...once.map(node => node.cloneNode(true)));
    const round = seconds(((field.animation || {}).static || {}).animationDuration) || 10000;
    line.animate([{transform: "translateX(0)"}, {transform: "translateX(-50%)"}], {duration: round * 2, iterations: Infinity});
  }

  // the words of a text field: what is filled in gets the field's highlight look
  function fillText(box, field, event) {
    if (field.type === "goal") return fillGoal(box, field);
    box.replaceChildren();
    if (field.type === "latestTicker" && (field.toolbox || {}).ticker) return fillTicker(box, field);
    const content = (field.text || []).map(line => line.content || "").join("\n");
    // the text's emoji dictionary (his 11-16): one of the event's values; its words show as their pictures
    const emoji = ((field.toolbox || {}).emoji) || null;
    const words = emoji && emoji.dict && event && window.TOOLBOX_ENTRY
      ? TOOLBOX_ENTRY.dictionary((event.data || {})[emoji.dict]) : null;
    const put = (into, text) => words ? TOOLBOX_ENTRY.withEmoji(into, text, words, Number(emoji.size) || 0, {})
      : into.append(text);
    // {name} and [name] (his 12-11: "we support {} and []"); one that is no value stays as written, but the
    // values of an event it updates on stay empty until that event comes (his 12-12: no [heart_rate] on stream)
    const waits = valuesToCome(field);
    const say = (text, nth) => {
      let at = 0;
      for (const found of text.matchAll(/\{([^{}\[\]]+)\}|\[([^{}\[\]]+)\]/g)) {
        put(box, text.slice(at, found.index));
        at = found.index + found[0].length;
        const value = lookup(found[1] ?? found[2], event, nth);
        if (value === null && !waits(found[1] ?? found[2])) { put(box, found[0]); continue; }
        if (value === null) continue;
        const filled = document.createElement("span");
        Object.assign(filled.style, field.highlightedStyle || {});
        put(filled, value);
        box.append(filled);
      }
      put(box, text.slice(at));
    };
    if (field.type !== "latestTicker") return say(content);
    // a ticker names the latest one many times: each time is the next of the recent ones, as many as there are
    const line = document.createElement("div");
    line.style.display = "inline-block";
    const outer = box;
    box = line;
    content.split(/(?<=\/)/).forEach((piece, nth) => {
      const names = [...piece.matchAll(/\{session\.[^.}]+\.([^.}]+)-latest/g)].map(found => found[1]);
      if (names.every(name => (session[name + "-recent"] || [])[nth])) say(piece, nth);
    });
    outer.append(line);
    // it runs round: as many times side by side as fill the strip, and all of that twice
    const once = [...line.childNodes];
    const times = once.length && line.offsetWidth ? 2 * Math.min(Math.ceil(outer.clientWidth / line.offsetWidth), 50) : 1;
    for (let copy = 1; copy < times; copy++) line.append(...once.map(node => node.cloneNode(true)));
    const round = seconds(((field.animation || {}).static || {}).animationDuration) || 8000;
    line.animate([{transform: "translateX(0)"}, {transform: "translateX(-50%)"}], {duration: round * 2, iterations: Infinity});
  }

  // whether a piece shows: what a flow said last (box Widget item, his 12-27), else hidden only when it starts
  // hidden ("Hidden until a box shows it")
  function itemShown(name, field) {
    const told = (window.TOOLBOX_ITEMS || {})[name];
    return told === undefined ? !(field.toolbox || {}).hidden : Boolean(told);
  }

  function showItems() {
    if (!root) return;
    for (const box of root.querySelectorAll("[data-item]")) {
      box.style.visibility = itemShown(box.dataset.item, {toolbox: {hidden: box.dataset.hidden === "1"}})
        ? "" : "hidden";
    }
  }

  function make(field, name) {
    const box = makeBox(field);
    if (box && name !== undefined) {
      box.dataset.item = name;
      if ((field.toolbox || {}).hidden) box.dataset.hidden = "1";
      if (!itemShown(name, field)) box.style.visibility = "hidden";
    }
    return box;
  }

  function makeBox(field) {
    let box = null;
    if (field.type === "image" && file(field, "image")) {
      box = document.createElement("img");
      box.src = address(file(field, "image").href);
    } else if (field.type === "video" && file(field, "video")) {
      box = document.createElement("video");
      box.src = address(file(field, "video").href);
      box.volume = Math.max(0, Math.min(Number(field.volume ?? 1), 1));
      box.playbackRate = Number(field.playbackRate) || 1;
      box.playsInline = true;
    } else if (field.type === "shape") {
      box = document.createElement("div");
    } else if (field.type === "goal") {
      box = document.createElement("div");
      box.style.overflow = "hidden";
      box.tbFill = document.createElement("div");
      box.tbFill.style.cssText = "position: absolute; left: 0; top: 0; bottom: 0; width: 0; transition: width 0.8s ease";
      Object.assign(box.tbFill.style, field.fillStyle || {});
      box.tbLabel = document.createElement("div");
      box.tbLabel.style.cssText = "position: absolute; inset: 0; display: flex; align-items: center; " +
        "justify-content: center; white-space: nowrap";
      box.append(box.tbFill, box.tbLabel);
    } else if (field.type === "eventList") {
      box = document.createElement("div");
      box.style.overflow = "hidden";
    } else if (field.type === "alert" && ((field.toolbox || {}).alert || {}).id) {
      // one of the Alerts tool's alerts (his round 105: "custom overlays with all alerts in it"): its own overlay
      // page in the piece, shrunk like the canvas into the piece's box, showing only that alert
      box = document.createElement("iframe");
      box.src = "/overlay/alerts?alert=" + encodeURIComponent(field.toolbox.alert.id);
      box.style.border = "0";
      box.style.background = "transparent";
      box.setAttribute("allowtransparency", "true");
    } else if (field.type === "text" || field.type === "latestTicker") {
      box = document.createElement("div");
      box.style.whiteSpace = field.type === "text" ? "pre-wrap" : "nowrap";  // (a ticker's own style may say)
      if (field.type === "latestTicker") box.style.overflow = "hidden";
      for (const font of (field.media || []).filter(m => m.role === "font-face" && m.href)) addFont(address(font.href));
    }
    if (box) {
      box.style.position = "absolute";
      Object.assign(box.style, field.style || {});
    }
    return box;
  }

  function addFont(href) {
    if ([...document.styleSheets].some(sheet => sheet.href && sheet.href.endsWith(href))) return;
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = href;
    document.head.append(link);
  }

  // a video starts; a page that may not play sound yet (a browser before a click, not OBS) plays it silent
  function play(video) {
    return video.play().catch(() => { video.muted = true; return video.play(); }).catch(() => {});
  }

  function layer(state, event) {
    const box = document.createElement("div");
    const front = (state.toolbox || {}).front ?? state.referenceId === "foreground";
    box.style.cssText = "position: absolute; inset: 0; z-index: " +
      (event ? 3 : front ? LAYER.foreground : state.referenceId === "background" ? LAYER.background : LAYER.static);
    root.append(box);
    return box;
  }

  // an event list (the widget editor's): the last entries again if he wants them (kept in the widget's store)
  function eventList(name, field, box) {
    const settings = (field.toolbox || {}).list || {};
    const own = "/overlay/widget/" + encodeURIComponent(window.TOOLBOX_WIDGET.name);
    const list = TOOLBOX_ENTRY.list(box, settings, {media: address, local: own + "/local?path=",
      scale: () => innerWidth / config.boundingBox.width});
    const kept = {name, list, settings, key: "toolbox-event-list:" + name, timer: null};
    lists.push(kept);
    if (settings.keep !== false) {
      SE_API.store.get(kept.key).then(saved => {
        for (const one of Array.isArray(saved) ? saved : []) list.add(one.kind, one.data || {}, one.at, true);
      }).catch(() => {});
    }
  }

  // what the lists show now, kept a moment after the last change (one write for a burst of chat)
  function keepLists() {
    for (const kept of lists) {
      if (kept.settings.keep === false) continue;
      clearTimeout(kept.timer);
      kept.timer = setTimeout(() => SE_API.store.set(kept.key, kept.list.entries()).catch(() => {}), 2000);
    }
  }

  // which of the lists' events a widget event is (an entry's "event"), null for none of theirs
  function listKind(listener, told) {
    if (!told) return null;
    if (listener === "message") return "message";
    const event = elementEvent(listener, told);
    if (!event || (event.type === "subscriber" && event.data.gifted)) return null;  // a gift bomb: its gifter's entry
    return event.type === "follow" ? "follower" : event.type;
  }

  // an entry's values (the editor gives them: the event types' of Overlay → Events), each by its name: what the
  // event has under that name, else under one of its other names ("also known as": StreamElements' words, so a
  // test button's event fills them too), else its default
  function listData(told, values) {
    const inner = told.data && typeof told.data === "object" ? told.data : {};
    const data = {};
    for (const value of values || []) {
      const names = [value.name, ...(value.aka || [])];
      let found = names.map(name => told[name]).find(one => one !== undefined && one !== "");
      if (found === undefined) found = names.map(name => inner[name]).find(one => one !== undefined && one !== "");
      if (value.name === "tier" && /^[123]000$/.test(String(found))) found = String(found)[0];  // 2000 → 2
      data[value.name] = found ?? value.default ?? "";
    }
    return data;
  }

  function toLists(listener, told) {
    if (!lists.length) return;
    if (listener === "delete-message") {
      lists.forEach(kept => kept.list.drop((kind, data) => data.message_id && data.message_id === told.msgId));
    } else if (listener === "delete-messages") {
      lists.forEach(kept => kept.list.drop((kind, data) => kind === "message" && (!told.userId || data.user_id === told.userId)));
    } else {
      const kind = listKind(listener, told);
      if (!kind) return;
      for (const kept of lists) {
        const entry = (kept.settings.entries || []).find(one => one.event === kind);
        if (entry) kept.list.add(kind, listData(told, entry.values));
      }
    }
    keepLists();
  }

  // a state that is always there: everything in it stands, a video runs round
  function stand(state) {
    const into = layer(state, null);
    for (const [name, field] of Object.entries((state.settings || {}).compositeFields || {})) {
      const box = make(field, name);
      if (!box) continue;
      if (box.tagName === "VIDEO") { box.loop = true; play(box); }
      into.append(box);
      if (field.type === "eventList") eventList(name, field, box);
      for (const react of reactions((field.toolbox || {}).react || {})) reacting.push([box, react, field]);
      if (field.type === "text" || field.type === "latestTicker" || field.type === "goal") {
        labels.push([box, field, null]);
        fillText(box, field, null);
      }
    }
  }

  // one piece of an alert, from coming in to going out; gives a promise for "it is over", or null for a piece
  // without a length of its own (it stays as long as the others)
  function perform(field, box, into, event, name) {
    if (field.type === "audio") {
      if (name !== undefined && !itemShown(name, field)) return null;  // a hidden sound stays quiet
      const sound = file(field, "audio");
      if (!sound) return null;
      const audio = new Audio(address(sound.href));
      audio.volume = Math.max(0, Math.min(Number(field.volume ?? 1), 1));
      const start = setTimeout(() => audio.play().catch(() => {}), (Number(field.delaySeconds) || 0) * 1000);
      into.stop.push(() => { clearTimeout(start); audio.pause(); });
      return null;
    }
    if (!box) return null;
    into.append(box);
    if (["text", "latestTicker", "goal"].includes(field.type)) fillText(box, field, event);
    const {enter = {}, static: hold = {}, exit = {}} = field.animation || {};
    const stays = seconds(hold.animationDuration);
    if (box.tagName === "VIDEO" && !stays) {
      play(box);
      return new Promise(over => { box.onended = over; box.onerror = over; });
    }
    if (box.tagName === "VIDEO") { box.loop = true; play(box); }
    const timing = phase => ({duration: seconds(phase.animationDuration), delay: seconds(phase.animationDelay),
                              fill: "both"});
    const move = (phase, ours, from, to) => box.animate(
      ours[phase.animationName] ? ours[phase.animationName]() : [{opacity: from}, {opacity: to}], timing(phase)).finished;
    const comes = enter.animationName ? move(enter, COMING, enter.opacity ?? 0, hold.opacity ?? 1) : Promise.resolve();
    if (!stays) return null;
    return comes.then(() => new Promise(over => setTimeout(over, stays)))
      .then(() => exit.animationName ? move(exit, GOING, hold.opacity ?? 1, exit.opacity ?? 0) : null);
  }

  async function alertFor(state, event) {
    const into = layer(state, event);
    into.stop = [];
    const fields = Object.entries((state.settings || {}).compositeFields || {});
    const lengths = fields.map(([name, field]) => perform(field, make(field, name), into, event, name))
      .filter(Boolean);
    const all = lengths.length ? Promise.all(lengths) : new Promise(over => setTimeout(over, 5000));
    await Promise.race([all.catch(() => {}), new Promise(over => setTimeout(over, LONGEST))]);
    into.stop.forEach(stop => stop());
    into.remove();
  }

  // a small reader for the conditions (JsonLogic): what the Elements seen so far use, and its neighbours
  function holds(rule, data) {
    if (rule === null || typeof rule !== "object") return rule;
    if (Array.isArray(rule)) return rule.map(part => holds(part, data));
    const [name] = Object.keys(rule);
    if (name === undefined) return true;
    const given = [].concat(rule[name]);
    if (name === "var") return String(given[0]).split(".").reduce((value, key) => value == null ? undefined : value[key], data) ?? given[1];
    if (name === "and") return given.every(part => holds(part, data));
    if (name === "or") return given.some(part => holds(part, data));
    const [a, b] = given.map(part => holds(part, data));
    switch (name) {
      case "==": return a == b;
      case "===": return a === b;
      case "!=": return a != b;
      case "!==": return a !== b;
      case ">": return a > b;
      case ">=": return a >= b;
      case "<": return a < b;
      case "<=": return a <= b;
      case "!": return !a;
      case "in": return b != null && b.includes(a);
      default: return false;  // a word this reader doesn't know: the state isn't shown
    }
  }

  const empty = rule => !rule || !Object.keys(rule).length;
  const on = state => !(state.toolbox || {}).off;
  const always = state => (state.triggers || []).every(t => empty(t.systemCondition) && empty(t.userCondition));
  const fits = (trigger, data) => !empty(trigger.systemCondition) && holds(trigger.systemCondition, data)
    && (empty(trigger.userCondition) || holds(trigger.userCondition, data));

  // the state for an event: one with a condition of his own (a variation) before the plain one
  // (an imported Element: the first in the list that fits; one saved in the widget editor, toolbox.top_first:
  // the last, as the editor lists them the other way round, the top one first); a chance is one number for
  // the event, so of two with 50% one plays
  function stateFor(event) {
    const data = {event, random: Math.random()};
    const found = config.configStates.filter(state => on(state) && !always(state) && state.triggers.some(t => fits(t, data)));
    const order = (config.toolbox || {}).top_first ? [...found].reverse() : found;
    return order.find(state => state.triggers.some(t => !empty(t.userCondition) && fits(t, data))) || found[0];
  }

  async function next() {
    if (showing) return;
    showing = true;
    while (waiting.length) {
      const event = waiting.shift();
      const state = stateFor(event);
      if (state) await alertFor(state, event);
    }
    showing = false;
  }

  // a widget event of the toolbox (listener "follower-latest", {name, amount, ...}) in an Element's words
  function elementEvent(listener, told) {
    const kind = listener.replace(/-latest$/, "");
    if (kind === listener || !told) return null;
    const type = kind === "follower" ? "follow" : kind === "subscriber" && told.bulkGifted ? "communityGiftPurchase" : kind;
    // the event's other values (an emoji dictionary, ...) by their names too (his 11-16)
    return {topic: "event", type, provider: "twitch", data: {...told,
      username: told.name, displayName: told.name, amount: told.amount, message: told.message || "",
      gifted: Boolean(told.gifted), tier: told.tier, sender: told.sender, currency,
    }};
  }

  function fit() {
    root.style.transform = "scale(" + innerWidth / config.boundingBox.width + ")";
  }

  function begin() {
    root = document.getElementById("toolbox-element");
    if (!root || !config) return;
    root.replaceChildren();
    root.style.cssText = `position: absolute; left: 0; top: 0; width: ${config.boundingBox.width}px; ` +
      `height: ${config.boundingBox.height}px; overflow: hidden; transform-origin: top left`;
    fit();
    addEventListener("resize", fit);
    entryCode().then(() => config.configStates.filter(state => always(state) && on(state)).forEach(stand));
  }

  // event_entry.js, only for a widget with an event list or a text with an emoji dictionary (it is loaded once,
  // before the layers stand)
  function entryCode() {
    const needed = config.configStates.some(state => Object.values((state.settings || {}).compositeFields || {})
      .some(field => field.type === "eventList" || ((field.toolbox || {}).emoji || {}).dict));
    if (!needed || window.TOOLBOX_ENTRY) return Promise.resolve();
    return new Promise(done => {
      const script = document.createElement("script");
      script.src = "/static/overlay/event_entry.js";
      script.onload = script.onerror = done;
      document.head.append(script);
    });
  }

  addEventListener("onWidgetLoad", load => {
    session = (load.detail.session || {}).data || {};
    currency = (load.detail.currency || {}).symbol || "$";
    begin();
  });
  addEventListener("onSessionUpdate", update => {
    session = update.detail.session || {};
    for (const [box, field, event] of labels) fillText(box, field, event);
  });
  addEventListener("toolboxItems", showItems);
  addEventListener("toolboxVariables", told => {
    variables = named(told.detail.values);
    for (const [box, field, event] of labels) fillText(box, field, event);
  });
  addEventListener("onEventReceived", received => {
    const listener = received.detail.listener;
    toLists(listener, received.detail.event);
    const event = elementEvent(listener, received.detail.event);
    if (config) reactTo(listener, received.detail.event, event);
    if (!event || !config) return;
    waiting.push(event);
    next();
  });

  // the pieces that are always there and do something on an event: the widget editor's event types (his 12-11:
  // any event of Overlay → Events, by what the widget hears it as, each with its own move) or the first ones
  // (follower, ...); "Update text" fills the text again with that event's values ([bpm])
  function reactTo(listener, told, event) {
    const kind = listener.replace(/-latest$/, "");
    const category = event ? (event.type === "follow" ? "follower" : event.type) : null;
    for (const [box, react, field] of reacting) {
      const hit = react.listener === listener || (category && (react.event === category || react.event === kind));
      if (!hit) continue;
      if (react.update) {
        const label = labels.find(entry => entry[0] === box);
        const data = {data: (event || {}).data || told || {}};
        if (label) { label[2] = data; fillText(box, field, data); }
      }
      if (react.animation !== "none") {
        box.animate(REACTIONS[react.animation] || REACTIONS.pop, {duration: (react.seconds || 0.8) * 1000});
      }
    }
  }

  // whether a name is a value of an event the text updates on ("Update text"): those stay empty until it comes;
  // a reaction saved without its values' names (before 12-12) hides every name that is no value
  function valuesToCome(field) {
    const updates = reactions((field.toolbox || {}).react || {}).filter(react => react.update);
    if (updates.some(react => !Array.isArray(react.values))) return () => true;
    const names = new Set(updates.flatMap(react => react.values).map(name => String(name).trim().toLowerCase()));
    return name => names.has(name.trim().toLowerCase());
  }

  // a piece's reactions, one per event: {listener or event (the first ones: follower, ...), animation, seconds,
  // update}; one saved before 12-11 had one set for all its listeners or events
  function reactions(saved) {
    if (Array.isArray(saved.on)) return saved.on.filter(react => react.listener);
    return [...(saved.listeners || []).map(listener => ({...saved, listener})),
            ...(saved.events || []).map(event => ({...saved, event}))];
  }

  window.TOOLBOX_ELEMENT = {
    show(settings) {
      config = {boundingBox: {width: 1920, height: 1080}, configStates: [], ...settings};
    },
  };
})();
