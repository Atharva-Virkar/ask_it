# lad_det (Location Allocation Detail)

## Business Purpose
This is the **detailed execution layer** of your warehouse and inventory management system. While `in_mstr` tells you "how much inventory you have," `lad_det` tells you **exactly where it is, what's been promised to whom, and what stage of the picking process each allocation is in**.

Think of this as your **digital picking list with GPS coordinates** - it tracks every single allocation down to the specific bin, lot number, and even the pallet or container. When a picker walks into the warehouse with an RF scanner asking "Where do I find the 50 units of part ABC-123 for order SO-456?", this table provides the exact roadmap: Location B-15-C, Lot #20241215, Pallet #P789, with 25 units already picked and 25 still to go.

This table is the **bridge between planning and execution** - turning high-level order requirements into specific, actionable picking instructions while maintaining complete traceability and real-time progress tracking.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Table Overview](#table-overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Item & Location Information](#item--location-information)
  - [Quantity Management](#quantity-management)
  - [Order & Site Information](#order--site-information)
  - [Timestamp & Tracking](#timestamp--tracking)
  - [User & System Fields](#user--system-fields)
- [Index Definitions](#index-definitions)
- [Common Use Cases](#common-use-cases)
- [Business Rules](#business-rules)
- [Data Flow](#data-flow)

## Key Relationships & Joins

### **To get complete order information for allocations:**
```sql
JOIN sod_det ON lad_det.lad_nbr = sod_det.sod_nbr AND lad_det.lad_line = sod_det.sod_line
JOIN soh_det ON sod_det.sod_nbr = soh_det.soh_nbr
```
*Gets order header details, customer info, due dates, and shipping instructions*

### **To get item master information:**
```sql
JOIN pt_mstr ON lad_det.lad_part = pt_mstr.pt_part
```
*Gets item description, unit of measure, weight, dimensions for picking operations*

### **To see current inventory balances at allocated locations:**
```sql
JOIN ld_det ON lad_det.lad_site = ld_det.ld_site 
   AND lad_det.lad_loc = ld_det.ld_loc 
   AND lad_det.lad_part = ld_det.ld_part 
   AND lad_det.lad_lot = ld_det.ld_lot 
   AND lad_det.lad_ref = ld_det.ld_ref
```
*Shows actual inventory quantities available at the specific location/lot/reference combination*

### **To get location master details:**
```sql
JOIN lm_mstr ON lad_det.lad_site = lm_mstr.lm_site AND lad_det.lad_loc = lm_mstr.lm_loc
```
*Gets location descriptions, zone info, picking sequence, and location attributes*

### **To see work order allocations:**
```sql
JOIN wod_det ON lad_det.lad_nbr = wod_det.wod_nbr AND lad_det.lad_line = wod_det.wod_line
JOIN wo_mstr ON wod_det.wod_nbr = wo_mstr.wo_nbr
```
*Shows allocations for work order component requirements*

### **To track picking performance and efficiency:**
```sql
SELECT lad_site, lad_loc, 
       COUNT(*) as total_picks,
       SUM(lad_qty_all) as qty_allocated,
       SUM(lad_qty_pick) as qty_picked,
       SUM(lad_act_pick) as qty_confirmed,
       (SUM(lad_qty_pick) / SUM(lad_qty_all) * 100) as pick_efficiency
FROM lad_det 
WHERE lad_timestamp >= '2024-01-01'
GROUP BY lad_site, lad_loc
```
*Analyzes picking performance by location and timeframe*

### **To find incomplete allocations needing attention:**
```sql
WHERE lad_qty_pick < lad_qty_all 
   OR lad_act_pick < lad_qty_pick
   OR lad_qty_chg > 0
```
*Identifies allocations that are partially picked, unconfirmed, or pending transaction*

### **To see lot/serial traceability for quality issues:**
```sql
WHERE lad_lot = 'RECALL_LOT_123'
```
*Finds all allocations using a specific lot for recall or quality investigations*

### **To get container/pallet details for warehouse operations:**
```sql
SELECT lad_ref, lad_site, lad_loc,
       COUNT(*) as items_on_container,
       SUM(lad_cont_qty) as total_container_qty
FROM lad_det 
WHERE lad_ref IS NOT NULL
GROUP BY lad_ref, lad_site, lad_loc
```
*Shows container utilization and contents for warehouse management*

### **To create picking lists ordered by location sequence:**
```sql
JOIN lm_mstr ON lad_det.lad_site = lm_mstr.lm_site AND lad_det.lad_loc = lm_mstr.lm_loc
WHERE lad_qty_pick < lad_qty_all
ORDER BY lm_mstr.lm_pick_seq, lad_det.lad_loc, lad_det.lad_part
```
*Generates optimized picking routes based on warehouse layout*

## Table Overview
- **Table Name**: lad_det
- **Description**: Location Allocation Detail - Tracks allocation details for specific locations, lots, and references
- **Area**: MFG
- **Primary Purpose**: Manages detailed allocation information for inventory items including picking and allocation quantities
- **Table Type**: Frozen (structure cannot be modified)

## Key Relationships
- Links to inventory locations and items through location and part fields
- References orders through `lad_nbr` and `lad_line` fields
- Site-specific allocations via `lad_site` field with site validation
- Cross-references order sites through `lad_ord_site` field

## Field Definitions

### Key Identifiers

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **lad_dataset** | Data Set | - | x(12) | **SOURCE IDENTIFIER** - The data file name identifying the source of this allocation (SO, WO, Transfer, etc.). |
| **lad_nbr** | Order | Order Number | x(18) | **ORDER REFERENCE** - The order number for this allocation (Sales Order, Work Order, Transfer Order). |
| **lad_line** | Line/ID | - | x(8) | **LINE ITEM** - The line item number or ID number of the order for this allocation. |
| **lad_domain** | Domain | - | x(8) | **SECURITY BOUNDARY** - The business domain for this data. Mandatory field. |
| **oid_lad_det** | - | - | >>>>>>>>>>>>>>>>>>>>>>>>>>>9.9<<<<<<<< | **UNIQUE RECORD ID** - Unique application generated record identifier. Mandatory field with 10 decimal places. |

### Item & Location Information

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **lad_part** | Item Number | x(18) | **WHAT TO PICK** - The item or product for this allocation. Must match inventory records. |
| **lad_loc** | Location | x(8) | **WHERE TO PICK** - The specific location for this allocation (aisle-bay-level, bin number, etc.). |
| **lad_lot** | Lot/Serial | x(18) | **TRACEABILITY** - The lot/serial number allocated. Critical for quality control and recalls. |
| **lad_ref** | Ref | x(8) | **CONTAINER REFERENCE** - The bin, skid, roll or pallet number. Your "address within the address". |

### Quantity Management

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **lad_qty_all** | Qty Allocated | Qty Alloc | ->>>,>>9.9<<<<<< | 10 | **PLANNING QUANTITY** - The quantity allocated by the system. This is what the order needs from this location. |
| **lad_qty_pick** | Qty Picked | - | ->>>,>>9.9<<<<<< | 10 | **EXECUTION PROGRESS** - The quantity physically picked by warehouse staff. Shows picking progress. |
| **lad_qty_chg** | Qty to Iss | - | ->>>,>>9.9<<<<<< | 10 | **TRANSACTION PENDING** - The transaction quantity to issue. Drives inventory movement transactions. |
| **lad_cont_qty** | Container Quantity | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **CONTAINER CONTENTS** - The containerized quantity of this item used for warehousing. Mandatory field. |
| **lad_act_pick** | Actual Picked | - | ->>,>>>,>>9.9<<<<<<<< | 10 | **RF CONFIRMED** - The actual quantity picked and confirmed by RF warehousing. The "source of truth" for what actually happened. |

### Order & Site Information

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **lad_site** | Site | - | x(8) | **INVENTORY SITE** - The site where the inventory is located. Validated through site validation system. |
| **lad_ord_site** | Order Site | Ord Site | x(8) | **ORDER ORIGIN** - The site of the order for this allocation. May differ from inventory site for inter-site transfers. |

### Timestamp & Tracking

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **lad_timestamp** | Date Time | 99/99/9999 HH:MM:SS.SSS | **ACTIVITY TIMESTAMP** - The date and time of the last transaction. Critical for audit trails and performance tracking. |

### User & System Fields

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **lad_user1** | Ufld1 | x(8) | **CUSTOM FIELD 1** - User field #1 for company-specific tracking. |
| **lad_user2** | Ufld2 | x(8) | **CUSTOM FIELD 2** - User field #2 for company-specific data. |
| **lad__qadc01** | - | x(8) | QAD reserved character field. |

## Index Definitions

| Index Name | Type | Field Components | Description |
|------------|------|------------------|-------------|
| **lad_det** | Primary, Unique | lad_domain, lad_dataset, lad_nbr, lad_line, lad_part, lad_site, lad_loc, lad_lot, lad_ref | **COMPLETE ALLOCATION KEY** - Uniquely identifies each specific allocation down to the container level |
| **lad_site** | Secondary | lad_domain, lad_site, lad_loc, lad_part, lad_lot, lad_ref | **LOCATION-CENTRIC ACCESS** - Optimized for warehouse operations and location-based queries |
| **oid_lad_det** | Unique | oid_lad_det | **SYSTEM REFERENCE** - Unique record identifier index for internal system use |

## Common Use Cases

### **Warehouse Operations**
- **"What do I need to pick for order SO-12345?"** - Query by `lad_nbr` to get complete picking list
- **"Where is lot L-2024-001 allocated?"** - Query by `lad_lot` for lot traceability and location
- **"What's on pallet P-789?"** - Query by `lad_ref` to see container contents
- **"Show me all incomplete picks in Zone A"** - Query by location range where `lad_qty_pick < lad_qty_all`

### **Order Fulfillment Management**
- **Picking Progress Tracking** - Monitor `lad_qty_pick` vs `lad_qty_all` for completion status
- **RF Confirmation Variance** - Compare `lad_act_pick` vs `lad_qty_pick` for accuracy analysis
- **Transaction Queue** - Process records with `lad_qty_chg > 0` for inventory updates
- **Container Management** - Track `lad_cont_qty` for warehouse automation systems

### **Quality & Compliance**
- **Lot Recall Management** - Find all allocations by `lad_lot` for immediate action
- **Audit Trail Analysis** - Use `lad_timestamp` for tracking picking activity timing
- **Cross-Site Allocation** - Monitor allocations where `lad_site != lad_ord_site`
- **Traceability Reporting** - Connect lot/serial numbers to specific customer orders

### **Performance Analysis**
- **Picking Efficiency** - Calculate pick rates and accuracy by picker, location, or time period
- **Location Utilization** - Analyze which locations are most/least active
- **Order Cycle Time** - Track time from allocation to final RF confirmation
- **Inventory Accuracy** - Compare allocated vs actual picked quantities for variance analysis

## Business Rules

### **Allocation Integrity Rules**
- **Unique Allocations**: Each allocation is uniquely identified by the complete key (domain, dataset, order, line, part, site, location, lot, reference)
- **Quantity Logic**: `lad_qty_pick` ≤ `lad_qty_all` (can't pick more than allocated)
- **RF Confirmation**: `lad_act_pick` should equal `lad_qty_pick` when picking is complete and accurate
- **Transaction Flow**: `lad_qty_chg` drives the actual inventory movement transactions

### **Data Consistency Rules**
- **Site Validation**: Both `lad_site` and `lad_ord_site` must be valid and active sites
- **Part Validation**: `lad_part` must exist in `pt_mstr` (Item Master)
- **Location Validation**: `lad_loc` must be a valid location at `lad_site`
- **Lot/Serial Validation**: `lad_lot` must comply with item's lot control requirements

### **Operational Rules**
- **Dataset Source**: `lad_dataset` identifies the creating process (SO allocation, WO picking, etc.)
- **Container Management**: Items with `lad_ref` are managed as containerized inventory
- **Timestamp Accuracy**: `lad_timestamp` is updated with each status change for audit compliance
- **Domain Security**: All records must belong to a valid business domain with proper access controls

### **Warehouse Process Rules**
- **Picking Sequence**: Allocations should be processed in location-optimized sequence
- **RF Integration**: RF scanning updates `lad_act_pick` and validates against `lad_qty_pick`
- **Container Integrity**: `lad_cont_qty` must match the sum of individual allocations within the container
- **Cross-Site Handling**: Inter-site allocations require special handling for shipping/receiving

## Data Flow

### **1. Allocation Creation Phase**
- **Order Processing**: System creates allocation records with `lad_qty_all` based on order line requirements
- **Dataset Assignment**: Records tagged with `lad_dataset` identifying source (SO, WO, TO, etc.)
- **Location Selection**: Algorithm assigns optimal `lad_loc` based on inventory availability and picking efficiency
- **Lot Assignment**: System selects appropriate `lad_lot` based on FIFO, FEFO, or specific customer requirements

### **2. Warehouse Execution Phase**
- **Pick List Generation**: System generates optimized picking routes using location sequence
- **RF Scanning Integration**: Pickers scan locations and items, updating `lad_qty_pick` in real-time
- **Container Processing**: Containerized items update `lad_cont_qty` for automated handling systems
- **Quality Validation**: System validates lot/serial compliance and quality requirements

### **3. Confirmation & Transaction Phase**
- **RF Confirmation**: Final scanning confirms `lad_act_pick` quantities and validates accuracy
- **Discrepancy Resolution**: Variance between planned and actual quantities triggers exception handling
- **Transaction Generation**: `lad_qty_chg` drives inventory issue transactions to update `in_mstr`
- **Status Updates**: `lad_timestamp` records completion time for performance metrics

### **4. Audit & Analysis Phase**
- **Performance Tracking**: System analyzes picking efficiency, accuracy, and cycle times
- **Inventory Reconciliation**: Compares allocated vs picked vs confirmed quantities for accuracy
- **Traceability Maintenance**: Maintains complete lot/serial audit trail for compliance
- **Process Optimization**: Uses historical data to improve future allocation algorithms

This enhanced documentation transforms the technical table structure into a comprehensive business guide that explains not just what the fields contain, but why they matter and how they support real warehouse operations.