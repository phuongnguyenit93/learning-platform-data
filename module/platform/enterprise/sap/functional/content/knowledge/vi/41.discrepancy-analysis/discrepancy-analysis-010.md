# Đánh giá ảnh hưởng đến chứng từ đã phát sinh trước khi vận dụng giải pháp

## 1. Vấn đề nghiệp vụ và mục tiêu bài học

Một nhân viên SAP Functional phát hiện tài khoản hạch toán, đơn giá, mã thuế, loại tồn kho hoặc dữ liệu chủ được cấu hình sai. Giải pháp thoạt nhìn rất đơn giản: sửa master data, đổi customizing, bổ sung tỷ giá, sửa mapping hoặc cho chạy lại giao diện. Nhưng **những chứng từ đã được tạo, đã post, đã thanh toán, đã xuất kho, đã sử dụng trong sản xuất hoặc đã đóng kỳ có thể vẫn mang tác động của cấu hình cũ**. Nếu sửa nguyên nhân mà không xem lịch sử, hệ thống sẽ tồn tại **hai nhóm kết quả trước/sau thay đổi**; nếu tùy tiện đảo chứng từ, có thể gây thêm sai lệch ở tồn kho, công nợ, thuế và chi phí.

Bài thuộc chương **Chẩn đoán sai lệch** trong mô-đun **SAP_FUNCTIONAL**, với phạm vi cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định nguyên nhân. Nội dung tập trung vào câu hỏi **“Trước khi áp dụng biện pháp khắc phục, những chứng từ đã phát sinh sẽ bị ảnh hưởng như thế nào và phải bảo vệ chuỗi chứng từ ra sao?”**.

Sau khi học, bạn có thể:

1. Khoanh vùng **chứng từ đã tồn tại** theo thời gian, trạng thái và các khóa tham chiếu trước khi sửa.
2. Phân biệt ảnh hưởng **tương lai**, **trên chứng từ đang mở**, **trên chứng từ đã post** và **trên sổ/kỳ đã khóa**.
3. Lập bản đồ phụ thuộc từ chứng từ nguồn sang MM, SD, PP, QM, FI/CO và các nghiệp vụ tiếp nối.
4. Chọn và trình bày rủi ro của các cách xử lý: **sửa dữ liệu nguồn, sửa cấu hình cho tương lai, reversal/repost, credit/debit memo, bút toán điều chỉnh, revaluation/reprocessing**.
5. Thiết kế **impact assessment**, kế hoạch kiểm thử, đối soát sau sửa, phê duyệt và phương án xử lý khi không thể rollback.

> **Giới hạn:** Quy tắc cập nhật/chặn/đảo chứng từ và cách phân bổ giá trị phụ thuộc phiên bản SAP ERP/ECC, SAP S/4HANA, kiến trúc tích hợp, cấu hình valuation, FI/CO và quy trình doanh nghiệp. Không suy ra mọi thay đổi master/customizing đều có hiệu lực hồi tố; cũng không khẳng định tuyệt đối rằng không có cơ chế điều chỉnh hồi tố. Mọi ví dụ số dưới đây là dữ liệu đào tạo có giả định riêng, không phải hướng dẫn post lên hệ thống sản xuất.

## 2. Những phân biệt phải có trước khi đề xuất sửa

### 2.1. “Sửa nguyên nhân” không đồng nghĩa “sửa chứng từ lịch sử”

| Đối tượng điều chỉnh | Ví dụ | Ảnh hưởng thường cần đánh giá |
|---|---|---|
| **Dữ liệu chủ** | Đổi valuation class, tax classification, payment terms, BOM/routing, supplier bank | Chứng từ tương lai có thể dùng giá trị mới; đối tượng đã tạo có thể lưu snapshot, được xác định lại có điều kiện hoặc cần xử lý riêng |
| **Customizing / account determination** | Đổi quy tắc tài khoản, tolerance, posting period, movement/configuration | Giao dịch mới dùng quy tắc mới khi hiệu lực; posted accounting documents không tự được phân loại lại chỉ vì customizing đổi |
| **Điều kiện giá / tỷ giá / thuế** | Giá PO, pricing condition, exchange rate, tax code | Phải xem từng thời điểm xác định giá/thuế, khả năng redetermination và chứng từ điều chỉnh hợp lệ |
| **Chứng từ chưa post** | Draft sales order, parked journal, unapproved PO | Có thể sửa hoặc xác định lại theo quyền và trạng thái, nhưng phải kiểm tra workflow, cam kết và phiên bản dữ liệu |
| **Chứng từ đã post** | GR, goods issue, invoice, billing accounting document, payment | Có tác động tồn kho, tài khoản, công nợ, kỳ; phải dùng quy trình điều chỉnh/đảo được hỗ trợ |
| **Chứng từ đã có bước tiếp theo** | GR đã được MIRO, thành phẩm đã bán, AR đã clearing | Không thể coi đó là chứng từ đơn lẻ; phải theo chuỗi phụ thuộc và nghĩa vụ pháp lý |
| **Khoản đã báo cáo/khóa sổ** | Journal trong tháng đã khóa, dữ liệu đã kê khai thuế, báo cáo hợp nhất | Cần đánh giá kỳ điều chỉnh, quyền mở kỳ, tác động báo cáo và giải trình audit trail |

**Câu hỏi quyết định:** Dữ liệu cần sửa là **nguyên nhân của các chứng từ mới**, hay là **giá trị/thông tin đã được ghi nhận trong một chứng từ quá khứ**? Đây là hai phạm vi khác nhau, thường cần **hai hành động**: ngăn lỗi tái phát và xử lý số dư/chứng từ đã chịu ảnh hưởng.

### 2.2. Trạng thái chứng từ quyết định đường xử lý

| Trạng thái | Dấu hiệu thực tế | Cách đánh giá |
|---|---|---|
| **Draft / held / parked** | Có bản ghi nhưng chưa hạch toán đầy đủ | Xác minh có được sửa, ai duyệt và những bước nào chưa xảy ra |
| **Released nhưng chưa thực thi** | PO được duyệt, sales order xác nhận, production order release | Xác định điều kiện tái xác định master/giá và ràng buộc hợp đồng, không mặc định có FI posting |
| **Posted** | Material document, accounting document, billing/FI posting | Tập hợp tài khoản, số lượng, giá trị, ngày post và chứng từ follow-on |
| **Partially processed** | PO nhận từng phần, invoice từng phần, delivery split | Tách số lượng/giá trị đã xử lý và phần còn mở, không xử lý cả tổng như một khối |
| **Cleared / settled** | AP/AR đã clearing, production order đã settlement | Phân tích hậu quả đảo hoặc điều chỉnh phụ thuộc clearing/settlement và kỳ |
| **Reversed / cancelled** | Có chứng từ đảo/hủy tham chiếu bản gốc | Đối soát **ròng**, không xóa bằng chứng hoặc đếm hai lần |
| **Closed period / archived** | Kỳ khóa hoặc dữ liệu đã lưu trữ | Kiểm tra quyền, quy trình điều chỉnh hợp lệ và khả năng truy vết; không lách posting date |

Một **sales order đã được tạo** không phải doanh thu đã ghi; một **production confirmation** không nhất thiết là goods receipt; **usage decision** không tự chứng minh đã chuyển stock; và **hóa đơn bị payment block** có thể vẫn đã ghi nhận AP. Đánh giá sai trạng thái sẽ dẫn tới chọn giải pháp sai.

## 3. Bản đồ phụ thuộc chứng từ: phải nhìn xuyên phân hệ

~~~mermaid
flowchart TD
    A["Master data / customizing / điều kiện giá"] --> B["PO / Sales Order / Production Order"]
    B --> C["GR / GI / Delivery / Confirmation"]
    C --> D["Material documents và tồn kho"]
    C --> E["QM inspection lot, kết quả, UD nếu áp dụng"]
    D --> F["FI journal, GR/IR, inventory, COGS"]
    B --> G["Invoice / Billing"]
    G --> H["FI AP/AR, revenue, tax"]
    F --> I["CO settlement / costing / reporting"]
    H --> J["Clearing / payment / tax reporting"]
    I --> K["Kỳ khóa, báo cáo quản trị / hợp nhất"]
    J --> K
    E --> L["QM stock posting / return / scrap nếu có"]
    L --> D
~~~

Sơ đồ mang ý nghĩa **quan hệ có thể phát sinh**; không phải tất cả nghiệp vụ đều có đủ nút hoặc cùng thứ tự. Trong từng ca, chỉ vẽ các liên kết có **chứng từ tham chiếu và điều kiện cấu hình** chứng minh. Đi từ chứng từ sai đến **các chứng từ phụ thuộc phía sau**, rồi xét **số dư hiện tại** và **các giao dịch mới có thể bị tác động**.

### 3.1. Bản đồ khóa truy vết tối thiểu

| Quy trình | Khóa chứng từ nguồn | Chứng từ/đối tượng tiếp nối | Trường đối soát |
|---|---|---|---|
| **P2P** | PO + item; GR material document + year + item | MM invoice, FI-AP/GRIR, payment/clearing, QM lot | Material, plant, supplier, quantity, UoM, amount, currency, status, posting date |
| **MM Inventory** | Material document + year + item, movement/reversal ref | Stock by type, FI inventory, PP order consumption | Material/plant/storage location/batch, movement type, signed quantity/value |
| **O2C** | Sales order/item, delivery/item, PGI material doc | Billing, FI-AR/revenue, COGS, return/credit memo | Customer, company code, quantity, net/tax, posting period, document flow |
| **PP** | Production order, operation, confirmation, GI/GR material doc | Actual cost, WIP/variance, settlement, QM lot | Component/material, quantity, activity, cost object, period |
| **QM** | Inspection lot number + origin, reference event | Results/defects, UD, stock posting, notification | Material/batch/plant, lot quantity, stock type, decision status |
| **FI/CO** | Accounting document + company code + fiscal year, ledger/line item | Clearing, valuation, settlement, tax/financial reporting | GL, amount/currency type, fiscal period, controlling object, open/cleared |

**Không nối chỉ bằng ngày và mã vật tư.** Một PO item có thể có nhiều GR, nhiều invoice; một delivery có nhiều item; một inspection lot không đồng nghĩa một batch; các bút toán FI có thể theo nhiều ledger/currency types. Cần khai báo quan hệ **1:1, 1:n, n:1** thực tế trước khi cộng số.

### 3.2. Thời điểm quan trọng

Phân biệt **document date**, **posting date**, **actual movement date**, **exchange-rate/tax date**, **clearing date**, **period close** và **thời điểm cấu hình mới có hiệu lực**. Một bản sửa được transport ngày 01/02 không có nghĩa các bút toán FI tháng 01 tự được tính lại. Một báo cáo tháng 01 chụp trước adjusting journal cũng có thể khác báo cáo tháng 01 được xem sau khi điều chỉnh, dù không có dữ liệu nguồn bị mất.

## 4. Quy trình đánh giá tác động trước khi sửa

### Bước 1 — Định nghĩa sai lệch có thể kiểm chứng

Ghi theo mẫu: “Tại C001, kỳ 01/2027, tài khoản tồn kho trên FI khác mapping đã phê duyệt ở **một số material documents 101**; nguồn kỳ vọng là quy tắc account determination phiên bản X, actual là GL Y”. Không chỉ ghi “giá sai” hoặc “hệ thống lỗi”.

Xác định **expected** từ đặc tả được phê duyệt; **actual** từ chứng từ đã post. Mọi kết luận phải giữ cùng **company code, plant/valuation area, ledger, currency, period, base UoM và thời điểm chụp**.

### Bước 2 — Phong tỏa phạm vi rủi ro, không tự ý khóa toàn hệ thống

Phối hợp owner nghiệp vụ quyết định có cần tạm dừng **đúng interface, loại transaction, nhóm vật tư, batch, account hoặc bước phê duyệt** hay không. Mục đích là không làm phát sinh thêm chứng từ sai trong lúc điều tra. Biện pháp này phải **được phê duyệt** và có quy tắc mở lại, tránh chặn hoạt động hợp lệ vượt phạm vi.

### Bước 3 — Lập danh sách chứng từ có thể chịu ảnh hưởng

Tìm theo khoảng **từ khi rule sai bắt đầu có hiệu lực đến khi có giải pháp**; bao gồm giao dịch bị post muộn, reversal, partial receipt, giao dịch đổi kỳ. Phân nhóm:

1. Chưa tạo chứng từ hoặc chỉ có nhu cầu kế hoạch.
2. Đã tạo/chờ phê duyệt nhưng chưa có posting có giá trị.
3. Đã post nhưng chưa có follow-on.
4. Đã post và có invoice, clearing, consumption, sales, QM UD, settlement hoặc báo cáo thuế.
5. Đã bị đảo/hủy/điều chỉnh hoặc thuộc kỳ đã khóa.

Lưu **số lượng chứng từ**, **khóa đầy đủ**, **gross exposure**, **net exposure sau reversal**, **các loại tiền**, **owner**. Đếm theo **document item** nếu đó là grain nghiệp vụ, không đếm document header nhiều lần sau join.

### Bước 4 — Lần theo hệ quả liên phân hệ

Với mỗi chứng từ bị ảnh hưởng, xác minh **có chứng từ nào được tạo tiếp**: FI posting, MM stock, PP consumption/cost, SD billing/AR, QM lot/stock, tax report, payment/clearing, material ledger/settlement. Phân biệt lỗi **chỉ sai trình bày** với lỗi **đã thay đổi số dư hoặc nghĩa vụ**.

### Bước 5 — Xếp mức độ ảnh hưởng và khả năng hoàn nguyên

Xem xét cả **số tiền**, **số lượng**, **tính pháp lý**, **kỳ đã khóa**, **khả năng truy xuất**, **thanh toán đã chạy**, **hàng vật lý đã rời kho**, **đã nộp thuế** và **số hệ thống downstream**. Không đánh giá Severity chỉ theo số lượng message lỗi.

### Bước 6 — Lựa chọn phương án và thử trên bản sao dữ liệu kiểm thử hợp lệ

Lập phương án **prevent recurrence**, phương án **remediate historical documents**, xử lý trường hợp ngoại lệ và **rollback/compensating steps**. Thử trên môi trường non-production theo quy trình kiểm soát thay đổi. Không dùng SQL/direct table update để sửa posted SAP documents hoặc giả định có thể rollback cả chuỗi bằng xóa dòng dữ liệu.

### Bước 7 — Đối soát và ký xác nhận

Sau khi áp dụng, kiểm tra **trạng thái cuối, số dư, chứng từ điều chỉnh, báo cáo downstream và quyền phê duyệt**. Lưu before/after evidence, run ID, lỗi còn tồn, owner và người sign-off. Chỉ đóng sai lệch khi số liệu **được giải thích** và không có side effect ngoài phạm vi.

## 5. Ma trận đánh giá tác động cần lập

| Trường trong impact register | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| Discrepancy ID / rule version | Mã lỗi, cấu hình gốc/đích, thời điểm áp dụng | DI-010; giá invoice lệch PO đã phê duyệt |
| Business scope | Company code, plant, document type, vendor/customer, material | C001/VN01, RM-100, supplier SUP-01 |
| Impacted population | Số chứng từ và khoảng phát sinh | GR, invoice từ 01–31/01/2027 |
| Document keys | Nguồn, downstream, original/reversal references | PO/item, material doc/year/item, invoice/FI doc |
| Lifecycle | Draft/released/posted/cleared/settled/reversed | Invoice posted, chưa payment |
| Quantity exposure | Số lượng affected, UoM và stock type | 60 EA GR, 60 EA invoiced |
| Value exposure | Amount, tax, currency, GL, net sau reversal | Chênh invoice 1.200.000 VND |
| Time exposure | Posting dates, fiscal period, close/filing status | FI kỳ 01 đã/ chưa khóa |
| Downstream | MM stock, FI/CO, QM, SD, payment, tax, BI | AP open item, GR/IR, valuation |
| Hypothesized root cause | Data, customizing, user, interface hay timing | Sai giá nhà cung cấp gửi trên invoice |
| Proposed action | Chặn phát sinh mới, correction, reversal, revaluation | Vendor credit memo hoặc reversal/repost nếu hợp lệ |
| Guardrails | Quyền, approval, duplicate check, reconciliation | Chỉ FI/MM có thẩm quyền, không double-post |
| Evidence & decision | Before/after, lựa chọn và phê duyệt | Chứng từ điều chỉnh, GL/AR/AP report |

Nếu có nhiều giải pháp, impact register cần **ghi riêng tác động của từng phương án**, không chỉ ghi một câu “sửa cấu hình rồi chạy lại”.

## 6. Chọn giải pháp theo mức độ đã phát sinh chứng từ

| Phương án | Khi nào cân nhắc | Tác động lịch sử cần đánh giá | Rủi ro / điểm kiểm soát |
|---|---|---|---|
| **Sửa master/customizing cho giao dịch sau** | Nguyên nhân còn tiếp diễn và đối tượng mới dùng dữ liệu đó | Thường **không tự sửa** posted FI/MM documents cũ | Phạm vi hiệu lực, transports, regression, đối tượng đang mở có cần redetermination |
| **Sửa chứng từ chưa post** | Draft/parked/PO chưa có downstream cấm sửa | Có thể đổi dữ liệu dự kiến, reset approval nếu rule yêu cầu | Quyền, lịch sử thay đổi, cam kết với đối tác |
| **Reversal và repost đúng** | Nghiệp vụ đã post sai, còn khả năng đảo phù hợp và trạng thái cho phép | Tạo chứng từ đảo có tham chiếu, rồi tạo chứng từ mới; ảnh hưởng stock/FI/kỳ | Follow-on documents, vật lý, thuế, clearing, kỳ đóng, double count |
| **Credit memo/debit memo hoặc chứng từ bù trừ** | Chứng từ nguồn đúng về một phần nhưng cần điều chỉnh giá/giá trị hoặc công nợ | Giữ lịch sử gốc và ghi khoản điều chỉnh có tham chiếu | Tài khoản VAT/GRIR/stock/price difference, đối chiếu vendor/customer |
| **FI/CO adjustment/reclassification** | Chứng từ logistics đúng nhưng tài khoản/giá trị báo cáo cần điều chỉnh được phép | Điều chỉnh số sổ ở kỳ hợp lệ mà không đảo sự kiện vật lý | Không giải quyết lỗi nguồn nếu chưa sửa mapping; ledger, audit approval |
| **Revaluation/settlement/close process** | Chênh do valuation, FX, costing, WIP/variance theo chính sách | Có thể tạo bút toán trong kỳ theo phương pháp định giá | Tránh tính lại trùng, xem reversal/settlement history và kỳ |
| **Reprocessing interface** | Nguồn đúng, thông điệp tới đích thất bại hoặc chưa được xử lý | Có thể tạo chứng từ đích thiếu nếu hợp lệ | Idempotency, original event key, partial commit, target doc đã có |
| **Correction tại tầng báo cáo** | Chỉ sai ETL/model/KPI, số sổ và nguồn giao dịch đúng | Không cần làm biến động SAP business docs | Không được giấu lỗi FI/MM bằng số liệu chỉnh tay trên dashboard |

**Phương án “đảo tất cả rồi làm lại” hiếm khi an toàn nếu không có impact assessment.** Một GR đã được MIRO và nguyên liệu đã bị tiêu hao có thể có nhiều phụ thuộc; một billing đã thanh toán liên quan clearing và thuế; một production order đã settlement liên quan CO/FI. Thứ tự xử lý phải theo khả năng và trạng thái **của chứng từ thực**, không đảo ngược các bước trên giấy rồi kỳ vọng hệ thống cho phép.

### 6.1. Hai câu hỏi quyết định phương án

1. **Chứng từ gốc phản ánh một sự kiện vật lý/pháp lý đã xảy ra đúng hay sai?** Nếu GR 60 EA thực sự nhận đủ 60 EA, không được đảo GR chỉ để xóa chênh giá invoice.
2. **Sai lệch nằm ở sự kiện, giá trị, tài khoản hay báo cáo?** Sai mã GL của COGS khác với xuất hàng không có thật; sai snapshot SAC khác với FI accounting posting sai.

Phương án phù hợp phải **bảo toàn sự thật nghiệp vụ**, tuân thủ pháp luật và vẫn để lại **đường kiểm toán original → correction → final balance**.

## 7. Tình huống A: Hóa đơn mua đã post sai giá nhưng GR đúng

### 7.1. Dữ liệu đã phát sinh

Tình huống đào tạo **A** độc lập với các tình huống sau, không phải chứng từ SAP thật. Giả định một company code **C001**, plant **VN01**, toàn bộ tiền bằng **VND**, không VAT, không phí vận chuyển, không tỷ giá, không chiết khấu và không return/reversal trước thời điểm điều tra.

| Đối tượng | Dữ liệu giả định |
|---|---|
| Purchase order | **4500001001 / item 10**, RM-100, số lượng **100 EA** |
| Giá hợp đồng đã xác nhận | **500.000 VND/EA** |
| Giá trị PO theo hợp đồng | **50.000.000 VND** |
| Goods receipt | **5000004001 / 2027 / 001**, movement 101, **60 EA** đã nhận thực tế |
| Giá trị GR tham chiếu | **60 × 500.000 = 30.000.000 VND** |
| Invoice đã post (MM Invoice Verification) | **5100002001 / 2027**, **60 EA × 520.000 = 31.200.000 VND** |
| Sai lệch phát hiện | Nhà cung cấp xuất invoice cao hơn giá hợp đồng **20.000 VND/EA** |
| Trạng thái tại lúc điều tra | GR đã post, invoice đã post, **AP chưa thanh toán/clearing**, kỳ còn xử lý theo quyền được phê duyệt |
| Cấu hình giả định | GR là valuated receipt, invoice tham chiếu PO/GR; giá và quantity được phép hạch toán theo mô hình đã duyệt |

**Số lượng đúng**: PO 100 EA, GR thực tế 60 EA, invoice tham chiếu 60 EA; **40 EA PO còn chưa nhận**, giả sử không có receipt khác. **Giá trị bị tranh chấp** chỉ thuộc 60 EA đã invoice.

\[
\text{Sai lệch invoice} = 60 \times (520.000-500.000)
= 1.200.000\ \text{VND}
\]

Phải phân biệt các khoản:

~~~text
PO tổng 100 EA x 500.000 VND:               50.000.000 VND
GR đúng 60 EA x 500.000 VND:               30.000.000 VND
Invoice thực tế đã post 60 x 520.000:     31.200.000 VND
Invoice đúng theo hợp đồng:               30.000.000 VND
Giá trị đề nghị điều chỉnh:                1.200.000 VND
PO chưa nhận: 40 EA (không tự động thành invoice/GR mới)
~~~

### 7.2. Các chứng từ và số dư có thể bị ảnh hưởng

| Điểm kiểm tra | Có thể thấy gì? | Vì sao chưa được kết luận vội |
|---|---|---|
| **MM PO history** | GR 60 EA, invoice 60 EA, reference item 10 | Tổng PO còn 40 EA không tạo ra chênh lượng đã nhận |
| **MM material document** | GR 60 EA thực tế | Đảo GR sẽ làm giảm lượng tồn hoặc ảnh hưởng các giao dịch tiêu hao tiếp |
| **FI inventory / GRIR** | Giá trị ghi khi GR theo valuation/account assignment | Không giả định một sơ đồ Nợ/Có giống nhau cho mọi price control |
| **MM Invoice Verification** | Invoice gross 31.200.000 VND, price variance 1.200.000 | Invoice có thể có payment block, price difference/stock adjustment theo cấu hình |
| **FI-AP** | Khoản phải trả 31.200.000 VND đang mở | Trạng thái FI và thanh toán phải kiểm tra độc lập với lỗi giá |
| **Tax/accounting close** | Chứng từ chưa/đã dùng cho kê khai hoặc khóa sổ | Cách điều chỉnh invoice và VAT phụ thuộc pháp luật/chính sách |

Giả sử để đơn giản, **FI-AP đang có open amount 31.200.000 VND** và không có khoản cấn trừ nào khác. Nếu nhà cung cấp phát hành **credit memo hợp lệ 1.200.000 VND** và chứng từ được post đúng:

~~~text
AP theo invoice gốc:                    31.200.000 VND
Giảm AP bằng credit memo tham chiếu:   - 1.200.000 VND
AP còn phải trả ròng:                   30.000.000 VND
GR quantity: vẫn 60 EA (không tự thay đổi)
PO open receipt quantity: vẫn 40 EA trong giả định
~~~

Tài khoản đối ứng của credit memo có thể liên quan price difference, inventory hoặc khoản khác **theo cấu hình và lịch sử stock thực tế**; không tự khẳng định credit memo luôn ghi vào một GL cố định. Bút toán giảm AP phải được xác nhận trong tài liệu FI thật.

### 7.3. So sánh ba phương án

| Phương án | Điều cần làm | Vì sao nên/không nên chọn |
|---|---|---|
| **Sửa PO/master price thành 500.000** | Kiểm tra giá trên PO có đúng từ đầu không, điều chỉnh nguồn xác định giá của nghiệp vụ tương lai nếu cần | **Không tự giảm** AP của invoice 31.200.000 đã post; chỉ ngăn lỗi lặp ở các invoice sau |
| **Credit memo từ supplier** | Lấy chứng từ hợp lệ, tham chiếu invoice/PO, post giảm 1.200.000 và đối soát AP | Phù hợp khi GR vật lý đúng và invoice gốc vẫn cần được giữ cùng chứng từ điều chỉnh theo chính sách |
| **Cancel/reverse invoice rồi repost đúng** | Đánh giá điều kiện reversal, kỳ, tax, clearing; tạo reference reversal và invoice mới nếu quy trình cho phép | Có thể phù hợp khi invoice gốc bị post sai hoàn toàn và chưa follow-on cấm xử lý, nhưng phải kiểm soát duplicate và tác động FI/GRIR |

**Không chọn “reverse GR 60 EA” chỉ để sửa giá invoice** nếu kho thực tế đã nhận đủ và hàng đang tồn/đã tiêu hao. Hành động này có nguy cơ tạo chênh tồn kho, mở lại PO history hoặc bị hệ thống chặn do follow-on. Cũng không sửa trực tiếp bảng FI/MIRO đã post hoặc xóa dấu vết invoice.

### 7.4. Kiểm soát sau correction

Kiểm tra **invoice gốc + credit memo** hoặc **original + reversal + replacement**, tổng AP ròng **30.000.000 VND** theo giả định; không có hai invoice cùng được thanh toán; GR quantity vẫn **60 EA**; PO còn nhận **40 EA**. Kiểm tra GL valuation/price difference và báo cáo thuế nếu áp dụng, sau đó ghi trạng thái đã xử lý kèm user/time và phê duyệt.

## 8. Tình huống B: Giá vốn đúng tiền nhưng sai tài khoản sau PGI

Tình huống **B** độc lập với tình huống A. Giả định **20 EA FG-200** được xuất bán hợp lệ ngày **31/01/2027**, giá vốn mỗi EA **80.000 VND**. PGI đã làm giảm tồn và FI đã ghi tổng COGS **1.600.000 VND**, nhưng account determination phiên bản cũ đưa vào **GL-OLD**, trong khi tài khoản được phê duyệt cho loại sản phẩm này là **GL-NEW**.

| Đối tượng | Giá trị giả định |
|---|---|
| Delivery / PGI | **DL-200**, 20 EA, material document đã post |
| Giá vốn đúng theo định giá | **20 × 80.000 = 1.600.000 VND** |
| Tài khoản FI thực tế | **GL-OLD** với COGS 1.600.000 VND |
| Tài khoản mong đợi | **GL-NEW** với COGS 1.600.000 VND |
| Billing bán hàng | **20 EA × 120.000 = 2.400.000 VND**, post trong **02/2027** |
| Trạng thái | Hàng đã rời kho, FI posting PGI đã tồn tại, chưa giả định return |

**Sai lệch thuộc phân loại giá vốn**, không phải số lượng, giá trị tồn hay mức giá bán. Nếu chỉ đổi customizing account determination để lần PGI sau vào GL-NEW, **PGI ngày 31/01 vẫn có bút toán GL-OLD** trừ khi quy trình sửa quá khứ được thực hiện và cho phép.

Một phương án cần **bộ phận FI/CO phê duyệt** là điều chỉnh/phân loại lại giá vốn:

~~~text
Trước correction:
  GL-OLD, COGS: 1.600.000 VND
  GL-NEW, COGS:         0 VND

Điều chỉnh phân loại (nguyên lý minh họa, không mặc định bút toán):
  Nợ GL-NEW:     1.600.000 VND
  Có GL-OLD:     1.600.000 VND

Sau correction:
  GL-OLD, COGS ròng:         0 VND
  GL-NEW, COGS ròng: 1.600.000 VND
  Tổng COGS vẫn:     1.600.000 VND
  Quantity PGI vẫn:         20 EA
~~~

Phương án cụ thể phải xét **ledger, company code, posting period, profit center/segment, tài khoản cho phép post trực tiếp, CO-PA/Margin Analysis, giá vốn tách thành phần và yêu cầu khóa sổ**. Nếu kỳ 01 đã đóng, không tự ghi ngược ngày: dùng quy trình điều chỉnh được phê duyệt ở kỳ hợp lệ và bridge báo cáo khi cần. Việc đảo PGI để sửa tài khoản dù hàng đã giao có thể ảnh hưởng trạng thái delivery và kho, phải xem là **rủi ro cao hơn** so với một correction kế toán hợp lệ.

**Lưu ý thời gian:** billing 2.400.000 VND được post tháng 02 còn COGS 1.600.000 VND ở tháng 01. Đây là **vấn đề cutoff/recognition riêng**, không được dùng phép reclassification tài khoản để che chênh kỳ doanh thu–giá vốn. Phân tích hai nhóm lệch độc lập: **wrong GL** và **cross-period margin**.

## 9. Tình huống C: QM đã có usage decision nhưng tồn chưa được chuyển

Tình huống **C** là bài tập độc lập. Kho nhận **40 EA RM-300** tại VN01; theo cấu hình có inspection lot từ GR origin 01 và lượng hàng ban đầu ở **quality inspection stock**. QM đã ghi kết quả và **UD ACCEPT** hợp lệ, nhưng báo cáo kho sau đó vẫn cho thấy **40 EA** ở quality inspection và **0 EA** unrestricted. Giả sử không có movement nào khác.

**Không suy ra lỗi bằng cách sửa UD hoặc đảo GR ngay.** Cần xác minh:

1. Lot có đúng **material–plant–batch–GR reference** và số lượng **40 EA** không?
2. UD đã được **lưu/hoàn tất**, có đúng approver và code group không?
3. Thiết lập lot có yêu cầu **stock posting** và trạng thái stock posting đã thực hiện chưa?
4. Có material document chuyển loại tồn hay message lỗi, posting từng phần hoặc reversal không?
5. Stock report có dùng đúng **storage location, stock type, timestamp** chưa?

Nếu quy trình yêu cầu một chuyển kho được cho phép từ **quality inspection → unrestricted-use** cho toàn bộ 40 EA và chưa có movement khác, kết quả kiểm chứng sau xử lý:

~~~text
Trước stock posting:
  Quality inspection: 40 EA
  Unrestricted-use:    0 EA
Sau stock posting hợp lệ:
  Quality inspection:  0 EA
  Unrestricted-use:   40 EA
  Tổng trong phạm vi: 40 EA (không tự tăng/giảm)
~~~

UD chỉ chứng minh quyết định chất lượng; **material document stock posting** chứng minh thay đổi stock type. Khi stock posting thực tế đã hoàn tất nhưng báo cáo vẫn sai, nguyên nhân có thể nằm ở thời điểm chụp, bộ lọc hoặc giao diện, **không phải** thiếu movement. Nếu một phần lot được reject/scrap, bài toán phải theo **lượng thực đã post** và chứng từ liên quan, không lấy số mẫu kiểm tra làm số tồn.

## 10. Phân loại mức độ và quyết định phê duyệt

### 10.1. Ma trận độ phức tạp ảnh hưởng

| Mức minh họa | Tình huống | Biện pháp kiểm soát nên xem xét |
|---|---|---|
| **Cục bộ, chưa post** | Field trên draft sai, chưa có downstream | Sửa đúng vai trò, kiểm tra workflow reset và test lại |
| **Đã post, chưa downstream** | FI journal sai tài khoản, chưa clearing | Đối chiếu reversal/reclass khả thi, approval FI và kỳ |
| **Đã post và lan truyền** | GR đã invoice/consume; billing đã clearing | Lập dependency chain, điều phối MM/FI/SD/PP, correction kế toán và pháp lý |
| **Đã đi vào báo cáo pháp lý** | Thuế đã kê khai, kỳ đã khóa, consolidation đã phát hành | Bổ sung controller, tax, compliance, reporting và phê duyệt theo policy |
| **Rủi ro vật lý/chất lượng cao** | Hàng đã sản xuất/giao khách, lỗi batch hoặc QM | Ưu tiên truy xuất, cách ly/notification/return nếu cần; không chỉ chỉnh FI |

Đây là **khung ưu tiên điều tra**, không phải bảng phân loại severity cố định. Cùng một chênh lệch tiền nhỏ nhưng liên quan tax reporting hoặc serial/batch traceability có thể được đánh giá nghiêm trọng hơn một chênh lệch tiền lớn chỉ sai nhãn dashboard.

### 10.2. RACI tối thiểu khi giải quyết sai lệch

| Vai trò | Quyết định/bằng chứng |
|---|---|
| **SAP Functional owner** | Root-cause analysis, impacted document list, proposed remedy, test scenario |
| **Process owner MM/SD/PP/QM** | Sự thật vật lý, hợp đồng, số lượng, chất lượng, tình trạng giao nhận |
| **FI/CO controller** | GL, cost object, ledger, kỳ hạch toán, valuation, adjustment, reconciliation |
| **Tax/legal/compliance** | Invoice pháp lý, VAT/tax adjustment, chính sách lưu trữ, period close |
| **Integration/Basis/technical owner** | API/IDoc/job, mapping, transports, target document, retry và idempotency |
| **Business approver / change board** | Quyền quyết định phạm vi sửa, downtime, giao dịch bị chặn, kế hoạch rollback |
| **Tester/UAT sign-off** | Trước/sau, positive/negative/regression, bằng chứng kết quả trên từng phân hệ |

Trong dự án nhỏ, một người có thể kiêm vai trò tác nghiệp, nhưng **phê duyệt nhạy cảm** vẫn phải tuân thủ segregation of duties và quyền được doanh nghiệp quy định. Người phát hiện lỗi không được tự ý chỉnh sổ hoặc thay đổi dữ liệu production để “làm số khớp”.

## 11. Kiểm thử trước và sau khi khắc phục

### 11.1. Phân biệt test ngăn tái phát và test xử lý lịch sử

**Preventive tests:** giao dịch **mới** sau sửa master/customizing có tài khoản, giá, thuế, stock type và mapping đúng; giao dịch không thuộc phạm vi vẫn như cũ; workflow, authorization và giới hạn dung sai không bị phá.

**Historical remediation tests:** toàn bộ **chứng từ đã bị ảnh hưởng** được xác định; corrected/reversed/adjusted references đầy đủ; số dư ròng đúng; không xóa lịch sử giao dịch; không phát sinh duplicate khi replay.

**Downstream regression:** payment run, PO history, order costs, QM lot, SD document flow, BI/reporting và kết quả khóa sổ tiếp tục nhất quán sau sửa.

### 11.2. Ma trận kiểm thử mẫu

| ID | Điều kiện | Kết quả mong đợi |
|---|---|---|
| **IM01 – Scope** | Lọc chứng từ trước/sau ngày rule sai có hiệu lực | Có impacted population, không đưa giao dịch ngoài phạm vi vào correction |
| **IM02 – Open vs posted** | Chứng từ draft và FI/MM đã post | Sửa draft theo quyền; posted doc dùng quy trình điều chỉnh phù hợp |
| **IM03 – PO/GR quantity** | PO 100 EA, GR 60 EA | Không mất 60 EA GR vật lý; còn 40 EA chưa nhận theo giả định |
| **IM04 – Invoice price variance** | 60 EA × 520.000 so giá đúng 500.000 | Chênh **1.200.000 VND**; phân loại đúng giá, không phải lượng |
| **IM05 – Supplier credit memo** | AP 31.200.000 và credit hợp lệ 1.200.000 | AP ròng **30.000.000 VND**, không có thanh toán trùng |
| **IM06 – Reversal/repost** | Invoice gốc cần hủy và post lại, khi điều kiện cho phép | Original/reversal/replacement truy được; FI/GRIR/thuế đối soát ròng |
| **IM07 – Master/customizing future** | Tạo chứng từ mới sau thay đổi | Giao dịch mới dùng rule đúng; không mặc định posted doc cũ được sửa |
| **IM08 – PGI wrong GL** | PGI 20 EA × 80.000 vào GL-OLD | Tổng COGS **1.600.000 VND**, xác định đúng tài khoản sai |
| **IM09 – Reclass COGS** | Được FI duyệt điều chỉnh 1.600.000 | GL-OLD ròng 0, GL-NEW 1.600.000; quantity PGI vẫn 20 EA |
| **IM10 – Cross-period** | PGI tháng 01, billing tháng 02 | Tách lệch kỳ và sai GL; không sửa ngầm ngày |
| **IM11 – QM UD without posting** | Lot 40 EA UD ACCEPT, quality stock 40 EA | Tìm stock posting status/document, không coi UD là stock movement |
| **IM12 – QM stock transfer** | Chuyển 40 EA nếu được phê duyệt và đủ điều kiện | Quality 0, unrestricted 40, tổng 40 EA |
| **IM13 – Already cleared** | Invoice đã thanh toán một phần/toàn bộ | Có kế hoạch clearing/credit/reimbursement phù hợp, không coi AP vẫn open |
| **IM14 – Closed period** | Chứng từ bị ảnh hưởng thuộc kỳ FI đóng | Không post trái kỳ; phê duyệt adjustment/reversal theo policy |
| **IM15 – Integration retry** | Target đã commit nhưng source trả timeout | Không tạo thêm target doc; dùng correlation và business key |
| **IM16 – Multi-currency** | Document USD, local/group VND/EUR | So cùng currency type, exchange-rate context và ledger |
| **IM17 – Tax** | Invoice liên quan chứng từ thuế đã kê khai | Theo dõi chứng từ điều chỉnh/credit và reporting treatment đã phê duyệt |
| **IM18 – Regression** | Thay account determination | Chứng từ mới vào GL đúng, document types khác không bị đổi sai |
| **IM19 – Report refresh** | Sau correction, dashboard vẫn dùng snapshot cũ | Xác định refresh timestamp và bridge tới FI/MM đã chỉnh |
| **IM20 – Audit and sign-off** | Đóng incident | Có before/after, doc refs, approvals, exceptions còn mở và owner |

Một test **PASS** không chỉ nghĩa “lần này không còn lỗi trên màn hình”. Đúng phải kiểm tra **bằng chứng gốc và kết quả** ở mức số lượng, giá trị, trạng thái, kỳ và các phân hệ chịu tác động. Nếu không có quyền dữ liệu thật hoặc môi trường test đủ giống production, ghi **BLOCKED/NOT VERIFIED** thay vì đoán PASS.

## 12. Mẫu nhật ký quyết định xử lý sai lệch

~~~yaml
# Mẫu tài liệu kiểm soát dự án, không phải API hoặc YAML chuẩn SAP.
incidentId: DI-010
title: Invoice price higher than approved PO price
companyCode: C001
plant: VN01
impactedObject:
  type: MM_INVOICE
  id: "5100002001/2027"
references:
  purchaseOrder: "4500001001/10"
  goodsReceipt: "5000004001/2027/001"
baseline:
  quantity: 60
  unit: EA
  approvedUnitPriceVND: 500000
  postedInvoiceUnitPriceVND: 520000
  postedAPVND: 31200000
estimatedDifferenceVND: 1200000
lifecycleAtAssessment: POSTED_NOT_CLEARED
proposedMethod: REFERENCED_VENDOR_CREDIT_MEMO
preventRecurrence: VALIDATE_PRICE_SOURCE_FOR_FUTURE_INVOICES
requiredApprovals:
  - MM_PROCESS_OWNER
  - FI_CONTROLLER
requiredEvidence:
  - ORIGINAL_INVOICE_AND_ACCOUNTING_REFERENCE
  - CREDIT_MEMO_AND_ACCOUNTING_REFERENCE
  - AP_OPEN_ITEM_RECONCILIATION
  - PO_GR_QUANTITY_RECONCILIATION
acceptance:
  netAPVND: 30000000
  goodsReceiptQuantityEA: 60
  remainingPOReceiptQuantityEA: 40
  noDuplicatePayment: true
~~~

**Cảnh báo về trường mẫu:** `proposedMethod` chỉ là một **phương án**, không phải quyết định được phê duyệt. Không chạy tự động theo YAML này; cần xác minh pháp lý của credit memo, thuế, công nợ, valuation và quyền người thao tác trên hệ thống thật.

## 13. Bài thực hành: chọn đúng tác động và giải pháp

### Đề bài

**Câu 1.** Một PO có 100 EA giá 500.000 VND/EA; GR đã post 60 EA và invoice đã post 60 EA ở giá 520.000 VND/EA. Sai lệch nằm ở số lượng hay giá? Tính số tiền cần điều tra.

**Câu 2.** Kế toán yêu cầu “đổi giá PO về đúng giá đã duyệt, vậy hóa đơn FI cũ sẽ tự thành 30 triệu”. Nhận định này có đủ căn cứ không? Cần xem những chứng từ gì?

**Câu 3.** Nếu vật tư đã thực nhận và đã tiêu hao một phần trong sản xuất, tại sao không nên đảo GR chỉ để sửa chênh invoice?

**Câu 4.** Trong tình huống B, COGS **1.600.000 VND** đã post vào GL-OLD, nhưng amount và lượng PGI đúng. Cần sửa chứng từ nguồn nào, và vì sao một điều chỉnh FI/CO có thể được xem xét thay cho đảo PGI?

**Câu 5.** QM lot 40 EA có UD ACCEPT nhưng quality stock vẫn 40 EA. Những trạng thái và chứng từ nào phải kiểm tra trước khi cho người dùng chạy lại posting?

**Câu 6.** Hóa đơn gốc 31,2 triệu đã thanh toán toàn bộ và kỳ tài chính đóng; có được áp dụng nguyên xi ví dụ “AP open 31,2 triệu − credit 1,2 triệu = AP open 30 triệu” không?

**Câu 7.** Một giao diện báo timeout sau khi post thành công chứng từ vào hệ thống đích. Vì sao không được gọi retry vô điều kiện? Nêu khóa và bằng chứng cần xác minh.

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Lượng GR và invoice cùng 60 EA, sai lệch **giá**: 60 × (520.000 − 500.000) = **1.200.000 VND**.
2. **Không.** Sửa PO/master không tự điều chỉnh FI invoice đã post. Cần xem PO history, material document GR, MM invoice, FI accounting document, AP open/cleared status, price difference, kỳ và thuế. Lựa chọn correction/reversal theo phê duyệt.
3. GR phản ánh **sự kiện vật lý đúng**; đảo GR có thể làm sai tồn, tiêu hao PP, PO history và FI valuation hoặc bị chặn bởi downstream. Nên xem correction invoice/công nợ hợp lệ trước.
4. Không nhất thiết sửa PGI vật lý vì quantity/value đúng; sửa **account determination cho các PGI tương lai** và cân nhắc **reclassification FI/CO** cho số đã post theo quyền, ledger, kỳ và đối tượng phân bổ. Không tự coi reclass là luôn được phép.
5. Lot/reference, UD status/actor, stock relevance, stock posting status, material document trước đó, batch/stock type/plant, lượng còn chờ và timestamp báo cáo. Chỉ post phần thiếu hợp lệ, tránh double-post.
6. **Không.** AP không còn ở trạng thái open như giả định. Cần xem clearing/payment, chính sách refund/credit, kỳ điều chỉnh, tax, FX nếu có và quyền/approval trước khi xác nhận bút toán.
7. Target có thể đã **commit** trước timeout; retry có thể tạo chứng từ trùng. Kiểm tra source system, event type, document number/year/item, correlation/idempotency key, target document/status và lịch sử retry trước khi quyết định reprocess.

</details>

## 14. Checklist trước khi áp dụng giải pháp

- [ ] Có **expected vs actual** được phê duyệt, cùng company code, plant, ledger, currency, period và UoM.
- [ ] Đã xác định **thời điểm lỗi bắt đầu**, đối tượng bị tác động và toàn bộ chứng từ đã phát sinh.
- [ ] Phân loại rõ **draft/released/posted/partially processed/cleared/settled/reversed/closed period**.
- [ ] Đã lập **đường phụ thuộc upstream → downstream** và original/reversal links.
- [ ] Biết chính xác **số lượng/giá trị đúng**, sai lệch ròng sau adjustments và nguồn tài khoản.
- [ ] Phân biệt hành động **ngăn lỗi tái diễn** với **khắc phục chứng từ lịch sử**; không nhầm hai việc.
- [ ] Đã so các phương án **correction, reversal/repost, memo, reclass, revaluation, reprocessing** với rủi ro của từng cách.
- [ ] Không đảo sự kiện **vật lý đúng** chỉ vì có sai lệch tài khoản hoặc hóa đơn.
- [ ] Đã xét **tax, payment, clearing, production consumption, QM stock, cost settlement, kỳ khóa và báo cáo**.
- [ ] Có approval/SoD, thử trên môi trường kiểm thử, phương án rollback hoặc compensating action.
- [ ] Đã test giao dịch **mới**, chứng từ **bị ảnh hưởng trong lịch sử** và các quy trình downstream.
- [ ] Có **before/after reconciliation**, chứng từ gốc/đích, lỗi tồn đọng, owner, thời điểm và sign-off.

**Kết luận:** một giải pháp SAP Functional chỉ thực sự an toàn khi **sửa được nguyên nhân mà vẫn bảo toàn và giải thích được lịch sử**. Trước mọi thay đổi, hãy hỏi: *Những chứng từ nào đã post? Dữ liệu nào được chốt ở thời điểm đó? Những bước nào đã xảy ra tiếp theo? Cách điều chỉnh nào phản ánh đúng nghiệp vụ vật lý, pháp lý và kế toán? Và bằng chứng nào chứng minh số dư cuối cùng không còn sai lệch?* Trả lời được năm nhóm câu hỏi này mới nên chuyển từ **chẩn đoán tác động** sang **thực thi phương án được phê duyệt**.
