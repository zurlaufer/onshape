# Plan: publishing the copilot as a public Onshape App Store app

**Status: stopped at Phase 0 (2026-12-17).** Onshape answered question 1 with no: an
MCP-type connected app will not be allowed in the store, because it would bypass the API
limits. EDU accounts get no call increases or sandboxes. See STATUS.md.

Written 2026-12-09, after the account's annual API allocation ran out
(FINDINGS 2026-12-03). The decision to go this way is the user's; this is the
plan for it, and the questions to settle before any code is written.

## Why

Onshape meters every successful API call against an annual allocation:
2,500 a year on Free, Standard and EDU Student, and 2,500 for a whole EDU
Educator classroom, which is what FIRST teams get free. The copilot spends
about 160 requests in a working session, so 2,500 is about 15 sessions a
year (30 after the 2026-12-09 savings). No plan covers a team's use.

One exemption removes the ceiling instead of raising it. From Onshape's
limits page (https://onshape-public.github.io/docs/auth/limits), these calls
do **not** count:

> Calls made with OAuth2 via applications that are publicly available in the
> Onshape App Store

Calls by a *private* OAuth app still count, against the app owner's
allocation. So the exemption starts on the day the app is public, and not
before.

## What changes, and what does not

**Changes: how the copilot signs in.** Today the server holds one API key
pair in `.env` and signs every request with HMAC (`src/api/onshape_client.py`).
An App Store app must use OAuth2 ("All applications must authenticate with
OAuth2 to be approved in the Onshape App Store"). With OAuth, each user
approves the app once in their own Onshape account, and the server sends that
user's token instead of a signature.

**Does not change: what the copilot does.**
- **The tools, checks and traps are the same.** The physics, the probes, the
  write-then-verify path and the shop rules all stay.
- **`robot.toml` stays the write boundary,** enforced in the client. OAuth
  adds a second one: a user's token can only reach what that user can open
  in Onshape.
- **Scopes stay Read and Write.** Delete is never requested (CLAUDE.md).

**Gained besides the ceiling:**
- **No shared secret in a file.** Each student signs in as themselves.
- **Writes carry the student's own name** in Onshape's history, not one
  shared key owner's.

## Architecture: a local desktop app first

Onshape supports installed apps explicitly: a redirect to
`http://localhost:<port>` may be registered, and "if the application can
listen on the registered port and behave as a simple web server for the
redirect URL, it can retrieve the code"
(https://onshape-public.github.io/docs/auth/oauth). The copilot is already a
local process, so it can stay one:

1. **First use:** the server sees no token and opens the browser at Onshape's
   authorize page.
2. **Approval:** the user approves. Onshape redirects to `localhost` with a
   code, which the server exchanges for an access token and a refresh token.
3. **Storage:** the tokens are kept in the operating system's credential
   store, not in the repo. A refresh token is "valid for the lifetime of the
   user's grant", so this happens once per user.
4. **Every request** carries `Authorization: Bearer <token>`. On a 401 the
   server refreshes once and retries.

A hosted server (remote MCP) is the alternative. It would need hosting,
server-side token storage for every team member, and its own security
review. Not now.

## The open questions, asked before code

These decide whether the plan works at all. Ask Onshape's Developer Relations
team (onshape-developer-relations@ptc.com) and api-support@onshape.com.

1. **Eligibility.** Is a free educational tool that runs locally and is used
   through an AI assistant (Claude Code, over MCP) eligible for the public
   App Store? Is there an app type for it?
2. **The client secret.** Onshape's token exchange takes a client secret. An
   app installed on students' computers cannot keep one secret. How do they
   want a desktop app to handle it? Is PKCE supported?
3. **Developer access.** Can an EDU or free account get a developer license
   (form: https://www.onshape.com/en/app-integrations/build-an-integration)?
   Is there an allocation for building and testing? A private app's calls
   count, and the main account is at 402.
4. **A free app.** Is there a fee or revenue share for a free app, and what
   support level do they expect from a student team?
5. **The current account.** When does its allocation renew?

An email to first@ptc.com, the FIRST program contact, was considered and
dropped by the user (2026-12-17): Developer Relations is the right place.

## Phases

Each phase ends with something checked, not with code written.

**0. Answers (no code).** Send the questions above.
- **Done when:** eligibility and the client-secret approach are answered.
- **If the answer to 1 is no,** the plan stops here, and the fallback is
  the 2026-12-09 savings (the user decided not to buy calls, 2026-12-21).

**1. OAuth in the client, offline.**
- An auth strategy beside the HMAC signer, chosen by configuration. API-key
  mode stays for development and tests.
- Token storage, refresh on 401, and the localhost listener.
- Tests with a fake authorize/token server, the way `respx` fakes Onshape
  today.
- **Done when:** the suite passes in both modes. No live call needed.

**2. A private OAuth app, live.**
- Register the app (redirect `http://localhost:<port>`, scopes Read and
  Write) under the developer's own account. The developer is a graduate of
  the team, building this independently (2026-12-09), so the app is theirs.
  Teams are its users, including the developer's former team.
- One sign-in, then a short live script: read, probe, one write into scratch,
  read back. Every call here counts against the owner, so it is a script of a
  few dozen requests, not sessions.
- **Done when:** the write and its read-back match the API-key path.

**3. Store entry and beta.**
- Store entry: description, screenshots, a support contact (an email, or the
  repo's issues), and a short install guide in Hebrew and English.
- Beta with at least 5 testers, as Onshape recommends: students from FRC
  teams, the developer's former team among them, each signing in with their
  own account. Each beta session is reviewed with
  `session-review`, as now.
- **Done when:** 5 testers have each completed a real task, and FINDINGS has
  the results.

**4. Agreement, QA, publish.**
- Sign the developer agreement (from Developer Relations).
- Submit for Onshape's testing: "expect up to a week". The outcome is
  approved, approved with feedback, or changes required.
- Set up the support channel with them, then publish.
- **Done when:** the app is public, and a request from it no longer appears
  in the owner's usage under My Account > Developer. This is the measurement
  that the exemption applies.

**5. Keep it alive.**
- "Failure to respond to customer tickets in a reasonable time will result in
  your app being removed." The support inbox is the developer's. Being one
  person is the risk to plan for: say in the store entry how long a reply
  may take.

## Risks

- **Not eligible.** The store may not take a tool whose interface is an AI
  assistant. Phase 0 exists to find this out first.
- **The client secret.** If Onshape requires a confidential client, a small
  hosted token-exchange service becomes necessary. That means hosting, and a
  security review of its own.
- **Public means public.** Anyone on Onshape could install it. Writes still
  need a `robot.toml` that lists the document. A stranger's install writes
  nowhere until they make their own, but the README must say so plainly.
- **Support is a commitment,** and it rests on one developer.
- **The timeline is Onshape's.** Phases 0 and 4 wait on them.
