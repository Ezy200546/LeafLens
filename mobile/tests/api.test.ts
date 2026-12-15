// Runs with plain Node:  npm test   (no phone needed). Tests the API client and the form validators.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ApiError, createClient, errorMessage } from '../src/lib/api';
import { confidenceBand, scanProblem } from '../src/lib/format';
import { validateAccount, validateAgronomist, validateLogin, validatePlot } from '../src/lib/validators';

function fake(status: number, body: unknown) {
  const calls: { url: string; init: RequestInit }[] = [];
  const impl = (async (url: string, init: RequestInit) => {
    calls.push({ url, init });
    return { ok: status < 400, status, text: async () => (body === null ? '' : JSON.stringify(body)) } as Response;
  }) as unknown as typeof fetch;
  return { impl, calls };
}

test('sends the bearer token and JSON body', async () => {
  const f = fake(200, { token: 't', user: { id: 1 } });
  const api = createClient({ baseUrl: 'http://x:8000/', getToken: () => 'abc', fetchImpl: f.impl });
  await api.login('a@b.com', 'pw');
  assert.equal(f.calls[0].url, 'http://x:8000/auth/login');
  const h = f.calls[0].init.headers as Record<string, string>;
  assert.equal(h.Authorization, 'Bearer abc');
  assert.deepEqual(JSON.parse(f.calls[0].init.body as string), { email: 'a@b.com', password: 'pw' });
});

test('no Authorization header without a token', async () => {
  const f = fake(200, { status: 'ok' });
  await createClient({ baseUrl: 'http://x', getToken: () => null, fetchImpl: f.impl }).health();
  assert.equal((f.calls[0].init.headers as Record<string, string>).Authorization, undefined);
});

test('server error becomes ApiError with code and extras', async () => {
  const f = fake(503, { detail: 'No model', code: 'model_unavailable', missing: ['weights'] });
  const api = createClient({ baseUrl: 'http://x', getToken: () => 't', fetchImpl: f.impl });
  await assert.rejects(() => api.modelStatus(), (e: unknown) => {
    assert.ok(e instanceof ApiError);
    assert.equal(e.status, 503);
    assert.equal(e.code, 'model_unavailable');
    assert.deepEqual(e.extra.missing, ['weights']);
    return true;
  });
});

test('401 with a token triggers onUnauthorized; login failure (no token) does not', async () => {
  let n = 0;
  const f = fake(401, { detail: 'Please log in.' });
  await assert.rejects(() => createClient({ baseUrl: 'http://x', getToken: () => 't', onUnauthorized: () => { n++; }, fetchImpl: f.impl }).me());
  await assert.rejects(() => createClient({ baseUrl: 'http://x', getToken: () => null, onUnauthorized: () => { n++; }, fetchImpl: f.impl }).login('a@b.c', 'x'));
  assert.equal(n, 1);
});

test('network failure gives a readable message', async () => {
  const api = createClient({ baseUrl: 'http://x', getToken: () => null, fetchImpl: (async () => { throw new TypeError('fail'); }) as unknown as typeof fetch });
  await assert.rejects(() => api.health(), (e: unknown) => e instanceof ApiError && e.code === 'network' && /Cannot reach/.test(e.message));
});

test('FastAPI validation errors are summarised', () => {
  assert.equal(errorMessage({ detail: [{ loc: ['body', 'email'], msg: 'Field required' }] }, 422), 'email: Field required');
  assert.match(errorMessage(null, 500), /server had a problem/);
});

test('imageSource carries the token (photos are private)', () => {
  const api = createClient({ baseUrl: 'http://x:8000', getToken: () => 'tok', fetchImpl: fake(200, {}).impl });
  const s = api.imageSource(7);
  assert.equal(s.uri, 'http://x:8000/reports/7/image');
  assert.equal(s.headers.Authorization, 'Bearer tok');
});

test('scan sends multipart with file and plot id', async () => {
  const f = fake(201, { id: 1 });
  const api = createClient({ baseUrl: 'http://x', getToken: () => 't', fetchImpl: f.impl });
  await api.scan({ uri: 'file:///leaf.jpg', name: 'leaf.jpg', type: 'image/jpeg' }, 5, 'note');
  const body = f.calls[0].init.body as FormData;
  assert.ok(body instanceof FormData);
  assert.equal(body.get('plot_id'), '5');
  assert.equal(body.get('notes'), 'note');
  assert.ok(body.has('file'));
  assert.equal((f.calls[0].init.headers as Record<string, string>)['Content-Type'], undefined); // boundary is set by fetch
});

test('scanProblem explains a missing model and bad photos', () => {
  assert.match(scanProblem(503, 'model_unavailable', { missing: ['No weights file.'] }, 'x'), /not available yet.*No weights file/);
  assert.match(scanProblem(422, 'bad_image', { issues: ['Too blurry'] }, 'Bad photo'), /• Too blurry/);
});

test('confidence bands', () => {
  assert.equal(confidenceBand(0.9), 'high');
  assert.equal(confidenceBand(0.75), 'medium');
  assert.equal(confidenceBand(0.4), 'low');
});

test('validators', () => {
  assert.ok(validateLogin({ email: 'bad', password: '' }).email);
  const ok = { name: 'Rahim Uddin', email: 'r@t.com', password: 'password123', confirm: 'password123', phone: '017-1000 0000', district: 'Dhaka' };
  assert.deepEqual(validateAccount(ok), {});
  assert.ok(validateAccount({ ...ok, confirm: 'x' }).confirm);
  assert.ok(validateAccount({ ...ok, password: 'short', confirm: 'short' }).password);
  assert.ok(validateAccount({ ...ok, phone: '12' }).phone);
  const ag = { qualification: 'BSc', institution: 'BAU', experience_years: '5', bio: 'x'.repeat(20), hasDocument: true };
  assert.deepEqual(validateAgronomist(ag), {});
  assert.ok(validateAgronomist({ ...ag, hasDocument: false }).document);
  assert.ok(validateAgronomist({ ...ag, experience_years: '-1' }).experience_years);
  assert.deepEqual(validatePlot({ name: 'A', area: '1.5', planting_date: '2026-11-20' }), {});
  assert.ok(validatePlot({ name: 'A', area: '0', planting_date: '' }).area);
  assert.ok(validatePlot({ name: 'A', area: '1', planting_date: '2026-02-31' }).planting_date);
});
