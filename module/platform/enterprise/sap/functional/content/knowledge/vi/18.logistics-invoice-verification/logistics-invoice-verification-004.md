# Kiểm thử invoice block và điều kiện giải phóng hóa đơn

Một invoice đã post có thể bị khóa thanh toán dù khoản phải trả đã được ghi. Khi receipt bổ sung, credit hoặc kết quả kiểm tra chất lượng làm nguyên nhân không còn đúng, invoice cũng chưa chắc tự được giải phóng ngay. Cần kiểm cả nguồn lỗi, hành động release và trạng thái thực tế sau đó.

Mục tiêu của bài là chứng minh bốn việc: **block được đặt đúng, nguyên nhân được xử lý đúng, chỉ actor/quy trình có thẩm quyền được release, và kết quả còn truy được trong lịch sử**. Đây là nội dung SAP Functional nối mua hàng, kho, chất lượng, FI/AP và kiểm soát chi phí.

Case BL04 là fixture học tập tự chứa. Các mã, accounts, ngưỡng và roles phải map vào môi trường thử; không phải defaults SAP. Bài không xác nhận đã chạy tenant, không gửi invoice hoặc thực hiện payment thật.

## 1. “Blocked” đang nói về lớp nào?

| Lớp/trạng thái | Cần phân biệt |
|---|---|
| Posting error | Không hoàn tất posting; chưa thể coi là invoice posted |
| Draft/parked | Đã lưu để xử lý tiếp, chưa phải full actual posted liability |
| Posted, payment blocked | Invoice/FI có thể đã post; payment bị khóa |
| Workflow pending/error | Quy trình approval đang chờ/lỗi; cần đọc payment state riêng |
| Released for payment | Block tương ứng được xử lý, chưa đồng nghĩa đã trả |
| Payment proposal | Đề xuất chọn item, chưa phải payment thực tế |
| Paid/cleared | Có payment/clearing references phù hợp |

Không dùng một cột status tổng quát để kết luận toàn chuỗi. Khi invoice bị block sau posting, AP không được bỏ khỏi liability chỉ vì chưa trả tiền.

### 1.1. Ba dữ liệu cần đọc riêng

1. **Item blocking reasons:** quantity, price, quality, date, manual item hoặc lý do khác theo scenario.
2. **Header/AP payment block:** trạng thái đang ngăn payment của invoice/vendor item.
3. **Workflow/release history:** actor, decision, action, thời điểm và cơ chế đã dùng.

Có thể có historical reason flag còn lưu sau khi header đã được release. Tiêu chí test phải dựa trên action/path cụ thể, không bắt mọi flags đều trống trong mọi trường hợp.

### 1.2. Một item có thể khóa cả invoice

Invoice có nhiều items; một item có vấn đề có thể khiến toàn invoice/vendor item bị payment block. Item tốt không tự được coi đã trả hoặc đã release riêng.

Khi dùng chức năng release toàn invoice, kiểm phạm vi ảnh hưởng tới tất cả items. Không chọn một dòng rồi giả định chỉ dòng đó được giải phóng.

## 2. Các loại block và nguồn phát sinh

| Loại | Nguồn cần kiểm | Điều kiện test cần có |
|---|---|---|
| Quantity variance | Invoice quantity so với receipt/history phù hợp | PO/GR/IR mode, net quantities và tolerance |
| Price variance | Invoice value/price so với basis kiểm | Currency, price unit, conditions và tolerance |
| Quality inspection | QM settings và trạng thái inspection/acceptance | Inspection source và usage decision |
| Schedule/date | Thời điểm invoice/receipt so với điều kiện ngày | Dates, calendar và tolerance |
| Amount | Item amount check được kích hoạt | Basis amount, company settings và boundary |
| Manual item | Actor đặt lý do ở item | Quyền, reason và scope |
| Manual header | Payment block key ở header | Nguồn đặt và owner giải phóng |
| Stochastic | Kiểm ngẫu nhiên được kích hoạt | Company, threshold/probability và evidence |
| FI-origin payment block | FI/AP item hoặc process tài chính | Source FI và công cụ xử lý phù hợp |

Không phải mọi loại dùng cùng cách automatic release. Không chọn “variance” để xử lý một block do FI đặt nếu công cụ không hỗ trợ nguồn đó.

SAP phân biệt lựa chọn blocked due to variances, manual header payment block và stochastic block trong release processing. [Choosing Blocked Invoices — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/6771b6531de6b64ce10000000a174cb4.html?locale=en-US).

### 2.1. Không thấy trong danh sách không có nghĩa không blocked

Kiểm company, supplier, invoice/year, ngày, blocking procedure, processing mode và quyền. Sau đó xác định block phát sinh trong LIV hay FI.

SAP giải thích Release Blocked Invoices xử lý block thuộc nguồn LIV phù hợp; FI-origin block có thể phải được xử lý ở FI. [Function of Release Blocked Invoices — SAP Community by SAP](https://community.sap.com/t5/enterprise-resource-planning-blog-posts-by-sap/what-is-the-function-of-release-blocked-invoices-app/ba-p/13514163).

Đây là hướng phân loại theo nguồn; không phải quyền sửa backend table hoặc tự thêm record để invoice xuất hiện.

### 2.2. Quality không chỉ là “hàng tốt”

Đọc QM/invoice-block settings, inspection lot, usage decision và scope GR liên quan. Một note “đã kiểm” hoặc stock transfer không tự thay positive usage decision nếu quy trình yêu cầu.

Block cũng có thể do inspection chưa hoàn tất, không chỉ do kết quả xấu. Người AP không tự thay quyền QM bằng cách bỏ cờ.

### 2.3. Stochastic cần kiểm cách khác

Một mẫu nhỏ không đúng tỷ lệ kỳ vọng không tự là lỗi random logic. Chốt cấu hình và phương pháp kiểm; dùng cohort/test setup phù hợp nếu cần kiểm xác suất.

SAP mô tả stochastic block ở cấp toàn invoice, được cấu hình theo company và threshold/probability. [Use Further Blocking Reasons — SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/use-further-blocking-reasons).

Đừng đánh PASS vì một invoice sạch không bị block; nó có thể chỉ là một kết quả random. Cũng không lặp tạo invoice thật tới khi có kết quả mong muốn.

## 3. Tolerance và message control

### 3.1. Chốt basis trước ngưỡng

~~~text
Company code:
Tolerance/check đang dùng:
Lower/upper:
Absolute/percentage:
Check active hoặc do not check:
Currency/price unit/UoM:
Invoice/PO/GR basis:
PO-based hay GR-based IV:
Supplier-specific rules nếu có:
Message và posting behavior:
Expected block type:
~~~

Giá chênh 3% chưa đủ kết luận nếu không biết check nào active, basis quantity/value và cách kết hợp limits.

Không tự suy “Do not check” là limit 0. Không coi field để trống là cùng nghĩa với kiểm không cho variance.

### 3.2. Boundary tests

Với policy lab upper 2%:

- Dưới ngưỡng:1,99%.
- Đúng ngưỡng:2,00%.
- Vượt ngưỡng:2,01%.
- Cùng tỷ lệ nhưng quantity/amount khác.
- Currency/price unit khác trong nhánh riêng.
- Price reduction/lower limit nếu requirement có.

Policy phải nói đúng toán tử và basis. Sau đó map vào configuration được hỗ trợ và kiểm actual, không gọi con số 2% là mặc định SAP.

### 3.3. Payment block khác hard posting error

Có check cho phép post rồi block payment; có validation ngăn posting hoặc chỉ warning tùy process/configuration.

Bài kiểm “posted but blocked” cần chứng minh invoice và accounting đã được tạo. Nếu bị error trước posting, đó là actual khác; không đánh PASS chỉ vì cùng có chữ error/block.

### 3.4. Một lỗi có thể che lỗi khác

Request thiếu mandatory field có thể dừng trước price check. Ca âm thiếu field không chứng minh price block hoạt động.

Chuẩn bị baseline hợp lệ rồi thay một biến để kiểm nguyên nhân riêng. Với multi-reason case, giữ đủ evidence để biết từng reason thực sự xuất hiện.

## 4. Nguyên nhân hết hiệu lực chưa phải đã release

SAP nêu invoice đã bị block tiếp tục blocked cho tới khi release. Receipt bổ sung, price correction/credit hoặc positive inspection result có thể làm lý do hết hiệu lực, nhưng vẫn cần release processing phù hợp. [Validity of a Block — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/8a70b6531de6b64ce10000000a174cb4.html).

Phải có hai checkpoints:

~~~text
A. Root cause đã được xử lý?
B. Payment block thực tế đã được release?
~~~

Đừng chụp GR mới rồi kết luận invoice đã được trả hoặc released.

### 4.1. Automatic release

Automatic release kiểm lại các reasons thuộc phạm vi hỗ trợ. Reason không còn đúng được xử lý; khi không còn các reasons cần giữ block và không có manual header block ngăn, invoice có thể được release.

SAP mô tả automatic release cho blocked due to variances và yêu cầu xử lý manual header block riêng. [Releasing Invoices Automatically — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/7371b6531de6b64ce10000000a174cb4.html).

“Automatic” có thể là một lần execute hoặc background job. Nó không bảo đảm chạy ngay sau mỗi GR; kiểm schedule, selection, logs và result.

### 4.2. Manual release theo reason hoặc toàn invoice

Manual processing có thể xử lý reasons riêng hoặc release toàn invoice theo quyền. Release toàn invoice có thể xóa payment block ở vendor line nhưng giữ item reason indicators.

SAP Learning nêu sự khác biệt này và yêu cầu save để hiệu lực. [Releasing Blocked Invoices — SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/releasing-blocked-invoices-1).

Không dùng item flags còn lưu để kết luận manual overall release đã thất bại nếu payment block đã được xử lý đúng. Ngược lại, một dòng chuyển màu trên UI chưa đủ nếu chưa save/readback.

### 4.3. Workflow release

Workflow for Blocked Invoice khác Workflow for Parked Invoice as Complete. Một cái xử lý invoice đã block; cái kia có thể liên quan phê duyệt để post invoice đã chuẩn bị.

SAP nêu approval của blocked-invoice workflow có thể release payment ở header nhưng item blocking indicators vẫn được giữ. [Manage Workflows for Supplier Invoices — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/9bd9a6b4124446a5b31ddfecbff07508.html).

Không chạy release app chỉ để xóa historical flags khi mục tiêu workflow đã đạt và không có yêu cầu khác. Kiểm actual header/AP state, decisions và business policy.

## 5. Quyền và policy release

Role gợi ý:

| Nhãn | Nhiệm vụ |
|---|---|
| AP-B04 | Nhập/post invoice, đọc block và source |
| BUY-B04 | Xác minh agreement/PO/price |
| WH-B04 | Ghi nhận receipt thật |
| QM-B04 | Inspection/usage decision |
| REL-B04 | Release theo quyền và policy |
| WF-B04 | Workflow approver nếu scenario dùng |
| ADM-B04 | Chẩn đoán kỹ thuật/job/workflow |
| AUD-B04 | Đọc history và đối chiếu |

Các nhãn không phải accounts đã có. Không để một technical admin completion thay cho business approval.

Lab yêu cầu:

- AP không tự release ngoại lệ do mình nhập nếu policy phân tách nhiệm vụ.
- Release có reason/source và actor truy được.
- Không sửa PO price, GR quantity hoặc tolerance chỉ để làm hết block.
- Ngoại lệ manual release khi reason còn hiệu lực phải có quyết định cụ thể trong nhánh được phép.
- Mass release chỉ gồm invoices nằm trong scope đã duyệt.
- Không thực hiện payment thật để thử block.

Công cụ có thể cho thao tác kỹ thuật nhưng vẫn trái policy. Khi đó ghi control gap/FAIL; không tự coi action success là business authorization.

## 6. Case BL04: nhiều lý do trên một invoice

### 6.1. Fixture

Không có PRACTICE_CONTEXT riêng được cung cấp. BL04 là dữ liệu tự chứa.

| Dữ kiện | Giá trị |
|---|---|
| Company/plant | C804/P804 |
| Supplier | SUP-B04 |
| Currency/UoM | VND/EA, giá cho 1 EA |
| PO | PO-BL04, đã duyệt |
| Initial stock/balances |0 cho phạm vi case |
| Price control |S cho cả hai materials |
| Tax/FX/freight/discount |Không xét |
| Payment |Chưa có |
| Workflow/manual header block |Không dùng trong nhánh AUTO chính |
| Reversal/return/other postings |Không có ngoài sequence |
| Môi trường |Sandbox/local MM–FI, mapping hợp lệ |
| Kỳ thử |Tháng 11/2027, được phép trong fixture |

PO items:

| Item | Quantity/price | Value | Điều kiện |
|---|---|---:|---|
|10 MAT-B10 |100 EA × 100.000 |10.000.000 |S100.000, PO-based IV, không GR-based |
|20 MAT-B20 |10 EA × 50.000 |500.000 |S50.000, GR-based IV và QM invoice block trong scope |
|**Total** | |**10.500.000** | |

Item 10 dùng PO-based để kiểm invoice 100 khi mới nhận 80; không áp expected này cho GR-based chưa có receipt.

Item 20 có GR 10 vào quality inspection stock và inspection chưa hoàn tất. Fixture được cấu hình để invoice nhận quality blocking reason; không chỉ có một note “QC pending”.

### 6.2. Policy/tolerance của lab

- Quantity invoice vượt net receipt theo basis item 10 tạo quantity block.
- Upper price variance cho item 10: vượt 2% tạo price block.
- Đúng 2% không block theo policy lab đã chốt; kiểm actual comparator trong tenant.
- Item 20 đang inspection pending tạo quality block.
- Cho phép post invoice của case rồi khóa payment; không hard error trước posting.
- Nhánh AUTO chỉ release sau khi các reasons được xử lý và release processing hoàn tất.
- Không có manual header/FI block hoặc workflow hold khác trong nhánh chính.
- Không thực hiện payment thật.

Các rules này phải được map vào configuration/company/scenario thực tế. Nếu tenant không tái tạo được đồng thời ba reasons, ghi thiếu precondition và chuẩn bị clone/thiết kế kiểm tương ứng trước khi kết luận.

### 6.3. Source events

| Mốc | Event |
|---|---|
| B0 | GR item 10:80 EA/value 8.000.000 |
| B0 | GR item 20:10 EA/value 500.000 vào QI, inspection pending |
| B1 | Post invoice item 10:100 EA giá 103.000, value 10.300.000 |
| B1 | Cùng invoice, item 20:10 EA giá 50.000, value 500.000 |
| B2 | GR bổ sung item 10:20 EA giá 100.000 |
| B3 | Subsequent credit 300.000 cho phần price variance item 10 đã invoice |
| B4 | QM hoàn tất positive usage decision và stock action đúng flow |
| B5 | Chạy release processing đúng scope, đọc lại kết quả |

Các mã B0…B5 là checkpoints, không phải document numbers. Giữ PO/item, GR/year/item, invoice/year/items, credit và FI references thật.

## 7. B1: chứng minh block nhưng invoice đã post

### 7.1. Quantity và price

Item 10:

~~~text
PO 100 EA.
Net GR 80 EA.
Invoice 100 EA.
Quantity vượt receipt:20 EA.

PO price 100.000.
Invoice price 103.000.
Price increase:(103.000−100.000)/100.000 = 3%.
Price variance trên 100 EA:300.000.
~~~

Item 20 không quantity/price variance theo fixture, nhưng inspection pending. Không bỏ item 20 chỉ vì amount 500.000 nhỏ hơn item 10.

### 7.2. Expected reasons

| Item | Quantity | Price | Quality |
|---|---|---|---|
|10 |Còn hiệu lực |Còn hiệu lực |Không áp dụng trong fixture |
|20 |Không có |Không có |Còn hiệu lực |

Header/AP payment blocked. Một item có nhiều reasons và một invoice có nhiều items; test cần thấy đúng scope mỗi reason.

### 7.3. Accounting

Sau hai receipts B0:

~~~text
Inventory debit 8.500.000.
GRIR credit 8.500.000.
AP 0.
~~~

Invoice B1:

~~~text
Nợ GRIR:10.500.000
Nợ PRD:300.000
    Có AP:10.800.000
~~~

Sau B1:

~~~text
Stock item 10:80 EA/value 8.000.000.
Stock item 20:10 EA/value 500.000 trong QI.
Inventory total 8.500.000.
GRIR debit net 2.000.000.
PRD debit 300.000.
AP credit 10.800.000, payment blocked.
~~~

GRIR debit 2.000.000 phản ánh phần invoice trước receipt theo fixture PO-based. Không gọi đó là lý do bỏ invoice khỏi AP. Không thêm physical stock 20 EA chỉ từ invoice.

### 7.4. Ca âm release quá sớm

Chạy automatic check ở B1 trước correction. Expected nhánh AUTO: invoice vẫn blocked, reasons còn hiệu lực không được coi là resolved.

Nếu manual overall release có quyền kỹ thuật, action có thể khác automatic. Không dùng nó thay cho kết quả ca AUTO. Nhánh manual phải có policy và evidence riêng.

Không post lại invoice để thử; dùng source cũ và readback. Retry posting có thể tạo duplicate liabilities.

## 8. B2: receipt bổ sung chỉ giải quyết quantity

GR 20 EA ở giá 100.000:

~~~text
Nợ Inventory:2.000.000
    Có GRIR:2.000.000
~~~

Expected sau GR:

- Item 10 net GR 100/net IR 100.
- Inventory total 10.500.000.
- GRIR net 0.
- PRD 300.000 vẫn debit.
- AP 10.800.000 vẫn credit.
- Price và quality reasons chưa được xử lý.

Sau release check đúng scope, quantity reason có thể được đánh giá không còn đúng và được xử lý theo automatic path. Header vẫn blocked vì price và quality.

Không kết luận đã release chỉ vì GRIR về 0. GRIR là accounting balance, không phải tổng hợp mọi blocking reason.

Với GR-based branches khác, receipt bổ sung phải có assignment phù hợp để recheck đúng invoice/GR scope. Không suy bất kỳ receipt mới cùng material đều giải quyết block; giữ source links.

## 9. B3: xử lý price bằng subsequent credit

### 9.1. Value correction

Credit 300.000 cho transaction đã invoice item 10, theo quy trình được phép:

~~~text
Nợ AP:300.000
    Có PRD:300.000
~~~

Cumulative invoiced quantity item 10 vẫn 100 EA. Invoice value ròng item 10:

~~~text
10.300.000−300.000 = 10.000.000.
~~~

Total AP ròng cả invoice/credit 10.500.000. Original invoice 10.800.000 giữ nguyên; credit là source riêng. Không sửa amount original trên export.

### 9.2. Recheck price

Trong fixture đã map đúng, price variance reason không còn hợp lệ sau credit. Chạy automatic release check; price reason được xử lý nhưng header vẫn blocked do item 20 quality pending.

SAP nêu subsequent credit có thể làm price-blocking reason hết hiệu lực; actual recheck vẫn cần release processing. [Validity of a Block — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/8a70b6531de6b64ce10000000a174cb4.html).

Nếu tenant không đánh giá đúng scope credit theo expected, giữ source/history và actual message. Không chuyển thành manual release rồi ghi automatic PASS.

### 9.3. Không tăng/giảm quantity giả

Không post invoice âm 3 EA × 100.000 chỉ để giảm 300.000 nếu bản chất là price-only credit. Quantity credit và subsequent credit có update behavior khác nhau.

Không đổi PO price sau sự kiện để che invoice chưa được supplier chấp nhận. Price change hợp lệ là branch khác với approval/change history riêng.

## 10. B4–B5: chất lượng xong và release thực tế

QM-B04 ghi positive usage decision, xử lý stock theo flow đã thiết kế. Giữ inspection source, decision, actor/time và quantity. Chuyển QI sang unrestricted không thêm inventory value trong fixture; đây không phải receipt mới.

Checkpoint trước release run:

~~~text
Quantity reason:không còn hợp lệ.
Price reason:không còn hợp lệ.
Quality reason:không còn hợp lệ.
Payment block:cần đọc actual, không tự giả đã mất.
~~~

Sau automatic release processing B5:

- Invoice nằm trong selection thật.
- Các invalid reasons được xử lý theo path này.
- Payment block ở invoice/AP được release theo expected.
- Không còn một manual header/FI block ngoài scope.
- AP ròng vẫn 10.500.000; release không tạo payment.
- Invoice/credit/GR/QM references và logs còn truy được.

### 10.1. Bảng tiến trình

| Checkpoint | Quantity reason | Price reason | Quality reason | Expected payment state nhánh AUTO |
|---|---|---|---|---|
| B1 |Valid |Valid |Valid |Blocked |
| B2 sau GR và recheck |Invalid/đã xử lý |Valid |Valid |Blocked |
| B3 sau credit và recheck |Đã xử lý |Invalid/đã xử lý |Valid |Blocked |
| B4 sau usage decision, trước run |Không còn valid |Không còn valid |Không còn valid |Chưa tự kết luận released |
| B5 sau run/readback |Được xử lý theo path |Được xử lý theo path |Được xử lý theo path |Released theo actual header/AP |

Đây là bảng trạng thái nguyên nhân, không bắt mọi UI dùng đúng chữ Valid/Invalid.

### 10.2. Accounting cuối

~~~text
Inventory 10.500.000.
GRIR 0.
PRD 0 sau credit.
AP credit 10.500.000 trước payment.
~~~

AP ròng 10.500.000 gồm invoice gốc credit 10.800.000 và subsequent credit debit 300.000 ở các documents riêng. Khi đọc payment block, kiểm vendor item của invoice gốc; không giả định một line đã tự đổi amount thành 10.500.000.

Release không thay PO/GR quantity, không ghi thêm expense và không xóa liability. Nếu amounts thay đổi đúng lúc release, phải tìm source accounting event riêng; không tự gán cho action release.

## 11. Các nhánh release độc lập

### 11.1. MANUAL-HEADER

Clone BL04 có thêm manual header payment block được đặt ở creation theo flow LIV hỗ trợ. Hoàn tất B2/B3/B4 rồi chạy automatic variance release.

Expected: variance reasons có thể hết nhưng invoice vẫn giữ manual header block. REL-B04 xử lý bằng đúng blocking procedure/manual action theo policy, save và đọc lại AP.

Không gọi đây là automatic release hoàn tất. Giữ reason của manual hold, người cho phép và người thao tác.

### 11.2. MANUAL-OVERALL

Clone invoice blocked với source/reason đầy đủ. Lab chỉ cho overall release khi có quyết định ngoại lệ cụ thể của owner; user thử âm không được thay quyết định này.

Test tách:

1. User display-only không thể release toàn invoice.
2. User có quyền chỉ một số reasons không được giả định có overall release.
3. Authorized user release đúng invoice/scope, save.
4. Header/AP payment block được đọc lại.
5. Item reasons còn lưu được giải thích theo path.
6. Original reason, decision, actor/time và source không mất.

Nếu system cho một user trái policy release, ghi FAIL/control gap. Không coi nút có sẵn là evidence thẩm quyền nghiệp vụ.

### 11.3. WORKFLOW

Dùng Workflow for Blocked Invoice, không nhầm parked-complete workflow. Chốt start/step conditions, recipients, fallback, one/all approvals và exception outcome.

Dedicated lab policy có thể cho workflow approver quyết định một ngoại lệ sau review, hoặc yêu cầu root cause đã xử lý trước approve; ghi rõ branch nào. Không đổi policy giữa lúc kết luận.

Expected:

- Approver đúng người và scope.
- Buyer/AP không tự approve trái phân tách.
- No-agent/error không được ghi là approved.
- Approval/rejection/rework có actual outcome phù hợp cấu hình.
- Header/AP payment state được đọc lại.
- Item flags còn lưu không tự là FAIL nếu workflow path đúng hành vi.
- Actual processor/comment/time truy được.

Một workflow completed không tự chứng minh payment block đã được bỏ: rejection/exception outcome có thể kết thúc workflow nhưng giữ invoice blocked.

### 11.4. FI-ORIGIN

Invoice sạch đã post, sau đó FI đặt payment block trong branch riêng. Xác định source ở FI và dùng đúng owner/tool.

Không thấy trong Release Blocked Invoices theo LIV selection có thể đúng phạm vi công cụ. Không tạo backend record hoặc post lại invoice để làm nó xuất hiện.

Sau FI action được phép, đọc lại cả AP và invoice view; giữ nguồn đặt/gỡ block. Không ghi nó là LIV variance release.

### 11.5. SCHEDULE và STOCHASTIC

Schedule branch cần planned date, posting date và clock/calendar; reason hết khi tới điều kiện ngày vẫn cần release process.

Stochastic branch cần cấu hình và test population; kiểm origin/header state và review/release route. Không ép kết quả random từng document theo kỳ vọng tỷ lệ.

Các branches này độc lập, không cộng vào số liệu BL04 chính.

## 12. Kiểm kết quả tới AP và payment scope

### 12.1. Readback sau release

Đọc ít nhất:

~~~text
Invoice/year và accounting references:
Item reasons còn lưu:
Header payment block:
AP vendor-line payment block:
Workflow/job/release status:
Actor/time/reason:
Amounts và source history:
Payment/clearing status:
~~~

Không chỉ nhìn invoice biến mất khỏi blocked list. Nó có thể bị lọc sai, canceled, ngoài kỳ hoặc user không có quyền xem.

Không dùng item flags trống làm tiêu chí duy nhất. Phải biết action là automatic reason cleanup, manual overall release hay workflow.

### 12.2. Payment eligibility khác payment

Một AP item đã release vẫn có thể chưa được chọn do due date, payment method, supplier/master hold, proposal parameters hoặc ngoại lệ FI khác.

Nếu mục tiêu có kiểm proposal, dùng môi trường thử và kiểm logs/selection. Không phát hành payment medium hoặc lệnh ngân hàng thật.

Bằng chứng payment thật cần documents/clearing phù hợp; proposal hoặc released status chưa đủ. Release không tự sửa payment terms hoặc bảo đảm supplier đã nhận tiền.

### 12.3. Cash discount

Nếu chọn chức năng dịch chuyển cash discount days khi release, kiểm field và kết quả ở vendor line theo đúng process. Không tự hiểu là đổi baseline date.

SAP Learning phân biệt thay cash discount days với baseline date trong release processing. [Releasing Blocked Invoices — SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/releasing-blocked-invoices-1).

Case BL04 chính không có discount. Extension cần dates/terms và expected riêng, tránh thay ngày để che xử lý chậm.

## 13. Background job, retry và thay đổi đồng thời

### 13.1. Job hoàn tất không đủ

Lưu job ID/variant, company, invoice/year range, processing mode, blocking procedure, run time và từng item result.

Một job successful có thể không chọn invoice cần kiểm. Cần actual selection và outcome, không chỉ status kỹ thuật.

Các ca cần có:

- Invoice đúng scope được chọn.
- Invoice khác supplier/company/year không bị release ngoài ý định.
- Manual header/FI block không bị coi như variance thông thường.
- Còn reason hợp lệ thì không release theo AUTO policy.
- Job bỏ qua/cảnh báo/lỗi có owner.
- Rerun không tạo invoice, credit hoặc payment trùng.

### 13.2. Hai actor cùng xử lý

Nếu workflow approver và AP/manual releaser cùng mở một invoice:

1. Ghi cùng source key và state trước.
2. Một actor thực hiện action.
3. Actor còn lại refresh/submit theo test được phép.
4. Đọc final payment state và audit.
5. Giữ lock/conflict/stale-state messages.
6. Không coi hai màn hình cũ là hai decisions có hiệu lực.

Không retry liên tục khi chưa biết request trước đã commit. Timeout không chứng minh action chưa xảy ra.

### 13.3. Source đổi giữa review và release

GR/credit/quality hoặc invoice cancellation có thể xảy ra sau khi người dùng mở màn hình. Readback source và status trước khi chốt kết quả.

Một approval dựa trên amount/version cũ cần được đánh giá theo design. Không sửa evidence để gán decision cũ cho nội dung mới.

### 13.4. API/integration

External status “approved” không tự bằng local payment block đã được gỡ. Giữ external/local keys, action response, invoice/AP readback và actual processor.

Không dùng technical user completion để làm log trông như business approver đã duyệt. Nếu có integration service account, ghi đúng vai trò và identity propagation theo thiết kế.

## 14. Evidence và runbook

### 14.1. Bộ evidence

| Nhãn học tập | Nội dung |
|---|---|
| E-BASE | PO/GR/invoice/quality baseline và amounts |
| E-CFG | Tolerance, message, QM, manual/stochastic/workflow controls |
| E-BLOCK | Reasons từng item, header/AP block và source origin |
| E-FIX | GR/credit/usage decision hoặc quyết định ngoại lệ |
| E-RUN | Release mode, selection, job/action result |
| E-WF | Definition/instance/work item, recipients và decisions |
| E-AUTH | Actor/quyền/thẩm quyền của ca dương và âm |
| E-POST | Invoice/credit/accounting readback |
| E-PAY | AP/proposal/payment scope nếu được giao |
| E-HIST | Timeline trước–sau, original và correction links |
| E-RESULT | Expected/actual, kết luận và gaps |

E-* là labels hồ sơ, không phải SAP object types.

### 14.2. Runbook

1. Xác nhận product/release/app, accounts thử và policy.
2. Đọc cấu hình thực tế; không tự dùng tolerance mặc định.
3. Tạo hoặc dùng baseline hợp lệ, giữ PO/GR/QM sources.
4. Post invoice theo fixture, đọc actual posting và blocks.
5. Chạy ca release quá sớm để kiểm AUTO không bỏ valid reasons.
6. Sửa từng nguyên nhân bằng owner/process đúng.
7. Sau mỗi correction chụp before-run và after-run.
8. Đọc header/AP cùng item reasons theo semantics của path.
9. Kiểm amount/quantity không bị release thay đổi ngoài scope.
10. Kiểm actor/logs, ca âm và scope loại trừ.
11. Nếu có workflow/job, đối chiếu runtime với invoice/AP.
12. Bàn giao kết quả từng branch.

Không dùng real supplier messaging hoặc payment thật. Không sửa trực tiếp backend data.

### 14.3. Mẫu actual

~~~text
Case/branch:
Environment/release/app:
Company/supplier/invoice/year:
PO/GR/credit/inspection references:
Posting status:
Blocking source/procedure:
Reasons theo item:
Header/AP block trước:
Correction hoặc quyết định ngoại lệ:
Release action/mode/actor/time:
Selection/job/workflow references:
Item reasons sau:
Header/AP block sau:
Amounts/quantity readback:
Payment state:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner:
~~~

### 14.4. Report grain

Invoice có nhiều items/reasons, workflow có nhiều events và job có nhiều attempts. Nối tất cả có thể nhân invoice amount.

Ví dụ invoice 10.800.000 có 3 reasons không trở thành 32.400.000 liabilities. Giữ invoice/accounting grain riêng với reason/event bridges.

Không đếm item flags còn lưu sau workflow thành “3 unpaid blocks” nếu header/AP đã được release đúng path. Report nên có các cột khác nhau cho current payment block, recorded reasons và release history.

## 15. Chẩn đoán sai lệch

| Triệu chứng | Kiểm trước | Tránh kết luận sai |
|---|---|---|
| Invoice error trước post | Status/documents thực tế | Coi đã post và blocked |
| Không blocked khi vượt policy | Check active, basis, company, message/flags | Tolerance field có số là đủ |
| GR mới nhưng còn blocked | Reasons khác và release processing | GR tự release ngay |
| GRIR 0 nhưng invoice blocked | Price/QM/manual/workflow reasons | GRIR 0 là điều kiện duy nhất |
| Auto run không release | Valid reasons, manual header, selection/job | Tự chuyển manual để gọi AUTO pass |
| Item reason còn sau workflow | Header/AP state và path semantics | Mọi flag phải trống |
| Workflow completed nhưng AP blocked | Decision/exception outcome và update errors | Completed luôn nghĩa approved |
| Không có trong release list | Origin FI/LIV, filters, blocking procedure | Không tồn tại block |
| Manual whole release ảnh hưởng mọi items | Scope action và quyền | Chỉ dòng đang chọn được release |
| Có release toast nhưng readback chưa đổi | Save/commit/lock/stale UI | Chụp toast là đủ |
| AP không vào proposal | Due date/method/master/parameters | Invoice vẫn LIV blocked |
| Blocked AP không vào liability report | Posted status và report filters | Chưa trả thì chưa có nợ |
| Quality còn block | Usage decision/source QM | Note “passed” thay decision |
| Price credit không giải quyết reason | Source/aggregate check và credit type | Dùng quantity giả để bù tiền |
| Rerun release tạo document trùng | Request type/source retry | Release cần post lại invoice |
| Report amount nhân theo reasons | Grain/key/joins | Sửa accounting amounts |
| Small random sample không đúng tỷ lệ | Stochastic design và sample | Random logic chắc chắn hỏng |
| Manual block ở FI | FI owner/source tool | Sửa LIV tables để hiện invoice |

### 15.1. Trạng thái kết quả

- **PASS:** preconditions đủ, actual đạt expected và evidence truy được.
- **FAIL:** đủ điều kiện nhưng block/release/control không đạt.
- **BLOCKED:** thiếu cấu hình, account, quyền hoặc source cần thiết.
- **NOT RUN:** chưa thực hiện.

“Reason không còn hợp lệ” là checkpoint của correction, chưa tự là PASS cho release. “Header đã released” chưa tự là PASS cho audit/thẩm quyền nếu actor sai policy.

### 15.2. Mẫu defect

~~~text
Title:[branch][control] Sai lệch quan sát được
Environment/product/release/app:
Invoice/company/year:
Blocking source và reasons:
Preconditions:
Action/actor:
Expected:
Actual header/item/AP/workflow states:
Source correction và accounting refs:
Time/cutoff:
Impact:
Evidence:
Owner:
~~~

Ví dụ: sau B2 quantity đã đủ nhưng AUTO vẫn phải blocked vì price và QM. Nếu invoice được release ngay, kiểm recorded reasons và configuration trước khi kết luận lỗi engine.

## 16. Ma trận kiểm thử đề xuất

Đây là kế hoạch, không phải biên bản đã chạy. Nhánh AUTO, MANUAL và WORKFLOW có tiêu chí riêng; không lấy một path để đánh PASS cho path khác.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Baseline/config | Company, tolerance, QM và indicators đúng fixture |
| T02 | B1 posting | Có invoice/FI/AP 10.800.000, không chỉ parked |
| T03 | B1 reasons | Item 10 quantity+price, item 20 quality |
| T04 | AUTO quá sớm | Không release khi valid reasons còn |
| T05 | B2 GR 20 | Quantity đủ, GRIR 0, price/QM còn |
| T06 | Recheck B2 | Xử lý quantity reason, header vẫn blocked |
| T07 | B3 credit 300.000 | Quantity invoice giữ 100, AP ròng 10.500.000 |
| T08 | Recheck B3 | Price hết hiệu lực, QM vẫn block |
| T09 | B4 positive usage decision | Source QM đúng, không chỉ note/stock field |
| T10 | Trước B5 | Không suy released chỉ vì mọi reason đã invalid |
| T11 | B5 AUTO | Selection/result/readback đúng header/AP |
| T12 | Accounting sau release | Amount/quantity không đổi do action release |
| T13 | Boundary 1,99% | Không price block theo policy lab |
| T14 | Boundary 2,00% | Không price block theo comparator lab |
| T15 | Boundary 2,01% | Price block theo policy lab |
| T16 | Price unit/currency clone | Basis đúng, không so raw numbers |
| T17 | MANUAL-HEADER | Variance hết nhưng auto không bỏ header hold |
| T18 | Manual header release | Đúng procedure, actor, save và AP readback |
| T19 | Display-only user | Không overall release trái quyền |
| T20 | Reason-specific quyền | Không suy có quyền release toàn invoice |
| T21 | Overall manual release | Header/AP đúng; item flags được giải thích |
| T22 | Workflow approval | Đúng recipients/decisions; header/AP readback |
| T23 | Workflow reject/rework | Outcome theo definition, không tự coi đã release |
| T24 | Workflow no-agent/error | Chưa approved, có owner recovery |
| T25 | Workflow item flags còn | Không false FAIL nếu header release đúng path |
| T26 | FI-origin block | Đúng source owner/tool, không ép vào LIV list |
| T27 | Schedule branch | Reason/date và release run kiểm riêng |
| T28 | Stochastic branch | Origin/header/review route đúng thiết kế |
| T29 | Job selection | Invoice đúng được chọn, ngoài scope không bị release |
| T30 | Job success nhưng không chọn | Không đánh PASS chỉ từ technical status |
| T31 | Hai actor đồng thời | Final state/history nhất quán |
| T32 | Timeout/retry | Readback trước retry, không trùng invoice/payment |
| T33 | Source đổi giữa review/release | Current state và decision context rõ |
| T34 | Proposal sau release | Eligibility theo FI parameters, chưa gọi paid |
| T35 | Cash discount extension | Days/baseline được kiểm đúng process |
| T36 | Report joins nhiều reasons | Không nhân amount hoặc false current blocks |
| T37 | Parked-complete scenario | Không nhầm với posted blocked-invoice workflow |
| T38 | Audit readback | Actor/time/reason/source xuyên toàn timeline |

Ca mở rộng cần fixture trước khi chạy. Thiếu điều kiện thì BLOCKED/NOT RUN, không biến nhánh khác thành bằng chứng.

## 17. Bài tập độc lập và tự đối chiếu

### 17.1. Quy ước

Các câu độc lập. VND, EA, giá cho 1 EA; không tax/FX/payment ngoài dữ kiện. Block policy và profile đã được map nếu thực hành. Không cộng số liệu giữa các câu.

### 17.2. Đề bài

**A — Ba reasons.** Invoice có quantity, price và quality reasons. GR bổ sung làm quantity hợp lệ, credit làm price hợp lệ, inspection vẫn pending. Sau automatic recheck có được coi released không? Cần evidence gì?

**B — Posted nhưng blocked.** Material S100.000, GR 80 EA. Invoice 100 EA giá 103.000 đã post, không tax. Tính inventory, GRIR, PRD và AP trước correction. Block có làm AP bằng 0 không?

**C — Header hold.** Mọi variance đã hết, nhưng manual header block còn. Automatic variance run completed. Invoice vẫn blocked. Đây có tự là lỗi không? Path nào cần kiểm?

**D — Workflow.** Authorized approver approve blocked invoice. Header/AP block được gỡ, item price reason flag vẫn lưu. Theo behavior của workflow được mô tả, có bắt buộc FAIL không? Nếu workflow completed vì rejected và AP vẫn blocked thì kết luận khác thế nào?

**E — Boundary.** PO price 100.000; upper price policy là vượt 2%. Ba invoices có unit price 101.990, 102.000, 102.010, mỗi invoice 100 EA và không reason khác. Tính tỷ lệ/value variance và expected price block của từng clone.

**F — Release và payment.** Invoice đã released nhưng chưa due trong proposal đang thử. Không được chọn. Có đủ căn cứ nói LIV release thất bại không? Cần xem gì và có payment thật chưa?

**G — Join report.** Invoice 10.800.000 có 3 item reasons và 2 release attempts. Report join tạo 6 rows, cộng 64.800.000. Liability đúng có tăng theo reasons/attempts không? Cần grain nào?

**H — Audit quyền.** AP user không được policy cho overall release nhưng UI vẫn cho và action thành công. Invoice hết block. Test có PASS chỉ vì header/AP đúng không? Evidence/owner nào cần giữ?

### 17.3. Đáp án

| Câu | Checkpoint |
|---|---|
| A | Chưa release theo AUTO policy; quality còn valid. Giữ GR/credit/QM state, recheck result và header/AP. |
| B | Inventory 8.000.000; GRIR debit 2.000.000; PRD debit 300.000; AP credit 10.300.000. Block không xóa payable. |
| C | Không tự là lỗi. Manual header block cần xử lý riêng bằng path/quyền phù hợp. |
| D | Item flag còn không tự FAIL nếu header/AP đã release đúng workflow. Completed do rejection không được ghi là approved/released. |
| E | 1,99%/199.000:không; 2,00%/200.000:không; 2,01%/201.000:có price block theo policy lab. |
| F | Kiểm due date, payment method, master hold và proposal parameters. Released chưa paid; không cần tạo payment thật để trả lời. |
| G | Liability không nhân theo reason/attempt. Giữ invoice/AP grain, reason/event bridges riêng. |
| H | FAIL/control gap về quyền dù state kỹ thuật đổi. Giữ user/policy/action/history và giao authorization/process owner. |

CâuB chỉ có một item, khác header BL04 chính có thêm 500.000 của item 20. Không mang AP 10.800.000 vào câuB.

### 17.4. Timeline để tự đo

Fixture thời gian riêng:

~~~text
09:00 invoice posted blocked.
09:20 receipt correction.
09:30 automatic run:price/quality còn.
10:00 credit correction.
10:10 automatic run:quality còn.
11:00 positive usage decision.
11:30 automatic release thành công.
~~~

Checkpoint:

- Correction cuối tới release:30 phút.
- Posted blocked tới release:150 phút.
- Chưa có payment timestamp.
- Run 09:30 và 10:10 không phải hai lần release thành công.

Elapsed time khác working time/SLA nếu chưa có calendar và policy. Giữ timezone và timestamp thật khi thực hành.

## 18. Nghiệm thu và bàn giao

### 18.1. Điều kiện đạt

1. Phân biệt posting error, parked và posted-payment-blocked.
2. Reasons được tạo đúng company/basis/source.
3. Multi-reason invoice không được auto release khi còn reason cần giữ.
4. Correction có source và owner đúng.
5. Release path được gọi đúng automatic/manual/workflow/FI-origin.
6. Actor có quyền và thẩm quyền theo policy.
7. Header/AP/item indicators được đọc theo semantics của path.
8. Invoice/credit/accounting amounts không bị giả định thay đổi do release.
9. Workflow/job outcome nhất quán với actual invoice/AP.
10. Audit giữ original reasons, corrections, attempts và decisions.
11. Proposal/payment được tách rõ.
12. Phần chưa chạy và gaps được ghi đúng.

### 18.2. Mẫu bàn giao

~~~text
Case/branch:
Environment/release/apps:
Invoice/company/year/supplier:
PO/GR/QM/credit references:
Posted accounting/AP amount:
Block origin và reasons:
Header/AP state trước:
Correction hoặc approved exception:
Release mode/action/actor/time:
Job/workflow references:
Header/AP state sau:
Item indicators và giải thích:
Quantity/value readback:
Payment/proposal state:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner và việc còn lại:
~~~

Kho xác minh receipt, buyer xác minh price/agreement, QM xác minh inspection, AP/FI xác minh payment state, approver chịu trách nhiệm decision, admin chẩn đoán kỹ thuật. Một screenshot “released” không thay cả hồ sơ.

## 19. Tài liệu tham khảo

Chọn đúng product/deployment/release. BL04, ngưỡng 2%, dates, roles và amounts là fixture học tập.

- [Validity of a Block — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/8a70b6531de6b64ce10000000a174cb4.html): nguyên nhân hết hiệu lực và yêu cầu release.
- [Releasing Invoices Automatically — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/7371b6531de6b64ce10000000a174cb4.html): auto recheck và manual header block.
- [Choosing Blocked Invoices — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/6771b6531de6b64ce10000000a174cb4.html?locale=en-US): selection/modes/blocking procedures.
- [Releasing Blocked Invoices — SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/releasing-blocked-invoices-1): manual/automatic paths, header/item behavior và discount days.
- [Manage Workflows for Supplier Invoices — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/9bd9a6b4124446a5b31ddfecbff07508.html): scenarios, recipients và workflow release semantics.
- [Use Further Blocking Reasons — SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/use-further-blocking-reasons): amount/manual/stochastic controls.
- [Function of Release Blocked Invoices — SAP Community by SAP](https://community.sap.com/t5/enterprise-resource-planning-blog-posts-by-sap/what-is-the-function-of-release-blocked-invoices-app/ba-p/13514163): phạm vi LIV-origin và FI-origin payment blocks.

Nguồn giải thích chức năng, không thay kết quả tenant. Nghiệm thu dựa trên source references, actor/history và readback header/AP theo đúng release path.
