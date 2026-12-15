// Integration check of the mobile API client against a RUNNING backend (real HTTP, real PostgreSQL).
//   E2E_API_URL=http://localhost:8000 E2E_ADMIN_EMAIL=... E2E_ADMIN_PASSWORD=... E2E_LEAF=leaf.jpg E2E_PDF=cert.pdf \
//   npx tsx tests/e2e.ts
// If the server has no trained model it checks that scanning is REFUSED (no fake result). If the model is
// installed it checks the whole diagnosis + consultation flow.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ApiError, createClient } from '../src/lib/api';

const URL_ = process.env.E2E_API_URL ?? 'http://localhost:8000';
const LEAF = process.env.E2E_LEAF!, PDF = process.env.E2E_PDF!;
const ADMIN = { email: process.env.E2E_ADMIN_EMAIL!, password: process.env.E2E_ADMIN_PASSWORD! };

// React Native sends {uri,name,type}; Node has no such thing, so turn it into a Blob for this script only.
const RealFD = globalThis.FormData;
class NodeFD extends RealFD {
  override append(name: string, value: any, filename?: string) {
    if (value && typeof value === 'object' && 'uri' in value) {
      super.append(name, new Blob([readFileSync(String(value.uri).replace('file://', ''))], { type: value.type }), value.name);
    } else if (filename === undefined) super.append(name, value);
    else super.append(name, value, filename);
  }
}
(globalThis as any).FormData = NodeFD;

function client() {
  let token: string | null = null;
  const api = createClient({ baseUrl: URL_, getToken: () => token });
  return { api, set: (t: string) => { token = t; }, get token() { return token; } };
}
async function code(p: Promise<unknown>): Promise<ApiError> {
  try { await p; } catch (e) { assert.ok(e instanceof ApiError, String(e)); return e; }
  throw new Error('expected an ApiError');
}
let n = 0;
const ok = (m: string) => console.log(`  ok ${++n} ${m}`);
const run = Date.now();

(async () => {
  const anon = client().api;
  assert.equal((await anon.health()).status, 'ok'); ok('health');
  assert.ok((await anon.districts()).includes('Dhaka')); ok('districts');
  const model = await anon.modelStatus();
  ok(`model status: available=${model.available}`);

  // ---- farmer registration / login
  const F = client();
  const reg = await F.api.registerFarmer({ name: 'E2E Farmer', email: `farmer${run}@e2e.test`, password: 'password123', phone: '01710000099', district: 'Mymensingh' });
  F.set(reg.token);
  assert.equal(reg.user.role, 'farmer'); ok('farmer registered');
  assert.equal((await code(anon.registerFarmer({ name: 'Dup', email: `FARMER${run}@e2e.test`, password: 'password123', phone: '01710000099', district: 'Dhaka' }))).status, 409); ok('duplicate email refused');
  assert.equal((await code(anon.login(`farmer${run}@e2e.test`, 'wrong'))).status, 401); ok('wrong password refused');
  assert.equal((await F.api.me()).email, `farmer${run}@e2e.test`); ok('GET /me with token');
  assert.equal((await code(anon.me())).status, 401); ok('GET /me without token = 401');

  // ---- agronomist application -> pending -> admin approval
  const aEmail = `agr${run}@e2e.test`;
  const app = await anon.registerAgronomist({ name: 'E2E Agronomist', email: aEmail, password: 'password123', phone: '01710000098', district: 'Mymensingh',
    qualification: 'BSc Agriculture', institution: 'BAU', experience_years: '6', bio: 'Rice disease specialist in Mymensingh region.', document: { uri: PDF, name: 'cert.pdf', type: 'application/pdf' } });
  assert.equal(app.status, 'pending'); ok('agronomist application accepted as pending (multipart upload)');
  assert.equal((await code(anon.login(aEmail, 'password123'))).code, 'agronomist_pending'); ok('pending agronomist cannot log in');

  const A = client();
  const adm = await A.api.login(ADMIN.email, ADMIN.password);
  A.set(adm.token);
  assert.equal(adm.user.role, 'admin');
  assert.equal((await code(F.api.applications())).status, 403); ok('farmer cannot list applications (403)');
  const pending = (await A.api.applications('pending')).find((x) => x.email === aEmail)!;
  assert.ok(pending && pending.has_document); ok('admin sees the pending application');
  const link = await A.api.documentLink(pending.id);
  const doc = await fetch(link);
  assert.equal(doc.status, 200); assert.ok((await doc.arrayBuffer()).byteLength > 10); ok('admin document link opens the uploaded file');
  assert.equal((await fetch(link.replace(/.$/, 'x'))).status, 403); ok('tampered document link refused');
  assert.equal((await code(A.api.reject(pending.id, ''))).status, 400); ok('reject needs a reason');
  assert.equal((await A.api.approve(pending.id)).status, 'approved'); ok('admin approves');
  const G = client();
  const g = await G.api.login(aEmail, 'password123'); G.set(g.token); ok('approved agronomist logs in');
  assert.equal((await code(G.api.plots())).status, 403); ok('agronomist cannot use farmer plots (403)');

  // ---- plots
  const p = await F.api.createPlot({ name: 'North field', area_hectares: 1.5, growth_stage: 'tillering', rice_variety: null, planting_date: null });
  assert.equal(p.name, 'North field'); ok('plot created (null optional fields accepted)');
  assert.equal((await code(F.api.createPlot({ name: 'north field', area_hectares: 2 }))).status, 409); ok('duplicate plot name = 409');
  assert.equal((await F.api.updatePlot(p.id, { growth_stage: 'flowering', rice_variety: 'BRRI dhan28' })).growth_stage, 'flowering'); ok('plot updated');
  assert.equal((await F.api.plots()).length, 1); ok('plots listed');

  // ---- directory
  const dir = await F.api.agronomists();
  assert.ok(dir.some((d) => (d as any).email === undefined && d.name === 'E2E Agronomist')); ok('verified directory lists the approved agronomist (no email)');

  // ---- scan
  const scan = () => F.api.scan({ uri: LEAF, name: 'leaf.jpg', type: 'image/jpeg' }, p.id);
  if (!model.available) {
    const e = await code(scan());
    assert.equal(e.status, 503); assert.equal(e.code, 'model_unavailable'); assert.ok((e.extra.missing as string[]).length);
    assert.equal((await F.api.reports()).length, 0);
    ok('NO MODEL: scan refused with 503 model_unavailable and nothing saved (no fake result)');
  } else {
    assert.equal((await code(F.api.scan({ uri: process.env.E2E_BLURRY!, name: 'b.jpg', type: 'image/jpeg' }))).code, 'bad_image'); ok('blurry photo rejected');
    const r = await scan();
    assert.ok(r.ai.disease_key && r.treatment!.treatment.length); ok(`scan -> ${r.ai.disease_name} ${Math.round(r.ai.confidence * 100)}%, treatment included`);
    const img = await fetch(F.api.imageSource(r.id).uri, { headers: F.api.imageSource(r.id).headers });
    assert.equal(img.status, 200); assert.equal((await fetch(F.api.imageSource(r.id).uri)).status, 401); ok('photo needs the owner token');
    assert.equal((await F.api.reports()).length, 1); ok('history saved');
    const c = await F.api.consult(r.id, { note: 'Not sure', agronomist_id: g.user.id, disagree: true });
    assert.equal(c.status, 'awaiting_agronomist'); ok('farmer consults the chosen agronomist');
    const q = await G.api.queue(); assert.equal(q[0].report_id, r.id); ok('agronomist sees it in the queue');
    await G.api.accept(r.id);
    const done = await G.api.reply(r.id, 'brown_spot', 'Apply the recommended fungicide and drain the field.');
    assert.equal(done.status, 'agronomist_answered');
    const back = await F.api.report(r.id);
    assert.equal(back.final.disease_key, 'brown_spot'); assert.equal(back.final.source, 'agronomist'); ok("agronomist's answer returns to the farmer's app");
  }
  assert.equal((await code(F.api.report(999999))).status, 404); ok('unknown report = 404');
  await F.api.deletePlot(p.id); ok('plot deleted');
  console.log(`\nE2E PASSED (${n} checks)`);
})().catch((e) => { console.error('\nE2E FAILED:', e); process.exit(1); });
