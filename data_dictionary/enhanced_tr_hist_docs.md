# tr_hist - Inventory Transaction History Table

## Business Purpose
This is your **complete business memory** - the immutable record of every single inventory movement that has ever occurred in your organization. Every receipt, issue, adjustment, transfer, scrap, and return creates a permanent audit trail that tells the complete story of how materials flow through your business. This isn't just data storage; it's your **forensic evidence system** that enables compliance, cost analysis, quality traceability, and operational intelligence.

Think of this as your **business DNA sequencer** - every transaction is a genetic marker that, when analyzed collectively, reveals patterns, trends, problems, and opportunities that drive strategic decisions. When auditors ask "prove it," when customers demand recalls, when management needs cost variance analysis, or when operations needs root cause analysis, this table provides the irrefutable evidence trail.

This table is the **foundational truth system** that enables your organization to maintain regulatory compliance, optimize costs, ensure quality, measure performance, and make data-driven decisions based on actual operational history rather than assumptions or estimates.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Overview](#overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Transaction Information](#transaction-information)
  - [Quantities](#quantities)
  - [Location Information](#location-information)
  - [Unit of Measure](#unit-of-measure)
  - [Order References](#order-references)
  - [Address & Contact Information](#address--contact-information)
  - [Lot/Serial Tracking](#lotserial-tracking)
  - [Quality Information](#quality-information)
  - [Cost Information](#cost-information)
  - [Currency Information](#currency-information)
  - [Performance Tracking](#performance-tracking)
  - [Sales Information](#sales-information)
  - [Reason & Comments](#reason--comments)
  - [Transfer Information](#transfer-information)
  - [Service & FSM Information](#service--fsm-information)
  - [Work Order Information](#work-order-information)
  - [Shipping Information](#shipping-information)
  - [Legal Documentation](#legal-documentation)
  - [Inter-Company](#inter-company)
  - [Day Code](#day-code)
  - [General Ledger (Legacy)](#general-ledger-legacy)
  - [User Fields](#user-fields)
  - [System Fields](#system-fields)
- [Indexes](#indexes)
- [Key Relationships](#key-relationships)
- [Transaction Types](#transaction-types)
- [Business Rules](#business-rules)
- [Common Use Cases](#common-use-cases)
- [Integration Points](#integration-points)

## Key Relationships & Joins

### **To get complete transaction details with item information:**
```sql
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
JOIN si_mstr ON tr_hist.tr_site = si_mstr.si_site
```
*Gets item descriptions, product lines, and site details for comprehensive transaction analysis*

### **To analyze inventory usage patterns and trends:**
```sql
SELECT tr_part, pt_desc1, pt_prod_line,
       tr_type,
       COUNT(*) as transaction_count,
       SUM(ABS(tr_qty_chg)) as total_activity,
       SUM(CASE WHEN tr_qty_chg > 0 THEN tr_qty_chg ELSE 0 END) as total_receipts,
       SUM(CASE WHEN tr_qty_chg < 0 THEN ABS(tr_qty_chg) ELSE 0 END) as total_issues,
       AVG(ABS(tr_qty_chg)) as avg_transaction_size,
       SUM(ABS(tr_qty_chg * tr_price)) as total_transaction_value
FROM tr_hist 
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
WHERE tr_effdate >= '2024-01-01'
GROUP BY tr_part, pt_desc1, pt_prod_line, tr_type
ORDER BY total_transaction_value DESC
```
*Comprehensive inventory activity analysis by item and transaction type*

### **To perform lot/serial traceability for recalls:**
```sql
-- Forward traceability: Where did this lot go?
SELECT 'FORWARD' as direction, tr_date, tr_type, tr_nbr, tr_addr, 
       tr_qty_chg, tr_site, tr_loc, tr_userid
FROM tr_hist 
WHERE tr_serial = 'LOT-RECALL-123'
   AND tr_qty_chg < 0  -- Outbound transactions

UNION ALL

-- Backward traceability: Where did this lot come from?
SELECT 'BACKWARD' as direction, tr_date, tr_type, tr_nbr, tr_addr,
       tr_qty_chg, tr_site, tr_loc, tr_userid
FROM tr_hist 
WHERE tr_serial = 'LOT-RECALL-123'
   AND tr_qty_chg > 0  -- Inbound transactions

ORDER BY tr_date, direction
```
*Complete lot traceability for quality recalls and compliance investigations*

### **To analyze supplier performance and delivery issues:**
```sql
SELECT tr_addr, ad_name, tr_part, pt_desc1,
       COUNT(*) as receipt_count,
       SUM(tr_qty_chg) as total_received,
       AVG(DATEDIFF(tr_date, tr_per_date)) as avg_delivery_variance,
       COUNT(CASE WHEN tr_date > tr_per_date THEN 1 END) as late_deliveries,
       (COUNT(CASE WHEN tr_date > tr_per_date THEN 1 END) / COUNT(*) * 100) as late_delivery_pct,
       AVG(tr_price) as avg_unit_cost,
       STDDEV(tr_price) as cost_volatility
FROM tr_hist 
JOIN ad_mstr ON tr_hist.tr_addr = ad_mstr.ad_addr
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
WHERE tr_type = 'RCT-PO'
   AND tr_effdate >= '2024-01-01'
GROUP BY tr_addr, ad_name, tr_part, pt_desc1
HAVING COUNT(*) > 5
ORDER BY late_delivery_pct DESC, cost_volatility DESC
```
*Supplier performance analysis with delivery and cost metrics*

### **To analyze cost variances and purchasing trends:**
```sql
SELECT tr_part, pt_desc1, 
       DATE_TRUNC('month', tr_effdate) as month,
       AVG(tr_price) as avg_price,
       AVG(tr_mtl_std) as avg_standard_cost,
       (AVG(tr_price) - AVG(tr_mtl_std)) as avg_variance,
       ((AVG(tr_price) - AVG(tr_mtl_std)) / NULLIF(AVG(tr_mtl_std), 0) * 100) as variance_pct,
       SUM(tr_qty_chg * (tr_price - tr_mtl_std)) as total_variance_impact
FROM tr_hist 
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
WHERE tr_type = 'RCT-PO'
   AND tr_effdate >= '2024-01-01'
   AND tr_price > 0 AND tr_mtl_std > 0
GROUP BY tr_part, pt_desc1, DATE_TRUNC('month', tr_effdate)
ORDER BY tr_part, month
```
*Purchase price variance analysis with monthly trending*

### **To track inter-site transfer patterns and efficiency:**
```sql
SELECT from_site.si_desc as from_site, to_site.si_desc as to_site,
       tr_part, pt_desc1,
       COUNT(*) as transfer_count,
       SUM(ABS(tr_qty_chg)) as total_qty_transferred,
       AVG(DATEDIFF(tr_date, tr_effdate)) as avg_processing_days,
       SUM(ABS(tr_qty_chg * (tr_mtl_std + tr_lbr_std + tr_bdn_std))) as total_transfer_value
FROM tr_hist 
JOIN si_mstr from_site ON tr_hist.tr_site = from_site.si_site
JOIN si_mstr to_site ON tr_hist.tr_ref_site = to_site.si_site
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
WHERE tr_type IN ('ISS-TR', 'RCT-TR')
   AND tr_effdate >= '2024-01-01'
GROUP BY from_site.si_desc, to_site.si_desc, tr_part, pt_desc1
ORDER BY total_transfer_value DESC
```
*Inter-site transfer analysis with value and efficiency metrics*

### **To analyze manufacturing efficiency and yield:**
```sql
SELECT tr_part, pt_desc1, tr_nbr as work_order,
       tr_wo_qty_ord as planned_quantity,
       tr_wo_qty_comp as completed_quantity,
       tr_wo_yield_pct as planned_yield,
       (tr_wo_qty_comp / NULLIF(tr_wo_qty_ord, 0) * 100) as actual_yield,
       ((tr_wo_qty_comp / NULLIF(tr_wo_qty_ord, 0) * 100) - tr_wo_yield_pct) as yield_variance,
       SUM(tr_qty_chg * (tr_mtl_std + tr_lbr_std + tr_bdn_std)) as total_production_cost
FROM tr_hist 
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
WHERE tr_type = 'RCT-WO'
   AND tr_effdate >= '2024-01-01'
   AND tr_wo_qty_ord > 0
GROUP BY tr_part, pt_desc1, tr_nbr, tr_wo_qty_ord, tr_wo_qty_comp, tr_wo_yield_pct
ORDER BY ABS(yield_variance) DESC
```
*Manufacturing yield analysis with planned vs actual performance*

### **To identify inventory accuracy issues and cycle count patterns:**
```sql
SELECT tr_part, pt_desc1, tr_site, si_desc,
       COUNT(*) as adjustment_count,
       SUM(tr_qty_chg) as net_adjustment,
       SUM(ABS(tr_qty_chg)) as total_adjustment_magnitude,
       AVG(ABS(tr_qty_chg)) as avg_adjustment_size,
       SUM(ABS(tr_qty_chg * tr_mtl_std)) as total_adjustment_value,
       MAX(tr_date) as last_adjustment_date
FROM tr_hist 
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
JOIN si_mstr ON tr_hist.tr_site = si_mstr.si_site
WHERE tr_type IN ('ADJ-CYC', 'ADJ-PHY', 'ADJ-STK')
   AND tr_effdate >= '2024-01-01'
GROUP BY tr_part, pt_desc1, tr_site, si_desc
HAVING COUNT(*) > 3 OR SUM(ABS(tr_qty_chg * tr_mtl_std)) > 1000
ORDER BY total_adjustment_value DESC
```
*Inventory accuracy analysis identifying high-adjustment items and locations*

### **To analyze quality issues and return patterns:**
```sql
SELECT tr_addr, ad_name, tr_part, pt_desc1, tr_rsn_code,
       COUNT(*) as return_count,
       SUM(ABS(tr_qty_chg)) as total_returned_qty,
       SUM(ABS(tr_qty_chg * tr_price)) as total_return_value,
       tr_status, tr_grade,
       STRING_AGG(DISTINCT tr_rmks, '; ') as return_reasons
FROM tr_hist 
JOIN ad_mstr ON tr_hist.tr_addr = ad_mstr.ad_addr
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
WHERE tr_type IN ('RTN-PO', 'RTN-SO', 'SCR')
   AND tr_effdate >= '2024-01-01'
GROUP BY tr_addr, ad_name, tr_part, pt_desc1, tr_rsn_code, tr_status, tr_grade
ORDER BY total_return_value DESC
```
*Quality analysis with return patterns and reason code analysis*

### **To track customer shipment and delivery performance:**
```sql
SELECT tr_addr, ad_name, tr_part, pt_desc1,
       COUNT(*) as shipment_count,
       SUM(ABS(tr_qty_chg)) as total_shipped,
       AVG(DATEDIFF(tr_ship_date, tr_promise_date)) as avg_delivery_variance,
       COUNT(CASE WHEN tr_ship_date > tr_promise_date THEN 1 END) as late_shipments,
       (COUNT(CASE WHEN tr_ship_date > tr_promise_date THEN 1 END) / COUNT(*) * 100) as late_shipment_pct,
       SUM(ABS(tr_qty_chg * tr_cprice)) as total_shipment_value
FROM tr_hist 
JOIN ad_mstr ON tr_hist.tr_addr = ad_mstr.ad_addr
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
WHERE tr_type = 'ISS-SO'
   AND tr_effdate >= '2024-01-01'
   AND tr_promise_date IS NOT NULL
GROUP BY tr_addr, ad_name, tr_part, pt_desc1
ORDER BY late_shipment_pct DESC, total_shipment_value DESC
```
*Customer delivery performance analysis with on-time shipment metrics*

### **To analyze inventory velocity and turnover by location:**
```sql
SELECT tr_site, si_desc, tr_loc, tr_part, pt_desc1,
       COUNT(*) as transaction_frequency,
       SUM(ABS(tr_qty_chg)) as total_activity,
       AVG(tr_begin_qoh) as avg_inventory_level,
       (SUM(ABS(tr_qty_chg)) / NULLIF(AVG(tr_begin_qoh), 0)) as turnover_ratio,
       MAX(tr_date) as last_activity_date,
       (TODAY - MAX(tr_date)) as days_since_last_activity
FROM tr_hist 
JOIN si_mstr ON tr_hist.tr_site = si_mstr.si_site
JOIN pt_mstr ON tr_hist.tr_part = pt_mstr.pt_part
WHERE tr_effdate >= '2024-01-01'
   AND tr_begin_qoh > 0
GROUP BY tr_site, si_desc, tr_loc, tr_part, pt_desc1
ORDER BY turnover_ratio DESC, days_since_last_activity ASC
```
*Inventory velocity analysis by location for optimization opportunities*

## Overview

**Table Name:** tr_hist  
**Description:** Inventory Transaction History - Complete audit trail of all inventory transactions  
**Area:** MFG (Manufacturing)  
**Primary Purpose:** Maintains detailed history of every inventory movement including quantities, costs, and related information

## Field Definitions

### Key Identifiers

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_trnbr** | int64 | >>>>>>>>9 | **UNIQUE TRANSACTION ID** - System-generated sequential number that uniquely identifies each inventory transaction |
| **tr_domain** | character(8) | x(8) | **SECURITY BOUNDARY** - Business domain for access control and data segregation |
| **tr_part** | character(18) | x(18) | **ITEM IDENTIFIER** - The specific item affected by this transaction, linking to complete item master data |
| **tr_site** | character(8) | x(8) | **LOCATION CONTEXT** - The site where this transaction occurred, providing geographical and operational context |

### Transaction Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_type** | character(8) | x(8) | **TRANSACTION CATEGORY** - Defines what happened: ISS=Issue, RCT=Receipt, ADJ=Adjustment, TFR=Transfer, etc. |
| **tr_date** | date | 99/99/99 | **WHEN IT HAPPENED** - The actual date when the physical transaction occurred |
| **tr_effdate** | date | 99/99/99 | **FINANCIAL EFFECTIVE DATE** - When the transaction impacts financial reporting (may differ from transaction date) |
| **tr_gl_date** | date | 99/99/99 | **ACCOUNTING DATE** - When the general ledger transaction was posted for financial reporting |
| **tr_time** | integer | ->>>,>>9 | **TIMESTAMP** - Time of day when transaction occurred for detailed audit trail |
| **tr_userid** | character(8) | x(8) | **WHO DID IT** - User who executed the transaction for accountability and audit |
| **tr_program** | character(12) | x(12) | **HOW IT HAPPENED** - System program that created the transaction for troubleshooting and analysis |

### Quantities

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_begin_qoh** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **BEFORE SNAPSHOT** - Inventory quantity before this transaction for balance verification |
| **tr_qty_req** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **PLANNED QUANTITY** - The quantity originally requested or planned for this transaction |
| **tr_qty_chg** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **ACTUAL IMPACT** - The real quantity change: positive for receipts, negative for issues |
| **tr_qty_short** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **SHORTAGE AMOUNT** - Quantity requested but not available, indicating supply issues |
| **tr_qty_cn_adj** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **CONSIGNMENT ADJUSTMENT** - Special adjustment for consigned material ownership changes |

### Location Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_loc** | character(8) | x(8) | **PHYSICAL LOCATION** - Specific warehouse location (bin, aisle, zone) where transaction occurred |
| **tr_loc_begin** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **LOCATION BEFORE** - Quantity at specific location before transaction for location-level tracking |
| **tr_qty_loc** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **LOCATION IMPACT** - Quantity change at this specific location for bin-level accuracy |

### Unit of Measure

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_um** | character(2) | x(2) | **MEASUREMENT UNIT** - How the quantity is measured (EA, LB, FT, etc.) for proper interpretation |

### Order References

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_nbr** | character(18) | x(18) | **SOURCE DOCUMENT** - Purchase order, sales order, or work order number that triggered this transaction |
| **tr_line** | integer | ->>9 | **DOCUMENT LINE** - Specific line number on the source document for detailed traceability |
| **tr_so_job** | character(8) | x(8) | **CUSTOMER JOB** - Sales order or job number for customer-driven transactions |
| **tr_lot** | character(8) | x(8) | **ORDER LOT** - Production lot or batch associated with the order |

### Address & Contact Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_addr** | character(8) | x(8) | **BUSINESS PARTNER** - Supplier, customer, or internal address involved in the transaction |
| **tr_ship_type** | character(1) | x(1) | **SHIPPING METHOD** - How material was shipped: D=Direct, M=Mail, etc. |

### Lot/Serial Tracking

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_serial** | character(18) | x(18) | **TRACEABILITY CODE** - Lot or serial number for complete forward/backward traceability |
| **tr_ref** | character(8) | x(8) | **CONTAINER REFERENCE** - Bin, skid, pallet, or container identifier for physical tracking |
| **tr_vend_lot** | character(18) | x(18) | **SUPPLIER LOT** - Original supplier's lot number for upstream traceability |
| **tr_vend_date** | date | 99/99/99 | **SUPPLIER PRODUCTION DATE** - When supplier manufactured this material |
| **tr_batch** | character(18) | x(18) | **BATCH NUMBER** - Production batch for process manufacturing traceability |

### Quality Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_status** | character(8) | x(8) | **QUALITY STATUS** - Inventory condition: Available, Quarantine, Hold, Rejected, etc. |
| **tr_grade** | character(2) | x(2) | **QUALITY GRADE** - Material grade or quality level for specification compliance |
| **tr_expire** | date | 99/99/99 | **EXPIRATION DATE** - When this material expires for FEFO and quality management |
| **tr_assay** | decimal(10) | ->>9.99% | **PURITY LEVEL** - Chemical assay percentage for pharmaceutical/chemical industries |
| **tr_rev** | character(4) | x(4) | **ENGINEERING REVISION** - Design revision level to ensure correct version |

### Cost Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_mtl_std** | decimal(10) | ->>>,>>>,>>9.99<<<< | **STANDARD MATERIAL COST** - Standard material cost per unit at time of transaction |
| **tr_lbr_std** | decimal(10) | ->>>,>>>,>>9.99<<<< | **STANDARD LABOR COST** - Standard labor cost per unit for manufactured items |
| **tr_bdn_std** | decimal(10) | ->>>,>>>,>>9.99<<<< | **STANDARD BURDEN COST** - Standard manufacturing overhead allocated per unit |
| **tr_sub_std** | decimal(10) | ->>>,>>>,>>9.99<<<< | **STANDARD SUBCONTRACT COST** - Standard external processing cost per unit |
| **tr_ovh_std** | decimal(10) | ->>>,>>>,>>9.99<<<< | **STANDARD OVERHEAD COST** - Standard administrative overhead per unit |
| **tr_price** | decimal(10) | ->>>,>>>,>>9.99<<<< | **ACTUAL TRANSACTION PRICE** - Real purchase cost or selling price for this transaction |
| **tr_cprice** | decimal(10) | ->>>,>>>,>>9.99<<<< | **CURRENCY PRICE** - Transaction price in original currency before conversion |
| **tr_gl_amt** | decimal(10) | ->>>,>>>,>>9.99 | **GENERAL LEDGER AMOUNT** - Total financial impact in base currency |
| **tr_gl_amt_sc** | decimal(10) | ->>>,>>>,>>9.99 | **STATUTORY CURRENCY AMOUNT** - GL amount in statutory reporting currency |

### Currency Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_curr** | character(3) | x(3) | **TRANSACTION CURRENCY** - Currency used in the original transaction (USD, EUR, JPY, etc.) |
| **tr_ex_rate** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **EXCHANGE RATE 1** - Transaction currency to base currency conversion rate |
| **tr_ex_rate2** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **EXCHANGE RATE 2** - Base currency to transaction currency conversion rate |
| **tr_ex_ratetype** | character(8) | x(8) | **RATE TYPE** - How exchange rate was determined (Daily, Fixed, Contract, etc.) |
| **tr_exru_seq** | integer | >>>>>>>>9 | **RATE SEQUENCE** - System sequence for exchange rate usage tracking |

### Performance Tracking

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_per_date** | date | 99/99/99 | **PERFORMANCE BASELINE** - Date used for measuring supplier delivery performance |
| **tr_last_date** | date | 99/99/99 | **PREVIOUS ACTIVITY** - Last transaction date before this one for activity analysis |
| **tr_promise_date** | date | 99/99/99 | **COMMITMENT DATE** - When delivery was promised to customer for on-time measurement |

### Sales Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_prod_line** | character(4) | x(4) | **PRODUCT CATEGORY** - Product line for sales analysis and P&L reporting |
| **tr_xslspsn1** | character(8) | x(8) | **PRIMARY SALESPERSON** - Main salesperson responsible for this transaction |
| **tr_xslspsn2** | character(8) | x(8) | **SECONDARY SALESPERSON** - Additional salesperson for commission tracking |
| **tr_slspsn** | character(8), extent 4 | x(8) | **SALES TEAM** - Up to 4 salespersons involved in this transaction |

### Reason & Comments

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_rmks** | character(10) | x(10) | **TRANSACTION NOTES** - User comments explaining the transaction purpose or issues |
| **tr_rsn_code** | character(8) | x(8) | **REASON CODE** - Standardized code explaining why transaction occurred (Return, Scrap, etc.) |
| **tr_msg** | integer | ->>9 | **SYSTEM MESSAGE** - System-generated code describing transaction processing result |
| **tr_fldchg_cmtindx** | integer | ->>>>>>9 | **CHANGE COMMENTS** - Link to detailed comments about field changes made |

### Transfer Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_ref_site** | character(8) | x(4) | **TRANSFER PARTNER** - Other site involved in inter-site transfers (from/to site) |
| **tr_ord_rev** | integer | ->>9 | **ORDER REVISION** - Order revision number (legacy field, not currently used) |

### Service & FSM Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_for** | character(18) | x(18) | **SERVICE PART** - Part number for service contracts and warranty transactions |
| **tr_fsm_type** | character(8) | x(8) | **FIELD SERVICE TYPE** - Type of field service management transaction |
| **tr_upd_isb** | logical | yes/no | **UPDATE INSTALLED BASE** - Whether to update installed base from this transaction |
| **tr_auto_install** | logical | yes/no | **AUTO INSTALLATION** - Whether item triggered automatic installation call |
| **tr_ca_int_type** | character(8) | x(8) | **WORK CODE** - Service work code that generated this transaction |
| **tr_covered_amt** | decimal(10) | ->>>,>>>,>>9.99<<<< | **WARRANTY COVERAGE** - Amount covered under service contract |
| **tr_fcg_code** | character(8) | x(8) | **CHARGE CODE** - Field service charge code that created this transaction |
| **tr_fsc_code** | character(8) | x(8) | **SERVICE CATEGORY** - Service category classification for FSM |
| **tr_sa_nbr** | character(8) | x(8) | **CONTRACT NUMBER** - Service agreement contract number |
| **tr_sv_code** | character(8) | x(8) | **CONTRACT TYPE** - Service contract type that created this transaction |
| **tr_eng_area** | character(18) | x(18) | **SERVICE AREA** - Geographic service area for field service management |
| **tr_sys_prod** | character(4) | x(4) | **SYSTEM PRODUCT LINE** - System product line for service classification |
| **tr_svc_type** | character(1) | x(1) | **SERVICE TYPE** - Warranty or contract type for FSM transactions |
| **tr_ca_opn_date** | date | 99/99/99 | **CALL OPEN DATE** - Date service call was opened if generated from call activity |
| **tr_eng_code** | character(8) | x(8) | **ENGINEER CODE** - Service engineer who issued this part |
| **tr_enduser** | character(8) | x(8) | **END USER** - Field service end user associated with this transaction |

### Work Order Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_wod_op** | integer | >>>>9 | **OPERATION NUMBER** - Specific manufacturing operation where component was used |
| **tr_wo_due_date** | date | 99/99/99 | **PRODUCTION DUE DATE** - When work order was scheduled for completion |
| **tr_wo_line** | character(8) | x(8) | **PRODUCTION LINE** - Manufacturing line where work order was processed |
| **tr_wo_qty_comp** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **COMPLETED QUANTITY** - Actual quantity completed on work order |
| **tr_wo_qty_ord** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **ORDERED QUANTITY** - Planned production quantity on work order |
| **tr_wo_yield_pct** | decimal(10) | ->>>,>>>,>>9.9<<<<<<<< | **EXPECTED YIELD** - Planned yield percentage for quality planning |

### Shipping Information

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_ship_inv_mov** | character(8) | x(8) | **SHIPMENT CODE** - Inventory movement code linking to shipping documentation |
| **tr_ship_date** | date | 99/99/99 | **ACTUAL SHIP DATE** - When material actually shipped for delivery tracking |
| **tr_ship_id** | character(20) | x(20) | **SHIPPER NUMBER** - Carrier tracking number for shipment traceability |

### Legal Documentation

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_doc_id** | character(24) | x(24) | **LEGAL DOCUMENT ID** - Reference to legal documents supporting this transaction |
| **oid_lgd_mstr** | decimal(10) | >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>9 | **LEGAL DOCUMENT LINK** - System link to detailed legal documentation |

### Inter-Company

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_intercompanyref** | decimal(10) | >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>9 | **INTER-COMPANY REFERENCE** - Link for transactions between related companies |
| **tr_pc_sequence** | int64 | >>>>>>>>9 | **PROCESSING SEQUENCE** - System sequence for processing control |

### Day Code

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_daycode** | character(8) | x(8) | **INTERNAL DAY CODE** - User-defined internal day classification for this item transaction |

### General Ledger (Legacy)

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_xdr_acct** | character(8) | x(8) | **LEGACY DEBIT ACCOUNT** - Historical GL account that was debited (no longer used) |
| **tr_xcr_acct** | character(8) | x(8) | **LEGACY CREDIT ACCOUNT** - Historical GL account that was credited (no longer used) |
| **tr_xdr_cc** | character(4) | x(4) | **LEGACY DEBIT COST CENTER** - Historical cost center for debit account (no longer used) |
| **tr_xcr_cc** | character(4) | x(4) | **LEGACY CREDIT COST CENTER** - Historical cost center for credit account (no longer used) |
| **tr_xcr_proj** | character(8) | x(8) | **LEGACY CREDIT PROJECT** - Historical project for credit side (no longer used) |
| **tr_xdr_proj** | character(8) | x(8) | **LEGACY DEBIT PROJECT** - Historical project for debit side (no longer used) |
| **tr_xgl_ref** | character(14) | x(14) | **LEGACY GL REFERENCE** - Historical system-generated GL reference (no longer used) |

### User Fields

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **tr_user1** | character(8) | x(8) | **CUSTOM FIELD 1** - Organization-specific field for additional transaction attributes |
| **tr_user2** | character(8) | x(8) | **CUSTOM FIELD 2** - Additional user-defined field for company-specific data |
| **tr__chr01** through **tr__chr15** | character(8) | x(8) | **CUSTOM TEXT FIELDS** - User custom character fields #1-15 for extended attributes |
| **tr__dte01** through **tr__dte05** | date | 99/99/99 | **CUSTOM DATE FIELDS** - User custom date fields #1-5 for date-specific tracking |
| **tr__dec01** through **tr__dec05** | decimal(10) | ->>>,>>>,>>9.99 | **CUSTOM NUMBER FIELDS** - User custom decimal fields #1-5 for numeric data |
| **tr__log01**, **tr__log02** | logical | yes/no | **CUSTOM FLAG FIELDS** - User custom logical fields #1-2 for boolean attributes |

### System Fields

| Field Name | Data Type | Format | Description |
|------------|-----------|---------|-------------|
| **oid_tr_hist** | decimal(10) | >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>9 | **UNIQUE RECORD ID** - System-generated unique identifier for database integrity |

## Indexes

| Index Name | Type | Fields | Description |
|------------|------|---------|-------------|
| **tr_trnbr** | Unique | tr_domain, tr_trnbr | **PRIMARY ACCESS** - Fast lookup by transaction number |
| **tr_date_trn** | Unique | tr_domain, tr_date, tr_trnbr | **DATE-BASED QUERIES** - Efficient date range analysis |
| **tr_part_eff** | Non-unique | tr_domain, tr_part, tr_effdate | **ITEM HISTORY** - All transactions for specific items |
| **tr_part_trn** | Non-unique | tr_domain, tr_part, tr_trnbr | **ITEM TRANSACTION TRACKING** - Item-based transaction queries |
| **tr_site_part_eff** | Non-unique | tr_domain, tr_site, tr_part, tr_effdate | **SITE-ITEM ANALYSIS** - Location-specific item history |
| **tr_part_site_type_eff** | Non-unique | tr_domain, tr_part, tr_site, tr_type, tr_effdate | **DETAILED ANALYSIS** - Composite index for complex queries |
| **tr_type** | Non-unique | tr_domain, tr_type, tr_effdate | **TRANSACTION TYPE ANALYSIS** - Analysis by transaction category |
| **tr_nbr_eff** | Non-unique | tr_domain, tr_nbr, tr_effdate | **ORDER TRACKING** - All transactions for specific orders |
| **tr_addr_eff** | Non-unique | tr_domain, tr_addr, tr_effdate | **SUPPLIER/CUSTOMER ANALYSIS** - Partner-specific transaction history |
| **tr_serial** | Non-unique | tr_domain, tr_serial | **LOT TRACEABILITY** - Fast lot/serial number searches for recalls |
| **tr_vend_lot** | Non-unique | tr_domain, tr_vend_lot | **SUPPLIER LOT TRACKING** - Fast supplier lot number searches |
| **tr_batch** | Non-unique | tr_domain, tr_batch | **BATCH TRACKING** - Batch number queries for process manufacturing |
| **tr_shipper** | Non-unique | tr_domain, tr_ship_inv_mov, tr_ship_id | **SHIPPING QUERIES** - Shipment and carrier tracking |

## Key Relationships
- **pt_mstr (Item Master)** - Linked via `tr_part` field for item information and specifications
- **si_mstr (Site Master)** - Linked via `tr_site` field for site-specific transaction processing
- **Order Systems** - Referenced via `tr_nbr` field for PO, SO, and WO number relationships
- **Location Master** - Connected via `tr_loc` field for location-specific inventory tracking
- **Address Master** - Linked via `tr_addr` field for supplier and customer information

## Transaction Types

### **Standard Transaction Types**
- **ISS** - Issues from inventory (outbound transactions)
  - ISS-SO: Issues to sales orders (customer shipments)
  - ISS-WO: Issues to work orders (manufacturing consumption)
  - ISS-TR: Issues for transfers (inter-site shipments)
- **RCT** - Receipts into inventory (inbound transactions)
  - RCT-PO: Receipts from purchase orders (supplier deliveries)
  - RCT-WO: Receipts from work orders (production completions)
  - RCT-TR: Receipts from transfers (inter-site receipts)
- **ADJ** - Inventory adjustments (corrections)
  - ADJ-CYC: Cycle count adjustments
  - ADJ-PHY: Physical inventory adjustments
  - ADJ-STK: Stock adjustments
- **TFR** - Transfers between locations/sites
- **RTN** - Returns to supplier or from customer
- **SCR** - Scrap transactions (material waste)

### **Specialized Transaction Types**
- **MFG** - Manufacturing-specific transactions
- **SHP** - Shipping and logistics transactions
- **CNS** - Consignment inventory transactions
- **QUA** - Quality control transactions
- **SVC** - Service and warranty transactions

## Business Rules

### **Transaction Integrity Rules**
- **Immutable Records**: Transaction records cannot be deleted, only corrected with reversing entries
- **Sequential Numbers**: Transaction numbers are system-generated and unique across all domains
- **Audit Trail**: Complete audit trail maintained with user ID, timestamp, and program identification
- **Balance Validation**: Beginning balances must match ending balances from previous transactions

### **Date Management Rules**
- **Effective Dates**: May differ from transaction dates for timing control and backdating capabilities
- **GL Integration**: GL dates control when transactions impact financial reporting periods
- **Performance Dates**: Separate dates for measuring supplier and operational performance
- **Chronological Integrity**: Effective dates must maintain logical sequence for analysis

### **Quantity Control Rules**
- **Signed Quantities**: Positive for receipts/increases, negative for issues/decreases
- **Unit Consistency**: All quantities must align with specified unit of measure
- **Beginning Balance**: System captures inventory levels before each transaction for verification
- **Shortage Tracking**: System records shortages when requested quantities cannot be fulfilled

### **Cost Tracking Rules**
- **Multi-Element Costing**: Separate tracking of material, labor, burden, overhead, and subcontract costs
- **Currency Support**: Full multi-currency support with exchange rate capture and conversion
- **Standard vs Actual**: Maintains both standard costs and actual transaction prices
- **Cost Variance**: Enables analysis of cost variances and price trends over time

### **Traceability Rules**
- **Lot/Serial Control**: Complete forward and backward traceability for quality and recalls
- **Supplier Lot Tracking**: Maintains original supplier lot numbers for upstream traceability
- **Container Tracking**: Tracks specific bins, pallets, and containers for physical management
- **Quality Tracking**: Maintains status, grade, and expiration information throughout lifecycle

## Common Use Cases

### **Regulatory Compliance & Auditing**
- **"Provide complete audit trail"** - Demonstrate every inventory movement for regulatory compliance
- **"Trace contaminated lots"** - Forward and backward traceability for product recalls
- **"Validate inventory balances"** - Reconcile physical counts with transaction history
- **"Support financial audits"** - Provide detailed transaction support for financial statements

### **Cost Analysis & Management**
- **Purchase Price Variance Analysis** - Compare actual costs to standard costs over time
- **Supplier Performance Measurement** - Analyze delivery performance, quality, and cost trends
- **Manufacturing Cost Analysis** - Track production costs and yields by work order
- **Product Profitability** - Analyze true costs including all transaction-level variances

### **Operational Intelligence**
- **Inventory Velocity Analysis** - Identify fast and slow-moving items by location
- **Usage Pattern Analysis** - Understand consumption patterns for demand planning
- **Supplier Relationship Management** - Evaluate supplier performance across multiple metrics
- **Quality Issue Investigation** - Root cause analysis using detailed transaction history

### **Strategic Decision Support**
- **Make vs Buy Analysis** - Compare internal production costs to purchase costs
- **Site Optimization** - Analyze inter-site transfer patterns and costs
- **Inventory Investment Optimization** - Identify excess, obsolete, and slow-moving inventory
- **Process Improvement** - Analyze transaction patterns to identify inefficiencies

### **Customer Service & Quality**
- **Customer Delivery Analysis** - Track on-time delivery performance and trends
- **Quality Incident Response** - Rapid identification and containment of quality issues
- **Warranty Analysis** - Track warranty costs and failure patterns
- **Customer-Specific Reporting** - Provide detailed transaction history for customer requirements

## Integration Points

### **Financial Systems Integration**
- **General Ledger Systems** - Feeds transaction data for inventory valuation and cost accounting
- **Cost Accounting** - Provides detailed cost history for standard cost updates and variance analysis
- **Accounts Payable** - Links purchase transactions to supplier payments and accruals
- **Revenue Recognition** - Supports revenue recognition with detailed shipment history

### **Operational Systems Integration**
- **Item Master (pt_mstr)** - Provides item specifications and attributes for transaction processing
- **Site Master (si_mstr)** - Supplies site operational parameters and accounting settings
- **Inventory Master (in_mstr)** - Updates current inventory balances based on transaction activity
- **Order Management** - Receives transaction triggers from PO, SO, and WO processing

### **Quality & Compliance Systems**
- **Quality Management** - Supports lot/serial tracking and quality control processes
- **Regulatory Systems** - Provides audit trail data for regulatory compliance reporting
- **Environmental Systems** - Tracks hazardous material movements and disposal
- **Traceability Systems** - Enables complete supply chain traceability for recalls

### **Planning & Analytics Systems**
- **MRP Systems** - Feeds consumption history for demand planning and forecasting
- **Advanced Planning** - Provides historical usage patterns for optimization algorithms
- **Business Intelligence** - Source data for operational dashboards and analytics
- **Performance Management** - Enables KPI calculation and trend analysis

### **External Systems Integration**
- **Supplier Systems** - Shares receipt and quality information with suppliers
- **Customer Systems** - Provides shipment and delivery information to customers
- **Carrier Systems** - Links shipment transactions to carrier tracking systems
- **Regulatory Systems** - Reports required transaction data for compliance

