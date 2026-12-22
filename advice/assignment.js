"use strict";
(() => {
  const id = k=>document.getElementById(k);
  const put = (k,x)=>id(k).textContent=String(x);
  const el = (tag,txt,cl)=>{
    const o=document.createElement(tag);
    if(txt!=null)o.textContent=txt;
    if(cl)o.className=cl;
    return o;
  };
  const signed=x=>x>0?"+"+x:x<0?"−"+(-x):"0";
  const count=x=>BigInt(x).toLocaleString("en-US");
  const conditions={
    "2C":["Opus","advice","unaided","with advice","A perfect score in the advised condition left just three gains to evaluate. Three fair flips give eight possible assignments that matter. Two put every gain on one side."],
    "2D":["Haiku","advice","unaided","with advice","Here the adviser had opportunities to help and hurt. Within a pair of systems a gain on one can cancel a loss on the other. Both remain visible in the evidence."],
    "2E":["Haiku","the longer reply allowance","4,096 tokens","12,288 tokens","This comparison changes how much space is available for a reply. A longer allowance can change whether a program reaches the interpreter. It also changes the opportunity to make a mistake."],
    "2G":["Haiku","advice in Python","unaided","with advice","Only the Python investigations enter this test. The higher response ceiling is fixed. A split seen in 2E suggested this question. The test uses fresh systems."]
  };
  const desc={steady:"Sound heat calculation",short:"Short heat test",near:"Nearly long enough",oscillation:"Oscillating temperature",adequate:"Sound pressure calculation",misallocated:"Misplaced withdrawal",large_gap:"Disagreeing pressure estimates",small_gap:"Close pressure estimates"};
  const difference=g=>g.scores[1]+g.scores[3]-g.scores[0]-g.scores[2];
  const trial=g=>g.reversed?-difference(g):difference(g);
  const label=g=>code==="2E"?(g.arms[0].endsWith("advice")?"Advised Python":"Unaided Python"):(g.arms[0]==="python"?"Python":"Specialist");
  let code,study,groups;
  function table(){
    const bins=id("bars"), body=id("distribution");
    bins.replaceChildren();
    body.replaceChildren();
    const peak=Math.max(...study.mass.map(row=>Number(row[1])));
    for(const [x,v] of study.mass){
      const tail=Math.abs(x)>=Math.abs(study.delta);
      const col=el("div",null,tail?"col tail":"col");
      col.dataset.value=x;
      col.title=signed(x)+" in "+count(v)+" assignments";
      const bar=el("div",null,"barValue");
      bar.style.height="100%";
      col.style.height=Math.max(1.5,100*Number(v)/peak)+"%";
      col.append(bar);
      bins.append(col);
      const row=el("tr"), th=el("th",signed(x));
      th.scope="row";
      row.append(th,el("td",count(v)),el("td",tail?"Yes":"No"));
      body.append(row);
    }
    put("left",signed(study.mass[0][0]));
    put("right",signed(study.mass.at(-1)[0]));
    const prob=study.p===0?"0":Number(study.p.toPrecision(5));
    put("probability",count(study.tail)+" of "+count(study.total)+" assignments produce a difference of at least "+Math.abs(study.delta)+" in either direction. The exact two-sided test gives p = "+prob+".");
  }
  function update(){
    const g=groups[Number(id("block").value)], meta=conditions[code];
    const before=difference(g),after=trial(g),total=groups.reduce((n,r)=>n+trial(r),0);
    put("order",desc[g.stratum]+". The "+meta[1]+" condition occupies slot "+g.slots[1]+" on the first system and slot "+g.slots[0]+" on the other.");
    const target=id("choices");
    target.replaceChildren();
    g.labels.forEach((name,i)=>{
      const row=el("div",null,"case");
      row.append(el("strong","System "+name));
      g.arms.forEach((arm,j)=>{
        const pass=g.scores[i*2+j];
        const a=el("a",meta[2+j][0].toUpperCase()+meta[2+j].slice(1));
        a.href=code==="2C"?"../extension/index.html#inspect/"+name+"/"+arm+"/0/visible/last":"index.html#"+code+"."+name;
        a.setAttribute("aria-label","System "+name+", "+meta[2+j]+", slot "+g.slots[i^j]+(pass?", complete":", incomplete"));
        const cell=el("div");
        cell.append(a,el("span","Slot "+g.slots[i^j]+" · "+(pass?"Pass":"Fail"),pass?"yes":"no"));
        row.append(cell);
      });
      target.append(row);
    });
    put("fliptext","For this pair, count completions "+meta[3]+" minus completions "+meta[2]+". The two differences add to "+signed(before)+". See what happens if the assignments trade places.");
    put("flip",g.reversed?"Undo this reversal":"Reverse this pair");
    put("contribution",(g.reversed?"Reversed. ":"As assigned. ")+(before===0?"This pair contributes zero either way.":"This pair contributes "+signed(after)+" to the trial gap. The recorded contribution remains "+signed(before)+"."));
    put("hypothetical",signed(total));
    put("count",groups.filter(r=>r.reversed).length+" / "+groups.length);
    const bars=id("bars");
    for(const b of bars.children)b.classList.toggle("marked",Number(b.dataset.value)===total);
    bars.setAttribute("aria-label","Distribution under no effect. Recorded gap "+signed(study.delta)+". Trial gap "+signed(total)+". "+id("probability").textContent);
  }
  function load(){
    code=id("sample").value;
    study=window.assignmentData[code];
    const info=conditions[code];
    groups=study.groups.map(g=>({...g,reversed:false})).sort((a,b)=>Math.abs(difference(b))-Math.abs(difference(a)));
    const block=id("block");
    block.replaceChildren();
    groups.forEach((g,i)=>block.add(new Option(label(g)+" · "+g.labels.join(" & ")+" · "+signed(difference(g)),String(i))));
    const sum=j=>groups.reduce((n,g)=>n+g.scores[j]+g.scores[j+2],0);
    const rate=j=>sum(j)+" of "+groups.length*2;
    put("intro","The "+code+" test compares "+info[1]+" against the baseline. The unit below is a pair of systems. One random assignment links the two systems, so they travel together in the calculation.");
    put("counts",info[0]+" completed "+rate(0)+" "+(code==="2E"?"at ":"")+info[2]+" and "+rate(1)+" "+(code==="2E"?"at ":"")+info[3]+". Of "+groups.length+" pairs, "+study.nonzero+" contributed a nonzero difference.");
    put("lesson",info[4]);
    put("actual",signed(study.delta));
    table();update();
  }
  id("sample").onchange=load;
  id("block").onchange=update;
  id("flip").onclick=()=>{const g=groups[id("block").selectedIndex];g.reversed=!g.reversed;update();};
  id("next").onclick=()=>{id("block").selectedIndex=(id("block").selectedIndex+1)%groups.length;update();};
  id("opposite").onclick=()=>{for(const g of groups)g.reversed=!g.reversed;update();};
  id("reset").onclick=()=>{for(const g of groups)g.reversed=false;update();};
  function navigate(){
    if(Object.hasOwn(conditions,location.hash.slice(1)))id("sample").value=location.hash.slice(1);
    load();
  }
  window.addEventListener("hashchange", navigate);
  navigate();
})();
