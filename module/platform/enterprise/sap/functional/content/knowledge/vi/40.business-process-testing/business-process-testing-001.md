# Chuyển yêu cầu thành kịch bản, dữ liệu đầu vào và kết quả mong đợi

> **Phạm vi:** Bài học thuộc **SAP_FUNCTIONAL**, chương **Kiểm thử nghiệp vụ**. Nội dung hướng dẫn biến yêu cầu nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics thành **kịch bản kiểm thử có thể chạy**, **bộ dữ liệu đầu vào có thể tái tạo** và **kết quả mong đợi có thể đo/đối chiếu**. Trọng tâm là kiểm chứng **dữ liệu chủ, trạng thái quy trình, chứng từ và bút toán liên phân hệ**, chứ không chỉ xác nhận một màn hình hiện thông báo thành công. Mã transaction, tên ứng dụng và điều kiện chặn phụ thuộc SAP ECC/S/4HANA, cấu hình doanh nghiệp, quyền người dùng và thiết kế giao diện đang triển khai.

## 1. Mục tiêu học tập và sản phẩm đầu ra

Sau bài học, người học có thể:

1. Phân tích một câu yêu cầu mơ hồ thành **điều kiện kích hoạt, phạm vi dữ liệu, quy tắc nghiệp vụ, ngoại lệ, điều kiện chấp nhận và yêu cầu tích hợp**.
2. Phân biệt **business requirement**, **acceptance criterion**, **test scenario**, **test case**, **test step**, **test data** và **expected result**.
3. Lập **requirements traceability matrix (RTM)** để truy từ yêu cầu đến kịch bản, bộ dữ liệu, lần chạy, defect và bằng chứng nghiệm thu.
4. Thiết kế ca **happy path, negative, boundary, authorization, integration, reversal, partial processing** và cut-off theo mức rủi ro thực tế.
5. Tạo bộ dữ liệu có **material, plant, partner, quantity, price, tax giả định, stock, accounting configuration, period và roles** đủ để lặp lại ca kiểm thử trên môi trường được phép.
6. Viết kết quả mong đợi có **mã chứng từ, thay đổi trạng thái, lượng tồn, số dư FI/CO, phép tính Nợ/Có, đối tượng liên kết** và tiêu chí Pass/Fail.
7. Thu thập bằng chứng đủ để phát hiện nguyên nhân sai lệch giữa **SAP SD–MM–PP–QM–FI/CO**, quản lý defect và hỗ trợ quyết định UAT sign-off.

**Sản phẩm cuối bài:** một bộ **Requirement → Scenario → Test Case → Input Dataset → Expected Result → Evidence → Defect/Sign-off** có thể đưa vào kế hoạch SIT/UAT và được người khác kiểm chứng độc lập.

## 2. Cấp độ thông tin: yêu cầu không phải test case

| Đối tượng | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Business requirement** | Doanh nghiệp cần điều gì và vì sao? | Khi nhận hàng từ nhà cung cấp, số lượng nhận phải được theo dõi và đối chiếu với hóa đơn |
| **Business rule** | Luật nào phải đúng khi giao dịch xảy ra? | Không mặc định cho phép thanh toán hóa đơn không hợp lệ hoặc đang bị block |
| **Acceptance criterion** | Điều kiện khách quan nào chứng minh yêu cầu được đáp ứng? | Đã có GR/IR, AP, quantity và chứng từ nguồn khớp theo dữ kiện |
| **Test scenario** | Tình huống nghiệp vụ nào cần kiểm tra? | Nhận một phần PO, rồi ghi invoice cho một phần lượng đã nhận |
| **Test case** | Phải chuẩn bị, thao tác và kiểm chứng cụ thể thế nào? | PO 100 EA, GR 80 EA, invoice 70 EA, kiểm tra GR/IR và AP |
| **Test data** | Giá trị và trạng thái ban đầu nào làm tình huống xảy ra? | Company 1000, plant 1000, supplier TEST-V01, giá 500.000 VND/EA |
| **Expected result** | Những thay đổi nào phải xảy ra và **không** được xảy ra? | GR tạo material doc, FI GR/IR credit 40 triệu; invoice tăng AP 38,5 triệu |
| **Actual result/evidence** | Hệ thống thật đã làm gì, có chứng cứ gì? | Số GR, số invoice, journal, stock report, ảnh/log và timestamp |
| **Defect** | Khác biệt có thể tái hiện giữa actual và expected là gì? | FI GR/IR là 45 triệu thay vì 40 triệu ở cùng scope |

**Ví dụ yêu cầu chưa kiểm thử được:** “Hệ thống phải hạch toán mua hàng đúng.”

**Phiên bản có thể kiểm thử:** “Với material đánh giá theo đơn giá 500.000 VND/EA, PO 100 EA và GR 80 EA vào unrestricted stock tại plant 1000, sau GR thành công phải có material document tăng 80 EA, cùng accounting document ghi Nợ inventory 40.000.000 VND và Có GR/IR 40.000.000 VND; không ghi tăng công nợ nhà cung cấp chỉ tại bước GR theo luồng mua hàng tiêu chuẩn đã giả định.”

Vế sau có **dữ liệu, sự kiện, thời điểm, đối tượng và phép đo**, nên người kiểm thử có thể phân biệt pass/fail mà không suy đoán ý định.

## 3. Quy trình chuyển yêu cầu thành bằng chứng nghiệm thu

```mermaid
flowchart TD
    A["Nhận yêu cầu nghiệp vụ + người sở hữu"] --> B["Làm rõ scope, quy tắc và acceptance criteria"]
    B --> C["Phân rã quy trình, trạng thái, điểm tích hợp"]
    C --> D["Thiết kế scenario theo rủi ro và các nhánh"]
    D --> E["Chia test cases: precondition, steps, data, expected"]
    E --> F["Chuẩn bị dataset + baseline có thể tái lập"]
    F --> G["Kiểm chứng expected bằng công thức và chứng từ đích"]
    G --> H["Chạy SIT/UAT trên môi trường có quyền"]
    H --> I{"Actual khớp expected?"}
    I -- "Có" --> J["Lưu evidence + Pass"]
    I -- "Không" --> K["Ghi defect / Blocked / phân loại nguyên nhân"]
    K --> L["Sửa cấu hình, dữ liệu, nghiệp vụ hoặc yêu cầu"]
    L --> F
    J --> M["RTM coverage + reviewer + sign-off"]
```

Trong một hệ thống SAP, việc test một bước có thể tạo chứng từ và **làm thay đổi số liệu cho bước tiếp theo**. Vì vậy cần quản lý **baseline dữ liệu và thứ tự thực thi**, không chạy một kịch bản nhiều lần trên cùng PO/stock khi chưa kiểm tra ảnh hưởng của lần trước.

### 3.1. Sáu câu hỏi trước khi thiết kế ca

1. **Ai** là actor thực hiện (purchaser, warehouse clerk, billing user, FI accountant, planner, QA approver)?
2. **Khi nào** nghiệp vụ được phép kích hoạt (precondition, status, account period, phê duyệt, stock)?
3. **Với dữ liệu nào** (company, plant, material, BP, UoM, quantity, price, currency, master data)?
4. **Quy tắc nào** phải đúng (tolerance, kiểm tra hạn mức, giá, tax, batch, MRP, 3-way match)?
5. **Bằng chứng gì** phát sinh (transactional doc, material doc, accounting doc, workflow log, trạng thái và báo cáo)?
6. **Điều gì không được xảy ra** (double posting, unrestricted stock khi đang QM hold, invoice payable khi bị block, quyền trái phép)?

Yêu cầu chưa trả lời được các câu hỏi quan trọng thì cần ghi **open question** và giả định được phê duyệt. Không “điền đại” kết quả mong đợi rồi biến một cấu hình chưa thống nhất thành tiêu chuẩn nghiệm thu.

## 4. Phân tích và làm sạch yêu cầu trước khi test design

### 4.1. Phân loại yêu cầu theo góc nhìn SAP Functional

| Nhóm yêu cầu | Dấu hiệu nhận biết | Ví dụ kiểm thử |
| --- | --- | --- |
| **Process flow** | Một chứng từ dẫn đến chứng từ tiếp theo | PO → GR → invoice → payment |
| **Master data/derivation** | Trường được kế thừa hoặc xác định theo master/config | Customer reconciliation account, plant/valuation |
| **Validation/business rule** | Bị chặn, cảnh báo hoặc cần phê duyệt tại một điều kiện | Invoice vượt tolerance, GR với batch thiếu |
| **Authorization/SoD** | Ai được xem, tạo, release, duyệt, reverse | Warehouse không được tự duyệt invoice |
| **Integration** | Tác động qua hai phân hệ trở lên | PGI từ SD tạo MM material document và FI COGS |
| **Calculation** | Có quantity, currency, tax, discount, cost hoặc tỷ giá | GR/IR = receipt value − invoice cleared value |
| **Exception/recovery** | Chứng từ lỗi, bị đảo, phải xử lý lại | Invoice bị block, reversal tạo chứng từ liên kết |
| **Reporting/cut-off** | Chốt số theo period, ledger, as-of date | Tồn kho và FI inventory tại 31/03 |
| **Non-functional liên quan nghiệp vụ** | Hiệu năng, logging, audit, truy vết, bảo mật | Lịch sử người duyệt và lỗi tích hợp được lưu |

Một yêu cầu thường trải qua **nhiều nhóm**: “Ghi nhận bán hàng” phải kiểm thử cả billing status, tax, FI transfer, AR, reversal và quyền.

### 4.2. Mẫu ghi yêu cầu đã được làm rõ

```text
Requirement ID: BR-P2P-01
Tên: Hạch toán và đối chiếu mua hàng khi nhận/ghi hóa đơn một phần
Business owner: Trưởng bộ phận Mua hàng và FI/AP
Process: Procure-to-Pay (P2P), vật tư nhập kho có định giá
Actor: Purchasing → Warehouse → AP → Treasury
Trigger: PO hợp lệ đã được phép GR; hàng đến; nhận invoice
Preconditions: Material/BP/plant/tax/account determination hợp lệ
Business rules:
  - GR quantity và giá trị phải bám đúng PO và hàng thực nhận
  - Invoice phải được kiểm tra theo PO/GR và tolerance policy
  - Công nợ chỉ phát sinh khi invoice hợp lệ được post, không chỉ ở bước GR
  - Không double-count chứng từ khi retry hoặc reversal
Acceptance criteria:
  AC01: GR 80 EA sinh đúng material và accounting documents
  AC02: Invoice 70 EA có AP và thuế theo giả định, GR/IR còn 10 EA
  AC03: Sau payment đủ, AP item được cleared
Out of scope: Subcontracting, consignment, ngoại tệ, price differences
Open questions: Tolerance và invoice blocking policy do FI/AP xác nhận
Requirement status: Approved for test design
```

**Phạm vi phải được thống nhất trước:** nếu hàng mua theo account assignment tiêu dùng trực tiếp, không thể mong đợi cùng bút toán inventory như vật tư nhập kho có định giá.

## 5. Chuyển acceptance criteria thành scenario

### 5.1. Một yêu cầu cần nhiều nhánh

Từ BR-P2P-01 ở trên có thể lập bảng:

| Scenario ID | Điều kiện nghiệp vụ | Loại kiểm thử | Mục tiêu |
| --- | --- | --- | --- |
| SC-P2P-01 | PO hợp lệ, GR một phần, invoice đúng lượng đã nhận | Happy path | Kiểm chứng document flow, FI/GRIR/AP |
| SC-P2P-02 | Invoice vượt số lượng đã GR vượt tolerance **được cấu hình** | Negative/boundary | Kiểm tra policy block/posting và thông báo |
| SC-P2P-03 | Ghi GR lặp hoặc invoice nhập lại | Negative/idempotency | Không nhân đôi lượng/giá trị ngoài thao tác hợp lệ |
| SC-P2P-04 | GR đảo theo quy trình đúng | Reversal | Quantity, inventory và GR/IR được điều chỉnh có reference |
| SC-P2P-05 | Người không có quyền release/block invoice | Authorization | Không cho thao tác trái phân quyền |
| SC-P2P-06 | GR và invoice thuộc hai kỳ | Cut-off/integration | Báo cáo cuối kỳ nhận diện GR/IR còn mở |
| SC-P2P-07 | Invoice đúng lượng nhưng sai giá/tax | Business rule | Kiểm tra price variance/tax, block theo thiết kế |
| SC-P2P-08 | Payment được post nhưng chưa clear đúng invoice | Exception | Không kết luận AP đã đóng chỉ từ bank movement |

Một scenario có thể có nhiều test cases: **invoice vượt tolerance** ít nhất cần xác định **bằng tolerance**, **vượt tolerance**, **nhỏ hơn tolerance** và **tolerance chưa cấu hình** (nếu áp dụng). Không tự đặt ngưỡng 5% thành “mặc định SAP”; phải lấy từ policy/config hoặc ghi giả định đã duyệt.

### 5.2. Các kỹ thuật chia ca

- **Equivalence partitioning:** chia lượng invoice thành hợp lệ, cần cảnh báo/block, không hợp lệ theo chính sách; mỗi nhóm lấy mẫu tiêu biểu.
- **Boundary-value analysis:** kiểm tra ngay **dưới/bằng/trên** một ngưỡng, lot size, credit limit hoặc số lượng còn cho phép, có xét rounding.
- **Decision table:** kết hợp nhiều điều kiện như supplier có/không hợp lệ, GR đã/chưa xảy ra, invoice vượt tolerance, quyền user.
- **State-transition testing:** kiểm tra luồng PO Created → Released → Partially Received → Fully Received, hoặc invoice Parked → Posted → Blocked/Released → Paid; **tên status thực tế do hệ thống xác định**.
- **End-to-end testing:** theo dòng chứng từ qua phân hệ đến FI/CO hoặc clearing, không dừng ở bước tạo số tài liệu.
- **Risk-based prioritization:** đặt ưu tiên cao cho tài khoản tiền, tax, stock, quyền duyệt, negative cases có thể làm sai bút toán và chốt kỳ.
- **Pairwise/cấu hình kết hợp:** khi có nhiều biến material type, plant, tax, UoM, currency, dùng bộ phủ hợp lý và ghi rõ tổ hợp chưa được kiểm tra.

### 5.3. Bảng quyết định tối giản cho kiểm soát invoice

| GR đã post? | Invoice quantity | So với tolerance đã cấu hình | Quyền AP hợp lệ? | Expected chung |
| --- | --- | --- | --- | --- |
| Có | Không vượt lượng được phép | Hợp lệ | Có | Có thể post theo quy trình, tạo invoice/FI đúng |
| Có | Vượt lượng cho phép | Vượt ngưỡng | Có | Cảnh báo/block/không cho post theo policy thực tế; log rõ |
| Chưa | Invoice trước GR | Chưa xác định | Có | Theo quy tắc invoice-before-GR của dự án; không tự khẳng định luôn bị từ chối |
| Có | Hợp lệ | Hợp lệ | **Không** | Người dùng không được thực hiện thao tác bị hạn chế |
| Có | Hợp lệ | Hợp lệ | Có, nhưng posting period đóng | Có thông báo/kiểm soát kỳ; không tự đổi ngày để lách khóa |

**Nguyên tắc:** “Expected” phải dựa trên **business rule được phê duyệt**. Nếu chưa có định nghĩa cho invoice-before-GR, ghi **Blocked by requirement clarification** thay vì gán **Fail** cho một hành vi SAP có thể hợp lệ theo cấu hình.

## 6. Cấu trúc một test case có khả năng chạy lại

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| **Case ID/version** | Ai cập nhật, version nào đang được dùng? | TC-P2P-003 v1.0 |
| **Linked requirement/AC/scenario** | Ca kiểm tra điều kiện chấp nhận nào? | BR-P2P-01 / AC02 / SC-P2P-01 |
| **Priority/risk** | Lỗi ảnh hưởng bao nhiêu đến nghiệp vụ? | High — hạch toán GR/IR và AP |
| **Environment & config baseline** | Test trong client/tenant, company, ledger, transports nào? | SAP QA, company 1000 |
| **Role/actor** | Tài khoản có quyền gì? | AP processor, không phải config admin |
| **Preconditions** | Chứng từ/stock/master data phải đang ở trạng thái nào? | PO đã release; GR 80 EA đã post |
| **Input data** | Các giá trị cụ thể, định danh và số lượng | Supplier TEST-V01, material RM-T01 |
| **Steps** | Thao tác theo thứ tự, có checkpoint | Mở PO → nhập GR → post invoice |
| **Expected per step** | UI/status/doc + quantity/amount | Sau invoice: AP 38,5 triệu, GR/IR còn 5 triệu |
| **Negative assertions** | Điều gì không được phát sinh? | Không có AP chỉ từ GR; không có duplicate FI invoice |
| **Evidence/source** | Tra SAP ở đâu để chứng minh? | PO history, material doc, FI journal, supplier items |
| **Actual/result** | Hệ thống đã thực tế làm gì? | PASS/FAIL/BLOCKED/NOT RUN, reference |
| **Defect ID & retest** | Nếu sai thì ai sửa và test lại? | DEF-P2P-017, retest v1.1 |

**Không dùng “chứng từ tạo thành công” làm kết quả mong đợi duy nhất.** Mã chứng từ là điều kiện cần, không đủ để kết luận quantity, status, account determination và financial impact đều đúng.

### 6.1. Mẫu test case dạng văn bản

```text
Test ID: TC-P2P-003
Requirement: BR-P2P-01 / AC02
Scenario: SC-P2P-01
Title: Post supplier invoice 70 EA against PO/GR 80 EA
Environment: SAP QA
Actor: AP processor
Priority: High
Precondition: PO 100 EA released; GR 80 EA posted; no prior invoice
Input: Company 1000; material RM-T01; supplier TEST-V01;
       invoice 70 EA × 500.000 VND; tax 10% (giả định)
Steps:
  1. Mở PO và kiểm tra PO history có GR 80 EA.
  2. Nhập invoice đúng PO/item, 70 EA và giá trị trước thuế 35.000.000.
  3. Kiểm tra thông tin thuế và message; post theo quyền.
  4. Tra supplier open items, GR/IR G/L, PO history, accounting document.
Expected:
  - Invoice posted, có FI accounting reference và supplier open item.
  - Dr GR/IR 35.000.000 VND.
  - Dr Input VAT 3.500.000 VND (giả định đủ điều kiện ghi nhận).
  - Cr AP 38.500.000 VND.
  - GR/IR net credit của lượng đã nhận còn chưa invoice: 5.000.000 VND.
  - Không tạo goods receipt mới, không thay đổi stock quantity.
Actual/evidence: <Điền khi thực thi; không bịa document number>
Result: PASS / FAIL / BLOCKED / NOT RUN
```

Test case phải có **các điều kiện “precondition” quan trọng**. Nếu trước khi chạy đã tồn tại invoice 70 EA từ lần test khác, phép đo “GR/IR còn 5 triệu” không còn đúng và phải **reset/đổi dataset** trước khi bắt đầu.

## 7. Thiết kế dữ liệu đầu vào: master, transaction và trạng thái

### 7.1. Ba lớp dữ liệu cần chuẩn bị

| Lớp | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **Master/config** | Company, plant, storage location, material, supplier BP, valuation class, tax code, account determination, purchasing org/group | Có quyền xem baseline và xác nhận hiệu lực; không chỉnh shared master data giữa các test nếu chưa phối hợp |
| **Transactional baseline** | PO được release, stock đầu kỳ, GR đã/chưa có, sales order, invoice open, production order | Gắn số document thực tế, ngày và người tạo; biết trạng thái đầu trước mỗi case |
| **Trigger/test input** | Số lượng nhập, posting date, price, currency, tax, batch, role, action | Ghi giá trị chính xác, bao gồm blank/invalid nếu negative |

**Master data tốt không đủ nếu transactional state sai.** Một PO đã invoice đủ không thể dùng lại nguyên trạng để test “invoice lần đầu”. Một material đang có stock không thể coi là “tồn ban đầu = 0” nếu không cô lập plant/SLoc/batch hoặc chạy baseline chính xác.

### 7.2. Ví dụ bộ dữ liệu P2P

| Field | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| Company code | **1000** | Đơn vị hạch toán |
| Plant / Storage location | **1000 / 0001** | Nơi nhận |
| Material | **RM-T01** | Vật tư nhập kho có định giá |
| Base/purchase UoM | **EA** | Không có conversion trong ca cơ sở |
| Supplier | **TEST-V01** | Đã mở cho purchasing/company |
| PO quantity | **100 EA** | Khối lượng đặt |
| Net unit price | **500.000 VND/EA** | Giá mua trước thuế |
| PO net value | **50.000.000 VND** | 100 × 500.000 |
| GR quantity | **80 EA** | Nhận một phần |
| Invoice quantity | **70 EA** | Hóa đơn cho lượng đã nhận |
| VAT giả định | **10%** | Dữ liệu bài tập, không khẳng định thuế suất pháp luật |
| Payment amount | **38.500.000 VND** | Trả toàn bộ invoice sau khi post |
| Opening stock | **0 EA** | Chỉ trong scope test giả định |
| Quantity rounding/scrap | **0** | Đơn giản hóa phép tính |
| Price variance | **0** | Giả định giá định giá bằng giá PO |

**Các giả định để expected FI có ý nghĩa:** vật tư thuộc **valuated inventory**, GR cho **unrestricted-use stock** không cần QM kiểm tra trong ca cơ sở, không có delivery costs, price differences, withholding tax, foreign currency, cash discount hoặc các phát sinh khác. Hệ thống sử dụng luồng **GR có hạch toán stock/GRIR, invoice qua logistics invoice verification, payment clear AP** và không có điều chỉnh kỳ khác. Nếu inspection type hoặc account assignment của hệ thống thật khác, phải **đổi expected hoặc setup**, không ép hệ thống có bút toán đã giả định sai.

### 7.3. Tổ chức dataset có thể tái sử dụng

Nên quản lý các data set theo tiền tố **TST-** và khóa định danh riêng, ví dụ:

```text
DATA-P2P-BASE-01:
  Company = 1000
  Plant = 1000
  Supplier = TEST-V01
  Material = RM-T01
  Price = 500000 VND / EA
  Tax = 10 percent for exercise
  Initial stock = 0 EA
  PO quantity = 100 EA
  GR target = 80 EA
  Invoice target = 70 EA
  Payment target = 38500000 VND

DATA-P2P-OVERINV-02:
  Copy approved base master data
  New PO and new document IDs (do not reuse fully invoiced PO)
  GR quantity = 80 EA
  Invoice quantity = value beyond the configured tolerance
  Expected block/rejection rule = reference approved requirement
```

Dùng **dữ liệu giả lập** cho BP, ngân hàng và thuế trong QA. Không sao chép số tài khoản, địa chỉ hoặc dữ liệu khách hàng thật vào test evidence không được bảo vệ; không thử tạo dữ liệu và payment thật ở production.

## 8. Tình huống E2E P2P: từ yêu cầu tới số chứng từ và bút toán

### 8.1. Yêu cầu đã duyệt

**BR-P2P-01:** “Khi công ty nhận một phần vật tư theo PO và nhận hóa đơn cho một phần số lượng đã nhận, hệ thống phải phản ánh chính xác lượng tồn tăng, công nợ được ghi nhận khi invoice post, và số dư GR/IR còn lại; khi trả đủ invoice, công nợ phải được clear.”

Kết quả này không thể kiểm thử chỉ bằng **một screenshot PO**. Phải lần theo **MM Purchasing → Inventory Management → Logistics Invoice Verification → FI/AP → Bank/Clearing**.

### 8.2. Giá trị kỳ vọng tính trước khi chạy

Từ DATA-P2P-BASE-01:

```text
PO quantity = 100 EA
PO net price = 500.000 VND/EA
PO net value = 100 × 500.000 = 50.000.000 VND

GR = 80 EA
GR inventory value = 80 × 500.000 = 40.000.000 VND

Invoice = 70 EA
Invoice net value = 70 × 500.000 = 35.000.000 VND
VAT giả định = 35.000.000 × 10% = 3.500.000 VND
Invoice gross / AP = 35.000.000 + 3.500.000 = 38.500.000 VND

GR/IR remaining credit = 40.000.000 − 35.000.000 = 5.000.000 VND
Received not invoiced qty = 80 − 70 = 10 EA
PO quantity not received = 100 − 80 = 20 EA
```

**Lưu ý:** **10 EA** đã nhận nhưng chưa invoice, **20 EA** đã đặt nhưng chưa nhận là **hai loại outstanding khác nhau**. Không cộng thành **30 EA cần mua** hoặc đồng nhất GR/IR với toàn bộ lượng PO còn mở.

### 8.3. Chuỗi expected result theo bước

| Bước | Hành động kiểm thử | Chứng từ/trạng thái kỳ vọng | Quantity & FI/CO |
| --- | --- | --- | --- |
| 1 | Tạo/release PO 100 EA | PO hợp lệ, được phép GR | PO net 50 triệu; **chưa tự tăng stock/AP** |
| 2 | GR 80 EA vào unrestricted-use | Material doc và accounting doc (nếu định giá) liên kết PO | Stock **+80 EA**; Dr Inventory **40 triệu**, Cr GR/IR **40 triệu** |
| 3 | Invoice 70 EA tham chiếu PO/GR | Invoice verification doc, FI document, supplier open item | Dr GR/IR **35 triệu**, Dr Input VAT **3,5 triệu**, Cr AP **38,5 triệu** |
| 4 | Xem PO history và GR/IR | GR 80, IR 70, chưa nhận 20, chưa invoice 10 | GR/IR còn **credit 5 triệu**, không thêm stock |
| 5 | Thanh toán đủ invoice và clear | Outgoing payment + clearing document/reference | Dr AP **38,5 triệu**, Cr Bank/bank clearing **38,5 triệu** |
| 6 | Reconcile cuối test | Stock/material doc, GR/IR G/L, vendor FI line items, bank | Stock **80 EA**, GR/IR **credit 5 triệu**, AP invoice **0 open** |

Các bút toán bên dưới chỉ là **mẫu kiểm thử cho bộ giả định**, không phải yêu cầu mọi cấu hình FI của SAP phải có cùng G/L, tax behavior hay một material document nhất định.

```text
A. Goods receipt of 80 EA (giá trị 40.000.000)
   Dr Inventory                         40.000.000
       Cr GR/IR                                      40.000.000

B. Logistics invoice 70 EA, VAT giả định 10%
   Dr GR/IR                             35.000.000
   Dr Input VAT                           3.500.000
       Cr Supplier AP                                38.500.000

C. Payment, matched and fully cleared
   Dr Supplier AP                       38.500.000
       Cr Bank / Bank clearing                      38.500.000
```

**Khi so FI:**

- Bút toán GR: **Nợ 40.000.000 = Có 40.000.000**.
- Bút toán invoice: **Nợ 35.000.000 + 3.500.000 = Có 38.500.000**.
- Payment: **Nợ 38.500.000 = Có 38.500.000**.
- Tổng **GR/IR** sau invoice còn **credit 5.000.000**, tương ứng 10 EA nhận chưa invoice theo điều kiện bài.
- **AP open** của invoice sau clearing **0**, nhưng **PO còn 20 EA chưa nhận** vẫn phải theo dõi riêng.

### 8.4. Các nguồn evidence

| Chứng cứ | Cần tìm | Dấu hiệu fail |
| --- | --- | --- |
| **PO header/item & history** | Supplier, material, plant, 100 EA, giá, GR/IR references | Sai PO item; test đang dùng dữ liệu đã bị xử lý |
| **Material document** | GR 80 EA, đúng plant/SLoc, movement type theo setup, posting date | Tồn tăng 100 EA hoặc nhầm vật tư |
| **Inventory stock overview** | Tồn sau GR tăng đúng 80 EA theo stock type | Vật tư vào QI nhưng expected lại là unrestricted không có giả định |
| **GR FI accounting** | 40 triệu inventory và 40 triệu GR/IR cân đối | Không có FI khi ca yêu cầu valuated stock; giá sai |
| **Supplier invoice FI** | Net 35 triệu, input tax 3,5 triệu, AP 38,5 triệu | Hạch toán AP sai, tax/account determination sai |
| **GR/IR G/L** | Credit 5 triệu sau GR và invoice trong cùng scope | Sai 5 triệu do đếm duplicate hoặc price variance ngoài giả định |
| **Supplier line items** | Invoice được post đúng BP, amount và clear khi paid | Payment đã ghi bank nhưng invoice vẫn open |
| **Payment/bank** | Payment amount, bank clearing, clearing reference | Double payment hoặc dùng nhầm bank/currency |

Có thể dùng **ME23N, MIGO, MIRO, FBL1N, FB03, GR/IR analysis** và ứng dụng Fiori tương ứng nếu hệ thống hỗ trợ. **Không dùng transaction code như một phần expected bắt buộc**: chức năng và chứng từ đích quan trọng hơn giao diện.

## 9. Trường hợp âm, giới hạn và đảo chứng từ của P2P

### 9.1. Test vượt lượng hoặc giá

Nếu invoice quantity **lớn hơn 80 EA đã GR**, expected phụ thuộc **cài đặt GR-based invoice verification, tolerance keys và chính sách invoice block/post** của hệ thống. Test designer phải điền trước dữ liệu tolerance được chấp thuận:

```text
Approved tolerance for scenario: <đọc từ thiết kế/config>
Test input below boundary: <giá trị sát dưới ngưỡng>
Test input at boundary: <giá trị bằng ngưỡng>
Test input above boundary: <giá trị sát trên ngưỡng>
Expected on each input:
  - warning / block / reject / post
  - invoice status and FI posting, if any
  - audit log/message and release authority
```

Không kết luận rằng SAP **luôn** từ chối mọi invoice trước GR; nhiều hệ thống cho phép **invoice before receipt** hoặc ghi invoice bị payment block. Kết quả hợp lệ phải lấy từ **requirement đã duyệt và cấu hình hiện hành**.

### 9.2. Negative assertions

Các câu kiểm chứng cần viết thêm bên cạnh hành vi thành công:

- Khi chỉ **tạo PO**, không được tự tăng stock hoặc ghi AP invoice.
- Khi **GR 80 EA**, không được tạo thêm 80 EA do người test nhấn lại lưu/chạy lại dữ liệu không kiểm soát.
- Khi **invoice 70 EA**, stock quantity không tăng thêm; phải có FI reference nếu invoice được post.
- Khi **posting period đóng**, không tự đổi posting date hoặc vượt quyền để ghi kỳ không được phép.
- Khi **AP chưa clear**, không đánh dấu invoice paid chỉ vì một outgoing payment bank đã có.
- Khi **user không có quyền release payment block**, thao tác không được thực hiện và có log đúng thiết kế.
- Khi **reverse GR/invoice**, phải có document/reversal reference và số dư điều chỉnh tương ứng, không xóa im lặng nguồn.

### 9.3. Chuẩn bị môi trường cho reversal test

Tách case reversal khỏi happy path hoặc sử dụng **dataset/PO mới** vì đảo GR sau khi invoice đã tham chiếu có thể cần xử lý chứng từ phụ thuộc. Trước khi test, kiểm tra sequence được phép trong hệ thống, quyền và kỳ; sau mỗi reversal đọc lại **PO history, material documents, FI, stock và payment block** để tránh để lại dữ liệu ảnh hưởng các test sau.

## 10. Ví dụ SD–FI: từ yêu cầu giao hàng đến expected

Một yêu cầu khác của SAP_FUNCTIONAL: **“Giao hàng bán phải giảm tồn đúng lượng, ghi giá vốn; billing ghi đúng doanh thu/thuế/phải thu; tiền thu phải đối trừ invoice.”**

### 10.1. Đầu vào minh họa

| Thuộc tính | Giá trị |
| --- | --- |
| Company/Plant | **1000 / 1000** |
| Customer/payer | **TEST-C01** |
| Material | **FG-T01**, tồn khả dụng đầu test **8 EA** |
| Sales order | **6 EA** |
| Giá bán trước thuế | **2.000.000 VND/EA** |
| Giá vốn mỗi EA | **1.200.000 VND/EA**, giả định đúng valuation |
| VAT đầu ra giả định | **10%** |
| Delivery/PGI | **6 EA** |
| Billing | **6 EA**, không discount |
| Payment ban đầu | **5.000.000 VND**, được matched vào invoice |

### 10.2. Expected tính trước

```text
Stock after PGI = 8 − 6 = 2 EA
COGS = 6 × 1.200.000 = 7.200.000 VND

Billing net revenue = 6 × 2.000.000 = 12.000.000 VND
Output VAT giả định = 12.000.000 × 10% = 1.200.000 VND
Customer AR gross = 13.200.000 VND

Payment allocated = 5.000.000 VND
Economic open AR after allocation = 13.200.000 − 5.000.000
                                  = 8.200.000 VND
```

**Kết quả tại từng điểm:**

1. **Sales order:** có document flow và pricing 6 EA, chưa có FI revenue/AP/AR chỉ vì order được lưu.
2. **Delivery trước PGI:** có delivery nhưng chưa được giả định có material issue hoặc COGS.
3. **PGI:** giảm stock từ 8 xuống **2 EA**; theo valuation giả định, Dr COGS **7,2 triệu**, Cr Inventory **7,2 triệu**.
4. **Billing post FI:** Dr Customer AR **13,2 triệu**, Cr Revenue **12 triệu**, Cr Output VAT **1,2 triệu**.
5. **Incoming payment được phân bổ 5 triệu:** dòng tiền và AR thanh toán đúng, còn **8,2 triệu VND** về mặt kinh tế. Nếu **partial payment**, invoice gốc có thể vẫn open cùng credit item; nếu **residual item**, có thể còn một item mới 8,2 triệu. Không mặc định trạng thái invoice giống nhau ở cả hai cách.

**Bài học test design:** chỉ so số “hóa đơn thành công” sẽ bỏ sót GI/COGS sai, tax sai, payer sai hoặc payment không clear. Kịch bản E2E cần expected ở **ít nhất ba lớp**: trạng thái tài liệu SD, biến động kho MM và bút toán FI/AR.

## 11. Mở rộng yêu cầu sang PP–QM–FI/CO

Không phải mọi kiểm thử SAP đều là PO hoặc sales order. Người thiết kế phải trích cùng cấu trúc yêu cầu–dữ liệu–expected cho sản xuất, kiểm nghiệm và khóa sổ.

| Requirement ID | Kịch bản cần kiểm | Input tối thiểu | Expected có thể đo |
| --- | --- | --- | --- |
| **BR-PP-01** | Chuyển planned order thành production order | Material procurement E, plant, quantity, production version/BOM/routing hợp lệ | Production order đúng material, quantity, date, components; không tự có GI/GR/FI actual chỉ vì conversion |
| **BR-QM-01** | Lô nguyên liệu bắt buộc kiểm định khi GR | Material QM inspection type phù hợp, PO, batch, 100 EA | Inspection lot/stock type đúng cấu hình; hàng chưa QA release không tự thành unrestricted |
| **BR-QM-02** | Lượng reject phải bị giữ trước khi cấp phát | Inspection lot có kết quả reject, batch/stock qty 20 EA | Block/quality posting đúng 20 EA; hệ thống/kho ngăn sử dụng theo scope; audit UD |
| **BR-CO-01** | Giá vốn sản xuất phải theo order | Production order, component GI, confirmation, cost center | Actual costs/quantities gắn đúng order; không nhầm planned cost với actual FI/CO |
| **BR-FI-01** | Open foreign-currency items phải được đánh giá theo key date | Invoice USD còn open, local currency, closing rate, method | FX valuation, reversal/delta và amount đúng, không đếm trùng |
| **BR-CLOSE-01** | Chênh lệch GR/IR chưa xử lý phải có evidence | GR/IR FI & PO history cùng company/kỳ/currency | Delta có chứng từ tham chiếu, owner, risk và trạng thái; không tự đánh dấu resolved |

Đối với **BR-QM-01**, test data phải nêu rõ material thuộc inspection type nào, có QM stock posting hay không, vì có hệ thống tạo inspection lot nhưng stock vẫn được quản lý theo điều kiện khác. Đối với **BR-PP-01**, manufacturing method có thể dùng process order thay vì production order. Tài liệu test cần ghi phạm vi áp dụng, không ép một luồng làm chuẩn chung.

## 12. Viết expected result theo bốn lớp bằng chứng

| Lớp bằng chứng | Ví dụ expected tốt | Ví dụ expected yếu |
| --- | --- | --- |
| **1. UI/status** | Invoice item có trạng thái posted; payment block rõ theo policy | “Màn hình không lỗi” |
| **2. Transaction/document** | GR có material doc, đúng PO/item/material/plant, qty 80 EA | “Có số chứng từ” |
| **3. Quantity/value** | Inventory +80 EA, GR/IR credit 40 triệu, invoice AP credit 38,5 triệu | “Số liệu đúng” |
| **4. Integration/audit** | FI docs gắn GR/IR/invoice, clearing reference và người xử lý; không duplicate | “Đã đồng bộ” |

### 12.1. Cách chỉ rõ expected cho một bước

**Step:** “Post GR 80 EA cho PO 100 EA của RM-T01.”

**Expected tốt:**

- Transaction chấp nhận GR vì PO hợp lệ, chưa bị khóa và đủ điều kiện nhận hàng.
- Số lượng **80 EA** ghi đúng **PO/item, material, plant, storage location**.
- Stock unrestricted của scope tăng từ **0 → 80 EA** vì giả định không có QM block/receipt khác.
- Hệ thống tạo **material document**, và FI accounting theo valuated stock: **Dr Inventory 40 triệu / Cr GRIR 40 triệu**.
- PO history phản ánh **GR 80**, còn **20 EA chưa nhận**.
- **Chưa có AP invoice và chưa có payment** chỉ từ hành động này.
- Reference document và posting date được lưu để test bước invoice và cutoff.

Một expected đủ cụ thể cần có **dấu, đơn vị, số, điều kiện và nguồn tra cứu**. Khi thật sự chạy, tester phải điền **actual document IDs** chứ không đặt trước mã chắc chắn sẽ được SAP cấp.

### 12.2. Phân biệt expected với actual

**Expected** được duyệt **trước khi chạy**, dựa trên yêu cầu, thiết kế và phép tính được người có thẩm quyền xác nhận. **Actual** chỉ được ghi sau khi hệ thống thực thi. Không sửa expected sau khi thấy actual để chuyển case từ Fail thành Pass; nếu requirement thực sự thay đổi, phải có **change request, version mới, impact analysis và reapproval**.

## 13. Traceability matrix: từ yêu cầu đến ca và kết quả

Mỗi acceptance criterion quan trọng phải có ít nhất một case phù hợp, nhưng nhiều ca có thể dùng chung dataset hoặc một case kiểm tra nhiều AC khi vẫn giữ được khả năng nhận biết lỗi.

| Requirement | Acceptance criterion | Scenarios/test cases | Test data | Evidence/chốt |
| --- | --- | --- | --- | --- |
| BR-P2P-01 | AC01: GR 80 EA phản ánh kho/FI | SC-P2P-01 / TC-P2P-001 | DATA-P2P-BASE-01 | Material doc, stock, FI inventory–GRIR |
| BR-P2P-01 | AC02: invoice 70 EA, AP và residual GR/IR | SC-P2P-01 / TC-P2P-003 | DATA-P2P-BASE-01 sau GR | Invoice FI, PO history, AP, GR/IR |
| BR-P2P-01 | AC03: payment đủ và clear | SC-P2P-01 / TC-P2P-004 | Invoice đã post 38,5 triệu | Payment, vendor clearing, bank |
| BR-P2P-01 | AC04: vượt tolerance | SC-P2P-02 / TC-P2P-005 | DATA-P2P-OVERINV-02 | Message, block/posting policy, invoice status |
| BR-P2P-01 | AC05: quyền | SC-P2P-05 / TC-P2P-006 | Role AP-no-approve | Authorization audit, không thao tác trái quyền |
| BR-O2C-01 | AC01: PGI/COGS và billing AR | SC-O2C-01 / TC-O2C-001 | DATA-O2C-BASE-01 | Delivery, material doc, FI COGS/AR |
| BR-QM-01 | AC01: QI/inspection lot và release | SC-QM-01 / TC-QM-001 | DATA-QM-BATCH-01 | Lot, UD, stock posting, batch |
| BR-FI-01 | AC01: valuation không trùng | SC-FI-01 / TC-FI-001 | DATA-FI-FX-01 | Run log, adjustment, reversal/delta |

RTM dùng để trả lời hai câu **“Yêu cầu nào chưa được test?”** và **“Ca test này đang xác thực yêu cầu nào?”**. Một ca Pass không chứng minh mọi yêu cầu của toàn module đã được kiểm chứng; scope/coverage phải tính trên danh sách được duyệt.

### 13.1. Coverage không chỉ đếm số ca

Ví dụ có **10 acceptance criteria** được duyệt, nhưng chỉ **8 AC có test case**, trong đó **6 AC đã có kết quả PASS**, một có FAIL và một BLOCKED:

```text
Design coverage = 8 / 10 = 80%
Executed/assessed AC coverage = (6 + 1 + 1) / 10 = 80%
Passed AC coverage = 6 / 10 = 60%
Untested acceptance criteria = 2 / 10 = 20%
```

Các tỷ lệ ở trên chỉ là **minh họa quy tắc tính**. Khi một AC có nhiều cases, phải xác định cách quy đổi trạng thái AC: ví dụ AC chỉ Pass khi **tất cả case bắt buộc** của nó Pass, không lấy một case Pass để che một case Fail.

## 14. Kế hoạch thực thi: môi trường, thứ tự và bằng chứng

### 14.1. Thứ tự thực thi có điều kiện

```mermaid
flowchart TD
    A["Xác nhận master/config baseline + quyền"] --> B["Kiểm tra số dư và tài liệu gốc"]
    B --> C["Tạo PO hợp lệ"]
    C --> D["GR 80 EA"]
    D --> E["Invoice 70 EA"]
    E --> F["Payment và clearing"]
    F --> G["Cross-module reconciliation"]
    G --> H["Lưu evidence + đối chiếu RTM"]
    D --> I["Dữ liệu riêng cho reversal/negative"]
    I --> H
```

Các test **phụ thuộc** không nên chạy song song trên cùng PO. Test âm/reversal nên dùng **document chain riêng** để tránh thay đổi dữ liệu đầu vào của test chính. Thay vì cố xóa chứng từ đã post, tạo test data mới hoặc làm reversal hợp lệ theo policy; không sửa trực tiếp database.

### 14.2. Chạy thử, chạy chính thức và sign-off

- **Dry run:** xác minh master data, dữ liệu chuẩn và điều kiện expected đã được tính đúng. Kết quả dry run không thay thế UAT formal execution nếu scope yêu cầu bằng chứng riêng.
- **SIT (System Integration Testing):** ưu tiên kiểm tra technical–functional integration và bút toán qua các phân hệ, message/interface và các ngoại lệ.
- **UAT (User Acceptance Testing):** business owner/end users thực hiện hoặc xác nhận các kịch bản sát nghiệp vụ, áp dụng acceptance criteria đã được duyệt.
- **Regression:** chạy lại bộ ca bị ảnh hưởng bởi transport/config change, data migration hoặc fix defect; phải ghi version và impacted process.
- **Post-deployment validation (nếu được phép):** xác minh dấu hiệu hệ thống sau triển khai bằng dữ liệu/hoạt động an toàn, không tự phát sinh thanh toán hoặc hạch toán thử lên production.

Một case **BLOCKED** vì thiếu data/role/config phải được ghi riêng với **FAIL** do actual khác expected. Không đổi trạng thái BLOCKED thành PASS chỉ vì nguyên nhân không thuộc “lỗi SAP”.

### 14.3. Evidence tối thiểu

| Nhóm | Nội dung |
| --- | --- |
| **Run metadata** | Test case ID/version, requirement/AC, test cycle, environment, client, company, time và tester |
| **Precondition** | Snapshot master/config, stock, PO/document states, user role, kỳ hạch toán |
| **Execution proof** | Màn hình/action, message log, số document do hệ thống cấp, posting date |
| **Functional outputs** | Quantity, status, material docs, billing/invoice docs, workflow, print/output nếu áp dụng |
| **FI/CO proof** | Accounting document, G/L lines, tax, cost object, AR/AP open items, clearing |
| **Comparison** | Expected, actual, delta, Pass/Fail cho từng checkpoint |
| **Defect/decision** | Defect ID, severity, owner, fix/retest evidence, accept/reject, approval |

Ảnh chụp màn hình một tổng số có thể không đủ: cần **filters, posting date, company, currency, số dòng/transaction key và chứng từ nguồn**. Không tạo bằng chứng giả hoặc thay đổi số sau khi chạy.

## 15. Quản lý defect khi expected khác actual

### 15.1. Mẫu defect có thể tái hiện

```text
Defect ID: DEF-P2P-017
Linked requirement/case: BR-P2P-01 / TC-P2P-003 v1.0
Environment: SAP QA / company 1000 / client <theo môi trường>
Summary: GR/IR còn 10 triệu thay vì expected 5 triệu sau invoice 70 EA
Precondition: GR 80 EA @500.000; invoice posted 70 EA @500.000
Expected: GRIR credit 5.000.000; AP 38.500.000; stock 80 EA
Actual: <Số thực tế có chứng từ; chưa suy đoán>
Steps to reproduce: <Các bước, PO/GR/invoice keys và posting dates>
Evidence: <FI journal, PO history, GRIR report, screenshots/log>
Impact: GR/IR close và AP reconciliation
Suspected cause: <Chưa xác định; kiểm tra price/tax/accounting/mapping>
Severity & priority: <Đánh giá theo policy>
Owner: <FI/MM functional>
Status: Open / In progress / Ready for retest / Closed
Resolution & retest: <Ghi mã transport/config/transaction và test run>
```

**Không khẳng định ví dụ defect này đã xảy ra**: đây là mẫu minh họa cách mô tả. Nếu thực tế xuất hiện 10 triệu, trước tiên kiểm tra **có invoice nào đã post, G/L account đúng, currency, period, valuation, reversal và source-of-truth report** trước khi quy kết lỗi chương trình.

### 15.2. Phân loại nguyên nhân

| Nhóm | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Requirement gap** | Chưa có quy tắc invoice-before-GR | Business owner làm rõ và phê duyệt acceptance criteria |
| **Test data/setup** | Stock đầu kỳ ≠ 0, PO đã invoice | Reset bằng dữ liệu mới/reversal hợp lệ, chạy lại |
| **Master/config** | Material không valuated hoặc valuation class khác | Xác minh thiết kế, master và account determination |
| **Authorization** | AP user không được post/approve đúng vai trò | Security/SoD review theo role matrix |
| **Integration** | Billing có nhưng không transfer sang FI | Xem message/status, mapping và interface log |
| **Functional defect** | Hệ thống ghi sai quantity/amount dù data và config đúng | Lập defect tái hiện, sửa được kiểm soát, regression |
| **Expected result sai** | Mong stock unrestricted dù QM inspection bắt buộc | Điều chỉnh expected theo requirement đã được duyệt, version và reapproval |
| **Environment/availability** | Posting period khóa ngoài kịch bản, service lỗi | Ghi BLOCKED, owner và plan chạy lại; không cho PASS giả |

Khi sửa một lỗi liên phân hệ, cần regression **những luồng cùng dùng account determination, tax, movement types hoặc posting logic**, không chỉ chạy lại ca có defect.

## 16. Ma trận 28 ca kiểm thử mẫu cho SAP_FUNCTIONAL

Dùng bảng này để thiết kế phạm vi UAT/SIT; số liệu và chi tiết policy chỉ là ví dụ. Mỗi ca phải có dataset, expected theo từng checkpoint và liên kết requirement trước khi chạy.

| ID | Kịch bản | Kết quả mong đợi cần chứng minh |
| --- | --- | --- |
| **TC01** | PO 100 EA hợp lệ, đã release | Đúng material/plant/supplier/price; PO chưa tạo stock hoặc AP invoice |
| **TC02** | GR 80 EA từ PO 100 | Material doc 80 EA, inventory Dr 40 triệu, GR/IR Cr 40 triệu theo giả định |
| **TC03** | Invoice 70 EA từ GR 80 | FI GRIR Dr 35 triệu, input tax Dr 3,5 triệu, AP Cr 38,5 triệu |
| **TC04** | Đối chiếu PO sau GR và invoice | 20 EA chưa nhận, 10 EA nhận chưa invoice, GRIR credit 5 triệu |
| **TC05** | Payment đủ invoice 38,5 triệu | Supplier item được cleared và AP open 0 trong scope |
| **TC06** | Invoice quantity vượt configured tolerance | Xử lý warning/block/reject/post đúng policy và message |
| **TC07** | Invoice đúng bằng/ngay trên/ngay dưới tolerance | Boundary values được xử lý đúng quy tắc đã duyệt |
| **TC08** | GR được nhập lặp trên cùng dataset | Detect duplicate hoặc chỉ post khi đủ nghiệp vụ; không tạo double stock do retry sai |
| **TC09** | Invoice trùng supplier/reference/date/amount | Kiểm tra duplicate invoice control theo setup; không nói SAP luôn chặn |
| **TC10** | Invoice trước GR | Xử lý theo chính sách invoice-before-GR, không ép một hành vi cố định |
| **TC11** | GR reversal sau luồng phù hợp | Có reversal reference, quantity/stock/FI ròng khớp |
| **TC12** | Invoice reversal/credit memo | FI/AP/GRIR/tax điều chỉnh theo chứng từ hợp lệ |
| **TC13** | User không đủ quyền invoice approval | Không cho thao tác trái authorization/SoD |
| **TC14** | GR ngày 31/03, invoice ngày 01/04 | GRIR còn mở tại cuối 03, posting dates đúng, không gian lận cut-off |
| **TC15** | Vật tư có QM inspection type | Lot/stock type đúng; không mặc định hàng được dùng ngay |
| **TC16** | Sales order 6 EA, tồn 8, PGI 6 | Stock còn 2 EA, FI COGS Dr 7,2 triệu / inventory Cr 7,2 triệu |
| **TC17** | Billing 6 EA @2 triệu, VAT 10% giả định | Revenue Cr 12 triệu, tax Cr 1,2 triệu, customer AR Dr 13,2 triệu |
| **TC18** | Payment 5 triệu cho invoice 13,2 triệu | AR economic open 8,2 triệu; partial/residual status theo method |
| **TC19** | Delivery mới tạo nhưng chưa PGI | Không tự kết luận stock/COGS đã biến động |
| **TC20** | Billing có accounting transfer error | Có log/status lỗi; không ghi FI thủ công để báo PASS |
| **TC21** | Customer return hoặc credit memo | Reference/stock/tax/AR được xử lý theo design, không double posting |
| **TC22** | Planned order 100 EA → production order | Material/plant/quantity/BOM/routing đúng; chưa tự GI/GR actual chỉ do conversion |
| **TC23** | QM reject 20 EA | Hạn chế stock/batch đúng scope, UD và audit, không cấp vật tư trái policy |
| **TC24** | Production order GI/confirmation/GR | Đối chiếu component quantity, actual CO cost và chứng từ kho |
| **TC25** | Open AR USD khi valuation cuối kỳ | Closing rate/method/ledger đúng; unrealized posting, reversal/delta có trace |
| **TC26** | Payment ngoại tệ sau valuation | Realized và prior valuation không bị đếm kép |
| **TC27** | Reconciliation FI GRIR khác PO history | Có company/period/currency, delta, chứng từ, giải thích/exception |
| **TC28** | Report UAT có case Fail/Blocked | RTM/cycle report không kết luận sign-off toàn bộ khi critical case chưa xử lý |

**Lưu ý:** “TC08 ngăn duplicate” không có nghĩa SAP tự động từ chối mọi lần nhận hàng cùng PO; **GR nhiều lần có thể hợp lệ** cho lượng chưa nhận. Test phải tách việc **nhận thêm thật** khỏi **lỗi người dùng/ứng dụng retry tạo duplicate** và quy định điều kiện kỳ vọng cụ thể.

## 17. Bài thực hành độc lập: từ yêu cầu tới ba ca test

### 17.1. Đề bài

Một doanh nghiệp giả định dùng company code **2000**, plant **2000**, local currency **VND**. Yêu cầu mới được business owner phê duyệt:

> “Hệ thống phải hỗ trợ nhận một phần vật tư nhập kho theo PO, đối chiếu hóa đơn cho lượng đã nhận và theo dõi công nợ còn phải trả khi thanh toán chưa đủ.”

Dữ liệu bài tập **độc lập** với ví dụ company 1000:

| Dữ kiện | Giá trị |
| --- | ---: |
| Supplier | TEST-V02 |
| Material valuated | RM-T02 |
| PO quantity | **100 EA** |
| Net unit price | **250.000 VND/EA** |
| GR thực nhận | **50 EA** |
| Invoice hợp lệ | **40 EA** |
| VAT đầu vào giả định | **8%**, chỉ phục vụ bài tập |
| Payment lần đầu | **4.000.000 VND** |
| Opening stock | **0 EA** |
| Các yếu tố khác | Không có price differences, ngoại tệ, WHT, phí hay receipt/invoice khác |

**Nhiệm vụ người học:** viết **ít nhất ba test cases** có ID, precondition, dataset, steps, expected/result source: (1) GR một phần, (2) invoice 40 EA, (3) thanh toán một phần. Nêu rõ expected cho inventory, GR/IR, supplier AP, invoice clearing và ít nhất hai điều **không được xảy ra**. Xác định thêm một negative case cần hỏi business về rule trước khi ghi expected.

### 17.2. Đáp án tính toán

```text
PO net value = 100 × 250.000 = 25.000.000 VND

GR inventory amount = 50 × 250.000 = 12.500.000 VND
GRIR credit after GR = 12.500.000 VND
Stock after GR = 50 EA

Invoice net = 40 × 250.000 = 10.000.000 VND
Input VAT giả định = 10.000.000 × 8% = 800.000 VND
Invoice gross / AP = 10.800.000 VND
GRIR credit remaining = 12.500.000 − 10.000.000 = 2.500.000 VND

Received not invoiced = 50 − 40 = 10 EA
Ordered not received = 100 − 50 = 50 EA

Payment allocated = 4.000.000 VND
AP economic outstanding = 10.800.000 − 4.000.000 = 6.800.000 VND
```

### 17.3. Ba test cases tối thiểu

| Case | Input, bước chính | Expected |
| --- | --- | --- |
| **EX-TC01 — GR** | PO 100 EA đã release; post GR 50 EA | Stock +50 EA; FI Dr Inventory 12,5 triệu, Cr GRIR 12,5 triệu; PO còn 50 EA chưa nhận |
| **EX-TC02 — Invoice** | Sau EX-TC01, post invoice 40 EA | Dr GRIR 10 triệu, Dr Input VAT 0,8 triệu, Cr AP 10,8 triệu; GRIR còn credit 2,5 triệu; không thêm stock |
| **EX-TC03 — Partial payment** | Sau EX-TC02, phân bổ payment 4 triệu | Bank/bank clearing và AP có posting phù hợp; kinh tế còn phải trả 6,8 triệu; open-item display theo partial/residual method |

**Negative case cần làm rõ:** “Invoice 55 EA khi mới GR 50 EA.” Chưa thể kết luận **bị chặn chắc chắn**, vì cơ chế invoice verification/tolerance và invoice-before-GR policy có thể khác. Viết expected có điều kiện hoặc ghi câu hỏi chờ quyết định business owner trước khi đánh dấu Pass/Fail.

**Hai negative assertions tối thiểu:** GR **không tự tạo AP invoice**; invoice post **không tự tăng thêm 40 EA tồn kho**. Có thể thêm negative assertion: chưa có payment reference thì không được kết luận invoice đã paid.

### 17.4. Tự chấm chất lượng bộ case

Một câu trả lời đạt yêu cầu phải:

- Có **ba ID riêng** và giữ dependency GR → invoice → payment.
- Ghi rõ **company, plant, currency, material, supplier, quantity, price, tax giả định, opening stock**.
- Có phép tính **12,5 / 10 / 0,8 / 10,8 / 2,5 / 6,8 triệu** đúng ngữ cảnh và dấu Nợ/Có.
- Phân biệt **10 EA received-not-invoiced** với **50 EA ordered-not-received**.
- Nêu **evidence SAP** như PO history, material document, FI G/L, vendor line items, payment/clearing.
- Không gán một thông báo hoặc transaction code làm bằng chứng duy nhất.
- Không coi partial payment luôn **clear invoice gốc**; phụ thuộc phương pháp payment/clearing.
- Ghi rõ **policy chưa được xác nhận**, không tự bịa tolerance.

## 18. Kiểm soát chất lượng test design và điều kiện kết thúc UAT

### 18.1. Checklist review trước khi thực thi

| Câu hỏi review | PASS nếu |
| --- | --- |
| Requirement rõ và được owner duyệt? | Có ID, version, business owner, rule và acceptance criteria có thể đo |
| Có traceability? | Mỗi AC quan trọng trỏ tới scenario/case và dataset |
| Precondition đầy đủ? | Master/config/role/transaction baseline và kỳ đã được nêu |
| Expected có thể kiểm chứng? | Ghi rõ status, document key, quantity, amount, bút toán và nguồn tra |
| Có negative/boundary? | Điều kiện chặn, vượt ngưỡng, reversal/partial và quyền được đưa vào scope |
| Có accounting checks? | Các bước MM/SD/PP có FI/CO ảnh hưởng được kiểm tra đúng thời điểm |
| Có test data không trùng? | PO/invoice/stock/role phù hợp, baseline đủ để chạy lại |
| Có môi trường an toàn? | Dữ liệu giả, quyền QA, không động chạm nghiệp vụ production |
| Có tiêu chí thất bại? | Fail, Blocked, Not Run và defect được định nghĩa riêng |
| Có phương án retest? | Fix/transport và regression được ghi version, không xóa evidence cũ |

### 18.2. Điều kiện nghiệm thu một chu kỳ

Một chu kỳ SIT/UAT có thể trình **business sign-off** khi hồ sơ cho thấy **phạm vi và critical acceptance criteria đã được kiểm thử theo policy**, defects còn mở đã được phân loại tác động, không có blocker không được chấp nhận, và người phê duyệt có đủ chứng cứ. **Không có ngưỡng “100% Pass” mặc định áp dụng cho mọi dự án**: tỷ lệ coverage/pass và điều kiện go-live phải được định nghĩa trước theo rủi ro, quy định và thẩm quyền doanh nghiệp.

Nếu một critical process như **invoice-to-FI posting** hoặc **payment clearing** chưa được kiểm thử do thiếu data/role, không nên công bố nó “đã nghiệm thu” chỉ vì các test UI khác đều Pass. Những trường hợp **Accepted Exception** phải có risk owner, biện pháp bù trừ, hạn và quyết định có thẩm quyền.

## 19. Tổng kết tư duy SAP Functional Tester

Một yêu cầu tốt phải được nối vào **một hoặc nhiều scenario**, mỗi scenario có **test cases đủ dữ liệu**, mỗi case có **expected result đo được** và **bằng chứng từ đúng phân hệ**. SAP Functional Tester không chỉ hỏi “nhấn nút có lưu được không?” mà còn hỏi: **master data có đúng không, chứng từ có liên kết không, lượng tồn đổi thế nào, FI/CO ghi gì, người không đủ quyền có bị ngăn không, và khi lỗi thì có đảo/khôi phục được không?**

**Hồ sơ bàn giao cho SAP_FUNCTIONAL:** danh sách yêu cầu/AC đã phê duyệt, risk & coverage matrix, test scenario list, test case specs, versioned datasets/baseline, expected calculations, execution evidence, defect/retest register và báo cáo sign-off. Khi các thành phần này được liên kết nhất quán, nhóm dự án có thể kiểm chứng chất lượng quy trình SAP từ yêu cầu kinh doanh đến dữ liệu chủ, chứng từ, bút toán và kết quả triển khai mà không phụ thuộc vào suy đoán của người chạy test.
