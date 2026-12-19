// "Try the tenant guard" page: runs the real Feature 17 guard and lab in the browser
// with Pyodide (Python compiled to WebAssembly). Nothing is sent to a server: the
// requests go from this page to the guard code loaded in this page.
(function () {
  const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v0.26.4/full/';
  // Where the guard's Python code is read from, first match wins: the merged code on
  // main, then the module branch, then the branch of PR #264.
  const SOURCES = [
    ['sas-bergson', 'main'],
    ['sas-bergson', 'feat/obj3/tenant-guard'],
    ['adrien-tello', 'feat/obj3/Tello_Kombou_Adrien_Nathan/tenant-guard'],
  ];
  const FILES = {
    'dwms_tenancy/__init__.py': 'shared/tenancy/python/dwms_tenancy/__init__.py',
    'dwms_tenancy/guard.py': 'shared/tenancy/python/dwms_tenancy/guard.py',
    'dwms_tenancy/asgi.py': 'shared/tenancy/python/dwms_tenancy/asgi.py',
    'dwms_tenancy/ids.py': 'shared/tenancy/python/dwms_tenancy/ids.py',
    'lab/__init__.py': 'tests/tenant-isolation/lab/__init__.py',
    'lab/mock_issuer.py': 'tests/tenant-isolation/lab/mock_issuer.py',
    'lab/mock_tenants.py': 'tests/tenant-isolation/lab/mock_tenants.py',
    'lab/gateway.py': 'tests/tenant-isolation/lab/gateway.py',
    'lab/reports_service.py': 'tests/tenant-isolation/lab/reports_service.py',
    'harness.py': 'tests/tenant-isolation/harness.py',
    'test_isolation_e2e.py': 'tests/tenant-isolation/test_isolation_e2e.py',
  };

  const $ = (id) => document.getElementById(id);
  let pyodide = null;
  let loading = null;

  function status(text, kind) {
    const el = $('tg-status');
    el.textContent = text;
    el.dataset.kind = kind || 'info';
  }

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = src;
      s.onload = resolve;
      s.onerror = () => reject(new Error('Could not load ' + src));
      document.head.appendChild(s);
    });
  }

  async function findSource() {
    for (const [owner, ref] of SOURCES) {
      const base = `https://raw.githubusercontent.com/${owner}/Distributed-Waste-Management-System/${ref}/`;
      try {
        const r = await fetch(base + FILES['dwms_tenancy/guard.py'], { method: 'HEAD' });
        if (r.ok) return { owner, ref, base };
      } catch (e) { /* try the next one */ }
    }
    throw new Error('The guard code was not found on GitHub.');
  }

  async function boot() {
    if (loading) return loading;
    loading = (async () => {
      status('Loading Python in your browser (about 15 seconds the first time)…');
      await loadScript(PYODIDE + 'pyodide.js');
      pyodide = await window.loadPyodide({ indexURL: PYODIDE });
      await pyodide.loadPackage(['cryptography', 'micropip', 'ssl']);
      await pyodide.runPythonAsync("import micropip\nawait micropip.install('PyJWT==2.10.1')");
      status('Fetching the guard code from GitHub…');
      const src = await findSource();
      pyodide.FS.mkdirTree('/src/dwms_tenancy');
      pyodide.FS.mkdirTree('/src/lab');
      for (const [dst, path] of Object.entries(FILES)) {
        const r = await fetch(src.base + path);
        if (!r.ok) throw new Error(`Could not fetch ${path} (${r.status})`);
        pyodide.FS.writeFile('/src/' + dst, await r.text());
      }
      const here = $('tg-root').dataset.driver;
      const d = await fetch(here);
      if (!d.ok) throw new Error('Could not fetch the page driver');
      pyodide.FS.writeFile('/src/playground.py', await d.text());
      await pyodide.runPythonAsync("import sys\nsys.path.insert(0, '/src')\nimport playground");
      const link = `https://github.com/${src.owner}/Distributed-Waste-Management-System/tree/${src.ref}/shared/tenancy/python/dwms_tenancy`;
      $('tg-source').innerHTML = `Code loaded from <a href="${link}" target="_blank" rel="noopener">${src.owner}/${src.ref}</a>.`;
      status('Ready. Choose a request and press Send.', 'ok');
    })();
    loading.catch((e) => { status('Could not start: ' + e.message, 'error'); loading = null; });
    return loading;
  }

  function spoofValues() {
    const v = $('tg-spoof').value;
    if (v === 'none') return [];
    if (v === 'both') return ['district-a', 'district-b'];
    return [v];
  }

  async function send() {
    $('tg-send').disabled = true;
    try {
      await boot();
      status('Sending…');
      const args = {
        caller: $('tg-caller').value,
        route: $('tg-route').value,
        action: $('tg-action').value,
        spoof: spoofValues(),
        registry_up: $('tg-registry').value === 'up',
      };
      pyodide.globals.set('tg_args', pyodide.toPy(args));
      const raw = await pyodide.runPythonAsync(
        "await playground.send(tg_args['caller'], tg_args['route'], tg_args['action'], list(tg_args['spoof']), tg_args['registry_up'])");
      const r = JSON.parse(raw);
      $('tg-request').textContent = r.request;
      const headers = Object.entries(r.headers).map(([k, v]) => `${k}: ${v}`).join('\n');
      $('tg-response').textContent = `HTTP ${r.status}\n${headers}\n\n${r.body === null ? '' : JSON.stringify(r.body, null, 2)}`;
      $('tg-explain').textContent = r.explain;
      $('tg-explain').dataset.kind = r.status < 300 ? 'ok' : 'refused';
      $('tg-out').hidden = false;
      status('Done. Change a choice and send again.', 'ok');
    } catch (e) {
      status('Error: ' + e.message, 'error');
    } finally {
      $('tg-send').disabled = false;
    }
  }

  async function runSuite() {
    $('tg-suite').disabled = true;
    const list = $('tg-suite-results');
    list.innerHTML = '';
    try {
      await boot();
      status('Running the isolation suite…');
      await pyodide.loadPackage('pytest');
      const raw = await pyodide.runPythonAsync('await playground.run_suite_async()');
      const results = JSON.parse(raw);
      let passed = 0;
      for (const r of results) {
        if (r.ok) passed += 1;
        const li = document.createElement('li');
        li.dataset.ok = r.ok;
        const label = r.kind === 'case' ? `${r.case} (${r.route})` : `Leak check ${r.case} (${r.route})`;
        li.textContent = `${r.ok ? '✓' : '✗'} ${label}: ${r.detail}`;
        list.appendChild(li);
      }
      $('tg-suite-summary').textContent = `${passed} of ${results.length} checks passed.`;
      status(passed === results.length ? 'Suite finished: everything passed.' : 'Suite finished with failures.', passed === results.length ? 'ok' : 'error');
    } catch (e) {
      status('Error: ' + e.message, 'error');
    } finally {
      $('tg-suite').disabled = false;
    }
  }

  function init() {
    if (!$('tg-root')) return;
    $('tg-send').addEventListener('click', send);
    $('tg-suite').addEventListener('click', runSuite);
    document.querySelectorAll('[data-tg-preset]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const [caller, route, action, spoof] = btn.dataset.tgPreset.split('|');
        $('tg-caller').value = caller;
        $('tg-route').value = route;
        $('tg-action').value = action;
        $('tg-spoof').value = spoof;
        $('tg-registry').value = 'up';
        send();
      });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
