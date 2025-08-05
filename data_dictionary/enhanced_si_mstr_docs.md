# si_mstr - Site Master Table

## Business Purpose
This is your **organizational blueprint** - the master registry that defines every physical and logical location where your business operates. Each site represents a distinct business unit with its own operational capabilities, financial controls, inventory management rules, and regulatory requirements. Whether it's a manufacturing plant, distribution center, warehouse, or even a virtual connection point to suppliers, this table establishes the foundational rules that govern how each location operates within your enterprise.

Think of this as your **business geography control center**. Every transaction, every piece of inventory, every manufacturing operation, and every financial posting must belong to a site - and the site master defines the rules, accounts, cost structures, and operational parameters that control how that business activity is processed, recorded, and managed.

This table is the **multi-site enterprise foundation** that enables your organization to operate as a coordinated network of facilities while maintaining the flexibility to customize operations, costs, and controls for each location's unique requirements and regulatory environment.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Overview](#overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Basic Information](#basic-information)
  - [Site Type & Control](#site-type--control)
  - [Inventory Control](#inventory-control)
  - [Cost Settings](#cost-settings)
  - [General Ledger Accounts](#general-ledger-accounts)
  - [Special Locations](#special-locations)
  - [External Integration](#external-integration)
  - [Transfer & Ownership Control](#transfer--ownership-control)
  - [Regulatory & Compliance](#regulatory--compliance)
  - [User Fields](#user-fields)
  - [System Reserved Fields](#system-reserved-fields)
  - [System Fields](#system-fields)
- [Indexes](#indexes)
- [Key Relationships](#key-relationships)
- [Site Types](#site-types)
- [Business Rules](#business-rules)
- [Common Use Cases](#common-use-cases)
- [Integration Points](#integration-points)

## Key Relationships & Joins

### **To see complete inventory across all sites:**
```sql
JOIN in_mstr ON si_mstr.si_site = in_mstr.in_site
JOIN pt_mstr ON in_mstr.in_part = pt_mstr.pt_part
```
*Gets complete inventory visibility across all sites with item descriptions*

### **To analyze site performance and utilization:**
```sql
SELECT si_site, si_desc, si_type,
       COUNT(DISTINCT in_part) as unique_items,
       SUM(in_qty_oh) as total_inventory_qty,
       SUM(in_qty_oh * ic_mtl_cost) as total_inventory_value,
       COUNT(DISTINCT loc_loc) as location_count,
       COUNT(DISTINCT wo_nbr) as active_work_orders,
       COUNT(DISTINCT po_nbr) as active_purchase_orders
FROM si_mstr 
LEFT JOIN in_mstr ON si_mstr.si_site = in_mstr.in_site
LEFT JOIN ic_mstr ON in_mstr.in_part = ic_mstr.ic_part 
   AND in_mstr.in_site = ic_mstr.ic_site 
   AND in_mstr.in_cur_set = ic_mstr.ic_set
LEFT JOIN loc_mstr ON si_mstr.si_site = loc_mstr.loc_site
LEFT JOIN wo_mstr ON si_mstr.si_site = wo_mstr.wo_site
LEFT JOIN po_mstr ON si_mstr.si_site = po_mstr.po_site
GROUP BY si_site, si_desc, si_type
ORDER BY total_inventory_value DESC NULLS LAST
```
*Comprehensive site performance analysis with inventory, locations, and activity metrics*

### **To analyze inter-site transfer activity:**
```sql
SELECT from_site.si_site as from_site, from_site.si_desc as from_desc,
       to_site.si_site as to_site, to_site.si_desc as to_desc,
       COUNT(*) as transfer_count,
       SUM(tr_qty_chg) as total_qty_transferred,
       SUM(tr_qty_chg * ic_mtl_cost) as total_transfer_value,
       AVG(DATEDIFF(tr_date, tr_effdate)) as avg_transit_days
FROM tr_hist 
JOIN si_mstr from_site ON tr_hist.tr_site = from_site.si_site
JOIN si_mstr to_site ON tr_hist.tr_to_site = to_site.si_site
LEFT JOIN ic_mstr ON tr_hist.tr_part = ic_mstr.ic_part 
   AND tr_hist.tr_site = ic_mstr.ic_site
   AND from_site.si_cur_set = ic_mstr.ic_set
WHERE tr_type = 'TR-TR' 
   AND tr_date >= '2024-01-01'
GROUP BY from_site.si_site, from_site.si_desc, to_site.si_site, to_site.si_desc
ORDER BY total_transfer_value DESC
```
*Inter-site transfer analysis showing flow patterns and transit times*

### **To validate site cost set assignments:**
```sql
SELECT si_site, si_desc, si_cur_set, si_gl_set,
       COUNT(DISTINCT ic_part) as items_with_current_costs,
       COUNT(DISTINCT gc_part) as items_with_gl_costs,
       CASE 
           WHEN si_cur_set IS NULL THEN 'NO_CURRENT_COST_SET'
           WHEN si_gl_set IS NULL THEN 'NO_GL_COST_SET'
           WHEN si_cur_set = si_gl_set THEN 'SAME_COST_SETS'
           ELSE 'DIFFERENT_COST_SETS'
       END as cost_set_status
FROM si_mstr 
LEFT JOIN ic_mstr ON si_mstr.si_site = ic_mstr.ic_site 
   AND si_mstr.si_cur_set = ic_mstr.ic_set
LEFT JOIN ic_mstr gc_mstr ON si_mstr.si_site = gc_mstr.ic_site 
   AND si_mstr.si_gl_set = gc_mstr.ic_set
GROUP BY si_site, si_desc, si_cur_set, si_gl_set
ORDER BY cost_set_status, si_site
```
*Cost set assignment validation and coverage analysis*

### **To analyze goods in transit by site:**
```sql
SELECT origin.si_site as origin_site, origin.si_desc as origin_desc,
       dest.si_site as dest_site, dest.si_desc as dest_desc,
       COUNT(DISTINCT ld_part) as items_in_transit,
       SUM(ld_qty_oh) as total_git_qty,
       SUM(ld_qty_oh * ic_mtl_cost) as total_git_value,
       AVG(TODAY - ld_date) as avg_days_in_transit
FROM si_mstr origin
JOIN ld_det ON origin.si_git_location = ld_det.ld_loc 
   AND origin.si_site = ld_det.ld_site
JOIN si_mstr dest ON dest.si_site = ld_det.ld_ref  -- Assuming reference contains destination
LEFT JOIN ic_mstr ON ld_det.ld_part = ic_mstr.ic_part 
   AND ld_det.ld_site = ic_mstr.ic_site
   AND origin.si_cur_set = ic_mstr.ic_set
WHERE ld_det.ld_qty_oh > 0
GROUP BY origin.si_site, origin.si_desc, dest.si_site, dest.si_desc
ORDER BY total_git_value DESC
```
*Goods in transit analysis showing value and aging by site corridor*

### **To identify external integration points:**
```sql
WHERE si_ext_vd = 'yes' OR si_btb_vend IS NOT NULL
ORDER BY si_type, si_site
```
*Shows sites configured for external supplier integration and back-to-back processing*

### **To analyze site-specific inventory status usage:**
```sql
SELECT si_site, si_desc, si_status as default_status,
       ld_status, is_desc,
       COUNT(*) as location_details,
       SUM(ld_qty_oh) as total_qty,
       SUM(ld_qty_oh * ic_mtl_cost) as total_value
FROM si_mstr 
JOIN ld_det ON si_mstr.si_site = ld_det.ld_site
JOIN is_mstr ON ld_det.ld_status = is_mstr.is_status
LEFT JOIN ic_mstr ON ld_det.ld_part = ic_mstr.ic_part 
   AND ld_det.ld_site = ic_mstr.ic_site
   AND si_mstr.si_cur_set = ic_mstr.ic_set
WHERE ld_det.ld_qty_oh > 0
GROUP BY si_site, si_desc, si_status, ld_status, is_desc
ORDER BY si_site, total_value DESC
```
*Inventory status distribution analysis by site showing status usage patterns*

### **To analyze consignment ownership controls:**
```sql
SELECT si_site, si_desc, si_xfer_ownership,
       SUM(ld_supp_consign_qty) as supplier_consign_qty,
       SUM(ld_cust_consign_qty) as customer_consign_qty,
       SUM(ld_supp_consign_qty * ic_mtl_cost) as supplier_consign_value,
       SUM(ld_cust_consign_qty * ic_mtl_cost) as customer_consign_value
FROM si_mstr 
LEFT JOIN ld_det ON si_mstr.si_site = ld_det.ld_site
LEFT JOIN ic_mstr ON ld_det.ld_part = ic_mstr.ic_part 
   AND ld_det.ld_site = ic_mstr.ic_site
   AND si_mstr.si_cur_set = ic_mstr.ic_set
WHERE (ld_det.ld_supp_consign_qty > 0 OR ld_det.ld_cust_consign_qty > 0)
   OR si_mstr.si_xfer_ownership IS NOT NULL
GROUP BY si_site, si_desc, si_xfer_ownership
ORDER BY (supplier_consign_value + customer_consign_value) DESC NULLS LAST
```
*Consignment inventory analysis by site with ownership control settings*

### **To validate GL account assignments:**
```sql
SELECT si_site, si_desc,
       si_xfer_acct, si_xfer_cc, si_xfer_sub,
       si_git_acct, si_git_cc, si_git_sub,
       CASE 
           WHEN si_xfer_acct IS NULL THEN 'NO_TRANSFER_ACCOUNT'
           WHEN si_git_acct IS NULL THEN 'NO_GIT_ACCOUNT'
           WHEN si_xfer_cc IS NULL OR si_git_cc IS NULL THEN 'MISSING_COST_CENTER'
           ELSE 'COMPLETE'
       END as account_status
FROM si_mstr 
ORDER BY account_status, si_site
```
*General Ledger account assignment validation for inter-site transfers*

### **To analyze site capacity and location utilization:**
```sql
SELECT si_site, si_desc, si_auto_loc,
       COUNT(DISTINCT loc_loc) as total_locations,
       COUNT(DISTINCT CASE WHEN ld_qty_oh > 0 THEN ld_loc END) as occupied_locations,
       (COUNT(DISTINCT CASE WHEN ld_qty_oh > 0 THEN ld_loc END) / 
        NULLIF(COUNT(DISTINCT loc_loc), 0) * 100) as location_utilization_pct,
       SUM(loc_cap) as total_location_capacity,
       SUM(ld_qty_oh) as total_inventory_qty,
       (SUM(ld_qty_oh) / NULLIF(SUM(loc_cap), 0) * 100) as capacity_utilization_pct
FROM si_mstr 
LEFT JOIN loc_mstr ON si_mstr.si_site = loc_mstr.loc_site
LEFT JOIN ld_det ON loc_mstr.loc_site = ld_det.ld_site 
   AND loc_mstr.loc_loc = ld_det.ld_loc
GROUP BY si_site, si_desc, si_auto_loc
ORDER BY capacity_utilization_pct DESC NULLS LAST
```
*Site capacity analysis with location and space utilization metrics*

### **To track regulatory compliance by site:**
```sql
SELECT si_site, si_desc, si_decl, si_entity,
       COUNT(DISTINCT pt_origin) as countries_of_origin,
       COUNT(DISTINCT pt_tariff) as tariff_codes,
       COUNT(DISTINCT CASE WHEN pt_hazard IS NOT NULL THEN pt_part END) as hazmat_items,
       COUNT(DISTINCT CASE WHEN pt_dea = 'yes' THEN pt_part END) as dea_controlled_items
FROM si_mstr 
LEFT JOIN in_mstr ON si_mstr.si_site = in_mstr.in_site
LEFT JOIN pt_mstr ON in_mstr.in_part = pt_mstr.pt_part
GROUP BY si_site, si_desc, si_decl, si_entity
ORDER BY (hazmat_items + dea_controlled_items) DESC
```
*Regulatory compliance tracking by site with special handling requirements*

## Overview

**Table Name:** si_mstr  
**Description:** Site Master - Defines and maintains manufacturing/warehouse sites  
**Area:** MFG (Manufacturing)  
**Primary Purpose:** Master data for sites including operational parameters, accounting settings, and site characteristics

## Field Definitions

### Key Identifiers

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_domain** | character(8) | x(8) | **SECURITY BOUNDARY** - The business domain for this data, controlling access and data segregation |
| **si_site** | character(8) | x(8) | **LOCATION IDENTIFIER** - The unique code identifying this site within the domain |

### Basic Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_desc** | character(24) | x(24) | **SITE NAME** - Human-readable description of the site (North Plant, Main Warehouse, etc.) |
| **si_entity** | character(4) | x(4) | **LEGAL ENTITY** - The legal entity code for regulatory and financial reporting purposes |

### Site Type & Control

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_type** | logical | Primary/Connection | **OPERATIONAL SCOPE** - Primary sites have full capabilities, Connection sites are integration points |
| **si_canrun** | character(72) | x(72) | **ACCESS CONTROL** - Defines which user roles can perform operations at this site |

### Inventory Control

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_status** | character(8) | x(8) | **DEFAULT INVENTORY STATUS** - Automatic status assigned to new inventory receipts (Available, Quarantine, etc.) |
| **si_auto_loc** | logical | yes/no | **LOCATION AUTOMATION** - Whether system can automatically create new locations during transactions |

### Cost Settings

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_cur_set** | character(8) | x(8) | **OPERATIONAL COST SET** - Current cost set used for operational costing and planning at this site |
| **si_gl_set** | character(8) | x(8) | **FINANCIAL COST SET** - Cost set used for general ledger transactions and financial reporting |

### General Ledger Accounts

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_xfer_acct** | character(8) | x(8) | **TRANSFER VARIANCE ACCOUNT** - GL account for inter-site transfer variances and adjustments |
| **si_xfer_cc** | character(4) | x(4) | **TRANSFER COST CENTER** - Cost center for transfer variance account postings |
| **si_xfer_sub** | character(8) | x(8) | **TRANSFER SUB-ACCOUNT** - Sub-account detail for transfer variance postings |
| **si_git_acct** | character(8) | x(8) | **GOODS IN TRANSIT ACCOUNT** - GL account for inventory in transit between sites |
| **si_git_cc** | character(4) | x(4) | **GIT COST CENTER** - Cost center for goods in transit account postings |
| **si_git_sub** | character(8) | x(8) | **GIT SUB-ACCOUNT** - Sub-account detail for goods in transit postings |

### Special Locations

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_git_location** | character(8) | x(8) | **TRANSIT STAGING LOCATION** - Physical location code for goods in transit from purchase orders |

### External Integration

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_ext_vd** | logical | yes/no | **EXTERNAL SUPPLIER SITE** - Whether this site represents an external supplier location |
| **si_btb_vend** | character(8) | x(8) | **BACK-TO-BACK SUPPLIER** - Default supplier for back-to-back order processing at this site |

### Transfer & Ownership Control

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_xfer_ownership** | logical | yes/no | **CONSIGNMENT OWNERSHIP RULE** - Whether supplier consigned material must change ownership before storage |

### Regulatory & Compliance

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_decl** | character(8) | x(8) | **STATISTICAL DECLARANT** - Who makes Intrastat and Extrastat declarations for regulatory compliance |

### User Fields

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_user1** | character(8) | x(8) | **CUSTOM FIELD 1** - Organization-specific field for additional site attributes |
| **si_user2** | character(8) | x(8) | **CUSTOM FIELD 2** - Additional user-defined field for site-specific data |

### System Reserved Fields

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si__chr01** through **si__chr05** | character(8) | x(8) | **CUSTOM TEXT FIELDS** - User custom character fields #1-5 for additional attributes |
| **si__dec01**, **si__dec02** | decimal(10) | >>>>,>>>,>>9.99 | **CUSTOM NUMBER FIELDS** - User custom decimal fields for numeric site data |
| **si__dte01**, **si__dte02** | date | 99/99/99 | **CUSTOM DATE FIELDS** - User custom date fields for date-specific tracking |
| **si__log01** | logical | yes/no | **CUSTOM FLAG FIELD** - User custom logical field for boolean site attributes |

### System Fields

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **si_db** | character(8) | x(8) | **DOMAIN REFERENCE** - The domain where the site information is maintained |
| **oid_si_mstr** | decimal(10) | >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>9 | **UNIQUE RECORD ID** - System-generated unique identifier for database integrity |

## Indexes

| Index Name | Type | Fields | Description |
|------------|------|---------|-------------|
| **si_site** | Unique | si_domain, si_site | **PRIMARY ACCESS** - Ensures unique site codes within domain |
| **si_decl** | Non-unique | si_domain, si_decl | **REGULATORY QUERIES** - Fast access for declarant-based compliance reporting |
| **si_type** | Unique | si_domain, si_type, si_site | **TYPE-BASED ACCESS** - Efficient queries by site type (Primary vs Connection) |

## Key Relationships
- **in_mstr (Inventory Master)** - Referenced via `si_site` field for inventory site assignments
- **loc_mstr (Location Master)** - Referenced via `si_site` field for location site assignments
- **Inventory Status Master** - Linked via `si_status` field for default inventory status
- **sct_det (Cost Simulation Total Detail)** - Referenced via `si_site` field for site-specific costing

## Site Types

### Primary Sites
- **Full operational capabilities** - Can perform all manufacturing and inventory functions
- **Complete planning and scheduling** - Support full MRP and production planning
- **Manufacturing operations** - Handle production processes and work orders
- **Inventory management** - Full inventory control and transactions
- **Financial integration** - Complete GL integration with site-specific accounts

### Connection Sites
- **Limited operational scope** - Restricted functionality for specific purposes
- **Integration points** - Typically used for system interfaces and data exchange
- **External locations** - May represent supplier or customer locations
- **Data exchange** - Handle information flow between internal and external systems
- **Virtual sites** - Support system architecture without physical presence

## Business Rules

### **Site Identity Rules**
- **Unique Site Codes**: Site codes must be unique within each business domain
- **Site Type Control**: Primary sites have full capabilities, Connection sites are limited scope
- **Entity Assignment**: Sites must belong to valid legal entities for regulatory compliance

### **Inventory Control Rules**
- **Default Status Application**: Default inventory status applies to all new inventory receipts at the site
- **Automatic Location Control**: Auto location flag controls whether system can create locations automatically
- **Status Validation**: Default inventory status must exist in inventory status master

### **Financial Control Rules**
- **Cost Set Assignment**: Each site must have assigned current and GL cost sets for proper costing
- **Transfer Account Processing**: Transfer accounts handle financial postings for inter-site movements
- **GIT Account Management**: Goods in transit accounts manage in-transit inventory valuation between sites
- **Cost Center Validation**: All GL accounts must have valid cost centers assigned

### **Integration Rules**
- **External Site Integration**: External sites can represent supplier locations within the system
- **Back-to-Back Processing**: BTB supplier assignments enable automated supplier order processing
- **Role-Based Access Control**: Site roles control which users can perform operations at each site

### **Regulatory Compliance Rules**
- **Declarant Assignment**: Statistical declarants must be assigned for EU Intrastat/Extrastat reporting
- **Ownership Transfer Rules**: Consignment control determines when ownership changes for supplier material
- **Entity Compliance**: Legal entity assignments support regulatory and tax reporting requirements

## Common Use Cases

### **Multi-Site Operations Management**
- **"Set up new manufacturing facility"** - Configure operational parameters, accounts, and controls
- **"Manage inter-site transfers"** - Control goods in transit accounts and transfer processing
- **"Optimize site utilization"** - Analyze capacity, inventory levels, and operational efficiency
- **"Plan multi-site production"** - Support MRP and capacity planning across facility network

### **Financial Management & Control**
- **Site-Specific Costing** - Assign appropriate cost sets for operational and financial reporting
- **Transfer Accounting** - Configure GL accounts for proper inter-site transfer accounting
- **Cost Analysis** - Compare costs and performance across different manufacturing sites
- **Budget Management** - Track and control costs by individual site and facility

### **Inventory & Warehouse Management**
- **Inventory Status Control** - Set default inventory status and automatic location behavior
- **Location Management** - Control automatic location creation and warehouse organization
- **Consignment Operations** - Manage ownership transfer requirements for supplier consigned material
- **Quality Control** - Configure inspection processes and quality management by site

### **Regulatory Compliance & Integration**
- **Statistical Reporting** - Configure declarants for Intrastat and Extrastat compliance
- **External Integration** - Set up connections to supplier and customer systems
- **Role-Based Security** - Control user access and operations by site
- **Audit & Compliance** - Maintain regulatory compliance across multiple jurisdictions

## Integration Points

### **Operational Systems Integration**
- **Inventory Management** - Provides site context for all inventory transactions and balances
- **Manufacturing Operations** - Defines manufacturing sites for production planning and execution
- **Quality Management** - Supports quality control processes with site-specific configurations
- **Supply Chain** - Enables multi-site planning and inter-site transfer processes

### **Financial Systems Integration**
- **General Ledger** - Integrates with GL for site-specific account assignments and postings
- **Cost Management** - Links to costing systems for site-specific cost calculations and analysis
- **Transfer Accounting** - Manages financial aspects of inter-site material movements
- **Budgeting & Planning** - Supports site-based budgeting and financial planning processes

### **External Systems Integration**
- **Supplier Integration** - Facilitates connections with external supplier systems
- **Customer Systems** - Enables integration with customer ordering and delivery systems
- **Regulatory Systems** - Supports statistical declarations and compliance reporting
- **Planning Systems** - Feeds site information to MRP and advanced planning systems

### **Security & Access Control**
- **User Security** - Provides site-based access control for system operations
- **Role Management** - Controls which roles can operate at each site
- **Data Security** - Maintains domain-based data segregation and access control
- **Audit Trail** - Supports audit requirements with site-specific transaction tracking

