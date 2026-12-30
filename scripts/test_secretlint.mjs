import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { after, test } from "node:test";

// Synthetic content only: exercise detection and formatting after major updates
// without storing a credential or scanning an unbounded input.
mkdirSync("build", { recursive: true });
const scratch = mkdtempSync(resolve("build/secretlint-test-"));
after(() => rmSync(scratch, { recursive: true, force: true }));
const clean = join(scratch, "clean.txt");
const finding = join(scratch, "finding.txt");
writeFileSync(clean, "No credentials here.\n");
// Secretlint 15 ignores runs of one character as documentation placeholders.
const payload = "MI" + "az".repeat(59);
writeFileSync(finding, "-----BEGIN " + "PRIVATE KEY-----\n" + payload
  + "\n-----END " + "PRIVATE KEY-----\n");
const scan = (...args) => spawnSync(process.execPath,
  ["node_modules/secretlint/bin/secretlint.js", "--no-gitignore", ...args],
  { encoding: "utf8", timeout: 15000, maxBuffer: 1024 * 1024 });

test("clean content passes", () => {
  const result = scan(clean);
  assert.equal(result.status, 0, result.stderr);
});

for (const format of ["checkstyle", "compact", "github", "jslint-xml", "junit",
  "pretty-error", "stylish", "tap", "unix", "json", "table"]) {
  test(`${format} reports a finding and preserves the failure status`, () => {
    const result = scan(finding, "--format", format);
    assert.equal(result.status, 1, result.stderr);
    assert.ok(result.stdout.length > 0);
    // JSON and pretty-error intentionally include source context. Check the
    // masked diagnostic itself in JSON, and the default console output below.
    if (format === "json") {
      const message = JSON.parse(result.stdout)[0].messages[0];
      assert.equal(message.data.KEY.includes(payload), false);
    }
    if (format === "stylish") {
      assert.equal(result.stdout.includes(payload), false);
    }
  });
}

test("YAML configuration loads with the updated parser", () => {
  const config = join(scratch, ".secretlintrc.yml");
  writeFileSync(config, "rules:\n  - id: '@secretlint/secretlint-rule-preset-recommend'\n");
  const result = scan(finding, "--secretlintrc", config, "--format", "json");
  assert.equal(result.status, 1, result.stderr);
  assert.equal(JSON.parse(result.stdout)[0].messages[0].messageId, "PrivateKey");
});

test("malformed configuration remains a fatal error", () => {
  const config = join(scratch, "invalid.yml");
  writeFileSync(config, "rules: [\n");
  const result = scan(clean, "--secretlintrc", config);
  assert.equal(result.status, 2, result.stderr);
});

for (const [extension, content] of [
  ["cjs", "module.exports = { rules: [{ id: '@secretlint/secretlint-rule-preset-recommend' }] };\n"],
  ["mjs", "export default { rules: [{ id: '@secretlint/secretlint-rule-preset-recommend' }] };\n"],
  ["ts", "const config: { rules: { id: string }[] } = { rules: [{ id: '@secretlint/secretlint-rule-preset-recommend' }] };\nexport default config;\n"],
]) {
  test(`${extension} configuration loads through the scanner`, () => {
    const config = join(scratch, `config.${extension}`);
    writeFileSync(config, content);
    const result = scan(finding, "--secretlintrc", config, "--format", "json");
    assert.equal(result.status, 1, result.stderr);
    assert.equal(JSON.parse(result.stdout)[0].messages[0].messageId, "PrivateKey");
  });
}

test("malformed JSON is rejected by the scanner", () => {
  const config = join(scratch, "invalid.json");
  writeFileSync(config, '{"rules": [}');
  const result = scan(clean, "--secretlintrc", config);
  assert.equal(result.status, 2, result.stderr);
  assert.match(result.stderr, /JSON|Unexpected|Expected/i);
});

test("the bundled preset works without an installed rule package", () => {
  const result = scan(finding, "--format", "json");
  assert.equal(result.status, 1, result.stderr);
  const [message] = JSON.parse(result.stdout)[0].messages;
  assert.equal(message.ruleId, "@secretlint/secretlint-rule-privatekey");
  assert.equal(message.messageId, "PrivateKey");
});

test("unknown rules are configuration errors, even on clean files", () => {
  const config = join(scratch, "unknown.json");
  writeFileSync(config, JSON.stringify({ rules: [{ id: "missing-fixture-rule" }] }));
  const result = scan(clean, "--secretlintrc", config);
  assert.equal(result.status, 2, result.stderr);
  assert.match(result.stderr, /missing-fixture-rule/);
});
