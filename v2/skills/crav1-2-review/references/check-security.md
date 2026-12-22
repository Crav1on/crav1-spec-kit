# check-security

`/crav1-2-review check-security [<target>]` reviews the trust, data and attack surface of the system notes, a 2.0 spec, a design topic or a change. Follow `references/run.md` with the word `check-security`. Engine: `critique target|packet|record check-security`.

The reviewer is the agent `crav1-2-security-review-agent`. It reads only its packet and:

- reads trust, data and attack surface only, and code only where it is a security decision; it does not scan a repo for vulnerabilities;
- says what is wrong and, in plain words, what would show the risk is gone;
- writes no exploit steps, payloads, attack procedures or request samples;
- returns no findings when nothing it read supports a risk.

Kept security findings are listed on the generated page `crav1/sot/system/security.md`, open first, then closed, each with its handle, severity, target and day. The engine rebuilds it after every record, strike and bring-back. Do not edit it to close a finding: a kept security finding closes only through the shared close-check (2.0.0-alpha.38), once it is both verified and merged. No word of this skill closes one.

Options: `strike` (`references/run.md`), `bring-back` and `keep-review`.
