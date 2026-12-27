// LEGACY: checks the old paid Gemini Live engine (needs GEMINI_API_KEY and a running room on :8777).
// Not part of tests/run_all.py; the room now uses the free Copilot helper. Kept for reference.

// End-to-end check of the Live API flow used by the interview room (text in, audio + transcript out),
// including a reconnect with a session-resumption handle.
// Run with the server up:  node test_live.mjs            (creates a throwaway L4 session)
//                          node test_live.mjs <graded-session-id>   (also checks the spoken debrief)
const BASE = 'http://127.0.0.1:8777';

async function post(path, body) {
  const r = await fetch(BASE + path, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  });
  const j = await r.json();
  if (!r.ok) throw new Error(path + ' ' + JSON.stringify(j));
  return j;
}
const meta = await post('/api/session', { level: 'L4', problem: 'lakes' });
console.log('session', meta.session_id, 'interviewer', meta.persona.name);
const token = (handle, mode = 'interview', sid = meta.session_id) => post('/api/token', { session_id: sid, handle, mode });

function session(tok, label) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(tok.url + '?access_token=' + encodeURIComponent(tok.token));
    const st = { ws, handle: null, out: '', audioBytes: 0, firstAudioAt: null, sentAt: null, tools: [], onTurn: null };
    st.say = (text) => new Promise((res) => {
      st.onTurn = res;
      st.sentAt = Date.now();
      ws.send(JSON.stringify({ realtimeInput: { text } }));
    });
    ws.onopen = () => ws.send(JSON.stringify({ setup: { model: tok.model } }));
    ws.onmessage = async (ev) => {
      const txt = typeof ev.data === 'string' ? ev.data : Buffer.from(await ev.data.arrayBuffer()).toString();
      const m = JSON.parse(txt);
      if (m.setupComplete) resolve(st);
      const u = m.sessionResumptionUpdate;
      if (u && u.resumable && u.newHandle) st.handle = u.newHandle;
      if (m.toolCall) {
        for (const fc of m.toolCall.functionCalls) {
          st.tools.push(fc.name);
          const response = fc.name === 'read_shared_doc'
            ? { doc: '1| def count_lakes(grid, r, c):\n2|     # TODO\n3|     return 0' }
            : fc.name === 'get_clock' ? { elapsed_minutes: 6, remaining_minutes: 39 } : { result: 'ok' };
          ws.send(JSON.stringify({ toolResponse: { functionResponses: [{ id: fc.id, name: fc.name, response }] } }));
        }
      }
      const c = m.serverContent;
      if (c) {
        for (const p of (c.modelTurn && c.modelTurn.parts) || []) {
          if (p.inlineData && p.inlineData.data) {
            st.audioBytes += Buffer.from(p.inlineData.data, 'base64').length;
            if (!st.firstAudioAt) st.firstAudioAt = Date.now();
          }
        }
        if (c.outputTranscription && c.outputTranscription.text) st.out += c.outputTranscription.text;
        if (c.turnComplete) {
          const t = { text: st.out.trim(), audioSec: +(st.audioBytes / 48000).toFixed(1),
            firstAudioMs: st.firstAudioAt ? st.firstAudioAt - st.sentAt : null, tools: st.tools.slice() };
          st.out = ''; st.audioBytes = 0; st.firstAudioAt = null; st.tools = [];
          if (st.onTurn) st.onTurn(t);
        }
      }
      if (m.goAway) console.log(label, 'goAway', JSON.stringify(m.goAway));
    };
    ws.onclose = (ev) => { console.log(label, 'closed', ev.code, ev.reason || ''); reject(new Error('closed ' + ev.code)); };
  });
}

const withTimeout = (p, ms, what) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error('timeout: ' + what)), ms))]);

const s = await withTimeout(session(await token(), 'A'), 20000, 'setup');
console.log('setupComplete OK');
const log = [];
for (const msg of [
  '[SYSTEM] The candidate has joined the call. Start the interview now with your introduction.',
  `Hi ${meta.persona.name}, I'm Rahil. I have about three years of backend experience at a fintech startup called Zorvex. I'll use Python.`,
  'Okay, I have started writing my function. Can you take a look at what I have in the doc so far?',
]) {
  let t = await withTimeout(s.say(msg), 60000, msg.slice(0, 30));
  // After a tool call the model speaks in a second turn; wait for it, as the room does before switching connections.
  while (t.tools.length) {
    const more = await withTimeout(new Promise((r) => { s.onTurn = r; }), 30000, 'reply after tool');
    t = { ...more, tools: more.tools, text: [t.text, more.text].filter(Boolean).join(' '), firstAudioMs: t.firstAudioMs };
  }
  if (!msg.startsWith('[SYSTEM]')) log.push(['You', msg]);
  if (t.text) log.push(['Interviewer', t.text]);
  console.log('\nCANDIDATE:', msg, '\nINTERVIEWER:', JSON.stringify(t));
}
const handle = s.handle;
console.log('\nresumption handle captured:', Boolean(handle));
s.ws.onclose = null;
s.ws.close();
await new Promise((r) => setTimeout(r, 1500));
const s2 = await withTimeout(session(await token(handle), 'B'), 20000, 'resume setup');
const t = await withTimeout(s2.say('[SYSTEM] Connection check after reconnect: in one short sentence, tell the candidate we are back and name the company he said he works at.'), 60000, 'resume');
console.log('\nAFTER RESUME:', JSON.stringify(t));
console.log(/zorvex/i.test(t.text) ? 'RESUME OK: context kept' : 'RESUME LOST CONTEXT');
s2.ws.onclose = null;
s2.ws.close();

// A fresh session caught up from the saved record (used when a resume is impossible or the session got stuck).
await post('/api/save', { session_id: meta.session_id, final: false, level: 'L4', elapsed_min: 6,
  transcript: log.map(([who, text], i) => ({ who, t: i * 40, text })), doc: '', snapshots: [], events: [] });
const s3 = await withTimeout(session(await post('/api/token', { session_id: meta.session_id, recap: true }), 'C'), 20000, 'recap setup');
const r3 = await withTimeout(s3.say('[SYSTEM] The call dropped for a few seconds and is back (see CALL SO FAR). Continue the same interview from where it stopped.'), 60000, 'recap');
console.log('\nAFTER FRESH RECONNECT:', JSON.stringify(r3));
const r4 = await withTimeout(s3.say('Sorry about that. Quick check, which company did I say I work at?'), 60000, 'recap recall');
console.log('RECALL:', JSON.stringify(r4.text), /zorvex/i.test(r4.text) ? 'RECAP OK' : 'RECAP LOST CONTEXT');
s3.ws.onclose = null;
s3.ws.close();

const graded = process.argv[2];
if (graded) {
  const d = await withTimeout(session(await token(null, 'debrief', graded), 'D'), 20000, 'debrief setup');
  const dt = await withTimeout(d.say('[SYSTEM] Rahil has joined the debrief call. Start the debrief now.'), 90000, 'debrief');
  console.log('\nDEBRIEF:', JSON.stringify(dt));
  d.ws.onclose = null;
  d.ws.close();
}
process.exit(0);
