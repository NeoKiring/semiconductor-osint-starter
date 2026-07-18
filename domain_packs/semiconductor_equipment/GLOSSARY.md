# Semiconductor Equipment and Fab Infrastructure Domain Glossary

Domain Pack: `semiconductor_equipment` — Semiconductor Manufacturing Equipment
and Fab Infrastructure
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

This pack (`semiconductor_equipment`) defines both **Equipment** and **Fab
Infrastructure** terms, since both are supplied by overlapping sets of
companies and are frequently conflated in public reporting. The distinction
matters because equipment revenue and infrastructure/construction revenue have
different cyclicality, margin structure, and lead times.

## Terms

| ID | Term | Category | Definition | Distinguish from |
|---|---|---|---|---|
| SEQ-EQ-001 | Wafer Fab Equipment (WFE) | Equipment | The aggregate category of process tools used inside a wafer fab: lithography, etch, deposition, ion implant, CMP, cleaning, metrology/inspection. Industry-standard umbrella term used in market-sizing reports. | Excludes back-end assembly/test equipment and excludes fab infrastructure/construction spend, both of which are sometimes bundled into looser "semicap" figures in secondary sources. |
| SEQ-EQ-002 | Front-end equipment | Equipment | Equipment used in wafer fabrication (die creation), i.e. WFE. | Back-end equipment (SEQ-EQ-010) is used after the wafer is complete, for assembly/packaging/test. |
| SEQ-EQ-003 | Lithography (litho) | Equipment | The process/tool step that transfers a circuit pattern onto a photoresist-coated wafer using light exposure. | Distinct from etch (SEQ-EQ-006), which removes material using the pattern litho created. |
| SEQ-EQ-004 | EUV (Extreme Ultraviolet) lithography | Equipment | A lithography technology using ~13.5nm wavelength light, required for the most advanced logic/DRAM nodes. | Distinct from DUV (SEQ-EQ-005); EUV tools are a small, highly concentrated supplier subset with export-control sensitivity. |
| SEQ-EQ-005 | DUV (Deep Ultraviolet) lithography | Equipment | A longer-wavelength lithography technology (193nm, including immersion) used for less advanced nodes and many mature/analog/power processes. | Distinct from EUV; DUV tool demand tracks mature-node and specialty capacity, not only leading-edge logic. |
| SEQ-EQ-006 | Etch | Equipment | The process/tool step that selectively removes material from a wafer, following a lithographic pattern (dry/plasma etch or wet etch). | Distinct from deposition (SEQ-EQ-007), which adds material rather than removing it. |
| SEQ-EQ-007 | Deposition (CVD / PVD / ALD) | Equipment | Process/tool steps that add thin films of material onto a wafer: chemical vapor deposition, physical vapor deposition, atomic layer deposition. | Distinct from etch; deposition and etch are complementary, repeated many times per device. |
| SEQ-EQ-008 | CMP (Chemical Mechanical Planarization) | Equipment | A process/tool step that polishes a wafer surface flat between processing layers. | Distinct from cleaning equipment, which removes particles/residue rather than planarizing topography. |
| SEQ-EQ-009 | Ion implantation | Equipment | A process/tool step that introduces dopant atoms into a wafer to alter its electrical properties. | Distinct from diffusion/furnace equipment, an alternative/complementary doping and annealing approach. |
| SEQ-EQ-010 | Back-end (assembly and test) equipment | Equipment | Equipment used after wafer fabrication: dicing, bonding, packaging, and electrical test systems, typically operated by device makers or OSATs (SEM-D-007). | Distinct from front-end/WFE; back-end equipment spend follows a different, generally shorter, order-to-revenue cycle than front-end. |
| SEQ-EQ-011 | Metrology and inspection equipment | Equipment | Tools that measure process results (critical dimension, film thickness, overlay) or detect defects, without altering the wafer. | Distinct from process equipment (litho/etch/deposition/etc.), which changes the wafer rather than measuring it. |
| SEQ-INF-001 | Fab (wafer fabrication facility) | Fab Infrastructure | The building and cleanroom shell in which wafer processing equipment is installed and operated. | The fab is the facility; the tools inside it are equipment (SEQ-EQ-*), not the fab itself. |
| SEQ-INF-002 | Cleanroom class | Fab Infrastructure | A standardized rating of maximum permitted airborne particle density in a fab cleanroom (e.g., ISO Class 1–3 for leading-edge logic). | A facility attribute, not an equipment or device attribute. |
| SEQ-INF-003 | Ultra-Pure Water (UPW) system | Fab Infrastructure | Facility infrastructure that produces and delivers water meeting the extreme purity required for wafer cleaning and processing. | A utility system supporting equipment operation, not a process tool itself. |
| SEQ-INF-004 | Bulk / specialty gas delivery | Fab Infrastructure | Facility infrastructure that stores and distributes process gases (bulk gases such as nitrogen/oxygen; specialty gases used in specific process steps) to equipment. | Distinct from the process tools that consume these gases. |
| SEQ-INF-005 | Sub-fab utilities (chillers, power, exhaust abatement) | Fab Infrastructure | Facility-level mechanical and electrical systems located beneath or adjacent to the cleanroom that support equipment operation (cooling, power distribution, exhaust treatment). | Facility capex distinct from tool capex; often supplied by different vendors than process-equipment makers. |
| SEQ-INF-006 | Greenfield fab / brownfield expansion | Fab Infrastructure | Greenfield: a new fab built on an undeveloped site. Brownfield: expansion or retrofit of an existing fab site. | A construction/infrastructure project classification, not an equipment order; equipment orders for a greenfield fab typically lag the infrastructure announcement by many months. |
| SEQ-EQ-016 | Book-to-bill ratio | Equipment (market metric) | The ratio of new equipment orders (bookings) received to equipment shipped and invoiced (billings) over the same period, for an equipment maker or the industry. | A forward-order-momentum indicator, not a revenue-recognition metric; see MC-SEQ-002 for its limits. |
| SEQ-EQ-017 | Bookings vs. shipments vs. backlog | Equipment (market metric) | Bookings: new orders received. Shipments/billings: equipment delivered and invoiced (drives recognized revenue). Backlog: cumulative unfulfilled orders. | These three move at different times; a bookings headline is not equivalent to a revenue headline. |
| SEQ-EQ-018 | Equipment lead time | Equipment (market metric) | The time between an equipment order and its delivery/installation, which varies by tool type and can run from months (mature back-end tools) to well over a year (leading-edge litho). | Distinct from fab construction lead time (facility infrastructure), which typically precedes equipment lead time. |
| SEQ-EQ-019 | Capex cycle (device-maker capex to equipment revenue) | Equipment (market metric) | The pattern in which device-maker capital expenditure announcements precede equipment maker bookings, which precede equipment maker revenue, which precedes device-maker capacity coming online. | A multi-stage lagged chain, not a single simultaneous event; see MC-SEQ-001. |

## Known misleading correlations and alternative explanations

Each entry records a correlation that is easy to over-read from public sources,
together with at least one alternative (non-causal or partially-causal)
explanation. These complement, and use the same vocabulary as, the
`alternative_explanations` and `invalidation_conditions` fields defined in
`schemas/signal.schema.json`, so they can seed future `metrics.yaml` /
`relationships.yaml` entries without a terminology change.

| ID | Observed correlation | Naive causal read | Alternative explanation(s) | Suggested invalidation condition |
|---|---|---|---|---|
| MC-SEQ-001 | A device maker announces a large new-fab capex plan. | "Equipment maker orders/revenue will rise immediately." | Facility construction (SEQ-INF-001/006) typically must reach a defined completion stage before process tools are installed; the capex figure usually blends construction, infrastructure, and equipment spend across multiple years. | Equipment maker order backlog or bookings do not show a corresponding rise within the announced project's typical construction timeline. |
| MC-SEQ-002 | Book-to-bill ratio (SEQ-EQ-016) rises above 1.0. | "Near-term revenue growth for equipment makers is now assured." | Bookings can include cancellable orders, deposits for tools far out in the delivery queue, or customer pull-ins ahead of anticipated shortages; not all bookings convert to billed revenue on the original schedule. | A rising book-to-bill ratio is not followed by a corresponding rise in billings/shipments within the historical typical lead time (SEQ-EQ-018) for the tool types involved. |
| MC-SEQ-003 | Industry-wide WFE (SEQ-EQ-001) spending forecast is revised upward. | "Every equipment maker benefits proportionally." | WFE spending mix differs by process step (litho, etch, deposition, back-end); an upward revision concentrated in one node/technology (e.g., EUV-only demand) does not lift makers whose exposure is to a different step or node. | A company's segment-level order/revenue mix (from its own disclosures) shows no exposure to the technology driving the forecast revision. |
| MC-SEQ-004 | A cleanroom/fab construction announcement (fab infrastructure) is reported as a "chip fab investment." | "This is equivalent to new wafer-processing capacity coming online." | Facility construction spend and process-equipment spend are frequently reported together in headline capex figures even though only the equipment portion creates processing capacity; construction can also stall or be repurposed before tools are installed. | No equipment order or installation milestone is disclosed within the region/segment's typical construction-to-tool-in timeline. |
| MC-SEQ-005 | An export-control action restricts sales of a specific equipment category (e.g., EUV or advanced etch) to a region. | "All equipment makers face an equivalent revenue impact." | Export-control exposure is concentrated in the specific companies and tool categories named in the restriction; makers of unrestricted tool types or serving unrestricted regions are not equally affected. | Company-level disclosed revenue exposure to the restricted category/region is small relative to the sector-wide price reaction. |

## See also

- [`domain_packs/semiconductor/GLOSSARY.md`](../semiconductor/GLOSSARY.md)
- [`domain_packs/electronic_components/GLOSSARY.md`](../electronic_components/GLOSSARY.md)
- [`docs/architecture/DOMAIN_RELATIONSHIPS.md`](../../docs/architecture/DOMAIN_RELATIONSHIPS.md)
