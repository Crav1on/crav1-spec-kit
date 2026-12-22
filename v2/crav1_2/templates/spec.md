# Change title

## Problem

Who hurts, and what happens today?

## Goals

-

## Non-goals

-

## Users and journeys

1.

## Acceptance checks

<!-- Behaviour checks are scenarios with a stable id: ### AC1: name, then Given, When, Then (And, But continue a step). Keywords stay English, even when the rest of this spec is in another language. Data variations: one scenario, steps name a <column>, then an Examples table. MUST rules and non-functional limits stay plain bullets. No test framework is assumed; a scenario is plain spec text. -->

- The service MUST NOT store a password in plain text.
- The start page loads within 2 seconds for 9 of 10 sign-ins.

### AC1: A person signs in with a work account
Given a work account for person A
When person A signs in
Then the start page shows person A's name

### AC2: A blocked account sees why
Given a work account that is <state>
When person A signs in
Then the page says "<message>"

Examples:
| state | message |
| --- | --- |
| locked | Your account is locked |
| expired | Your password has expired |

## Steps

<!-- One line per step, each with a stable id and its outcome in one line: - S1: the outcome. split-steps writes them; a plan groups its tasks by the step ids. -->

## Constraints

-

<!-- Open questions, approvals, branches, pull requests and claims are not written here: they live in the events log and show in the generated status.md. This file holds intent only. -->
Status: [status.md](status.md) (generated: branches, pull requests, open questions, approvals, claims)
