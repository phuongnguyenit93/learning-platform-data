# Trình diễn hồ sơ tư vấn SAP theo phân hệ và trả lời phỏng vấn về phạm vi cấu hình, quyền thử và bằng chứng

## 1. Kết quả học tập và quy tắc trung thực của hồ sơ

Một hồ sơ tư vấn SAP Functional có giá trị khi người xem có thể trả lời sáu câu hỏi: **bạn giải bài toán nghiệp vụ gì; ở phân hệ nào; bạn trực tiếp cấu hình hoặc kiểm chứng phần nào; bạn có quyền thực hiện thao tác gì; kết quả được đo bằng chỉ tiêu nào; và bằng chứng nào cho phép kiểm lại lời trình bày?** Liệt kê nhiều transaction code nhưng không chứng minh được bút toán, trạng thái chứng từ hay trách nhiệm thực tế thường không đủ sức thuyết phục trong phỏng vấn hoặc bàn giao dự án.

Bài thuộc chương **Thực hành cấu hình** của module `SAP_FUNCTIONAL`, tập trung phạm vi cấu hình và kiểm chứng quy trình trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Người học xây dựng **hồ sơ năng lực có thể trình diễn**, đồng thời luyện trả lời phỏng vấn theo bằng chứng kiểm thử. Sau bài, bạn có thể:

1. Chọn các **case đại diện theo phân hệ FI, CO, MM, SD, PP và logistics**, chỉ ra điểm nối giữa master data, tài liệu giao dịch, FI/CO postings và test.
2. Phân định **phần việc mình thực hiện, hỗ trợ, quan sát hoặc chỉ đề xuất**; tránh biến một buổi UAT thành tuyên bố “đã triển khai toàn bộ”.
3. Nêu rõ **quyền thử nghiệm** ở DEV, QAS, PREPROD và production: xem, cấu hình, ghi dữ liệu, duyệt, thanh toán, import transport, đối chiếu, truy log.
4. Chuẩn bị **traceability** từ yêu cầu → thiết kế → cấu hình/dữ liệu → test case → actual result → chứng từ → phê duyệt.
5. Trình diễn số liệu mẫu P2P và O2C có thể tính lại, phân biệt **FI cân Nợ/Có** với **kết quả nghiệp vụ đúng**.
6. Trả lời câu hỏi phỏng vấn về account determination, authorization/SoD, test environment, defect, rollback và bằng chứng theo cấu trúc ngắn, có giới hạn.

**Nguyên tắc trung thực:** nếu các case trong bài được làm ở sandbox hoặc chỉ là thiết kế mô phỏng, ghi **“lab/simulation”**. Không trình bày chúng như trải nghiệm triển khai production. Không tự nhận đã cấu hình thứ chỉ được xem, đã ký sign-off thay người khác, hoặc đã chạy transport ngoài quyền. Với dự án thực, chỉ dùng ảnh/ghi chép đã được phép công bố, ẩn thông tin khách hàng, nhân viên, tài khoản ngân hàng, hệ thống nội bộ, dữ liệu có thể nhận diện và bí mật thương mại.

**Giới hạn kỹ thuật:** tên app, transaction, khả năng tùy chỉnh/transport và quyền thực tế khác giữa SAP ERP, SAP S/4HANA on-premise/private edition và SAP S/4HANA Cloud Public Edition. Những transaction như `ME21N`, `MIGO`, `MIRO`, `FB03`, `VA01`, `VL02N`, `VF01`, `CO03` chỉ là **đường tham chiếu có thể gặp**, không phải hướng dẫn khẳng định đều khả dụng hoặc được cấp quyền trong mọi tenant. Phải đối chiếu môi trường, phiên bản, Fiori apps, business roles và chính sách doanh nghiệp đang sử dụng.

## 2. Xây dựng hồ sơ theo “đơn vị bằng chứng” thay vì liệt kê kỹ năng

### 2.1. Mỗi case nên là một đơn vị độc lập

Một case trình diễn đạt chuẩn nên có:

| Thành phần | Câu hỏi phải trả lời | Kết quả tối thiểu |
|---|---|---|
| **Bối cảnh** | Đơn vị nào, phân hệ nào, quy trình nào, phạm vi và phiên bản nào? | Một câu mô tả scope; mã thử nghiệm không nhạy cảm |
| **Yêu cầu nghiệp vụ** | Trước thay đổi đang sai/chưa có gì, expected được duyệt ra sao? | Requirement ID và acceptance criteria |
| **Ranh giới trách nhiệm** | Tự cấu hình, đồng triển khai, viết spec, test hay chỉ xem kết quả? | Vai trò RACI hoặc mô tả cá nhân chính xác |
| **Thiết kế/cấu hình** | Những setting, master data, interface và dependency nào ảnh hưởng kết quả? | Bảng as-is/to-be hoặc configuration design |
| **Quyền thực hiện** | Được phép đọc, post, simulate, đổi config, import hay phê duyệt ở environment nào? | Ma trận role × action × environment |
| **Test** | Tiền điều kiện, test data, bước, expected/actual, negative/regression là gì? | Test case + execution record |
| **Bằng chứng** | Chứng từ nào chứng minh result, liên phân hệ nối bằng khóa gì? | PO/material/FI/billing docs, logs, số dư và evidence reference |
| **Kết quả và giới hạn** | Pass/Fail, defect, workaround, sign-off, phần chưa được thử? | Kết luận không vượt phạm vi bằng chứng |

Một slide “Thiết lập FI, CO, MM, SD, PP” không cho thấy **cấu hình nào được kiểm, kết quả bao nhiêu, thuộc vai trò của ai**. Ngược lại, một case PO–GR–IR có **PO item, material document, invoice, FI line items, trạng thái GR/IR và chữ ký test** chứng minh được năng lực cụ thể hơn nhiều.

### 2.2. Cách ghi mức độ tham gia

| Mức tham gia | Cách ghi phù hợp | Cách ghi không nên dùng |
|---|---|---|
| **Owner cấu hình** | “Tôi thiết kế và cấu hình account determination X ở DEV theo change đã duyệt, sau đó phối hợp test tại QAS” | “Tôi quản trị toàn bộ FI/MM” nếu chỉ sở hữu một nhóm setting |
| **Co-implementer** | “Tôi phân tích mapping và cùng consultant senior xác minh transport/config” | “Tôi tự triển khai end-to-end” |
| **Tester/UAT support** | “Tôi viết test case, tạo dữ liệu sandbox, đối chiếu FI document và mở defect” | “Tôi đã đổi cấu hình trên production” |
| **Observer/trainee** | “Tôi quan sát luồng demo, tái dựng dữ liệu lab và giải thích expected entries” | “Tôi đã xử lý hàng nghìn giao dịch khách hàng” |
| **Design proposal** | “Tôi đề xuất phương án và đánh giá trade-off; chưa được phê duyệt/triển khai” | “Giải pháp đã go-live” |

Người phỏng vấn có thể hỏi “**Từng dòng cấu hình này có phải do bạn thay không?**” hoặc “**Ai phê duyệt transport?**”. Câu trả lời tốt xác định **quyền sở hữu và bằng chứng**, không mượn thành quả của cả nhóm.

## 3. Ma trận trình diễn theo phân hệ

### 3.1. Chọn độ sâu thay vì phủ nhiều chủ đề

| Phân hệ / quy trình | Phạm vi cấu hình minh họa cần giải thích | Dữ liệu/chứng từ thử | Bằng chứng kết quả và điểm nối |
|---|---|---|---|
| **FI-GL** | Company code, fiscal variant, posting period, document type, account determination trong phạm vi được duyệt | Journal/FI document, G/L line items | Document balanced **và** đúng G/L, posting date, currency, profit center nếu áp dụng |
| **FI-AP/AR** | Vendor/customer BP, reconciliation account, payment terms, tax code/payment block theo quy trình | Invoice, open item, clearing, dunning/payment run khi được phép | Liên kết invoice → FI/AP/AR → clearing; không nhầm *posted* với *paid* |
| **CO** | Cost center, profit center, cost element/account mapping, internal order, allocation rule có hiệu lực | Cost posting/assessment/allocation document, CO report | Đúng cost object, sender/receiver, kỳ, tổng phân bổ; đối chiếu FI-CO |
| **MM-Purchasing/IM** | PO document category/type, movement, valuation, automatic account determination, invoice verification tolerance | PO, GR material document, logistics invoice | PO history, stock, inventory, GR/IR, AP và VAT |
| **SD/O2C** | Sales area, pricing condition, tax determination, billing, account assignment, delivery/PGI | Sales order, delivery, material doc, billing document | Doanh thu/AR/VAT, COGS/inventory, pricing, stock, FI posting |
| **PP** | Material/BOM/routing/work center, production order type, confirmation, backflush/settlement trong phạm vi case | Production order, goods issue/receipt, confirmation | Planned/actual consumption, WIP/variance theo thiết kế, MM–FI/CO |
| **Logistics/WM/EWM** | Plant/storage location, warehouse/process step, picking/putaway, integration với inventory management | Warehouse tasks/orders, goods movement, stock view | Khớp logistics status với IM stock/FI valuation; phân biệt quantity và value |
| **Cross-module** | Mapping organization keys, master governance, interface, authorization, tax/currency | Bộ chứng từ xuyên suốt P2P hoặc O2C | Document flow và reconciliation ở từng mốc |

**Điểm chuyên môn:** cùng một item có thể đi qua nhiều phân hệ nhưng **không phải mọi posting đều tạo bút toán FI**. Tạo PO/Sales Order không nhất thiết ghi FI; GR có định giá có thể ghi Inventory/GRIR; delivery PGI thường ghi inventory/COGS theo thiết kế; billing có thể ghi AR/revenue/tax. PP confirmation có thể tạo CO activity/cost; các kết quả cụ thể tùy costing, valuation và cấu hình.

### 3.2. Bộ hồ sơ gợi ý có chiều sâu

Một hồ sơ đủ để luyện phỏng vấn có thể chọn:

- **Case 1 — MM–FI P2P:** PO → GR → IR → clearing; đối chiếu GR/IR và account determination.
- **Case 2 — SD–FI O2C:** Sales Order → Delivery → PGI → Billing → AR clearing; kiểm pricing, VAT và COGS.
- **Case 3 — CO hoặc PP:** xác định cost center/internal order hoặc production order, phân biệt configuration với master/transaction, chỉ rõ phần chưa có dữ liệu thật.

Chỉ cần hai case **được chứng minh sâu** còn tốt hơn sáu case không có test result. Nếu chỉ làm lab FI/MM, vẫn có thể nhắc kiến thức SD/CO/PP nhưng phải nói rõ **“kiến thức/thiết kế tham khảo, chưa trực tiếp triển khai”**.

## 4. Hồ sơ dự án mô phỏng dùng chung cho buổi trình diễn

### 4.1. Chốt các giả định để mọi phép tính có thể kiểm lại

Đặt tên lab giả định **`LAB-SAP-FUNCTIONAL-2027`**, dùng môi trường thử `QAS-210`, company code `1000`, currency `VND`, fiscal period **01/2027**. Dữ liệu có thể được tạo trong sandbox được cấp quyền hoặc chỉ mô phỏng bằng bảng tính và tài liệu khi không có SAP.

| Thuộc tính | Case P2P | Case O2C |
|---|---|---|
| Process ID | `PROC-P2P-01` | `PROC-O2C-01` |
| Company code | `1000` | `1000` |
| Plant / storage location | `P100 / RM01` | `P100 / FG01` |
| Đối tác | Vendor `SUP-020` | Customer `CUS-020` |
| Material | `RM-VALVE-01` | `FG-PUMP-01` |
| Đơn vị | `EA` | `EA` |
| Chứng từ gốc | PO `4500098800/10` | Sales order `5000098800/10` |
| Thuế giả định | **10%**, được xử lý riêng ở FI | **10%**, được xử lý riêng ở FI |
| Tiền tệ | `VND`, không có FX | `VND`, không có FX |
| Trạng thái đầu | Chưa GR, stock vật tư case = 0 EA | Finished goods tồn đầu = **20 EA** trong fixture |
| Phạm vi kiểm | PO, GR 60 EA, invoice 60 EA | Sales 20 EA, delivery/PGI, billing |

**Không trộn vật tư của hai case:** `RM-VALVE-01` là vật tư mua ở P2P; `FG-PUMP-01` là thành phẩm được bán trong O2C, có tồn kho đầu kỳ giả định riêng. Không suy rằng 60 EA mua đã biến thành 20 EA thành phẩm. Để chứng minh mối liên hệ PP giữa raw material và finished goods cần thêm BOM, production order, goods issue/receipt và định giá — không thuộc phép tính hai case độc lập này.

Thuế suất 10% ở bảng là **giả định chỉ cho học tập**, không đại diện mức thuế bắt buộc cho mặt hàng cụ thể ngoài thực tế. Giá trị stock, chi phí, FI accounts được mô phỏng; trên tenant thật phải lấy baseline từ cấu hình và chính sách kế toán có hiệu lực.

### 4.2. Chuỗi traceability tối thiểu

```mermaid
flowchart LR
    A[Business requirement] --> B[Approved design and configuration scope]
    B --> C[Client/environment and permission]
    C --> D[Test case and isolated fixture]
    D --> E[Source business documents]
    E --> F[Accounting/controlling postings]
    F --> G[Expected vs actual reconciliation]
    G --> H[Defect or sign-off with limitations]
```

Không tạo hồ sơ chỉ có **ảnh cấu hình** mà không có luồng tài liệu và số liệu thực tế. Cũng không tạo hồ sơ chỉ có **FI document** mà thiếu yêu cầu gốc và quyền thực hiện: document posted không chứng minh cá nhân đã đổi đúng cấu hình hoặc được phép đổi.

## 5. Case trình diễn 1 — MM–FI: từ PO đến GR/IR và AP

### 5.1. Dữ liệu và tài khoản minh họa

Mua **100 EA × 100.000 VND/EA** của vật tư `RM-VALVE-01`, PO item `4500098800/10`. Net PO **10.000.000 VND**. Nhận trước **60 EA**, hóa đơn nhà cung cấp đúng phần nhận; VAT đầu vào 10% giả định được khấu trừ. Không có freight, price difference, FX, withholding hoặc giao dịch khác trên fixture.

| G/L hoặc đối tượng | Mã mô phỏng | Vai trò |
|---|---|---|
| Inventory account | `150100` | Ghi giá trị tồn kho |
| GR/IR clearing | `191100` | Đối chiếu nhận hàng và hóa đơn theo PO item |
| Input VAT | `133100` | Thuế đầu vào được khấu trừ trong ví dụ |
| Vendor/AP reconciliation | `331100` | Công nợ nhà cung cấp |
| Bank hoặc bank clearing | `112100` | Giả định sử dụng cho thanh toán; trong thực tế có thể có clearing riêng |

**Giới hạn:** số G/L là cấu hình mô phỏng, không phải tài khoản mặc định của SAP. Đường hạch toán phụ thuộc valuation class, chart of accounts, valuation grouping/account modifiers, price control, GR-based invoice verification, tax code, tolerance, payment method và bank processing. Kiểm chứng phải dựa trên baseline **của đúng tổ chức và chứng từ**, không áp các mã này lên production khác.

### 5.2. Các bước và số dư có thể kiểm độc lập

| Bước | Nghiệp vụ | Expected accounting/stock | Evidence |
|---|---|---|---|
| `P2P-01` | Tạo PO 100 EA, giá 100.000 VND | PO net **10.000.000**; chưa phát sinh FI/AP chỉ vì tạo PO | PO header/item, source, account assignment |
| `P2P-02` | GR `101` 60 EA, valuated | **Nợ Inventory 150100 6.000.000 / Có GR/IR 191100 6.000.000**; stock +60 EA | Material doc, FI doc, PO history, stock |
| `P2P-03` | IR 60 EA, tax 10% | **Nợ GR/IR 191100 6.000.000 + Nợ Input VAT 133100 600.000 / Có Vendor AP 331100 6.600.000** | Logistics invoice, FI doc, vendor open item |
| `P2P-04` | Payment invoice1 theo quyền và approval | **Nợ AP 331100 6.600.000 / Có Bank hoặc clearing 112100 6.600.000** trong mô hình đơn giản | Payment/clearing doc và trạng thái AP |

Các snapshot kiểm:

```text
PO: 100 EA × 100.000 = 10.000.000 VND (chưa ghi FI chỉ từ PO)
Sau GR1: stock 60 EA; Inventory +6.000.000;
         GR/IR 191100 Có ròng 6.000.000; AP = 0
Sau IR1: Input VAT +600.000; AP open = 6.600.000;
         GR/IR 191100 net = 0 cho phần GR/IR đã match
Sau Payment1: AP open của invoice = 0 nếu được clear đúng chứng từ;
               Bank/bank clearing outflow = 6.600.000
```

**Đối chiếu đúng:** xem **từng G/L, PO/item, số lượng, chứng từ**. Một FI document có tổng Nợ bằng Có chưa bảo đảm dòng GR/IR đã vào **đúng** `191100`. Số dư G/L net 0 cũng không tự chứng minh **open-item clearing** đã được thực hiện hoặc mọi PO item đều khớp; cần thêm kiểm tra item level.

### 5.3. Trình bày phạm vi cấu hình trong CV/hồ sơ

| Loại công việc | Cách mô tả có kiểm chứng | Bằng chứng phù hợp |
|---|---|---|
| FI/MM functional design | Xác định document flow, rule valuated GR, account determination và sự kiện ghi AP | Requirement, as-is/to-be, process flow |
| SAP configuration lab | Cấu hình thử hoặc **kiểm** `BSX`/`WRX` theo thiết kế tại đúng hệ thống giả lập | Config snapshot được phép, key, transport nếu thực sự có |
| Test execution | Viết/chạy test P2P từ PO→GR→IR theo quyền QAS | Test run, material/FI/logistics document IDs, expected/actual |
| Defect analysis | Truy sai lệch tài khoản, thuế, GR/IR, quantity tolerance hoặc AP | Incident/defect ID, root cause, retest evidence |
| Production deployment | Chỉ nêu nếu **thực sự được tham gia và có quyền/bằng chứng** | Approved change, release log, business sign-off |

Khi phỏng vấn hỏi **“Bạn cấu hình OBYC chưa?”**, nếu chỉ kiểm chứng trong QAS thì trả lời chính xác: **“Tôi hiểu và kiểm account determination theo valuation/chart/config keys; trong case này tôi trực tiếp đối chiếu GR/IR, còn thay đổi cấu hình do owner khác thực hiện.”** Đó là câu trả lời tốt hơn việc tự nhận “đã sửa OBYC” không có bằng chứng.

### 5.4. Nhánh lỗi độc lập để thể hiện tư duy kiểm chứng

**Chỉ thay một yếu tố:** GR ghi Có GR/IR `191100` **6.000.000**, còn IR ghi Nợ tài khoản **`191199`** 6.000.000, các dòng VAT/AP và stock khác đúng.

| Kiểm soát | Kỳ vọng | Actual sai |
|---|---|---|
| `191100` sau GR+IR | **0** | **Có ròng 6.000.000 VND** |
| `191199` | **0** | **Nợ ròng 6.000.000 VND** |
| AP open | **6.600.000** | **6.600.000** |
| Stock | **60 EA** | **60 EA** |
| FI document cân? | Có | Có — nhưng wrong account |

**Cách trình diễn lỗi:** mở flow và line items; mô tả expected vs actual; nêu phạm vi/config keys và câu hỏi cần kiểm ở FI/MM; lập defect với PO/item, company code, plant, G/L, document year và log; không tự post journal bù để “xóa lỗi” hoặc kết luận lỗi chỉ từ một ảnh. Sau fix cần fixture mới, retest và regression trong phạm vi valuation/account determination liên quan.

## 6. Case trình diễn 2 — SD–FI: từ sales order đến billing và AR

### 6.1. Dữ liệu cho nghiệp vụ bán hàng

Trong case O2C riêng, bán **20 EA** của `FG-PUMP-01` cho `CUS-020`, giá bán **500.000 VND/EA**, doanh thu thuần trước thuế **10.000.000 VND**, thuế đầu ra giả định **1.000.000 VND**, công nợ gộp **11.000.000 VND**. Tồn kho ban đầu `FG-PUMP-01 = 20 EA`, giá vốn được phê duyệt cho fixture là **300.000 VND/EA**, tổng **6.000.000 VND**. Không có giảm giá, freight, revenue recognition đặc thù, trả hàng hoặc FX.

| Bước | Sự kiện | Expected logistics/FI | Bằng chứng |
|---|---|---|---|
| `O2C-01` | Tạo Sales Order 20 EA | Sales order net **10.000.000 VND**; bản thân tạo SO không mặc định ghi AR/revenue | SO item, price conditions, partner/sales area |
| `O2C-02` | Outbound delivery, picking theo quy trình | Delivery status, số lượng 20 EA; chưa khẳng định PGI khi mới tạo delivery | Delivery flow, picking/status |
| `O2C-03` | Post Goods Issue (PGI) 20 EA | Stock FG giảm **20 EA**; **Nợ COGS 6.000.000 / Có Inventory FG 6.000.000** theo định giá của case | Material document, FI/CO lines, stock |
| `O2C-04` | Billing 20 EA và FI posting | **Nợ Customer AR 11.000.000 / Có Revenue 10.000.000 / Có Output VAT 1.000.000** | Billing document, FI doc, AR open item, tax lines |
| `O2C-05` | Thu tiền và clearing đúng invoice | **Nợ Bank/bank clearing 11.000.000 / Có Customer AR 11.000.000** trong mô hình đơn giản | Incoming payment/clearing, AR open item |

Các account numbers và tax procedures không được mặc định giữa hai case. **PGI COGS 6 triệu** phải xuất phát từ valuation của `FG-PUMP-01`, không lấy giá bán 10 triệu làm COGS. Kết quả lãi gộp của case, trước mọi chi phí bán hàng và chi phí khác, là:

```text
Net Revenue = 20 × 500.000 = 10.000.000 VND
COGS        = 20 × 300.000 =  6.000.000 VND
Gross profit                   4.000.000 VND
Output VAT                    1.000.000 VND
Customer AR gross             11.000.000 VND
Stock quantity after PGI      0 EA
```

Không xem VAT 1 triệu là doanh thu hoặc lợi nhuận. Cũng không mặc nhiên coi SO, delivery, PGI và billing luôn phát sinh theo cùng một thứ tự trong mọi quy trình SD; bài đang mô tả **một mẫu O2C tiêu chuẩn** đã định nghĩa.

### 6.2. Điều cần nói khi trình diễn SD–FI

Đặt câu hỏi: pricing condition nào hình thành net, tax được xác định ra sao, sales area và customer/BP master có đúng, giao hàng và PGI đã xảy ra chưa, billing có accounting document không, FI reconciliation account của customer có chính xác và AR đã cleared hay mới open? Một screenshot tổng doanh thu **10 triệu** không chứng minh stock đã giảm **20 EA** hay COGS đã ghi **6 triệu**.

Nếu muốn đưa vào hồ sơ một KPI **gross margin 40%**, phải nêu rõ công thức là `Gross profit 4.000.000 / Net revenue 10.000.000 × 100 = 40%`. Đây là kết quả **chỉ của case O2C**, không phải lợi nhuận gộp toàn công ty.

### 6.3. Nhánh lỗi khác nhau, không gộp với P2P

**Case O2C-A (độc lập):** billing đã post AR **11 triệu** và VAT **1 triệu**, nhưng revenue bị map sang tài khoản sai; cần đối chiếu account determination theo sales organization/customer/material/account assignment và FI line items. Bút toán vẫn cân, nhưng báo cáo doanh thu có thể sai nhóm tài khoản.

**Case O2C-B (độc lập):** billing đúng **10 triệu net**, nhưng PGI chưa post; FI revenue/AR có thể tồn tại trong một số scenario không đồng nghĩa stock/COGS đã hoàn tất. Cần kiểm document flow và chính sách billing relevance; không khẳng định một hành vi cố định cho mọi loại billing.

**Case O2C-C (độc lập):** customer payment đã nhận nhưng AR vẫn open; kiểm clearing document, đúng customer, bank statement/clearing status và allocation rule. Nhận tiền không tự động bảo đảm đã clear đúng invoice.

## 7. Chọn case CO, PP hoặc logistics để thể hiện giới hạn chuyên môn

### 7.1. Case CO: chi phí vào đúng cost object

Giả sử một hóa đơn dịch vụ nội bộ mô phỏng có **net 2.000.000 VND**, input VAT được khấu trừ giả định 10% **200.000 VND**, gross AP **2.200.000 VND** và cost center `CC-PROD-01` đã hợp lệ. Nếu theo thiết kế khoản chi được hạch toán vào expense và cost center:

```text
Dr Expense             2.000.000 VND  (CO cost center CC-PROD-01)
Dr Input VAT             200.000 VND
Cr Vendor/AP           2.200.000 VND
```

Điểm kiểm: cost center hợp lệ theo company code/controlling area, posting date, expense account/cost element, trạng thái CO actual, tax code và FI/CO reconciliation. Nếu cost center thuộc `CC-ADMIN-01` thay vì `CC-PROD-01` sau posting, FI có thể vẫn cân **2,2 triệu** nhưng quản trị chi phí sai. Khi mô tả hồ sơ, nêu rõ bạn kiểm **master data/derivation/substitution**, hay trực tiếp cấu hình allocation cycle nếu thực sự có.

### 7.2. Case PP: không đánh tráo khả năng kiểm quy trình với cấu hình sản xuất sâu

Một production order có thể dùng **BOM, routing, work center, production version, order type, confirmation, goods issue/backflush, goods receipt** và settlement tùy thiết kế. Để chứng minh năng lực PP, cần cho thấy **đã kiểm master, điều kiện sử dụng, planned vs actual consumption, stock movement, variance/CO posting** như thế nào. Không chỉ mở được production order rồi tuyên bố đã cấu hình **MRP/production costing**.

Ví dụ đề xuất (chưa cấu hình/chưa chạy trong hai case chính): planned raw material **5 EA** cho 1 thành phẩm, thực tế xác nhận tiêu hao **6 EA**. Quantity variance **+1 EA**; ý nghĩa chi phí cần thêm giá vật tư, BOM, công đoạn, chính sách backflush và cách costing hợp lệ. Không tự suy từ chênh quantity sang một số tiền nếu chưa có price/valuation.

### 7.3. Case logistics: tách quantity khỏi FI value

Warehouse task được xác nhận hoàn tất chưa đủ kết luận Inventory value đã đổi: tùy chuyển động, loại kho và tích hợp, **warehouse physical movement** có thể không phát sinh FI ngay. Hồ sơ cần chứng minh IM material document, EWM/WM references, stock type, storage location và FI document **nếu** nghiệp vụ có valuation posting. Mô tả phạm vi “kiểm warehouse execution” không tự động tương đương “tôi cấu hình FI account determination”.

## 8. Quyền thử nghiệm: phần bắt buộc phải trả lời trong phỏng vấn

### 8.1. Quyền theo môi trường và hành động

| Hành động | DEV | QAS/UAT | PREPROD | PRD |
|---|---|---|---|---|
| Xem cấu hình, chứng từ, log | Theo quyền dev/functional | Theo test role | Theo role kiểm nghiệm | Chỉ đúng quyền và mục đích công việc |
| Thay cấu hình FI/MM/SD/CO | Owner được cấp quyền và change phê duyệt | Thường kiểm effective config; sửa trực tiếp chỉ nếu quy trình cho phép | Hạn chế, dùng change/transport có kiểm soát | **Không tự sửa trực tiếp** khi không có emergency change được phê duyệt |
| Tạo PO, GR, IR, SO, billing thử | Trong fixture/tenant được cấp quyền | Cho phép trên dữ liệu thử độc lập | Theo rehearsal được duyệt | **Không tạo giao dịch giả để demo** |
| Chạy payment, clearing hoặc hủy chứng từ | Dữ liệu giả, quyền tách biệt | Chỉ trong test case được cấp quyền | Chỉ theo runbook dry run | Giao dịch thật theo ủy quyền, SoD và kiểm soát ngân hàng |
| Import transport / activate change | Basis/release owner | Basis/release owner | Basis/release owner | Người vận hành được phê duyệt trong window chính thức |
| Cấp user/role hoặc vượt SoD | Không mặc nhiên thuộc functional tester | Security owner phê duyệt và kiểm negative role | Theo role rehearsal | Không làm ngoài quy trình Security/Compliance |
| Export screenshot/bằng chứng | Theo data governance | Với dữ liệu thử/được che | Hạn chế và kiểm quyền | Chỉ dữ liệu được phép, lưu ở kho evidence có kiểm soát |

**Đây là ma trận mô hình, không phải giấy phép mặc định.** Ngay cả DEV cũng không cho phép tùy ý sửa mọi cấu hình. Quyền theo SAP authorization objects, business roles, company code, organizational assignment, loại chứng từ và các hoạt động cụ thể; cần phân biệt **quyền xem dữ liệu**, **quyền thay cấu hình**, **quyền post** và **quyền phê duyệt**.

### 8.2. SoD và cách giải thích khi được hỏi

**Segregation of Duties (SoD)** yêu cầu phân tách nhiệm vụ có thể tạo rủi ro khi một người tự hoàn tất cả chuỗi. Ví dụ:

- Người tạo/sửa thông tin thanh toán nhà cung cấp **không mặc nhiên** có quyền phê duyệt và thực hiện payment.
- Người sửa cấu hình posting hoặc account determination **không nên tự phê duyệt độc lập kết quả UAT của chính thay đổi ấy** nếu quy trình yêu cầu review.
- Người tạo PO/GR/IR trong môi trường test có thể cần vai trò riêng; negative tests phải chứng minh user **không được cấp quyền** thật sự bị chặn.
- Người thực hiện import transport cần có change approval; **functional consultant sở hữu requirement không mặc nhiên là Basis operator**.

Nếu người phỏng vấn hỏi “**Bạn có thể truy cập production không?**”, câu trả lời đúng phải mô tả **vai trò và phạm vi thực tế**, ví dụ “Tôi được quyền đọc tài liệu FI và kiểm log dưới role hỗ trợ, không có quyền đổi OBYC hoặc chạy payment; yêu cầu thay đổi phải qua change owner và Basis.” Không tiết lộ username nội bộ, credential hoặc thông tin access nhạy cảm.

### 8.3. Permission evidence không được bịa

Một test quyền có hai nhánh:

| Test | User/role mô phỏng | Expected | Evidence |
|---|---|---|---|
| Positive | `ROLE_MM_QAS_POST` | Có thể post GR theo plant được cấp trong QAS | Material doc và authorization result |
| Negative | `ROLE_MM_QAS_VIEW` | Xem PO được nhưng **không được post GR** | Authorization denial/log không nhạy cảm |
| Sensitive step | `ROLE_AP_TEST_VIEW` | Không được duyệt/chạy payment thực hiện | Access denial đúng test policy |
| Release control | `ROLE_FUNCTIONAL_QAS` | Không có quyền import production transport | Approval/RACI và role evidence |

Không chụp/đính kèm thông tin hệ thống nhạy cảm hoặc cố tìm cách vượt quyền. Nếu thiếu quyền thử một nhánh, đánh dấu **`BLOCKED-BY-ACCESS`** với owner phê duyệt, không tự ghi `PASS`. Một user được cấp role rộng để xử lý khẩn cấp cũng không chứng minh SoD thiết kế chuẩn đã đạt.

## 9. Bằng chứng: mạnh, yếu, hợp lệ và không hợp lệ

### 9.1. Bốn lớp bằng chứng phải nối được

| Lớp | Ví dụ | Điều chưa được chứng minh nếu chỉ có lớp này |
|---|---|---|
| **1. Requirement/approved design** | `REQ-P2P-01` quy định net GRIR, tax và stock; process map | Chưa chứng minh đã triển khai/chạy |
| **2. Configuration/data readiness** | Target plant, account keys, material/BP, posting period, approved role | Chưa chứng minh posting/runtime hoạt động |
| **3. Execution evidence** | Test run, user, tenant, build, PO, GR, IR, SO, PGI, billing, status | Chưa chứng minh tất cả FI/CO accounts và amounts đúng |
| **4. Reconciliation/sign-off** | FI G/L line items, tax/AP/AR, stock/CO, expected vs actual, defect/retest, process owner | Chỉ xác nhận **đúng scope và build đã test**, không tự bao phủ production ngoài scope |

Ví dụ **bằng chứng yếu**: ảnh màn hình `Document posted` không ghi doc number/fiscal year; số dư tổng của hai G/L cộng net 0; bản slide ghi “all tests passed” nhưng không có test case; một ảnh lộ dữ liệu khách hàng không được phép; câu trả lời chỉ liệt kê mã transaction.

Ví dụ **bằng chứng mạnh**: `REQ-P2P-01 ↔ TC-P2P-02 ↔ RUN-QAS-001 ↔ PO item ↔ GR material doc ↔ IR invoice ↔ FI GR/IR line item 191100 ↔ reviewer sign-off`. Nếu thiếu bất kỳ mắt xích, ghi **`pending evidence`** thay vì tự lấp bằng phỏng đoán.

### 9.2. Một bản ghi evidence có thể kiểm độc lập

```yaml
caseId: LAB-P2P-01
type: SIMULATION
moduleScope: MM-FI
myRole: Functional test designer and executor in sandbox
requirement: REQ-P2P-01
system: QAS
client: "210"
build: LAB-BUILD-01
companyCode: "1000"
fiscalPeriod: "2027-01"
purchaseOrderItem: "4500098800/10"
testCase: TC-P2P-02
runId: RUN-QAS-001
expected:
  receivedQuantityEA: 60
  inventoryDebitVND: 6000000
  grIrCreditAtGRVND: 6000000
  grIrDebitAtIRVND: 6000000
  inputVatDebitVND: 600000
  vendorApCreditVND: 6600000
  grIrNetAfterIRVND: 0
actual:
  status: NOT_YET_EXECUTED
  documentRefs: []
  evidenceRef: null
review:
  owner: FI-MM process owner
  approval: PENDING
```

Các trường ở đây chỉ là **mẫu hồ sơ**, không phải YAML mà người học phải ghi vào hệ thống thật. `actual` cố ý là **`NOT_YET_EXECUTED`** và `approval: PENDING`: dù expected đã có số, không thể đánh `PASSED` khi chưa có chứng từ/quan sát thực.

### 9.3. Quy tắc bảo mật khi xây portfolio

1. Dùng **mã giả** cho company, plant, G/L, vendor/customer, project và chứng từ nếu không được phép trích dữ liệu thật.
2. Xóa/che customer name, tax ID, bank account, email, user ID, giá hợp đồng, URL hệ thống, SAP SID thực hoặc log nhạy cảm theo chính sách.
3. Không chia sẻ kết quả lỗi bảo mật, cấu trúc role quá chi tiết hoặc secrets có thể giúp người khác vượt kiểm soát.
4. Nếu một case đã được che thông tin, phải giải thích số liệu là **sanitized sample**; không biến nó thành bằng chứng thực tế khó kiểm.
5. Ghi người sở hữu tài liệu, ngày, version, độ tin cậy và điều kiện công bố; không chụp ảnh production ngoài quyền.

## 10. Kịch bản trình diễn trước người phỏng vấn hoặc hội đồng

### 10.1. Một narrative ngắn có thứ tự

Một bài trình diễn có thể tổ chức theo sáu pha, mỗi pha có mục tiêu và vật chứng:

| Pha | Điều cần cho người xem thấy | Đầu ra |
|---|---|---|
| **A. Giới thiệu** | Hệ thống/sandbox, giả định, vai trò bản thân, điều chưa được phép thử | Scope/permission statement |
| **B. Requirement** | Vì sao cần đối chiếu GR/IR hoặc O2C; expected đã được duyệt | Requirement + acceptance criteria |
| **C. Thiết kế** | Config keys, master data, FI/MM/SD integration, dependency | Process diagram + config checklist |
| **D. Test** | Tiền điều kiện, PO/GR/IR hoặc SO/PGI/Billing; actual references | Test run, document flow |
| **E. Đối chiếu** | Tính lại net/tax/gross, stock, AR/AP, clearing và trạng thái | Bảng số và FI lines |
| **F. Giới hạn và học được** | Defect/risks, quyền, SoD, điều kiện retest, chưa production | Honest conclusion + next test |

Nếu có màn hình SAP hợp lệ thì chỉ thao tác trong **môi trường/role được ủy quyền**. Nếu không có SAP access, dùng ảnh đã được phép hoặc flowchart và dữ liệu mô phỏng, nói rõ **“đây là walkthrough trên fixture, chưa post live”**. Cách trình diễn vẫn có giá trị học thuật khi phép tính, nghiệp vụ và điều kiện kiểm được giải thích đầy đủ.

### 10.2. Đoạn trình bày mẫu theo phương pháp STAR

> **Situation:** “Trong lab MM–FI, một invoice được ghi sổ cân nhưng GR/IR ở account `191100` vẫn dư Có 6 triệu VND sau IR 60 EA.”  
> **Task:** “Tôi được giao thiết kế và chạy đối chiếu theo PO item tại QAS; không có quyền đổi cấu hình production.”  
> **Action:** “Tôi truy PO history, material document GR, logistics invoice và FI line items; so expected debit `191100` với actual debit sai `191199`, mở defect cho FI/MM config owner.”  
> **Result:** “Tôi chứng minh được lỗi là lệch account dù FI net cân. Trạng thái chỉ được ghi *retest passed* khi owner deploy fix và tôi chạy bộ chứng từ mới; chưa có bằng chứng thì không nói lỗi đã được xử lý.”

Đây là **kịch bản trả lời giả lập**, không phải lời xác nhận người học đã xử lý sự cố production. Khi dùng cho CV thật, phải thay đúng vai trò, sự kiện và kết quả đã xảy ra, hoặc giữ nhãn `lab project`.

## 11. Bộ câu hỏi phỏng vấn theo phân hệ và quyền thử

### Nhóm A — Scope/configuration

**Q1. “Bạn đã cấu hình gì trong SAP, hay chỉ chạy test?”**  
Trả lời theo từng case, client và trạng thái: “Tôi sở hữu phần thiết kế/test case và đối chiếu FI; consultant senior cấu hình account determination. Tôi kiểm G/L hiệu lực và chứng từ ở QAS, không đổi trực tiếp PRD.” Nếu thực sự trực tiếp cấu hình DEV, nêu object/key, approval/transport và test result; không trả lời bằng danh sách module.

**Q2. “Khác biệt giữa SPRO/configuration, master data và transaction data?”**  
Configuration xác định quy tắc nghiệp vụ; master data là dữ liệu tham chiếu như material/BP/cost center; transaction data là PO/GR/IR/billing/FI docs. Một transport Customizing **không mặc nhiên** vận chuyển material master hay PO. Cần xác minh tính client-dependent/cross-client và cách provisioning theo đối tượng cụ thể.

**Q3. “Bạn kiểm được GR/IR đúng khi FI document cân?”**  
Phải so **PO item + account + value + status**: GR credit `191100` 6m, IR debit cùng G/L 6m; không để `191100` Có 6m và `191199` Nợ 6m chỉ vì hai dòng cộng net 0.

**Q4. “Account determination sai thì bạn sửa ở đâu?”**  
Không đoán một nơi duy nhất; kiểm chart of accounts, valuation grouping, valuation class, transaction keys, account modifiers, company code/plant, posting scenario và extension. Phân biệt quyền **đề xuất root cause** với quyền **thay cấu hình**; phải có change owner, transport và regression.

**Q5. “CO actual cost sai cost center nhưng FI cân, đó có là defect?”**  
Có thể là defect nếu trái baseline cost assignment: kiểm cost center/master validity, FI line/account assignment, derivation/substitution hoặc allocation. FI cân **không** chứng minh cost object đúng.

### Nhóm B — Process và chứng từ

**Q6. “PO có tạo FI/AP ngay không?”**  
Trong P2P vật tư mua tồn kho của case, **tạo PO tự nó không ghi Inventory hoặc Vendor/AP**; valued GR ghi Inventory/GRIR, IR ghi GRIR/VAT/AP, payment giảm AP. Một số nghiệp vụ đặc biệt có commitments hoặc posting khác, phải nêu scenario.

**Q7. “Sales Order, PGI và Billing tác động FI thế nào?”**  
Sales order thường chưa ghi AR/revenue trong case; PGI làm giảm stock và ghi COGS/inventory theo valuation; billing ghi AR/revenue/tax. Không lấy net sales làm COGS; theo O2C mẫu, COGS 6m và revenue 10m.

**Q8. “Khi nào invoice posted nhưng chưa được trả?”**  
AP open sau IR cho P2P case là 6,6m; payment posted và clearing đúng chứng từ mới làm open invoice về 0. Posted/parked/blocked for payment/open/cleared là các trạng thái khác nhau; cần kiểm đúng loại chứng từ và payment terms/tolerances.

**Q9. “Bạn đã triển khai PP hoặc EWM chưa?”**  
Trả lời theo thực tế. Nếu chỉ biết khái niệm, nêu ví dụ BOM/routing/backflush hoặc warehouse task/stock và điều kiện FI valuation, **không tự nhận đã cấu hình MRP, costing, EWM warehouse process**. Có thể nói muốn kiểm các document/status nào khi được giao lab phù hợp.

### Nhóm C — Quyền, môi trường và evidence

**Q10. “Nếu manager yêu cầu bạn post test payment trên production để chứng minh luồng?”**  
Không tạo giao dịch giả. Đề xuất dùng QAS/preprod được ủy quyền hoặc theo dõi một giao dịch thật đã được phê duyệt, kết hợp read-only/simulation nếu hỗ trợ. Quyền phê duyệt/chạy payment nằm ở business control; tuân SoD và runbook.

**Q11. “Bạn có quyền import transport?”**  
Nêu đúng quyền. Functional có thể tạo/request change, cung cấp test evidence; người import thường là Basis/release owner theo cơ chế hệ thống. Với cloud edition, phương thức triển khai khác; không khẳng định bản thân có STMS mọi nơi.

**Q12. “RC0 import có đủ nghiệm thu không?”**  
Không. Phải xác minh **đúng target/client**, effective configuration, dependencies, master/roles và business test/monitoring. Import log không chứng minh FI/MM/SD/CO postings khớp.

**Q13. “Test case thiếu quyền nhưng không lỗi nghiệp vụ, đánh Pass được không?”**  
Không. Ghi `Blocked` hoặc trạng thái tương đương với lý do/role và test owner; positive/negative authorization tests chỉ Pass khi chạy đúng user-role và assertion được xác minh.

**Q14. “Chứng cứ nào chứng minh bạn thực sự chạy UAT?”**  
Test case/requirement, run ID, tenant/build, user được che, timestamp, input fixture, PO/material/FI/logistics docs, expected/actual, defect, reviewer. Screenshot một lần nhấn Save không đủ.

**Q15. “Một defect đã sửa thì khi nào được Closed?”**  
Sau fix deploy đúng target, retest với fixture mới pass, regression đúng phạm vi đạt và người có quyền chấp nhận. Không nhầm `Ready for Retest` với `Passed` hoặc `Production Accepted`.

**Q16. “Bạn giải thích thế nào khi không có số document thật trong portfolio?”**  
Nêu rõ giả lập, trình bày logic và phép tính kiểm được, không bịa transaction IDs đã post; nếu có thực hành mà không được công bố số thật, dùng reference được che/giấy xác nhận mức phù hợp và giới hạn của bằng chứng.

## 12. Rubric tự chấm hồ sơ và câu trả lời phỏng vấn

### 12.1. Thang điểm 100 cho một hồ sơ trình diễn

| Tiêu chí | Điểm tối đa | Mức đạt |
|---|---:|---|
| **Bối cảnh, vai trò và scope chính xác** | 15 | Rõ lab/real, module, client, phần tự làm và phần phối hợp |
| **Hiểu cấu hình và data dependency** | 20 | Có rule, config keys, master data, transaction objects, version/limitation |
| **Tính đúng nghiệp vụ/FI–CO reconciliation** | 20 | Tính đúng lượng, net/tax/gross, FI G/L, stock và AR/AP |
| **Quyền thử/SoD và quản trị môi trường** | 15 | Có ma trận quyền và không đưa đề xuất test nguy hiểm lên PRD |
| **Traceability và bằng chứng actual** | 15 | Requirement → test run → document → expected/actual → approval |
| **Defect, negative/regression và kết luận giới hạn** | 10 | Biết phân biệt lỗi, blocked, pending, retest, release |
| **Trình bày rõ và trung thực** | 5 | Diễn giải được đóng góp, không giả mạo kinh nghiệm |
| **Tổng** | **100** | |

Gợi ý mức tự đánh giá: **≥85** có thể trình diễn khá hoàn chỉnh; **70–84** còn thiếu vài lớp chứng cứ hoặc regression; **dưới 70** cần hoàn thiện lại. Đây là rubric đào tạo, không phải tiêu chí tuyển dụng chính thức. **Hard-fail về trung thực và bảo mật** không được bù bằng điểm toán: nếu tuyên bố giả đã làm production hoặc tiết lộ credentials, hồ sơ phải sửa trước khi sử dụng.

### 12.2. Các câu trả lời nên tránh

| Phát biểu yếu | Phiên bản có thể kiểm |
|---|---|
| “Em biết hết FI, CO, MM, SD, PP” | “Tôi trực tiếp test MM–FI P2P và dựng fixture SD–FI O2C; PP hiện ở mức đọc và thiết kế kiểm thử” |
| “Đã cấu hình OBYC trên production” (không có quyền) | “Tôi kiểm account determination trong QAS; thay đổi production do change/Basis owner phê duyệt và thực hiện” |
| “Bút toán cân là đã đúng” | “Tôi kiểm từng G/L, PO item, stock, tax, AP/AR và trạng thái” |
| “Vì screenshot có chữ success nên Pass” | “Tôi lưu run/build, chứng từ, expected/actual và approval trước khi kết luận” |
| “Chỉ cần RC0 là go-live” | “Sau import kiểm effective config, business smoke, dependent settings, reconciliation và owner sign-off” |
| “Tạo PO giả ở PRD để chứng minh” | “Chỉ dùng sandbox hoặc giao dịch thật hợp pháp theo approval/runbook; PRD ưu tiên read-only” |

## 13. Bài tập cấu hình, dựng hồ sơ và mô phỏng phỏng vấn

**Đề bài:** dùng bộ dữ liệu ở mục 4–7. Các case P2P, O2C và CO **độc lập**, không cộng số giao dịch của chúng vào một báo cáo công ty thật; nhánh sai G/L cũng độc lập với luồng happy path. Nếu không có SAP sandbox, giải bằng tài liệu, sơ đồ và bảng số; đánh dấu actual `NOT_EXECUTED` cho phần chưa thực sự chạy.

### Bài 1 — Hồ sơ theo phân hệ

Thiết kế ba case cards: **MM–FI P2P**, **SD–FI O2C** và **CO cost center**. Với mỗi card, điền:

```text
Title:
Scenario type (Lab / Actual permitted case):
Requirement and business outcome:
Module boundaries and organization scope:
My real responsibility:
Configuration or master-data dependencies:
Authorized environment/role:
Test case and expected document flow:
Expected numeric reconciliation:
Actual document references (if really executed):
Defects/negative test:
Reviewer/sign-off/limitation:
```

Với case CO, giải thích vì sao hóa đơn dịch vụ 2,2 triệu VND có thể cân FI nhưng vẫn sai CO nếu hạch toán nhầm cost center.

### Bài 2 — Tính P2P và xác định lỗi

1. Tính net PO, net GR1, VAT IR1 và gross AP; lập FI entries cho GR và IR của fixture.
2. Khi GR Có `191100` 6 triệu còn IR Nợ `191199` 6 triệu, tính số dư từng G/L. Viết defect title và ít nhất sáu trường evidence để tái hiện.
3. Sau sửa lỗi, test chỉ hiển thị `Post successful`, không có FI line details: nên ghi Pass, Fail hay Pending? Cần chứng cứ nào?
4. Nêu vì sao `payment posted` không tự chứng minh một invoice đã cleared đúng, hoặc một bank statement đã reconciled.

### Bài 3 — Tính O2C và ranh giới SD–FI

1. Tính sales net, VAT, AR gross, COGS, gross profit và gross margin.
2. Ghi mốc tài liệu nào xác nhận stock đã giảm và mốc nào xác nhận doanh thu/AR đã ghi.
3. Nếu billing FI cân nhưng revenue vào account sai, có thể kết luận O2C pass không? Liệt kê những config/master keys cần kiểm trước khi phân công root cause.
4. Nếu production không có quyền tạo SO thử, nêu cách chứng minh hậu kiểm an toàn và nhãn evidence còn pending.

### Bài 4 — Mô phỏng phân quyền và SoD

Một người trong QAS có role chỉ **xem** PO và FI, được giao test “post GR 60 EA”. Họ không post được. Một quản lý đề nghị mượn user admin để chạy thay.

1. Phân loại trạng thái test lúc đó.
2. Phương án xin role/ủy quyền hợp lệ và cách ghi negative/positive role checks.
3. Vì sao dùng user admin không ghi lại scope có thể làm hỏng kết quả UAT?
4. Kịch bản tương tự trên PRD cần được xử lý ra sao?

### Bài 5 — Mock interview và đánh giá độ tin cậy

Chọn sáu câu Q1–Q16, bắt buộc có một câu scope, một câu FI/MM hoặc SD/FI, một câu SoD, một câu evidence và một câu defect/transport. Trả lời theo **“vai trò → thao tác → kết quả số liệu → bằng chứng → giới hạn”**. Người nghe chấm theo rubric mục 12; mỗi câu cần có ít nhất một assertion có thể kiểm và một giới hạn trách nhiệm đúng thực tế.

### Bài 6 — Phân loại bằng chứng của một case chưa hoàn tất

Giả sử team chỉ có: requirement, screenshot config DEV, bản test case ở QAS **chưa chạy**, và thông báo một transport đã release nhưng **chưa import QAS**. Người trình bày nói **“Tôi đã hoàn tất end-to-end QAS và ready go-live.”**

Hãy chỉ ra từng tuyên bố không được chứng minh; lập trạng thái thay thế, danh sách bước phải làm để đạt **QAS test pass**, và điều kiện bổ sung để nói **PRD accepted**. Không suy từ release transport sang kết quả vận hành.

## 14. Đáp án tham khảo và cấu trúc tự phản biện

<details>
<summary>Mở phần đáp án sau khi tự tính số và hoàn thành mock interview</summary>

### Bài 1

- **P2P:** scope MM purchasing/inventory và FI/AP, đầu vào PO 100 EA, GR/IR 60 EA, reconciliation `191100`, đúng role QAS, phân biệt owner config với executor test.
- **O2C:** scope SD Sales/Shipping/Billing và FI/AR, stock/COGS sau PGI, doanh thu/thuế/AR sau billing; không gắn quyền payment/customer master ngoài thực tế nếu chưa có.
- **CO:** Nợ Expense **2.000.000**, Nợ Input VAT **200.000**, Có AP **2.200.000**; cost center expected **`CC-PROD-01`**. Nếu posted vào `CC-ADMIN-01`, **FI vẫn cân nhưng cost reporting sai**, cần kiểm cost object assignment, master validity và CO line/cost reports.
- Một card chỉ có **expected** và chưa có chứng từ thực phải ghi `NOT_EXECUTED`/`PENDING_EVIDENCE`, không gắn nhãn `PASSED`.

### Bài 2

| Đại lượng | Kết quả |
|---|---:|
| PO 100 × 100.000 | **10.000.000 VND** |
| GR1 60 × 100.000 | **6.000.000 VND** |
| VAT IR1 10% | **600.000 VND** |
| Vendor/AP gross IR1 | **6.600.000 VND** |

- **GR:** Dr Inventory `150100` 6m / Cr GRIR `191100` 6m. **IR:** Dr GRIR `191100` 6m + Dr Input VAT `133100` 0,6m / Cr AP `331100` 6,6m.
- **Wrong mapping:** `191100` còn **Có 6m**, `191199` **Nợ 6m**; cộng net bằng 0 không chứng minh đúng account.
- Defect cần system/client/build, company code/plant, PO/item, material, material/FI/logistics docs, expected/actual account lines, user/timestamp, root cause hypothesis và owner.
- Screenshot `Post successful` **chưa đủ để Pass** nếu assertion về G/L chưa được kiểm; trạng thái **Pending verification/Incomplete** (hoặc Blocked tùy nguyên nhân) cho đến khi có line items. Payment posted không thay thế kiểm invoice clearing và bank reconciliation.

### Bài 3

- **O2C:** net **10.000.000**, VAT **1.000.000**, AR gross **11.000.000**, COGS **6.000.000**, profit **4.000.000 VND**, gross margin **40%**.
- PGI và material/FI documents chứng minh stock/COGS; billing và FI docs chứng minh AR/revenue/output tax; incoming payment/clearing chứng minh AR settled nếu đúng invoice.
- Revenue G/L sai là defect nếu trái baseline, dù FI cân. Kiểm sales area, material/customer account assignment groups, pricing/tax, account determination procedure, billing type, G/L determination configuration, và mọi extension liên quan.
- PRD: read-only effective config, monitor chứng từ thật hợp pháp đầu tiên, so document flow/FI reconciliation; nếu chưa phát sinh thì ghi `PENDING-FIRST-REAL-TRANSACTION` với owner và deadline đã duyệt.

### Bài 4

- Người chỉ có role xem, không post được: nếu test cần **positive GR posting** thì case đang **Blocked by authorization/prerequisite**, trừ khi chính role xem là đối tượng **negative security test** thì việc bị chặn có thể là expected/pass cho test riêng.
- Xin role test phù hợp qua Security/SoD owner, ghi authorization và expiry nếu tạm thời; chạy lại với test user đúng scope. Không mượn admin vì sai role, phá bằng chứng phân quyền và không chứng minh user nghiệp vụ thật có thể chạy.
- PRD không mượn quyền rộng hoặc tạo GR giả. Dùng rehearsal ở môi trường cho phép; PRD chỉ thực hiện giao dịch thật theo approval và hậu kiểm an toàn.

### Bài 5

Một câu trả lời đạt có cấu trúc: **Tôi làm gì / quyền ở đâu → thiết kế hay thao tác nào → kết quả mong đợi và số kiểm → chứng từ/log nào → phần chưa xác minh**. Không được dùng một thành quả của team để tự nhận là phần việc cá nhân. Người phỏng vấn có thể hỏi thêm **“Bạn biết số dư 191100 net 0 do quy trình nào?”** hoặc **“Ai sở hữu sign-off?”** để thử khả năng truy nguyên.

### Bài 6

- Có requirement và cấu hình DEV **không chứng minh** transport đã import đúng QAS; test case chưa thực hiện **không có kết quả QAS**; transport released **không đồng nghĩa business sign-off**.
- Trạng thái đúng: `DESIGN/DEV EVIDENCE AVAILABLE`, `QAS TEST NOT EXECUTED`, `TRANSPORT RELEASED; QAS IMPORT PENDING`, `NO GO-LIVE EVIDENCE`.
- Để được QAS Pass: import đúng system/client, kiểm dependency/effective configuration, chuẩn bị master/roles, chạy positive/negative và regression theo scope, lưu FI/logistics document refs, đối chiếu, giải defect và có owner sign-off.
- Để PRD accepted: thêm approval cutover, đúng target, safe configuration/monitoring checks, xác nhận nghiệp vụ thật đầu tiên khi có, reconciliation và hypercare handoff. Không dựng giao dịch production giả để tạo ảnh.

</details>

## 15. Checklist bàn giao hồ sơ tư vấn SAP Functional

- [ ] Mỗi case ghi **lab hay trải nghiệm thực**, module, organization scope, thời điểm và release/build có thể xác minh.
- [ ] Mô tả **vai trò cá nhân thật**, quyền và người phê duyệt; không nhận công lao nhóm hoặc chức năng chưa trực tiếp làm.
- [ ] Có requirement/acceptance criteria, as-is/to-be, configuration/master-data dependency và phạm vi ảnh hưởng tới FI/MM/SD/CO/PP/logistics.
- [ ] Có ma trận **DEV/QAS/PREPROD/PRD**, được phân biệt quyền xem, đổi cấu hình, post thử, import, payment và approval.
- [ ] SoD và test quyền có positive/negative scenarios hợp lệ; không mượn admin hoặc bypass security để ép test Pass.
- [ ] P2P fixture đúng: PO **10m**, GR **6m**, VAT input **0,6m**, AP **6,6m**, stock **+60 EA**, GR/IR `191100` net **0** sau match.
- [ ] Nhánh lỗi P2P phân biệt `191100` Có **6m** và `191199` Nợ **6m** dù FI overall balanced.
- [ ] O2C fixture đúng: revenue net **10m**, VAT **1m**, AR **11m**, COGS **6m**, profit **4m**, margin **40%**, FG stock giảm **20 EA**.
- [ ] Mọi actual result có document ID/year, system/client/build, posting period, user/test role, evidence link hoặc ghi trung thực **chưa chạy**.
- [ ] Không lấy `Import successful`, `Document posted`, `Invoice received` hay net G/L = 0 để thay toàn bộ đối chiếu nghiệp vụ.
- [ ] Các defect có expected vs actual, root cause hypothesis, owner, retest và regression; **Ready for Retest không phải Closed**.
- [ ] Có phần kết luận **giới hạn**, residual risk, quyền chưa có, môi trường chưa thử, bước tiếp theo và owner sign-off.
- [ ] Ảnh, log và tài liệu đã **ẩn dữ liệu nhạy cảm**; có quyền dùng để trình diễn với người ngoài dự án.
- [ ] Người học có thể giải thích bằng lời **vì sao** chứng từ ghi Nợ/Có như vậy và kết quả nào chứng minh từng yêu cầu đã đạt.

**Thông điệp chốt:** năng lực tư vấn SAP Functional không được chứng minh bằng số transaction code thuộc lòng, mà bằng việc liên kết **quy trình nghiệp vụ → phạm vi cấu hình → quyền thử nghiệm → chứng từ và bút toán → đối chiếu bằng chứng → phê duyệt đúng thẩm quyền**. Khi hồ sơ nêu rõ cả điều đã làm và điều **chưa** làm, câu trả lời phỏng vấn sẽ đáng tin cậy hơn và dễ kiểm chứng hơn.
