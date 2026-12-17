# Chọn KPI hoặc báo cáo Fiori và truy từ chỉ tiêu đến chiều phân tích cùng chứng từ nguồn

## 1. Mục tiêu và bối cảnh nghiệp vụ

Một ô KPI trên SAP Fiori có thể hiển thị doanh thu thuần 105 triệu VND, lượng hàng nhận chưa hóa đơn 3 triệu VND hoặc tỷ lệ giao đúng hạn 94%. Nhưng khi ban điều hành hỏi **“Số này tính từ những giao dịch nào?”**, một kết quả tổng hợp chỉ hữu ích nếu chuyên viên nghiệp vụ có thể **phân rã theo chiều phân tích** và **truy đến chứng từ nguồn** làm phát sinh chỉ tiêu.

Bài học thuộc chương **Phân tích và kế hoạch** của phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm không phải trang trí dashboard, mà là **chọn đúng KPI/báo cáo Fiori, xác định đúng ngữ nghĩa số liệu và chứng minh được từ tổng đến từng chứng từ**.

Sau bài này, người học có thể:

1. Phân biệt **KPI tile, analytical list/report, báo cáo đa chiều và danh sách chứng từ giao dịch** để chọn công cụ theo câu hỏi nghiệp vụ.
2. Viết đặc tả chỉ tiêu gồm **measure, công thức, grain, dimensions, filters, nguồn, kỳ, đơn vị, tỷ giá và độ mới dữ liệu**.
3. Tổ chức đường đi **KPI → phân tích theo chiều → dòng chi tiết → chứng từ gốc → bút toán/hệ quả liên phân hệ**.
4. Nhận diện sai lệch do định nghĩa, phép cộng gộp, ngày ghi nhận, loại chứng từ, quyền xem, dữ liệu làm mới hoặc mapping.
5. Kiểm chứng KPI và chức năng điều hướng/drilldown bằng dữ liệu thử có tính toán độc lập.

> **Bối cảnh công nghệ:** SAP S/4HANA có các khả năng embedded analytics và ứng dụng Fiori dựa trên dữ liệu nghiệp vụ, CDS analytical views/queries và các dịch vụ tương ứng. Tên **app, semantic object, navigation target, custom KPI, Manage KPIs and Reports, View Browser/Query Browser** và chức năng drilldown phụ thuộc edition, release, business role và scope đã kích hoạt. Không giả định mọi app hoặc báo cáo xuất hiện ở mọi tenant. Với báo cáo trên SAP Analytics Cloud (SAC) hay kho dữ liệu ngoài, cần kiểm soát thêm luồng dữ liệu và thời điểm đồng bộ.

## 2. Khi nào chọn KPI, khi nào chọn báo cáo?

### 2.1. Mỗi loại phục vụ một câu hỏi khác nhau

| Nhu cầu của người dùng | Hình thức nên tìm trong Fiori hoặc công cụ tương ứng | Kết quả mong đợi |
|---|---|---|
| **“Hiện tại có đang đạt mục tiêu?”** | KPI tile, Smart Business hoặc dashboard tile được cấu hình | Một con số/tỷ lệ có kỳ, mục tiêu/ngưỡng và trạng thái được định nghĩa |
| **“Chỉ tiêu thay đổi như thế nào?”** | Trend/time-series report | Đồ thị theo ngày/tuần/tháng với cùng định nghĩa measure |
| **“Sai lệch nằm ở khách hàng, sản phẩm hay công ty nào?”** | Analytical List Page, multidimensional analytical report, chart/table drilldown | Phân rã measure theo dimensions và filters, có tổng kiểm chứng |
| **“Những dòng nào tạo ra 3 triệu còn mở?”** | Detail line-item list, transactional overview hoặc báo cáo nghiệp vụ chi tiết | Các dòng có số lượng, giá trị, ID chứng từ, trạng thái |
| **“Ai đã post và vì sao khoản này vào G/L?”** | Chức năng hiển thị original document, accounting document, document flow | Chứng từ có nguồn phát sinh, reference, ngày và account assignment |
| **“Cần sửa nghiệp vụ gì?”** | Transactional Fiori app hoặc SAP GUI transaction được cấp quyền | Thao tác nghiệp vụ trên chứng từ đúng quyền, có audit trail |

Một tile không mặc nhiên cho phép mở danh sách chứng từ; **cần kiểm tra navigation được cấu hình**. Một báo cáo chi tiết cũng chưa đủ nếu thiếu bộ lọc kỳ hoặc định nghĩa mẫu số. Vì vậy lựa chọn thường là **một cặp KPI + báo cáo drilldown** phục vụ cùng một quyết định.

### 2.2. Câu hỏi kiểm tra trước khi chọn

1. **Quyết định nào phải đưa ra?** Ví dụ gọi nhà cung cấp bổ sung hóa đơn, ưu tiên xử lý đơn bán trễ, hay kiểm tra chi phí vượt ngân sách.
2. **KPI đo hiện tượng nào?** Ví dụ “giá trị GR chưa được invoice” khác “số dư ròng GR/IR”, “doanh thu đã billing” khác “giá trị sales order”.
3. **Cần thấy đến cấp nào?** Company code, plant, sales org, material, customer, cost center, fiscal period, order, item hoặc accounting line item.
4. **Người xem cần hành động gì?** Mở PO, kiểm tra material document, xem supplier invoice, đọc FI document hay chỉ đánh giá biến động?
5. **Cần số mới đến đâu và ai được phép thấy?** Real-time/near-real-time hay batch; quyền business role và hạn chế dữ liệu nhạy cảm.

**Quy tắc lựa chọn:** Chỉ tiêu để cảnh báo nhanh thường nằm trên KPI; câu hỏi giải thích nguyên nhân cần báo cáo có phân tích dimensions; xác nhận số và trách nhiệm xử lý cần line items và **document references**. Đừng tạo KPI với tên mơ hồ như “Đơn hàng chậm” khi chưa xác định **chậm ở bước nào, tính theo đơn vị gì, so với ngày nào**.

## 3. Kiến trúc truy vết từ Fiori đến dữ liệu nghiệp vụ

~~~mermaid
flowchart TD
    A[Chứng từ gốc: SO, PO, GI/GR, confirmation, invoice] --> B[FI/CO và dòng phát sinh nghiệp vụ]
    A --> C[CDS view / analytical data source / released query theo hệ thống]
    B --> C
    C --> D[Measure, dimensions, filter, calculation, access control]
    D --> E[KPI tile / Fiori analytical report]
    E --> F[Drilldown theo chiều: company, plant, period, partner, material]
    F --> G[Dòng chứng từ, line-item report / navigation]
    G --> H[Original business document và document flow]
    H --> I[Đối soát giá trị, số lượng, ngày, account assignment]
~~~

Một kịch bản có thể đi qua lớp trung gian khác (BW, Datasphere, SAC, external ETL). Khi đó cần ghi **source extraction, thời điểm refresh, mapping, dữ liệu bị loại và quy tắc tổng hợp**. Ngay cả với embedded analytics, một KPI không phải lúc nào cũng cập nhật tức thời: tùy nguồn, tính toán, caching và job, kết quả có thể khác màn hình giao dịch ở một thời điểm ngắn.

### 3.1. Các cấp thông tin không được đồng nhất

| Cấp | Ví dụ | Cảnh báo khi đối soát |
|---|---|---|
| **Master data** | Material MAT-01, supplier SUP-01, cost center CC-100 | Mã đã đổi tên/nhóm sau ngày giao dịch; phân loại hiện tại không đồng nghĩa lịch sử |
| **Operational document** | PO item, goods receipt, delivery, production order | Một business object có thể có nhiều item, split schedule, GR/reversal |
| **Accounting document** | FI journal entry/Universal Journal item | Không phải mọi thao tác tạo chứng từ đều post FI ngay; một chứng từ nghiệp vụ có thể sinh nhiều dòng accounting |
| **Analytical record** | Dòng dữ liệu nguồn của measure, có key và chiều | Có thể đã được join, tổng hợp, quy đổi, lọc hoặc tính toán |
| **KPI presentation** | Giá trị tổng 1.000.000 VND | Có thể là **net**, **gross**, **absolute exposure** hoặc tỷ lệ, tùy định nghĩa |

Ví dụ một goods receipt có nhiều material items, mỗi item có giá và account assignment riêng. Nếu kết nối **PO header** với **material document item** rồi tiếp tục nối **invoice item** mà không giữ đúng khóa và cardinality, báo cáo có thể tạo **nhiều dòng trùng**. Cần xác nhận grain và quan hệ dữ liệu trước khi tin vào số tổng hợp.

### 3.2. Gợi ý nguồn truy vết theo phân hệ

| Phân hệ | Chỉ tiêu điển hình | Chiều phân tích | Đối tượng gốc cần truy |
|---|---|---|---|
| **FI/GL** | Chi phí thực tế, doanh thu hạch toán, dư G/L, aging | Company code, ledger, G/L, cost center, fiscal period | Accounting document, line items, original reference |
| **CO** | Actual vs budget, cost center variance, order cost | Cost center, internal/production order, profit center, period | CO/Universal Journal line, settlement/allocation documents |
| **MM/Purchasing** | PO còn mở, GR chưa invoice, invoice variance | Purchasing org, supplier, PO/item, material, plant | PO, material document, supplier invoice, GR/IR line |
| **SD/Sales** | Net billed sales, open delivery, return value | Sales org, customer, material, billing period, region | Sales order, delivery, billing, credit memo, accounting document |
| **PP** | Yield, scrap, order delay, production cost | Plant, work center, production order, material, time bucket | Production order, confirmation, GI/GR, accounting cost |
| **Logistics/stock** | Stock on hand, blocked stock, inventory value | Plant, SLoc, batch, stock type, valuation area | Material document, stock segment, stock history |

**Nguyên tắc thời điểm:** một ngày có thể là **document date, posting date, billing date, delivery date, goods movement date, planned date hoặc fiscal period**. Cùng tên “tháng 03” nhưng dùng hai ngày khác nhau có thể cho hai tổng hợp hợp lệ và **không bằng nhau**. Chỉ so trực tiếp khi đã thống nhất định nghĩa.

## 4. Đặc tả KPI trước khi mở app

Một KPI tốt nên được mô tả thành một **hợp đồng dữ liệu** có thể kiểm thử:

| Trường đặc tả | Cần ghi rõ | Ví dụ minh họa |
|---|---|---|
| **Business question** | Người dùng ra quyết định gì | Những GR đã nhận nhưng chưa được hóa đơn là bao nhiêu? |
| **KPI name/ID** | Tên ổn định và phân biệt với chỉ tiêu gần giống | Uninvoiced GR Value |
| **Owner/approver** | Người định nghĩa, vận hành, ký số | MM controller, FI/AP owner |
| **Measure** | Tiền, số lượng, đếm, tỷ lệ, chênh lệch; công thức | Giá trị GR còn chưa invoice theo PO item |
| **Grain** | Một dòng dữ liệu nhỏ nhất | PO item + accounting reference + currency/kỳ khi cần |
| **Dimensions** | Các chiều được phép drill | Company, plant, supplier, PO/item, material, period |
| **Filters** | Điều kiện cố định và người dùng chọn | Posted items, company code VN01, tháng M |
| **Date semantics** | Loại ngày và thời điểm chốt | Posting date 01–31/M, timezone quy định |
| **Currency/UoM** | Currency của measure, exchange rate/rounding, UoM | VND sau quy đổi có thể kiểm chứng |
| **Aggregation** | SUM, COUNT DISTINCT, weighted rate, min/max; quy tắc triệt tiêu | Cộng giá trị có dấu theo item, nhóm riêng debit/credit |
| **Document status** | Open, posted, reversed, canceled, partially processed | Chỉ chứng từ đã post, reversal xử lý theo net |
| **Refresh/freshness** | Live/query time, job schedule hoặc cache | Dữ liệu đến 10:00 cùng ngày |
| **Security** | Role, company authorization, field masking | User chỉ xem company được cấp quyền |
| **Lineage/navigation** | Link đến app chi tiết, chứng từ gốc, FI posting | KPI → PO item → material docs/IR → FI |
| **Acceptance test** | Bộ dữ liệu mẫu và expected result | 3 triệu credit, 2 triệu debit ở hai PO items |

### 4.1. Grain và độ cộng gộp

- **SUM** dùng cho số tiền hoặc số lượng ở cùng loại đo, currency/UoM và mức granular phù hợp. Nếu một lượng đã xuất hiện ở dòng header lặp lại do join, phải xử lý theo grain trước khi SUM.
- **COUNT DISTINCT** cần ID xác định duy nhất. Đếm 10 dòng invoice item không đồng nghĩa có 10 invoices.
- **Tỷ lệ** phải tính từ **tổng tử số / tổng mẫu số** theo cùng scope; trung bình cộng các tỷ lệ nhóm thường sai nếu số lượng nhóm khác nhau.
- **Snapshot measures** như stock on hand hoặc balance cuối tháng không được SUM các snapshot ngày thành lượng “tồn cả tháng”; cần xác định ngày snapshot hoặc phương pháp bình quân.
- **Net vs gross**: một tổng có dấu có thể che các khoản ngoại lệ đối ứng. Ví dụ +3 triệu và −2 triệu cho net +1 triệu nhưng lượng chênh lệch tuyệt đối là 5 triệu.

Với KPI tỷ lệ giao đúng hạn theo số dòng đơn, định nghĩa minh họa là:

\[
\text{On-time rate}=\frac{\text{Số dòng giao đúng hạn đủ điều kiện}}{\text{Tổng số dòng giao đủ điều kiện}}\times100\%
\]

Phải xác định “đúng hạn” dựa trên **requested, confirmed hay committed delivery date**, giao từng phần được tính như thế nào, có loại canceled lines không và có dùng timezone/working day không. Đừng gộp tỷ lệ của hai plant bằng trung bình không trọng số khi số dòng khác nhau.

### 4.2. Đơn vị, tiền tệ, số âm và kỳ

Một báo cáo mua hàng theo EUR và báo cáo GL theo VND có thể khác dù cùng giao dịch. Cần chỉ rõ **document currency, company-code currency, group/reporting currency, exchange rate type/date và cách làm tròn**. Nếu KPI hiển thị số tiền đã quy đổi, phải so với chứng từ ở **đúng đồng tiền báo cáo**, không cộng EUR với VND như cùng đơn vị.

Tương tự, **credit balance** của GR/IR hoặc doanh thu trong FI có thể được trình bày dấu âm trong journal nhưng hiển thị dương trên KPI nghiệp vụ. Phải ghi quy ước dấu. Một chênh lệch về **hướng dấu** không nhất thiết là sai amount.

## 5. Cách tìm và chọn báo cáo Fiori phù hợp

Thực hiện theo thứ tự, trên tenant và business role đã được phân quyền:

1. **Tìm theo nghiệp vụ**, không đoán chỉ từ một tên app: ví dụ “purchase order history”, “GR/IR”, “journal entry analyzer”, “sales volume”, “stock overview”, “production order”.
2. **Kiểm tra app thực sự được cấp** trong Fiori Launchpad: business catalog, role, target mapping, navigation và tính năng filter/drill. Một app được mô tả trong tài liệu sản phẩm không có nghĩa tenant đã bật hoặc tài khoản được phép sử dụng.
3. **Kiểm tra mô hình dữ liệu phía sau**: tên query/data source khi được cung cấp, measures/dimensions, aggregation, loại ngày và các bộ lọc mặc định. Với báo cáo tùy biến, kiểm tra thiết kế CDS hoặc query đã phát hành theo release; không kết nối trực tiếp vào bảng kỹ thuật mà không hiểu quan hệ dữ liệu.
4. **Xem khả năng drill:** thay dimensions trên chart/table, hiển thị line items, điều hướng theo semantic object/action, mở original business object, accounting document hoặc document flow.
5. **Chốt quyền truy cập dữ liệu:** company code, purchasing org, sales org, plant, cost center; tránh xây KPI so sánh tổng công ty khi người dùng chỉ được nhìn một đơn vị.
6. **Đối chiếu một khoảng mẫu nhỏ** với chứng từ nguồn, rồi mới sử dụng cho kỳ rộng; khi định nghĩa đúng mới đưa KPI vào báo cáo điều hành.

| Kết quả tìm được | Có nên dùng ngay? | Cần kiểm thêm |
|---|---|---|
| KPI tile chỉ hiển thị tổng | Dùng cho giám sát nhanh sau khi xác minh định nghĩa | Có điều hướng đến báo cáo chi tiết đúng scope không? |
| Analytical report có dimensions và filter | Phù hợp với điều tra nguyên nhân | Có giữ cùng measure/filters khi drill và export không? |
| Line-item transactional app | Phù hợp chứng minh từng chứng từ | Có item references, status, reversal và accounting link không? |
| Custom CDS query/KPI | Phù hợp khi chuẩn không đáp ứng nghiệp vụ | Semantics, cardinality, access control, performance và ownership |
| Báo cáo từ external data mart | Phù hợp phân tích lịch sử/đa nguồn | Data lineage, refresh lag, reconciliation và phiên bản dữ liệu |

Không dùng việc truy cập thành công một đường link chi tiết để kết luận đã đối soát đúng số. Cần chứng minh **bộ lọc, đơn vị, công thức và tập chứng từ** của báo cáo đích khớp với KPI.

## 6. Quy trình drilldown có thể kiểm toán

### 6.1. Từ một con số đến chứng từ gốc

~~~mermaid
flowchart TD
    A[Chọn KPI và ngày cut-off] --> B[Chụp tổng, unit/currency, filter, refresh time]
    B --> C[Drill theo dimension: company/plant/partner/material]
    C --> D[Chọn nhóm chênh lệch]
    D --> E[Drill theo document ID và item]
    E --> F[Hiển thị chứng từ nguồn và document flow]
    F --> G[Đọc chứng từ hạch toán liên quan nếu có]
    G --> H[Đối soát amount, quantity, date, status, reversal]
    H --> I{Khớp cùng scope?}
    I -->|Có| J[Ghi bằng chứng và owner xử lý]
    I -->|Không| K[Xác định lỗi grain/filter/timing/mapping]
    K --> B
~~~

**Bước 1 — Khóa ngữ cảnh:** ghi người xem, tenant/client, app, thời gian refresh, company code, ledger (nếu FI), fiscal period, measure, currency, các filters và mục tiêu so sánh. Nếu KPI có tham số “as of date”, lưu giá trị cụ thể.

**Bước 2 — Chọn chiều phân tích:** bắt đầu từ chiều trả lời câu hỏi nghiệp vụ (company → plant → supplier → PO/item cho mua hàng; sales org → customer → material → billing item cho bán hàng). Giữ tổng và chụp kết quả từng lớp.

**Bước 3 — Mở dòng chi tiết:** lấy ID chứng từ và item, **loại trừ trường hợp canceled/reversed theo định nghĩa**. Nếu báo cáo không hỗ trợ điều hướng trực tiếp, dùng document key để mở transactional report được cấp phép.

**Bước 4 — Theo document flow:** kiểm tra chứng từ gốc, chứng từ kế tiếp và hậu quả hạch toán. Ví dụ PO → goods receipt/material document → supplier invoice → FI; hoặc sales order → outbound delivery/PGI → billing → FI.

**Bước 5 — Đối soát:** tính lại từ line items theo cùng công thức; phân biệt net/gross, date, currency, reversals, partial receipts/billings, account assignment và rounding.

**Bước 6 — Ghi nhận kết quả:** nếu số khớp, lưu đường truy vết cùng owner. Nếu không, chỉ rõ lớp sai: định nghĩa KPI, nguồn query, filter, navigation, join, integration lag hoặc nghiệp vụ post sai.

### 6.2. Checklist đối chiếu giữa hai màn hình

| Khóa bắt buộc | Câu hỏi |
|---|---|
| **Company/plant/sales org** | Có so cùng đơn vị được phép và cùng phạm vi tổ chức? |
| **Fiscal period/date** | Cùng posting date, billing date, actual GI date hay planned date? |
| **Document type/status** | Có các dòng canceled, blocked, credit memo, reversal hoặc chưa post? |
| **Granularity** | Một chứng từ header, một item hay một accounting line? Có bị nhân dòng khi join? |
| **Measure semantics** | Chỉ tiêu là net amount, gross, open balance, stock snapshot hay count distinct? |
| **Currency/UoM** | Đơn vị và tỷ giá quy đổi nhất quán? |
| **Authorization** | User xem đủ mọi dòng của tổng cần đối soát hay chỉ một phần? |
| **Freshness** | Hai màn hình cùng snapshot hay một nguồn bị trễ? |
| **Document references** | Có thể truy đến PO/SO/invoice/GI/GR/journal item thực tế? |

Không lấy số trên hai màn hình khác nhau để “chỉnh cho bằng nhau” khi chưa hiểu chúng có thật sự đo **cùng hiện tượng** hay không.

## 7. Ví dụ xuyên suốt: phân tích GR/IR từ KPI đến chứng từ mua hàng và FI

### 7.1. Dữ kiện và chỉ tiêu cần chọn

Doanh nghiệp giả định **VN01**, plant **P01**, kiểm tra các PO items bằng **VND** trong một kỳ kế toán **M**. Tất cả số liệu là **giả định học tập**, không phải chứng từ thật. Các goods receipts và supplier invoices bên dưới đã post trong cùng kỳ; không có cancellation, reversal, freight, discount, price variance hoặc chênh lệch currency. Thuế đầu vào giả định 10%, được tách khỏi giá trị đối soát **GR/IR trước thuế**.

**Giả định quan trọng:** hệ thống cho phép **PO-based invoice verification** và các invoice quantities đã được tiếp nhận/post hợp lệ theo chính sách; không áp dụng quy tắc GR-based invoice verification chặn hóa đơn lớn hơn lượng GR trong ví dụ. Trong hệ thống thực tế phải xác minh tùy chọn GR-based IV, tolerance và trạng thái invoice block trước khi kết luận.

Hai PO items:

| Trường | PO A | PO B |
|---|---:|---:|
| PO/item giả định | 45000123/10 | 45000456/20 |
| Supplier | SUP-A | SUP-B |
| Đơn vị | EA | EA |
| Số lượng PO | 100 | 70 |
| Đơn giá net (VND/EA) | 100.000 | 200.000 |
| Lượng đã GR | 80 | 40 |
| Lượng đã invoice | 50 | 50 |
| Giá trị GR trước thuế | **8.000.000** | **8.000.000** |
| Giá trị invoice trước thuế | **5.000.000** | **10.000.000** |
| **GR − IR theo giá trị** | **+3.000.000** | **−2.000.000** |

Với **quy ước ở bài này**, số dương nghĩa là **GR nhiều hơn invoice**, thể hiện **số dư Có GR/IR**; số âm nghĩa là **invoice nhiều hơn GR**, thể hiện **số dư Nợ GR/IR**. G/L report có thể hiển thị dấu theo quy ước khác; trước khi so cần thống nhất chiều dấu.

**Các phép tính:**

~~~text
PO A:
  GR value = 80 × 100.000 = 8.000.000 VND
  IR value = 50 × 100.000 = 5.000.000 VND
  Chênh lệch = +3.000.000 VND (credit GR/IR)

PO B:
  GR value = 40 × 200.000 = 8.000.000 VND
  IR value = 50 × 200.000 = 10.000.000 VND
  Chênh lệch = -2.000.000 VND (debit GR/IR)

Net GR/IR = +3.000.000 - 2.000.000
          = +1.000.000 VND (credit)

Tổng trị tuyệt đối chênh lệch = 3.000.000 + 2.000.000
                              = 5.000.000 VND
~~~

**Đây là ba câu hỏi KPI khác nhau:**

| Câu hỏi điều hành | KPI/measure nên chọn | Kết quả ví dụ |
|---|---|---:|
| Tài khoản GR/IR còn dư thuần bao nhiêu? | **Net GR/IR balance**, credit-positive theo quy ước | **+1.000.000 VND** |
| Đã nhận hàng nhưng còn chờ invoice bao nhiêu? | **Uninvoiced receipts** / phần dương theo PO item | **3.000.000 VND** |
| Invoice đã ghi trước lượng GR tương ứng bao nhiêu? | **Invoiced not yet received** / phần âm tuyệt đối | **2.000.000 VND** |
| Tổng giá trị cần rà soát theo hai chiều? | **Gross absolute unmatched exposure** | **5.000.000 VND** |

Không dùng một KPI net **1 triệu** để nói rằng chỉ có **1 triệu** giao dịch đang lệch. Hai nhóm lệch **3 triệu và 2 triệu** cần xử lý riêng, dù bù trừ về số dư G/L. Đồng thời, “PO chưa giao đủ” theo số lượng cũng khác “GR đã nhận chưa invoice”: PO A còn 20 EA chưa GR nhưng GR/IR của A dư credit tương ứng **30 EA đã nhận nhưng chưa invoice**.

### 7.2. Từ KPI Fiori đến những chiều phân tích cần mở

Một báo cáo GR/IR phù hợp cần hỗ trợ các dimensions và drill:

| Bước drill | Giá trị mong đợi | Lý do |
|---|---|---|
| **Tổng công ty/kỳ** | Net +1 triệu; unmatched gross 5 triệu | Xác nhận phạm vi VN01, VND, kỳ M |
| **Theo plant** | P01 chứa đủ hai PO items | Tránh gộp plant khác hoặc intercompany |
| **Theo supplier** | SUP-A +3 triệu; SUP-B −2 triệu | Phân giao owner xử lý khác nhau |
| **Theo PO/item** | 45000123/10 và 45000456/20 | Tới grain kiểm chứng được |
| **Theo document status** | GR posted, IR posted; không có reversal | Chứng minh cách KPI chọn tập chứng từ |
| **Mở document flow** | PO → material document(s) → supplier invoice(s) → FI lines | Thấy lượng và giá trị theo từng chứng từ |

Nếu report chỉ hiển thị tổng GR/IR và không có supplier/PO item, cần tìm **báo cáo line item** hoặc thiết kế điều hướng. Không tự coi chart group theo supplier là bản sao chính xác của tài khoản FI khi grouping dựa trên thông tin supplier hiện tại mà account postings dùng keys khác.

### 7.3. Chứng từ nguồn và phép đối soát FI

Các số tài liệu trong bảng sau là **ID giả định để minh họa cách truy vết**:

| PO/item | Document cần mở | Số lượng | Giá trị trước thuế (VND) | Quan hệ với GR/IR |
|---|---|---:|---:|---|
| 45000123/10 | Material document GR A, item 1 | 80 EA | 8.000.000 | Credit GR/IR 8.000.000 |
| 45000123/10 | Supplier invoice IR A, item 1 | 50 EA | 5.000.000 | Debit GR/IR 5.000.000 |
| 45000456/20 | Material document GR B, item 1 | 40 EA | 8.000.000 | Credit GR/IR 8.000.000 |
| 45000456/20 | Supplier invoice IR B, item 1 | 50 EA | 10.000.000 | Debit GR/IR 10.000.000 |

Giả định bút toán thông dụng với hàng tồn kho định giá và tax code khấu trừ đầu vào:

| Sự kiện | Debit (VND) | Credit (VND) |
|---|---|---|
| GR A | Inventory 8.000.000 | GR/IR 8.000.000 |
| Invoice A | GR/IR 5.000.000 + Input VAT 500.000 | Vendor A 5.500.000 |
| GR B | Inventory 8.000.000 | GR/IR 8.000.000 |
| Invoice B | GR/IR 10.000.000 + Input VAT 1.000.000 | Vendor B 11.000.000 |

Tổng credit GR/IR = **16 triệu VND** và debit GR/IR = **15 triệu VND**, nên số dư net **credit 1 triệu VND**. Các tài khoản input VAT và vendor phải trả không nằm trong phép tính net GR/IR trước thuế; không cộng gross invoice 5,5 triệu và 11 triệu để tính chênh GR/IR.

Trong môi trường thực tế, GR/IR có thể có account assignment cho hàng tiêu dùng, variances, exchange differences, credit memo, thanh toán trước hoặc các nghiệp vụ clearing khác. Khi đó không tính vội theo giá PO; cần lấy **actual posted values và reference** từ material/accounting documents, xử lý reversal và các khoản điều chỉnh đúng ngữ nghĩa.

### 7.4. Từ kết quả phân tích đến quyết định

- **SUP-A / PO A +3 triệu credit:** xác minh 30 EA đã GR nhưng chưa IR, kiểm tra NCC chưa gửi invoice, invoice chưa post, hay dòng invoice bị thiếu tham chiếu.
- **SUP-B / PO B −2 triệu debit:** xác minh lượng invoiced lớn hơn received 10 EA; tìm GR chưa post, thời điểm hàng đến, invoice quantity, tolerance và trường hợp invoice block. Không lập GR giả để làm KPI về zero.
- **GL net +1 triệu:** xác minh account balance ở cùng company code, G/L, fiscal period, ledger và VND; kiểm tra có thêm postings khác trên GR/IR không. Chỉ khi bộ dữ liệu đồng nhất mới kỳ vọng khớp chính xác với báo cáo.

**Kết quả đúng của drilldown** là giải thích được cả **số tổng, các nhóm chi tiết và chứng từ gây chênh**. Khi không truy được source document, KPI chưa đáp ứng nhu cầu điều tra của kế toán–mua hàng.

## 8. Ví dụ thứ hai: doanh thu đã billing và phép cộng tỷ lệ theo nhóm

### 8.1. Doanh thu trên Fiori có thể đo ba thời điểm khác nhau

Giả định doanh nghiệp muốn KPI **net billed sales excluding VAT** cho sales organization **VN-SALES**, kỳ tháng M. Có hai chứng từ đã post trong kỳ:

| Chứng từ | Giá trị trước thuế | Tác động KPI |
|---|---:|---:|
| Customer billing invoice | **120.000.000 VND** | +120.000.000 VND |
| Credit memo liên quan trả hàng/điều chỉnh được ghi nhận trong kỳ | **15.000.000 VND** | −15.000.000 VND |
| **Net billed sales** | | **105.000.000 VND** |

Các dữ liệu này là giả định minh họa và **không chứa VAT**. Nếu KPI dùng net billing value, cần đếm đúng billing documents/credit memos, loại canceled/reversed theo định nghĩa, rồi drill xuống **customer, material, billing type, billing item** và FI revenue lines.

**Không đồng nhất:**

- **Sales order net value**: giá trị đơn bán theo thời điểm đặt, có thể chưa giao/chưa billing.
- **Delivered value**: giá trị liên quan giao hàng theo chính sách định giá; hàng đã PGI không mặc nhiên đã billing.
- **Billed net sales**: giá trị hóa đơn/credit memos phù hợp định nghĩa KPI.
- **Revenue recognized in FI**: giá trị revenue theo accounting documents, ledger, posting period và chính sách ghi nhận; có thể khác billed sales vì thời điểm, deferred revenue, condition hoặc manual adjustments.

Đường truy vết ví dụ là **KPI 105 triệu → customer / material / billing item → invoice 120 triệu và credit memo −15 triệu → accounting documents → revenue G/L**. Nếu tháng được chọn theo billing date ở KPI nhưng FI lọc posting date, hai tổng có thể khác mà chưa chắc dữ liệu sai.

### 8.2. Vì sao không được lấy trung bình cộng tỷ lệ nhóm?

Giả định cùng một kỳ, tỷ lệ đúng hạn được xác định theo **số dòng giao hàng đủ điều kiện**, không tính các dòng canceled:

| Plant | Dòng đúng hạn | Tổng dòng đủ điều kiện | Tỷ lệ |
|---|---:|---:|---:|
| P01 | 90 | 100 | 90% |
| P02 | 2 | 10 | 20% |
| **Toàn bộ** | **92** | **110** | **83,64%** |

Kết quả toàn bộ = \(92/110\times100\%\approx83,64\%\), **không phải** (90% + 20%)/2 = 55%. Khi thiết kế analytical query, phải lưu tử số/mẫu số hoặc công thức có khả năng tái tính đúng ở cấp gộp; cộng hoặc trung bình sẵn phần trăm có thể làm KPI sai khi drill up.

## 9. Điều tra khi tổng KPI khác báo cáo chi tiết hoặc chứng từ

| Hiện tượng | Nguyên nhân có thể | Cách khoanh vùng |
|---|---|---|
| KPI tổng lớn hơn tổng dòng trong report | Report lọc hẹp hơn; user thiếu quyền một số company/plant; KPI có data cache khác | So scope, roles, filters và refresh time |
| KPI tổng bằng 2 lần chứng từ gốc | Join 1:n lặp header amount, thiếu item-level key hoặc COUNT DISTINCT | Xác minh grain, join cardinality, aggregation và IDs trùng |
| KPI net GR/IR gần 0 nhưng còn nhiều ngoại lệ | Số credit/debit bù nhau | Tách dương/âm theo PO item, gross absolute exposure |
| Báo cáo doanh thu khác Trial Balance FI | Billing date khác posting period, revenue recognition hoặc credits/reversals | Drill billing→FI, G/L, fiscal period, ledger |
| Giá trị đúng nhưng thuộc sai supplier/material | Join sai reference, master mapping hoặc classification đã đổi | Theo original document key và historical attributes |
| Inventory KPI tăng dù không có receipt | Snapshot bị SUM qua ngày; stock type/plant filter thay đổi | Kiểm tra balance tại một as-of date và movement roll-forward |
| Tỷ lệ tổng không bằng tổng hợp nhóm | Trung bình không trọng số, mẫu số khác hoặc giao dịch trùng | Recompute từ tổng tử số / tổng mẫu số |
| Chênh tiền VND dù currency document đúng | Quy đổi ở thời điểm khác, rate type khác, rounding | So local/reporting currency, exchange date và precision |
| Số lượng theo EA không khớp theo BOX | Conversion factor, UoM của order khác base UoM | Quy đổi đúng UoM và effective material master |
| Drill mở nhầm invoice hoặc không có tài liệu | Semantic navigation thiếu key item/year/company, account assignment sai | So complete document key và target mapping |
| Người dùng A và B thấy hai tổng khác nhau | DCL/authorization, organizational scope, variant hoặc default filter | Test cùng role hoặc giải thích từng scope; không vượt quyền |
| Số mới post chưa xuất hiện | Refresh job, replicated datasource, analytical cache, extraction lag | Kiểm tra watermark/job và thời điểm post |
| Cùng một transaction xuất hiện ở nhiều tháng | Posting date khác document date, thay đổi lịch fiscal, reversal/correction | So fiscal year/period và document references |

### 9.1. Runbook phân tích chênh lệch

1. **Ghi lại KPI nguyên trạng:** name/ID, app, user role, timestamp, filters, date semantics, currency/UoM, total và mục tiêu so sánh.
2. **Chia vấn đề theo chiều nhỏ nhất có thể:** company → plant → supplier/customer → document item. Xác định nhóm bắt đầu lệch thay vì rà cả kỳ.
3. **Truy danh sách IDs:** lấy key chứng từ và item, đọc trạng thái posted/reversed, document flow và accounting references.
4. **Tính lại bằng công thức độc lập:** cùng grain, sign convention, conversion và kỳ. Với tỷ lệ cần tổng numerator/denominator; với snapshot chỉ so đúng mốc thời gian.
5. **Kiểm nguồn kỹ thuật nếu cần:** analytical query source, join cardinality, CDS annotations và access control, filter propagation, navigation target, replication/caching. Không sửa query trước khi chắc chắn logic nghiệp vụ.
6. **Xác định trách nhiệm:** lỗi master data/cấu hình, chứng từ chưa post, sai KPI definition, quyền truy cập hoặc luồng tích hợp. Ghi người sửa và phương án phục hồi.
7. **Kiểm tra sau thay đổi:** chạy cùng bộ UAT ở các cấp tổng và item, không chỉ nhìn một tile chuyển màu đúng.

Đối với các sai lệch do **posting sai**, chỉ sửa qua nghiệp vụ hợp lệ, reversal/correction có tham chiếu và phân quyền. **Không tạo một journal entry bù vào KPI** khi chưa xác định chứng từ gốc, vì có thể làm GL khớp bề ngoài nhưng lệch các báo cáo MM/SD.

## 10. Thiết kế và kiểm thử KPI/report Fiori trước khi đưa vào sử dụng

### 10.1. Một đặc tả báo cáo đủ để người khác kiểm chứng

Mẫu dưới đây là **metadata nghiệp vụ đề xuất**, không khẳng định là biểu mẫu hay trường mặc định trong SAP:

~~~text
KPI/Report ID: MM-GRIR-OPEN-01
Tên: Giá trị GR/IR chưa đối ứng theo PO item
Business owner: Purchasing + FI/AP
Decision: Ưu tiên xử lý receipt chưa invoice và invoice chưa receipt
System/tenant: [theo cấu hình dự án]
Source query/released view: [điền tên thực tế, phiên bản]
Measure 1: Net GR/IR = SUM(GR value - IR value), credit-positive
Measure 2: Uninvoiced GR = SUM(MAX(0, GR value - IR value)) theo PO item
Measure 3: Early invoice = SUM(MAX(0, IR value - GR value)) theo PO item
Measure 4: Gross exposure = Measure 2 + Measure 3
Grain: PO + item + company/currency và các khóa kế toán liên quan
Time basis: kỳ kế toán/posting date [định nghĩa cut-off cụ thể]
Filters: company code, plant, supplier, document status, date
Currency: VND/reporting currency, quy tắc quy đổi [nếu có]
Navigation: supplier -> PO item -> GR/IR documents -> FI journal item
Refresh: [thời điểm hiện thực của tenant]
Authorization: [business role, org scope được cấp]
Expected test: Net +1.000.000, Uninvoiced 3.000.000,
               Early invoice 2.000.000, Gross exposure 5.000.000 VND
Evidence: [test data/doc IDs, screenshot/log, approver]
~~~

**Chú ý về measure 2 và 3:** phép MAX chỉ được áp dụng **sau khi đã tính chênh lệch tại đúng grain PO item**, rồi mới SUM lên. Nếu tính MAX trên **net tổng** (+1 triệu) trước khi phân nhóm, hệ thống sẽ sai kết quả vì +3 triệu và −2 triệu đã triệt tiêu một phần.

Với từng release, chuyên viên SAP Functional nên phối hợp đội phát triển/analytics xác định **measure chuẩn có thể tái sử dụng** trước khi xây custom query. Nếu một app chuẩn chỉ cung cấp số dư theo G/L mà không cung cấp PO-item open exposure, báo cáo tùy biến cần được kiểm định riêng về **cardinality, phê duyệt nguồn dữ liệu, hiệu năng và phân quyền**.

### 10.2. Ma trận UAT

| ID | Dữ liệu và hành động | Kết quả cần xác nhận |
|---|---|---|
| **ANL-01** | Hai PO A/B ở mục 7, mở KPI net GR/IR | Net **+1 triệu credit** theo convention đã công bố |
| **ANL-02** | Drill từ tổng đến supplier rồi PO item | SUP-A +3 triệu; SUP-B −2 triệu; tổng net vẫn +1 triệu |
| **ANL-03** | Chọn measure unmatched gross theo PO item | Uninvoiced 3 triệu, early invoice 2 triệu, gross 5 triệu |
| **ANL-04** | Mở PO A và dòng material/invoice documents từ Fiori | Khớp 80 EA GR, 50 EA IR, document references và value |
| **ANL-05** | Truy FI từ chứng từ mua và so GR/IR | GR/IR credits 16 triệu, debits 15 triệu, net credit 1 triệu; VAT không tính chung |
| **ANL-06** | Chứng từ bị reversal có tham chiếu hợp lệ | KPI áp dụng chính sách net/exclude reversals, drill vẫn truy được lịch sử |
| **ANL-07** | Cùng transaction có posting date và document date ở hai kỳ | KPI dùng đúng date semantics; không đổi kỳ theo màn hình bất kỳ |
| **ANL-08** | Hai công ty hoặc currency khác nhau | Không SUM trực tiếp hai currency; quy đổi có kiểm chứng hoặc phân tách |
| **ANL-09** | Header join với nhiều PO/GR/invoice items | Không nhân amount và count; test grain/cardinality bằng chứng từ nhiều dòng |
| **ANL-10** | KPI percentage ở hai plant 90/100 và 2/10 | Tỷ lệ gộp **92/110 ≈ 83,64%**, không phải 55% |
| **ANL-11** | Net sales invoice +120 triệu và credit memo −15 triệu | Net billed sales **105 triệu**; drill đủ hai chứng từ và FI references |
| **ANL-12** | Một stock balance được xem ở hai ngày | KPI stock theo as-of date; không cộng hai snapshot thành tồn |
| **ANL-13** | Hai users có quyền company khác nhau | Mỗi user chỉ thấy dữ liệu được cấp, scope được thể hiện rõ |
| **ANL-14** | Source post giao dịch mới trong lúc nguồn phân tích refresh chậm | KPI thể hiện refresh timestamp/lag và khớp sau đồng bộ |
| **ANL-15** | Navigation từ KPI sang line item thất bại hoặc sai item | Báo lỗi/không điều hướng nhầm; target mapping truyền đủ document key |
| **ANL-16** | Mở report với filter saved variant và export | Saved filter, drill, tổng trong export và app nhất quán theo cùng scope |

UAT cần giữ **expected vs actual**, company/plant/role, filter, thời điểm refresh, query/app version, document IDs, screenshot hoặc exported lines được phân quyền, kết quả và người ký. Một KPI **đúng số tổng nhưng sai các PO items** vẫn là **FAIL** vì có thể do lỗi join triệt tiêu ở mức tổng.

### 10.3. Các câu hỏi để nghiệm thu với người dùng nghiệp vụ

- Người quản lý đọc tiêu đề KPI có hiểu đúng **đơn vị, kỳ và trạng thái** không?
- Khi drill từ tổng vào một nhóm, người dùng có thấy **tổng nhóm cộng lại đúng tổng gốc** theo công thức không?
- Có thể mở **chứng từ gốc đúng item** và nhìn được quantity/value/status/posted date hay không?
- Một nghiệp vụ chưa post hoặc đã reversed có được tính theo **quy tắc đã công bố**?
- Khi người dùng có quyền hạn chế, báo cáo có nêu rõ **phạm vi được nhìn thấy** để tránh ngộ nhận là toàn công ty?
- Nếu dữ liệu không còn mới, giao diện hoặc hướng dẫn có công bố **refresh timestamp** và cách xử lý?

## 11. Bài thực hành tự đối chiếu

Đội FI/MM của một công ty giả định kiểm tra **GR/IR trước thuế** trong kỳ **M**, currency VND. Các chứng từ đã post hợp lệ theo **PO-based invoice verification**, không có GR-based invoice restriction, price variance, reversal, thuế nằm trong GR/IR, freight hoặc FX. Hai PO items độc lập, cùng company nhưng khác supplier:

| Dữ liệu | PO C | PO D |
|---|---:|---:|
| PO/item | 45001001/10 | 45001002/20 |
| Supplier | SUP-C | SUP-D |
| Số lượng PO (EA) | 90 | 80 |
| Đơn giá net (VND/EA) | 120.000 | 200.000 |
| Lượng GR posted (EA) | 70 | 30 |
| Lượng IR posted (EA) | 50 | 45 |

**Yêu cầu:**

1. Tính **GR value, IR value và chênh lệch có dấu** của từng PO item, với quy ước GR − IR và credit-positive.
2. Tính **net GR/IR của cả hai PO**, **uninvoiced receipt value**, **invoice-before-receipt value** và **gross absolute exposure**.
3. Một KPI chỉ hiện **net balance** có đủ cho đội mua hàng xác định hai supplier cần xử lý không? Nêu bộ dimensions và tài liệu nguồn nên mở.
4. Nếu người dùng báo “PO C còn 20 EA chưa nhận nên GR/IR phải dư tương đương 20 EA”, nhận định đó đúng không? Giải thích khác biệt giữa **open PO quantity** và **unmatched GR/IR**.
5. Nếu report Fiori tính +3 triệu ở SUP-C và −3 triệu ở SUP-D, nhưng cùng một invoice thực tế có **hai dòng** nên một PO bị lặp khi join, cần xác minh điều gì trước khi chốt số?

<details>
<summary>Đáp án và phép đối chiếu</summary>

1. **PO C:** GR = 70 × 120.000 = **8.400.000 VND**; IR = 50 × 120.000 = **6.000.000 VND**; GR − IR = **+2.400.000 VND** (credit GR/IR). **PO D:** GR = 30 × 200.000 = **6.000.000 VND**; IR = 45 × 200.000 = **9.000.000 VND**; GR − IR = **−3.000.000 VND** (debit GR/IR).
2. Net = 2.400.000 − 3.000.000 = **−600.000 VND** (**debit 600.000**). Uninvoiced GR = **2.400.000 VND** ở C; invoice-before-receipt = **3.000.000 VND** ở D; gross exposure = **5.400.000 VND**. Net âm không đồng nghĩa chỉ có 600.000 VND cần kiểm tra.
3. **Không đủ.** Cần drill company/plant → supplier → PO/item → GR material documents và supplier invoices → FI/GRIR line items; lưu currency, kỳ, posted/reversal status và document references.
4. **Không đúng.** PO C còn 90 − 70 = **20 EA chưa GR** (open PO quantity), trong khi 70 − 50 = **20 EA đã GR nhưng chưa invoice**, cũng là 20 EA nhưng thuộc hai trạng thái khác nhau. Hai con số tình cờ bằng nhau trong ví dụ; không được dùng open PO quantity làm công thức tính GR/IR.
5. Kiểm tra **grain, join cardinality, PO item/material document/invoice item keys, duplicate rows và cách aggregation**. Sau đó tính lại từ line items gốc. Trước khi sửa/chấp nhận KPI, phải xác định mỗi posting có được tính đúng một lần trong measure tương ứng hay không.

</details>

## 12. Checklist chọn và chứng minh KPI/báo cáo Fiori

- [ ] Có **business question, quyết định cần hỗ trợ và owner** của KPI.
- [ ] Phân biệt rõ **KPI tile, analytical report, line-item report và transactional document app**.
- [ ] Measure/công thức có tên, **grain, sign convention, currency/UoM, fiscal period/date semantics**.
- [ ] Có bộ **dimensions và filters** cho company, plant, partner, material, object, period tùy chỉ tiêu.
- [ ] Quy tắc **SUM, COUNT DISTINCT, weighted ratio hoặc snapshot** được kiểm chứng ở cấp tổng và chi tiết.
- [ ] Báo cáo xử lý **credit/debit, invoice/credit memo, reversals/cancellations, partial postings** đúng theo định nghĩa.
- [ ] Kiểm tra **CDS/query/data source, join cardinality, condition/filter propagation và refresh time** khi sử dụng báo cáo tùy biến.
- [ ] Thấy được **app/role/authorization scope**, không diễn giải tổng theo dữ liệu người dùng không được xem.
- [ ] Có đường truy **KPI → dimensions → document item → original document → FI/CO khi có**, dùng đúng key và năm/chứng từ.
- [ ] Dữ liệu từ **SD, MM, FI/CO, PP, logistics** được so theo cùng đơn vị, kỳ, trạng thái và thời điểm.
- [ ] Ví dụ UAT độc lập chứng minh tổng, phân nhóm, chứng từ, reversal, currency và phân quyền đều đúng.
- [ ] Mỗi sai lệch có **phân loại nguyên nhân, bằng chứng, owner, cách sửa và readback sau sửa**.

Một KPI có giá trị quản trị khi người dùng hiểu **con số đang đo điều gì**, nhìn được **chiều nào tạo nên kết quả** và có thể lần theo **chứng từ nguồn cùng bút toán liên quan**. Nhiệm vụ của SAP Functional là xác minh mối liên hệ đó từ định nghĩa, dữ liệu chủ, chứng từ vận hành đến FI/CO, nhờ đó dashboard trở thành công cụ ra quyết định có thể kiểm toán và giải thích được.
