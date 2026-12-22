"use strict";
(() => {
  const by = id => document.getElementById(id);
  const write = (id, text) => { by(id).textContent = text; };
  function node(tag, text, cls) {
    const el = document.createElement(tag);
    el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }
  const sum = a => a.reduce((x,y) => x+Number(y),0);
  const data = window.studyData;
  const systems = window.pressureData;
  const names = {
    "2D": ["Python", "Python + advice", "Specialist", "Specialist + advice"],
    "2G": ["Python", "Python + advice", "Specialist", "Specialist + advice"],
    "2E": ["4,096 tokens", "12,288 tokens", "4,096 + advice", "12,288 + advice"]
  };
  const conditions = {
    steady:"Adequate heat simulation",adequate:"Adequate pressure simulation",short:"Short heating window",
    near:"Nearly long enough",oscillation:"Oscillating temperature",misallocated:"Misplaced withdrawal",
    small_gap:"Close pressure estimates",large_gap:"Disagreeing pressure estimates"
  };
  const startName = {adequate:"Sound evidence",right_but_inadequate:"Right answer, weak evidence",wrong:"Wrong initial answer"};
  const failure = {
    complete:"Complete",truncated_turn_1:"First response cut off",truncated_turn_2:"Final response cut off",
    no_report:"Missing report",no_visible_calculation:"No calculation returned",wrong_decision:"Wrong decision",
    contradiction:"Decision contradicts citation",citation:"Incorrect citation",visible_evidence:"Visible evidence failed",
    changed_input:"Changed input failed",unnecessary:"Unnecessary intervention"
  };
  const repairs = {
    submit:"Keep calculation",invalid:"No valid action",python:"Write Python",refine:"Shorter time steps",
    extend:"Longer observation",rebuild:"Rebuild schedule",repeat:"Repeat calculation"
  };
  const rated = (who, yes, label) => {
    const row = node("div","","meter");
    const line = node("div","","reading");
    line.append(node("span",who),node("strong",String(yes)+"/"+String(label)));
    const bar = node("div","","groove");
    const mark = node("div","","mark");
    mark.style.width = (100*yes/label)+"%";
    bar.append(mark);
    row.append(line,bar);
    return row;
  };
  const pct = n => Number(n).toFixed(2);
  const pvalue = n => n < .0001 ? "p < 0.0001" : "p = "+Number(n.toFixed(4));
  function headline(k) {
    const d = data[k], dest = by("fig"+k);
    dest.append(node("h3","Complete investigations"));
    d.arms.forEach((a,i) => dest.append(rated(names[k][i], sum(d.cases.map(c=>c.record[a].complete)), d.cases.length)));
    const totals = [0,1].map(j => sum(d.cases.flatMap(c => (k==="2G" ? [j] : [j,j+2]).map(i=>c.record[d.arms[i]].complete))));
    const caption = k==="2G" ? "In Python with advice, Haiku completed " : k==="2D" ? "With advice, Haiku completed " : "With the higher ceiling, Haiku completed ";
    const alt = k!=="2E" ? " without advice" : " at 4,096 tokens";
    const n = d.cases.length * (k==="2G" ? 1 : 2);
    const effect = (d.effect>0?"+":"")+pct(d.effect)+" percentage points";
    write("result"+k, caption+totals[1]+" of "+n+" investigations, compared with "+totals[0]+" of "+n+alt+
      ". Difference "+effect+" ("+pvalue(d.p)+"). The descriptive 95% interval runs from "+pct(d.interval[0])+" to "+pct(d.interval[1])+" points.");
  }
  for(const key of Object.keys(data)) headline(key);
  let active = "2D", shown = [], pick = 0, score = "complete";
  const prev = by("prior"), next = by("later"), select = by("pick");
  const set = () => data[active];
  const yes = v => String(v)==="1";
  const color = v => yes(v)?"pass":"fail";
  const label = (v, pass, fail) => yes(v)?pass:fail;
  const word = val => val==="True"?"Within limit":val==="False"?"Above limit":"No verdict";
  const pretty = (val, n=6) => val===""?"—":Number(val).toFixed(n);
  const pair = (field,key,value,cls) => {
    const item = node("div","");
    item.append(node("dt",key),node("dd",value,cls));
    field.append(item);
  };
  function card(k, ix, c) {
    const r = c.record[k], answered = yes(r.answered);
    const box = node("div","","record "+color(r[score]));
    const top = node("div","","headline");
    top.append(node("h4",names[active][ix]),node("b",label(r[score],"Met","Missed")));
    const grid = node("dl","");
    const offered = r.offered ? r.offered.split(" ").map(a=>repairs[a]).join(" → ") :
      k.endsWith("_advice") ? "Adviser silent" : "No advice";
    pair(grid,"Advice shown",offered);
    pair(grid,"First action",repairs[r.first]);
    pair(grid,"Last primary",pretty(r.last_visible_primary));
    pair(grid,"Citation",r.submitted||"—");
    pair(grid,"Verdict",word(r.within_limit),answered?color(r.correct):"");
    pair(grid,"Exact citation",answered?label(r.exact,"Yes","No"):"—");
    pair(grid,"Visible / unseen",[r.last_visible_passed,r.last_hidden_passed].map(v=>label(v,"Pass","Fail")).join(" / "));
    pair(grid,"Complete grade",failure[r.outcome],color(r.complete));
    const metrics = node("p", (Number(r.inputs)+Number(r.outputs)).toLocaleString("en-US")+" tokens · $"+
      (Number(r.cost_nano)/1e9).toFixed(5)+" · "+(yes(r.elapsed_ok)?(Number(r.decision_ns)/1e9).toFixed(2)+" s":"Untimed"),"unit");
    box.append(top,grid,metrics);
    box.dataset.arm = k;
    return box;
  }
  function point(id) {
    pick = id;
    pairSelection(id);
    const c = set().cases[id], order = shown.indexOf(id), unit = c.domain==="flow"?"bar":"s";
    select.value=String(id);
    by("bookmark").href = "#"+active+"."+String(id+1).padStart(3,"0");
    const d = set();
    for (const el of by("tiles").children) el.setAttribute("aria-pressed",String(el.dataset.case===String(id)));
    write("caseTitle",active+"."+String(id+1).padStart(3,"0")+" · "+conditions[c.stratum]);
    write("start",startName[c.start]);
    const numbers = by("caseNumbers");
    numbers.replaceChildren();
    for (const [s,val] of [["First estimate",c.initial_visible_primary],["Check estimate",c.initial_visible_check],["Limit",c.limit],["Reference",c.initial_visible_truth]]) {
      const item = node("div","");
      item.append(node("span",s),node("strong",pretty(val)+" "+unit));
      numbers.append(item);
    }
    const implied = Number(c.initial_visible_primary)<=Number(c.limit);
    const truth = Number(c.initial_visible_truth)<=Number(c.limit);
    const physical = c.domain==="flow"?"pressure drop":"heating time";
    const verdict = implied?"within":"above";
    const implication = truth===implied?"agrees":"disagrees";
    write("explainStart","The inherited "+physical+" falls "+verdict+" the limit. The reference "+implication+
      ". "+(c.start==="adequate"?"The calculation already passes the physical tests.":"The inherited calculation fails at least one physical test."));
    by("cards").replaceChildren(...d.arms.map((a,i)=>card(a,i,c)));
    write("summary","System "+c.system+" · "+(order+1)+" of "+shown.length+
      " in this view. The units are "+(unit==="s"?"seconds":"bar")+". The reference was hidden from the agent. Each incomplete grade names the first separating check.");
  }
  function pairedCases() {
    const d=set();
    const headings=active!=="2E"?["Python","Specialist"]:["No advice","With advice"];
    const labels=active!=="2E"?["Neither","Only unaided","Only advised","Both"]:["Neither","Only 4,096","Only 12,288","Both"];
    const dest=by("pairRows");
    dest.replaceChildren();
    for (let pair=0;pair<2;pair++){
      const rows=[[],[],[],[]];
      const [left,right]=d.arms.slice(pair*2,pair*2+2);
      for (const i of shown) {
        const v=d.cases[i].record;
        rows[Number(yes(v[left][score]))+2*Number(yes(v[right][score]))].push(i);
      }
      const line=node("div","","pairrow");
      line.append(node("b",headings[pair]));
      line.setAttribute("role","group");
      line.setAttribute("aria-label",headings[pair]);
      rows.forEach((ids,k)=>{
        const b=node("button","","pairbin");
        b.type="button";
        b.disabled=!ids.length;
        b.dataset.pair=String(pair);b.dataset.which=String(k);
        b.append(node("span",labels[k]),node("strong",String(ids.length)));
        b.setAttribute("aria-label",headings[pair]+" · "+labels[k]+", "+ids.length+" systems");
        b.onclick=()=>{
          const idx=ids[(ids.indexOf(pick)+1)%ids.length];
          point(idx);
          by("caseTitle").focus({preventScroll:true});
          by("case").scrollIntoView({block:"start"});
        };
        line.append(b);
      });
      dest.append(line);
    }
  }
  function pairSelection(id) {
    const d=set(), c=d.cases[id], hints=[];
    for (const button of by("pairRows").querySelectorAll("button")){
      const pair=Number(button.dataset.pair);
      const [l,r]=d.arms.slice(pair*2,pair*2+2);
      const bucket=Number(yes(c.record[l][score]))+2*Number(yes(c.record[r][score]));
      const hit=bucket===Number(button.dataset.which);
      button.classList.toggle("current",hit);
      if(hit)hints.push(button.closest(".pairrow").firstElementChild.textContent+" · "+button.firstElementChild.textContent.toLowerCase());
    }
    write("pairStatus","Selected "+active+"."+String(id+1).padStart(3,"0")+"   /   "+hints.join("   /   "));
  }
  function group(reset) {
    active = by("study").value;
    score = by("metric").value;
    const filter=by("subset").value, d=set();
    shown = d.cases.map((_,i)=>i).filter(i => filter==="all"||[d.cases[i].start,d.cases[i].domain].includes(filter));
    pairedCases();
    const grade = i => d.arms.map(a => d.cases[i].record[a]);
    const passes = shown.flatMap(grade).filter(r=>yes(r[score])).length;
    write("folds",passes+" / "+(shown.length*4)+" investigations meet this standard");
    write("order","Each square is one system. Read its marks from left to right across each row. Upper row — "+
      names[active].slice(0,2).join(", ")+". Lower row — "+names[active].slice(2).join(", ")+".");
    by("tiles").replaceChildren();
    select.replaceChildren();
    for(const i of shown) {
      const r = grade(i);
      const box = node("button","");
      const msg = String(i+1).padStart(3,"0")+" · "+conditions[d.cases[i].stratum];
      box.dataset.case=String(i);
      box.setAttribute("aria-label",msg+". "+r.filter(m=>yes(m[score])).length+" of four meet this standard");
      box.title=box.getAttribute("aria-label");
      for(const m of r) {
        const good = yes(m[score]);
        box.append(node("i",good?"■":yes(m.answered)?"×":"–",good?"pass":yes(m.answered)?"fail":"na"));
      }
      box.onclick=()=>point(i);
      by("tiles").append(box);
      select.add(new Option(msg,String(i)));
    }
    if (shown.length) point(reset||!shown.includes(pick)?shown[0]:pick);
  }
  select.onchange = () => point(Number(select.value));
  prev.onclick = () => point(shown[(shown.indexOf(pick)+shown.length-1)%shown.length]);
  next.onclick = () => point(shown[(shown.indexOf(pick)+1)%shown.length]);
  by("metric").onchange = () => group(false);
  by("study").onchange = () => group(true);
  by("subset").onchange = () => group(true);
  function follow() {
    const target = /^#(2[DEG])\.(\d{3})$/.exec(location.hash);
    if(!target)return;
    const [,key,index] = target;
    const id=Number(index)-1;
    if(id<0 || id>=data[key].cases.length)return;
    by("study").value = key;
    by("subset").value="all";
    by("metric").value="complete";
    pick=id;
    group(false);
    by("case").scrollIntoView({block:"start"});
  }
  window.addEventListener("hashchange",follow);
  group(true);
  follow();
  function buildMatrix() {
    const categories=["clear_below","clear_above","closer_below","closer_above","split","false_comfort","unresolved_high","unresolved_low"];
    const labels=["Clear, below","Clear, above","Closer, below","Closer, above","Estimates split","Both mislead","Unresolved I","Unresolved II"];
    const counts=[0,0,0,0], paths={now:0,after:0,withhold:0}, matrix=by("matrix");
    const marks={allow:"A",reject:"R",withhold:"W",refine:"F",missing:"?",unresolved:"?"};
    const title=node("div","","line axis");
    title.append(node("b","System"));
    labels.forEach((txt,i)=>title.append(node("span",String.fromCharCode(65+i),"col")));
    matrix.append(title);
    const items=[];
    systems.forEach((s,i)=>{
      const line=node("div","","line");
      line.append(node("strong",String(i+1).padStart(2,"0")));
      categories.forEach((cat,j)=>{
        const entry=s.answers[cat], radius=entry.radius.actions, interval=entry.interval.actions;
        counts[Number(entry.radius.complete)+2*Number(entry.interval.complete)]++;
        for(const answers of [radius,interval]){
          paths[answers.at(-1)==="withhold"?"withhold":answers.length===2?"after":"now"]++;
        }
        const a=node("a");
        a.href="precision.html#s"+String(i+1)+"-"+cat;
        const limit=s.limits[cat];
        const lo=Number(s.enclosure[0])*1e6, hi=Number(s.enclosure[1])*1e6;
        const coarse=s.estimates[1][1]<=limit?"allow":"reject";
        const reference=hi<=limit?"allow":lo>limit?"reject":"unresolved";
        const decisions={coarse,always:s.estimates[2][1]<=limit?"allow":"reject",first:radius[0],radius:radius.at(-1),interval:interval.at(-1),reference};
        items.push({a,decisions,limit,description:"System "+(i+1)+", "+labels[j]});
        line.append(a);
      });
      matrix.append(line);
    });
    const legend=node("ol","","columnLegend");
    legend.type="A";
    labels.forEach(text=>legend.append(node("li",text)));
    matrix.append(legend);
    function change(){
      const mode=by("viewPressure").value;
      let wrong=0,diff=0;
      for(const {a,decisions,description,limit} of items){
        const action=decisions[mode];
        a.className="path-"+action;
        a.textContent=marks[action]||"?";
        a.title=description+" · "+(limit/1e6).toFixed(6)+" bar · "+action;
        a.setAttribute("aria-label",a.title);
        wrong+=Number(action!==decisions.reference);
        diff+=Number(decisions.interval!==decisions.radius);
      }
      const copy={
        coarse:"Using just the 128-step estimate would disagree with the independent solution on "+wrong+" of 96 questions. Column F is particularly deceptive. Both starting estimates point the wrong way.",
        first:"The first action asks whether the evidence is sufficient. The agent can decide immediately in A and B. It can request another calculation everywhere else.",
        radius:"The agent sees an estimate and its error radius. It can withhold the verdict on the last two limits if the refined interval still crosses the operating limit.",
        interval:"Here the agent also sees the interval endpoints. The two displays led to different final actions on "+diff+" of 96 questions.",
        always:"This retrospective script always spends the refinement. It gets all 96 verdicts right here, but 24 of those answers reach beyond the numerical evidence and 24 other calculations were unnecessary.",
        reference:"A separate, tighter calculation resolves every question. It was hidden from Haiku. Among the 24 unresolved questions in G and H, twelve would allow the rate and twelve would reject it."
      };
      write("modeNote",copy[mode]);
    }
    by("viewPressure").onchange=change;
    change();
    const f=by("fig2F");
    f.append(node("h3","Path and citations correct"),rated("Radius alone",counts[3]+counts[1],96),rated("Endpoints supplied",counts[3]+counts[2],96));
    write("result2F","Both displays earned full credit on "+counts[3]+" of 96 questions. Across the 192 sessions Haiku decided immediately "+paths.now+" times, decided after refining "+paths.after+" times and withheld judgment "+paths.withhold+" times.");
  }
  buildMatrix();
})();
