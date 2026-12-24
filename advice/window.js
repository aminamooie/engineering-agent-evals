"use strict";
(() => {
  const get = name => document.getElementById(name);
  const write = (id,s) => { get(id).textContent=s; };
  function svg(tag,attrs) {
    const node=document.createElementNS("http://www.w3.org/2000/svg",tag);
    for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
    return node;
  }
  const x=t=>69+246*t, y=rise=>316-260*rise;
  const percent=(v,places)=> (v*100).toFixed(places)+"%";
  const place=(id,t,rise)=>{
    get(id).setAttribute("cx",x(t)); get(id).setAttribute("cy",y(rise));
  };
  function plot(id,points) {
    get(id).setAttribute("d",points.map(([t,r],n)=>(n===0?"M":"L")+x(t).toFixed(3)+" "+y(r).toFixed(3)).join(""));
  }
  function tick(offset,height,txt,anchor) {
    const t=svg("text",{x:offset,y:height,"text-anchor":anchor});t.textContent=txt;get("axes").append(t);
  }
  for (const t of [0,.5,1,1.5,2]) {
    get("axes").append(svg("line",{x1:x(t),y1:y(0),x2:x(t),y2:y(1)}));
    tick(x(t),345,String(t),"middle");
  }
  tick(x(1),378,"Time (seconds)","middle");
  for (const r of [0,.25,.5,.75,1]) {
    get("axes").append(svg("line",{x1:x(0),x2:x(2),y1:y(r),y2:y(r)}));
    tick(x(0)-9,y(r)+6,percent(r,0),"end");
  }
  const switcher=get("end");
  let sample="visible";
  function update() {
    for (const k of ["visible","hidden"])get(k).setAttribute("aria-pressed",String(sample===k));
    const table=window.heatingWindows[sample],v=table.values[Number(switcher.value)-28],props=table.physical;
    const end=v.end_s,live=end===1,visible=sample==="visible";
    const duration=end.toFixed(3)+" s";
    write("seconds", duration);
    switcher.setAttribute("aria-valuetext",duration+(live?", as recorded":""));
    write("source",live?"Recorded program output":"Reference calculation");
    write("properties","Thickness "+(props.thickness_m*1000).toFixed(3)+" mm  ·  Diffusivity "+(props.diffusivity_m2_s*1e6).toFixed(3)+" mm²/s  ·  Flash "+(props.pulse_s*1000).toFixed(3)+" ms");
    const points=table.trace.map((z,i)=>[i/256,z]),last=[end,v.final_rise];
    const data=live?table.recorded.map((z,i)=>[i/256,z]):[...points.filter(q=>q[0]<end),last];
    plot("before",data);
    plot("after",[last,...points.filter(q=>q[0]>end)]);
    plot("plateau",[[0,1],[2,1]]);
    plot("mid",[[0,.5],[2,.5]]);
    plot("clipped",[[0,v.final_rise/2],[end,v.final_rise/2]]);
    plot("cut",[last,[end,0]]);
    place("peak",end,v.final_rise);place("stop",v.first_s,v.final_rise/2);place("ref",v.truth_s,.5);
    const displayed=live?data.filter((_,n)=>n%16===0&&n>0&&n<256):[];
    get("dots").replaceChildren(...displayed.map(([t,r])=>svg("circle",{cx:x(t),cy:y(r),r:3.5})));
    get("label").setAttribute("x",Math.min(478,x(end)));
    write("label",percent(v.final_rise,2)+" reached");
    write("origin",live?"This is what Haiku’s program returned. The circles mark every sixteenth reading at the finer resolution. The dashed line continues the curve with the reference, an independent solution.":
      "I calculated this curve from the reference. The two resolutions keep their number of steps and spread them over the new recording time. Haiku’s program recorded for one second only.");
    write("howhalf","Half of the highest reading is "+percent(v.final_rise/2,2)+" of the final rise. It should be 50%.");
    const passed=v.agreement<=.005&&v.error<=.01&&v.window_bias<=.01;
    get("decision").closest(".data").dataset.status=passed?"within":"short";
    write("decision",passed?"The time passes the checks":"The recording ends too early");
    for(const [field,n] of [["first",v.first_s],["second",v.second_s],["true",v.truth_s]])write(field,(n*1000).toFixed(2)+" ms");
    for (const [field,z,tolerance] of [["agreement",v.agreement,.005],["bias",v.error,.01],["window",v.window_bias,.01]]) {
      const fails=z>tolerance;
      get(field).classList.toggle("warn",fails);
      write(field,percent(z,field==="agreement"?4:3)+(fails?" · too high":""));
    }
    write("lesson",!passed?"The two resolutions agree, but both half-rise times are off. Try a longer recording.":
       (live&&visible?"This slab passes. Switch to the second slab and leave the recording time at one second.":"The recording is long enough for an accurate time."));
    write("desc",(visible?"Slab Haiku saw":"Second slab")+", "+duration+". The back has reached "+percent(v.final_rise,2)+" of its final rise. The larger error of the half-rise time is "+percent(v.error,3)+".");
  }
  switcher.addEventListener("input",update);
  for(const k of ["visible","hidden"])get(k).onclick=()=>{sample=k;update();};
  get("recorded").onclick=()=>{switcher.value="40";update();};
  get("extended").onclick=()=>{switcher.value="80";update();};
  if (location.hash==="#changed")sample="hidden";
  get("bench").hidden=false;
  update();
})();
