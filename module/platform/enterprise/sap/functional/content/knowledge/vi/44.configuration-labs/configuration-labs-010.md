# Rà soát một sai lệch liên phân hệ từ triệu chứng đến nguyên nhân và đối chiếu sau sửa

## 1. Mục tiêu bài lab và tình huống xuyên phân hệ

**Triệu chứng tại khóa sổ:** báo cáo doanh thu bán thành phẩm của bộ phận kinh doanh không khớp với doanh thu trên SAP SD. Người dùng cho biết **billing đã post FI thành công**, khoản phải thu khách hàng và thuế đầu ra đều đúng, nhưng doanh thu lại được ghi vào **G/L doanh thu khác** thay vì **G/L bán thành phẩm trong nước**. Kết quả là một dòng báo cáo quản trị thiếu doanh thu, dòng khác dư doanh thu; tổng Nợ/Có của chứng từ FI vẫn cân.

Đây là bài lab của chương **Thực hành cấu hình** trong mô-đun **SAP_FUNCTIONAL**. Nhiệm vụ của SAP Functional là kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán xuyên phân hệ để tìm **sai lệch đầu tiên có thể chứng minh**. Bài chọn một quy trình **SD Sales → Delivery/PGI (MM) → Billing (SD) → FI-AR/FI-GL → CO/Margin Analysis**, thay vì sửa riêng dòng G/L không gắn nguồn.

**Mục tiêu đầu ra:** người học có thể:

1. Cố định phạm vi và tái hiện **một** sai lệch từ tài liệu nguồn đến nhật ký FI.
2. Lập bảng **expected vs actual** theo **G/L, Nợ/Có, amount, currency, profit center/segment, document reference**.
3. Phân biệt nguyên nhân thuộc **master data, pricing, SD revenue account determination, FI tax, MM valuation hay báo cáo**.
4. Chứng minh root cause bằng **Account Determination Analysis** và bản ghi cấu hình **VKOA** đang thực sự được truy cập.
5. Lập phương án sửa có phạm vi ảnh hưởng, phê duyệt, transport và rollback rõ ràng.
6. Chạy kiểm thử hồi quy bằng **chứng từ mới**, đánh giá chứng từ **đã post trước sửa** và lập biên bản đối chiếu sau sửa.
7. Chỉ kết luận **PASS** khi trạng thái, số liệu và luồng liên phân hệ phù hợp; không chỉ vì một dòng báo cáo đã trở về đúng số.

> **Nguyên tắc phòng ngừa:** đây là lab mô phỏng trên hệ thống học tập/QAS. Trong production không tự đổi `VKOA`, sửa bảng FI, hủy hóa đơn đã phát hành, tạo invoice thứ hai hoặc post FI thủ công để “ép” số báo cáo đúng. Cấu hình thay đổi không tự sửa lại các journal đã post. Cần có owner, change request và quyết định xử lý lịch sử riêng.

Các mã `C100`, `COA1`, `S100`, số chứng từ, tài khoản và thuế suất trong bài là **giả định đào tạo**, không phải delivered customizing hay quy định thuế có hiệu lực tại một quốc gia. Tên transaction SAP GUI minh họa phù hợp với SAP ERP/SAP S/4HANA on-premise/private edition; SAP S/4HANA Cloud dùng ứng dụng cấu hình/Fiori tương đương và có thể khác theo release.

## 2. Bản đồ quy trình và nơi lỗi có thể xuất hiện

```mermaid
flowchart TD
    SO["SD Sales Order: số lượng / pricing / account assignment"]
    DL["LE Delivery: plant, material, batch, picking"]
    PGI["MM Goods Issue: movement 601, stock / COGS"]
    BILL["SD Billing: net 60 triệu, VAT 6 triệu"]
    COND["SD Account Determination: condition PR00 → ERL, VKOA"]
    FI["FI-AR/GL: Dr AR 66, Cr Revenue 60, Cr VAT 6"]
    MARGIN["CO / Margin Analysis: revenue + COGS theo chiều phân tích"]
    EVID["Expected vs Actual / root cause / retest"]
    SO --> DL --> PGI
    DL --> BILL --> COND --> FI --> MARGIN
    PGI --> MARGIN
    BILL --> EVID
    PGI --> EVID
    FI --> EVID
    COND --> EVID
```

**Phân biệt ba nhóm tài khoản:**

| Nhóm | Sự kiện tạo bút toán | Quy tắc xác định chính thường gặp | Không nên nhầm với |
|---|---|---|---|
| **Doanh thu bán hàng** | Transfer billing document sang FI | SD revenue account determination, **account key** từ pricing procedure, bảng điều kiện/account assignment, **`VKOA`** | MM valuation, movement 601/`OBYC`. |
| **Kho và giá vốn** | **Post Goods Issue** cho delivery | MM automatic account determination, material valuation/valuation class, movement type; ví dụ **`OBYC`** | SD revenue determination `VKOA`. |
| **Thuế đầu ra** | Billing/FI tax posting theo tax code/procedure | FI tax account key và `OB40` hoặc cấu hình tương đương | Revenue account key `ERL`. |

**FI accounting document của PGI** khác **FI accounting document của billing**. Việc tìm thấy bút toán giá vốn chứng minh PGI đã được hạch toán, **không** chứng minh billing đã ghi doanh thu. Trong bài này cả hai đã post, nhưng **billing chọn sai một tài khoản doanh thu**.

## 3. Dữ liệu chuẩn của lab

### 3.1. Tổ chức và master data

| Đối tượng | Giá trị giả định | Ý nghĩa |
|---|---|---|
| Client / môi trường | `QAS / 210` | Chỉ thử trên dữ liệu huấn luyện. |
| Company code / chart of accounts | `C100 / COA1` | Pháp nhân và hệ tài khoản FI. |
| Leading ledger | `0L` (giả định tenant dùng mã này) | Scope đối chiếu bút toán. |
| Sales organization / distribution channel / division | `S100 / 10 / 00` | Sales area tạo billing. |
| Plant / storage location | `P100 / FG01` | Kho xuất thành phẩm. |
| Payer / customer | `BP-700` | Dữ liệu BP company code và sales area. |
| **Account assignment group of payer** | `01` | Dùng cho SD revenue account determination. |
| Material | `FG-700` | Thành phẩm có inventory valuation. |
| **Account assignment group of material** | `01` | Đọc tại billing item và material sales data. |
| Profit center / segment | `PC-CONS / SEG-CONS` | Chiều phân tích kỳ vọng; có thể được dẫn xuất. |
| Billing type | `F2` trên tenant ví dụ | Hóa đơn FI-relevant. |
| Pricing condition / account key | `PR00 / ERL` | Giá bán thuần, account key doanh thu theo pricing procedure đã chọn. |
| Tax code / tax account | `A1 / 333100` | Output tax 10% trong môi trường huấn luyện. |
| G/L AR reconciliation | `131100` | Payer BP được gán trong company code. |
| **G/L revenue kỳ vọng** | **`511100`** | Revenue – bán thành phẩm trong nước. |
| **G/L revenue đang được chọn sai** | **`511900`** | Revenue – nhóm khác, vẫn post được. |
| G/L cost of goods sold | `632100` | Giá vốn PGI. |
| G/L finished-goods inventory | `155100` | Giá trị tồn thành phẩm. |
| Currency | VND, không có tỷ giá | Document/local currency trùng nhau. |

**Điều kiện quan trọng:** cả `511100` và `511900` đều tồn tại, đang mở cho posting, và không có lỗi validation blocking. Vì vậy việc chọn sai `511900` **không làm SD–FI transfer thất bại**. Đây là lỗi **silent misclassification**, khác với tình huống billing chưa hề có FI journal.

### 3.2. Chứng từ nguồn và giá trị

Giả định quy trình bán thành phẩm trong nước:

- Sales order `SO-7001`, item `10`.
- Outbound delivery `DL-7001`, item `10`; picking **12 EA** và PGI đầy đủ.
- Billing document `BIL-7001`, item `10`, đã post FI; ghi nhận trong kỳ **11/2026**.
- Giá bán thuần **5.000.000 VND/EA**; không có giảm giá, phí vận chuyển, credit memo, partial delivery hoặc cash discount.
- **Taxable base 60.000.000 VND**; thuế đầu ra **10% giả định = 6.000.000 VND**.
- Cost of goods sold **2.000.000 VND/EA = 24.000.000 VND** theo giá trị hàng xuất trong ca học.
- Khách hàng chưa thanh toán; không có clearing, reversal, revaluation hoặc rounding.
- Cùng một profit center `PC-CONS`, segment `SEG-CONS` trong phạm vi cần kiểm. Nếu hệ thống sử dụng document splitting, cần so theo **G/L view** với cùng ledger và chiều bắt buộc.

```text
Quantity                     = 12 EA
Net sales                    = 12 × 5.000.000 = 60.000.000 VND
Output VAT (assumed 10%)     = 60.000.000 × 10% = 6.000.000 VND
Gross accounts receivable    = 60.000.000 + 6.000.000 = 66.000.000 VND
Cost of goods sold           = 12 × 2.000.000 = 24.000.000 VND
Gross margin before other costs (illustrative)
                            = 60.000.000 - 24.000.000 = 36.000.000 VND
```

**Đơn vị số học:** tất cả ví dụ dùng VND, debit/credit riêng. Không đưa VAT vào doanh thu thuần; không dùng gross 66 triệu để tính gross margin. Trong hệ thống thật, PGI valuation có thể phụ thuộc price control, material ledger, price differences hoặc cost component split; bài giả định không có những yếu tố đó.

### 3.3. Bộ chứng từ và reference để thực hành

| Tầng | ID giả định | Bằng chứng cần xem |
|---|---|---|
| SD Sales | `SO-7001/10` | Material, sales area, net pricing, payer. |
| LE Delivery | `DL-7001/10` | Plant, storage location, picking, PGI status. |
| MM Material Document | `MD-7001/2026/1` | GI movement (thường 601), 12 EA và inventory value 24 triệu. |
| FI từ PGI | `FI-GI-7001/C100/2026` | Dr COGS 24, Cr Inventory 24 triệu. |
| SD Billing | `BIL-7001/10` | Net 60, VAT 6, gross 66; account key `ERL`. |
| FI từ billing | `FI-BI-7001/C100/2026` | Dr AR 66, **Cr `511900` 60** và Cr VAT 6 triệu (sai revenue G/L). |
| Revenue account determination | `KOFI`/access và `VKOA` (giả định dùng) | Key thực sự được chọn và G/L trả về. |

**Các ID là mã mô tả bài lab**, không nhất thiết tuân định dạng số chứng từ SAP. Khi làm trên tenant thực, dùng **document number + company code + fiscal year**, hoặc material document + year + item, và accounting reference do SAP cấp; không tìm chứng từ bằng tên giả định.

## 4. Triệu chứng: số dư kế toán cân nhưng phân loại doanh thu sai

Bộ phận FI xác nhận tổng revenue theo hai G/L **`511100` + `511900`** là 60 triệu. Tuy nhiên báo cáo “Doanh thu bán thành phẩm trong nước” chỉ lấy `511100` nên hiển thị **0**, trong khi SD billing net là **60 triệu**.

| Chỉ tiêu tại cùng company code/kỳ | Expected | Actual trước sửa | Chênh Actual − Expected |
|---|---:|---:|---:|
| SD billed net sales | 60.000.000 | 60.000.000 | 0 |
| Revenue G/L `511100` (credit) | **60.000.000** | **0** | **−60.000.000** |
| Revenue G/L `511900` (credit) | **0** | **60.000.000** | **+60.000.000** |
| Tổng hai revenue accounts (credit) | 60.000.000 | 60.000.000 | 0 |
| AR `131100` (debit) | 66.000.000 | 66.000.000 | 0 |
| Output VAT `333100` (credit) | 6.000.000 | 6.000.000 | 0 |
| COGS `632100` (debit) | 24.000.000 | 24.000.000 | 0 |
| Inventory `155100` (credit) | 24.000.000 | 24.000.000 | 0 |

**Kết luận ban đầu:** lệch nằm ở **revenue G/L classification**, không phải tổng invoice amount, tax amount, stock quantity hay tổng debit/credit. Nếu báo cáo quản trị chỉ map `511100` vào dòng thành phẩm, chỉ tiêu sai; nếu báo cáo lợi nhuận lấy **cả hai** revenue accounts, margin tổng có thể vẫn là 36 triệu, nhưng điều này **không biện hộ cho sai định khoản**.

Không tự sửa `511900` trong bản thiết kế báo cáo để “giữ” số sai. Trước khi kết luận báo cáo sai, cần đối chiếu **quy tắc hạch toán được phê duyệt** và tìm tài khoản FI thực tế.

## 5. Mô hình dữ liệu để tìm nguyên nhân đầu tiên

### 5.1. Những lớp cần kiểm tuần tự

```mermaid
flowchart TD
    S["Triệu chứng: report `511100` thiếu 60 triệu"] --> F{"FI journal billing đã tồn tại?"}
    F -->|"Không"| MISS["Điều tra SD→FI transfer / posting errors, không thuộc nhánh ca này"]
    F -->|"Có"| A["Đọc line items: revenue thực vào `511900`"]
    A --> E{"Expected G/L `511100` đã được phê duyệt?"}
    E -->|"Không"| BASE["Chưa có test oracle: xin FI/SD phê duyệt mapping"]
    E -->|"Có"| P["VF03: pricing PR00/account key ERL + payer/material groups"]
    P --> D["Acct. Determ. Analysis: access sequence và key thực dùng"]
    D --> R{"Master/billing fields đúng chưa?"}
    R -->|"Sai"| MASTER["Master data / copy dữ liệu sai; không vội sửa VKOA"]
    R -->|"Đúng"| V["Đọc entry VKOA theo key thực match"]
    V --> W{"Mapping trả về `511900` thay vì `511100`?"}
    W -->|"Có"| RCA["Root cause: VKOA entry sai theo design"]
    W -->|"Không"| OTHER["Xem condition khác, substitution, report scope, FI correction"]
    RCA --> FIX["Change approval → test → transport đúng entry"]
    FIX --> RET["Bộ chứng từ mới → đối chiếu SD/MM/FI/CO"]
    RET --> CLOSE["Regression PASS + xử lý lịch sử riêng"]
```

### 5.2. Vai trò mỗi lớp

| Lớp | Câu hỏi | Công cụ gợi ý |
|---|---|---|
| **SD sales/delivery** | Có đúng material, payer, sales area, quantity, GI không? | `VA03`, `VL03N`, document flow hoặc Fiori tương đương. |
| **SD billing** | FI-relevant? Pricing và account key nào active? | `VF03`, Billing Document → Conditions, Account Determination Analysis. |
| **FI** | Có FI doc từ billing không? Tài khoản G/L thực và amount/ledger thế nào? | `FB03`, Display Journal Entries, `FAGLL03`. |
| **BP/material** | Payer group, material group và các giá trị **được chép vào billing** là gì? | `BP`, `MM03`, billing header/item. |
| **Config SD→FI** | Trình tự access/condition xác định đúng key và G/L nào? | `VKOA`, IMG Revenue Account Determination, account determination analysis. |
| **FI tax** | VAT có đúng tax G/L riêng không? | Tax code/procedure, `OB40` khi nghi ngờ thuế. |
| **MM PGI** | Giá vốn và inventory đúng chưa? | Delivery → Goods Issue/Accounting Docs, material valuation, `OBYC` khi lỗi ở COGS. |
| **CO/Reporting** | Profit center/segment và revenue category đúng chưa? | G/L view, Margin Analysis, line item reports. |

**Một lỗi cấu hình có thể có triệu chứng ở báo cáo FI/CO nhưng nguyên nhân lại nằm ở SD.** Ngược lại, nếu FI đã ghi đúng `511100` mà báo cáo hiển thị sai, phải điều tra **report filter/mapping, ledger, currency, reversal** trước khi thay cấu hình SD.

## 6. Bước 1 — Khóa phạm vi và lưu hiện trạng trước sửa

### 6.1. Cùng cut-off, company code, ledger và đồng tiền

Ghi nhận một snapshot kiểm thử:

| Trường | Giá trị |
|---|---|
| Cut-off | `30/11/2026`, sau khi billing/PGI đã post. |
| Company code / fiscal period | `C100 / 11.2026`. |
| Ledger / view | `0L / General Ledger View`; đối chiếu thêm Entry View khi cần. |
| Document/local currency | `VND / VND`. |
| Sales area | `S100 / 10 / 00`. |
| Document chain | `SO-7001 → DL-7001 → MD-7001 → BIL-7001 → FI-BI-7001`. |
| Profit center / segment | `PC-CONS / SEG-CONS`. |
| Chỉ tiêu báo cáo bị lệch | Revenue product G/L `511100`. |

**Không so số liệu có khác kỳ, khác ledger hoặc khác cú pháp sign**. Nếu tài khoản doanh thu ở FI credit nhưng báo cáo dùng dấu âm, chuẩn hóa theo một convention. Khi trích G/L line items, phân biệt **entry view** và **G/L view** nếu có document splitting hoặc extension ledger.

### 6.2. Thực hiện điều tra chế độ chỉ đọc

1. Mở `VF03` và lấy **billing document item** cùng trạng thái accounting transfer; xác minh journal **đã có** trong document flow.
2. Mở FI journal liên kết bằng số document + company code + fiscal year; ghi dòng **Credit 60 triệu vào `511900`**, cùng Dr AR và Cr tax.
3. Đối chiếu với FI G/L item report của `511100` và `511900`, cùng kỳ/ledger.
4. Mở delivery, xem **PGI material document** và **FI goods issue document** riêng; xác nhận COGS 24 triệu, inventory giảm 24 triệu.
5. Xuất pricing/account determination analysis và snapshot master/config **trước khi thay đổi**.
6. Lưu file screenshot hoặc export trong hệ thống quản lý test/ticket được cấp quyền; không tạo/lưu dữ liệu khách hàng vào nơi ngoài phạm vi bảo mật.

**Không chạy lại PGI, không thêm billing, không post credit memo chỉ để có số để đối chiếu.** Tất cả chứng từ nguồn của ca này đã tồn tại và post thành công.

## 7. Bước 2 — Tự lập oracle độc lập từ quy tắc kế toán

Oracle phải được FI/SD đồng ý **trước khi nhìn kết quả của cấu hình hiện tại**. Tài liệu kế toán thiết kế:

- Thành phẩm thuộc `FG-700`, sales area `S100/10/00` và payer group `01`, material group `01` thì **sales revenue** phải vào **`511100`**.
- Tax output vào `333100`; AR reconciliation từ payer `BP-700` là `131100`.
- PGI movement dự kiến 601, theo valuation hiện hành với COGS `632100` và inventory `155100`.
- Profit center/segment phải là `PC-CONS / SEG-CONS` ở những dòng FI/CO bắt buộc theo thiết kế.
- Các chứng từ tính bằng VND, không phải quy đổi tỷ giá; accounting period 11/2026.

### 7.1. Expected FI journal của billing

| Dòng | G/L | Debit (VND) | Credit (VND) | Bắt buộc kiểm |
|---|---|---:|---:|---|
| Customer receivable | `131100` | **66.000.000** | | Payer, AR reconciliation account, due date. |
| **Domestic FG revenue** | **`511100`** | | **60.000.000** | Account key `ERL`, PC `PC-CONS`, segment theo config. |
| Output tax | `333100` | | **6.000.000** | Tax code/procedure, amount, tax report. |
| **Tổng** | | **66.000.000** | **66.000.000** | Debit = Credit, đúng currency/ledger. |

### 7.2. Actual FI journal của billing trước sửa

| Dòng | G/L | Debit (VND) | Credit (VND) | Kết quả |
|---|---|---:|---:|---|
| Customer receivable | `131100` | **66.000.000** | | PASS |
| **Other sales revenue** | **`511900`** | | **60.000.000** | **FAIL: wrong account** |
| Output tax | `333100` | | **6.000.000** | PASS |
| **Tổng** | | **66.000.000** | **66.000.000** | Cân số học, vẫn FAIL nghiệp vụ. |

### 7.3. Expected/actual FI journal của PGI

| Dòng | G/L | Debit (VND) | Credit (VND) | Kiểm |
|---|---|---:|---:|---|
| Cost of goods sold | `632100` | **24.000.000** | | Đúng lượng/giá vốn theo giả định. |
| Finished goods inventory | `155100` | | **24.000.000** | Tồn giảm 12 EA. |
| **Tổng** | | **24.000.000** | **24.000.000** | Bút toán GI cân và độc lập với billing. |

**Chú ý:** một FI doc billing không nhất thiết có COGS. Đối chiếu hai documents với **hai event riêng** trong document flow, tránh kết luận bút toán billing thiếu COGS.

## 8. Bước 3 — Tìm điểm SD revenue account determination đã chọn sai

### 8.1. Đọc dữ liệu master **trên billing đã tạo**, không chỉ master hiện tại

SAP có thể sao chép một số field từ master/source vào chứng từ tại thời điểm tạo. Vì vậy:

1. Trong `VF03`, mở **Billing Header → Header Detail / Accounting** để xem **Account Assignment Group of Payer/Customer** đang có trên chính billing. Ca này: `01`.
2. Mở **Billing Item → Accounting/Pricing**, xem **Account Assignment Group of Material** đang có trên item. Ca này: `01`.
3. Ghi **Sales Org `S100`, distribution channel, division**, company code `C100` và chart `COA1`.
4. Mở **BP master** và **Material master Sales: Sales Org. 2** để xem dữ liệu hiện tại, kiểm validity/change history nếu có. Nếu master hiện tại khác billing, không tự cho rằng billing cũ sẽ được sửa theo master mới.
5. Kiểm **pricing procedure** của billing và condition `PR00`, account key **`ERL`**. Nếu sales deduction/freight conditions khác, chúng có thể sử dụng account keys khác; trong ca này không có.
6. Xem **Account Determination Analysis → Revenue Accounts** trong billing display; ghi **access sequence, table/condition key match, account key, G/L returned** và mức ưu tiên của bản ghi được chọn.

### 8.2. Chuỗi account determination minh họa

```text
Source billing document:       BIL-7001/10
Company code / CoA:            C100 / COA1
Sales organization:            S100
Account assignment group payer:    01
Account assignment group material: 01
Active pricing condition:      PR00
Revenue account key:          ERL

Relevant determination type:   KOFI (example; confirm in tenant)
Access result:                 matching entry for this exact key
Returned revenue G/L:         511900    <- ACTUAL / WRONG
Approved expected G/L:        511100    <- DESIRED
```

**Vấn đề thực sự không phải “mã tài khoản 511900 tồn tại” mà là “bản ghi được truy cập trả về G/L không đúng thiết kế”.** Nếu account determination analysis chỉ ra một bản ghi **rộng hơn** (ví dụ thiếu material group) được chọn trước record chuyên biệt, cần kiểm **access sequence/priority**; không sửa ngẫu nhiên một hàng `VKOA` chưa hề được sử dụng.

### 8.3. Xem VKOA theo đúng key và access đã chọn

Trong SAP GUI, `VKOA` là điểm truy cấu hình xác định tài khoản doanh thu:

1. Mở **`VKOA` ở chế độ display** và xác định **account determination type** và table/access đúng với billing.
2. Lọc theo **chart `COA1`, sales organization `S100`, payer group `01`, material group `01`, account key `ERL`** trong tổ hợp field mà access thực dùng.
3. Ghi trạng thái cấu hình ở QAS: **G/L `511900`**.
4. So với **approved account mapping matrix**: key đó phải về **`511100`**.
5. Kiểm trường hợp record cụ thể và record fallback cùng tồn tại; dùng analysis chứng minh **record nào được chọn**.
6. Tra **G/L master** (`FS00` hoặc Fiori equivalent) của `511100` và `511900` để bảo đảm mục tiêu post được, đúng company code/chart và category/field status phù hợp.

**Điểm phân nhánh quan trọng:**

| Quan sát | Phán đoán đúng | Owner/hướng điều tra |
|---|---|---|
| Payer group trên billing khác `01` | Dữ liệu nguồn/copy logic sai, không đủ kết luận VKOA sai | SD master/BP, document creation rules. |
| Material group trên billing khác `01` | Master/sales item copy sai hoặc đã thay đổi ở nguồn | SD master/material, item data. |
| Account key không phải `ERL` | Pricing procedure hoặc condition account key khác thiết kế | SD Pricing functional. |
| Key đúng, VKOA returned `511900`, design `511100` | **Root cause ứng viên đã có bằng chứng** | SD/FI config owner đối chiếu record. |
| VKOA trả `511100` nhưng FI post `511900` | Có logic khác: substitution/BAdI/custom exit, data correction, wrong document/view | FI/SD developer & functional. |
| FI post `511100` nhưng report thiếu 60 triệu | Sai report mapping, sign/filter, ledger, fiscal period, document reversal | FI Reporting/CO, không sửa VKOA. |

## 9. Bước 4 — Kết luận root cause, không dừng ở giả thuyết

Trong ca học, toàn bộ kiểm tra cho kết quả:

- Billing item `BIL-7001/10` có account assignment groups **`01/01`** đúng theo master và thiết kế.
- Pricing condition `PR00` active, net 60 triệu, gắn account key **`ERL`** như thiết kế.
- Account Determination Analysis trả về record `VKOA` theo key thật, chọn G/L **`511900`**.
- Approved mapping matrix yêu cầu G/L **`511100`** cho cùng key.
- Hai G/L đều được phép post, nên billing đã tạo FI document; **không có accounting transfer error**.
- PGI, AR, VAT và dimension đã kiểm đều đúng; báo cáo lấy `511100` vì thiết kế phân loại doanh thu thành phẩm.

**Root cause xác nhận cho ca này: bản ghi SD revenue account determination trong VKOA cho tổ hợp key đang sử dụng bị gán sai doanh thu sang `511900` thay vì `511100`.**

### 9.1. Cây “5 Why” ngắn gọn có bằng chứng

| Câu hỏi | Trả lời xác minh | Bằng chứng |
|---|---|---|
| Vì sao báo cáo doanh thu thành phẩm thiếu 60 triệu? | FI billing không có amount ở `511100`. | G/L line items cùng kỳ/company code. |
| Vì sao FI không post vào `511100`? | Billing revenue line post vào `511900`. | FI accounting document linked. |
| Vì sao hệ thống chọn `511900`? | Account determination analysis match đúng key và trả `511900`. | VF03 revenue account analysis. |
| Vì sao record lại có `511900`? | VKOA entry trên QAS không khớp mapping được FI/SD phê duyệt. | Snapshot VKOA + signed design matrix. |
| Vì sao sai sót chưa được phát hiện? | Bộ test cũ chỉ kiểm số lượng/tổng FI cân, chưa assert **G/L revenue theo payer/material groups**. | Test coverage baseline; đưa vào regression. |

**Cẩn thận:** kết luận “ai đã sửa sai và ngày nào” chỉ được đưa ra khi có **change document/transport history/audit**. Nếu không có bằng chứng, ghi **nguyên nhân cấu hình hiện tại sai**, không tự suy đoán người gây lỗi.

## 10. Bước 5 — Đánh giá tác động trước khi sửa

Cấu hình VKOA có thể được chia sẻ bởi nhiều tổ hợp sales org, payer/material groups, chart và account keys. Sửa một record sai ở production có thể ảnh hưởng nhiều hóa đơn sau đó. Lập **blast-radius assessment**:

| Rủi ro/đối tượng | Câu hỏi | Kiểm soát |
|---|---|---|
| Các sales areas | Tổ hợp key thuộc `S100` hay dùng record fallback rộng cho sales org khác? | Phân tích access sequence + data sample. |
| Payer groups | Có doanh thu khách ngoài nước/khách dịch vụ dùng chung key? | Regression theo customer account assignment group. |
| Material groups | Thành phẩm, dịch vụ, hàng thương mại có khác account group? | Regression cho nhóm `01` và `02`. |
| Account keys | `ERL`, sales deductions, freight hoặc statistical conditions có bị dùng chung? | Chỉ sửa record/key cần thiết. |
| FI legal/statutory | G/L `511100` có đúng chart/account type, tax category/validity? | FI master and account policy sign-off. |
| CO/reporting | Revenue report, Margin Analysis, profit center/segment, group reporting có mapping thay đổi? | Hậu kiểm report and reconciliation. |
| Kỳ quá khứ | Những FI documents đã post sai sẽ còn không? | Danh sách impacted historical documents; correction plan riêng. |
| E-invoice/tax | Hóa đơn đã phát hành có được hủy/điều chỉnh không? | Tax/Legal approval; không hủy tùy tiện. |
| Transport/deployment | QAS và PRD có cùng customizing, ghi nhận change như thế nào? | Change request, transport, test evidence, rollback. |

**Quy tắc thay đổi:** chấp thuận sửa **chính bản ghi có bằng chứng được chọn**, không tạo một điều kiện rộng hơn để che record sai. Không sửa account key `ERL` hoặc **pricing procedure** khi cả hai đúng; chúng có phạm vi ảnh hưởng lớn hơn.

## 11. Bước 6 — Thiết kế và thực hiện thay đổi có kiểm soát

### 11.1. Change request cho một key

Mẫu change:

```text
Change ID:                 CHG-SD-FI-010
System (test):             QAS / 210
Issue/Defect:              Billing revenue mapped to incorrect G/L
Impacted account key:      ERL
Revenue acct det. type:    KOFI (example; verify tenant)
Chart of accounts:         COA1
Sales organization:        S100
Payer acct assignment grp: 01
Material acct assign grp:  01
Current G/L:               511900
Target approved G/L:       511100
Root-cause evidence:       BIL-7001 -> FI-BI-7001 -> Acct Det Analysis
Change scope:              One verified VKOA record (no wildcard)
Business sign-off:         SD Owner + FI Controller
Technical approval:        Configuration/Release Manager
Regression scope:          Same key, adjacent keys, tax, COGS, AR, dimensions
Rollback:                  Restore prior approved config via controlled change
Historical correction:     Separate FI/Tax/Legal decision, not automatic
```

**Trong hệ thống test được cấp quyền**, SD/FI configuration owner có thể thay đúng entry `VKOA`. Ghi **before screenshot, after screenshot, transport/change ID và user**, chạy kiểm thử trước khi đưa sang production. Trong S/4HANA Cloud Public Edition dùng **configuration activities** tương ứng, không giả định transaction `VKOA` luôn khả dụng.

### 11.2. Điểm kiểm sau thay đổi cấu hình

- **VKOA entry:** cùng tổ hợp key trả G/L **`511100`**.
- **G/L master:** `511100` tồn tại và được phép post trong company code `C100`.
- **Pricing:** `PR00`/`ERL` không đổi; net 60 triệu không đổi.
- **Tax:** output tax account `333100` và 10% giả định không đổi.
- **MM:** PGI COGS `632100`, inventory `155100` không đổi.
- **Document creation:** tạo **một giao dịch test mới** để nhận tác động; **không** chỉ mở lại FI document `FI-BI-7001` và mong dòng G/L tự chuyển.
- **Readback configuration:** xác nhận record được vận chuyển/active trong đúng client; tránh nhầm DEV đã sửa nhưng QAS chưa import hoặc đang kiểm key khác.

**Sửa customizing không tự sửa tài liệu đã post**. Nếu ngày sửa và kỳ hạch toán khác nhau, phải lập riêng quyết định về kỳ áp dụng cho chứng từ mới và chứng từ lịch sử.

## 12. Bước 7 — Tạo bộ chứng từ mới để xác minh kết quả

Để tránh trùng với `SO-7001`/`BIL-7001` đã post, tạo **test transaction mới** hoặc bộ dữ liệu reset có kiểm soát. Trong ca này chọn:

| Đối tượng | ID giả định sau sửa |
|---|---|
| Sales order mới | `SO-7002` |
| Delivery mới | `DL-7002` |
| Material document PGI mới | `MD-7002` |
| FI journal PGI mới | `FI-GI-7002` |
| Billing mới | `BIL-7002` |
| FI journal billing mới | `FI-BI-7002` |

**Giữ nguyên dữ liệu nghiệp vụ để so sánh:** product `FG-700`, payer `BP-700`, sales area `S100/10/00`, quantity 12 EA, net price 5 triệu/EA, VAT 10% giả định, valuation price 2 triệu/EA, profit center/segment và kỳ thử phù hợp. Nếu ngày test khác kỳ gốc, cần chốt sự giống nhau của pricing validity, exchange rates, tax code và valuation.

### 12.1. Trình tự thao tác kiểm thử

1. **Sales order:** kiểm payer, material, pricing `PR00`, net 60 triệu, account assignment groups theo master.
2. **Delivery:** tạo/chọn delivery, xác nhận plant/storage location, picking đủ 12 EA; kiểm không có picking/posting status lỗi.
3. **PGI:** post goods issue một lần; lấy material document. Trong FI, xác nhận **Dr COGS 24 / Cr Inventory 24 triệu**; stock quantity giảm 12 EA.
4. **Billing:** tạo billing FI-relevant theo delivery, kiểm billing type, net/tax/gross và accounting status; xác nhận không có billing duplicate.
5. **Revenue account analysis:** trước/hoặc sau billing tùy release, xem condition `PR00`, `ERL` và record trả **`511100`**.
6. **FI billing:** lấy linked FI document; kiểm **Dr AR 66 / Cr revenue `511100` 60 / Cr VAT 6 triệu**.
7. **Dimension:** kiểm PC `PC-CONS`, segment `SEG-CONS` theo mức bắt buộc ở G/L view; không ép cost center lên các dòng không yêu cầu.
8. **Reports:** đối chiếu SD billing net 60 với FI `511100` revenue credit 60; đối chiếu COGS 24 và gross margin 36 triệu theo đúng định nghĩa report.
9. **Status:** đối chiếu FI journal, SD billing status, PGI document flow và downstream errors; không còn unposted/rejected message liên quan.
10. **Evidence:** lưu document IDs, key được chọn, ảnh FI lines và báo cáo theo cùng company code/period/ledger.

### 12.2. Kỳ vọng sau sửa — FI journal billing mới

| G/L | Debit (VND) | Credit (VND) | Trạng thái kỳ vọng |
|---|---:|---:|---|
| `131100` AR | **66.000.000** | | PASS |
| **`511100` Revenue FG** | | **60.000.000** | **PASS sau sửa** |
| `511900` Other revenue | 0 | 0 | Không có dòng revenue 60 triệu ở account này. |
| `333100` VAT output | | **6.000.000** | PASS |
| **Tổng** | **66.000.000** | **66.000.000** | PASS debit/credit. |

### 12.3. Kỳ vọng sau sửa — PGI vẫn giữ nguyên logic

| G/L | Debit (VND) | Credit (VND) | Trạng thái kỳ vọng |
|---|---:|---:|---|
| `632100` COGS | **24.000.000** | | PASS |
| `155100` Inventory FG | | **24.000.000** | PASS |
| **Tổng** | **24.000.000** | **24.000.000** | PASS |

**Không sửa `OBYC` hoặc `OB40` trong bài lab này** vì các dòng COGS, inventory và tax đang đúng. Đây là bước kiểm tra ảnh hưởng ngoài dự kiến: sau đổi VKOA, những tài khoản không liên quan **không được** tự đổi.

## 13. Bước 8 — Đối chiếu “trước sửa / sau sửa” không đếm trùng

### 13.1. Không nhầm test mới với hồi tố chứng từ cũ

| Đối tượng | Trước change | Sau change | Có tự đổi tài khoản trên FI cũ? |
|---|---|---|---|
| Config VKOA key `01/01/ERL` | G/L `511900` | G/L `511100` | **Không** |
| Existing billing `BIL-7001` | Revenue Cr `511900` 60 triệu | Vẫn là journal đã post sai ban đầu, trừ khi có correction được duyệt | **Không** |
| New billing `BIL-7002` | Chưa tạo trước sửa | Revenue Cr `511100` 60 triệu | Đúng cho giao dịch mới. |
| FI PGI của `DL-7001` | COGS/Inventory 24 triệu | Giữ nguyên chứng từ cũ | Không. |
| FI PGI của `DL-7002` | Chưa tạo trước sửa | COGS/Inventory 24 triệu | Chỉ là chứng từ test mới. |

**Đừng lấy tổng `BIL-7001 + BIL-7002` và so với một hóa đơn có 60 triệu**. Đó là **hai giao dịch thử nghiệm độc lập với hai document chains**, số doanh thu sẽ có hai dòng nếu cả hai cùng được post trong một tenant/kỳ. Mục tiêu của retest là so **mỗi giao dịch**, hoặc so một cohort chỉ gồm các documents sau change.

### 13.2. Bridge kiểm chứng G/L theo từng billing

Dùng cùng quy tắc **Credit Amount là số dương trong bảng**:

| Billing | G/L `511100` Credit | G/L `511900` Credit | Total Revenue Credit | Kết luận |
|---|---:|---:|---:|---|
| `BIL-7001` trước change | 0 | **60.000.000** | 60.000.000 | **FAIL phân loại**; historical doc chưa sửa. |
| `BIL-7002` sau change | **60.000.000** | 0 | 60.000.000 | **PASS phân loại**. |

Tổng doanh thu của **hai hóa đơn khác nhau** là 120 triệu; không có nghiệp vụ nào “tự chuyển” 60 triệu từ `511900` sang `511100` cho billing gốc chỉ vì key ở VKOA được cập nhật.

### 13.3. Xử lý chứng từ lịch sử theo một luồng riêng

Đối với `BIL-7001` đã post FI sai, FI/SD/Tax/Legal phải chọn một phương án **được phép theo bản chất giao dịch**:

- **Cancellation/reissue theo SD** khi nghiệp vụ và chứng từ điện tử/pháp luật cho phép; kiểm các bút toán **đảo billing**, VAT, AR, invoice numbering, kỳ thuế. **Không** tự đảo PGI/COGS nếu giao hàng vật lý không cần đảo.
- **FI reclassification/correction** với nguồn tham chiếu rõ ràng, đúng accounting policy, auditor trail và kiểm báo cáo nếu được quy trình phê duyệt. Nếu FI đã post trực tiếp correction, phải bảo đảm **không tạo lại SD billing** và không phá đối chiếu SD–FI; nhiều doanh nghiệp yêu cầu điều chỉnh qua quy trình đặc thù.
- **Không sửa hồi tố** ngay nếu close period/tax report đã khóa: ghi unresolved difference, owner, materiality, approved correction period và deadline.

**Không có phương án “luôn dùng VF11” hoặc “luôn dùng FB01”** cho mọi doanh nghiệp. Phải xác minh downstream invoices, tax, payments, revenue recognition và policy trước khi chỉnh chứng từ lịch sử.

## 14. Bước 9 — Test hồi quy các tổ hợp liên quan

Một test case thành công với `01/01/ERL` chưa chứng minh toàn bộ account determination không bị ảnh hưởng. Thiết kế thêm regression để giữ ổn định các key không nằm trong scope thay đổi.

### 14.1. Bộ ma trận đề xuất

| Test | Payer group | Material group | Account key | Expected revenue G/L | Lý do |
|---|---|---|---|---|---|
| **REG-01** | **01** | **01** | **ERL** | **`511100`** | Key được sửa; phải PASS. |
| REG-02 | 01 | 02 | ERL | `511900` (giả định design cho hàng thương mại) | Đảm bảo nhóm hàng khác không bị đổi. |
| REG-03 | 02 | 01 | ERL | `511200` (giả định design khách khác) | Đảm bảo nhóm payer khác không bị đổi. |
| REG-04 | 01 | 01 | Account key dành cho discount, nếu pricing có | Theo approved sales deduction G/L | Không làm sai pricing/account key ngoài ERL. |
| REG-05 | 01 | 01 | ERL + tax code khác hợp lệ | `511100` + thuế vào G/L theo FI tax | Kiểm không làm sai thuế/revenue. |
| REG-06 | 01 | 01 | ERL + profit center khác theo product/plant | `511100`, dimension đúng rule | Kiểm dimension không bị mất qua billing. |

**REG-02/03** là trường hợp có **approved mapping matrix** độc lập, không phải claim về thiết kế SAP thực tế. Nếu tenant không có các nhóm giả định đó, dùng các tổ hợp hợp lệ khác và đọc G/L expected từ business design. **Không tạo master/record ngoài scope chỉ để chạy đúng ma trận ví dụ**.

### 14.2. Tiêu chí PASS/FAIL hồi quy

- **REG-01 PASS** nếu correct revenue G/L `511100`; amount, currency, tax, payer, dimensions, FI document link và PGI logic đều đúng.
- **REG-02/03 PASS** nếu account khác ngoài scope **giữ nguyên theo design**.
- **REG-04/05 PASS** nếu account key riêng cho discount/tax tiếp tục dùng đúng G/L.
- **REG-06 PASS** nếu revenue G/L đúng nhưng profit center/segment cũng đúng theo derivation.
- **FAIL** nếu một scenario mới đổ vào wrong account, thiếu FI, duplicate billing, thay tax/COGS ngoài dự kiến, hay báo cáo sai do filter/period.
- **BLOCKED** nếu chưa có source master hợp lệ, chưa có approved expected G/L hoặc test environment chưa import change. Không biến BLOCKED thành PASS vì tổng journal cân.

## 15. Các sai lệch liên phân hệ thường bị chẩn đoán nhầm

Để không sửa nhầm chỗ, dùng ma trận phân biệt:

| Triệu chứng thực tế | Nguyên nhân cần nghi ngờ trước | Bằng chứng và điểm sửa |
|---|---|---|
| SD billing đã post FI nhưng **revenue G/L sai** | Payer/material account assignment groups, account key, `VKOA`/access | VF03 Account Determination Analysis, VKOA; ca lab đang xử lý. |
| SD billing **chưa post FI** | Posting block, missing account/tax, kỳ đóng, CO derivation error, interface | Billing accounting status, log, `VFX3`/Fiori release theo approval; **không** mặc định tạo billing mới. |
| FI revenue đúng nhưng báo cáo quản trị sai | Ledger, G/L mapping, report layout, profit center/segment, cut-off | `FAGLL03`/Display Journal Entries + report filter; chưa sửa VKOA. |
| FI **VAT G/L sai**, revenue đúng | Tax procedure/account key/tax code | Tax code config, `OB40`, FI tax lines. |
| **COGS G/L sai** nhưng revenue đúng | Movement type, valuation class, MM account determination | PGI material doc, `OBYC`, material valuation. |
| COGS amount sai, G/L đúng | Cost/price control, quantity, valuation date, material ledger | GI value, material valuation, stock/price differences. |
| Revenue G/L đúng nhưng profit center sai | Material/plant, sales object, derivation/substitution, document splitting | FI G/L view, source master, CO/Margin Analysis. |
| SD/FI số tiền khác dù account đúng | Pricing discount/freight, tax base, currency, rounding | Billing conditions, FI document currency and local currency. |
| Existing FI vẫn sai sau sửa VKOA | Document đã post không tự thay | Xử lý historical correction riêng; retest bằng billing mới. |
| Report net đúng nhưng account-level sai | Một G/L thiếu và G/L khác dư cùng amount | Drill đến journal line; tổng không chứng minh đúng mapping. |
| Hai FI accounting documents cho một billing source | Duplicate/replay/custom interface hoặc reversal | FI source references, document flow, job log, cancellation status; **dừng rerun**. |

Nếu gặp hai lỗi cùng lúc, không thay đổi nhiều cấu hình trong một change mà thiếu bằng chứng. Ghi từng **defect, root cause, test case, approval và retest** để tránh không phân biệt được tác động của mỗi thay đổi.

## 16. Phân tích các chiều phân tích và CO sau sửa

Ở SAP S/4HANA, **FI accounting/Universal Journal** có thể chứa các chiều phân tích được dẫn xuất từ material, cost object, sales order, profit center, segment và CO profitability characteristics. Không coi sửa G/L revenue xong là mọi dashboard Margin Analysis đều đúng.

### 16.1. Những gì cần kiểm trong GL view

| Chiều | Expected | Bằng chứng |
|---|---|---|
| Company code | `C100` | FI header/journal lines. |
| Ledger | `0L` (theo tenant) | G/L view và report filters. |
| Revenue account | **`511100`** | FI line, account determination analysis. |
| Profit center | `PC-CONS` | FI G/L line sau derivation. |
| Segment | `SEG-CONS` | FI G/L view/document splitting nếu active. |
| Trading partner | Trống nếu khách external theo giả định | BP/SD/FI source; không gán intercompany sai. |
| Sales order / material | `SO-7002 / FG-700` | Source reference, SD document flow. |
| Currency | VND (doc/local) | FI currency key, amount. |
| Amount and sign | Revenue Credit 60 triệu | Accounting document line. |
| Cost of sales | COGS Debit 24 triệu trên GI doc riêng | Delivery material doc và FI GI. |

Nếu segment chỉ được lưu/hiển thị trong G/L view và không có trong entry view, phải xác định **view/ledger đang kiểm**; không gắn FAIL chỉ vì trường trống trong một màn hình không được thiết kế để chứa dimension đó. Profit center/segment chỉ là mandatory khi đã được ghi trong test oracle.

### 16.2. Margin Analysis và báo cáo quản trị

Tại bộ chứng từ `SO-7002/DL-7002/BIL-7002`, giả sử report margin lấy đúng dữ liệu sản phẩm/kỳ:

```text
Net Revenue       = +60.000.000 VND (net of VAT)
Cost of Goods Sold= -24.000.000 VND
Gross Margin      = +36.000.000 VND
Margin %          = 36.000.000 / 60.000.000 × 100 = 60%
```

Với account `511900` sai, **gross margin toàn bộ sản phẩm** có thể vẫn 36 triệu nếu report gộp tài khoản revenue này; nhưng **margin theo revenue category** có thể sai. Sau sửa, phải kiểm **cả account-level presentation và profitability dimensions**, không dừng ở tổng 36 triệu.

Nếu tenant kích hoạt **event-based revenue recognition, deferred revenue, advanced intercompany** hoặc phân tích Margin Analysis nhiều valuation view, expected journal sẽ khác cấu trúc đơn giản ở bài này; cần xây oracle theo actual configuration, không cưỡng ép Dr AR/Cr revenue ngay ở mọi trường hợp.

## 17. Chứng minh tính toàn vẹn chứng từ và không trùng dữ liệu

Sau sửa cấu hình, những rủi ro thường gặp là kiểm thử lại bằng cách **post lại chính billing cũ** hoặc tìm FI source theo số thiếu fiscal year. Bộ kiểm tra:

1. Trên **SD document flow**, một billing post thành công có **linked FI accounting document** tương ứng theo thiết kế.
2. Trên **FI journal**, source/reference phải liên kết ngược tới đúng billing; xác minh company code, fiscal year, clearing/cancellation state.
3. Không có thêm billing `BIL-7001` thứ hai, credit memo/cancellation không được phê duyệt hoặc GI/COGS movement lặp cho cùng delivery.
4. Với reversal/reissue được phép, đối chiếu **net effect của bản gốc, cancellation và invoice thay thế**, không cộng tất cả documents đã bị đảo như active.
5. Đảm bảo số liệu sample sau change chỉ gồm `BIL-7002` trong cut-off test; tránh cộng test cùng ngày từ các người dùng khác.
6. Với integration asynchronous hoặc custom jobs, kiểm **job completion, transfer status, downstream FI documents**; không chỉ tin vào status “completed”.
7. Không chỉnh/sửa trực tiếp journal tables. Sử dụng standard document display, correction/reversal theo authority.

## 18. Lab exercise: người học tự điều tra trước khi xem lời giải

### 18.1. Đề bài

Nhóm kinh doanh xác nhận sales order `SO-7001` có 12 EA `FG-700`, net sales **60 triệu**, VAT **6 triệu**, giá vốn theo GI **24 triệu**. Kế toán ghi nhận company code `C100`/period 11.2026 có **AR debit 66 triệu**, revenue **credit `511900` 60 triệu**, output tax **credit 6 triệu** và PGI Dr COGS 24/Cr Inventory 24. Báo cáo doanh thu thành phẩm chỉ xem G/L `511100` nên hiển thị **0 triệu**.

Dữ liệu billing cho thấy payer account assignment group `01`, material account assignment group `01`, condition `PR00` có account key `ERL`. Trong Account Determination Analysis, access sử dụng cùng key trả **`511900`**. Mapping matrix được FI/SD phê duyệt quy định **`511100`**.

Người học cần nộp:

1. **Sơ đồ source-to-target** cho sales order → delivery/PGI → billing → FI/CO.
2. **Bảng expected/actual** của billing và PGI, gồm account, Debit/Credit, amount, currency và chiều phân tích.
3. **Chẩn đoán loại sai lệch:** sai net invoice, VAT, valuation, revenue G/L hay report mapping?
4. **Root cause đủ chứng cứ**: account determination inputs, access result, VKOA key và design.
5. **Change request**: nội dung chỉnh, owner/approver, phạm vi ảnh hưởng, rollback, lịch triển khai.
6. **Đề xuất hồi quy** ít nhất 3 tổ hợp key, gồm một key bị sửa, hai key không bị sửa.
7. **Bảng đối chiếu sau sửa** dùng chứng từ **mới**, không coi chứng từ lịch sử đã tự đổi.
8. **Xử lý số liệu lịch sử**: lựa chọn cần phê duyệt, giới hạn pháp lý và tác động FI/SD.

### 18.2. Rubric chấm bài

| Tiêu chí | Điểm tối đa | Chứng cứ tối thiểu |
|---|---:|---|
| Khóa đúng phạm vi và nguồn | 10 | Company, period, ledger, currency, chain. |
| Phân biệt GI vs billing FI docs | 10 | Hai journal events và references. |
| Tính đúng net/tax/gross/COGS | 15 | 60/6/66/24 triệu, debit/credit cân. |
| Chọn đúng nguyên nhân | 20 | Billing groups 01/01, PR00/ERL, access VKOA actual/expected. |
| Không sửa nhầm tax/MM/account mapping | 10 | Nêu OB40/OBYC không liên quan. |
| Change control và impact | 10 | Approval, transport, rollback, affected keys. |
| Retest/regression & historical integrity | 15 | New documents, one chain per test, old docs không tự đổi. |
| Evidence/report sign-off | 10 | Expected/actual, source, logs, owner và kết luận. |
| **Tổng** | **100** | PASS khi đủ những kiểm soát trọng yếu. |

Một bài đạt số học đầy đủ nhưng **không xác nhận account determination key đã được chọn** vẫn không đủ để tuyên bố root cause chính xác.

## 19. Đáp án tự đối chiếu

### 19.1. Phân tích kết quả

- SD billed net = **60.000.000 VND**, output VAT = **6.000.000 VND**, AR = **66.000.000 VND**.
- PGI GI document: Dr **`632100` 24.000.000**, Cr **`155100` 24.000.000**.
- FI billing actual: Dr **`131100` 66.000.000**, Cr **`511900` 60.000.000**, Cr **`333100` 6.000.000**.
- FI billing expected: Dr **`131100` 66.000.000**, Cr **`511100` 60.000.000**, Cr **`333100` 6.000.000**.
- FI journal **vẫn cân** và có đủ chứng từ: lỗi là **revenue G/L misclassification**, không phải thiếu FI, thiếu thuế, thiếu PGI, sai số lượng hoặc sai net amount.

### 19.2. Root cause

**Approved rule**: chart `COA1` + sales org `S100` + payer group `01` + material group `01` + account key `ERL` → G/L `511100`.

**Current VKOA record** được Account Determination Analysis dùng: cùng key → **`511900`**.

**Kết luận:** cấu hình revenue account determination của record được truy cập **không khớp business-approved mapping**, làm doanh thu FI đi sai G/L. Giải pháp cấu hình là **sửa record cụ thể** về `511100` theo CR; không sửa account key `ERL`, không thay tax code, không đụng `OBYC` và không xóa các FI docs lịch sử.

### 19.3. Phương pháp chấp nhận sau sửa

1. FI/SD duyệt sửa; record được cập nhật và transport vào test đúng client.
2. Retest bằng chain `SO-7002 → DL-7002 → BIL-7002` với cùng input.
3. Fi billing mới có Dr AR 66, Cr **`511100` 60**, Cr VAT 6 triệu; GI doc vẫn Dr COGS 24, Cr inventory 24.
4. PC/segment và customer/source references khớp, SD status posted, report revenue `511100` trong **cohort BIL-7002** là 60 triệu; margin minh họa 36 triệu.
5. Regression không làm thay account mapping của groups khác, tax, COGS hoặc pricing.
6. FI cũ `FI-BI-7001` **vẫn giữ `511900`** cho đến khi có historical correction được phê duyệt.
7. Đóng change sau khi evidence đã lưu và các unresolved old postings có owner/decision.

## 20. Bộ hồ sơ đóng lab và mẫu defect log

### 20.1. Bảng nghiệm thu cuối cùng

| Kiểm soát | Kỳ vọng | Kết quả cần xác minh |
|---|---|---|
| Source transaction | Đúng material, qty 12, net 60, VAT 6, payer/group | Sales Order/Billing screenshots. |
| PGI status và MM/FI | Đã post một lần, 12 EA, 24 triệu, G/L đúng | Delivery/document flow + material/FI docs. |
| Billing status và FI reference | FI document đã tạo | Billing document flow + journal. |
| SD account determination | `PR00/ERL`; key groups 01/01; selected entry đúng | VF03 Account Determination Analysis. |
| Config VKOA after change | G/L `511100` cho key trong CR | Display config và transport log. |
| New FI billing | Dr AR 66 / Cr Revenue 60 / Cr VAT 6 | FI journal + G/L view. |
| Dimensions | `PC-CONS/SEG-CONS` ở các lines yêu cầu | G/L view/CO data. |
| Account-level reconciliation | `511100` có 60 triệu cho billing mới | FI line-items + SD billed net. |
| Tax and COGS unaffected | G/L `333100`/`632100`/`155100` vẫn đúng | FI tax/GI docs. |
| Regression | Key phụ không đổi | Test case records + outcome. |
| Historical journals | Old FI status rõ, xử lý riêng hoặc approved open issue | Source-to-FI references, decision log. |
| Audit/authorization | CR, owner, approval, timestamps, screenshots | Change record, transport and ticket. |

### 20.2. Mẫu defect / change log

```text
Defect:                    CFG-LAB-010-D01
System / Client:           QAS / 210
Company / Ledger / Period: C100 / 0L / 11.2026
Source:                    SO-7001 → DL-7001 → BIL-7001
FI billing:                FI-BI-7001 / C100 / 2026
Problem:                   Revenue credited to wrong G/L
Expected:                  Cr 511100 / 60,000,000 VND
Actual:                    Cr 511900 / 60,000,000 VND
AR / VAT / COGS:           66m / 6m / 24m VND, all matched
Account determination:     COA1 / S100 / payer grp 01 / material grp 01 / ERL
Selected VKOA G/L:         511900
Approved mapping:          511100
Root cause:                Wrong G/L in selected VKOA determination record
Action:                    Correct one record under approved change
Change ID / Transport:     <ID>
Before/after snapshots:    <links>
Test transaction after fix:SO-7002 / DL-7002 / BIL-7002
New FI billing:            <real FI doc / company / year>
Expected retest:           Cr 511100 / 60m, Dr AR 66m, Cr VAT 6m
PGI retest:                Dr COGS 24m / Cr Inventory 24m
Dimensions:                PC-CONS / SEG-CONS
Regression status:         <PASS/FAIL with cases>
Historical correction:     <separate approved action or open item>
Owner / Approval / Date:   <fields>
Final decision:            <PASS / FAIL / BLOCKED>
```

### 20.3. Kiểm soát thay đổi khi chuyển production

Trong cuộc họp change review, nên trả lời đủ:

- **Ai phê duyệt** số tài khoản mục tiêu và bằng chứng thiết kế?
- **Access nào** thực sự dùng record cần sửa?
- **Các tổ hợp khác** có bị record change tác động không?
- Có cần **transport** hay quản lý cấu hình theo cloud configuration activity?
- **Test** đã cover sales area, payer/material group, tax, PGI, FI journal, dimension chưa?
- **Bút toán lịch sử** được kế toán quyết định xử lý thế nào?
- **Rollback** có tái hiện lại mapping trước sửa hay không và tác động đối với chứng từ mới phát sinh trong khoảng sửa?
- **Người dùng báo cáo** có xác nhận chỉ tiêu trong cohort/period sau sửa không?

Đóng lab với **hai kết luận tách biệt**: (i) **new billing postings now correct** và (ii) **historical misclassified postings resolved or tracked under separate approved action**. Không trộn hai tình trạng để báo cáo “đã sửa hết” khi thực tế chỉ sửa cấu hình tương lai.

## 21. Câu hỏi ôn tập

1. Tại sao FI document **Dr AR 66 / Cr Revenue 60 / Cr VAT 6** cân vẫn có thể sai?
2. Hai accounting events **PGI** và **billing** khác nhau thế nào?
3. Những thuộc tính nào thường tham gia SD revenue account determination?
4. Vì sao phải đọc **payer/material account assignment group trên billing**, thay vì chỉ master data hiện tại?
5. Nếu Account Determination Analysis cho biết **account key khác ERL**, có được sửa record VKOA cho ERL ngay không?
6. Vì sao `OBYC` không phải điểm sửa đầu tiên cho lỗi **billing revenue G/L**?
7. Nếu sửa VKOA thành `511100`, FI document `FI-BI-7001` đã post có tự cập nhật không?
8. Khi company code/ledger/currency giữa hai báo cáo không giống nhau, có được so trực tiếp số không?
9. Vì sao một test case sau sửa chưa đủ để loại trừ tác động lên groups khác?
10. Những bằng chứng nào chứng minh root cause là **VKOA record selected** chứ không phải sai report mapping?
11. Nếu tài khoản FI đúng sau sửa nhưng profit center sai, có thể đóng lab PASS không?
12. Một kỳ trước đã khóa và hóa đơn đã cấp số thuế; có thể tùy tiện hủy và tạo invoice mới không?

**Tự đối chiếu:** (1) sai G/L hoặc chiều; (2) PGI tạo inventory/COGS, billing tạo AR/revenue/tax; (3) chart, sales org, payer/material account assignment groups, pricing account key và access rules; (4) billing chứa snapshot dùng khi post; (5) không, truy pricing/condition key; (6) OBYC xử lý MM valuation/stock, VKOA xử lý SD revenue; (7) không; (8) không; (9) cần regression adjacent keys; (10) FI line + VF03 analysis + VKOA snapshot + approved design; (11) không; (12) cần approval FI/SD/Tax/Legal và policy.

## 22. Tài liệu SAP tham khảo

Tài liệu dưới đây dùng để đối chiếu **cơ chế tiêu chuẩn**. Khi thực hành phải xác nhận **SAP release, deployment model, country localization, pricing procedure, company code/chart và variant report** của tenant, không máy móc áp mã ví dụ:

- [SAP Help – Revenue Account Determination: chart, sales org, payer/material groups, account key và analysis](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/a270b6535fe6b74ce10000000a174cb4.html).
- [SAP Help – Analyzing Errors in Account Determination: billing header/item fields và analysis](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/a570b6535fe6b74ce10000000a174cb4.html).
- [SAP Learning – Setting Up Account Determination in SAP S/4HANA Sales](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/setting-up-account-determination_c14cb9c0-c4a9-402e-a02b-9617f02acb9b).
- [SAP Learning – Explaining SD-to-Finance Integration in the Order-to-Cash Cycle](https://learning.sap.com/courses/applying-business-processes-in-sap-s-4hana-sales-execution-and-order-management/explaining-sd-to-finance-integration-in-the-order-to-cash-cycle_f1e4c7b3-8a25-4d09-b6c3-2e5f0a7d4891).
- [SAP Help – Displaying Goods Issue Documents: SD delivery → MM GI → FI accounting document](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/f91bbf53d25ab64ce10000000a174cb4.html).
- [SAP Help – Document Display: Entry View and General Ledger View](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/e950d7531a4d424de10000000a174cb4-760.html).
- [SAP Help – Manage Billing Documents: billing items, pricing elements, document flow](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html).
- [SAP Learning – Setting Up Account Determination for Goods Movements](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b).
