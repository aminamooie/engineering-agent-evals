# Which comparison runs next?

The first laser-flash study and its results stay fixed. There are three different
questions left. Each needs its own comparison and spending decision.

| Priority | Change one thing | What would settle the question here? |
|---|---|---|
| 1A. Can warnings improve decisions? | Show or hide suggestions on exactly the same readings. | One fresh model session per side on 64 paired cases in two domains. Require a correct decision with current evidence or a justified deferral. [Design](../recovery/DESIGN.md) · [Operating instructions](../recovery/STUDY.md) |
| 1B. Can recommendations change an independent diagnosis? | First save the same unaided assessment for both branches. Compare advice with a second look, allowing one change. | Check the numerical observation, actual intervention, evidence and decision across 48 new systems. Reverse competing thermal recommendations as a separate diagnostic. [Design](../study1b/DESIGN.md) · [Procedure](../study1b/OPERATIONS.md) |
| 2. Are the engineering tools worth building? | Give the same Opus model the study's tools or a general Python environment. | Two fresh attempts per side on 40 flash records. Check the answer separately from the work. A reviewer also reads potentially successful Python scripts without seeing their grades. [Protocol and runner](general.py) · [Checks](evidence.py) |
| 3. Is a cheaper model sufficient? | Run the original two tool versions with Haiku and Sonnet. | Compare each model with the fixed Opus record. This design can detect a shortfall. Matching a perfect score does not establish equivalence. [Design and runner](models.py) |

The first study used two versions of the same engineering tools. It never gave
a general Python agent these tasks. The general comparison changes the entire
environment. Experiments 1A and 1B isolate suggestions under different rules.

## The already completed pilot

The historical queue ran Haiku, Sonnet, then the Python comparison. Four
Haiku pilot runs preceded the new order. The main runs had not started.
This is the decision point at which amendment 59 permits a change of queue.
There is no switch after seeing main results.

Experiments 1A and 1B have separate journals. Run 1A first, followed by 1B.
Keep both studies separate from the three earlier batches. Finish or explicitly
set aside one study before using the same funding pool for another. No shared
provider balance can be inferred from the local files. The queue choice below
applies only to the earlier Python and cheaper-model batches.

## One deliberate change of queue

These commands are for the single designated working copy holding the prior
pilot under `runs/models`. They cannot start a model. A fresh clone will
refuse the selection because it lacks the private pilot. The original order
remains the default. Never run the old code against a selected queue.

```bash
python -m followup.models status
python -m followup.models python-first
```

The second command is read-only. It checks the registered code, original
funding record, admissions, journal, four reports, tool logs, messages and
human review table. It refuses any later stage or funding row. If the operator
has chosen this order, the following command records the choice once.

```bash
python -m followup.models python-first --select
python -m followup.models status
```

This adds one private file, `runs/models/PYTHON_FIRST.json`. It binds the
pilot record to the queue. It contains no authorization to spend. Subsequent
stage starts also record the selection. A changed record or a lost selection
after the next start stops execution and reporting. The check detects accidental
changes. It does not authenticate the operator.

1. General comparison pilot and main. Run Python only after the registered
   disposable environment passes its isolation checks. Treat a pending review
   as pending, even when the numeric checks pass.
2. Haiku main, retaining the prior pilot and every prior charge.
3. Sonnet pilot and main.

Each stage still requires the operator's authorization, a separate billing
check and an approved cap. A later batch needs a completed or formally stopped
earlier batch and its closing reading. The already recorded Haiku pilot is
never charged again. Its Console change is omitted from the generated spending
table because other experiments may intervene before the next reading.
Read the earlier closeout separately. A stopped or incomplete experiment stays
descriptive. The model comparison retains its original two-test adjustment.

## After an interruption

Use the read-only status command first. Preserve the complete folder, outstanding
reservations and the saved review. Amendment 58 fixes a restart error that could
make the pilot projection include subsequent main charges. The cost check still
uses the entire ledger. Never regenerate a pilot just to pass an inconsistent
record. The [tests](test_order.py) exercise the transition and its refusal paths
with fake requests only.

[Protocol history](../prereg/AMENDMENTS.md) · [Back to the lab](../recovery/README.md)
