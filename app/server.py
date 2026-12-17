"""Stdlib-only server: one page + POST /api/verdict. No deps, no accounts."""
import json, os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from engine import config_status, panel_health, read_history, run_panel

PAGE = """<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Disagreement Engine — verdicts that keep the dissent</title>
<meta name=description content="One claim. Three open-weight models verdict it independently via Fireworks Nexus. Splits escalate; dissent stays on the record.">
<link rel=icon href="data:,">
<style>
:root{
 --ink:#0a0b0e;--panel:#12141a;--panel2:#171a21;--line:#23262f;--line2:#2e323d;
 --text:#eceef3;--muted:#9aa1b1;--faint:#646b7a;
 --ember:#ff6a00;--ember2:#ffa25e;--supported:#34d399;--refuted:#fb7185;--uncertain:#fbbf24;
 --radius:14px;
 --sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,"Helvetica Neue",Arial,sans-serif;
 --mono:ui-monospace,"SF Mono","Cascadia Code",Menlo,Consolas,monospace;
}
*{box-sizing:border-box;margin:0}
html{scroll-behavior:smooth}
body{font-family:var(--sans);background:var(--ink);color:var(--text);line-height:1.55;
 -webkit-font-smoothing:antialiased;min-height:100vh}
body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
 background:
  radial-gradient(720px 380px at 50% -120px,rgba(255,106,0,.14),transparent 65%),
  radial-gradient(560px 320px at 88% 8%,rgba(255,162,94,.06),transparent 60%);}
.wrap{position:relative;z-index:1;max-width:1020px;margin:0 auto;padding:0 24px 72px}
/* ---------- top bar ---------- */
header{display:flex;align-items:center;gap:14px;padding:22px 0 18px;border-bottom:1px solid var(--line)}
.mark{width:34px;height:34px;flex:none;border:1px solid var(--line2);border-radius:9px;
 background:linear-gradient(160deg,#1c1f27,#101218);display:grid;place-items:center}
.wordmark{font-weight:650;letter-spacing:-.01em;font-size:15px}
.wordmark span{color:var(--faint);font-weight:500}
.head-right{margin-left:auto;display:flex;align-items:center;gap:10px}
.track{font-family:var(--mono);font-size:11px;letter-spacing:.08em;color:var(--faint);text-transform:uppercase}
.badge{font-family:var(--mono);font-size:11px;letter-spacing:.06em;padding:5px 10px;border-radius:999px;
 border:1px solid var(--line2);color:var(--muted);display:inline-flex;align-items:center;gap:7px;background:var(--panel)}
.badge i{width:7px;height:7px;border-radius:50%;background:var(--uncertain);display:block}
.badge.live i{background:var(--supported);box-shadow:0 0 8px rgba(52,211,153,.8)}
/* ---------- hero ---------- */
.hero{padding:56px 0 34px;max-width:760px}
.eyebrow{font-family:var(--mono);font-size:11.5px;letter-spacing:.22em;color:var(--ember2);text-transform:uppercase;margin-bottom:18px}
h1{font-size:clamp(34px,5.4vw,54px);line-height:1.06;letter-spacing:-.03em;font-weight:700}
h1 em{font-style:normal;background:linear-gradient(92deg,var(--ember),var(--ember2));
 -webkit-background-clip:text;background-clip:text;color:transparent}
.lede{margin-top:18px;font-size:17px;color:var(--muted);max-width:640px}
.lede b{color:var(--text);font-weight:600}
/* ---------- composer ---------- */
.composer{background:linear-gradient(180deg,var(--panel2),var(--panel));border:1px solid var(--line2);
 border-radius:18px;padding:20px;box-shadow:0 24px 60px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.04)}
.composer label{font-family:var(--mono);font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:var(--faint);
 display:flex;justify-content:space-between;margin-bottom:10px}
.composer label output{letter-spacing:.04em;text-transform:none}
textarea{width:100%;min-height:92px;resize:vertical;background:#0d0f13;color:var(--text);
 border:1px solid var(--line);border-radius:12px;padding:14px 16px;font:400 16px/1.55 var(--sans);outline:none;
 transition:border-color .15s,box-shadow .15s}
textarea::placeholder{color:var(--faint)}
textarea:focus{border-color:rgba(255,106,0,.55);box-shadow:0 0 0 3px rgba(255,106,0,.14)}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 18px}
.chip{font:500 12.5px var(--sans);color:var(--muted);background:transparent;border:1px solid var(--line2);
 border-radius:999px;padding:6px 12px;cursor:pointer;max-width:100%;white-space:nowrap;overflow:hidden;
 text-overflow:ellipsis;transition:all .15s}
.chip:hover{color:var(--text);border-color:#454b5a;background:#1a1d25}
.chip .lang{font-family:var(--mono);font-size:10px;color:var(--ember2);letter-spacing:.08em;margin-right:6px}
.actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.btn{font:600 14.5px var(--sans);border-radius:10px;padding:11px 22px;cursor:pointer;border:1px solid transparent;
 transition:all .15s;display:inline-flex;align-items:center;gap:8px}
.btn-primary{background:linear-gradient(180deg,#ff7a1a,var(--ember));color:#fff;
 box-shadow:0 8px 24px rgba(255,106,0,.28),inset 0 1px 0 rgba(255,255,255,.25)}
.btn-primary:hover{filter:brightness(1.07);transform:translateY(-1px)}
.btn-primary:disabled{opacity:.55;cursor:wait;transform:none}
.btn-ghost{background:transparent;color:var(--muted);border-color:var(--line2)}
.btn-ghost:hover:not(:disabled){color:var(--text);border-color:#454b5a}
.btn-ghost:disabled{opacity:.4;cursor:not-allowed}
.kbd{font-family:var(--mono);font-size:11px;color:var(--faint);margin-left:auto}
.kbd b{border:1px solid var(--line2);border-bottom-width:2px;border-radius:5px;padding:1px 6px;font-weight:500;color:var(--muted)}
/* ---------- steps ---------- */
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:26px 0 8px}
.step{border:1px solid var(--line);border-radius:var(--radius);padding:16px 18px;background:rgba(18,20,26,.6)}
.step .n{font-family:var(--mono);font-size:11px;color:var(--ember2);letter-spacing:.14em}
.step h3{font-size:14.5px;font-weight:650;margin:7px 0 4px;letter-spacing:-.01em}
.step p{font-size:13px;color:var(--muted)}
/* ---------- results ---------- */
#out{margin-top:34px}
.section-label{font-family:var(--mono);font-size:11px;letter-spacing:.2em;text-transform:uppercase;
 color:var(--faint);margin:0 0 14px;display:flex;align-items:center;gap:12px}
.section-label::after{content:"";flex:1;height:1px;background:var(--line)}
.final{border:1px solid var(--line2);border-radius:18px;padding:26px 28px;margin-bottom:14px;
 background:linear-gradient(150deg,#191c24,#101218 60%);box-shadow:0 24px 60px rgba(0,0,0,.4);
 display:flex;gap:28px;flex-wrap:wrap;align-items:center}
.final .claim{flex:1 1 340px;min-width:0}
.final .claim q,.evidence,.escalation p{overflow-wrap:anywhere}
.final .claim q{font-size:19px;font-weight:600;letter-spacing:-.015em;line-height:1.4;quotes:"\\201C" "\\201D"}
.final .meta{margin-top:12px;font-size:13px;color:var(--muted)}
.final .meta b{color:var(--text);font-weight:600}
.verdict-block{text-align:left;min-width:210px}
.verdict-word{font-size:40px;font-weight:750;letter-spacing:-.03em;line-height:1;text-transform:capitalize}
.conf-row{display:flex;align-items:center;gap:10px;margin-top:12px;font-family:var(--mono);font-size:12px;color:var(--muted)}
.meter{flex:1;height:5px;border-radius:99px;background:#262a34;overflow:hidden;min-width:110px}
.meter i{display:block;height:100%;border-radius:99px;transition:width .7s cubic-bezier(.2,.8,.2,1)}
.dissent{margin-top:14px;font-size:13px;color:var(--muted);border-top:1px dashed var(--line2);padding-top:12px}
.dissent b{color:var(--uncertain);font-weight:600}
.supported{color:var(--supported)}.refuted{color:var(--refuted)}.uncertain{color:var(--uncertain)}
.bg-supported{background:var(--supported)}.bg-refuted{background:var(--refuted)}.bg-uncertain{background:var(--uncertain)}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:18px;
 display:flex;flex-direction:column;gap:10px}
.card.is-dissent{border-color:rgba(251,191,36,.4)}
.card-top{display:flex;align-items:center;gap:9px}
.avatar{width:28px;height:28px;border-radius:8px;flex:none;display:grid;place-items:center;
 font-family:var(--mono);font-size:11px;font-weight:700;color:#0a0b0e}
.model{font-family:var(--mono);font-size:13px;font-weight:600;letter-spacing:-.01em;word-break:break-all}
.routed{font-family:var(--mono);font-size:10.5px;color:var(--faint)}
.pill{margin-left:auto;font-family:var(--mono);font-size:10.5px;font-weight:700;letter-spacing:.09em;
 text-transform:uppercase;padding:4px 9px;border-radius:999px;border:1px solid currentColor;flex:none}
.evidence{font-size:14px;color:#c9cdd8;flex:1}
.card-meta{font-family:var(--mono);font-size:11px;color:var(--faint);display:flex;gap:14px;flex-wrap:wrap;
 border-top:1px solid var(--line);padding-top:11px}
.card-meta b{color:var(--muted);font-weight:500}
.escalation{margin-top:12px;border:1px solid rgba(255,106,0,.35);border-radius:var(--radius);padding:20px 22px;
 background:linear-gradient(150deg,rgba(255,106,0,.09),rgba(255,106,0,.02) 55%,var(--panel))}
.escalation h3{font-size:15px;font-weight:650;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.escalation p{margin-top:8px;font-size:14.5px;color:#d8dbe4;max-width:820px}
.ledger{margin-top:12px;border:1px solid var(--line);border-radius:var(--radius);background:var(--panel);overflow:hidden}
.ledger-scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
.hint{color:var(--refuted);font-size:13px;margin-top:10px}
.ledger-head{display:flex;align-items:baseline;gap:12px;padding:16px 20px 6px;flex-wrap:wrap}
.ledger-head h3{font-size:14.5px;font-weight:650}
.ledger-head span{font-family:var(--mono);font-size:11px;color:var(--faint)}
table{width:100%;min-width:560px;border-collapse:collapse;font-size:13.5px}
th{font-family:var(--mono);font-size:10.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--faint);
 text-align:right;padding:10px 20px;border-bottom:1px solid var(--line);font-weight:500}
th:first-child,td:first-child{text-align:left}
td{padding:11px 20px;border-bottom:1px solid #1b1e26;text-align:right;font-family:var(--mono);font-size:12.5px;color:var(--muted)}
td:first-child{color:var(--text)}
tr.total td{border-bottom:0;color:var(--text);font-weight:650;background:rgba(255,255,255,.02)}
/* call failures + run-level banners: a failed model must never read as a verdict */
.card.call-error{border-color:rgba(251,113,133,.45);background:linear-gradient(180deg,rgba(251,113,133,.07),var(--panel))}
.card.call-error .pill{color:var(--refuted)}
.card.call-error .evidence{color:#fda4af}
.errline{font-family:var(--mono);font-size:11px;color:#fda4af;display:flex;flex-wrap:wrap;gap:6px 12px;
 border-top:1px solid rgba(251,113,133,.25);padding-top:10px}
.errline b{color:#fecdd3;font-weight:600}
.banner{border-radius:var(--radius);padding:13px 16px;font-size:13.5px;margin:0 0 12px;line-height:1.5}
.banner b{font-weight:650}
.banner.warn{border:1px solid rgba(251,191,36,.45);background:rgba(251,191,36,.08);color:#fde68a}
.banner.fail{border:1px solid rgba(251,113,133,.5);background:rgba(251,113,133,.1);color:#fecdd3}
.banner.fail code,.banner.warn code{font-family:var(--mono);font-size:12px}
.errtable{width:100%;min-width:520px;border-collapse:collapse;margin-top:10px;font-size:12.5px}
.errtable th{text-align:left;padding:7px 12px;border-bottom:1px solid rgba(251,113,133,.3);color:#fda4af}
.errtable td{text-align:left;padding:7px 12px;border-bottom:1px solid rgba(251,113,133,.16);
 font-family:var(--mono);color:#fecdd3;vertical-align:top;overflow-wrap:anywhere}
/* empty / loading / error */
.empty{border:1px dashed var(--line2);border-radius:18px;padding:34px 28px;text-align:center;color:var(--muted)}
.empty .seats{display:flex;justify-content:center;gap:10px;margin-bottom:16px}
.seat{width:44px;height:44px;border-radius:12px;border:1px solid var(--line2);display:grid;place-items:center;
 font-family:var(--mono);font-size:12px;color:var(--faint);background:var(--panel)}
.empty b{color:var(--text)}
.loading{display:flex;align-items:center;gap:12px;color:var(--muted);font-size:14.5px;
 border:1px solid var(--line);border-radius:var(--radius);padding:20px 22px;background:var(--panel)}
.spinner{width:18px;height:18px;border-radius:50%;border:2px solid var(--line2);border-top-color:var(--ember);
 animation:spin .7s linear infinite;flex:none}
@keyframes spin{to{transform:rotate(360deg)}}
.error{border:1px solid rgba(251,113,133,.4);background:rgba(251,113,133,.07);color:#fda4af;
 border-radius:var(--radius);padding:16px 20px;font-size:14px}
footer{margin-top:52px;padding-top:20px;border-top:1px solid var(--line);
 display:flex;gap:14px;flex-wrap:wrap;font-size:12.5px;color:var(--faint)}
footer .right{margin-left:auto;font-family:var(--mono);font-size:11px}
.badge{white-space:nowrap}
@media(max-width:820px){.grid,.steps{grid-template-columns:1fr}.track{display:none}.kbd{display:none}
 .hero{padding-top:38px}.final{padding:22px}.wordmark span{display:none}.badge{font-size:10px;padding:4px 8px}th,td{padding-left:12px;padding-right:12px}}
</style></head><body><div class=wrap>
<header>
 <div class=mark aria-hidden=true><svg width=19 height=19 viewBox="0 0 24 24" fill=none>
  <path d="M12 3v18M5 7l7-2 7 2" stroke="#ffa25e" stroke-width=1.8 stroke-linecap=round/>
  <path d="M2.5 13.5L5 7l2.5 6.5a3.4 3.4 0 0 1-5 0Z" fill="#34d399"/>
  <path d="M16.5 13.5L19 7l2.5 6.5a3.4 3.4 0 0 1-5 0Z" fill="#fb7185"/></svg></div>
 <div class=wordmark>Disagreement Engine <span>/ verdict panel</span></div>
 <div class=head-right>
  <span class=track>Fireworks Buildathon · Indie</span>
  <span class=badge id=mode-badge><i></i><span id=mode>MODE · LOADING</span></span>
 </div>
</header>

<section class=hero>
 <p class=eyebrow>Multi-model verdict panel · Fireworks Nexus</p>
 <h1>Don't average the<br><em>disagreement</em> away.</h1>
 <p class=lede>One claim. <b>Three open-weight models</b> verdict it independently — no shared
 context, no anchoring. When they split, a deeper reasoning model adjudicates with all the
 evidence on the table, and <b>the dissent stays on the record</b>, priced to the cent.</p>
</section>

<section class=composer aria-label="Submit a claim">
 <label for=claim>Claim under review <output id=count>0 chars</output></label>
 <textarea id=claim aria-describedby=hint maxlength=4000 placeholder="Paste a claim — e.g. a viral post's assertion, in English or Indonesian…"></textarea>
 <p class=hint id=hint role=alert hidden>Paste a claim first — type or pick a sample above, then convene the panel.</p>
 <div class=chips id=chips aria-label="Sample claims"></div>
 <div class=actions>
  <button class="btn btn-primary" id=go>Convene the panel
   <svg width=15 height=15 viewBox="0 0 24 24" fill=none aria-hidden=true>
   <path d="M5 12h14m-6-6 6 6-6 6" stroke=currentColor stroke-width=2.2 stroke-linecap=round stroke-linejoin=round/></svg></button>
  <button class="btn btn-ghost" id=export disabled>Export verdict JSON</button>
  <span class=kbd><b>⌘</b> + <b>Enter</b> to convene</span>
 </div>
</section>

<section class=steps aria-label="How it works">
 <div class=step><div class=n>01 — PANEL</div><h3>Independent verdicts</h3>
  <p>Three models, isolated contexts. Supported, refuted, or uncertain — with evidence and confidence.</p></div>
 <div class=step><div class=n>02 — ESCALATION</div><h3>Splits get adjudicated</h3>
  <p>A supported-vs-refuted conflict summons a reasoning model. Agreement never gets escalated for show.</p></div>
 <div class=step><div class=n>03 — LEDGER</div><h3>Every call priced</h3>
  <p>Latency, tokens and estimated cost per model, on screen. Truth-checking with a receipt.</p></div>
</section>

<main id=out aria-live=polite></main>
<noscript><div class=error style="margin-top:20px">JavaScript is off, so the panel cannot run here. The server defaults to <b>mock mode</b> (offline, deterministic demo verdicts — not live Nexus calls); enable JavaScript or use the CLI (<span style="font-family:var(--mono)">python3 app/cli.py "a claim"</span>).</div></noscript>

<footer>
 <span id=honesty>Mock mode: deterministic offline verdicts for demo shape — set ENGINE_MODE=nexus for live Nexus calls. Evidence is model-provided, not retrieved; costs are estimates.</span>
 <span class=right>built for the Fireworks Ultra-fast Buildathon</span>
</footer>
</div>
<script>
const esc=s=>String(s??'').replace(/[&<>"'`]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','`':'&#96;'}[c]));
const SAMPLES=[
 ["EN","The Great Wall of China is visible from space with the naked eye."],
 ["ID","Minum air es setelah makan membuat lemak membeku di perut."],
 ["EN","Goldfish have a three-second memory."],
 ["EN","The Eiffel Tower was completed in 1889."],
 ["ID","Nasi goreng berasal dari Indonesia dan bukan adaptasi dari masakan Tionghoa."],
 ["EN","Humans use only ten percent of their brains."],
 ["ID","MSG menyebabkan sakit kepala pada kebanyakan orang."],
 ["EN","Lightning never strikes the same place twice."],
 ["EN","Sharks do not get cancer."],
 ["ID","Kopi membuat tubuh dehidrasi lebih banyak daripada cairan yang diminum."]];
const $=id=>document.getElementById(id);
const claimEl=$('claim'),out=$('out');
let lastResult=null;
$('chips').innerHTML=SAMPLES.map((s,i)=>
 `<button class=chip data-i=${i} title="${esc(s[1])}"><span class=lang>${s[0]}</span>${esc(s[1].length>52?s[1].slice(0,52)+'…':s[1])}</button>`).join('');
$('chips').onclick=e=>{const b=e.target.closest('.chip');if(!b)return;
 claimEl.value=SAMPLES[+b.dataset.i][1];syncCount();claimEl.focus();};
function syncCount(){$('count').textContent=claimEl.value.length+' chars';if(claimEl.value.trim())$('hint').hidden=true;}
claimEl.oninput=syncCount;
claimEl.onkeydown=e=>{if((e.metaKey||e.ctrlKey)&&e.key==='Enter')run();};
$('export').onclick=()=>{if(!lastResult)return;
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(lastResult,null,2)],{type:'application/json'}));
 a.download='disagreement-verdict.json';a.click();};
const pct=x=>Math.round(x*100)+'%';
const money=x=>x==null?'—':'$'+Number(x).toFixed(6).replace(/0+$/,'').replace(/\\.$/,'.0');
const AVA=['#ffa25e','#7dd3fc','#c4b5fd','#fda4af'];
// ---- call-failure rendering (a failed model must never read as a verdict) ----
const KIND_LABEL={auth:'auth rejected',rate_limited:'rate limited',timeout:'timed out',
 network:'network error',protocol:'bad response',server:'provider error',
 not_found:'model/endpoint not found',payment:'payment required',http:'HTTP error',
 unparsed:'unparsed reply',unknown:'call failed'};
const KIND_FIX={auth:'Check NEXUS_API_KEY (401/403: key rejected or lacks access).',
 rate_limited:'429: provider rate limit. Retry after the wait; consider fewer parallel claims.',
 timeout:'No answer within NEXUS_TIMEOUT_S. Raise it (max 120) or check the endpoint.',
 not_found:'404: model id or base URL is wrong. Check NEXUS_MODELS / NEXUS_BASE_URL.',
 payment:'402: account/billing state on the provider side.',
 server:'5xx from the provider. Retried with backoff; try again shortly.',
 protocol:'The endpoint answered with something that is not a chat completion.',
 network:'Could not reach the endpoint. Check NEXUS_BASE_URL and connectivity.'};
const kindOf=p=>(p&&p.error_kind)||(p&&p.parse_ok===false?'unparsed':'unknown');
const isFailed=p=>!!(p&&(p.error||p.parse_ok===false));
const fmtRetryAfter=s=>s==null?'':(Number(s)>=1?Math.round(Number(s))+'s':Number(s).toFixed(2)+'s');
function errLine(p){
 const bits=[];
 bits.push(`<b>${esc(KIND_LABEL[kindOf(p)]||kindOf(p))}</b>`);
 if(p.error_status!=null)bits.push('HTTP '+esc(p.error_status));
 if(p.attempts>1)bits.push(p.attempts+' attempts');
 if(p.error_retry_after_s!=null)bits.push('retry-after '+esc(fmtRetryAfter(p.error_retry_after_s)));
 if(p.error_detail)bits.push(esc(p.error_detail));
 if(!p.error_detail&&p.error)bits.push(esc(String(p.error).slice(0,160)));
 return `<div class=errline>${bits.map(b=>`<span>${b}</span>`).join('')}</div>`;}
function runBanner(d){
 const h=d.health||{};const failed=Number(h.failed||0),calls=Number(h.calls||0);
 const out=[];
 if(d.fallback_mode==='mock')
  out.push(`<div class="banner warn" role=alert><b>MOCK FALLBACK — no live Nexus verdict.</b>
   Nexus calls failed (${esc(d.fallback_reason||'see cards')}), so this panel was re-run offline in mock mode.
   These verdicts are <b>not</b> live model output and are excluded from usage proof.
   Fix the wiring and re-run for a live panel.</div>`);
 if(failed>0){
  const all=!!h.all_failed;
  out.push(`<div class="banner ${all?'fail':'warn'}" role=alert>
   <b>${all?'No live verdict: every model call failed.':failed+' of '+calls+' model calls failed.'}</b>
   ${all?'This panel is unusable as evidence — the uncertain entries below are errors, not model opinions.'
        :'Surviving verdicts still stand; failed cards are marked and are not counted as votes.'}
   <div class=ledger-scroll><table class=errtable><tr><th>Model</th><th>Failure</th><th>Attempts</th><th>Fix</th></tr>
   ${(d.panel||[]).concat(d.escalation?[d.escalation]:[]).filter(isFailed).map(p=>
     `<tr><td>${esc(p.model)}</td><td>${esc(KIND_LABEL[kindOf(p)]||kindOf(p))}${p.error_status!=null?' · HTTP '+esc(p.error_status):''}</td>
      <td>${esc(p.attempts??1)}</td><td>${esc(KIND_FIX[kindOf(p)]||'See server logs / .env.example.')}</td></tr>`).join('')}
   </table></div></div>`);}
 return out.join('');}
function emptyState(models){
 out.innerHTML=`<div class=empty><div class=seats>${models.map((m,i)=>
  `<div class=seat title="${esc(m)}">${esc(m.replace(/^model-/,'').slice(0,2).toUpperCase())}</div>`).join('')}</div>
  <p><b>The panel is seated.</b> Paste a claim above — or pick a sample — and three models
  will verdict it without seeing each other's answers.</p></div>`;}
async function loadConfig(){
 try{const c=await(await fetch('/api/config')).json();
  const live=c.mode==='nexus'&&c.ready_for_nexus;
  const problems=c.config_problems||[];
  $('mode-badge').classList.toggle('live',live);
  $('mode').textContent=live?'NEXUS · LIVE':c.mode==='nexus'?'NEXUS NOT CONFIGURED':c.mode==='mock'?'MOCK · OFFLINE DEMO':'CONFIG ERROR';
  if(problems.length)$('honesty').textContent='Configuration problem ('+c.mode+'): '+problems.join('; ')+'. See .env.example.';
  else if(c.mode==='nexus'&&c.nexus_fallback==='mock')$('honesty').textContent='Live Nexus calls, but NEXUS_FALLBACK=mock: if a call fails the panel re-runs offline and is labeled MOCK FALLBACK (never live). Evidence is model-provided, not retrieved; costs are estimates.';
  else if(live)$('honesty').textContent='Live Nexus calls. Evidence is model-provided, not retrieved; costs are estimates until Nexus pricing is wired.';
  else $('honesty').textContent='Mock mode: deterministic offline verdicts for demo shape — set ENGINE_MODE=nexus for live Nexus calls. Evidence is model-provided, not retrieved; costs are estimates.';
  if(!lastResult)emptyState(c.panel_models||['model-a','model-b','model-c']);
 }catch(e){$('mode').textContent='MODE UNKNOWN';$('honesty').textContent='Mode unknown (config fetch failed). Treat any verdict shown before this loads as unlabelled and re-check; the server defaults to mock mode.';if(!lastResult)out.innerHTML=`<div class=error><b>Mode unknown — configuration could not be loaded.</b> The panel's mode (mock vs live Nexus) is unverified, so no verdict from this page can be trusted yet. Reload the page; if this persists, the server is not answering /api/config.</div>`;}}
function panelCard(p,i,dissentSet){
 const failed=isFailed(p);
 const dissent=dissentSet&&dissentSet.has(p.model+'|'+p.verdict);
 return `<article class="card${dissent?' is-dissent':''}${failed?' call-error':''}">
  <div class=card-top>
   <div class=avatar style="background:${AVA[i%AVA.length]}">${esc(p.model.replace(/^model-/,'').slice(0,2).toUpperCase())}</div>
   <div><div class=model>${esc(p.model)}</div>
   ${p.routed_model&&p.routed_model!==p.model?`<div class=routed>routed → ${esc(p.routed_model)}</div>`:''}</div>
   <span class="pill ${failed?'refuted':esc(p.verdict)}">${failed?'call failed':esc(p.verdict)}</span></div>
  <div class=conf-row><div class=meter><i class="bg-${esc(p.verdict)}" style="width:${pct(p.confidence)}"></i></div>
   <span>${pct(p.confidence)} conf.</span></div>
  <p class=evidence>${esc(p.evidence)}</p>
  ${failed?errLine(p):''}
  <div class=card-meta><span><b>${p.latency_ms} ms</b></span>
   <span>${p.tokens_in??'—'}→${p.tokens_out??'—'} tok</span><span>${money(p.cost_usd_est)} est.</span>
   ${p.attempts>1?`<span>${p.attempts} attempts</span>`:''}
   ${failed?'':(p.parse_ok===false?'<span class=uncertain>unparsed reply</span>':'')}
   ${p.fallback_from?`<span class=uncertain>mock fallback (not live)</span>`:''}
   ${dissent&&!failed?'<span class=uncertain>dissenting</span>':''}</div></article>`;}
async function run(){
 const claim=claimEl.value.trim();
 if(!claim){$('hint').hidden=false;claimEl.focus();return;}
 $('hint').hidden=true;$('export').disabled=true;
 $('go').disabled=true;$('go').firstChild.textContent='Panel deliberating… ';
 out.innerHTML=`<div class=loading><div class=spinner></div>
  Three models are reading the claim independently — no shared context, no peeking.</div>`;
 try{
  const r=await fetch('/api/verdict',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({claim})});
  const d=await r.json();if(!r.ok){
   // 502 = every model call failed: render the per-call diagnostics the
   // server attached instead of a bare error string, so the page says which
   // model failed and what to fix.
   if(d&&d.error&&d.health&&Array.isArray(d.panel))throw Object.assign(new Error(d.error),{payload:d});
   throw new Error(d.error||('HTTP '+r.status));}
  lastResult=d;$('export').disabled=false;
  // A failed call is not a vote: list only real dissents, and say plainly when
  // the minority line would otherwise be made of error entries.
  const realDissent=(d.dissent||[]).filter(p=>!isFailed(p));
  const failedCount=(d.panel||[]).concat(d.escalation?[d.escalation]:[]).filter(isFailed).length;
  const dissent=realDissent.length
   ?`<div class=dissent><b>Panel minority preserved:</b> ${realDissent.map(p=>esc(p.model)+' said '+esc(p.verdict)).join('; ')} — kept on the record, not averaged away.${failedCount?` <span class=uncertain>(${failedCount} failed call${failedCount>1?'s':''} excluded — not votes.)</span>`:''}</div>`
   :failedCount
     ?`<div class=dissent><b>No dissent among the answered models.</b> <span class=uncertain>${failedCount} failed call${failedCount>1?'s':''} excluded — an error is not a vote.</span></div>`
     :`<div class=dissent>No dissent — the panel spoke with one voice.</div>`;
  const dissentSet=new Set((d.dissent||[]).map(p=>p.model+'|'+p.verdict));
  const modeBanner=d.fallback_mode==='mock'
   ?`<div class=dissent style="border-top:0;margin:0;width:100%"><b>MOCK FALLBACK verdict:</b> the Nexus calls failed, so this panel was re-run offline — <b>not</b> a live Nexus model call. Costs are estimates.</div>`
   :d.mode==='mock'
   ?`<div class=dissent style="border-top:0;margin:0;width:100%"><b>MOCK verdict:</b> deterministic offline demo — not a live Nexus model call. Costs are estimates.</div>`
   :d.mode==='nexus'?`<div class=dissent style="border-top:0;margin:0;width:100%"><b>NEXUS verdict:</b> live call — evidence is model-provided, not retrieved.</div>`:'';
  out.innerHTML=`
   ${runBanner(d)}
   <p class=section-label>Verdict of record</p>
   <section class=final>
    ${modeBanner}
    <div class=claim><q>${esc(d.claim)}</q>
     <p class=meta>Agreement <b>${pct(d.agreement)}</b> · ${esc(d.parsed||'')} ·
      confidence range <b>${pct(d.confidence_range[0])}–${pct(d.confidence_range[1])}</b> ·
      ${d.escalated?'escalated to adjudicator':'no escalation needed'}</p>${dissent}</div>
    <div class=verdict-block>
     <div class="verdict-word ${esc(d.final_verdict)}">${esc(d.final_verdict)}</div>
     <div class=conf-row><div class=meter><i class="bg-${esc(d.final_verdict)}" style="width:${pct(d.final_confidence)}"></i></div>
      <span>${pct(d.final_confidence)}</span></div></div>
   </section>
   <p class=section-label>The panel · independent verdicts</p>
   <div class=grid>${d.panel.map((p,i)=>panelCard(p,i,dissentSet)).join('')}</div>
   ${d.escalated&&d.escalation?`<section class=escalation>
     <h3>⚖ Adjudication <span class="pill ${esc(d.escalation.verdict)}">${esc(d.escalation.verdict)}</span>
     <span class=routed>${esc(d.escalation.model)} · ${pct(d.escalation.confidence)} conf.</span></h3>
     <p>${esc(d.escalation.evidence)}</p></section>`:''}
   <section class=ledger>
    <div class=ledger-head><h3>Cost &amp; latency ledger</h3>
     <span>${esc(d.mode||'')}${d.fallback_mode==='mock'?' · MOCK FALLBACK (not live)':''} · ${d.ledger.calls} calls · ${esc(d.evidence_label||'model-provided evidence')} · estimates until Nexus pricing is wired</span></div>
    <div class=ledger-scroll><table><tr><th>Model</th><th>Routed</th><th>Attempts</th><th>Latency</th><th>Tokens in/out</th><th>Cost est.</th></tr>
    ${d.ledger.per_model.map(p=>`<tr><td>${esc(p.model)}</td><td>${esc(p.routed_model||'not_returned')}</td><td>${p.attempts??1}</td><td>${p.latency_ms} ms</td>
      <td>${p.tokens_in??'—'} / ${p.tokens_out??'—'}</td><td>${money(p.cost_usd_est)}</td></tr>`).join('')}
    <tr class=total><td>Total · wall ${d.ledger.total_latency_ms} ms</td><td></td><td></td><td></td><td></td>
      <td>${money(d.ledger.cost_usd_est)}</td></tr></table></div></section>`;
  out.scrollIntoView({behavior:'smooth',block:'start'});
 }catch(e){lastResult=null;$('export').disabled=true;
  if(e&&e.payload){const d=e.payload;
   out.innerHTML=`${runBanner(d)}
    <div class=error><b>Panel could not convene: ${esc(e.message)}.</b>
     No live verdict was produced, so none is shown. Fix the wiring named above and re-run —
     the engine never substitutes mock verdicts unless NEXUS_FALLBACK=mock is set explicitly.</div>`;
  }else{
   out.innerHTML=`<div class=error><b>Panel could not convene:</b> ${esc(e.message)}.
    Check the server is running and that the claim is plain text, then try again.</div>`;}
 }
 finally{$('go').disabled=false;$('go').firstChild.textContent='Convene the panel ';}
}
$('go').onclick=run;
loadConfig();
const deep=new URLSearchParams(location.search).get('claim');
if(deep){claimEl.value=deep;syncCount();run();}
</script></body></html>"""

PANELS_IN_FLIGHT = threading.BoundedSemaphore(8)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)
    def _route(self):
        return urlparse(self.path).path
    def do_GET(self):
        route = self._route()
        if route in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif route == "/health":
            self._send(200, json.dumps({"ok": True, **config_status()}))
        elif route == "/api/config":
            self._send(200, json.dumps(config_status()))
        elif route == "/api/history":
            self._send(200, json.dumps({"runs": read_history()}))
        else:
            self._send(404, json.dumps({"error": "not found"}))
    def _not_found(self):
        self._send(404, json.dumps({"error": "not found"}))
    do_PUT = _not_found
    do_DELETE = _not_found
    do_PATCH = _not_found
    def do_POST(self):
        if self._route() != "/api/verdict":
            return self._send(404, json.dumps({"error": "not found"}))
        ctype = (self.headers.get("Content-Type", "").split(";")[0].strip().lower())
        if ctype != "application/json":
            return self._send(415, json.dumps({"error": "Content-Type must be application/json"}))
        raw_len = self.headers.get("Content-Length")
        try:
            n = int(raw_len) if raw_len is not None else 0
        except (TypeError, ValueError):
            return self._send(400, json.dumps({"error": "invalid Content-Length header"}))
        if n < 0:
            return self._send(400, json.dumps({"error": "invalid Content-Length header"}))
        if n > 65536:
            return self._send(413, json.dumps({"error": "request body too large (max 65536 bytes)"}))
        if not PANELS_IN_FLIGHT.acquire(blocking=False):
            return self._send(503, json.dumps({"error": "panel busy; try again shortly"}))
        try:
            try:
                payload = json.loads(self.rfile.read(n) or b"{}")
            except Exception:
                return self._send(400, json.dumps({"error": "malformed JSON body"}))
            if not isinstance(payload, dict):
                return self._send(400, json.dumps({"error": "JSON body must be an object with a claim field"}))
            try:
                result = run_panel(payload.get("claim", ""))
            except ValueError as e:
                return self._send(400, json.dumps({"error": str(e)[:200]}))
            except Exception:
                return self._send(500, json.dumps({"error": "internal error"}))
            health = result.get("health") or panel_health(result)
            # Never a 200 for a run with no usable verdict: an all-failed nexus
            # panel used to return HTTP 200 with three uncertain entries and
            # agreement 1.0, which reads as a real unanimous result to any
            # client, ledger export or judge. It is a gateway failure, so it
            # is a 502 with the per-call diagnostics attached. Partial
            # failures stay 200 (surviving verdicts are real) and carry
            # health.failed so callers can tell them apart.
            if health.get("all_failed"):
                return self._send(502, json.dumps({
                    "error": "every model call failed; no live verdict",
                    "mode": result.get("mode"),
                    "claim": result.get("claim"),
                    "health": health,
                    "panel": result.get("panel"),
                    "escalation": result.get("escalation"),
                    "fallback_mode": result.get("fallback_mode"),
                    "fallback_reason": result.get("fallback_reason"),
                    "ledger": result.get("ledger"),
                }))
            self._send(200, json.dumps(result))
        finally:
            PANELS_IN_FLIGHT.release()

if __name__ == "__main__":
    raw_port = os.environ.get("PORT", "8090")
    try:
        port = int(raw_port)
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        print(f"invalid PORT {raw_port!r}: expected an integer 1..65535", file=sys.stderr)
        raise SystemExit(2)
    print(f"Disagreement Engine on http://127.0.0.1:{port} mode={os.environ.get('ENGINE_MODE','mock').strip().lower()}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
