# po_mstr (Purchase Order Master)

## Business Purpose
This is your **procurement command center** - the master control document that drives all purchasing activities in your organization. Every time you need to buy something from the outside world, whether it's raw materials, finished goods, services, or equipment, it starts here with a purchase order header that establishes the legal, financial, and operational framework for that transaction.

Think of this as your **purchasing contract headquarters**. While `pod_det` tells you exactly what items and quantities you're buying, `po_mstr` establishes **who you're buying from, what payment terms you've agreed to, which currency you're using, where it should be shipped, and all the legal and financial controls** that govern the entire transaction.

This table is the **strategic purchasing foundation** that enables your organization to control costs, manage supplier relationships, ensure compliance, handle multiple currencies and tax jurisdictions, and maintain the audit trail that proves you bought what you needed, when you needed it, at the price you agreed to pay.

## Table of Contents
- [Business Purpose](#business-purpose)
- [Key Relationships & Joins](#key-relationships--joins)
- [Table Overview](#table-overview)
- [Field Definitions](#field-definitions)
  - [Key Identifiers](#key-identifiers)
  - [Supplier Information](#supplier-information)
  - [Order Dates](#order-dates)
  - [Order Control & Status](#order-control--status)
  - [Financial Terms & Currency](#financial-terms--currency)
  - [Charges & Discounts](#charges--discounts)
  - [Accounting Information](#accounting-information)
  - [Shipping & Logistics](#shipping--logistics)
  - [Order Management](#order-management)
  - [Blanket Orders & Contracts](#blanket-orders--contracts)
  - [Scheduling & Communication](#scheduling--communication)
  - [Consignment Management](#consignment-management)
  - [EDI & Transmission](#edi--transmission)
  - [Pricing & Lists](#pricing--lists)
  - [Tax Information](#tax-information)
  - [Order Totals](#order-totals)
  - [User & Custom Fields](#user--custom-fields)
  - [System & QAD Fields](#system--qad-fields)
- [Index Definitions](#index-definitions)
- [Common Use Cases](#common-use-cases)
- [Business Rules](#business-rules)

## Key Relationships & Joins

### **To see complete purchase order details with line items:**
```sql
JOIN pod_det ON po_mstr.po_nbr = pod_det.pod_nbr
JOIN pt_mstr ON pod_det.pod_part = pt_mstr.pt_part
```
*Gets complete PO with all line items, quantities, prices, and item descriptions*

### **To get supplier/vendor master information:**
```sql
JOIN ad_mstr ON po_mstr.po_vend = ad_mstr.ad_addr
```
*Gets supplier name, address, contact info, payment terms, and vendor attributes*

### **To analyze purchase order performance by supplier:**
```sql
SELECT po_vend, ad_name,
       COUNT(*) as total_orders,
       SUM(po_order_total) as total_value,
       AVG(DATEDIFF(pod_due_date, po_ord_date)) as avg_leadtime,
       COUNT(CASE WHEN po_stat = 'C' THEN 1 END) as closed_orders,
       COUNT(CASE WHEN po_stat = 'X' THEN 1 END) as cancelled_orders
FROM po_mstr 
JOIN ad_mstr ON po_mstr.po_vend = ad_mstr.ad_addr
LEFT JOIN pod_det ON po_mstr.po_nbr = pod_det.pod_nbr
WHERE po_ord_date >= '2024-01-01'
GROUP BY po_vend, ad_name
ORDER BY total_value DESC
```
*Comprehensive supplier performance analysis with metrics*

### **To track purchase order approval workflow:**
```sql
WHERE po_approval_status IN ('PENDING', 'APPROVED', 'REJECTED')
   AND po_ord_date >= (TODAY - 30)
ORDER BY po_approval_status, po_ord_date
```
*Shows orders in various approval stages for workflow management*

### **To analyze currency and exchange rate exposure:**
```sql
SELECT po_curr, 
       COUNT(*) as order_count,
       SUM(po_order_total) as foreign_currency_total,
       SUM(po_base_order_total) as base_currency_total,
       AVG(po_ex_rate) as avg_exchange_rate
FROM po_mstr 
WHERE po_curr != 'USD' 
   AND po_stat != 'X'
   AND po_ord_date >= '2024-01-01'
GROUP BY po_curr
ORDER BY foreign_currency_total DESC
```
*Foreign currency exposure analysis for risk management*

### **To track blanket order releases and consumption:**
```sql
SELECT po_blanket, po_contract,
       COUNT(*) as release_count,
       SUM(po_order_total) as released_value,
       po_est_value,
       (SUM(po_order_total) / NULLIF(po_est_value, 0) * 100) as consumption_pct
FROM po_mstr 
WHERE po_blanket IS NOT NULL
   AND po_release = 'yes'
GROUP BY po_blanket, po_contract, po_est_value
ORDER BY consumption_pct DESC
```
*Blanket order utilization analysis for contract management*

### **To identify consignment inventory aging issues:**
```sql
WHERE po_consignment = 'yes'
   AND po_max_aging_days > 0
   AND EXISTS (
       SELECT 1 FROM ld_det 
       WHERE ld_supp_consign_qty > 0 
         AND (TODAY - ld_date) > po_max_aging_days
   )
```
*Identifies consignment orders with aging inventory that may trigger payment*

### **To analyze purchase order cycle times:**
```sql
SELECT po_buyer, 
       AVG(DATEDIFF(po_ord_date, po_req_date)) as req_to_order_days,
       AVG(DATEDIFF(po_approval_date, po_ord_date)) as order_to_approval_days,
       AVG(DATEDIFF(pod_due_date, po_ord_date)) as order_to_due_days
FROM po_mstr 
JOIN pod_det ON po_mstr.po_nbr = pod_det.pod_nbr
WHERE po_ord_date >= '2024-01-01'
GROUP BY po_buyer
ORDER BY req_to_order_days DESC
```
*Procurement cycle time analysis by buyer for process improvement*

### **To track project-based purchasing:**
```sql
JOIN pj_mstr ON po_mstr.po_project = pj_mstr.pj_project
WHERE po_project IS NOT NULL
   AND po_stat != 'X'
```
*Shows project-specific purchasing for cost allocation and project management*

### **To identify tax compliance issues:**
```sql
WHERE po_taxable = 'yes' 
   AND (po_tax_env IS NULL OR po_taxc IS NULL)
   AND po_stat != 'X'
```
*Finds taxable orders missing required tax information for compliance*

### **To analyze freight and additional charges:**
```sql
SELECT po_vend, ad_name,
       COUNT(*) as order_count,
       SUM(po_order_total - po_frt - po_serv_chg - po_spec_chg) as net_material_cost,
       SUM(po_frt) as total_freight,
       SUM(po_serv_chg) as total_service_charges,
       SUM(po_spec_chg) as total_special_charges,
       (SUM(po_frt + po_serv_chg + po_spec_chg) / 
        NULLIF(SUM(po_order_total), 0) * 100) as additional_charge_pct
FROM po_mstr 
JOIN ad_mstr ON po_mstr.po_vend = ad_mstr.ad_addr
WHERE po_ord_date >= '2024-01-01' AND po_stat != 'X'
GROUP BY po_vend, ad_name
HAVING SUM(po_frt + po_serv_chg + po_spec_chg) > 0
ORDER BY additional_charge_pct DESC
```
*Analyzes total cost of ownership including freight and service charges*

### **To create supplier scorecards:**
```sql
SELECT po_vend, ad_name,
       COUNT(*) as total_orders,
       SUM(po_order_total) as total_spend,
       COUNT(CASE WHEN po_stat = 'C' THEN 1 END) / COUNT(*) * 100 as completion_rate,
       COUNT(CASE WHEN po_stat = 'X' THEN 1 END) / COUNT(*) * 100 as cancellation_rate,
       AVG(DATEDIFF(po_approval_date, po_ord_date)) as avg_approval_time,
       COUNT(CASE WHEN po_confirm = 'yes' THEN 1 END) as confirming_orders
FROM po_mstr 
JOIN ad_mstr ON po_mstr.po_vend = ad_mstr.ad_addr
WHERE po_ord_date >= '2024-01-01'
GROUP BY po_vend, ad_name
ORDER BY total_spend DESC
```
*Comprehensive supplier performance scorecard for vendor management*

## Table Overview
- **Table Name**: po_mstr
- **Description**: Purchase Order Master - Header information for purchase orders
- **Area**: MFG
- **Primary Purpose**: Maintains purchase order header data including supplier, terms, and order-level information
- **Table Type**: Frozen (structure cannot be modified)

## Key Relationships
- Links to **pod_det** (Purchase Order Detail) via `po_nbr` field for line item details
- Links to supplier/vendor master via `po_vend` field for supplier information
- Links to address master for ship-to (`po_ship`) and bill-to (`po_bill`) addresses
- Credit terms validation through `po_cr_terms` field
- Project integration through `po_project` field with validation
- Site validation through `po_site` field

## Field Definitions

### Key Identifiers

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **po_nbr** | Purchase Order | Order | x(8) | **ORDER NUMBER** - The unique identifier for this purchasing transaction. Your legal document reference. Mandatory field. |
| **po_domain** | Domain | - | x(8) | **SECURITY BOUNDARY** - The business domain for this data. Controls access and data segregation. Mandatory field. |
| **oid_po_mstr** | - | - | >>>>>>>>>>>>>>>>>>>>>>>>>>>9.9<<<<<<<< | **UNIQUE RECORD ID** - System-generated unique identifier. Mandatory field with 10 decimal places. |

### Supplier Information

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **po_vend** | Supplier | x(8) | **WHO WE'RE BUYING FROM** - The supplier/vendor address code. Links to all supplier master data and payment terms. |
| **po_ship** | Ship-To | x(8) | **WHERE TO DELIVER** - Our receiving location address code. Controls where supplier ships the goods. |
| **po_bill** | Bill-To | x(8) | **WHERE TO SEND INVOICE** - Our accounts payable address. Controls invoice destination and payment processing. |
| **po_contact** | Contact | x(24) | **SUPPLIER CONTACT** - Specific person at supplier responsible for this order. Your go-to for questions and issues. |

### Order Dates

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **po_ord_date** | Order Date | Date | 99/99/99 | **WHEN WE ORDERED** - Official order placement date. Legal start of contract terms. Password protected field. |
| **po_due_date** | Due Date | - | 99/99/99 | **WHEN WE NEED IT** - Default due date for all line items. Drives supplier expectations and our planning. |
| **po_rev_date** | Order Revision Date | Order Rev Date | 99/99/99 | **LAST CHANGE DATE** - When this PO was last modified. Critical for tracking contract changes. |
| **po_cls_date** | Close Date | Closed | 99/99/99 | **COMPLETION DATE** - When all activity on this order was completed. Marks end of contract lifecycle. |

### Order Control & Status

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **po_stat** | Status | St | x(2) | **ORDER LIFECYCLE** - Current status: blank=OPEN (active), C=CLOSED (complete), X=CANCELLED. Controls all processing. |
| **po_rev** | Order Revision | Order Rev | >>9 | **CHANGE ORDER NUMBER** - Tracks contract modifications. Legal requirement for purchase order changes. |
| **po_type** | Type | Tp | x(1) | **ORDER CATEGORY** - Purchase order type for classification and processing rules. |
| **po_site** | Site | - | x(8) | **REQUESTING LOCATION** - Which facility/site requested this purchase. Links to site master validation. |

### Financial Terms & Currency

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **po_cr_terms** | Credit Terms | Terms | x(8) | - | **PAYMENT AGREEMENT** - When and how we pay (Net 30, 2/10 Net 30, etc.). Must exist in credit terms master. |
| **po_curr** | Currency | Cur | x(3) | - | **TRANSACTION CURRENCY** - What currency we're paying in (USD, EUR, JPY, etc.). Password protected. |
| **po_ex_rate** | Exch Rate | - | >>>>,>>>,>>9.9<<<<<<<< | 10 | **CURRENCY CONVERSION** - Transaction currency to base currency rate. Critical for cost accuracy. |
| **po_ex_rate2** | Exch Rate 2 | - | >>>>,>>>,>>9.9<<<<<<<< | 10 | **REVERSE RATE** - Base currency to transaction currency. System calculation verification. |
| **po_ex_ratetype** | Rate Type | - | x(8) | - | **RATE SOURCE** - How exchange rate was determined (Daily, Fixed, Contract, etc.). |
| **po_fix_rate** | Fixed Rate | Fixed | yes/no | - | **RATE LOCK** - Whether exchange rate is locked against fluctuation. Risk management tool. |
| **po_ent_ex** | Exch Rate | - | >>,>>9.99999<<<<< | 10 | **ENTERED RATE** - Exchange rate as originally entered by user. Audit trail for rate changes. |

### Charges & Discounts

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **po_frt** | Freight | - | -z,zzz,zzz,zz9.99 | 10 | **SHIPPING COSTS** - Freight charges added to this order. Part of total cost of ownership. |
| **po_serv_chg** | Service Charge | Service | -z,zzz,zzz,zz9.99 | 10 | **SERVICE FEES** - Special service charges (handling, expediting, etc.). |
| **po_spec_chg** | Special Charge | Special | -z,zzz,zzz,zz9.99 | 10 | **MISCELLANEOUS COSTS** - Other charges not classified as freight or service. |
| **po_tax_pct** | Tax | - | ->9.99<% | 10 | **TAX RATE** - Percentage tax applied to taxable lines. Array field supporting multiple tax rates. |
| **po_disc_pct** | Disc % | - | ->9.99% | 10 | **DISCOUNT RATE** - Default discount percent for all lines. Negotiated supplier benefit. |
| **po_prepaid** | Amount Prepaid | Prepaid | ->,>>>,>>>,>>9.99 | 10 | **ADVANCE PAYMENT** - Amount paid in advance. Affects final payment calculation. |

### Accounting Information

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **po_ap_acct** | AP Acct | - | x(8) | **PAYABLES ACCOUNT** - GL account for accounts payable liability. Controls where cost posts. Password protected. |
| **po_ap_cc** | Cost Ctr | CC | x(4) | **COST CENTER** - Cost center for AP account allocation. Departmental cost tracking. Password protected. |
| **po_ap_sub** | AP Sub-Acct | Sub-Acct | x(8) | **SUB-ACCOUNT** - GL sub-account detail for AP posting. Enhanced financial reporting. Password protected. |
| **po_project** | Project | - | x(8) | **PROJECT CODE** - Links purchase to specific project for cost allocation and tracking. |

### Shipping & Logistics

| Field Name | Label | Format | Description |
|------------|-------|--------|-------------|
| **po_shipvia** | Ship Via | x(20) | **SHIPPING METHOD** - How supplier should ship (UPS Ground, Truck, Air, etc.). Controls logistics and timing. |
| **po_fob** | FOB | x(20) | **LIABILITY POINT** - Free-on-board location. Determines when ownership and liability transfer. |
| **po_partial** | Partial OK | yes/no | **PARTIAL SHIPMENTS** - Whether we accept partial deliveries. Affects supplier shipping decisions. |
| **po_translt_days** | Transport Days | >>9.99 | **SHIPPING TIME** - Expected transit time from supplier. Critical for delivery planning. |

### Order Management

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **po_buyer** | Buyer | - | x(8) | **PURCHASING AGENT** - Who's responsible for this order. Your contact for questions and changes. |
| **po_rmks** | Remarks | - | x(40) | **ORDER NOTES** - Special instructions or comments for this purchase. |
| **po_lang** | Language | - | x(2) | **DOCUMENT LANGUAGE** - Language for printed PO documents. International supplier support. |
| **po_print** | Print PO | Print | yes/no | **PRINT FLAG** - Whether to generate printed purchase order document. |
| **po_confirm** | Confirming | Confirm | yes/no | **TELEPHONE CONFIRMATION** - This order confirms a verbal/phone order. Legal documentation. |
| **po_cmtindx** | Comment Index | Comment | >>>>>>>9 | **DETAILED COMMENTS** - Pointer to extended comments. Links to detailed instructions. |

### Blanket Orders & Contracts

| Field Name | Label | Column Label | Format | Decimals | Description |
|------------|-------|--------------|--------|----------|-------------|
| **po_blanket** | Blanket Order | Blanket | x(8) | - | **MASTER AGREEMENT** - Parent blanket order number. Links to long-term purchasing contract. |
| **po_contract** | Contract | - | x(18) | - | **CONTRACT REFERENCE** - External contract number. Links to legal agreements. |
| **po_eff_strt** | Start Effective | Start Eff | 99/99/99 | - | **CONTRACT START** - When this agreement becomes active. |
| **po_eff_to** | End Effective | End Eff | 99/99/99 | - | **CONTRACT END** - When this agreement expires. |
| **po_est_value** | Est Value | Est Val | ->,>>>,>>9.99 | 10 | **CONTRACT VALUE** - Total estimated value of blanket agreement. Budget planning tool. |
| **po_rel_nbr** | Rel | - | >>9 | - | **RELEASE NUMBER** - Which release this is under the blanket order. |
| **po_release** | Release | Rel | yes/no | - | **RELEASE ACTIVE** - Whether this blanket order release is active. |

### Consignment Management

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **po_consignment** | Consignment | - | yes/no | **CONSIGNMENT ORDER** - Material owned by supplier until we use it. Special inventory treatment. |
| **po_max_aging_days** | Maximum Aging Days | Maximum!Aging Days | >>9 | **AGING LIMIT** - How long consigned material can sit before we must pay. Contract terms. |
| **po_consign_cost_point** | PO Cost Point | - | X(8) | **COST TIMING** - When PO cost is used for purchase price variance on consigned orders. |

### Tax Information

| Field Name | Label | Column Label | Format | Description |
|------------|-------|--------------|--------|-------------|
| **po_taxable** | Taxable | Tax | yes/no | **TAX STATUS** - Whether lines on this order are subject to tax. Compliance requirement. |
| **po_taxc** | Tax Class | TxC | x(3) | **TAX CLASSIFICATION** - VAT class, GST class, or tax exempt code depending on jurisdiction. |
| **po_tax_date** | Tax Date | - | 99/99/99 | **TAX RATE DATE** - Date for determining applicable tax rates. Important for rate changes. |
| **po_tax_env** | Tax Environment | Tax Env | x(16) | **TAX METHOD** - Taxation environment that determines calculation method. |
| **po_tax_usage** | Tax Usage | TaxUsage | x(8) | **USAGE-BASED TAX** - Tax classification based on how item will be used. |
| **po_tax_in** | Tax In | - | yes/no | **TAX INCLUSIVE** - Whether quoted prices include tax. Critical for cost calculation. |

### Order Totals

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **po_order_total** | Order Total | ->>>>,>>>,>>9.99< | 10 | **TRANSACTION TOTAL** - Complete order value in transaction currency. What we'll pay the supplier. |
| **po_base_order_total** | Base Order Total | ->>>>,>>>,>>9.99< | 10 | **BASE CURRENCY TOTAL** - Order value converted to company base currency. For financial reporting. |

### User & Custom Fields

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **po_user1** | Ufld1 | x(8) | - | **CUSTOM FIELD 1** - User-defined field for company-specific tracking. |
| **po_user2** | Ufld2 | x(8) | - | **CUSTOM FIELD 2** - Additional user field for custom attributes. |
| **po_user_id** | Entered By | x(8) | - | **ORDER CREATOR** - Who entered this order into the system. Audit trail. |
| **po_req_id** | Req By | x(8) | - | **REQUESTOR** - Who requested this purchase. Budget responsibility tracking. |
| **po_del_to** | Deliver To | x(4) | - | **DELIVERY DEPARTMENT** - Which department will receive the goods. |

### System & QAD Fields

| Field Name | Label | Format | Decimals | Description |
|------------|-------|--------|----------|-------------|
| **po_approval_status** | Approval Status | x(12) | - | **WORKFLOW STATUS** - Current approval state (PENDING, APPROVED, REJECTED). Mandatory field. |
| **po_approval_date** | Approval Date | 99/99/9999 | - | **APPROVAL TIMESTAMP** - When order was approved. Workflow audit trail. |
| **po_ack_status** | Acknowledge Status | x(2) | - | **SUPPLIER CONFIRMATION** - Has supplier acknowledged receipt and acceptance. |
| **po_trade_sale** | Trade Sales Contract | yes/no | - | **TRADE SALE FLAG** - Special handling for trade sale transactions. |
| **po_is_btb** | EMT PO | yes/no | - | **BACK-TO-BACK** - Order linked to customer sales order. Special processing required. |

## Index Definitions

| Index Name | Type | Field Components | Description |
|------------|------|------------------|-------------|
| **po_nbr** | Primary, Unique | po_domain, po_nbr | **MAIN ACCESS** - Primary lookup by domain and order number |
| **po_buyer** | Secondary | po_domain, po_buyer, po_vend, po_nbr | **BUYER WORKLOAD** - Orders by purchasing agent and supplier |
| **po_vend** | Secondary | po_domain, po_vend, po_nbr | **SUPPLIER ANALYSIS** - All orders for specific suppliers |
| **po_type** | Unique | po_domain, po_type, po_nbr | **TYPE CLASSIFICATION** - Orders by category/type |
| **po_eam_lines** | Secondary | po_domain, po_eam_lines, po_nbr | **ASSET MANAGEMENT** - EAM-related purchases |
| **oid_po_mstr** | Unique | oid_po_mstr | **SYSTEM REFERENCE** - Unique system identifier |

## Common Use Cases

### **Daily Procurement Operations**
- **"Create new purchase orders"** - Complete order setup with supplier, terms, and financial controls
- **"Track order status"** - Monitor orders through approval workflow and delivery cycles
- **"Manage supplier relationships"** - Analyze performance, spending, and contract compliance
- **"Control purchasing costs"** - Monitor pricing, discounts, freight, and total cost of ownership

### **Financial Management & Compliance**
- **Multi-Currency Operations** - Handle international purchasing with proper exchange rate controls
- **Tax Compliance** - Manage VAT, GST, and sales tax across jurisdictions
- **Budget Control** - Track spending by project, department, and cost center
- **Contract Management** - Handle blanket orders, releases, and long-term agreements

### **Strategic Procurement**
- **Supplier Performance Analysis** - Scorecards for delivery, quality, and cost performance  
- **Spend Analysis** - Category spending, supplier concentration, and cost trends
- **Contract Utilization** - Monitor blanket order consumption and contract effectiveness
- **Risk Management** - Currency exposure, supplier dependence, and compliance monitoring

### **Operational Efficiency**
- **Approval Workflow** - Electronic approval routing and status tracking
- **Consignment Management** - Handle supplier-owned inventory with aging controls
- **Project-Based Purchasing** - Cost allocation and project tracking
- **Integration Management** - EDI, EAM, and back-to-back order processing

## Business Rules

### **Order Control Rules**
- **Unique Order Numbers**: PO numbers must be unique within each domain - no duplicates allowed
- **Status Lifecycle**: Orders follow controlled progression: blank (Open) → C (Closed) or X (Cancelled)
- **Revision Control**: Changes increment `po_rev` and update `po_rev_date` for audit trail
- **Approval Workflow**: Orders require appropriate approval before processing based on `po_approval_status`

### **Financial Control Rules**
- **Currency Consistency**: All financial amounts must align with specified currency (`po_curr`)
- **Exchange Rate Management**: Rates must be current and properly sourced based on `po_ex_ratetype`
- **Credit Terms Validation**: Terms must exist in credit terms master or be blank
- **Tax Compliance**: Taxable orders must have proper tax classification and environment

### **Supplier & Address Rules**
- **Supplier Validation**: Vendor codes must exist in address master with active status
- **Address Validation**: Ship-to and bill-to addresses must be valid and accessible
- **Contact Management**: Supplier contacts should be current and authorized
- **Performance Tracking**: Supplier history affects future purchasing decisions

### **Contract & Agreement Rules**
- **Blanket Order Control**: Releases cannot exceed blanket order limits and effective dates
- **Contract Compliance**: Orders must comply with contract terms and pricing
- **Consignment Management**: Consigned material follows special ownership and aging rules
- **Project Allocation**: Project codes must be valid and have available budget

### **Operational Rules**
- **Site Validation**: Requesting sites must be valid and operational
- **Buyer Authorization**: Buyers must have appropriate purchasing authority limits
- **Document Control**: Print and transmission flags control communication with suppliers
- **Integration Requirements**: Back-to-back and EAM orders follow special processing rules

### **Audit & Compliance Rules**
- **Password Protection**: Financial fields require appropriate security clearance
- **Audit Trail**: All changes must be tracked with user ID and timestamp
- **Document Retention**: Orders and revisions must be retained per legal requirements
- **Regulatory Compliance**: International orders must meet trade and tax regulations

This enhanced documentation transforms the po_mstr table from a technical specification into a comprehensive procurement management guide that shows how purchase order headers drive strategic purchasing, financial control, supplier relationships, and regulatory compliance.