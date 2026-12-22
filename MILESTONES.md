# ErrorBuddy milestones

Baseline: [SRS 1.1](ErrorBuddy-SRS.md). Each milestone builds on the last. Run the
cumulative suite, commit the tested changes, then push before beginning the next.

| Milestone | Deliverable | Verification |
| --- | --- | --- |
| 0.1 | Import-safe package, manual reports, main-thread hook, ERR-01/02/07 and generic fallback | AT-02, AT-03, hook recovery in AT-12 |
| 0.2 | ERR-03–06/08/09, bounded source and spelling analysis, safe rendering and privacy controls | AT-06–13 for runtime reports |
| 0.3 | File runner, ERR-10, syntax and runtime locations, exit and stream behavior | AT-04–08 and subprocess checks |
| 0.4 | Database and infrastructure catalog, independent schema v1 production classifier | AT-15–19 including concurrency and recovery isolation |
| 1.0 | Offline wheel, examples, documentation, benchmarks and platform CI | AT-01–19, recorded evidence and section 10.3 release review |

Keep public distribution separate from implementation. Record outstanding matrix
runs, benchmark results and maintainer decisions in release evidence.
