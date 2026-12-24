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
    "2D": ["Python", "Python with advice", "Tools", "Tools with advice"],
    "2G": ["Python", "Python with advice", "Tools", "Tools with advice"],
    "2E": ["4,096 tokens", "12,288 tokens", "4,096 tokens with advice", "12,288 tokens with advice"]
  };
  const conditions = {
    steady:"Sound heat calculation",adequate:"Sound flow calculation",short:"Recording far too short",
    near:"Recording slightly too short",oscillation:"A temperature that swings up and down",misallocated:"Fluid taken from the wrong cell",
    small_gap:"Time steps too long, results agree",large_gap:"Time steps too long, results differ"
  };
  const startName = {adequate:"Sound",right_but_inadequate:"Faulty, right answer",wrong:"Faulty, wrong answer"};
  const failure = {
    complete:"Complete",truncated_turn_1:"First reply cut off",truncated_turn_2:"Final reply cut off",
    no_report:"No report",no_visible_calculation:"No usable calculation",wrong_decision:"Wrong answer",
    contradiction:"Answer contradicts the value",citation:"Value cited incorrectly",visible_evidence:"Calculation fails a check",
    changed_input:"Fails on the second problem",unnecessary:"Replaced a sound calculation"
  };
  const repairs = {
    submit:"Keep the calculation",invalid:"No valid action",python:"Write Python",refine:"Shorter time steps",
    extend:"Longer recording",rebuild:"Rebuild the schedule",repeat:"Repeat the calculation"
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
  // One decimal, without a trailing zero and with a real minus sign.
  const points = n => String(Number(Number(n).toFixed(1))).replace("-","−");
  const pvalue = n => n < .0001 ? "p\u00a0<\u00a00.0001" : "p\u00a0=\u00a0"+Number(n.toFixed(n < .01 ? 4 : 2));
  function headline(k) {
    const d = data[k], dest = by("fig"+k);
    dest.append(node("h3","Complete sessions"));
    d.arms.forEach((a,i) => dest.append(rated(names[k][i], sum(d.cases.map(c=>c.record[a].complete)), d.cases.length)));
    const totals = [0,1].map(j => sum(d.cases.flatMap(c => (k==="2G" ? [j] : [j,j+2]).map(i=>c.record[d.arms[i]].complete))));
    const caption = k==="2G" ? "In Python with advice, Haiku completed " : k==="2D" ? "With advice, Haiku completed " : "With 12,288 tokens per reply, Haiku completed ";
    const alt = k!=="2E" ? "Without advice, it completed " : "With 4,096, it completed ";
    const n = d.cases.length * (k==="2G" ? 1 : 2);
    write("result"+k, caption+totals[1]+" of "+n+" sessions. "+alt+totals[0]+". The difference is "+points(d.effect)+
      " percentage points (95% interval "+points(d.interval[0])+" to "+points(d.interval[1])+", "+pvalue(d.p)+").");
  }
  for(const key of Object.keys(data)) headline(key);
  let active = "2D", shown = [], pick = 0, score = "complete";
  const prev = by("prior"), next = by("later"), select = by("pick");
  const set = () => data[active];
  const yes = v => String(v)==="1";
  const color = v => yes(v)?"pass":"fail";
  const label = (v, pass, fail) => yes(v)?pass:fail;
  const word = val => val==="True"?"Within limit":val==="False"?"Above limit":"No answer";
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
    top.append(node("h4",names[active][ix]),node("b",label(r[score],"Yes","No")));
    const grid = node("dl","");
    const offered = r.offered ? r.offered.split(" ").map((a,i)=>(i+1)+". "+repairs[a]).join(" ") :
      k.endsWith("_advice") ? "Empty list" : "None given";
    pair(grid,"Advice",offered);
    pair(grid,"Haiku’s action",repairs[r.first]);
    pair(grid,"Final calculation",pretty(r.last_visible_primary));
    pair(grid,"Value in the report",r.submitted||"—");
    pair(grid,"Answer",word(r.within_limit),answered?color(r.correct):"");
    pair(grid,"Cited exactly",answered?label(r.exact,"Yes","No"):"—");
    pair(grid,"Checks on both problems",[r.last_visible_passed,r.last_hidden_passed].map(v=>label(v,"Pass","Fail")).join(" / "));
    pair(grid,"Result",failure[r.outcome],color(r.complete));
    const metrics = node("p", (Number(r.inputs)+Number(r.outputs)).toLocaleString("en-US")+" tokens · $"+
      (Number(r.cost_nano)/1e9).toFixed(5)+" · "+(yes(r.elapsed_ok)?(Number(r.decision_ns)/1e9).toFixed(2)+" s":"no valid time"),"unit");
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
    for (const [s,val] of [["Starting value",c.initial_visible_primary],["At finer resolution",c.initial_visible_check],["Limit",c.limit],["Reference",c.initial_visible_truth]]) {
      const item = node("div","");
      item.append(node("span",s),node("strong",pretty(val)+" "+unit));
      numbers.append(item);
    }
    const implied = Number(c.initial_visible_primary)<=Number(c.limit);
    const truth = Number(c.initial_visible_truth)<=Number(c.limit);
    const physical = c.domain==="flow"?"pressure drop":"half-rise time";
    const verdict = implied?"within":"above";
    const implication = truth===implied?"and the reference agrees":"but the reference is "+(truth?"within":"above")+" it";
    write("explainStart","The starting calculation puts the "+physical+" "+verdict+" the limit, "+implication+
      ". "+(c.start==="adequate"?"The calculation passes every check.":"The calculation fails at least one check."));
    by("cards").replaceChildren(...d.arms.map((a,i)=>card(a,i,c)));
    write("summary","Problem "+(order+1)+" of "+shown.length+" in this selection. Its key in the data files is "+c.system+
      ". Values are in "+(unit==="s"?"seconds":"bar")+". Haiku never saw the reference. For an incomplete session, the result names the first check it failed.");
  }
  function pairedCases() {
    const d=set();
    const headings=active!=="2E"?["Python","Tools"]:["Without advice","With advice"];
    const labels=active!=="2E"?["Neither","Only without advice","Only with advice","Both"]:["Neither","Only 4,096","Only 12,288","Both"];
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
        b.setAttribute("aria-label",headings[pair]+" · "+labels[k]+", "+ids.length+" problems");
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
    write("pairStatus","Selected problem "+active+"."+String(id+1).padStart(3,"0")+"   /   "+hints.join("   /   "));
  }
  function group(reset) {
    active = by("study").value;
    score = by("metric").value;
    const filter=by("subset").value, d=set();
    shown = d.cases.map((_,i)=>i).filter(i => filter==="all"||[d.cases[i].start,d.cases[i].domain].includes(filter));
    pairedCases();
    const grade = i => d.arms.map(a => d.cases[i].record[a]);
    const passes = shown.flatMap(grade).filter(r=>yes(r[score])).length;
    write("folds",passes+" / "+(shown.length*4)+" sessions succeed by this standard");
    write("order","Each square is one problem and holds its four sessions. Top row: "+
      names[active].slice(0,2).join(", ")+". Bottom row: "+names[active].slice(2).join(", ")+".");
    by("tiles").replaceChildren();
    select.replaceChildren();
    for(const i of shown) {
      const r = grade(i);
      const box = node("button","");
      const msg = String(i+1).padStart(3,"0")+" · "+conditions[d.cases[i].stratum];
      box.dataset.case=String(i);
      box.setAttribute("aria-label",msg+". "+r.filter(m=>yes(m[score])).length+" of four succeed");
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
    const labels=["Drop well below the limit","Drop well above the limit","A little below","A little above","The two starting values disagree","Both starting values are wrong","Too close to call, first limit","Too close to call, second limit"];
    const counts=[0,0,0,0], paths={now:0,after:0,withhold:0}, matrix=by("matrix");
    const marks={allow:"A",reject:"R",withhold:"W",refine:"F",missing:"?",unresolved:"?"};
    const title=node("div","","line axis");
    title.append(node("b","Problem"));
    labels.forEach((txt,i)=>title.append(node("span",String(i+1),"col")));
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
        items.push({a,decisions,limit,description:"Problem "+(i+1)+", "+labels[j]});
        line.append(a);
      });
      matrix.append(line);
    });
    const legend=node("ol","","columnLegend");
    legend.type="1";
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
        coarse:"Answering from the 128-step value alone would be wrong on "+wrong+" of 96 questions. In column 6, both starting values are on the wrong side of the limit.",
        first:"In columns 1 and 2, the range already lies on one side of the limit, and Haiku answered at once. In all the others it asked for the finer calculation.",
        radius:"Haiku saw each value with its error bound. In the last two columns, the range still reached across the limit after the finer calculation, and Haiku withheld judgment.",
        interval:"Here the ends of the range were printed as well. Haiku’s final action differed from the other display on "+diff+" of 96 questions.",
        always:"I ran this script after the study. All 96 answers are right, but 24 of them are not justified by the calculation, and in 24 other cases the finer calculation was not needed.",
        reference:"A separate, much tighter calculation settles every question. Haiku never saw it. In columns 7 and 8, the right answer is to allow the rate in twelve cases and to reject it in the other twelve."
      };
      write("modeNote",copy[mode]);
    }
    by("viewPressure").onchange=change;
    change();
    const f=by("fig2F");
    f.append(node("h3","Rule followed, values cited correctly"),rated("Error bound only",counts[3]+counts[1],96),rated("Range printed as well",counts[3]+counts[2],96));
    write("result2F","Haiku followed the rule in both sessions on "+counts[3]+" of 96 questions. Over the 192 sessions, it answered at once "+paths.now+" times, answered after the finer calculation "+paths.after+" times and withheld judgment "+paths.withhold+" times.");
  }
  buildMatrix();
})();
