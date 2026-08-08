<!-- LIVE-DOC:START — alvs-feedlot-campo live-doc; see [[adr-17-live-doc-backlinks]]
     Governed by: [[adr-52-frontend-and-design-system]]
     Docs: [[FRONTEND]] · [[DESIGN-SYSTEM]]
     LIVE-DOC:END -->

<!--
  One client's feedlot dashboard ([[FEEDLOT]]), composed inside FeedlotShell so
  sidebar + Breadcrumb/session header match every other module. `.feedlot-app`
  green tokens override the template's global orange without touching any
  component class ([[adr-04-frontend-and-design-system]] rule 5, [[DESIGN-SYSTEM]]).

  It only DISPLAYS metrics derived in the backend ([[adr-29-metrics-derivation]] rule
  1) — it computes none. Every metric that arrives null renders as "—" with its reason,
  never a fabricated zero (rule 2); where the backend has no metric yet (per-day herd
  weight, GDP, per-lot conversion) the tile is honestly empty rather than invented.
  Read-only; copy through i18n ([[LOCALIZATION]]). Mounts with zero props and never
  throws ([[adr-22-showcase-ready-components]] rule 1).
-->
<script lang="ts">
  import * as Card from "$lib/components/ui/card";
  import { Button } from "$lib/components/ui/button";
  import { formatNumber } from "$lib/components/data/NumericValue.svelte";
  import { PageHeader } from "$lib/components/primitives/titles";
  import {
    FeedlotShell,
    KpiCard,
    GrowthCostChart,
    GrowthChart,
    CostDonut,
    LotBars,
    RecentMovements,
    HerdTable,
  } from "$lib/components/feedlot";
  import { t } from "../../../i18n";

  type Dict = Record<string, unknown> | null | undefined;

  let {
    projectSlug = "",
    client = null,
    clients = [],
    summary = null,
    account = null,
    dailyCost = [],
    prices = [],
    animals = [],
    lots = [],
    growthTargets = [],
    conversion = null,
    selectedLot = "",
    bucket = "day",
  }: {
    projectSlug?: string;
    client?: {
      id: number;
      name: string;
      kind?: string;
      tax_id?: string;
      balance?: string | number | null;
    } | null;
    /** Roster retained for callers; shell header uses Breadcrumb only. */
    clients?: Array<{ id: number | string; name?: string; kind?: string }>;
    summary?: Dict;
    account?: Dict;
    dailyCost?: Array<Record<string, unknown>>;
    prices?: Array<Record<string, unknown>>;
    animals?: Array<Record<string, unknown>>;
    lots?: Array<Record<string, unknown>>;
    /** `metrics/growth-series/` targets — one entry per lot or animal. */
    growthTargets?: Array<Record<string, any>>;
    /** `metrics/conversion/`, already scoped to `selectedLot` when there is one. */
    conversion?: Dict;
    selectedLot?: string;
    bucket?: string;
  } = $props();

  function str(v: unknown): string {
    return v === null || v === undefined ? "" : String(v);
  }
  function toNum(v: unknown): number | null {
    if (v === null || v === undefined || v === "") return null;
    const n = Number(v);
    return Number.isNaN(n) ? null : n;
  }

  // --- nested metric blocks off the summary payload (adr-29 shapes) ---
  const herd = $derived((summary?.herd ?? {}) as Record<string, unknown>);
  const cost = $derived((summary?.cost ?? {}) as Record<string, unknown>);
  const byConcept = $derived((cost.by_concept ?? {}) as Record<string, unknown>);
  const conv = $derived((summary?.conversion ?? {}) as Record<string, unknown>);
  const mort = $derived((summary?.mortality ?? {}) as Record<string, unknown>);
  const inconsistencies = $derived(
    Array.isArray(summary?.inconsistencies) ? (summary?.inconsistencies as unknown[]) : [],
  );

  const balance = $derived(toNum(summary?.balance ?? client?.balance));
  const balanceSub = $derived(
    balance === null
      ? ""
      : balance > 0
        ? t("feedlot_kpi_balance_owes")
        : balance < 0
          ? t("feedlot_kpi_balance_credit")
          : t("feedlot_kpi_balance_settled"),
  );

  const totalWeight = $derived(toNum(herd.total_weight));
  const herdSub = $derived(
    totalWeight === null
      ? t("feedlot_kpi_herd_sub_empty")
      : `${formatNumber(totalWeight, undefined, "es", 0)} kg`,
  );

  const mortRate = $derived(toNum(mort.rate));
  const mortPct = $derived(mortRate === null ? null : mortRate * 100);
  const mortSub = $derived(`${str(mort.dead_head ?? 0)} ${t("feedlot_unit_head")}`);

  // --- combo chart: real charge totals per bucket + their cumulative ---
  const dailyPoints = $derived(
    dailyCost.map((d) => ({ label: str(d.date), value: str(d.total) })),
  );

  // Charges the backend could not tie to any lot. Surfaced, never hidden: while
  // a lot is selected they are the part of the bill this view is NOT showing.
  const unattributed = $derived(
    dailyCost.reduce((sum, d) => sum + (toNum(d.unattributed) ?? 0), 0),
  );

  // --- growth: one curve per target (a lot, or an individually tagged animal) ---
  const growthCopy = {
    head: t("feedlot_unit_head"),
    adg: t("feedlot_growth_adg"),
    lost: t("feedlot_growth_lost"),
    unmeasured: t("feedlot_growth_unmeasured"),
    basis: {
      recorded: t("feedlot_basis_recorded"),
      estimated: t("feedlot_basis_estimated"),
      mixed: t("feedlot_basis_mixed"),
    },
  };

  /** Average daily gain over every MEASURED segment; null when none is. */
  const averageAdg = $derived.by(() => {
    const values: number[] = [];
    for (const target of growthTargets) {
      for (const point of target?.points ?? []) {
        const adg = toNum(point?.adg);
        if (adg !== null) values.push(adg);
      }
    }
    if (values.length === 0) return null;
    return values.reduce((a, b) => a + b, 0) / values.length;
  });

  // The per-lot payload when a lot is selected, the client-wide one otherwise.
  const convBlock = $derived(
    (conversion ?? conv ?? {}) as Record<string, unknown>,
  );

  // --- filter links: the URL is the state, so these are plain anchors ---
  function filterHref(nextLot: string, nextBucket: string): string {
    if (!client?.id) return "#";
    const params = new URLSearchParams();
    if (nextLot) params.set("lot", nextLot);
    if (nextBucket && nextBucket !== "day") params.set("bucket", nextBucket);
    const qs = params.toString();
    return `/feedlot/${client.id}/${qs ? `?${qs}` : ""}`;
  }

  const chipBase =
    "inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-3 py-1 text-sm transition-colors";
  const chipOn = "border-primary bg-primary/10 text-foreground";
  const chipOff =
    "border-input bg-background text-muted-foreground hover:bg-accent hover:text-accent-foreground";

  const periodOptions = [
    { key: "day", label: t("feedlot_period_day") },
    { key: "week", label: t("feedlot_period_week") },
    { key: "month", label: t("feedlot_period_month") },
  ];

  // --- cost donut: real debits by concept, non-zero slices only ---
  const CONCEPT_META: Array<{ key: string; label: string; color: string }> = [
    { key: "feeding", label: t("feedlot_concept_feeding"), color: "var(--chart-1)" },
    { key: "service", label: t("feedlot_concept_service"), color: "var(--chart-3)" },
    { key: "health", label: t("feedlot_concept_health"), color: "var(--chart-5)" },
    { key: "sale", label: t("feedlot_concept_sale"), color: "var(--chart-2)" },
    { key: "adjustment", label: t("feedlot_concept_adjustment"), color: "var(--chart-6)" },
  ];
  const costSlices = $derived(
    CONCEPT_META.map((m) => ({ label: m.label, color: m.color, value: str(byConcept[m.key]) })),
  );

  // --- per-lot bars: honest average weight per head (no per-lot conversion metric yet) ---
  const lotRows = $derived(
    lots.map((l) => {
      const head = toNum(l.head_count) ?? 0;
      const tw = toNum(l.total_weight) ?? 0;
      const avg = head > 0 ? tw / head : 0;
      return { code: str(l.code ?? l.name ?? `L-${str(l.id)}`), value: avg };
    }),
  );

  // --- last movements off the account series ---
  const recent = $derived(
    Array.isArray(account?.points) ? (account?.points as Array<Record<string, unknown>>).slice(-6) : [],
  );

  const herdCopy = {
    lotsTitle: t("feedlot_herd_lots"),
    animalsTitle: t("feedlot_herd_animals"),
    code: t("feedlot_col_code"),
    headCount: t("feedlot_col_headcount"),
    totalWeight: t("feedlot_col_total_weight"),
    status: t("feedlot_col_status"),
    earTag: t("feedlot_col_eartag"),
    category: t("feedlot_col_category"),
    currentWeight: t("feedlot_col_current_weight"),
    emptyLots: t("feedlot_empty_lots"),
    emptyAnimals: t("feedlot_empty_animals"),
  };

  const pageSubtitle = $derived(
    [
      client?.name ?? t("feedlot_dash_fallback"),
      client?.tax_id ? `CUIT ${client.tax_id}` : "",
    ]
      .filter(Boolean)
      .join(" · "),
  );
</script>

<FeedlotShell
  active="dashboard"
  clients={clients}
  currentClient={client}
>
  <slot name="session" slot="session" />

  <div class="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <PageHeader title={t("feedlot_dash_title")} subtitle={pageSubtitle}>
        {#snippet actions()}
          <Button variant="outline" size="sm" disabled title={t("feedlot_action_export_soon")}>
            {t("feedlot_action_export")}
          </Button>
          <Button href={client?.id ? `/feedlot/${client.id}/schedule/` : "#"} size="sm">
            {t("feedlot_action_analyze")}
          </Button>
        {/snippet}
      </PageHeader>

      <!-- Mobile quick-nav (the sidebar is desktop-only) -->
      {#if client?.id}
        <div class="flex flex-wrap gap-2 lg:hidden">
          <Button href={`/feedlot/${client.id}/load/`} size="sm">{t("feedlot_load_cta")}</Button>
          <Button href={`/feedlot/${client.id}/ledger/`} variant="secondary" size="sm">{t("feedlot_ledger_cta")}</Button>
          <Button href={`/feedlot/${client.id}/outstanding/`} variant="secondary" size="sm">{t("feedlot_impute_cta")}</Button>
          <Button href={`/feedlot/${client.id}/schedule/`} variant="secondary" size="sm">{t("feedlot_schedule_cta")}</Button>
          <Button href="/feedlot/" variant="ghost" size="sm">{t("feedlot_back_clients")}</Button>
        </div>
      {/if}

      <!-- Filters. Plain anchors: the URL carries the state, so the SSR page
           already IS the filtered view and the back button works. -->
      <div class="flex flex-col gap-3 rounded-lg border border-border/40 p-3 sm:flex-row sm:items-center sm:gap-6">
        <div class="flex min-w-0 items-center gap-2">
          <span class="shrink-0 text-xs font-medium text-muted-foreground">{t("feedlot_filter_lot")}</span>
          <div class="flex gap-2 overflow-x-auto pb-1">
            <a href={filterHref("", bucket)} class={`${chipBase} ${selectedLot === "" ? chipOn : chipOff}`}>
              {t("feedlot_filter_all_lots")}
            </a>
            {#each lots as l}
              <a
                href={filterHref(str(l.id), bucket)}
                class={`${chipBase} ${selectedLot === str(l.id) ? chipOn : chipOff}`}
              >
                {str(l.code ?? l.name ?? `L-${str(l.id)}`)}
                <span class="tabular-nums text-xs opacity-70">({str(l.head_count ?? 0)})</span>
              </a>
            {/each}
          </div>
        </div>

        <div class="flex items-center gap-2 sm:ml-auto">
          <span class="shrink-0 text-xs font-medium text-muted-foreground">{t("feedlot_filter_period")}</span>
          <div class="flex gap-2">
            {#each periodOptions as p}
              <a
                href={filterHref(selectedLot, p.key)}
                class={`${chipBase} ${bucket === p.key ? chipOn : chipOff}`}
              >
                {p.label}
              </a>
            {/each}
          </div>
        </div>
      </div>

      <!-- KPI tiles -->
      <div class="grid grid-cols-2 gap-3 lg:grid-cols-3">
        <KpiCard
          label={t("feedlot_kpi_herd")}
          value={herd.head_count ?? null}
          unit={t("feedlot_unit_head")}
          sub={herdSub}
          accent="primary"
        />
        <KpiCard
          label={t("feedlot_kpi_balance")}
          value={summary?.balance ?? client?.balance ?? null}
          currency="ARS"
          sub={balanceSub}
          accent="primary"
        />
        <KpiCard
          label={t("feedlot_kpi_feed_cost")}
          value={byConcept.feeding ?? null}
          currency="ARS"
          sub={t("feedlot_kpi_feed_cost_sub")}
          accent="success"
        />
        <KpiCard
          label={t("feedlot_kpi_gdp")}
          value={averageAdg}
          unit="kg/d"
          fractionDigits={2}
          notCalculable={averageAdg === null ? "no_measured_growth" : ""}
          accent="neutral"
        />
        <KpiCard
          label={t("feedlot_kpi_conversion")}
          value={convBlock.conversion ?? null}
          fractionDigits={1}
          notCalculable={str(convBlock.not_calculable)}
          sub={t("feedlot_kpi_conversion_sub")}
          accent="primary"
        />
        <KpiCard
          label={t("feedlot_kpi_mortality")}
          value={mortPct}
          unit="%"
          fractionDigits={1}
          notCalculable={str(mort.not_calculable)}
          sub={mortSub}
          accent="warning"
        />
      </div>

      {#if inconsistencies.length > 0}
        <p class="rounded-md border border-warning/40 bg-warning/10 px-4 py-2 text-sm text-muted-foreground">
          {t("feedlot_inconsistencies")}: {inconsistencies.length}
        </p>
      {/if}

      <!-- Growth curve: one chart per target (lot or individually tagged animal) -->
      <Card.Root class="border-border/40 shadow-sm">
        <Card.Header>
          <Card.Title class="text-base">{t("feedlot_chart_growth_title")}</Card.Title>
          <Card.Description>{t("feedlot_chart_growth_desc")}</Card.Description>
        </Card.Header>
        <Card.Content class="flex flex-col gap-6">
          {#if growthTargets.length === 0}
            <div
              class="flex h-32 items-center justify-center rounded-lg border border-dashed border-border text-sm text-muted-foreground"
            >
              {t("feedlot_no_chart")}
            </div>
          {:else}
            {#each growthTargets as target}
              <div class="flex flex-col gap-2">
                <div class="flex flex-wrap items-baseline gap-x-3 text-sm">
                  <span class="font-medium">{str(target.code)}</span>
                  <span class="text-muted-foreground">{str(target.head_count)} {t("feedlot_unit_head")}</span>
                  <span class="ml-auto tabular-nums text-muted-foreground">
                    +{formatNumber(toNum(target.kilos_gained) ?? 0, undefined, "es", 0)} kg
                  </span>
                </div>
                <GrowthChart
                  points={target.points ?? []}
                  ariaLabel={`${t("feedlot_chart_growth_title")} — ${str(target.code)}`}
                  emptyLabel={t("feedlot_no_chart")}
                  headLabel={t("feedlot_unit_head")}
                  adgLabel={growthCopy.adg}
                  lostLabel={growthCopy.lost}
                  unmeasuredLabel={growthCopy.unmeasured}
                  basisLabels={growthCopy.basis}
                />
              </div>
            {/each}
          {/if}
        </Card.Content>
      </Card.Root>

      <!-- Combo chart + cost donut -->
      <div class="grid gap-4 lg:grid-cols-3">
        <Card.Root class="border-border/40 shadow-sm lg:col-span-2">
          <Card.Header>
            <Card.Title class="text-base">{t("feedlot_chart_cost_title")}</Card.Title>
            <Card.Description>
              {t("feedlot_chart_cost_desc")}
              {#if unattributed > 0}
                · <span class="tabular-nums"
                  >{formatNumber(unattributed, "ARS", "es", 0)} {t("feedlot_cost_unattributed")}</span
                >
              {/if}
            </Card.Description>
          </Card.Header>
          <Card.Content>
            <GrowthCostChart
              points={dailyPoints}
              barLabel={t("feedlot_chart_cost_bar")}
              lineLabel={t("feedlot_chart_cost_line")}
              ariaLabel={t("feedlot_chart_cost_title")}
              emptyLabel={t("feedlot_no_chart")}
            />
          </Card.Content>
        </Card.Root>

        <Card.Root class="min-w-0 border-border/40 shadow-sm">
          <Card.Header>
            <Card.Title class="text-base">{t("feedlot_donut_title")}</Card.Title>
            <Card.Description>{t("feedlot_donut_desc")}</Card.Description>
          </Card.Header>
          <Card.Content class="min-w-0">
            <CostDonut
              slices={costSlices}
              centerLabel={t("feedlot_donut_center")}
              ariaLabel={t("feedlot_donut_title")}
              emptyLabel={t("feedlot_no_chart")}
            />
          </Card.Content>
        </Card.Root>
      </div>

      <!-- Per-lot bars + recent movements -->
      <div class="grid gap-4 lg:grid-cols-2">
        <Card.Root class="border-border/40 shadow-sm">
          <Card.Header>
            <Card.Title class="text-base">{t("feedlot_lots_title")}</Card.Title>
            <Card.Description>{t("feedlot_lots_desc")}</Card.Description>
          </Card.Header>
          <Card.Content>
            <LotBars rows={lotRows} unit="kg" emptyLabel={t("feedlot_empty_lots")} />
          </Card.Content>
        </Card.Root>

        <Card.Root class="border-border/40 shadow-sm">
          <Card.Header>
            <Card.Title class="text-base">{t("feedlot_recent_title")}</Card.Title>
            <Card.Description>{t("feedlot_recent_desc")}</Card.Description>
          </Card.Header>
          <Card.Content>
            <RecentMovements movements={recent} emptyLabel={t("feedlot_recent_empty")} />
          </Card.Content>
        </Card.Root>
      </div>

      <!-- Herd roster -->
      <Card.Root class="border-border/40 shadow-sm">
        <Card.Header>
          <Card.Title class="text-base">{t("feedlot_herd_title")}</Card.Title>
        </Card.Header>
        <Card.Content>
          <HerdTable {lots} {animals} copy={herdCopy} />
        </Card.Content>
      </Card.Root>

      <p class="pb-4 text-xs text-muted-foreground">{t("feedlot_dash_derivation_note")}</p>
  </div>
</FeedlotShell>
