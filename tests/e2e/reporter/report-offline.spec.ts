import { test, expect } from '@playwright/test';
import { T, IDEMPOTENCY_HEADER } from './contract';
import { fillReport, loadThenGoOffline, mockReportApi, readOutbox, submit } from './helpers';

test.describe('Report form — offline queue & deferred sync', () => {
  test('shows an offline indicator when connectivity is lost and hides it on return', async ({ page, context }) => {
    await page.goto('/');
    await expect(page.getByTestId(T.offlineBanner)).toBeHidden();
    await context.setOffline(true);
    await expect(page.getByTestId(T.offlineBanner)).toBeVisible();
    await context.setOffline(false);
    await expect(page.getByTestId(T.offlineBanner)).toBeHidden();
  });

  test('submitting offline queues the report: no network call, persisted in IndexedDB', async ({ page, context }) => {
    const calls = await mockReportApi(page);
    await loadThenGoOffline(page, context);
    await fillReport(page);
    await submit(page);

    await expect(page.getByTestId(T.queueCount)).toHaveText('1');
    await expect(page.getByTestId(T.queueItem).first()).toHaveAttribute('data-status', 'pending');
    expect(calls).toHaveLength(0);

    const outbox = await readOutbox(page);
    expect(outbox).toHaveLength(1);
    expect(outbox[0]).toMatchObject({ amount_bucket: 'high', waste_type: 'household' });
  });

  test('queued report survives a page reload while still offline', async ({ page, context }) => {
    await loadThenGoOffline(page, context);
    await fillReport(page);
    await submit(page);
    await page.reload(); // needs app shell cached (service worker / PWA shell)
    await expect(page.getByTestId(T.queueCount)).toHaveText('1');
  });

  test('queued report is not lost if the tab is closed and reopened', async ({ page, context }) => {
    await loadThenGoOffline(page, context);
    await fillReport(page);
    await submit(page);
    const p2 = await context.newPage();
    await p2.goto('/');
    expect(await readOutbox(p2)).toHaveLength(1);
  });

  test('reconnecting syncs automatically and empties the queue', async ({ page, context }) => {
    const calls = await mockReportApi(page, { status: 201 });
    await loadThenGoOffline(page, context);
    await fillReport(page);
    await submit(page);

    await context.setOffline(false);
    await expect.poll(() => calls.length, { timeout: 10_000 }).toBe(1);
    await expect(page.getByTestId(T.queueCount)).toHaveText('0');
    expect(await readOutbox(page)).toHaveLength(0);
  });

  test('multiple offline reports sync in the order they were captured (FIFO)', async ({ page, context }) => {
    const calls = await mockReportApi(page, { status: 201 });
    await loadThenGoOffline(page, context);
    for (const notes of ['first', 'second', 'third']) {
      await fillReport(page, { notes });
      await submit(page);
    }
    await expect(page.getByTestId(T.queueCount)).toHaveText('3');

    await context.setOffline(false);
    await expect.poll(() => calls.length, { timeout: 15_000 }).toBe(3);
    expect(calls.map((c) => c.body.notes)).toEqual(['first', 'second', 'third']);
  });

  test('captured_at is the capture time, not the sync time', async ({ page, context }) => {
    const calls = await mockReportApi(page);
    await loadThenGoOffline(page, context);
    await fillReport(page);
    await submit(page);
    const queuedAt = Date.now();
    await page.waitForTimeout(3000);
    await context.setOffline(false);
    await expect.poll(() => calls.length).toBe(1);
    const captured = new Date(calls[0].body.captured_at).getTime();
    expect(Math.abs(captured - queuedAt)).toBeLessThan(2500);
  });

  test('server 5xx during sync keeps the report queued and retries', async ({ page, context }) => {
    const calls = await mockReportApi(page, { status: (n) => (n < 3 ? 503 : 201) });
    await loadThenGoOffline(page, context);
    await fillReport(page);
    await submit(page);
    await context.setOffline(false);

    await expect.poll(() => calls.length, { timeout: 30_000 }).toBeGreaterThanOrEqual(3);
    await expect(page.getByTestId(T.queueCount)).toHaveText('0');
  });

  test('server 422 during sync marks the item failed and stops retrying (no infinite loop)', async ({ page, context }) => {
    const calls = await mockReportApi(page, { status: 422 });
    await loadThenGoOffline(page, context);
    await fillReport(page);
    await submit(page);
    await context.setOffline(false);

    await expect(page.getByTestId(T.queueItem).first()).toHaveAttribute('data-status', 'failed');
    const n = calls.length;
    await page.waitForTimeout(5000);
    expect(calls.length).toBe(n);
  });

  test('401 during sync keeps the report and does not discard it', async ({ page, context }) => {
    await mockReportApi(page, { status: 401 });
    await loadThenGoOffline(page, context);
    await fillReport(page);
    await submit(page);
    await context.setOffline(false);
    await page.waitForTimeout(2000);
    expect(await readOutbox(page)).toHaveLength(1);
  });

  test('connection dropping mid-sync leaves unsynced items queued', async ({ page, context }) => {
    let n = 0;
    await page.route('**/api/v1/reports', async (route) => {
      n++;
      if (n === 2) { await context.setOffline(true); return route.abort('internetdisconnected'); }
      return route.fulfill({ status: 201, contentType: 'application/json', body: '{"id":"x"}' });
    });
    await loadThenGoOffline(page, context);
    for (const notes of ['a', 'b', 'c']) { await fillReport(page, { notes }); await submit(page); }
    await context.setOffline(false);
    await expect.poll(async () => (await readOutbox(page)).length, { timeout: 15_000 }).toBe(2);
  });

  test.describe('no duplicates', () => {
    test('each queued report carries a stable client-generated id sent as Idempotency-Key', async ({ page, context }) => {
      const calls = await mockReportApi(page, { status: (n) => (n === 1 ? 503 : 201) });
      await loadThenGoOffline(page, context);
      await fillReport(page);
      await submit(page);
      const [queued] = await readOutbox(page);
      expect(queued.client_id).toBeTruthy();

      await context.setOffline(false);
      await expect.poll(() => calls.length, { timeout: 20_000 }).toBeGreaterThanOrEqual(2);
      const keys = calls.map((c) => c.headers[IDEMPOTENCY_HEADER]);
      expect(new Set(keys).size).toBe(1); // retry reuses the same key
      expect(keys[0]).toBe(queued.client_id);
    });

    test('rapid reconnect flapping does not double-send a report', async ({ page, context }) => {
      const calls = await mockReportApi(page, { status: 201 });
      await loadThenGoOffline(page, context);
      await fillReport(page);
      await submit(page);
      for (let i = 0; i < 4; i++) { await context.setOffline(false); await context.setOffline(true); }
      await context.setOffline(false);
      await page.waitForTimeout(3000);
      expect(calls).toHaveLength(1);
    });

    test('two tabs open: only one tab syncs a given queued report', async ({ page, context }) => {
      const calls = await mockReportApi(page, { status: 201 });
      await loadThenGoOffline(page, context);
      await fillReport(page);
      await submit(page);
      const p2 = await context.newPage();
      await p2.goto('/');
      await context.setOffline(false);
      await page.waitForTimeout(4000);
      expect(calls).toHaveLength(1);
    });
  });
});

// Depend on features that are not merged yet (19 photo attach, 44 PWA). Un-fixme when they land.
test.describe('later-week dependencies', () => {
  test.fixme('offline report with a photo syncs the photo after the report (feature 19)', async () => {});
  test.fixme('app shell loads from cold start with no network (feature 44 service worker)', async () => {});
});
