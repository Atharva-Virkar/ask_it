# pod_det (Purchase Order Detail)

## Business Purpose
This is where **procurement planning meets execution reality** - the detailed line items that specify exactly what you're buying, how much, when you need it, and at what price. While `po_mstr` establishes the legal and financial framework, `pod_det` contains the **specific business requirements**: the exact parts, quantities, delivery dates, quality specifications, and cost details that drive your supply chain operations.

Think of this as your **procurement execution blueprint**. Every line item represents a specific business need - whether it's raw materials for production, finished goods for resale, subcontracted services, or maintenance supplies. Each line tracks the complete lifecycle from "we need 1000 units of part ABC-123 by March 15th" to "we received 950 units on March 12th at $2.50 each."

This table is the **operational engine** that transforms high-level purchasing strategies into specific, measurable, trackable transactions. It's what enables your organization to control inventory levels, manage supplier performance, ensure quality compliance, track project costs, and maintain the detailed audit trail that proves you got what you ordered when you needed it.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Table Overview](#table-overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Item Information](#item-information)
  - [Quantity Management](#quantity-management)
  - [Unit of Measure](#unit-of-measure)
  - [Costs & Pricing](#costs--pricing)
  - [Date Management](#date-management)
  - [Line Control & Status](#line-control--status)
  - [Location & Storage](#location--storage)
  - [Work Order Integration](#work-order-integration)
  - [Accounting Information](#accounting-information)
  - [Requisition Links](#requisition-links)
  - [Blanket Orders & Releases](#blanket-orders--releases)
  - [Supplier Scheduling](#supplier-scheduling)
  - [Authorization Periods](#authorization-periods)
  - [Shipping & Lead Times](#shipping--lead-times)
  - [Supplier Communication](#supplier-communication)
  - [Quality Control](#quality-control)
  - [Lot Control](#lot-control)
  - [Tax Information](#tax-information)
  - [Consignment Management](#consignment-management)
  - [EAM Integration](#eam-integration)
  - [User & Custom Fields](#user--custom-fields)
  - [System & QAD Fields](#system--qad-fields)
- [Index Definitions](#index-definitions)
- [Common Use Cases](#common-use-cases)
- [Business Rules](#business-rules)

## Key Relationships & Joins

### **To get complete purchase order information:**
```sql
JOIN po_mstr ON pod_det.pod_nbr = po_mstr.po_nbr
JOIN ad_mstr ON po_mstr.po_vend = ad_mstr.ad_addr
```
*Gets order header details, supplier information, payment terms, and shipping instructions*

### **To get item master information:**
```sql
JOIN pt_mstr ON pod_det.pod_part = pt_mstr.pt_part
```
*Gets item description, product line, unit of measure, sourcing type, and standard costs*

### **To analyze purchase order performance and delivery:**
```sql
SELECT pod_part, pt_desc, pod_vend, ad_name,
       COUNT(*) as total_lines,
       SUM(pod_qty_ord) as total_ordered,
       SUM(pod_qty_rcvd) as total_received,
       SUM(pod_qty_ord - pod_qty_rcvd) as outstanding_qty,
       AVG(DATEDIFF(rct_date, pod_due_date)) as avg_delivery_variance,
       (SUM(pod_qty_rcvd) / SUM(pod_qty_ord) * 100) as fill_rate_pct
FROM pod_det 
JOIN po_mstr ON pod_det.pod_nbr = po_mstr.po_nbr
JOIN pt_mstr ON pod_det.pod_part = pt_mstr.pt_part
JOIN ad_mstr ON po_mstr.po_vend = ad_mstr.ad_addr
LEFT JOIN tr_hist ON pod_det.pod_part = tr_hist.tr_part 
   AND tr_hist.tr_type = 'RCT-PO'
   AND tr_hist.tr_ref = pod_det.pod_nbr
WHERE pod_due_date >= '2024-01-01'
GROUP BY pod_part, pt_desc, pod_vend, ad_name
ORDER BY total_ordered DESC
```
*Comprehensive supplier and item performance analysis*

### **To track receipt performance and variances:**
```sql
SELECT pod_nbr, pod_line, pod_part, pt_desc,
       pod_qty_ord, pod_qty_rcvd, 
       (pod_qty_ord - pod_qty_rcvd) as qty_variance,
       pod_pur_cost, pod_std_cost,
       (pod_pur_cost - pod_std_cost) as cost_variance,
       pod_due_date, pod_need,
       CASE 
           WHEN pod_qty_rcvd >= pod_qty_ord THEN 'COMPLETE'
           WHEN pod_qty_rcvd > 0 THEN 'PARTIAL'
           WHEN pod_due_date < TODAY THEN 'OVERDUE'
           ELSE 'PENDING'
       END as receipt_status
FROM pod_det 
JOIN pt_mstr ON pod_det.pod_part = pt_mstr.pt_part
WHERE pod_status != 'X' AND pod_qty_ord > pod_qty_rcvd
ORDER BY pod_due_date, pod_nbr, pod_line
```
*Receipt tracking with quantity and cost variance analysis*

### **To analyze blanket order utilization:**
```sql
SELECT pod_blanket, pod_contract,
       COUNT(*) as release_count,
       SUM(pod_qty_ord) as total_released_qty,
       SUM(pod_qty_rcvd) as total_received_qty,
       SUM(pod_qty_ord * pod_pur_cost) as total_released_value,
       AVG(pod_pur_cost) as avg_unit_cost,
       MIN(pod_due_date) as first_due_date,
       MAX(pod_due_date) as last_due_date
FROM pod_det 
WHERE pod_blanket IS NOT NULL
   AND pod_status != 'X'
GROUP BY pod_blanket, pod_contract
ORDER BY total_released_value DESC
```
*Blanket order consumption analysis for contract management*

### **To track project-based purchasing:**
```sql
SELECT pod_project, pj_desc,
       COUNT(*) as line_count,
       COUNT(DISTINCT pod_part) as unique_items,
       SUM(pod_qty_ord * pod_pur_cost) as total_cost,
       SUM(CASE WHEN pod_qty_rcvd >= pod_qty_ord THEN pod_qty_ord * pod_pur_cost ELSE 0 END) as received_cost,
       (SUM(CASE WHEN pod_qty_rcvd >= pod_qty_ord THEN 1 ELSE 0 END) / COUNT(*) * 100) as completion_pct
FROM pod_det 
JOIN pj_mstr ON pod_det.pod_project = pj_mstr.pj_project
WHERE pod_project IS NOT NULL AND pod_status != 'X'
GROUP BY pod_project, pj_desc
ORDER BY total_cost DESC
```
*Project cost tracking and completion analysis*

### **To identify quality control issues:**
```sql
WHERE pod_insp_rqd = 'yes' 
   AND pod_rctstat IN ('QUARANTINE', 'HOLD', 'INSPECT')
   AND pod_qty_rcvd > 0
   AND NOT EXISTS (
       SELECT 1 FROM ld_det 
       WHERE ld_part = pod_det.pod_part 
         AND ld_status = 'AVAILABLE'
         AND ld_qty_oh > 0
   )
```
*Identifies items requiring inspection that may be held up in quality control*

### **To analyze supplier scheduling performance:**
```sql
SELECT pod_nbr, pod_line, pod_part, pt_desc,
       pod_cum_qty, pod_cum_date,
       pod_ack_quantity, pod_ack_date,
       pod_firm_weeks, pod_firm_days,
       CASE 
           WHEN pod_ack_quantity != pod_qty_ord THEN 'QTY_VARIANCE'
           WHEN pod_ack_date != pod_due_date THEN 'DATE_VARIANCE'
           ELSE 'CONFIRMED'
       END as supplier_status
FROM pod_det 
JOIN pt_mstr ON pod_det.pod_part = pt_mstr.pt_part
WHERE pod_sched = 'yes' AND pod_status != 'X'
ORDER BY pod_due_date, pod_nbr, pod_line
```
*Supplier schedule acknowledgment analysis*

### **To track consignment aging issues:**
```sql
SELECT pod_nbr, pod_line, pod_part, pt_desc,
       pod_consignment, pod_max_aging_days,
       ld_date, (TODAY - ld_date) as days_aged,
       ld_supp_consign_qty,
       CASE 
           WHEN (TODAY - ld_date) > pod_max_aging_days THEN 'OVER_LIMIT'
           WHEN (TODAY - ld_date) > (pod_max_aging_days * 0.8) THEN 'WARNING'
           ELSE 'OK'
       END as aging_status
FROM pod_det 
JOIN ld_det ON pod_det.pod_part = ld_det.ld_part 
   AND pod_det.pod_site = ld_det.ld_site
WHERE pod_consignment = 'yes' 
   AND ld_supp_consign_qty > 0
   AND pod_max_aging_days > 0
ORDER BY days_aged DESC
```
*Consignment inventory aging analysis for payment triggers*

### **To analyze EAM maintenance purchasing:**
```sql
SELECT pod_equip, pod_system, pod_assy,
       COUNT(*) as purchase_count,
       SUM(pod_qty_ord * pod_pur_cost) as total_maintenance_cost,
       COUNT(DISTINCT pod_part) as unique_parts,
       AVG(DATEDIFF(pod_due_date, pod_ord_date)) as avg_leadtime
FROM pod_det 
JOIN po_mstr ON pod_det.pod_nbr = po_mstr.po_nbr
WHERE pod_sourcetype = 'EAM'
   AND pod_equip IS NOT NULL
GROUP BY pod_equip, pod_system, pod_assy
ORDER BY total_maintenance_cost DESC
```
*Equipment maintenance cost analysis by asset*

### **To track subcontract operations:**
```sql
SELECT pod_wo_lot, pod_op, pod_part, pt_desc,
       pod_type, pod_sub_type,
       SUM(pod_qty_ord) as total_subcontract_qty,
       SUM(pod_qty_rcvd) as total_completed_qty,
       SUM(pod_qty_ord * pod_pur_cost) as total_subcontract_cost,
       AVG(DATEDIFF(pod_sub_ship_date, pod_due_date)) as avg_turnaround
FROM pod_det 
JOIN pt_mstr ON pod_det.pod_part = pt_mstr.pt_part
WHERE pod_type = 'S' AND pod_wo_lot IS NOT NULL
GROUP BY pod_wo_lot, pod_op, pod_part, pt_desc, pod_type, pod_sub_type
ORDER BY total_subcontract_cost DESC
```
*Subcontract operation cost and performance analysis*

### **To identify cost variances and pricing issues:**
```sql
SELECT pod_part, pt_desc, pod_vend, ad_name,
       COUNT(*) as receipt_count,
       AVG(pod_pur_cost) as avg_purchase_cost,
       AVG(pod_std_cost) as avg_standard_cost,
       (AVG(pod_pur_cost) - AVG(pod_std_cost)) as avg_cost_variance,
       STDDEV(pod_pur_cost) as price_volatility,
       MIN(pod_pur_cost) as min_cost,
       MAX(pod_pur_cost) as max_cost
FROM pod_det 
JOIN pt_mstr ON pod_det.pod_part = pt_mstr.pt_part
JOIN po_mstr ON pod_det.pod_nbr = po_mstr.po_nbr
JOIN ad_mstr ON po_mstr.po_vend = ad_mstr.ad_addr
WHERE pod_qty_rcvd > 0 
   AND pod_ord_date >= '2024-01-01'
GROUP BY pod_part, pt_desc, pod_vend, ad_name
HAVING COUNT(*) > 5 AND STDDEV(pod_pur_cost) > 0
ORDER BY ABS(avg_cost_variance) DESC
```
*Cost variance and price volatility analysis for procurement optimization*

## Table Overview
- **Table Name**: pod_det
- **Description**: Purchase Order Detail - Line item details for purchase orders
- **Area**: MFG
- **Primary Purpose**: Maintains detailed line item information for purchase orders including quantities, costs, and delivery information
- **Table Type**: Frozen (structure cannot be modified)

## Key Relationships
- Links to **po_mstr** (Purchase Order Master) via `pod_nbr` field with validation
- Links to **pt_mstr** (Item Master) via `pod_part` field for item information
- Links to requisitions via `pod_req_nbr` and `pod_req_line` fields
- Site validation through `pod_site` and `pod_po_site` fields
- Project integration through `pod_project` field with validation
- Work order integration through `pod_wo_lot` and `pod_op` fields

## Field Definitions

### Key Identifiers

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_nbr** | Purchase Order | Order | x(8) | **ORDER REFERENCE** - Links to the purchase order header. Your legal document connection. Mandatory field. |
| **pod_line** | Line | Ln | >>9 | **LINE SEQUENCE** - Unique line number within the order. Organizes multiple items on single PO. |
| **pod_domain** | Domain | - | x(8) | **SECURITY BOUNDARY** - Business domain for access control and data segregation. Mandatory field. |
| **oid_pod_det** | - | - | >>>>>>>>>>>>>>>>>>>>>>>>>>>9.9<<<<<<<< | **UNIQUE RECORD ID** - System-generated unique identifier. Mandatory field. |

### Item Information

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **pod_part** | Item Number | x(18) | **WHAT WE'RE BUYING** - The specific item/product being purchased. Links to complete item master data. |
| **pod_desc** | Description | x(40) | **ITEM DESCRIPTION** - What the item is in human-readable terms. Can override standard description. |
| **pod_vpart** | Supplier Item | x(30) | **SUPPLIER'S PART NUMBER** - How the supplier identifies this item. Critical for ordering accuracy. |
| **pod_rev** | Item Revision | x(4) | **ENGINEERING VERSION** - Specific revision level required. Ensures you get the right version. |
| **pod_item_rev_date** | Item Revision Date | 99/99/99 | **REVISION TIMESTAMP** - When this revision was effective. Quality and engineering control. |

### Quantity Management

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **pod_qty_ord** | Qty Ordered | ->>,>>>,>>9.9<<<<<<<< | 10 | **BUSINESS REQUIREMENT** - How much we ordered. The starting point for all tracking. |
| **pod_qty_rcvd** | Qty Received | ->>,>>>,>>9.9<<<<<<<< | 10 | **ACTUAL DELIVERY** - How much we've actually received. Reality vs. plan tracking. |
| **pod_qty_rtnd** | Qty Returned | ->>,>>>,>>9.9<<<<<<<< | 10 | **RETURNS TO SUPPLIER** - Quantity returned due to quality issues or overages. |
| **pod_qty_chg** | Receipt Qty | ->>,>>>,>>9.9<<<<<<<< | 10 | **TRANSACTION PROCESSING** - Work field for current receipt transaction. |
| **pod_bo_chg** | Qty B/O | ->>,>>>,>>9.9<<<<<<<< | 10 | **BACKORDER TRACKING** - Quantity on backorder when supplier can't deliver full amount. |
| **pod_rel_qty** | Qty Released | ->>,>>>,>>9.9<<<<<<<< | 10 | **BLANKET ORDER RELEASES** - Quantity released against blanket purchase agreements. |
| **pod_ack_quantity** | Acknowledged Quantity | ->>,>>>,>>9.9<<<<<<<< | 10 | **SUPPLIER CONFIRMATION** - What supplier confirms they will actually ship. May differ from ordered. |

### Unit of Measure

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pod_um** | UM | - | x(2) | - | **ORDER UNIT** - How we're buying it (EA, LB, FT, etc.). Must match supplier capabilities. |
| **pod_um_conv** | UM Conversion | UM Conv | >>>>9.9999<<<< | 10 | **UNIT CONVERSION** - Converts order unit to stock unit. Critical for inventory accuracy. |
| **pod_rum** | UM | - | x(2) | - | **RECEIPT UNIT** - Temporary field for alternate receiving unit. Handles supplier packaging differences. |
| **pod_rum_conv** | UM Conversion | - | >>>>9.9999<<<< | 10 | **RECEIPT CONVERSION** - Converts receipt unit to ordered unit. Ensures accurate quantities. |

### Costs & Pricing

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **pod_pur_cost** | Purchase Cost | ->>>,>>>,>>9.99<<< | 10 | **NEGOTIATED PRICE** - Unit cost we're paying the supplier. The financial commitment. Password protected. |
| **pod_std_cost** | Std Cost | ->>>,>>>,>>9.99<<< | 10 | **STANDARD COST** - Our internal standard cost for comparison. Variance analysis baseline. |
| **pod_cost_chg** | Receipt Cost | ->>>,>>>,>>9.99<<< | 10 | **ACTUAL RECEIPT COST** - Actual unit cost for current receipt. May include freight allocation. |
| **pod_disc_pct** | Disc% | ->>9.99 | 10 | **NEGOTIATED DISCOUNT** - Percentage discount applied to this line. Supplier incentive tracking. |
| **pod_cst_up** | Update Current Cost | yes/no | - | **COST UPDATE FLAG** - Whether this receipt should update current standard costs. |
| **pod_fix_pr** | Fixed Price | yes/no | - | **PRICE PROTECTION** - Whether price is locked against automatic updates. Contract protection. |

### Date Management

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_due_date** | Due Date | Due | 99/99/99 | **SUPPLIER COMMITMENT** - When supplier promised delivery. Your planning baseline. |
| **pod_need** | Need Date | Need | 99/99/99 | **BUSINESS REQUIREMENT** - When you actually need the material. Drives urgency and expediting. |
| **pod_per_date** | Perform Date | Perform | 99/99/99 | **PERFORMANCE MEASUREMENT** - Date used for supplier performance evaluation. |
| **pod_ack_date** | Acknowledged Date | - | 99/99/99 | **SUPPLIER CONFIRMATION** - New delivery date supplier committed to. May differ from original due date. |
| **pod_orig_due_date** | Original Due Date | Org Due | 99/99/99 | **ORIGINAL COMMITMENT** - Initial due date before any changes. Tracks delivery changes. |

### Line Control & Status

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_status** | Status | St | x(1) | **LINE LIFECYCLE** - Current status: blank=OPEN, C=CLOSED, X=CANCELLED. Controls processing. |
| **pod_type** | Type | T | x(1) | **LINE CATEGORY** - S=Subcontract, M=Memo, blank=Inventory. Drives special processing. |
| **pod_insp_rqd** | Inspect Req | Insp | yes/no | **QUALITY GATE** - Whether incoming inspection is required before use. |
| **pod_taxable** | Taxable | Tax | yes/no | **TAX STATUS** - Whether this line is subject to tax. Financial compliance. |
| **pod_multi_due_dates** | Multi Due Dates | Multi!Due!Dates | yes/no | **DELIVERY FLEXIBILITY** - Whether line has multiple delivery schedules. |

### Location & Storage

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **pod_site** | Site | x(8) | **RECEIVING LOCATION** - Which facility will receive this material. Logistics control. |
| **pod_loc** | Location | x(8) | **STORAGE DESTINATION** - Specific location where material will be stored upon receipt. |
| **pod_serial** | Lot/Serial | x(18) | **SPECIFIC REQUIREMENTS** - Required lot/serial number if requesting specific inventory. |
| **pod_po_site** | PO Site | x(8) | **ORDERING SITE** - Which site placed this order. May differ from receiving site. |

### Work Order Integration

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_wo_lot** | Work Order ID | WO ID | x(8) | **SUBCONTRACT LINK** - Work order being subcontracted to supplier. |
| **pod_op** | Operation | Op | >>>>>9 | **SPECIFIC OPERATION** - Which operation in the work order is being subcontracted. |
| **pod_so_job** | Sales/Job | SO/Job | x(8) | **CUSTOMER JOB** - Links to customer order driving this purchase. |

### Accounting Information

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_acct** | Pur Acct | - | x(8) | **EXPENSE ACCOUNT** - GL account where cost will be posted. Financial control. |
| **pod_cc** | Cost Ctr | CC | x(4) | **COST CENTER** - Department/center charged for this purchase. Budget tracking. |
| **pod_sub** | Pur Sub-Acct | Sub-Acct | x(8) | **SUB-ACCOUNT** - Detailed GL sub-account for enhanced reporting. |
| **pod_project** | Project | - | x(8) | **PROJECT CODE** - Links to specific project for cost allocation and tracking. |

### Requisition Links

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_req_nbr** | Req | - | x(8) | **REQUISITION ORIGIN** - The requisition that generated this PO line. Audit trail. |
| **pod_req_line** | Req Line | Req Ln | >>9 | **REQUISITION LINE** - Specific line on the requisition. Links back to original request. |
| **pod_request** | Requested By | Req By | x(8) | **BUSINESS REQUESTOR** - Who originally requested this purchase. Budget responsibility. |
| **pod_approve** | Approved By | Approved | x(8) | **APPROVING AUTHORITY** - Who approved the original requisition. Audit trail. |

### Blanket Orders & Releases

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_blanket** | Blanket | - | x(8) | **MASTER AGREEMENT** - Parent blanket order number. Long-term contract reference. |
| **pod_blnkt_ln** | Blanket Line | Bl Ln | >>9 | **AGREEMENT LINE** - Specific line on the blanket order. Contract detail tracking. |
| **pod_rel_nbr** | Rel | - | >>9 | **RELEASE NUMBER** - Which release this is under the blanket. Sequential tracking. |
| **pod_contract** | Contract | - | x(8) | **CONTRACT REFERENCE** - External contract number. Legal document linkage. |

### Supplier Scheduling

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pod_sched** | Scheduled | - | yes/no | - | **SCHEDULE MANAGEMENT** - Whether this line uses supplier scheduling. Automated replenishment. |
| **pod_cum_qty** | Cum Received | - | ->>>>,>>>,>>9.9<<<<<<<< | 10 | **CUMULATIVE TRACKING** - Running total of quantities received. Supplier scorekeeping. |
| **pod_cum_date** | Cum Start | - | 99/99/99 | - | **TRACKING PERIOD** - Start date for cumulative quantity tracking. |
| **pod_firm_weeks** | Firm Weeks | - | >,>>9 | - | **COMMITMENT PERIOD** - Weeks where schedule changes aren't allowed. Supplier planning stability. |
| **pod_mrp_pct** | Supply Percent | - | >>9.99% | 10 | **PLANNING PERCENTAGE** - What percent of MRP requirements go to supplier schedule. |

### Quality Control

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **pod_grade** | Grade | - | x(2) | - | **QUALITY SPECIFICATION** - Required quality grade for receipt. Ensures correct quality. |
| **pod_expire** | Expire Date | Expire | 99/99/99 | - | **SHELF LIFE** - Expiration date for perishable items. FEFO compliance. |
| **pod_rctstat** | Receipt Status | Status | x(8) | - | **INCOMING STATUS** - Inventory status assigned upon receipt (Available, Quarantine, etc.). |
| **pod_assay** | Assay % | - | >>9.99% | 10 | **PURITY SPECIFICATION** - Required assay percentage for chemical/pharmaceutical items. |

### Consignment Management

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_consignment** | Consignment | - | yes/no | **OWNERSHIP MODEL** - Whether material is supplier-owned until consumed. Financial treatment. |
| **pod_max_aging_days** | Maximum Aging Days | Maximum!Aging Days | >>9 | **PAYMENT TRIGGER** - Days after which consigned material must be paid for. Contract terms. |

### EAM Integration

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_sourcetype** | Source Type | - | x(8) | **REQUEST SOURCE** - Origin of request (EAM, MRP, Manual). Drives processing rules. |
| **pod_equip** | Equip No | - | x(20) | **EQUIPMENT CODE** - Which equipment this purchase supports. Asset management. |
| **pod_wo_no** | WO No | - | >>>>>>>>9 | **MAINTENANCE ORDER** - EAM work order number. Links to maintenance planning. |
| **pod_dept** | Department | - | X(10) | **DEPARTMENT CODE** - Department requesting/using the material. Cost allocation. |

### User & Custom Fields

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **pod_user1** | Ufld1 | x(8) | - | **CUSTOM FIELD 1** - User-defined field for company-specific tracking. |
| **pod_user2** | Ufld2 | x(8) | - | **CUSTOM FIELD 2** - Additional user field for special attributes. |
| **pod_reason** | Reason | x(8) | - | **RETURN REASON** - Code indicating reason for return to vendor. Quality tracking. |
| **pod_cmtindx** | Comment Index | >>>>>>>9 | - | **DETAILED NOTES** - Pointer to extended comments. Special instructions storage. |

### System & QAD Fields

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **pod_ers_opt** | ERS Option | ERS!Opt | >9 | **EVALUATED RECEIPT** - Auto-voucher creation option. Streamlines AP processing. |
| **pod_pr_list** | Price List | List | x(8) | **PRICING SOURCE** - Price list used for this line. Contract compliance tracking. |
| **pod_dock** | Dock | - | x(8) | **RECEIVING DOCK** - Specific dock for delivery. Logistics coordination. |

## Index Definitions

| Index Name | Type | Field Components | Description |
|------------|------|------------------|-------------|
| **pod_nbrln** | Primary, Unique | pod_domain, pod_nbr, pod_line | **MAIN ACCESS** - Primary lookup by order and line |
| **pod_part** | Unique | pod_domain, pod_part, pod_nbr, pod_line | **ITEM-CENTRIC** - Find all orders for specific items |
| **pod_partdue** | Secondary | pod_domain, pod_part, pod_due_date | **DELIVERY PLANNING** - Items by due date for expediting |
| **pod_reqnbrline** | Secondary | pod_domain, pod_req_nbr, pod_req_line | **REQUISITION TRACKING** - Link back to original requests |
| **pod_project** | Secondary | pod_domain, pod_project, pod_pjs_line | **PROJECT COSTS** - All purchases for specific projects |
| **pod_wolot_op** | Secondary | pod_domain, pod_wo_lot, pod_op | **SUBCONTRACT TRACKING** - Work order operations |
| **oid_pod_det** | Unique | oid_pod_det | **SYSTEM REFERENCE** - Unique system identifier |

## Common Use Cases

### **Daily Procurement Operations**
- **"Track order receipts"** - Monitor `pod_qty_rcvd` vs `pod_qty_ord` for delivery performance
- **"Manage backorders"** - Track `pod_bo_chg` for supplier shortfalls and customer impact
- **"Process supplier acknowledgments"** - Handle `pod_ack_quantity` and `pod_ack_date` confirmations
- **"Expedite overdue orders"** - Identify lines where `pod_due_date < TODAY` and `pod_qty_rcvd < pod_qty_ord`

### **Financial Management & Cost Control**
- **Purchase Price Variance Analysis** - Compare `pod_pur_cost` vs `pod_std_cost` for budget variance
- **Project Cost Tracking** - Monitor spending by `pod_project` for budget control
- **Blanket Order Utilization** - Track releases against `pod_blanket` contracts
- **Cost Update Management** - Control when receipts update standard costs via `pod_cst_up`

### **Quality & Compliance Management**
- **Inspection Requirements** - Manage items with `pod_insp_rqd = yes` through quality gates
- **Grade Specifications** - Ensure receipt of correct quality via `pod_grade` matching
- **Expiration Management** - Track shelf life with `pod_expire` for FEFO compliance
- **Receipt Status Control** - Manage incoming inventory status via `pod_rctstat`

### **Supplier Performance Management**
- **Delivery Performance** - Compare `pod_ack_date` vs `pod_due_date` for on-time delivery
- **Quantity Accuracy** - Analyze `pod_ack_quantity` vs `pod_qty_ord` for supplier reliability
- **Schedule Compliance** - Monitor supplier schedule adherence via `pod_sched` and cumulative tracking
- **Cost Stability** - Track price variance and volatility by supplier and item

### **Manufacturing & Production Support**
- **Subcontract Management** - Track work order operations via `pod_wo_lot` and `pod_op`
- **MRP Integration** - Support production planning through scheduled supplier deliveries
- **Consignment Operations** - Manage supplier-owned inventory with aging controls
- **EAM Maintenance** - Support equipment maintenance through `pod_equip` and `pod_wo_no`

## Business Rules

### **Order Control Rules**
- **Line Validation**: Every line must reference a valid purchase order header in `po_mstr`
- **Status Management**: Line status operates independently - lines can be closed while order remains open
- **Quantity Integrity**: `pod_qty_rcvd` cannot exceed `pod_qty_ord` without proper authorization
- **Unit Conversion**: Conversion factors (`pod_um_conv`, `pod_rum_conv`) cannot equal zero

### **Financial Control Rules**
- **Cost Protection**: Purchase costs and discounts require password protection for changes
- **Price Locking**: Fixed price flag (`pod_fix_pr`) prevents automatic price updates
- **Standard Cost Updates**: `pod_cst_up` flag controls whether receipts update current costs
- **Project Validation**: Project codes must exist in project master when specified

### **Quality & Compliance Rules**
- **Inspection Control**: Items marked for inspection (`pod_insp_rqd = yes`) must complete quality process
- **Grade Matching**: Receipt grade must match specification unless variance is approved
- **Expiration Compliance**: Perishable items must have proper expiration date management
- **Status Enforcement**: Receipt status determines inventory availability and usage

### **Supplier Management Rules**
- **Acknowledgment Processing**: Supplier acknowledgments may modify quantities and dates within limits
- **Schedule Compliance**: Scheduled items follow firm fence and variance percentage rules
- **Cumulative Tracking**: Cumulative quantities must be maintained accurately for supplier schedules
- **Consignment Controls**: Consigned material follows special ownership and aging requirements

### **Manufacturing Integration Rules**
- **Subcontract Validation**: Subcontract lines must reference valid work orders and operations
- **Site Consistency**: Receiving site must be valid and accessible
- **Location Assignment**: Default receiving locations must exist and be appropriate for item type
- **Work Order Synchronization**: Subcontract operations must align with work order requirements

### **System Integration Rules**
- **Requisition Traceability**: Lines must maintain links back to originating requisitions
- **Blanket Order Control**: Releases must comply with blanket order terms and limits
- **EAM Requirements**: EAM-sourced lines must have complete equipment and work order references
- **Multi-Site Operations**: Cross-site orders must handle proper site validation and logistics

### **Audit & Documentation Rules**
- **Change Tracking**: All modifications must be logged with user ID and timestamp
- **Comment Management**: Detailed comments must be maintained for special instructions
- **Document Retention**: Purchase order lines must be retained per legal and regulatory requirements
- **Approval Trail**: Requisition approval chain must be maintained through the purchase process

