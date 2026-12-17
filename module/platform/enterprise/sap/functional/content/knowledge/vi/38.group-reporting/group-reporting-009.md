# Theo dõi bút toán loại trừ và phân biệt điều chỉnh tập đoàn với điều chỉnh tại đơn vị

## 1. Bối cảnh và mục tiêu học tập

Một công ty mẹ lập báo cáo hợp nhất từ nhiều pháp nhân. Khi công ty A bán hàng cho công ty B cùng tập đoàn, **A vẫn có doanh thu và khoản phải thu trên báo cáo riêng**, còn **B vẫn có khoản phải trả và hàng mua**. Nhưng dưới góc nhìn tập đoàn, giao dịch nội bộ này không tạo doanh thu từ khách hàng bên ngoài. Khi hợp nhất, cần **loại trừ giao dịch nội bộ** và xử lý phần **lợi nhuận chưa thực hiện** trong hàng tồn kho cuối kỳ nếu còn.

Một khó khăn thường gặp trong dự án SAP là nhìn thấy một bút toán ở **SAP S/4HANA Finance** hoặc trong **SAP S/4HANA for Group Reporting** nhưng không biết đó là:

- **Điều chỉnh sổ riêng của đơn vị:** thay đổi sổ FI được pháp nhân sử dụng để lập báo cáo riêng.
- **Điều chỉnh tại cấp dữ liệu đơn vị trong Group Reporting:** thuộc dữ liệu hợp nhất của một consolidation unit nhưng **không nhất thiết ghi ngược vào sổ FI pháp nhân**.
- **Bút toán loại trừ/điều chỉnh hợp nhất:** chỉ phục vụ báo cáo ở phạm vi consolidation group, ví dụ loại trừ AR/AP, doanh thu nội bộ, lợi nhuận chưa thực hiện, vốn đầu tư hay xử lý chênh lệch theo nguyên tắc tập đoàn.

Đây là bài học của chương **Báo cáo tập đoàn** thuộc **SAP_FUNCTIONAL**. Người học cần cấu hình và kiểm chứng dữ liệu tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trong Group Reporting, khả năng truy ngược từ **báo cáo hợp nhất → bút toán hợp nhất → dữ liệu đơn vị → giao dịch SD/MM/FI gốc** là cơ sở để giải thích và kiểm toán kết quả.

Sau bài này, người học có thể:

1. Phân biệt rõ **local FI adjustment**, **group-only unit adjustment** và **consolidation elimination**.
2. Hiểu vai trò của **consolidation unit**, **consolidation group**, **FS item**, **partner unit**, **posting level**, **version**, **fiscal period** và **group currency**.
3. Truy vết bút toán qua **Data Monitor**, **Consolidation Monitor**, group journal và báo cáo kết quả hợp nhất.
4. Giải thích bút toán loại trừ công nợ, doanh thu nội bộ và lợi nhuận chưa thực hiện bằng ví dụ số liệu.
5. Chẩn đoán chênh lệch giữa dữ liệu đơn vị và tập đoàn mà không tạo điều chỉnh trùng hoặc sửa sai tầng hạch toán.

> **Nguyên tắc:** Bút toán loại trừ đúng sẽ làm thay đổi **báo cáo hợp nhất theo phạm vi**, nhưng thường **không thay đổi số dư phải thu, phải trả, doanh thu hay tồn kho trên sổ riêng hợp pháp của hai pháp nhân**. Điều chỉnh tại consolidation unit trong Group Reporting cũng không đồng nghĩa đã sửa được dữ liệu FI của company code.

## 2. Cấu trúc dữ liệu: ba tầng phải đối chiếu

| Tầng dữ liệu | Nội dung | Ví dụ | Ai chịu trách nhiệm chính |
|---|---|---|---|
| **Sổ đơn vị (local/accounting ledger)** | Accounting documents và số dư theo company code, ledger, currency, fiscal period; thường nằm trong Universal Journal của S/4HANA | A có phải thu B 120 triệu VND | Kế toán pháp nhân và nhóm FI |
| **Dữ liệu báo cáo của consolidation unit** | Số liệu từ FI được release hoặc từ nguồn ngoài được thu thập, map vào **FS items** và các chiều Group Reporting | CU-A báo cáo FS item trade receivables, partner CU-B, 120 triệu | Local reporting owner, nhóm consolidation data |
| **Bút toán/điều chỉnh hợp nhất** | Chuẩn hóa theo chính sách nhóm, loại trừ nội bộ, hợp nhất vốn và các điều chỉnh khác trong group data | Nợ nội bộ phải trả 120 triệu; Có nội bộ phải thu 120 triệu | Group Accounting / Consolidation |

Trong SAP S/4HANA for Group Reporting, dữ liệu hợp nhất và các bút toán liên quan thường được lưu ở **consolidation journal**, ví dụ **ACDOCU**. Dữ liệu FI từ Universal Journal (**ACDOCA**) có thể được đưa sang Group Reporting theo quy trình *release universal journal*, nhưng Group Reporting cũng có thể nhận dữ liệu từ nguồn khác hoặc các ứng dụng thu thập dữ liệu, tùy kiến trúc. Vì vậy:

- **Một dòng group journal không phải bằng chứng có FI accounting document tương ứng trong company code.**
- **Một dòng dữ liệu báo cáo của consolidation unit có thể xuất phát từ FI hoặc dữ liệu tải vào**, cần kiểm tra provenance của từng trường hợp.
- **Một bút toán hợp nhất có thể tác động lên báo cáo của một consolidation group hoặc scope cụ thể**, nhưng không đồng nghĩa tác động đến mọi subgroup hay báo cáo riêng.

### 2.1. Đường đi dữ liệu tổng quan

~~~mermaid
flowchart TD
    A["Giao dịch gốc SD / MM / PP / FI tại company code"] --> B["Local accounting document và báo cáo riêng"]
    B --> C["Release/collect dữ liệu vào consolidation unit"]
    X["Nguồn dữ liệu đơn vị ngoài SAP / data collection"] --> C
    C --> D["Map FS items, partner unit, currency, scope"]
    D --> E["Data Monitor: kiểm soát dữ liệu, xác minh, standardization khi cấu hình"]
    E --> F["Reported data và group-only unit adjustments"]
    F --> G["Consolidation Monitor: tasks hợp nhất"]
    G --> H["Loại trừ công nợ, doanh thu, lợi nhuận nội bộ"]
    G --> I["Các điều chỉnh hợp nhất khác"]
    H --> J["Consolidation journal / Group Reporting"]
    I --> J
    J --> K["Báo cáo tập đoàn theo group, version, period, currency"]
    K --> L["Drill-down tới group journal, dữ liệu đơn vị và chứng từ nguồn"]
~~~

Các task và thứ tự cụ thể tùy **SAP release, consolidation methods, task groups và configuration**. Data Monitor và Consolidation Monitor là khái niệm vận hành quen thuộc; giao diện và ứng dụng Fiori được dùng cần xác minh trên hệ thống đang triển khai.

## 3. Phân biệt ba loại điều chỉnh quan trọng nhất

### 3.1. Điều chỉnh trên sổ riêng (local FI adjustment)

**Mục đích:** sửa sai hoặc ghi nhận nghiệp vụ cần phản ánh trong sổ kế toán pháp nhân theo chính sách và kỳ kế toán áp dụng.

Ví dụ company code **A001** đã xuất hóa đơn đúng nhưng ghi thiếu khoản phải thu **4.000.000 VND** trên sổ FI. Nếu hóa đơn hoặc chứng từ nguồn chưa được hạch toán đầy đủ, đội phụ trách nghiệp vụ cần xác định cách sửa **tại hệ thống/chứng từ nguồn hợp lệ**, có phê duyệt, reference và posting period phù hợp. Sau đó chạy quy trình **release/thu thập dữ liệu** vào consolidation unit lần nữa theo cơ chế được hỗ trợ.

**Tác động:** thay đổi sổ pháp nhân và, sau khi đồng bộ, có thể thay đổi báo cáo hợp nhất. Bút toán FI sẽ có company code, ledger, FI document, posting date, G/L account, debit/credit và audit trail riêng.

**Không nên:** chỉ tạo group-only journal để che một lỗi kế toán pháp nhân đáng lẽ phải được sửa tại nguồn, rồi coi đó là đã sửa sổ riêng.

### 3.2. Điều chỉnh cấp đơn vị **trong Group Reporting**

**Mục đích:** điều chỉnh số liệu *được dùng để hợp nhất* tại một consolidation unit, chẳng hạn chuẩn hóa khác biệt chính sách kế toán tập đoàn hoặc bù dữ liệu tạm thời theo quy trình được duyệt.

Ví dụ CU-A lập báo cáo riêng theo chính sách local, còn tập đoàn yêu cầu một điều chỉnh phân loại **12.000.000 VND** từ chi phí sang tài sản theo **chính sách hợp nhất giả định đã được Finance phê duyệt**. Nhóm consolidation ghi group-only adjustment tại CU-A (Nợ FS item tài sản 12 triệu, Có FS item chi phí 12 triệu). Điều chỉnh này **không tự tạo asset master, FI journal hoặc thay đổi sổ local ở A001**.

**Tác động:** thay đổi dữ liệu đầu vào báo cáo tập đoàn của CU-A theo version, period, posting level và scope liên quan. Cần theo dõi thời hạn áp dụng, bút toán đảo và kỳ sau, tránh vừa điều chỉnh group-only vừa để sổ local tự cập nhật sau đó mà không xử lý phần trùng.

Một điều chỉnh nằm trên **một consolidation unit** vẫn có thể là **group-only**. Tên consolidation unit chỉ cho biết dimension phân bổ số liệu, **không chứng minh** bút toán đã đi vào sổ FI của pháp nhân.

### 3.3. Bút toán loại trừ và điều chỉnh **tại consolidation group**

**Mục đích:** loại các giao dịch, số dư hoặc kết quả không thể xem là phát sinh với bên ngoài khi báo cáo tập đoàn như một thực thể kinh tế.

Ví dụ CU-A có **phải thu nội bộ 120 triệu** đối với CU-B; CU-B có **phải trả nội bộ 120 triệu** đối với CU-A. Khi hợp nhất A và B trong cùng scope, có thể cần bút toán **Nợ phải trả nội bộ 120 triệu / Có phải thu nội bộ 120 triệu**, với các FS item và partner unit thích hợp. Sổ riêng của A và B **vẫn có công nợ nội bộ để thanh toán**, không được xóa bằng bút toán FI chỉ vì group đã loại trừ.

Một nhóm hợp nhất có thể đồng thời cần loại trừ **revenue/cost**, **lãi nội bộ trong tồn kho**, **đầu tư vào công ty con/vốn chủ**, **cổ tức nội bộ** và các khoản hợp nhất khác. Từng loại có nguyên tắc, phạm vi, nguồn dữ liệu và đối tượng được duyệt riêng; không coi một bút toán Nợ/Có chung là lời giải cho mọi nghiệp vụ.

### 3.4. Bảng quyết định nhanh

| Câu hỏi | Sửa tại local FI | Group-only unit adjustment | Group elimination |
|---|---|---|---|
| Sổ riêng có sai về nghiệp vụ/ghi nhận thuộc trách nhiệm pháp nhân? | **Thường cần xem xét** | Chỉ là phương án tạm thời nếu policy cho phép | Không phải cơ chế sửa nguồn |
| Chính sách tập đoàn khác chính sách báo cáo riêng đã được duyệt? | Không nhất thiết | **Phù hợp** khi cần standardize group view | Có thể cần thêm nếu liên quan các giao dịch nội bộ |
| Hai công ty trong group có AR/AP đối ứng hợp lệ? | Không xóa AR/AP vì hợp nhất | Không phải lựa chọn mặc định | **Loại trừ ở hợp nhất** |
| Mục tiêu là làm biến mất revenue bán nội bộ trên group P&L? | Revenue local vẫn hợp lệ | Không thay thế quy tắc elimination | **Có, khi đủ điều kiện và dữ liệu** |
| Bút toán xuất hiện trong FI accounting document của company code? | **Có**, khi FI đã post | **Không mặc định** | **Không mặc định** |
| Cần lưu company code hay consolidation unit/group? | Company code / ledger / FI doc | Consolidation unit / group version / posting level | Consolidation group scope, units/partner, task/rule |

**Lưu ý về ngoại lệ:** Trong một số thiết kế, doanh nghiệp có thể thực hiện điều chỉnh tập đoàn qua ledger hoặc quy trình tích hợp khác ở FI. Vì vậy phải kết luận theo **nơi thật sự post, chứng từ nào được tạo và báo cáo nào bị ảnh hưởng**, không chỉ dựa vào tên nghiệp vụ người dùng gọi.

## 4. Các chiều dữ liệu quyết định ý nghĩa một group journal

| Chiều | Ý nghĩa và kiểm soát |
|---|---|
| **Consolidation unit (CU)** | Đơn vị được hợp nhất; phải map đúng company code hoặc nguồn báo cáo, và xác định hiệu lực tham gia group |
| **Consolidation group** | Phạm vi các CUs được hợp nhất; một CU có thể tham gia nhiều cấu trúc nhóm tùy hiệu lực và phương pháp |
| **Version** | Bộ dữ liệu/kịch bản hợp nhất: actual, planning, simulation hoặc bản phân nhánh được cấu hình; không gộp số từ hai version |
| **Fiscal year / period** | Kỳ đang hợp nhất; bút toán kỳ trước, kỳ chuyển tiếp, kỳ đảo và thời điểm cuối tháng phải được phân biệt |
| **FS item (Financial Statement item)** | Khoản mục báo cáo hợp nhất mà G/L account được map vào; khác với số hiệu G/L local |
| **Partner unit / trading partner** | Đối tác nội bộ trong tập đoàn; cần đúng để matching pairwise eliminations |
| **Posting level / document type** | Phân biệt nguồn reported data, nhóm điều chỉnh và bút toán hợp nhất theo cấu hình, phục vụ filter và audit trail |
| **Currency** | Local currency, group currency, các currency types và tỷ giá dùng để dịch chuyển; không tự cộng các số khác đồng tiền |
| **Consolidation method / ownership** | Phương pháp hợp nhất, tỷ lệ sở hữu/kiểm soát và ngày hiệu lực của các đơn vị; chi phối cách xử lý vốn và lợi ích thiểu số |
| **Additional breakdown dimensions** | Profit center, segment, functional area, movement type/subitem, transaction type hoặc dimension khác theo thiết kế group |
| **Posting origin / task / reference** | Bút toán từ release data, data collection, manual group journal, automatic elimination, reclassification hay consolidation of investments |

**Posting level** là chiều đặc biệt hữu ích khi truy vết nguồn dữ liệu: nó cho phép phân loại những dòng **reported data**, **standardization/group adjustments** và **consolidation/elimination entries** theo mô hình của hệ thống. Nhưng **ý nghĩa cụ thể của từng mã posting level, task type và thứ tự xử lý** phụ thuộc SAP release và configuration; không gán một danh sách mã số cứng cho tất cả dự án mà chưa đối chiếu tài liệu thiết kế thực tế.

### 4.1. Tại sao cùng số tiền nhưng báo cáo khác nhau?

Một số tiền **120 triệu VND** có thể tồn tại trong:

1. Tài khoản AR của company code A, chưa được khớp với AP B.
2. FS item của consolidation unit A sau **release data**.
3. Một dòng bút toán loại trừ **Có AR** tại group AB.
4. Báo cáo hợp nhất của group AB hiển thị **số dư AR nội bộ còn lại bằng 0** nếu dữ liệu và elimination đầy đủ.

Không nên cộng “120 local + 120 reported + 120 elimination” thành **360 triệu**; đó là **các tầng thể hiện, không phải ba tài sản độc lập**. Muốn tính số dư group, chọn đúng **các posting levels/flows cấu thành báo cáo** và **dấu Nợ/Có** theo mapping FS item.

## 5. Hai màn hình vận hành cần phân biệt: Data Monitor và Consolidation Monitor

### 5.1. Data Monitor

Thường liên quan đến quy trình đưa dữ liệu đơn vị vào consolidation và chuẩn bị dữ liệu trước hợp nhất, chẳng hạn:

- **Release/collect data** từ company codes hoặc nguồn ngoài; xác nhận rằng consolidation units đã có dữ liệu đúng kỳ/version.
- **Validation** cho reported data: balance, FS items, required partner information và các breakdown dữ liệu.
- **Standardization / reclassification / currency translation** theo task configuration và thứ tự đã thiết kế, nếu chức năng tương ứng được đặt trong Data Monitor.
- Kiểm tra trạng thái task, log, dữ liệu thiếu và hồ sơ phê duyệt trước khi khóa dữ liệu đầu vào.

Việc task nào thuộc Data Monitor phụ thuộc cấu hình. Không mặc định Data Monitor chỉ là nút upload dữ liệu và cũng không mặc định mọi bước currency translation đều có vị trí/thiết lập giống nhau ở các release.

### 5.2. Consolidation Monitor

Thường liên quan đến các tác vụ hợp nhất như:

- **Intercompany reconciliation/matching** theo partner unit và FS item.
- **Elimination of interunit receivables/payables**, **revenue/expense** theo loại giao dịch.
- **Elimination of intercompany profit in inventory/assets**, nếu doanh nghiệp sử dụng và dữ liệu đủ chi tiết.
- **Consolidation of investments**, goodwill/non-controlling interest hoặc các xử lý ownership theo cấu hình.
- **Validation** số liệu sau consolidation và theo dõi kết quả tasks tại group, period, version.

Không được coi trạng thái một task **Completed** là bằng chứng mọi số đã đúng: task có thể hoàn tất kỹ thuật nhưng loại trừ thiếu do partner unit rỗng, dữ liệu sai dimension, giao dịch không đi vào rule hoặc có khác biệt chưa được giải thích. Phải xem **task log, group journals phát sinh và số dư sau xử lý**.

### 5.3. Theo dõi bút toán qua vòng đời

~~~mermaid
flowchart LR
    A["Local FI đã chốt kỳ"] --> B["Release / data collection"]
    B --> C["Validation reported data"]
    C --> D["Intercompany matching: pair A–B"]
    D --> E{"Dữ liệu đủ và chính sách khớp?"}
    E -->|Không| F["Issue log: đối soát source, currency, partner, cut-off"]
    F --> D
    E -->|Có| G["Run elimination / post group journal"]
    G --> H["Kiểm tra journal number, FS item, CU, partner, amount, posting level"]
    H --> I["Đối chiếu group balances và report"]
    I --> J{"Có khác biệt hoặc thay đổi source?"}
    J -->|Có| K["Đánh giá reversal/reset/reprocess theo quy trình"]
    K --> G
    J -->|Không| L["Review, approval, freeze & audit package"]
~~~

## 6. Bút toán loại trừ công nợ nội bộ: chứng từ và đối ứng

### 6.1. Ví dụ AR/AP cân bằng

Giả sử **company A** và **company B** thuộc cùng phạm vi hợp nhất, cùng kỳ, đều dùng số tiền **VND** được chuẩn hóa cho ví dụ:

| Đơn vị | Sổ riêng trước hợp nhất | Số tiền (VND) |
|---|---|---:|
| A | Phải thu từ B (AR, partner B) | Nợ **120.000.000** |
| B | Phải trả A (AP, partner A) | Có **120.000.000** |

Bút toán **loại trừ group** minh họa:

| Dòng group journal | Nợ (VND) | Có (VND) | Ý nghĩa |
|---|---:|---:|---|
| FS item **Intercompany AP** | **120.000.000** | — | Giảm số dư phải trả nội bộ ở báo cáo group |
| FS item **Intercompany AR** | — | **120.000.000** | Giảm số dư phải thu nội bộ ở báo cáo group |
| **Tổng** | **120.000.000** | **120.000.000** | Journal cân bằng |

Sau loại trừ đúng phạm vi, **AR/AP nội bộ còn 0 trên group view** của cặp A–B, trong khi **A còn khoản phải thu và B còn khoản phải trả trên sổ riêng** cho tới khi thanh toán/clearing hoặc giao dịch khác hợp lệ. Hệ thống có thể tạo **nhiều dòng** theo FS item, CU, partner và các chiều bổ sung; bảng là cách nhìn kinh tế rút gọn, **không định nghĩa bắt buộc mọi trường trong group journal thực tế**.

### 6.2. Ví dụ AR 120 nhưng AP 118

Giả sử A báo cáo AR 120 triệu, B báo cáo AP 118 triệu trong **cùng group currency** tại cutoff. **Chênh lệch matching = 2 triệu**. Không được:

- Tạo ngay một group journal Có AR 120 và Nợ AP 120 khi số liệu AP gốc chỉ 118, rồi coi như B đã ghi nhận nợ 120.
- Sửa AP local B hoặc AR local A bằng số chênh tùy ý khi chưa xem nguyên nhân.
- Dùng một tài khoản “khác” để bù 2 triệu mà không lưu logic nghiệp vụ và phê duyệt.

Thay vào đó, đối chiếu:

1. Hai bên có cùng **invoice/credit memo/reference**, ngày hạch toán và kỳ không?
2. Hai bên có đúng **trading partner/consolidation unit** hay nhầm partner?
3. Có **invoice in transit, hàng đang chuyển, debit/credit memo chưa ghi, thuế không đối xứng hoặc khác tỷ giá** hay không?
4. Hai phía được dịch chuyển theo **cùng phương pháp group currency**, có sai khác do translation/rounding không?
5. Chênh lệch thuộc **local error**, **standardization/group-only adjustment** hay **mismatch hợp lệ cần được xử lý theo policy**?

Chỉ sau khi phân loại mới áp dụng **tolerance, matching rule, adjustment rule hoặc manual group journal** được phê duyệt. Một tác vụ pairwise elimination tự động có thể xử lý một phần và để lại difference; phải xem **kết quả thực tế, task log và uneliminated balance**, không giả định toàn bộ đã được giải quyết.

## 7. Loại trừ doanh thu và lợi nhuận chưa thực hiện: ví dụ xuyên suốt

Để thấy rõ khác biệt giữa **báo cáo riêng** và **báo cáo tập đoàn**, xét một mô hình số liệu độc lập với mục 6. Hai công ty con **A và B** được hợp nhất toàn bộ, không có non-controlling interest trong ví dụ; tất cả số tiền là **triệu VND**, cùng kỳ và cùng chính sách giá vốn. Giả định bỏ qua thuế, chênh lệch tỷ giá, các chi phí khác, điều chỉnh hàng trả, giảm giá và mọi giao dịch không nêu.

### 7.1. Dữ kiện nghiệp vụ

1. A sản xuất **100 đơn vị** hàng, **giá vốn 140 triệu** rồi bán toàn bộ cho B với giá nội bộ **200 triệu**.
2. B mua vào ghi nhận hàng tồn **200 triệu**, sau đó bán **70% hàng** cho khách ngoài tập đoàn với **doanh thu 210 triệu**; giá vốn theo sổ B cho lượng bán ra là **140 triệu** (70% × 200).
3. **30% hàng còn lại** ở B chưa bán ra ngoài group tại cuối kỳ. Giá trị ghi sổ của B là **60 triệu** (30% × 200).
4. Giao dịch mua bán nội bộ đã thanh toán **80 triệu**, nên số dư **A phải thu B = 120 triệu**, **B phải trả A = 120 triệu** tại cutoff.
5. Các giao dịch được đánh dấu đúng **partner unit**, dữ liệu A/B đã được release và map FS items, mọi bước hợp nhất chạy theo phạm vi và version phù hợp.

**Cần phân biệt:** 200 triệu doanh thu A là **doanh thu hợp lệ trên sổ riêng A**, 210 triệu doanh thu B từ khách bên ngoài là **doanh thu với bên thứ ba**. Chỉ doanh thu bán cho bên ngoài mới được giữ ở kết quả group sau loại trừ nội bộ.

### 7.2. Kết quả riêng trước hợp nhất

| Chỉ tiêu (triệu VND) | Công ty A | Công ty B | Cộng hai báo cáo riêng |
|---|---:|---:|---:|
| Doanh thu | 200 | 210 | **410** |
| Giá vốn | 140 | 140 | **280** |
| Lãi gộp | 60 | 70 | **130** |
| Hàng tồn cuối kỳ liên quan giao dịch | 0 | 60 | **60** |
| AR nội bộ / AP nội bộ liên quan | AR 120 | AP 120 | **120 từng phía** |

Số tiền 410 triệu doanh thu và 130 triệu lãi gộp khi **cộng thẳng** hai báo cáo là số trước loại trừ. Nó chứa **doanh thu nội bộ A→B** và **18 triệu lợi nhuận chưa thực hiện** trong hàng tồn cuối kỳ ở B.

### 7.3. Tính lãi nội bộ chưa thực hiện

~~~text
Doanh thu nội bộ A bán cho B                 = 200 triệu
Giá vốn A của hàng bán nội bộ                = 140 triệu
Lãi nội bộ trên toàn bộ 100 đơn vị            =  60 triệu
Tỷ lệ hàng còn tồn trong group ở B            = 30%
Lãi nội bộ chưa thực hiện trong hàng tồn      = 60 x 30%
                                             = 18 triệu

Giá trị tồn trên sổ B                         = 60 triệu
Giá trị tồn theo chi phí của group            = 60 - 18
                                             = 42 triệu
                                             = 140 x 30%
~~~

Không dùng **30% × giá vốn của B = 42** làm lãi nội bộ: **42 là giá trị tồn đúng theo chi phí tập đoàn**; phần cần điều chỉnh **18** mới là lợi nhuận chưa thực hiện. Khi dữ liệu phức tạp hơn, phương pháp xác định tỷ lệ tồn, lãi nội bộ, theo batch/SKU và nguồn hàng phải theo chính sách hợp nhất đã duyệt, không mặc định có đủ dữ liệu từ một FS item tổng.

### 7.4. Các bút toán loại trừ ở group

| Group journal minh họa | Nợ (triệu VND) | Có (triệu VND) | Mục đích |
|---|---:|---:|---|
| **E1:** Intercompany AP | 120 | — | Loại trừ khoản phải trả B đối với A |
| **E1:** Intercompany AR | — | 120 | Loại trừ khoản phải thu A đối với B |
| **E2:** Intercompany revenue | 200 | — | Xóa doanh thu giao dịch nội bộ A→B trên group |
| **E2:** Cost of sales | — | 200 | Đối ứng loại trừ doanh thu nội bộ trong mô hình giả định |
| **E3:** Cost of sales | 18 | — | Ghi tăng COGS group để triệt tiêu lãi chưa thực hiện |
| **E3:** Inventory | — | 18 | Giảm tồn kho group từ giá nội bộ về chi phí tập đoàn |

E1, E2 và E3 là **ba cặp bút toán riêng**, mỗi cặp có tổng Nợ = tổng Có. Trong SAP thực tế, rule, FS item, partner, posting level, document type, số dòng và cách hạch toán có thể khác theo **thiết kế elimination và group accounting policy**. Bảng minh họa logic kế toán, **không phải định nghĩa chuẩn cứng cho mọi cấu hình SAP**.

### 7.5. Báo cáo group sau loại trừ

| Chỉ tiêu (triệu VND) | Tổng hai đơn vị | E2: loại trừ nội bộ | E3: lãi chưa thực hiện | Group sau điều chỉnh |
|---|---:|---:|---:|---:|
| Doanh thu | 410 | −200 | 0 | **210** |
| Giá vốn | 280 | −200 | +18 | **98** |
| Lãi gộp | 130 | 0 | −18 | **112** |
| Hàng tồn liên quan | 60 | 0 | −18 | **42** |

Kiểm tra độc lập bằng **logic tập đoàn**: 70% của 100 đơn vị đã bán cho khách ngoài group; chi phí thực của tập đoàn cho phần bán ra = **140 × 70% = 98 triệu**, doanh thu đối ngoại **210 triệu**, lãi gộp **210 − 98 = 112 triệu**; 30% chưa bán còn **140 × 30% = 42 triệu** trong inventory. Điều này khớp với số liệu hợp nhất sau E2/E3.

**Chỉ E1 loại trừ AR/AP**, không làm giảm revenue hoặc inventory. **Chỉ E2 loại trừ doanh thu/cost**, chưa xử lý phần lãi chưa thực hiện còn tồn kho. **E3** thực hiện phần điều chỉnh cuối kỳ còn lại. Không gộp ba vấn đề và cho rằng một journal loại trừ công nợ đã hoàn tất loại trừ lợi nhuận.

### 7.6. Sổ riêng vẫn giữ nguyên những gì?

Sau khi tạo group journals ở E1/E2/E3 đúng quy trình:

- **A vẫn có doanh thu 200 triệu** và **AR 120 triệu** từ B trên sổ riêng; A/B xử lý thanh toán theo FI/AP/AR hợp lệ.
- **B vẫn có tồn kho 60 triệu** theo giá mua nội bộ và **AP 120 triệu** trên sổ riêng, trừ khi có một giao dịch local riêng thực sự phát sinh.
- **Group** nhìn thấy doanh thu bên ngoài **210 triệu**, giá vốn **98 triệu**, tồn kho liên quan **42 triệu** và AR/AP nội bộ được loại trừ.

Nếu một user báo rằng “bút toán E3 chưa giảm giá trị inventory trong MMBE của B”, đó **không mặc định là lỗi**: MMBE phản ánh tồn kho/định giá sổ đơn vị, còn E3 là điều chỉnh trong dữ liệu hợp nhất. Muốn kết luận, truy nơi post và báo cáo đang xem.

## 8. Phân biệt nguồn sai lệch và chọn đúng tầng sửa

| Hiện tượng | Câu hỏi đầu tiên | Tầng xử lý ưu tiên |
|---|---|---|
| Công ty A ghi sai hóa đơn hoặc thiếu chứng từ khách hàng | Có phải sổ FI của A sai cần chỉnh theo chính sách local? | **Chứng từ nguồn / local FI**, sau đó release lại dữ liệu |
| Báo cáo riêng đúng, nhưng chưa map G/L vào FS item group | Mapping có sai ở consolidation unit/FS item? | **Master/mapping Group Reporting**, reprocess có kiểm soát |
| Báo cáo local đúng nhưng group yêu cầu tái phân loại theo chính sách kế toán chung | Chính sách nhóm khác và đã được duyệt? | **Group-only unit standardization adjustment** |
| AR A = 120, AP B = 118 | Khác ngày, currency, invoice, partner hay dữ liệu release? | **IC reconciliation** trước; sau đó điều chỉnh đúng nguồn/tầng |
| AR/AP pair khớp nhưng báo cáo group vẫn còn số dư | Elimination rule/task chưa chạy, sai FS item/partner/scope? | **Consolidation configuration & task** |
| Doanh thu nội bộ đã hết nhưng inventory vẫn có lãi nội bộ | Dữ liệu inventory/profit margin và elimination of unrealized profit đã đủ? | **Group elimination** chuyên biệt cho lãi chưa thực hiện |
| Mọi journal hợp lệ nhưng bị tính trùng kỳ sau | Reversal/reprocess hoặc journal duplicate? | **Group journal lifecycle**, không tạo thêm một bút toán để che |
| Report một subgroup không thấy elimination có ở group cha | Bút toán được post cho group/structure nào? | **Consolidation group scope, version, hierarchy** |

Một **group-only journal tạm thời** có thể giúp nhóm đáp ứng kỳ close khi dữ liệu nguồn chưa sửa kịp, nhưng phải kèm: **lý do ngoại lệ, owner, kỳ hết hiệu lực, phương án chỉnh source và kế hoạch đảo/đối ứng**, tránh kỳ sau vừa sửa local vừa tiếp tục giữ journal nhóm.

## 9. Các bước theo dõi group journal trong SAP

### Bước 1. Cố định phạm vi điều tra

Lập khóa đối chiếu:

~~~text
Consolidation group + Version + Fiscal year/period
    + Group currency / currency type
    + Consolidation unit / partner unit
    + FS item / subitem hoặc breakdown dimensions
    + Posting level / document type / source task
~~~

Không so **report tháng 12 group G1** với **report tháng 11 group G2**, hoặc lấy số liệu local currency của A cộng với group currency của B. Với acquisition/disposal, cần xét **thời điểm CU tham gia consolidation group** và phương pháp hợp nhất.

### Bước 2. Kiểm tra dữ liệu nguồn tại đơn vị

Trên FI hoặc nguồn báo cáo của A/B, truy **accounting documents** và công nợ đối ứng theo **trading partner**, company code, ledger, posting date, document currency và invoice reference. Xác minh việc mapping G/L sang FS item, đúng partner unit và các trường cần cho matching.

Nếu dùng FI nguồn từ Universal Journal, kiểm tra cơ chế release từ FI; nếu dữ liệu đến từ **SAP Group Reporting Data Collection** hoặc file của đơn vị ngoài SAP, xác nhận bản tải, kỳ và phê duyệt. Trong hệ thống SAP S/4HANA, dữ liệu local và group có thể được truy từ ứng dụng khác nhau; không chỉ dựa vào một số chứng từ FI để chứng minh mọi dữ liệu group đều đúng.

### Bước 3. Xem Data Monitor và validation

Kiểm tra task status, log, validation, tỷ giá và standardization theo luồng đã cấu hình. Với dữ liệu thiếu partner hoặc FS item sai, phải sửa mapping/master data và reprocess phù hợp. Chỉ khi reported data ở đúng version/kỳ mới chạy elimination có ý nghĩa.

### Bước 4. Reconcile intercompany pairs

Tạo bảng theo **pair A–B**, FS items đối ứng, loại transaction, document/invoice reference, amount in group currency, differences và trạng thái. Theo dõi cả số dư **Nợ/Có gộp** lẫn từng transaction. Nếu mismatch, giao owner cho từng đơn vị xác minh; không bù chênh theo số dư tổng account khi chưa biết từng nguồn.

### Bước 5. Chạy hoặc kiểm tra Consolidation Monitor

Kiểm tra task elimination đã thực thi trên **đúng consolidation group, version, period** chưa; task log có thông báo **skipped/missing mapping/partner**, unbalanced document hoặc exception không. Khi task hoàn tất, mở **group journals** đã sinh để đối chiếu từng FS item, CU/partner, posting level, Nợ/Có, value và currency.

Tên ứng dụng cụ thể có thể gồm **Data Monitor**, **Consolidation Monitor**, **Post Group Journal Entries**, **Manage Group Journal Entries** hoặc ứng dụng truy journal tương đương tùy phiên bản, quyền và cấu hình. Không suy rằng người dùng mọi bản SAP đều có cùng t-code hoặc app.

### Bước 6. Đối chiếu report trước và sau elimination

Lập báo cáo theo posting level/task category nếu hệ thống hỗ trợ:

~~~text
Group FS item balance sau consolidation
    = Reported data của các consolidation units
    + Group-only unit adjustments/standardization
    + Elimination journals
    + Các consolidation adjustments hợp lệ khác
~~~

Giữ nguyên **dấu số dư và currency** theo báo cáo nguồn, và không gộp các chiều khác scope. Đối với AR/AP, kiểm tra số dư IC cần loại còn lại; đối với revenue/COGS/inventory, kiểm tra lần lượt doanh thu nội bộ, lãi chưa thực hiện và số tồn cuối kỳ.

### Bước 7. Quản trị sửa, đảo và chạy lại

Nếu local data thay đổi **sau khi đã chạy elimination**, phải đánh giá lại **release/reimport, validation, matching, elimination và báo cáo downstream** theo quy trình có hỗ trợ reset/reprocess. Khi bút toán group manual sai, sửa/đảo theo chức năng và quyền đã cấu hình; **không chỉnh trực tiếp bảng dữ liệu** và không sinh journal ngược chỉ để làm log “mất dấu” bút toán cũ.

Phân biệt:

- **Reversal của local FI document:** diễn ra trong FI, sau đó cần cập nhật group data nếu có ảnh hưởng.
- **Reversal của group-only manual journal:** chỉ tác động dữ liệu hợp nhất liên quan trừ khi có tích hợp đặc biệt.
- **Rerun task automatic elimination:** có thể tái tính toán và ghi nhận lại journal theo quy tắc vận hành; phải tránh double-posting và kiểm tra log.

### Bước 8. Lưu bằng chứng và sign-off

Chốt group report, task logs, group journal IDs, số liệu từng pair, ngoại lệ, người duyệt, kết quả testing và trạng thái kỳ. Nếu còn unmatched differences được phép chuyển kỳ, phải có **đánh giá trọng yếu, chính sách tolerance, owner và kế hoạch xử lý**.

## 10. Mẫu sổ theo dõi bút toán loại trừ (elimination register)

| Trường | Ví dụ minh họa | Công dụng |
|---|---|---|
| **Reconciliation / journal ID** | IC-2026-12-001 | Truy vết duy nhất issue và group journal |
| **Period / version / consolidation group** | 2026/12, ACT, GROUP-AB | Giữ đúng scope |
| **Units / partner units** | CU-A ↔ CU-B | Xác định cặp đối ứng |
| **Category / posting level** | IC AR/AP elimination; theo config | Phân loại bút toán theo nguồn |
| **FS items Nợ/Có** | Intercompany AP / Intercompany AR | Giải thích logic kế toán |
| **Before adjustment** | A AR 120, B AP 120 (triệu VND) | Lấy số liệu reported có bằng chứng |
| **Expected journal** | Nợ AP 120 / Có AR 120 | Kết quả kỳ vọng |
| **Actual group journal** | Số chứng từ, period, group currency, amount | Bằng chứng post thực tế |
| **Remaining difference** | 0 khi khớp | Kiểm chứng không còn IC cần loại |
| **Data origin/reference** | Local FI invoice, release batch, source document | Drill-back tới nguồn |
| **Run/task log** | Task ID, runtime, result, exception | Biết journal sinh tự động hay thủ công |
| **Owner / approval / status** | Group Accounting, Approved/Closed | Kiểm soát trách nhiệm |
| **Reversal/reprocess reference** | Journal reversal ID / rerun ID | Tránh nhân đôi và giữ lịch sử |

Ví dụ dữ liệu **reconciliation register** có thể được lưu trong công cụ điều phối closing của doanh nghiệp; bản thân bảng minh họa **không phải định nghĩa một bảng chuẩn SAP**. Điều quan trọng là mỗi dòng phải nối lại được đến **bút toán Group Reporting thực tế**.

## 11. Những lỗi thường gặp khi kiểm tra elimination

| Triệu chứng | Nguyên nhân có thể | Kiểm tra cụ thể |
|---|---|---|
| Báo cáo hợp nhất vẫn có AR/AP nội bộ dù FI hai bên khớp | Partner unit chưa map, FS items không thuộc rule, task chưa chạy đúng scope | CU–partner mapping, task log, posting level, journal |
| Một bên báo partner A, bên kia để trống | Master trading partner/đối tác chưa truyền sang group data | Dữ liệu gốc, transformation và dòng group journal |
| Group journal đã tạo nhưng report không thay đổi | Khác consolidation group, version, period, currency, status hoặc report filter | Group journal header/line và tham số báo cáo |
| Báo cáo đơn vị vẫn có IC revenue sau consolidation | Elimination chỉ áp cho group, local FI không bị tác động | So local report với group report cùng kỳ |
| Doanh thu nội bộ được loại nhưng hàng tồn quá cao | Chưa tính unrealized profit, thiếu lãi hoặc stock data | IC margin, tồn cuối bên mua, elimination E3 |
| Bút toán loại trừ xuất hiện hai lần | Tạo thủ công chồng với automatic task hoặc rerun không quản trị | Journal origin, task log, cancellation/reversal chain |
| Journal manual tại CU bị cho là sửa local FI | Nhầm group-only adjustment với FI posting | Kiểm tra FI document thực, group journal/ACDOCU, posting level |
| Hai bên chênh nhau sau currency translation | Khác tỷ giá, currency type, rounding hoặc effective date | Report cùng group currency, rate method và source currencies |
| Mismatch phát sinh từ invoice cuối tháng | Khác cutoff, hàng/hoá đơn đang chuyển, thiếu credit memo | Local AP/AR, SD billing, MM invoice, document dates |
| Có số dư ở subgroup nhưng group lớn đã loại | Group hierarchy, elimination scope hoặc rule theo subgroup khác nhau | Group membership, dates, consolidation group của journal |
| Group-only adjustment kỳ trước bị lặp ở kỳ hiện tại | Quy tắc carryforward/reversal không được theo dõi | Journal lifecycle, open issue, kỳ điều chỉnh và reversal |
| Group retained earnings hoặc equity bất thường | Thiếu opening balance, ownership change, consolidation of investments | Consolidation method, movements/subitems, C/I task logs |
| Task có trạng thái “successful” nhưng không ra journal | Không có dữ liệu thuộc rule, filtering, document suppression hoặc cấu hình | Input selection, group currency amounts, application log |
| Lãi nội bộ bị loại sai tỷ lệ | Không đúng tồn cuối, cost base, seller/buyer hoặc dòng lợi nhuận | Chi tiết tồn, partner, giá chuyển giao, margin và policy |

Chỉ nên kết luận **“đã loại trừ đủ”** khi bút toán hợp nhất và **số dư sau loại trừ** được đối chiếu với chứng từ nguồn. Không coi việc bấm chạy task hoặc có một journal Nợ/Có cân bằng là đủ bằng chứng về nội dung kinh tế.

## 12. Kiểm soát truy vết và phân quyền trong kỳ khóa sổ

| Kiểm soát | Mục tiêu |
|---|---|
| **Phân tách người lập / người duyệt** | Bút toán manual group-only và local FI adjustments được xem xét độc lập |
| **Document reference bắt buộc** | Group journal gắn được với source invoice, PO, billing, CU pair, reason code hoặc policy |
| **Version / period / group lock** | Không sửa dữ liệu ngoài phạm vi được phép khi đã phê duyệt |
| **Task sequence** | Release/validation → matching → elimination → consolidation validation; giảm lỗi chạy sai thứ tự |
| **Validation balances & partner breakdown** | Phát hiện mất FS item, thiếu partner hoặc unbalanced amounts trước loại trừ |
| **Journal origin và posting level** | Phân biệt dòng nguồn, manual adjustment và elimination tự động |
| **Reversal / rerun control** | Không ghi trùng khi data source được đổi hoặc task chạy lại |
| **Currency/rate reconciliation** | So đúng cùng group currency, effective rate và currency type |
| **Consolidation scope control** | Không loại trừ với partner nằm ngoài group hoặc sai thời điểm ownership |
| **Audit package & sign-off** | Có bằng chứng số liệu trước/sau, log, exception, phê duyệt, người chịu trách nhiệm |

Trong các tập đoàn đa quốc gia, có thể còn **sub-consolidation**, **partial ownership**, **equity method**, **non-controlling interests**, **foreign currency translation adjustments** hoặc yêu cầu **segment reporting**. Những nội dung này làm tăng chiều đối chiếu, nhưng không thay đổi nguyên tắc nền: **bút toán ở đâu, cho scope nào, do rule/policy nào tạo và ảnh hưởng báo cáo nào** phải được xác minh rõ.

## 13. Bài thực hành tự kiểm tra

### Dữ kiện

Tập đoàn **GROUP-X** hợp nhất toàn bộ công ty **CU-M** và **CU-N** trong cùng một kỳ, sử dụng **triệu VND** làm group currency. Các số sau là **ví dụ độc lập** với mục 7, không cộng hai tình huống.

- CU-M bán một lô hàng cho CU-N với **doanh thu nội bộ 150 triệu**, giá vốn tại M **105 triệu**; cả hai đã hạch toán đúng trên sổ riêng.
- CU-N đã bán **60% lô hàng** cho khách ngoài group, tạo **doanh thu bên ngoài 144 triệu** và **COGS trên sổ N là 90 triệu** (60% × 150 triệu).
- **40% lô hàng còn ở kho N**, giá trị tồn trên sổ N **60 triệu**; không có biến động khác, thuế, ngoại tệ, NCI hoặc điều chỉnh giá.
- Cuối kỳ CU-M còn **AR đối với N = 90 triệu** và CU-N còn **AP đối với M = 90 triệu**, đã map đúng partner units và FS items.
- Trong một nghiệp vụ riêng, **CU-M có khoản chi phí thuê văn phòng 3 triệu** bị ghi sai trên FI local của M. Finance xác nhận đây là sai sót sổ riêng cần sửa theo quy trình FI, không phải khác biệt policy group.

### Câu hỏi

1. Tính **lãi nội bộ trên toàn bộ lô**, **lãi nội bộ chưa thực hiện**, **inventory group cuối kỳ** và **group COGS sau điều chỉnh**.
2. Trình bày ba cặp bút toán group minh họa: **AR/AP**, **revenue/COGS nội bộ**, **unrealized profit in inventory**.
3. Tính **group revenue**, **group COGS** và **group gross profit** sau elimination.
4. Khoản chi phí thuê văn phòng 3 triệu ghi sai tại CU-M nên sửa ở tầng nào? Bút toán group-only có làm sổ FI của M tự đúng không?
5. Nêu tối thiểu **sáu dữ liệu/bằng chứng** phải lưu để chứng minh các elimination có thể kiểm toán.

<details>
<summary><strong>Đáp án tự đối chiếu</strong></summary>

**1.** Lãi nội bộ toàn bộ lô = 150 − 105 = **45 triệu**. Lãi nội bộ chưa thực hiện = 45 × 40% = **18 triệu**. Inventory group cuối kỳ = 60 − 18 = **42 triệu**, tương đương 40% × 105. Group COGS sau loại trừ = COGS M 105 + COGS N 90 − 150 + 18 = **63 triệu**; đối chiếu bằng 60% × chi phí gốc nhóm 105 = 63.

**2.** Các group journals **minh họa** (triệu VND):

| Cặp | Nợ | Có | Số tiền |
|---|---|---|---:|
| **E1** | Intercompany AP | Intercompany AR | **90** |
| **E2** | Intercompany revenue | Cost of sales | **150** |
| **E3** | Cost of sales | Inventory | **18** |

Mỗi cặp có Nợ = Có. Phân bổ đúng CU/partner, FS item, posting level và document type theo cấu hình thật.

**3.** Doanh thu cộng trước hợp nhất = 150 + 144 = **294 triệu**; sau loại nội bộ = 294 − 150 = **144 triệu**. COGS cộng trước hợp nhất = 105 + 90 = **195 triệu**; sau E2/E3 = 195 − 150 + 18 = **63 triệu**. **Lãi gộp nhóm = 144 − 63 = 81 triệu**; tồn cuối group 42 triệu. Kiểm tra kinh tế: công ty M tạo hàng chi phí gốc 105, group bán 60% ra ngoài với doanh thu 144.

**4.** Nếu đã xác minh đây là lỗi sổ riêng, phải xử lý bằng **chứng từ FI tại company code nguồn** theo chính sách và phê duyệt, rồi **release/thu thập lại** dữ liệu của CU-M khi cần. Group-only adjustment không tự sửa FI journal của M. Nếu close không cho phép sửa ngay, ngoại lệ tạm thời phải được phê duyệt và có kế hoạch reversal, tránh điều chỉnh trùng kỳ sau.

**5.** Ví dụ: group/version/period/group currency; CU-M/CU-N và partner unit; chứng từ bán A→B trong SD/FI hoặc dữ liệu nguồn; FS items AR/AP, revenue/COGS/inventory; 90 triệu balance từng bên và reference; tính toán cost 105, transfer price 150, tồn 40% và lãi 18; task log và group journal IDs E1/E2/E3; posting levels; báo cáo group trước/sau và evidence approval.

</details>

## 14. Checklist khi bàn giao báo cáo hợp nhất

- [ ] Xác nhận đúng **consolidation group, consolidation units, ownership/method, version, fiscal period, group currency**.
- [ ] Báo cáo riêng được khóa theo kỳ và local FI adjustments đã được xử lý hoặc ghi rõ ngoại lệ.
- [ ] Dữ liệu đã được **release/thu thập**, map **G/L → FS items**, kiểm tra partner unit và breakdown dimensions.
- [ ] Data Monitor validation hoàn tất hoặc còn issues có người xử lý; không coi task status là kết quả đối chiếu.
- [ ] Các cặp IC được đối chiếu theo **CU–partner–FS item–amount–currency–document**, giải thích mismatches.
- [ ] **Elimination journals** được truy theo nguồn tự động/thủ công, posting level, group, period, journal ID và trạng thái.
- [ ] Tách riêng loại trừ **AR/AP**, **revenue/COGS**, **unrealized profits**, và các xử lý ownership nếu có.
- [ ] Có **roll-forward trước/sau** elimination cho FS items trọng yếu; không chỉ xem group total cuối kỳ.
- [ ] **Group-only adjustments** có policy reference, người duyệt và kế hoạch reversal/carryforward theo kỳ.
- [ ] Khi source data thay đổi, đã đánh giá **re-release, rerun, reversal và double-posting** trước khi close.
- [ ] Đã chứng minh bút toán hợp nhất **không bị hiểu nhầm** thành bút toán sửa sổ local FI nếu không có FI document thực.
- [ ] Audit package lưu report, log, journal IDs, supporting documents, calculation, issue register và sign-off.

**Kết luận nghiệp vụ:** Theo dõi bút toán loại trừ trong SAP Group Reporting đòi hỏi phân biệt **nguồn dữ liệu đơn vị**, **điều chỉnh group-only tại consolidation unit** và **bút toán hợp nhất theo consolidation group**. Một giao dịch nội bộ có thể hợp lệ ở sổ riêng nhưng phải được loại khỏi báo cáo tập đoàn; một sai sót sổ local lại cần sửa tại nguồn trước khi tái thu thập dữ liệu. Muốn chứng minh số liệu đúng, người làm SAP Functional phải đối chiếu **chứng từ SD/MM/FI → FS item/partner của CU → group journal theo task và posting level → báo cáo hợp nhất trước/sau**, với phạm vi, kỳ, tiền tệ và phê duyệt nhất quán.
