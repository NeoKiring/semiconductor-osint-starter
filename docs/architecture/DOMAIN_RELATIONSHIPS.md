# Domain Relationships

Task: `TASK-0102-domain-glossary`
Status: documentation only — this file is the canonical, human-readable
statement of the cross-domain taxonomy and relationship catalog. It does not
replace, and is not read by, the machine-readable `relationships.yaml`,
`metrics.yaml`, or `invalidation_rules.yaml` files in each domain pack, which
remain empty pending a later, separately authorized task (see
`contracts/tasks/TASK-0104-schema-baseline.yaml` for the adjacent schema
work). This file is intentionally documentation-only: `schemas/**` and
`src/**` are outside this task's writable paths.

## Purpose

Three domain packs — `semiconductor`, `semiconductor_equipment`, and
`electronic_components` — each describe part of one physical supply chain.
Public reporting routinely blurs the boundaries between them (e.g. calling a
fab-construction announcement a "chip investment," or treating an equipment
maker's bookings headline as if it were a device maker's revenue headline).
This document fixes one shared taxonomy and records how the pieces relate, so
that later Evidence → Claim → Metric → Signal → Hypothesis work
(`schemas/evidence.schema.json` through `schemas/hypothesis.schema.json`)
starts from unambiguous concepts.

## Cross-domain taxonomy anchor

This table is the canonical version. It is duplicated verbatim in each domain
pack's `GLOSSARY.md`; if the wording ever needs to change, change it here
first and propagate.

| Category | Definition | Owning pack |
|---|---|---|
| **Device** | The semiconductor product itself: a die, packaged IC, or discrete part defined by its function (logic, memory, analog, power, discrete). A device is *what gets designed and sold*, not the tool that makes it or the building it is made in. | `semiconductor` |
| **Equipment** | A process tool used to fabricate, assemble, or test a device (litho scanner, etch chamber, deposition tool, tester). Equipment is *capital goods sold to fabs*, not the device it produces. | `semiconductor_equipment` |
| **Fab Infrastructure** | The facility and utility systems that house and support equipment: cleanroom shell, ultra-pure water, bulk/specialty gas delivery, sub-fab chillers, power distribution. Infrastructure is *building and utility capex*, distinct from the process tools installed inside it. | `semiconductor_equipment` |
| **Component** | A discrete electronic part — passive (resistor, capacitor, inductor), connector, substrate, or a packaged semiconductor device — that is placed on a board or module. A component may *contain* a semiconductor device, but the component category itself is broader than "device." | `electronic_components` |

## Supply chain relationship map

Read top to bottom as a dependency chain. Each stage is provided by a
different, largely distinct set of companies, and each arrow typically
involves a time lag — collapsing the chain into a single simultaneous event is
the single most common source of misleading correlations across all three
domain packs (see the catalog below).

```
Fab Infrastructure  (facility, cleanroom, utilities)
        |  hosts
        v
Equipment           (litho, etch, deposition, CMP, implant, back-end/test)
        |  fabricates / packages / tests
        v
Device              (die, packaged IC, discrete)
        |  is placed on / packaged into
        v
Component           (passive, connector, substrate, or the packaged device itself)
        |  is assembled into
        v
Module / Board       -->  End product (consumer, industrial, automotive, data center, ...)
```

Notes on the map:

- Fab infrastructure and equipment are supplied largely by different vendor
  sets than device makers; a capex headline that bundles "new fab" spend often
  mixes infrastructure, equipment, and land/building costs that arrive on
  different schedules (see `MC-XD-001`).
- A device is not automatically a "component" — it becomes one only once
  packaged and placed on a board; conversely, most components are not
  semiconductor devices at all (passives, connectors, bare substrates).
- Distributors, EMS/contract manufacturers, and OSATs are industry-role
  intermediaries that sit between these stages rather than owning a stage
  outright; see `ELC-CMP-009`, `ELC-CMP-010`, and `SEM-D-007`.

## Relationship catalog

| ID | Relationship | Upstream concept | Downstream concept | Typical lag / mechanism |
|---|---|---|---|---|
| REL-001 | hosts | Fab Infrastructure (`SEQ-INF-001`) | Equipment (`SEQ-EQ-001`) | Cleanroom/utility completion precedes equipment installation; see `SEQ-INF-006`. |
| REL-002 | fabricates | Equipment (`SEQ-EQ-001`–`SEQ-EQ-009`) | Device (`SEM-D-001`, `SEM-D-002`) | Front-end process flow (litho → etch → deposition → implant → CMP, repeated) produces a finished wafer of dies. |
| REL-003 | packages / tests | Equipment (`SEQ-EQ-010`, back-end) | Device (`SEM-D-012`, packaging) | Performed by device makers or OSATs (`SEM-D-007`) after front-end fabrication. |
| REL-004 | is assembled as | Device (`SEM-D-001`) | Component (`ELC-CMP-001`, `ELC-CMP-007`) | A packaged device becomes, from the assembler's perspective, one component among many placed on a board. |
| REL-005 | is placed on | Component (`ELC-CMP-001`–`ELC-CMP-007`) | Module / Board (`ELC-CMP-005`, `ELC-CMP-008`) | Performed by EMS/contract manufacturers (`ELC-CMP-009`) or the branded product maker itself. |
| REL-006 | funds | Device-maker capex plan | Equipment maker bookings (`SEQ-EQ-016`, `SEQ-EQ-017`) | Multi-quarter lag; capex announcements precede firm orders, which precede shipments/billings. |
| REL-007 | signals (imperfectly) | Equipment maker bookings (`SEQ-EQ-016`) | Device maker future capacity / output | Bookings indicate intent, not delivered capacity; lead time (`SEQ-EQ-018`) and cancellation risk apply. |
| REL-008 | indicates (imperfectly) | Spot price (`SEM-D-019`) | Contract price / realized ASP (`SEM-D-018`) | Spot reflects a thin trading tranche and can lead or diverge from contract price; see `MC-SEM-001`. |
| REL-009 | reflects (imperfectly) | Component distributor sell-in (`ELC-CMP-010`) | End-market demand | Channel inventory dynamics and double ordering (`ELC-CMP-014`) can decouple sell-in from true demand; see `MC-ELC-001`. |

## Consolidated known misleading correlations and alternative explanations

This table consolidates the domain-specific entries recorded in each
`GLOSSARY.md` (`MC-SEM-*`, `MC-SEQ-*`, `MC-ELC-*`) and adds cross-domain
entries (`MC-XD-*`) that span more than one pack. All entries use the same
`alternative_explanations` / `invalidation_conditions` vocabulary as
`schemas/signal.schema.json` so they can seed future `relationships.yaml` /
`metrics.yaml` population without a terminology change.

| ID | Observed correlation | Naive causal read | Alternative explanation(s) | Suggested invalidation condition | Domain-specific detail |
|---|---|---|---|---|---|
| MC-XD-001 | A "new chip fab" capex announcement is reported as a single event. | "Wafer processing capacity is expanding now." | The headline figure typically bundles fab infrastructure (facility/utilities), equipment, and land/building costs that are spent and completed on different schedules over multiple years; only the equipment portion creates processing capacity, and only once installed. | No equipment order/installation milestone is disclosed within the region's typical construction-to-tool-in timeline. | See `SEQ-INF-006`, `MC-SEQ-001`, `MC-SEQ-004`. |
| MC-XD-002 | Equipment maker bookings/book-to-bill (`SEQ-EQ-016`) rise. | "Device maker output and revenue will rise on the same timeline." | Bookings reflect equipment maker order intake, several stages upstream of device output; lead time, cancellation risk, and the fab-infrastructure-first sequencing (`REL-001`) all interpose delay. | Device maker wafer-start or capacity-utilization data (`SEM-D-016`) does not rise within the combined infrastructure + equipment lead-time window. | See `MC-SEQ-002`, `REL-006`, `REL-007`. |
| MC-XD-003 | A sector-wide index or ETF (e.g., a semiconductor index) moves sharply on a headline (export control, guidance beat, geopolitical event). | "Every company in the chain — device, equipment, and component makers alike — experienced an equivalent fundamental change." | Index-level moves transmit sentiment across all constituents uniformly; actual revenue/exposure to the triggering event is concentrated in specific companies and product lines that differ by domain pack. | Company-level disclosed exposure (from filings) to the triggering product/region is small relative to the index-wide price reaction. | See `MC-SEM-002`, `MC-SEM-003`, `MC-SEQ-005`, `MC-ELC-004`. |
| MC-SEM-001 | Spot DRAM/NAND price rises sharply. | "Demand supercycle has started; company revenue will follow proportionally." | Spot market volume is a small, thin slice of total shipments; contract price (the bulk of revenue) moves more slowly and by less. | Contract price / ASP guidance moves by materially less than the spot move, or lags it by more than one quarter. | `domain_packs/semiconductor/GLOSSARY.md` |
| MC-SEM-002 | A device maker raises guidance and the stock rises. | "The guidance raise caused the price move." | Index rebalancing, short covering, or sector sentiment can move price independent of, or in excess of, the guidance change. | Peer companies without a guidance change move by a comparable magnitude the same day. | `domain_packs/semiconductor/GLOSSARY.md` |
| MC-SEM-003 | An export-control headline coincides with sector-wide decline. | "Every company suffers an equivalent fundamental impact." | Revenue exposure to the controlled product/market is usually concentrated in a few names. | Company-specific exposure is small relative to the price reaction. | `domain_packs/semiconductor/GLOSSARY.md` |
| MC-SEM-004 | A memory maker cuts capex. | "Supply will tighten soon." | Capex-to-bit-supply conversion has a multi-quarter lag; near-term supply is already committed. | Near-term shipment guidance shows no corresponding decline. | `domain_packs/semiconductor/GLOSSARY.md` |
| MC-SEM-005 | A design win is announced. | "Material revenue is imminent." | Design wins can precede production by years, or be dropped/delayed. | No corresponding change in near-term revenue guidance or customer ramp disclosures. | `domain_packs/semiconductor/GLOSSARY.md` |
| MC-SEQ-001 | A device maker announces a new-fab capex plan. | "Equipment orders/revenue rise immediately." | Construction must reach a completion stage before tool install; the figure blends construction and equipment spend. | Equipment maker backlog/bookings show no corresponding rise within typical construction timelines. | `domain_packs/semiconductor_equipment/GLOSSARY.md` |
| MC-SEQ-002 | Book-to-bill rises above 1.0. | "Near-term equipment revenue growth is assured." | Bookings can include cancellable orders, deposits, or pull-ins that do not convert on schedule. | Billings/shipments do not rise within the typical lead time for the tool types involved. | `domain_packs/semiconductor_equipment/GLOSSARY.md` |
| MC-SEQ-003 | Industry-wide WFE forecast is revised up. | "Every equipment maker benefits proportionally." | WFE mix differs by process step/node; a revision concentrated in one technology does not lift unrelated makers. | The company's own segment mix shows no exposure to the driving technology. | `domain_packs/semiconductor_equipment/GLOSSARY.md` |
| MC-SEQ-004 | A cleanroom/fab construction announcement is reported as a "chip fab investment." | "Equivalent to new processing capacity online." | Construction and equipment spend are often reported together though only equipment creates capacity; construction can stall or be repurposed. | No equipment order/installation milestone within the typical timeline. | `domain_packs/semiconductor_equipment/GLOSSARY.md` |
| MC-SEQ-005 | Export control restricts one equipment category to one region. | "All equipment makers face equivalent impact." | Exposure is concentrated in the named companies/tool categories/regions. | Company-level exposure is small relative to the sector-wide reaction. | `domain_packs/semiconductor_equipment/GLOSSARY.md` |
| MC-ELC-001 | Distributor sell-in revenue grows. | "End-market demand grows at the same rate." | Channel inventory building or safety-stock rebuild can decouple sell-in from sell-through. | Sell-through/channel-inventory disclosures show no comparable growth. | `domain_packs/electronic_components/GLOSSARY.md` |
| MC-ELC-002 | Component prices rise and lead times extend (allocation). | "End-product demand is surging." | Supply-side constraints or double ordering can drive allocation with flat/falling true demand. | End-product unit shipment/sell-through data shows no corresponding increase. | `domain_packs/electronic_components/GLOSSARY.md` |
| MC-ELC-003 | A component maker reports rising BOM content per unit. | "This uniformly compresses downstream margins." | Contract structures (fixed-price, cost pass-through, long-term agreements) vary by relationship. | Downstream gross margin does not move as implied. | `domain_packs/electronic_components/GLOSSARY.md` |
| MC-ELC-004 | A shortage narrative for one component category coincides with sector-wide weakness. | "The shortage causes a sector-wide fundamental impact." | Sector indices transmit sentiment broadly regardless of individual exposure. | Company-level exposure is small relative to the price reaction. | `domain_packs/electronic_components/GLOSSARY.md` |

## Governance and boundaries

- This file, and the three `GLOSSARY.md` files it cross-references, are
  documentation produced under `TASK-0102-domain-glossary`. They are advisory
  reference material for report authors and for future signal/relationship
  design work.
- They are not a source of truth for automated processing: the
  `schemas/*.json` files and the (currently empty) `relationships.yaml` /
  `metrics.yaml` / `invalidation_rules.yaml` files in each domain pack remain
  the governed, machine-readable artifacts and are out of scope for this task
  (`forbidden_paths: schemas/**, src/**`).
- IDs in this catalog (`REL-*`, `MC-XD-*`, and the domain-prefixed `MC-*`
  entries) are stable identifiers intended for reuse when those
  machine-readable files are populated, so that documentation and schema-level
  artifacts can reference the same concepts without renaming them.

## See also

- [`domain_packs/semiconductor/GLOSSARY.md`](../../domain_packs/semiconductor/GLOSSARY.md)
- [`domain_packs/semiconductor_equipment/GLOSSARY.md`](../../domain_packs/semiconductor_equipment/GLOSSARY.md)
- [`domain_packs/electronic_components/GLOSSARY.md`](../../domain_packs/electronic_components/GLOSSARY.md)
- [`schemas/signal.schema.json`](../../schemas/signal.schema.json)
- [`schemas/hypothesis.schema.json`](../../schemas/hypothesis.schema.json)
