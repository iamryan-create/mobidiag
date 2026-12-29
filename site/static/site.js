// What moves on the site. Every page can be read without this file.
(() => {
  'use strict';
  const root = document.documentElement;
  const $ = (query, from = document) => from.querySelector(query);
  const $$ = (query, from = document) => [...from.querySelectorAll(query)];
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const narrow = matchMedia('(max-width: 900px)');
  const wait = ms => new Promise(done => setTimeout(done, ms));
  const press = (buttons, one) => buttons.forEach(b => b.setAttribute('aria-pressed', String(b === one)));

  // Header
  const top = $('.top'), nav = $('#nav'), menu = $('.menu');
  const openMenu = open => { nav.classList.toggle('open', open); menu.setAttribute('aria-expanded', String(open)); document.body.style.overflow = open ? 'hidden' : ''; };
  menu.addEventListener('click', () => openMenu(menu.getAttribute('aria-expanded') !== 'true'));
  addEventListener('keydown', e => { if (e.key === 'Escape' && nav.classList.contains('open')) { openMenu(false); menu.focus(); } });
  narrow.addEventListener('change', () => openMenu(false));

  // The download for this computer or phone
  const agent = navigator.userAgent;
  const system = /Android/.test(agent) ? ['apk', 'Android'] : /Windows/.test(agent) ? ['windows', 'Windows'] : /Linux|X11/.test(agent) && !/CrOS/.test(agent) ? ['linux', 'Linux'] : null;
  if (system) {
    const file = JSON.parse($('#files').textContent)[system[0]];
    for (const button of $$('[data-get]')) { button.href = file.url; button.textContent = `Download for ${system[1]}`; }
    $(`.file[data-file="${system[0]}"]`)?.classList.add('mine');
  }

  // Things arrive once, when they are reached
  const once = (elements, act, margin = '0px 0px -12% 0px') => {
    const eye = new IntersectionObserver(seen => seen.forEach(s => { if (s.isIntersecting) { eye.unobserve(s.target); act(s.target); } }), { rootMargin: margin });
    elements.forEach(e => eye.observe(e));
  };
  once($$('[data-in], .phones'), e => e.classList.add('here'));

  // The pictures further down come after the page is ready, not when they are reached: nobody finds an empty frame
  const rest = () => { if (!navigator.connection?.saveData) $$('img[loading=lazy]').forEach(i => { i.loading = 'eager'; }); };
  if (document.readyState === 'complete') rest(); else addEventListener('load', rest);

  // What follows the scrolling: the edge of the header and the words of the opening paragraph
  const words = $('[data-words]');
  if (words && !still) words.innerHTML = words.textContent.trim().split(/\s+/).map(w => `<span class="dim">${w}</span>`).join(' ');
  const spans = words ? $$('span', words) : [];
  let asked = false;
  const follow = () => {
    asked = false;
    top.classList.toggle('moved', scrollY > 8);
    if (!spans.length) return;
    const box = words.getBoundingClientRect(), done = (innerHeight * .86 - box.top) / (box.height + innerHeight * .34);
    spans.forEach((s, i) => s.classList.toggle('dim', i / spans.length > done));
  };
  addEventListener('scroll', () => { if (!asked) { asked = true; requestAnimationFrame(follow); } }, { passive: true });
  follow();

  // The window in the hero
  const app = $('#app');
  if (app) {
    const stage = $('.stage-hero'), buttons = $$('.app-tabs button');
    const about = {
      overview: 'a Pixel 9 Pro with its battery, storage and system', diagnosis: 'six checks and the hardware of the phone', apps: 'installed apps with their sizes',
      backup: 'where photos and videos are copied to', ringtones: 'a list of free sounds, and the one to put on the phone', firmware: 'versions of iOS, and which of them Apple still signs',
      logs: 'the live log of an iPhone and its crash reports', controllers: 'a Steam Controller drawn live, with its sticks', consoles: 'consoles found by cable and on the network',
    };
    const picture = (name, size = '1240px') => {
      const img = new Image(1200, 800);
      img.alt = ''; img.sizes = size;
      img.srcset = `screens/${name}-small.webp 1200w, screens/${name}.webp 2400w`;
      img.src = `screens/${name}-small.webp`;
      return img;
    };

    const intro = async () => {
      const small = narrow.matches;
      const pieces = document.createElement('div');
      pieces.className = 'pieces';
      // From left to right, as the app fills its page: sidebar, phone, name, battery, storage, system
      const width = small ? 900 : 1200, height = small ? 1400 : 800;
      const parts = (small ? [[262, 0, 230, 1400], [495, 0, 405, 208], [495, 208, 405, 225], [495, 433, 405, 240], [495, 673, 405, 727]]
        : [[0, 0, 262, 800], [262, 68, 338, 732], [600, 68, 600, 140], [600, 208, 600, 224], [600, 432, 600, 208], [600, 640, 600, 160]]).map(([x, y, w, h]) => {
        const img = small ? Object.assign(new Image(900, 1400), { alt: '', src: 'screens/narrow-overview.webp' }) : picture('overview');
        img.className = 'off';
        img.style.clipPath = `inset(${y / height * 100}% ${(1 - (x + w) / width) * 100}% ${(1 - (y + h) / height) * 100}% ${x / width * 100}%)`;
        return img;
      });
      const empty = small ? null : picture('empty'), frame = small ? null : picture('overview');
      if (frame) frame.style.clipPath = 'inset(0 0 91.5% 21.9%)'; // the header of the page is the same with and without a phone
      pieces.append(...small ? parts : [empty, ...parts, frame]);
      app.append(pieces);
      await Promise.race([Promise.all([...pieces.children].map(i => i.decode().catch(() => {}))), wait(3000)]);
      if (!small) {
        frame.style.opacity = 0;
        stage.classList.add('out');
        root.classList.remove('intro-cable');
        await wait(450);
        stage.classList.add('in');
        await wait(640);
        stage.classList.add('power');
        await wait(430);
        frame.style.transition = 'none'; frame.style.opacity = 1;
        empty.classList.add('gone');
      } else await wait(250);
      root.classList.remove('intro');
      $('.app-now', app).style.visibility = 'hidden';
      for (const part of parts) { part.classList.remove('off'); await wait(130); }
      await wait(700);
      $('.app-now', app).style.visibility = '';
      pieces.remove();
    };
    if (root.classList.contains('intro')) intro();

    const loaded = {};
    const load = name => loaded[name] ||= (p => ({ img: p, ready: p.decode().catch(() => {}) }))(picture(name));
    let wanted = 'overview';
    const show = async button => {
      const name = wanted = button.dataset.tab;
      press(buttons, button);
      const { ready } = load(name);
      await ready;
      if (wanted !== name) return;
      const old = $('.app-now', app), next = picture(name);
      next.className = 'app-now'; next.alt = `The ${button.textContent} page of mobidiag: ${about[name]}`;
      old.before(next);
      old.classList.remove('app-now'); old.classList.add('leaving'); old.alt = '';
      setTimeout(() => old.remove(), 300);
    };
    for (const button of buttons) {
      button.addEventListener('pointerenter', () => load(button.dataset.tab));
      button.addEventListener('focus', () => load(button.dataset.tab));
      button.addEventListener('click', () => { if (button.getAttribute('aria-pressed') !== 'true') show(button); });
    }
  }

  // A closer look: the camera goes to the part of the screen that the text is about
  const story = $('#story');
  if (story) {
    const steps = $$('.steps li', story), stage = $('.stage', story), inside = $('.stage-in', story), spot = $('.spot', story);
    let now = steps[0];
    const look = () => {
      if (!stage.clientWidth) return;
      const [x, y, w, h] = now.dataset.area.split(' ').map(Number), W = stage.clientWidth, H = stage.clientHeight;
      const scale = Math.min((W - 72) / w, (H - 90) / h, 1.5);
      const within = (middle, room, all) => Math.max(Math.min(room / 2 - middle * scale, 0), room - all * scale); // the camera stays on the window
      inside.style.transform = `translate(${within(x + w / 2, W, 1200)}px, ${within(y + h / 2, H, 800)}px) scale(${scale})`;
      Object.assign(spot.style, { left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px` });
      $$('img', inside).forEach(i => i.classList.toggle('on', i.dataset.screen === now.dataset.screen));
      steps.forEach(s => s.classList.toggle('on', s === now));
    };
    story.classList.add('live');
    look();
    const eye = new IntersectionObserver(seen => seen.forEach(s => { if (s.isIntersecting) { now = s.target; look(); } }), { rootMargin: '-50% 0px -50% 0px' });
    steps.forEach(s => eye.observe(s));
    new ResizeObserver(look).observe(stage);
  }

  // Four of the sounds
  const tones = $$('.tone');
  if (tones.length) {
    const sound = new Audio();
    let playing = null;
    const bars = tone => $$('.wave i', tone);
    const paint = () => {
      if (!playing) return;
      const all = bars(playing), done = sound.currentTime / (sound.duration || 1) * all.length;
      all.forEach((b, i) => b.classList.toggle('done', i < done));
      if (!sound.paused) requestAnimationFrame(paint);
    };
    const stop = () => { if (playing) { bars(playing).forEach(b => b.classList.remove('done')); playing.setAttribute('aria-pressed', 'false'); } playing = null; sound.pause(); };
    sound.addEventListener('ended', stop);
    sound.addEventListener('playing', () => requestAnimationFrame(paint));
    tones.forEach(tone => tone.addEventListener('click', () => {
      const same = playing === tone;
      stop();
      if (same) return;
      playing = tone;
      tone.setAttribute('aria-pressed', 'true');
      sound.src = tone.dataset.file;
      sound.play().catch(stop);
    }));
  }

  // The test of the sticks, with the numbers of the app's sample Steam Controller
  const pad = $('#pad');
  if (pad) {
    const places = JSON.parse(pad.dataset.places), [W, H] = places.size;
    const put = (kind, [x, y, w, h, r = w / 2, turn = 0]) => {
      const i = document.createElement('i');
      i.className = kind;
      i.style.cssText = `left:${(x - w / 2) / W * 100}%;top:${(y - h / 2) / H * 100}%;width:${w / W * 100}%;height:${h / H * 100}%;border-radius:${r / w * 100}%/${r / h * 100}%;rotate:${turn}deg`;
      pad.append(i);
      return i;
    };
    const keys = places.keys.map(k => put('key', k));
    const fingers = places.pads.map(([x, y]) => put('finger', [x, y, 54, 54]));
    const sticks = ['left', 'right'].map((side, i) => {
      const [x, y, w, h] = places.sticks[i];
      put('hole', [x, y, w - 4, h - 4]);
      const cap = put('cap', [x, y, w, h]), plot = $(`.plot[data-stick=${side}]`);
      cap.style.backgroundImage = 'url(steam-controller.webp)';
      cap.style.backgroundSize = `${W / w * 100}% ${H / h * 100}%`;
      cap.style.backgroundPosition = `${(x - w / 2) / (W - w) * 100}% ${(y - h / 2) / (H - h) * 100}%`;
      return { cap, dot: $('.dot', plot), trace: $('.trace', plot), number: $('strong', plot), exact: $('span', plot) };
    });
    const verdicts = $$('#verdicts li');
    // The right stick is stopped before the edge on its lower right side.
    const reach = [() => 1, a => a > 24 && a < 86 ? .87 / Math.cos((a - 55) * Math.PI / 180) : 1];
    const calm = [[.01, 0, 1], [.01, 0, 1]];
    const outline = (side, from, to) => {
      let d = '';
      for (let a = from; a <= to; a += 3) { const r = 55 * reach[side](((a % 360) + 360) % 360), t = a * Math.PI / 180; d += `${d ? 'L' : 'M'}${(r * Math.cos(t)).toFixed(1)} ${(r * Math.sin(t)).toFixed(1)}`; }
      return d;
    };
    const place = (side, x, y, r) => {
      const s = sticks[side];
      s.dot.setAttribute('cx', x * 55); s.dot.setAttribute('cy', y * 55);
      s.cap.style.transform = `translate(${x * 15}%, ${y * 17}%)`;
      s.number.textContent = `${r}%`;
      s.exact.textContent = `x ${Math.round(x * 100)}  y ${Math.round(-y * 100) || 0}`;
    };
    const draw = (side, d, open = false) => { sticks[side].trace.setAttribute('d', d); sticks[side].trace.classList.toggle('open', open); };
    const settled = () => { calm.forEach(([x, y, r], side) => { place(side, x, y, r); draw(side, outline(side, 0, 360) + 'Z'); }); verdicts.forEach(v => v.classList.remove('off')); [...keys, ...fingers].forEach(k => k.classList.remove('down')); };
    const turns = [[1.3, 3.4], [2.2, 4.3]], shown = [1.1, 1.3, 3.6, 4.5];
    let run = 0;
    const test = () => {
      const mine = ++run, start = performance.now();
      verdicts.forEach(v => v.classList.add('off'));
      sticks.forEach(s => s.trace.setAttribute('d', ''));
      const frame = now => {
        if (mine !== run) return;
        const t = (now - start) / 1000;
        turns.forEach(([from, to], side) => {
          const [x, y, r] = calm[side], push = Math.max(0, Math.min((t - from) / .3, (to + .25 - t) / .25, 1));
          const angle = -90 + Math.max(0, Math.min(1, (t - from - .3) / (to - from - .3))) * 366;
          const a = angle * Math.PI / 180, far = reach[side](((angle % 360) + 360) % 360);
          const tremble = Math.sin(t * 9 + side) * .006;
          const px = x * (1 - push) + Math.cos(a) * far * push + tremble, py = y * (1 - push) + Math.sin(a) * far * push;
          place(side, px, py, push ? Math.round(Math.hypot(px, py) * 100) : r);
          if (t > from + .3 && t < to) draw(side, outline(side, -90, angle), true);
          if (t >= to) draw(side, outline(side, 0, 360) + 'Z');
        });
        shown.forEach((at, i) => { if (t > at) verdicts[i].classList.remove('off'); });
        keys.forEach((k, i) => k.classList.toggle('down', t > 4.7 + i * .17 && t < 4.95 + i * .17));
        fingers.forEach((f, i) => {
          const [, , ux, uy, vx, vy] = places.pads[i], a = t * 2.6 * (i ? -1 : 1), u = Math.sin(a) * .62, v = Math.cos(a * 1.5) * .58;
          f.style.translate = `${(u * ux + v * vx) / 54 * 100}% ${(u * uy + v * vy) / 54 * 100}%`;
          f.classList.toggle('down', t > 4.6 && t < 6.7);
        });
        if (t < 7) requestAnimationFrame(frame); else settled();
      };
      requestAnimationFrame(frame);
    };
    settled();
    if (!still) {
      verdicts.forEach(v => v.classList.add('off'));
      once([$('.plots')], test, '0px 0px -25% 0px');
      const again = $('#again');
      again.hidden = false;
      again.addEventListener('click', test);
    }
  }

  // Consoles: beside the list on a wide screen, below the chosen name on a narrow one
  const consoles = $('#consoles');
  if (consoles) {
    const buttons = $$('[data-show]', consoles), cards = $$('.card', consoles), room = $('.cards', consoles);
    const arrange = () => cards.forEach((card, i) => narrow.matches ? buttons[i].after(card) : room.append(card));
    arrange();
    narrow.addEventListener('change', arrange);
    buttons.forEach((button, i) => button.addEventListener('click', () => { press(buttons, button); cards.forEach((c, n) => c.classList.toggle('on', n === i)); }));
  }

  // The colours of the interface
  const swatches = $$('.swatches button');
  if ($('.paint')) press(swatches, $('[data-colour=yellow]'));
  swatches.forEach(button => button.addEventListener('click', () => {
    press(swatches, button);
    const img = $('#coloured');
    img.srcset = `screens/colour-${button.dataset.colour}-small.webp 1200w, screens/colour-${button.dataset.colour}.webp 2400w`;
    img.closest('.paint')?.style.setProperty('--c', getComputedStyle(button).getPropertyValue('--c'));
  }));

  // The page index lights up the part being read
  const index = $('.index');
  if (index) {
    const links = $$('a', index);
    const eye = new IntersectionObserver(seen => seen.forEach(s => { if (s.isIntersecting) links.forEach(l => l.classList.toggle('on', l.hash === `#${s.target.id}`)); }), { rootMargin: '-30% 0px -65% 0px' });
    links.forEach(l => eye.observe($(l.hash)));
  }

  // An address such as help.html#windows opens its answer
  const openAnswer = () => { const it = location.hash.length > 1 && document.getElementById(location.hash.slice(1)); if (it && it.tagName === 'DETAILS') it.open = true; };
  addEventListener('hashchange', openAnswer);
  openAnswer();
})();
