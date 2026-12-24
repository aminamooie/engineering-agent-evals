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
  const names = {python:"Python",python_advice:"Python with advice",tools:"Tools",tools_advice:"Tools with advice"};
  const actions = {submit:"Kept",python:"New program",extend:"Longer recording",refine:"Shorter time steps",rebuild:"Rebuilt schedule"};
  const labels = {
    right:["✓","Right answer"],fixed:["✓","Repaired"],
    kept:["−","Kept the faulty calculation"],changed:["×","Repair still fails a check"]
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
    write("domain","2G."+c.id+"  /  "+(flow?"Flow problem":"Heat problem"));
    write("caseName",ok?"Four times “within the limit”":"Four times “above the limit”");
    write("choice","The "+quantity+" is "+(ok?"within":"above")+" the limit, and the starting calculation says so too.");
    const list=get("measurements");
    list.replaceChildren();
    for (const [label,v] of [["Starting value",c.initial_visible_primary],["At finer resolution",c.initial_visible_check],["Limit",c.limit],["Reference",target]]) {
      const d=el("div");d.append(el("dt",label),el("dd",value(v,c)));list.append(d);
    }
    const why={
      misallocated:"The fault: part of the withdrawal was taken from the wrong cell. The total was still right.",
      small_gap:"The fault: the time steps were too long. The two resolutions agree, but the fluid balance of single cells does not add up.",
      large_gap:"The fault: the time steps were too long, and the two resolutions disagree.",
      oscillation:"The fault: the temperature at the back swings up and down when it should only rise.",
      short:"The fault: the recording stopped long before the back had reached its final temperature.",
      near:"The fault: the curve is smooth, but the recording stopped a little too early to time it accurately."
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
    write("why",score==="work"?(n+" of 4 sessions repaired the calculation. A repair counts only if it passes every check on this problem and on a second one."):
      "By this standard, all four succeed. Switch to “Repaired calculation” to see what each answer rests on.");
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
    write("meaning",work?"194 sessions repaired the calculation. In the other 66 it still fails a check.":"Every answer was right. Were the calculations?");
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
