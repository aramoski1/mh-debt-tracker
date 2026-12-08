# Scoreboard

Whether the app is actually getting better. The developer updates it at the end of every cycle: add a dated column, and never overwrite history.

Baseline: Arizona, 2,249 parks, from `docs/AUDIT.md`, October 30, 2026.

## Data (share of Arizona parks)

| Metric | 2026-10-30 | 2026-11-11 | 2026-11-12 | 2026-11-13 | 2026-11-13 walk | 2026-11-13 dossier | 2026-11-13 stage | 2026-11-16 call | 2026-11-16 dossier | 2026-11-16 audit | 2026-12-07 | 2026-12-08 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Owner of record | 34% | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Owner grouped with related entities | not measured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Any loan on record | 13% | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Open loan, reported or document maturity | 2% | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Open loan, estimated maturity | 8% | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Distress signal tied to a park (24 months) | 0% | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Sale comp within 25 miles in 3 years | not measured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Operating figures (rent, occupancy) | 0% | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Park → parcel top-1 match rate (labeled set) | no labeled set | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Maturity estimates: known dates inside p10–p90 | not measured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |

## Product

| Metric | 2026-10-30 | 2026-11-11 | 2026-11-12 | 2026-11-13 | 2026-11-13 walk | 2026-11-13 dossier | 2026-11-13 stage | 2026-11-16 call | 2026-11-16 dossier | 2026-11-16 audit | 2026-12-07 | 2026-12-08 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Highest owner-pressure score on the live list | 50.5 | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Parks scoring 45+ | 5 | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured | not remeasured |
| Core-workflow e2e test | none | none | none | 6 demo tests | 7 demo tests | 8 demo tests | 9 demo tests | 10 demo tests | 11 demo tests | 14 demo tests | 15 demo tests | 16 demo tests |
| Open defects: blocker / major / minor | not tracked | 0 / 0 / 1 | 0 / 0 / 2 | 0 / 0 / 2 | 0 / 2 / 5 | 0 / 2 / 6 | 0 / 1 / 6 | 0 / 1 / 5 | 0 / 0 / 5 | 0 / 0 / 7 | 0 / 0 / 7 | 0 / 0 / 7 |
| Golden parks passing | none yet | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 |
| Items shipped / cut this cycle | — | 1 / 0 | 1 / 0 | 1 / 0 | 1 / 0 | 1 / 0 | 1 / 0 | 1 / 0 | 1 / 0 | 4 / 0 | 1 / 1 | 1 / 1 |

The minor on 2026-11-11 is a dev-server hydration warning on the nav link. It did not blank a number.

The second minor, found 2026-11-12: a park row with no name still cannot be stored, because `parks.name` is not null, and that row still rolls back the open batch. Coverage figures were not remeasured.

On 2026-11-13 the core-workflow check is `npm run e2e`: six demo tests, with the clock pinned to 2026-11-12. Coverage was not remeasured.

The same day's walk found two majors that are still open: the owner dossier prints a blank balance as $0 and hides another park with the same recorded name, and a park with no deal shows Stage = Target. The call-line major is fixed. The five minors are the nameless-park load, the nav hydration warning, a rate-shock cell when the coupon is estimated, a fit total that includes an unscored distance, and a rent notebook that does not say it is not that park's rent. `/freshness` was marked cut and was not removed.

The dossier column closes the blank-balance major. A blank stays an em dash, and a same recorded name is listed without being added to the record. Two majors remain: a park with no deal still shows Stage = Target, and the dossier still prints "Next maturity" with no basis. The sixth minor is the call line saying "documented" for a reported maturity on Silver Spur Manufactured Home Community. Coverage was not remeasured.

The stage column closes the Target default. A park with no saved stage says "Not in the pipeline," and a next-action date does not create a deal. One major remains: the dossier still prints "Next maturity" with no basis. The six minors are unchanged. Coverage was not remeasured.

The call column closes the documented word on a reported date. Silver Spur Manufactured Home Community says "reported to come due." A document date still says "documented through." One major remains: the dossier still prints "Next maturity" with no basis. Five minors remain. Coverage was not remeasured.

The second dossier column closes that major. Next maturity is only a month still ahead, and the line names Reported, From document, or Estimated. A passed date stays under Passed. No majors remain. The five minors are unchanged. Coverage was not remeasured.

The audit column closes the park tile that called a passed month next, the call line that was only a hold phrase, the filing row that said Linked, and the community-bank notes tagged cmbs. The demo check is 14 tests. No majors remain. Seven minors: the five from the dossier column, plus help text that does not match the screens, and onboarding step 1 pointing at a paste box Portfolio does not have. Coverage was not remeasured.

The 2026-12-07 column removes the This week page. The demo check is 15 tests. No majors remain. The seven minors are unchanged. Coverage was not remeasured.

The 2026-12-08 column removes the freshness log. The demo check is 16 tests. No majors remain. The seven minors are unchanged. Coverage was not remeasured.
