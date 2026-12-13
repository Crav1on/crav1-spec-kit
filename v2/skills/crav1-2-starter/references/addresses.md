# Addresses

**IP addresses** are kept by default and follow the project's allow list and redact list. They are checked only in text the yes writes or quotes. Never shown: loopback, link-local, documentation ranges, and an address on the allow list. Private addresses are kept and not shown. A redact-list address is removed whole, its `/24` with it, without a question. The preview lists each public address on neither list under `Check these addresses`, as `A1`, `A2` with its places and the exact range. Answer in `answers`, in the same reply as the yes: `keep once` (kept, shown again next run), `allow address`, `allow range <range>` (the range shown), or `redact` (removed now and added to the redact list). No answer keeps it. Only the yes adds to the lists, after every other check; a preview, `change` or `stop` leaves them as they were.

When unsure whether an address points at a person or a customer, answer `keep once` and say so to the owner; it is shown again next run.

To view, add or remove entries later, run `ip-list list`, `ip-list add allow <address>`, `ip-list add redact <address>`, `ip-list add allow range <address>`, `ip-list add redact range <address>`, `ip-list remove allow <entry>` or `ip-list remove redact <entry>`. Never edit `crav1-kit-settings.json` by hand.
