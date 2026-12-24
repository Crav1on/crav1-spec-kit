"""The sample names the 2.0 tests use (2.0.0-alpha.48, 1.4). Every test name, label, address and git identity is
synthetic and comes from this list; ``test_samples.py`` fails on a git user name a test sets that is not here, and on
the old labels the sample-name pass replaced. ``CONTRIBUTING.md`` (Sample names) carries the same list.
"""

from __future__ import annotations

# The organisation, repository and domain labels.
ORG = "sample-org"
REPO = "sample-repo"
DOMAIN = "example.com"
# People in test text, and the placeholder names the intake refuses as a git identity.
PERSON_A = "person A"
PERSON_B = "person B"
# The documentation address (RFC 5737); a block in a test comes from the same documentation ranges.
ADDRESS = "203.0.113.7"
# The one git user name a test sets for a real identity: neutral, not a person's name, and not a placeholder the
# intake refuses (crav1_2.intake.is_placeholder_name).
GIT_USER = "tester"
GIT_EMAIL = "tester@example.com"
# The one redaction-test domain: not an example domain (example domains are never redacted), with a neutral local part.
REDACTION_DOMAIN = "sample-org.se"
REDACTION_MAIL = f"contact@{REDACTION_DOMAIN}"

SAMPLES = (ORG, REPO, DOMAIN, PERSON_A, PERSON_B, ADDRESS, GIT_USER, REDACTION_DOMAIN)
# The git user names a test may set: the one real-looking identity, and the placeholders that test the refusal.
# A test that needs a second real identity (the git user equal to a mail's sender) uses the organisation label.
GIT_USERS = (GIT_USER, ORG, PERSON_A, PERSON_B)
