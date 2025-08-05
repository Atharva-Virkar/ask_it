# ld_det (Location Detail)

## Business Purpose
This is your **inventory microscope** - the most granular level of inventory tracking in the entire system. While `in_mstr` tells you "we have 100 units of ABC-123 at Site 1," and `lad_det` tells you "25 units are allocated to order SO-456," the `ld_det` table tells you **exactly where every single unit physically sits**: "10 units in location A-15-B, lot L20241201, on pallet P-789, with available status, expiring on 03/15/2025."

Think of this as your **digital warehouse map with X-ray vision**. Every bin, every pallet, every lot number, every serial number - it's all tracked here. When someone asks "Where is lot L-RECALL-2024?" for a quality recall, or "What inventory is expiring next month?" for FEFO management, or "Show me all quarantined stock in Zone A" for quality control, this table provides the precise answers.

This is where **planning meets reality** - the actual physical inventory that drives everything else in the system. It's the foundation for cycle counting, lot traceability, expiration management, quality control, and precise picking operations.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Table Overview](#table-overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Quantity Management](#quantity-management)
  - [Date & Time Tracking](#date--time-tracking)
  - [Quality & Status Information](#quality--status-information)
  - [Consignment Inventory](#consignment-inventory)
  - [Creation & Timing Information](#creation--timing-information)
  - [Comments & Work Variables](#comments--work-variables)
  - [User Fields](#user-fields)
  - [Custom Fields](#custom-fields)
  - [System Fields](#system-fields)
- [Index Definitions](#index-definitions)
- [Common Use Cases](#common-use-cases)
- [Business Rules](#business-rules)
- [Quality Management](#quality-management)

## Key Relationships & Joins

### **To get complete item information for location details:**
```sql
JOIN pt_mstr ON ld_det.ld_part = pt_mstr.pt_part
```
*Gets item description, unit of measure, product line, and lot control requirements*

### **To get location master information:**
```sql
JOIN lm_mstr ON ld_det.ld_site = lm_mstr.lm_site AND ld_det.ld_loc = lm_mstr.lm_loc
```
*Gets location description, zone info, picking sequence, and location attributes*

### **To see what's allocated from each location detail:**
```sql
JOIN lad_det ON ld_det.ld_site = lad_det.lad_site 
   AND ld_det.ld_loc = lad_det.lad_loc 
   AND ld_det.ld_part = lad_det.lad_part 
   AND ld_det.ld_lot = lad_det.lad_lot 
   AND ld_det.ld_ref = lad_det.lad_ref
```
*Shows what orders have allocated from this specific location/lot combination*

### **To get inventory status definitions:**
```sql
JOIN is_mstr ON ld_det.ld_status = is_mstr.is_status
```
*Gets status descriptions and nettability flags (Available, Quarantine, Hold, etc.)*

### **To rollup to site-level inventory totals:**
```sql
SELECT ld_site, ld_part, 
       SUM(ld_qty_oh) as total_oh,
       SUM(ld_qty_all) as total_allocated,
       SUM(CASE WHEN is_nettable = 'yes' THEN ld_qty_oh ELSE 0 END) as nettable_qty
FROM ld_det 
JOIN is_mstr ON ld_det.ld_status = is_mstr.is_status
GROUP BY ld_site, ld_part
```
*Aggregates location details to match in_mstr totals with nettability consideration*

### **To find expiring inventory (FEFO management):**
```sql
WHERE ld_expire BETWEEN TODAY AND (TODAY + 30)
   AND ld_qty_oh > 0
ORDER BY ld_expire, ld_part, ld_lot
```
*Identifies inventory expiring within 30 days for First Expired First Out processing*

### **To track lot genealogy and traceability:**
```sql
-- Forward traceability: Where did this lot go?
SELECT 'ISSUED TO' as direction, tr_part, tr_lot, tr_nbr, tr_date
FROM tr_hist 
WHERE tr_part = ld_det.ld_part 
   AND tr_lot = ld_det.ld_lot 
   AND tr_type IN ('IS-SO', 'IS-WO')

UNION ALL

-- Backward traceability: Where did this lot come from?
SELECT 'RECEIVED FROM' as direction, tr_part, tr_lot, tr_ref, tr_date
FROM tr_hist 
WHERE tr_part = ld_det.ld_part 
   AND tr_lot = ld_det.ld_lot 
   AND tr_type IN ('RCT-PO', 'RCT-WO')
```
*Complete lot traceability for quality investigations and recalls*

### **To identify cycle count candidates:**
```sql
WHERE ld_cnt_date IS NULL 
   OR ld_cnt_date < (TODAY - 90)
   OR ABS((ld_qty_oh * ic_mtl_cost)) > 10000
ORDER BY ld_cnt_date, (ld_qty_oh * ic_mtl_cost) DESC
```
*Prioritizes items for cycle counting based on last count date and inventory value*

### **To find available inventory for allocation:**
```sql
WHERE ld_qty_oh > ld_qty_all 
   AND ld_status IN (SELECT is_status FROM is_mstr WHERE is_nettable = 'yes')
   AND (ld_expire IS NULL OR ld_expire > TODAY + 7)
ORDER BY ld_expire NULLS LAST, ld_date
```
*Shows inventory available for new allocations with FEFO consideration*

### **To analyze slow-moving inventory:**
```sql
SELECT ld_part, ld_loc, ld_lot, ld_qty_oh,
       (TODAY - ld_date) as days_in_location,
       (TODAY - COALESCE(ld_cnt_date, ld_date)) as days_since_activity
WHERE ld_qty_oh > 0 
   AND ld_date < (TODAY - 180)
   AND NOT EXISTS (
       SELECT 1 FROM lad_det 
       WHERE lad_site = ld_det.ld_site 
         AND lad_part = ld_det.ld_part 
         AND lad_lot = ld_det.ld_lot
   )
ORDER BY days_in_location DESC
```
*Identifies stagnant inventory for obsolescence review*

### **To manage quality holds and quarantine:**
```sql
JOIN is_mstr ON ld_det.ld_status = is_mstr.is_status
WHERE is_mstr.is_nettable = 'no'
   AND ld_qty_oh > 0
ORDER BY ld_date, ld_part
```
*Shows all non-nettable inventory requiring quality disposition*

## Table Overview
- **Table Name**: ld_det
- **Description**: Location Detail - Stores detailed inventory information by location, item, lot, and reference
- **Area**: MFG
- **Primary Purpose**: Maintains granular inventory tracking at the location/lot/serial level
- **Table Type**: Frozen (structure cannot be modified)

## Key Relationships
- Links to **pt_mstr** (Item Master) via `ld_part` field
- Links to **lm_mstr** (Location Master) via `ld_loc` field
- Site-specific data via `ld_site` field with site validation
- Inventory status validation through `is_mstr` table via `ld_status` field
- Grade validation through generalized codes system

## Field Definitions

### Key Identifiers

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **ld_loc** | Location | x(8) | **PHYSICAL ADDRESS** - The code for the stocking location (aisle-bay-level, bin number, etc.). |
| **ld_part** | Item Number | x(18) | **WHAT'S STORED** - The code identifying the item that is stored at this location. Mandatory field. |
| **ld_lot** | Lot/Serial | x(18) | **TRACEABILITY ID** - The lot/serial number of the items stored at this location. Critical for recalls and quality. |
| **ld_ref** | Ref | x(8) | **CONTAINER ID** - The bin, skid, roll or pallet number. Your "address within an address". |
| **ld_site** | Site | x(8) | **FACILITY** - The site for this location detail record. Validated through site validation system. |
| **ld_domain** | Domain | x(8) | **SECURITY BOUNDARY** - The business domain for this data. Mandatory field. |
| **oid_ld_det** | - | >>>>>>>>>>>>>>>>>>>>>>>>>>>9.9<<<<<<<< | **UNIQUE RECORD ID** - Unique application generated record identifier. Mandatory field with 10 decimal places. |

### Quantity Management

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **ld_qty_oh** | Qty On Hand | ->>,>>>,>>9.9<<<<<<<< | 10 | **PHYSICAL REALITY** - The actual quantity of items currently stored at this specific location. This is the truth! Mandatory field. |
| **ld_qty_all** | Qty Allocated | ->>,>>>,>>9.9<<<<<<<< | 10 | **COMMITTED QUANTITY** - The quantity allocated from this specific location detail. Shows what's promised but not yet picked. |
| **ld_qty_frz** | Freeze Qty | ->>,>>>,>>9.9<<<<<<<< | 10 | **RESERVED INVENTORY** - The frozen on hand balance. Reserved for specific purposes (quality hold, special orders, etc.). |
| **ld_exp_qtyin** | Qty In | ->>,>>>,>>9.9<<<<<<<< | 10 | **INCOMING EXPECTED** - The expected quantity in. Shows what's coming to this location. Mandatory field. |
| **ld_exp_qtyout** | Qty Out | ->>,>>>,>>9.9<<<<<<<< | 10 | **OUTGOING EXPECTED** - The expected quantity out. Shows what's planned to leave this location. Mandatory field. |
| **ld_work** | - | ->>>,>>>,>>9.9<<<<<<<< | 10 | **CALCULATION FIELD** - Used as a work variable for system calculations. |

### Date & Time Tracking

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **ld_date** | Date Created | Created | 99/99/99 | **BIRTH DATE** - The date when this location detail record was created (when inventory first arrived). |
| **ld_cnt_date** | Last Count | Last Cnt | 99/99/99 | **ACCURACY CHECK** - The date when this location detail was last physically counted. Critical for cycle count scheduling. |
| **ld_expire** | Expire Date | Expire | 99/99/99 | **SHELF LIFE** - The date on which this lot/serial will expire. Critical for FEFO and quality management. Password protected. |
| **ld_date_frz** | Freeze Date | Frz Date | 99/99/99 | **RESERVATION DATE** - The date the frozen on hand balance was last updated. |
| **ld_time_frz** | Freeze Time | Frz Time | >>,>>9 | **RESERVATION TIME** - The time, in seconds from midnight, the frozen on hand balance was last updated. |

### Quality & Status Information

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **ld_status** | Inventory Status | Status | x(8) | - | **USABILITY FLAG** - The inventory status (Available, Quarantine, Hold, Rejected, etc.). Controls whether inventory can be used. Password protected. |
| **ld_grade** | Grade | - | x(2) | - | **QUALITY LEVEL** - The user defined grade of stock (Premium, Standard, Secondary, etc.). For quality-based allocation. |
| **ld_assay** | Assay % | - | >>9.99% | 10 | **PURITY/CONCENTRATION** - The percent solution for items with this lot/serial number. Critical for chemicals/pharmaceuticals. Password protected. |
| **ld_rev** | Rev | - | x(4) | - | **ENGINEERING LEVEL** - The revision level of stock in this location detail record. Ensures correct version is shipped. |

### Consignment Inventory

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **ld_cust_consign_qty** | Customer Consignment Qty | Customer!Consignment | ->>,>>>,>>9.9<<<<<<<< | 10 | **CUSTOMER-OWNED STOCK** - Inventory owned by customer but stored at our location. We hold it, they own it. |
| **ld_supp_consign_qty** | Supplier Consignment Qty | Supplier!Consignment | ->>,>>>,>>9.9<<<<<<<< | 10 | **SUPPLIER-OWNED STOCK** - Inventory owned by supplier but in our possession. We don't own until we consume it. |

### Creation & Timing Information

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **ld_crt_date** | Create Date | 99/99/99 | **SYSTEM BIRTH DATE** - The creation date in the system. |
| **ld_crt_time** | Create Time | >>>>>>>9 | **SYSTEM BIRTH TIME** - The creation time in seconds from midnight. Mandatory field. |
| **ld_alt_um** | Alternate UM | x(2) | **MEASUREMENT UNIT** - Alternate unit of measure for this location detail. Mandatory field. |

### Comments & Work Variables

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **ld_cmtindx** | Comment Index | Comment | >>>>>>>9 | **NOTES POINTER** - A pointer to detailed comments associated with this inventory (quality notes, handling instructions, etc.). |
| **ld_cost** | - | - | >>>>,>>>,>>9.99<<< | **UNUSED FIELD** - Not used. Reserved for future cost tracking. 10 decimal places. |

### User Fields

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **ld_user1** | Ufld1 | x(8) | **CUSTOM FIELD 1** - User field #1 for company-specific attributes. Validated through generalized codes. |
| **ld_user2** | Ufld2 | x(8) | **CUSTOM FIELD 2** - User field #2 for company-specific tracking. Validated through generalized codes. |

### Custom Fields

| Field Name | Format | Decimals | Description |
|------------|--------|----------|-------------|
| **ld__chr01** | x(8) | - | **CUSTOM TEXT 1** - User custom character field #1 for additional attributes. |
| **ld__chr02** | x(8) | - | **CUSTOM TEXT 2** - User custom character field #2. |
| **ld__chr03** | x(8) | - | **CUSTOM TEXT 3** - User custom character field #3. |
| **ld__chr04** | x(8) | - | **CUSTOM TEXT 4** - User custom character field #4. |
| **ld__chr05** | x(8) | - | **CUSTOM TEXT 5** - User custom character field #5. |
| **ld__dte01** | 99/99/99 | - | **CUSTOM DATE 1** - User custom date field #1 for special tracking. |
| **ld__dte02** | 99/99/99 | - | **CUSTOM DATE 2** - User custom date field #2. |
| **ld__dec01** | >>>,>>>,>>9.99 | 10 | **CUSTOM NUMBER 1** - User custom decimal field #1 for calculations. |
| **ld__dec02** | >>>,>>>,>>9.99 | 10 | **CUSTOM NUMBER 2** - User custom decimal field #2. |
| **ld__log01** | yes/no | - | **CUSTOM FLAG 1** - User custom logical field #1 for boolean tracking. |

### System Fields

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **ld_vd_lot** | Not Used | x(18) | **LEGACY FIELD** - The original supplier's lot/serial number when received. Not currently used. |

## Index Definitions

| Index Name | Type | Field Components | Description |
|------------|------|------------------|-------------|
| **ld_loc_p_lot** | Primary, Unique | ld_domain, ld_site, ld_loc, ld_part, ld_lot, ld_ref | **LOCATION-CENTRIC** - Main access for warehouse operations: "What's in location A-15-B?" |
| **ld_part_loc** | Unique | ld_domain, ld_part, ld_site, ld_loc, ld_lot, ld_ref | **ITEM-CENTRIC** - Optimized for "Where is part ABC-123 located?" queries |
| **ld_part_lot** | Unique | ld_domain, ld_part, ld_lot, ld_ref, ld_site, ld_loc | **LOT TRACEABILITY** - Fast access for "Where is lot L-20241201?" for recalls |
| **ld_serial** | Secondary | ld_domain, ld_ref, ld_part, ld_site | **CONTAINER TRACKING** - Access by reference number for pallet/container management |
| **ld_status** | Unique | ld_domain, ld_status, ld_part, ld_site, ld_loc, ld_lot, ld_ref | **QUALITY MANAGEMENT** - Fast access for status-based queries (quarantine, hold, etc.) |
| **oid_ld_det** | Unique | oid_ld_det | **SYSTEM REFERENCE** - Unique record identifier for internal system use |

## Common Use Cases

### **Warehouse Operations**
- **"What's in location A-15-B?"** - Query by `ld_loc` for location contents and picking
- **"Where can I find part ABC-123?"** - Query by `ld_part` to locate inventory across all bins
- **"Show me what's on pallet P-789"** - Query by `ld_ref` for container management
- **"What inventory is available for picking?"** - Available = `ld_qty_oh - ld_qty_all` where status is nettable

### **Quality & Compliance Management**
- **Lot Recall Processing** - Query by `ld_lot` to find all locations with specific lot numbers
- **Expiration Management** - Query by `ld_expire` for FEFO (First Expired First Out) processing
- **Status Management** - Query by `ld_status` for quarantine, hold, or rejected inventory
- **Grade-Based Allocation** - Query by `ld_grade` for quality-specific customer requirements

### **Inventory Control & Accuracy**
- **Cycle Count Planning** - Use `ld_cnt_date` to prioritize locations for physical counting
- **Frozen Inventory Tracking** - Monitor `ld_qty_frz` for reserved or held stock
- **Consignment Management** - Track customer/supplier owned inventory separately
- **Expected Activity** - Monitor `ld_exp_qtyin` and `ld_exp_qtyout` for planned movements

### **Financial & Analysis**
- **Inventory Valuation** - Detailed costing by location, lot, and status for precise valuations
- **Slow-Moving Analysis** - Use `ld_date` and `ld_cnt_date` to identify stagnant inventory
- **Consignment Reporting** - Separate reporting of owned vs. consigned inventory values
- **ABC Analysis** - Combine with cost data for inventory classification by location

## Business Rules

### **Data Integrity Rules**
- **Unique Location Details**: Each record represents a unique combination of site, location, item, lot, and reference - no duplicates allowed
- **Quantity Accuracy**: `ld_qty_oh` must reflect actual physical inventory at all times
- **Allocation Logic**: `ld_qty_all` cannot exceed `ld_qty_oh` (can't allocate more than you have)
- **Mandatory Fields**: Part number, quantity on hand, domain, and creation time are required

### **Quality Control Rules**
- **Status Enforcement**: Only inventory with nettable status can be allocated for normal use
- **Expiration Management**: Expired inventory (ld_expire < today) should not be available for allocation
- **Grade Validation**: Grades must exist in generalized codes and match customer requirements
- **Assay Accuracy**: Chemical/pharmaceutical items require precise assay percentages for compliance

### **Operational Rules**
- **FEFO Logic**: First Expired First Out - allocate inventory with earliest expiration dates first
- **Frozen Inventory**: Frozen quantities (`ld_qty_frz`) are reserved and unavailable for normal allocation
- **Consignment Separation**: Customer and supplier consignment quantities are tracked separately from owned inventory
- **Location Validation**: All locations must exist in location master and be active

### **Security & Access Rules**
- **Password Protection**: Sensitive fields (expire date, assay, status) require appropriate security access
- **Domain Security**: All records must belong to a valid business domain with proper user access
- **Site Validation**: Sites must be valid and accessible to the user
- **Comment Security**: Quality comments may contain sensitive information requiring controlled access

### **System Integration Rules**
- **Rollup Integrity**: Location detail quantities must roll up correctly to `in_mstr` site totals
- **Transaction Synchronization**: All inventory movements must update location details in real-time
- **Allocation Consistency**: Allocations in `lad_det` must have corresponding available inventory in `ld_det`
- **Status Integration**: Status changes must be reflected immediately in allocation availability

## Quality Management

### **Status Control System**
- **Available Status**: Inventory ready for normal allocation and use
- **Quarantine Status**: Under quality review, not available for use
- **Hold Status**: Temporarily restricted, requires management approval
- **Rejected Status**: Failed quality, awaiting disposition (return, scrap, rework)
- **Inspection Status**: Incoming inventory awaiting quality approval

### **Expiration & Shelf Life Management**
- **FEFO Processing**: System automatically selects oldest expiring inventory first
- **Warning Systems**: Alerts when inventory approaches expiration dates
- **Expired Inventory**: Automatic status changes for expired lots
- **Extension Management**: Process for extending shelf life with quality approval

### **Lot Traceability System**
- **Forward Traceability**: Track where specific lots were shipped (customer, order)
- **Backward Traceability**: Track supplier and receipt information for lots
- **Recall Management**: Instantly locate all inventory from affected lots
- **Quality Investigation**: Link quality issues to specific production lots

### **Grade & Assay Management**
- **Multi-Grade Inventory**: Same item with different quality grades in different locations
- **Customer Requirements**: Match inventory grade to customer specifications
- **Assay Tracking**: Precise chemical composition for regulatory compliance
- **Certificate Management**: Link quality certificates to specific lots and locations

This enhanced documentation transforms the ld_det table from a technical specification into a comprehensive operational guide that shows how granular inventory tracking supports real business operations, quality management, and regulatory compliance.