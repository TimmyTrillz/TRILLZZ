# Task Queue

Each queued task is a JSON file. A worker may act only on a task with:

- a named project owner;
- a bounded, evidence-producing objective;
- immutable acceptance gates;
- an explicit evidence destination;
- no request for live trading or spending.

Completed tasks write a result file to `evidence/` and move here to `completed/`. The reviewer then writes either a new task, a rejection, a validation request, or a human escalation.
