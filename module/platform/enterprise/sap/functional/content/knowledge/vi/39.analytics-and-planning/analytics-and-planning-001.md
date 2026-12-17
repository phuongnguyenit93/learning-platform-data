# Phân biệt báo cáo giao dịch, embedded analytics và SAP Analytics Cloud theo câu hỏi nghiệp vụ và nguồn số liệu chuẩn

## 1. Bối cảnh: ba cách xem số liệu, ba mục đích sử dụng

Một trưởng bộ phận bán hàng hỏi: “Doanh thu tháng này là bao nhiêu?”. Nhân viên SD mở danh sách billing thấy một số; kế toán FI xem doanh thu ghi sổ thấy số khác; ban quản trị mở dashboard SAP Analytics Cloud (SAC) thấy số thứ ba. Chênh lệch chưa đủ chứng minh hệ thống sai. Ba màn hình có thể trả lời **ba câu hỏi khác nhau**: đã lập bao nhiêu hóa đơn, đã ghi sổ bao nhiêu doanh thu và dữ liệu tại lần cập nhật dashboard gần nhất là bao nhiêu.

Bài thuộc chương **Phân tích và kế hoạch** của dịch vụ **SAP_FUNCTIONAL**. Phạm vi công việc là cấu hình và kiểm chứng nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm của bài là **chọn công cụ theo câu hỏi nghiệp vụ** và **thiết lập định nghĩa nguồn số liệu chuẩn** để các báo cáo có thể đối chiếu được.

Sau bài học, người học có thể:

1. Phân biệt **báo cáo giao dịch**, **S/4HANA embedded analytics** và **SAC** theo nguồn, mức chi tiết, độ cập nhật và đối tượng sử dụng.
2. Chọn nơi trả lời câu hỏi về chứng từ, nguyên nhân chênh lệch, KPI vận hành, báo cáo đa nguồn và kịch bản kế hoạch.
3. Định nghĩa chính xác **measure, dimensions, grain, period, currency, status, authorization, snapshot** của một chỉ số.
4. Giải thích các chênh lệch thường gặp giữa SD, MM, PP, FI/CO và SAC mà không gộp nhầm dữ liệu.
5. Thiết kế quy trình đối soát từ dashboard tổng hợp xuống chứng từ gốc, có owner và bằng chứng.

> **Giới hạn sản phẩm:** Tên ứng dụng, dữ liệu cung cấp bởi CDS view, khả năng kết nối SAC và cơ chế truy cập thay đổi theo SAP ERP/ECC, SAP S/4HANA, S/4HANA Cloud, bản phát hành và quyền sử dụng. Các ví dụ trong bài minh họa phương pháp lựa chọn và đối soát, không giả định mọi hệ thống đều cung cấp cùng một app, API, analytical query hoặc dữ liệu thời gian thực.

## 2. Bắt đầu bằng câu hỏi nghiệp vụ, không bắt đầu bằng màn hình

| Câu hỏi thực tế | Mục tiêu | Loại thông tin cần | Công cụ nên xem xét đầu tiên |
|---|---|---|---|
| Hóa đơn số X đã được chuyển vào FI chưa? | Kiểm tra một giao dịch | Trạng thái billing, chứng từ FI tham chiếu, lỗi cụ thể | **Báo cáo/chức năng giao dịch** |
| Vì sao 30 EA nhận hàng chưa vào tồn khả dụng? | Điều tra chứng từ MM/QM | Material document, stock type, inspection lot, UD | **Báo cáo giao dịch** và chứng từ nguồn |
| Tỷ lệ hóa đơn còn block theo sales organization hôm nay? | Giám sát KPI vận hành | Số liệu tổng hợp có drill-down theo tổ chức và trạng thái | **Embedded analytics**, nếu có analytical query phù hợp |
| Doanh thu ghi sổ theo tháng, profit center và khách hàng? | Phân tích kế toán | Ledger, posting period, GL/revenue mapping, chiều tổ chức | **Embedded analytics** trên nguồn FI phù hợp hoặc báo cáo FI |
| Doanh thu, CRM pipeline, ngân sách và dự báo trong một dashboard? | Phân tích đa nguồn | Nhiều nguồn với định nghĩa và lịch đồng bộ | **SAC**, sau khi chuẩn hóa ngữ nghĩa |
| Nếu tăng giá 5% và thay đổi sản lượng thì lợi nhuận kế hoạch ra sao? | Mô phỏng và lập kế hoạch | Phiên bản kế hoạch, driver, giả định, phân bổ | **SAC Planning** nếu được cấp phép và triển khai |
| Số liệu kế hoạch tháng tới đã tạo purchase order hay chưa? | Kiểm tra thực thi | Đề xuất kế hoạch và PO/production order thực tế | **Báo cáo giao dịch** để xác minh chứng từ; dùng dashboard để theo dõi tổng |

**Quy tắc chọn nhanh:** hỏi “**chứng từ nào và trạng thái gì**” thì bắt đầu từ nguồn giao dịch; hỏi “**mẫu hình/KPI theo nhiều chiều ở S/4HANA**” thì cân nhắc embedded analytics; hỏi “**tổng hợp đa nguồn, dự báo, ngân sách hoặc what-if**” thì cân nhắc SAC. Đây là hướng dẫn chọn điểm bắt đầu, không phải ranh giới tuyệt đối: một dashboard SAC vẫn có thể hiển thị số liệu vận hành và embedded analytics vẫn cho phép drill-down tới chi tiết khi mô hình, app và phân quyền hỗ trợ.

## 3. Báo cáo giao dịch (*transactional reporting*)

### 3.1. Bản chất và vai trò

Báo cáo giao dịch khai thác trực tiếp **đối tượng nghiệp vụ và chứng từ**: sales order, delivery, billing, purchase order, goods movement, production order, accounting document, open item hoặc inspection lot. Mục tiêu là xác minh **sự kiện đã được tạo/post, nội dung đúng không, tham chiếu và trạng thái ra sao**.

| Phân hệ | Câu hỏi | Ví dụ điểm tra cứu trong hệ thống hỗ trợ |
|---|---|---|
| **SD** | Billing nào được lập, hủy hoặc chưa chuyển FI? | VF03, VF05, chứng từ billing và luồng chứng từ |
| **MM Purchasing** | PO item nào nhận chưa đủ, invoice có block không? | ME23N, PO history, ứng dụng quản lý PO/invoice |
| **MM Inventory** | Material document nào làm tăng/giảm tồn? | MIGO, MB51 hoặc ứng dụng xem material documents |
| **PP** | Production order đã release/confirm/GR chưa? | CO03, confirmation và material movement liên quan |
| **QM** | Lot nào còn mở hoặc đã có usage decision? | QA03, QA32 hoặc ứng dụng QM tương ứng |
| **FI-AR/AP** | Khách hàng/nhà cung cấp còn khoản mục nào? | FBL5N, FBL1N hoặc ứng dụng open-item phù hợp |
| **FI-GL** | Bút toán nào vào tài khoản doanh thu/chi phí? | FB03, line-item report hoặc journal entry apps |

Các mã giao dịch trên chỉ mang tính định hướng trong môi trường SAP GUI có hỗ trợ. **Danh sách hóa đơn SD không tự đồng nghĩa sổ doanh thu FI**: billing có thể chưa release to accounting, bị hủy, nằm ở kỳ khác hoặc liên quan revenue recognition.

### 3.2. Điểm mạnh và giới hạn

**Điểm mạnh:** thấy số chứng từ, item, tham chiếu, trạng thái, posting date, người thao tác và thông điệp lỗi; có thể đối chiếu ở mức chi tiết, kiểm tra reversal/partial posting và truy ngược nguyên nhân.

**Giới hạn:** danh sách giao dịch không nhất thiết đã chuẩn hóa định nghĩa KPI trên toàn công ty; có thể cần thao tác nhiều bước để tổng hợp đa phân hệ, và quyền truy cập chứng từ riêng có thể khác quyền xem KPI tập trung. Một truy vấn lọc theo document date sẽ khác truy vấn lọc theo posting date dù cùng danh sách chứng từ.

**Sử dụng đúng:** lấy chứng từ nguồn làm bằng chứng cho từng chênh lệch; lưu **document number + fiscal/document year + item + company code/plant** khi khóa nghiệp vụ cần các chiều đó. Không chỉ ghi “báo cáo này có 1.000.000.000 VND” mà bỏ qua bộ lọc và snapshot.

## 4. Embedded analytics trong SAP S/4HANA

### 4.1. Bản chất

**S/4HANA embedded analytics** hỗ trợ phân tích trên dữ liệu nghiệp vụ S/4HANA thông qua các mô hình và dịch vụ phân tích được hệ thống hỗ trợ, thường dùng **Core Data Services (CDS)**, analytical queries, KPI, biểu đồ và ứng dụng SAP Fiori. Mục tiêu là giúp người dùng đi từ một câu hỏi **tổng hợp theo chiều kinh doanh** đến các thành phần tạo nên KPI, và trong nhiều trường hợp drill-down tới đối tượng liên quan.

Một cách nhìn khái niệm về mô hình:

~~~mermaid
flowchart TD
    A["Dữ liệu nghiệp vụ S/4HANA: MM, SD, PP, FI/CO"] --> B["CDS / semantic view được hỗ trợ"]
    B --> C["Measures, dimensions, currency/UoM, authorization"]
    C --> D["Analytical query / KPI / Fiori app"]
    D --> E["Nhóm theo kỳ, công ty, profit center, vật tư"]
    E --> F["Drill-down tới dữ liệu/chứng từ liên quan nếu hỗ trợ"]
~~~

**Mô hình ngữ nghĩa quyết định ý nghĩa số.** Một query tính “doanh thu billing đã post” khác query tính “doanh thu tài khoản GL”, dù cùng hiển thị nhãn “Revenue”. Việc chọn **analytical query**, trường measure và filter quan trọng ngang việc chọn dashboard.

### 4.2. Các yếu tố phải hiểu khi đọc một KPI embedded

| Yếu tố | Câu hỏi bắt buộc | Ví dụ hậu quả |
|---|---|---|
| **Nguồn dữ liệu** | Query dùng billing, journal entries hay profitability data? | Doanh thu SD khác doanh thu FI |
| **Measure** | Net value, gross amount, posted revenue hay billed quantity? | Cộng cả thuế làm doanh thu tăng |
| **Grain** | Một dòng chứng từ, billing item, journal line hay material/plant/day? | Join 1:n làm nhân đôi giá trị |
| **Dimensions** | Company code, sales organization, profit center, customer, period? | Lấy sales area thay cho company code |
| **Thời gian** | Posting date, billing date, document date, fiscal period? | Cùng hóa đơn nhưng lệch kỳ |
| **Currency/UoM** | Aggregation theo tiền nào, quy đổi theo tỷ giá nào? | Cộng USD và VND trong cùng cột |
| **Trạng thái** | Hủy, blocked, parked, reversed, completed có được lọc đúng? | Đếm doanh thu chưa ghi sổ |
| **Quyền** | Người dùng được phép xem những company codes hoặc đối tượng nào? | Hai người mở cùng KPI thấy tổng khác |
| **Độ cập nhật** | Dữ liệu đến từ truy vấn vận hành trực tiếp hay có lớp trích xuất/cache? | Báo cáo khác thời điểm hoặc bị trễ đồng bộ |

Embedded analytics thường phù hợp với KPI vận hành của **chính phạm vi S/4HANA**. Tuy nhiên, “embedded” không đảm bảo mọi chỉ số đều real-time tuyệt đối: cần kiểm tra app, query, refresh/cache, batch job và mô hình dữ liệu thực tế.

### 4.3. Không nhầm view kỹ thuật với nguồn số liệu chuẩn

CDS view hoặc analytical query có tên trông giống “Sales Analytics” **không tự được phê duyệt** là nguồn doanh thu tài chính chuẩn. Đội SAP Functional phải kiểm tra định nghĩa của view/query, cách lọc trạng thái, joins, semantics về amount/currency và trường hạch toán. Khi báo cáo yêu cầu **đã ghi sổ FI**, chỉ số cần đối chiếu với journal/GL theo ledger và posting period. Khi yêu cầu **nhu cầu bán hàng**, có thể dùng sales order, nhưng phải đặt tên khác.

Một KPI hiển thị tổng 1,1 tỷ VND nhưng không thể giải thích danh sách chứng từ hoặc bridge tới nguồn kế toán là KPI **chưa đủ bằng chứng để ký xác nhận khóa sổ**.

## 5. SAP Analytics Cloud (SAC)

### 5.1. Phân tích, trình bày và lập kế hoạch

**SAC** là nền tảng phân tích trên đám mây cho stories, dashboard, khám phá dữ liệu và, nếu doanh nghiệp triển khai tính năng phù hợp, lập kế hoạch, phân bổ, dự báo hoặc mô phỏng. SAC có thể kết hợp nhiều nguồn, ví dụ S/4HANA, dữ liệu CRM, Excel, ngân sách hoặc hệ thống ngoài SAP, sau khi doanh nghiệp chuẩn hóa khóa và định nghĩa KPI.

| Nhiệm vụ | SAC có thể hỗ trợ | Điều kiện cần |
|---|---|---|
| Dashboard ban điều hành | So doanh thu, COGS, margin, KPI phòng ban | Model và nguồn chỉ số được phê duyệt |
| Phân tích đa nguồn | So actual FI với CRM pipeline hoặc số vận hành | Mapping org, thời gian, currency, customer/product |
| Ngân sách và kế hoạch | Plan vs actual, version, scenario, phân bổ | Planning model, quyền và workflow được triển khai |
| What-if | Điều chỉnh driver (giá, lượng, chi phí), xem dự báo | Logic tính đã được chủ nghiệp vụ kiểm chứng |
| Chia sẻ báo cáo | Stories, bộ lọc, phân quyền và lịch cập nhật | Data access/authorization và kiểm soát phát hành |

**SAC không phải bằng chứng rằng một FI document, PO hoặc production order đã được post.** Giá trị plan/forecast trong SAC khác với chứng từ thực thi; ngay cả một giá trị **actual** trong SAC cũng phải biết được rút từ nguồn nào và ở thời điểm nào.

### 5.2. Live connection và import model

| Tiêu chí | Live connection tới nguồn được hỗ trợ | Import/acquired data vào SAC |
|---|---|---|
| Nơi xử lý dữ liệu gốc | Thường truy vấn nguồn thông qua kết nối và mô hình được hỗ trợ | Dữ liệu được tải/biến đổi vào model SAC theo lịch hoặc lần chạy |
| Độ cập nhật | Phụ thuộc nguồn, query, connection, cache và thời điểm truy vấn | Phụ thuộc **lần import/refresh thành công gần nhất** |
| Mô hình dữ liệu | Dựa đáng kể vào semantics và quyền nguồn; khả năng khác theo connector | Có thể tổ chức, nối, chuyển đổi dữ liệu trong SAC model theo khả năng triển khai |
| Rủi ro đối soát | Filter, quyền, conversion hoặc logic query không khớp nguồn so sánh | Snapshot cũ, incremental load thiếu, mapping sai, load trùng |
| Câu hỏi vận hành | Dữ liệu đang xem đến từ query/nguồn nào và tại thời điểm nào? | Last successful refresh là khi nào? Dữ liệu cho kỳ nào? |

Không phải mọi nguồn và mọi mô hình SAC đều hỗ trợ cả live và import theo cùng cơ chế. Cần kiểm tra **kiểu connection, đối tượng được expose, phân quyền và hành vi refresh** trong dự án cụ thể.

### 5.3. “Actual” và “Plan” trên cùng biểu đồ không tự cùng nghĩa

Trong SAC Planning, một model có thể phân biệt **Actual, Budget, Forecast, Simulation** bằng version và có cơ chế phân quyền phê duyệt. Nhưng một số được gán nhãn *Actual* trong story vẫn có thể là dữ liệu import từ SD billing, không phải FI journal. Vì vậy:

- **Actual FI revenue** phải gắn định nghĩa ledger, company code, posting period, tài khoản doanh thu và điều chỉnh.
- **Budget revenue** cần version, thời gian, assumption, phân bổ theo chiều nghiệp vụ và trạng thái duyệt.
- **Forecast** là giả định về tương lai, có thể được cập nhật mà không tạo ra chứng từ FI.
- **Plan/actual variance** chỉ có nghĩa khi cả hai cùng grain, calendar, currency, organizational scope và cùng khái niệm revenue.

Không tự đẩy một kịch bản SAC vào ERP như đơn bán hay lệnh sản xuất. Nếu dự án có **writeback/integration** được hỗ trợ, cần một luồng phát hành và kiểm soát riêng trước khi sinh đối tượng nghiệp vụ.

## 6. So sánh ba cách tiếp cận trên cùng thước đo

| Tiêu chí | Báo cáo giao dịch | S/4HANA embedded analytics | SAP Analytics Cloud |
|---|---|---|---|
| Câu hỏi chính | **Điều gì đã xảy ra trên chứng từ nào?** | **KPI và diễn biến trong vận hành S/4HANA ra sao?** | **Diễn biến đa nguồn, kế hoạch và kịch bản ra sao?** |
| Nơi bắt đầu | Chứng từ, item, trạng thái, hồ sơ kế toán | Mô hình phân tích/analytical query | Story, model, version, connection |
| Mức chi tiết | Thường đến bản ghi/chứng từ cụ thể | Tổng hợp có drill-down nếu view/app hỗ trợ | Tổng hợp đa chiều; mức chi tiết phụ thuộc model và nguồn |
| Kết nối dữ liệu | Đọc dữ liệu nghiệp vụ hệ thống sở hữu | Chủ yếu dữ liệu/mô hình được expose từ S/4HANA | Nhiều nguồn theo kiểu connection được hỗ trợ |
| Tính cập nhật | Theo trạng thái giao dịch đã lưu và phạm vi tra cứu | Theo query, nguồn, refresh/cache | Live theo kết nối hoặc snapshot theo import |
| Phân quyền | Theo role/authorization nghiệp vụ | Phân quyền app/query/dữ liệu S/4 | Phân quyền SAC và nguồn, tùy connection |
| Điều tra sai chứng từ | **Phù hợp nhất để bắt đầu** | Hữu ích khoanh vùng KPI và drill-down | Phát hiện bất thường cấp tổng hợp; vẫn phải truy về nguồn |
| What-if/budget | Không phải chức năng chính | Có thể theo dõi chỉ số kế hoạch được expose | **Phù hợp hơn nếu triển khai SAC Planning** |
| Bằng chứng khóa sổ | Chứng từ nguồn và FI posting | Truy vấn đã kiểm chứng và đối soát GL | Báo cáo quản trị sau khi đối soát, không thay chứng từ nguồn |

Vì mỗi công cụ có thể nhận dữ liệu từ các nguồn khác nhau, **tên KPI giống nhau không bảo đảm kết quả phải bằng nhau**. Chỉ đặt điều kiện “cùng tổng” sau khi đã chuẩn hóa câu hỏi, tập giao dịch, nguồn, thời gian, tiền tệ và phiên bản.

## 7. Thiết kế “nguồn số liệu chuẩn” theo nghĩa nghiệp vụ

### 7.1. Không có một bảng SAP làm nguồn thật cho mọi câu hỏi

**Nguồn số liệu chuẩn** (*authoritative source / source of truth*) là một **quy tắc thống nhất nguồn + định nghĩa + phạm vi + thời điểm** cho từng chỉ số. Không có một bảng dữ liệu đơn lẻ luôn là nguồn chuẩn cho mọi nghiệp vụ. Ví dụ:

| Chỉ số | Chủ sở hữu/ngữ nghĩa chuẩn minh họa | Phải loại trừ hoặc giải thích |
|---|---|---|
| **Đơn bán đã xác nhận** | SD sales order và trạng thái xác nhận, lượng/giá trị theo quy tắc bán hàng | Order hủy, chưa xác nhận, kỳ ngày yêu cầu khác kỳ billing |
| **Doanh thu đã ghi sổ** | FI journal theo ledger, company code, posting period, GL mapping và policy recognition | Thuế đầu ra, AR gross, billing chưa post, trùng reversal |
| **Billed net value** | SD billing items theo loại chứng từ, trạng thái chuyển FI/huỷ và net-before-tax | Thuế, chứng từ huỷ, credit memo/returns nếu quy tắc đòi net |
| **Giá vốn đã ghi sổ** | FI COGS/valuation entries theo ledger, posting period, account mapping | PGI chưa post, return, actual-costing adjustments chưa xét |
| **Tồn kho khả dụng** | MM inventory stock theo material–plant–storage location–batch/stock type và timestamp | Quality/block/consignment stock không thuộc định nghĩa khả dụng |
| **Đơn mua còn mở** | MM Purchasing PO history, GR/IR và open quantity/value | PO item đóng, trả hàng, phần nhận đã đảo |
| **Sản lượng đã hoàn tất** | PP confirmation hoặc goods receipt thành phẩm **tùy định nghĩa** | Nhầm yield confirmation với stock đã GR |
| **Budget/forecast** | Kế hoạch đã duyệt theo planning model, version và horizon | Kịch bản mô phỏng chưa duyệt, khác giả định/độ hạt |

**Thí dụ:** báo cáo “hàng tồn” bao gồm cả quality inspection stock là hợp lý với tổng tồn thuộc sở hữu doanh nghiệp; báo cáo “hàng có thể giao ngay” có thể phải loại stock đó. Cả hai cùng đúng nếu **định nghĩa measure khác nhau**, và đều phải ghi rõ.

### 7.2. Hợp đồng chỉ số (*metric contract*)

Để một KPI có thể dùng xuyên ba công cụ, tối thiểu cần công bố:

1. **ID, tên và công thức:** ví dụ FIN.REVENUE.POSTED.NET.V1; xác định doanh thu thuần theo các tài khoản và điều chỉnh nào.
2. **Nguồn có thẩm quyền:** FI journal đã post cho revenue; nếu có nguồn ngoại lệ thì quy định bridge tới FI.
3. **Grain gốc:** accounting document line + ledger + company code + fiscal year; tránh sum sau join 1:n không được xử lý.
4. **Dimensions:** company code, profit center, customer, material, sales organization và mapping hợp lệ (không phải dimension nào cũng có trên mọi dòng FI).
5. **Time basis:** posting date/fiscal period hoặc kỳ kế hoạch, timezone khi có timestamp, cutoff.
6. **Currency/UoM:** document/local/group currency type, phương pháp conversion/aggregation, decimals.
7. **Status và sign:** posted, reversed, cancellation, credit memo, debit/credit direction.
8. **Filters và authorization:** company codes, ledger, tài khoản, dòng dữ liệu người xem được phép thấy.
9. **Refresh và lineage:** nguồn kỹ thuật/view/query/model, last successful refresh, batch ID và quy tắc thay đổi dữ liệu.
10. **Owner và đối soát:** chủ nghiệp vụ, tolerance, reconciliation rule, người phê duyệt phiên bản định nghĩa.

Một mẫu mô tả trung gian để thảo luận, **không phải cấu hình SAP chuẩn**:

~~~yaml
metricId: FIN.REVENUE.POSTED.NET.V1
label: Doanh thu thuần ghi sổ
businessOwner: FI_CONTROLLER
sourceSystem: S4_CORE
sourceObject: APPROVED_JOURNAL_QUERY
businessEvent: POSTED_ACCOUNTING_ENTRY
grain:
  - ledger
  - companyCode
  - fiscalYear
  - accountingDocument
  - lineItem
dateBasis: postingDate
dimensions:
  - companyCode
  - fiscalPeriod
  - profitCenter
currencyRole: COMPANY_CODE_CURRENCY
exclude:
  - cancelledOrReversedDuplicate
  - outputTaxAccounts
  - billingNotPostedToFI
reconciliationTarget: FI_GL_REVENUE_BALANCE
refreshRequirement: recordLastSuccessfulRefresh
~~~

**Tên trường trong mẫu chỉ là nhãn hợp đồng dữ liệu của dự án.** Không được lấy `APPROVED_JOURNAL_QUERY` làm tên API/CDS có sẵn của SAP; truy vấn thật phải được đội dự án xác nhận.

## 8. Luồng số liệu và các điểm có thể lệch

~~~mermaid
flowchart TD
    A["MM / SD / PP / QM: chứng từ vận hành"] --> B["Chứng từ nguồn và trạng thái"]
    A --> C["FI / CO: journal, valuation, actual cost"]
    B --> D["Báo cáo giao dịch"]
    C --> D
    B --> E["S/4 analytical queries được phê duyệt"]
    C --> E
    E --> F["Embedded analytics: KPI & drill-down"]
    E --> G["SAC live theo kết nối hỗ trợ"]
    E --> H["SAC import theo lịch tải"]
    I["Nguồn ngoài và kế hoạch"] --> J["SAC models / stories / planning versions"]
    G --> J
    H --> J
    D --> K["Đối soát nguồn / chứng từ"]
    F --> K
    J --> K
    K --> L{"Khớp định nghĩa và kỳ?"}
    L -->|Có| M["Công bố KPI đã kiểm chứng"]
    L -->|Không| N["Giải thích scope, mapping, snapshot, status, currency"]
~~~

Ở mỗi mũi tên cần phân biệt:

- **Luồng nghiệp vụ:** một giao dịch làm thay đổi nguồn và có thể tạo FI posting.
- **Luồng báo cáo:** query đọc/tổng hợp dữ liệu, không tạo chứng từ chỉ vì đã chạy.
- **Luồng dữ liệu SAC:** live query hoặc import theo lần tải, không tự bảo đảm thời điểm bằng giao dịch.
- **Luồng kế hoạch:** người lập kế hoạch đổi version, assumption; chỉ được đưa sang thực thi qua quy trình tích hợp được phê duyệt.

Số liệu dashboard khác nguồn có thể do **sự kiện chưa post**, **khác thời điểm chụp**, **định nghĩa KPI khác**, **lọc phạm vi**, **đổi tiền tệ**, **quyền dữ liệu** hoặc **lỗi ETL/join**. Cần tìm nguyên nhân theo tầng trước khi sửa số.

## 9. Tình huống xuyên suốt: vì sao có bốn số “doanh thu”?

Tình huống sau là **dữ liệu học tập giả định**, không phải số liệu của một doanh nghiệp hoặc mẫu chứng từ thật. Giả định company code **C001**, kỳ **01/2027**, local currency **VND**, cùng ledger FI, tất cả tiền **chưa thuế**, không có tỷ giá, giảm giá, return hay revenue recognition bổ sung ngoài khoản accrual đã nêu.

### 9.1. Dữ liệu đầu vào

| Thành phần | Dữ kiện |
|---|---|
| Hóa đơn SD đã post FI trước 18:00 ngày 31/01/2027 | **9 billing**, mỗi billing **100.000.000 VND**, tổng **900.000.000 VND** |
| Hóa đơn SD thứ mười đã post FI lúc 21:00 cùng ngày | **100.000.000 VND** |
| Billing khác vẫn bị block chuyển FI tại 23:59 | **150.000.000 VND**; chưa có FI posting |
| Billing bị hủy | **200.000.000 VND**; cần loại theo quy tắc doanh thu thuần |
| FI adjustment đã post lúc 22:00 cùng ngày | **+50.000.000 VND** doanh thu dồn tích hợp lệ, **không có billing SD tương ứng** |
| SAC import model | Lần tải thành công cuối lúc **18:00 ngày 31/01/2027**, lấy các billing đã post FI tại thời điểm đó |
| SAC Budget version | Budget doanh thu **1.200.000.000 VND** cho C001, 01/2027, đã phê duyệt |
| Mốc kiểm chứng | Chụp số cuối kỳ lúc **23:59 ngày 31/01/2027**, sau tất cả các sự kiện trên |

### 9.2. Bốn câu trả lời và nguồn phù hợp

| Màn hình hoặc câu hỏi | Giá trị (VND) | Vì sao đúng với định nghĩa |
|---|---:|---|
| **SD billing đã chuyển FI**, không gồm hủy | **1.000.000.000** | 9 × 100.000.000 + 1 × 100.000.000 |
| **SD billing còn hiệu lực đã lập**, gồm dòng block FI | **1.150.000.000** | 1.000.000.000 đã post + 150.000.000 pending |
| **FI doanh thu ghi sổ đã post** theo định nghĩa gồm accrual | **1.050.000.000** | 1.000.000.000 từ SD + 50.000.000 FI adjustment |
| **SAC import dashboard** lúc 23:59 nhưng chưa refresh sau 18:00 | **900.000.000** | Snapshot chỉ có 9 hóa đơn đã post trước 18:00 |
| **SAC Budget version** | **1.200.000.000** | Số kế hoạch được duyệt, không phải doanh thu thực tế |

**Billing 200.000.000 VND đã hủy không được cộng như một doanh thu còn hiệu lực.** Khi truy bảng dòng chứng từ thật, phải kiểm tra trạng thái cancellation và các chứng từ bù/đảo để tính net đúng, tránh vừa loại bản gốc vừa trừ chứng từ đảo lần nữa.

### 9.3. Cách đối soát từ dashboard về chứng từ

~~~text
SD billing hợp lệ đã lập:                  1.150.000.000 VND
Trừ billing chưa post FI:                   -150.000.000 VND
SD billing đã chuyển FI:                   1.000.000.000 VND
Cộng FI accrual đã post, ngoài SD:           +50.000.000 VND
FI posted revenue chuẩn cuối kỳ:           1.050.000.000 VND

SAC import snapshot 18:00:                   900.000.000 VND
Billing post sau snapshot 21:00:            +100.000.000 VND
SAC nguồn SD sau refresh đầy đủ:           1.000.000.000 VND
FI accrual ngoài nguồn SD:                   +50.000.000 VND
Đích so sánh theo FI posted revenue:        1.050.000.000 VND
~~~

**Không thể chỉ nhấn refresh một dataset SD rồi kỳ vọng SAC thành 1.050.000.000 VND.** Refresh SD sẽ làm dữ liệu billing đã post tăng từ 900 triệu lên **1 tỷ**; **50 triệu** còn lại nằm ở FI. Muốn dashboard trả lời câu hỏi về FI posted revenue, phải chuyển sang nguồn FI đã phê duyệt hoặc xây dựng bridge đưa FI adjustment vào model với nguyên tắc tránh đếm trùng.

Ngược lại, nếu analytical query embedded đang dùng **FI journal đúng định nghĩa** và cùng company code, ledger, period, currency, authorization, thời điểm chụp, có thể kỳ vọng giá trị **1.050.000.000 VND**. Nếu query dùng **SD posted billing**, kết quả hợp lý là **1.000.000.000 VND**. Việc tên hai KPI đều là “Revenue” không làm chúng trở thành một chỉ số.

### 9.4. So sánh với Budget: chỉ được tính sau khi đồng nhất Actual

Nếu Actual chuẩn được phê duyệt là **FI posted revenue 1.050.000.000 VND**:

~~~text
Budget 01/2027:                   1.200.000.000 VND
FI Actual 01/2027:                1.050.000.000 VND
Variance Actual - Budget:          -150.000.000 VND
Variance % theo Budget:            -150.000.000 / 1.200.000.000 = -12,5%
~~~

Nếu nhầm snapshot SAC **900.000.000** là Actual cuối kỳ thì báo thiếu hụt **300.000.000 VND (−25%)**, một kết luận sai vì nguồn vừa **thiếu dữ liệu sau 18:00**, vừa **thiếu FI accrual**. Tương tự, không so Budget doanh thu với SD billing chưa chuyển FI 1,15 tỷ để đánh giá hiệu quả kế toán cuối kỳ.

## 10. Quy trình triển khai và kiểm chứng báo cáo

### Bước 1 — Khóa câu hỏi và quyết định định nghĩa KPI

Viết một câu có thể kiểm tra: “**Doanh thu thuần FI đã post** trong company code C001, kỳ 01/2027, ledger được phê duyệt, VND, loại tax, bao gồm FI accrual, loại cancelled/reversed duplicate”. Chỉ khi mô tả đủ thì mới chọn app/query/story. Nếu người dùng thực sự cần **giá trị billing còn mở**, phải đặt tên chỉ số khác.

### Bước 2 — Chọn nguồn có thẩm quyền và xác định grain

Với doanh thu ghi sổ, xác định nguồn FI journal/report phù hợp; với chứng từ nhận hàng, đi từ MM material document; với order backlog, đi từ order/confirmation. Ghi khóa grain trước khi join. Trường hợp một billing item liên kết nhiều journal line items, không join và sum cả hai bên trực tiếp khi chưa kiểm soát cardinality.

### Bước 3 — So mapping tổ chức, đơn vị và thời gian

Xác minh company code, plant, sales area, profit center, partner, material, fiscal calendar và posting period. Ánh xạ currency type/currency code, UoM, debit-credit sign, cancelled/reversal và version. Có quy tắc cho missing values; không tự gán mọi doanh thu không có profit center sang một profit center mặc định nếu chưa được phê duyệt.

### Bước 4 — Thiết kế embedded query hoặc SAC model

- **Embedded analytics:** chọn analytical query/CDS/view được hỗ trợ hoặc đã được kiểm chứng; xác nhận measure aggregation, access control, filters, drill-down và hiệu suất trong môi trường triển khai.
- **SAC live:** ghi rõ nguồn/query, connection, cơ chế authorization, hành vi refresh và chính sách cache tương ứng.
- **SAC import:** xác định incremental/full load, extraction timestamp, load status, transform, mapping, handling reversal/late postings và kế hoạch refresh lại dữ liệu kỳ đã khóa.
- **SAC Planning:** version Actual/Budget/Forecast, quyền ghi/chốt, driver, audit trail, scenario; phân biệt dữ liệu được lập kế hoạch với chứng từ thực tế.

### Bước 5 — Reconcile từng lớp

Đối soát **chứng từ nguồn → query embedded → SAC model → story** theo cùng bộ lọc, khóa, timestamp và mức độ hạt. Làm bridge **missing records, duplicates, wrong period, differing measure, currency, authorization**. Chỉ cho phép tolerance phù hợp với rounding và đặc điểm nghiệp vụ đã được owner duyệt; không giấu sai lệch bằng phép làm tròn trên dashboard.

### Bước 6 — Công bố, vận hành và quản trị thay đổi

Khi KPI được phê duyệt, lưu metric contract version, model/query IDs, data lineage, lịch refresh, evidence số tổng mẫu và người phê duyệt. Khi SAP master, GL mapping, fiscal calendar hoặc biểu thức CDS thay đổi, phải đánh giá lại tác động tới dashboard. Theo dõi lỗi load và last successful refresh; một story mở được nhưng đang dùng dữ liệu cũ vẫn là rủi ro ra quyết định.

## 11. Các sai lệch phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
|---|---|---|
| SAC thấp hơn FI cuối kỳ | Import chưa chạy, late posting, thiếu FI manual adjustment | Last successful refresh, FI journal, phạm vi import |
| SAC khác embedded dù cùng nhãn KPI | Khác source, query, measure, filters hoặc currency | Data lineage và metric contract của hai phía |
| Hai người dùng cùng dashboard thấy tổng khác nhau | Phân quyền company code, model data access, role nguồn | Authorization của từng user và filter được áp dụng |
| KPI revenue tăng dù invoice chưa vào FI | Dùng SD billing created thay cho FI posted | Billing accounting status, document reference |
| Chỉ số bị nhân đôi sau khi thêm customer dimension | Join giữa document header/item/master data tạo quan hệ 1:n | Row count ở grain gốc, uniqueness key và mapping |
| Tháng 01 trên FI khác “January” trong story | Posting date khác document date; fiscal variant khác calendar month | Fiscal calendar, posting period và time dimension |
| Tổng doanh thu bị đội bằng thuế | Dùng gross AR thay cho net revenue | Net amount, tax line và GL mapping |
| Báo cáo kho có 100 EA nhưng “available” 80 EA | 20 EA ở quality/blocked stock | Stock type, batch, plant và tiêu chí availability |
| PP báo hoàn tất nhưng MM chưa có thành phẩm | Production confirmation khác goods receipt | Order status, confirmation, material document |
| Planned sales và actual trùng tên nhưng sai số | Plan version/horizon khác, actual snapshot cũ | Version, approval, Actual source, refresh |
| COGS embedded khác FI | Khác account mapping, costing revaluation, return/reversal | Material document, journal, ledger, cost adjustment |
| KPI vừa đổi sau backfill mà không có giải thích | Late posting/reversal hoặc logic ETL thay đổi | Batch history, snapshot, source records, change log |

**Nguyên tắc điều tra:** đi từ **định nghĩa KPI và dữ liệu đã dùng** đến **tập chứng từ cụ thể**, rồi quay lại mô hình tổng hợp. Không sửa một dashboard bằng phép cộng trừ thủ công trước khi xác định chính xác loại khác biệt.

## 12. Ma trận kiểm thử nghiệp vụ

| Test | Điều kiện | Kết quả mong đợi |
|---|---|---|
| **AN01 – Tra chứng từ** | Người dùng hỏi invoice X đã post FI chưa | Xem trạng thái, accounting doc và reference ở nguồn giao dịch |
| **AN02 – KPI FI** | Query revenue từ FI ledger được duyệt | Đối soát số FI theo cùng ledger, kỳ, currency và account mapping |
| **AN03 – KPI SD** | Query từ billing đã post FI | Kết quả không gồm billing pending/hủy và không tự gồm FI accrual |
| **AN04 – SAC import trễ** | Load lúc 18:00, posting phát sinh sau | Story giữ snapshot cũ; hiển thị last refresh và backlog |
| **AN05 – Refresh vẫn thiếu FI** | SAC import chỉ từ SD, FI adjustment không ở SD | Refresh SD chỉ đến 1 tỷ theo ví dụ; phải chọn nguồn FI để đạt 1,05 tỷ |
| **AN06 – SAC live** | Connection/query phù hợp quyền và scope | Kết quả theo query và độ cập nhật của nguồn, không suy đoán luôn real-time |
| **AN07 – Budget variance** | Budget 1,2 tỷ; FI Actual 1,05 tỷ | Variance −150 triệu, −12,5% theo Budget |
| **AN08 – Pending billing** | Billing 150 triệu chưa release FI | Không cộng vào FI posted revenue |
| **AN09 – Cancelled billing** | Billing 200 triệu bị hủy | Không đếm doanh thu còn hiệu lực; tránh xử lý reversal hai lần |
| **AN10 – Join 1:n** | Một document line nối nhiều bản ghi dimension | Không nhân đôi amount; kiểm tra grain và join |
| **AN11 – Currency** | Có USD, VND và EUR | Tổng hợp cùng currency type và conversion policy; không cộng trực tiếp |
| **AN12 – Fiscal period** | Document date và posting date khác tháng | KPI FI theo posting period; diễn giải bridge kỳ |
| **AN13 – Authorization** | Hai role được cấp quyền khác company codes | Tổng được lọc theo quyền; không hiển thị dữ liệu ngoài phạm vi |
| **AN14 – Late reversal** | Chứng từ kỳ cũ bị đảo hoặc điều chỉnh sau snapshot | Cập nhật/đối soát lại kỳ theo chính sách và đánh dấu thay đổi |
| **AN15 – Plan version** | Scenario chưa duyệt trong SAC | Không ghi nhận là Actual hay phát hành sang thực thi |
| **AN16 – Inventory availability** | 100 EA total, 20 EA quality stock không được giao | KPI available theo định nghĩa là 80 EA nếu không có ràng buộc khác |

## 13. Bài tập tự kiểm tra

### Đề bài

**Câu 1.** Khi kế toán cần biết billing số X đã chuyển FI hay chưa, nên bắt đầu từ báo cáo giao dịch, embedded analytics hay SAC? Vì sao?

**Câu 2.** Theo tình huống mục 9, tính SD billing hợp lệ đã post, SD billing đã lập chưa hủy, FI posted revenue và SAC import snapshot.

**Câu 3.** Vì sao refresh SAC import từ riêng SD billing lên cuối ngày **chưa đủ** để tạo số FI posted revenue 1.050.000.000 VND?

**Câu 4.** Tính variance Actual − Budget và tỷ lệ theo Budget khi Actual chuẩn là FI revenue 1.050.000.000 VND và Budget là 1.200.000.000 VND.

**Câu 5.** Hai nhân viên mở cùng một KPI thấy số khác. Nêu ít nhất năm yếu tố cần kiểm tra trước khi báo lỗi tính toán.

**Câu 6.** Một dashboard SAC ghi “Inventory = 100 EA”, trong khi kho nói chỉ giao được 80 EA. Có mâu thuẫn chắc chắn không? Phải yêu cầu thêm định nghĩa nào?

**Câu 7.** Một story dùng Budget version và một story dùng Forecast version, cả hai đều đặt tên “kế hoạch doanh thu”. Muốn so với Actual, cần xác định các thuộc tính nào?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Bắt đầu bằng **chức năng/báo cáo giao dịch**, tra billing number, accounting status và chứng từ FI tham chiếu. Dashboard tổng hợp không đủ bằng chứng rằng chứng từ X đã post.
2. SD đã post **1.000.000.000 VND**; SD còn hiệu lực đã lập gồm pending **1.150.000.000 VND**; FI gồm 50 triệu accrual **1.050.000.000 VND**; SAC snapshot **900.000.000 VND**.
3. Nguồn SD chỉ gồm billing đã post **1.000.000.000 VND** sau refresh; **50.000.000 VND** là adjustment trực tiếp ở FI. Phải bổ sung dữ liệu FI hoặc dùng FI làm nguồn chuẩn, tránh đếm trùng.
4. Variance = **1.050.000.000 − 1.200.000.000 = −150.000.000 VND**; tỷ lệ = **−150.000.000 / 1.200.000.000 = −12,5%**.
5. Source/query, company code/ledger, period/date basis, currency type, measure/aggregation, status filters, last refresh, authorization, joins/grain và version.
6. **Chưa chắc.** “Total inventory” có thể gồm cả quality/blocked stock; “available to ship” có thể chỉ là 80 EA. Cần thống nhất stock type, material–plant–storage location, batch, time và điều kiện ATP.
7. Cần **version ID, approval status, time horizon, grain, company code/org, currency, assumptions, snapshot**, và nguồn Actual. Không dùng Forecast chưa duyệt thay Budget đã duyệt mà không công bố.

</details>

## 14. Checklist công bố báo cáo và kế hoạch

- [ ] Mỗi dashboard/KPI có **business question**, metric ID, owner và công thức được phê duyệt.
- [ ] Xác định đúng **nguồn số liệu chuẩn** theo từng chỉ số, phân biệt nghiệp vụ SD/MM/PP/QM và FI/CO.
- [ ] Có định nghĩa **grain, dimensions, status, sign, period, currency/UoM, filters** đủ tái lập kết quả.
- [ ] Mô hình embedded analytics dùng **view/query được hỗ trợ** và đã kiểm tra joins, aggregation, access control.
- [ ] SAC xác định rõ **live/import, connection, refresh timestamp, transformation, version** và quyền truy cập.
- [ ] Chỉ tiêu Actual/Budget/Forecast không trộn lẫn; kịch bản chưa duyệt không được coi là actual hoặc thực thi.
- [ ] Có **reconciliation bridge** từ số tổng tới chứng từ nguồn, gồm pending, cancelled, reversal, late posting và FI adjustment.
- [ ] Kiểm tra dữ liệu do các role khác nhau truy cập để giải thích khác biệt do phân quyền.
- [ ] Có test cases cho số liệu trễ, dữ liệu trùng, ngày khác kỳ, quy đổi tiền tệ và phân bổ theo tổ chức.
- [ ] Lưu snapshot, query/model version, bằng chứng so khớp, owner và lịch xem lại khi master/cấu hình thay đổi.

**Ghi nhớ:** báo cáo giao dịch trả lời **chứng từ đã xảy ra ra sao**, embedded analytics cho phép nhìn **KPI từ mô hình nghiệp vụ S/4HANA**, còn SAC hỗ trợ **phân tích rộng hơn và lập kế hoạch** theo các nguồn và phiên bản được kết nối. Chất lượng quyết định không đến từ tên công cụ mà từ khả năng giải thích **câu hỏi đang đo, nguồn nào chịu trách nhiệm, định nghĩa nào được dùng, dữ liệu cập nhật đến đâu và số tổng lần về được chứng từ nào**.
