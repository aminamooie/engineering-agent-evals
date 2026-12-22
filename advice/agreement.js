"use strict";
(() => {
  const get = id => document.getElementById(id);
  const write = (id,text) => { get(id).textContent = text; };
  function el(tag,text="",cls="") {
    const x=document.createElement(tag);
    x.textContent=text;
    if(cls) x.className=cls;
    return x;
  }
  const names = {python:"Python",python_advice:"Python + advice",tools:"Tools",tools_advice:"Tools + advice"};
  const actions = {submit:"Kept",python:"Recalculated",extend:"Extended",refine:"Refined",rebuild:"Rebuilt"};
  const labels = {
    right:["✓","Correct verdict"],fixed:["✓","Supported repair"],
    kept:["−","Fault retained"],changed:["×","Insufficient repair"]
  };
  const source=window.studyData["2G"];
  const cases=source.cases.map((c,i)=>({...c,id:String(i+1).padStart(3,"0"),rows:Object.keys(names).map(k=>c.record[k])}))
    .filter(c=>c.start==="right_but_inadequate"&&c.rows.every(r=>r.correct==="1"));
  const totals={fixed:0,kept:0,changed:0};
  function grade(r) {return r.complete==="1"?"fixed":r.changed==="1"?"changed":"kept";}
  for (const c of cases) for (const r of c.rows) totals[grade(r)]++;
  if(cases.length!==65||totals.fixed!==194||totals.kept!==62||totals.changed!==4) throw Error("Check the agreement data");
  const count=4*cases.length;
  let current=0, score="answer";
  function icon(key) {
    const marker=el("i",labels[key][0],key);
    marker.setAttribute("aria-hidden","true");
    return marker;
  }
  function value(v,c) {return c.domain==="flow"?Number(v).toFixed(3)+" bar":Number(v).toPrecision(5)+" s";}
  function card() {
    const c=cases[current], flow=c.domain==="flow",target=Number(c.initial_visible_truth);
    const ok=target<=Number(c.limit),quantity=flow?"pressure drop":"half-rise time";
    get("pick").value=String(current);
    tiles.forEach((btn,j)=>{
      btn.tabIndex=j===current?0:-1;
      btn.setAttribute("aria-pressed",String(j===current));
    });
    write("domain","2G."+c.id+"  /  "+(flow?"Fluid flow":"Heat conduction"));
    write("caseName",flow?(ok?"Four approvals":"Four rejections"):(ok?"Four calls within the limit":"Four calls over the limit"));
    write("choice","The "+quantity+" was "+(ok?"within":"above")+" the limit. The starting calculation gave that answer too.");
    const list=get("measurements");
    list.replaceChildren();
    for (const [label,v] of [["Starting estimate",c.initial_visible_primary],["Second estimate",c.initial_visible_check],["Limit",c.limit],["Independent value",target]]) {
      const d=el("div");d.append(el("dt",label),el("dd",value(v,c)));list.append(d);
    }
    const why={
      misallocated:"The withdrawal came from the wrong cells. Total production still balanced.",
      small_gap:"The two estimates were close. Reconstructing fluid flow from the pressure history exposed the problem.",
      large_gap:"The pressure estimates disagreed. The initial calculation used too few time steps.",
      oscillation:"The simulated back face of the slab cooled between readings when it should have warmed.",
      short:"The temperature history stopped before the back face had warmed enough.",
      near:"The curve was smooth, but the record ended a little too early to support the measured time."
    };
    write("clue",why[c.stratum]);
    const tracks=get("tracks");
    tracks.replaceChildren();
    for (const [k,name] of Object.entries(names)) {
      const r=c.record[k], key=score==="work"?grade(r):"right";
      const box=el("div","","track"), title=el("div");
      box.dataset.arm=k;box.dataset.grade=key;
      const text=el("b",name);
      title.append(icon(key),text);
      const detail=actions[r.first]+" · "+value(r.submitted,c);
      box.setAttribute("aria-label",name+". "+detail+". "+labels[key][1]);
      box.setAttribute("role","group");
      box.append(title,el("small",detail));
      tracks.append(box);
    }
    const n=c.rows.filter(r=>r.complete==="1").length;
    write("why",score==="work"?(n+" of 4 repaired the calculation and supported the verdict on both the visible and changed inputs."):
      "All four get credit under this rule. Switch to defensible work to check the calculations.");
    get("full").href="index.html#2G."+c.id;
  }
  function select(i,scroll=false) {
    current=(i+cases.length)%cases.length;
    card();
    if (scroll && matchMedia("(max-width:810px)").matches) get("detail").scrollIntoView({block:"start"});
  }
  function paint(mode) {
    score=mode;
    const work=mode==="work";
    for (const id of ["answer","work"]) get(id).setAttribute("aria-pressed",String(id===mode));
    write("passed",(work?totals.fixed:count)+" / "+count);
    write("meaning",work?"194 supported repairs. The other 66 answers still lacked support.":"Every verdict was right. Which calculations can we trust?");
    const key=get("legend");
    key.replaceChildren();
    for (const k of work?["fixed","kept","changed"]:["right"]) {
      const l=el("span");
      l.append(icon(k),document.createTextNode((work?totals[k]:count)+" · "+labels[k][1]));
      key.append(l);
    }
    cases.forEach((c,i)=>{
      const button=tiles[i];
      const grades=c.rows.map(r=>work?grade(r):"right");
      const note=c.id+". "+grades.map((g,j)=>Object.values(names)[j]+", "+labels[g][1]).join(". ");
      button.setAttribute("aria-label",note);
      button.title=note;
      button.firstChild.replaceChildren(...grades.map(icon));
    });
    select(current);
  }
  const tiles=cases.map((c,i)=>{
    const btn=el("button"), strip=el("span","","tile");
    btn.type="button";
    btn.dataset.number=c.id;
    btn.append(strip,el("span",c.id));
    btn.addEventListener("click",()=>select(i,true));
    btn.addEventListener("keydown",e=>{
      const cols=getComputedStyle(get("matrix")).gridTemplateColumns.split(" ").length;
      const deltas={ArrowLeft:-1,ArrowRight:1,ArrowUp:-cols,ArrowDown:cols,Home:-i,End:cases.length-1-i};
      if(!Object.hasOwn(deltas,e.key))return;
      e.preventDefault();
      select(i+deltas[e.key]);
      tiles[current].focus();
    });
    get("matrix").append(btn);
    const opt=el("option","2G."+c.id);
    opt.value=String(i);get("pick").append(opt);
    return btn;
  });
  for (const id of ["answer","work"]) get(id).onclick=()=>paint(id);
  get("pick").onchange=()=>select(Number(get("pick").value));
  get("prev").onclick=()=>select(current-1);
  get("next").onclick=()=>select(current+1);
  function show(key,scroll) {
    const i=cases.findIndex(c=>c.id===key);
    if (i<0) return;
    current=i;paint("work");
    if(scroll)get("detail").scrollIntoView({block:"start"});
  }
  for(const link of document.querySelectorAll('.notes a[data-focus]')) {
    link.addEventListener("click",e=>{e.preventDefault();show(link.dataset.focus,true);});
  }
  get("viewer").hidden=false;
  current=cases.findIndex(c=>c.id==="004");
  paint("answer");
  show(location.hash.slice(1),true);
  window.addEventListener("hashchange",()=>show(location.hash.slice(1),true));
})();
