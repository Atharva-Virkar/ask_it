# sct_det - Cost Simulation Total Detail Table

## Business Purpose
This is your **cost laboratory** - the analytical engine where you model, simulate, and perfect your product costs before they become reality. While other tables track what costs actually are, `sct_det` is where you explore what costs **could be** - testing different scenarios, modeling new materials, evaluating process changes, and ensuring your cost decisions are data-driven and strategically sound.

Think of this as your **financial crystal ball for manufacturing**. Every time you need to answer "What if we change suppliers?", "How would automation affect our costs?", "What should our new standard costs be?", or "Which site should manufacture this product?", this table provides the analytical framework to find accurate, detailed answers before you commit to expensive changes.

This table is the **strategic cost planning foundation** that enables your organization to optimize profitability, make informed sourcing decisions, set competitive prices, and maintain cost competitiveness. It's what transforms cost management from reactive accounting to proactive strategic advantage.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Overview](#overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Total Cost Summary](#total-cost-summary)
  - [This Level (TL) Costs](#this-level-tl-costs)
  - [Lower Level (LL) Costs](#lower-level-ll-costs)
  - [Additional Cost Information](#additional-cost-information)
  - [Control & Status Fields](#control--status-fields)
  - [Lot/Serial Information](#lotserial-information)
  - [User Fields](#user-fields)
  - [System Fields](#system-fields)
- [Indexes](#indexes)
- [Key Relationships](#key-relationships)
- [Cost Structure](#cost-structure)
- [Business Rules](#business-rules)
- [Common Use Cases](#common-use-cases)
- [Integration Points](#integration-points)

## Key Relationships & Joins

### **To get complete item information for cost simulation:**
```sql
JOIN pt_mstr ON sct_det.sct_part = pt_mstr.pt_part
JOIN pl_mstr ON pt_mstr.pt_prod_line = pl_mstr.pl_prod_line
```
*Gets item descriptions, product line details, and BOM relationships for cost context*

### **To compare multiple cost scenarios side by side:**
```sql
SELECT sct_part, pt_desc1,
       MAX(CASE WHEN sct_sim = 'STD' THEN sct_cst_tot END) as standard_cost,
       MAX(CASE WHEN sct_sim = 'CUR' THEN sct_cst_tot END) as current_cost,
       MAX(CASE WHEN sct_sim = 'NEW' THEN sct_cst_tot END) as proposed_cost,
       MAX(CASE WHEN sct_sim = 'BUD' THEN sct_cst_tot END) as budget_cost,
       (MAX(CASE WHEN sct_sim = 'NEW' THEN sct_cst_tot END) - 
        MAX(CASE WHEN sct_sim = 'STD' THEN sct_cst_tot END)) as cost_variance,
       (MAX(CASE WHEN sct_sim = 'NEW' THEN sct_cst_tot END) / 
        NULLIF(MAX(CASE WHEN sct_sim = 'STD' THEN sct_cst_tot END), 0) - 1) * 100 as variance_pct
FROM sct_det 
JOIN pt_mstr ON sct_det.sct_part = pt_mstr.pt_part
WHERE sct_sim IN ('STD', 'CUR', 'NEW', 'BUD')
   AND sct_site = 'MAIN'
GROUP BY sct_part, pt_desc1
HAVING COUNT(DISTINCT sct_sim) > 1
ORDER BY ABS(cost_variance) DESC
```
*Comprehensive cost scenario comparison with variance analysis*

### **To analyze cost structure and identify improvement opportunities:**
```sql
SELECT sct_part, pt_desc1, sct_sim,
       sct_cst_tot as total_cost,
       (sct_mtl_tl + sct_mtl_ll) as total_material,
       (sct_lbr_tl + sct_lbr_ll) as total_labor,
       (sct_bdn_tl + sct_bdn_ll) as total_burden,
       (sct_ovh_tl + sct_ovh_ll) as total_overhead,
       (sct_sub_tl + sct_sub_ll) as total_subcontract,
       ((sct_mtl_tl + sct_mtl_ll) / NULLIF(sct_cst_tot, 0) * 100) as material_pct,
       ((sct_lbr_tl + sct_lbr_ll) / NULLIF(sct_cst_tot, 0) * 100) as labor_pct,
       ((sct_bdn_tl + sct_bdn_ll) / NULLIF(sct_cst_tot, 0) * 100) as burden_pct
FROM sct_det 
JOIN pt_mstr ON sct_det.sct_part = pt_mstr.pt_part
WHERE sct_sim = 'STD' AND sct_cst_tot > 0
ORDER BY sct_cst_tot DESC
```
*Detailed cost structure analysis with cost element percentages*

### **To identify cost rollup issues and validate cost calculations:**
```sql
SELECT sct_part, pt_desc1, sct_sim, sct_site,
       sct_cst_tot as calculated_total,
       (sct_mtl_tl + sct_lbr_tl + sct_bdn_tl + sct_ovh_tl + sct_sub_tl +
        sct_mtl_ll + sct_lbr_ll + sct_bdn_ll + sct_ovh_ll + sct_sub_ll) as sum_of_elements,
       ABS(sct_cst_tot - (sct_mtl_tl + sct_lbr_tl + sct_bdn_tl + sct_ovh_tl + sct_sub_tl +
           sct_mtl_ll + sct_lbr_ll + sct_bdn_ll + sct_ovh_ll + sct_sub_ll)) as variance,
       sct_rollup, sct_cost_changed, sct_cst_date
FROM sct_det 
JOIN pt_mstr ON sct_det.sct_part = pt_mstr.pt_part
WHERE ABS(sct_cst_tot - (sct_mtl_tl + sct_lbr_tl + sct_bdn_tl + sct_ovh_tl + sct_sub_tl +
          sct_mtl_ll + sct_lbr_ll + sct_bdn_ll + sct_ovh_ll + sct_sub_ll)) > 0.01
ORDER BY variance DESC
```
*Cost calculation validation to identify rollup errors and inconsistencies*

### **To perform make vs buy analysis:**
```sql
SELECT sct_part, pt_desc1,
       internal_cost.sct_cst_tot as make_cost,
       pod_det.pod_pur_cost as buy_cost,
       (pod_det.pod_pur_cost - internal_cost.sct_cst_tot) as cost_difference,
       CASE 
           WHEN pod_det.pod_pur_cost < internal_cost.sct_cst_tot THEN 'BUY'
           ELSE 'MAKE'
       END as recommendation,
       ((pod_det.pod_pur_cost - internal_cost.sct_cst_tot) / 
        NULLIF(internal_cost.sct_cst_tot, 0) * 100) as savings_pct
FROM sct_det internal_cost
JOIN pt_mstr ON internal_cost.sct_part = pt_mstr.pt_part
LEFT JOIN pod_det ON internal_cost.sct_part = pod_det.pod_part
WHERE internal_cost.sct_sim = 'STD'
   AND pt_mstr.pt_pm_code = 'M'  -- Currently manufactured
   AND pod_det.pod_pur_cost IS NOT NULL
ORDER BY ABS(cost_difference) DESC
```
*Make vs buy decision analysis comparing internal costs to supplier quotes*

### **To analyze cost trends and identify inflation impacts:**
```sql
SELECT sct_part, pt_desc1, pt_prod_line,
       sct_sim, sct_cst_date,
       sct_cst_tot,
       LAG(sct_cst_tot) OVER (PARTITION BY sct_part ORDER BY sct_cst_date) as previous_cost,
       (sct_cst_tot - LAG(sct_cst_tot) OVER (PARTITION BY sct_part ORDER BY sct_cst_date)) as cost_change,
       ((sct_cst_tot / NULLIF(LAG(sct_cst_tot) OVER (PARTITION BY sct_part ORDER BY sct_cst_date), 0)) - 1) * 100 as inflation_pct
FROM sct_det 
JOIN pt_mstr ON sct_det.sct_part = pt_mstr.pt_part
JOIN pl_mstr ON pt_mstr.pt_prod_line = pl_mstr.pl_prod_line
WHERE sct_sim = 'STD' AND sct_cst_date >= '2024-01-01'
ORDER BY sct_part, sct_cst_date
```
*Cost trend analysis to track inflation and cost changes over time*

### **To compare costs across manufacturing sites:**
```sql
SELECT sct_part, pt_desc1, 
       site1.sct_cst_tot as site1_cost,
       site2.sct_cst_tot as site2_cost,
       site3.sct_cst_tot as site3_cost,
       LEAST(COALESCE(site1.sct_cst_tot, 999999), 
             COALESCE(site2.sct_cst_tot, 999999), 
             COALESCE(site3.sct_cst_tot, 999999)) as lowest_cost,
       CASE 
           WHEN site1.sct_cst_tot = LEAST(COALESCE(site1.sct_cst_tot, 999999), 
                                          COALESCE(site2.sct_cst_tot, 999999), 
                                          COALESCE(site3.sct_cst_tot, 999999)) THEN 'SITE1'
           WHEN site2.sct_cst_tot = LEAST(COALESCE(site1.sct_cst_tot, 999999), 
                                          COALESCE(site2.sct_cst_tot, 999999), 
                                          COALESCE(site3.sct_cst_tot, 999999)) THEN 'SITE2'
           ELSE 'SITE3'
       END as optimal_site
FROM pt_mstr 
LEFT JOIN sct_det site1 ON pt_mstr.pt_part = site1.sct_part 
   AND site1.sct_site = 'SITE1' AND site1.sct_sim = 'STD'
LEFT JOIN sct_det site2 ON pt_mstr.pt_part = site2.sct_part 
   AND site2.sct_site = 'SITE2' AND site2.sct_sim = 'STD'
LEFT JOIN sct_det site3 ON pt_mstr.pt_part = site3.sct_part 
   AND site3.sct_site = 'SITE3' AND site3.sct_sim = 'STD'
WHERE pt_mstr.pt_pm_code = 'M'
ORDER BY (GREATEST(COALESCE(site1.sct_cst_tot, 0), 
                   COALESCE(site2.sct_cst_tot, 0), 
                   COALESCE(site3.sct_cst_tot, 0)) - 
          LEAST(COALESCE(site1.sct_cst_tot, 999999), 
                COALESCE(site2.sct_cst_tot, 999999), 
                COALESCE(site3.sct_cst_tot, 999999))) DESC
```
*Multi-site cost comparison to identify optimal manufacturing locations*

### **To analyze profitability by product line:**
```sql
SELECT pl_prod_line, pl_desc,
       COUNT(*) as item_count,
       AVG(sct_cst_tot) as avg_cost,
       AVG(pt_price) as avg_selling_price,
       AVG(pt_price - sct_cst_tot) as avg_gross_margin,
       (AVG(pt_price - sct_cst_tot) / NULLIF(AVG(pt_price), 0) * 100) as avg_margin_pct,
       SUM(in_qty_oh * sct_cst_tot) as inventory_value,
       SUM(in_qty_oh * (pt_price - sct_cst_tot)) as potential_margin_value
FROM sct_det 
JOIN pt_mstr ON sct_det.sct_part = pt_mstr.pt_part
JOIN pl_mstr ON pt_mstr.pt_prod_line = pl_mstr.pl_prod_line
LEFT JOIN in_mstr ON sct_det.sct_part = in_mstr.in_part 
   AND sct_det.sct_site = in_mstr.in_site
WHERE sct_sim = 'STD' AND pt_price > 0
GROUP BY pl_prod_line, pl_desc
ORDER BY avg_margin_pct DESC
```
*Product line profitability analysis with margin calculations*

### **To identify high-cost components for value engineering:**
```sql
SELECT parent.sct_part as parent_item, 
       parent_pt.pt_desc1 as parent_desc,
       component.sct_part as component_item,
       component_pt.pt_desc1 as component_desc,
       component.sct_cst_tot as component_cost,
       bom_det.bom_qty_per as quantity_per,
       (component.sct_cst_tot * bom_det.bom_qty_per) as extended_cost,
       ((component.sct_cst_tot * bom_det.bom_qty_per) / 
        NULLIF(parent.sct_cst_tot, 0) * 100) as pct_of_parent_cost
FROM sct_det parent
JOIN pt_mstr parent_pt ON parent.sct_part = parent_pt.pt_part
JOIN bom_det ON parent.sct_part = bom_det.bom_parent 
   AND parent.sct_site = bom_det.bom_site
JOIN sct_det component ON bom_det.bom_comp = component.sct_part 
   AND bom_det.bom_site = component.sct_site
   AND parent.sct_sim = component.sct_sim
JOIN pt_mstr component_pt ON component.sct_part = component_pt.pt_part
WHERE parent.sct_sim = 'STD'
   AND ((component.sct_cst_tot * bom_det.bom_qty_per) / 
        NULLIF(parent.sct_cst_tot, 0) * 100) > 10  -- Focus on components >10% of total cost
ORDER BY parent.sct_part, extended_cost DESC
```
*Value engineering analysis to identify high-cost components for optimization*

### **To track cost simulation progress and readiness:**
```sql
SELECT sct_sim, si_desc,
       COUNT(*) as total_items,
       COUNT(CASE WHEN sct_rollup = 'yes' THEN 1 END) as items_ready_for_rollup,
       COUNT(CASE WHEN sct_cost_changed = 'yes' THEN 1 END) as items_with_changes,
       MAX(sct_cst_date) as last_update_date,
       (COUNT(CASE WHEN sct_rollup = 'yes' THEN 1 END) / COUNT(*) * 100) as completion_pct
FROM sct_det 
JOIN si_mstr ON sct_det.sct_site = si_mstr.si_site
WHERE sct_sim IN ('NEW', 'BUD', 'SIM')
GROUP BY sct_sim, si_desc
ORDER BY sct_sim, completion_pct DESC
```
*Cost simulation project status tracking and readiness assessment*

## Overview

**Table Name:** sct_det  
**Description:** Cost Simulation Total Detail - Stores detailed cost information for cost simulation and rollup calculations  
**Area:** MFG (Manufacturing)  
**Primary Purpose:** Maintains cost simulation data by item and site for cost analysis and planning

## Field Definitions

### Key Identifiers

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **sct_domain** | character(8) | x(8) | **SECURITY BOUNDARY** - The business domain for this data, controlling access and data segregation |
| **sct_sim** | character(8) | x(8) | **COST SCENARIO ID** - Defines the specific cost simulation scenario (STD, CUR, SIM, NEW, BUD, ACT) |
| **sct_part** | character(18) | x(18) | **ITEM IDENTIFIER** - Links to Item Master (pt_mstr) for the specific item being costed |
| **sct_site** | character(8) | x(8) | **MANUFACTURING LOCATION** - The site where this cost set applies, enabling site-specific costing |

### Total Cost Summary

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **sct_cst_tot** | decimal(10) | >>>>,>>>,>>9.99<<<< | **COMPLETE PRODUCT COST** - The total cost for this item, including all material, labor, burden, overhead, and subcontract costs from all levels |

### This Level (TL) Costs

Costs incurred directly at the current item level:

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **sct_mtl_tl** | decimal(10) | >>>>,>>>,>>9.99<<<< | **DIRECT MATERIAL COST** - Raw material and purchased component costs consumed directly by this item |
| **sct_lbr_tl** | decimal(10) | >>>>,>>>,>>9.99<<<< | **DIRECT LABOR COST** - Labor hours and rates for operations performed directly on this item |
| **sct_bdn_tl** | decimal(10) | >>>>,>>>,>>9.99<<<< | **MANUFACTURING BURDEN** - Factory overhead allocated to this item (utilities, supervision, maintenance) |
| **sct_ovh_tl** | decimal(10) | >>>>,>>>,>>9.99<<<< | **ADDITIONAL OVERHEAD** - Administrative and general overhead costs allocated to this item |
| **sct_sub_tl** | decimal(10) | >>>>,>>>,>>9.99<<<< | **SUBCONTRACT COST** - External processing and subcontracted operation costs for this item |

### Lower Level (LL) Costs

Accumulated costs from all component items used in this item:

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **sct_mtl_ll** | decimal(10) | >>>>,>>>,>>9.99<<<< | **COMPONENT MATERIAL COSTS** - Sum of all material costs from all components and sub-assemblies |
| **sct_lbr_ll** | decimal(10) | >>>>,>>>,>>9.99<<<< | **COMPONENT LABOR COSTS** - Sum of all labor costs from all components and sub-assemblies | 
| **sct_bdn_ll** | decimal(10) | >>>>,>>>,>>9.99<<<< | **COMPONENT BURDEN COSTS** - Sum of all burden costs from all components and sub-assemblies |
| **sct_ovh_ll** | decimal(10) | >>>>,>>>,>>9.99<<<< | **COMPONENT OVERHEAD COSTS** - Sum of all overhead costs from all components and sub-assemblies |
| **sct_sub_ll** | decimal(10) | >>>>,>>>,>>9.99<<<< | **COMPONENT SUBCONTRACT COSTS** - Sum of all subcontract costs from all components and sub-assemblies |

### Additional Cost Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **sct_nrv** | decimal(10) | >>>>,>>>,>>9.99<<<< | **NET REALIZABLE VALUE** - The final value of the product after all processing costs, used for profitability analysis |
| **sct_cst_date** | date | 99/99/99 | **COST CURRENCY DATE** - The last date this cost set was updated, indicating how current the cost data is |

### Control & Status Fields

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **sct_rollup** | logical | yes/no | **ROLLUP PARTICIPATION** - Whether this cost set should participate in cost rollup calculations |
| **sct_rollup_id** | character(18) | x(18) | **ROLLUP PROCESS ID** - The user ID of the process currently rolling up this record, prevents concurrent processing |
| **sct_cost_changed** | logical | yes/no | **CHANGE INDICATOR** - Flags when cost elements have been modified and may need recalculation |

### Lot/Serial Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **sct_serial** | character(18) | x(18) | **LOT/SERIAL SPECIFIC COSTS** - Enables cost tracking for specific lots or serial numbers when required |

### User Fields

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **sct_user1** | character(8) | x(8) | **CUSTOM FIELD 1** - Organization-specific field for additional cost attributes or classifications |
| **sct_user2** | character(8) | x(8) | **CUSTOM FIELD 2** - Additional user-defined field for company-specific cost tracking needs |

### System Fields

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **sct__qadc01** | character(8) | x(8) | **QAD SYSTEM FIELD** - Reserved for internal system use and future functionality |
| **oid_sct_det** | decimal(10) | >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>9 | **UNIQUE RECORD ID** - System-generated unique identifier for database integrity |

## Indexes

| Index Name | Type | Fields | Description |
|------------|------|---------|-------------|
| **sct_sim_pt_site** | Unique | sct_domain, sct_sim, sct_part, sct_site | **PRIMARY ACCESS** - Ensures unique cost scenarios by item and site |
| **sct_part_sim** | Non-unique | sct_domain, sct_part, sct_sim | **ITEM-CENTRIC** - Fast access to all cost scenarios for specific items |
| **sct_site_part** | Non-unique | sct_domain, sct_site, sct_part | **SITE-CENTRIC** - Efficient site-based cost analysis queries |
| **sct_site_sim** | Non-unique | sct_domain, sct_site, sct_sim | **SCENARIO ANALYSIS** - Site-wide cost scenario comparisons |

## Key Relationships
- **pt_mstr (Item Master)** - Linked via `sct_part` field for item information and BOM relationships
- **si_mstr (Site Master)** - Linked via `sct_site` field for site-specific costing
- **Cost Set Management** - Identified via `sct_sim` field for parallel costing scenarios

## Cost Structure

### Total Cost Calculation
```
sct_cst_tot = (sct_mtl_tl + sct_lbr_tl + sct_bdn_tl + sct_ovh_tl + sct_sub_tl) + 
              (sct_mtl_ll + sct_lbr_ll + sct_bdn_ll + sct_ovh_ll + sct_sub_ll)
```

### Cost Set Types (Common)
- **STD** - Standard Cost Set (official costs for financial reporting)
- **CUR** - Current Cost Set (latest actual costs)
- **SIM** - Simulation Cost Set (what-if scenarios)
- **NEW** - New/Proposed Cost Set (future standard costs)
- **BUD** - Budget Cost Set (planned/target costs)
- **ACT** - Actual Cost Set (historical actual costs)

## Business Rules

### **Data Integrity Rules**
- **Unique Combinations**: Each record represents a unique combination of domain, cost set, item, and site
- **Cost Set Hierarchy**: Different cost sets allow parallel costing scenarios without affecting current operations
- **Mathematical Integrity**: Total costs must equal the sum of all cost elements for data validation

### **Cost Calculation Rules**
- **Rollup Processing**: Lower level costs are calculated through BOM explosion and component cost accumulation
- **Site-Specific Costs**: Same item can have different costs at different sites based on local factors
- **Cost Element Separation**: Maintains separate tracking of material, labor, burden, overhead, and subcontract costs

### **Process Control Rules**
- **Rollup Control**: Rollup flag controls which records participate in cost calculations
- **Change Tracking**: System tracks when costs have been modified for impact analysis
- **Process Locking**: Rollup ID prevents concurrent processing and ensures data consistency

### **Business Logic Rules**
- **Net Realized Value**: Represents final value after all processing and overhead for profitability analysis
- **Lot/Serial Costs**: Support specific costing for lot/serial controlled items when required
- **Cost Currency**: Date tracking ensures cost data currency and enables trend analysis

## Common Use Cases

### **Strategic Cost Planning**
- **"Model new standard costs"** - Use SIM or NEW cost sets to test proposed cost changes
- **"Evaluate process improvements"** - Compare current vs proposed costs for automation or process changes
- **"Analyze supplier changes"** - Model cost impact of switching to different suppliers
- **"Optimize manufacturing locations"** - Compare costs across sites to determine optimal production locations

### **Operational Cost Management**
- **Cost Rollup Analysis** - Calculate total costs including all component costs through BOM explosion
- **Make vs Buy Decisions** - Compare internal manufacturing costs to supplier quotes
- **Value Engineering** - Identify high-cost components for redesign or substitution
- **Cost Variance Analysis** - Compare different cost sets to identify and explain variances

### **Financial Planning & Analysis**
- **Budget Preparation** - Develop cost budgets using BUD cost sets
- **Profitability Analysis** - Calculate net realized value and profit margins by product
- **Cost Trend Analysis** - Track cost changes over time using date-stamped cost updates
- **Product Pricing** - Use complete product costs for pricing decisions and margin analysis

### **Performance Management**
- **Cost Impact Assessment** - Evaluate impact of material or labor cost changes
- **Site Performance Comparison** - Compare manufacturing efficiency across different locations
- **Process Optimization** - Identify opportunities to reduce manufacturing costs
- **Supplier Performance** - Analyze cost trends and supplier impact on total product costs

## Integration Points

### **Planning Systems Integration**
- **Item Master (pt_mstr)** - Links to items for cost assignment and BOM relationships
- **Site Master (si_mstr)** - Enables site-specific costing and cost set assignments
- **BOM/Routing Data** - Used in cost rollup calculations to determine component costs

### **Financial Systems Integration**
- **Standard Costing** - Source and target for cost rollup processes and standard cost updates
- **Financial Reporting** - Provides cost data for management reporting and variance analysis
- **Budgeting Systems** - Supports budget preparation and cost planning processes

### **Operational Systems Integration**
- **Planning Systems** - Feeds cost data to MRP and production planning for decision making
- **Pricing Systems** - Supports product pricing and profitability analysis
- **Performance Management** - Enables cost-based performance measurement and improvement initiatives
