"""Offline results dashboard: one self-contained HTML file next to the data (no server, no API calls)."""
from __future__ import annotations

import base64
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
    logo = Path(__file__).parent / "assets" / "logo.png"
    block = ""
    if logo.exists():
        uri = "data:image/png;base64," + base64.b64encode(logo.read_bytes()).decode()
        block = f'<p class="lg"><img src="{uri}" alt="EvacBench logo"></p>\n'
    html = TEMPLATE.replace("__DATA__", json.dumps(data).replace("</", "<\\/")).replace("__LOGO__", block)
    out = d / "dashboard.html"
    out.write_text(html, encoding="utf-8")
    return out


TEMPLATE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>EvacBench: how well do AI models read floor plans?</title>
<style>
:root{--ink:#1b1f24;--mut:#5f6b7a;--line:#dde2e8;--blue:#246fb8;--ok:#2b7a4b;--bad:#c0432d;--track:#e9edf2}
*{box-sizing:border-box}html{font-size:clamp(15px,.5vw + 10px,21px)}
body{margin:0;background:#fff;color:var(--ink);font:1rem/1.55 "Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif}
.w{max-width:86rem;margin:0 auto;padding:0 clamp(1rem,3vw,3rem) 5rem}
.hero{max-width:46rem;margin:0 auto;text-align:center}.hero p{margin-left:auto;margin-right:auto}
.top{margin:1.2rem 0 0;font-size:.875rem}.top a{color:var(--mut);text-decoration:none}.top a:hover{color:var(--ink)}
.lg{text-align:center;margin:2rem 0 0;max-width:none}.lg img{width:clamp(96px,8rem,150px);height:auto}
h1{font-size:clamp(1.7rem,2.4vw,2.5rem);line-height:1.15;margin:1rem 0 .7rem;letter-spacing:-.01em}
h2{font-size:1.4rem;line-height:1.25;margin:0 0 .4rem}h3{font-size:1rem;margin:1.3rem 0 .1rem}
section{border-top:1px solid var(--line);margin-top:2.6rem;padding-top:1.3rem}
p{margin:0 0 .6rem;max-width:68ch}.s{color:var(--mut);font-size:.875rem}.lead{font-size:1.15rem;color:var(--mut)}
.pick{margin-top:1.4rem}select{font:inherit;color:var(--ink);background:#fff;border:1px solid #b9c2cd;border-radius:3px;padding:.2rem .5rem;max-width:100%}
.big{font-size:1.8rem;line-height:1.3;font-weight:600;margin-top:1.8rem;margin-bottom:.5rem}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 4rem;align-items:start}@media(max-width:860px){.two{grid-template-columns:1fr}}
.r{display:grid;grid-template-columns:minmax(8rem,14rem) 1fr 6.5rem;gap:.25rem 1.1rem;align-items:center;padding:.55rem 0;border-bottom:1px solid var(--line)}
.t{position:relative;height:.75rem;background:var(--track);border-radius:2px}.t i{display:block;height:100%;background:var(--blue);border-radius:2px}
.t u{position:absolute;top:-.25rem;bottom:-.25rem;width:2px;background:var(--ink);text-decoration:none}.v{text-align:right;white-space:nowrap;font-weight:600;font-variant-numeric:tabular-nums}.v .s{font-weight:400}
@media(max-width:560px){.r{grid-template-columns:1fr 6.5rem}.r .t{grid-column:1/-1;order:3}}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:.5rem .6rem .5rem 0;border-bottom:1px solid var(--line);font-size:.95rem;font-variant-numeric:tabular-nums}th{font-weight:600;color:var(--mut);font-size:.875rem}.on td:first-child{font-weight:700}.wrap{overflow-x:auto}
.mk{display:flex;justify-content:space-between;gap:1rem;padding:.5rem 0;border-bottom:1px solid var(--line)}
.f{display:flex;flex-wrap:wrap;gap:.6rem 1.2rem;margin:.8rem 0}.f label{font-size:.875rem;color:var(--mut)}
.b{display:grid;grid-template-columns:minmax(15rem,22rem) minmax(0,1fr);gap:2rem;margin-top:.5rem}@media(max-width:760px){.b{grid-template-columns:1fr}}
.it{display:flex;justify-content:space-between;width:100%;text-align:left;font:inherit;font-size:.875rem;background:none;border:0;border-bottom:1px solid var(--line);padding:.5rem .25rem;cursor:pointer;color:var(--ink)}
.it:hover{background:#f4f7fa}.it.on{background:#e8f0f8}button:focus-visible,select:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.pg{font-size:.875rem;color:var(--mut);margin:.4rem 0}.pg button{font:inherit;border:1px solid #b9c2cd;background:#fff;border-radius:3px;padding:.05rem .6rem;margin-right:.4rem;cursor:pointer}
.ok{color:var(--ok);font-weight:600}.no{color:var(--bad);font-weight:600}.b img{max-width:min(100%,40rem);border:1px solid var(--line);background:#fff}
details{margin:.5rem 0}summary{cursor:pointer;color:var(--mut);font-size:.875rem}pre{white-space:pre-wrap;font:inherit;font-size:.875rem;color:var(--mut);margin:.4rem 0}
.a{display:grid;grid-template-columns:auto auto;gap:.15rem 1.6rem;justify-content:start;margin:.6rem 0}
</style></head><body><div class="w">
<p class="top"><a href="../../index.html">&lsaquo; Home</a></p>
__LOGO__<div class="hero"><h1>How well do AI models read floor plans?</h1>
<p class="lead">EvacBench draws floor plans, asks questions about them, and checks every answer against the plan itself. These are the saved results for each model we tested.</p>
<p class="pick">Showing <select id="m" aria-label="Model"></select> on <select id="c" aria-label="Kind of images"></select></p>
<div id="head"></div></div>
<div class="two"><div>
<section><h2>What it gets right and wrong</h2><p class="s">Each bar is the share of tasks answered correctly. The black tick shows what you would score by always guessing the most common answer.</p><div id="types"></div></section>
<section><h2>Longer routes and blocked rooms</h2><div id="deep"></div></section></div>
<div><section><h2>What makes it harder</h2><p class="s">Same bars, split by how the floor plans were drawn.</p><div id="fac"></div></section>
<section><h2>Typical mistakes</h2><div id="err"></div></section></div></div>
<section><h2>Compared with the other models</h2><div id="cmp" class="wrap"></div></section>
<section><h2>Check any task yourself</h2><p class="s">Every answer key is computed from the plan, never by a model. Pick a task to see the plan, the correct answer and what the model said.</p><div class="f" id="flt"></div>
<div class="b"><div id="lst"></div><div id="det" class="s">Pick a task from the list.</div></div></section>
<section id="note" class="s"></section></div>
<script>
const D=__DATA__,T=D.tasks,R=D.results,M=Object.keys(R),$=i=>document.getElementById(i);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const wil=(k,n)=>{if(!n)return[0,0];const z=1.96,p=k/n,d=1+z*z/n,c=(p+z*z/(2*n))/d,h=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return[c-h,c+h]};
const pc=x=>Math.round(100*x);
const QN={Q1_count_exits:['Count exits','How many exits does the building have?'],Q2_count_doorways:['Count doorways','How many doorways does one room have?'],Q3_avoid_room:['Avoid a room','Can you get from room A to room B without entering room C?'],Q4_exit_distance:['Distance to the exit','How many doorways must you pass to get outside?']};
const CN={image:'real floor plans',blank:'blank images (control)',shuffled:'the wrong floor plan (control)'};
const st={m:M[0],c:'image',page:0,sel:null,f:{qtype:'',size:'',style:'',loops:'',clutter:'',res:''}};let cur=[];
const join=(m,c)=>{const r=(R[m]&&R[m][c])||{};return T.map(t=>({...t,r:r[t.task_id]}))};
const okr=rows=>rows.filter(x=>x.r&&!x.r.e);
const stat=rows=>{const k=rows.filter(x=>x.r.c).length,n=rows.length,[lo,hi]=wil(k,n);return{k,n,lo,hi,a:n?k/n:0}};
const BASE={};Object.keys(QN).forEach(q=>{const c={},ts=T.filter(t=>t.qtype===q);ts.forEach(t=>c[t.answer]=(c[t.answer]||0)+1);BASE[q]=Math.max(...Object.values(c))/ts.length});
const bar=(name,desc,s,b)=>`<div class="r"><div>${esc(name)}${desc?`<div class="s">${esc(desc)}</div>`:''}</div><div class="t" title="${s.n?'Likely range '+pc(s.lo)+' to '+pc(s.hi)+'%':'No answers'}"><i style="width:${pc(s.a)}%"></i>${b==null?'':`<u style="left:${pc(b)}%" title="Always guessing the most common answer scores ${pc(b)}%"></u>`}</div><div class="v">${s.n?pc(s.a)+'%':'–'}<span class="s"> of ${s.n}</span></div></div>`;
const grp=(title,rows,f,labels)=>{const g={};rows.forEach(x=>(g[f(x)]??=[]).push(x));return `<div><h3>${title}</h3>`+Object.keys(labels).filter(k=>g[k]).map(k=>bar(labels[k],'',stat(g[k]))).join('')+'</div>'};
function mistakes(ok){const c={};ok.filter(x=>!x.r.c).forEach(x=>{let k;if(x.r.p===null)k='Gave no usable answer';else if(x.qtype.startsWith('Q3'))k=x.r.p==='yes'?'Said yes when a room blocked the route':'Said no when a detour existed';
 else{const o=x.r.p>x.answer,q=x.qtype[1];k={1:o?'Counted too many exits':'Counted too few exits',2:o?'Counted too many doorways':'Counted too few doorways',4:o?'Thought the exit was farther than it is':'Thought the exit was closer than it is'}[q]}c[k]=(c[k]||0)+1});
 const e=Object.entries(c).sort((a,b)=>b[1]-a[1]).slice(0,6);return e.length?e.map(([k,v])=>`<div class="mk"><span>${esc(k)}</span><b>${v}</b></div>`).join(''):'<p class="s">No wrong answers.</p>'}
function render(){const rows=join(st.m,st.c),ok=okr(rows),s=stat(ok),fail=rows.filter(x=>x.r&&x.r.e).length;cur=rows;
 $('head').innerHTML=ok.length?`<p class="big">${esc(st.m)} answered ${pc(s.a)}% of the ${s.n} tasks it completed correctly.</p><p class="s">Likely range ${pc(s.lo)} to ${pc(s.hi)}%, because only ${s.n} of ${T.length} tasks were answered.${fail?' '+fail+' calls failed (rate limits) and are left out, not counted as wrong.':''}${st.m.startsWith('mock-')?' This is a test model for the dashboard, not a result.':''}</p>`:'<p class="big">No answers saved for this selection.</p>';
 $('types').innerHTML=Object.keys(QN).map(q=>bar(QN[q][0],QN[q][1],stat(ok.filter(x=>x.qtype===q)),BASE[q])).join('');
 const sz={},L=(a,b)=>Object.fromEntries(a.map((k,i)=>[k,b[i]]));
 $('fac').innerHTML=grp('Plan size',ok,x=>x.size,{3:'3 by 3 rooms',4:'4 by 4 rooms',5:'5 by 5 rooms',6:'6 by 6 rooms'})+grp('Image',ok,x=>x.style,{clean:'Clean drawing',noisy:'Noisy scan'})+grp('Routes',ok,x=>x.loops,{tree:'One route between rooms',looped:'Several routes'})+grp('Furniture',ok,x=>x.clutter,{none:'None',high:'Furniture shapes in rooms'});
 const hb=h=>h<=3?String(h):h<=5?'4':'6';
 $('deep').innerHTML=grp('Distance to the exit: doorways to pass',ok.filter(x=>x.qtype.startsWith('Q4')),x=>hb(x.hops),{1:'1 doorway',2:'2 doorways',3:'3 doorways',4:'4 to 5 doorways',6:'6 or more'})+grp('Avoid a room: the correct answer',ok.filter(x=>x.qtype.startsWith('Q3')),x=>x.answer,{yes:'Yes, a detour exists',no:'No, the room blocks the route'});
 const ms=M.filter(m=>R[m].image);
 $('cmp').innerHTML='<table><tr><th>Model</th><th>All questions</th>'+Object.keys(QN).map(q=>`<th>${QN[q][0]}</th>`).join('')+'</tr>'+ms.map(m=>{const o=okr(join(m,'image')),f=x=>{const a=stat(x);return a.n?`${pc(a.a)}% <span class="s">of ${a.n}</span>`:'–'};return `<tr${m===st.m?' class="on"':''}><td>${esc(m)}</td><td>${f(o)}</td>`+Object.keys(QN).map(q=>`<td>${f(o.filter(x=>x.qtype===q))}</td>`).join('')+'</tr>'}).join('')+'</table><p class="s" style="margin-top:8px">Models answered different numbers of tasks, so compare with care.</p>';
 $('err').innerHTML=mistakes(ok);
 const a=D.audit;$('note').innerHTML=`<p>How to read this: scores come from the saved results in this folder, and no model is called here. “Likely range” is a 95% confidence interval.</p>`+(a?`<p>Human check of the answer key: one person answered ${a.n} tasks from the images alone, and ${a.entered} matched as first entered (${a.corrected} after fixing one typing error).</p>`:'');
 list()}
const vals=k=>[...new Set(T.map(t=>t[k]))].sort();
const FL={qtype:'Question',size:'Plan size',style:'Image',loops:'Routes',clutter:'Furniture',res:'Result'};
function flt(){$('flt').innerHTML=Object.keys(st.f).map(k=>{const o=k==='res'?['correct','wrong','failed']:vals(k);return `<label>${FL[k]} <select data-k="${k}"><option value="">all</option>${o.map(v=>`<option value="${esc(v)}">${esc(k==='qtype'?QN[v][0]:v)}</option>`).join('')}</select></label>`}).join('')}
const pass=x=>{const f=st.f;if(f.qtype&&x.qtype!==f.qtype||f.size&&String(x.size)!==f.size||f.style&&x.style!==f.style||f.loops&&x.loops!==f.loops||f.clutter&&x.clutter!==f.clutter)return false;
 return !f.res||(f.res==='correct'&&x.r&&!x.r.e&&x.r.c)||(f.res==='wrong'&&x.r&&!x.r.e&&!x.r.c)||(f.res==='failed'&&x.r&&x.r.e)};
function list(){const r=cur.filter(pass),n=Math.max(1,Math.ceil(r.length/10));st.page=Math.min(st.page,n-1);
 $('lst').innerHTML=`<div class="pg">${r.length} tasks, page ${st.page+1} of ${n} <button data-p="-1" aria-label="Previous page">Prev</button><button data-p="1" aria-label="Next page">Next</button></div>`+r.slice(st.page*10,st.page*10+10).map(x=>
  `<button class="it${x.task_id===st.sel?' on':''}" data-id="${x.task_id}"><span>${x.task_id.replace('img_','Plan ').replace('_q',', question ')}</span>${!x.r?'<span class="s">not run</span>':x.r.e?'<span class="s">failed</span>':x.r.c?'<span class="ok">correct</span>':'<span class="no">wrong</span>'}</button>`).join('')}
function detail(id){st.sel=id;const x=cur.find(t=>t.task_id===id),r=x.r;list();
 $('det').innerHTML=`<img src="${esc(x.image)}" alt="Floor plan" onerror="this.alt='Image not found: keep this file next to the images folder'"><p style="margin-top:10px"><b>${esc(x.question)}</b></p>
 <div class="a"><span class="s">Correct answer</span><b>${esc(x.answer)}</b>`+(r&&!r.e?`<span class="s">Model answered</span><b class="${r.c?'ok':'no'}">${esc(r.p)} (${r.c?'correct':'wrong'})</b>`:'')+`</div>`+(r&&r.e?'<p class="no">The call for this task failed, so it is left out of the scores.</p>':!r?'<p class="s">This model has no result for this task.</p>':'')+
 `<details><summary>What the model was told</summary><pre>${esc(D.context)}\n\n${esc(D.format)}</pre></details>`}
function conds(){const c=Object.keys(R[st.m]||{});$('c').innerHTML=c.map(v=>`<option value="${v}">${CN[v]||v}</option>`).join('');st.c=c.includes(st.c)?st.c:c[0];$('c').value=st.c}
if(!M.length){document.querySelector('.w').innerHTML='<h1>No results yet</h1><p>Run <code>python -m evacbench evaluate</code> for a model, then build this page again.</p>'}else{
 $('m').innerHTML=M.map(m=>`<option>${esc(m)}</option>`).join('');conds();flt();render();
 $('m').onchange=e=>{st.m=e.target.value;conds();st.page=0;render()};$('c').onchange=e=>{st.c=e.target.value;st.page=0;render()};
 $('flt').onchange=e=>{st.f[e.target.dataset.k]=e.target.value;st.page=0;list()};
 $('lst').onclick=e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.id)detail(b.dataset.id);else{st.page=Math.max(0,st.page+ +b.dataset.p);list()}}}
</script></body></html>"""
