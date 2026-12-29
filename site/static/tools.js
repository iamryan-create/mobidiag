{
  const $ = (id) => document.getElementById(id);
  const clamp = (value) => Math.max(-1, Math.min(1, value));

  // Controllers
  const NAMES = ['Down / A', 'Right / B', 'Left / X', 'Up / Y', 'Left bumper', 'Right bumper', 'Left trigger', 'Right trigger',
    'Select', 'Start', 'Left stick press', 'Right stick press', 'D-pad up', 'D-pad down', 'D-pad left', 'D-pad right', 'Home'];
  const sticks = ['Left stick', 'Right stick'].map((name) => {
    const box = document.createElement('div');
    box.className = 'stick';
    box.innerHTML = `<svg viewBox="-55 -55 110 110" role="img" aria-label="${name}"><circle r="50"/><circle r="25"/><line x1="-50" x2="50"/><line y1="-50" y2="50"/><circle class="dot" r="6"/></svg><span>${name}</span><strong>0%</strong><span class="verdict"></span>`;
    $('sticks').append(box);
    return { dot: box.querySelector('.dot'), value: box.querySelector('strong'), verdict: box.querySelector('.verdict'), samples: [] };
  });
  let cells = [], shown = '', measuring = false;

  const layout = (pad) => {
    shown = pad.id + pad.index;
    const name = pad.id.replace(/\(.*?(vendor|standard).*\)/i, '').trim() || 'Controller';
    $('pad-name').textContent = `${name}: move the sticks and press every button.`;
    $('measure').disabled = false;
    $('pad-odd').hidden = pad.mapping === 'standard';
    $('rumble').hidden = !pad.vibrationActuator?.playEffect;
    cells = pad.buttons.map((_, i) => {
      const cell = document.createElement('span');
      cell.textContent = pad.mapping === 'standard' && NAMES[i] || `Button ${i + 1}`;
      return cell;
    });
    $('buttons').replaceChildren(...cells);
    for (const stick of sticks) stick.verdict.textContent = '';
  };

  const current = () => {
    const pads = [...(navigator.getGamepads?.() ?? [])].filter((pad) => pad?.connected);
    // The one in use wins: some systems list things that are not controllers.
    return pads.find((pad) => pad.buttons.some((button) => button.pressed)) ?? pads.find((pad) => pad.id + pad.index === shown) ?? pads[0];
  };

  const draw = () => {
    const pad = current();
    if (pad && !measuring && pad.id + pad.index !== shown) layout(pad);
    if (!pad && shown) {
      shown = '';
      $('pad-name').textContent = 'The controller is gone. Connect it again and press any button.';
      $('measure').disabled = true;
      $('rumble').hidden = $('pad-odd').hidden = true;
      $('buttons').replaceChildren();
    }
    if (pad) {
      sticks.forEach((stick, i) => {
        const x = clamp(pad.axes[i * 2] ?? 0), y = clamp(pad.axes[i * 2 + 1] ?? 0);
        stick.dot.setAttribute('cx', x * 50);
        stick.dot.setAttribute('cy', y * 50);
        stick.value.textContent = `${Math.min(100, Math.round(Math.hypot(x, y) * 100))}%`;
        if (measuring) stick.samples.push([x, y]);
      });
      pad.buttons.forEach((button, i) => {
        const down = button.pressed || button.value > 0.1;
        cells[i]?.classList.toggle('down', down);
        if (down) cells[i]?.classList.add('seen');
      });
    }
    requestAnimationFrame(draw);
  };
  draw();

  $('measure').onclick = () => {
    measuring = true;
    $('measure').disabled = true;
    $('measure').textContent = 'Do not touch the sticks…';
    for (const stick of sticks) stick.samples = [];
    setTimeout(() => {
      measuring = false;
      $('measure').disabled = !shown;
      $('measure').textContent = 'Measure again';
      for (const stick of sticks) {
        if (!stick.samples.length) continue;
        const mean = (axis) => stick.samples.reduce((sum, sample) => sum + sample[axis], 0) / stick.samples.length;
        // The same limits as in the apps.
        const percent = Math.hypot(mean(0), mean(1)) * 100;
        const [look, text] = percent < 5 ? ['good', 'No drift worth noticing'] : percent < 12 ? ['warn', 'Slight drift: most games hide it'] : ['bad', 'It drifts'];
        stick.verdict.className = `verdict ${look}`;
        stick.verdict.textContent = `${percent.toFixed(1)}% at rest. ${text}`;
      }
    }, 2000);
  };
  $('rumble').onclick = () => current()?.vibrationActuator?.playEffect('dual-rumble', { duration: 600, strongMagnitude: 1, weakMagnitude: 0.6 }).catch(() => {});

  // Display and touch, over the whole screen
  const cover = $('cover'), canvas = cover.querySelector('canvas'), note = cover.querySelector('p'), pen = canvas.getContext('2d');
  const COLOURS = ['#fff', '#000', '#f00', '#0f0', '#00f', '#808080'];
  let mode = '', colour = 0, left = new Set(), total = 0, size = 1, down = new Set(), most = 0, opener;

  const paint = () => {
    canvas.width = innerWidth;
    canvas.height = innerHeight;
    if (mode === 'display') {
      pen.fillStyle = COLOURS[colour];
      pen.fillRect(0, 0, canvas.width, canvas.height);
      return;
    }
    size = Math.max(36, Math.min(innerWidth, innerHeight) / 9);
    left = new Set();
    pen.fillStyle = '#fff';
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.strokeStyle = '#b9c4c3';
    for (let y = 0; y * size < innerHeight; y++) for (let x = 0; x * size < innerWidth; x++) {
      left.add(`${x},${y}`);
      pen.strokeRect(x * size, y * size, size, size);
    }
    total = left.size;
    tell();
  };
  const tell = () => note.textContent = left.size ? `${total - left.size} of ${total} squares. Fingers at once: ${most}. Press twice in the same place to leave.` : 'Every square felt your finger. Press twice to leave.';
  const open = (which) => {
    mode = which;
    colour = most = 0;
    down.clear();
    cover.hidden = false;
    opener = document.activeElement;
    cover.focus();
    cover.requestFullscreen?.().catch(() => {});
    if (which === 'display') note.textContent = 'Tap for the next colour. Escape to leave.';
    note.hidden = false;
    paint();
  };
  const close = () => {
    if (document.fullscreenElement) document.exitFullscreen();
    cover.hidden = true;
    opener?.focus();
  };
  const mark = (event) => {
    // A fast finger skips squares: fill those between two events too.
    for (const point of event.getCoalescedEvents?.().length ? event.getCoalescedEvents() : [event]) {
      const x = Math.floor(point.clientX / size), y = Math.floor(point.clientY / size);
      if (left.delete(`${x},${y}`)) {
        pen.fillStyle = '#2f8f86';
        pen.fillRect(x * size + 1, y * size + 1, size - 2, size - 2);
      }
    }
    tell();
  };
  $('display').onclick = () => open('display');
  $('touch').onclick = () => open('touch');
  addEventListener('resize', () => cover.hidden || paint());
  document.addEventListener('fullscreenchange', () => {
    if (document.fullscreenElement) return;
    if (cover.hidden) opener?.focus(); else close();
  });
  cover.addEventListener('pointerdown', (event) => {
    down.add(event.pointerId);
    most = Math.max(most, down.size);
    if (mode === 'touch') mark(event);
  });
  cover.addEventListener('pointermove', (event) => mode === 'touch' && down.has(event.pointerId) && mark(event));
  for (const name of ['pointerup', 'pointercancel']) cover.addEventListener(name, (event) => down.delete(event.pointerId));
  cover.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') close();
    else if (event.key === 'Tab') event.preventDefault();
    else if (event.key === ' ' || event.key === 'Enter') cover.click();
  });
  cover.addEventListener('click', () => {
    if (mode !== 'display') return;
    note.hidden = true;
    if (++colour >= COLOURS.length) close(); else paint();
  });
  let last = { time: 0, x: 0, y: 0 };
  cover.addEventListener('pointerup', (event) => {
    const near = Math.hypot(event.clientX - last.x, event.clientY - last.y) < 30;
    if (mode === 'touch' && near && event.timeStamp - last.time < 350) close();
    last = { time: event.timeStamp, x: event.clientX, y: event.clientY };
  });

  // Sound
  let audio;
  const sound = () => {
    audio ??= new AudioContext();
    audio.resume();
    return audio;
  };
  const tone = (side) => {
    const context = sound(), wave = context.createOscillator(), volume = context.createGain(), pan = context.createStereoPanner(), now = context.currentTime;
    wave.frequency.value = 440;
    pan.pan.value = side;
    volume.gain.setValueAtTime(0, now);
    volume.gain.linearRampToValueAtTime(0.25, now + 0.05);
    volume.gain.setValueAtTime(0.25, now + 0.9);
    volume.gain.linearRampToValueAtTime(0, now + 1);
    wave.connect(volume).connect(pan).connect(context.destination);
    wave.start(now);
    wave.stop(now + 1);
  };
  $('left').onclick = () => tone(-1);
  $('right').onclick = () => tone(1);

  // Microphone
  let stream;
  const quiet = () => {
    stream?.getTracks().forEach((track) => track.stop());
    stream = undefined;
    $('mic').textContent = 'Start listening';
    $('level').style.width = 0;
  };
  $('mic').onclick = async () => {
    if (stream) return quiet();
    $('mic-note').hidden = true;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
    } catch (error) {
      $('mic-note').hidden = false;
      $('mic-note').textContent = error.name === 'NotFoundError' ? 'No microphone was found.' : 'The browser did not give the microphone. Allow it for this site and try again.';
      return;
    }
    $('mic').textContent = 'Stop';
    const context = sound(), ear = context.createAnalyser(), wave = new Float32Array(ear.fftSize);
    context.createMediaStreamSource(stream).connect(ear);
    const listen = () => {
      if (!stream) return;
      ear.getFloatTimeDomainData(wave);
      const loud = Math.sqrt(wave.reduce((sum, value) => sum + value * value, 0) / wave.length);
      // From -60 decibels, a quiet room, to 0.
      $('level').style.width = `${Math.max(0, Math.min(100, (20 * Math.log10(loud || 1e-6) + 60) / 0.6))}%`;
      requestAnimationFrame(listen);
    };
    listen();
  };
}
