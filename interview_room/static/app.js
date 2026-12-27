'use strict';
// Live mock-interview room with a shared doc. Interviewer engines (picked in the lobby):
// - agent (free) and claude: Chrome's speech recognition -> /api/turn (the reply comes from the Copilot CLI through
//   agent.py, or from the Claude API, streamed) -> /api/tts (the Mac's voice), sentence by sentence.
// - gemini: mic -> Gemini Live (short-lived token from the local server) -> speakers; the doc is read through tool calls.
// After the call, the server grades the interview and the interviewer can talk the feedback through.

const INTERVIEW_MIN = 45;
const MARKER = 'Your code (this doc does not run code):';
const DASHES = '-'.repeat(60);
const $ = (id) => document.getElementById(id);
const S = {
  sessionId: null, meta: null, ws: null, live: false, handle: null, kickedOff: false, ended: false, debrief: false,
  reconnecting: false, pendingReconnect: false, debriefPending: null, reconnectFails: 0, connKind: 'new', connectedAt: 0,
  generating: false, toolTurnOpen: false, awaitingCont: false, awaitSince: 0, modelOut: false, expectReplyBy: 0,
  goAwayBy: 0, lastMicAt: 0, lastRecapAt: 0, timersOn: false,
  micCtx: null, micNode: null, micStream: null, micRate: 16000, muted: false,
  playCtx: null, playHead: 0, sources: new Set(),
  startedAt: 0, transcript: [], dbTranscript: [], snapshots: [], events: [], lastSnap: '', warned: {},
  problemShown: false, endRequested: false, audioAfterEnd: false, finishTimer: null,
  lastVoiceAt: 0, lastNudgeAt: 0, endReason: '', feedback: null,
};
// Claude engine state: speech recognition, the turn in flight, and the queue of sentences being spoken.
const C = {
  rec: null, recOn: false, finalText: '', interim: '', interimAt: 0, commitTimer: null,
  ctrl: null, busy: false, queue: [], pumping: false,
  ttsChain: Promise.resolve(), ttsGen: 0, played: [], reply: '', shown: 0, spokenTo: 0, cut: null,
  echo: [], echoDrops: 0, echoIdx: new Map(),
};

// ---------------------------------------------------------------- utils
const elapsedSec = () => (S.startedAt ? (Date.now() - S.startedAt) / 1000 : 0);
const sessionMin = () => (S.meta && S.meta.duration) || INTERVIEW_MIN;
const learnMode = () => !!(S.meta && S.meta.kind === 'learn');
const log = (...a) => console.log('[room]', ...a);
const name = () => (S.meta ? S.meta.persona.name : 'Interviewer');
function setStatus(text, cls) { const el = $('status'); el.textContent = text; el.className = 'status ' + (cls || ''); }
function b64FromBytes(u8) {
  let s = '';
  for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
  return btoa(s);
}
function bytesFromB64(b64) {
  const s = atob(b64); const u8 = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) u8[i] = s.charCodeAt(i);
  return u8;
}
function wsSend(obj) { if (S.ws && S.ws.readyState === 1 && S.live) { S.ws.send(JSON.stringify(obj)); return true; } return false; }
const speaking = () => S.playCtx && S.playHead > S.playCtx.currentTime + 0.05;
const callActive = () => (S.kickedOff && !S.ended) || S.debrief;
// True while the model owes a reply to a tool result. A session resumed from that state never answers again, so the
// room avoids reconnecting then and starts a fresh, caught-up session if the line drops anyway.
const unsettled = () => S.awaitingCont && Date.now() - S.awaitSince < 12000;
const durMs = (d) => { const x = parseFloat(String(d || '')); return Number.isFinite(x) ? x * 1000 : 10000; };
async function postJSON(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  let j = {}; try { j = await r.json(); } catch (e) { /* empty */ }
  if (!r.ok) throw new Error(j.error || `${url} failed (${r.status})`);
  return j;
}
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// ---------------------------------------------------------------- doc
const doc = $('doc'), gutter = $('gutter');
function refreshGutter() {
  const n = doc.value.split('\n').length;
  let s = ''; for (let i = 1; i <= n; i++) s += i + '\n';
  gutter.textContent = s; gutter.scrollTop = doc.scrollTop;
}
doc.addEventListener('input', refreshGutter);
doc.addEventListener('scroll', () => { gutter.scrollTop = doc.scrollTop; });
doc.addEventListener('keydown', (e) => {
  const { selectionStart: a, selectionEnd: b, value: v } = doc;
  if (e.key === 'Tab') {
    e.preventDefault();
    if (e.shiftKey) {
      const ls = v.lastIndexOf('\n', a - 1) + 1;
      const n = v.slice(ls, ls + 4).match(/^ {0,4}/)[0].length;
      if (n) { doc.setRangeText('', ls, ls + n, 'end'); doc.selectionStart = doc.selectionEnd = Math.max(ls, a - n); }
    } else doc.setRangeText('    ', a, b, 'end');
    refreshGutter();
  } else if (e.key === 'Enter') {
    e.preventDefault();
    const ls = v.lastIndexOf('\n', a - 1) + 1;
    const line = v.slice(ls, a);
    let ind = line.match(/^\s*/)[0];
    if (/[:{\[(]\s*$/.test(line)) ind += '    ';
    doc.setRangeText('\n' + ind, a, b, 'end');
    refreshGutter();
  }
});
const numbered = (text) => text.split('\n').map((l, i) => String(i + 1).padStart(3) + '| ' + l).join('\n');
function codeArea() {
  const v = doc.value.replace(/>>> Test case [^\n]*>>>\n[\s\S]*?<<< end of test case <<<\n?/g, '');
  const i = v.indexOf(MARKER);
  return i >= 0 ? v.slice(i + MARKER.length) : (S.problemShown ? '' : v);
}
const hasCode = () => codeArea().split('\n').filter((l) => l.trim() && !/^\s*(#|\/\/)/.test(l)).length >= 3;

async function showProblem() {
  if (S.problemShown) return 'The problem is already in the doc.';
  const r = await fetch('/api/problem?session=' + encodeURIComponent(S.sessionId));
  if (!r.ok) throw new Error('could not load the problem');
  const problem = await r.text();
  const rest = doc.value.trim() ? doc.value : '';
  doc.value = problem + rest;
  S.problemShown = true;
  refreshGutter();
  doc.focus();
  doc.selectionStart = doc.selectionEnd = doc.value.length;
  doc.scrollTop = 0;
  addSys(`${name()} pasted the problem into the doc.`);
  return 'Problem statement pasted at the top of the shared doc; the candidate writes code below the marker line.';
}
async function pasteCase(caseId) {
  const r = await fetch(`/api/case?session=${encodeURIComponent(S.sessionId)}&id=${encodeURIComponent(caseId || '')}`);
  const j = await r.json();
  if (!r.ok) return { error: j.error };
  if (learnMode()) {
    boardShow({ kind: 'text', text: j.doc, title: `Board ${j.id}` });
    addSys(`${name()} put board ${j.id} on the live board.`);
    return { result: `Board ${j.id} is on the live board.` };
  }
  const block = `>>> Test case ${j.id} (from interviewer) >>>\n${j.doc}\n<<< end of test case <<<\n`;
  const v = doc.value;
  const mi = v.indexOf(MARKER);
  let pos = v.length;
  let text = (v && !v.endsWith('\n') ? '\n' : '') + block;
  if (mi >= 0) {
    const di = v.lastIndexOf(DASHES, mi);
    pos = di >= 0 && mi - di <= DASHES.length + 2 ? di : v.lastIndexOf('\n', mi - 1) + 1;
    text = block + '\n';
  }
  doc.setRangeText(text, pos, pos, 'preserve');
  refreshGutter();
  addSys(`${name()} pasted test case ${j.id} into the doc.`);
  return { result: `Test case ${j.id} pasted into the doc above the candidate's code.` };
}

// ---------------------------------------------------------------- live board (learning sessions): the mentor's diagrams
const B = { list: [], i: -1, fit: true };
function boardShow(entry) {
  B.list.push(entry); B.i = B.list.length - 1; renderBoard(true);
}
function renderBoard(flash) {
  const box = $('board'), view = $('boardView'), e = B.list[B.i];
  box.hidden = false;
  view.classList.toggle('fit', B.fit);
  $('boardZoom').textContent = B.fit ? 'Zoom' : 'Fit';
  if (!e) return;
  if (e.kind === 'svg') {
    view.innerHTML = e.svg;
    const svg = view.querySelector('svg');
    if (svg) {
      svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
      const vb = svg.viewBox && svg.viewBox.baseVal;
      if (!B.fit && vb && vb.width) { svg.style.width = vb.width + 'px'; svg.style.height = vb.height + 'px'; }
    }
  } else {
    view.innerHTML = '';
    const pre = document.createElement('pre'); pre.className = 'btext'; pre.textContent = e.text || '';
    view.appendChild(pre);
  }
  $('boardTitle').textContent = e.title || '';
  $('boardPos').textContent = `${B.i + 1} / ${B.list.length}`;
  $('boardPrev').disabled = B.i <= 0; $('boardNext').disabled = B.i >= B.list.length - 1;
  if (flash) { box.classList.remove('flash'); void box.offsetWidth; box.classList.add('flash'); }
}
function boardGallery() {
  if (!B.list.length) return '';
  return '<div class="boards"><h2>Diagrams from this session</h2>' + B.list.map((e, k) =>
    `<figure><figcaption>${k + 1}. ${esc(e.title || '')}</figcaption>${e.kind === 'svg' ? e.svg : `<pre>${esc(e.text || '')}</pre>`}</figure>`).join('') + '</div>';
}
$('boardPrev').onclick = () => { if (B.i > 0) { B.i--; renderBoard(false); } };
$('boardNext').onclick = () => { if (B.i < B.list.length - 1) { B.i++; renderBoard(false); } };
$('boardZoom').onclick = () => { B.fit = !B.fit; renderBoard(false); };

// ---------------------------------------------------------------- captions + transcript
function addTranscript(who, text) {
  if (!text) return;
  S.lastVoiceAt = Date.now();
  const list = S.debrief ? S.dbTranscript : S.transcript;
  const last = list[list.length - 1];
  if (last && last.who === who && !last.done) last.text += text;
  else {
    if (last) last.done = true;
    list.push({ who, t: Math.round(elapsedSec()), text });
  }
  renderCaptions();
}
function addSys(text) { (S.debrief ? S.dbTranscript : S.transcript).push({ who: 'system', t: Math.round(elapsedSec()), text, done: true }); renderCaptions(); }
function renderCaptions() {
  const list = S.debrief ? S.dbTranscript : S.transcript;
  const box = S.debrief ? $('dbCaption') : $('captions');
  box.innerHTML = '';
  for (const e of list.slice(S.debrief ? -3 : -8)) {
    const d = document.createElement('div');
    if (e.who === 'system') { d.className = 'cap sys'; d.textContent = e.text; }
    else {
      d.className = 'cap ' + (e.who === 'You' ? 'you' : 'them');
      const b = document.createElement('b'); b.textContent = e.who === 'You' ? 'You' : name();
      d.append(b, document.createTextNode(e.text.trim()));
    }
    box.appendChild(d);
  }
  const live = (C.finalText + ' ' + C.interim).trim();
  if (live && claudeMode()) {
    const d = document.createElement('div'); d.className = 'cap you live';
    const b = document.createElement('b'); b.textContent = 'You';
    d.append(b, document.createTextNode(live + ' …'));
    box.appendChild(d);
  }
  box.scrollTop = box.scrollHeight;
}

// ---------------------------------------------------------------- audio out (24 kHz PCM16)
function playChunk(b64) {
  const u8 = bytesFromB64(b64);
  const n = u8.length >> 1;
  if (!n) return;
  const dv = new DataView(u8.buffer, u8.byteOffset, n * 2);
  const f = new Float32Array(n);
  for (let i = 0; i < n; i++) f[i] = dv.getInt16(i * 2, true) / 32768;
  const buf = S.playCtx.createBuffer(1, n, 24000);
  buf.copyToChannel(f, 0);
  const src = S.playCtx.createBufferSource();
  src.buffer = buf;
  src.connect(S.playCtx.destination);
  const t = Math.max(S.playCtx.currentTime + 0.03, S.playHead);
  src.start(t);
  S.playHead = t + buf.duration;
  S.sources.add(src);
  src.onended = () => S.sources.delete(src);
  S.lastVoiceAt = Date.now();
}
function stopPlayback() {
  for (const s of S.sources) { try { s.stop(); } catch (e) { /* already stopped */ } }
  S.sources.clear();
  if (S.playCtx) S.playHead = S.playCtx.currentTime;
}

// ---------------------------------------------------------------- audio in (PCM16 chunks of ~100 ms)
const WORKLET = `
class PcmCapture extends AudioWorkletProcessor {
  constructor(o) { super(); this.size = o.processorOptions.size; this.buf = new Int16Array(this.size); this.n = 0; this.acc = 0; this.cnt = 0; }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch) for (let i = 0; i < ch.length; i++) {
      const s = Math.max(-1, Math.min(1, ch[i]));
      this.acc += s * s; this.cnt++;
      this.buf[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff;
      if (this.n === this.size) {
        this.port.postMessage({ pcm: this.buf.buffer, level: Math.sqrt(this.acc / this.cnt) }, [this.buf.buffer]);
        this.buf = new Int16Array(this.size); this.n = 0; this.acc = 0; this.cnt = 0;
      }
    }
    return true;
  }
}
registerProcessor('pcm-capture', PcmCapture);`;

function showLevel(l) { $('lobbyMeter').style.width = l + '%'; $('meter').style.width = l + '%'; }
async function startMic() {
  if (S.micCtx) return;
  S.micStream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  let ctx = new AudioContext({ sampleRate: 16000 });
  try { ctx.createMediaStreamSource(S.micStream).disconnect(); }
  catch (e) { log('16 kHz capture unavailable, using native rate', e); ctx.close(); ctx = new AudioContext(); }
  S.micCtx = ctx; S.micRate = ctx.sampleRate;
  await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([WORKLET], { type: 'application/javascript' })));
  const src = ctx.createMediaStreamSource(S.micStream);
  const node = new AudioWorkletNode(ctx, 'pcm-capture', { processorOptions: { size: Math.round(ctx.sampleRate / 10) } });
  const sink = ctx.createGain(); sink.gain.value = 0;
  src.connect(node); node.connect(sink); sink.connect(ctx.destination);
  node.port.onmessage = (ev) => {
    showLevel(S.muted ? 0 : Math.min(100, Math.round(ev.data.level * 400)));
    if (!S.muted && ev.data.level > 0.015) S.lastMicAt = Date.now();
    if (!S.muted && callActive()) {
      wsSend({ realtimeInput: { audio: { data: b64FromBytes(new Uint8Array(ev.data.pcm)), mimeType: `audio/pcm;rate=${S.micRate}` } } });
    }
  };
  S.micNode = node;
}
function stopMic() {
  try { S.micStream && S.micStream.getTracks().forEach((t) => t.stop()); } catch (e) { /* ignore */ }
  try { S.micCtx && S.micCtx.close(); } catch (e) { /* ignore */ }
  S.micCtx = null; S.micNode = null; S.micStream = null;
  showLevel(0);
}

// ---------------------------------------------------------------- live session
async function connect(kind) {
  setStatus(kind === 'new' ? 'Connecting…' : 'Reconnecting…', 'warn');
  if (kind === 'recap') { S.handle = null; S.lastRecapAt = Date.now(); await save(S.ended); }
  const j = await postJSON('/api/token', { session_id: S.sessionId, handle: kind === 'resume' ? S.handle : null,
    mode: S.debrief ? 'debrief' : 'interview', recap: kind === 'recap' });
  const ws = new WebSocket(j.url + '?access_token=' + encodeURIComponent(j.token));
  S.ws = ws; S.live = false; S.connKind = kind;
  ws.onopen = () => ws.send(JSON.stringify({ setup: { model: j.model } }));
  ws.onmessage = async (ev) => {
    const txt = typeof ev.data === 'string' ? ev.data : await ev.data.text();
    let m; try { m = JSON.parse(txt); } catch (e) { return; }
    onServer(m);
  };
  ws.onclose = (ev) => {
    log('socket closed', ev.code, ev.reason);
    if (S.ws !== ws) return;
    const wasLive = S.live, midTurn = S.generating || unsettled();
    S.ws = null; S.live = false; S.reconnecting = false; S.generating = false;
    if (!S.kickedOff && !S.debrief && !S.ended) {
      stopMic(); setStatus('Not connected', '');
      $('lobby').hidden = false; $('joinBtn').disabled = false;
      $('lobbyErr').textContent = 'Could not connect: ' + (ev.reason || 'code ' + ev.code);
      return;
    }
    if (!callActive()) return;
    if (!wasLive) S.reconnectFails++;
    // 1007/1008 mean the handle cannot be resumed; a drop mid-turn would leave a resumed session stuck.
    const fresh = !S.handle || ev.code === 1007 || ev.code === 1008 || midTurn || S.reconnectFails >= 2;
    scheduleReconnect(fresh ? 'recap' : 'resume');
  };
  ws.onerror = () => log('socket error');
}
function scheduleReconnect(kind) {
  if (S.reconnecting || !callActive()) return;
  S.reconnecting = true;
  if (S.reconnectFails === 2) addSys('Connection problem. Reconnecting…');
  setTimeout(async () => {
    if (!callActive()) { S.reconnecting = false; return; }
    try { await connect(kind); } catch (e) {
      log('reconnect failed', e); S.reconnecting = false; S.reconnectFails++;
      scheduleReconnect(S.handle && S.reconnectFails < 2 ? kind : 'recap');
    }
  }, Math.min(15000, 1000 * 2 ** S.reconnectFails));
}
function dropAndReconnect(kind) {
  const old = S.ws; S.ws = null; S.live = false; S.generating = false;
  if (old) { old.onclose = null; try { old.close(); } catch (e) { /* ignore */ } }
  S.reconnecting = true;
  connect(kind).catch((e) => { log('reconnect failed', e); S.reconnecting = false; S.reconnectFails++; scheduleReconnect('recap'); });
}
// GoAway: the server will close this connection soon. Switch when the model has finished generating, is not waiting
// on a tool result and the candidate is not talking, or at the deadline.
function maybeReconnect() {
  if (!S.pendingReconnect || !callActive() || !S.live) return;
  const busy = S.generating || unsettled() || Date.now() - S.lastMicAt < 800;
  if (busy && Date.now() < S.goAwayBy) { setTimeout(maybeReconnect, 300); return; }
  S.pendingReconnect = false;
  dropAndReconnect(S.handle && !S.generating && !unsettled() ? 'resume' : 'recap');
}
// A session that stops answering (seen after resuming mid-turn) is replaced by a fresh, caught-up one.
function watchdog() {
  if (!callActive() || !S.live || !S.expectReplyBy) return;
  if (Date.now() < S.expectReplyBy || Date.now() - S.lastMicAt < 2500 || speaking()) return;
  S.expectReplyBy = 0;
  if (Date.now() - S.lastRecapAt < 45000) { log('no reply, but a fresh session was started recently'); return; }
  log('no reply from the model; starting a fresh session');
  dropAndReconnect('recap');
}
function sendSystem(text) {
  if (!callActive()) return;
  if (claudeMode()) {
    queueTurn('system', text);
    if (!S.debrief) S.events.push({ t: Math.round(elapsedSec()), system: text.slice(0, 200) });
    return;
  }
  if (speaking() || !S.live) { setTimeout(() => sendSystem(text), 700); return; }
  wsSend({ realtimeInput: { text: '[SYSTEM] ' + text } });
  S.expectReplyBy = Date.now() + 20000;
  if (!S.debrief) S.events.push({ t: Math.round(elapsedSec()), system: text.slice(0, 200) });
}

function onServer(m) {
  if (m.setupComplete) {
    S.live = true; S.reconnecting = false; S.reconnectFails = 0; S.connectedAt = Date.now(); S.pendingReconnect = false;
    S.modelOut = false; S.generating = false; S.toolTurnOpen = false; S.awaitingCont = false; S.expectReplyBy = 0;
    setStatus(S.debrief ? 'Debrief' : 'Live', 'live');
    if (S.connKind !== 'new' && !S.debrief) S.events.push({ t: Math.round(elapsedSec()), reconnect: S.connKind });
    if (S.debrief && S.debriefPending) { const t = S.debriefPending; S.debriefPending = null; sendSystem(t); }
    else if (S.connKind === 'recap') {
      sendSystem(S.debrief ? 'The call dropped for a few seconds and is back. Continue the debrief from where it stopped.'
        : 'The call dropped for a few seconds and is back (see CALL SO FAR). Continue the same interview from where it stopped.');
    } else if (!S.kickedOff) {
      S.kickedOff = true; S.startedAt = Date.now(); S.lastVoiceAt = Date.now();
      $('muteBtn').disabled = false; $('endBtn').disabled = false;
      sendSystem('The candidate has joined the call. Start the interview now with your introduction.');
    }
  }
  const u = m.sessionResumptionUpdate;
  if (u && u.resumable && u.newHandle) S.handle = u.newHandle;
  if (m.goAway) {
    log('goAway', m.goAway.timeLeft);
    S.goAwayBy = Date.now() + Math.min(25000, Math.max(0, durMs(m.goAway.timeLeft) - 2000));
    S.pendingReconnect = true; maybeReconnect();
  }
  if (m.toolCall) {
    S.toolTurnOpen = true; S.awaitingCont = true; S.awaitSince = Date.now(); S.modelOut = true; S.expectReplyBy = 0;
    handleToolCall(m.toolCall);
  }
  const c = m.serverContent;
  if (c) {
    if (c.interrupted) {
      stopPlayback();
      S.generating = false; S.toolTurnOpen = false; S.awaitingCont = false;
      // Right after a resume the model has said nothing yet, so being interrupted means it was stuck mid-turn.
      if (S.connKind === 'resume' && !S.modelOut && Date.now() - S.connectedAt < 120000) S.expectReplyBy = Date.now() + 12000;
    }
    const parts = (c.modelTurn && c.modelTurn.parts) || [];
    if (parts.length) { S.generating = true; S.modelOut = true; S.expectReplyBy = 0; }
    for (const p of parts) {
      if (p.inlineData && p.inlineData.data && callActive()) {
        playChunk(p.inlineData.data);
        if (S.endRequested) S.audioAfterEnd = true;
      }
    }
    const said = (t) => (t && t.text ? t.text.replace(/<no speech detected>/gi, '') : '');
    if (said(c.inputTranscription)) {
      addTranscript('You', said(c.inputTranscription));
      // He is still talking, so the model is not stuck; it answers once he finishes.
      if (S.expectReplyBy) S.expectReplyBy = Date.now() + 15000;
    }
    if (said(c.outputTranscription)) addTranscript('Interviewer', said(c.outputTranscription));
    if (c.generationComplete) { S.generating = false; if (!S.toolTurnOpen) S.awaitingCont = false; }
    if (c.turnComplete) {
      S.generating = false;
      if (S.toolTurnOpen) S.toolTurnOpen = false;
      else { S.awaitingCont = false; S.expectReplyBy = 0; }
      if (S.pendingReconnect) maybeReconnect();
      const list = S.debrief ? S.dbTranscript : S.transcript;
      const last = list[list.length - 1];
      if (last) last.done = true;
      if (S.endRequested && S.audioAfterEnd) finishSoon();
    }
  }
}

async function handleToolCall(tc) {
  const functionResponses = [];
  for (const fc of tc.functionCalls || []) {
    let response;
    const args = fc.args || {};
    try {
      if (S.debrief) response = { error: 'The interview is over.' };
      else if (fc.name === 'show_problem') response = { result: await showProblem() };
      else if (fc.name === 'read_shared_doc') {
        const text = doc.value;
        response = { doc: numbered(text), line_count: text.split('\n').length,
          note: S.problemShown ? 'The problem statement and any pasted test cases come first; the candidate writes code below the line that says "' + MARKER + '".' : 'Problem not pasted yet.' };
      } else if (fc.name === 'paste_test_case') response = await pasteCase(args.case_id);
      else if (fc.name === 'take_note') response = { result: 'noted' };
      else if (fc.name === 'get_clock') {
        const e = elapsedSec() / 60;
        response = { elapsed_minutes: Math.floor(e), remaining_minutes: Math.max(0, Math.ceil(sessionMin() - e)) };
      } else if (fc.name === 'end_interview') {
        response = { result: 'The call will end after your goodbye finishes playing.' };
        S.endRequested = true; S.audioAfterEnd = false;
        setTimeout(() => { if (!S.audioAfterEnd) finishSoon(); }, 6000);
      } else response = { error: 'unknown tool' };
    } catch (e) { response = { error: String(e) }; }
    if (!S.debrief) S.events.push({ t: Math.round(elapsedSec()), tool: fc.name, args });
    functionResponses.push({ id: fc.id, name: fc.name, response });
  }
  if (wsSend({ toolResponse: { functionResponses } })) S.expectReplyBy = Date.now() + 20000;
}

// ---------------------------------------------------------------- Claude engine
// The free Copilot engine ("agent") uses the same speech pipeline as Claude.
const claudeMode = () => !!(S.meta && (S.meta.engine === 'claude' || S.meta.engine === 'agent'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function startRecognition() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) throw new Error('this browser has no speech recognition; use Google Chrome');
  C.recOn = true;
  if (C.rec) { try { C.rec.start(); } catch (e) { /* already running */ } return; }
  const rec = new SR();
  rec.lang = 'en-IN'; rec.continuous = true; rec.interimResults = true; rec.maxAlternatives = 1;
  rec.onstart = () => C.echoIdx.clear();
  rec.onresult = (ev) => {
    let interim = '';
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const tr = ev.results[i][0].transcript;
      if (!ev.results[i].isFinal) {
        if (isEcho(tr)) C.echoIdx.set(i, normWords(tr).length);
        else { C.echoIdx.delete(i); interim += ' ' + tr; }
      } else if (isEcho(tr) || normWords(tr).length <= (C.echoIdx.get(i) ?? -9) + 2) {
        // A phrase heard as echo stays echo when Chrome finalizes it, even after the voice has stopped.
        dropEcho(tr);
      } else C.finalText = (C.finalText + ' ' + tr).trim();
    }
    interim = interim.trim();
    if (interim !== C.interim) C.interimAt = Date.now();
    C.interim = interim;
    if (!C.finalText && !C.interim) { renderCaptions(); return; }
    onSpeech();
  };
  rec.onerror = (ev) => {
    log('speech recognition', ev.error);
    if (ev.error === 'not-allowed' || ev.error === 'service-not-allowed') {
      C.recOn = false;
      addSys('Speech recognition is blocked. Allow the microphone for this page, then reload.');
    }
  };
  rec.onend = () => {
    if (C.recOn && callActive() && !S.muted) setTimeout(() => { try { rec.start(); } catch (e) { /* running */ } }, 200);
  };
  C.rec = rec;
  rec.start();
}
// Without headphones the mic hears the interviewer's voice, and Chrome's speech recognition has no echo cancellation.
// A phrase that matches (mostly, and in order) what the interviewer is saying or has just said is that echo.
const ECHO_TAIL_MS = 2500;
// Both sides are normalized the same way, because the recognizer writes "ten" as "10", "I'm" as "I am" and may drop
// a plural "s".
const CONTRACTIONS = { "i'm": 'i am', "you're": 'you are', "we're": 'we are', "they're": 'they are', "it's": 'it is',
  "that's": 'that is', "what's": 'what is', "there's": 'there is', "here's": 'here is', "let's": 'let us',
  "don't": 'do not', "doesn't": 'does not', "didn't": 'did not', "can't": 'can not', "won't": 'will not',
  "isn't": 'is not', "aren't": 'are not', "wasn't": 'was not', "i'll": 'i will', "you'll": 'you will',
  "we'll": 'we will', "it'll": 'it will', "i've": 'i have', "we've": 'we have', "you've": 'you have', "i'd": 'i would' };
const UNITS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve',
  'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen'];
const TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety'];
function normWords(t) {
  const out = [];
  let tens = false;  // the previous word was "thirty" etc., so "one" makes it 31
  for (const raw of String(t).toLowerCase().replace(/[\u2018\u2019]/g, "'").match(/[a-z0-9']+/g) || []) {
    for (const w of (CONTRACTIONS[raw] || raw.replace(/'/g, ' ')).split(' ').filter(Boolean)) {
      const u = UNITS.indexOf(w), k = TENS.indexOf(w);
      if (tens && u > 0 && u < 10) { out[out.length - 1] = String(+out[out.length - 1] + u); tens = false; continue; }
      tens = k >= 2;
      out.push(k >= 2 ? String(k * 10) : u >= 0 ? String(u) : w.length > 3 && w.endsWith('s') ? w.slice(0, -1) : w);
    }
  }
  return out;
}
function lcsLen(a, b) {
  let prev = new Array(b.length + 1).fill(0);
  for (let i = 1; i <= a.length; i++) {
    const cur = new Array(b.length + 1).fill(0);
    for (let j = 1; j <= b.length; j++) cur[j] = a[i - 1] === b[j - 1] ? prev[j - 1] + 1 : Math.max(prev[j], cur[j - 1]);
    prev = cur;
  }
  return prev[b.length];
}
// Echo is one stretch of the interviewer's words, so compare against windows of about the same length; an answer that
// merely reuses some of the question's words ("the time complexity is O of n") then scores low.
function echoScore(words, spoken) {
  const W = words.length + 2, inWords = new Set(words);
  let best = 0;
  for (let s = 0; s < spoken.length && best < words.length; s++) {
    if (inWords.has(spoken[s])) best = Math.max(best, lcsLen(words, spoken.slice(s, s + W)));
  }
  return best / words.length;
}
// Only words that have already come out of the speakers can echo: of the sentence playing now, take the share of
// its words that matches the share of its audio played so far (plus two words of slack).
function playedWords(now) {
  return C.echo.flatMap((e) => {
    if (now < e.start) return [];
    if (now >= e.end) return e.words;
    return e.words.slice(0, Math.ceil(e.words.length * (now - e.start) / (e.end - e.start)) + 2);
  });
}
function isEcho(text) {
  const now = Date.now();
  // The recognizer can hold one long phrase until the voice stops, so every sentence of the current stretch of speech
  // (up to 30 s back) stays until the last one has finished playing.
  C.echo = C.echo.some((e) => e.until > now) ? C.echo.filter((e) => e.end > now - 30000) : [];
  const words = normWords(text);
  const live = speaking();
  if (!C.echo.length || !words.length || (words.length < 3 && !live)) return false;
  return echoScore(words, playedWords(now)) >= (live ? 0.7 : 0.75);
}
function dropEcho(text) {
  log('ignored echo of the interviewer:', text.slice(0, 80));
  if (++C.echoDrops === 3) addSys('Your microphone is picking up the interviewer\'s voice. The room ignores that echo, but headphones work best.');
}
function stopRecognition() {
  C.recOn = false; C.finalText = ''; C.interim = ''; clearTimeout(C.commitTimer);
  try { C.rec && C.rec.stop(); } catch (e) { /* ignore */ }
  renderCaptions();
}
function onSpeech() {
  S.lastVoiceAt = Date.now(); S.lastMicAt = Date.now();
  const words = (C.finalText + ' ' + C.interim).split(/\s+/).filter(Boolean).length;
  if (words >= 3 && (speaking() || C.busy)) bargeIn();
  renderCaptions();
  clearTimeout(C.commitTimer);
  C.commitTimer = setTimeout(commitSpeech, C.interim ? 1200 : 800);
}
// He has stopped talking: send what he said as one turn.
function commitSpeech() {
  // Chrome sometimes leaves a phrase "interim" for a while after he stops; give it a moment, then take it as said.
  if (C.interim && Date.now() - C.interimAt < 2500) { C.commitTimer = setTimeout(commitSpeech, 300); return; }
  const lingering = !!C.interim;
  const text = (C.finalText + ' ' + C.interim).trim();
  C.finalText = ''; C.interim = '';
  if (lingering && C.rec) { try { C.rec.abort(); } catch (e) { /* restarts in onend */ } }
  renderCaptions();
  if (!text || !callActive()) return;
  addTranscript('You', text);
  const list = S.debrief ? S.dbTranscript : S.transcript;
  list[list.length - 1].done = true;
  queueTurn('candidate', text);
}
// He talked over the interviewer: stop the voice and the reply, and remember what he actually heard.
function bargeIn() {
  const now = S.playCtx ? S.playCtx.currentTime : 0;
  // Only a reply with words can be talked over. While the interviewer is still thinking, or chose to stay silent
  // ([WAIT]), there was nothing to interrupt, so no "he talked over you" note goes to the interviewer.
  const said = speaking() || C.reply.replace(/\[WAIT\]/g, '').trim() !== '';
  C.cut = said ? C.played.filter((p) => p.at <= now).map((p) => p.text).join(' ') : null;
  if (C.ctrl) { C.ctrl.abort(); C.ctrl = null; }
  C.ttsGen++; C.ttsChain = Promise.resolve(); C.played = [];
  stopPlayback();
  const stopAt = Date.now();
  C.echo = C.echo.filter((e) => e.start < stopAt);
  for (const e of C.echo) { e.end = Math.min(e.end, stopAt); e.until = Math.min(e.until, stopAt + ECHO_TAIL_MS); }
  log('barge-in; he heard:', C.cut === null ? '(no reply yet)' : C.cut.slice(0, 80));
}
function queueTurn(kind, text) {
  C.queue.push({ kind, text });
  pumpTurns();
}
async function pumpTurns() {
  if (C.pumping) return;
  C.pumping = true;
  try {
    while (C.queue.length && callActive()) {
      const i = C.queue.findIndex((q) => q.kind === 'candidate');
      // Platform messages wait until nobody is talking; his words go first.
      if (i < 0 && (speaking() || C.interim || C.finalText)) { await sleep(400); continue; }
      const item = C.queue.splice(i >= 0 ? i : 0, 1)[0];
      await runTurn(item.kind, item.text);
    }
  } finally { C.pumping = false; }
}
async function runTurn(kind, text) {
  C.busy = true; C.reply = ''; C.shown = 0; C.spokenTo = 0; C.played = [];
  const gen = ++C.ttsGen; C.ttsChain = Promise.resolve();
  const heard = C.cut; C.cut = null;
  const ctrl = new AbortController(); C.ctrl = ctrl;
  try {
    const r = await fetch('/api/turn', { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: ctrl.signal,
      body: JSON.stringify({ session_id: S.sessionId, mode: S.debrief ? 'debrief' : 'interview', kind, text,
        doc: doc.value, elapsed_sec: Math.round(elapsedSec()), heard }) });
    if (!r.ok) {
      let j = {}; try { j = await r.json(); } catch (e) { /* empty */ }
      throw new Error(j.error || `the interviewer is unavailable (${r.status})`);
    }
    const reader = r.body.getReader(); const dec = new TextDecoder(); let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let k;
      while ((k = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, k); buf = buf.slice(k + 1);
        if (line.trim()) await onTurnEvent(JSON.parse(line), gen);
      }
    }
    if (gen === C.ttsGen) flushReply(gen, true);
  } catch (e) {
    if (e.name !== 'AbortError') { log('turn failed', e); addSys('Interviewer problem: ' + e.message); }
  } finally {
    if (C.ctrl === ctrl) C.ctrl = null;
    C.busy = false;
    const list = S.debrief ? S.dbTranscript : S.transcript;
    const last = list[list.length - 1];
    if (last && last.who === 'Interviewer') last.done = true;
    if (S.endRequested && !S.debrief) C.ttsChain.then(() => finishSoon());
  }
}
async function onTurnEvent(ev, gen) {
  if (ev.t === 'ping') {
    const want = ev.waiting ? 'Waiting for Copilot…' : (S.debrief ? 'Debrief' : 'Live');
    if ($('status').textContent !== want) setStatus(want, ev.waiting ? 'warn' : 'live');
    return;
  }
  if ($('status').textContent === 'Waiting for Copilot…') setStatus(S.debrief ? 'Debrief' : 'Live', 'live');
  if (ev.t === 'action') { await doAction(ev); return; }
  if (ev.t === 'error') { addSys('Interviewer problem: ' + ev.d); return; }
  if (ev.t === 'done') { if (ev.ms) log('turn', ev.ms, 'ms', JSON.stringify(ev.usage || {})); return; }
  if (ev.t === 'text' && gen === C.ttsGen) { C.reply += ev.d; flushReply(gen, false); }
}
async function doAction(ev) {
  if (S.debrief) return;
  const args = ev.args || {};
  try {
    if (ev.name === 'show_problem') await showProblem();
    else if (ev.name === 'paste_test_case') await pasteCase(args.case_id);
    else if (ev.name === 'board') boardShow(args);
    else if (ev.name === 'end_interview') S.endRequested = true;
  } catch (e) { log('action failed', ev.name, e); }
  S.events.push({ t: Math.round(elapsedSec()), tool: ev.name,
    args: ev.name === 'board' ? { n: args.n, kind: args.kind, title: args.title } : args });
}
// Show new words in the captions and speak each finished sentence. "[WAIT]" means the interviewer stays silent.
function flushReply(gen, final) {
  let vis = C.reply.replace(/\[WAIT\]/g, '');
  if (!final) { const k = vis.lastIndexOf('['); if (k >= 0 && vis.indexOf(']', k) < 0) vis = vis.slice(0, k); }
  if (vis.length > C.shown) { addTranscript('Interviewer', vis.slice(C.shown)); C.shown = vis.length; }
  for (;;) {
    const rest = vis.slice(C.spokenTo);
    const m = /[.!?](?=\s)|\n/.exec(rest);
    let end = m ? m.index + 1 : -1;
    if (end < 0 && final && rest.trim()) end = rest.length;
    if (end < 0) break;
    speakSentence(rest.slice(0, end), gen);
    C.spokenTo += end;
  }
}
function speakSentence(text, gen) {
  const t = text.trim();
  if (!t || !/[A-Za-z0-9]/.test(t)) return;
  const p = postJSON('/api/tts', { session_id: S.sessionId, text: t });
  p.catch(() => { /* reported below */ });
  C.ttsChain = C.ttsChain.then(async () => {
    let j;
    try { j = await p; } catch (e) { log('voice failed', e); return; }
    if (gen !== C.ttsGen || !callActive() || !j.pcm) return;
    const at = Math.max(S.playCtx.currentTime + 0.03, S.playHead);
    C.played.push({ text: t, at });
    playChunk(j.pcm);
    const now = Date.now(), ctxNow = S.playCtx.currentTime;
    const end = now + (S.playHead - ctxNow) * 1000;
    C.echo.push({ words: normWords(t), start: now + (at - ctxNow) * 1000, end, until: end + ECHO_TAIL_MS });
  });
}
function stopClaude() {
  stopRecognition();
  if (C.ctrl) { C.ctrl.abort(); C.ctrl = null; }
  C.ttsGen++; C.ttsChain = Promise.resolve(); C.queue = []; C.played = []; C.echo = [];
}
async function startClaudeCall() {
  startRecognition();
  S.kickedOff = true; S.startedAt = Date.now(); S.lastVoiceAt = Date.now();
  $('muteBtn').disabled = false; $('endBtn').disabled = false;
  setStatus('Live', 'live');
  sendSystem('The candidate has joined the call. Start the interview now with your introduction.');
}

// ---------------------------------------------------------------- timer, nudges, saving, ending
function nudge(id, atMin, cond, text) {
  if (S.warned[id] || elapsedSec() < atMin * 60) return;
  S.warned[id] = 1;
  if (cond()) sendSystem(text);
}
function tick() {
  if (!S.startedAt || S.ended) return;
  const e = elapsedSec(), left = Math.max(0, sessionMin() * 60 - e);
  $('timer').textContent = `${String(Math.floor(left / 60)).padStart(2, '0')}:${String(Math.floor(left % 60)).padStart(2, '0')}`;
  $('timer').classList.toggle('low', left < 300);
  $('themAvatar').classList.toggle('speaking', !!speaking());
  if (learnMode()) { learnNudges(e); return; }
  const T = S.meta.timing;
  nudge('code', T.approach_by + 3, () => S.problemShown && !hasCode(),
    `It is minute ${T.approach_by + 3} and the candidate has not started coding. In the interest of time, ask him to start coding now.`);
  nudge('grill', T.code_by, () => S.problemShown,
    `It is minute ${T.code_by}. If he is still coding, ask him to wrap up within a couple of minutes. Then run the grilling protocol: walkthrough, his edge cases, then your test cases that break his code.`);
  nudge('q', 40, () => true, '40 minutes have passed. Finish the current point and move to his questions now, if you are not there already.');
  nudge('stop', 45, () => true, 'Time is up (45 minutes). Thank him, say goodbye, and call end_interview.');
  if (e >= (sessionMin() + 4) * 60) endInterview('time limit');
  const quiet = (Date.now() - S.lastVoiceAt) / 1000;
  if (S.problemShown && e < 40 * 60 && quiet > 150 && Date.now() - S.lastNudgeAt > 240000 && !speaking()) {
    S.lastNudgeAt = Date.now();
    sendSystem(`Rahil has been quiet for about ${Math.round(quiet / 60)} minutes (he may be typing). Check in the way a real interviewer would: call read_shared_doc, then briefly ask him to talk you through what he is doing.`);
  }
}
function learnNudges(e) {
  const D = sessionMin();
  nudge('half', D / 2, () => true, `Half of the ${D}-minute session has passed. Check where you are in the session plan and adjust the pace so the deep dives and the recap still fit.`);
  nudge('recap', D - 10, () => true, `About 10 minutes are left in the ${D}-minute session. Finish the current point and move to the recap: ask Rahil to present the whole design end to end as he would in an interview.`);
  nudge('stop', D, () => true, 'Time is up. Give him three short tips and what to review, say goodbye, and call end_interview.');
  if (e >= (D + 5) * 60) endInterview('time limit');
  const quiet = (Date.now() - S.lastVoiceAt) / 1000;
  if (S.problemShown && quiet > 180 && Date.now() - S.lastNudgeAt > 300000 && !speaking()) {
    S.lastNudgeAt = Date.now();
    sendSystem(`Rahil has been quiet for about ${Math.round(quiet / 60)} minutes (he may be writing in the doc). Look at the doc and check in briefly: ask what he is working on or whether he is stuck.`);
  }
}
function snapshot() {
  if (!S.startedAt) return;
  if (doc.value !== S.lastSnap) { S.lastSnap = doc.value; S.snapshots.push({ t: Math.round(elapsedSec()), doc: doc.value }); }
}
function record(final) {
  const clean = (list) => list.map(({ who, t, text }) => ({ who, t, text: text.trim() }));
  return { session_id: S.sessionId, final, level: S.meta && S.meta.level,
    started_at: S.startedAt ? new Date(S.startedAt).toISOString() : null,
    elapsed_min: +(elapsedSec() / 60).toFixed(1), end_reason: S.endReason, transcript: clean(S.transcript),
    debrief_transcript: clean(S.dbTranscript), doc: doc.value, snapshots: S.snapshots, events: S.events };
}
async function save(final) {
  if (!S.sessionId) return null;
  if (!S.ended) snapshot();
  try { return (await postJSON('/api/save', record(final))).saved; } catch (e) { log('save failed', e); return null; }
}
function finishSoon() {
  if (S.finishTimer) return;
  const wait = () => {
    if (speaking()) { S.finishTimer = setTimeout(wait, 300); return; }
    endInterview('the interviewer closed the call');
  };
  S.finishTimer = setTimeout(wait, 600);
}
function closeSocket() {
  const ws = S.ws; S.ws = null; S.live = false;
  if (ws) { ws.onclose = null; try { ws.close(); } catch (e) { /* ignore */ } }
}
async function endInterview(reason) {
  if (S.ended) return;
  snapshot();
  S.ended = true; S.endReason = reason;
  S.events.push({ t: Math.round(elapsedSec()), ended: reason });
  stopMic();
  if (claudeMode()) stopClaude();
  setTimeout(stopPlayback, 200);
  closeSocket();
  setStatus('Ended', '');
  $('muteBtn').disabled = true; $('endBtn').disabled = true;
  $('endscreen').hidden = false;
  if (learnMode()) {
    $('fbLoading').querySelector('h1').textContent = 'Session finished';
    $('fbLoading').querySelector('.lead').textContent = 'Writing your study notes: the design we built, key concepts, what to review and flashcards. This takes a few minutes.';
  }
  const sid = await save(true);
  $('savedMsg').textContent = sid ? `Saved in interview_room/sessions/${sid}.json` : 'Saving failed. Keep this tab open and tell Copilot.';
  grade(false);
}
async function grade(force) {
  $('fbLoading').hidden = false; $('fbBody').hidden = true; $('fbActions').hidden = true; $('fbErr').textContent = '';
  try {
    const fb = await postJSON('/api/evaluate', { session_id: S.sessionId, force });
    S.feedback = fb;
    if (fb.kind === 'learn') renderNotes(fb); else renderFeedback(fb);
  } catch (e) {
    $('fbLoading').hidden = true;
    $('fbErr').textContent = 'Grading failed: ' + e.message;
    $('fbActions').hidden = false; $('retryBtn').hidden = false; $('debriefBtn').hidden = true;
  }
}
const ATTRS = [['algorithms', 'Algorithms'], ['coding', 'Coding'], ['communication', 'Communication'], ['problem_solving', 'Problem solving']];
function verdictClass(v) {
  return { 'Strong Hire': 'sh', 'Hire': 'h', 'Leaning Hire': 'lh', 'Leaning No Hire': 'lnh', 'No Hire': 'nh', 'Strong No Hire': 'snh' }[v] || 'nh';
}
function list(title, items) {
  if (!items || !items.length) return '';
  return `<h3>${esc(title)}</h3><ul>${items.map((x) => `<li>${esc(typeof x === 'string' ? x : JSON.stringify(x))}</li>`).join('')}</ul>`;
}
function renderFeedback(fb) {
  const t = fb.tests || {};
  const tests = t.executed ? `Hidden tests: <b>${t.base_passed}/${t.base_total}</b> passed`
    : `Hidden tests: not run (${esc(t.reason || t.error || 'unknown')})`;
  const failed = (t.failed_named || []).map((r) => `${r.label}: ${r.detail}`)
    .concat((t.large || []).filter((r) => !r.passed).map((r) => `${r.label}: ${r.detail}`))
    .concat(t.failed_random_count ? [`${t.failed_random_count} random small cases`] : []);
  const rows = ATTRS.map(([k, label]) => {
    const a = (fb.attributes || {})[k] || { score: 1, evidence: '' };
    return `<tr><td>${label}</td><td><span class="score s${a.score}">${a.score}/4</span></td><td>${esc(a.evidence)}</td></tr>`;
  }).join('');
  const c = fb.complexity || {};
  $('fbBody').innerHTML = `
    <div class="verdict ${verdictClass(fb.overall)}"><span>Hiring recommendation · ${esc(fb.level)}</span><b>${esc(fb.overall)}</b></div>
    <p class="levelsig">${esc(fb.level_signal || '')}</p>
    <p class="meta2">${esc(fb.problem)} · interviewer ${esc(fb.interviewer)} · ${tests}</p>
    <p>${esc(fb.summary || '')}</p>
    <table class="rubric"><thead><tr><th>Attribute</th><th>Score</th><th>Evidence</th></tr></thead><tbody>${rows}</tbody></table>
    <div class="cols">
      <div>${list('Strengths', fb.strengths)}${list('Edge cases you handled', (fb.edge_cases || {}).handled)}</div>
      <div>${list('Concerns', fb.concerns)}${list('Edge cases you missed', (fb.edge_cases || {}).missed)}</div>
    </div>
    ${failed.length ? list('Failed hidden tests', failed) : ''}
    ${c.stated || c.actual ? `<h3>Complexity</h3><p>You said: ${esc(c.stated || 'n/a')}. Actual: ${esc(c.actual || 'n/a')}.</p>` : ''}
    ${list('What would have raised the rating', fb.next_rating)}
    ${list('Practice next', fb.practice)}
    <p class="muted">Full report: interview_room/sessions/${esc(fb.session_id)}_feedback.md · graded by ${esc(String(fb.model || '').split('/').pop())} against Google's coding rubric. A mock rating, not Google's decision.</p>`;
  $('fbLoading').hidden = true; $('fbBody').hidden = false; $('fbActions').hidden = false;
  $('retryBtn').hidden = true; $('debriefBtn').hidden = false; $('dbName').textContent = name();
}

// Minimal Markdown for the study notes: headings, lists, code blocks, bold and inline code (all text escaped first).
function mdToHtml(src) {
  const inline = (t) => esc(t).replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code>$1</code>');
  const out = []; let list = null; let code = null; let table = null;
  const closeList = () => { if (list) { out.push(`</${list}>`); list = null; } };
  const cells = (l) => l.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
  const closeTable = () => {
    if (!table) return;
    const head = table.length > 1 && /^\s*\|?\s*:?-{2,}/.test(table[1]);
    const rows = (head ? table.slice(2) : table).map((l) => `<tr>${cells(l).map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`);
    out.push('<table>' + (head ? `<thead><tr>${cells(table[0]).map((c) => `<th>${inline(c)}</th>`).join('')}</tr></thead>` : '')
      + `<tbody>${rows.join('')}</tbody></table>`);
    table = null;
  };
  for (const line of String(src).split('\n')) {
    if (code !== null) {
      if (/^```/.test(line)) { out.push(`<pre>${esc(code.join('\n'))}</pre>`); code = null; } else code.push(line);
      continue;
    }
    if (/^\s*\|.*\|\s*$/.test(line)) { closeList(); (table ||= []).push(line); continue; }
    closeTable();
    if (/^\s*(?:-{3,}|\*{3,})\s*$/.test(line)) { closeList(); out.push('<hr>'); continue; }
    if (/^```/.test(line)) { closeList(); code = []; continue; }
    const h = /^(#{1,4})\s+(.*)$/.exec(line);
    const li = /^\s*(?:[-*]|\d+\.)\s+(.*)$/.exec(line);
    if (h) { closeList(); const n = Math.min(4, h[1].length + 1); out.push(`<h${n}>${inline(h[2])}</h${n}>`); }
    else if (li) {
      const want = /^\s*\d+\./.test(line) ? 'ol' : 'ul';
      if (list !== want) { closeList(); out.push(`<${want}>`); list = want; }
      out.push(`<li>${inline(li[1])}</li>`);
    } else if (!line.trim()) closeList();
    else { closeList(); out.push(`<p>${inline(line)}</p>`); }
  }
  if (code !== null) out.push(`<pre>${esc(code.join('\n'))}</pre>`);
  closeTable(); closeList();
  return out.join('\n');
}
function renderNotes(fb) {
  $('fbBody').innerHTML = `<div class="notes">${mdToHtml(fb.notes)}</div>${boardGallery()}
    <p class="muted">Saved as interview_room/sessions/${esc(fb.session_id)}_notes.md · written by ${esc(fb.mentor || 'your mentor')} from the session.</p>`;
  $('fbLoading').hidden = true; $('fbBody').hidden = false; $('fbActions').hidden = false;
  $('retryBtn').hidden = true; $('debriefBtn').hidden = true;
}

// ---------------------------------------------------------------- debrief (a fresh live session seeded with the feedback)
async function startDebrief() {
  if (!S.feedback || S.debrief) return;
  $('debriefBtn').hidden = true; $('endDebriefBtn').hidden = false; $('dbCaption').hidden = false;
  S.debrief = true; S.handle = null;
  S.debriefPending = 'Rahil has joined the debrief call. Start the debrief now.';
  S.endRequested = false;
  try {
    await startMic();
    if (S.playCtx.state !== 'running') await S.playCtx.resume();
    if (claudeMode()) {
      startRecognition(); setStatus('Debrief', 'live');
      sendSystem(S.debriefPending); S.debriefPending = null;
      return;
    }
    await connect('new');
  } catch (e) {
    $('fbErr').textContent = 'Could not start the debrief: ' + e.message;
    endDebrief();
  }
}
async function endDebrief() {
  S.debrief = false; S.handle = null;
  if (claudeMode()) stopClaude();
  closeSocket(); stopMic(); stopPlayback();
  setStatus('Ended', '');
  $('endDebriefBtn').hidden = true; $('debriefBtn').hidden = false;
  await save(true);
}

// ---------------------------------------------------------------- lobby + wiring
async function loadProblems() {
  try {
    const r = await fetch('/api/problems'); const j = await r.json();
    const TRACKS = { HLD: 'System design', LLD: 'Low-level design', MLSD: 'ML system design', GenAI: 'GenAI / LLM' };
    const fill = () => {
      const lv = $('levelSel').value, sel = $('probSel'), keep = sel.value, learn = $('kindSel').value === 'learn';
      const list = j.problems.filter((p) => (learn ? p.kind === 'learn' : p.kind !== 'learn') && (learn || p.levels.includes(lv)));
      sel.innerHTML = (learn ? '' : '<option value="surprise">Surprise me (one you haven\'t done)</option>') +
        list.map((p) => `<option value="${esc(p.id)}">${esc(p.title)} · ${esc(learn ? (TRACKS[p.track] || p.track) : p.topic)}</option>`).join('');
      if ([...sel.options].some((o) => o.value === keep)) sel.value = keep;
      $('lobbyTitle').textContent = learn ? 'System design and AI · learning session' : 'Google coding interview · live mock';
      $('lobbyLead').textContent = learn
        ? 'A two-hour voice session with a senior engineer as your mentor. A real question from recent interviews at Google, Amazon, Uber, PhonePe and others; you brainstorm and build the design together in the shared doc, step by step. No grading: at the end you get study notes with the design, key concepts, what to review and flashcards.'
        : 'A real-time voice interview with a Google engineer. 45 minutes: intros, one real Google question in the shared doc, hard grilling on edge cases and complexity, follow-ups, then your questions. At the end you get a written hiring recommendation, from Strong No Hire to Strong Hire.';
      $('joinBtn').textContent = learn ? 'Start session' : 'Join interview';
    };
    $('levelSel').onchange = fill; $('kindSel').onchange = fill; fill();
    const labels = { agent: 'Copilot in your terminal · free', claude: 'Claude API · about $1 per interview',
      gemini: 'Gemini Live · about $3–6 per interview' };
    const notes = {
      agent: 'Chrome turns your speech into text (Google\'s speech service), Copilot in your terminal plays the interviewer (keep that chat running; replies take a few seconds), and your Mac\'s built-in voice speaks. The transcript and your code are saved on this Mac for grading.',
      claude: 'Chrome turns your speech into text (Google\'s speech service), the interviewer runs on Claude through your own account, and your Mac\'s built-in voice speaks. The transcript and your code are saved on this Mac for grading.',
      gemini: 'Your audio goes to Google\'s Gemini Live API through your own API key. The transcript and your code are saved on this Mac for grading.',
    };
    const es = $('engineSel');
    es.innerHTML = (j.engines || ['agent']).map((e) => `<option value="${e}">${esc(labels[e] || e)}</option>`).join('');
    es.onchange = () => { $('privacyNote').textContent = notes[es.value] || ''; };
    // Optional preselection from the URL, e.g. /?level=L4&problem=prefix&engine=agent
    const qp = new URLSearchParams(location.search);
    if (qp.get('kind') === 'learn') { $('kindSel').value = 'learn'; fill(); }
    if (['L4', 'L5'].includes(qp.get('level'))) { $('levelSel').value = qp.get('level'); fill(); }
    if ([...$('probSel').options].some((o) => o.value === qp.get('problem'))) $('probSel').value = qp.get('problem');
    if ([...es.options].some((o) => o.value === qp.get('engine'))) es.value = qp.get('engine');
    es.onchange();
  } catch (e) { $('lobbyErr').textContent = 'Could not load questions: ' + e.message; }
}
$('ccBtn').onclick = () => $('captions').classList.toggle('hidden');
$('muteBtn').onclick = () => {
  S.muted = !S.muted;
  $('muteBtn').textContent = S.muted ? 'Unmute' : 'Mute';
  $('micState').textContent = S.muted ? 'muted' : '';
  if (S.muted) wsSend({ realtimeInput: { audioStreamEnd: true } });
  if (claudeMode() && callActive()) { if (S.muted) stopRecognition(); else startRecognition(); }
};
$('endBtn').onclick = () => { if (confirm('End the interview now? It will be graded on what you did so far.')) endInterview('the candidate ended the call'); };
$('retryBtn').onclick = () => grade(true);
$('debriefBtn').onclick = startDebrief;
$('endDebriefBtn').onclick = endDebrief;
$('testMic').onclick = async () => {
  try { await startMic(); $('micMsg').textContent = 'If the bar moves when you talk, you are good to go.'; checkBluetoothMic(); }
  catch (e) { $('lobbyErr').textContent = 'Microphone error: ' + e.message; }
};
// Speech recognition uses the Mac's default microphone. If that is a Bluetooth headset (AirPods), macOS switches the
// headset to call mode and the room's voice can go silent, so warn before he joins.
async function checkBluetoothMic() {
  try {
    const devs = await navigator.mediaDevices.enumerateDevices();
    const mic = devs.find((d) => d.kind === 'audioinput' && d.deviceId === 'default') || devs.find((d) => d.kind === 'audioinput');
    const bt = mic && /bluetooth|airpods|buds|headset|hands-free/i.test(mic.label);
    $('btWarn').hidden = !bt;
    if (bt) $('btWarn').textContent = `Your microphone is ${mic.label.replace(/^Default - /, '')}. If you can't hear the `
      + 'interviewer after joining: check the headset has not switched to your phone, or set System Settings → Sound → '
      + 'Input to the MacBook microphone (keep the headset as the output), then rejoin.';
  } catch (e) { /* no device list: nothing to check */ }
}
if (navigator.mediaDevices) navigator.mediaDevices.addEventListener('devicechange', checkBluetoothMic);
$('joinBtn').onclick = async () => {
  $('joinBtn').disabled = true; $('lobbyErr').textContent = '';
  try {
    S.meta = await postJSON('/api/session', { level: $('levelSel').value, problem: $('probSel').value, engine: $('engineSel').value });
    S.sessionId = S.meta.session_id;
    // /?prefill=<earlier session id>: start from that session's final doc (problem, pasted cases and code).
    const pre = new URLSearchParams(location.search).get('prefill');
    if (pre) {
      const r = await fetch('/api/doc?session=' + encodeURIComponent(pre));
      const j = r.ok ? await r.json() : {};
      if (j.doc) { doc.value = j.doc; S.problemShown = true; refreshGutter(); }
    }
    $('roleLabel').textContent = S.meta.kind === 'learn' ? `${S.meta.title} · learning session` : `${S.meta.role} · coding round`;
    if (learnMode()) renderBoard(false);
    $('themName').textContent = `${S.meta.persona.name} · ${S.meta.persona.team}`;
    $('themAvatar').textContent = S.meta.persona.name[0];
    await startMic();
    S.playCtx = new AudioContext({ sampleRate: 24000 });
    await S.playCtx.resume();
    if (claudeMode()) await startClaudeCall(); else await connect('new');
    $('lobby').hidden = true;
    if (!S.timersOn) {
      S.timersOn = true;
      setInterval(tick, 250);
      setInterval(watchdog, 1000);
      setInterval(snapshot, 30000);
      setInterval(() => { if (!S.ended) save(false); }, 30000);
    }
  } catch (e) {
    $('joinBtn').disabled = false;
    $('lobbyErr').textContent = 'Could not start: ' + e.message;
  }
};
window.addEventListener('beforeunload', (e) => {
  if (S.startedAt && !S.ended) {
    try { navigator.sendBeacon('/api/save', JSON.stringify(record(false))); } catch (err) { /* best effort */ }
    e.preventDefault();
  }
});
refreshGutter();
loadProblems();
checkBluetoothMic();
