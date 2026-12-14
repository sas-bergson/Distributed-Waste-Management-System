import { test, expect } from '@playwright/test';
import { SELECTORS, SEED_QUEUE_TENANT_A, TENANT_A, makeEvent } from './contract';
import { mockQueue, mockRealtime } from './mocks';

const [REQ_101] = SEED_QUEUE_TENANT_A;

test.describe('Feature 41: live status over the realtime channel (ADR-0003)', () => {
  test('connects with a fresh ticket and subscribes without naming a tenant', async ({ page }) => {
    await mockQueue(page, () => SEED_QUEUE_TENANT_A);
    const rt = await mockRealtime(page);

    await page.goto('/');
    await expect.poll(() => rt.subscriptions().length).toBeGreaterThan(0);

    // Ticket flow: the WebSocket URL carries the single-use ticket and nothing else.
    expect(rt.tickets).toHaveLength(1);
    const url = new URL(rt.connectionUrls[0]);
    expect(url.searchParams.get('ticket')).toBe(rt.tickets[0]);
    expect([...url.searchParams.keys()]).toEqual(['ticket']);

    // The dashboard needs both topics: request states and the waste-location buckets.
    expect(rt.subscriptions()[0].topics).toEqual(
      expect.arrayContaining(['spf_requests', 'waste_reports'])
    );

    // Tenant guard G1/G6 and #193: the tenant comes from the ticket, never from the client.
    const sent = JSON.stringify(rt.clientMessages) + url.search;
    expect(sent).not.toMatch(/tenant/i);
    expect(sent).not.toContain(TENANT_A);
  });

  test('applies REQUESTED -> IN_PROGRESS -> COLLECTED live and resets the bucket', async ({
    page,
  }) => {
    await mockQueue(page, () => SEED_QUEUE_TENANT_A);
    const rt = await mockRealtime(page);

    await page.goto('/');
    await expect(page.locator(SELECTORS.queueRow(REQ_101.id))).toBeVisible();
    await expect.poll(() => rt.subscriptions().length).toBeGreaterThan(0);

    rt.send(
      makeEvent({
        topic: 'spf_requests',
        event_type: 'request.state_changed',
        entity_id: REQ_101.id,
        version: 2,
        tenant_id: TENANT_A,
        data: { state: 'IN_PROGRESS', assigned_provider: 'SPF-Unit-07', eta_minutes: 9 },
      })
    );

    await expect(page.locator(SELECTORS.statusBadge(REQ_101.id))).toContainText(/IN_PROGRESS/i);
    await expect(page.locator(SELECTORS.etaIndicator(REQ_101.id))).toContainText('9');
    await expect(page.locator(SELECTORS.liveRegion)).toContainText(/IN_PROGRESS/i);

    rt.send(
      makeEvent({
        topic: 'spf_requests',
        event_type: 'request.state_changed',
        entity_id: REQ_101.id,
        version: 3,
        tenant_id: TENANT_A,
        data: { state: 'COLLECTED' },
      })
    );
    // The bucket belongs to Locations, so its reset arrives on `waste_reports`.
    rt.send(
      makeEvent({
        topic: 'waste_reports',
        event_type: 'waste_report.updated',
        entity_id: REQ_101.location_id,
        version: 2,
        tenant_id: TENANT_A,
        data: { amount_bucket: 'empty' },
      })
    );

    await expect(page.locator(SELECTORS.statusBadge(REQ_101.id))).toContainText(/COLLECTED/i);
    await expect(page.locator(SELECTORS.mapMarker(REQ_101.location_id))).toHaveAttribute(
      'data-amount-bucket',
      'empty'
    );
  });

  test('discards duplicate (same event_id) and stale (lower version) events', async ({ page }) => {
    await mockQueue(page, () => SEED_QUEUE_TENANT_A);
    const rt = await mockRealtime(page);

    await page.goto('/');
    await expect.poll(() => rt.subscriptions().length).toBeGreaterThan(0);

    const inProgress = makeEvent({
      topic: 'spf_requests',
      event_type: 'request.state_changed',
      entity_id: REQ_101.id,
      version: 3,
      tenant_id: TENANT_A,
      data: { state: 'IN_PROGRESS', eta_minutes: 5 },
    });
    rt.send(inProgress);
    await expect(page.locator(SELECTORS.statusBadge(REQ_101.id))).toContainText(/IN_PROGRESS/i);

    // Replays can repeat events, and an older version can arrive late: neither may win.
    rt.send(inProgress);
    rt.send(
      makeEvent({
        topic: 'spf_requests',
        event_type: 'request.state_changed',
        entity_id: REQ_101.id,
        version: 2,
        tenant_id: TENANT_A,
        data: { state: 'ASSIGNED' },
      })
    );

    await expect(page.locator(SELECTORS.statusBadge(REQ_101.id))).toContainText(/IN_PROGRESS/i);
    await expect(page.locator(SELECTORS.queueRows)).toHaveCount(SEED_QUEUE_TENANT_A.length);
  });

  test('resumes from the last stream_id with a new ticket after a drop', async ({ page }) => {
    await mockQueue(page, () => SEED_QUEUE_TENANT_A);
    const rt = await mockRealtime(page);

    await page.goto('/');
    await expect.poll(() => rt.subscriptions().length).toBe(1);

    const last = makeEvent({
      topic: 'spf_requests',
      event_type: 'request.state_changed',
      entity_id: REQ_101.id,
      version: 2,
      tenant_id: TENANT_A,
      data: { state: 'ASSIGNED' },
    });
    rt.send(last);
    await expect(page.locator(SELECTORS.statusBadge(REQ_101.id))).toContainText(/ASSIGNED/i);

    rt.close(1001, 'Going away'); // server deployment: reconnect with backoff

    // Single-use tickets: the reconnect must fetch a new one and resume where it stopped.
    await expect.poll(() => rt.subscriptions().length, { timeout: 15_000 }).toBe(2);
    expect(rt.tickets).toHaveLength(2);
    expect(new URL(rt.connectionUrls[1]).searchParams.get('ticket')).toBe(rt.tickets[1]);
    expect(rt.subscriptions()[1].resume_from).toBe(last.stream_id);
  });

  test('reloads the queue over REST when the server answers resync_required', async ({
    page,
  }) => {
    const queue = await mockQueue(page, (n) =>
      n === 1
        ? SEED_QUEUE_TENANT_A
        : [
            { ...REQ_101, state: 'COLLECTED', amount_bucket: 'empty', version: 4 },
            ...SEED_QUEUE_TENANT_A.slice(1),
          ]
    );
    const rt = await mockRealtime(page, {
      // Second connection: the resume position is older than the replay window.
      onSubscribe: (msg, connection) =>
        connection === 2 && msg.resume_from
          ? { v: 1, type: 'resync_required', topic: msg.topics[0], reason: 'position_expired' }
          : undefined,
    });

    await page.goto('/');
    await expect(page.locator(SELECTORS.statusBadge(REQ_101.id))).toContainText(/REQUESTED/i);
    await expect.poll(() => rt.subscriptions().length).toBe(1);

    rt.close(1001, 'Going away');

    await expect(page.locator(SELECTORS.statusBadge(REQ_101.id))).toContainText(/COLLECTED/i, {
      timeout: 15_000,
    });
    expect(queue.fetchCount()).toBeGreaterThanOrEqual(2);
    // After reloading, it subscribes again without a resume position.
    await expect.poll(() => rt.subscriptions().length).toBeGreaterThanOrEqual(3);
    expect(rt.subscriptions().at(-1)?.resume_from).toBeUndefined();
  });

  test('supports keyboard navigation across filter tabs and queue rows', async ({ page }) => {
    await mockQueue(page, () => SEED_QUEUE_TENANT_A);
    await mockRealtime(page);

    await page.goto('/');

    await page.locator(SELECTORS.filterTab('IN_PROGRESS')).focus();
    await page.keyboard.press('Enter');
    await expect(page.locator(SELECTORS.queueRows)).toHaveCount(1);

    await page.locator(SELECTORS.queueRow('req-103')).focus();
    await page.keyboard.press('Enter');
    await expect(page.locator(SELECTORS.locationDrawer)).toBeVisible();
  });
});
