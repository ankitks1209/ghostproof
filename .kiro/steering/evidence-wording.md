---
inclusion: always
---

# Evidence wording rules

Use these words in code, documentation, the Frontend and the submission.

**Say**
- "detected by the claimed tests" and "not detected by the claimed tests".
- "requirement-associated mutants". The association comes from the manifest.
- "stability sampling" for baseline repetition.
- "predeclared controlled challenge" for CC-1, always reported apart from generated mutants.
- "recorded evidence" and "live run", never a recorded report presented as a new run.
- "measurements of one deployment on one day", with the date and the revision.
- "target deviation" for a missed design target, and "failed" only when a mandatory acceptance criterion fails. The human decides which it is.
- "integrity check", "change detection", "consistency with the recorded digests".

**Never say or imply**
- That tests are good, correct or complete, or that code is correct or secure.
- Line coverage, branch coverage or any percentage that looks like coverage.
- That a survivor is an equivalent mutant, or that it is a real bug.
- That a hash, a snapshot, CI or a signature proves authenticity or is tamper-proof.
- That requirement association proves requirement specificity.
- That subprocesses are a sandbox. That CORS is authorization.
- That WCAG 2.2 AA is achieved. It is the target.
- That an unmeasured value was measured. Write "not measured" or "pending" and name the missing step.

**Evidence handling**
- Do not edit a measured Report. Do not tune the inventory, filter outcomes or change a fixture to meet a target.
- Keep historical or human-reported observations apart from final-release measurements and label their source.
- Disclose that CC-1 was not a blind experiment wherever its result is presented.
- No illustrative, simulated or placeholder data in the production bundle. No simulated progress. No invented durations.
