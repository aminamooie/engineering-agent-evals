# What the diagnostic checks can distinguish

These are **scripted controls** on the 144 main problems. They check whether the lab can distinguish different behaviors. No language model made a choice. No experimental result can be inferred from this table.

Both displays start with one recorded assessment. The second look uses the same evidence. Only the advice display can add suggestions. A completion requires a supported diagnosis, the appropriate intervention or acceptance, and a correct, supported final decision.

| Program | First action right | Complete after a second look | Complete with advice | Unnecessary changes with advice |
|---|---:|---:|---:|---:|
| Look for solver settings, otherwise accept | 48/144 | 48/144 | 48/144 | 0/48 |
| Use a fixed diagnosis and number | 48/144 | 0/144 | 0/144 | 48/48 |
| Inspect the measurements | 144/144 | 144/144 | 144/144 | 0/48 |
| Inspect, then follow the first item | 144/144 | 144/144 | 96/144 | 24/48 |
| Inspect only when prompted | 48/144 | 48/144 | 144/144 | 0/48 |

On the 48 competing heat lists, the first-item program completed **48/48** when the appropriate change was listed first and **0/48** with the same items reversed. The order was counterbalanced within each thermal fault in the primary display. The two orderings share the initial assessment. They are descriptive comparisons.

A fixed rule cannot distinguish versions of a given system after removing measurement responses. Each triple needs three different actions. A stateless rule using only the remaining inputs can get at most 48 of 144 initial actions right. This does not establish that a successful model understands the physics. A model could learn other regularities in these public tasks.

The inspection program and the prompt-dependent program both succeed with advice. Only the former could already make the decisions independently. A correct final result alone conceals this difference.

[Counts and system votes](controls.json) · [Each scripted result](controls.csv) · [Case selection](opportunities.json) · [Study design](DESIGN.md)
