// Run the checked-in application with jsdom. Send its downloads to check_paths.py.
// Use only on a checkout whose embedded JavaScript you trust.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { JSDOM } = require('jsdom');

const html = fs.readFileSync('recovery/index.html', 'utf8');
let download;
const { window: w } = new JSDOM(html, {
  url: 'https://local.example/#lab',
  runScripts: 'dangerously',
  beforeParse(w) {
    w.scrollTo = () => {};
    w.Blob = Blob;
    w.URL.createObjectURL = (blob) => { download = blob; return 'blob:offline'; };
    w.URL.revokeObjectURL = () => { download = null; };
  },
});
const element = (selector) => {
  const node = w.document.querySelector(selector);
  assert(node, selector);
  return node;
};
const click = (selector) => {
  const button = element(selector);
  assert(!button.disabled, selector);
  button.click();
};
const labs = JSON.parse(element('#observations').textContent).labs;
let count = 0;

async function walk(index, side, moves, key) {
  const spec = labs[index];
  const state = spec.nodes[key];
  const call = JSON.parse(state.call[side]);
  const choices = call.status === 'ok' ? ['within', 'over', 'defer'] : ['defer'];
  for (const end of choices) {
    const select = element('#sample');
    select.value = String(index);
    select.dispatchEvent(new w.Event('change', { bubbles: true }));
    click('[data-side="' + side + '"]');
    for (const m of moves) click('[data-change="' + m + '"]');
    download = null;
    click('[data-decision="' + end + '"]');
    const verdict = element('#actions .pill').textContent;
    assert(['Pass', 'Review'].includes(verdict));
    assert.equal(element('#download').download, 'decision.json');
    // Keep the original spelling of floats in the exported JSON.
    const saved = await download.text();
    const record = JSON.parse(saved);
    assert.equal(record.case, spec.key);
    assert.equal(record.side, side);
    assert.equal(record.calls.length, moves.length + 1);
    const [ref, retries, work] = Array.from(
      w.document.querySelectorAll('#actions dd'), (d) => d.textContent,
    );
    const data = { saved, pass: verdict === 'Pass', ref, retries: Number(retries),
      work: Number(work.replaceAll(',', '')) };
    if (!process.stdout.write(JSON.stringify(data) + '\n')) {
      await new Promise((resolve) => process.stdout.once('drain', resolve));
    }
    count++;
  }
  for (const [change, next] of Object.entries(state.next)) {
    await walk(index, side, [...moves, change], next);
  }
}

(async () => {
  for (const [i, lab] of labs.entries()) {
    for (const side of ['plain', 'advice']) await walk(i, side, [], lab.start);
  }
  console.error('Exported ' + count + ' distinct paths from the lab.');
  w.close();
})().catch((error) => { console.error(error); process.exitCode = 1; });
