<!-- LIVE-DOC:START — alvs-feedlot-campo live-doc; see [[adr-17-live-doc-backlinks]]
     Governed by: [[adr-52-frontend-and-design-system]] · [[adr-29-metrics-derivation]] · [[adr-28-animal-lifecycle-and-sanitary]] · [[adr-22-showcase-ready-components]]
     Docs: [[FRONTEND]] · [[DESIGN-SYSTEM]]
     LIVE-DOC:END -->

<!--
  The growth curve: weight per head at every weighing, for one lot or for all of
  them ([[FEEDLOT]]). Distinct from GrowthCostChart, which despite its name plots
  only the daily charge — this one plots kilos.

  It draws exactly what the backend measured and nothing else
  ([[adr-29-metrics-derivation]] rule 1): one point per weighing, the head count
  that reading covered, and the ADG the backend derived. A segment the backend
  refused to measure (`head_count_changed`, [[adr-28-animal-lifecycle-and-sanitary]]
  decision 2) is drawn as a DASHED link, never as a solid line pretending the
  gain was measured.

  Where recorded deaths explain that refusal, the point carries a mortality
  marker with the kilos lost. Those kilos are shown apart from the curve and
  labelled by basis — `recorded` came off a death that carried its own weight,
  `estimated` was inferred from the previous reading's weight per head. The
  estimate is never added to the curve and never to kilos gained.

  Inline SVG, self-contained, theme-token colours. Mounts with zero props and
  never throws ([[adr-22-showcase-ready-components]] rule 1).
-->
<script lang="ts" module>
  export type GrowthPoint = {
    date?: string;
    weight?: string | number | null;
    head_count?: number | null;
    weight_per_head?: string | number | null;
    adg?: string | number | null;
    not_calculable?: string;
    mortality?: {
      dead_head?: number;
      recorded_kg?: string | number | null;
      estimated_kg?: string | number | null;
      lost_kg?: string | number | null;
      basis?: string;
      not_calculable?: string;
    } | null;
  };
</script>

<script lang="ts">
  import { formatNumber } from "$lib/components/data/NumericValue.svelte";

  let {
    points = [],
    emptyLabel = "",
    ariaLabel = "",
    headLabel = "",
    adgLabel = "",
    lostLabel = "",
    basisLabels = {},
    unmeasuredLabel = "",
  }: {
    points?: GrowthPoint[];
    emptyLabel?: string;
    ariaLabel?: string;
    headLabel?: string;
    adgLabel?: string;
    lostLabel?: string;
    /** basis key -> translated word (recorded / estimated / mixed). */
    basisLabels?: Record<string, string>;
    unmeasuredLabel?: string;
  } = $props();

  function num(v: unknown): number | null {
    if (v === null || v === undefined || v === "") return null;
    const n = Number(v);
    return Number.isNaN(n) ? null : n;
  }

  const W = 720;
  const H = 260;
  const PAD = { top: 18, right: 16, bottom: 34, left: 16 };
  const plotW = W - PAD.left - PAD.right;
  const plotH = H - PAD.top - PAD.bottom;

  const rows = $derived(
    points
      .map((p) => ({
        date: String(p.date ?? ""),
        kg: num(p.weight_per_head),
        head: p.head_count ?? null,
        adg: num(p.adg),
        unmeasured: Boolean(p.not_calculable),
        lost: num(p.mortality?.lost_kg),
        deadHead: p.mortality?.dead_head ?? 0,
        basis: p.mortality?.basis ?? "",
      }))
      // A reading with no weight per head cannot be placed on a kilo axis.
      .filter((r) => r.kg !== null),
  );

  const n = $derived(rows.length);
  const hasData = $derived(n > 0);

  // The axis starts at the lowest reading, not at zero: a feedlot curve that
  // starts at 0 kg compresses every real difference into the top sliver.
  const lo = $derived(hasData ? Math.min(...rows.map((r) => r.kg as number)) : 0);
  const hi = $derived(hasData ? Math.max(...rows.map((r) => r.kg as number)) : 1);
  const span = $derived(Math.max(1, hi - lo));

  const slot = $derived(n > 1 ? plotW / (n - 1) : plotW);
  const xAt = (i: number) => PAD.left + (n > 1 ? slot * i : plotW / 2);
  const yAt = (kg: number) => PAD.top + (plotH - ((kg - lo) / span) * plotH);

  const coords = $derived(rows.map((r, i) => ({ ...r, x: xAt(i), y: yAt(r.kg as number) })));

  /** One <path> per segment so a refused segment can be dashed on its own. */
  const segments = $derived(
    coords.slice(1).map((p, i) => ({
      d: `M${coords[i].x.toFixed(1)},${coords[i].y.toFixed(1)} L${p.x.toFixed(1)},${p.y.toFixed(1)}`,
      unmeasured: p.unmeasured,
    })),
  );

  const totalLost = $derived(
    coords.reduce((sum, p) => sum + (p.lost ?? 0), 0),
  );
  const anyUnmeasured = $derived(coords.some((p) => p.unmeasured));
</script>

<div class="flex flex-col gap-3">
  {#if hasData}
    <svg viewBox={`0 0 ${W} ${H}`} class="h-64 w-full" role="img" aria-label={ariaLabel}>
      {#each segments as seg}
        <path
          d={seg.d}
          fill="none"
          stroke="var(--chart-2)"
          stroke-width="2.5"
          stroke-linecap="round"
          stroke-dasharray={seg.unmeasured ? "6 5" : undefined}
          opacity={seg.unmeasured ? 0.5 : 1}
          vector-effect="non-scaling-stroke"
        />
      {/each}

      {#each coords as p}
        <!-- A point that lost head to mortality gets a halo, sized by nothing —
             it is a flag, not a second magnitude. -->
        {#if p.lost !== null && p.lost > 0}
          <circle cx={p.x} cy={p.y} r="9" fill="var(--chart-5)" opacity="0.18" />
          <circle cx={p.x} cy={p.y} r="9" fill="none" stroke="var(--chart-5)" stroke-width="1.5" />
        {/if}
        <circle cx={p.x} cy={p.y} r="3.5" fill="var(--chart-2)" />
        <title>
          {p.date} · {formatNumber(p.kg, undefined, "es", 0)} kg/{headLabel}{p.head !== null
            ? ` · ${p.head} ${headLabel}`
            : ""}{p.adg !== null ? ` · ${adgLabel} ${formatNumber(p.adg, undefined, "es", 2)}` : ""}
        </title>
      {/each}
    </svg>

    <!-- The reading table carries what the curve cannot: head count per weighing. -->
    <div class="overflow-x-auto">
      <table class="w-full text-sm">
        <tbody>
          {#each coords as p}
            <tr class="border-t border-border/40">
              <td class="py-1 pr-3 text-muted-foreground tabular-nums">{p.date}</td>
              <td class="py-1 pr-3 text-right tabular-nums"
                >{formatNumber(p.kg, undefined, "es", 0)} kg</td
              >
              <td class="py-1 pr-3 text-right tabular-nums text-muted-foreground"
                >{p.head ?? "—"} {headLabel}</td
              >
              <td class="py-1 pr-3 text-right tabular-nums text-muted-foreground">
                {#if p.adg !== null}
                  {formatNumber(p.adg, undefined, "es", 2)} kg/d
                {:else}
                  <span title={unmeasuredLabel}>—</span>
                {/if}
              </td>
              <td class="py-1 text-right tabular-nums">
                {#if p.lost !== null && p.lost > 0}
                  <span style="color: var(--chart-5);">
                    −{formatNumber(p.lost, undefined, "es", 0)} kg
                    <span class="text-xs opacity-70"
                      >({p.deadHead} · {basisLabels[p.basis] ?? p.basis})</span
                    >
                  </span>
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>

    <div class="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-muted-foreground">
      {#if anyUnmeasured}
        <span class="inline-flex items-center gap-1.5">
          <span class="inline-block h-0 w-6 border-t-2 border-dashed" style="border-color: var(--chart-2);"
          ></span>{unmeasuredLabel}
        </span>
      {/if}
      {#if totalLost > 0}
        <span class="inline-flex items-center gap-1.5">
          <span class="size-2.5 rounded-full" style="background: var(--chart-5);"></span>{lostLabel}
          <span class="tabular-nums">{formatNumber(totalLost, undefined, "es", 0)} kg</span>
        </span>
      {/if}
    </div>
  {:else}
    <div
      class="flex h-64 items-center justify-center rounded-lg border border-dashed border-border text-sm text-muted-foreground"
    >
      {emptyLabel}
    </div>
  {/if}
</div>
