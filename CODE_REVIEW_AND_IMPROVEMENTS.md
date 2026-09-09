# SSB Connect — Code Review and Improvement Plan

Review date: 8 September 2026  
Status: Remediation in progress. See the implementation log below; findings describe the original review baseline unless marked fixed.

## Implementation log

### Step 6 — Supabase PostgreSQL migration implementation (9 September 2026)

- Added transactional Django SQL models and storage for feed posts, comments,
  likes, and bookmarks while preserving the existing 24-character API IDs.
- Added checksummed, read-only Mongo export plus dry-run, apply, and independent
  verification modes. Imports reject corrupt snapshots, orphan comments,
  duplicate IDs, target conflicts, and unexpected target rows without overwriting.
- Added Supabase Session-pooler settings, a private `ssb_connect` schema outside
  the Supabase Data API, deployment startup wiring, and a rollback runbook.
- Validation: 66 backend tests and 8 frontend tests pass; TypeScript, ESLint,
  migration drift, Django checks, Python compilation, and the production build pass.
- Supabase PostgreSQL 17.6 is connected through its TLS Session pooler. The private
  schema and migrations are applied, and 1,389 relational source rows across 30
  tables match the target counts. Mongo feed import remains pending because the
  configured Atlas SRV hostname fails DNS resolution; the old source was not deleted.

### Step 5 — Profile privacy, core journeys, and quality gates (8 September 2026)

This entry supersedes the original validation table and earlier “Next” notes. The original findings below remain as review history. The app is not yet verified as production ready.

| Finding | Current implementation and evidence |
| --- | --- |
| 6 | Profile list, lookup and connection discovery enforce public/friends-only/owner visibility. Non-owner responses use an allowlist and omit exact coordinates and private preferences. Settings now saves the actual friends-only preference. API regression tests pass. |
| 7 | Removed the shared JSON content header so Axios preserves FormData. Regression tests exercise the actual Axios transform for PPDT/TAT uploads. Real browser-to-provider upload remains a staging check. |
| 8–9 | Startup restores expired access using refresh; concurrent refreshes share one promise, with Web Locks coordinating supported browsers across tabs. Network failures retain credentials, rejected refreshes clear them, and logout during an in-flight request cannot restore the old session. StrictMode and concurrency tests pass. Cross-tab browser coverage remains open. |
| 10 | Event host ownership is recognized for edits/deletion; host success and outsider denial are tested. |
| 11–12 | Email edits reset verification, signed verification links bind to the email, and registration applies Django password validators. Old-address token rejection and weak-password tests pass. Actual email delivery remains unverified. |
| 13 | Like membership and count now update in one MongoDB aggregation pipeline, returning the resulting document. Live MongoDB concurrency validation is still required; toggles remain retry-sensitive. |
| 14–15 | Missing/inaccessible posts and foreign reply parents are rejected; deletion uses the stored comment's post. These authorization fixes are tested. Multi-document comment/counter writes and deletion races remain open. |
| 16 | Post edits use serializer validation; group changes are rejected, body/comment lengths are bounded, and malformed/out-of-range pagination returns 400. Invalid-input tests assert that no storage write occurs. |
| 17–19 | RSVP choices and chronology are validated; unsupported generic RSVP creation returns 405. Fitness routes enforce coordinate, finite-number and size limits. Valid zero-distance runs are allowed. API tests pass. |
| 20 | REST message creation broadcasts durable message IDs after commit. Browser sockets no longer author delivery events. Client reconnect refreshes authentication and loads missed history; incoming messages are deduplicated. Server broadcast and delayed-history frontend tests pass. Redis failure still requires an outbox/retry strategy for guaranteed live delivery; persisted messages remain available through REST. |
| 21 | Conversation changes cancel history/profile/socket callbacks; send, pagination and clear completions check the active conversation. Clearing one thread while switching to another is covered by a frontend regression test. |
| 22 | Both history routes respect per-user clear timestamps. Conversation history is bounded to 100 messages with a before-ID cursor and X-Has-More header, and read receipts are bulk inserted and prefetched. Backend pagination/clear tests pass. |
| 23 | WebSockets reject malformed JSON, binary/oversized input and unsupported client events; active membership is rechecked before delivery. Malformed-input test passes. Real proxy disconnect/reconnect testing remains open. |

Additional improvements completed:

- TypeScript and lint errors were corrected, shared API errors and evaluation types added, and frontend regression tests introduced. CI now runs typecheck, lint, tests, build, dependency audit, Django checks and migration drift detection.
- Compatible dependency updates resolved the npm audit findings; the final audit reports zero known vulnerabilities. This does not cover Python dependencies or establish future vulnerability status.
- Routes now load lazily, with an application error boundary and authenticated not-found route. Main JS fell from approximately 1,086 kB to 345 kB (112 kB gzip); the build no longer warns about a large chunk. Mobile load performance is not yet measured.
- AI inputs now have text/batch/history limits, per-user throttling, provider timeout, actual image-format validation and size limits. Core story/batch output fields are validated, and provider exceptions are logged server-side with a sanitized 503 response. Complete schemas for every optional/model response field and distributed quotas remain follow-ups.
- Model IDs are configurable through GROQ_TEXT_MODEL and GROQ_VISION_MODEL. The previous IDs were checked against [Groq deprecations](https://console.groq.com/docs/deprecations); the selected vision replacement is a preview model according to [Groq's model catalog](https://console.groq.com/docs/models). No paid/live inference was performed. Evaluate representative images and text before enabling it for production.
- MongoDB indexes moved out of normal app startup into `python backend/manage.py ensure_feed_indexes`; the container entrypoint runs it before serving. Static collection uses dedicated build-only settings, and production allowed hosts use explicit hostnames.

Validation at this step: **53 backend tests and 8 frontend tests passed**, TypeScript and ESLint passed, production build passed, migration drift check reported no changes, and npm audit reported zero vulnerabilities. Backend tests use isolated SQLite and mocked MongoDB/provider calls; WebSocket tests use an in-memory channel layer. Frontend tests use jsdom, not a real browser. Local Node is 22; declared/CI runtime is Node 24 and its clean CI run is still pending.

Remaining release work, in order:

1. Make comment creation/deletion and counters atomic or add reconciliation with fault tests. Verify reaction concurrency on a disposable real MongoDB database; add explicit idempotent write semantics before automatic retries.
2. Complete chat delivery recovery, real Redis/proxy/browser tests, and query-budget/load checks. Review clear-history races across tabs, edit/delete synchronization, and long offline gaps exceeding one history page.
3. Complete production runtime dependency validation (including Redis), dependency-aware readiness, shared throttling, Python vulnerability audit, backup/restore and rollback drills. No deployed infrastructure has been changed or verified.
4. Exercise staging registration/login/reset/verification, media uploads, AI output quality, privacy, keyboard/accessibility, and mobile GPS/background/recovery flows. Finish inactive UI controls and moderation/blocking behavior before presenting them as available features.
5. **Last: Supabase migration**, as requested. Credentials, source-data inventory and a tested backup/rollback plan are needed at that stage; it remains deferred.

### Step 4 — Private bookmark activity (8 September 2026)

- **Finding 5 fixed:** feed lists, post details, creation responses, and PUT/PATCH responses now use an explicit PostSerializer schema. Raw `saved_by`, `likes`, and undeclared internal document fields are excluded.
- Responses include `is_saved` and `is_liked` for the authenticated viewer only; both are false for anonymous requests or absent reaction arrays. Aggregate like counts remain public. Stored reactions are unchanged.
- Feed rendering and toggle updates now use these booleans, removing its dependency on other users' activity lists. Deploy the updated frontend and backend together because this changes the post response contract.
- **Validation:** all 32 backend tests passed (22 social, 10 groups). New tests cover anonymous, owner, and other-user responses across list/detail/create/update routes, preservation of public content/counts, and missing legacy arrays. Production build passed with the existing chunk-size warning; `git diff --check` passed. Browser interactions and live database behavior were not tested.
- **Next:** finding 6, friends-only profile visibility and separation of public profile fields from private preferences. Supabase remains the last backlog item.

### Step 3 — Private-group content authorization (8 September 2026)

- **Finding 4 fixed for social API routes:** a shared group policy now guards post details, updates/deletes, comment reads/creation/deletion, likes, and bookmarks. Private groups require current membership; publishing posts/comments into any group requires membership. Public and ungrouped content remains readable.
- Feed and count queries use the same permitted-group filter before pagination, including author-filtered feeds. Both integer and string legacy group IDs are supported. Unknown/deleted groups are excluded rather than treated as public.
- Group IDs supplied on creation are resolved and normalized. Inaccessible private content returns 404 without disclosing it. Existing author checks still apply to edits/deletes; membership alone does not grant ownership.
- Comment deletion derives its parent post from the stored comment, preventing a supplied post ID from bypassing visibility checks or selecting an unrelated counter. Comment creation checks post existence and that a supplied reply parent belongs to the same post. Cross-store deletion races/atomicity still need the previously recorded follow-up work.
- **Validation:** all 29 backend tests passed (19 social, 10 groups), with real isolated SQL membership records and mocked MongoDB reads/writes. Tests cover anonymous/outsider denial, member access, loss of membership, deleted groups, public reads, feed/count filtering, publishing restrictions, and comment bypass attempts. Live MongoDB and browser tests were not run for this backend-only change.
- **Next:** finding 5, remove private bookmark membership lists from public post responses.
- **Backlog ordering:** Supabase migration is deferred to the final item below, as requested. No credentials are needed for current fixes.

### Step 2 — Honest storage failures (8 September 2026)

- **Finding 3 core fix completed:** removed fabricated fallback IDs and swallowed database failures from social storage helpers. Storage failures now propagate to a shared API boundary returning HTTP 503 with `code: storage_unavailable`.
- Feed/count/comment reads no longer disguise an outage as an empty result. Like, bookmark, update, and delete operations also report storage failures rather than false success/zero counters.
- MongoDB uses acknowledged majority writes even if the connection URI specifies `w=0`.
- Post/comment drafts are cleared only after success and remain in the mounted composer after failure. Errors are announced with `role="alert"`; failed comment loads no longer display the misleading empty-state prompt. Existing Search navigation change is preserved.
- **Validation:** 19 API tests passed (9 social tests plus 10 group tests). Social coverage includes all exposed operation types during outages, insert failures, count failure, partial comment-write failure, successful creation, empty-feed success, and write concern configuration. Frontend production build passed with the existing large-chunk warning. `git diff --check` passed.
- **Limits:** storage failures were injected with mocks, not a live MongoDB fault test. Browser interaction tests were not run. Drafts are retained in component memory, not across navigation/reloads. Network failures can leave the outcome uncertain; error text asks users to check before retrying. Idempotency keys and atomic comment/counter writes remain follow-up work before automatic safe write retries can be enabled.
- **Next:** finding 4, private-group content authorization. Other unlogged findings remain open.

### Step 1 — Group membership permissions (8 September 2026)

- **Findings 1 and 2 fixed:** membership creation rejects privileged roles and always saves MEMBER; updates reject group changes and restrict MEMBER/MODERATOR changes to the group creator.
- Ownership changes are rejected by this endpoint. Owners cannot leave or be removed through membership deletion; deleting the group remains available to its owner. A dedicated ownership-transfer flow remains a future product enhancement.
- Moderators cannot remove the owner or another moderator. Members can leave normally; public joins and private approval continue to work.
- Duplicate direct membership creation now returns a validation error.
- Added an isolated in-memory SQL test configuration with local-memory email/storage/channel services and disabled MongoDB startup indexing. MongoDB behavior must be mocked in tests using this configuration.
- Fixed a settings initialization defect discovered during validation: replaced eager Cloudinary SDK import/configuration with the SDK-supported `CLOUDINARY` settings dictionary, preventing initialization from partial Django settings.
- **Validation:** `python backend/manage.py test apps.groups --settings=config.settings.test --noinput` passed all 10 API regression tests; Django system checks passed.
- No schema migration is needed for this step. Existing deployed membership records have not been audited or repaired; review any historical privileged assignments before release.
- **Next:** finding 3, truthful persistence errors and recoverable drafts. All other findings remain open unless a later log entry says otherwise.

This document records the shortcomings found during a source review of the React/TypeScript frontend and Django backend, plus a practical improvement backlog. It includes the findings from the initial review. It is comprehensive for the areas inspected, but is not a guarantee that every defect in the project has been found.

## Scope and evidence

Inspected authentication, API services, routing, social storage, groups, chat, account/profile permissions, events, fitness serializers, AI evaluation, settings, and test/configuration files. Existing user changes were preserved.

Evidence labels:

- **Confirmed in source:** the relevant implementation and call path were inspected; most backend cases still need an automated integration reproduction.
- **Reproduced:** demonstrated locally with an executed check or isolated experiment.
- **Recommendation:** a proposed improvement or an area requiring further verification, not a claim of a demonstrated defect.

Priorities: **P1** = address before wider release; **P2** = next reliability/security milestone; **P3** = maintainability, scale, and usability improvements.

## Validation results

| Check | Result | Meaning |
| --- | --- | --- |
| `npm.cmd run build` | Passed | Vite can bundle the app; this does not establish type safety or correct behavior. |
| Production bundle | Main JS approximately 1,086 kB, 278 kB gzip | Vite warned about a large chunk. |
| `node node_modules/typescript/bin/tsc -p tsconfig.app.json --noEmit` | Failed | Includes missing Leaflet declarations, missing `ImportMeta.env` types, related map prop errors, and unused declarations. |
| `npm.cmd run lint` | Failed: 96 errors | Includes unused symbols, explicit `any`, and `var` declarations. |
| `.venv/Scripts/python.exe backend/manage.py check` | Passed with MongoDB startup warning | Django reported no system-check issues, but MongoDB index initialization encountered DNS timeouts. Database readiness is unverified. |
| Axios upload experiment | Reproduced failure | A FormData image under the shared JSON header became `{"story_image":{}}`. No HTTP request was sent in this experiment. |
| Automated test inventory | Conventional backend test files are placeholders; no `def test` or test classes found in inspected app tree | No behavioral regression coverage established. No backend integration or browser suite was run. |

Live database authorization tests, real AI requests, email delivery, production deployment, mobile GPS accuracy, accessibility testing, and load testing remain unverified. No external dependency vulnerability audit or live provider model-availability check was performed.

## P1 — Permissions, privacy, and data integrity

### 1. Members can promote themselves to group administrator

**Confirmed in source.** `backend/apps/groups/views.py`, `GroupMemberViewSet.perform_create/perform_update`; `backend/apps/groups/serializers.py`, `GroupMemberSerializer`.

Membership `role` is writable. Updating your own membership bypasses the administrator check, allowing `{"role":"OWNER"}`. Direct membership creation in a public group also accepts a supplied role. `_is_group_admin` trusts these roles for approving requests and removing members.

**Improve:** Force `MEMBER` on normal joins, require a dedicated authorized role-change action, and define who can promote moderators or transfer ownership. Prevent removal of the last owner.

**Acceptance:** An ordinary member cannot assign OWNER/MODERATOR through POST, PUT, or PATCH; authorized role changes still work.

### 2. Membership updates bypass private-group approval

**Confirmed in source.** Same membership view and serializer as finding 1.

The `group` field remains writable. Authorization checks the existing membership, not the destination group. A user can move their own membership into a private group without approval.

**Improve:** Make the group immutable after creation. Route private-group entry through the approval/invitation workflow.

**Acceptance:** Changing a membership's group is rejected even when the caller owns the original membership.

### 3. Failed post and comment creation can appear successful

**Confirmed in source.** `backend/apps/social/mongo_models.py`, `create_post` and `add_comment`; `backend/apps/social/views.py`.

Database exceptions produce invented `fallback-...` IDs. The views then return HTTP 201, so users can believe content was saved when it was not. Several read/write helpers similarly turn storage errors into empty lists, false results, or zero counters. This also prevents the feed view's intended database-error handling from working as expected.

**Improve:** Return success only after acknowledged persistence. Propagate typed storage failures to consistent 503 responses, retain client drafts, and support safe retries. Distinguish an empty feed from an unavailable database.

**Acceptance:** With MongoDB unavailable, creation never returns 201 or a fabricated ID; existing drafts remain recoverable.

### 4. Private-group post access is not enforced

**Confirmed in source.** `backend/apps/social/views.py`, `PostViewSet.list/create/retrieve/comments`; `PostCreateSerializer` in `serializers.py`.

The API accepts an arbitrary group ID for posts and reads group-associated content without checking group membership or privacy. Public feed reads can include private-group content if such posts exist.

**Improve:** Resolve the group, check write membership, and apply a shared visibility policy to lists, details, comments, likes, and bookmarks. Decide explicitly whether private-group event details should also be restricted.

**Acceptance:** An anonymous user or outsider cannot retrieve private-group posts, even through a direct ID or an unfiltered feed, and cannot publish into a group they cannot access.

### 5. Public post responses expose bookmark user IDs

**Confirmed in source.** `backend/apps/social/mongo_models.py`, `_str_id/get_feed/get_post`; `src/pages/Feed.tsx`.

Raw MongoDB documents, including `saved_by`, are returned to public read endpoints. The frontend uses the array to calculate the current user's bookmark state, but this also exposes everyone else's bookmark activity.

**Improve:** Serialize an explicit response schema. Return `is_saved` and `is_liked` for the caller plus public aggregate counts. Exclude private activity arrays.

**Acceptance:** Anonymous and other-user responses never contain bookmark membership lists.

### 6. Friends-only profile preference is not enforced

**Confirmed in source.** `backend/apps/accounts/models.py`, `Profile.friends_only`; profile view and serializer.

The flag exists, but the inspected backend access paths only enforce `public_profile`. A search of the app code found no access-policy use of `friends_only` beyond its model/migration declaration. The all-fields profile serializer also exposes precise coordinates and preferences on visible profiles.

**Improve:** Define and enforce friends-only visibility across discovery and detail endpoints. Separate public profile fields from owner preferences, and make exact location sharing an explicit choice.

**Acceptance:** Non-friends cannot read a friends-only profile through any alternate endpoint; public responses contain only approved public fields.

## P1/P2 — Authentication and core feature defects

### 7. Story photo uploads lose their file contents — P1

**Reproduced.** `src/services/api.ts`, shared Axios configuration and `postStoryEvaluation`; `backend/apps/ai/views.py` reads `request.FILES`.

The default `Content-Type: application/json` makes the installed Axios transform FormData into JSON. An uploaded image became `{}` in the isolated experiment.

**Improve:** Remove or override the JSON header for FormData and let the browser provide the multipart boundary. Audit other upload paths using the same client.

**Acceptance:** Both PPDT and TAT photo submissions arrive in `request.FILES`, preserve bytes, and work with and without accompanying text.

### 8. Reopening the app discards a usable refresh token — P1

**Confirmed in source.** `src/contexts/AuthContext.tsx`, initialization and mount effect.

If the access token has expired, initialization marks the user unauthenticated and the effect deletes both tokens. The backend's longer refresh lifetime cannot restore the session.

**Improve:** Add a session-restoring state and attempt refresh before clearing credentials or redirecting. Decode JWT payloads with base64url handling if decoding remains necessary; server validation remains authoritative.

**Acceptance:** Reloading after access expiry with a valid refresh token restores the user; an invalid refresh token exits cleanly without a redirect loop.

### 9. Concurrent refresh requests can invalidate a session — P2

**Confirmed in source; concurrency reproduction pending.** `src/services/api.ts`, response interceptor; `backend/config/settings/base.py`, refresh rotation and blacklist settings.

Every 401 independently submits the stored refresh token. With rotation and blacklisting enabled, a competing refresh can fail and clear credentials just obtained by another request.

**Improve:** Share one in-flight refresh promise, queue dependent requests, and distinguish authentication rejection from temporary network failure. Account for logout and multiple tabs.

**Acceptance:** Several simultaneous expired-token requests trigger one refresh and all retry successfully; a stale failure cannot clear a newer session.

### 10. Event hosts cannot update or delete their own events — P1

**Confirmed in source.** `backend/config/permissions.py`, `IsOwnerOrReadOnly`; event views and model.

The permission helper recognizes `user`, `author`, and `created_by`, but Event identifies its owner as `host`. A non-staff host therefore fails the ownership check.

**Improve:** Use an explicit event ownership permission or configure each view's ownership field.

**Acceptance:** The host can edit/delete; unrelated users cannot; the intended staff behavior is preserved.

### 11. Email changes preserve the verified flag — P2

**Confirmed in source.** `backend/apps/accounts/serializers.py`, `UserSerializer`; `/users/me/` update in account views.

Email is writable without resetting `is_email_verified`. Verification links sign only the user ID, so an outstanding link is not bound to the email address it was sent to.

**Improve:** Reset verification on address change and bind a verification token to the pending address and its expiry. Define how old links are invalidated.

**Acceptance:** Changing a verified address makes the new address unverified; a link issued for the previous address cannot verify the replacement.

### 12. Registration bypasses configured password validators — P2

**Confirmed in source.** `backend/apps/accounts/serializers.py`, `RegisterSerializer`.

Registration checks minimum length and calls `set_password`, but does not call Django's password validation utility. Configured common-password or similarity policies are therefore not applied by this path.

**Improve:** Invoke password validation against the prospective user and return actionable field errors.

**Acceptance:** Registration rejects passwords prohibited by the configured validators, not merely short passwords.

## P2 — Social and event consistency

| ID | Evidence and shortcoming | Improvement | Acceptance check |
| --- | --- | --- | --- |
| 13 | **Confirmed in source:** `toggle_like` reads membership and then independently updates the counter. Two concurrent likes from one user can increment twice while `$addToSet` stores one user. | Use an atomic conditional update or derive the count consistently; prefer explicit like/unlike operations over retry-sensitive toggles. | Concurrent requests cannot make counts diverge from membership or become negative. |
| 14 | **Confirmed in source:** `add_comment` inserts before verifying that the parent post exists; a missing post does not prevent insertion. | Validate post access/existence and parent-comment ownership of the same thread; handle deletion races and reconciliation. | Comments on nonexistent posts are rejected with no orphan document. |
| 15 | **Confirmed in source:** `delete_comment` trusts the caller's `post_id` when decrementing the counter instead of deriving it from the deleted comment. | Read/delete the owned comment and use its stored post ID. | Supplying another post ID cannot decrement another post's count. |
| 16 | **Confirmed in source:** post updates bypass the creation serializer, and page/author query parameters are passed directly to `int`. | Validate updates, lengths, enum values, URLs, IDs, and positive bounded pagination with serializers. | Invalid input returns a clear 400, never an unhandled conversion error or malformed stored post. |
| 17 | **Confirmed in source:** the event RSVP action writes arbitrary status strings with `update_or_create`. | Validate through a choice field before saving. | Values outside GOING/INTERESTED/DECLINED are rejected. |
| 18 | **Confirmed in source:** `RSVPViewSet` exposes create, but its serializer makes `event` read-only and `perform_create` supplies only user. | Disable generic creation or provide an authorized writable event ID. | Every exposed create route can create a valid RSVP or returns an intentional method error. |
| 19 | **Confirmed in source:** event and run serializers lack cross-field chronology validation; run route points are accepted without a dedicated coordinate schema. | Enforce end >= start, sensible metrics, coordinate bounds, and payload-size limits. | Contradictory dates and malformed routes receive field errors; valid zero-distance cases follow a documented rule. |

Sources: `backend/apps/social/mongo_models.py`, `backend/apps/social/views.py`, `backend/apps/events/views.py`, `backend/apps/events/serializers.py`, and `backend/apps/fitness/serializers.py`.

## P2 — Chat reliability

### 20. Real-time delivery depends on the sender's browser

**Confirmed in source.** `src/pages/ChatPage.tsx`, `handleSend`; `backend/apps/chat/views.py`, `MessageViewSet.perform_create`; `backend/apps/chat/consumers.py`.

The browser saves through REST and then separately sends a WebSocket notification. If its socket is disconnected, the message persists without notifying peers through this path. There is no reconnect loop in the inspected socket effect. Incoming notifications reload the entire conversation.

**Improve:** Broadcast from the backend after a successful database commit. Include a durable message ID, deduplicate on clients, reconnect with bounded backoff, and fetch messages after the last received cursor.

**Acceptance:** A REST-created message reaches connected peers without a second sender action; reconnect catches up missed messages without duplicates.

### 21. Delayed chat responses can update the wrong conversation

**Confirmed in source.** The WebSocket callback and send completion in `src/pages/ChatPage.tsx` update shared message state after asynchronous work without verifying the currently selected conversation.

**Improve:** Cancel outdated requests or guard completion with the conversation ID/request generation; scope cached messages by conversation.

**Acceptance:** Switch conversations while a fetch or send is delayed; only the correct thread receives the result.

### 22. Conversation history and clear behavior are inconsistent

**Confirmed in source.** `ConversationViewSet.messages` uses `messages_for_user`, but `MessageViewSet.get_queryset` does not apply the clear timestamp. The conversation action and MongoDB comment listing are unpaginated.

**Improve:** Apply the chosen clear-history semantics consistently to all message read routes, or explicitly document clear as a UI-only behavior. Add cursor pagination and batch read receipts rather than one write per unread message.

**Acceptance:** Cleared messages follow the same policy through both endpoints; large conversations can load a bounded page.

### 23. WebSocket payload handling is fragile

**Confirmed in source.** `ChatConsumer.receive` calls `json.loads` without handling malformed JSON and forwards unvalidated message payloads. Authentication and conversation membership are checked on connection.

**Improve:** Validate message shape and size, handle malformed frames without an unhandled consumer failure, rate-limit broadcasts, and define authorization rechecks for long-lived connections. Review origin validation and token transport/logging separately.

**Acceptance:** Invalid or oversized frames receive a controlled response/close; revoked access follows a documented policy.

## P2/P3 — Engineering and product improvement backlog

The following recommendations extend the confirmed findings. They are not all demonstrated production defects.

| Area | Evidence or review basis | Recommended improvement | Done when |
| --- | --- | --- | --- |
| Type safety — P2 | TypeScript command fails; API methods and consumers contain `any`. | Add Vite environment declarations and Leaflet types, resolve actual type errors, use typed request/response contracts, and remove unused code. | Type checking exits 0 without weakening strictness to hide errors. |
| Lint — P2 | 96 errors from the configured lint command. | Fix errors, review the appropriate React/hooks rules, and keep configuration aligned across scripts. | Main lint command exits 0. |
| Automated coverage — P1 | Inspected backend tests are placeholders; no frontend test script is defined. | Start with authorization, persistence failure, refresh, upload, and event ownership regressions; add browser coverage for critical user journeys. | Tests reproduce each major bug before its fix and pass afterward. |
| CI — P2 | No `.github` workflow directory found; other external CI was not inspected. | Add or document CI for typecheck, lint, build, backend checks, migrations, and meaningful tests with isolated services. | A failing check blocks the normal merge/release workflow. |
| Request resilience — P2 | Shared Axios client has no explicit timeout. | Set appropriate timeout/cancellation policies, show retryable errors, and preserve user-entered drafts. Retry writes only with idempotency safeguards. | A stalled request exits a loading state predictably and cannot duplicate content. |
| AI request safety — P2 | AI upload helper reads the whole file and trusts supplied content type; no throttle configuration found in inspected backend paths. | Validate actual image format/size, bound text and batch counts, add per-user quotas and provider timeouts. Verify any infrastructure limits rather than assuming them. | Oversized input is rejected before expensive processing; repeated calls are controlled. |
| AI output handling — P2 | `ai/services.py` parses JSON but does not enforce the promised response schema. | Validate required keys, types, score ranges, and item counts; make model IDs configurable and verify provider availability during deployment. | Valid JSON with the wrong structure is handled gracefully; unavailable models produce a useful error. |
| AI error disclosure — P2 | Evaluator views return raw provider exception text. | Log detailed errors server-side with correlation IDs and return a stable public error. | Clients receive actionable messages without internal exception details. |
| AI product quality — P3 | Scores and feedback are model-produced. | Evaluate representative samples, track prompt/model versions, allow transcription correction, and describe scores as practice feedback. | Feedback quality and limitations are measured and communicated consistently. |
| Frontend loading cost — P3 | All major pages are eagerly imported in `src/App.tsx`; build emits a large main bundle. | Lazy-load routes and heavy map/practice features, optimize media, and measure mobile load performance. | Initial landing/auth routes do not fetch every feature's code. |
| Query efficiency — P3 | Conversation/group serializers compute per-object counts/status and latest-message queries. | Measure query counts, annotate aggregates, prefetch suitable relations, and add indexes based on actual query plans. | List-page query growth is bounded and measured against realistic data. |
| Social scalability — P3 | Likes/bookmarks are growing arrays in post documents; feed uses offset pagination. | Evaluate separate reaction/bookmark records and cursor pagination as usage grows; add measured compound indexes. | Large posts and deep feeds meet agreed latency and storage targets. |
| Startup behavior — P2 | Django check encountered DNS delays during MongoDB index setup in app initialization. | Move index provisioning into a controlled deployment/management step; keep startup dependency failures observable and bounded. | Routine commands do not repeatedly block on index creation; required indexes are verified before traffic. |
| Production configuration — P2 | Production allowed-host settings contain broad provider suffixes; Redis has a localhost fallback. | Use exact configured service/custom hosts, validate required production service URLs, and separate build-time needs from runtime checks. | Missing runtime dependencies fail clearly; intended custom domains work without broad host acceptance. |
| Operational readiness — P2 | Live deployment was not audited. | Verify dependency-aware readiness, structured logs, error tracking, backups for SQL/Mongo/media, restoration drills, and rollback procedures. | A documented restore and rollback succeeds in staging. |
| Runtime documentation — P3 | README says Node 18+, package engines specify 24.x; local check ran under Node 22. | Align supported runtimes, setup commands, service dependencies, and environment examples. | A clean setup following one guide succeeds on the declared versions. |
| Routing resilience — P3 | Nested authenticated routes have no explicit not-found route in `App.tsx`; no app error boundary there. | Provide a not-found page and appropriate error boundaries with retry/navigation actions. | Invalid URLs and a recoverable page error display useful UI. |
| Accessibility — P2 verification | No browser accessibility audit performed. | Check keyboard navigation, icon button names, dialog focus management, form labels/errors, contrast, reduced motion, and touch targets. | Critical flows pass keyboard and screen-reader review plus automated checks. |
| Mobile fitness — P2 verification | GPS/background behavior was not exercised on devices. | Test permission denial, poor accuracy, pause/resume, screen lock, interrupted connectivity, and recovery of an unsaved run. | Device tests establish what is supported and preserve a recoverable session. |
| Account lifecycle — P2 verification | Email delivery and password reset were not exercised end to end. | Test verification/resend/reset, account export/deletion, and cleanup across SQL, MongoDB, and media according to the intended product behavior. | Each supported lifecycle action has a documented, verified outcome. |
| Privacy and abuse controls — P2 | Profile detail, discovery, messaging, and content span multiple stores and endpoints. | Define one permission matrix; review blocking/reporting, moderation audit records, rate limits, location sharing, and retention behavior. | Alternate endpoints cannot bypass the agreed visibility and blocking rules. |
| UI consistency — P3 | Large feature pages and multiple desktop/mobile implementations exist. | Consolidate shared navigation, API states, forms, and feature components where behavior overlaps; retain deliberate device differences. | Fixes to shared behavior no longer require unrelated duplicate edits. |

## Recommended implementation order

1. **Permissions and honest persistence:** findings 1–6, event ownership, and regression tests for those paths.
2. **Core journeys:** image upload, session restoration/refresh, email verification changes, chat delivery/reconnect, and input validation.
3. **Quality gates:** make typecheck and lint pass, add CI, and run isolated API/browser tests with SQL, MongoDB, and Redis fixtures.
4. **Release readiness:** verify media/email/AI configuration, dependency readiness, backups, monitoring, accessibility, and real mobile behavior.
5. **Measured performance and maintainability:** route splitting, query budgets, cursor pagination, component consolidation, and API contract generation if useful.
6. **Last — Supabase database migration (deferred by user):** after the preceding fixes and verification, configure Supabase PostgreSQL, prepare a tested SQL migration, and plan migration of MongoDB posts/comments/reactions/bookmarks separately. Preserve existing data with backups, reconciliation, staging verification, and a rollback plan before any production switch. Connection credentials and the final source-data inventory will be needed at that stage.

## Regression checklist for the first milestone

- [x] Member cannot self-promote through any exposed membership write method.
- [x] Membership cannot move into another group through PATCH or PUT.
- [x] Outsiders cannot create/read private-group social content through direct or list endpoints.
- [ ] Public API responses omit private bookmark activity and owner-only profile preferences.
- [x] Failed MongoDB writes return an error and preserve client drafts in the mounted composer.
- [ ] PPDT/TAT image bytes reach the backend as an uploaded file.
- [ ] Reload after access expiry restores a valid refresh session.
- [ ] Concurrent 401 responses share one refresh operation.
- [ ] Event host can edit/delete; another user cannot.
- [ ] Email changes require new verification and invalidate old-address links.
- [ ] Concurrent reactions keep counters consistent.
- [ ] Invalid post/comment/RSVP/run input returns controlled field errors.
- [ ] REST message creation notifies peers; socket reconnect catches up missed messages.
- [ ] Switching threads during a delayed response does not mix messages.
- [ ] Typecheck, lint, build, and meaningful backend/browser tests pass.

## Completion criteria

Treat the first release-hardening milestone as complete only when the P1 findings are fixed and reproduced by tests, the session/upload/event/chat journeys work in staging, and remaining P2 risks have explicit owners and tracking items. A passing build alone is insufficient evidence of application readiness.
