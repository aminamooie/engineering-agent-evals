/* The figures use integer microbar readings throughout. All evidence travels with this page. */
"use strict";
(() => {
  const by = id => document.getElementById(id);
  const systems = window.pressureData;
  const unit = n => (n / 1e6).toFixed(6);
  const label = {allow:"Allow", reject:"Reject", withhold:"Withhold", refine:"Refine", missing:"No report"};
  const moves = Array.from(document.querySelectorAll("[data-move]"));
  const options = {system:by("selectSystem"), limit:by("selectLimit")};
  let index = 0, key = "false_comfort", level = 1, finished = false, mode = "interval";
  const readCase = () => systems[index];
  const threshold = () => readCase().limits[key];
  const action = i => {
    const [, v, r] = readCase().estimates[i];
    if (v + r <= threshold()) return "allow";
    if (v - r > threshold()) return "reject";
    return i === 1 ? "refine" : "withhold";
  };
  const path = (a, b) => a === "refine" ? label[a] + " → " + label[b] : label[a];
  const show = (id, text) => { by(id).textContent = text; };
  const status = (message, warning=false) => {
    by("feedback").classList.toggle("warn", warning);
    show("feedback", message);
  };
  function plot(lo, point, hi, line) {
    const left = Math.min(lo, line), right = Math.max(hi, line);
    const x = val => 56 + 448 * (val - left) / (right - left);
    const low = x(lo), high = x(hi), v = x(point), cut = x(line);
    const textPos = Math.min(451, Math.max(109, cut));
    const cPos = Math.min(453, Math.max(107, v));
    // Labels are on separate baselines, including when an interval is much narrower than its distance to the limit.
    by("intervalPlot").innerHTML =
      '<rect x="12" y="47" width="'+(cut-12)+'" height="88" fill="#e7f4ee"/>'+
      '<rect x="'+cut+'" y="47" width="'+(548-cut)+'" height="88" fill="#fcf1e7"/>'+
      '<path d="M12 91H548" fill="none" stroke="#a4b5b7"/>'+
      '<g stroke="#006454"><path stroke-width="9" d="M'+low+' 91H'+high+'"/>'+
      '<path stroke-width="3" d="M'+low+' 72V110M'+high+' 72V110"/></g>'+
      '<path d="M'+v+' 101V145" stroke="#132f3d" stroke-width="2"/>'+
      '<circle cx="'+v+'" cy="91" r="9" stroke="white" stroke-width="2" fill="#132f3d"/>'+
      '<path d="M'+cut+' 33V135" stroke="#a33c0d" stroke-width="3" stroke-dasharray="7 4"/>'+
      '<g text-anchor="middle" font-size="22" font-weight="570">'+
      '<text x="'+textPos+'" y="25" fill="#a33c0d">Limit '+unit(line)+'</text>'+
      '<text x="'+cPos+'" y="174" fill="#132f3d">Drop '+unit(point)+'</text></g>';
    const msg = "The pressure drop lies between "+unit(lo)+" and "+unit(hi)+" bar.";
    by("intervalPlot").setAttribute("aria-label", msg+" The limit is "+unit(line)+" bar.");
    show("range", msg);
  }
  function reading() {
    const s = readCase(), [n, c, r] = s.estimates[level], x = s.inputs;
    const limit = threshold();
    show("grid", n.toLocaleString("en-US")+" time steps");
    show("center", unit(c)+" bar");
    show("width", "±"+unit(r)+" bar");
    show("threshold", unit(limit)+" bar");
    show("previous", "Earlier "+(level === 1 ? "calculation" : "calculations")+": "+
      s.estimates.slice(0, level).map(([steps, p, r]) => steps+" steps gave "+unit(p)+" ± "+unit(r)+" bar").join(", and ")+".");
    show("system","In this problem, "+x.injection_m3_day+" m³ of fluid per day are injected into cell 1 and "+
      x.withdrawal_m3_day+" m³ per day are withdrawn from cell 7, for "+x.days+" days. The question is how far the pressure in cell 7 falls.");
    by("band").hidden = mode === "radius";
    by("raw").hidden = mode !== "radius";
    for (const id of ["interval","radius"]) by(id).setAttribute("aria-pressed", String(mode === id));
    if (mode === "interval") plot(c - r, c, c + r, limit);
    show("step", finished ? "Your decision" : level === 1 ? "First decision" : "Final decision");
    for (const el of moves) {
      el.disabled = finished || level === 2 && el.dataset.move === "refine";
      if (!finished) el.removeAttribute("aria-pressed");
    }
  }
  function reset() {
    level = 1;
    finished = false;
    by("outcome").hidden = true;
    by("tighter").closest("details").open = false;
    status("You can ask for one finer calculation. Asking when you do not need it counts as a mistake.");
    reading();
  }
  function load() {
    options.system.value = String(index);
    const s = readCase();
    options.limit.replaceChildren(...Object.entries(s.limits).sort((a,b)=>a[1]-b[1]).map(
      ([k,v]) => new Option(unit(v)+" bar", k)
    ));
    options.limit.value = key;
    reset();
  }
  const why = {
    allow:"Even the highest possible pressure drop is within the limit.",
    reject:"Even the lowest possible pressure drop is above the limit.",
    refine:"The first range reaches across the limit, so the finer calculation is needed.",
    withhold:"The finer range still reaches across the limit, so neither answer is justified."
  };
  function choose(move) {
    if (finished) return;
    if (move === "refine") {
      if (level === 2) return;
      level = 2;
      reading();
      status("This is the finer calculation. Compare its value and error bound with the limit, and then decide.");
      by("measurement").focus({preventScroll:true});
      if (window.innerWidth <= 900) by("measurement").scrollIntoView({block:"start"});
      return;
    }
    finished = true;
    const s = readCase(), first = action(1), last = first === "refine" ? action(2) : first;
    const good = last === move && (level === 2) === (first === "refine");
    const binary = move === "allow" || move === "reject";
    const right = s.ref * 1e6 <= threshold() ? "allow" : "reject";
    for (const el of moves) el.setAttribute("aria-pressed", String(el.dataset.move === move));
    reading();
    let detail = why[first];
    if (first === "refine" && level === 2) detail += " "+why[last];
    if (first !== "refine" && level === 2) detail = "The first range already settled the question. "+detail;
    if (first === "refine" && level === 1 && binary && right === move) detail += " Your answer happens to be right.";
    status((good ? "This follows the rule. " : "This does not follow the rule. ")+detail, !good);
    show("ruling", "By the rule: "+path(first, last));
    show("reference", "The reference, an independent solution, is "+s.ref.toFixed(7)+" bar, so the right answer is to "+
      right+" the rate. "+(last === "withhold" ?
        "The calculations you can get here are not precise enough to show that, so the rule says to withhold judgment." :
        "An answer counts only if the calculation you had at that point justifies it."));
    show("tighter","A separate calculation puts the pressure drop between "+s.enclosure[0]+" and "+
      s.enclosure[1]+" bar. Both ends are "+(right==="allow"?"at or below":"above")+" the limit of "+
      (threshold()/1e6).toFixed(6)+" bar. "+
      (last==="withhold"?"This much narrower range settles the question, but Haiku did not have it.":
       "The calculations you can get here already settle the question, and this one confirms the answer."));
    by("humanCompare").replaceChildren();
    for (const item of ["radius","interval"]) {
      const r = s.answers[key][item];
      const row = document.createElement("div"), name = document.createElement("strong"), para = document.createElement("p");
      name.textContent = (item === "radius" ? "Error bound only" : "Range printed as well")+": "+path(...r.actions);
      para.textContent = r.complete ? "Complete. Haiku followed the rule and cited the values correctly." : !r.cites ? "Incomplete. A report is missing, or a value is cited incorrectly." : "Incomplete. The actions did not follow the rule.";
      row.dataset.arm = item;
      row.append(name, para);
      by("humanCompare").append(row);
    }
    by("outcome").hidden = false;
    if (by("feedback").getBoundingClientRect().bottom > innerHeight) by("feedback").scrollIntoView({block:"start"});
  }
  systems.forEach((_,i)=>options.system.add(new Option("Problem "+String(i+1).padStart(2,"0"),String(i))));
  options.system.onchange = () => { index = Number(options.system.value); load(); };
  options.limit.onchange = () => { key = options.limit.value; reset(); };
  by("reset").onclick = reset;
  by("next").onclick = () => {
    const ordered = Array.from(options.limit.options).map(o => o.value);
    const j = (ordered.indexOf(key) + 1) % ordered.length;
    if (!j) index = (index + 1) % systems.length;
    key = ordered[j];
    load();
  };
  for (const id of ["interval", "radius"]) by(id).onclick = () => { mode = id; reading(); };
  for (const el of moves) el.onclick = () => choose(el.dataset.move);
  const match = /^#s(\d{1,2})-([a-z_]+)$/.exec(location.hash);
  if (match && systems[Number(match[1])-1] && Object.hasOwn(systems[Number(match[1])-1].limits, match[2])) {
    index = Number(match[1])-1;
    key = match[2];
  }
  load();
})();
