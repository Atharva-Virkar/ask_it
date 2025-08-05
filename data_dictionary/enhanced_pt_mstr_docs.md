# pt_mstr (Item Master)

## Business Purpose
This is the **DNA of your entire business** - the master blueprint that defines every single product, component, raw material, and service your organization buys, makes, or sells. Every item that flows through your supply chain, gets manufactured in your facilities, sits in your inventory, or appears on a customer invoice starts here as a master record that establishes its identity, characteristics, and business rules.

Think of this as your **product encyclopedia and business rule engine** rolled into one. While other tables track what you have (`in_mstr`), what you're buying (`pod_det`), or where things are stored (`ld_det`), the Item Master tells you **what each thing IS** - its description, how it's sourced, how it's made, how it's controlled, what it costs, where it goes, and every business rule that governs its lifecycle.

This is the **strategic foundation** that enables your entire operation. It's what allows MRP to plan production, purchasing to source materials, quality to enforce standards, inventory to control stock, finance to calculate costs, and sales to promise deliveries. Without accurate item master data, your entire business system becomes unreliable.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Table Overview](#table-overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Basic Information](#basic-information)
  - [Classification & Grouping](#classification--grouping)
  - [Planning & Manufacturing](#planning--manufacturing)
  - [MRP Planning](#mrp-planning)
  - [Safety Stock & Reorder](#safety-stock--reorder)
  - [Order Quantities](#order-quantities)
  - [Supplier Information](#supplier-information)
  - [Manufacturing Data](#manufacturing-data)
  - [Lot/Serial Control](#lotserial-control)
  - [Physical Characteristics](#physical-characteristics)
  - [Quality & Inspection](#quality--inspection)
  - [Location & Storage](#location--storage)
  - [Pricing & Costing](#pricing--costing)
  - [Engineering & Revision Control](#engineering--revision-control)
  - [Date Tracking](#date-tracking)
  - [Cycle Counting & ABC](#cycle-counting--abc)
  - [Service & Warranty](#service--warranty)
  - [Warehouse Management](#warehouse-management)
  - [Barcodes & Identification](#barcodes--identification)
  - [Regulatory & Compliance](#regulatory--compliance)
  - [Configuration & ATP](#configuration--atp)
  - [Planning Coverage](#planning-coverage)
  - [Cost Elements](#cost-elements)
  - [User & Custom Fields](#user--custom-fields)
  - [System Fields](#system-fields)
- [Index Definitions](#index-definitions)
- [Common Use Cases](#common-use-cases)
- [Business Rules](#business-rules)

## Key Relationships & Joins

### **To see current inventory levels across all sites:**
```sql
JOIN in_mstr ON pt_mstr.pt_part = in_mstr.in_part
JOIN si_mstr ON in_mstr.in_site = si_mstr.si_site
```
*Gets complete inventory position with site details for each item*

### **To analyze item performance and movement:**
```sql
SELECT pt_part, pt_desc1, pt_prod_line, pt_abc,
       SUM(in_qty_oh) as total_on_hand,
       SUM(in_qty_all) as total_allocated,
       SUM(in_avg_iss) as total_avg_issues,
       (SUM(in_qty_oh) * ic_mtl_cost) as inventory_value,
       CASE 
           WHEN SUM(in_avg_iss) > 0 THEN SUM(in_qty_oh) / SUM(in_avg_iss)
           ELSE 999
       END as days_on_hand
FROM pt_mstr 
JOIN in_mstr ON pt_mstr.pt_part = in_mstr.in_part
LEFT JOIN ic_mstr ON in_mstr.in_part = ic_mstr.ic_part 
   AND in_mstr.in_site = ic_mstr.ic_site 
   AND in_mstr.in_cur_set = ic_mstr.ic_set
GROUP BY pt_part, pt_desc1, pt_prod_line, pt_abc, ic_mtl_cost
ORDER BY inventory_value DESC
```
*Comprehensive item analysis with inventory value and turnover metrics*

### **To analyze purchasing patterns and supplier relationships:**
```sql
SELECT pt_part, pt_desc1, pt_vend, ad_name,
       pt_pur_lead, pt_buyer,
       COUNT(pod_nbr) as po_count_ytd,
       SUM(pod_qty_ord) as total_ordered,
       AVG(pod_pur_cost) as avg_unit_cost,
       SUM(pod_qty_ord * pod_pur_cost) as total_spend
FROM pt_mstr 
LEFT JOIN pod_det ON pt_mstr.pt_part = pod_det.pod_part
LEFT JOIN po_mstr ON pod_det.pod_nbr = po_mstr.po_nbr
LEFT JOIN ad_mstr ON pt_mstr.pt_vend = ad_mstr.ad_addr
WHERE po_mstr.po_ord_date >= '2024-01-01' OR po_mstr.po_ord_date IS NULL
GROUP BY pt_part, pt_desc1, pt_vend, ad_name, pt_pur_lead, pt_buyer
ORDER BY total_spend DESC NULLS LAST
```
*Supplier relationship analysis with purchasing patterns and lead times*

### **To identify MRP planning issues:**
```sql
SELECT pt_part, pt_desc1, pt_pm_code, pt_mrp, pt_plan_ord,
       pt_ord_pol, pt_ord_qty, pt_ord_per,
       pt_mfg_lead, pt_pur_lead, pt_sfty_stk,
       CASE 
           WHEN pt_mrp = 'yes' AND pt_pm_code = 'P' AND pt_vend IS NULL THEN 'NO_SUPPLIER'
           WHEN pt_mrp = 'yes' AND pt_pm_code = 'M' AND pt_bom_code IS NULL THEN 'NO_BOM'
           WHEN pt_mrp = 'yes' AND pt_ord_pol = 'FOQ' AND pt_ord_qty <= 0 THEN 'INVALID_ORDER_QTY'
           WHEN pt_mrp = 'yes' AND pt_pm_code = 'M' AND pt_mfg_lead <= 0 THEN 'NO_MFG_LEADTIME'
           WHEN pt_mrp = 'yes' AND pt_pm_code = 'P' AND pt_pur_lead <= 0 THEN 'NO_PUR_LEADTIME'
           ELSE 'OK'
       END as planning_status
FROM pt_mstr 
WHERE pt_mrp = 'yes'
ORDER BY planning_status, pt_part
```
*MRP configuration validation to identify planning problems*

### **To analyze product line profitability:**
```sql
SELECT pt_prod_line, pl_desc,
       COUNT(*) as item_count,
       SUM(in_qty_oh) as total_inventory_qty,
       SUM(in_qty_oh * ic_mtl_cost) as total_inventory_value,
       AVG(pt_price) as avg_selling_price,
       AVG(ic_mtl_cost) as avg_material_cost,
       (AVG(pt_price) - AVG(ic_mtl_cost)) as avg_gross_margin
FROM pt_mstr 
JOIN pl_mstr ON pt_mstr.pt_prod_line = pl_mstr.pl_prod_line
LEFT JOIN in_mstr ON pt_mstr.pt_part = in_mstr.in_part
LEFT JOIN ic_mstr ON in_mstr.in_part = ic_mstr.ic_part 
   AND in_mstr.in_site = ic_mstr.ic_site 
   AND in_mstr.in_cur_set = ic_mstr.ic_set
GROUP BY pt_prod_line, pl_desc
ORDER BY total_inventory_value DESC
```
*Product line performance analysis with inventory and margin metrics*

### **To identify quality control issues:**
```sql
WHERE pt_insp_rqd = 'yes' 
   AND EXISTS (
       SELECT 1 FROM pod_det 
       WHERE pod_det.pod_part = pt_mstr.pt_part 
         AND pod_det.pod_insp_rqd != pt_mstr.pt_insp_rqd
   )
   OR pt_hazard IS NOT NULL 
   OR pt_dea = 'yes'
```
*Finds items with quality control requirements or hazardous material flags*

### **To analyze ABC classification and cycle counting:**
```sql
SELECT pt_abc, 
       COUNT(*) as item_count,
       AVG(pt_cyc_int) as avg_cycle_interval,
       SUM(in_qty_oh * ic_mtl_cost) as total_value,
       (SUM(in_qty_oh * ic_mtl_cost) / total_inv.total_inv_value * 100) as pct_of_total_value
FROM pt_mstr 
JOIN in_mstr ON pt_mstr.pt_part = in_mstr.in_part
JOIN ic_mstr ON in_mstr.in_part = ic_mstr.ic_part 
   AND in_mstr.in_site = ic_mstr.ic_site 
   AND in_mstr.in_cur_set = ic_mstr.ic_set
CROSS JOIN (
    SELECT SUM(in_qty_oh * ic_mtl_cost) as total_inv_value
    FROM in_mstr 
    JOIN ic_mstr ON in_mstr.in_part = ic_mstr.ic_part 
       AND in_mstr.in_site = ic_mstr.ic_site 
       AND in_mstr.in_cur_set = ic_mstr.ic_set
) total_inv
GROUP BY pt_abc, total_inv.total_inv_value
ORDER BY pt_abc
```
*ABC analysis validation with inventory value distribution*

### **To track engineering changes and revisions:**
```sql
SELECT pt_part, pt_desc1, pt_rev, pt_ecn_rev, pt_last_eco,
       pt_dsgn_grp, pt_draw, pt_mod_date,
       CASE 
           WHEN pt_rev != pt_ecn_rev THEN 'REVISION_MISMATCH'
           WHEN pt_last_eco < (TODAY - 365) THEN 'OLD_DESIGN'
           WHEN pt_last_eco IS NULL THEN 'NO_ECO_HISTORY'
           ELSE 'CURRENT'
       END as design_status
FROM pt_mstr 
WHERE pt_rev IS NOT NULL OR pt_ecn_rev IS NOT NULL
ORDER BY pt_last_eco DESC NULLS LAST
```
*Engineering change control and design currency analysis*

### **To identify lot/serial controlled items:**
```sql
SELECT pt_part, pt_desc1, pt_lot_ser, pt_auto_lot, pt_sngl_lot,
       COUNT(ld_lot) as active_lots,
       MIN(ld_date) as oldest_lot_date,
       MAX(ld_date) as newest_lot_date
FROM pt_mstr 
LEFT JOIN ld_det ON pt_mstr.pt_part = ld_det.ld_part 
   AND ld_det.ld_qty_oh > 0
WHERE pt_lot_ser IN ('L', 'S')
GROUP BY pt_part, pt_desc1, pt_lot_ser, pt_auto_lot, pt_sngl_lot
ORDER BY active_lots DESC NULLS LAST
```
*Lot and serial number management analysis*

### **To analyze warehouse and picking configuration:**
```sql
SELECT pt_part, pt_desc1, pt_wh, pt_whse_part_type, 
       pt_issue_method, pt_rep_type, pt_pick_logic,
       lm_zone, COUNT(ld_loc) as storage_locations
FROM pt_mstr 
LEFT JOIN ld_det ON pt_mstr.pt_part = ld_det.ld_part
LEFT JOIN lm_mstr ON ld_det.ld_site = lm_mstr.lm_site 
   AND ld_det.ld_loc = lm_mstr.lm_loc
WHERE pt_wh = 'yes'
GROUP BY pt_part, pt_desc1, pt_wh, pt_whse_part_type, 
         pt_issue_method, pt_rep_type, pt_pick_logic, lm_zone
ORDER BY storage_locations DESC
```
*Warehouse management configuration and location distribution*

### **To identify regulatory compliance requirements:**
```sql
WHERE pt_hazard IS NOT NULL 
   OR pt_dea = 'yes' 
   OR pt_origin IS NOT NULL 
   OR pt_tariff IS NOT NULL
   OR pt_fiscal_class IS NOT NULL
```
*Items requiring special regulatory handling and compliance tracking*

### **To analyze service and warranty items:**
```sql
SELECT pt_part, pt_desc1, pt_svc_type, pt_svc_group,
       pt_fru, pt_repairable, pt_mtbf, pt_mttr,
       pt_warr_cd, pt_ven_warr,
       COUNT(DISTINCT service_calls.call_id) as service_history
FROM pt_mstr 
LEFT JOIN service_calls ON pt_mstr.pt_part = service_calls.part_number
WHERE pt_svc_type IS NOT NULL 
   OR pt_fru = 'yes' 
   OR pt_repairable = 'yes'
GROUP BY pt_part, pt_desc1, pt_svc_type, pt_svc_group,
         pt_fru, pt_repairable, pt_mtbf, pt_mttr, pt_warr_cd, pt_ven_warr
ORDER BY service_history DESC
```
*Service parts analysis with warranty and reliability metrics*

## Table Overview
- **Table Name**: pt_mstr
- **Description**: Item Master - Master data for all items/products in the system
- **Area**: MFG
- **Primary Purpose**: Central repository for item/product information including descriptions, planning parameters, costs, and characteristics
- **Table Type**: Frozen (structure cannot be modified)

## Key Relationships
- Referenced by **in_mstr** (Inventory Master) via `pt_part` field for inventory tracking
- Referenced by **pod_det** (Purchase Order Detail) via `pt_part` field for purchasing
- Links to **pl_mstr** (Product Line Master) via `pt_prod_line` field for product line validation
- Validation relationships through generalized codes for various classification fields
- BOM and routing relationships through `pt_bom_code` and `pt_routing` fields

## Field Definitions

### Key Identifiers

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **pt_part** | Item Number | x(18) | **UNIVERSAL ITEM ID** - The unique identifier that connects this item to every transaction in the system. Mandatory field. |
| **pt_domain** | Domain | x(8) | **SECURITY BOUNDARY** - Business domain for access control and data segregation. Mandatory field. |
| **oid_pt_mstr** | - | >>>>>>>>>>>>>>>>>>>>>>>>>>>9.9<<<<<<<< | **UNIQUE RECORD ID** - System-generated unique identifier for database integrity. Mandatory field. |

### Basic Information

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **pt_desc1** | Description | x(24) | **PRIMARY DESCRIPTION** - What everyone calls this item. The human-readable name. Password protected field. |
| **pt_desc2** | Description | x(24) | **EXTENDED DESCRIPTION** - Additional detail for complex or technical items. Password protected field. |
| **pt_um** | UM | x(2) | **FUNDAMENTAL UNIT** - How this item is counted, measured, and tracked throughout the system (EA, LB, FT, etc.). Mandatory field. |
| **pt_draw** | Drawing | x(18) | **ENGINEERING REFERENCE** - Drawing or blueprint number for technical items. Password protected field. |
| **pt_status** | Status | x(8) | **LIFECYCLE STATUS** - Current status: Active, Inactive, Obsolete, etc. Controls item usage. Password protected field. |

### Classification & Grouping

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pt_prod_line** | Prod Line | Line | x(4) | **BUSINESS CATEGORY** - Which product line owns this item. Links to P&L responsibility and marketing strategy. |
| **pt_group** | Group | - | x(8) | **PRODUCT FAMILY** - Reporting group for analysis and planning. Higher level than individual items. |
| **pt_part_type** | Item Type | Type | x(8) | **FUNCTIONAL CLASSIFICATION** - What kind of item: Raw Material, Finished Good, Component, etc. |
| **pt_abc** | ABC Class | ABC | x(1) | **VALUE RANKING** - A=High value, B=Medium, C=Low. Drives cycle count frequency and management attention. |
| **pt_classification** | Classification | - | x(12) | **BUSINESS CLASSIFICATION** - Company-specific categorization for reporting and analysis. |
| **pt_comm_code** | Commodity Code | Comm Code | x(8) | **PURCHASING CATEGORY** - Groups similar items for supplier negotiation and centralized buying. |

### Planning & Manufacturing

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pt_pm_code** | Pur/Mfg | P/M | x(1) | - | **SOURCING STRATEGY** - How we get this item: P=Purchase, M=Manufacture, L=Line Stock, etc. Controls all planning logic. |
| **pt_mfg_lead** | Mfg LT | Mfg!LT | >>9 | 0 | **PRODUCTION TIME** - Days needed to manufacture this item. Critical for production planning and customer promises. |
| **pt_pur_lead** | Pur LT | Pur!LT | >>9 | - | **SUPPLIER LEADTIME** - Days from PO to receipt. Foundation for procurement planning and inventory management. |
| **pt_insp_lead** | Ins LT | Ins!LT | >>9 | - | **QUALITY TIME** - Additional days for incoming inspection. Adds to total procurement leadtime. |
| **pt_cum_lead** | Cum LT | Cum!LT | >>9 | - | **CRITICAL PATH TIME** - Longest leadtime path including all components. Master production scheduling input. |
| **pt_insp_rqd** | Inspect | Ins!Req | yes/no | - | **QUALITY GATE** - Whether purchased items require incoming inspection before use. |

### MRP Planning

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pt_mrp** | MRP Required | MRP Req | yes/no | **PLANNING PARTICIPATION** - Whether this item participates in automated Material Requirements Planning. |
| **pt_plan_ord** | Plan Orders | Pln | yes/no | **ORDER CREATION** - Whether MRP creates planned orders for this item or just calculates requirements. |
| **pt_ms** | Master Sched | MS | yes/no | **MASTER SCHEDULE** - Whether this item appears on the master production schedule for executive review. |
| **pt_ord_pol** | Order Policy | Ord!Pol | x(3) | **ORDERING LOGIC** - How MRP calculates order quantities: POQ=Period Order Quantity, FOQ=Fixed, etc. |
| **pt_ord_qty** | Order Qty | - | >>,>>>,>>9 | **FIXED ORDER SIZE** - Specific quantity to order when using Fixed Order Quantity policy. |
| **pt_ord_per** | Order Period | Ord!Per | >>9 | **ORDER PERIOD** - Days of demand to include in each planned order for Period Order Quantity policy. |
| **pt_timefence** | Time Fence | - | ->>>9 | **PLANNING FENCE** - Days within which MRP won't create new planned orders. Protects firm schedule. |

### Safety Stock & Reorder

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pt_sfty_stk** | Safety Stk | Safety!Stock | >>,>>>,>>9 | 0 | **BUFFER INVENTORY** - Minimum quantity to protect against demand/supply variability. Your insurance policy. |
| **pt_sfty_time** | Safety Time | Safety!Time | >>9 | 0 | **TIME BUFFER** - Days of safety leadtime. Alternative to safety stock for time-based protection. |
| **pt_rop** | Reorder Point | ROP | >>>,>>9 | 0 | **REPLENISHMENT TRIGGER** - Inventory level that triggers reorder action. Traditional reorder point logic. |

### Order Quantities

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pt_ord_min** | Min Ord | - | >>,>>>,>>9 | 0 | **MINIMUM ORDER** - Smallest economical order quantity. Prevents tiny orders that aren't cost-effective. |
| **pt_ord_max** | Max Ord | - | >>,>>>,>>9 | 0 | **MAXIMUM ORDER** - Largest practical order quantity. Prevents excessive inventory buildup. |
| **pt_ord_mult** | Ord Mult | Mult | >>,>>>,>>9 | 0 | **ORDER MULTIPLE** - Orders must be in multiples of this quantity. Matches supplier packaging or process constraints. |
| **pt_yield_pct** | Yield% | - | >>9.99% | 10 | **PRODUCTION YIELD** - Percentage of production that will be acceptable. Accounts for scrap and rework. |

### Supplier Information

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **pt_buyer** | Buyer/Planner | x(8) | **RESPONSIBLE PERSON** - Who manages this item's planning and procurement. Your go-to person for questions. |
| **pt_vend** | Supplier | x(8) | **PRIMARY SUPPLIER** - Default supplier for this item. Where you normally buy it from. |
| **pt_po_site** | PO Site | x(8) | **PURCHASING LOCATION** - Which site normally purchases this item. Controls sourcing responsibility. |
| **pt_po_buyer** | Purchasing Buyer | x(11) | **PROCUREMENT AGENT** - Specific buyer responsible for supplier negotiations and contracts. |

### Manufacturing Data

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pt_setup** | Setup Time | Setup | >>>,>>9.999<<<<<< | 10 | **PREPARATION TIME** - Hours to set up equipment for production. Fixed cost per lot regardless of quantity. |
| **pt_run** | Run Time | Run | >>>,>>9.999<<<<<< | 10 | **PRODUCTION RATE** - Hours to produce one unit. Variable cost that increases with quantity. |
| **pt_routing** | Routing Code | - | x(18) | **PRODUCTION PROCESS** - Which routing (sequence of operations) to use for manufacturing this item. |
| **pt_bom_code** | BOM/Formula | - | x(18) | **RECIPE/STRUCTURE** - Which Bill of Material defines the components needed to make this item. |
| **pt_batch** | Batch Qty | - | >>,>>>,>>9.9<<<<<<<< | 10 | **STANDARD LOT SIZE** - Normal production quantity for costing and planning calculations. |
| **pt_ll_code** | Low Level | Low Lvl | ->>>>>>9 | - | **PLANNING SEQUENCE** - MRP processing level. Raw materials=0, finished goods=highest number. |

### Lot/Serial Control

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pt_lot_ser** | Lot/Serial Control | Lot/Ser | x(1) | **TRACEABILITY LEVEL** - L=Lot controlled, S=Serial controlled, blank=No tracking. Critical for recalls. |
| **pt_auto_lot** | Auto Lot Numbers | Auto!Lot | yes/no | **AUTOMATIC NUMBERING** - Whether system generates lot numbers automatically or user enters them. |
| **pt_sngl_lot** | Allocate Single Lot | Sngl!Lot | yes/no | **LOT SEGREGATION** - Whether allocations must come from single lot. Prevents lot mixing. |
| **pt_lot_grp** | Lot Group | - | x(8) | **LOT FAMILY** - Groups related lots for reporting and management purposes. |

### Physical Characteristics

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pt_net_wt** | Net Weight | - | ->,>>9.99<<<< | 10 | **ACTUAL WEIGHT** - Weight of the item itself without packaging. Used for shipping calculations. |
| **pt_ship_wt** | Ship Weight | - | ->,>>9.99<<<< | 10 | **TOTAL SHIPPING WEIGHT** - Weight including packaging. What carrier charges for. |
| **pt_length** | Length | - | >>,>>9.9999 | 10 | **DIMENSION** - Physical length for storage and shipping planning. |
| **pt_height** | Height | - | >>,>>9.9999 | 10 | **DIMENSION** - Physical height for storage and handling constraints. |
| **pt_width** | Width | - | >>,>>9.9999 | 10 | **DIMENSION** - Physical width for packaging and storage optimization. |
| **pt_size** | Size | - | ->,>>9.99 | 10 | **USER-DEFINED SIZE** - Company-specific size designation for classification. |

### Quality & Inspection

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pt_assay** | Assay % | - | >>9.99% | 10 | **PURITY/CONCENTRATION** - Chemical composition percentage. Critical for pharmaceuticals and chemicals. |
| **pt_shelflife** | Shelf Life | - | ->,>>>,>>> | - | **EXPIRATION PERIOD** - Days from manufacture/receipt until item expires. FEFO planning input. |
| **pt_insp_req** | Inspection Required | Insp Req | yes/no | - | **QUALITY CONTROL FLAG** - Whether this item requires inspection before use. |
| **pt_sample_pct** | Sample % | Sample % | >>9 | - | **INSPECTION SAMPLING** - Percentage of lot to sample for quality testing. |
| **pt_sample_qty** | Sample Quantity | Sample Qty | ->,>>>,>>9.9<<<<<<<< | 10 | **SAMPLE SIZE** - Specific quantity to sample regardless of lot size. |
| **pt_destructive** | Destructive | Destr | yes/no | - | **TESTING METHOD** - Whether inspection destroys the sample. Affects usable quantity. |

### Location & Storage

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **pt_loc** | Location | x(8) | **DEFAULT STORAGE** - Where this item is normally stocked. Receiving and putaway default. |
| **pt_site** | Site | x(8) | **HOME BASE** - Primary site for this item. Default for planning and costing. |
| **pt_loc_type** | Location Type | x(8) | **STORAGE REQUIREMENTS** - Special location needs: Hazmat, Cold Storage, Clean Room, etc. |
| **pt_phantom** | Phantom | yes/no | **PLANNING ITEM** - Item exists only for planning. Components allocated directly without making parent. |
| **pt_iss_pol** | Issue Policy | yes/no | **PICK LIST CONTROL** - Whether item appears on pick lists or is issued automatically. |

### Pricing & Costing

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **pt_price** | Price | >>>>,>>>,>>9.99<<< | 10 | **STANDARD SELLING PRICE** - Default price for sales orders and quotes. Starting point for pricing. |
| **pt_taxable** | Tax | yes/no | - | **TAX STATUS** - Whether this item is subject to sales tax. Financial compliance requirement. |
| **pt_taxc** | Tax Class | x(3) | - | **TAX CLASSIFICATION** - Specific tax category for this item type. |

### Engineering & Revision Control

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pt_rev** | Rev | - | x(4) | **CURRENT REVISION** - Latest effective engineering revision level. What's currently being made/used. |
| **pt_ecn_rev** | ECN Rev | ECN!Rev | x(4) | **RELEASED REVISION** - Latest released engineering revision. May differ from current if change is pending. |
| **pt_last_eco** | Last ECO | - | 99/99/99 | **CHANGE HISTORY** - Date of last Engineering Change Order. Tracks design currency. |
| **pt_dsgn_grp** | Design Group | Dsgn Grp | x(8) | **ENGINEERING OWNER** - Which engineering group is responsible for this item's design. |

### Date Tracking

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pt_added** | Added | - | 99/99/99 | **CREATION DATE** - When this item was first added to the system. Audit trail start. |
| **pt_mod_date** | Modified Date | Mod Date | 99/99/99 | **LAST CHANGE** - When this record was last modified. Change tracking. |
| **pt_obs_date** | Obsolete Date | - | 99/99/99 | **END OF LIFE** - When this item becomes obsolete. Lifecycle management. |
| **pt_cur_date** | Cur Cost Update | Cur Update | 99/99/99 | **COST CURRENCY** - When current costs were last updated. |

### Cycle Counting & ABC

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pt_cyc_int** | Cyc Cnt Int | Cyc!Int | >>9 | - | **COUNT FREQUENCY** - Days between physical counts. A items counted more frequently than C items. |
| **pt_avg_int** | Avg Int | Avg!Int | >>9 | - | **AVERAGING PERIOD** - Days used for calculating usage averages and ABC classification. |
| **pt_abc_amt** | ABC Value | - | ->,>>>,>>9.9<<<<<<<< | 10 | **VALUE COMPONENT** - Dollar value used in ABC calculation. Quantity × Cost. |
| **pt_abc_qty** | ABC Quantity | - | ->,>>>,>>9.9<<<<<<<< | 10 | **USAGE COMPONENT** - Quantity used in ABC calculation. Annual usage volume. |

### Service & Warranty

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pt_svc_type** | Service Type | Ser Type | x(2) | - | **SERVICE CATEGORY** - What kind of service item: Repair, Maintenance, Warranty, etc. |
| **pt_fru** | FRU | - | yes/no | - | **FIELD REPLACEABLE UNIT** - Whether this item can be replaced in the field by service technicians. |
| **pt_repairable** | Repairable | - | yes/no | - | **REPAIR CAPABILITY** - Whether this item can be repaired when it fails or must be replaced. |
| **pt_mtbf** | MTBF | - | ->,>>9.99 | 10 | **MEAN TIME BETWEEN FAILURES** - Average operating time before failure. Reliability metric. |
| **pt_mttr** | MTTR | - | ->,>>9.99 | 10 | **MEAN TIME TO REPAIR** - Average time to repair when failed. Service planning input. |
| **pt_warr_cd** | Warranty Code | Warr Cd | x(8) | - | **WARRANTY TERMS** - Which warranty terms apply to this item. Service and cost implications. |

### Warehouse Management

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pt_wh** | Warehoused Item | WH | yes/no | **EXTERNAL STORAGE** - Whether item can be stored in external warehouses. Logistics flexibility. |
| **pt_whse_part_type** | Warehouse Item Type | Warehouse!Item Type | x(8) | **STORAGE CLASSIFICATION** - How warehouse systems should handle this item type. |
| **pt_issue_method** | Issue Method | Issue!Method | x(8) | **PICKING METHOD** - How this item should be picked: Individual, Bulk, Case, etc. |
| **pt_rep_type** | Replenishment Type | Rep Type | x(8) | **REPLENISHMENT STRATEGY** - How warehouse locations are restocked for this item. |
| **pt_pick_logic** | Pick Logic | Pick | -9 | **PICKING PRIORITY** - Logic for selecting which inventory to pick first (FIFO, LIFO, location, etc.). |

### Barcodes & Identification

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pt_upc** | UPC | - | x(12) | **UNIVERSAL PRODUCT CODE** - Standard retail barcode for point-of-sale systems. |
| **pt_barcode1** | Barcode 1 | Barcode 1 | x(24) | **PRIMARY BARCODE** - Main barcode for scanning and identification throughout facility. |
| **pt_barcode2** | Barcode 2 | Barcode 2 | x(24) | **SECONDARY BARCODE** - Alternative barcode for different packaging or applications. |
| **pt_gtin_barcode1** | GTIN Barcode 1 | - | x(24) | **GLOBAL TRADE IDENTIFIER** - International standard barcode for supply chain tracking. |
| **pt_article** | Article Number | - | x(18) | **EXTERNAL REFERENCE** - Customer or supplier's part number for this item. |

### Regulatory & Compliance

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pt_origin** | Country of Origin | - | x(12) | **MANUFACTURING LOCATION** - Country where item was manufactured. Trade compliance requirement. |
| **pt_tariff** | Tariff | - | x(8) | **CUSTOMS CLASSIFICATION** - Tariff code for import/export duties and regulations. |
| **pt_hazard** | Hazard | - | x(8) | **HAZARDOUS MATERIAL** - Special handling code for dangerous goods. Safety and shipping requirements. |
| **pt_dea** | DEA Controlled | DEA | yes/no | **CONTROLLED SUBSTANCE** - Whether item is regulated by Drug Enforcement Administration. |
| **pt_formula** | Formula | - | yes/no | **FORMULA ITEM** - Whether item uses formula-based (vs discrete) bill of materials. |

### Configuration & ATP

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pt_cfg_type** | Configuration | Config | x(1) | **CONFIGURATION TYPE** - Whether item is configurable: 1=Assembly, 2=Kit. |
| **pt_atp_enforcement** | ATP Enforcement | ATP Enf | x(1) | **PROMISE CONTROL** - Available-to-Promise enforcement: 0=None, 1=Warning, 2=Error. |
| **pt_atp_horizon** | ATP Horizon | Horizon | >>>9 | **PROMISE PERIOD** - Days into future where ATP enforcement applies. |

### User & Custom Fields

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **pt_user1** | Ufld1 | x(8) | - | **CUSTOM FIELD 1** - User-defined field for company-specific item attributes. |
| **pt_user2** | Ufld2 | x(8) | - | **CUSTOM FIELD 2** - Additional user field for special tracking needs. |

### System Fields

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pt_app_owner** | Owner Application | - | x(12) | - | **SYSTEM OWNER** - Which application created and maintains this item. Integration control. |
| **pt_sourcetype** | Source Type | - | x(8) | - | **DATA SOURCE** - Origin of item data (EAM, MRP, Manual, etc.). Processing rules control. |
| **pt_rollup** | Rollup Reqd | - | yes/no | - | **CALCULATION FLAG** - Whether BOM/routing costs need recalculation. System maintenance indicator. |

## Index Definitions

| Index Name | Type | Field Components | Description |
|------------|------|------------------|-------------|
| **pt_part** | Primary, Unique | pt_domain, pt_part | **MAIN ACCESS** - Primary lookup by item number |
| **pt_desc** | Unique | pt_domain, pt_desc1, pt_desc2, pt_part, pt_sourcetype | **DESCRIPTION SEARCH** - Find items by description |
| **pt_group** | Unique | pt_domain, pt_group, pt_part, pt_sourcetype | **GROUP ANALYSIS** - Items by product group |
| **pt_part_type** | Unique | pt_domain, pt_part_type, pt_part, pt_sourcetype | **TYPE CLASSIFICATION** - Items by type |
| **pt_prod_part** | Unique | pt_domain, pt_prod_line, pt_part, pt_sourcetype | **PRODUCT LINE** - Items by product line |
| **pt_barcode1** | Secondary | pt_domain, pt_barcode1, pt_sourcetype | **BARCODE LOOKUP** - Fast barcode scanning access |
| **oid_pt_mstr** | Unique | oid_pt_mstr | **SYSTEM REFERENCE** - Unique system identifier |

## Common Use Cases

### **Strategic Business Management**
- **"Analyze product line profitability"** - Use `pt_prod_line` with cost and pricing data
- **"Review ABC classification accuracy"** - Monitor `pt_abc` vs actual usage and value
- **"Plan product lifecycle management"** - Track `pt_status`, `pt_obs_date`, and engineering changes
- **"Optimize inventory investment"** - Balance safety stock, order quantities, and carrying costs

### **Operational Planning & Control**
- **MRP Master Scheduling** - Items with `pt_ms = yes` appear on executive master schedule
- **Purchase Planning** - Use `pt_pm_code = P` items with supplier and leadtime data
- **Manufacturing Planning** - Items with `pt_pm_code = M` require BOM, routing, and capacity
- **Inventory Management** - Control lot/serial tracking, cycle counting, and location rules

### **Quality & Compliance Management**
- **Inspection Control** - Items with `pt_insp_rqd = yes` require quality gates
- **Regulatory Compliance** - Track hazardous materials, DEA controls, and country of origin
- **Lot Traceability** - Items with `pt_lot_ser` enable forward/backward traceability
- **Engineering Change Control** - Manage revisions, ECOs, and design currency

### **Supply Chain Optimization**
- **Supplier Performance** - Analyze leadtimes, quality, and cost by primary supplier
- **Procurement Strategy** - Optimize order quantities, safety stock, and reorder points
- **Warehouse Operations** - Configure picking logic, storage types, and handling rules
- **Service Operations** - Manage warranties, repair procedures, and service parts

## Business Rules

### **Data Integrity Rules**
- **Unique Item Numbers**: `pt_part` must be unique within domain and cannot be blank
- **Mandatory Fields**: Part number, domain, unit of measure, and BOM code are required
- **Unit of Measure Consistency**: All quantities must align with stocking unit (`pt_um`)
- **Domain Security**: All items must belong to valid business domain with proper access

### **Planning & Manufacturing Rules**
- **P/M Code Logic**: Purchase/Manufacture code (`pt_pm_code`) determines all sourcing and planning logic
- **MRP Participation**: Items with `pt_mrp = yes` must have valid planning parameters
- **BOM Validation**: Manufactured items (`pt_pm_code = M`) must have valid BOM code
- **Leadtime Requirements**: Purchase items need purchase leadtime, manufactured items need manufacturing leadtime

### **Quality & Compliance Rules**
- **Inspection Control**: Items marked for inspection must have sampling parameters
- **Lot Control Logic**: Lot/serial controlled items (`pt_lot_ser`) must follow traceability rules
- **Hazardous Material Handling**: Items with `pt_hazard` require special storage and shipping
- **Regulatory Compliance**: DEA controlled items require special handling and documentation

### **Financial & Costing Rules**
- **Product Line Assignment**: Items must have valid product line for P&L responsibility
- **ABC Classification**: Classification must be based on actual usage and value data
- **Price Management**: Selling prices must reflect current market and cost conditions
- **Tax Compliance**: Taxable items must have proper tax classification

### **Engineering & Change Control Rules**
- **Revision Management**: Current revision (`pt_rev`) must be controlled and documented
- **ECO Processing**: Engineering changes must follow proper approval and release procedures
- **Drawing Control**: Technical items must have proper drawing references and locations
- **Design Responsibility**: Items must have assigned design groups for engineering support

### **Operational Control Rules**
- **Safety Stock Logic**: Safety stock levels must be based on demand variability and service levels
- **Order Quantity Optimization**: Min/max/multiple quantities must reflect economic and practical constraints
- **Warehouse Integration**: Items eligible for external warehousing must have proper configuration
- **Service Integration**: Service items must have complete warranty and repair information

### **System Integration Rules**
- **Password Protection**: Sensitive fields require appropriate security clearance
- **Generalized Code Validation**: Classification fields must exist in code tables
- **Cross-Reference Integrity**: Supplier, routing, and BOM codes must be valid
- **Audit Trail Maintenance**: All changes must be logged with user ID and timestamp
