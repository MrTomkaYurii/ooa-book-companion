// Exercise 6.1-4. Reading BPMN with the library bpmn-moddle (the basis of bpmn-js) and an attempt of automatic layout.
//
//   node solutions/ch06/6.1/check_bpmn.mjs <file.bpmn> [<output with layout.bpmn>]
//
// The libraries are not part of the repository: BPMN_LIBS names the folder with node_modules (default ~/ooa_isolated/node).
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, basename } from 'node:path';
import { pathToFileURL } from 'node:url';

const libs = process.env.BPMN_LIBS ?? join(homedir(), 'ooa_isolated', 'node');
const require = createRequire(join(libs, 'package.json'));
const load = async name => import(pathToFileURL(require.resolve(name)).href);

const { BpmnModdle } = await load('bpmn-moddle').then(m => ({ BpmnModdle: m.BpmnModdle ?? m.default }));
const xml = readFileSync(process.argv[2], 'utf8');
const { rootElement, warnings } = await new BpmnModdle().fromXML(xml);

console.log(`${basename(process.argv[2])}: read; reading warnings: ${warnings.length}`);
const kinds = new Map();
for (const w of warnings) {
  const key = w.message.replace(/\s+/g, ' ').replace(/<[^>]*>/g, '').slice(0, 110);
  kinds.set(key, (kinds.get(key) ?? 0) + 1);
}
for (const [message, n] of kinds) console.log(`   ${n} × ${message}`);

const process_ = rootElement.rootElements?.find(e => e.$type === 'bpmn:Process');
if (!process_) { console.log('   the process was not read — the file is unusable for bpmn-js'); process.exit(0); }
const all = [];
const walk = elements => (elements ?? []).forEach(e => { all.push(e); walk(e.flowElements); });
walk(process_.flowElements);
const count = {};
for (const e of all) count[e.$type.slice(5)] = (count[e.$type.slice(5)] ?? 0) + 1;
console.log('   elements:', Object.entries(count).sort().map(([k, v]) => `${k} ${v}`).join(', '));

const flows = all.filter(e => e.$type === 'bpmn:SequenceFlow');
const broken = flows.filter(f => !f.sourceRef || !f.targetRef);
console.log(`   sequence flows without a source or target: ${broken.length}`);
// a BPMN sequence flow must not cross a subprocess boundary
const parent = e => e.$parent?.id;
const crossing = flows.filter(f => f.sourceRef && f.targetRef && parent(f.sourceRef) !== parent(f.targetRef));
console.log(`   flows crossing a subprocess boundary (forbidden by BPMN): ${crossing.length}`
  + crossing.map(f => ` [${f.sourceRef.id}→${f.targetRef.id}]`).join(''));
const implicit = all.filter(e => e.$type === 'bpmn:Task' && flows.filter(f => f.targetRef === e).length > 1);
console.log(`   tasks with several incoming flows (implicit BPMN merge): ${implicit.length}`
  + implicit.map(t => ` «${t.name}»`).join(''));

if (process.argv[3]) {
  try {
    const { layoutProcess } = await load('bpmn-auto-layout');
    const laid = await layoutProcess(xml);
    writeFileSync(process.argv[3], laid, 'utf8');
    const shapes = (laid.match(/<bpmndi:BPMNShape/g) ?? []).length;
    const edges = (laid.match(/<bpmndi:BPMNEdge/g) ?? []).length;
    const lanes = process_.laneSets?.[0]?.lanes.length ?? 0;
    console.log(`   bpmn-auto-layout: shapes ${shapes}, edges ${edges}; lanes in the model ${lanes}, `
      + `lanes in the layout ${(laid.match(/bpmnElement="lane\d+"/g) ?? []).length}`);
  } catch (error) {
    console.log('   bpmn-auto-layout: ERROR —', String(error.message ?? error).slice(0, 200));
  }
}
