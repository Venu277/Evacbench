"""Offline results dashboard: one self-contained HTML file next to the data (no server, no API calls)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .evaluate import load_tasks
from .questions import CONTEXT, FORMAT, QTYPES


def _results(d: Path) -> dict:
    out: dict = {}
    for p in sorted((d / "results").glob("*__*.jsonl")):
        model, cond = p.stem.rsplit("__", 1)
        last = {}
        for line in p.read_text().splitlines():
            r = json.loads(line)
            last[r["task_id"]] = r
        out.setdefault(model, {})[cond] = {
            t: {"p": r["pred"], "c": r["correct"], "e": bool(r.get("error")), "r": (r.get("raw") or "")[:200]}
            for t, r in last.items()}
    return out


def _audit(d: Path):
    for f in (Path("reports/human_audit.csv"), d.resolve().parent.parent / "reports" / "human_audit.csv"):
        if f.exists():
            rows = list(csv.DictReader(f.open(newline="")))
            if rows and "agree_corrected" in rows[0]:
                return {"n": len(rows), "entered": sum(r["agree_as_entered"] == "True" for r in rows),
                        "corrected": sum(r["agree_corrected"] == "True" for r in rows)}
    return None


def build(data_dir: Path) -> Path:
    d = Path(data_dir)
    keep = ("task_id", "image", "qtype", "size", "style", "loops", "clutter", "question", "answer", "hops")
    data = {"tasks": [{k: t.get(k) for k in keep} for t in load_tasks(d)], "results": _results(d),
            "audit": _audit(d), "context": CONTEXT, "format": FORMAT, "qtypes": QTYPES}
    html = TEMPLATE.replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    out = d / "dashboard.html"
    out.write_text(html, encoding="utf-8")
    return out


TEMPLATE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>EvacBench results dashboard</title>
<style>
:root{--bg:#f5f7fb;--card:#fff;--ink:#1d2733;--mut:#5a6675;--blue:#1f5fbf;--green:#1c8a4b;--red:#c0392b;--line:#dde3ee}
@media(prefers-color-scheme:dark){:root{--bg:#10151c;--card:#1a212b;--ink:#e8edf4;--mut:#9aa6b6;--blue:#6ea3ff;--green:#4cc27f;--red:#ff7b6b;--line:#2c3644}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,"Segoe UI",Arial,sans-serif;padding-bottom:40px}
header{background:#1f5fbf;color:#fff;padding:14px 24px}h1{margin:0;font-size:20px}header p{margin:3px 0 0;opacity:.88;font-size:12.5px}
main{max-width:1150px;margin:0 auto;padding:6px 16px}h2{font-size:16px;margin:22px 0 8px}h3{font-size:13px;margin:0 0 6px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}.cards,.grid{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}.grid{grid-template-columns:repeat(auto-fit,minmax(330px,1fr))}
.v{font-size:21px;font-weight:700;color:var(--blue)}.l{color:var(--mut);font-size:12px}small{color:var(--mut);font-weight:400}
.row{display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin:12px 0}select,button{font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:6px;padding:5px 8px}
table{border-collapse:collapse;width:100%}td,th{padding:3px 6px;text-align:left;border-bottom:1px solid var(--line);font-size:13px}th{color:var(--mut);font-weight:600}
.bar{height:9px;background:var(--line);border-radius:5px;min-width:90px}.bar i{display:block;height:100%;background:var(--blue);border-radius:5px}
.split{display:grid;grid-template-columns:minmax(260px,1fr) 2fr;gap:12px}@media(max-width:800px){.split{grid-template-columns:1fr}}
.it{display:block;width:100%;text-align:left;margin-bottom:5px}.it.on{border-color:var(--blue)}.ok{color:var(--green);font-weight:700}.no{color:var(--red);font-weight:700}
pre{white-space:pre-wrap;background:var(--bg);padding:8px;border-radius:6px;font-size:12px;margin:6px 0}img{max-width:100%;border:1px solid var(--line);border-radius:6px;background:#fff}.wrap{overflow-x:auto}
</style></head><body>
<header><h1>EvacBench results dashboard</h1><p>Floor-plan tasks whose answers are computed from the plan graph and checked from the pixels. Everything here is read from the saved results; no model is called.</p></header>
<main><div class="row"><label>Model <select id="m"></select></label><label>Condition <select id="c"></select></label><span class="l" id="note"></span></div>
<section id="sum" class="cards"></section>
<h2>Models side by side (real images)</h2><div id="cmp" class="card wrap"></div>
<h2>Where the model succeeds and fails</h2><div id="brk" class="grid"></div>
<h2>Error types</h2><div id="err" class="card"></div>
<h2>Browse tasks</h2><div class="row" id="flt"></div><div class="split"><div id="lst"></div><div id="det" class="card">Select a task to see the plan, the question, the verified answer and the model’s reply.</div></div></main>
<script>
const D=__DATA__,T=D.tasks,Q=D.qtypes,R=D.results,M=Object.keys(R),$=i=>document.getElementById(i);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const wil=(k,n)=>{if(!n)return[0,0];const z=1.96,p=k/n,d=1+z*z/n,c=(p+z*z/(2*n))/d,h=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return[c-h,c+h]};
const pc=x=>Math.round(100*x),hb=h=>h<=3?String(h):h<=5?'4-5':'6+',ql=q=>q.split('_')[0]+' '+q.split('_').slice(1).join(' ');
const st={m:M[0],c:'image',page:0,sel:null,f:{qtype:'',size:'',style:'',loops:'',clutter:'',res:''}};let cur=[];
const join=(m,c)=>{const r=(R[m]&&R[m][c])||{};return T.map(t=>({...t,r:r[t.task_id]}))};
const okr=rows=>rows.filter(x=>x.r&&!x.r.e);
const stat=rows=>{const k=rows.filter(x=>x.r.c).length,n=rows.length,[lo,hi]=wil(k,n);return{k,n,lo,hi,a:n?k/n:0}};
const fmt=s=>s.n?`${pc(s.a)}% <small>[${pc(s.lo)}–${pc(s.hi)}] n=${s.n}</small>`:'–';
const card=(l,v)=>`<div class="card"><div class="v">${v}</div><div class="l">${l}</div></div>`;
function base(){const g={};T.forEach(t=>{(g[t.qtype]??={})[t.answer]=(g[t.qtype][t.answer]||0)+1});return Object.values(g).reduce((a,o)=>a+Math.max(...Object.values(o)),0)/T.length}
function tbl(name,rows,f){const g={};rows.forEach(x=>(g[f(x)]??=[]).push(x));
 return `<div class="card"><h3>${esc(name)}</h3><table>`+Object.keys(g).sort().map(k=>{const s=stat(g[k]);return `<tr><td>${esc(k)}</td><td><div class="bar"><i style="width:${pc(s.a)}%"></i></div></td><td>${fmt(s)}</td></tr>`}).join('')+`</table></div>`}
function errors(ok){const c={};ok.filter(x=>!x.r.c).forEach(x=>{let k;if(x.r.p===null)k='no parseable answer';else if(typeof x.answer==='string')k=x.r.p==='yes'?'Q3: said yes, truth no (missed a blocking room)':'Q3: said no, truth yes (missed a detour)';
 else{const d=x.r.p-x.answer;k=ql(x.qtype)+': '+(d>0?'over':'under')+'-count by '+(Math.abs(d)===1?'1':'2+')}c[k]=(c[k]||0)+1});
 const e=Object.entries(c).sort((a,b)=>b[1]-a[1]);return e.length?'<table>'+e.map(([k,v])=>`<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join('')+'</table>':'No errors.'}
function compare(){const qs=Object.keys(Q);return '<table><tr><th>model</th><th>overall</th>'+qs.map(q=>`<th>${esc(ql(q))}</th>`).join('')+'</tr>'+
 M.filter(m=>R[m].image).map(m=>{const ok=okr(join(m,'image'));return `<tr><td>${esc(m)}</td><td>${fmt(stat(ok))}</td>`+qs.map(q=>`<td>${fmt(stat(ok.filter(x=>x.qtype===q)))}</td>`).join('')+'</tr>'}).join('')+'</table><p class="l">Models answered different numbers of tasks (see n); compare with care. Failed API calls are excluded, not counted as wrong.</p>'}
function render(){const rows=join(st.m,st.c),ok=okr(rows),s=stat(ok),fail=rows.filter(x=>x.r&&x.r.e).length;cur=rows;
 $('note').textContent=st.m.startsWith('mock-')?'Mock model: harness test only, not a finding.':'';
 $('sum').innerHTML=card('Accuracy (95% interval)',fmt(s))+card('Tasks answered',`${ok.length} of ${T.length}`)+card('Failed API calls (excluded)',fail)+card('Majority-class baseline',pc(base())+'%')+
  (D.audit?card('Human audit (as entered / corrected)',`${D.audit.entered}/${D.audit.n} · ${D.audit.corrected}/${D.audit.n}`):'');
 $('cmp').innerHTML=compare();
 $('brk').innerHTML=[['Question type',x=>ql(x.qtype)],['Plan size',x=>x.size+'x'+x.size],['Image style',x=>x.style],['Topology',x=>x.loops],['Clutter',x=>x.clutter]].map(([n,f])=>tbl(n,ok,f)).join('')+
  tbl('Q4: true doorways to the outside',ok.filter(x=>x.qtype.startsWith('Q4')),x=>hb(x.hops))+tbl('Q3: true answer',ok.filter(x=>x.qtype.startsWith('Q3')),x=>x.answer);
 $('err').innerHTML=errors(ok);list()}
const vals=k=>[...new Set(T.map(t=>t[k]))].sort();
function flt(){$('flt').innerHTML=Object.keys(st.f).map(k=>{const o=k==='res'?['correct','wrong','failed']:vals(k);return `<label>${k==='res'?'result':k} <select data-k="${k}"><option value="">all</option>${o.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`).join('')}</select></label>`}).join('')}
const pass=x=>{const f=st.f;if(f.qtype&&x.qtype!==f.qtype||f.size&&String(x.size)!==f.size||f.style&&x.style!==f.style||f.loops&&x.loops!==f.loops||f.clutter&&x.clutter!==f.clutter)return false;
 return !f.res||(f.res==='correct'&&x.r&&!x.r.e&&x.r.c)||(f.res==='wrong'&&x.r&&!x.r.e&&!x.r.c)||(f.res==='failed'&&x.r&&x.r.e)};
function list(){const r=cur.filter(pass),n=Math.max(1,Math.ceil(r.length/12));st.page=Math.min(st.page,n-1);
 $('lst').innerHTML=`<div class="l">${r.length} tasks · page ${st.page+1}/${n} <button data-p="-1">‹</button><button data-p="1">›</button></div>`+r.slice(st.page*12,st.page*12+12).map(x=>
  `<button class="it${x.task_id===st.sel?' on':''}" data-id="${x.task_id}">${x.task_id} · ${esc(ql(x.qtype))} ${!x.r?'':x.r.e?'<span class="no">failed</span>':x.r.c?'<span class="ok">✓</span>':'<span class="no">✗</span>'}</button>`).join('')}
function detail(id){st.sel=id;const x=cur.find(t=>t.task_id===id),r=x.r;list();
 $('det').innerHTML=`<img src="${esc(x.image)}" alt="floor plan" onerror="this.alt='image not found next to this file'"><pre>${esc(D.context)}\n\nQuestion: ${esc(x.question)}\n${esc(D.format)}</pre>
 <p><b>Verified answer:</b> ${esc(x.answer)} <small>(computed from the plan graph)</small></p>`+(r?(r.e?'<p class="no">The API call for this task failed (excluded from accuracy).</p>':
 `<p><b>Model replied:</b> ${esc(r.p)} — ${r.c?'<span class="ok">correct</span>':'<span class="no">wrong</span>'}</p><pre>${esc(r.r)}</pre>`):'<p class="l">This model has no result for this task.</p>')}
function pick(){$('m').innerHTML=M.map(m=>`<option>${esc(m)}</option>`).join('');conds()}
function conds(){const c=Object.keys(R[st.m]||{});$('c').innerHTML=c.map(v=>`<option>${v}</option>`).join('');st.c=c.includes(st.c)?st.c:c[0];$('c').value=st.c}
if(!M.length){document.querySelector('main').innerHTML='<p>No results yet. Run <code>python -m evacbench evaluate</code> first.</p>'}else{
 pick();flt();render();
 $('m').onchange=e=>{st.m=e.target.value;conds();st.page=0;render()};$('c').onchange=e=>{st.c=e.target.value;st.page=0;render()};
 $('flt').onchange=e=>{st.f[e.target.dataset.k]=e.target.value;st.page=0;list()};
 $('lst').onclick=e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.id)detail(b.dataset.id);else{st.page=Math.max(0,st.page+ +b.dataset.p);list()}}}
</script></body></html>"""
