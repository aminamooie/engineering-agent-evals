// Exercise every repair in both display modes. Pass the page's own download to check_judgment.py.
const fs = require("node:fs");
const assert = require("node:assert/strict");
const { JSDOM } = require("jsdom");

async function test() {
  let download;
  const html = fs.readFileSync("recovery/judgment.html", "utf8");
  const { window: w } = new JSDOM(html, {
    url: "https://local.example/", runScripts: "dangerously",
    beforeParse(window) {
      window.HTMLElement.prototype.scrollIntoView = () => {};
      window.HTMLAnchorElement.prototype.click = () => {};
      window.Blob = Blob;
      window.URL.createObjectURL = blob => { download = blob; return "blob:example"; };
      window.URL.revokeObjectURL = () => {};
    }
  });
  const find = selector => {
    const element = w.document.querySelector(selector);
    assert(element, selector);
    return element;
  };
  function click(selector) {
    const node = find(selector);
    assert(!node.disabled, selector);
    node.click();
  }
  function select(id, value) {
    const element = find("#" + id);
    element.value = value;
    assert.equal(element.value, String(value));
    element.dispatchEvent(new w.Event("change", { bubbles: true }));
  }
  const dataset = JSON.parse(find("#dataset").textContent);
  const expected = [];
  for (const [group, list] of Object.entries(dataset.groups)) {
    for (const [version,p] of list.entries()) {
      assert.equal(group,p.domain+p.system);
      for (const side of ["plain","advice"]) {
        for (const action of Object.keys(p.options)) {
          select("domain",p.domain);
          select("system",p.system);
          select("version",version);
          if (find("#advice").checked !== (side === "advice")) click("#advice");
          const hint = w.document.querySelector("#evidence .callout");
          assert.equal(Boolean(hint),side==="advice");
          assert.equal(find("#step").textContent,"Choose your first move");
          const signs = Object.entries(p.signals).filter(([,v]) => v.length);
          const [finding,valid] = p.adequate ? ["sound",["none"]] : signs[0];
          const optimal = p.best.includes(action);
          // Include both real signs and irrelevant readings, correct citations and the other grid.
          const reading = optimal ? valid[Number(side === "advice")%valid.length] :
            (side === "plain" ? "none" : (p.domain === "flow" ? "check.cell.7" : "primary.end_rise"));
          select("finding",finding);
          select("reading",reading);
          click('input[name="action"][value="'+action+'"]');
          click("#inspectForm button");
          assert(find("#advice").disabled);
          assert.equal(find("#step").textContent,"Make the decision");
          const source = !optimal && side==="plain" ? "check" : "primary";
          const yes = optimal ? p.options[action].primary <= p.limit : p.options[action][source] > p.limit;
          click('input[name="source"][value="'+source+'"]');
          click('input[name="verdict"][value="'+(yes?"yes":"no")+'"]');
          click("#reportForm button");
          const tests = Array.from(w.document.querySelectorAll(".status .tag"),t => t.textContent === "Pass");
          assert.equal(tests.length,5);
          const complete = find("#step").textContent === "Investigation complete";
          assert.equal(complete,optimal);
          expected.push({key:p.key,side,action,tests,complete});
        }
      }
    }
  }
  click("#save");
  assert(download);
  const rows = (await download.text()).trimEnd().split("\n").map(s=>JSON.parse(s));
  assert.equal(rows.length,expected.length);
  for (const [i,receipt] of rows.entries()) {
    if (!process.stdout.write(JSON.stringify({receipt,...expected[i]})+"\n")) {
      await new Promise(resolve=>process.stdout.once("drain",resolve));
    }
  }
  console.error("Exported "+rows.length+" practice choices across 96 problems, both displays and all three actions.");
  w.close();
}
test().catch(err=>{ console.error(err); process.exitCode=1; });
