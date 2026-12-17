# Theo dấu hóa đơn gốc, chứng từ đảo và chứng từ điều chỉnh

> Một số tổng doanh thu chỉ có thể giải thích được khi mỗi phần tăng, giảm hoặc triệt tiêu đều truy ngược đến đúng chứng từ và quan hệ nghiệp vụ. Giữ lịch sử chứng từ đã hạch toán, phân biệt quan hệ đảo với quan hệ điều chỉnh, rồi tính theo đúng kỳ và quy tắc dấu; đừng xóa hóa đơn gốc chỉ vì hiện tại nó đã bị hủy.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hóa đơn, chứng từ hủy Billing, bút toán đảo FI, credit/debit memo và yêu cầu điều chỉnh chưa hạch toán.
- Thiết kế hồ sơ liên kết ở cấp chứng từ và cấp dòng, có loại quan hệ, nguồn bằng chứng và trạng thái xác minh.
- Tính lại doanh thu của một chuỗi điều chỉnh, đồng thời giải thích khác biệt giữa biến động theo kỳ và giá trị hiện hành của giao dịch.
- Phát hiện thiếu chứng từ đảo, nhận lại dữ liệu, phép ghép làm nhân số tiền và tham chiếu không đủ khóa.
- Đặt tiêu chí nghiệm thu cho mô hình dữ liệu, báo cáo và đường truy nguồn trong phạm vi quyền được cấp.

## 1. Chốt câu hỏi trước khi lần theo chứng từ

Câu hỏi “hóa đơn này còn bao nhiêu?” chưa đủ để xác định một chỉ tiêu. Có ít nhất ba câu trả lời khác nhau:

| Câu hỏi | Đối tượng tính | Vai trò của chứng từ gốc đã bị hủy |
|---|---|---|
| Trong tháng đã ghi nhận những biến động doanh thu nào? | Dòng hạch toán doanh thu, theo ngày/kỳ hạch toán và sổ đã chọn | Vẫn cần cho kỳ phát sinh, cùng dòng bù trừ ở kỳ phù hợp |
| Giá trị bán hàng đang có hiệu lực của chuỗi giao dịch là bao nhiêu? | Chuỗi Billing và điều chỉnh đã được định nghĩa, tại mốc dữ liệu | Là bằng chứng lịch sử; quy tắc chọn trạng thái hiện hành phải được mô tả riêng |
| Khách còn phải trả bao nhiêu? | Khoản phải thu, thuế, thanh toán, bù trừ và điều chỉnh liên quan | Không thể suy ra chỉ bằng doanh thu thuần của chuỗi Billing |

Bài này tập trung vào **truy vết chuỗi hóa đơn và chứng từ điều chỉnh để đối chiếu số liệu**. Không thay thế thiết kế công nợ đầy đủ, quy trình thực hiện hủy trên hệ thống hoặc hướng dẫn pháp lý về hóa đơn điện tử.

Với SAP Data Analytics, đầu ra cần bàn giao không chỉ là sơ đồ đẹp. Đó là bộ gồm: danh sách đối tượng, quan hệ có kiểu, tập dòng được tính, tập ngoại lệ, quy tắc thời gian và bằng chứng đối chiếu. Có thể hiện thực bộ này bằng các nguồn được hỗ trợ trong landscape rồi mô hình hóa ở Datasphere hoặc BW/4HANA và tiêu thụ ở SAC. Tên nền tảng không tự bảo đảm quan hệ đầy đủ hay số liệu đúng.

## 2. Những đối tượng dễ bị gọi chung là “hóa đơn điều chỉnh”

### 2.1. Hóa đơn và chứng từ hủy Billing

Hóa đơn là một loại billing document; credit memo, debit memo và cancellation cũng thuộc nhóm chứng từ Billing. Khi hủy, hệ thống tạo chứng từ cancellation có liên hệ với chứng từ bị hủy, không chỉ thay nhãn của cùng một bản ghi. Xem [SAP — Canceling Billing Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html).

Điểm cần kiểm chứng ở dữ liệu là **đã chuyển sang kế toán hay chưa**. Trong luồng Public Edition được mô tả ở [Change Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/117e8357cb015c08e10000000a441470.html), hủy chứng từ đã posted có xử lý kế toán bù trừ; nếu hủy trước khi posted, cặp chứng từ có thể mang trạng thái E và không tạo journal entry. Không lấy một trạng thái Billing làm bằng chứng chắc chắn rằng đã có dòng doanh thu trong FI.

Khi triển khai, phải chọn tài liệu đúng edition/release và kiểm tra thực tế mẫu chứng từ. Quy trình hủy, ngày hạch toán hoặc quyền xử lý không được suy từ riêng tên document type.

### 2.2. Đảo bút toán FI

Đảo FI là thao tác tạo tác động kế toán đối ứng cho journal entry. Hồ sơ cần giữ khóa entry gốc, khóa entry đảo, ngày hạch toán, lý do đảo và trạng thái có thể kiểm chứng từ nguồn. Với dữ liệu theo dòng, còn cần các khóa dòng tương ứng và sổ phù hợp.

Kỳ đảo không nhất thiết trùng kỳ gốc: tài liệu [Reversing Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/a580d1538cdf4608e10000000a174cb4.html) giải thích trường hợp kỳ gốc đã đóng cần ngày thuộc kỳ mở. Vì vậy, “đảo thì bỏ cả cặp” có thể đúng cho một phép kiểm tổng tích lũy đơn giản nhưng sai cho báo cáo biến động từng tháng.

Không đồng nhất nút Reverse ở FI với mọi loại hủy trong module nguồn. Bài phân tích không yêu cầu người học tự đảo chứng từ thật; chỉ yêu cầu đọc đúng bằng chứng và mô hình hóa đúng tác động của quy trình đã diễn ra.

### 2.3. Credit memo, debit memo và yêu cầu điều chỉnh

Một credit memo có thể giảm phần tiền đã tính; debit memo có thể tăng phần tiền. Tuy nhiên, tên chứng từ không đủ để tự áp dấu vì nguồn có thể đã cung cấp giá trị có dấu, và các loại cấu hình khác nhau có cách biểu diễn riêng.

Một **request** còn trong quy trình phê duyệt/blocked không tự trở thành một fact doanh thu đã hạch toán. Trong quy trình invoice correction request, các mục credit/debit được dùng để tính phần chênh lệch rồi tạo chứng từ tiếp theo. Không cộng cả giá trị gốc được sao chép vào request lẫn phần chênh lệch đã billed như hai phát sinh doanh thu độc lập. Tham khảo [Creating Invoice Correction Requests](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/a465b65334e6b54ce10000000a174cb4.html).

| Đối tượng | Được dùng để làm gì trong hồ sơ truy vết? | Điều không được tự suy |
|---|---|---|
| Invoice | Nguồn phát sinh ban đầu hoặc hóa đơn phát hành lại | Một số hóa đơn duy nhất trên mọi hệ thống |
| Cancellation Billing | Chứng minh hóa đơn nào bị hủy trong Billing | Luôn có đúng một dòng doanh thu FI |
| Reversal FI | Chứng minh tác động kế toán đối ứng | Mọi kỳ được quyền bỏ cả gốc và đảo |
| Credit/debit memo | Thay đổi số tiền theo quy tắc nghiệp vụ | Nhìn từ “credit” là đổi dấu lần nữa |
| Correction/credit/debit request | Theo dõi yêu cầu và quá trình phát sinh | Có request là đã ghi nhận doanh thu |
| Chứng từ hóa đơn điện tử | Theo dõi trạng thái gửi/nhận, xử lý theo phạm vi địa phương | Hủy eDocument tự chứng minh toàn bộ Billing và FI đã hoàn tất |

## 3. Tạo quan hệ có kiểu, không tạo một cột “parent” mơ hồ

### 3.1. Một quan hệ phải nói rõ nó chứng minh điều gì

Thay vì một cột `original_invoice` chứa bất kỳ số nào, dùng quan hệ có ngữ nghĩa rõ:

| Loại quan hệ trong mô hình phân tích | Hướng được quy ước | Ví dụ | Phải có bằng chứng nào? |
|---|---|---|---|
| `CANCELS_BILLING` | cancellation → billing bị hủy | CAN-A100 → INV-A100 | Tham chiếu cancellation hoặc document flow đúng loại |
| `REVERSES_FI` | entry đảo → entry gốc | JE-A02 → JE-A01 | Tham chiếu kế toán, công ty, năm và nguồn |
| `ADJUSTS_AMOUNT` | memo → đối tượng được điều chỉnh | CM-A101 → INV-A101 | Quan hệ được xác nhận, cấp dòng nếu chỉ sửa một phần |
| `CREATED_FROM_REQUEST` | billing → request | CM-X → REQ-X | Luồng từ request đã được xử lý đến chứng từ billed |
| `POSTS_TO_ACCOUNTING` | billing → entry FI | INV-A101 → JE-A03 | Khóa kế toán và trạng thái posted tương ứng |
| `SAME_BUSINESS_CHAIN` | đối tượng → nhóm phân tích | INV-A101 → ROOT-A | Quy tắc nhóm đã được nghiệp vụ xác nhận |

Đây là **tên trường/loại quan hệ do bài thiết kế**, không phải danh sách field chuẩn sẵn có trong tất cả API SAP. Nguồn triển khai có thể khác tên; nhóm dữ liệu phải lập bảng ánh xạ và bằng chứng cho từng loại.

`SAME_BUSINESS_CHAIN` không phải bằng chứng rằng hóa đơn mới “đảo” hóa đơn cũ. Chẳng hạn, INV-A101 và INV-A100 cùng phục vụ một yêu cầu bán hàng, nhưng chính cancellation mới làm triệt tiêu invoice gốc. Nếu ép quan hệ invoice mới → invoice cũ thành `REVERSES_FI`, người đọc sẽ áp dấu sai hoặc loại nhầm giao dịch.

### 3.2. Cấp đầu chứng từ và cấp dòng không thay thế nhau

Ở cấp header, có thể biết một memo tham chiếu hóa đơn nào. Nhưng nếu hóa đơn có mười dòng và memo chỉ sửa dòng 20, không được gán số giảm tiền cho cả mười dòng.

Một hợp đồng liên kết tối thiểu cần:

- Khóa nguồn/instance và client nếu có trong phạm vi hợp nhất.
- Loại đối tượng và khóa chứng từ theo contract của đối tượng đó.
- Item nguồn và item đích khi quan hệ có độ chi tiết theo dòng.
- Loại quan hệ, hướng, dấu hiệu chính thức từ nguồn và ngày có hiệu lực nếu cần.
- Nguồn dữ liệu/phiên bản mapping, thời điểm được đọc và trạng thái xác minh.
- Quy tắc xử lý thiếu đối tác, nhiều đối tác và quan hệ vòng.

Không áp khóa FI cho Billing một cách cơ học. Với journal entry, công ty và năm thường là thành phần trọng yếu của ngữ cảnh khóa; với một API Billing, phải theo đúng định nghĩa khóa mà API công bố. Khi gom nhiều hệ thống, luôn mang theo định danh hệ nguồn; số `900001` từ hai instance khác nhau không được coi là cùng hóa đơn.

[SAP — Header Subsequent Process Flow](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/aa567da4f9a045b7a0a443edc853d76b.html) mô tả quan hệ sau sales order ở cấp header; danh mục [Sales Order (A2X, OData V2)](https://help.sap.com/docs/r/03c04db2a7434731b7fe21dca77440da/LATEST/en-US/00d244581efca007e10000000a441470.html) tách entity luồng header và item. Đây là ví dụ API Sales Order, **không phải cam kết một API duy nhất trả mọi cạnh Billing–FI**. Trường `ProcessFlowLevel` thể hiện khoảng cách trong luồng; phải xác nhận đối tượng và mức quan hệ trước khi dùng. Một chứng từ xuất hiện ở cấp sau không tự là cạnh trực tiếp để cộng tiền; luồng hiển thị trên app cũng có thể rộng hơn dữ liệu API này trả về.

### 3.3. Mẫu hồ sơ một cạnh

```yaml
# Mẫu phân tích giả định, không phải payload API SAP.
relation_id: REL-A-02
source_instance: S4P
source_client: "100"
from_object:
  kind: BILLING_CANCELLATION
  document: CAN-A100
  item: "000010"
to_object:
  kind: BILLING_INVOICE
  document: INV-A100
  item: "000010"
relation_type: CANCELS_BILLING
evidence:
  source: verified_item_document_flow
  checked_at: "2026-12-06T08:00:00+07:00"
  status: CONFIRMED
accounting_effect:
  status: POSTED_AND_RECONCILED
  journal_reference: "S4P|100|A|2026|JE-A02|0L"
analysis_group: ROOT-A
```

`journal_reference` trên đây là định danh minh họa cho bộ mẫu có ledger 0L; không được chuyển thành một chuỗi ghép cố định cho mọi view. `POSTED_AND_RECONCILED` chỉ được ghi trong hồ sơ thật khi đã có bằng chứng tương ứng; ví dụ học tập không chứng minh hệ thống của doanh nghiệp đã đạt.

## 4. Tách fact tiền khỏi đồ thị quan hệ

Một đồ thị có thể có nhiều cạnh cho một hóa đơn: tới đơn hàng, delivery, request, entry FI và cancellation. Nếu ghép trực tiếp mọi cạnh vào fact rồi cộng, một dòng tiền có thể lặp lại nhiều lần.

Thiết kế hai lớp:

1. **Fact được tính:** mỗi dòng doanh thu đủ điều kiện xuất hiện đúng một lần theo khóa dòng và trạng thái đã chốt.
2. **Quan hệ truy vết:** giữ cạnh có kiểu; chỉ dùng để tìm bằng chứng hoặc xây cầu nối đã kiểm soát, không tự mang thêm tiền.

Nếu cần tổng theo `ROOT-A`, lập một ánh xạ fact → nhóm đã xác nhận. Một dòng có nhiều nhóm thì phải có quy tắc phân bổ hoặc đưa vào ngoại lệ; không tùy ý nhân số tiền sang mọi nhóm.

```mermaid
flowchart TD
    A["Xác định chỉ tiêu và kỳ báo cáo"] --> B["Đọc fact và khóa nguồn"]
    B --> C["Đọc cạnh Billing và FI có kiểu"]
    C --> D{"Quan hệ đủ bằng chứng?"}
    D -->|Không| E["Giữ fact và hồ sơ ngoại lệ"]
    D -->|Có| F["Lập ánh xạ dòng vào nhóm nghiệp vụ"]
    F --> G["Chuẩn hóa dấu và trạng thái một lần"]
    G --> H["Đối chiếu số dòng, tổng và từng công ty"]
    H --> I["Kiểm thử kỳ, replay và quyền"]
    I --> J["Bàn giao báo cáo cùng đường truy nguồn"]
    E --> H
```

Nhánh thiếu quan hệ không đồng nghĩa “xóa fact”. Một dòng doanh thu đã posted, đủ khóa, đúng phạm vi có thể vẫn phải nằm trong tổng kế toán dù chưa xác định được chuỗi Billing. Cần ghi phần chưa truy vết và không công bố chỉ tiêu “đã đối chiếu hoàn toàn theo hóa đơn” trước khi giải quyết.

## 5. Sản phẩm mẫu: từ hóa đơn 100 đến chuỗi còn 92

### 5.1. Bối cảnh và hợp đồng tính

Doanh nghiệp giả định có công ty A và B. Báo cáo cần trình bày **biến động doanh thu đã hạch toán**, đồng thời cho người có quyền giải thích giá trị tích lũy của từng chuỗi bán hàng.

Giả định riêng của bộ mẫu:

- Một nguồn `S4P`, client `100`, sổ `0L`, năm 2026; đơn vị tiền trong mọi bảng là **triệu VND**.
- Bảng dưới chỉ lấy **dòng doanh thu thuần**. Không cộng dòng thuế, phải thu hoặc thanh toán vào chỉ tiêu này.
- Mỗi sự kiện trong bảng đã có một dòng doanh thu đại diện và đã được nguồn xác nhận posted; ánh xạ Billing–FI 1:1 chỉ đúng trong mẫu này, không phải cam kết của SAP nói chung.
- Dấu `+` tăng và `−` giảm doanh thu đã được chuẩn hóa từ nguồn theo mapping được duyệt. Không đổi dấu lần hai theo tên chứng từ.
- Cutoff dữ liệu là 08:00 ngày 06/12/2026 theo giờ Việt Nam. Đây là mốc của tập mẫu, không phải điều kiện cấu hình delta của SAP.

| Khóa dòng minh họa | Ngày hạch toán | Công ty | Đối tượng Billing | Quan hệ đã xác nhận | Nhóm | Doanh thu có dấu |
|---|---|---|---|---|---|---:|
| JE-A01/1 | 20/11 | A | INV-A100 | Invoice gốc | ROOT-A | +100 |
| JE-A02/1 | 02/12 | A | CAN-A100 | Hủy INV-A100 | ROOT-A | −100 |
| JE-A03/1 | 02/12 | A | INV-A101 | Phát hành lại trong cùng chuỗi đã xác nhận | ROOT-A | +90 |
| JE-A04/1 | 03/12 | A | CM-A101 | Giảm một phần INV-A101 | ROOT-A | −5 |
| JE-A05/1 | 04/12 | A | DM-A101 | Tăng một phần INV-A101 | ROOT-A | +2 |
| JE-A06/1 | 05/12 | A | CAN-CM-A101 | Hủy credit memo CM-A101 | ROOT-A | +5 |
| JE-B01/1 | 01/12 | B | INV-B200 | Invoice độc lập | ROOT-B | +80 |

Các mã trên là nhãn giảng dạy, không phải số chứng từ sản xuất hợp lệ để gọi API. Tập fact thực tế phải giữ toàn bộ khóa, không dùng riêng `JE-A01/1` để hợp nhất nhiều hệ thống.

Có thêm hai đối tượng vận hành **ngoài tập fact doanh thu**:

- INV-A300 trị giá 40 đã bị hủy trước khi posted, không có dòng FI trong mẫu. Giữ được dấu vết Billing nhưng tác động doanh thu đã hạch toán bằng 0.
- REQ-A15 đang đề nghị giảm 15 cho INV-A101, còn blocked/chưa phát sinh memo posted tại cutoff. Ghi vào danh sách việc chờ xử lý, không trừ 15 khỏi doanh thu.

### 5.2. Tính độc lập trước khi xem dashboard

```text
ROOT-A tích lũy = 100 - 100 + 90 - 5 + 2 + 5 = 92
ROOT-B tích lũy = 80
Toàn phạm vi A+B = 92 + 80 = 172

Tháng 11 = 100
Tháng 12 = -100 + 90 - 5 + 2 + 5 + 80 = 72
Tổng hai tháng = 100 + 72 = 172
```

Hủy credit memo −5 bằng một chứng từ +5 làm triệt tiêu phần giảm trước đó; không phải thêm một invoice mới +5. Request chưa posted −15 không tham gia phép cộng. Nếu sau này request được hoàn tất, phải lấy fact đủ điều kiện mới vào bản dữ liệu sau, thay vì sửa ngược số 172 của bản đã chốt mà không ghi phiên bản.

| Góc nhìn | Kết quả mong đợi tại cutoff | Bằng chứng cần lưu |
|---|---:|---|
| Biến động tháng 11 | 100 | JE-A01/1 và kỳ hạch toán nguồn |
| Biến động tháng 12 | 72 | Sáu dòng còn lại, cùng contract doanh thu |
| Công ty A tích lũy | 92 | Sáu khóa A, đối chiếu cạnh hủy/điều chỉnh |
| Công ty B tích lũy | 80 | Một khóa B, không gộp nhầm với A |
| Toàn phạm vi | 172 | Bảy khóa duy nhất, tổng theo công ty và theo tháng khớp |
| Đề nghị điều chỉnh chờ xử lý | 15 | Request riêng, không nằm trong doanh thu posted |

Giá trị tích lũy theo chuỗi không tự là công nợ còn phải thu: chưa xét thuế, thanh toán hoặc bù trừ. Cũng không phải “giá trị một chứng từ cuối cùng”: ROOT-A cần cả invoice 90, debit memo +2 và các tác động đã triệt tiêu để giải thích 92.

### 5.3. Hồ sơ bàn giao đã điền

| Mục | Giá trị mẫu đã chốt |
|---|---|
| Chỉ tiêu | Revenue posted, net, signed business amount |
| Grain fact | Một dòng doanh thu theo khóa của nguồn, sổ và năm trong contract |
| Grain quan hệ | Một cạnh từ đối tượng/dòng đến đối tượng/dòng với loại được xác minh |
| Điều kiện vào số | Posted, tài khoản thuộc phạm vi doanh thu, company A/B, kỳ 11–12/2026, VND |
| Nhóm chuỗi | ROOT-A và ROOT-B do mapping kiểm chứng; không tự suy từ nội dung text |
| Kiểm đủ | Bảy khóa duy nhất; A=92, B=80; tháng 11=100, tháng 12=72; tổng 172 |
| Replay | Nhận lại đúng JE-A03/1 không làm tăng số khóa hoặc tổng |
| Thiếu cạnh | Fact được đánh dấu chưa truy vết; giữ trong tổng posted nếu đúng điều kiện |
| Người xác nhận | Sales xác nhận chuỗi Billing; kế toán xác nhận fact/dấu/kỳ; chủ dữ liệu xác nhận mapping |
| Bằng chứng | Snapshot nguồn, danh sách khóa, mapping quan hệ, query độc lập, version và cutoff |
| Phạm vi quyền | U-A chỉ A; U-B chỉ B; U-AB cả hai; U-0 không có dữ liệu hoặc tổng ngoài quyền |
| Trạng thái ví dụ | Kết quả kỳ vọng của dữ liệu giả định; chưa chạy trên tenant thật |

### 5.4. Ba quyết định thiết kế và lý do

**Giữ cả gốc và đảo trong fact.** Tháng 11 phải giải thích được +100, tháng 12 phải giải thích được −100. Xóa cả cặp làm tổng hai tháng không đổi nhưng phá báo cáo từng tháng và lịch sử đã công bố.

**Tách cạnh khỏi dòng tiền.** INV-A101 có thể liên hệ invoice gốc, request và nhiều memo. Nếu mỗi cạnh tạo thêm một dòng doanh thu 90, tổng bị nhân dù mọi ID quan hệ đều thật. Cầu nối chỉ được dùng sau khi kiểm cardinality và quy tắc nhóm.

**Chỉ coi tính đủ và tính đúng là đạt khi có chi tiết.** Số 172 trên màn hình chưa đủ; phải kiểm bảy khóa, 92/80 theo công ty, 100/72 theo kỳ và các request nằm ngoài số. Một trường hợp tổng đúng vô tình không che được sai phân bổ.

### 5.5. Ngoại lệ: thiếu đảo ở đích

Giả sử target đã có sáu dòng ngoài JE-A02/1. Tổng sai sẽ là `172 − (−100) = 272`; A sai thành 192, B vẫn 80. Chứng từ Billing bị canceled nhưng dòng đảo chưa xuất hiện ở target không cho phép sửa bằng cách trừ tay 100 ở SAC.

Cần kiểm tra tuần tự: nguồn có entry đảo chưa; extract có nằm đúng phạm vi không; kết nối/load đã nhận chưa; fact có loại nhầm theo status không; query có bộ lọc thời gian/quyền khác không. Chỉ công bố kết quả đạt khi có dòng −100 đúng khóa hoặc có một quyết định minh bạch về phần dữ liệu chưa đủ. Mỗi tầng lưu bằng chứng thay vì đổ lỗi chung cho “delta”.

Ngược lại, nếu target loại invoice gốc +100 vì cờ canceled hiện tại nhưng vẫn giữ đảo −100, tổng tích lũy sẽ sai còn 72. Cách loại này còn biến tháng 11 thành 0. Không dùng trạng thái hiện tại để tự viết lại lịch sử kỳ hạch toán.

## 6. Nhận lại dữ liệu không phải thêm một chứng từ điều chỉnh

Trong mẫu, luồng giao bảy fact, sau đó giao lại JE-A03/1 với cùng phiên bản/nội dung. Đó là **tám bản giao nhưng chỉ bảy fact duy nhất**. Nếu append mọi bản giao và cộng, target tăng thêm 90, từ 172 thành 262.

Bộ tiếp nhận cần phân biệt:

| Quan sát | Phân loại | Hành vi kỳ vọng |
|---|---|---|
| Cùng khóa, cùng phiên bản nguồn, cùng payload | Replay | Không thêm fact hoặc tăng tổng |
| Cùng khóa, phiên bản mới hợp lệ | Thay đổi trạng thái của cùng đối tượng | Áp contract cập nhật và lưu dấu vết, không tự coi là memo mới |
| Khóa mới với quan hệ `ADJUSTS_AMOUNT` | Phát sinh điều chỉnh riêng | Giữ fact riêng nếu đã đủ điều kiện |
| Cùng khóa/phiên bản nhưng payload khác | Xung đột | Khoanh vùng, không chọn tùy tiện bản có thời gian load mới nhất |
| Cùng số hiển thị nhưng khác công ty/năm/nguồn | Có thể là chứng từ khác hợp lệ | Theo khóa đầy đủ, không deduplicate theo số ngắn |

“Phiên bản nguồn” là năng lực cần xác nhận với cơ chế cung cấp dữ liệu, không phải field mặc định của mọi CDS/API. Nếu nguồn không cung cấp version, phải có quy tắc nhận thay đổi phù hợp và bằng chứng khác. `ingested_at` không tự là thời điểm nghiệp vụ.

Không suy từ một ví dụ replay rằng mọi delta đều là event stream có đủ lịch sử. Một ảnh trạng thái sau thay đổi không thay thế các dòng kế toán gốc và đảo cần để tái hiện báo cáo từng kỳ.

## 7. Kiểm chứng đường truy nguồn xuyên các lớp

### 7.1. Tại nguồn SAP

Chọn mẫu gồm invoice bình thường, hủy sau posted, hủy trước posted, memo một phần và đảo khác kỳ. Đọc theo quyền hợp lệ; lưu khóa và tham chiếu, không chỉ chụp số tổng.

Đối với một hóa đơn nhiều item, kiểm ít nhất một quan hệ item cụ thể. Một credit memo sửa một item không chứng minh toàn header có quan hệ một-một. [Reference Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/df6fb6535fe6b74ce10000000a174cb4.html) cho thấy chứng từ Billing có thể dựa trên các loại tham chiếu và phạm vi item khác nhau; vì vậy contract phải ghi rõ lớp nào được dùng làm bằng chứng.

### 7.2. Tại lớp trích xuất và mô hình

Lập bảng kiểm theo cùng bộ khóa/cutoff:

| Kiểm tra | Nguồn mẫu | Target đúng | Điều cần điều tra nếu sai |
|---|---:|---:|---|
| Khóa fact doanh thu duy nhất | 7 | 7 | Thiếu tải, replay, gộp nhầm hoặc fanout |
| Tổng signed A/B | 92/80 | 92/80 | Thiếu −100, đổi dấu hai lần, company mapping |
| Tổng theo tháng 11/12 | 100/72 | 100/72 | Bộ lọc ngày, đổi kỳ theo ngày hóa đơn |
| Bản giao sau replay | 8 | 7 fact hiện hành | Cơ chế upsert/deduplicate theo contract |
| Fact được nối nhóm hợp lệ | 7 | 7, mỗi fact một nhóm trong mẫu | Cạnh thiếu/đa trị, phép nối không kiểm soát |
| Request chưa posted | 1 request 15 | Ngoài doanh thu, có worklist riêng | Trộn lớp vận hành và kế toán |

Nếu dùng mô hình Datasphere/BW/4HANA, kiểm tra count và tổng **trước và sau** từng phép ghép với quan hệ. Tổng của các dòng doanh thu không được tăng chỉ vì bổ sung tên chứng từ hoặc cạnh truy vết.

### 7.3. Tại báo cáo và quyền

Với U-A, tổng tích lũy phải là 92 và chi tiết chỉ có sáu dòng A. U-B thấy 80 với một dòng B. U-AB thấy 172 và bảy dòng. U-0 không được nhìn chi tiết hay suy ra tổng toàn bộ qua một thẻ KPI, export hoặc màn hình truy nguồn ngoài quyền.

Nhóm chuỗi không được làm rò dữ liệu. Nếu một graph truy vết chứa đối tượng ngoài quyền, thiết kế phải quyết định phần được che hoặc cách báo quan hệ chưa thể hiển thị. Không mặc nhiên cho quyền mở một báo cáo đồng nghĩa quyền đọc toàn bộ document flow nguồn. Các app nguồn có hành vi quyền riêng, cần kiểm chứng đúng app/role được dùng.

Bằng chứng nghiệm thu cuối cùng phải ghép được số ở SAC với fact và chứng từ nguồn **trong cùng phạm vi quyền**, không yêu cầu mọi người dùng có cùng khả năng drill xuống nguồn.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc nguyên nhân | Cách sửa có thể kiểm chứng |
|---|---|---|
| Xóa invoice gốc vì đã canceled | Mất lịch sử posted, đặc biệt khi đảo khác kỳ | Giữ cả fact gốc/đảo; dùng bộ lọc phù hợp chỉ tiêu, so lại từng kỳ |
| Trừ thêm giá trị cancellation đã mang dấu âm | Đảo dấu hai lần, doanh thu tăng thay vì giảm | Chốt mapping source→canonical và thử riêng một cặp +100/−100 |
| Coi request −15 như memo posted | Giảm doanh thu trước khi phát sinh hợp lệ | Tách worklist request và fact posted; kiểm trạng thái cùng cutoff |
| Cộng mọi record của document flow | Một hóa đơn lặp theo số cạnh | Tách relation khỏi fact; kiểm số dòng và total trước/sau join |
| Ghép chỉ theo số invoice hiển thị | Nhầm nguồn, công ty, năm hoặc item | Dùng khóa đầy đủ theo đối tượng và contract nguồn |
| Append cả bản giao lại | Tổng 172 thành 262 dù không có sự kiện nghiệp vụ mới | Phân biệt delivery với fact; thử replay đúng cùng khóa/payload |
| Dùng hóa đơn mới nhất thay cho cả chuỗi | Bỏ credit/debit memo hoặc quan hệ hủy memo | Tính từ tập fact đủ điều kiện; xác nhận đồ thị có kiểu và mốc thời gian |
| Đạt tổng chung là nghiệm thu | Có thể sai công ty, kỳ hoặc phạm vi quyền | So khóa, phân bổ, kỳ và vai trò; yêu cầu explainable differences |

## 9. Bài thực hành

Mỗi bài dùng dữ kiện riêng bên dưới; không cộng các bài với nhau. Số tiền là triệu VND, đã chuẩn hóa dấu tăng/giảm doanh thu. Đề không yêu cầu thao tác hủy hoặc đảo trên tenant thật.

### Bài 1 — Tính chuỗi và phân biệt kỳ

Công ty X có invoice +120 posted tháng 10. Tháng 11 có cancellation −120, invoice phát hành lại +110 và memo giảm −8. Các quan hệ đã xác nhận; chưa có thanh toán trong dữ liệu.

Lập bảng kết quả tháng 10, tháng 11 và tích lũy. Cho biết có thể kết luận “khách còn nợ” bằng số tích lũy này không, và chỉ ra thông tin còn thiếu.

### Bài 2 — Tổng đúng nhưng quyền sai

Nguồn có A:+100, A:−100, A:+90 và B:+60. Target giữ đúng bốn khóa/tổng 150 nhưng gán hai dòng −100,+90 sang B. U-A chỉ được phép A; U-B chỉ B.

Tính phân bổ nguồn và target theo công ty, xác định số U-A/U-B được nhìn ở target sai, rồi viết tối thiểu ba tiêu chí phải kiểm để phát hiện lỗi dù tổng 150 vẫn đúng.

### Bài 3 — Replay hay memo mới?

Một batch giao invoice I1/+100, cancellation C1/−100 và invoice I2/+90. Batch sau giao lại I2/+90 với cùng khóa/phiên bản/nội dung, đồng thời giao memo mới M1/−5 đã posted và có quan hệ điều chỉnh I2. Có request R1/−12 đang blocked, chưa tạo memo.

Lập bảng phân loại bản giao của batch sau; tính số fact duy nhất và doanh thu sau nhận. Tính tổng sai nếu append cả I2 lặp nhưng chưa lấy request. Nêu vì sao không dùng tên “điều chỉnh” để trừ thêm 12.

### Bài 4 — Hồ sơ quan hệ thiếu item

Invoice H1 có item 10=70 và item 20=30. Memo M1 = −6 đã posted, được nguồn nghiệp vụ xác nhận chỉ sửa item 20, nhưng extract quan hệ hiện chỉ có M1→H1 ở header. Báo cáo yêu cầu doanh thu theo item và lịch sử sửa.

Bàn giao một bảng gồm kết quả tổng, kết quả item đã xác nhận/đang chờ, bằng chứng còn thiếu và cách chặn phép nối nhân số. Viết hai ca nghiệm thu: một ca đủ quan hệ item và một ca extract chưa có item. Không tự chia −6 theo tỷ lệ 70/30.

## 10. Câu hỏi tự kiểm tra

1. Tại sao cancellation Billing có thể tồn tại mà không có một dòng doanh thu FI cần cộng?
2. Vì sao gốc +100 và đảo −100 có tổng 0 nhưng vẫn phải giữ cả hai khi báo cáo tháng?
3. Một invoice correction request chứa giá trị được sao từ hóa đơn gốc có phải phát sinh doanh thu mới không?
4. Điều gì khiến một quan hệ “cùng chuỗi nghiệp vụ” không đủ để kết luận nó là quan hệ đảo kế toán?
5. Nếu một dòng posted bị thiếu cạnh truy vết, có nên xóa dòng để mọi fact còn lại đều có chuỗi hoàn chỉnh không?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án và cách lập luận cho bài thực hành</summary>

**Bài 1.** Bảng kết quả đúng là:

| Phạm vi | Phép tính | Doanh thu thuần |
|---|---|---:|
| Tháng 10 | +120 | 120 |
| Tháng 11 | −120+110−8 | −18 |
| Tích lũy hai tháng | 120−18 | 102 |

Không đổi tháng 10 thành 0 chỉ vì invoice hiện bị canceled. Số 102 là doanh thu thuần của tập mẫu, không phải công nợ: còn cần các dòng phải thu, thuế, thanh toán/bù trừ và cùng cutoff, loại tiền. Không có dữ kiện thì không suy đoán khoản đã thu.

**Bài 2.** Nguồn A=100−100+90=90, B=60. Target A=100, B=−100+90+60=50. Do đó U-A thấy 100 thay vì 90; U-B thấy 50 thay vì 60 và còn nhìn hai dòng ngoài phạm vi B. Ba tiêu chí tối thiểu: giữ company trên từng khóa theo nguồn; tổng từng company bằng 90/60; tài khoản U-A/U-B không nhìn chi tiết/tổng ngoài quyền. Có thể thêm đối chiếu thời gian và cạnh quan hệ, nhưng chỉ kiểm tổng 150 hoặc count 4 là không phát hiện lỗi này.

**Bài 3.** Phân loại các bản giao ở batch sau:

| Bản giao hoặc đối tượng | Phân loại | Thay đổi số fact duy nhất | Tác động doanh thu |
|---|---|---:|---:|
| I2/+90, cùng khóa/phiên bản/nội dung | Replay | 0 | 0 |
| M1/−5 đã posted, quan hệ điều chỉnh được xác nhận | Fact mới | +1 | −5 |
| R1/−12 đang blocked, chưa có memo | Yêu cầu pending, ngoài fact posted | 0 | 0 |

Kết quả: bốn fact duy nhất I1,C1,I2,M1; tổng 100−100+90−5=85. Nếu append I2 lặp, tổng sai 175. Không trừ R1 vì chưa có memo posted đủ điều kiện, dù tên nghiệp vụ cùng liên quan đến điều chỉnh. Bảng phân loại này giải thích vì sao “bản giao mới” không đồng nghĩa “phát sinh mới”.

**Bài 4.** Hồ sơ đúng có thể trình bày như sau:

| Mục | Kết quả hoặc trạng thái |
|---|---|
| Tổng fact posted | 70+30−6=94, nếu ba dòng cùng nằm trong contract đã chốt |
| Item 10 | 70, không bị sửa theo xác nhận nghiệp vụ |
| Item 20 | Kỳ vọng 24; chỉ công bố “đã truy vết theo item” sau khi có mapping đủ bằng chứng |
| Khoảng trống | Extract hiện chỉ có quan hệ header; cần nguồn/mapping item xác nhận M1→H1/20 |
| Kiểm cardinality | Dòng −6 phải xuất hiện một lần trong phép cộng, không ghép vào cả item 10 và 20 |
| Xử lý tạm | Giữ tổng 94 và ghi phần giảm 6 chưa ánh xạ kỹ thuật đủ; không tùy ý chia tỷ lệ |

Ca đủ mapping: nhận cạnh M1→H1/20 được xác minh, cho kết quả 70/24 và tổng 94, các khóa không tăng sau join. Ca thiếu item: kết quả theo item phải có cảnh báo/chưa hoàn tất đối chiếu, giữ tổng posted 94 và hồ sơ ngoại lệ −6; không báo cả hai item đều đạt hay cho ra 64/24 bằng cách trừ hai lần.

</details>

<details>
<summary>Đáp án cho câu hỏi tự kiểm tra</summary>

1. Nếu hủy trước khi chuyển sang kế toán, nguồn có thể không tạo journal entry; cần kiểm đúng trạng thái và quy trình của edition đang dùng. Cancellation không tự chứng minh có một fact FI.
2. Hai dòng có thể ở hai kỳ khác nhau. Bỏ cả cặp giữ tổng tích lũy 0 nhưng làm mất biến động kỳ gốc và kỳ đảo, khiến không tái hiện được bản báo cáo từng tháng.
3. Không. Request là đối tượng quy trình, có thể chứa cặp giá trị để tính chênh lệch. Chỉ lấy phát sinh theo lớp và điều kiện đã định nghĩa, không cộng giá trị request với memo tạo sau đó.
4. Quan hệ nhóm giải thích mục đích chung nhưng không chứng minh bút toán đối ứng. Cần loại quan hệ, khóa, tham chiếu và tác động kế toán xác nhận; không đặt dấu chỉ từ parent/group.
5. Không tự động. Nếu đó là fact hợp lệ trong phạm vi posted, xóa sẽ làm sai tổng. Giữ fact cùng ngoại lệ và giới hạn mức khẳng định về khả năng truy vết, rồi xử lý phần thiếu bằng chứng.

</details>

## 12. Checklist nghiệm thu hồ sơ truy vết

- [ ] Chỉ tiêu đã tách rõ doanh thu posted, Billing hiện hành hay công nợ.
- [ ] Fact giữ khóa đầy đủ theo nguồn, loại đối tượng và grain được công bố.
- [ ] Mọi loại quan hệ có hướng, định nghĩa và bằng chứng nguồn, không dùng parent mơ hồ.
- [ ] Quan hệ header/item được phân biệt; memo sửa một phần không áp cho mọi dòng.
- [ ] Hủy trước posted và request pending nằm ngoài tập fact doanh thu theo đúng contract.
- [ ] Dấu nguồn và dấu chỉ tiêu được áp đúng một lần, đã thử trường hợp hủy memo.
- [ ] Báo cáo giữ được ảnh hưởng gốc/đảo khác kỳ, không viết lại lịch sử bằng status hiện tại.
- [ ] Tổng và số khóa không bị nhân sau phép ghép với cạnh document flow.
- [ ] Replay cùng khóa/payload không tăng fact; xung đột cùng version có cách xử lý rõ.
- [ ] Kết quả đã so theo công ty, kỳ và loại tiền, không chỉ tổng chung.
- [ ] Thiếu tham chiếu/đảo có worklist và bằng chứng, không xóa fact hoặc sửa số thủ công để khớp.
- [ ] Tài khoản U-A/U-B/U-0 đã có kết quả kỳ vọng cho tổng, chi tiết, export và truy nguồn.

## 13. Ghi nhớ

Đừng tìm “chứng từ cuối” rồi dùng nó thay mọi sự kiện đã xảy ra. Hãy xác định chỉ tiêu, giữ fact đúng khóa, nối quan hệ có kiểu, tách yêu cầu khỏi phát sinh, bảo toàn kỳ và kiểm tra từng phạm vi quyền. Khi đó, số tổng mới đi kèm lời giải thích có thể kiểm chứng từ nguồn.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức SAP đã tra cứu cho bài. Chọn đúng edition/release và contract dữ liệu khi triển khai; ví dụ giả định không xác nhận năng lực, cấu hình hay giấy phép của tenant cụ thể.

1. [SAP — Canceling Billing Documents, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html): kiểm tra vai trò chứng từ cancellation và mối liên hệ với invoice.
2. [SAP — Change Billing Documents, SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/117e8357cb015c08e10000000a441470.html): phân biệt hủy trước/sau posted và trường hợp không tạo journal entry.
3. [SAP — Creating Invoice Correction Requests](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/a465b65334e6b54ce10000000a174cb4.html): tra quy trình dùng các mục credit/debit để tính chênh lệch, tránh cộng request như fact mới.
4. [SAP — Reversing Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/a580d1538cdf4608e10000000a174cb4.html): tra ranh giới đảo FI và ngày thuộc kỳ mở khi không thể dùng kỳ gốc.
5. [SAP — Header Subsequent Process Flow, Sales Order API](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/aa567da4f9a045b7a0a443edc853d76b.html): tra quan hệ sau sales order, khóa quan hệ và `ProcessFlowLevel`; không suy thành danh mục toàn bộ cạnh Billing–FI.
6. [SAP — Sales Order (A2X, OData V2), Service Entities](https://help.sap.com/docs/r/03c04db2a7434731b7fe21dca77440da/LATEST/en-US/00d244581efca007e10000000a441470.html): đối chiếu entity luồng header/item, phạm vi service và các giới hạn khi chọn nguồn truy vết.
7. [SAP — Reference Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/df6fb6535fe6b74ce10000000a174cb4.html): kiểm tra các loại tham chiếu dùng khi tạo Billing và phạm vi từng item.
