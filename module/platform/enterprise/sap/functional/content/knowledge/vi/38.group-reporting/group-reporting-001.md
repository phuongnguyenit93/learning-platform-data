# Xác định phạm vi SAP S/4HANA Group Reporting và dữ liệu nguồn của từng đơn vị hợp nhất

## 1. Mục tiêu và vị trí của Group Reporting trong quy trình SAP

**SAP S/4HANA Group Reporting** hỗ trợ thu thập dữ liệu báo cáo của các đơn vị thuộc tập đoàn, điều chỉnh theo chính sách kế toán hợp nhất, quy đổi ngoại tệ, loại trừ giao dịch nội bộ và lập báo cáo tài chính hợp nhất. Bài toán đầu tiên khi triển khai không phải là chạy nút “Consolidate”, mà là xác định **đơn vị nào thuộc phạm vi hợp nhất, theo kỳ và phiên bản nào, dùng phương pháp hợp nhất nào, và dữ liệu của từng đơn vị đến từ đâu**.

Trong vai trò **SAP_FUNCTIONAL**, người học cần biết cấu hình và kiểm chứng nghiệp vụ liên phân hệ: dữ liệu bán hàng, mua hàng, sản xuất, logistics tạo ra chứng từ FI/CO ở từng đơn vị; số liệu được tổng hợp vào nguồn phục vụ Group Reporting; sau đó áp dụng mapping, kiểm soát dữ liệu, quy đổi và bút toán hợp nhất. Kết luận phải được chứng minh bằng **dữ liệu chủ, chứng từ nguồn, số dư phát sinh và bút toán điều chỉnh**, thay vì chỉ dựa trên tổng cuối cùng của một báo cáo.

Sau bài học, người học có thể:

1. Phân biệt **company code**, **consolidation unit**, **consolidation group**, **consolidation version** và **financial statement item (FS item)**.
2. Lập ma trận **phạm vi hợp nhất theo kỳ**, tỷ lệ sở hữu, phương pháp xử lý và cấp nhóm.
3. Phân loại nguồn dữ liệu của từng đơn vị: **SAP S/4HANA tích hợp**, **hệ thống ERP ngoài**, **thu thập bổ sung/điều chỉnh có kiểm soát**.
4. Xác định những trường cần mapping để báo cáo có thể sử dụng: FS item, subitem/movement, partner unit, đồng tiền, ngày và phiên bản.
5. Đối chiếu thử số dư đơn vị, số liệu sau release/upload, số liệu sau translation/elimination và chứng từ hợp nhất.
6. Viết tiêu chí kiểm thử cho trường hợp thiếu dữ liệu, trùng dữ liệu, sai phạm vi, sai mapping và sai tỷ lệ/phương pháp hợp nhất.

**Phạm vi bài:** tập trung vào khâu **xác định tổ chức hợp nhất và nguồn dữ liệu đầu vào**. Các bước currency translation, intercompany elimination, consolidation of investments, non-controlling interests và disclosure được giải thích ở mức đủ để thiết kế đầu vào và kiểm thử; chính sách hạch toán chi tiết phải theo chuẩn mực, phương pháp và yêu cầu đã phê duyệt của tập đoàn.

> Tên ứng dụng, task trong Data Monitor/Consolidation Monitor, cơ chế release, API và bảng dữ liệu có thể khác theo phiên bản SAP S/4HANA, lựa chọn on-premise/private cloud/public cloud và các tiện ích được cấp phép. Cần xác minh khả năng có thật trong hệ thống triển khai; không giả định tất cả đơn vị đều có dữ liệu trực tiếp trong một S/4HANA.

## 2. Đơn vị kế toán khác đơn vị hợp nhất như thế nào?

| Khái niệm | Vai trò | Cần phân biệt |
| --- | --- | --- |
| **Company code** | Pháp nhân/đơn vị ghi sổ trong FI của một hệ thống SAP; có local currency, kỳ kế toán và chứng từ riêng | Không tự đồng nghĩa với consolidation unit; một tập đoàn có thể có nhiều SAP và đơn vị ngoài SAP |
| **Consolidation unit** | Đối tượng báo cáo của một đơn vị trong Group Reporting, mang dữ liệu tài chính để hợp nhất | Cần có mã, currency và mối quan hệ dữ liệu nguồn/đơn vị kinh tế hợp lệ |
| **Consolidation group** | Tập hợp các consolidation units và có thể cả nhóm con phục vụ báo cáo theo phạm vi | Thành viên và phương pháp hợp nhất có thể thay đổi theo thời gian |
| **Consolidation version** | Bộ quy tắc/phạm vi dữ liệu xử lý cho một luồng báo cáo hợp nhất | Không được trộn số liệu version thực tế với version thử hoặc giả định khác |
| **Consolidation chart of accounts / FS item** | Cấu trúc chỉ tiêu của báo cáo tài chính tập đoàn | Không phải nguyên xi G/L account tại từng công ty |
| **Subitem / movement type** | Phân loại biến động trên một FS item nếu breakdown được thiết kế | Đặc biệt quan trọng với tài sản, vốn chủ, nợ dài hạn và các báo cáo biến động |
| **Partner consolidation unit** | Đối tác nội bộ tập đoàn của một số dư/giao dịch | Là căn cứ đối chiếu và loại trừ nội bộ; không chỉ là mã khách hàng/nhà cung cấp |
| **Group currency** | Đồng tiền trình bày báo cáo hợp nhất | Khác local currency và document currency; phụ thuộc translation method theo FS item |

**Ví dụ:** company code `VN01` có thể tương ứng consolidation unit `CU-VN01` khi tập đoàn thiết kế quan hệ 1:1; đây là **quyết định mapping**, không phải quy tắc phải đúng trong mọi triển khai. Nếu có đơn vị ngoài SAP, vẫn cần consolidation unit dù không có company code trong hệ thống S/4HANA trung tâm. Nếu một company code hạch toán nhiều hoạt động cần phân tách báo cáo, yêu cầu kỹ thuật có thể phức tạp hơn 1:1 và cần thiết kế nguồn dữ liệu/phạm vi riêng; không tự tạo thêm unit khi chưa có mô hình tổ chức được duyệt.

### 2.1. Vì sao không dùng danh sách company code làm danh sách hợp nhất?

- **Công ty mẹ có thể nắm quyền kiểm soát** một pháp nhân ở mức sở hữu dưới 100%, vẫn hợp nhất toàn bộ tài sản và nợ phải trả theo chuẩn mực áp dụng, đồng thời trình bày **lợi ích cổ đông không kiểm soát** (*NCI*).
- **Công ty liên kết** có thể được kế toán theo phương pháp vốn chủ sở hữu, **không đưa toàn bộ trial balance vào hợp nhất từng dòng** như công ty con hợp nhất toàn bộ.
- **Đơn vị mua/bán giữa kỳ** cần ngày hiệu lực, phương pháp và dữ liệu tại thời điểm thay đổi phạm vi; không nên lấy trạng thái sở hữu cuối kỳ áp ngược mọi kỳ.
- Một công ty có thể là **thành viên của nhóm con** và đi vào nhóm mẹ; phải kiểm tra chuỗi nhóm, không cộng lại số liệu đã hợp nhất của nhóm con với trial balance của chính các công ty đó.
- Có các đơn vị **nằm ngoài phạm vi** do chính sách/chuẩn mực và phê duyệt; việc có vendor/customer trong SAP hoặc cùng tập đoàn thương hiệu không tự chứng minh thuộc phạm vi.

Kết luận về phạm vi pháp lý, kiểm soát và phương pháp hợp nhất cần có **chính sách kế toán tập đoàn**, cấu trúc sở hữu được duyệt và ngày hiệu lực. Người phụ trách SAP Functional triển khai các quy tắc đó vào master data, task và kiểm soát; không tự suy phương pháp chỉ từ một tỷ lệ sở hữu.

## 3. Ma trận xác định phạm vi hợp nhất

Trước khi tích hợp dữ liệu, lập một danh sách đơn vị với **từng kỳ báo cáo, version và nhóm hợp nhất**. Mỗi dòng nên đủ thông tin để xác định **có lấy dữ liệu hay không, lấy bằng cách nào và xử lý tiếp như thế nào**.

| Nhóm dữ liệu | Trường cần lưu | Mục đích kiểm tra |
| --- | --- | --- |
| Nhận diện | Consolidation unit, tên pháp nhân, mã bên ngoài, company code nếu có | Không trùng unit, không nhầm công ty cùng tên |
| Nhóm | Consolidation group, parent/subgroup, hierarchy, version | Không bỏ sót hoặc đếm kép đơn vị qua nhóm con |
| Thời gian | Fiscal year, period, ngày gia nhập/rời nhóm, validity của ownership | Không lấy kỳ nằm ngoài thời gian hiệu lực |
| Quan hệ sở hữu | Chủ sở hữu, tỷ lệ quyền biểu quyết/tỷ lệ sở hữu nếu cần, investment relationships | Cơ sở thiết lập phương pháp và tính NCI/đầu tư |
| Phương pháp | Full consolidation, equity method hoặc phương pháp khác được duyệt | Xác định có hợp nhất từng dòng hay chỉ điều chỉnh khoản đầu tư |
| Nguồn dữ liệu | S/4HANA company code + ledger, ERP ngoài + file/interface, nguồn bổ sung | Chọn release/upload phù hợp, có trách nhiệm nguồn |
| Kế toán | Local currency, group currency, chart of accounts, accounting principle, ledger | Kiểm soát chuyển đổi đồng tiền và mapping G/L → FS item |
| Kiểm soát | Owner nhập liệu, reviewer, deadline, nguồn trial balance, trạng thái khóa dữ liệu | Phục vụ phê duyệt và đối chiếu lại sau khi chạy |

Một mẫu dòng phạm vi cần có **mã đơn vị + version + kỳ + nhóm + thời gian hiệu lực**. Nếu tập đoàn có nhiều nhóm, cùng một đơn vị có thể xuất hiện trong các báo cáo nhóm khác nhau, nhưng dữ liệu gốc chỉ được đưa vào một lần theo khóa và quy trình tải thích hợp.

### 3.1. Các câu hỏi cần chốt với nghiệp vụ

1. Nhóm nào cần báo cáo: **nhóm mẹ**, nhóm pháp lý theo khu vực, nhóm quản trị hay cả ba?
2. Kỳ báo cáo, fiscal year variant, ngày khóa sổ và **consolidation version** được duyệt là gì?
3. Đơn vị nào hợp nhất **toàn bộ**, đơn vị nào theo phương pháp **vốn chủ sở hữu**, đơn vị nào ngoài phạm vi?
4. Có chuyển nhượng, sáp nhập, chia tách, đổi tên/mã hoặc thay đổi tỷ lệ sở hữu trong kỳ không?
5. Local GAAP đã có đủ bút toán điều chỉnh sang **group accounting principle** chưa? Các điều chỉnh ghi tại nguồn hay ở tầng consolidation?
6. Cơ chế xác định đối tác nội bộ được duy trì ở **FI trading partner**, customer/vendor BP, nguồn ngoài hay mapping riêng?
7. Ai có quyền nộp, xác nhận, mở lại và sửa số liệu sau khi đơn vị đã ký chốt?

## 4. Dữ liệu nguồn: phân loại theo từng consolidation unit

### 4.1. Đơn vị nằm trên SAP S/4HANA tích hợp

Đối với công ty sử dụng **FI trong hệ thống SAP S/4HANA phù hợp với Group Reporting**, chứng từ nghiệp vụ mua/bán/PP/MM/SD được hạch toán vào **Universal Journal (ACDOCA)** hoặc dữ liệu FI tương ứng, rồi dữ liệu được chuẩn bị và **release** vào Group Reporting theo cấu hình. Dữ liệu báo cáo hợp nhất và các bút toán consolidation thường được xử lý trong phạm vi dữ liệu Group Reporting, gắn với cấu trúc như **ACDOCU** trong triển khai phù hợp.

Chuỗi logic:

`MM/SD/PP/FI document → FI/Universal Journal → mapping company code & G/L/partner → release sang Group Reporting → FS item theo consolidation unit/version/period → validation`.

**Release không đồng nghĩa với hợp nhất hoàn tất.** Đơn vị có thể đã release số liệu nhưng vẫn thiếu FS item, thiếu partner, thiếu breakdown hoặc chưa hoàn tất currency translation/elimination.

Các trường cần xác định rõ:

- Company code nào thuộc consolidation unit nào, ledger/nguồn sổ nào được chọn, kỳ hạch toán nào được đưa vào.
- G/L nào map tới **FS item** nào; việc map tài khoản lãi lỗ, vốn chủ và balance sheet theo chính sách.
- Mã **trading partner/partner unit** tại nguồn được đưa vào trường partner consolidation unit như thế nào.
- Khả năng tạo **subitem/movement** từ dữ liệu nguồn; dữ liệu thiếu movement phải bổ sung bằng quy trình được duyệt.
- Các bút toán **local adjustment** hoặc group accounting adjustment: có thuộc nguồn release hay cần xử lý thêm trong Group Reporting?
- Khả năng rerun release, delta/replacement và kiểm soát không nhân đôi số liệu.

Không khẳng định **mọi dòng ACDOCA đều chuyển nguyên xi thành một dòng ACDOCU**: hệ thống có quy tắc lựa chọn, tổng hợp, mapping, xử lý breakdown và các bước của Data Monitor tùy cấu hình. Để kiểm chứng, dùng báo cáo số liệu nguồn và số liệu Group Reporting ở cùng kỳ, ledger, unit và phạm vi tài khoản.

### 4.2. Đơn vị chạy ERP khác hoặc không thuộc hệ thống S/4HANA trung tâm

Một công ty con có thể ghi sổ trong ERP khác, S/4HANA khác hệ thống hoặc trên hệ thống kế toán địa phương. Khi đó cần chuẩn bị **trial balance/financial data package** theo định dạng và quy tắc của tập đoàn, đưa vào Group Reporting qua phương thức hỗ trợ như **file/flexible upload, SAP Group Reporting Data Collection (GRDC), API hoặc tích hợp phù hợp** với sản phẩm và release đang triển khai.

Nguồn ngoài cần quy định:

| Thành phần dữ liệu | Yêu cầu tối thiểu |
| --- | --- |
| Đơn vị/kỳ | Consolidation unit, fiscal year, period, version, nguồn và batch ID |
| Số dư/biến động | FS item hoặc tài khoản local có mapping rõ, debit/credit sign, amount |
| Tiền tệ | Local currency, currency key, scale/decimal, amount; currency group khi hệ thống yêu cầu |
| Phân tích | Partner unit cho nội bộ, subitem/movement, functional area/segment nếu thuộc phạm vi |
| Cân đối | Tổng tài sản, nợ, vốn; P&L; các dòng mở/đóng kỳ theo yêu cầu |
| Kiểm soát | Người gửi, nguồn export, checksum/tổng kiểm, phiên bản file, trạng thái duyệt, lần nạp |

Với dữ liệu ngoài, phải xác định **bên chuyển đổi local G/L thành FS item**: hệ thống nguồn, quy trình transformation hay Group Reporting. Nếu chuyển đổi trước khi nạp, cần có bảng đối chiếu tài khoản đã được duyệt. Nếu nạp dữ liệu đã ở cấp FS item, phải đảm bảo không mất thông tin **partner, movement, loại giao dịch và sign** cần cho các nhiệm vụ hợp nhất.

**Không tính việc tải file thành công là đã đối chiếu thành công**. Cần chứng minh tổng trên file đã ký chốt bằng tổng sau upload, sau các bước validation và trước mọi bút toán loại trừ.

### 4.3. Dữ liệu bổ sung và các bút toán điều chỉnh

Một số thông tin không thể suy ra đầy đủ từ trial balance:

- **Ownership/investment data**: tỷ lệ sở hữu, thời điểm mua, giá trị khoản đầu tư, thông tin cần cho consolidation of investments.
- **Intercompany details**: số dư theo đối tác, chi tiết công nợ, doanh thu/chi phí nội bộ, hàng tồn có lợi nhuận nội bộ.
- **Rollforward/movements**: mua sắm, khấu hao, thanh lý tài sản, biến động nợ/vốn chủ theo nhóm chỉ tiêu.
- **Group accounting adjustments**: điều chỉnh khác biệt chính sách, các bút toán top-side được duyệt.
- **Disclosures**: dữ liệu phi tài chính hoặc breakdown bổ sung theo yêu cầu báo cáo.

Những dữ liệu này có thể được nhập ở Group Reporting, các ứng dụng thu thập bổ sung, interface hoặc chứng từ điều chỉnh theo thiết kế. Phải giữ **đơn vị/kỳ/version, source, người lập, người duyệt, lý do và liên kết chứng từ**; không tạo điều chỉnh không có nguồn chỉ để làm báo cáo cân.

## 5. Đường đi dữ liệu từ FI đến báo cáo hợp nhất

```mermaid
flowchart TD
    A["FI/ACDOCA tại S/4HANA: công ty A, B"] --> B["Xác định company code, ledger, period"]
    B --> C["Release và mapping: unit, FS item, partner, movement"]
    D["ERP ngoài: công ty C"] --> E["Trial balance + mapping + kiểm soát nguồn"]
    E --> F["GRDC / upload / interface được phê duyệt"]
    G["Ownership và dữ liệu bổ sung"] --> H["Bổ sung/điều chỉnh có kiểm soát"]
    C --> I["Group Reporting data theo unit/version/period"]
    F --> I
    H --> I
    I --> J["Data Monitor: validation và các task chuẩn bị"]
    J --> K["Currency translation theo FS item"]
    K --> L["Consolidation Monitor: IC/elimination, investment, NCI"]
    L --> M["Báo cáo tập đoàn và reconciliation"]
```

Sơ đồ là luồng khái niệm. **Thứ tự, tên và khả năng tự động hóa từng task** phụ thuộc phương pháp và cấu hình hệ thống; ví dụ các bước chuẩn bị, chuyển đổi tiền tệ và loại trừ có thể được điều phối tại những task cụ thể theo monitor. Điểm quan trọng là mỗi lớp phải truy được **số liệu đầu vào, thao tác xử lý và số liệu đầu ra**.

### 5.1. Vì sao cần FS item?

Mỗi công ty có thể sử dụng **local chart of accounts** khác nhau. Báo cáo tập đoàn phải thống nhất dữ liệu theo **FS item của consolidation chart of accounts**. Ví dụ:

| Đơn vị | G/L địa phương | Ý nghĩa | FS item tập đoàn giả lập |
| --- | --- | --- | --- |
| `CU-VN01` | `111100` | Tiền gửi ngân hàng | `FS-CASH` |
| `CU-VN02` | `112000` | Tiền gửi ngân hàng | `FS-CASH` |
| `CU-SG01` | `1005` | Bank balances | `FS-CASH` |
| `CU-VN01` | `131100` | Phải thu khách hàng | `FS-AR` |
| `CU-SG01` | `1210` | Trade receivables | `FS-AR` |

Các mã chỉ để minh họa; **FS item là đối tượng báo cáo có thuộc tính/breakdown/rule** được định nghĩa trong hệ thống. Không đủ để map chỉ tên G/L: phải kiểm tra **dấu Nợ/Có, loại FS item, subitem, partner, kỳ và cấu trúc reporting**. Một G/L có thể cần phân tích thêm theo nguồn dữ liệu để phân bổ sang nhiều chỉ tiêu nếu thiết kế được duyệt cho phép.

### 5.2. Vì sao cần partner consolidation unit?

Đơn vị A ghi phải thu đối với B, đơn vị B ghi phải trả đối với A. Khi hợp nhất, cần có **counterparty** đúng để đối chiếu và loại trừ khoản nội bộ. Nếu nguồn A ghi partner `CU-VN02` nhưng B chỉ có mã vendor `V200` hoặc để trống, tổng trial balance của mỗi đơn vị vẫn có thể cân mà **intercompany reconciliation/elimination thất bại**.

Nguồn partner có thể xuất phát từ trading partner tại FI, thông tin đối tượng đối tác trong BP hoặc mapping bổ sung. **Mã khách hàng/nhà cung cấp không đương nhiên trùng mã consolidation unit**; cần bảng ánh xạ và xử lý giao dịch với đối tác ngoài tập đoàn.

### 5.3. Các tầng số liệu không nên trộn

| Tầng | Câu hỏi | Không được suy diễn |
| --- | --- | --- |
| **Local FI trial balance** | Đơn vị đã ghi nhận những gì tại ledger/kỳ đã chọn? | Tự là số liệu group GAAP |
| **Released/uploaded unit data** | Group Reporting đã nhận đầy đủ và map đúng chưa? | Tự đồng nghĩa với tổng hợp sau loại trừ |
| **Reported/standardized data** | Đã áp dụng các điều chỉnh/breakdown cần thiết chưa? | Không còn sai lệch đối tác nội bộ |
| **Translated group-currency data** | Quy đổi tiền theo phương pháp được phê duyệt thế nào? | Có thể lấy một tỷ giá duy nhất cho mọi FS item |
| **Consolidated data** | Đã xử lý nội bộ, đầu tư/vốn chủ và NCI theo quy định chưa? | Bằng tổng cộng các công ty chưa loại trừ |

Trong Group Reporting, một số bút toán điều chỉnh và loại trừ được lưu như **consolidation postings**, có thể dùng document types/task types khác nhau. Khi đối chiếu, phải tách được **dữ liệu nguồn, adjustment, elimination và số ròng cuối**.

## 6. Quy trình SAP Functional để xác định phạm vi và nguồn dữ liệu

### Bước 1 — Chốt kỳ, version, nhóm và nguyên tắc báo cáo

Thu thập **fiscal year/period, consolidation version, consolidation group, group currency, accounting principle, reporting deadline** và loại báo cáo cần lập. Xác nhận các trường hợp sử dụng riêng như báo cáo thực tế, phương án dự báo, thay đổi tổ chức hoặc báo cáo theo chuẩn mực khác.

**Đầu ra cần lưu:** biểu mẫu phạm vi đã duyệt và phiên bản của nó. Không dùng một phạm vi của kỳ hiện tại áp cho kỳ trước khi có thay đổi sở hữu.

### Bước 2 — Liệt kê consolidation units và ownership

Từ danh sách pháp nhân và quyết định sở hữu đã được xác nhận, gán mã consolidation unit, currency và phạm vi. Với mỗi kỳ, ghi rõ **thành viên nhóm nào, ngày hiệu lực, phương pháp hợp nhất và quan hệ sở hữu**. Kiểm tra công ty con sở hữu không đủ 100% để chuẩn bị dữ liệu NCI; công ty liên kết không được cộng trial balance theo phương pháp hợp nhất toàn bộ khi chính sách yêu cầu equity method.

Kiểm tra các quan hệ nhiều tầng: công ty mẹ → subgroup → công ty con. Số liệu subgroup không được nhân bản tại nhóm mẹ bằng cách vừa cộng subtotal subgroup vừa cộng tất cả thành viên cấp dưới như các khoản độc lập.

### Bước 3 — Gắn nguồn dữ liệu cho từng đơn vị

Mỗi consolidation unit phải có **một chiến lược thu thập và đối chiếu được duyệt**: release từ nguồn S/4HANA, nạp từ hệ thống ngoài hoặc kết hợp với dữ liệu bổ sung. Xác định **nguồn báo cáo chuẩn** cho mỗi kỳ/version để tránh nạp **cả release và file upload của cùng một số dư** mà không có quy tắc thay thế.

Nếu nguồn ở S/4HANA, xác minh company code, ledger và G/L mapping. Nếu ở ERP ngoài, xác minh file/API schema, dấu số, local currency, UoM không áp dụng cho monetary reporting nhưng có thể có phân tích phi tài chính, và batch ID để truy nguyên. Có thể có các đơn vị mà nguồn chi tiết ở FI và nguồn breakdown bổ sung ở GRDC; phải giải thích quan hệ giữa hai nguồn.

### Bước 4 — Kiểm tra master data và mapping

Xác nhận:

1. Consolidation unit/group/version có hiệu lực và nhóm thành viên đúng.
2. Local G/L hoặc dữ liệu đã nạp được gắn đúng **FS item**, dấu số và cấu trúc báo cáo.
3. **Partner unit** được chuẩn hóa cho các khoản nội bộ.
4. **Subitem/movement và breakdown category** đáp ứng yêu cầu biến động tài sản, vốn và nợ.
5. Currency, currency decimal scaling, local/group currency và tỷ giá có nguồn được duyệt.
6. Các bút toán của đơn vị theo **local GAAP** và điều chỉnh theo **group GAAP** được phân biệt rõ.

### Bước 5 — Chạy thu thập và đối chiếu trước hợp nhất

Thực hiện **release/collect/upload** đúng phạm vi và quyền được cấp. Trong môi trường kiểm thử, lưu trước/sau: tổng trial balance, số bản ghi, số tài khoản không map, số dòng thiếu partner/movement, trạng thái task và lỗi/warning. Sau khi nạp, đối chiếu từng đơn vị:

- Tổng theo FS items có khớp tổng trial balance hoặc bộ dữ liệu gốc sau các điều chỉnh xác định được không?
- Một tài khoản local có bị **bỏ sót hoặc map hai lần** không?
- Dữ liệu đã nạp có đúng **version, year, period, unit, currency** không?
- Các dòng nội bộ có partner unit phù hợp không?
- Khi rerun, cơ chế replace/delta có làm **nhân đôi** amount không?
- Số dư từ kỳ trước, opening balance và movement được xử lý ra sao?

### Bước 6 — Validation và xử lý ngoại lệ

Dùng các task/báo cáo tương ứng ở **Data Monitor** để theo dõi trạng thái và kiểm tra dữ liệu từng unit. Một số validation có thể kiểm soát cân đối bảng cân đối, các nhóm FS items, phân loại breakdown, kỳ mở và điều kiện bắt buộc. **Validation “Pass” chỉ chứng minh đúng các rule đã cấu hình**, không chứng minh toàn bộ nghiệp vụ/chuẩn mực đã đúng.

Phân loại lỗi: sai dữ liệu nguồn, thiếu mapping, thiếu partner, sai currency/factor, sai membership, sai kỳ/version, bút toán chưa được release hoặc dữ liệu bổ sung chưa đủ. Sửa ở **nguồn đúng**, rerun có kiểm soát và giữ audit trail.

### Bước 7 — Chuẩn bị cho translation, elimination và consolidation of investments

Khi dữ liệu từng đơn vị đã sẵn sàng:

- Chọn quy tắc **currency translation** theo loại FS item, opening balance và movement, không dùng một tỷ giá chung cho mọi dòng nếu chính sách có historical/average/closing rates khác nhau.
- Kiểm tra **intercompany pairs**: doanh thu/chi phí nội bộ, phải thu/phải trả, vay nội bộ, cổ tức, và dữ liệu nguồn để tính lợi nhuận nội bộ chưa thực hiện nếu cần.
- Kiểm tra **ownership, investment và equity** trước xử lý consolidation of investments và **NCI**.
- Phân biệt công ty con hợp nhất toàn bộ với công ty liên kết theo equity method và các tình huống đặc thù được duyệt.

### Bước 8 — Chốt phạm vi và bằng chứng

Lập báo cáo chênh lệch theo **unit–period–version–FS item**, kèm trạng thái release/upload, validation và các bút toán adjustment. Đơn vị sở hữu dữ liệu ký xác nhận; group accounting ký chốt các điều chỉnh và phạm vi cuối. Mọi lần mở lại nguồn phải có lý do và lịch sử; tránh sửa file ngoài rồi nạp lại mà không biết bộ dữ liệu nào là bản đã duyệt.

## 7. Ví dụ thực hành: lập ma trận phạm vi hợp nhất

### 7.1. Đề bài giả lập

Giả sử tập đoàn có **group `GR-G100`**, kỳ **11/2026**, version báo cáo thực tế **`ACT`**, group currency **VND**. Chính sách hợp nhất và tỷ lệ dưới đây là **dữ liệu giả lập phục vụ học tập**, đã được nhóm kế toán tập đoàn chấp thuận *trong giả định bài tập*; không phải khuyến nghị tự suy phương pháp từ tỷ lệ sở hữu.

| Consolidation unit | Tên giả lập | Local currency | Nguồn dữ liệu | Quyền sở hữu giả định | Cách xử lý trong group `GR-G100` |
| --- | --- | --- | --- | ---: | --- |
| `CU-VN01` | Công ty mẹ Việt Nam | VND | FI của company code `VN01` trên S/4HANA tích hợp | **100%** | Đơn vị mẹ, dữ liệu được đưa vào nhóm |
| `CU-VN02` | Công ty con sản xuất | VND | FI của company code `VN02` trên S/4HANA tích hợp | **80%** | **Full consolidation**, có xem xét **NCI 20%** |
| `CU-SG01` | Công ty con phân phối Singapore | SGD | Trial balance từ ERP ngoài, nạp qua quy trình thu thập được duyệt | **100%** | **Full consolidation**, cần chuyển đổi SGD → VND |
| `CU-JV01` | Đơn vị liên kết giả lập | USD | Báo cáo tài chính và dữ liệu đầu tư/bổ sung | **25%** | **Equity method** theo giả định chính sách; không cộng toàn bộ TB từng dòng |
| `CU-OUT01` | Công ty không thuộc phạm vi | VND | ERP độc lập, không thu thập TB cho group này | **10%** | **Ngoài phạm vi hợp nhất từng dòng** theo giả định |

**Nhiệm vụ:**

1. Lập danh sách đơn vị cần có **dữ liệu full-consolidation** và dữ liệu **equity-method/investment** riêng.
2. Gán công ty nào lấy dữ liệu **release S/4HANA**, công ty nào **upload từ ngoài**, và công ty nào không lấy trial balance full line-by-line.
3. Xác định dữ liệu bắt buộc để **loại trừ nội bộ** và **NCI**.
4. Xây dựng kiểm tra cân đối nguồn trước khi chạy currency translation và các bút toán hợp nhất.

### 7.2. Tự đối chiếu ma trận

- `CU-VN01`, `CU-VN02`, `CU-SG01`: phải có dữ liệu tài chính đủ cho hợp nhất từng dòng trong kỳ `11/2026` của version `ACT`, tương ứng nguồn release, release và upload. Đây là **ba nguồn dữ liệu đơn vị khác nhau**, không phải ba bút toán hợp nhất giống nhau.
- `CU-VN02`: vì full consolidation theo giả định, **không lấy 80% từng dòng tài sản và nợ phải trả**. Dữ liệu đầy đủ của đơn vị được xử lý theo phương pháp đã chọn; phần lợi ích không kiểm soát **20%** được tính/trình bày theo quy tắc của Group Reporting và thông tin sở hữu.
- `CU-SG01`: phải bảo đảm **local currency SGD**, các FS items và movement đầy đủ trước khi dịch sang group currency VND.
- `CU-JV01`: thu thập thông tin đầu tư, giá trị và dữ liệu liên quan phục vụ **equity method**. Không coi toàn bộ trial balance USD của đơn vị này là dữ liệu cần cộng từng dòng cùng ba công ty con trong ví dụ.
- `CU-OUT01`: giữ rõ trạng thái ngoài phạm vi của `GR-G100` trong kỳ; nếu có khoản đầu tư vào đơn vị này trên sổ công ty mẹ, khoản đó vẫn phải được hạch toán/trình bày theo chính sách, nhưng không tự trở thành dữ liệu hợp nhất từng dòng của `CU-OUT01`.

**Thận trọng:** theo triển khai và thiết kế cấu trúc đơn vị/nhóm, đơn vị equity method có thể vẫn cần được định nghĩa và nhận dữ liệu chuyên biệt trong hệ thống. “Không lấy full TB từng dòng” không có nghĩa xóa đơn vị khỏi toàn bộ cấu hình tập đoàn hoặc bỏ qua dữ liệu đầu tư.

## 8. Ví dụ định lượng: kiểm tra số liệu nguồn của ba đơn vị

### 8.1. Dữ liệu trial balance giả lập

Đây là dữ liệu độc lập để luyện **reconciliation đầu vào**, chưa chứa các bút toán loại trừ nội bộ, thay đổi sở hữu, group GAAP adjustment hoặc currency translation theo từng FS item.

| Unit | Currency | Tài sản | Nợ phải trả | Vốn chủ sở hữu | Cân đối local |
| --- | --- | ---: | ---: | ---: | --- |
| `CU-VN01` | VND | **8.000.000.000** | **3.000.000.000** | **5.000.000.000** | 8.000.000.000 = 3.000.000.000 + 5.000.000.000 |
| `CU-VN02` | VND | **4.000.000.000** | **1.500.000.000** | **2.500.000.000** | 4.000.000.000 = 1.500.000.000 + 2.500.000.000 |
| `CU-SG01` | SGD | **300.000** | **180.000** | **120.000** | 300.000 = 180.000 + 120.000 |

Các số chỉ là mẫu trial balance **đã quy về cùng phân loại tài sản, nợ và vốn ở từng unit**. Khi sử dụng thực tế, còn phải kiểm tra P&L closing, profit carryforward, FS items có breakdown và các chuyển kỳ. **Không cộng 300.000 SGD trực tiếp với 8.000.000.000 VND** như cùng một đồng tiền.

### 8.2. Lỗi mapping tại công ty mẹ

Giả định nguồn FI `CU-VN01` có tổng tài sản **8.000.000.000 VND**. Khi release, một tài khoản tài sản `GL-139900` còn số dư **150.000.000 VND** nhưng **chưa map** sang FS item. Các nguồn khác đúng, dẫn đến dữ liệu tài sản đã nhận của `CU-VN01` chỉ còn:

`8.000.000.000 − 150.000.000 = 7.850.000.000 VND`.

Trong khi nợ và vốn chủ đã nhận vẫn là **3.000.000.000 + 5.000.000.000 = 8.000.000.000 VND**, nên dữ liệu đầu vào nhóm đang lệch:

`7.850.000.000 − (3.000.000.000 + 5.000.000.000) = −150.000.000 VND`.

**Đối chiếu mong đợi:**

| Kiểm tra | Trước sửa mapping | Sau khi mapping đúng và thu thập lại |
| --- | ---: | ---: |
| Asset ở FI nguồn | 8.000.000.000 | 8.000.000.000 |
| Asset ở Group Reporting input | 7.850.000.000 | **8.000.000.000** |
| Liabilities + equity ở input | 8.000.000.000 | **8.000.000.000** |
| Difference | **−150.000.000** | **0** |

Không nên tạo bút toán adjustment **+150.000.000 VND** chỉ để cân khi nguyên nhân thực tế là thiếu G/L → FS item mapping. Người thực hiện cần kiểm tra số dư local G/L, mapping hợp lệ cho đúng source/ledger/period, sửa theo quy trình duyệt, rerun release/collect đúng cách và xác nhận không bị cộng đôi dòng đã nạp.

### 8.3. Kiểm tra sơ bộ chuyển đổi SGD sang VND

Giả sử tỷ giá **giả lập để thử phép toán** là `1 SGD = 19.000 VND`. Nhân cơ học cả ba khoản của `CU-SG01` với tỷ giá này sẽ cho:

| Khoản | SGD | Quy đổi số học VND |
| --- | ---: | ---: |
| Assets | 300.000 | **5.700.000.000** |
| Liabilities | 180.000 | **3.420.000.000** |
| Equity | 120.000 | **2.280.000.000** |
| Kiểm tra số học | 300.000 = 180.000 + 120.000 | 5.700.000.000 = 3.420.000.000 + 2.280.000.000 |

**Đây chỉ là phép kiểm tỷ giá và đơn vị tiền, không phải bút toán translation chuẩn**. Trong hợp nhất thực tế, một số FS item có thể cần **historical rate**, một số dùng **closing rate** hoặc **average rate**; chênh lệch quy đổi có thể được trình bày theo quy tắc riêng. Vì vậy không dùng bảng “nhân một tỷ giá” để nghiệm thu toàn bộ báo cáo group currency.

### 8.4. Không lấy tỷ lệ sở hữu làm hệ số nhân nguồn trial balance

Trong ví dụ, `CU-VN02` sở hữu **80%** nhưng full consolidation. Phép tính `4.000.000.000 × 80% = 3.200.000.000 VND` **không phải** số tài sản cần nạp của đơn vị đó. Cần nạp và kiểm tra đầy đủ **4.000.000.000 VND tài sản** từ nguồn; các bước consolidation of investments/NCI sau đó xử lý quyền lợi của cổ đông theo chính sách. Nếu nhập nguồn đã nhân 80% rồi tiếp tục xử lý NCI trong Group Reporting, báo cáo có nguy cơ sai nghiêm trọng.

## 9. Kiểm soát đặc biệt khi dữ liệu nằm ở nhiều hệ thống

### 9.1. Reconcile theo khóa duy nhất

Mỗi đợt thu thập nên có khóa kiểm tra ở mức:

`Consolidation version + year + period + consolidation unit + FS item + subitem/movement + partner unit + currency + source/batch`.

Đây là **mẫu thiết kế khóa đối chiếu**, không khẳng định là khóa vật lý duy nhất của mọi bảng SAP. Một tổ hợp có thể có nhiều dòng chứng từ hợp lệ; trước khi so sánh phải xác định **cấp tổng hợp**. Đối chiếu source-to-target ở cùng cấp nhằm phát hiện:

- G/L **chưa map** hoặc map sai FS item.
- Giao dịch **thiếu partner unit**, dẫn đến lỗi loại trừ nội bộ.
- Dữ liệu **thiếu breakdown/movement**, dẫn đến sai rollforward hoặc lỗi validation.
- **Sai dấu** khi chuyển Nợ/Có từ bảng trial balance nguồn.
- **Sai decimal scaling** của VND, USD, JPY hoặc local currency khác.
- **Nạp trùng** cùng phiên bản file/batch hoặc release hai lần không theo cơ chế replace.
- Nhầm **version, group, year/period hoặc company code → unit**.
- Hàng nhập **đúng tổng nhưng sai tài khoản**: bảng cân đối vẫn có thể cân dù khoản phải thu bị map vào tài sản khác.

### 9.2. Quy trình chốt số liệu và quyền thao tác

Thống nhất **một người chịu trách nhiệm dữ liệu** cho từng unit và một người kiểm soát tại group:

| Vai trò | Trách nhiệm |
| --- | --- |
| Local accountant | Đóng sổ FI, xác nhận ledger/kỳ và trial balance nguồn |
| Consolidation unit owner | Xác nhận completeness của package, partner details, movement và điều chỉnh local/group |
| Group accounting | Phê duyệt phạm vi, phương pháp, ownership, materiality, currency translation và elimination |
| SAP Functional/IT | Xác minh mapping, interface/release/upload, validation và dấu vết lỗi; thực hiện thay đổi theo yêu cầu duyệt |
| Reviewer/auditor | Kiểm tra số dư và đường dẫn từ FS item về bút toán/nguồn, xem lịch sử các lần nạp và điều chỉnh |

Không cấp mặc định cùng một người quyền **thay mapping, nạp dữ liệu và phê duyệt chính dữ liệu đó** nếu chính sách phân tách nhiệm vụ yêu cầu kiểm soát độc lập. Các thay đổi sau khi ký chốt phải ghi version/file/batch hoặc chứng từ điều chỉnh; không chỉnh bảng số rồi gửi lại mà thiếu hồ sơ.

### 9.3. Khi khác biệt giữa local GAAP và group GAAP

Ví dụ local FI ghi nhận tài sản theo quy tắc địa phương, nhưng tập đoàn yêu cầu điều chỉnh theo chính sách hợp nhất. Phải xác định **nguồn dữ liệu đầu vào trước điều chỉnh**, **bút toán điều chỉnh ở đâu**, **FS items chịu ảnh hưởng** và **kết quả cuối**. Tránh hai đơn vị cùng thực hiện điều chỉnh: local accountant đã ghi trong FI và group accounting lại ghi một lần nữa ở consolidation.

Một báo cáo đối chiếu nên trình bày bốn cột:

`Local source balance → Group adjustments → Translated/standardized amount → Consolidated amount after eliminations`.

Không thể kết luận số liệu không khớp chỉ bằng cách trừ **local FI** trực tiếp khỏi **group consolidated report**; hai chỉ tiêu nằm ở các tầng xử lý khác nhau.

## 10. UAT: kiểm thử phạm vi và nguồn dữ liệu

| Kịch bản | Dữ liệu hoặc thay đổi thử | Kết quả kỳ vọng |
| --- | --- | --- |
| **U01 — Company code mapping** | `VN01` → `CU-VN01` đúng kỳ/version | Release vào đúng unit, không lẫn `CU-VN02` |
| **U02 — Đơn vị bị thiếu khỏi group** | `CU-VN02` đáng lẽ là member nhưng chưa được gán | Phát hiện sai phạm vi trước khi chốt hợp nhất |
| **U03 — Đơn vị ngoài phạm vi** | `CU-OUT01` không thuộc `GR-G100` theo giả định | Không cộng full TB của đơn vị vào kết quả nhóm |
| **U04 — Full consolidation với sở hữu 80%** | `CU-VN02` có tài sản nguồn 4 tỷ VND | Nạp đủ 4 tỷ; xử lý NCI theo phương pháp, không cắt 20% ở nguồn |
| **U05 — Equity-method unit** | `CU-JV01` sở hữu 25% theo chính sách bài tập | Không cộng full TB từng dòng; có dữ liệu đầu tư/điều chỉnh theo thiết kế |
| **U06 — S/4HANA release** | FI nguồn đã đóng kỳ, G/L mapping đầy đủ | Số dư theo FS item nhận đủ, có bằng chứng release |
| **U07 — Thiếu G/L mapping** | `GL-139900` còn 150 triệu VND chưa map | Validation/reconciliation phát hiện lệch 150 triệu |
| **U08 — G/L mapping sai chỉ tiêu** | Tài khoản AR bị map nhầm sang cash | Phát hiện sai chỉ tiêu dù TB tổng vẫn cân |
| **U09 — ERP ngoài upload** | `CU-SG01` nạp TB 300/180/120 nghìn SGD | Số liệu local cân, currency đúng, batch được ghi nhận |
| **U10 — Upload trùng** | Nạp lại đúng batch/file của `CU-SG01` | Replace/delta hoặc cơ chế kiểm soát không nhân đôi số tiền |
| **U11 — Thiếu partner unit** | Một khoản AR nội bộ thiếu partner | Báo lỗi/ngoại lệ trong intercompany data, không tự loại trừ sai |
| **U12 — Đối tác hai bên không khớp** | A có AR nội bộ, B không có AP đối ứng | Reconciliation hiển thị chênh và bên chịu trách nhiệm |
| **U13 — Thiếu subitem/movement** | Dữ liệu tài sản dài hạn không có movement bắt buộc | Validation/rule liên quan phát hiện và yêu cầu bổ sung |
| **U14 — Sai currency factor/decimal** | Dữ liệu ngoại tệ bị nhân 100 hoặc sai scale | Reconciliation amount và currency validation phát hiện |
| **U15 — Sai kỳ/version** | File tháng 10 đưa vào version ACT kỳ 11 | Có kiểm soát ngăn/sửa, không gộp nhầm kỳ |
| **U16 — Đổi sở hữu trong kỳ** | Ngày hiệu lực/ownership thay theo tài liệu duyệt | Scope và phương pháp áp dụng đúng thời điểm |
| **U17 — Subgroup rollup** | Unit thuộc nhóm con và nhóm mẹ | Group total không cộng hai lần cùng unit |
| **U18 — Chênh group GAAP adjustment** | Điều chỉnh đã có ở nguồn và thêm lần nữa ở group | Phát hiện bút toán trùng, xác định nơi chịu trách nhiệm |
| **U19 — Translation** | SGD với các FS items yêu cầu rate khác nhau | Currency translation theo rule từng FS item, báo cáo chênh dịch nếu có |
| **U20 — Consolidation document trail** | Có IC elimination và investment/NCI postings | Truy được source → group document → báo cáo ròng |
| **U21 — Reopen sau ký chốt** | Local unit cập nhật dữ liệu khi group đã khóa | Thay đổi có quyền, audit trail và rerun đúng phạm vi |
| **U22 — Phiên bản forecast khác ACT** | Số liệu dự kiến ở version khác | Không làm thay đổi báo cáo ACT của cùng kỳ |

**Biên bản kiểm thử** nên ghi: consolidation group/unit, year/period, version, accounting principle, source company code/ERP, currency, source amount, FS item, subitem, partner, release/upload batch, Data Monitor task/result, consolidation document reference, expected/actual, người xác nhận và bằng chứng. Khi kiểm thử nhiều hệ thống, phải đối chiếu cùng **cut-off time**; một đơn vị đã chốt nguồn lúc 17:00 không thể được so với ảnh chụp FI của 10:00 mà bỏ qua bút toán trong ngày.

## 11. Chẩn đoán sai lệch thường gặp

| Triệu chứng | Nguyên nhân cần xem | Cách xác minh |
| --- | --- | --- |
| Một công ty không xuất hiện trên báo cáo tập đoàn | Chưa được gán vào group, sai ngày hiệu lực/version, chưa release/upload | Đối chiếu scope matrix, group/unit membership và Data Monitor |
| Có số liệu của công ty ngoài phạm vi | Chọn sai consolidation group/hierarchy hoặc mapping unit | Xem filter version/group/period và danh sách membership |
| Bảng cân đối một unit không cân sau release | Tài khoản không map, sai dấu, thiếu dữ liệu P&L/equity, lỗi upload | So TB nguồn với FS item totals và error list |
| TB cân nhưng chỉ tiêu tập đoàn sai | G/L map sai FS item, breakdown/partner thiếu | So từng G/L → FS item, report item-level |
| Số liệu tăng gấp đôi sau reload | Upload/release duplicate, xử lý delta/replace không đúng, join nhiều-nhiều | So source/batch ID, task history và số dòng |
| Số dư nội bộ không tự loại trừ | Thiếu partner unit, sai phương pháp hoặc mismatch hai bên | Kiểm tra trading partner mapping và IC matching |
| Công ty con 80% bị ghi nhận chỉ 80% asset ở nguồn | Người dùng nhân tỷ lệ sở hữu trước release | So raw source, method full consolidation và bước NCI |
| Công ty liên kết bị cộng tất cả khoản mục | Thiết lập sai consolidation method/scope | Kiểm tra ownership/method và yêu cầu hợp nhất được duyệt |
| Số VND sau translation không bằng quy đổi một tỷ giá | FS items dùng historical/average/closing rate, rounding hoặc CT difference | Đọc translation method, rates và postings chênh dịch |
| Dữ liệu tháng này bị lệch số đầu kỳ | Rollover/carryforward, opening balance movement hoặc version mismatch | Đối chiếu opening/closing và task xử lý đầu kỳ |
| Sau adjustment số nguồn và báo cáo không khớp | So sánh hai tầng khác nhau hoặc adjustment thiếu tham chiếu | Lập cầu nối source → adjustment → translated → consolidated |
| Dữ liệu đúng ở unit nhưng sai khi lên group | Hierarchy, subgroup rollup, elimination, investment/NCI | Truy contribution theo group và các consolidation documents |

Một trình tự điều tra hiệu quả:

1. **Scope trước:** group, unit, version, kỳ và phương pháp có đúng không?
2. **Source tiếp:** local TB, ledger, currency, file/batch và số đã phát hành có đủ không?
3. **Mapping:** G/L → FS item, partner, movement, dấu số và currency factor có khớp không?
4. **Task status:** release/upload, validations, translation và consolidation chạy đúng thứ tự/phạm vi chưa?
5. **Document trail:** so bút toán source, adjustment, elimination và báo cáo ròng theo từng FS item.

Khi gặp sai lệch, **không tạo bút toán cân đối giả** chỉ để cho tổng nhóm bằng 0. Sửa nguyên nhân ở đúng tầng, ghi lý do, người phê duyệt, chứng từ hoặc batch được tạo/đảo, sau đó kiểm tra lại số liệu trước và sau.

## 12. Checklist nghiệm thu phạm vi và nguồn hợp nhất

- [ ] Có **consolidation group, version, fiscal year/period, group currency, accounting principle** được duyệt.
- [ ] Có ma trận đầy đủ **consolidation units, membership, hierarchy, ownership, effective date và consolidation method**.
- [ ] Đã phân biệt **company code nguồn** với **consolidation unit** và kiểm tra quan hệ mapping.
- [ ] Mỗi unit có **nguồn dữ liệu chuẩn**: S/4HANA release, ERP ngoài, GRDC/upload hoặc dữ liệu bổ sung được chỉ rõ.
- [ ] Trial balance của mỗi unit cân theo local currency và được đối chiếu với tổng dữ liệu đã nhận.
- [ ] G/L → FS item mapping có xác nhận; không có số dư cần báo cáo bị bỏ sót hoặc map đúp.
- [ ] Trường **partner consolidation unit** và **subitem/movement** đủ cho các nhiệm vụ hợp nhất tương ứng.
- [ ] Không dùng tỷ lệ sở hữu để tự cắt số liệu của đơn vị đang full consolidated; dữ liệu NCI/đầu tư có nguồn riêng.
- [ ] Currency translation dùng **quy tắc theo FS item, rate type và thời kỳ**, không giả định một tỷ giá áp toàn bảng.
- [ ] Có cách phân biệt **nguồn local FI, group adjustments, translation, eliminations và consolidated results**.
- [ ] Các lần upload/release, dữ liệu sửa lại và chứng từ đảo được kiểm soát để không phát sinh trùng.
- [ ] Data Monitor và Consolidation Monitor có trạng thái/bằng chứng kiểm thử; reviewer và chủ dữ liệu đã ký xác nhận.

**Điểm cốt lõi:** xác định phạm vi SAP S/4HANA Group Reporting phải bắt đầu từ **“ai được hợp nhất, theo phương pháp nào, trong kỳ/version nào”**, rồi mới đến **“mỗi đơn vị lấy số liệu ở đâu, mapping ra FS items như thế nào và kiểm chứng bằng chứng từ nào”**. Dữ liệu từng đơn vị chỉ sẵn sàng cho hợp nhất khi **đúng đối tượng, đúng nguồn, đúng kỳ, đúng đồng tiền, đủ breakdown và truy vết được mọi khoản chênh**. Việc thu thập đủ dữ liệu là điều kiện cần; kiểm tra translation, loại trừ và đầu tư/vốn chủ là những bước tiếp theo để hình thành báo cáo tập đoàn tin cậy.
