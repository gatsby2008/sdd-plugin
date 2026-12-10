# doc-catalog — Reference

Reference material for `/sdd:doc-catalog`. `SKILL.md` is the execution flow (modes,
registry, steps, service name, merge, write); this file holds the per-stack scanning
rules and catalog templates. Read only the two sections for the detected stack, plus
§ Decisions & Specs Index, which both stacks share.

---

## Scanning Rules — Java Spring Boot

### Service name
Read `spring.application.name` from `application.yml` / `application.yaml` (or
`application.properties`) — this is the authoritative deployed name and what the
registry keys on, so `/sdd:doc-catalog`, `/sdd:doc-adr`, and `/sdd:doc-spec` resolve the
same value. Fall back to `<artifactId>` from `pom.xml` / `build.gradle`, then the root
directory name. Use it as the catalog's `# <ServiceName>` heading **and** as the
registry filename `<service-name>.md` (resolution order: SKILL.md § Service Name).

### REST Endpoints
Scan all `@RestController` classes. For each `@RequestMapping`, `@GetMapping`,
`@PostMapping`, `@PutMapping`, `@DeleteMapping`, `@PatchMapping`:
- Extract HTTP method and path (resolve class-level + method-level mappings)
- Use Javadoc `@summary` or first sentence of the method Javadoc as description
- If no Javadoc, derive description from the method name (camelCase → words)
- Mark `[internal]` if path starts with `/internal/`

### SNS Publishing
Look for:
- `SnsTemplate.sendNotification(...)` / `SnsTemplate.convertAndSend(...)`
- `SnsClient.publish(...)`
- `AmazonSNS.publish(...)`
- Any class named `*EventPublisher`, `*SnsPublisher`, `*NotificationService` that wraps SNS

Extract the topic name or ARN from the call or from the `application.yml` property it references.

**Message schema**: identify the object being published (e.g., `snsTemplate.convertAndSend(topic, myEvent)`).
Locate the `myEvent` class and scan its fields:
- Extract field name, Java type, and description from Javadoc or field name (camelCase → words)
- Unwrap `Optional<T>` → show `T?`
- Skip transient, static, and framework-internal fields
- Mark as `[INFERRED]` when description is derived from field name rather than Javadoc

### SQS Consuming
Look for `@SqsListener("${property.name}")` or `@SqsListener("queue-name")`.
Resolve property placeholders against `application.yml`.

**Message schema**: inspect the method parameter annotated with `@SqsListener`:
```java
public void handle(MyMessage message) { ... }   // ← scan MyMessage
public void handle(@Payload MyMessage message)  // ← same
```
Locate the `MyMessage` class and scan its fields using the same rules as SNS above.
If the parameter is `String` or `Map`, note `raw payload — no typed schema`.

### Feign Clients
Look for `@FeignClient(name = "...", url = "...")`.
Extract the service name and base URL.

**Outbound auth** — how this service authenticates *when calling* the dependency.
This is cross-service contract information: the called service's owner needs to know
who calls them and with what credentials. Resolve it from:
- A `configuration = SomeFeignConfig.class` attribute on `@FeignClient` → open that
  class and look for a `RequestInterceptor` bean. Report what it injects:
  - `Authorization: Bearer <...>` from a token service / credentials bean → `Bearer (<source bean>)`
  - Basic auth → `Basic`
  - API key header → `API key (<header name>)`
  - OAuth2 client-credentials / token exchange → `OAuth2 (<grant>)`
- An interceptor registered globally for the client, or a `@RequestHeader` on the
  client method that carries a token.
- If none found → `none [INFERRED]`.

**Resilience** — extract from the same `*FeignConfig` (or `application.yml`
`feign.client.config.<name>.*`): `Retryer` settings (max attempts, period, multiplier)
and `Request.Options` (connect / read timeouts). Report compactly, e.g.
`3× retry, 20s/60s`. Omit the cell (`—`) when nothing custom is configured.

### Webhooks & Callbacks
Inbound webhook/callback endpoints are integration points other systems POST to,
so surface them explicitly even though they also appear in the endpoint table.
- **Incoming**: controller methods whose path contains `callback`, `webhook`, or
  `notification`, *or* that are explicitly permitted (`permitAll`, `requestMatchers(...).permitAll()`)
  in a `SecurityFilterChain`. Report method, path, auth (often `public`/none), and the
  request DTO.
- **Outgoing**: callback URLs this service hands to an external system — look for
  config keys matching `*callback*url*` or `*webhook*url*` and report the property name.

Omit the section if neither is found.

### Consumer-facing TTLs
When the service issues S3 **presigned URLs** (`S3Presigner`, `generatePresignedUrl`,
`AwsS3Processor`), report the upload and download expiry as resolved from config
(`*presigned*expir*`, `*download*url*expiry*`). These TTLs are part of the contract
with whoever consumes the URLs (e.g. the frontend), so include them in **Key
Configuration** with the resolved default in the Purpose column. Omit if no presigned
URLs are issued.

### Background Jobs
Look for `@Scheduled` or `@ScheduledJob` annotations.
Extract the method name and cron expression or fixed delay.

### DTOs (Request / Response)
For each `@RestController` method, extract:
- **Request DTO**: the parameter annotated with `@RequestBody` → locate its class
- **Response DTO**: the return type, unwrapping `ResponseEntity<T>` → `T`, `List<T>` → `T[]`

For each DTO class found, scan its fields:
- Extract field name, Java type, and description from Javadoc or field name (camelCase → words)
- Determine required vs optional: `@NotNull`, `@NotBlank`, `@NotEmpty` → required; `@Nullable`, `Optional<T>` → optional
- Unwrap `Optional<T>` → show `T?`
- Skip transient, static, and framework-internal fields
- Mark as `[INFERRED]` when description is derived from field name rather than Javadoc
- Deduplicate: if the same DTO appears in multiple endpoints, document it once and reference it by name

---

## Scanning Rules — Frontend

### Service name
Read `name` from `package.json`. Detect framework from dependencies:
- `next` → Next.js
- `react` (no `next`) → React
- `vue` → Vue

### Routes / Pages
Detect routing pattern from framework:

| Framework | Where to scan |
|-----------|--------------|
| Next.js (App Router) | `app/**/page.tsx`, `app/**/layout.tsx` |
| Next.js (Pages Router) | `pages/**/*.tsx` (exclude `_app`, `_document`, `api/`) |
| React Router | `<Route path="...">` and `createBrowserRouter(...)` in `src/` |
| Vue Router | `routes` array in `router/index.ts` or `router.ts` |

For each route: extract path, component name, and auth requirement (look for auth guards or middleware).

### API Calls (Backend services consumed)
Scan for:
- `fetch(...)` / `axios.*` calls with URL strings or env var references
- React Query / TanStack Query `useQuery`, `useMutation` with endpoint keys
- Custom API service files (`*Api.ts`, `*Service.ts`, `*Client.ts`) with HTTP calls

Extract: HTTP method, endpoint path, purpose (from function/variable name or JSDoc).

### External SDK Integrations
Scan `package.json` `dependencies` for known external integrations and report those present:

| Package | Integration |
|---------|------------|
| `@aws-amplify/*` | AWS Amplify (Auth, Storage, etc.) |
| `@auth0/*` | Auth0 authentication |
| `@stripe/*` | Stripe payments |
| `firebase` / `@firebase/*` | Firebase |
| `@datadog/*` | Datadog monitoring |
| `launchdarkly-*` / `@growthbook/*` | Feature flags |
| `@segment/*` | Analytics |
| `@sentry/*` | Error tracking |

Report only packages that are actually in `package.json`. Do not invent integrations.

### Feature Flags
Look for:
- `process.env.NEXT_PUBLIC_FEATURE_*` or `import.meta.env.VITE_FEATURE_*`
- LaunchDarkly `useFlags()` / `useLDClient()` calls
- GrowthBook `useFeature(...)` calls
- Any boolean env var prefixed with `FEATURE_`, `FF_`, or `ENABLE_`

Extract: flag name, purpose (from usage context).

### Environment Variables
Scan `.env.example`, `next.config.js/ts`, `vite.config.ts` for `NEXT_PUBLIC_*`, `VITE_*`, or other app-level env vars. Exclude secrets (anything with `SECRET`, `KEY`, `TOKEN`, `PASSWORD`).

---

## Output Format — Java Spring Boot

```markdown
# Service: <artifactId>

> Last updated: <date> · Verified at: <commit> · Generated by /sdd:doc-catalog · Stack: Java Spring Boot

## Overview
<One paragraph describing what the service does — inferred from controller names,
service class names, and application.yml context. Mark inferences as [INFERRED].>

**Owns**: <the business capabilities and data this service is the source of truth for> [INFERRED]
**Doesn't own**: <what it leaves to other services, naming them — e.g. "credit scores (creditbureau-service)"> [INFERRED]

Infer Owns / Doesn't own from the entities it persists (owns), the Feign calls and
consumed events it depends on (doesn't own), and the events it publishes (owns the
facts they announce). Never state a *reason* the service exists — only what it is
responsible for today. Once the team confirms it, they mark the two lines
`<!-- manual -->` and the merge keeps them.

## Endpoints

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| POST | /api/v1/consent | `ConsentRequest` | `ConsentResponse` | Cognito JWT |
| GET | /api/v1/leads/:id | — | `LeadDTO` | Cognito JWT |
| GET | /internal/datavendor/circuit/status | — | `CircuitStatusDTO` | [internal] |

Auth column: `Cognito JWT` if secured, `public` if not, `[INFERRED]` if unclear.
Request/Response columns show the DTO name — full schema in the **Data Types** section below.

## Publishes (SNS)

| Topic | Event type | Trigger |
|-------|-----------|---------|
| `credit-results-topic` | `CreditReportReady` | DataVendor returns a result |
| `credit-results-topic` | `CreditReportFailed` | DataVendor circuit is open |

Topic ARN: `${aws.sns.credit-results-topic-arn}`

### `CreditReportReady` schema
| Field | Type | Description |
|-------|------|-------------|
| `leadId` | `String` | Lead identifier |
| `score` | `Integer` | Credit score (300–850) |
| `reportDate` | `LocalDate` | Date of the credit report |
| `provider` | `CreditProvider` | Credit bureau used [INFERRED] |

### `CreditReportFailed` schema
| Field | Type | Description |
|-------|------|-------------|
| `leadId` | `String` | Lead identifier |
| `reason` | `FailureReason` | CIRCUIT_OPEN or TIMEOUT |

Omit schema subsections when the published type is `String` or `Map` (raw payload).

## Consumes (SQS)

| Queue | Source topic | Event type | Published by |
|-------|-------------|-----------|-------------|
| `creditbureau-requests-queue` | `credit-requests-topic` | `CreditCheckRequested` | leads-service [INFERRED] |

### `CreditCheckRequested` schema
| Field | Type | Description |
|-------|------|-------------|
| `leadId` | `String` | Lead identifier |
| `checkType` | `CreditCheckType` | SOFT or HARD |
| `requestedAt` | `Instant` | When the check was requested |

Omit schema subsections when the listener parameter is `String` or `Map` (raw payload).

## Calls (Feign)

| Service | Base URL property | Auth | Resilience | Purpose |
|---------|------------------|------|-----------|---------|
| leads-service | `${feign.leads-service.url}` | Bearer (`ServiceUserPoolCredentials`) | 3× retry, 20s/60s | Fetch lead data |
| moxo-api | `${feign.moxo-api.url}` | OAuth2 (client_credentials) | — | Document binders |

Auth column: outbound credentials this service sends to the dependency
(`Bearer (<source>)`, `Basic`, `API key (<header>)`, `OAuth2 (<grant>)`, or
`none [INFERRED]`). Resilience column: custom retry/timeout config, `—` when default.

## Webhooks & Callbacks

| Direction | Method | Path / Property | Auth | Payload |
|-----------|--------|-----------------|------|---------|
| Incoming | POST | `/api/v1/stipulation/callback` | public | `MoxoCallbackRequestDto` |
| Outgoing | — | `moxo.callback_url` | — | URL handed to Moxo per environment |

Omit this section if no webhook/callback endpoints or callback-URL config are found.

## Background Jobs

| Job | Schedule | Purpose |
|-----|----------|---------|
| `cleanupExpiredConsents` | `0 0 * * * *` | Remove expired records |

Omit this section if no scheduled jobs are found.

## Data Types (DTOs)

### `ConsentRequest`
Used by: `POST /api/v1/consent` (request body)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `leadId` | `String` | ✓ | Lead identifier |
| `consentType` | `ConsentType` | ✓ | Type of consent granted |
| `source` | `String` | ✗ | Channel where consent was obtained [INFERRED] |

### `ConsentResponse`
Used by: `POST /api/v1/consent` (response)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | `UUID` | ✓ | Consent record identifier |
| `leadId` | `String` | ✓ | Lead identifier |
| `createdAt` | `Instant` | ✓ | When the consent was recorded |

Omit this section if no typed request/response DTOs are found.

## Key Configuration

| Property | Purpose |
|----------|---------|
| `aws.sqs.creditbureau-requests-queue` | Inbound request queue name |
| `aws.sns.credit-results-topic-arn` | Outbound results topic ARN |

## Decisions & Specs

(see § Decisions & Specs Index)
```

---

## Output Format — Frontend

```markdown
# Service: <package-name>

> Last updated: <date> · Verified at: <commit> · Generated by /sdd:doc-catalog · Stack: <framework>

## Overview
<One paragraph describing what the application does — inferred from page names,
route structure, and API calls. Mark inferences as [INFERRED].>

**Owns**: <the user journeys and screens this application is responsible for> [INFERRED]
**Doesn't own**: <the backend services it relies on for data and rules, by name> [INFERRED]

Same rules as the Java Overview: responsibility today, never an invented reason; the
team confirms it and marks it `<!-- manual -->`.

## Pages / Routes

| Path | Component | Purpose | Auth |
|------|-----------|---------|------|
| / | HomePage | Landing page | public |
| /consent | ConsentPage | Consent capture form | Cognito JWT |
| /dashboard | DashboardPage | User dashboard | Cognito JWT |

Auth column: guard/middleware name if found, `public` if no auth, `[INFERRED]` if unclear.

## Backend APIs Consumed

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | /api/v1/consent | Submit consent record |
| GET | /api/v1/leads/:id | Fetch lead data |

## External Integrations

| Integration | Package | Purpose |
|-------------|---------|---------|
| AWS Amplify Auth | `@aws-amplify/auth` | Cognito authentication |
| Sentry | `@sentry/react` | Error tracking |

Omit this section if no known external SDKs are found.

## Feature Flags

| Flag | Purpose |
|------|---------|
| `NEXT_PUBLIC_FEATURE_CONSENT_UI` | Toggle consent form visibility |

Omit this section if no feature flags are found.

## Key Configuration

| Variable | Purpose |
|----------|---------|
| `NEXT_PUBLIC_API_BASE_URL` | Base URL for backend API calls |
| `NEXT_PUBLIC_COGNITO_USER_POOL_ID` | Cognito user pool |

## Decisions & Specs

(see § Decisions & Specs Index)
```

---

## Decisions & Specs Index

Shared by both stacks; always the catalog's last section. It is an **index, not a
copy**: the ADRs and specs stay in the service repo, and the docs-registry only learns
that they exist, what each one is about, and where to read it.

### Scanning rules

Read the checked-out branch only (normally the target branch after a merge):

```bash
ROOT="$(git rev-parse --show-toplevel)"
ls "$ROOT"/docs/adr/*-ADR-[0-9][0-9][0-9]-*.md 2>/dev/null
ls "$ROOT"/docs/specs/*-spec.md 2>/dev/null
git remote get-url origin 2>/dev/null
```

| Kind | Title | Status | In one line |
|------|-------|--------|-------------|
| ADR | the `# ADR-NNN: <Title>` heading | first line under `## Status` (`Accepted`, `Superseded by ADR-NNN`, …) | first sentence of `## Decision` |
| Spec | the H1, without the slug prefix | `—` | first sentence of the `**Problem**` line in `## Why`; specs without `## Why` (older ones) use `## Summary` |

- **One line, never more.** Do not copy Context, Consequences, Behaviors or any other
  body text: the full document is one `cat` away in the repo, and a copy would drift.
- Write the one-liner in your own words when the source sentence names a customer,
  a person or data values; the index lives outside the repo, in a shared registry.
- ADRs sorted by number; specs by file name. Superseded ADRs keep their row, with
  their status, so the chain stays visible.
- **Repo** line: the `origin` URL with any credentials removed (drop everything
  between `://` and `@`). No remote → omit the line.
- Neither directory has files → write the section with a single line:
  `No ADRs or specs in docs/adr/ or docs/specs/ yet.`

### Output format

```markdown
## Decisions & Specs

Repo: `git@gitlab.com:acme/services/leads-service.git` · full text in the repo's
`docs/adr/` and `docs/specs/` (this registry keeps only this index)

| Kind | File | Title | Status | In one line |
|------|------|-------|--------|-------------|
| ADR | `docs/adr/PROJ-12-ADR-002-sns-fanout.md` | Use SNS Fan-out for LeadCreated | Accepted | Fan-out via SNS decouples consumers from the lead write path |
| ADR | `docs/adr/PROJ-30-ADR-003-dedupe-window.md` | Use a 24h Dedupe Window | Superseded by ADR-004 | Duplicate leads within 24h are merged, not rejected |
| Spec | `docs/specs/proj-15-lead-dedupe-spec.md` | Lead dedupe | — | Duplicate leads inflate marketing spend and confuse sales reps |
```

