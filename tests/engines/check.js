// Full-match checker for JavaScript. Input: lines of base64(pattern-literal) TAB base64(text).
// Output: one line per input: 1 (matches), 0 (no match) or E:<error>.
"use strict";
const fs = require("fs");
const decode = (b64) => Buffer.from(b64, "base64").toString("utf8");
const cache = new Map();
const out = [];
for (const line of fs.readFileSync(process.argv[2], "utf8").split("\n")) {
  if (!line) continue;
  const [p, s] = line.split("\t").map(decode);
  let re = cache.get(p);
  if (re === undefined) {
    try {
      const m = /^\/([\s\S]*)\/([a-z]*)$/.exec(p);
      re = new RegExp("(?<![\\s\\S])(?:" + m[1] + ")(?![\\s\\S])", m[2]);
    } catch (e) {
      re = "E:" + String(e.message).split("\n")[0];
    }
    cache.set(p, re);
  }
  out.push(typeof re === "string" ? re : re.test(s) ? "1" : "0");
}
process.stdout.write(out.join("\n") + "\n");
