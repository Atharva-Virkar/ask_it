# loc_mstr (Location Master)

## Business Purpose
This is your **warehouse blueprint** - the master plan that defines every single storage location in your facilities and the rules that govern how they operate. While `ld_det` tells you what's physically stored where, `loc_mstr` tells you **what each location is designed for, what's allowed to go there, and how it should behave**.

Think of this as your **warehouse constitution** - it establishes the fundamental laws for each storage location. When someone asks "Can we put hazardous materials in location A-15-B?", "What's the capacity of our cold storage zone?", or "Which locations require single-item storage for quality control?", this table provides the authoritative answers.

This table is the **strategic foundation** that enables efficient warehouse operations. It's what allows your system to automatically route items to appropriate locations, prevent incompatible materials from being stored together, enforce capacity limits, and maintain the organizational structure that keeps your warehouse running smoothly.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Table Overview](#table-overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Location Characteristics](#location-characteristics)
  - [Capacity Management](#capacity-management)
  - [Control Settings](#control-settings)
  - [Date Tracking](#date-tracking)
  - [Project Accounting](#project-accounting)
  - [Consignment Control](#consignment-control)
  - [User Fields](#user-fields)
  - [System Fields](#system-fields)
- [Index Definitions](#index-definitions)
- [Common Use Cases](#common-use-cases)
- [Business Rules](#business-rules)
- [Location Types & Controls](#location-types--controls)
- [Configuration Options](#configuration-options)

## Key Relationships & Joins

### **To see what inventory is currently stored in each location:**
```sql
JOIN ld_det ON loc_mstr.loc_site = ld_det.ld_site AND loc_mstr.loc_loc = ld_det.ld_loc
JOIN pt_mstr ON ld_det.ld_part = pt_mstr.pt_part
```
*Shows current inventory contents with item descriptions for each location*

### **To analyze location utilization vs. capacity:**
```sql
SELECT loc_mstr.loc_loc, loc_mstr.loc_desc, loc_mstr.loc_cap, loc_mstr.loc_cap_um,
       COUNT(DISTINCT ld_det.ld_part) as items_stored,
       SUM(ld_det.ld_qty_oh) as total_qty,
       (SUM(ld_det.ld_qty_oh) / NULLIF(loc_mstr.loc_cap, 0) * 100) as utilization_pct
FROM loc_mstr 
LEFT JOIN ld_det ON loc_mstr.loc_site = ld_det.ld_site 
   AND loc_mstr.loc_loc = ld_det.ld_loc
GROUP BY loc_mstr.loc_loc, loc_mstr.loc_desc, loc_mstr.loc_cap, loc_mstr.loc_cap_um
ORDER BY utilization_pct DESC
```
*Calculates space utilization and identifies overutilized locations*

### **To get site master information:**
```sql
JOIN si_mstr ON loc_mstr.loc_site = si_mstr.si_site
```
*Gets site name, address, and operational attributes*

### **To find compatible locations for specific items:**
```sql
JOIN pt_mstr ON pt_mstr.pt_loc_type = loc_mstr.loc_type
WHERE pt_mstr.pt_part = 'ITEM-123'
   AND loc_mstr.loc_site = 'SITE1'
   AND (loc_mstr.loc_single = 'no' 
        OR NOT EXISTS (
            SELECT 1 FROM ld_det 
            WHERE ld_det.ld_site = loc_mstr.loc_site 
              AND ld_det.ld_loc = loc_mstr.loc_loc 
              AND ld_det.ld_qty_oh > 0
        ))
```
*Identifies locations where a specific item can be stored considering type compatibility and single-item restrictions*

### **To see default inventory status for locations:**
```sql
JOIN is_mstr ON loc_mstr.loc_status = is_mstr.is_status
```
*Gets default status descriptions and nettability flags for each location*

### **To analyze single-item vs. multi-item locations:**
```sql
SELECT loc_single,
       COUNT(*) as location_count,
       AVG(CASE WHEN ld_det.ld_qty_oh IS NOT NULL 
               THEN (SELECT COUNT(DISTINCT ld_part) 
                     FROM ld_det ld2 
                     WHERE ld2.ld_site = loc_mstr.loc_site 
                       AND ld2.ld_loc = loc_mstr.loc_loc 
                       AND ld2.ld_qty_oh > 0) 
               ELSE 0 END) as avg_items_per_location
FROM loc_mstr 
LEFT JOIN ld_det ON loc_mstr.loc_site = ld_det.ld_site 
   AND loc_mstr.loc_loc = ld_det.ld_loc
GROUP BY loc_single
```
*Compares utilization patterns between single-item and multi-item locations*

### **To find locations with capacity issues:**
```sql
LEFT JOIN (
    SELECT ld_site, ld_loc, SUM(ld_qty_oh) as current_qty
    FROM ld_det 
    WHERE ld_qty_oh > 0
    GROUP BY ld_site, ld_loc
) current_inv ON loc_mstr.loc_site = current_inv.ld_site 
   AND loc_mstr.loc_loc = current_inv.ld_loc
WHERE loc_mstr.loc_cap > 0 
   AND current_inv.current_qty > loc_mstr.loc_cap
```
*Identifies locations that have exceeded their defined capacity*

### **To see project-specific location allocations:**
```sql
JOIN pj_mstr ON loc_mstr.loc_project = pj_mstr.pj_project
LEFT JOIN ld_det ON loc_mstr.loc_site = ld_det.ld_site 
   AND loc_mstr.loc_loc = ld_det.ld_loc
```
*Shows project assignments and related inventory for project-based locations*

### **To find empty permanent vs. temporary locations:**
```sql
LEFT JOIN ld_det ON loc_mstr.loc_site = ld_det.ld_site 
   AND loc_mstr.loc_loc = ld_det.ld_loc 
   AND ld_det.ld_qty_oh > 0
WHERE ld_det.ld_loc IS NULL  -- No current inventory
ORDER BY loc_mstr.loc_perm DESC, loc_mstr.loc_date
```
*Identifies empty locations, prioritizing permanent locations for space utilization*

### **To analyze consignment location usage:**
```sql
LEFT JOIN ld_det ON loc_mstr.loc_site = ld_det.ld_site 
   AND loc_mstr.loc_loc = ld_det.ld_loc
WHERE loc_mstr.loc_xfer_ownership = 'yes'
   AND (ld_det.ld_supp_consign_qty > 0 OR ld_det.ld_cust_consign_qty > 0)
```
*Shows locations designed for consignment inventory and their current usage*

### **To create location picking sequences:**
```sql
SELECT loc_site, loc_loc, loc_desc, loc_phys_addr,
       ROW_NUMBER() OVER (PARTITION BY loc_site 
                         ORDER BY loc_phys_addr, loc_loc) as pick_sequence
FROM loc_mstr 
WHERE EXISTS (
    SELECT 1 FROM ld_det 
    WHERE ld_det.ld_site = loc_mstr.loc_site 
      AND ld_det.ld_loc = loc_mstr.loc_loc 
      AND ld_det.ld_qty_oh > 0
)
```
*Creates optimized picking sequences based on physical address layout*

## Table Overview
- **Table Name**: loc_mstr
- **Description**: Location Master - Defines and maintains stocking locations within sites
- **Area**: MFG
- **Primary Purpose**: Master data for inventory storage locations including capacity, characteristics, and restrictions
- **Table Type**: Frozen (structure cannot be modified)

## Key Relationships
- Links to **si_mstr** (Site Master) via `loc_site` field with site validation
- Referenced by **ld_det** (Location Detail) for inventory storage tracking
- Links to inventory status master via `loc_status` field for status validation
- Project integration through `loc_project` field with project validation

## Field Definitions

### Key Identifiers

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **loc_loc** | Location | x(8) | **LOCATION CODE** - The unique identifier for this storage location (A-15-B, RECEIVING, SHIPPING, etc.). |
| **loc_site** | Site | x(8) | **FACILITY** - The site where this location exists. Validated through site validation system. |
| **loc_domain** | Domain | x(8) | **SECURITY BOUNDARY** - The business domain for this data. Mandatory field. |
| **oid_loc_mstr** | - | >>>>>>>>>>>>>>>>>>>>>>>>>>>9.9<<<<<<<< | **UNIQUE RECORD ID** - Unique application generated record identifier. Mandatory field with 10 decimal places. |

### Location Characteristics

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **loc_desc** | Description | x(24) | **HUMAN-READABLE NAME** - The descriptive name of the location (Cold Storage Zone A, Hazmat Area, etc.). |
| **loc_type** | Type | x(8) | **COMPATIBILITY CONTROL** - Defines which items may be stored here based on type matching (HAZMAT, COLD, BULK, etc.). Mandatory field. |
| **loc_phys_addr** | Physical Address | x(8) | **WAREHOUSE COORDINATES** - The physical address code for warehouse management and picking optimization. Mandatory field. |

### Capacity Management

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **loc_cap** | Capacity | >>>>,>>>,>>9.9<<<<<<<< | 10 | **MAXIMUM STORAGE** - The capacity limit of this location. Prevents overstocking when enforced. |
| **loc_cap_um** | Capacity UM | x(2) | - | **CAPACITY UNIT** - How capacity is measured (EA, FT3, LB, etc.). Must match stored items' units. |

### Control Settings

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **loc_perm** | Permanent | Perm | yes/no | **STRUCTURAL FLAG** - Keep location structure even when empty. Essential for organized warehouse layout. |
| **loc_single** | Single Item | Single!Item | yes/no | **SEGREGATION CONTROL** - Only one item type allowed per location. Critical for quality control and traceability. |
| **loc_status** | Inventory Status | Status | x(8) | **DEFAULT STATUS** - Automatic status applied to items received into this location (Available, Quarantine, etc.). |

### Date Tracking

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **loc_date** | Date Created | Created | 99/99/99 | **ESTABLISHMENT DATE** - When this location was created in the system. Tracks warehouse expansion history. |

### Project Accounting

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **loc_project** | Project | x(8) | **PROJECT ASSIGNMENT** - Links inventory in this location to specific projects for cost tracking and allocation. |

### Consignment Control

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **loc_xfer_ownership** | Transfer Ownership | Transfer!Ownership | yes/no | **CONSIGNMENT RULE** - Whether supplier consigned material must become owned before storage here. Critical for financial accuracy. |

### User Fields

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **loc_user1** | Ufld1 | x(8) | **CUSTOM FIELD 1** - User field #1 for company-specific location attributes. |
| **loc_user2** | Ufld2 | x(8) | **CUSTOM FIELD 2** - User field #2 for additional tracking needs. |

### System Fields

| Field Name | Format | Description |
|------------|--------|-------------|
| **loc__qad01** | yes/no | **SYSTEM RESERVED** - Not used, reserved for QAD use. Initial value "y". |
| **loc__qadc01** | x(8) | **QAD RESERVED** - QAD reserved field for future functionality. |
| **loc__qadc02** | x(4) | **QAD RESERVED** - QAD reserved field for system use. |

## Index Definitions

| Index Name | Type | Field Components | Description |
|------------|------|------------------|-------------|
| **loc_loc** | Primary, Unique | loc_domain, loc_site, loc_loc | **MAIN ACCESS** - Primary lookup by domain, site, and location code |
| **oid_loc_mstr** | Unique | oid_loc_mstr | **SYSTEM REFERENCE** - Unique record identifier for internal system use |

## Common Use Cases

### **Warehouse Setup & Organization**
- **"Set up new storage zones"** - Define locations with appropriate types, capacities, and restrictions
- **"Organize cold storage areas"** - Create type-restricted locations for temperature-controlled items
- **"Establish quality control areas"** - Set up single-item locations with quarantine status defaults
- **"Plan warehouse expansion"** - Design new location codes with proper physical address sequencing

### **Operational Control**
- **"Where can I store this hazmat item?"** - Query compatible locations by matching `loc_type` to item type
- **"Which locations are approaching capacity?"** - Monitor utilization vs. `loc_cap` limits
- **"Find empty permanent locations"** - Identify available space while maintaining warehouse structure
- **"Create optimized pick paths"** - Use `loc_phys_addr` to sequence locations for efficient picking

### **Quality & Compliance Management**
- **"Enforce single-item storage"** - Use `loc_single = yes` for items requiring segregation
- **"Set up quarantine areas"** - Define locations with quarantine status defaults
- **"Manage consignment areas"** - Control ownership transfer with `loc_xfer_ownership` settings
- **"Project-specific storage"** - Segregate inventory by project using `loc_project` assignments

### **Performance Analysis**
- **"Analyze location utilization"** - Compare actual inventory vs. defined capacities
- **"Review warehouse efficiency"** - Identify underutilized or overcrowded areas
- **"Optimize storage strategies"** - Balance between single-item and multi-item locations
- **"Plan capacity expansions"** - Use utilization data to justify new locations

## Business Rules

### **Location Integrity Rules**
- **Unique Location Codes**: Location codes must be unique within each site - no duplicates allowed
- **Mandatory Fields**: Location code, site, type, physical address, and domain are required
- **Site Validation**: All locations must belong to valid, active sites in the system
- **Type Consistency**: Location type must be compatible with items intended for storage

### **Capacity Control Rules**
- **Capacity Enforcement**: When defined, capacity limits prevent overstocking beyond `loc_cap`
- **Unit Matching**: Capacity unit of measure (`loc_cap_um`) should align with stored items
- **Zero Capacity Logic**: Locations with zero capacity are unlimited (administrative convenience)
- **Multi-Item Capacity**: Total quantity of all items cannot exceed single location capacity

### **Access & Compatibility Rules**
- **Type Restrictions**: Only items with matching `pt_loc_type` can be stored in type-restricted locations
- **Single Item Enforcement**: `loc_single = yes` prevents multiple different items in same location
- **Status Application**: Default status (`loc_status`) automatically applies to new receipts
- **Project Segregation**: Project-assigned locations maintain inventory separation for cost accounting

### **Operational Rules**
- **Permanent Structure**: `loc_perm = yes` maintains location records even when empty
- **Physical Address Logic**: Physical addresses should follow logical warehouse layout patterns
- **Consignment Ownership**: `loc_xfer_ownership` controls when consigned materials become owned inventory
- **Status Validation**: Default status must exist in inventory status master and be appropriate for location purpose

### **System Integration Rules**
- **Inventory Validation**: Locations with inventory cannot be deleted or significantly modified
- **Picking Integration**: Physical addresses drive picking sequence optimization
- **Project Integration**: Project codes must be valid in project master when specified
- **Capacity Monitoring**: System should warn when locations approach or exceed capacity limits

## Location Types & Controls

### **Physical Storage Types**
- **BULK**: High-capacity locations for bulk materials and large quantities
- **RACK**: Standard racking locations with defined positions and capacities
- **FLOOR**: Floor storage areas for items that cannot be racked
- **OUTDOOR**: External storage areas with weather considerations

### **Special Purpose Types**
- **HAZMAT**: Locations designed for hazardous materials with safety restrictions
- **COLD**: Temperature-controlled storage requiring special handling
- **CLEAN**: Clean room or controlled environment locations
- **QUARANTINE**: Quality control areas for inspection and testing

### **Operational Types**
- **RECEIVING**: Incoming material staging areas
- **SHIPPING**: Outbound staging and loading dock areas
- **PRODUCTION**: Work-in-process storage near manufacturing
- **SAMPLE**: Small quantities for testing and quality purposes

### **Control Mechanisms**
- **Type Matching**: System prevents incompatible items from being stored together
- **Capacity Limits**: Automatic prevention of overstocking when limits defined
- **Single Item Rules**: Quality control through item segregation
- **Status Defaults**: Automatic quality control through status assignment

## Configuration Options

### **Permanent vs. Temporary Locations**
- **Permanent Locations** (`loc_perm = yes`): Maintain structure for organized operations
- **Temporary Locations** (`loc_perm = no`): Remove when empty to reduce clutter
- **Best Practice**: Use permanent for fixed warehouse layout, temporary for special projects

### **Single vs. Multi-Item Storage**
- **Single Item** (`loc_single = yes`): Quality control, lot segregation, high-value items
- **Multi-Item** (`loc_single = no`): Efficient space utilization, bulk storage
- **Best Practice**: Single item for regulated industries, multi-item for efficient operations

### **Capacity Management Strategies**
- **Strict Capacity**: Define exact limits for automated enforcement
- **Advisory Capacity**: Set limits for warning without blocking
- **Unlimited Capacity**: Zero capacity for administrative locations
- **Best Practice**: Use capacity limits for high-value or regulated storage areas

### **Project-Based Storage**
- **Project Segregation**: Separate inventory by customer or internal project
- **Cost Allocation**: Automatic project cost assignment for inventory
- **Access Control**: Restrict access to project-specific inventory
- **Best Practice**: Use for job shops, custom manufacturing, or customer consignment

### **Consignment Management**
- **Ownership Transfer**: Control when consigned materials become owned
- **Financial Accuracy**: Maintain proper ownership accounting
- **Legal Compliance**: Meet consignment agreement requirements
- **Best Practice**: Use ownership transfer for automated financial transactions

This enhanced documentation transforms the loc_mstr table from a technical specification into a comprehensive warehouse management guide that shows how location master data drives efficient, compliant, and organized warehouse operations.