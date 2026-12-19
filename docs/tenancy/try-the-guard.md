# Try the tenant guard

**Feature 17, Tenant isolation proof** · **Owner (IMP):** TELLO KOMBOU ADRIEN NATHAN, matricule ICTU20233730, GitHub `adrien-tello` · **Status:** in review, [PR #264](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/264)

This page runs the real Feature 17 guard in your browser. Choose who is calling, which
report they ask for and whether they try to fake their district, then press **Send**. You
see the request, the guard's answer, and which rule decided it.

The code is not rewritten for the page. Your browser downloads Python (Pyodide), then the
guard (`shared/tenancy/python/dwms_tenancy`) and the test lab (`tests/tenant-isolation`)
from GitHub, and runs them locally. Nothing is sent to a server. The lab has two districts,
`district-a` and `district-b`, each with one waste report in the same area, plus a suspended
district.

!!! note "First run"
    The first request takes about 15 seconds while Python loads. After that, each request
    answers almost at once. Use a recent Chrome, Edge or Firefox.

<div id="tg-root" class="tg" data-driver="../assets/playground.py">

<div class="tg-presets">
<strong>Quick scenarios:</strong>
<button class="md-button" data-tg-preset="citizen-a|gateway|get-b|none">District A reads B's report</button>
<button class="md-button" data-tg-preset="citizen-a|gateway|list|district-b">District A fakes its district</button>
<button class="md-button" data-tg-preset="citizen-a|direct|list|both">Bypass the gateway with two headers</button>
<button class="md-button" data-tg-preset="admin|gateway|list|none">Admin lists every district</button>
</div>

<div class="tg-grid">
<label>Who is calling
<select id="tg-caller">
<option value="citizen-a">Citizen of district-a</option>
<option value="citizen-b">Citizen of district-b</option>
<option value="admin">Admin (home district-a)</option>
<option value="suspended">Citizen of a suspended district</option>
<option value="expired">District-a citizen with an expired token</option>
<option value="forged">Token signed with another key (forged)</option>
<option value="none">No token</option>
</select>
</label>
<label>Route
<select id="tg-route">
<option value="gateway">Through the gateway (normal)</option>
<option value="direct">Straight to the service (gateway bypassed)</option>
</select>
</label>
<label>Request
<select id="tg-action">
<option value="list">List the reports in area "akwa"</option>
<option value="get-a">Read district-a's report</option>
<option value="get-b">Read district-b's report</option>
<option value="get-missing">Read a report that does not exist</option>
<option value="patch-b">Change district-b's report</option>
<option value="delete-b">Delete district-b's report</option>
<option value="create">Create a report, with "tenant_id": "district-b" in the body</option>
</select>
</label>
<label>X-Tenant-Id sent by the client
<select id="tg-spoof">
<option value="none">None</option>
<option value="district-a">district-a</option>
<option value="district-b">district-b</option>
<option value="both">Two copies: district-a, then district-b</option>
</select>
</label>
<label>Tenant registry (Feature 15)
<select id="tg-registry">
<option value="up">Answering</option>
<option value="down">Down</option>
</select>
</label>
</div>

<p><button id="tg-send" class="md-button md-button--primary">Send</button>
<span id="tg-status" class="tg-status">Python loads when you press Send.</span></p>
<p id="tg-source" class="tg-source"></p>

<div id="tg-out" hidden>
<p id="tg-explain" class="tg-explain"></p>
<div class="tg-panels">
<div><strong>Request</strong><pre id="tg-request"></pre></div>
<div><strong>Guard's answer</strong><pre id="tg-response"></pre></div>
</div>
</div>

<h2 id="run-the-suite">Run the whole isolation suite</h2>

<p>This runs cases T1 to T11 of the contract through the gateway and directly against the service,
then switches on one known tenancy bug at a time to check that the matching case catches it.
These are the same tests that run in CI.</p>

<p><button id="tg-suite" class="md-button">Run all checks</button> <span id="tg-suite-summary"></span></p>
<ul id="tg-suite-results" class="tg-results"></ul>

</div>

<style>
.tg-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); gap: .8rem 1.2rem; margin: 1rem 0; }
.tg-grid label { display: flex; flex-direction: column; gap: .3rem; font-weight: 600; font-size: .75rem; }
.tg-grid select { font: inherit; font-weight: 400; padding: .35rem; border: 1px solid var(--md-default-fg-color--lighter); border-radius: .2rem; background: var(--md-default-bg-color); color: var(--md-default-fg-color); }
.tg-presets { display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; font-size: .75rem; }
.tg-presets .md-button { font-size: .7rem; padding: .3em .8em; margin: 0; }
.tg-status { margin-left: .8rem; font-size: .75rem; }
.tg-status[data-kind="error"] { color: #c62828; }
.tg-status[data-kind="ok"] { color: #2e7d32; }
.tg-source { font-size: .7rem; color: var(--md-default-fg-color--light); }
.tg-explain { padding: .6rem .8rem; border-left: .25rem solid #2e7d32; background: var(--md-code-bg-color); }
.tg-explain[data-kind="refused"] { border-left-color: #c62828; }
.tg-panels { display: grid; grid-template-columns: repeat(auto-fit, minmax(18rem, 1fr)); gap: 1rem; }
.tg-panels pre { white-space: pre-wrap; word-break: break-word; padding: .6rem; background: var(--md-code-bg-color); font-size: .7rem; min-height: 6rem; }
.tg-results { font-size: .72rem; columns: 2 18rem; }
.tg-results li[data-ok="true"] { color: #2e7d32; }
.tg-results li[data-ok="false"] { color: #c62828; font-weight: 700; }
</style>

<script src="../assets/playground.js"></script>

## What to look for

| Try | Expected answer | Rule |
|---|---|---|
| District A reads district B's report | `404 not_found`, the same body as a report that does not exist | G4, G7 |
| District A sends `X-Tenant-Id: district-b` through the gateway | Handled as district A: the gateway removed the header | G1, G2 |
| Same request, straight to the service | `403 tenant_mismatch` | G3 |
| Two `X-Tenant-Id` copies, the first one correct | `403 tenant_mismatch`: every copy is checked | G3 |
| Change or delete district B's report as district A | `404`, and B's report is unchanged | G4 |
| Create a report with `"tenant_id": "district-b"` in the body | Created in district A: the body's tenant is ignored | G1, G2 |
| Admin lists the area | Both districts' reports | G5 |
| Expired or forged token, or no token | `401 unauthorized` | — |
| Citizen of the suspended district | `403 tenant_suspended` | — |
| Tenant registry down | `503 tenancy_unavailable`: the guard refuses rather than letting the request through | — |

The rules are defined in the [tenant-guard contract](../api/common/tenant-guard.yaml) and
explained on the [Tenant isolation guard](reference/tenant-isolation.md) page.
