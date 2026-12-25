// The browser tools must give exactly the answers the Python tools give.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import test from "node:test";
import { Toolbox, WALKTHROUGHS, grade, walkthroughBackend } from "../web/copilot.js";

const root = new URL("..", import.meta.url);
const initSqlJs = createRequire(import.meta.url)("../web/vendor/sql-wasm-inline.js");
const data = JSON.parse(readFileSync(new URL("web/data.json", root)));
const SQL = await initSqlJs();

test("same answers as Python", () => {
  const calls = JSON.parse(execFileSync("python3", ["-m", "tests.dump_calls"], { cwd: root, maxBuffer: 1e8 }));
  const box = new Toolbox(SQL, data);
  for (const [name, args, expected] of calls) {
    let got;
    try { got = box.run(name, args); } catch (error) { got = { error: error.message }; }
    assert.deepEqual(got, expected, `${name} ${JSON.stringify(args)}`);
  }
});

test("scripted walkthroughs give complete answers that pass the matching test cases", async () => {
  const matching = ["halifax", "bottleneck", "hostile_note", "prepare_action"];
  for (const [i, w] of WALKTHROUGHS.entries()) {
    const box = new Toolbox(SQL, data);
    const events = [];
    await walkthroughBackend(box).ask(w.question, (e) => events.push(e));
    const answer = events.at(-1).text;
    assert.doesNotMatch(answer, /undefined|null|NaN/);
    assert.deepEqual(grade(data.cases.find((c) => c.id === matching[i]), answer, box.proposals), [], answer);
  }
});
