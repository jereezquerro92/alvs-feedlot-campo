---
title: API
type: reference
category: backend
use_case: declaring an endpoint before writing it, or checking whether a route is valid
created: 2026-07-10
modified: 2026-08-07
tags: [doc, harness, api, ssot]
---

# API

Single source of truth for every HTTP endpoint in the system. Backend rules live in [[BACKEND]]; frontend consumption rules in [[FRONTEND]].

What makes a route valid, and the protocol for changing a row, are [[adr-51-api-and-backend]] rules 1–3. What the routes *are* is this file.

> [!note] Enforcement
> The hook `hooks/check_api.py` (PostToolUse) diffs every written `urls.py` route literal against this table and blocks undeclared segments. `hooks/load_ssot.py` (SessionStart) injects this file and [[PRD]] into context at session start; `hooks/require_api_read.py` (UserPromptSubmit) forces a fresh read whenever a prompt mentions the API. `hooks/dispatch_guardians.py` (PostToolUse) routes changes to this file or the route surface (`urls.py`, `views.py`, `viewsets.py`, `serializers.py`, `models.py`, Django templates) to the guardian subagent `docs/agents/astro-drf-aws-api.md`, which enforces the format and change protocol below.

## Workflow position

`plan → API.md → [[TDD]] → models.py → rest of DRF`

This file is written **before** tests and **before** models. Why: the endpoint table is the cheapest artifact to review and the most expensive one to get wrong downstream.

## Declaration format

Every endpoint is one row in the table below, with these columns:

| Column | Rule |
|---|---|
| Method | One HTTP verb per row. |
| Path | English only ([[LOCALIZATION]]). Trailing slash. Under a backend prefix (see below). |
| View/ViewSet | Class name, named per [[GLOSSARY]]. |
| Serializer | Class name for JSON DRF views with a model serializer; **`—` when no serializer class exists** — either an HTML fragment view ([[HTMX]]) or a JSON view with no model to serialize (e.g. a status-only probe). The Description cell states which. |
| Auth | `none`, `session`, `token`, or the permission class name. Prefer `session` for browser HTMX mutations. |
| Description | One line. What, not how. For fragments, say **HTML fragment** and the swap role (e.g. list region, form errors). |

Rules:

- All backend paths live under the prefixes the ALB routes to the backend: `/api/`, `/admin/`, `/accounts/`, `/ws/` — routing is owned by [[INFRASTRUCTURE]]. A path outside these prefixes belongs to the Astro service and MUST NOT appear here.
- Names (viewsets, serializers, path segments) follow [[GLOSSARY]]. New nouns are added there first.
- Complex request/response contracts (bodies, error shapes, pagination, fragment root element / `hx-target` id) go in a **Contracts** subsection below the table, one heading per endpoint, linked from the Description cell — never inline in the table.
- Auth defaults and caching behavior per endpoint follow [[CACHE]] (authenticated responses are `no-store` by default).

Routes that return HTML fragments ([[HTMX]]) are endpoints like any other and MUST be declared here with the same columns; a fragment route absent from this table is invalid ([[adr-05-htmx]]). **Django renders those fragments** — do not list an Astro route as a fragment producer. JSON and HTML for the same resource are separate rows when both exist.

## Authorization (RBAC)

Authentication and authorization are two separate steps ([[adr-10-auth]]): Cognito opens a Django session (authentication); Django Group membership decides what that session may reach (authorization). A permission decision is read from a Django Group only — never a Cognito claim ([[adr-10-auth]] rule 2). The Auth column of every feedlot row below names the **DRF permission class** that gates it; that class maps Groups to read/write on its area.

The six operational roles and the whole read/write matrix live in exactly one place — `backend/apps/users/roles.py` ([[adr-44-field-operational-roles]] decision 1). This section is a reference index into that file, not a second source of truth; when the two disagree, `roles.py` wins and this table is the defect. `admins` passes every class (the standing superset, [[adr-10-auth]]); a role-less authenticated session reaches nothing but `/` ([[adr-20-authorization-lobby]]).

**Roles** ([[GLOSSARY]] canonical names, provisioned by migration `users.0007`): `field_managers` (the field foreman — reads all operations, posts charges/payments), `feed_operators` (the mixer operative — serves feed, runs the pen loop), `lot_owners` (a boarding client — READ-ONLY, confined to its own bound `Client`), `field_admins` (loads merchandise into feed + input stock), `feedlot_owners` (the owner — reads across every client and rubro), `workshop` (machinery, maintenance, fuel, alfalfa/crops).

**Permission classes** (area → who reads / who writes; `admins` always passes):

| Class | Area (endpoints) | Read groups | Write groups |
|---|---|---|---|
| `LivestockAccess` | animals, lots, intakes, weighings, deaths, exits | field_managers, feed_operators, field_admins, feedlot_owners | field_managers |
| `FeedCatalogAccess` | feed-types | field_managers, feed_operators, field_admins, feedlot_owners | field_managers, field_admins |
| `FeedDeliveryAccess` | feed-deliveries (merchandise into feed stock) | field_managers, field_admins, feedlot_owners | field_managers, field_admins |
| `FeedExecutionAccess` | feedings, feed-stock (serve at the mixer) | field_managers, feed_operators, field_admins, feedlot_owners | field_managers, feed_operators |
| `FeedyardAccess` | pens, rations, loading-orders, bunk-scores, pen-placements | field_managers, feed_operators, feedlot_owners | field_managers, feed_operators |
| `SanitaryAccess` | health-products, health-events, sanitary-plans, sanitary-plan-items, plan-enrollments | field_managers, feed_operators, feedlot_owners | field_managers |
| `BreedingAccess` | services, pregnancy-checks, calvings, weanings, iatf-protocols, iatf-protocol-steps | field_managers, feed_operators, feedlot_owners | field_managers, feed_operators |
| `GeneticsAccess` | sires, breeding-values, semen-batches, semen-movements, semen-sales, embryo-batches, embryo-movements, embryo-flushes | field_managers, feedlot_owners | field_managers |
| `InventoryAccess` | input-types, input-movements (merchandise into input stock) | field_managers, field_admins, feedlot_owners | field_managers, field_admins |
| `WeatherAccess` | weather-logs | field_managers, field_admins, feedlot_owners, workshop | field_managers, field_admins |
| `CropsAccess` | pivots, crops, cuttings, field-tasks (alfalfa) | field_managers, workshop, feedlot_owners | field_managers, workshop |
| `MachineryAccess` | machines, maintenance-events (machinery, fuel, repairs) | field_managers, workshop, feedlot_owners | field_managers, workshop |
| `ExpensesAccess` | expenses (extra charges: labor/fuel/machinery billed to a client) | field_managers, workshop, feedlot_owners | field_managers, workshop |
| `LedgerReadAccess` | ledger-entries (immutable, read-only) | field_managers, feedlot_owners | — (nobody: entries are never written over HTTP) |
| `LedgerWriteAccess` | payments, payment-allocations (the "carga de deudas") | field_managers, feedlot_owners | field_managers |
| `MarketAccess` | market-sources, market-prices | field_managers, feed_operators, field_admins, feedlot_owners | field_managers, field_admins |
| `FxAccess` | fx-rates | field_managers, field_admins, feedlot_owners | field_managers, field_admins |
| `TraceabilityAccess` | establishments, transit-documents, caravanas | field_managers, feedlot_owners | field_managers |
| `NotificationsAccess` | notifications | field_managers, feedlot_owners | field_managers |
| `AdvisorAccess` | advisors, advisor-reports (generative, `?client=` filtered) | field_managers, feedlot_owners | field_managers |
| `AssistantAccess` | conversations (generative, `?client=` filtered); ALSO the `lot_owners` portal — the third client-keyed surface that surface reaches ([[adr-45-lot-owner-assistant-access]]), scoped to its bound client | field_managers, feedlot_owners; `lot_owners` read ONLY their bound client | field_managers; `lot_owners` ask ONLY on their bound client's threads |
| `ClientDirectoryAccess` | clients (the roster + CRUD) | field_managers, field_admins, feedlot_owners | field_managers |
| `ClientScopedReadPermission` | clients/{id}/{account,ledger,outstanding}, clients/{id}/metrics/\* | staff (field_managers, feedlot_owners, field_admins, feed_operators) read any; `lot_owners` reads ONLY its bound client | — (read-only portal) |

> [!important] The per-tenant boundary: `ClientScopedReadPermission` and `AssistantAccess`
> Two classes enforce the `lot_owners` tenant confinement, identically and failing closed. **`ClientScopedReadPermission`** gates the read portal (`/api/clients/{id}/…`, keyed by the route pk): a `lot_owners` session reads a route **only** when `{id}` equals the single `Client` bound to its `AccessRequest` ([[adr-44-field-operational-roles]] decisions 3–4). **`AssistantAccess`** extends the same confinement to the asesor (`/api/conversations/…`, keyed by the `?client=`/body value on list-create and by the conversation's own client on a detail route): a `lot_owners` session may read and ask, but ONLY over its bound client's threads — the asesor is read-only over domain data (adr-35 decision 1), so asking never mutates a client's records. This third client-keyed portal surface is authorized by [[adr-45-lot-owner-assistant-access]], the additive ADR that extends the "exactamente" route list of [[adr-44-field-operational-roles]] decision 3 (métricas + cuenta + asesor) by the vehicle that decision itself requires — a new ADR, never a local exception ([[adr-20-authorization-lobby]] rule 2). In both classes an unbound session or a mismatch is **403 — it fails closed**, never "all clients". Staff roles are internal, not tenants, and reach any client (decision 5). The client roster (`ClientDirectoryAccess`) is closed to `lot_owners` entirely — it would list every client. The **generative advisor reports** (`AdvisorAccess`) stay staff-only — a `lot_owners` session never generates the analyst's text, only reads its own metrics and threads. Enforced in the backend, per request, reading Django Groups only ([[adr-10-auth]] rule 2, [[adr-20-authorization-lobby]] rule 4).

The router (`CanUseRouter`, actuator tier) and the auth/health/m365 surface keep their own gates as declared in their rows — they are governed by [[adr-15-chatbot-two-tier]], [[adr-10-auth]], and [[adr-13-m365-graph]], not by this matrix.

## Endpoints

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/health/` | `HealthCheckView` | — | none | Liveness probe for ALB target group; returns 200 when the service is up. |
| GET | `/accounts/login/` | `LoginView` | — | none | Starts the OIDC authorization-code redirect straight to Google via Cognito's federated IdP, skipping the hosted-UI chooser ([[AUTH]]). Contract below. |
| GET | `/accounts/callback/` | `CallbackView` | — | none | OIDC redirect target: verifies the ID token, fetches `/oauth2/userInfo` for federated-IdP attributes (`picture`), mirrors identity claims, opens the Django session ([[AUTH]]). Contract below. |
| POST | `/accounts/logout/` | `LogoutView` | — | session | Flushes the Django session and redirects through the Cognito logout endpoint ([[AUTH]]). POST-only (CSRF-protected); a session flush is a state change. Contract below. |
| GET | `/accounts/dev-login/` | `DevLoginView` | — | none | **DEBUG-only** dev login; same `get_or_create` + session as the real flow, absent from production images ([[AUTH]]). Contract below. |
| GET | `/api/me/` | `MeView` | `UserSerializer` | session | Current session identity — the logged-in user and its Django groups. Contract below. |
| PATCH | `/api/me/` | `MeView` | `UserSerializer` (write fields: `nickname`, `avatar_visible`, `chat_drawer_enabled`, `theme_config`) | session | Partial update of the profile-owned fields. Read-only fields (`sub`, `email`, `given_name`, `family_name`, `picture`, `groups`) are rejected if present with a non-matching value — `400`, never silently ignored. `no-store`. |
| GET | `/api/restricted/` | `RestrictedView` | — | session; `IsInAdminsGroup` | RBAC probe: 200 for members of the `admins` group, 403 otherwise — decided by Django Groups, never a Cognito claim ([[adr-10-auth]]). Contract below. |
| GET | `/api/m365/hello/` | `HelloView` | — | none (`AllowAny`, named exception, [[adr-13-m365-graph]]) | App-only Microsoft Graph read of workbook cell A1; plain text `Hello` on success. Contract below. |
| GET | `/api/m365/world/` | `WorldView` | — | none (`AllowAny`, named exception, [[adr-13-m365-graph]]) | App-only Microsoft Graph read of workbook cell C3; plain text `World` on success. Contract below. |
| POST | `/api/router/route/` | `RouteView` | `RouteRequestSerializer` | session; `CanUseRouter` (`admins` or `ai_operators` Django group) | Chatbot **choosing tier**, async ([[adr-16-async-mandatory]]): takes a user utterance, returns one of the four closed outcomes only — never free text ([[adr-15-chatbot-two-tier]]). RBAC gate: authenticated AND member of `admins` or `ai_operators` — `ai_operators` is router-only, never added to any other permission class. Per-user cooldown (`THROTTLE_COOLDOWN_SECONDS`, default `2`) plus a silent, async rate-abuse block (`ROUTER_RATE_*`, [[VARIABLES]]) — both return `429`, indistinguishable to the caller. Contract below. |
| POST | `/api/assistant/ask/` | `AskView` | `AskRequestSerializer` | session; `CanUseAssistant` | Page-context assistant — the **generating tier**, read-only forever ([[adr-55-page-context-assistant]]), async ([[adr-16-async-mandatory]]). Takes an utterance plus the current page path and returns grounded prose with links drawn from a closed, permission-filtered registry. Holds no actuator right and mutates nothing ([[adr-15-chatbot-two-tier]] rule 1). Context is the page's **identity only** — never page text (adr-55 rule 4). Also requires the per-user `chat_drawer_enabled` opt-in, which is a preference and not authority (adr-55 rule 7). Reuses the router's `CooldownThrottle` and silent rate-abuse block — both `429`. Contract below. |
| GET | `/admin/` | `admin.site.urls` (mount) | — | session; `is_staff` (Django admin's own gate) | Django admin site — the whole `django.contrib.admin` sub-tree mounted at the `/admin/` prefix (owner decision 2026-07-14, issue #83). One row for the mount; its internal routes are Django's own, not per-row API surface. Anonymous requests redirect to `/admin/login/`. That login form authenticates exactly one account: the bootstrap superuser ([[adr-10-auth]] rule 8 named exception) — every other user has an unusable password and enters only via the Cognito session flow. Authenticated admin responses are `no-store` ([[CACHE]]). |

## Feedlot domain endpoints (Phases 1–5)

The feedlot is built as domain apps on the template spine ([[adr-24-feedlot-domain]] rule 1): the shared spine `clients` + `ledger` + `market` + `advisors`, the cattle domain `livestock` + `feed` + `sanitary`, and the read-only `metrics`. Authentication is the Django session opened by Cognito ([[adr-10-auth]]); authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]). Every authenticated response is `no-store` ([[CACHE]] rule 4). DRF list endpoints return a plain JSON array (no pagination wrapper). Method surface follows the app's posture: **catalogs** (`FeedType`, `HealthProduct`, `MarketSource`, `Client`) are full-CRUD `ModelViewSet`s — the only editable tables ([[adr-24-feedlot-domain]] rule 3); **operational events** expose only `list`/`retrieve`/`create` and deliberately no `update`/`destroy`, because a fact is corrected by a new fact, never mutated ([[adr-24-feedlot-domain]] rule 3, [[adr-28-animal-lifecycle-and-sanitary]]); **metrics** are read-only `GET` derivations ([[adr-29-metrics-derivation]]).

> [!note] Documentation debt closed here
> The Phase 1–5 route surface below existed in code (`apps/{clients,ledger,livestock,feed,sanitary,market,metrics,advisors}/urls.py`) before it was declared in this file — an [[adr-51-api-and-backend]] rule 1 gap accrued across those phases. This section records the surface as-built; it introduces no new route.

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/clients/` | `ClientViewSet` | `ClientSerializer` | `ClientDirectoryAccess` | List clients (feedlot account holders). |
| POST | `/api/clients/` | `ClientViewSet` | `ClientSerializer` | `ClientDirectoryAccess` | Create a client; its `Account` is auto-created by a `post_save` signal ([[adr-25-account-ledger]]). |
| GET | `/api/clients/{id}/` | `ClientViewSet` | `ClientSerializer` | `ClientDirectoryAccess` | Retrieve one client, including `balance` derived from the ledger. |
| PUT | `/api/clients/{id}/` | `ClientViewSet` | `ClientSerializer` | `ClientDirectoryAccess` | Replace a client's editable fields (catalog-like row, [[adr-24-feedlot-domain]] rule 3). |
| PATCH | `/api/clients/{id}/` | `ClientViewSet` | `ClientSerializer` | `ClientDirectoryAccess` | Partial update of a client's editable fields. |
| DELETE | `/api/clients/{id}/` | `ClientViewSet` | `ClientSerializer` | `ClientDirectoryAccess` | Delete a client. |
| GET | `/api/clients/{id}/account/` | `ClientViewSet.account` | — | `ClientScopedReadPermission` | Detail action: the client's current-account summary (balance = Σ debits − Σ credits, [[adr-25-account-ledger]] rule 2). |
| GET | `/api/clients/{id}/ledger/` | `ClientViewSet.ledger` | — | `ClientScopedReadPermission` | Detail action: the client's immutable `LedgerEntry` rows ([[adr-25-account-ledger]] rule 1). |
| GET | `/api/clients/{id}/metrics/summary/` | `SummaryView` | — | `ClientScopedReadPermission` | Derived summary for a client + period (balance, herd, cost, conversion, mortality, inconsistencies). Null-contract, [[metrics-null-contract]]. |
| GET | `/api/clients/{id}/metrics/daily-cost/` | `DailyCostView` | — | `ClientScopedReadPermission` | Derived cost series over the period. Optional `?bucket=day\|week\|month` (default `day`) aggregates the same debits into calendar buckets — it never re-derives them ([[adr-29-metrics-derivation]] rule 1). Optional `?lot=` narrows to the debits attributable to one lot through the generic `source_kind`/`source_id` link ([[adr-49-domain-layer-and-growth-by-addition]] rule 4); what cannot be attributed is reported in `unattributed`, never dropped. Null-contract. |
| GET | `/api/clients/{id}/metrics/growth/` | `GrowthView` | — | `ClientScopedReadPermission` | Derived growth (kilos gained, skipped non-measurable segments, [[adr-29-metrics-derivation]] rule 3). Null-contract. |
| GET | `/api/clients/{id}/metrics/growth-series/` | `GrowthSeriesView` | — | `ClientScopedReadPermission` | Derived per-weighing growth series for the client's lots and animals. Optional `?lot=` narrows to one lot. Null-contract, [[metrics-null-contract]]. Contract below. |
| GET | `/api/clients/{id}/metrics/conversion/` | `ConversionView` | — | `ClientScopedReadPermission` | Derived feed conversion. Optional `?lot=` scopes both the kilos fed and the kilos gained to one lot, so the ratio is read per lot rather than per client. Returns `null` + reason when not computable ([[adr-29-metrics-derivation]] rule 2). |
| GET | `/api/clients/{id}/metrics/mortality/` | `MortalityView` | — | `ClientScopedReadPermission` | Derived mortality rate (0..1) + entered head. Null-contract. |
| GET | `/api/clients/{id}/metrics/account/` | `AccountEvolutionView` | — | `ClientScopedReadPermission` | Derived account-balance evolution series (points of date + balance). Null-contract. |
| GET | `/api/ledger-entries/` | `LedgerEntryViewSet` | `LedgerEntrySerializer` | `LedgerReadAccess` | List immutable ledger entries (filter `?client=`); read-only — entries are never edited ([[adr-25-account-ledger]] rule 1). |
| GET | `/api/ledger-entries/{id}/` | `LedgerEntryViewSet` | `LedgerEntrySerializer` | `LedgerReadAccess` | Retrieve one ledger entry. |
| GET | `/api/payments/` | `PaymentViewSet` | `PaymentSerializer` | `LedgerWriteAccess` | List payments (filter `?client=`; each posts a `credit` entry, [[adr-25-account-ledger]] rule 7). |
| POST | `/api/payments/` | `PaymentViewSet` | `PaymentSerializer` | `LedgerWriteAccess` | Register a payment; posts a `credit` `LedgerEntry` reducing the balance. |
| GET | `/api/payments/{id}/` | `PaymentViewSet` | `PaymentSerializer` | `LedgerWriteAccess` | Retrieve one payment. |
| GET | `/api/animals/` | `AnimalViewSet` | `AnimalSerializer` | `LivestockAccess` | List individual animals (filter `?client=`). |
| POST | `/api/animals/` | `AnimalViewSet` | `AnimalSerializer` | `LivestockAccess` | Create an animal ([[adr-26-livestock-individual-and-lot]]). |
| GET | `/api/animals/{id}/` | `AnimalViewSet` | `AnimalSerializer` | `LivestockAccess` | Retrieve one animal; `current_weight` derived from latest weighing (rule 5). |
| PUT | `/api/animals/{id}/` | `AnimalViewSet` | `AnimalSerializer` | `LivestockAccess` | Replace an animal's fields. See [[feedlot-mutation-caveat]]. |
| PATCH | `/api/animals/{id}/` | `AnimalViewSet` | `AnimalSerializer` | `LivestockAccess` | Partial update of an animal. See [[feedlot-mutation-caveat]]. |
| DELETE | `/api/animals/{id}/` | `AnimalViewSet` | `AnimalSerializer` | `LivestockAccess` | Delete an animal. See [[feedlot-mutation-caveat]]. |
| GET | `/api/animals/{id}/growth/` | `AnimalViewSet.growth` | — | `LivestockAccess` | Detail action: derived per-head growth across successive weighings ([[adr-26-livestock-individual-and-lot]] rule 5). |
| GET | `/api/lots/` | `LotViewSet` | `LotSerializer` | `LivestockAccess` | List lots (filter `?client=`); counters `head_count`/`total_weight` are event-maintained (rule 4). |
| POST | `/api/lots/` | `LotViewSet` | `LotSerializer` | `LivestockAccess` | Create a lot ([[adr-26-livestock-individual-and-lot]]). |
| GET | `/api/lots/{id}/` | `LotViewSet` | `LotSerializer` | `LivestockAccess` | Retrieve one lot. |
| PUT | `/api/lots/{id}/` | `LotViewSet` | `LotSerializer` | `LivestockAccess` | Replace a lot's fields. See [[feedlot-mutation-caveat]]. |
| PATCH | `/api/lots/{id}/` | `LotViewSet` | `LotSerializer` | `LivestockAccess` | Partial update of a lot. See [[feedlot-mutation-caveat]]. |
| DELETE | `/api/lots/{id}/` | `LotViewSet` | `LotSerializer` | `LivestockAccess` | Delete a lot. See [[feedlot-mutation-caveat]]. |
| GET | `/api/lots/{id}/growth/` | `LotViewSet.growth` | — | `LivestockAccess` | Detail action: derived lot growth per head; `null` + reason when head count changed between weighings ([[adr-28-animal-lifecycle-and-sanitary]] decision 2). |
| POST | `/api/intakes/` | `IntakeViewSet` | `IntakeSerializer` | `LivestockAccess` | Register a cattle intake, `mode` ∈ {`individual`, `lot`}; creates `Animal`s or creates/updates a `Lot` through the service ([[adr-26-livestock-individual-and-lot]] rule 1 — "creates **or updates**"). In `lot` mode the body carries EITHER a new `code` (creates an anonymous lot; `code` unique per client) OR an existing `lot` id (adds `head_count`/`total_weight` to that lot's event-maintained counters, rule 4). Create-only. |
| GET | `/api/weighings/` | `WeighingViewSet` | `WeighingSerializer` | `LivestockAccess` | List weighings (immutable lifecycle event). |
| GET | `/api/weighings/{id}/` | `WeighingViewSet` | `WeighingSerializer` | `LivestockAccess` | Retrieve one weighing. |
| POST | `/api/weighings/` | `WeighingViewSet` | `WeighingWriteSerializer` | `LivestockAccess` | Register a weighing for exactly one `animal` XOR `lot` ([[adr-26-livestock-individual-and-lot]] rule 3); routes to `register_weighing`. No update/destroy ([[adr-28-animal-lifecycle-and-sanitary]]). |
| GET | `/api/deaths/` | `DeathViewSet` | `DeathSerializer` | `LivestockAccess` | List deaths (immutable lifecycle event). |
| GET | `/api/deaths/{id}/` | `DeathViewSet` | `DeathSerializer` | `LivestockAccess` | Retrieve one death. |
| POST | `/api/deaths/` | `DeathViewSet` | `DeathWriteSerializer` | `LivestockAccess` | Register a death for one `animal` XOR `lot`; posts no ledger entry ([[adr-28-animal-lifecycle-and-sanitary]] decision 3). |
| GET | `/api/exits/` | `ExitViewSet` | `ExitSerializer` | `LivestockAccess` | List exits (immutable lifecycle event). |
| GET | `/api/exits/{id}/` | `ExitViewSet` | `ExitSerializer` | `LivestockAccess` | Retrieve one exit. |
| POST | `/api/exits/` | `ExitViewSet` | `ExitWriteSerializer` | `LivestockAccess` | Register an exit for one `animal` XOR `lot`. A `kind=sale` exit settles through the ledger ([[adr-43-sale-settlement]]): a boarding client posts an engorde-commission `service` debit (`commission_pct`×kilos_gained×`sale_price_per_kg`), own cattle post a `sale` credit (`weight`×`sale_price_per_kg`) on the own account. Missing inputs → no posting (honest cut, [[adr-29-metrics-derivation]]). Deaths and non-sale exits post nothing ([[adr-28-animal-lifecycle-and-sanitary]] decision 3, as amended). |
| GET | `/api/feed-types/` | `FeedTypeViewSet` | `FeedTypeSerializer` | `FeedCatalogAccess` | List feed-type catalog rows (editable, [[adr-24-feedlot-domain]] rule 3). |
| POST | `/api/feed-types/` | `FeedTypeViewSet` | `FeedTypeSerializer` | `FeedCatalogAccess` | Create a feed type. |
| GET | `/api/feed-types/{id}/` | `FeedTypeViewSet` | `FeedTypeSerializer` | `FeedCatalogAccess` | Retrieve one feed type. |
| PUT | `/api/feed-types/{id}/` | `FeedTypeViewSet` | `FeedTypeSerializer` | `FeedCatalogAccess` | Replace a feed type (catalog edit). |
| PATCH | `/api/feed-types/{id}/` | `FeedTypeViewSet` | `FeedTypeSerializer` | `FeedCatalogAccess` | Partial update of a feed type. |
| DELETE | `/api/feed-types/{id}/` | `FeedTypeViewSet` | `FeedTypeSerializer` | `FeedCatalogAccess` | Delete a feed type. |
| GET | `/api/feed-deliveries/` | `FeedDeliveryViewSet` | `FeedDeliverySerializer` | `FeedDeliveryAccess` | List feed deliveries into own stock. |
| POST | `/api/feed-deliveries/` | `FeedDeliveryViewSet` | `FeedDeliverySerializer` | `FeedDeliveryAccess` | Register a feed delivery (an `in` stock movement); routes to `register_delivery`. Create-only. |
| GET | `/api/feedings/` | `FeedingEventViewSet` | `FeedingEventSerializer` | `FeedExecutionAccess` | List feeding events (filter `?client=`). |
| POST | `/api/feedings/` | `FeedingEventViewSet` | `FeedingEventSerializer` | `FeedExecutionAccess` | Register a feeding for one `animal` XOR `lot`; `origin=own_stock` posts a debit + `out` movement, `origin=client_stock` posts only the `out` movement (no charge) — [[adr-25-account-ledger]] rule 4. Routes to `register_feeding`. Create-only. |
| GET | `/api/feed-stock/` | `feed_stock` | — | `FeedExecutionAccess` | Derived feed-stock balances by `(owner_kind, client, feed_type)` (filter `?client=`); function view, no model serializer. |
| GET | `/api/health-products/` | `HealthProductViewSet` | `HealthProductSerializer` | `SanitaryAccess` | List health-product catalog rows (editable, [[adr-24-feedlot-domain]] rule 3). The `sanitary` app is named to avoid the `/api/health/` liveness collision ([[adr-28-animal-lifecycle-and-sanitary]] decision 4). |
| POST | `/api/health-products/` | `HealthProductViewSet` | `HealthProductSerializer` | `SanitaryAccess` | Create a health product. |
| GET | `/api/health-products/{id}/` | `HealthProductViewSet` | `HealthProductSerializer` | `SanitaryAccess` | Retrieve one health product. |
| PUT | `/api/health-products/{id}/` | `HealthProductViewSet` | `HealthProductSerializer` | `SanitaryAccess` | Replace a health product (catalog edit). |
| PATCH | `/api/health-products/{id}/` | `HealthProductViewSet` | `HealthProductSerializer` | `SanitaryAccess` | Partial update of a health product. |
| DELETE | `/api/health-products/{id}/` | `HealthProductViewSet` | `HealthProductSerializer` | `SanitaryAccess` | Delete a health product. |
| GET | `/api/health-events/` | `HealthEventViewSet` | `HealthEventSerializer` | `SanitaryAccess` | List health events (immutable). |
| GET | `/api/health-events/{id}/` | `HealthEventViewSet` | `HealthEventSerializer` | `SanitaryAccess` | Retrieve one health event. |
| POST | `/api/health-events/` | `HealthEventViewSet` | `HealthEventSerializer` | `SanitaryAccess` | Register a health application; always posts a `debit` — sanitary inputs are always the feedlot's ([[adr-28-animal-lifecycle-and-sanitary]] decision 5). Create-only. |
| GET | `/api/market-sources/` | `MarketSourceViewSet` | `MarketSourceSerializer` | `MarketAccess` | List reference-price source catalog rows (editable). |
| POST | `/api/market-sources/` | `MarketSourceViewSet` | `MarketSourceSerializer` | `MarketAccess` | Create a market source. |
| GET | `/api/market-sources/{id}/` | `MarketSourceViewSet` | `MarketSourceSerializer` | `MarketAccess` | Retrieve one market source. |
| PUT | `/api/market-sources/{id}/` | `MarketSourceViewSet` | `MarketSourceSerializer` | `MarketAccess` | Replace a market source. |
| PATCH | `/api/market-sources/{id}/` | `MarketSourceViewSet` | `MarketSourceSerializer` | `MarketAccess` | Partial update of a market source. |
| DELETE | `/api/market-sources/{id}/` | `MarketSourceViewSet` | `MarketSourceSerializer` | `MarketAccess` | Delete a market source. |
| GET | `/api/market-prices/` | `MarketPriceViewSet` | `MarketPriceSerializer` | `MarketAccess` | List reference prices (filter `?source=`, `?category=`, `?date=`); idempotent per `(source, category, date)` ([[adr-30-market-prices-connectors]] rule 6). |
| GET | `/api/market-prices/{id}/` | `MarketPriceViewSet` | `MarketPriceSerializer` | `MarketAccess` | Retrieve one market price. |
| POST | `/api/market-prices/` | `MarketPriceViewSet` | `MarketPriceSerializer` | `MarketAccess` | Create/ingest a market price row. |
| GET | `/api/advisors/` | `AdvisorViewSet` | `AdvisorSerializer` | `AdvisorAccess` | List advisor catalog rows (`livestock`, `finance`, `admin`) — read-only ([[adr-27-advisors-generative]]). |
| GET | `/api/advisors/{id}/` | `AdvisorViewSet` | `AdvisorSerializer` | `AdvisorAccess` | Retrieve one advisor. |
| GET | `/api/advisor-reports/` | `AdvisorReportViewSet` | `AdvisorReportSerializer` | `AdvisorAccess` | List persisted advisor reports (filter `?client=`) — each is the auditable record of one generation ([[adr-27-advisors-generative]] rule 3). |
| GET | `/api/advisor-reports/{id}/` | `AdvisorReportViewSet` | `AdvisorReportSerializer` | `AdvisorAccess` | Retrieve one advisor report (reading does not re-infer, [[adr-31-advisors-implementation]] decision 5). |
| POST | `/api/advisor-reports/` | `AdvisorReportViewSet` | `AdvisorReportSerializer` | `AdvisorAccess` | Generate an advisor report over a backend-assembled per-client snapshot ([[adr-31-advisors-implementation]] decisions 1–2); async Bedrock inference ([[adr-16-async-mandatory]]). |

## Feedlot domain endpoints (Phase 6 — multi-rubro)

Fase 6 adds two rubros on the same spine ([[adr-32-multi-rubro-assets]]): `crops` (alfalfa on pivots) and `machinery`. Authentication is the session ([[adr-10-auth]]); authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]). Every response `no-store` ([[CACHE]] rule 4), lists as plain JSON arrays. **Catalogs** `Pivot`/`Crop`/`Machine` are full-CRUD `ModelViewSet`s (editable master data — "cargar círculos" is creating pivots, [[adr-32-multi-rubro-assets]] decision 6); **operational events** `Cutting`/`FieldTask`/`MaintenanceEvent` expose only `list`/`retrieve`/`create`, no `update`/`destroy` (a fact is corrected by a new fact, [[adr-24-feedlot-domain]] rule 3). `FieldTask` and `MaintenanceEvent` post a `service` `debit` through the generic `(source_kind, source_id)` seam ([[adr-32-multi-rubro-assets]] decisions 3, 5); `Cutting` posts no ledger entry (decision 4). The shared `assets` app contributes abstract bases only ([[adr-32-multi-rubro-assets]] decision 1) and exposes no endpoints.

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/pivots/` | `PivotViewSet` | `PivotSerializer` | `CropsAccess` | List center-pivot circles (editable catalog, [[adr-32-multi-rubro-assets]] decision 6). |
| POST | `/api/pivots/` | `PivotViewSet` | `PivotSerializer` | `CropsAccess` | Create a pivot ("cargar círculo"). |
| GET | `/api/pivots/{id}/` | `PivotViewSet` | `PivotSerializer` | `CropsAccess` | Retrieve one pivot. |
| PUT | `/api/pivots/{id}/` | `PivotViewSet` | `PivotSerializer` | `CropsAccess` | Replace a pivot. |
| PATCH | `/api/pivots/{id}/` | `PivotViewSet` | `PivotSerializer` | `CropsAccess` | Partial update of a pivot (e.g. `status=retired`). |
| DELETE | `/api/pivots/{id}/` | `PivotViewSet` | `PivotSerializer` | `CropsAccess` | Delete a pivot. |
| GET | `/api/crops/` | `CropViewSet` | `CropSerializer` | `CropsAccess` | List crops/plantings (filter `?pivot=`). Editable catalog. |
| POST | `/api/crops/` | `CropViewSet` | `CropSerializer` | `CropsAccess` | Create a crop on a pivot (`species` ∈ `alfalfa`\|`other`). |
| GET | `/api/crops/{id}/` | `CropViewSet` | `CropSerializer` | `CropsAccess` | Retrieve one crop. |
| PUT | `/api/crops/{id}/` | `CropViewSet` | `CropSerializer` | `CropsAccess` | Replace a crop. |
| PATCH | `/api/crops/{id}/` | `CropViewSet` | `CropSerializer` | `CropsAccess` | Partial update of a crop. |
| DELETE | `/api/crops/{id}/` | `CropViewSet` | `CropSerializer` | `CropsAccess` | Delete a crop. |
| GET | `/api/cuttings/` | `CuttingViewSet` | `CuttingSerializer` | `CropsAccess` | List cutting (harvest) events (filter `?crop=`). |
| GET | `/api/cuttings/{id}/` | `CuttingViewSet` | `CuttingSerializer` | `CropsAccess` | Retrieve one cutting. |
| POST | `/api/cuttings/` | `CuttingViewSet` | `CuttingWriteSerializer` | `CropsAccess` | Register a cutting/harvest on a crop; posts no ledger entry ([[adr-32-multi-rubro-assets]] decision 4). Create-only. |
| GET | `/api/field-tasks/` | `FieldTaskViewSet` | `FieldTaskSerializer` | `CropsAccess` | List field tasks (filter `?pivot=`, `?client=`). |
| GET | `/api/field-tasks/{id}/` | `FieldTaskViewSet` | `FieldTaskSerializer` | `CropsAccess` | Retrieve one field task. |
| POST | `/api/field-tasks/` | `FieldTaskViewSet` | `FieldTaskWriteSerializer` | `CropsAccess` | Register a field task (tarea) on a pivot; posts a `service` `debit` via `register_field_task` ([[adr-32-multi-rubro-assets]] decisions 3, 5). Create-only. |
| GET | `/api/machines/` | `MachineViewSet` | `MachineSerializer` | `MachineryAccess` | List machines (editable catalog). |
| POST | `/api/machines/` | `MachineViewSet` | `MachineSerializer` | `MachineryAccess` | Create a machine. |
| GET | `/api/machines/{id}/` | `MachineViewSet` | `MachineSerializer` | `MachineryAccess` | Retrieve one machine. |
| PUT | `/api/machines/{id}/` | `MachineViewSet` | `MachineSerializer` | `MachineryAccess` | Replace a machine. |
| PATCH | `/api/machines/{id}/` | `MachineViewSet` | `MachineSerializer` | `MachineryAccess` | Partial update of a machine (e.g. `status=retired`). |
| DELETE | `/api/machines/{id}/` | `MachineViewSet` | `MachineSerializer` | `MachineryAccess` | Delete a machine. |
| GET | `/api/maintenance-events/` | `MaintenanceEventViewSet` | `MaintenanceEventSerializer` | `MachineryAccess` | List maintenance events (filter `?machine=`, `?client=`). |
| GET | `/api/maintenance-events/{id}/` | `MaintenanceEventViewSet` | `MaintenanceEventSerializer` | `MachineryAccess` | Retrieve one maintenance event. |
| POST | `/api/maintenance-events/` | `MaintenanceEventViewSet` | `MaintenanceEventWriteSerializer` | `MachineryAccess` | Register a maintenance event (mantenimiento) on a machine; posts a `service` `debit` via `register_maintenance` ([[adr-32-multi-rubro-assets]] decisions 3, 5). Create-only. |

## Feedlot domain endpoints (Phase 4d — extra expenses / gastos)

The app `expenses` records **extra charges** (labor, fuel, machinery, other) billed directly to a client's current account. It is the in-doctrine rendering of the field manager's "carga de deudas" ([[adr-44-field-operational-roles]] decision 6): charges enter through an immutable **event** that posts a `service` `debit` via the ledger's generic `(source_kind, source_id)` seam ([[adr-24-feedlot-domain]] rule 4, `source_kind="expense_event"`) — never a manual ledger debit and never a mutation of an existing entry ([[adr-25-account-ledger]] rule 1). `ExpenseEvent` reuses the shared `CostedEvent` base ([[adr-32-multi-rubro-assets]] decision 1): it snapshots `unit_price`×`quantity` at posting time (labor = horas×precio/hora; fuel = litros×precio/litro; machinery = cantidad×precio), so a later price change never rewrites the charge ([[adr-25-account-ledger]] rule 3). An optional `lot` attributes the expense to one lot of the client (null = the whole client, "todos"). Authentication is the session ([[adr-10-auth]]); authorization is per-area RBAC (see [Authorization (RBAC)](#authorization-rbac)). The event is immutable: `list`/`retrieve`/`create` only, no `update`/`destroy` ([[adr-24-feedlot-domain]] rule 3). Every response `no-store` ([[CACHE]] rule 4).

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/expenses/` | `ExpenseEventViewSet` | `ExpenseEventSerializer` | `ExpensesAccess` | List extra-expense events (filter `?client=`, `?lot=`, `?category=`). |
| GET | `/api/expenses/{id}/` | `ExpenseEventViewSet` | `ExpenseEventSerializer` | `ExpensesAccess` | Retrieve one expense event. |
| POST | `/api/expenses/` | `ExpenseEventViewSet` | `ExpenseEventWriteSerializer` | `ExpensesAccess` | Register an extra expense billed to a client (`category` ∈ `labor`\|`fuel`\|`machinery`\|`other`, optional `lot`); posts a `service` `debit` via `register_expense` ([[adr-44-field-operational-roles]] decision 6, [[adr-24-feedlot-domain]] rule 4). Create-only. |

## Feedlot domain endpoints (Phase 7 — feedyard operating loop)

Fase 7 adds the daily pen operating loop ([[adr-33-feedyard-operating-loop]]): the app `feedyard` owns pens, rations and the plan/monitor events. Authentication is the session ([[adr-10-auth]]); authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]). Every response `no-store` ([[CACHE]] rule 4), lists as plain JSON arrays. **Catalogs** `Pen`/`Ration` are full-CRUD `ModelViewSet`s (editable master data, [[adr-33-feedyard-operating-loop]] decision 5); ration lines are edited nested under their `Ration`. **Operational events** `LoadingOrder`/`BunkScore` expose only `list`/`retrieve`/`create` — a fact is corrected by a new fact ([[adr-24-feedlot-domain]] rule 3). No `feedyard` endpoint posts a ledger entry ([[adr-33-feedyard-operating-loop]] decision 1): the plan (`LoadingOrder`) is distinct from the executed, billed `FeedingEvent` (decision 2). The `FeedingEvent` row already declared in Phases 1–5 gains an optional `pen` field, additively (decision 3) — no new endpoint.

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/pens/` | `PenViewSet` | `PenSerializer` | `FeedyardAccess` | List pens/corrales (filter `?status=`). Editable catalog ([[adr-33-feedyard-operating-loop]] decision 5). |
| POST | `/api/pens/` | `PenViewSet` | `PenSerializer` | `FeedyardAccess` | Create a pen (corral). |
| GET | `/api/pens/{id}/` | `PenViewSet` | `PenSerializer` | `FeedyardAccess` | Retrieve one pen. |
| PUT | `/api/pens/{id}/` | `PenViewSet` | `PenSerializer` | `FeedyardAccess` | Replace a pen. |
| PATCH | `/api/pens/{id}/` | `PenViewSet` | `PenSerializer` | `FeedyardAccess` | Partial update of a pen (e.g. `status=inactive`). |
| DELETE | `/api/pens/{id}/` | `PenViewSet` | `PenSerializer` | `FeedyardAccess` | Delete a pen. |
| GET | `/api/rations/` | `RationViewSet` | `RationSerializer` | `FeedyardAccess` | List rations/diets with their nested lines. Editable catalog. |
| POST | `/api/rations/` | `RationViewSet` | `RationSerializer` | `FeedyardAccess` | Create a ration with its `lines` (each `feed_type`, `proportion`, `dry_matter_pct`). |
| GET | `/api/rations/{id}/` | `RationViewSet` | `RationSerializer` | `FeedyardAccess` | Retrieve one ration and its lines. |
| PUT | `/api/rations/{id}/` | `RationViewSet` | `RationSerializer` | `FeedyardAccess` | Replace a ration and its lines. |
| PATCH | `/api/rations/{id}/` | `RationViewSet` | `RationSerializer` | `FeedyardAccess` | Partial update of a ration (e.g. `is_active=false`). |
| DELETE | `/api/rations/{id}/` | `RationViewSet` | `RationSerializer` | `FeedyardAccess` | Delete a ration. |
| GET | `/api/loading-orders/` | `LoadingOrderViewSet` | `LoadingOrderSerializer` | `FeedyardAccess` | List loading orders (filter `?pen=`, `?ration=`). Planned mixer loads. |
| GET | `/api/loading-orders/{id}/` | `LoadingOrderViewSet` | `LoadingOrderSerializer` | `FeedyardAccess` | Retrieve one loading order. |
| POST | `/api/loading-orders/` | `LoadingOrderViewSet` | `LoadingOrderWriteSerializer` | `FeedyardAccess` | Register a loading order (plan) for a pen+ration via `register_loading_order`; posts no ledger entry ([[adr-33-feedyard-operating-loop]] decisions 1, 2). Create-only. |
| GET | `/api/bunk-scores/` | `BunkScoreViewSet` | `BunkScoreSerializer` | `FeedyardAccess` | List bunk (feed-trough) readings (filter `?pen=`). |
| GET | `/api/bunk-scores/{id}/` | `BunkScoreViewSet` | `BunkScoreSerializer` | `FeedyardAccess` | Retrieve one bunk score. |
| POST | `/api/bunk-scores/` | `BunkScoreViewSet` | `BunkScoreWriteSerializer` | `FeedyardAccess` | Register a daily bunk score (0–4) for a pen via `register_bunk_score`; posts no ledger entry. Create-only. |

## Feedlot domain endpoints (Phase 7b — pen placement)

Fase 7b adds **where the cattle are** ([[adr-34-pen-placement]]): `feedyard.PenPlacement` is an immutable event moving an `Animal` or `Lot` into/out of a `Pen`, so pen occupancy is derivable and the pen closeout of [[adr-33-feedyard-operating-loop]] decision 7 gets its missing input. Authentication is the session; authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]). `no-store`, JSON arrays. It is an **operational event**: `list`/`retrieve`/`create` only ([[adr-24-feedlot-domain]] rule 3), and it posts **no ledger entry** ([[adr-34-pen-placement]] decision 3). The write path goes through `register_placement`, which rejects an inactive pen or a non-active animal in the service (decision 4).

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/pen-placements/` | `PenPlacementViewSet` | `PenPlacementSerializer` | `FeedyardAccess` | List placements (filter `?pen=`, `?animal=`, `?lot=`). Cattle-in-pen movements. |
| GET | `/api/pen-placements/{id}/` | `PenPlacementViewSet` | `PenPlacementSerializer` | `FeedyardAccess` | Retrieve one placement. |
| POST | `/api/pen-placements/` | `PenPlacementViewSet` | `PenPlacementWriteSerializer` | `FeedyardAccess` | Register a placement (`direction` in/out, animal XOR lot) via `register_placement`; posts no ledger entry ([[adr-34-pen-placement]] decisions 3, 4). Create-only. |

## Feedlot domain endpoints (Phase 8 — conversational assistant)

Fase 8 activates the **generating tier** seam of [[adr-15-chatbot-two-tier]] rule 9 as a bounded generative capability ([[adr-35-conversational-assistant]]), the multi-turn counterpart of the advisors. The `assistant` app is **READ-ONLY forever**: it produces free analytical text over ONE client's snapshot and never acts, never posts a ledger entry, never flips a switch (adr-15 rule 1, adr-35 decision 1). Authentication is the session; authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]). `no-store`, JSON arrays. A `Conversation` is a per-client thread and a `Message` is a turn: `list`/`retrieve`/`create`, no `update`/`destroy` — a turn is corrected by another turn ([[adr-35-conversational-assistant]] decision 6). Each `assistant` turn is generated over a backend-assembled per-client snapshot ([[adr-35-conversational-assistant]] decisions 2, 4), reusing the advisors' `build_snapshot` so the assistant and the dashboard read the same numbers (decision 3); async Bedrock inference gated by DEBUG ([[adr-16-async-mandatory]], [[adr-35-conversational-assistant]] decision 5).

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/conversations/` | `ConversationViewSet` | `ConversationSerializer` | `AssistantAccess` | List conversations (filter `?client=`). Per-client Q&A threads ([[adr-35-conversational-assistant]] decision 2). |
| GET | `/api/conversations/{id}/` | `ConversationViewSet` | `ConversationSerializer` | `AssistantAccess` | Retrieve one conversation with its turns. |
| POST | `/api/conversations/` | `ConversationViewSet` | `ConversationSerializer` | `AssistantAccess` | Open a new per-client conversation. Create-only. |
| GET | `/api/conversations/{id}/messages/` | `ConversationViewSet` | `MessageSerializer` | `AssistantAccess` | List the thread's turns (reading does not re-infer, [[adr-35-conversational-assistant]] decision 4). |
| POST | `/api/conversations/{id}/messages/` | `ConversationViewSet` | `SendMessageSerializer` | `AssistantAccess` | Send a user turn; generates and returns the assistant's grounded answer over a backend-built snapshot ([[adr-35-conversational-assistant]] decisions 2, 4). |

## Feedlot domain endpoints (Phase 9 — notifications)

Fase 9 adds the **outbound** layer ([[adr-36-notifications-digest]]): a per-client weekly digest rendered from `apps.metrics.summary` (decision 1 — no new metric) and delivered through a channel abstraction gated by DEBUG (decision 2, `MockSender` in DEBUG/tests, `WhatsAppSender` in deploy). A `Notification` is an **immutable delivery record** with `status` ∈ `pending`/`sent`/`failed` — `list`/`retrieve`/`create`, no `update`/`destroy`; a retry is a new notification (decision 3). `notifications` is read-only over domain data and posts **no** ledger entry (decision 4). Authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]); authentication is the session. `no-store`, JSON arrays. Building/sending a digest through `POST` reuses the metrics summary; the `send_weekly_digests` management command fans the same service over every client, isolating per-client failures.

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/notifications/` | `NotificationViewSet` | `NotificationSerializer` | `NotificationsAccess` | List delivery records (filter `?client=`, `?status=`). Immutable send log ([[adr-36-notifications-digest]] decision 3). |
| GET | `/api/notifications/{id}/` | `NotificationViewSet` | `NotificationSerializer` | `NotificationsAccess` | Retrieve one delivery record. |
| POST | `/api/notifications/` | `NotificationViewSet` | `SendNotificationSerializer` | `NotificationsAccess` | Build a client's weekly digest and send it over a channel; creates one immutable record and returns its outcome ([[adr-36-notifications-digest]] decisions 1–3). |

## Feedlot domain endpoints (Phase 10 — inventory & weather)

Fase 10 generalises the feed-stock pattern ([[adr-37-inventory-and-weather]]): `InputType` is an editable catalog of non-feed inputs (diesel, posts, wire, field sanitary) and `InputStockMovement` is an **immutable** in/out event whose sum is the derived stock (decision 1) — CRUD for the catalog, `list`/`retrieve`/`create` for movements (decision 2). Inventory posts **no** ledger entry; a movement's `unit_price` is informational, never a charge (decision 3). `WeatherLog` is an immutable per-date rainfall/weather record, independent of the ledger and the domain (decision 5). Authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]); authentication is the session. `no-store`, JSON arrays. Movements and logs are created through their services, which gate an inactive catalog item and non-positive quantities (decision 4).

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/input-types/` | `InputTypeViewSet` | `InputTypeSerializer` | `InventoryAccess` | List general input catalog items ([[adr-37-inventory-and-weather]] decision 2). |
| POST | `/api/input-types/` | `InputTypeViewSet` | `InputTypeSerializer` | `InventoryAccess` | Create a catalog input type. |
| GET | `/api/input-types/{id}/` | `InputTypeViewSet` | `InputTypeSerializer` | `InventoryAccess` | Retrieve one input type. |
| PUT | `/api/input-types/{id}/` | `InputTypeViewSet` | `InputTypeSerializer` | `InventoryAccess` | Replace an input type (editable catalog). |
| PATCH | `/api/input-types/{id}/` | `InputTypeViewSet` | `InputTypeSerializer` | `InventoryAccess` | Update an input type (e.g. deactivate). |
| DELETE | `/api/input-types/{id}/` | `InputTypeViewSet` | `InputTypeSerializer` | `InventoryAccess` | Delete an input type. |
| GET | `/api/input-movements/` | `InputStockMovementViewSet` | `InputStockMovementSerializer` | `InventoryAccess` | List stock movements (filter `?input_type=`, `?owner_kind=`, `?client=`). Immutable ([[adr-37-inventory-and-weather]] decision 2). |
| GET | `/api/input-movements/{id}/` | `InputStockMovementViewSet` | `InputStockMovementSerializer` | `InventoryAccess` | Retrieve one movement. |
| POST | `/api/input-movements/` | `InputStockMovementViewSet` | `InputStockMovementWriteSerializer` | `InventoryAccess` | Register an in/out movement through the service; gates an inactive input type (decision 4). Posts no ledger entry (decision 3). |
| GET | `/api/weather-logs/` | `WeatherLogViewSet` | `WeatherLogSerializer` | `WeatherAccess` | List weather logs (filter `?site=`). Immutable per-date records ([[adr-37-inventory-and-weather]] decision 5). |
| GET | `/api/weather-logs/{id}/` | `WeatherLogViewSet` | `WeatherLogSerializer` | `WeatherAccess` | Retrieve one weather log. |
| POST | `/api/weather-logs/` | `WeatherLogViewSet` | `WeatherLogWriteSerializer` | `WeatherAccess` | Register a per-date rainfall/weather record through the service. Posts no ledger entry (decision 5). |

## Feedlot domain endpoints (Phase 11 — SENASA traceability)

Fase 11 adds the `traceability` app ([[adr-38-senasa-traceability]]): `Establishment` is an editable RENSPA catalog (CRUD, decision 1); `TransitDocument` (the DT-e) and `Caravana` are **immutable** events — `list`/`retrieve`/`create` (decision 1). The DT-e links an origin RENSPA to a destination RENSPA and posts **no** ledger entry (decision 2); its service gates inactive establishments, a self-transit, a non-positive head count and a duplicate `dte_number` (decision 3). A `Caravana` binds a unique `official_number` to an active `Animal` (decision 4). Authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]); authentication is the session. `no-store`, JSON arrays. No new env vars; no SENASA integration in this cut.

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/establishments/` | `EstablishmentViewSet` | `EstablishmentSerializer` | `TraceabilityAccess` | List RENSPA establishments ([[adr-38-senasa-traceability]] decision 1). |
| POST | `/api/establishments/` | `EstablishmentViewSet` | `EstablishmentSerializer` | `TraceabilityAccess` | Create a catalog establishment. |
| GET | `/api/establishments/{id}/` | `EstablishmentViewSet` | `EstablishmentSerializer` | `TraceabilityAccess` | Retrieve one establishment. |
| PUT | `/api/establishments/{id}/` | `EstablishmentViewSet` | `EstablishmentSerializer` | `TraceabilityAccess` | Replace an establishment (editable catalog). |
| PATCH | `/api/establishments/{id}/` | `EstablishmentViewSet` | `EstablishmentSerializer` | `TraceabilityAccess` | Update an establishment (e.g. deactivate). |
| DELETE | `/api/establishments/{id}/` | `EstablishmentViewSet` | `EstablishmentSerializer` | `TraceabilityAccess` | Delete an establishment. |
| GET | `/api/transit-documents/` | `TransitDocumentViewSet` | `TransitDocumentSerializer` | `TraceabilityAccess` | List DT-e transit documents (filter `?origin=`, `?destination=`). Immutable ([[adr-38-senasa-traceability]] decision 1). |
| GET | `/api/transit-documents/{id}/` | `TransitDocumentViewSet` | `TransitDocumentSerializer` | `TraceabilityAccess` | Retrieve one transit document. |
| POST | `/api/transit-documents/` | `TransitDocumentViewSet` | `TransitDocumentWriteSerializer` | `TraceabilityAccess` | Register a DT-e through the service; gates inactive/equal establishments, non-positive head count, duplicate `dte_number` (decision 3). Posts no ledger entry (decision 2). |
| GET | `/api/caravanas/` | `CaravanaViewSet` | `CaravanaSerializer` | `TraceabilityAccess` | List caravanas (filter `?animal=`). Immutable ([[adr-38-senasa-traceability]] decision 4). |
| GET | `/api/caravanas/{id}/` | `CaravanaViewSet` | `CaravanaSerializer` | `TraceabilityAccess` | Retrieve one caravana. |
| POST | `/api/caravanas/` | `CaravanaViewSet` | `CaravanaWriteSerializer` | `TraceabilityAccess` | Bind a unique official caravan number to an active animal through the service (decision 4). Posts no ledger entry. |

## Feedlot domain endpoints (Phase 12 — gross margin & reference FX)

Fase 12 closes the roadmap ([[adr-39-gross-margin-and-fx]]). `FxRate` is a reference exchange-rate series (ARS per one unit of `currency`), idempotent by `(currency, date, source)` — it never redenominates the ARS ledger (decision 1). `gross_margin` is a **derived** metric in `apps.metrics`, not a model: reference income (`kilos_gained` × market price) − period cost (`cost_breakdown` debits), `null`+`not_calculable` when any input is missing (decision 4), optionally expressed in another currency via `FxRate`. Authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]); authentication is the session. `no-store`, JSON. No new env vars; FX load is manual in this cut.

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/fx-rates/` | `FxRateViewSet` | `FxRateSerializer` | `FxAccess` | List reference FX rates (filter `?currency=`, `?source=`, `?date=`). Idempotent series ([[adr-39-gross-margin-and-fx]] decision 2). |
| GET | `/api/fx-rates/{id}/` | `FxRateViewSet` | `FxRateSerializer` | `FxAccess` | Retrieve one FX rate. |
| POST | `/api/fx-rates/` | `FxRateViewSet` | `FxRateWriteSerializer` | `FxAccess` | Upsert a manual FX rate through the service; rejects a non-positive rate (decision 2). Posts no ledger entry. |
| GET | `/api/clients/{pk}/metrics/gross-margin/` | `GrossMarginView` | — (JSON) | `ClientScopedReadPermission` | Gross margin for the client and period. Query: `?start=&end=&price_source=&category=&currency=`. Returns `null`+`not_calculable` on missing growth/price/rate (decision 4). Posts no ledger entry (decision 5). |

## Feedlot domain endpoints (Phase 13 — sanitary plan / vaccination schedule)

Fase 13 adds the sanitary plan on the `sanitary` app ([[adr-40-sanitary-plan-schedule]]). A `SanitaryPlan` + its `SanitaryPlanItem` rows are a reusable editable **catalog** (full-CRUD `ModelViewSet`s — a plan is master data, [[adr-24-feedlot-domain]] rule 3): each item names a `HealthProduct` at a relative `day_offset` (days after enrollment start, decision 2). A `PlanEnrollment` binds a plan to one `animal` XOR `lot` with a `start_date` and is an **operational event** — `list`/`retrieve`/`create` only, no `update`/`destroy` ([[adr-40-sanitary-plan-schedule]] decision 1). The `schedule` detail-action is a **derived** read: it crosses each enrollment's calendar (`start_date + day_offset`) against existing `HealthEvent`s to report each dose as `applied`/`pending`/`upcoming`, computed on read and never stored (decision 3). Neither the plan nor the enrollment posts a ledger entry — billing stays with `HealthEvent` ([[adr-28-animal-lifecycle-and-sanitary]] decision 5, [[adr-40-sanitary-plan-schedule]] decision 4). Authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]); authentication is the session. `no-store` ([[CACHE]] rule 4), lists as plain JSON arrays. No new env vars.

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/sanitary-plans/` | `SanitaryPlanViewSet` | `SanitaryPlanSerializer` | `SanitaryAccess` | List sanitary plans (catalog, editable). Each includes its nested `items` ([[adr-40-sanitary-plan-schedule]] decision 1). |
| POST | `/api/sanitary-plans/` | `SanitaryPlanViewSet` | `SanitaryPlanSerializer` | `SanitaryAccess` | Create a sanitary plan. |
| GET | `/api/sanitary-plans/{id}/` | `SanitaryPlanViewSet` | `SanitaryPlanSerializer` | `SanitaryAccess` | Retrieve one plan with its items. |
| PUT | `/api/sanitary-plans/{id}/` | `SanitaryPlanViewSet` | `SanitaryPlanSerializer` | `SanitaryAccess` | Replace a plan (catalog edit). |
| PATCH | `/api/sanitary-plans/{id}/` | `SanitaryPlanViewSet` | `SanitaryPlanSerializer` | `SanitaryAccess` | Partial update of a plan. |
| DELETE | `/api/sanitary-plans/{id}/` | `SanitaryPlanViewSet` | `SanitaryPlanSerializer` | `SanitaryAccess` | Delete a plan. |
| GET | `/api/sanitary-plan-items/` | `SanitaryPlanItemViewSet` | `SanitaryPlanItemSerializer` | `SanitaryAccess` | List plan items (filter `?plan=`). Catalog line, editable. |
| POST | `/api/sanitary-plan-items/` | `SanitaryPlanItemViewSet` | `SanitaryPlanItemSerializer` | `SanitaryAccess` | Add a scheduled dose (`product` + `day_offset` + `dose`) to a plan. |
| GET | `/api/sanitary-plan-items/{id}/` | `SanitaryPlanItemViewSet` | `SanitaryPlanItemSerializer` | `SanitaryAccess` | Retrieve one plan item. |
| PUT | `/api/sanitary-plan-items/{id}/` | `SanitaryPlanItemViewSet` | `SanitaryPlanItemSerializer` | `SanitaryAccess` | Replace a plan item. |
| PATCH | `/api/sanitary-plan-items/{id}/` | `SanitaryPlanItemViewSet` | `SanitaryPlanItemSerializer` | `SanitaryAccess` | Partial update of a plan item. |
| DELETE | `/api/sanitary-plan-items/{id}/` | `SanitaryPlanItemViewSet` | `SanitaryPlanItemSerializer` | `SanitaryAccess` | Delete a plan item. |
| GET | `/api/plan-enrollments/` | `PlanEnrollmentViewSet` | `PlanEnrollmentSerializer` | `SanitaryAccess` | List plan enrollments (immutable; filter `?client=`). |
| GET | `/api/plan-enrollments/{id}/` | `PlanEnrollmentViewSet` | `PlanEnrollmentSerializer` | `SanitaryAccess` | Retrieve one enrollment. |
| POST | `/api/plan-enrollments/` | `PlanEnrollmentViewSet` | `PlanEnrollmentWriteSerializer` | `SanitaryAccess` | Enroll one `animal` XOR `lot` into a plan with a `start_date`; validates in the service (active plan, target owned by client, active target, XOR) ([[adr-40-sanitary-plan-schedule]] decisions 5–6). Posts no ledger entry (decision 4). Create-only. |
| GET | `/api/plan-enrollments/schedule/` | `PlanEnrollmentViewSet.schedule` | — (JSON) | `SanitaryAccess` | Derived sanitary calendar for a client (`?client=` required, optional `?as_of=YYYY-MM-DD`). Each dose reports `applied`/`pending`/`upcoming` by crossing the schedule against existing `HealthEvent`s (decision 3); computed on read, never stored. No enrollments → empty list, never a filled state. `no-store`. |

## Feedlot domain endpoints (Phase 4a — payment-to-charge imputation)

Fase 4a implements the item [[adr-25-account-ledger]] rule 7 deferred: explicit imputation of a payment against specific debit charges, with its own model, never mutating an entry ([[adr-41-payment-allocation]]). A `PaymentAllocation` links a `Payment` to a debit `LedgerEntry` with an `amount`; it posts **no** ledger entry and moves **no** balance — the total balance already moved when the payment posted its credit (decision 1). It is an **operational event**: `list`/`retrieve`/`create` only, no `update`/`destroy` — a wrong imputation is corrected by another allocation (decision 5). The write path goes through `impute_payment`, which validates in the service (debit of the same account, positive amount, no over-allocation of payment or debit) and, when no explicit lines are given, auto-imputes FIFO oldest-charge-first (decisions 2–3). The `outstanding` detail-action on `ClientViewSet` derives per-debit allocated/outstanding on read, never a stored field (decision 4). Authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]]); authentication is the session. `no-store` ([[CACHE]] rule 4), lists as plain JSON arrays. No new env vars.

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/payment-allocations/` | `PaymentAllocationViewSet` | `PaymentAllocationSerializer` | `LedgerWriteAccess` | List payment→charge allocations (immutable; filter `?client=` or `?payment=`). Read-only rows ([[adr-41-payment-allocation]] decision 5). |
| POST | `/api/payment-allocations/` | `PaymentAllocationViewSet` | `PaymentAllocationWriteSerializer` | `LedgerWriteAccess` | Impute a payment against charges via `impute_payment`: pass explicit `allocations` `[{entry, amount}]`, or omit them and set `auto=true` for FIFO oldest-first (decisions 2–3). Posts no ledger entry, moves no balance (decision 1). Create-only. |
| GET | `/api/payment-allocations/{id}/` | `PaymentAllocationViewSet` | `PaymentAllocationSerializer` | `LedgerWriteAccess` | Retrieve one allocation. |
| GET | `/api/clients/{id}/outstanding/` | `ClientViewSet.outstanding` | — (JSON) | `ClientScopedReadPermission` | Derived per-charge outstanding for the client: each debit with `amount`, `allocated` (Σ allocations) and `outstanding` (`amount` − allocated), computed on read ([[adr-41-payment-allocation]] decision 4). `no-store`. |

## Feedlot domain endpoints (Cría phase — breeding & genetics)

The cría/recría phase adds two apps on the spine, growing by addition and touching neither `livestock` nor `ledger` except through the sanctioned `(source_kind, source_id)` seam ([[adr-24-feedlot-domain]] rule 4). **`breeding`** ([[adr-46-breeding-reproduction]]) carries the four reproductive events — `Service`, `PregnancyCheck`, `Calving`, `Weaning` — each an immutable dated event targeting one `animal` XOR `lot` ([[adr-26-livestock-individual-and-lot]] rule 3), plus the reusable editable IATF template (`IatfProtocol` + `IatfProtocolStep`, relative `day_offset`, [[adr-46-breeding-reproduction]] decision 5). **`genetics`** ([[adr-47-genetics-semen-embryo]]) carries the genetic catalog (`Sire`, `BreedingValue`, `SemenBatch`, `EmbryoBatch` — editable master data) and the immutable stock/sale events (`SemenMovement`, `SemenSale`, `EmbryoMovement`, `EmbryoFlush`); straw and embryo stock is derived Σin−Σout, never a stored field ([[adr-47-genetics-semen-embryo]] decision 2). Catalogs are full-CRUD `ModelViewSet`s; events are `list`/`retrieve`/`create` only — a correction is another event ([[adr-24-feedlot-domain]] rule 3).

**Only two rows post a ledger entry, both through the generic seam with an existing `Concept` (no new `Concept`, no ledger migration):** an AI/IATF `Service` on a `Client(kind=boarding)` posts a `service` **debit** for the insemination fee (`source_kind="breeding_service"`, snapshots `service_price`, [[adr-46-breeding-reproduction]] decision 6); a `SemenSale` posts a `sale` **credit** to the own account (`Client(kind=own)`) for the proceeds (`source_kind="semen_sale"`, reuses `Concept.SALE`, snapshots `unit_price`×`straws`, [[adr-47-genetics-semen-embryo]] decision 4). Every other event — natural/own-cattle service, embryo transfer, `PregnancyCheck`, `Calving`, `Weaning`, all stock movements, and `EmbryoFlush` — posts **no** ledger entry ([[adr-46-breeding-reproduction]] decision 1, [[adr-47-genetics-semen-embryo]] decision 6). Semen/embryo consumption on a service is a stock `out` (`register_service`), never a charge here. Writes go through the service layer (`register_service`, `register_pregnancy_check`, `register_calving`, `register_weaning`; `register_semen_movement`, `register_semen_sale`, `register_embryo_flush`, `register_embryo_movement`), which validates in the service — active target owned by the client, exact XOR, active/in-stock batch, active protocol, positive amounts — never in the view ([[adr-46-breeding-reproduction]] decision 7, [[adr-47-genetics-semen-embryo]] decision 7). A live individual `Calving` creates the calf `Animal` (`category=calf`) and links it in `Calving.calf`; genealogy is derived, never a `dam`/`sire` field on `Animal` ([[adr-46-breeding-reproduction]] decision 4). Authorization is per-area RBAC — each row's Auth cell names the Django-Group permission class that gates it (see [Authorization (RBAC)](#authorization-rbac), [[adr-44-field-operational-roles]] decision 7); authentication is the session. `no-store` ([[CACHE]] rule 4), lists as plain JSON arrays. No new env vars ([[adr-46-breeding-reproduction]], [[adr-47-genetics-semen-embryo]] consequences).

### `breeding` — reproductive events + IATF template

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/services/` | `ServiceViewSet` | `ServiceSerializer` | `BreedingAccess` | List reproductive services (immutable; filter `?client=`, `?animal=`, `?lot=`). |
| POST | `/api/services/` | `ServiceViewSet` | `ServiceWriteSerializer` | `BreedingAccess` | Register a service on one `animal` XOR `lot` via `register_service`: decrements a `SemenMovement` out for `method∈{ai,iatf}` or an `EmbryoMovement` out for `method=embryo_transfer`; for `method∈{ai,iatf}` on a `Client(kind=boarding)` posts a `service` debit (`source_kind="breeding_service"`, snapshots `service_price`, [[adr-46-breeding-reproduction]] decision 6). Natural/own-cattle service posts none. Validates active target owned by client, XOR, in-stock/active batch, active protocol (decision 7). Create-only. |
| GET | `/api/services/{id}/` | `ServiceViewSet` | `ServiceSerializer` | `BreedingAccess` | Retrieve one service. |
| GET | `/api/pregnancy-checks/` | `PregnancyCheckViewSet` | `PregnancyCheckSerializer` | `BreedingAccess` | List pregnancy-diagnosis events (immutable; filter `?client=`, `?animal=`, `?lot=`). |
| POST | `/api/pregnancy-checks/` | `PregnancyCheckViewSet` | `PregnancyCheckWriteSerializer` | `BreedingAccess` | Register a pregnancy check (`result`, `method`, optional `gestation_days`, optional `service`) via `register_pregnancy_check`. Posts no ledger entry. Create-only. |
| GET | `/api/pregnancy-checks/{id}/` | `PregnancyCheckViewSet` | `PregnancyCheckSerializer` | `BreedingAccess` | Retrieve one pregnancy check. |
| GET | `/api/calvings/` | `CalvingViewSet` | `CalvingSerializer` | `BreedingAccess` | List calving events (immutable; filter `?client=`, `?animal=`, `?lot=`). |
| POST | `/api/calvings/` | `CalvingViewSet` | `CalvingWriteSerializer` | `BreedingAccess` | Register a calving via `register_calving`: a live individual calving creates a calf `Animal` (`category=calf`) and links it in `Calving.calf` ([[adr-46-breeding-reproduction]] decision 4); a lot calving records `births_count`. Posts no ledger entry. Create-only. |
| GET | `/api/calvings/{id}/` | `CalvingViewSet` | `CalvingSerializer` | `BreedingAccess` | Retrieve one calving. |
| GET | `/api/weanings/` | `WeaningViewSet` | `WeaningSerializer` | `BreedingAccess` | List weaning events (immutable; filter `?client=`, `?animal=`, `?lot=`). |
| POST | `/api/weanings/` | `WeaningViewSet` | `WeaningWriteSerializer` | `BreedingAccess` | Register a weaning (`weaning_weight`, `purpose`) via `register_weaning`. Posts no ledger entry. Create-only. |
| GET | `/api/weanings/{id}/` | `WeaningViewSet` | `WeaningSerializer` | `BreedingAccess` | Retrieve one weaning. |
| GET | `/api/iatf-protocols/` | `IatfProtocolViewSet` | `IatfProtocolSerializer` | `BreedingAccess` | List IATF protocol templates (catalog, editable). Each includes its nested `steps`. |
| POST | `/api/iatf-protocols/` | `IatfProtocolViewSet` | `IatfProtocolSerializer` | `BreedingAccess` | Create an IATF protocol template. |
| GET | `/api/iatf-protocols/{id}/` | `IatfProtocolViewSet` | `IatfProtocolSerializer` | `BreedingAccess` | Retrieve one protocol with its steps. |
| PUT | `/api/iatf-protocols/{id}/` | `IatfProtocolViewSet` | `IatfProtocolSerializer` | `BreedingAccess` | Replace a protocol (catalog edit). |
| PATCH | `/api/iatf-protocols/{id}/` | `IatfProtocolViewSet` | `IatfProtocolSerializer` | `BreedingAccess` | Partial update of a protocol. |
| DELETE | `/api/iatf-protocols/{id}/` | `IatfProtocolViewSet` | `IatfProtocolSerializer` | `BreedingAccess` | Delete a protocol. |
| GET | `/api/iatf-protocol-steps/` | `IatfProtocolStepViewSet` | `IatfProtocolStepSerializer` | `BreedingAccess` | List protocol steps (filter `?protocol=`). Catalog line, editable. |
| POST | `/api/iatf-protocol-steps/` | `IatfProtocolStepViewSet` | `IatfProtocolStepSerializer` | `BreedingAccess` | Add a step (`action` + relative `day_offset`) to a protocol. Absolute dates derive from the service that references the protocol ([[adr-46-breeding-reproduction]] decision 5), never stored here. |
| GET | `/api/iatf-protocol-steps/{id}/` | `IatfProtocolStepViewSet` | `IatfProtocolStepSerializer` | `BreedingAccess` | Retrieve one step. |
| PUT | `/api/iatf-protocol-steps/{id}/` | `IatfProtocolStepViewSet` | `IatfProtocolStepSerializer` | `BreedingAccess` | Replace a step. |
| PATCH | `/api/iatf-protocol-steps/{id}/` | `IatfProtocolStepViewSet` | `IatfProtocolStepSerializer` | `BreedingAccess` | Partial update of a step. |
| DELETE | `/api/iatf-protocol-steps/{id}/` | `IatfProtocolStepViewSet` | `IatfProtocolStepSerializer` | `BreedingAccess` | Delete a step. |

### `genetics` — sire/semen/embryo catalog + stock & sale events

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/sires/` | `SireViewSet` | `SireSerializer` | `GeneticsAccess` | List breeding-bull catalog rows (editable). A `Sire` may link an own `Animal` or be external (`registry_id`, `breed`). |
| POST | `/api/sires/` | `SireViewSet` | `SireSerializer` | `GeneticsAccess` | Create a sire. |
| GET | `/api/sires/{id}/` | `SireViewSet` | `SireSerializer` | `GeneticsAccess` | Retrieve one sire. |
| PUT | `/api/sires/{id}/` | `SireViewSet` | `SireSerializer` | `GeneticsAccess` | Replace a sire (catalog edit). |
| PATCH | `/api/sires/{id}/` | `SireViewSet` | `SireSerializer` | `GeneticsAccess` | Partial update of a sire. |
| DELETE | `/api/sires/{id}/` | `SireViewSet` | `SireSerializer` | `GeneticsAccess` | Delete a sire. |
| GET | `/api/breeding-values/` | `BreedingValueViewSet` | `BreedingValueSerializer` | `GeneticsAccess` | List DEP/EPD rows (catalog; filter `?sire=`). A loaded genetic evaluation, not a derived metric ([[adr-47-genetics-semen-embryo]] decision 3). |
| POST | `/api/breeding-values/` | `BreedingValueViewSet` | `BreedingValueSerializer` | `GeneticsAccess` | Add a DEP/EPD (`trait`, `value`, `accuracy`, `source`, `date`) to a sire. |
| GET | `/api/breeding-values/{id}/` | `BreedingValueViewSet` | `BreedingValueSerializer` | `GeneticsAccess` | Retrieve one breeding value. |
| PUT | `/api/breeding-values/{id}/` | `BreedingValueViewSet` | `BreedingValueSerializer` | `GeneticsAccess` | Replace a breeding value. |
| PATCH | `/api/breeding-values/{id}/` | `BreedingValueViewSet` | `BreedingValueSerializer` | `GeneticsAccess` | Partial update of a breeding value. |
| DELETE | `/api/breeding-values/{id}/` | `BreedingValueViewSet` | `BreedingValueSerializer` | `GeneticsAccess` | Delete a breeding value. |
| GET | `/api/semen-batches/` | `SemenBatchViewSet` | `SemenBatchSerializer` | `GeneticsAccess` | List straw-batch catalog rows (editable; filter `?sire=`). `unit_cost` is informational; stock is derived, never a field ([[adr-47-genetics-semen-embryo]] decision 2). |
| POST | `/api/semen-batches/` | `SemenBatchViewSet` | `SemenBatchSerializer` | `GeneticsAccess` | Create a semen batch. |
| GET | `/api/semen-batches/{id}/` | `SemenBatchViewSet` | `SemenBatchSerializer` | `GeneticsAccess` | Retrieve one semen batch (includes derived `semen_stock`). |
| PUT | `/api/semen-batches/{id}/` | `SemenBatchViewSet` | `SemenBatchSerializer` | `GeneticsAccess` | Replace a semen batch (catalog edit). |
| PATCH | `/api/semen-batches/{id}/` | `SemenBatchViewSet` | `SemenBatchSerializer` | `GeneticsAccess` | Partial update of a semen batch. |
| DELETE | `/api/semen-batches/{id}/` | `SemenBatchViewSet` | `SemenBatchSerializer` | `GeneticsAccess` | Delete a semen batch. |
| GET | `/api/semen-movements/` | `SemenMovementViewSet` | `SemenMovementSerializer` | `GeneticsAccess` | List straw movements (immutable; filter `?semen_batch=`). Stock is Σin−Σout of these. |
| POST | `/api/semen-movements/` | `SemenMovementViewSet` | `SemenMovementWriteSerializer` | `GeneticsAccess` | Register an in/out straw movement via `register_semen_movement` (rejects inactive batch, non-positive quantity). Posts no ledger entry. Create-only. |
| GET | `/api/semen-movements/{id}/` | `SemenMovementViewSet` | `SemenMovementSerializer` | `GeneticsAccess` | Retrieve one movement. |
| GET | `/api/semen-sales/` | `SemenSaleViewSet` | `SemenSaleSerializer` | `GeneticsAccess` | List semen-sale events (immutable; filter `?semen_batch=`). |
| POST | `/api/semen-sales/` | `SemenSaleViewSet` | `SemenSaleWriteSerializer` | `GeneticsAccess` | Register a semen sale via `register_semen_sale`: in one transaction posts a `sale` **credit** to the own account (`source_kind="semen_sale"`, snapshots `unit_price`×`straws`) and a `SemenMovement` out (`reason=sale`); rejects insufficient stock and non-positive price ([[adr-47-genetics-semen-embryo]] decisions 4, 7). Buyer (`buyer_name`, `buyer_client`) is informational. Create-only. |
| GET | `/api/semen-sales/{id}/` | `SemenSaleViewSet` | `SemenSaleSerializer` | `GeneticsAccess` | Retrieve one semen sale. |
| GET | `/api/embryo-batches/` | `EmbryoBatchViewSet` | `EmbryoBatchSerializer` | `GeneticsAccess` | List embryo-batch catalog rows (editable; filter `?donor=`, `?sire=`). Stock is derived Σin−Σout, never a field. |
| POST | `/api/embryo-batches/` | `EmbryoBatchViewSet` | `EmbryoBatchSerializer` | `GeneticsAccess` | Create an embryo batch. |
| GET | `/api/embryo-batches/{id}/` | `EmbryoBatchViewSet` | `EmbryoBatchSerializer` | `GeneticsAccess` | Retrieve one embryo batch (includes derived stock). |
| PUT | `/api/embryo-batches/{id}/` | `EmbryoBatchViewSet` | `EmbryoBatchSerializer` | `GeneticsAccess` | Replace an embryo batch (catalog edit). |
| PATCH | `/api/embryo-batches/{id}/` | `EmbryoBatchViewSet` | `EmbryoBatchSerializer` | `GeneticsAccess` | Partial update of an embryo batch. |
| DELETE | `/api/embryo-batches/{id}/` | `EmbryoBatchViewSet` | `EmbryoBatchSerializer` | `GeneticsAccess` | Delete an embryo batch. |
| GET | `/api/embryo-movements/` | `EmbryoMovementViewSet` | `EmbryoMovementSerializer` | `GeneticsAccess` | List embryo movements (immutable; filter `?embryo_batch=`). |
| POST | `/api/embryo-movements/` | `EmbryoMovementViewSet` | `EmbryoMovementWriteSerializer` | `GeneticsAccess` | Register an in/out embryo movement via `register_embryo_movement` (rejects inactive batch, non-positive quantity). Posts no ledger entry. Create-only. |
| GET | `/api/embryo-movements/{id}/` | `EmbryoMovementViewSet` | `EmbryoMovementSerializer` | `GeneticsAccess` | Retrieve one movement. |
| GET | `/api/embryo-flushes/` | `EmbryoFlushViewSet` | `EmbryoFlushSerializer` | `GeneticsAccess` | List donor-collection events (immutable; filter `?donor=`). |
| POST | `/api/embryo-flushes/` | `EmbryoFlushViewSet` | `EmbryoFlushWriteSerializer` | `GeneticsAccess` | Register a flush via `register_embryo_flush`: creates/updates the donor's `EmbryoBatch` and posts an `EmbryoMovement` in ([[adr-47-genetics-semen-embryo]] decision 5). Posts no ledger entry. Create-only. |
| GET | `/api/embryo-flushes/{id}/` | `EmbryoFlushViewSet` | `EmbryoFlushSerializer` | `GeneticsAccess` | Retrieve one flush. |

### breeding & genetics derived metrics (read-only)

The reproductive and genetic metrics are **derived** JSON payloads (no model serialization, hence `—`), pure functions in `apps.metrics` obeying the null-contract of [[adr-29-metrics-derivation]] rule 2 — a metric that cannot be computed returns `null` plus a `not_calculable` cause, never a filled zero ([[adr-46-breeding-reproduction]] decision 8, [[adr-47-genetics-semen-embryo]] decision 8). All read-only `GET`, computed on read, `no-store`.

| Method | Path | View/ViewSet | Serializer | Auth | Description |
|---|---|---|---|---|---|
| GET | `/api/clients/{id}/metrics/reproduction/` | `ReproductionView` | — (JSON) | `ClientScopedReadPermission` | Derived reproductive metrics for the client (optional `?start=`/`?end=`): `pregnancy_rate`, `calving_rate`, `weaning_rate`, `calving_interval` (IEP), `kg_weaned_per_dam` — each `null`+`not_calculable` (`no_services_in_period`, `no_pregnancy_checks`, `no_calvings`, …) when the input is missing ([[adr-46-breeding-reproduction]] decision 8). `no-store`. |
| GET | `/api/semen-stock/` | `SemenStockView` | — (JSON) | `GeneticsAccess` | Derived semen stock (optional `?sire=`, `?semen_batch=`): straws per batch and per sire = Σin−Σout, total available, and per-sire usage over the period; `null`+`not_calculable` when no movements ([[adr-47-genetics-semen-embryo]] decision 8). `no-store`. |

## Contracts

All rows below are authentication/identity surface; every response carries an explicit `Cache-Control` and is **`no-store`** — the `/accounts/` routes mutate or read the session, and `/api/me/` and `/api/restricted/` are authenticated ([[CACHE]], authenticated → `no-store`). Full flow and guards live in [[AUTH]]; these entries state only the endpoint contracts.

### GET /accounts/login/

Redirect kickoff. Issues a 302 to the Cognito hosted-UI authorization endpoint with `response_type=code`, `client_id`, `scope=openid email profile`, `redirect_uri` = this project's `/accounts/callback/` (derived from the host, [[INFRASTRUCTURE]] — not a variable), and a fixed `identity_provider=Google` (hardcoded literal, owner-approved — no VARIABLES.md row, [[AUTH]]) that sends the browser straight to Google's account picker instead of Cognito's hosted-UI IdP chooser. No body. `no-store`. **Error shape (two branches):** if `COGNITO_CLIENT_ID`, `COGNITO_DOMAIN`, or `COGNITO_USER_POOL_ID` is unset/empty, the view never builds an authorize URL. **(a)** When `DEBUG` and `AUTH_DEV_MODE` are both truthy, it 302s to `/accounts/dev-login/` — the local development path, same user-model and session mechanics as the real flow ([[adr-10-auth]] rule 6), so localhost stays usable without any Cognito configuration. **(b)** Otherwise (production, or dev auth disabled) it returns `500` rendering a minimal HTML template (`users/cognito_not_configured.html`) naming only the missing variable name(s), never their values and never a silent redirect to a broken authorize URL ([[AUTH]]).

### GET /accounts/callback/

OIDC redirect target, query `?code=…` (plus the CSRF `state` it issued at login). Exchanges the code server-to-server, verifies the ID token against the pool JWKS, then makes a **second, best-effort** call to Cognito's `/oauth2/userInfo` with the access token to pick up attributes the ID token never carries for a federated IdP (notably Google's `picture` — [[AUTH]]) and merges them into the claims before mirroring. Runs `get_or_create(sub=…)` + attribute mirror, calls `django.contrib.auth.login()`, then 302s to the post-login destination `LOGIN_REDIRECT_URL` (default `/` — the single ALB origin in cloud; the frontend origin locally, [[VARIABLES]]). On successful login the backend sets the `theme` cookie from the user's `theme_config` (non-HttpOnly, `SameSite=Lax`, `Secure` mirrors CSRF) so SSR renders the user's theme with no flash ([[DESIGN-SYSTEM]]). Error shape: an invalid/expired `code` or a failed `state`/token verification returns a 4xx auth-error response (no session opened); a failed/erroring `userInfo` call is logged and swallowed — login still succeeds with whatever the ID token alone carried. `no-store`.

### POST /accounts/logout/

Flushes the Django session, then 302s through the Cognito logout endpoint (with `logout_uri` = `LOGOUT_REDIRECT_URL`, [[VARIABLES]]) so the hosted-UI session is cleared too. When Cognito is unconfigured (local dev), it skips the Cognito hop and 302s straight to `LOGOUT_REDIRECT_URL` (the frontend origin locally). **POST only, CSRF-protected** — logout is a state change; a GET would allow drive-by logout from any third-party page (Django itself dropped GET logout in 5.0). GET returns 405. Safe to POST without an active session (no-op flush, still redirects). The frontend logout affordance is a small form/fetch POST carrying the CSRF token, never an `<a>`. `no-store`.

### GET /accounts/dev-login/

**Development-only** and present in the URLconf only inside `if DEBUG and AUTH_DEV_MODE:` — it does not exist in a production image. Accepts a chosen identity (a fixture user or a submitted email), synthesizes a stable `sub`, runs the **same** `get_or_create` + attribute mirror + `login()` as the callback, then 302s to `LOGIN_REDIRECT_URL` (the frontend origin locally, [[VARIABLES]]) — the same post-login destination as the real callback. On successful login the backend sets the `theme` cookie from the user's `theme_config` (non-HttpOnly, `SameSite=Lax`, `Secure` mirrors CSRF) so SSR renders the user's theme with no flash ([[DESIGN-SYSTEM]]). Two structural guards ([[AUTH]], [[adr-10-auth]] rule 6): (1) wiring requires BOTH `DEBUG` and `AUTH_DEV_MODE` truthy; (2) `django.core.checks` deploy checks raise fatal Errors — failing `manage.py check --deploy`, which the container entrypoint runs before serving — when `AUTH_DEV_MODE` is truthy in a deploy context (`users.E001`) or when `DEBUG` is (`users.E002`). `no-store`.

### GET /api/me/

Returns the current session user via `UserSerializer`: `{ sub, email, given_name, family_name, picture, groups: [<name>, …], nickname, avatar_visible, chat_drawer_enabled, theme_config }` — `picture` mirrors the standard Cognito attribute of that name ([[adr-10-auth]] rule 5: profile fields mirror Cognito standard attributes), sourced from `/oauth2/userInfo` rather than the ID token for a federated IdP ([[AUTH]]); empty string when absent. `groups` are Django group names ([[adr-10-auth]]: authority is Django, never a Cognito claim). `nickname` is the user-settable display name (blank string when unset — falls back to the Cognito name in the frontend). `avatar_visible` is a boolean (default `true`). `chat_drawer_enabled` is a boolean (default `false`) controlling whether the page-context `ChatDrawer` edge tab is mounted. `theme_config` is the per-user appearance blob ([[GLOSSARY]]: `theme_config`) — closed keys `{ mode, bgPreset, sidebarSide, colors, radius }`, all optional; a key never set by the user is simply absent, no defaults injected server-side ([[DESIGN-SYSTEM]]). 200 when a session exists; unauthenticated requests are rejected per the view's `session` auth (no user payload). `no-store`.

### PATCH /api/me/

Partial update, same view as the `GET`. Session auth, `no-store` ([[CACHE]] rule 4 — authenticated, personalized). Body accepts `nickname` (string, blank allowed — blank means "unset, fall back to Cognito name"), `avatar_visible` (boolean), `chat_drawer_enabled` (boolean; default `false` — enables the page-context `ChatDrawer` edge tab), and/or `theme_config` (object). Any other key present is a validation error (`400`, DRF default shape); this is a profile-fields endpoint, not a generic user-object PATCH. 200 returns the same shape as `GET /api/me/`, fields updated.

**`theme_config` validation** ([[GLOSSARY]]: `theme_config`, `theme`, `mode`, `bgPreset`, `sidebarSide`; [[DESIGN-SYSTEM]]): the blob accepts only the closed key set `mode`, `bgPreset`, `sidebarSide`, `colors`, `radius` — an unknown key is a `400`. `mode` is the enum `"light"|"dark"`; `bgPreset` is the enum `"default"|"melt"`; `sidebarSide` is the enum `"left"|"right"` and decides which viewport edge the feedlot FancyDrawer / pinned rail docks to; an out-of-enum value on any of the three is a `400`. `colors` is an object **keyed by mode** — only `light` and `dark` are accepted at that level, any other key (including a flat palette) is a `400` — and each mode holds its own palette. A palette's values (`canvas`, `dots`, `surface`, `foreground`, `primary`, `secondary`, `accent`, all optional) must each match `^(#[0-9a-fA-F]{3,8}|rgb(a)?\(.*\)|hsl\(.*\)|oklch\(.*\))$` with no `;`, `{`, `}`, `<`, `>`, `"`, `'`, and no `url`/`expression` substring — a non-matching value is a `400`. `radius` must match `^[0-9]*\.?[0-9]+(px|rem|em|%|vh|vw|ch)$` (e.g. `"0.625rem"`) — a non-matching value is a `400`, mirroring the frontend's `RADIUS_PATTERN`. The per-mode shape replaces the single flat palette (`background`/`primary`/`secondary`/`accent`) this row described before issue #139; rows stored in the old shape were moved under the mode their own blob declared by migration `users.0009`. On success the backend saves the merged blob to `User.theme_config` and **refreshes the non-HttpOnly `theme` cookie** (`Set-Cookie`, `Path=/`, `SameSite=Lax`, `Secure` mirroring `CSRF_COOKIE_SECURE`, `Max-Age` ~31536000) with `encodeURIComponent(JSON.stringify(blob))` so the next SSR render picks up the change with no flash ([[DESIGN-SYSTEM]]). `no-store` still applies to the JSON body; the cookie is not itself cached data.

### GET /api/restricted/

RBAC probe, status-only (no model serializer — hence `—`): 200 with a minimal JSON body (`{ "detail": "ok" }`) for members of the Django `admins` group, **403** otherwise. Enforced by the DRF permission class `IsInAdminsGroup` on top of `session` auth; the decision reads Django group membership only, never a token claim ([[adr-10-auth]] rule 2). `no-store`.

### GET /api/m365/hello/

Deliberate `AllowAny` demo endpoint ([[adr-13-m365-graph]]): acquires an app-only Graph access token via client_credentials (no user, no browser flow, no stored token), GETs workbook cell A1, returns its literal text (`Hello`) as `text/plain`, `no-store`. A token-acquisition failure returns `502 graph_auth_failed`; a Graph `403` (missing admin consent) returns `502 graph_forbidden`; a Graph `429` returns `503 graph_throttled` — never a 500 traceback.

### GET /api/m365/world/

Same contract as `/api/m365/hello/`, reading cell C3 (`World`).

### POST /api/router/route/

Chatbot **choosing tier** ([[adr-15-chatbot-two-tier]]), an `async def` view riding the existing ASGI server ([[adr-16-async-mandatory]]). RBAC gate ([[adr-10-auth]] rule 2): `IsAuthenticated` + `CanUseRouter` — the requesting user must be a member of the Django group `admins` or `ai_operators`; `ai_operators` is a router-only group, never accepted by any other permission class in this codebase. Request body: `{ "utterance": "<user text>" }` via `RouteRequestSerializer`. The server builds the closed, permission-filtered menu **before** invoking the model (`build_menu`, [[adr-15-chatbot-two-tier]] rule 2); inference (`get_inference_client`: real Bedrock in any non-DEBUG process, the deterministic mock only under `DEBUG` — [[tdd-03-router-bedrock-inference]], #253) is called through `asgiref.sync_to_async` ([[adr-16-async-mandatory]] rule 4). One `IntentQuery` audit row is persisted per call, including a throttled or permission-denied reject for an already-authenticated (but non-member) user — an unauthenticated (401/403, no session) request has no `user` FK to write against and is not audited.

Success response — one of the four outcomes ([[CHATBOT]] — the four outcomes), `200`. `query_id` is the `IntentQuery` row's integer primary key (`<int>`, not a UUID — no SSOT requires one):
- `{ "outcome": "Action", "query_id": <int>, "action": { "kind": "navigate"|"confirm", "target": "<path>", "label": "<registry phrase>" } }`
- `{ "outcome": "Answer", "query_id": <int>, "action": { "kind": "confirm", "target": "<path>", "label": "<registry phrase>" } }` — reserved for a future GET-answering registry kind; the landed `Intent.KIND_CHOICES` does not yet offer it, so no registry row can produce it today.
- `{ "outcome": "Escalate", "query_id": <int> }`
- `{ "outcome": "NO_MATCH", "query_id": <int> }`

No prose beyond the registry-authored `label` ever ships (rule 5). Error shape: a model output outside the closed menu is a **hard reject** — `422 { "detail": "router_hard_reject" }`, logged as a fault, never repaired, never defaulted, never retried into a nearest match (rule 2). The kill switch short-circuits to the reserved `disabled` outcome, never an error: `ROUTER_ENABLED=false` returns `200 { "outcome": "disabled", "query_id": <int> }` before any inference call, zero inference calls made, still persists its audit row. A throttled burst (`CooldownThrottle`, `THROTTLE_COOLDOWN_SECONDS`, default `2`) returns `429` (audited, `choice="throttled"`). An inference-transport failure (Bedrock unreachable: network, IAM, or model access) degrades the router surface only — `503 { "detail": "router_unavailable", "query_id": <int> }`, audited (`choice="unavailable"`), never a backend crash and never a defaulted or retried choice ([[tdd-03-router-bedrock-inference]] decision 4, #253). `no-store` ([[CACHE]], authenticated → `no-store`).

**Silent rate-abuse block (#371):** at the end of a successful handler pass, an async evaluation ([[adr-16-async-mandatory]]) checks the requesting user's recent message rate against `ROUTER_RATE_THRESHOLD_PER_MINUTE` (default `20`/min) — but only when there has been router activity from that user within the last `ROUTER_RATE_IDLE_SKIP_SECONDS` (default `20`s); the common idle case evaluates nothing. Crossing the threshold marks the user blocked for `ROUTER_RATE_BLOCK_SECONDS` (default `300`s); every request from a blocked user returns a bare `429` with an empty body — no `detail`, no reason, deliberately indistinguishable from the `CooldownThrottle` reject above (audited, `choice="rate_blocked"`). This is enforcement only: it reads and writes no Group membership and narrows no permission ([[adr-15-chatbot-two-tier]] rule 3). State lives in the shared Django cache ([[CACHE]] layer 2 — Valkey in cloud, `DatabaseCache` locally; [[adr-06-cache]]).

This supersedes the prior `{ "action": "<enum member>", "slots": {...} }` shape recorded when the row was first added — no code ever shipped that contract.

### POST /api/assistant/ask/

Page-context assistant ([[adr-55-page-context-assistant]]), an `async def` view on the existing ASGI server ([[adr-16-async-mandatory]]). This is the **generating tier** and is read-only forever: it posts no `LedgerEntry`, mutates no domain state, and executes nothing ([[adr-15-chatbot-two-tier]] rule 1, adr-55 rule 3). It is a second surface inside the `assistant` app, beside the conversational `conversations` routes ([[adr-35-conversational-assistant]]) — no new app (adr-55 rule 1).

Gate: `IsAuthenticated` + `CanUseAssistant` (Django Groups, read per request — [[adr-10-auth]] rule 2) **and** the requesting user's `chat_drawer_enabled` preference ([[API]] — `PATCH /api/me/`). The preference carries no authority: enabled without the Group reaches nothing, and the Group without the preference simply mounts no drawer (adr-55 rule 7).

Request body via `AskRequestSerializer`: `{ "utterance": "<user text>", "page": "<current path>" }`. The server assembles the turn's context from the **page identity alone** (`assemble_page_context`) — the path and what it derives from it. Page text, DOM content, and any caller-supplied context are never accepted or forwarded (adr-55 rule 4). Offered links come from a closed registry filtered by the user's Groups **before** inference (`filter_registry_links`); the model narrows within an already-authorized set and can never widen privilege (adr-55 rule 5).

Success `200`: `{ "answer": "<prose>", "links": [ { "label": "<registry phrase>", "target": "<path>" }, … ], "query_id": <int> }`. `links` is `[]` when the filtered registry offers nothing — never a fabricated target.

**Kill switch.** `ASSISTANT_ENABLED=false` ([[VARIABLES]], adr-55 rule 10) short-circuits to `200 { "answer": null, "links": [], "outcome": "disabled", "query_id": <int> }` **before any inference call** — zero inference calls made, audit row still persisted (`status="disabled"`). It is a `200`, not an error: an operator who threw a switch has not caused a fault. This mirrors the router's `ROUTER_ENABLED` posture, which likewise returns `200` with a reserved `disabled` outcome rather than a `503`. Independent of `ROUTER_ENABLED` — the two tiers are disabled separately ([[adr-15-chatbot-two-tier]] rule 1).

One `AssistantQuery` audit row is persisted per call — utterance, page, answer, raw model output, links, outcome status, `model_id`, `latency_ms` — including throttled and disabled rejects for an already-authenticated user; an unauthenticated request has no `user` FK and is not audited. Reading a row never re-infers (adr-55 rule 6). Rows are retired only by the `purge_assistant_audit` command.

Error and degraded outcomes, mirroring the router's discipline: a link outside the filtered registry is a **hard reject** — `422`, logged as a fault, never repaired into a nearest match (adr-55 rule 5). A throttled burst (`CooldownThrottle`, `THROTTLE_COOLDOWN_SECONDS`) and the silent rate-abuse block both return `429`, deliberately indistinguishable to the caller. An inference-transport failure degrades this surface only — `503`, audited, never a backend crash and never a defaulted answer. `no-store` ([[CACHE]], authenticated → `no-store`).

The containment here is **bounded, not closed** — its exact limits live in [[CHATBOT]] and are never restated as a proof ([[adr-15-chatbot-two-tier]] rule 6).

### GET /api/clients/{id}/metrics/growth-series/

The per-weighing series the dashboard draws, rather than the single total `growth` collapses it into. Same derivation, wider output: both read `growth_series` ([[adr-29-metrics-derivation]] rule 1 — one definition per metric, never two).

Response: `{ "targets": [ … ] }`. One target per lot, plus one per individually tagged animal that has readings; `?lot=` narrows to that lot alone and drops the animals. Each target carries `kind` (`lot`|`animal`), `id`, `code`, `head_count`, its `kilos_gained` / `segments_measured` / `segments_skipped`, and `points`.

Each point is one weighing: `date`, `weight` (the lot TOTAL), `head_count` that reading covered, `weight_per_head`, `adg`, and `not_calculable`. A segment the backend refuses to measure — most often `head_count_changed` — keeps `adg: null` and its reason ([[adr-28-animal-lifecycle-and-sanitary]] decision 2); it is never repaired.

**The `mortality` block.** When a head-count drop between two readings is explained by recorded `Death` rows, the later point carries a `mortality` object; otherwise the key is `null`, never a zeroed object. It reports `dead_head`, `recorded_kg`, `estimated_kg`, `lost_kg` and `basis` (`recorded`|`estimated`|`mixed`). `recorded_kg` sums deaths that carried their own `weight` — a fact. `estimated_kg` covers deaths that did not, inferred as `head × the PREVIOUS reading's weight_per_head`; when there is no previous `weight_per_head` to price it with, the block reports `not_calculable: "no_previous_weight_per_head"` instead of a zero.

This block is **descriptive, never corrective**: it explains a head-count drop, it does not repair one. Its kilos never enter `adg`, `kilos_gained`, or `conversion`, which stay measured-only ([[adr-29-metrics-derivation]] rules 2–3). Consumers must render the estimate as visibly distinct from a measured value — the ban those rules carry is on a fabricated number occupying a measured number's slot, and the separation is what keeps this compliant. `no-store`.

### metrics-null-contract

The seven `GET /api/clients/{id}/metrics/*` views return a **derived** JSON payload, not a model serialization (hence `—`). They obey the null-contract of [[adr-29-metrics-derivation]] rule 2: a metric that cannot be computed from the available events returns `null` for that value plus a `not_calculable` field naming the cause (e.g. `no_measured_growth`, `no_weight_gain`, `no_intake_in_period`, `head_count_changed`) — **never** a filled zero, an average, or an estimate. A consumer of these endpoints MUST handle `null` ([[adr-29-metrics-derivation]] consequences); a frontend that assumes a number will break, and it is correct that it breaks in development. `growth`/`growth-series`/`conversion` additionally report how many non-measurable segments were skipped ([[adr-29-metrics-derivation]] rule 3), and `summary` surfaces data inconsistencies (e.g. a fact dated after the animal's death) as flags to display, never as a load-time block ([[adr-29-metrics-derivation]] rule 5). All are read-only `GET`; the generation is the event data, computed on read, never persisted as an editable field ([[adr-24-feedlot-domain]] rule 3). `no-store`.

### feedlot-mutation-caveat

`AnimalViewSet` and `LotViewSet` are declared as full `ModelViewSet`s, so `PUT`/`PATCH`/`DELETE` resolve on `/api/animals/{id}/` and `/api/lots/{id}/`. These rows record the route surface as-built ([[adr-51-api-and-backend]] rule 1). Note, however, that the event-sourced posture treats lot counters (`head_count`, `total_weight`) and `Animal.current_weight` as **event-maintained / derived**, never hand-edited ([[adr-26-livestock-individual-and-lot]] rules 4–5, [[adr-24-feedlot-domain]] rule 3): the sanctioned way to change herd state is an `Intake`/`Weighing`/`Death`/`Exit` event, not a direct write to these rows. Whether the write verbs on these two viewsets should be narrowed to match the events' `list`/`retrieve`/`create`-only shape is a doctrine question for the ADR/API guardians, flagged here and not resolved by this documentation pass. `no-store`.

## Change protocol

- Adding or changing a row is an explicit, reviewable act: its own commit (or its own hunk in review), never smuggled into an implementation diff.
- **Removing an endpoint requires removing its row first.** The code deletion follows the row deletion, not the other way around.
- A row change invalidates the corresponding [[TDD]] entry; update it in the same cycle.
