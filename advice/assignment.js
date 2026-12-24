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
    "2C":["Opus","advice","without advice","with advice","With advice, every session was complete, so the whole comparison rests on three gains. Three coin flips can fall in eight ways, and in two of them all three fall on the same side. That is why p is 2/8, or 0.25."],
    "2D":["Haiku","advice","without advice","with advice","Here advice came with gains and with losses. Within a pair, a gain on one problem can cancel a loss on the other. The recorded sessions show both."],
    "2E":["Haiku","a longer limit on replies","with 4,096 tokens","with 12,288 tokens","The only change here is how long a reply may be. A longer limit lets more programs arrive complete. It also leaves more room for mistakes."],
    "2G":["Haiku","advice in Python","without advice","with advice","Only the Python sessions enter this test, and all of them had the longer reply limit. The results of study 2E suggested the question, so I tested it on new problems."]
  };
  const desc={steady:"Sound heat calculation",short:"Recording far too short",near:"Recording slightly too short",oscillation:"A temperature that swings up and down",adequate:"Sound flow calculation",misallocated:"Fluid taken from the wrong cell",large_gap:"Time steps too long, results differ",small_gap:"Time steps too long, results agree"};
  const difference=g=>g.scores[1]+g.scores[3]-g.scores[0]-g.scores[2];
  const trial=g=>g.reversed?-difference(g):difference(g);
  const label=g=>code==="2E"?(g.arms[0].endsWith("advice")?"With advice":"No advice"):(g.arms[0]==="python"?"Python":"Tools");
  // Two decimals, or four when the value is below 0.01, as in the paper.
  const rounded=p=>String(Number(p.toFixed(p<.01?4:2)));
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
      col.title=signed(x)+" in "+count(v)+" of the possible swaps";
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
    put("probability","Of the "+count(study.total)+" possible ways to swap the labels, "+count(study.tail)+" give a difference of at least "+Math.abs(study.delta)+" in one direction or the other. That is p\u00a0=\u00a0"+rounded(study.p)+".");
  }
  function update(){
    const g=groups[Number(id("block").value)], meta=conditions[code];
    const before=difference(g),after=trial(g),total=groups.reduce((n,r)=>n+trial(r),0);
    put("order",desc[g.stratum]+". The session "+meta[3]+" ran in slot "+g.slots[1]+" on the first problem and in slot "+g.slots[0]+" on the second.");
    const target=id("choices");
    target.replaceChildren();
    g.labels.forEach((name,i)=>{
      const row=el("div",null,"case");
      row.append(el("strong","Problem "+name));
      g.arms.forEach((arm,j)=>{
        const pass=g.scores[i*2+j];
        const a=el("a",meta[2+j][0].toUpperCase()+meta[2+j].slice(1));
        a.href=code==="2C"?"../extension/index.html#inspect/"+name+"/"+arm+"/0/visible/last":"index.html#"+code+"."+name;
        a.setAttribute("aria-label","Problem "+name+", "+meta[2+j]+", slot "+g.slots[i^j]+(pass?", complete":", incomplete"));
        const cell=el("div");
        cell.append(a,el("span","Slot "+g.slots[i^j]+" · "+(pass?"Complete":"Incomplete"),pass?"yes":"no"));
        row.append(cell);
      });
      target.append(row);
    });
    put("fliptext","Take the complete sessions "+meta[3]+" and subtract those "+meta[2]+". For this pair, the result is "+signed(before)+". If "+meta[1]+" made no difference, the four results would have been the same with the labels the other way round.");
    put("flip",g.reversed?"Undo this swap":"Swap this pair");
    put("contribution",before===0?"This pair adds zero either way.":g.reversed?"After the swap, this pair adds "+signed(after)+" instead of "+signed(before)+".":"As recorded, this pair adds "+signed(before)+" to the difference.");
    put("hypothetical",signed(total));
    put("count",groups.filter(r=>r.reversed).length+" / "+groups.length);
    const bars=id("bars");
    for(const b of bars.children)b.classList.toggle("marked",Number(b.dataset.value)===total);
    bars.setAttribute("aria-label","How often each difference occurs if there is no effect. Recorded difference "+signed(study.delta)+". After your swaps "+signed(total)+". "+id("probability").textContent);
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
    put("intro","This test asks whether "+info[1]+" made a difference. The problems come in pairs. For each pair, chance decided on which problem the session "+info[3]+" would run before the one "+info[2]+". On the other problem the order was reversed, so both problems of a pair are swapped together.");
    put("counts",info[0]+" completed "+rate(0)+" sessions "+info[2]+" and "+rate(1)+" "+info[3]+". Of the "+groups.length+" pairs, "+study.nonzero+" add something to the difference.");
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
