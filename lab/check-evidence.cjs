/* Exercise actual controls from file: and compare to saved tables independently of the page builders.
   This uses the same local Playwright installation as check-browser.cjs. */
"use strict";
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { gunzipSync } = require("node:zlib");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const name = f => resolve(__dirname,"..",f);
const url = f => pathToFileURL(name(f)).href;
const json = f => JSON.parse(readFileSync(name(f),"utf8"));
const read = f => {
  const [header,...rows]=readFileSync(name(f),"utf8").trim().split(/\r?\n/);
  const keys=header.split(",");
  return rows.map(row=>{
    assert(!row.includes('"'),"session tables use simple unquoted columns");
    const values=row.split(",");
    assert.equal(keys.length,values.length);
    return Object.fromEntries(keys.map((k,i)=>[k,values[i]]));
  });
};
async function fits(p, label) {
  const errors = await p.evaluate(() => {
    const problems = [];
    if (document.documentElement.scrollWidth > window.innerWidth+1) problems.push("body overflow");
    const many = "button,select,h1,h2,h3,main p,dd,dt,.limits b,.caseNumbers strong,.line a,.caseNumbers,.meter";
    for (const el of document.querySelectorAll(many)) {
      if (el.clientWidth && el.scrollWidth > el.clientWidth+3)
        problems.push([el.outerHTML.slice(0,80), el.clientWidth, el.scrollWidth]);
    }
    for (const s of document.querySelectorAll('svg[role=img]')) {
      if (!s.clientWidth) continue;
      const b = s.getBoundingClientRect();
      for (const t of s.querySelectorAll("text")) {
        // A removed component has no displayed text rectangle.
        if (!t.getClientRects().length) continue;
        const a=t.getBoundingClientRect();
        if(a.left<b.left-3 || a.right>b.right+3 || a.top<b.top-3 || a.bottom>b.bottom+3) problems.push("svg "+t.textContent);
      }
    }
    if ([...document.images].some(i => !i.naturalWidth)) problems.push("missing image");
    return problems;
  });
  assert.deepEqual(errors, [],label+" at "+p.viewportSize().width+"px "+JSON.stringify(errors));
}
async function rc(p) {
  await p.goto(url("examples/circuit.html"));
  await fits(p,"circuit with both capacitors");
  const records=await p.evaluate(()=>{
    const saved=[];
    for(const b of document.querySelectorAll("[data-limit]")) {
      b.click();
      for(const v of document.querySelectorAll("[data-rc]")) {
        v.click();
        saved.push({limit:Number(b.dataset.limit), action:v.dataset.rc,
          extra:!!document.getElementById("duplicate").getClientRects().length,
          cells:[...document.querySelectorAll("#scores [data-v]")].map(
            row=>[Number(row.dataset.v),row.querySelector("span").textContent])});
      }
    }
    return saved;
  });
  assert.equal(records.length,6);
  for (const {limit,action,extra,cells} of records) {
    const n=action==="refine"?256:128;
    const copies=action==="rebuild"?1:2;
    const rc=(count,c)=>5*(1-(1-1/(c*count))**count);
    assert.equal(extra,copies===2);
    const values=[rc(128,2),rc(n,copies),5*(1-Math.exp(-1))];
    assert.equal(cells.length,3);
    cells.forEach(([v,reported],j)=>{
      assert(Math.abs(v-values[j])<1e-12);
      assert.equal(reported,values[j]<=limit?"Within limit":"Over limit");
    });
  }
  await fits(p,"circuit");
}
async function history(p) {
  await p.goto(url("report/independent/What-the-checks-caught.html"));
  const collected=await p.evaluate(()=>{
    const all=s=>Array.from(document.querySelectorAll(s));
    const text=s=>document.querySelector(s).textContent;
    const states=(id,fn)=>all("#"+id+" button").map(el=>{ el.click(); return fn(el); });
    document.getElementById("reveal").click();
    const take=out=>all(out+" tr").map(r=>Array.from(r.querySelectorAll("td")).map(v=>v.innerText.trim()));
    return {
      open:!document.getElementById("outcome").hidden,
      stages:states("ladder",()=>text("#layerStatus strong")),
      wells:states("wellgrid",el=>{
        const initial=take("#caserows"), full=text("#replayed"), toggle=document.getElementById("trend");
        toggle.click();
        const reduced=text("#replayed");
        toggle.click();
        return [el.dataset.value,text("#recordTitle"),initial,take("#caserows"),text("#asGiven"),full,reduced,text("#replayed")];
      }),
      steps:states("tols",()=>[text("#pythonpass"),text("#toolspass")]),
      models:states("rules",()=>take("#modelscores")),
      limits:states("rates",()=>take("#ratescores"))
    };
  });
  const raw=json("report/independent/recount.json");
  assert(collected.open);
  assert.deepEqual(collected.stages,[70,70,69,66,61,60,59].map(x=>x+" / 72"));
  assert.equal(collected.wells.length,24);
  const advice=read("report/independent/advice-trace.csv");
  function list(value){
    if(!value)return "No suggestion";
    return value.split(" / ").map(s=>({refine:"Shorten steps",rebuild:"Rebuild schedule"})[s]).join(" → ");
  }
  for (const [key,title,display,restored,prior,full,reduced,again] of collected.wells) {
    const row=advice.find(z=>z.well===key);
    assert.equal(full,again);assert.deepEqual(display,restored);
    assert.equal(full,list(row.revised_advice));
    assert.equal(reduced,list(row.intermediate_list_inside_revised_rule));
    assert.equal(prior,list(row.original_advice));
    assert.equal(full!==reduced,key.startsWith("A"));
    assert(title.startsWith("Problem "+key+" "));
    const group=raw.flow.matrix.find(g=>g.label===key);
    assert(group && display.length===3);
    for(let i=0;i<3;i++){
      const r=group.runs[i];
      if(r.reported!==null) assert(display[i].join(" ").includes(r.reported.toFixed(3)));
    }
  }
  assert.deepEqual(collected.steps,raw.matched.sweep.map(([,a,b])=>[a+" / 32",b+" / 32"]));
  assert.deepEqual(collected.models,["value","original","cited","strict"].map(
    rule=>["opus","sonnet","haiku"].map(m=>["plain","self_reporting"].map(d=>raw.heat[m][d][rule]+" / 80"))));
  assert.equal(collected.limits.length,5);
  for(const [i,v] of raw.well.entries()) {
    const actual=collected.limits[i];
    assert.deepEqual(actual,["primary","check","finer","reference"].map(
      k=>[v[k].toFixed(6),v[k]<=v.limit?"Within":"Over"]));
  }
  await fits(p,"historical evidence");
}
async function assignments(p,thorough) {
  await p.goto(url("advice/assignment.html"));
  for(const [code,dir,n] of [["2C","extension/data/2c-",40],["2D","advice/data/",120],["2E","advice/data/allowance/",40],["2G","advice/data/confirmation/",60]]){
    await p.selectOption("#sample",code);
    const rows=read(dir+"main-sessions.csv").filter(r=>r.repeat==="0"&&(code!=="2G"||r.arm.startsWith("python")));
    assert.equal(rows.length,4*n);
    const plus=r=>code==="2E"?r.arm.includes("_long"):r.arm.endsWith("advice");
    const gap=rows.reduce((sum,r)=>sum+(plus(r)?1:-1)*Number(r.complete),0);
    const result=await p.evaluate(({code,n,gap,thorough})=>{
      const get=k=>document.getElementById(k), val=k=>Number(get(k).textContent.replace("−","-"));
      const failures=[];
      const check=(a,t)=>{if(!a)failures.push(t);};
      const block=get("block");
      check(block.options.length===n,"groups");
      check(val("actual")===gap&&val("hypothetical")===gap,"gap");
      check(get("bars").querySelectorAll(".marked").length===1,"trial marker");
      const count=thorough?n:1;
      for(let i=0;i<count;i++){
        check(block.selectedIndex===i,"choice");
        const vector=Array.from(document.querySelectorAll("#choices .yes,#choices .no")).map(c=>Number(c.classList.contains("yes")));
        const delta=vector[1]+vector[3]-vector[0]-vector[2];
        get("flip").click();
        check(val("hypothetical")===gap-2*delta,"reverse");
        check(get("bars").querySelector(".marked")?.dataset.value===String(gap-2*delta),"pointer");
        get("flip").click();
        check(val("hypothetical")===gap,"undo");
        get("next").click();
      }
      get("opposite").click();
      check(val("hypothetical")===-gap,"all reversed");
      get("reset").click();
      check(get("count").textContent==="0 / "+n,"restored");
      let total=0n,tail=0n;
      for(const row of get("distribution").rows){
        const [v,freq,flag]=[...row.cells].map(c=>c.textContent);
        const w=BigInt(freq.replaceAll(",",""));
        total+=w;
        if(Math.abs(Number(v.replace("−","-")))>=Math.abs(gap)){tail+=w;check(flag==="Yes","tail");}
        else check(flag==="No","central");
      }
      const d=window.assignmentData[code];
      check(d.total===String(total)&&d.tail===String(tail),"mass");
      if(code==="2C")check(total===8n&&tail===2n&&d.p===.25,"Opus exact test");
      return failures;
    },{code,n,gap,thorough});
    assert.deepEqual(result,[]);
    await fits(p,"randomization "+code);
  }
}

async function results(p, thorough) {
  await p.goto(url("advice/index.html"));
  for(const [k,folder,n] of [["2D","",120],["2E","allowance/",40],["2G","confirmation/",120]]) {
    const table=read("advice/data/"+folder+"main-sessions.csv").filter(r=>r.repeat==="0");
    assert.equal(table.length,4*n);
    const measures=await p.evaluate(({k,table,thorough})=>{
      const id=x=>document.getElementById(x), errors=[];
      const choose=(s,v)=>{ id(s).value=v; id(s).dispatchEvent(new Event("change",{bubbles:true})); };
      choose("subset","all"); choose("study",k);
      const ordered=[...new Set(table.map(r=>r.system))];
      for (const key of ["correct","supported","complete","answered"]) {
        choose("metric",key);
        const pairs=id("pairRows").querySelectorAll("button");
        if(pairs.length!==8)errors.push("pair count");
        for(const b of pairs){
          const arms=k!=="2E"?["python","python_advice","tools","tools_advice"]:["python","python_long","python_advice","python_long_advice"];
          const pair=Number(b.dataset.pair), bin=Number(b.dataset.which);
          const lookup=Object.fromEntries(table.map(r=>[r.system+"."+r.arm,Number(r[key])]));
          const members=ordered.filter(sys=>lookup[sys+"."+arms[2*pair]]+2*lookup[sys+"."+arms[2*pair+1]]===bin);
          if(Number(b.querySelector("strong").textContent)!==members.length || b.disabled!==!members.length)
            errors.push([k,key,"pair count",pair,bin]);
          if(members.length) {
            const visited=new Set();
            for(let step=0;step<(thorough?members.length:1);step++){
              b.click();
              visited.add(ordered[Number(id("pick").value)]);
              if(!b.classList.contains("current"))errors.push("current pair");
            }
            if([...visited].some(v=>!members.includes(v))||(thorough&&visited.size!==members.length)) errors.push("pair navigation");
          }
        }
        const nodes=Array.from(id("tiles").children);
        if(nodes.length!==ordered.length) errors.push("system count");
        for(const [idx,b] of nodes.entries()){
          if(!thorough && idx!==0 && idx!==ordered.length-1)continue;
          b.click();
          const cards=[...id("cards").children];
          const code=ordered[idx];
          if(cards.length!==4 || !id("summary").textContent.includes(code)) errors.push("case ID "+code);
          for(const [j,card] of cards.entries()){
            const row=table.find(r=>r.system===code && r.arm===card.dataset.arm);
            const info=[...card.querySelectorAll("dd")].map(v=>v.textContent);
            const yes=row[key]==="1";
            if (card.classList.contains("pass")!==yes || b.children[j].classList.contains("pass")!==yes ||
              info[2]!== (row.last_visible_primary===""?"—":Number(row.last_visible_primary).toFixed(6)) ||
              info[3]!== (row.submitted||"—") ||
              info[4]!== (row.within_limit==="True"?"Within limit":row.within_limit==="False"?"Above limit":"No answer"))
              errors.push(row.session+" "+key);
          }
        }
      }
      for(const f of ["heat","flow","wrong","adequate","right_but_inadequate","all"]){
        choose("subset",f);
        const wanted=table.filter(r=>{
          const right=(Number(r.initial_visible_primary)<=Number(r.limit))===(r.expected==="True");
          const state=r.initial_ok==="1"?"adequate":right?"right_but_inadequate":"wrong";
          return [r.domain,state,"all"].includes(f);
        });
        const bins=Array.from(id("pairRows").querySelectorAll("button strong"));
        if(bins.reduce((t,v)=>t+Number(v.textContent),0)*2!==wanted.length)errors.push("filtered pair count "+f);
        if(id("tiles").children.length*4!==wanted.length ||
          !id("folds").textContent.startsWith(wanted.filter(r=>r.answered==="1").length+" / "+wanted.length+" "))
          errors.push("filter "+f);
      }
      id("prior").click(); id("later").click();
      return errors;
    },{k,table,thorough});
    assert.deepEqual(measures,[]);
    assert.equal(await p.locator("#matrix .line a").count(),96);
    if(thorough) {
      for(const idx of [1,k==="2D"?18:2,n]){
        const code=k+"."+String(idx).padStart(3,"0");
        await p.evaluate(ref=>{location.hash=ref;},code);
        await p.waitForFunction(ref=>document.getElementById("caseTitle").textContent.startsWith(ref+" · "),code);
        assert.equal(await p.locator("#bookmark").getAttribute("href"),"#"+code);
        assert.equal(await p.locator("#metric").inputValue(),"complete");
        assert.equal(await p.locator("#subset").inputValue(),"all");
        assert((await p.locator("#summary").innerText()).includes(table[(idx-1)*4].system));
      }
    }
    await fits(p,k);
  }
}
async function precision(p,thorough) {
  const plan=json("prereg/haiku-decision-78.json").schedule.main.systems;
  const logs=JSON.parse(gunzipSync(readFileSync(name("advice/data/decision/main.json.gz")))).records;
  const proof=read("advice/reference.csv").filter(r=>r.sample==="2F main");
  assert.equal(proof.length,96);
  for(const s of plan){
    const entries=proof.filter(r=>r.system===s.key);
    assert.equal(entries.length,8);
    s.enclosure=[entries[0].lower_bar,entries[0].upper_bar];
    for(const r of entries){
      assert.deepEqual(s.enclosure,[r.lower_bar,r.upper_bar]);
      assert.equal(Math.round(Number(r.limit_bar)*1e6),s.limits[r.setting]);
      assert.equal(r.reference,Number(r.lower_bar)>Number(r.limit_bar)?"reject":"allow");
    }
  }
  await p.goto(url("advice/index.html")+"#resolution");
  const matrixErrors=await p.evaluate(({plan,logs})=>{
    const selector=document.getElementById("viewPressure");
    const errors=[];
    for(const mode of ["coarse","first","radius","interval","always","reference"]){
      selector.value=mode;
      selector.dispatchEvent(new Event("change"));
      for(const entry of document.querySelectorAll("#matrix .line a")){
        const [sys,category]=entry.hash.slice(2).split("-");
        const item=plan[Number(sys)-1];
        const record=logs.find(t=>t.system===item.key&&t.category===category&&t.arm===(mode==="interval"?"interval":"radius"));
        const limit=item.limits[category];
        const choice=mode==="coarse"?item.estimates[1][1]<=limit?"allow":"reject":
          mode==="always"?item.estimates[2][1]<=limit?"allow":"reject":
          mode==="reference"?Number(item.enclosure[1])*1e6<=limit?"allow":"reject":
          record.calls.at(mode==="first"?0:-1).answer.action;
        if(entry.className!=="path-"+choice||entry.textContent!=={allow:"A",reject:"R",refine:"F",withhold:"W"}[choice])
          errors.push(entry.hash+mode);
      }
    }
    return errors;
  },{plan,logs});
  assert.deepEqual(matrixErrors,[]);

  const targets=await p.locator("#matrix .line a").evaluateAll(links=>links.map(x=>x.hash).sort());
  const paths=plan.flatMap((s,i)=>Object.keys(s.limits).map(k=>"#s"+(i+1)+"-"+k));
  assert.deepEqual(targets,paths.sort());
  await p.goto(url("advice/precision.html")+"#s12-split");
  assert.equal(await p.inputValue("#selectSystem"),"11");
  assert.equal(await p.inputValue("#selectLimit"),"split");
  const tested=await p.evaluate(({plan,logs,thorough})=>{
    const id=x=>document.getElementById(x), bad=[];
    const choose=(s,v)=>{ id(s).value=String(v); id(s).dispatchEvent(new Event("change",{bubbles:true})); };
    const action=a=>document.querySelector('[data-move="'+a+'"]').click();
    const title=a=>a==="missing"?"No report":a[0].toUpperCase()+a.slice(1);
    const label=(v,d,limit)=>v+d<=limit?"allow":v-d>limit?"reject":null;
    let count=0;
    for(const [i,s] of plan.entries()) {
      if(!thorough && i!==0)continue;
      choose("selectSystem",i);
      for (const [k,limit] of Object.entries(s.limits)) {
        choose("selectLimit",k);
        const [,v,r]=s.estimates[1], [,w,b]=s.estimates[2];
        const start=label(v,r,limit);
        const end=start||label(w,b,limit)||"withhold";
        for (const mode of ["radius","interval"]) {
          id(mode).click();
          if(id("band").hidden!==(mode==="radius"))bad.push("mode");
          for(const refine of [false,true])for(const last of ["allow","reject","withhold"]){
            id("reset").click();
            if(!id("outcome").hidden)bad.push("stale feedback");
            if(refine)action("refine");
            if(!id("center").textContent.startsWith(((refine?w:v)/1e6).toFixed(6)) ||
               !id("threshold").textContent.startsWith((limit/1e6).toFixed(6))) bad.push("reading");
            action(last);
            const ok=(start===null)===refine && last===end;
            if(!s.enclosure.every(x=>id("tighter").textContent.includes(x))||
               (Number(s.enclosure[0])*1e6<=limit)!==(Number(s.enclosure[1])*1e6<=limit)||
               (Number(s.enclosure[0])*1e6<=limit)!==(window.pressureData[i].ref*1e6<=limit))bad.push("tighter bound "+s.key);
            if(id("outcome").hidden || id("feedback").classList.contains("warn")===ok)bad.push([s.key,k,mode,last,refine]);
            for(const arm of ["radius","interval"]) {
              const log=logs.find(r=>r.system===s.key && r.category===k && r.arm===arm);
              const el=document.querySelector('#humanCompare [data-arm="'+arm+'"]');
              const expected=log.calls.map(v=>title(v.answer.action||"missing")).join(" → ");
              if(!el.querySelector("strong").textContent.endsWith(expected) ||
                 el.querySelector("p").textContent.startsWith("Complete")!==log.grade.complete)bad.push(log.session);
            }
            count++;
          }
        }
      }
    }
    return [count,bad];
  },{plan,logs,thorough});
  assert.deepEqual(tested,[thorough?1152:96,[]]);
  await fits(p,"decision path");
}

async function agreement(p) {
  const primary=read("advice/data/confirmation/main-sessions.csv").filter(r=>r.repeat==="0");
  const keys=[...new Set(primary.map(r=>r.system))];
  const all=read("advice/agreement.csv");
  assert.equal(all.length,120);
  const picked=keys.map((system,i)=>{
     const row=all[i],group=primary.filter(r=>r.system===system);
     assert.equal(group.length,4);
     assert.equal(row.system,system);
     const verdicts=group.every(r=>r.expected===r.within_limit && r.initial_ok==="0" &&
       (Number(r.initial_visible_primary)<=Number(r.limit))===(r.expected==="True"));
     assert.equal(row.selected,verdicts?"1":"0");
     const num=String(i+1).padStart(3,"0");
     assert.equal(row.case,"2G."+num);
     return {group,num,verdicts};
  }).filter(v=>v.verdicts);
  assert.equal(picked.length,65);
  await p.goto(url("advice/agreement.html"));
  await fits(p,"answer-only");
  const check=await p.evaluate((entries)=>{
    const errors=[];
    const get=k=>document.getElementById(k);
    const tiles=[...get("matrix").children];
    const log=(ok,why)=>{if(!ok)errors.push(why);};
    log(tiles.length===65 && get("passed").textContent==="260 / 260","opening");
    for (const mode of ["work","answer"]) {
      get(mode).click();
      const work=mode==="work";
      log(get("passed").textContent===(work?"194 / 260":"260 / 260"),mode);
      for(const [i,x] of entries.entries()){
        const node=tiles[i];
        node.click();
        log(node.dataset.number===x.num&&node.getAttribute("aria-pressed")==="true",x.num);
        log(get("full").getAttribute("href")==="index.html#2G."+x.num,x.num+" link");
        log(get("pick").selectedIndex===i,x.num+" selection");
        const icons=node.querySelectorAll("i"), tracks=get("tracks").children;
        log(icons.length===4&&tracks.length===4,"four arms");
        const names=["python","python_advice","tools","tools_advice"];
        for(const [j,k] of names.entries()) {
          const r=x.group.find(r=>r.arm===k);
          const expected=work?(r.recovered==="1"?"fixed":r.first==="submit"?"kept":"changed"):"right";
          log(icons[j].className===expected&&tracks[j].dataset.grade===expected&&tracks[j].dataset.arm===k,x.num+" "+k);
          const number=r.domain==="flow"?Number(r.submitted).toFixed(3):Number(r.submitted).toPrecision(5);
          log(tracks[j].textContent.includes(number),x.num+" "+k+" value");
        }
      }
    }
    get("next").click();
    log(get("pick").selectedIndex===0,"next wrap");
    get("prev").click();
    log(get("pick").selectedIndex===64,"prev wrap");
    get("pick").selectedIndex=2;
    get("pick").dispatchEvent(new Event("change"));
    log(tiles[2].getAttribute("aria-pressed")==="true","selection");
    get("work").click();
    document.querySelector('[data-focus="078"]').click();
    log(get("full").getAttribute("href")==="index.html#2G.078","worked example");
    return errors;
  },picked);
  assert.deepEqual(check,[]);
  await fits(p,"all 65 matched systems");
  await p.locator('#matrix button[aria-pressed="true"]').press("Home");
  assert.equal(await p.locator("#pick").inputValue(),"0");
  await p.keyboard.press("ArrowRight");
  assert.equal(await p.locator("#pick").inputValue(),"1");
}

async function heatingWindow(p) {
  const csv=read("advice/heating-window.csv");
  assert.equal(csv.length,106);
  const primary=read("advice/data/confirmation/main-sessions.csv");
  const source=primary.find(r=>r.system==="375ad457f401aa868a7c" && r.arm==="python_advice" && r.repeat==="0");
  const pairs=JSON.parse(gunzipSync(readFileSync(name("advice/data/confirmation/main-curves.json.gz")))).pairs;
  await p.goto(url("advice/window.html"));
  await fits(p,"heating window");
  for (const input of ["visible","hidden"]) {
    await p.locator("#"+input).click();
    const grid=pairs[source["last_"+input+"_digest"]].grids[1][1];
    const issues=await p.evaluate(({input,table,grid})=>{
      const errors=[],get=k=>document.getElementById(k);
      const check=(ok,msg)=>{if(!ok)errors.push(input+" "+msg);};
      check(get(input).getAttribute("aria-pressed")==="true","input");
      check(window.heatingWindows[input].recorded.every((v,i)=>Math.abs(v-grid[i])<1.e-9),"measured temperatures");
      for(const r of table){
        const end=Number(r.end_s);
        get("end").value=String(Math.round(40*end));
        get("end").dispatchEvent(new Event("input"));
        check(get("seconds").textContent===end.toFixed(3)+" s","duration "+end);
        check(get("source").textContent===(end===1?"Recorded program output":"Reference calculation"),"source "+end);
        check(Math.abs((Number(get("peak").getAttribute("cx"))-69)/246-end)<1.e-10,"horizontal coordinate");
        check(Math.abs((316-Number(get("peak").getAttribute("cy")))/260-Number(r.final_rise))<1.e-10,"vertical coordinate");
        for(const [k,v] of [["first","first_s"],["second","second_s"],["true","truth_s"]]){
           check(get(k).textContent===(Number(r[v])*1000).toFixed(2)+" ms",end+" "+k);
        }
        const pass=Number(r.agreement)<=.005&&Number(r.error)<=.01&&Number(r.window_bias)<=.01;
        check(document.querySelector(".data").dataset.status===(pass?"within":"short"),end+" judgement");
        for(const node of document.querySelectorAll("#curve text")) {
          const b=node.getBBox();
          check(b.x>=-1&&b.x+b.width<591&&b.y>=-1&&b.y+b.height<=385,"SVG label "+node.textContent);
        }
      }
      return [...new Set(errors)];
    },{input,table:csv.filter(r=>r.input===input),grid});
    assert.deepEqual(issues,[]);
    await p.locator("#recorded").click();
    assert.equal(await p.locator("#end").inputValue(),"40");
    await fits(p,"recorded heat "+input);
    await p.locator("#extended").click();
    assert.equal(await p.locator("#end").inputValue(),"80");
    await fits(p,"illustrative heat "+input);
  }
}

(async()=>{
  const browser=await chromium.launch({channel:process.env.LAB_BROWSER||"chrome",headless:true,args:["--disable-background-networking","--disable-sync"]});
  try {
    const context=await browser.newContext({offline:true,reducedMotion:"reduce"});
    const p=await context.newPage(), issues=[];
    p.on("pageerror",e=>issues.push(e.message));
    p.on("request",r=>{if(!r.url().startsWith("file:")) issues.push(r.url());});
    p.on("requestfailed",r=>issues.push(r.url()));
    for (const width of [320,390,768,1024,1320]) {
      await p.setViewportSize({width,height:930});
      await rc(p);
      await history(p);
      await results(p,width===1320);
      await assignments(p,width===1320);
      await agreement(p);
      await heatingWindow(p);
      await precision(p,width===1320);
      assert.deepEqual(issues,[]);
      console.log(width+" px · circuit, evidence, study reader and decision task verified");
    }
    console.log("Offline. Both circuit limits, all historical selections, 260 assignment reversals, 65 matched systems under both scoring rules, 106 thermal windows, 1120 primary sessions under four grading views, 96 pairs of model paths and 1,152 possible decision paths.");
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
