# Electronic Components Domain Glossary

Domain Pack: `electronic_components` — Electronic Components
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

This pack (`electronic_components`) defines **Component** terms: the
board-level parts ecosystem that sits downstream of semiconductor devices and
is assembled by manufacturers largely distinct from device makers and
equipment makers. Some components (packaged ICs, discretes) are themselves
semiconductor devices viewed from the assembly side; this glossary flags that
overlap explicitly rather than treating "component" and "device" as
interchangeable.

## Terms

| ID | Term | Category | Definition | Distinguish from |
|---|---|---|---|---|
| ELC-CMP-001 | Electronic component | Component | Any discrete part — passive or active — placed on a printed circuit board or module during assembly. Includes passives, connectors, substrates, and packaged semiconductor devices. | Broader than "semiconductor device" (SEM-D-001): a resistor is a component but contains no semiconductor material. |
| ELC-CMP-002 | Passive component | Component | A component that does not amplify or switch signals and requires no power to perform its basic function: resistor, capacitor, inductor. | Distinct from active components (semiconductor devices, SEM-D-001), which require power and can amplify/switch. |
| ELC-CMP-003 | MLCC (Multi-Layer Ceramic Capacitor) | Component | A widely used passive capacitor type built from stacked ceramic dielectric layers; a common bellwether for consumer-electronics component demand. | A specific passive component type, not a semiconductor device, though MLCC demand often correlates with device unit shipments in the same end product. |
| ELC-CMP-004 | Connector | Component | A component providing a mechanical/electrical interface between boards, cables, or modules. | Distinct from a semiconductor device; connectors carry signals/power but perform no active electrical function themselves. |
| ELC-CMP-005 | PCB (Printed Circuit Board) | Component (substrate) | A board that mechanically supports and electrically connects components using conductive tracks etched into a laminate. | The board itself is not a semiconductor device or an IC substrate (ELC-CMP-006); it hosts the assembled components. |
| ELC-CMP-006 | IC substrate (e.g., ABF substrate) | Component (substrate) | A specialized, high-density interconnect substrate used inside advanced IC packages to route signals between the die and the PCB. | Distinct from a general PCB; IC substrates are part of the device package (SEM-D-012) supply chain, produced by specialist substrate makers. |
| ELC-CMP-007 | Discrete component (as sold to assemblers) | Component | A packaged discrete semiconductor device (diode, transistor, discrete power switch) as purchased and placed by a board assembler. | Same underlying part as SEM-D-005 ("discrete semiconductor"); this pack's entry describes it from the component/assembly viewpoint rather than the device-fabrication viewpoint — the overlap is intentional. |
| ELC-CMP-008 | Module | Component | A pre-assembled sub-unit combining multiple components (e.g., ICs, passives, connectors) on a small board, sold as a single higher-level part (camera module, power module, RF module). | Distinct from a single component; a module is itself an assembly of components, one level up the integration hierarchy. |
| ELC-CMP-009 | EMS (Electronics Manufacturing Services) / contract manufacturer | Component (industry role) | A company that assembles components and modules onto boards for other companies' branded products, under contract. | Distinct from an OSAT (SEM-D-007), which packages/tests bare die rather than assembling finished boards. |
| ELC-CMP-010 | Component distributor | Component (industry role) | An intermediary that purchases components from manufacturers and resells them to board assemblers, reporting sell-in (to distributor) and sell-through (to end assembler) separately. | Distributor sell-in is not the same as end-customer demand; see MC-ELC-001. |
| ELC-CMP-011 | BOM (Bill of Materials) | Component (market metric) | The itemized list of components (and quantities/costs) required to build one unit of a product. | A design/costing artifact, not a demand or shipment metric by itself. |
| ELC-CMP-012 | Allocation | Component (market metric) | A supply-constrained condition in which a component maker rations available output among customers, typically accompanied by extended lead times and price increases. | Reflects a supply constraint, not necessarily a demand increase; see MC-ELC-002. |
| ELC-CMP-013 | Component lead time | Component (market metric) | The quoted time between placing a purchase order for a component and receiving delivery. | An operational/supply metric; extended lead times can result from either genuine demand growth or from double-ordering (ELC-CMP-014). |
| ELC-CMP-014 | Double ordering | Component (market metric) | The practice of placing duplicate or inflated purchase orders across multiple suppliers/channels during a shortage, to secure priority, which inflates apparent order backlogs beyond real end demand. | Distinct from genuine demand growth; a key driver behind subsequent inventory corrections. |

## Known misleading correlations and alternative explanations

Each entry records a correlation that is easy to over-read from public sources,
together with at least one alternative (non-causal or partially-causal)
explanation. These complement, and use the same vocabulary as, the
`alternative_explanations` and `invalidation_conditions` fields defined in
`schemas/signal.schema.json`, so they can seed future `metrics.yaml` /
`relationships.yaml` entries without a terminology change.

| ID | Observed correlation | Naive causal read | Alternative explanation(s) | Suggested invalidation condition |
|---|---|---|---|---|
| MC-ELC-001 | Component distributor (ELC-CMP-010) sell-in revenue grows quarter over quarter. | "End-market demand for the component is growing at the same rate." | Distributor sell-in can grow from channel inventory building (channel stuffing) independent of sell-through to end assemblers; distributors may also be rebuilding safety stock after a prior shortage. | Distributor channel-inventory or sell-through disclosures (where available) do not show growth of a similar magnitude to sell-in. |
| MC-ELC-002 | Component prices rise and lead times (ELC-CMP-013) extend (allocation, ELC-CMP-012). | "End-product demand is surging." | Allocation and price increases can result purely from a supply-side constraint (fab outage, raw-material shortage, capacity misallocation) or from double ordering (ELC-CMP-014), with flat or falling true end demand. | End-product unit shipment data or sell-through data does not show a corresponding increase. |
| MC-ELC-003 | A component maker reports rising BOM (ELC-CMP-011) content per unit for a product category (e.g., more MLCCs or connectors per device). | "This uniformly compresses downstream assemblers' margins." | Contract structures between component makers, distributors, and assemblers vary (fixed-price contracts, cost-pass-through clauses, long-term agreements); a BOM cost increase does not translate uniformly into margin impact across all downstream companies. | Downstream assemblers' reported gross margin does not move in the direction/magnitude implied by the BOM cost change. |
| MC-ELC-004 | A shortage narrative for one component category (e.g., MLCCs) coincides with broad electronics-sector share-price weakness. | "The shortage is causing a sector-wide fundamental impact." | Sector indices transmit sentiment broadly; actual exposure to the shortage varies widely by company depending on product mix, inventory buffers, and alternate sourcing. | Company-level disclosed exposure to the shortage category is small relative to the sector-wide price reaction. |

## See also

- [`domain_packs/semiconductor/GLOSSARY.md`](../semiconductor/GLOSSARY.md)
- [`domain_packs/semiconductor_equipment/GLOSSARY.md`](../semiconductor_equipment/GLOSSARY.md)
- [`docs/architecture/DOMAIN_RELATIONSHIPS.md`](../../docs/architecture/DOMAIN_RELATIONSHIPS.md)
