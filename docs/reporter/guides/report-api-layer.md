# The Reporter app's "practice server": a plain-language guide

*Written so that anyone can follow it, including people who do not write code. Technical words are explained in the glossary at the end.*

## 1. What is this for?
DWMS (the Distributed Waste Management System) lets a citizen or a field agent report a pile of waste on a map, so that a collection team can come and clear it. The phone or browser app people use to make that report is the **Reporter app**.

The app has to send its reports to a central **server**. That server is being built by another team and is not ready yet. Waiting would block everyone, so we built a **practice server** (the *mock API*): a small stand-in that follows the **same rules** as the real server. It is like a flight simulator: pilots can train before the real plane exists, and what they learn carries over.

When the real server is ready, the app switches from the practice server to the real one by changing a single line.

## 2. What is in a waste report?
| What the reporter tells us | In plain words | Allowed values |
|---|---|---|
| Position | Where the waste is (latitude and longitude) | Latitude between −90 and 90, longitude between −180 and 180 |
| Position accuracy (optional) | How precise the phone's position is, in metres | 0 to 10 000 |
| How the position was found | Phone GPS, or a pin placed by hand on the map | `gps` or `manual_pin` |
| How much waste | A level, not an exact measure | empty, low, moderate, high, overflow |
| What kind of waste | A category | household, plastic, organic, construction, electronic, hazardous, mixed, other |
| Description (optional) | A short note | At most 500 characters |
| When it was seen (optional) | Date and time of the sighting | Not in the future |

The *server* adds the rest (an identifier, the district, who reported it, a status such as "open", and a version number).

## 3. The rules the practice server enforces
1. **Every required piece of information must be present and valid.** If not, the report is refused with a clear message naming the problem field ("error 422").
2. **No unexpected extras.** A report that carries fields the server does not know is refused.
3. **Sending the same report twice must not create two reports** (see section 4).
4. **Two people cannot silently overwrite each other** (see section 5).
5. **Asking for a report that does not exist** gives "not found" (error 404).
6. **If the network is down**, the app is told clearly that no answer came back (status 0).

## 4. Why "the same report twice" matters
Imagine a field agent in a bad network area taps "Send". The phone is not sure it worked, so it tries again. Without protection, the district would see two identical piles of waste and send two trucks.

To prevent that, every report carries a unique **ticket number** (the *idempotency key*). If the server sees a ticket number it already handled, it simply returns the first report again. One ticket, one report, however many times it is sent.

## 5. Why versions matter
Two supervisors open the same report. One changes the waste level and saves. The other, still looking at the old version, then saves a different change. Without protection, the second silently erases the first.

Each report therefore has a **version number**. A change is only accepted if it says which version it is based on. If the version is out of date, the server answers "this report changed since you read it" (error 412), and the person reloads before trying again.

## 6. What about no internet? (planned)
Field agents often work without a connection. The plan: the app saves each report on the phone, and sends it automatically when the connection returns, using the ticket number so nothing is duplicated. This part is **not built yet**; the practice server already supports it by being able to pretend the network is down.

## 7. Design choices, explained simply
- **A single switch point.** The app talks to "a report service", not to the practice server directly. Swapping in the real server later is one change.
- **Same words as the official specification.** All field names and values are copied from the team's two written API specifications, so nobody has to translate.
- **The practice server refuses bad data just like the real one.** Mistakes are found now, not in production.
- **Copies, not originals.** When asked for a report, the practice server hands out a *copy*, like a real server would. (Testing found an early bug where changing the copy also changed the stored report.)
- **No colors in the code.** Map colors live in one shared file, so they can be changed everywhere at once.

## 8. How we know it works
We wrote **42 automatic checks (tests)**. Each one performs an action and confirms the result is the expected one.
- **Everyday checks (13):** creating a report, sending the same one twice, refusing bad data, listing, reading, updating, and failing when the network is down.
- **Edge checks (29):** most errors happen at the edge of what is allowed, just like a speed limit of 50 km/h: 50 is fine, 51 is a fine. So for every limit we test *just inside* (must be accepted) and *just outside* (must be refused). Example: a description of 500 characters is accepted and 501 is refused.

**Coverage** measures how much of the code the tests actually run. Ours is **100 %**: every line and every decision in the practice server is exercised at least once. Before adding the edge checks it was about 96 % of lines and 86 % of decisions; the missing ones were the refusals for position accuracy and position source.

**Results:** 42 checks run, 42 passed, 0 failed.

## 9. What the results do and do not tell us
**They tell us:** the practice server follows the written rules, including at their limits, and a hand-run exploration of 21 limit cases found no mistake.

**They do not tell us:**
- That the *real* server follows the same rules. We must repeat these scenarios against it when it exists.
- That the written specification itself is right.
- That every check is strong: 100 % coverage means "all of it was run", not "all of it was verified".
- Anything about the form on screen, real phones or real networks. Those come later.

**Questions still open for the server team:** what should happen if the same ticket number arrives with a *different* report? May the description be empty? May it be "null"?

## 10. Trying it yourself
A developer runs these in the `frontend/reporter` folder:
```
pnpm install
pnpm test
pnpm test:coverage
```
`pnpm test` runs the 42 checks and shows green ticks. `pnpm test:coverage` prints the coverage table and creates a web page, `coverage/index.html`, that shows line by line what the tests covered.

## 11. Recommendations
**Testers:** use the official values only (lowercase levels, `manual_pin`); check "exactly one report after a retry"; reuse the edge table in the PR; agree the element names (`data-testid`) used by the end-to-end tests.

**Documentation writers:** take values from the two specification files, say clearly what is built and what is planned, and keep everyday-language explanations like sections 4 and 5.

**Other implementers:** server team, confirm the name of the ticket header and what happens when a ticket is reused with different content. Network-client author, report "no answer" as status 0 so the offline queue can react. Form author, send the official field names and no photo inside the report (photos are a separate feature).

## 12. Glossary
- **API:** the agreed way the app and the server talk to each other.
- **Mock API (practice server):** a stand-in for the real server, used for building and testing.
- **Contract / specification:** the written description of what the server accepts and returns.
- **Idempotency key (ticket number):** a unique code that makes repeating a request safe.
- **Version (ETag):** a number showing which edition of a report you are looking at.
- **Error 404 / 412 / 422:** "not found" / "this changed since you read it" / "the data you sent is not valid".
- **Test:** an automatic check that an action gives the expected result.
- **Coverage:** the share of the code that the tests run.
- **Boundary (edge) test:** a test at the exact limit of what is allowed.
- **Offline queue:** a list kept on the phone of reports waiting to be sent.
