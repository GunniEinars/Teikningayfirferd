// Review/Results execution-status projection regression tests.
//
// These exercise the exact production mapper (`src/review_status.ts`) used by
// the Results header, summary card, coverage note and mode note. The extraction
// run status is intentionally `completed` in the failure/stop/pause cases so a
// regression that prefers it is caught.

import assert from "node:assert/strict";
import {
  contractExecutionStatus,
  isTerminalReviewStatus,
} from "../src/review_status.ts";

const completedRun = { status: "completed" };
const cases = [
  {
    name: "complete execution with full engineering coverage",
    contract: {
      run: completedRun,
      analysis_mode: {
        mode: "v2_engineering",
        v2: { execution_status: "completed", durable_status: "completed", engineering_complete: true },
      },
    },
    expected: "completed",
    terminal: true,
  },
  {
    name: "successful execution with open mandatory questions",
    contract: {
      run: completedRun,
      analysis_mode: {
        mode: "v2_engineering",
        v2: { execution_status: "completed", durable_status: "insufficient", engineering_complete: false },
      },
    },
    expected: "completed_with_failures",
    terminal: true,
  },
  {
    name: "V2 execution failure wins over extraction completed",
    contract: {
      run: completedRun,
      analysis_mode: {
        mode: "v2_engineering",
        v2: { execution_status: "failed", durable_status: "error", engineering_complete: false },
      },
    },
    expected: "failed",
    terminal: false,
  },
  {
    name: "user stop",
    contract: {
      run: completedRun,
      analysis_mode: {
        mode: "v2_engineering",
        v2: { execution_status: "stopped", durable_status: "stopped", engineering_complete: false },
      },
    },
    expected: "stopped",
    terminal: false,
  },
  {
    name: "operator-interrupted run",
    contract: {
      run: completedRun,
      analysis_mode: {
        mode: "v2_engineering",
        v2: { execution_status: "running", durable_status: "interrupted", engineering_complete: false },
      },
    },
    expected: "interrupted",
    terminal: false,
  },
  {
    name: "interrupted/resumable run",
    contract: {
      run: completedRun,
      analysis_mode: {
        mode: "v2_engineering",
        v2: { execution_status: "running", durable_status: "running", engineering_complete: false },
      },
    },
    expected: "running",
    terminal: false,
  },
  {
    name: "durable failure wins even without a mode record",
    contract: {
      run: completedRun,
      analysis_mode: {
        mode: "v2_engineering",
        v2: { execution_status: null, durable_status: "error", engineering_complete: false },
      },
    },
    expected: "failed",
    terminal: false,
  },
  {
    name: "plain run failure is not softened into an engineering-coverage warning",
    contract: {
      run: { status: "failed" },
      analysis_mode: {
        mode: "v2_engineering",
        v2: { execution_status: null, durable_status: null, engineering_complete: false },
      },
    },
    expected: "failed",
    terminal: false,
  },
];

for (const test of cases) {
  const result = contractExecutionStatus(test.contract);
  assert.equal(result, test.expected, test.name);
  assert.equal(isTerminalReviewStatus(result), test.terminal, `${test.name}: terminal`);
}

// A plain V1/extraction run is not reinterpreted as a V2 engineering result.
assert.equal(contractExecutionStatus({ run: completedRun }), "completed");
assert.equal(
  contractExecutionStatus({
    run: { status: "running" },
    analysis_mode: null,
  }),
  "running",
);

console.log(`Review execution status OK: ${cases.length} scenarios.`);
