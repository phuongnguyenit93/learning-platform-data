# Kiểm tra dữ liệu nhập hoặc live connection, thời điểm cập nhật và phạm vi phân quyền tại nguồn cùng SAC

## 1. Mục tiêu, phạm vi và câu hỏi nghiệp vụ

Trong chương **Phân tích và kế hoạch**, SAP Analytics Cloud (**SAC**) có thể hiển thị dữ liệu từ SAP S/4HANA, SAP BW, SAP HANA, SAP Datasphere hoặc nguồn dữ liệu khác theo phương thức **nhập dữ liệu (import/acquired data)** hoặc **kết nối live (live connection)** khi nguồn và phiên bản hỗ trợ. Hai báo cáo cùng tên chỉ tiêu, cùng material hoặc company code vẫn có thể khác nhau vì **khác thời điểm cập nhật, lớp chuyển đổi, bộ lọc, phiên bản kế hoạch, đơn vị tiền tệ hoặc danh tính dùng để truy vấn**.

Đối với **SAP_FUNCTIONAL**, nhiệm vụ không chỉ là mở dashboard và xem số. Người kiểm chứng cần đối chiếu **dữ liệu chủ, chứng từ và bút toán** giữa FI/CO, MM, SD, PP cùng mô hình phân tích; truy nguồn từ chứng từ đã hạch toán tới query/model, kết quả hiển thị trên SAC và quyền người dùng. Bài này hướng dẫn cách nhận biết một sai lệch là do **thời điểm dữ liệu**, **định nghĩa chỉ tiêu**, **đường kết nối** hay **phân quyền tại nguồn/SAC**.

Học xong, người đọc có thể:

1. Phân biệt rõ dữ liệu **được sao chép vào SAC** và dữ liệu **được truy vấn live tại nguồn**.
2. Xác định **nguồn, mô hình, biến/bộ lọc, ngày cut-off, lần tải thành công và cache** liên quan tới một con số.
3. Thiết kế kiểm thử phân quyền tại **nguồn dữ liệu**, **connection/identity** và **SAC content/model/data access control**.
4. Đối chiếu số chứng từ, lượng, giá trị, currency và kỳ tài chính từ nguồn lên SAC mà không cộng nhầm dữ liệu kế hoạch với thực tế.
5. Phân loại sự cố, thu bằng chứng, khắc phục đúng tầng và kiểm thử lại không làm lộ dữ liệu.

**Lưu ý phiên bản:** Tên màn hình, loại live source, khả năng quản lý import job, live query, data access control, single sign-on (SSO), cache, planning và write-back phụ thuộc phiên bản SAC, loại model, loại connection, nguồn và chính sách tenant. Các mã, số và ngày trong bài là **giả định học tập**, không phải dữ liệu nội bộ hoặc cấu hình SAP mặc định.

## 2. Bản đồ kiến trúc: dữ liệu đi qua những tầng nào?

### 2.1. Đường import và đường live

~~~mermaid
flowchart TD
    A[Chứng từ FI/CO, MM, SD, PP tại hệ thống nguồn] --> B[CDS view / BW query / HANA view / API / dataset]
    B --> C{Kiểu kết nối SAC?}
    C -->|Import / acquired| D[Extraction, transform, mapping]
    D --> E[SAC model lưu snapshot đã nhập]
    E --> F[Story, table, chart và planning model nếu áp dụng]
    C -->|Live| G[Connection và định danh truy vấn]
    G --> H[Query thực thi tại nguồn, có thể qua cache]
    H --> I[Story hoặc live model/view trên SAC]
    J[Quyền dữ liệu tại nguồn] --> B
    K[Quyền content/model và data access tại SAC] --> F
    K --> I
    L[SSO hoặc technical/service credential] --> G
~~~

**Điểm khác biệt cốt lõi:** với import, SAC lưu **bản sao/snapshot dữ liệu được nạp** vào model; phân quyền nguồn được thực thi khi truy xuất để nạp, rồi quyền truy cập **dữ liệu đã nhập** phải được kiểm soát tại SAC. Với live, truy vấn phân tích được thực thi ở backend theo connection/identity đang dùng và các cơ chế cache phù hợp; quyền dữ liệu tại nguồn có thể được kiểm tra theo **người dùng đích** nếu sử dụng cơ chế SSO/delegation đúng hoặc theo **technical identity** nếu kiến trúc dùng tài khoản chung. Không mặc định live luôn bảo đảm user-specific row security.

**Không đồng nhất kết nối live với “không một byte dữ liệu nào đi qua/lưu ở SAC”.** Metadata, trạng thái phiên, cache và thông tin cần thiết cho hiển thị có thể được xử lý tùy loại kết nối; cần xem kiến trúc bảo mật/retention cụ thể. Tuy nhiên, live **không phải cơ chế lập lịch sao chép toàn bộ dữ liệu vào imported model**.

### 2.2. Các đối tượng cần định danh

| Tầng | Cần ghi trong hồ sơ | Lỗi dễ gặp |
|---|---|---|
| **Nguồn nghiệp vụ** | System/tenant/client, company code, plant, ledger, fiscal year, posting status | So dữ liệu hai client hoặc hai company code |
| **Đối tượng nguồn** | CDS analytical query, BW query, HANA calculation view, SQL view/API hoặc file, tên/version | So query có logic khác bảng giao dịch gốc |
| **Connection** | Connection type, live/import mode, host/tenant, authentication method, principal | Một connection dùng service account quyền quá rộng |
| **Import job/data preparation** | Source filters, mapping, full/incremental strategy, lần chạy, row counts, lỗi | Import thiếu dữ liệu hoặc nạp trùng |
| **SAC model** | Model type, dimensions, measures, key properties, units/currencies, versions, data access | Sai grain, join/aggregation, member permissions |
| **Story/analytic application** | Page, widget, measure, variable, filter, input control, linked analysis, calculation | Chỉ tiêu cùng tên nhưng khác bộ lọc |
| **Người dùng** | SAC user/role/team, source identity và scope dữ liệu có quyền | Dùng account quản trị để kiểm thử thay cho người dùng thật |
| **Thời điểm** | Source posting/refresh, extraction timestamp, job completion, query execution, timezone | Gán “Last updated” của story thành mốc dữ liệu nguồn |

## 3. So sánh import và live connection

| Tiêu chí | Import / acquired data | Live connection |
|---|---|---|
| **Nơi thực thi truy vấn dữ liệu phân tích chính** | Nguồn được truy vấn khi nạp; story thường dùng dữ liệu đã vào SAC model | Truy vấn thường thực hiện tại hệ thống nguồn khi story lấy dữ liệu |
| **Dữ liệu trong SAC** | Có bản dữ liệu đã nạp, chịu chính sách lưu giữ/bảo mật của SAC | Không phải imported snapshot toàn bộ; cache/metadata và xử lý phụ thuộc connection |
| **Khi nguồn có giao dịch mới** | Chưa thấy cho tới khi một lần nạp phù hợp hoàn tất và dữ liệu được cập nhật | Có thể thấy khi query mới được thực thi và backend/cache phản ánh giao dịch |
| **Cơ chế cập nhật** | Import job thủ công, scheduled hoặc điều khiển qua tích hợp tùy nguồn | Query/refresh story/widget, invalidation hoặc quy tắc cache; không phải nạp dataset vào model |
| **Quyền dữ liệu nguồn** | Áp dụng tại lúc extraction theo identity có quyền chạy; không tự tái áp dụng cho bản sao đã nhập | Có thể áp dụng theo người dùng SSO hoặc tài khoản chung, tùy mô hình xác thực |
| **Quyền dữ liệu SAC** | Quyền model/content và dimension-based access control rất quan trọng để giới hạn bản nhập | Quyền vào story/model vẫn cần; quyền dòng phía nguồn tùy identity và mô hình live |
| **Chức năng mô hình hóa/lập kế hoạch** | Hỗ trợ các khả năng modeling/planning của imported model tùy license/model | Không mặc định cho phép chỉnh trực tiếp số liệu nguồn; một số mô hình live có khả năng chuyên biệt |
| **Điểm mạnh** | Snapshot ổn định theo lần nạp, biến đổi/mashup, quản lý dữ liệu và lập kế hoạch trong SAC khi hỗ trợ | Tiếp cận dữ liệu nguồn gần thời điểm truy vấn, giữ nhiều logic tính toán/authorization ở backend |
| **Rủi ro chính** | Stale data, duplicate/partial load, data copied rộng hơn quyền, sai transformation | Lỗi SSO/network/source query, timeout, cache, quyền nguồn khác giữa người dùng |

Một báo cáo **nhập dữ liệu** có thể đúng theo ảnh chụp lúc 09:00 nhưng không đúng số thực tế lúc 10:30. Một báo cáo **live** có thể được làm mới lúc 10:30 mà vẫn chưa thấy chứng từ nếu nguồn chưa ghi sổ, query lọc khác, dữ liệu ở backend còn cache hoặc quyền không cho thấy chứng từ đó.

## 4. Chuẩn hóa định nghĩa dữ liệu trước khi đối chiếu

### 4.1. “Một con số” phải có khóa nghiệp vụ

Trong FI/CO, MM, SD hoặc PP, cùng một nhãn “doanh thu”, “giá trị mua hàng” hay “tồn kho” có thể có nhiều cách tính. Hồ sơ đối chiếu tối thiểu cần:

| Nhóm | Ví dụ câu hỏi |
|---|---|
| **Kỳ** | Fiscal year variant nào, fiscal period, posting date, document date và cut-off timestamp nào? |
| **Phạm vi tổ chức** | Company code, controlling area, profit center, plant, sales organization hoặc business unit nào? |
| **Loại chứng từ** | Chỉ posted accounting documents hay có parked, reversed, billing chưa chuyển FI, planned orders? |
| **Kế toán** | Ledger, G/L range, valuation view, document currency/local/group currency, exchange rate và dấu Nợ/Có? |
| **Vật tư/khối lượng** | Material, batch, stock type, base UoM, đơn vị chuyển đổi, ownership, valuation area? |
| **Measures** | Net revenue hay gross, có thuế/chiết khấu/returns không; giá trị có cộng đúng theo grain? |
| **Time/versions** | Actual vs budget/forecast, public/private planning version, snapshot date, write-back status? |
| **Filters** | Source variable, query prompt, story/page/widget filter, input control, hierarchy node và data access filter? |

**Dữ liệu master có hiệu lực theo thời gian** cũng làm lệch kết quả: profit center assignment, cost center hierarchy, material group, tổ chức bán hàng hoặc company-code mapping có thể thay đổi. Một snapshot import tại ngày cũ dùng giá trị dimension khác query live hôm nay. Phải xác định business key và valid-from/valid-to thay vì chỉ dựa vào description.

### 4.2. Định nghĩa grain và phép tổng hợp

Giả sử nguồn chứa mỗi dòng là **một FI line item**, còn report SAC muốn thể hiện **doanh thu theo company code/tháng**. Phải xác định:

~~~text
Business key (ví dụ):
  system + company code + fiscal year + accounting document
  + line item + ledger/currency type (nếu áp dụng)

Value rule:
  Chỉ các dòng và tài khoản đáp ứng định nghĩa KPI
  + dấu/đơn vị tiền đúng
  + bản ghi đảo/reversal theo quy tắc công bố

Group by:
  fiscal period + company code + reporting currency
~~~

Không cộng trùng dữ liệu khi join line item với một bảng **one-to-many** như nhiều phân bổ/hierarchy/partner records. Cùng một fact xuất hiện hai lần trong imported model sẽ cho tổng tăng ngay cả khi import job báo *success*. Cần kiểm tra unique business key, row count, distinct document count và tổng theo dimension độc lập.

## 5. Kiểm tra nhập dữ liệu (import/acquisition)

### 5.1. Các giai đoạn tải

~~~mermaid
flowchart TD
    A[Chọn source và extraction identity] --> B[Chọn query, fields, filters, parameters]
    B --> C[Đọc dữ liệu tại cut-off]
    C --> D[Transform: mapping, join, currencies, units]
    D --> E[Load vào SAC model]
    E --> F{Job thành công đủ dữ liệu?}
    F -->|Không| G[Kiểm tra log, reject, missing, duplicate, partial load]
    F -->|Có| H[Đối chiếu row count và control totals]
    H --> I[Kiểm tra version, DAC và story filters]
    I --> J[Publish/cho người dùng xem theo quyền]
~~~

Một import có thể được cấu hình **full replace**, **append**, **upsert/merge** hoặc dạng cập nhật khác tùy connector/model/job. Tên lựa chọn cụ thể không đồng nhất trên mọi màn hình SAC. Phải xác định **khóa duy nhất và hành vi xử lý bản ghi sửa/đảo**; nếu chỉ append cùng dữ liệu hai lần, tổng có thể bị nhân đôi.

### 5.2. Checklist cho một data acquisition job

1. **Nguồn chính xác:** system/tenant/client, query/view/API/file version, chủ sở hữu dữ liệu, lịch và timezone.
2. **Principal đang đọc dữ liệu:** technical user, delegated user hoặc account tích hợp; quyền trên source query và hàng dữ liệu.
3. **Source filters:** company code, plant, fiscal year/period, ledger, status, updated-at, currency type; có parameter default làm mất dữ liệu không?
4. **Granularity:** một dòng là document header, line item, material-period hay aggregated KPI? Join có nhân bản dòng không?
5. **Transformation:** mapping dimension key, unit/currency conversion, timezone/date format, null/zero handling, sign of debit/credit, valid master-data member.
6. **Load mode:** full replacement/incremental, delete propagation, change capture, bản ghi reversal, retry/idempotency và khóa deduplication.
7. **Scheduling:** thời điểm bắt đầu/kết thúc, timezone, dependency upstream ETL/replication/period close, retry policy.
8. **Job logs:** success/failed/partial, rows read/loaded/rejected, lỗi data mapping, cảnh báo limit hoặc timeout.
9. **Post-load:** lượng ở source và SAC theo cùng cutoff, control totals theo company code/period, quyền member/data access.
10. **Lịch sử tải:** lần tải thành công gần nhất khác lần tải được lên lịch gần nhất; có ai thay đổi mapping sau lần tải đó không?

**Cần phân biệt ba mốc:** *source data as-of time* (dữ liệu được chụp đến thời điểm nào), *job completion time* (việc nạp hoàn tất lúc nào) và *story last opened/refreshed time* (người dùng nhìn dashboard lúc nào). Job kết thúc lúc 10:00 **không chứng minh** dữ liệu chứa mọi giao dịch được ghi vào nguồn trước 10:00 nếu extraction snapshot đã khóa từ 09:00.

### 5.3. Tránh kết luận “job successful = số liệu đúng”

| Kết quả job | Lỗi vẫn có thể tồn tại | Kiểm chứng cần làm |
|---|---|---|
| Success | Source filter bỏ sót company code hoặc period | So phạm vi filter, control total theo tổ chức/kỳ |
| Success | Data model join nhân bản transaction | Distinct business keys, row counts trước/sau transform |
| Success | Incremental không bắt được reversal/deletion | So changed/deleted keys và số dư kỳ |
| Success | User đọc dataset nhập sẵn đã lỗi thời | Source as-of, load completion, refresh schedule |
| Success | Service account nạp nhiều công ty hơn nhu cầu | Kiểm tra tenant/model/DAC và user-level visibility |
| Partial/failed | Chỉ một phần dữ liệu được ghi hoặc job rollback tùy cơ chế | Kiểm tra log, trạng thái model, đối chiếu full sau retry |

Không tự đặt ngưỡng “lệch nhỏ bỏ qua” cho finance nếu chưa được phê duyệt. Có thể so cả **count, quantity, amount, distinct keys** để phát hiện lỗi mà chỉ so tổng tiền bỏ sót.

## 6. Kiểm tra live connection và kết quả truy vấn

### 6.1. Đường đi của yêu cầu live

Với live connection, người dùng mở story có thể kích hoạt query ở backend qua kết nối được định nghĩa. Các bước chức năng để kiểm tra:

1. Story/widget nào đang dùng **live model/source**? Có widget khác lại dùng imported model không?
2. Connection trỏ đúng **production/test tenant, system ID/client và analytical view/query** không?
3. Ai thực sự truy vấn nguồn: **SSO user**, principal được ủy quyền hay **service/technical identity**?
4. Nguồn áp dụng **analytic privileges/BW authorizations/CDS authorization checks** hay row filters nào cho principal đó?
5. Query variables, hierarchy, key date, source filters, default values, unit/currency, aggregation và fiscal period có khớp so sánh không?
6. Request có trả về dữ liệu mới từ backend hay cache/session/query result theo cơ chế đang dùng?
7. Có message **authorization denied**, 403, connection error, SSO token, certificate, proxy/CORS, query timeout, data limit hay không?
8. SAC role/share permissions có cho người dùng mở story/model/connection cần thiết không?

**Không mặc định refresh trình duyệt là đủ.** Trong mô hình live, nút refresh có thể yêu cầu widget/query chạy lại; nhưng cache backend, refresh của nguồn, quá trình BW process chain, replication hoặc query invalidation vẫn có thể quyết định số hiện tại. Cần kiểm tra bằng một **giao dịch mẫu đã được xác nhận posted** và mốc nguồn.

### 6.2. Danh mục sự cố live

| Biểu hiện | Khả năng | Cách xác minh |
|---|---|---|
| Story mở được nhưng chart trắng | Query trả 0 rows do authorization/filter, biến chưa nhập, source unavailable | Xem query execution và filters, user tại nguồn |
| User A thấy dữ liệu, user B không thấy | Khác BW/HANA/CDS privileges hoặc SAC permissions, SSO mapping | So source identity, role, data scope, input controls |
| Live thấy dữ liệu cũ sau refresh | Backend cache, delayed replication/process chain, query refresh chưa thực thi | So source posted data và backend analytic query cùng timestamp |
| Số live khác FI report | Query measure, date, ledger, currency, hierarchy, excluded reversals | Drill-down document/sample rows và KPI definition |
| Query chậm/timeout | Backend query, authorization, network, complexity, large hierarchy | Query runtime tại nguồn, network trace/log có kiểm soát |
| Cùng story khác số giữa hai user | Có thể là đúng vì **row-level security** | Test user A/B đối chiếu allowed company codes |
| Cùng user khác số giữa các widget | Widget filters, data source, live/import mix, calculated measure | So từng widget, không chỉ story-level filters |

Trong SAP BTP hoặc môi trường có cloud connector/network tunnel, đường mạng và trust/SSO cũng cần được kiểm tra bởi đội platform/integration. Không giải quyết **authorization error** bằng cách cấp quyền toàn bộ hệ thống hoặc dùng tài khoản admin để né kiểm soát.

## 7. Phân quyền hai lớp: nguồn và SAC

### 7.1. Ba câu hỏi phân biệt

**Một – Có mở được nội dung SAC không?** Người dùng cần role/privilege để truy cập story, model, folder/team và connection theo thiết kế; share story không đồng nghĩa cấp mọi quyền truy cập source.

**Hai – Người dùng được xem những dòng dữ liệu nào?** Với live dùng SSO per-user, kiểm soát dữ liệu thường được thực thi ở backend (chẳng hạn authorization object ở BW, analytic privilege tại HANA, CDS access control theo nguồn). Với imported model, dữ liệu đã được nạp cần có cơ chế data access/member security phù hợp tại SAC.

**Ba – Identity nào đã nạp hoặc đang truy vấn?** Nếu dùng một technical/service account có phạm vi rộng thì kết quả truy vấn/nạp có thể rộng hơn quyền của người dùng cuối ở nguồn. Cần đánh giá và chứng minh bộ lọc/role tại SAC hoặc chọn kiến trúc identity an toàn, không suy rằng quyền nguồn của từng người dùng tự bảo vệ một bản dữ liệu import.

### 7.2. Ma trận kiểm soát

| Kiểu truy cập | Tầng nguồn | Tầng SAC | Hệ quả cần kiểm chứng |
|---|---|---|---|
| **Import bằng service account** | Account nạp có thể đọc C100 + C200 | Model/DAC và quyền story phải chặn C200 đối với user C100 | Source revoke một end-user **không tự thu hồi** dữ liệu đã sao chép vào SAC |
| **Import bằng user có quyền hẹp** | Chỉ đọc C100 ở lần nạp | SAC vẫn cần quyền model/story và kiểm soát ai xem bản snapshot | Người khác trong SAC có thể thấy C100 nếu dataset được chia sẻ rộng; không tái kiểm quyền nguồn cho mỗi lượt xem |
| **Live + user-specific SSO** | Principal A được nguồn cho C100, principal B được cho C200 | SAC quyền mở nội dung; filter còn có thể thu hẹp kết quả | Filter SAC không thể cấp quyền xem hàng mà nguồn đã từ chối |
| **Live + shared technical identity** | Service principal đọc C100 + C200 | Kiểm soát bổ sung ở SAC/model/query nếu được hỗ trợ | Không được tuyên bố row-level quyền nguồn của A/B đang tự áp dụng; cần xác minh cơ chế chính xác |
| **Story viewer không có model/connection quyền cần thiết** | Có thể được nguồn cho đọc | SAC từ chối nội dung hoặc query không chạy | Phân biệt lỗi SAC access với lỗi nguồn |

Tên và khả năng của data access control ở SAC khác nhau theo loại model/dimension và phiên bản; không áp một công thức DAC import lên mọi live model. Các role như **viewer/modeler/planner** là vai trò minh họa; quyền thực tế do SAC security role và privilege được cấu hình.

### 7.3. Các lớp quyền cần lưu trong test evidence

| Tầng | Bằng chứng |
|---|---|
| **SAC identity** | User ID, team/role, quyền story/model/folder, share links, dữ liệu truy cập |
| **SAC data security** | Dimension data access control, member read/write, version access/locks nếu planning |
| **Connection principal** | SSO mapping/technical credential được dùng, môi trường/tenant đích |
| **Nguồn** | Source roles/analytic privileges/BW authorizations/CDS authorization tại đúng principal |
| **Query** | Input variables/filters, company-code restriction, row count/amount hợp lệ |
| **Audit** | Người thay đổi permission, thời điểm thay đổi, kiểm thử lại khi role bị thu hồi |

**Nguyên tắc least privilege:** không sử dụng login quyền cao để “chứng minh” người dùng nghiệp vụ có quyền; thử nghiệm phải thực hiện bằng user/identity **đại diện đúng role** với dữ liệu kiểm thử được phép, tránh tiết lộ bản ghi ngoài phạm vi.

## 8. Ba đồng hồ dữ liệu: posting, extraction và viewing

### 8.1. Các thời điểm quan trọng

| Thời điểm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Business event time** | Khi giao dịch thật xảy ra | Hàng giao hoặc dịch vụ thực hiện |
| **Posting date/fiscal period** | Kỳ hạch toán của FI/MM/SD/PP | Chứng từ 16/12 nhưng thuộc fiscal period 12 |
| **Entry/change timestamp** | Khi dữ liệu được tạo/sửa/đảo trên nguồn | Late posting sau lần nạp |
| **Replication/ETL ready time** | Khi hệ thống phân tích nguồn đã nhận cập nhật | BW load/process chain hoặc replication hoàn tất |
| **Extraction snapshot time** | Dữ liệu được chụp đến đâu cho import job | 09:00 |
| **Import job start/end** | Lúc tác vụ nạp chạy và hoàn tất | 09:05–09:10 |
| **Live query execution time** | Khi truy vấn được gửi tới backend | 10:30 |
| **Last story open/refresh time** | Lúc giao diện SAC được làm mới | 10:31 |
| **Backend/frontend cache age** | Thông tin còn đang được cache từ khi nào | Có thể khác query execution time |

**Không đồng nhất:** user bấm Refresh lúc **10:31** không đồng nghĩa dữ liệu nguồn được cập nhật tới **10:31**. Cũng không có cơ sở lấy **posting date** làm dấu hiệu “đã có mặt trong mô hình import”: bút toán có thể được nhập lúc 10:15 với posting date thuộc ngày trước.

### 8.2. Vấn đề late posting và backdated transactions

Nếu job incremental dựa vào **posting date >= hôm nay**, một chứng từ tạo ngày 10/01 nhưng posting date 31/12 có thể bị bỏ sót. Thiết kế incremental đúng phải xem đặc tính **change timestamp, delta capability, deletion/reversal và backposting** của nguồn, không chỉ nhìn ngày hạch toán. Một số nguồn không cung cấp delta đáng tin cậy; cần full refresh hoặc phương pháp reconciliation phù hợp.

Không tự cam kết story tự có dữ liệu mới chỉ vì source đã ghi sổ. Cần kiểm tra **source posting → replicated data availability → import/live query → SAC filters** theo thứ tự.

## 9. Kịch bản số học thống nhất cho kiểm chứng

### 9.1. Dữ liệu nguồn trước và sau thời điểm cập nhật

Giả sử hệ thống SAP S/4HANA nguồn **SRC-PROD-01**, analytical query **ZFI_SALES_RECON_Q**, công ty hạch toán bằng **VND**. Query được thiết kế hiển thị **doanh thu thuần đã ghi sổ** theo company code và fiscal period; không có thuế, discount, đảo chứng từ hoặc currency conversion khác trong số liệu mô phỏng. Mỗi dòng của query trong ví dụ là **một document được tính một lần**. Hai company code thuộc cùng một kỳ và có quyền sở hữu dữ liệu độc lập.

**Snapshot nguồn lúc 09:00 ngày 16/12/2026:**

| Company code | Số chứng từ | Doanh thu thuần (VND) |
|---|---:|---:|
| **C100** | 120 | **2.400.000.000** |
| **C200** | 30 | **600.000.000** |
| **Tổng** | **150** | **3.000.000.000** |

Lúc **10:15** có thêm **10 chứng từ đã ghi sổ cho C100**, tổng **200.000.000 VND**. Không có chứng từ đảo/sửa nào khác.

**Nguồn sau 10:15, đối chiếu lúc 10:30:**

| Company code | Số chứng từ | Doanh thu thuần (VND) |
|---|---:|---:|
| **C100** | **130** | **2.600.000.000** |
| **C200** | **30** | **600.000.000** |
| **Tổng** | **160** | **3.200.000.000** |

Đây là dữ liệu **giả lập với cùng source query, filter, ledger, kỳ và UoM**. Không gộp các lần chạy như các giao dịch mới: 160 là tổng **sau cập nhật**, không phải 150 + 160.

### 9.2. Kiểm tra imported SAC model

Giả sử một import job nạp snapshot **09:00**, hoàn tất **09:10**, gồm full load 150 chứng từ và 3.000.000.000 VND, không bị lỗi transformation. Người dùng mở story lúc **10:30**:

~~~text
Source after new postings (10:30)  = 160 records / 3.200.000.000 VND
SAC imported snapshot (09:00)      = 150 records / 3.000.000.000 VND
Expected freshness delta           =  10 records /   200.000.000 VND
~~~

Chênh lệch **200.000.000 VND** không nhất thiết là “lỗi tính toán SAC”. Trước tiên kiểm tra snapshot source, load completion, schedule, bộ lọc, log và thời điểm query gốc thực có số mới.

Giả sử **11:00** có một import full refresh thành công, nạp đúng 160 chứng từ/3.200.000.000 VND, không trùng và không lọc thiếu. Sau đó, nếu user có quyền xem cả hai company code và không có filter khác, tổng model phải là **3.200.000.000 VND**. Nếu vẫn thấy 3.000.000.000, kiểm tra story/model/version/filter/cache và liệu job thực sự cập nhật **đúng model** được story dùng không.

### 9.3. Kiểm tra live SAC model

Giả sử một story khác dùng **live connection** trỏ cùng query, chạy lúc **10:30**, nguồn đã được cập nhật và không bị cache hoặc quyền giới hạn:

~~~text
Live query 10:30:
  C100 = 130 docs / 2.600.000.000 VND
  C200 =  30 docs /   600.000.000 VND
  TOTAL =160 docs / 3.200.000.000 VND
~~~

**Nếu live cũng trả 3.000.000.000**, chưa đủ kết luận connection sai: kiểm tra query executed timestamp, backend data availability, filters/variables, source authorization và caching. Nếu nguồn thực sự mới có 160 nhưng live chỉ trả 150 cho admin có cùng scope/filter, lúc đó tiếp tục điều tra query/caching/connection.

### 9.4. Giải thích chênh lệch có chiều

~~~text
Difference = SAC value - comparable source value

Import 09:00 viewed at 10:30:
  3.000.000.000 - 3.200.000.000 = -200.000.000 VND

Live 10:30 with matching scope and fresh query:
  3.200.000.000 - 3.200.000.000 = 0 VND
~~~

Luôn ghi **chiều trừ**. Không quy dấu âm thành “thiếu doanh thu” nếu chỉ do report còn giữ bản snapshot cũ; phân loại đúng là **freshness/timing difference** và xác nhận mức độ chấp nhận với người sở hữu báo cáo.

## 10. Kịch bản phân quyền C100/C200 tại nguồn và SAC

### 10.1. Ma trận người dùng giả định

| Principal | Quyền nguồn theo thiết kế | Quyền SAC theo thiết kế |
|---|---|---|
| **USER-A** | Chỉ C100 | Xem story và **chỉ dữ liệu C100** |
| **USER-B** | Chỉ C200 | Xem story và **chỉ dữ liệu C200** |
| **FIN-CONTROL** | C100 + C200 | Xem báo cáo tổng hợp của hai company code |
| **SVC-IMPORT** | C100 + C200 để nạp dataset kiểm thử | Không phải end-user; thông tin đăng nhập và quyền phải được kiểm soát |

Với dữ liệu **sau 10:15**, nếu mọi lọc và quyền đúng:

| Người dùng | Số chứng từ được phép thấy | Doanh thu được phép thấy |
|---|---:|---:|
| USER-A | **130** | **2.600.000.000 VND** |
| USER-B | **30** | **600.000.000 VND** |
| FIN-CONTROL | **160** | **3.200.000.000 VND** |

**Live với SSO per-user:** nếu query được backend xác thực và kiểm soát theo từng người đúng như ma trận, giới hạn C100/C200 được thực thi ở nguồn. Một story có nút lọc “C200” không thể cấp quyền C200 cho USER-A; số hiển thị có thể bằng 0 hoặc nguồn từ chối theo thiết kế.

**Import dùng SVC-IMPORT:** cả C100 và C200 đã có trong snapshot SAC. Sau full refresh 11:00, cần cấu hình data access theo company-code dimension, quyền model, story/folder/team và kiểm tra bằng từng user. Nếu USER-A được cấp nhầm quyền xem cả hai company code trên imported model, người này **có thể thấy số C200** mặc dù tài khoản USER-A không có quyền C200 tại nguồn. Đây là **sự cố an toàn dữ liệu**, không phải khác biệt chấp nhận được.

### 10.2. Vì sao revocation ở nguồn chưa đủ?

Giả sử lúc 12:00 Finance thu hồi quyền C100 của USER-A tại hệ thống nguồn:

| Kiểu model | Kỳ vọng sau khi thu hồi |
|---|---|
| **Live + effective user-specific authorization** | Truy vấn mới theo USER-A không được trả C100, sau khi xử lý session/cache theo quy trình |
| **Import dùng service account** | Dataset C100 vẫn nằm trong SAC cho tới khi xóa/refresh phù hợp; nếu SAC DAC và quyền share của USER-A chưa đổi, người này có thể vẫn xem được dữ liệu đã nhập |
| **Live dùng shared credential quyền rộng** | Không được khẳng định revoke USER-A ở source sẽ chặn C100; phải kiểm tra credential thực và cách thực thi data access |

Do vậy quy trình offboarding/revocation cần **cả nguồn, connection principal, SAC roles/teams, model/story permission, DAC và dữ liệu đã xuất/tải về** theo chính sách. Trường hợp bản dữ liệu xuất ra file ngoài SAC không tự bị thu hồi sau khi đổi quyền.

### 10.3. Ma trận kiểm thử âm tính

| Kiểm tra | Kỳ vọng |
|---|---|
| USER-A mở C200 trực tiếp ở live story | Không thấy C200 do authorization nguồn nếu SSO và query bảo vệ đúng |
| USER-A mở imported model và cố chọn filter C200 | Không đọc được C200 khi SAC DAC được cấu hình hiệu quả |
| USER-B nhận link story từ FIN-CONTROL | Link không tự cấp model/content/data permissions ngoài quyền đã có |
| USER-A tải/export dữ liệu mà mình được phép xem | Kết quả chỉ chứa scope được cấp; kiểm tra export rights và dữ liệu đính kèm |
| Người đã bị gỡ khỏi team/role | Không còn quyền đọc model/story theo quy trình, sau khi session/cache được cập nhật |
| Service account nạp dữ liệu quá phạm vi | Phát hiện bằng kiểm tra source filters, count theo company code và SAC model security |

Không sử dụng screenshot số liệu nhạy cảm của C200 trong hồ sơ test cho người chỉ được phép xem C100. Khi cần chứng minh lỗi quyền, dùng **dữ liệu tổng hợp/ẩn danh** và phân quyền xử lý sự cố thích hợp.

## 11. Đối chiếu import/live với FI/CO, MM, SD và PP

### 11.1. Dấu vết từng loại chỉ tiêu

| KPI | Nguồn chứng từ và khóa cần xem | Nguyên nhân chênh lệch hay gặp |
|---|---|---|
| **Doanh thu thuần** | SD billing, accounting documents, ledger, revenue G/L, taxes/returns, posting period | Billing chưa chuyển FI, credit memo, reversal, filter document type |
| **Công nợ AP/AR** | Vendor/customer open items, clearing, posting date, special G/L, currency | Report lấy open items as-of khác, clearing sau cut-off, multi-currency |
| **Giá trị tồn kho** | MM valuation, material document, valuation area/type, stock account, fiscal period | Lẫn quantity và value, stock special, moving average/standard price, ML close |
| **Sản lượng** | Production order, confirmations, goods receipt, scrap, base UoM | Số planned vs actual, confirmation chưa post, batch hoặc UoM |
| **Chi phí CO** | Cost center, order/WBS, controlling area, plan/actual version, allocation/settlement | Phân bổ chưa chạy, secondary cost, kỳ CO và version khác |
| **Mua hàng** | Purchase order, goods receipt, invoice receipt và GR/IR | Đếm theo PO value, GR value hay IR value; giá/tỷ giá khác |

**Không dùng cùng một KPI label để áp ba quy tắc khác nhau.** Ví dụ “doanh thu” theo SD billing date có thể khác doanh thu đã ghi FI theo posting date. Người kiểm chứng phải có **metric dictionary** mô tả numerator/denominator, account range, source query, filter và currency.

### 11.2. Chi tiết chứng từ để tìm thiếu/sai

Khi số tổng khác nhau:

1. Chốt cùng **key date / fiscal period / ledger / company code**.
2. Lấy danh sách **document keys** ở nguồn và bản trích/model đủ quyền.
3. So **missing keys, extra keys và duplicated keys** trước khi so tổng.
4. Với key chung, so **amount, quantity, currency, sign, UoM, posting state**, hierarchy/member assignment.
5. Kiểm tra **late postings, reversals, source updates, deleted records**, mapping và các dòng bị import reject.
6. So lại **source query output** với SAC query/story output ở cùng scope; nếu nguồn query đã khác accounting report, lỗi nằm **trước SAC**.
7. Ghi kết luận chính xác: source definition, extraction/filter, freshness, security, aggregation hay FI/MM/CO source posting.

~~~text
Comparable SAC total
  = Sum(qualified records after model aggregation and security)

Comparable Source total
  = Sum(same qualified records with same key date,
        ledger, currency, measures and authorization scope)

Reconciliation difference
  = Comparable SAC total - Comparable Source total
~~~

## 12. Planning trên SAC: Actual, Budget và Version không tự giống nhau

SAC có các khả năng lập kế hoạch trên những loại model được hỗ trợ. Tính năng **data entry, write-back, version management, data locks, data actions, allocations** cần xác nhận đúng loại planning model/license/source. **Không mặc định live connection bất kỳ cho phép ghi trực tiếp số liệu ngân sách vào FI/CO của S/4HANA**.

### 12.1. Bốn mốc dễ bị nhầm

| Thành phần | Vai trò | Kiểm chứng |
|---|---|---|
| **Actual from source** | Kết quả nghiệp vụ đã ghi sổ/được nhập hoặc query live | Ledger, period, posting status, load/query timestamp |
| **Budget / Forecast version** | Bộ số kế hoạch có thể ở public/private version theo tính năng model | Version name, owner, period, publish state |
| **Data action / allocation** | Quy trình tính và ghi số kế hoạch lên model theo quyền | Action log, input scope, run timestamp, data locks |
| **Write-back/integration** | Chuyển số kế hoạch trở lại hệ thống khác khi có thiết kế tích hợp | Job, destination, mapping, acknowledgment và dữ liệu ở đích |

**Publish private version** chỉ có ý nghĩa theo chức năng planning version của SAC; không mặc nhiên là đã gửi dữ liệu sang SAP S/4HANA hoặc đã được duyệt trên hệ thống nguồn. Ngược lại, nguồn thay đổi Actual không tự cập nhật mọi snapshot Budget/Forecast trong SAC.

### 12.2. Ví dụ phân biệt chênh lệch đúng nghiệp vụ

Giả sử cùng C100/kỳ 12:

~~~text
Actual source after postings  = 2.600.000.000 VND
Budget public version         = 2.500.000.000 VND
Variance Actual - Budget      =   100.000.000 VND
Variance rate                 = 100.000.000 / 2.500.000.000
                              = 4%
~~~

Đây là **chênh lệch hiệu suất/so kế hoạch**, không phải lệch import/live nếu hai measures được gắn đúng phiên bản. Nếu story thay Budget public bằng Forecast private chưa publish của một user, số khác là do **version scope và quyền planning**, không nhất thiết do FI hoặc dữ liệu nhập.

### 12.3. Quyền planning bổ sung

Ngoài quyền đọc dữ liệu, kiểm thử phải xem **quyền ghi/chỉnh sửa member, version ownership, public/private, data lock, calendar/task approval và publish/export** theo model. User có quyền xem Actual không tự có quyền thay Budget; user có quyền nhập Forecast không tự có quyền đọc company code khác.

## 13. Runbook xử lý sự cố theo lớp

### 13.1. Khi số trên SAC khác số nguồn

| Bước | Câu hỏi | Kết luận nếu lỗi |
|---|---|---|
| **1. Chứng từ** | Giao dịch đã posted và thuộc kỳ/ledger/currency nào? | Source posting/cut-off |
| **2. Query nguồn** | Khi chạy với cùng principal/filter, source query có trả số đúng không? | Source analytic view/BW/CDS hoặc source authorization |
| **3. Connection** | SAC dùng đúng system/connection identity, live hay import? | Misconfigured connection / tenant |
| **4. Freshness** | Import snapshot, last success, backend replication, live query/cache mới nhất? | Timing/refresh |
| **5. Transform/model** | Mapping, join, dedup, dimensions, calculated measures, version? | Model logic / load |
| **6. Filters** | Story/widget/input controls, source variables, hierarchies, time filters? | Presentation/query scope |
| **7. Authorization** | Source identity, SAC story/model permission, DAC và team/role? | Access scope mismatch |
| **8. Reconcile** | Missing/extra/duplicate keys và amounts sau khi chuẩn hóa? | Root cause confirmed |

### 13.2. Khi có người dùng nhìn thấy dữ liệu không được phép

1. **Giới hạn chia sẻ/export** theo quy trình ứng phó sự cố; không gửi thêm dữ liệu nhạy cảm qua chat, ảnh chụp hoặc ticket rộng.
2. Xác định **user, identity nguồn, connection mode, story/model, data scope, thời điểm** và tối thiểu số lượng bản ghi bị ảnh hưởng.
3. Xác minh **SAC roles/teams, share permissions, DAC**, trong live kiểm tra **SSO/technical principal và quyền tại nguồn**, trong import kiểm tra quyền **SVC-IMPORT** và model đã nạp.
4. Khoanh vùng các bản **extract, CSV, email hoặc file xuất** theo chính sách retention/incident response.
5. Thực hiện remediation được duyệt với chủ sở hữu an ninh/dữ liệu, rồi kiểm thử **negative access** bằng representative users.
6. Lưu audit trail và xác nhận không làm mất quyền hợp lệ của user khác.

Không sửa lỗi bảo mật bằng cách chỉ ẩn một chart hoặc đặt **story filter** có thể bị thay đổi trong khi model vẫn cho đọc hàng nhạy cảm. Cần kiểm soát ở **tầng thực sự thực thi quyền**.

### 13.3. Khi live không kết nối được

Phân biệt:

- **Authentication:** user/password/SSO token/certificate/trust sai hoặc hết hạn.
- **Network/connectivity:** URL, proxy, cloud connector/network path, DNS/TLS, tenant access.
- **Authorization:** có đăng nhập nhưng principal không có quyền query hoặc dữ liệu.
- **Query errors:** invalid variable, unsupported feature, slow backend, timeout, data limit.
- **SAC content permissions:** được source cấp quyền nhưng không được mở story/model/connection.

Khi cần, chuyển ticket có ID lỗi, timestamp, sanitized trace và principal cho đội source/security/platform; không cấp admin toàn hệ thống như biện pháp thử lâu dài.

## 14. Quy trình kiểm chứng đầu cuối đề xuất

~~~mermaid
flowchart TD
    A[Chọn KPI, user và cut-off] --> B[Chứng minh source documents đã posted]
    B --> C[Chạy source query với đúng principal/filter]
    C --> D{SAC import hay live?}
    D -->|Import| E[Kiểm log load, snapshot, mapping, records]
    D -->|Live| F[Kiểm source identity, SSO, query/cache]
    E --> G[Đối chiếu model measures/dimensions]
    F --> G
    G --> H[Kiểm story filters, currency, version]
    H --> I[Kiểm security: source + SAC]
    I --> J{Số và scope khớp?}
    J -->|Không| K[Root cause + sửa đúng tầng + kiểm lại]
    J -->|Có| L[PASS với control totals và audit trail]
    K --> L
~~~

**Mốc ký duyệt:** Một kiểm chứng đạt cần có **số liệu, query/model lineage, cut-off, principal và quyền được phép xem**. Không ghi PASS chỉ vì con số của một dashboard khớp số Excel do người có quyền quản trị xuất.

## 15. Bộ kiểm thử chức năng

Các ca dùng dữ liệu giả lập mục 9–10 nếu không nêu khác. Cần xác nhận nguồn, loại connection và khả năng SAC thực tế trước khi chạy. Mỗi ca phải có bằng chứng **expected vs actual**, không chỉ ảnh story.

| Test ID | Điều kiện | Kỳ vọng kiểm chứng |
|---|---|---|
| **TC01** | Import full snapshot 09:00, hoàn tất 09:10 | Model = **150 documents / 3.000.000.000 VND** |
| **TC02** | Nguồn thêm 10 chứng từ C100 lúc 10:15, import chưa chạy lại | Import vẫn ở 150/3,0 tỷ; chênh freshness **200 triệu** so nguồn 10:30 |
| **TC03** | Import full refresh đúng model hoàn tất lúc 11:00 | Model = **160/3,2 tỷ**, không trùng, không rớt |
| **TC04** | Live query C100+C200 chạy 10:30, source đã updated | Tối đa scope được phép: **160/3,2 tỷ**, nếu không bị cache/filter hạn chế |
| **TC05** | Live bị source cache hoặc replication chưa hoàn tất | Xác định rõ mốc freshness/backend query, không chỉ bấm Refresh lại |
| **TC06** | Import cùng snapshot 150 dòng hai lần bằng append, không dedup | Phát hiện duplicated business keys và tổng sai, không chấp nhận job success là đạt |
| **TC07** | Late posting thuộc kỳ cũ sau lần nạp, incremental chỉ lọc posting date mới | Phát hiện bản ghi bị bỏ sót; sửa delta/change logic theo thiết kế |
| **TC08** | Import service account SVC-IMPORT đọc cả C100+C200 | Có DAC và quyền SAC kiểm soát đúng member theo user |
| **TC09** | USER-A mở imported model sau full refresh | Chỉ thấy **C100: 130/2,6 tỷ** |
| **TC10** | USER-B mở imported model sau full refresh | Chỉ thấy **C200: 30/0,6 tỷ** |
| **TC11** | FIN-CONTROL xem imported model sau full refresh | Đúng quyền tổng **160/3,2 tỷ** |
| **TC12** | USER-A cố chọn C200 từ story filter | Không đọc được C200 nếu DAC hiệu quả; filter không cấp thêm quyền |
| **TC13** | Live per-user SSO, USER-A truy vấn C200 | Bị nguồn giới hạn theo quyền, không chỉ do story filter |
| **TC14** | Live shared technical identity thay cho SSO | Kiểm tra risk của quyền rộng, không giả định backend áp quyền USER-A |
| **TC15** | Revoke USER-A tại source sau import | Kiểm tra quyền dữ liệu đã nạp trên SAC **không tự bị thu hồi** nếu SAC permission chưa thay |
| **TC16** | USER-B được gửi share link story C100 | Link không tự mở rộng quyền model/source/DAC |
| **TC17** | Story có page filter C100 nhưng widget filter C200 | Phát hiện source/filter scope khác giữa widget; diễn giải con số |
| **TC18** | Source 160/3,2 tỷ nhưng SAC chỉ 160/3,0 tỷ | So amount, currency, sign, transform và calculated measure theo document key |
| **TC19** | Two-source join nhân đôi một FI line item | Phát hiện duplicate grain, distinct key count và control sum lệch |
| **TC20** | KPI Actual 2,6 tỷ, Budget 2,5 tỷ | Variance = **100 triệu VND, 4%**; không gọi là lỗi data refresh |
| **TC21** | Public/Private Forecast khác nhau trên planning model | So quyền version, publish state, data locks, filters |
| **TC22** | User chỉ có quyền story nhưng thiếu model/source permission | Phân biệt lỗi SAC authorization với query 0 rows từ source |
| **TC23** | Row-level access đổi giữa hai lần mở live story | Kiểm tra source identity/SSO, session/cache và hiệu lực revoke |
| **TC24** | Source có transaction 2 currencies/2 ledgers | Chỉ so sau khi chuẩn hóa reporting currency, currency type và ledger |

### 15.1. Mẫu chứng cứ cho mỗi ca

~~~text
Test ID / system environment / SAC tenant:
KPI definition and approved source report:
Source system / client / query or view / source user:
Connection ID / mode (import/live) / authentication principal:
SAC model / story / widget / planning version:
Company code / plant / fiscal year-period / ledger / currency:
Source variables / SAC filters / hierarchy / source data access:
Business document keys and posting status:
Source as-of / posting timestamp / replication state:
Import job start-end-last successful load or live query/cache time:
Source row count / distinct keys / control total:
SAC row count / distinct keys / control total:
Expected vs actual and signed difference:
SAC user, role/team, source identity and effective data scope:
Security negative-case results / export check if relevant:
Root cause / remediation / re-test / reviewer sign-off:
~~~

## 16. Bài thực hành và phần tự đối chiếu

Các bài dưới đây **độc lập**. Dùng chính dữ liệu giả lập của mục 9–10, không cộng số liệu các lần snapshot với nhau, không dùng quyền admin để thay thế representative user.

### Đề bài A – Tìm nguyên nhân “thiếu” doanh thu

Nguồn lúc 10:30 có **C100: 130 chứng từ/2,6 tỷ**, **C200: 30 chứng từ/0,6 tỷ**. Import SAC hoàn tất 09:10 với snapshot lúc 09:00, gồm **C100: 120/2,4 tỷ**, **C200: 30/0,6 tỷ**; chưa có lần import mới. Người dùng FIN-CONTROL có quyền cả hai công ty xem story lúc 10:30.

**Yêu cầu:** tính tổng nguồn, tổng SAC, chênh lệch **SAC – nguồn** theo VND và record count; xác định tầng sai lệch ưu tiên kiểm chứng. Có được kết luận FI ghi thiếu doanh thu không?

### Đề bài B – Phân quyền hai tầng

USER-A được nguồn cấp **C100** nhưng không có quyền **C200**. SVC-IMPORT có quyền cả C100+C200 và đã nạp full model lúc 11:00. Người quản trị SAC vô tình cấp cho USER-A quyền xem toàn bộ company-code members trên imported model.

**Yêu cầu:** nếu nguồn và snapshot sau 10:15 có các số ở mục 9, USER-A có nguy cơ xem bao nhiêu VND? Vì sao revoke quyền C200 ở source user USER-A không sửa được lỗi? Nêu kiểm soát đúng tầng và cách thử âm tính.

### Đề bài C – So chênh lệch Actual/Budget

Nguồn C100 có **Actual 2.600.000.000 VND** cho kỳ 12 theo cùng ledger. Public Budget trong planning model SAC là **2.500.000.000 VND**; dashboard hiển thị Actual – Budget.

**Yêu cầu:** tính variance, phần trăm so với Budget và giải thích có phải lệch nhập/live không. Cần kiểm tra những gì nếu người dùng khác thấy Budget khác?

### Đề bài D – Live nhưng vẫn hiển thị số cũ

Nguồn FI có 160 chứng từ đã ghi sổ lúc 10:15 nhưng live story 10:31 chỉ hiển thị **150**. SAC import story khác cũng hiện 150. Người dùng hỏi “có phải cả hai đều chưa chạy import không?”.

**Yêu cầu:** phân biệt hai nguyên nhân, liệt kê ít nhất **sáu chứng cứ** phải thu trước khi kết luận.

### Đáp án tự đối chiếu

| Bài | Kết quả | Điểm mấu chốt |
|---|---|---|
| **A** | Nguồn **160/3.200.000.000**, import **150/3.000.000.000**; chênh **-10 documents / -200.000.000 VND** | Đúng dạng **stale snapshot/timing** theo giả định; chưa có bằng chứng FI sai |
| **B** | USER-A có nguy cơ xem **3.200.000.000 VND** thay vì chỉ **2.600.000.000 VND**; tức lộ phần **C200 = 600.000.000 VND** | Bản sao import nằm ở SAC, cần giới hạn DAC, roles/sharing/export và kiểm bằng USER-A; không dựa riêng vào quyền nguồn |
| **C** | **2.600.000.000 – 2.500.000.000 = 100.000.000 VND**; **4%** so Budget | Đây là so kế hoạch; khi Budget khác cần xem public/private version, quyền, scope, member, publish state |
| **D** | Import 150 có thể đúng theo last load; live 150 có thể do cache/replication/query filter/authorization | Thu source posted documents, query nguồn, principal SSO/technical, connection, source filters, backend freshness, story/widget filters, timestamp, job logs và quyền |

Đối với **D**, không được khẳng định live “chưa import” vì **live không dùng lịch import data acquisition như imported model**. Cần xem backend query/data availability thay vì lập tức tạo một import job cho live story.

## 17. Checklist nghiệm thu và nguyên tắc ghi nhớ

| Câu hỏi nghiệm thu | PASS khi |
|---|---|
| Data lineage đã rõ? | Có system/client, source query/view, connection mode, model và story/widget |
| KPI và grain nhất quán? | Có business key, ledger/period/currency, sign, unit, exclusions và quy tắc aggregation |
| Import đã được đối chiếu? | Có source cut-off, last successful job, row/distinct counts và control totals theo dimension |
| Live đã được đối chiếu? | Có actual backend query, identity, freshness/cache và source authorization |
| Thời điểm được giải thích? | Phân biệt posting/entry, replication, extraction, load completion, story refresh |
| Phân quyền hai lớp đúng? | Representative users không đọc ngoài phạm vi, SAC roles/teams/DAC và source authorization đều được thử |
| Planning version đúng? | Actual/Budget/Forecast, public/private, data locks và publish/write-back theo thiết kế |
| Tình huống âm tính đủ? | Missing data, stale refresh, duplicate load, unauthorized row, revoked user, wrong connection đều đã thử |
| Có thể tái hiện kết quả? | Có số liệu, timestamps, keys, filters, users, logs, reviewer và evidence đủ |

**Nguyên tắc cuối cùng:**

- **Import** là dữ liệu **đã được nạp**; phải so với nguồn **đúng snapshot/cut-off**, không so tùy tiện với thời điểm hôm nay.
- **Live** là **truy vấn nguồn theo kết nối và danh tính thực tế**; không mặc nhiên real-time tuyệt đối, không mặc nhiên áp quyền từng user khi dùng shared credential.
- **Quyền xem SAC content** khác **quyền xem bản ghi nguồn**; bản sao import cần cơ chế bảo mật SAC riêng, kể cả khi nguồn đã thu hồi quyền của user.
- **Đúng con số nhưng sai company code, ledger, currency, fiscal period hoặc planning version vẫn là sai nghiệp vụ**.
- Đối chiếu tốt luôn đi từ **chứng từ nguồn → query/view → connection → model → story → user permissions → timestamp và control totals**. Chỉ chỉnh cấu hình sau khi chứng minh nguyên nhân ở đúng tầng.
