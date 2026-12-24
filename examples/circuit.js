// Independent browser calculation of the circuit.py example. No network or model.
(() => {
  "use strict";
  const get = id => document.getElementById(id);
  const volts = v => v.toFixed(2) + " V";
  const ref = t => -5 * Math.expm1(-t);
  let limit = 3.5, action = "keep";

  function calculate(mode) {
    const n = mode === "refine" ? 256 : 128;
    const c = mode === "rebuild" ? 0.001 : 0.002;
    const values = [0];
    let charge = 0;
    for (let i = 0; i < n; i++) {
      const dq = (5 - values[i]) / (1000 * n);
      charge += dq;
      values.push(values[i] + dq / c);
    }
    return { n, values, charge, v: values[n] };
  }

  function chart(raw, selected) {
    const svg = get("plot"), green = "#006454", rust = "#a33c0d", ink = "#132f3d";
    const x = t => 42 + 421*t, y = v => 226 - 50*v;
    function curve(values, color, weight, dashed = "") {
      const path = values.map((v, i) => (i ? "L" : "M") + x(i/(values.length-1)).toFixed(2) + " " + y(v).toFixed(2)).join("");
      return '<path fill="none" d="'+path+'" stroke="'+color+'" stroke-width="'+weight+'" stroke-dasharray="'+dashed+'"/>';
    }
    let result = '<title id="description">After one second your calculation gives '+volts(selected.v)+', and the exact solution for the design is '+volts(ref(1))+'.</title>';
    for(let i=0; i<=4; i++) {
      result += '<path d="M42 '+y(i)+'H463" stroke="#d6dede"/><text x="31" y="'+(y(i)+6)+'" text-anchor="end" fill="'+ink+'">'+i+'</text>';
    }
    for(const t of [0,0.25,0.5,0.75,1]) {
      result += '<text x="'+x(t)+'" y="251" text-anchor="middle" fill="'+ink+'">'+t+(t===1?" s":"")+'</text>';
    }
    result += '<text x="8" y="19" fill="'+ink+'">V</text><path d="M42 '+y(limit)+'H463" stroke="#394f98" stroke-width="2" stroke-dasharray="2 4"/>';
    result += '<text x="48" y="'+(y(limit)-6)+'" fill="#394f98" font-weight="600">Limit '+limit.toFixed(1)+' V</text>';
    result += curve(raw.values,rust,5);
    result += curve(selected.values,green,action==="rebuild"?5:2.5);
    result += curve(Array.from({length:129},(_,i)=>ref(i/128)),ink,2.25,"6 5");
    for(const [v,color] of [[raw.v,rust],[selected.v,green]]) {
      result+='<circle cx="463" cy="'+y(v)+'" r="5" fill="'+color+'" stroke="white" stroke-width="1.5"/>';
    }
    svg.innerHTML = result;
  }

  function update() {
    const fixed = action==="rebuild", r=calculate(action), faulty=calculate("keep"), truth=ref(1);
    document.querySelectorAll("[data-limit]").forEach(b => b.setAttribute("aria-pressed", String(+b.dataset.limit===limit)));
    document.querySelectorAll("[data-rc]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.rc===action)));
    get("duplicate").style.display=fixed?"none":"";
    get("sketch").textContent = fixed?"A source charges the one capacitor of the design through the resistor.":"The imported circuit has two identical capacitors in parallel.";
    get("sketch-caption").textContent=fixed?"The rebuilt circuit has one capacitor, as in the design.":"The imported circuit has two capacitors. The design has only one.";
    get("steps").textContent = r.n+" time steps · 1 second";
    get("scores").innerHTML=[["Imported",faulty.v],["Your result",r.v],["Reference",truth]].map(([label,v])=>
      '<div data-v="'+v+'">'+label+'<b>'+volts(v)+'</b><span class="'+(v<=limit?"under":"over")+'">'+(v<=limit?"Within limit":"Over limit")+'</span></div>').join("");
    get("charge").textContent="The charge that flowed through the resistor is "+(1000*r.charge).toFixed(3)+" mC. At this voltage, the capacitor of the design holds "+(r.v).toFixed(3)+" mC.";
    get("explanation").textContent = fixed
      ? (truth<=limit?"The answer stays the same. You repaired a fault that the answer did not show.":"The answer changes. The voltage in the design exceeds 2.5 V.") + " Charge and voltage now match the design."
      : (r.v<=limit && truth>limit?"This calculation says that the voltage stays within the limit. In the design it does not.":"The answer is right, but the voltage is more than a volt too low.")+
        (action==="refine"?" Smaller time steps still simulate two capacitors.":" The circuit holds twice the charge that the design would hold at this voltage.");
    chart(faulty,r);
  }
  document.querySelectorAll("[data-limit]").forEach(b=>b.addEventListener("click",()=>{limit=+b.dataset.limit; update();}));
  document.querySelectorAll("[data-rc]").forEach(b=>b.addEventListener("click",()=>{action=b.dataset.rc; update();}));
  update();
})();
