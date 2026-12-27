// End-to-end test in a real (headless) Chrome: the lobby, a design learning session with the live board and study
// notes, and a coding mock graded with hidden C++ tests. The helper's side is played with agent.py, Rahil's side with
// a stand-in for Chrome's speech recognition (window.__say). No npm packages: Node's built-in WebSocket speaks the
// Chrome DevTools Protocol.
//
//   python3 tests/run_all.py --only browser            (starts a test server, then runs this)
//   ROOM_URL=... ROOM_SESSIONS=... node tests/e2e_browser.mjs [--shots DIR]
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOM = path.join(path.dirname(HERE), 'interview_room');
const FIX = path.join(HERE, 'fixtures');
const BASE = process.env.ROOM_URL;
const SESSIONS = process.env.ROOM_SESSIONS;
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PY = process.env.PYTHON || 'python3';
const at = process.argv.indexOf('--shots');
const SHOTS = at > 0 ? path.resolve(process.argv[at + 1]) : null;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
if (!BASE || !SESSIONS) {
  console.error('Set ROOM_URL and ROOM_SESSIONS, or run: python3 tests/run_all.py --only browser');
  process.exit(2);
}

// Headless Chrome has no speech recognition: this stand-in lets the test speak as Rahil with window.__say(text).
const FAKE_SPEECH = `(() => {
  class FakeRecognition {
    constructor() { window.__rec = this; this.onresult = this.onend = this.onstart = this.onerror = null; }
    start() { setTimeout(() => this.onstart && this.onstart(), 0); }
    stop() {}
    abort() {}
  }
  window.SpeechRecognition = window.webkitSpeechRecognition = FakeRecognition;
  window.__say = (text) => window.__rec.onresult({
    resultIndex: 0, results: [Object.assign([{ transcript: text, confidence: 0.95 }], { isFinal: true })] });
})();`;

class CDP {
  static async connect(url) {
    const ws = new WebSocket(url);
    await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = () => bad(new Error('cannot reach Chrome')); });
    return new CDP(ws);
  }

  constructor(ws) {
    this.ws = ws; this.id = 0; this.pending = new Map(); this.listeners = []; this.pageErrors = [];
    ws.onmessage = (ev) => {
      const m = JSON.parse(ev.data);
      if (m.id && this.pending.has(m.id)) {
        const { ok, bad } = this.pending.get(m.id);
        this.pending.delete(m.id);
        if (m.error) bad(new Error(m.error.message)); else ok(m.result);
      } else if (m.method === 'Runtime.exceptionThrown') {
        this.pageErrors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
      } else if (m.method) {
        this.listeners.forEach((f) => f(m));
      }
    };
  }

  send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((ok, bad) => this.pending.set(id, { ok, bad }));
  }

  async eval(expression) {
    const r = await this.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error('page: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
    return r.result.value;
  }

  async waitFor(expression, ms, what) {
    const end = Date.now() + ms;
    let last = '';
    while (Date.now() < end) {
      try { if (await this.eval(expression)) return; } catch (e) { last = e.message; }
      await sleep(200);
    }
    throw new Error(`timed out waiting for ${what}${last ? ' (' + last + ')' : ''}`);
  }

  async goto(url) {
    const loaded = new Promise((ok) => {
      const f = (m) => {
        if (m.method !== 'Page.loadEventFired') return;
        this.listeners = this.listeners.filter((x) => x !== f);
        ok();
      };
      this.listeners.push(f);
    });
    await this.send('Page.navigate', { url });
    await loaded;
  }

  async shot(name) {
    if (!SHOTS) return;
    const r = await this.send('Page.captureScreenshot', { format: 'png' });
    fs.mkdirSync(SHOTS, { recursive: true });
    fs.writeFileSync(path.join(SHOTS, name + '.png'), Buffer.from(r.data, 'base64'));
    console.log(`  screenshot ${name}.png`);
  }
}

// The helper's side: agent.py against the test server (returns a promise of its output).
function agent(...args) {
  return new Promise((ok, bad) => {
    const p = spawn(PY, ['agent.py', ...args], { cwd: ROOM, env: { ...process.env, INTERVIEW_URL: BASE, ROOM_SESSIONS: SESSIONS } });
    let out = '';
    p.stdout.on('data', (d) => { out += d; });
    p.stderr.on('data', (d) => { out += d; });
    p.on('close', (code) => (code === 0 ? ok(out) : bad(new Error(`agent.py ${args[0]} exited ${code}:\n${out}`))));
  });
}

function check(cond, message) {
  if (!cond) throw new Error(message);
}

function silentWav(file, seconds = 2) {
  const rate = 16000, n = rate * seconds, b = Buffer.alloc(44 + n * 2);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(rate, 24); b.writeUInt32LE(rate * 2, 28);
  b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n * 2, 40);
  fs.writeFileSync(file, b);
}

async function launchChrome() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'room-chrome-'));
  const wav = path.join(dir, 'silence.wav');
  silentWav(wav);
  const port = 9300 + Math.floor(Math.random() * 600);
  const proc = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`,
    '--no-first-run', '--no-default-browser-check', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
    `--use-file-for-fake-audio-capture=${wav}`, '--autoplay-policy=no-user-gesture-required', '--window-size=1440,900',
    'about:blank'], { stdio: 'ignore' });
  for (let i = 0; i < 100; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      const page = list.find((t) => t.type === 'page');
      if (page) return { proc, dir, cdp: await CDP.connect(page.webSocketDebuggerUrl) };
    } catch { /* not up yet */ }
    await sleep(150);
  }
  proc.kill();
  throw new Error('Chrome did not start');
}

// The mentor has finished speaking and no turn is in flight.
const quiet = (cdp) => cdp.waitFor('!speaking() && !C.busy', 90000, 'the voice to finish');

async function learningSession(cdp) {
  await cdp.goto(`${BASE}/?level=L4&problem=sd_ratelimiter&engine=agent&kind=learn`);
  await cdp.waitFor(`document.getElementById('probSel').value === 'sd_ratelimiter'`, 15000, 'the lobby');
  await cdp.shot('lobby');
  const joined = agent('join', '--timeout', '90');
  await cdp.eval(`document.getElementById('joinBtn').click()`);
  const sid = /JOINED session (\S+):/.exec(await joined)[1];

  let waiting = agent('say', 'Hi Rahil! Picture the 8 pm sale. All 80 gateways now share one counter per user in Redis.',
    '--show-problem', '--board', path.join(FIX, 'board_shared_counter.d2'), '--board-title', 'Fix: one shared counter in Redis',
    '--timeout', '150');
  await cdp.waitFor(`B.list.length === 1 && !!document.querySelector('#boardView svg')`, 30000, 'the first diagram');
  check(await cdp.eval(`getComputedStyle(document.getElementById('board')).display !== 'none'`), 'the live board is not visible');
  await cdp.waitFor(`doc.value.includes('Design notes')`, 10000, 'the question in the doc');
  await quiet(cdp);
  await cdp.eval(`__say('How does Redis keep that counter so fast?')`);
  check((await waiting).includes('How does Redis keep that counter so fast?'), 'the helper did not hear his question');

  waiting = agent('say', 'Great question. Redis keeps every counter in memory, so adding one takes well under a millisecond. '
    + 'Next: where do the rules themselves live?', '--board', path.join(FIX, 'board_rules.d2'),
    '--board-title', 'Where the rules live', '--timeout', '150');
  await cdp.waitFor('B.list.length === 2', 30000, 'the second diagram');
  await quiet(cdp);
  await cdp.shot('live-board');
  await cdp.eval(`document.getElementById('boardPrev').click()`);
  check(await cdp.eval(`document.getElementById('boardPos').textContent === '1 / 2'`), 'the board history did not go back');
  await cdp.eval(`document.getElementById('boardNext').click()`);

  await cdp.eval(`__say("Thanks, that makes sense. Let's stop here for today.")`);
  await waiting;
  await agent('say', 'Great work today, Rahil. See you tomorrow!', '--end', '--timeout', '5');
  await cdp.waitFor(`!document.getElementById('endscreen').hidden`, 90000, 'the end screen');
  check((await agent('grade', '--timeout', '180')).includes('SESSION TRANSCRIPT'), 'no notes brief');
  await agent('notes-submit', path.join(FIX, 'notes_day1.md'));
  await cdp.waitFor(`!!document.querySelector('#fbBody .notes') && document.querySelectorAll('#fbBody .boards figure').length === 2`,
    60000, 'the study notes with both diagrams');
  await cdp.shot('notes');
  for (const f of [`${sid}.json`, `${sid}_notes.md`, `${sid}_board_01.svg`, `${sid}_board_02.svg`]) {
    check(fs.existsSync(path.join(SESSIONS, f)), `${f} was not saved`);
  }
}

async function codingSession(cdp) {
  await cdp.goto(`${BASE}/?level=L4&problem=validfirst&engine=agent`);
  await cdp.waitFor(`document.getElementById('probSel').value === 'validfirst'`, 15000, 'the lobby');
  const joined = agent('join', '--timeout', '90');
  await cdp.eval(`document.getElementById('joinBtn').click()`);
  await joined;
  const waiting = agent('say', "Hi Rahil. I'm pasting today's question into the doc; take a minute to read it, then talk me "
    + 'through your approach.', '--show-problem', '--timeout', '150');
  await cdp.waitFor(`doc.value.includes('Your code')`, 30000, 'the question in the doc');
  check(await cdp.eval(`getComputedStyle(document.getElementById('board')).display === 'none'`),
    'the live board must stay hidden in a coding mock');
  // The sample Day 1 doc: the question and a solution with one planted bug (tests/fixtures/day1_doc.txt).
  const code = fs.readFileSync(path.join(FIX, 'day1_doc.txt'), 'utf8');
  await cdp.eval(`doc.value = ${JSON.stringify(code)}; refreshGutter(); doc.dispatchEvent(new Event('input')); true`);
  await quiet(cdp);
  await cdp.shot('coding');
  await cdp.eval(`__say("I'm done with my code. Can you take a look?")`);
  await waiting;
  await agent('say', "Thanks Rahil, that's our time. Goodbye!", '--end', '--timeout', '5');
  await cdp.waitFor(`!document.getElementById('endscreen').hidden`, 90000, 'the end screen');
  check((await agent('grade', '--timeout', '300')).includes('C++'), 'no grading brief with C++ test results');
  await agent('grade-submit', path.join(FIX, 'day1_feedback.json'));
  await cdp.waitFor(`document.getElementById('fbBody').innerText.includes('Leaning No Hire')`, 90000, 'the verdict');
  const text = await cdp.eval(`document.getElementById('fbBody').innerText`);
  const m = /Hidden tests: (\d+)\/(\d+) passed/.exec(text);
  check(m && +m[1] > 0 && +m[1] < +m[2], `the buggy sample code should fail some hidden tests (${m ? m[0] : 'no test line'})`);
  console.log(`  hidden tests for the sample Day 1 code: ${m[1]}/${m[2]} (one planted bug)`);
  await cdp.shot('feedback');
}

const { proc, dir, cdp } = await launchChrome();
let failed = 0;
try {
  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');
  await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false });
  await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: FAKE_SPEECH });
  for (const [name, run] of [['learning session (live board, study notes)', learningSession],
    ['coding mock (problem, code, hidden C++ tests, verdict)', codingSession]]) {
    const t0 = Date.now();
    try {
      await run(cdp);
      console.log(`ok    ${name} (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
    } catch (e) {
      failed++;
      console.log(`FAIL  ${name}: ${e.message}`);
    }
  }
  if (cdp.pageErrors.length) {
    failed++;
    console.log('FAIL  uncaught errors in the page:\n  ' + cdp.pageErrors.join('\n  '));
  }
} finally {
  try { await cdp.send('Browser.close'); } catch { proc.kill(); }
  await sleep(300);
  fs.rmSync(dir, { recursive: true, force: true });
}
console.log(failed ? `${failed} browser check(s) failed` : 'all browser checks passed');
process.exit(failed ? 1 : 0);
