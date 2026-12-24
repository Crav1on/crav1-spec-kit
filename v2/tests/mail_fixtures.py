"""A 15-message sample-org mail thread for the mail parser tests. Invented content, generic names.

Message 9 has no Date header. Several messages carry a signature block, a
sign-off, boilerplate, or quoted history, so the parser has something to drop.
"""

from __future__ import annotations

PERSON_A = "Person A <person.a@sample-org.example>"
PERSON_B = "Person B <person.b@person-b.example>"
PERSON_C = "Person C <person.c@sample-org.example>"

# (from, date header or None, subject, body)
MESSAGES = [
    (PERSON_A, "Mon, 16 Nov 2026 09:02:00 +0100", "Feed window",
     "Hi person B,\n\nThe sample-org feed opens a nightly window from 01:00.\n\nBest regards,\nPerson A\nSample-org\n"),
    (PERSON_B, "Mon, 16 Nov 2026 11:40:00 +0000", "Re: Feed window",
     "The nightly window works for person B.\nWe can send the first file on Tuesday.\n\n"
     "On Mon, 16 Nov 2026 at 09:02, Person A wrote:\n> The sample-org feed opens a nightly window from 01:00.\n"),
    (PERSON_A, "Tue, 17 Nov 2026 08:15:00 +0100", "Re: Feed window",
     "Tuesday is fine. The file name follows the sample-org pattern.\n\n-- \nPerson A | Sample-org data team\n+1 555 0100\n"),
    (PERSON_C, "Tue, 17 Nov 2026 10:30:00 +0100", "Re: Feed window",
     "Thanks!\n\nThe retry count is three before the job raises an alert.\n"),
    (PERSON_B, "Wed, 18 Nov 2026 14:05:00 +0000", "Re: Feed window",
     "The first file arrived late because of a certificate change.\n\n"
     "This email is confidential and may be privileged.\n"),
    (PERSON_A, "Wed, 18 Nov 2026 16:20:00 +0100", "Re: Feed window",
     "The late file is accepted this once.\nPlease send future files before 05:00.\n\nKind regards,\nPerson A\n"),
    (PERSON_B, "Thu, 19 Nov 2026 07:55:00 +0000", "Re: Feed window",
     "Understood, files will arrive before 05:00 from now on.\n\nSent from my iPhone\n"),
    (PERSON_C, "Thu, 19 Nov 2026 09:00:00 +0100", "Re: Feed window",
     "The alert goes to the sample-org support queue, not to a person.\n"),
    (PERSON_A, None, "Re: Feed window",
     "The support queue is staffed on weekdays only.\n"),
    (PERSON_B, "Fri, 20 Nov 2026 12:12:00 +0000", "Re: Feed window",
     "Person B asks who handles a weekend failure.\n\n-----Original Message-----\n"
     "From: Person A\nSent: Thursday, November 19, 2026 9:00 AM\n\nThe support queue is staffed on weekdays only.\n"),
    (PERSON_A, "Mon, 23 Nov 2026 08:45:00 +0100", "Re: Feed window",
     "A weekend failure waits for Monday unless the file is over a day late.\n"),
    (PERSON_C, "Mon, 23 Nov 2026 13:10:00 +0100", "Re: Feed window",
     "Over a day late pages the on-call engineer.\n\nCheers,\nPerson C\n"),
    (PERSON_B, "Tue, 24 Nov 2026 15:57:00 +0000", "Re: Feed window",
     "Person B agrees to the paging rule.\nPlease unsubscribe me from the old distribution list.\n"),
    (PERSON_A, "Tue, 24 Nov 2026 17:30:00 +0100", "Re: Feed window",
     "The old list is closed.\nThe channel is agreed long term.\n\nThanks,\nPerson A\nSample-org data team\n"),
    (PERSON_C, "Wed, 25 Nov 2026 09:05:00 -0500", "Re: Feed window",
     "Sample-org records the agreement in the feed spec this week.\n"),
]

# What the parser must give for each message, in order.
WHENS = [
    "2026-11-16 09:02+01:00",
    "2026-11-16 11:40+00:00",
    "2026-11-17 08:15+01:00",
    "2026-11-17 10:30+01:00",
    "2026-11-18 14:05+00:00",
    "2026-11-18 16:20+01:00",
    "2026-11-19 07:55+00:00",
    "2026-11-19 09:00+01:00",
    None,
    "2026-11-20 12:12+00:00",
    "2026-11-23 08:45+01:00",
    "2026-11-23 13:10+01:00",
    "2026-11-24 15:57+00:00",
    "2026-11-24 17:30+01:00",
    "2026-11-25 09:05-05:00",
]

# Lines the parser must leave out of a message's own words, as signature or boilerplate.
SIGNATURE_LINES = [
    "Best regards,", "Person A | Sample-org data team", "+1 555 0100",
    "Kind regards,", "Sent from my iPhone", "Cheers,", "Person C", "Thanks,", "Sample-org data team",
]
BOILERPLATE_LINES = [
    "This email is confidential and may be privileged.",
    "Please unsubscribe me from the old distribution list.",
]


def thread(newline: str = "\n") -> bytes:
    """The thread as an mbox file, with LF or CRLF line endings."""
    chunks = []
    for number, (sender, date, subject, body) in enumerate(MESSAGES, 1):
        address = sender.split("<", 1)[1].rstrip(">")
        lines = [f"From {address} Mon Nov 16 00:00:{number:02d} 2026", f"From: {sender}"]
        if date:
            lines.append(f"Date: {date}")
        lines.append(f"Subject: {subject}")
        lines.append("")
        chunks.append("\n".join(lines) + "\n" + body + "\n")
    text = "".join(chunks)
    return text.replace("\n", newline).encode("utf-8")
