# Semiconductor Domain Glossary

Domain Pack: `semiconductor` — Semiconductor Devices and Markets
Task: `TASK-0102-domain-glossary`
Scope note: this file is documentation. It does not replace `relationships.yaml`,
`metrics.yaml`, or `invalidation_rules.yaml` in this pack, which remain
machine-readable artifacts for a later, separately authorized task.

## Cross-domain taxonomy anchor

All three domain packs (`semiconductor`, `semiconductor_equipment`,
`electronic_components`) share one four-way concept taxonomy so that a term in
any glossary can be placed unambiguously. This anchor is duplicated verbatim in
all three glossaries and in
[`docs/architecture/DOMAIN_RELATIONSHIPS.md`](../../docs/architecture/DOMAIN_RELATIONSHIPS.md);
that file is the canonical source if wording ever needs to change.

| Category | Definition | Owning pack |
|---|---|---|
| **Device** | The semiconductor product itself: a die, packaged IC, or discrete part defined by its function (logic, memory, analog, power, discrete). A device is *what gets designed and sold*, not the tool that makes it or the building it is made in. | `semiconductor` |
| **Equipment** | A process tool used to fabricate, assemble, or test a device (litho scanner, etch chamber, deposition tool, tester). Equipment is *capital goods sold to fabs*, not the device it produces. | `semiconductor_equipment` |
| **Fab Infrastructure** | The facility and utility systems that house and support equipment: cleanroom shell, ultra-pure water, bulk/specialty gas delivery, sub-fab chillers, power distribution. Infrastructure is *building and utility capex*, distinct from the process tools installed inside it. | `semiconductor_equipment` |
| **Component** | A discrete electronic part — passive (resistor, capacitor, inductor), connector, substrate, or a packaged semiconductor device — that is placed on a board or module. A component may *contain* a semiconductor device, but the component category itself is broader than "device." | `electronic_components` |

This pack (`semiconductor`) primarily defines **Device** terms. Equipment, fab
infrastructure, and component terms are cross-referenced here only where
needed to keep the device definition unambiguous; their canonical definitions
live in the other two glossaries.

## Terms

| ID | Term | Category | Definition | Distinguish from |
|---|---|---|---|---|
| SEM-D-001 | Semiconductor device | Device | A discrete electronic part whose function depends on the electrical properties of a semiconductor material (silicon, SiC, GaN, GaAs). Includes logic, memory, analog, and power ICs and discretes. | Not the machine that fabricates it (`SEQ-EQ-*`, in `semiconductor_equipment/GLOSSARY.md`); not the finished board it is soldered onto (`ELC-CMP-*`, in `electronic_components/GLOSSARY.md`). |
| SEM-D-002 | Integrated circuit (IC) | Device | A device with multiple transistors/circuit elements fabricated on a single die. | A "discrete" (SEM-D-005) has a single active element. |
| SEM-D-003 | IDM (Integrated Device Manufacturer) | Device | A company that designs and manufactures its own devices in owned fabs (e.g., memory makers, some analog/power makers). | A fabless company (SEM-D-004) designs but outsources fabrication to a foundry. |
| SEM-D-004 | Fabless | Device | A company that designs devices but owns no wafer fab; it contracts a foundry for fabrication. | Foundry (SEM-D-006) is the manufacturing counterpart; fab-lite firms retain partial internal capacity. |
| SEM-D-005 | Discrete semiconductor | Device | A single-function device (diode, single transistor, discrete power switch) rather than an integrated circuit. | Distinct from a passive component (ELC-CMP-002), which contains no semiconductor material. |
| SEM-D-006 | Foundry | Device | A company that fabricates devices designed by other (usually fabless) companies, on a contract-manufacturing basis. | A foundry operates fabs and buys equipment, but is not itself an equipment maker (SEQ-EQ-001). |
| SEM-D-007 | OSAT (Outsourced Semiconductor Assembly and Test) | Device | A company providing back-end packaging and test services to device makers, as a contracted service rather than owned capacity. | OSAT is a service provider that *uses* back-end equipment (SEQ-EQ-010); it is not the equipment maker. |
| SEM-D-008 | Process node | Device | A generation label (e.g., "5nm", "28nm") describing a fabrication process's characteristic feature size and design rules. Node names since ~20nm are marketing labels, not literal linear measurements. | Distinct from equipment generation (e.g., "EUV-capable"), which is one input to enabling a node but not the node itself. |
| SEM-D-009 | Wafer | Device (substrate) | A thin disc of semiconductor material (commonly silicon) on which many dies are fabricated simultaneously. | Distinct from a wafer fab (fab infrastructure) and from lithography/etch tools that process it. |
| SEM-D-010 | Die | Device | A single, unsingulated or singulated instance of an integrated circuit cut from a wafer, before or after packaging. | A "chip" in casual usage may refer to a die or a packaged device; this glossary uses "die" for the unpackaged unit. |
| SEM-D-011 | Die yield | Device | The fraction of dies on a wafer that meet functional/electrical specification. | Distinct from equipment uptime/yield (a tool-level metric) and from fab capacity utilization (SEM-D-016). |
| SEM-D-012 | Packaging | Device | The process of enclosing a die in a protective housing with external electrical connections. | Packaging equipment and OSAT facilities are the means; packaging itself describes the device-level outcome. |
| SEM-D-013 | Logic device | Device | A device implementing digital computation (CPU, GPU, ASIC, FPGA, SoC). | Distinct from memory devices (SEM-D-014), which store rather than compute. |
| SEM-D-015 | Memory device | Device | A device whose primary function is data storage (DRAM, NAND flash, NOR, emerging memory). | Distinct from logic devices; memory pricing dynamics (commodity, cyclical) differ materially from logic. |
| SEM-D-016 | Fab capacity utilization | Device (market metric) | The share of installed wafer-start capacity actually run, for a device maker or foundry. | Distinct from equipment book-to-bill (SEQ-EQ-016), which measures *equipment maker* order momentum, not fab-owner output. |
| SEM-D-017 | Bit growth | Device (market metric) | Year-over-year growth in memory output measured in bits (accounts for both wafer volume and density improvement). | Not the same as unit or wafer volume growth; bit growth can rise while unit shipments fall if density improves faster. |
| SEM-D-018 | ASP (average selling price) | Device (market metric) | The average price realized per unit sold, for a device category or company. | Distinct from spot price (SEM-D-019), which reflects only the open-market tranche, not contract-priced volume. |
| SEM-D-019 | Spot price vs. contract price | Device (market metric) | Spot price is the price on thinly traded open-market transactions (common in DRAM/NAND); contract price is the negotiated price for the bulk of volume between device makers and large buyers. | Spot price is a leading indicator candidate, not a proxy for realized company revenue — see MC-SEM-001. |
| SEM-D-020 | Design win | Device (market metric) | Confirmation that a device has been selected for use in a customer's product, ahead of that product's production ramp. | A design win is a leading indicator of future revenue, not current revenue; conversion timing and volume are uncertain. |
| SEM-D-021 | Tape-out | Device | The point at which a chip design is finalized and sent to a foundry for mask-making and fabrication. | Precedes wafer start; distinct from product launch, which follows fabrication, packaging, and qualification. |
| SEM-D-022 | Silicon cycle | Device (market metric) | The multi-year pattern of alternating oversupply/undersupply and price swings across the semiconductor industry, driven by lagged capacity investment relative to demand. | A market-level pattern, not a company-specific metric; do not treat cycle-stage narratives as proof of any one company's fundamentals. |

## Known misleading correlations and alternative explanations

Each entry records a correlation that is easy to over-read from public sources,
together with at least one alternative (non-causal or partially-causal)
explanation. These complement, and use the same vocabulary as, the
`alternative_explanations` and `invalidation_conditions` fields defined in
`schemas/signal.schema.json`, so they can seed future `metrics.yaml` /
`relationships.yaml` entries without a terminology change.

| ID | Observed correlation | Naive causal read | Alternative explanation(s) | Suggested invalidation condition |
|---|---|---|---|---|
| MC-SEM-001 | Spot DRAM/NAND price rises sharply. | "Demand supercycle has started; company revenue will follow proportionally." | Spot market volume is a small, thin slice of total shipments; contract price (the bulk of revenue) moves more slowly and by less. Spot moves can also reflect short-term broker positioning. | Contract price and quarterly ASP guidance move by a materially smaller amount than the spot move, or lag it by more than one quarter. |
| MC-SEM-002 | A device maker raises revenue guidance and the stock rises. | "Fundamentals improved; the guidance raise caused the price move." | Index/ETF rebalancing, short covering, sector-wide sentiment (e.g., an AI-demand narrative), or a peer's earnings beat can move the price independent of, or in excess of, the company's own guidance change. | Peer companies without a guidance change move by a comparable magnitude on the same day. |
| MC-SEM-003 | An export-control or geopolitical headline coincides with a sector-wide semiconductor stock decline. | "Every company in the sector suffers an equivalent fundamental impact." | Sector indices and ETFs transmit sentiment uniformly even when the underlying revenue exposure to the controlled product/market is concentrated in a few names. | Company-specific revenue exposure to the affected product/geography (from filings) is small relative to the price reaction. |
| MC-SEM-004 | A memory maker announces capex cuts. | "Supply is about to tighten; prices will rise soon." | Capex-to-bit-supply conversion has a multi-quarter lag (equipment lead time, ramp time); near-term supply is already committed regardless of the capex announcement. | Wafer-start data or near-term shipment guidance does not show a corresponding near-term decline. |
| MC-SEM-005 | Design win press release for a high-profile customer. | "Material revenue contribution is imminent." | Design wins can be announced years before production ramp, can be dropped, delayed, or run at lower attach rates than implied. | No corresponding change in near-term revenue guidance or in customer's own production ramp disclosures. |

## See also

- [`domain_packs/semiconductor_equipment/GLOSSARY.md`](../semiconductor_equipment/GLOSSARY.md)
- [`domain_packs/electronic_components/GLOSSARY.md`](../electronic_components/GLOSSARY.md)
- [`docs/architecture/DOMAIN_RELATIONSHIPS.md`](../../docs/architecture/DOMAIN_RELATIONSHIPS.md)
