import { describe, expect, it } from 'vitest';
import { REALTIME_URL, PATHS } from './contract';

/** Scenario 17: liveness. No credentials needed. */
describe('S17 liveness and readiness', () => {
  it('GET /healthz answers 200 {"status":"ok","service":"realtime"}', async () => {
    const res = await fetch(`${REALTIME_URL}${PATHS.health}`);
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ status: 'ok', service: 'realtime' });
  });

  // /readyz is proposed in ADR-0003 and is not part of PR #193 yet.
  it('GET /readyz answers 200 {"status":"ready"} when Redis is reachable', async () => {
    const res = await fetch(`${REALTIME_URL}${PATHS.ready}`);
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ status: 'ready' });
  });

  it.todo('/readyz answers 503 with `missing: ["redis"]` while Redis is down, /healthz stays 200 (needs a way to stop Redis)');
});
