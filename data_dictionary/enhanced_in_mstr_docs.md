# in_mstr (Inventory Master)

## Business Purpose
This is the **heart of inventory management** for our entire organization. Every physical item that exists at any of our locations must have a record in this table. It serves as the **real-time inventory control center** that tracks exactly how much we have, where it's located, what's allocated to orders, what's on order from suppliers, and critical planning information like reorder points and safety stock levels.

Think of this as the **digital twin of your warehouse** - when someone asks "How much do we have of item X at site Y?", "When should we reorder product Z?", or "What's available to promise to customers?", the answer comes from this table. It's the foundation that makes MRP planning, order fulfillment, and inventory optimization possible.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Table Overview](#table-overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Quantity Management](#quantity-management)
  - [Date Tracking](#date-tracking)
  - [Average Usage & Statistics](#average-usage--statistics)
  - [Planning & Control](#planning--control)  
  - [Cost Information](#cost-information)
  - [Location & Storage](#location--storage)
  - [Quality & Grade Management](#quality--grade-management)
  - [Consignment Inventory](#consignment-inventory)
  - [Warehouse Management](#warehouse-management)
  - [System & Maintenance Fields](#system--maintenance-fields)
- [Index Definitions](#index-definitions)
- [Common Use Cases](#common-use-cases)
- [Business Rules](#business-rules)

## Key Relationships & Joins

### **To get complete item information (most common join):**
```sql
JOIN pt_mstr ON in_mstr.in_part = pt_mstr.pt_part
```
*Gets item description, product line, unit of measure, sourcing type, and all master item attributes*

### **To see purchase orders affecting this inventory:**
```sql
JOIN pod_det ON in_mstr.in_part = pod_det.pod_part AND in_mstr.in_site = pod_det.pod_site
JOIN poh_det ON pod_det.pod_nbr = poh_det.poh_nbr
```
*Shows all PO lines that will increase the `in_qty_ord` when received*

### **To see sales orders consuming this inventory:**
```sql
JOIN sod_det ON in_mstr.in_part = sod_det.sod_part AND in_mstr.in_site = sod_det.sod_site  
JOIN soh_det ON sod_det.sod_nbr = soh_det.soh_nbr
```
*Shows all sales order demand that's included in `in_qty_req` and `in_qty_all`*

### **To see work orders affecting this inventory:**
```sql
JOIN wo_mstr ON (in_mstr.in_part = wo_mstr.wo_part AND in_mstr.in_site = wo_mstr.wo_site)
   OR (in_mstr.in_part = wod_det.wod_part AND in_mstr.in_site = wod_det.wod_site)
```
*Shows work orders that either produce this item or consume it as a component*

### **To get current cost information:**
```sql
JOIN ic_mstr ON in_mstr.in_part = ic_mstr.ic_part 
   AND in_mstr.in_site = ic_mstr.ic_site 
   AND in_mstr.in_cur_set = ic_mstr.ic_set
```
*Gets the current standard costs used for valuation and costing*

### **To see inventory transaction history:**
```sql
JOIN tr_hist ON in_mstr.in_part = tr_hist.tr_part AND in_mstr.in_site = tr_hist.tr_site
```
*Shows all receipts, issues, adjustments, and transfers that built the current `in_qty_oh`*

### **To get location details and bin information:**
```sql
JOIN ld_det ON in_mstr.in_part = ld_det.ld_part 
   AND in_mstr.in_site = ld_det.ld_site 
   AND in_mstr.in_loc = ld_det.ld_loc
```
*Shows specific location/bin details for the default stocking location*

### **To see items needing reorder (critical business query):**
```sql
WHERE in_qty_oh <= in_rop AND in_rop > 0
```
*Identifies items that have hit their reorder point and need replenishment action*

### **To calculate true available quantity:**
```sql
SELECT (in_qty_oh - in_qty_all) as available_to_promise
```
*Shows what's actually available for new orders after existing allocations*

### **To see MRP-controlled items for planning:**
```sql
WHERE in_mrp = yes ORDER BY in_level
```
*Gets items that participate in MRP planning, processed in level sequence*

## Table Overview
- **Table Name**: in_mstr
- **Description**: Inventory Master - Stores inventory master data for items at specific sites
- **Area**: MFG
- **Primary Purpose**: Maintains inventory balances, allocations, and inventory control information by item and site
- **Table Type**: Frozen (structure cannot be modified)

## Key Relationships
- Links to **pt_mstr** (Item Master) via `in_part` field
- Site-specific data linked via `in_site` field through site validation
- Cost information linked via `in_gl_set` and `in_cur_set` fields
- Inventory status validation through `is_mstr` table
- Grade validation through generalized codes

## Field Definitions

### Key Identifiers

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **in_part** | Item Number | x(18) | The unique code used to identify an item or product. Must exist in pt_mstr. |
| **in_site** | Site | x(8) | The code identifying the site for this inventory record. Required field with site validation. |
| **in_domain** | Domain | x(8) | The business domain for this data. Mandatory field. |
| **oid_in_mstr** | - | >>>>>>>>>>>>>>>>>>>>>>>>>>>9.9<<<<<<<< | Unique application generated record identifier. Mandatory field with 10 decimal places. |

### Quantity Management

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **in_qty_oh** | Qty On Hand | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **THE MASTER BALANCE** - The nettable quantity on hand for this item at this site. This is what you have available to sell/use. |
| **in_qty_req** | Qty Required | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **TOTAL DEMAND** - The total demand on all S/O's and released W/O's for this item/site. Shows what customers/production need. |
| **in_qty_all** | Qty Allocated | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **COMMITTED INVENTORY** - The quantity allocated to S/O's and W/O's for this item at this site. Reserved for specific orders. |
| **in_qty_ord** | Qty On Order | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **INCOMING SUPPLY** - The quantity on all open PO's and released W/O's for this item/site. What's coming in. |
| **in_qty_chg** | Qty Change | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **WORK FIELD** - Not used. Work field for quantity changes. |
| **in_qty_avail** | Avail Status Qty | Avail Status!Qty On Hand | ->>,>>>,>>9.9<<<<<<<< | 10 | **AVAILABLE STATUS QTY** - The quantity on hand with available status (not quarantined, rejected, etc.). |
| **in_qty_nonet** | QOH Non-nettable | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **UNUSABLE INVENTORY** - The non-nettable quantity on hand (quarantine, damaged, etc.) for this item at this site. |

### Date Tracking

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **in_iss_date** | Last Issue | Last Iss | 99/99/99 | **ACTIVITY INDICATOR** - The last stockroom issue date for this item at this site. Shows if item is moving. |
| **in_rec_date** | Last Receipt | Last Rct | 99/99/99 | **REPLENISHMENT INDICATOR** - The last stockroom receipt date for this item at this site. Shows recent restocking. |
| **in_cnt_date** | Last Count | Last Cnt | 99/99/99 | **ACCURACY INDICATOR** - The last cycle count transaction date for this item at this site. Shows inventory accuracy efforts. |
| **in_avg_date** | Last Average | Last Avg | 99/99/99 | **PLANNING CURRENCY** - The last date sales and issues averages were calculated. Shows how current the usage statistics are. |

### Average Usage & Statistics

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **in_avg_iss** | Average Issues | Avg Iss | ->,>>>,>>9.9<<<<<<<< | 10 | **DEMAND PATTERN** - The average issues per day as of the last calculation. Critical for forecasting and planning. |
| **in_avg_sls** | Average Sales | Avg Sales | ->,>>>,>>9.9<<<<<<<< | 10 | **SALES VELOCITY** - The average sales per day as of the last calculation. Key metric for customer demand. |
| **in_sls_chg** | Qty Sales Change | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **RECENT SALES ACTIVITY** - The total sales issues for this item/site since the last average calculation. |
| **in_iss_chg** | Qty Issue Change | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **RECENT ISSUE ACTIVITY** - The total issues for this item from this site since the last average calculation. |

### Planning & Control

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **in_rop** | Reorder Point | ROP | >>>,>>9 | 0 | **REPLENISHMENT TRIGGER** - The quantity on hand that triggers action on the reorder report. When in_qty_oh hits this level, reorder! |
| **in_sfty_stk** | Safety Stk | Safety!Stock | >>>,>>9 | 0 | **MINIMUM BUFFER** - The minimum quantity to be left in inventory. Your insurance against stockouts. |
| **in_mrp** | MRP Required | MRP Req | yes/no | - | **PLANNING PARTICIPATION** - A flag indicating that a net change MRP should process this item/site. Controls automated planning. |
| **in_level** | Level | - | ->>>>>9 | - | **PLANNING SEQUENCE** - The level of this item/site in the planning sequence. Lower levels planned first (raw materials before finished goods). |
| **in_proj_use** | Projected Use | Proj Usage | ->,>>>,>>9 | - | **FORECAST** - The anticipated monthly usage of this item. Used for capacity and procurement planning. |
| **in_rollup** | Rollup Reqd | - | yes/no | - | **CONSOLIDATION FLAG** - A flag indicating that this record should be rolled up for reporting/planning. |
| **in_rollup_id** | Rollup ID | - | x(8) | - | **PROCESS CONTROL** - The user id of the process rolling up this record. Prevents concurrent processing. |

### Cost Information

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **in_gl_set** | GL Cost Set | GL Set | x(8) | **FINANCIAL VALUATION** - The general ledger cost set used by this part at this site. Determines inventory valuation for financial statements. |
| **in_cur_set** | Current Cost Set | Cur Set | x(8) | **OPERATIONAL COSTING** - The cost set used for current costs for this part at this site. Used for planning and analysis. |
| **in_gl_cost_site** | GL Cost Source Site | - | X(8) | **COST SOURCE** - The code identifying the site associated with the GL cost record at this inventory site. For multi-site cost sharing. |

### Location & Storage

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **in_loc** | Location | - | x(8) | **DEFAULT HOME** - The default stocking location for this item at this site. Where to put it and where to find it. |
| **in_loc_type** | Location Type | Loc Type | x(8) | **STORAGE RESTRICTION** - Identifies items which are restricted to certain locations by type (hazmat, temperature-controlled, etc.). |

### Quality & Grade Management

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **in_grade** | Grade | x(2) | **QUALITY DESIGNATION** - The default inventory grade for this item. Used for quality segregation and customer requirements. |
| **in_assay** | Assay % | >>9.99% | **CONCENTRATION** - The normal assay percentage (percent solution) of an item. Critical for chemical/pharmaceutical industries. |

### Consignment Inventory

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **in_cust_consign_qty** | Customer Consignment Qty | Customer!Consignment | ->>,>>>,>>9.9<<<<<<<< | 10 | **CUSTOMER-OWNED STOCK** - The quantity of customer consignment inventory stored at this location. We hold it, they own it. |
| **in_supp_consign_qty** | Supplier Consignment Qty | Supplier!Consignment | ->>,>>>,>>9.9<<<<<<<< | 10 | **SUPPLIER-OWNED STOCK** - The quantity of supplier consignment inventory stored at this location. We hold it, supplier owns it until we use it. |

### Warehouse Management

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **in_wh** | Warehoused Item | WH | yes/no | **EXTERNAL STORAGE ELIGIBLE** - Indicates whether the item may be stored in, issued from or received into an external warehouse within the site. |

### System & Maintenance Fields

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **in_user1** | Ufld1 | x(8) | **CUSTOM FIELD 1** - User field #1 for company-specific data. |
| **in_user2** | Ufld2 | x(8) | **CUSTOM FIELD 2** - User field #2 for company-specific data. |
| **in__qadc01** | - | x(8) | QAD reserved character field. |
| **in__qadc02** | ? | x(24) | QAD reserved character field. |
| **in__qadc03** | ? | x(24) | QAD reserved character field. |
| **in__qadc04** | ? | x(24) | QAD reserved character field. |
| **in__qadi01** | ? | ->>>>>>>9 | QAD reserved integer field. |
| **in__qadi02** | ? | ->>>>>>>9 | QAD reserved integer field. |
| **in__qadl01** | ? | yes/no | QAD reserved logical field. |
| **in__qadl02** | ? | yes/no | QAD reserved logical field. |

## Index Definitions

| Index Name | Type | Field Components | Description |
|------------|------|------------------|-------------|
| **in_part** | Primary, Unique | in_domain, in_part, in_site | **MAIN ACCESS** - Primary lookup by item and site |
| **in_gl_cost_site** | Secondary | in_domain, in_gl_cost_site, in_part | **COST RELATIONSHIPS** - Access path for GL cost site relationships |
| **in_level** | Secondary | in_domain, in_level, in_mrp, in_part, in_site | **MRP PROCESSING** - Access path for MRP level processing sequence |
| **in_site** | Unique | in_domain, in_site, in_part | **SITE-CENTRIC** - Access path by site and item for location-based queries |
| **oid_in_mstr** | Unique | oid_in_mstr | **SYSTEM IDENTIFIER** - Unique record identifier index |

## Common Use Cases

### **Real-Time Inventory Queries**
- **"How much do we have?"** - Check `in_qty_oh` for on-hand quantities
- **"What's available to sell?"** - Calculate `(in_qty_oh - in_qty_all)` for available-to-promise
- **"What's coming in?"** - Check `in_qty_ord` for purchase orders and production

### **Replenishment & Planning** 
- **Reorder Point Analysis** - Find items where `in_qty_oh <= in_rop` for immediate action
- **MRP Planning** - Process items with `in_mrp = yes` ordered by `in_level`
- **Safety Stock Monitoring** - Ensure `in_qty_oh >= in_sfty_stk` to avoid stockouts

### **Operational Management**
- **Allocation Management** - Track `in_qty_all` to see committed inventory vs. actual demand `in_qty_req`
- **Consignment Tracking** - Monitor customer and supplier consigned inventory separately from owned stock
- **Usage Analysis** - Use `in_avg_iss` and `in_avg_sls` for demand forecasting and procurement planning

### **Financial & Compliance**
- **Inventory Valuation** - Use cost sets (`in_gl_set`, `in_cur_set`) for financial reporting
- **Cycle Count Planning** - Prioritize items by `in_cnt_date` and inventory value
- **Warehouse Operations** - Manage external warehouse eligible items (`in_wh = yes`)

## Business Rules

### **Data Integrity Rules**
- **Item Validation**: Items must exist in `pt_mstr` before inventory records can be created
- **Site Validation**: Sites must be valid and active in the system
- **Domain Security**: All records must belong to a valid business domain
- **Quantity Integrity**: Running balances are maintained automatically by inventory transactions

### **Planning & Control Rules**
- **MRP Participation**: Only items with `in_mrp = yes` participate in automated planning
- **Level Processing**: MRP processes items in `in_level` sequence (raw materials before assemblies)
- **Reorder Logic**: Items trigger replenishment when `in_qty_oh` falls to or below `in_rop`
- **Safety Stock**: System warns when `in_qty_oh` approaches `in_sfty_stk` levels

### **Business Process Rules**
- **Consignment Separation**: Consigned inventory (`in_cust_consign_qty`, `in_supp_consign_qty`) is tracked separately from owned inventory
- **Cost Set Relationships**: GL and current cost sets must be properly linked for accurate financial reporting
- **Warehouse Eligibility**: Only items with `in_wh = yes` can be stored in external warehouses
- **Grade Validation**: Inventory grades must exist in the generalized codes system

### **Operational Rules**
- **Available-to-Promise**: True availability = `in_qty_oh - in_qty_all`
- **Allocation Logic**: Allocated quantities (`in_qty_all`) cannot exceed on-hand quantities (`in_qty_oh`)
- **Usage Statistics**: Averages (`in_avg_iss`, `in_avg_sls`) are recalculated periodically based on actual transaction history
- **Location Defaults**: Items are receipted to `in_loc` unless specifically directed elsewhere