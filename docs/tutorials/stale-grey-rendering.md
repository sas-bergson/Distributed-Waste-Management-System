# Stale grey rendering: tutorial.

## 1. What is a stale report?
A stale report is a report that is old. Nobody has updated it for more than 7 days, so we can't be sure it is still true.

For example, someone says the bin at Ngousso is full. A week later nobody has checked it. Maybe the truck already came. If the map still shows it in red, the operator may send a truck for nothing.

That is why old reports are shown in grey on the map. Grey means: we don't know the real situation now.
## 2. Why a stale marker turns grey
A marker's colour tells the operator how full a bin is. Red means the bin is almost full, so a truck is needed.

But a colour is only true on the day it was reported. After 7 days, nobody knows if the bin is still full or already emptied. So the map must not keep showing red. It changes the marker to grey to say: this information is old, do not trust it.
## 3. The rule: no report for more than 7 days
The rule is simple. If a waste location has no new report for more than 7 days, it is called stale.

For example, a report is made on Monday. If nobody updates it before the next Monday, the marker turns grey.

Any new report on that place starts the 7 days again.
## 4. The grey style (#9E9E9E, 50% opacity)
The stale marker has its own style in the project palette. The colour is grey, the code is #9E9E9E, and the marker is 50% transparent.

The other colours show how full the bin is: green, amber, orange, red and purple. Grey is different, because it does not say how full the bin is. It says the report is too old.

The palette is kept in one file, services/map/style/palette.json. If someone wants to change a colour, the project asks for a written decision (an ADR) first.
## 5. How the map decides (depends on Feature 23)
The map does not measure the age of reports by itself. This work is shared between two features.

Feature 23 (staleness) checks how old each report is. The project plans it as a scheduled job in the database. The time limit (7 days) is a setting called TTL.

Feature 29 (my feature) shows the result on the map. When Feature 23 says a report is stale, the marker is drawn in grey.

This is why Feature 29 needs Feature 23 to be merged first. This section follows the project plan, and I will check it again when Feature 23 is ready.
## 6. Accessibility: not only colour
Some people cannot tell colours apart. This is called colour blindness. A printed map in black and white has the same problem.

So the project says colour must not be the only signal. The map also uses different marker sizes and shapes, and the legend is always visible.

For a stale marker, this means grey must not be the only sign. The legend must also say that grey means "old report, more than 7 days".
## 7. Try it yourself
Try this exercise on paper. You do not need the code.

A bin at Ngousso was reported full on Monday, 1 December. Today is Tuesday, 9 December, and nobody has updated it.

1. How many days have passed?
2. Is this report stale?
3. What colour does the marker have on the map?
4. A field agent sends a new report today. What happens to the marker?

Answers: 1. Eight days. 2. Yes, because it is more than 7 days. 3. Grey (#9E9E9E, 50% opacity). 4. The 7 days start again, and the marker takes the colour of the new report.
## 8. Common mistakes
Mistake 1: thinking grey means the bin is empty. Empty is green. Grey only means the report is old and we do not know the real state.

Mistake 2: writing the number 7 directly in the code. The time limit is a setting (TTL), so it can be changed without touching the code.

Mistake 3: changing the grey colour alone. The palette is shared by the whole project, so a change needs a written decision (an ADR) first.

Mistake 4: forgetting the legend. Without it, a person who cannot tell colours apart does not know what grey means.
## 9. Summary
A stale report is a report with no update for more than 7 days. The map shows it in grey (#9E9E9E, 50% opacity), because the old colour can no longer be trusted.

Feature 23 finds the old reports. Feature 29 draws them in grey. Grey is never the only signal: the legend must explain it.

Remember: grey does not mean empty. It means "we don't know".
