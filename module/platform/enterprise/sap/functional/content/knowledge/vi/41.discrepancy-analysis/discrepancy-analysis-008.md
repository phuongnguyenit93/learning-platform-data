# Phối hợp nhóm kỹ thuật khi cần phân tích log, enhancement hoặc thông điệp tích hợp

> **Phạm vi học phần:** **SAP_FUNCTIONAL**, chương **Chẩn đoán sai lệch**. Bài hướng dẫn một chuyên viên SAP Functional phối hợp với **ABAP/development, Basis, Security, Integration/middleware và các chủ quy trình FI, MM, SD, PP, QM, CO** khi dữ liệu chủ, chứng từ, số lượng hoặc bút toán giữa các phân hệ không khớp nhưng bằng chứng chức năng chưa đủ để xác định nguyên nhân. Mục tiêu là chuyển sự cố “SAP không đồng bộ” thành **một hồ sơ điều tra có thể tái hiện và phân công**, không phải dạy người làm Functional tự sửa code, sửa bảng trực tiếp hay reprocess thông điệp một cách mù quáng. Giao dịch SAP, loại log, framework enhancement và ứng dụng Fiori phải được xác nhận theo phiên bản ECC/S/4HANA và kiến trúc tích hợp của từng dự án.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Xác định khi nào một sai lệch là **lỗi dữ liệu/nghiệp vụ/cấu hình**, khi nào cần **ABAP debugging, Basis, Security hoặc integration tracing**, và khi nào cần điều tra đồng thời nhiều tầng.
2. Lập bản đồ **chứng từ nguồn → sự kiện xử lý → message/queue → chương trình/enhancement → chứng từ đích → FI/CO**, đủ để khoanh vùng điểm đứt.
3. Chọn **log và transaction phù hợp**: application log, short dump, job/update log, IDoc, RFC/qRFC, Gateway/OData, SOAP, SAP Integration Suite và các công cụ quan sát liên quan.
4. Phân biệt **message received**, **technical delivery success**, **application processing success**, **accounting posting** và **business reconciliation**; không đồng nhất mọi mã “success”.
5. Thu thập một **technical handoff package**: số chứng từ, timestamp có múi giờ, correlation ID, payload được bảo vệ, lỗi nguyên văn, cách tái hiện, expected/actual, tác động định lượng và tiêu chí nghiệm thu.
6. Phối hợp xác minh ảnh hưởng của **BAdI, user exit, customer enhancement, BTE, custom validation, mapping, authorization** hoặc thay đổi transport mà không quy kết nguyên nhân trước khi có bằng chứng.
7. Kiểm soát **retry/reprocessing, idempotency, duplicate documents, partial posting, reversal, period close** và khôi phục sau lỗi.
8. Thiết kế các ca kiểm thử SIT/UAT và phân tích nguyên nhân gốc (RCA) dựa trên số liệu/chứng từ, log và kết quả FI–MM–SD–PP–CO.

**Đầu ra cuối bài:** ticket điều tra có giả thuyết và bằng chứng, bảng liên kết message–chứng từ, sơ đồ điểm lỗi, kế hoạch phối hợp các nhóm, kết quả thử sửa lỗi và điều kiện đóng sự cố.

## 2. Vấn đề nghiệp vụ, lỗi kỹ thuật và chênh lệch kế toán không phải một

| Người dùng mô tả | Khả năng thực tế | Kiểm tra đầu tiên |
| --- | --- | --- |
| “Đã tạo billing nhưng chưa có doanh thu FI” | Billing chưa transfer accounting, posting period đóng, tax/account determination thiếu, enhancement validation từ chối hoặc job chưa hoàn tất | Billing document, accounting status, log/message, FI reference |
| “GR đã nhận, hệ thống ngoài không thấy” | Event chưa phát, outbound message chưa xử lý, queue kẹt hoặc hệ ngoài chưa nhận/xác nhận | Material document, application log, message/queue/correlation ID |
| “Invoice đã gửi nhưng công nợ tăng hai lần” | Hai chứng từ nguồn độc lập, duplicate IDoc/API retry, reference check thiếu, reprocessing sai hoặc FI manual posting | PO history, FI AP items, inbound message IDs và invoice references |
| “Hóa đơn sai profit center dù master đúng” | Derivation từ document source, substitution, rule, BAdI hoặc mapping custom không đúng | FI journal + source item + derivation/config + change history |
| “Job xanh nhưng không có dữ liệu” | Job hoàn tất về kỹ thuật nhưng business items bị skip, có application errors hoặc selection sai | Job spool, application log, item-level result và source count |
| “API HTTP 200 nhưng đơn chưa xuất hiện” | API chỉ xác nhận nhận request; xử lý nghiệp vụ bất đồng bộ thất bại hoặc tra sai đối tượng | Contract API, response body, application document key, processing log |
| “IDoc status 53 nhưng FI chưa có” | IDoc application processing hoàn tất tới bước mà chương trình nhận coi là thành công; tài liệu nghiệp vụ có thể chưa post/đã bị reversal hoặc nằm công ty/kỳ khác | IDoc status/history, application reference, FI accounting documents |

**Lỗi có thể nằm ở nhiều tầng.** Chẳng hạn dữ liệu tax code thiếu trong payload (mapping), nhưng nguyên nhân gốc là yêu cầu interface chưa xác định quy tắc tax cho country mới (business specification). ABAP có thể xử lý lỗi, nhưng Functional và business owner phải quyết định **expected behavior** trước khi sửa.

### 2.1. Phân công trách nhiệm theo chiều ngang

| Nhóm | Chịu trách nhiệm chính | Không nên tự quyết |
| --- | --- | --- |
| **Functional FI/MM/SD/PP/QM/CO** | Giải thích quy trình, document flow, config, master data, quantity/amount, expected FI/CO, impact và acceptance criteria | Sửa code, xóa queue/message, đổi config production không có change control |
| **ABAP/Technical Development** | Phân tích call stack, breakpoints được phép, BAdI/user exit, validation, dump, mapping/custom logic, code fix | Tự thay đổi quy tắc giá/thuế/accounting khi business chưa duyệt |
| **Basis/Operations** | System/job/update/runtime logs, resource, connection, RFC destinations, transports, system health | Tự reprocess để phát sinh chứng từ tài chính mà không hỏi owner nghiệp vụ |
| **Integration/Middleware** | Message routes, IDoc/AIF/CPI/API mapping, correlation, retry, partner config, delivery acknowledgment | Đánh dấu nghiệp vụ thành công chỉ từ response transport |
| **Security/GRC** | Quyền giao dịch, service user, role/SoD và audit | Cấp tạm quyền cao mà không có approval/expiry |
| **Business owner/Finance controller** | Phê duyệt policy, ảnh hưởng tài chính, workaround, cutoff và quyết định đóng sự cố | Khẳng định nguyên nhân kỹ thuật khi chưa có bằng chứng |

Một ticket tốt nêu **owner chính** và **owner phụ thuộc**, tránh chuyển qua lại kiểu “không phải team tôi” mà không có điều kiện bàn giao.

## 3. Khi nào Functional nên yêu cầu technical support?

**Nên tự kiểm tra chức năng trước** nếu sự cố có dấu hiệu trực tiếp của cấu hình/master data: customer/payer khác, valuation class, tax code, movement, posting period, authorization message hoặc đơn giản chỉ chưa làm bước tiếp theo.

**Nên yêu cầu điều tra kỹ thuật ngay** khi có một trong các dấu hiệu:

- Có **ABAP short dump**, runtime/update termination, job cancel hoặc lỗi HTTP/RFC/queue.
- Trạng thái nghiệp vụ không khớp **document flow/log** dù đầu vào, quyền và cấu hình cơ bản đã được xác minh.
- Bản ghi đi qua **interface, IDoc, middleware, custom API** nhưng không xuất hiện tài liệu đích, bị xử lý lặp hoặc không xác nhận được outcome.
- Có bằng chứng **enhancement/custom code** thay đổi field hoặc ngăn posting; sự cố xuất hiện sau transport/config release.
- Lỗi xảy ra không thường xuyên, phụ thuộc **thời điểm, tải hệ thống, khóa dữ liệu, batch sequence** hoặc race condition.
- Có **rủi ro kế toán/thuế/số lượng quan trọng**: nhân đôi billing, duplicate payment, sai tồn kho, chênh GR/IR không giải thích được, hoặc kỳ đang khóa.

Nếu cần bảo toàn log ngắn hạn, yêu cầu kỹ thuật **thu thập sớm**; không chờ đến khi tất cả giả thuyết chức năng đã được kiểm tra xong rồi mới gọi Basis khi runtime log đã bị xóa theo retention.

## 4. Bắt đầu từ nguồn chứng từ, không bắt đầu bằng ST22

Khi người dùng nói “không đồng bộ”, việc đầu tiên là vẽ lại **expected journey**:

```mermaid
flowchart TD
    A["Sự kiện nguồn: SO/PO/GR/PGI/invoice/confirmation"] --> B["Chứng từ nguồn + trạng thái và posting date"]
    B --> C{"Có bước tích hợp?"}
    C -- "Không" --> D["Application logic / configuration / enhancement"]
    C -- "Có" --> E["Outbound message / event / IDoc / API"]
    E --> F["Transport: RFC, qRFC, HTTP, middleware"]
    F --> G["Inbound mapping + validation + application processing"]
    G --> D
    D --> H{"Tạo chứng từ đích thành công?"}
    H -- "Không" --> I["Chỉ định owner theo tầng lỗi, thu log và RCA"]
    H -- "Có" --> J["Đối chiếu quantity, amount, G/L, AR/AP, CO"]
    J --> K{"Actual = expected tại scope đã chốt?"}
    K -- "Có" --> L["Lưu evidence, xác nhận nghiệp vụ"]
    K -- "Không" --> I
    I --> M["Fix/reprocess có kiểm soát, recheck và regression"]
    M --> H
```

**Các lớp trạng thái phải ghi riêng**:

1. **Nguồn đã lưu**: PO/billing/GR/production order có mã và trạng thái hợp lệ?
2. **Thông điệp đã được tạo**: có outbound IDoc/event/API request/message ID không?
3. **Thông điệp đã được chuyển**: hệ nhận/middleware có xác nhận kỹ thuật không?
4. **Ứng dụng đích đã xử lý**: có business document ID và application status không?
5. **FI/CO đã post**: có accounting document/ledger entries và status không?
6. **Đối chiếu đã khớp**: số lượng, giá trị, kỳ, currency, đối tượng và reversal có đúng không?

Nếu thiếu chứng cứ cho một lớp, không đánh dấu lớp sau là thành công chỉ vì ứng dụng hiển thị màu xanh.

### 4.1. Trường khóa cần lưu trên ticket

| Cấp | Khóa dữ liệu gợi ý | Điều phải thống nhất |
| --- | --- | --- |
| Nghiệp vụ | Company code, plant, sales org/purchasing org, material/BP, process | Scope và quyền sở hữu |
| Chứng từ SD | Sales order/item, delivery/item, goods issue, billing/item | Document flow, cancellation, posting date |
| Chứng từ MM | PO/item, material document/year/item, IR/GRIR, movement | Quantity, valuation, batch/stock type |
| FI/CO | Accounting doc/company/fiscal year/line, ledger, G/L, cost object | Currency type, debit/credit, fiscal period |
| Interface | Sender/receiver, interface name, message type/IDoc number, correlation ID | Cả chiều gửi và chiều nhận |
| Runtime | User/service user, client, timestamp + timezone, job/request/trace ID | Giới hạn time window chính xác |
| Environment | DEV/QA/PROD, SAP system/client, release/transport, endpoint | Không trộn log hai hệ hoặc hai phiên bản |

Ví dụ **FI document 1800000123** chưa đủ để truy vết nếu thiếu **company code và fiscal year**. Tương tự, **mã order** không thay thế **material document item**, nơi lượng hàng thực sự được hạch toán.

## 5. Thu thập chứng cứ tối thiểu trước khi escalation

### 5.1. Checklist cho Functional

1. **Mô tả expected result** theo yêu cầu đã duyệt: chứng từ đích nào, trạng thái nào, lượng bao nhiêu, G/L nào và điểm phát sinh bút toán nào.
2. **Đọc actual** từ màn hình/document flow, không chỉ câu kể của user. Ghi rõ **số chứng từ và posting date**.
3. **Tính impact định lượng**: bao nhiêu orders/invoices, quantities, giá trị trước thuế/thuế, AR/AP, inventory, GR/IR hoặc COGS. Tách **confirmed** và **ước lượng**.
4. **Kiểm tra config/master** có liên quan theo quyền: account determination, tax, BP, material/plant, billing status, update/approval state và open period.
5. **Khoanh thời gian**: lỗi xảy ra từ ngày nào, sau thay đổi nào, batch/job nào, có phát sinh theo giờ hoặc server không.
6. **Thử tái hiện trong QA** bằng dữ liệu giả/ẩn danh khi an toàn, ghi các bước và sự khác biệt PROD–QA; không thử bằng thanh toán hoặc goods movements production.
7. **Chụp lỗi nguyên văn** và lưu log/trace reference, bao gồm application message class/number nếu có.
8. **Nêu các bước đã thử**, kết quả và giới hạn; phân tách điều đã xác nhận với giả thuyết.

**Không gửi password, token, private key, access cookie, toàn bộ payload chứa PII hoặc sao kê ngân hàng vào ticket chung.** Nếu payload cần dùng để debug, lưu bản gốc ở kho được phân quyền, gửi phiên bản **redacted** có correlation ID và chỉ trích trường cần kiểm tra.

### 5.2. Bộ thông tin được phép dùng để tạo ticket

```text
Incident/Defect ID:
Environment / SAP system / client:
Business process / company code / plant:
Expected behavior / acceptance criterion:
Actual behavior + business impact:
First/last observed timestamp (timezone):
Source document number/year/item:
Target document expected/actual:
Message or IDoc number + direction + status:
Correlation/trace ID:
Job name/run ID or RFC queue where applicable:
Error message as shown (class/number/text):
Relevant G/L, amount, currency, quantity/UoM:
Configuration/master validation already done:
Potential enhancement/change reference (hypothesis only):
Reproduction steps and frequency:
Evidence links (restricted where sensitive):
Owner / priority / next checkpoint / required approval:
```

Không điền “root cause = BAdI lỗi” nếu chưa có **log hoặc debug/trace** chứng minh BAdI cụ thể đã chạy và tác động kết quả.

## 6. Chọn công cụ kỹ thuật theo triệu chứng

Các công cụ dưới đây là **điểm tra cứu thường gặp**. Quyền truy cập, đường dẫn, tên giao dịch hoặc màn hình có thể thay đổi theo SAP ECC, S/4HANA On-Premise/Private Cloud và Public Cloud; ở Public Cloud một số T-code không được cung cấp, phải dùng **app/monitor/trace được hỗ trợ**.

| Triệu chứng / lớp lỗi | Công cụ tham khảo | Điều kiểm chứng |
| --- | --- | --- |
| Business application message | **SLG1** — application log nếu đối tượng/subobject ghi log | Message ID, error/warning, application object, external reference, time |
| ABAP runtime termination | **ST22** — ABAP dump | Exception, program/include, call stack, user, timestamp, trigger |
| Background job chưa hoàn thành | **SM37** — job overview/log/spool | Job status, step, variant, spool, error and batch timing |
| Update task thất bại | **SM13** — update records/terminations | Update request, error và transaction nguồn; không tự repeat |
| System/resource/technical alert | **SM21** — system log, monitoring phù hợp | Runtime warnings, system issue, timestamps |
| RFC technical connectivity | **SM59** để kiểm tra destination/config theo quyền | Destination, target, logon, authentication/connection |
| tRFC failed delivery | **SM58** — transactional RFC monitor | Failed LUW, destination, error, retries |
| qRFC outbound/inbound queues | **SMQ1/SMQ2** | Queue name, status, sequence, blocked LUW, receiver |
| IDoc control/status/payload | **WE02/WE05** | Sender/receiver, basic type, message type, status records |
| IDoc reprocessing | **BD87** theo quyền và tình huống | Status/error trước–sau, application document, duplicate risk |
| IDoc partner/port | **WE20/WE21** | Partner profile, message/port routing được cấu hình |
| OData/Gateway errors | **/IWFND/ERROR_LOG**, **/IWBEP/ERROR_LOG** nơi hỗ trợ | Service/request, error ID, backend processing, thời gian |
| Web service/SOAP | **SRT_MONI** hoặc monitor SOAP tương ứng | Message ID, request/response, fault và trạng thái |
| Integration middleware | **SAP Integration Suite, Cloud Integration message monitoring**, AIF nếu có | Correlation ID, iFlow, mapping/receiver status, replay |
| Technical performance/SQL | **ST05**, **SAT**, **ST12** nếu triển khai và được phép | SQL/runtime trace, đoạn xử lý chậm, không dùng mặc định cho mọi incident |
| Authorizations | **SU53**, **STAUTHTRACE** theo quyền và chính sách | Authorization check, object/field và user context |

**Không phải mọi lỗi đều để lại ST22 dump**; ví dụ một validation đưa ra thông báo E thường **không** làm chương trình dump. **Không phải mọi luồng đều viết SLG1**; phải biết application log object hoặc khung monitoring tương ứng. Một màn hình không có log không đủ kết luận “lỗi do người dùng”.

### 6.1. Phân biệt mức log: đâu là bằng chứng gì?

| Loại log | Chứng minh được | Không chứng minh được riêng nó |
| --- | --- | --- |
| **Application log** | Quy tắc nghiệp vụ nào chạy, lỗi/warning gì được lưu | FI đã post nếu không có accounting reference |
| **ST22 dump** | Runtime thất bại ở đoạn code/call stack xác định | Business expected đúng hay sai nếu thiếu nguồn/ngữ cảnh |
| **SM58/qRFC** | Message/LUW có vấn đề ở delivery/queue | Hệ đích đã ghi chứng từ FI đúng chưa |
| **IDoc status** | Trạng thái xử lý IDoc tại bước tương ứng | Toàn bộ chu trình kinh doanh và hậu kiểm FI đã hoàn thành |
| **CPI/iFlow monitoring** | Message qua middleware, step mapping/receiver, HTTP status | SAP backend đã commit mọi document khi flow bất đồng bộ |
| **FI journal** | Chứng từ đã post vào ledger/currency/period cụ thể | Master/config hoặc thông điệp gửi về hệ khác đã hoàn tất |
| **Functional document flow** | Quan hệ giữa các chứng từ SD/MM/PP | Tính đúng đắn của mọi account assignment nếu không mở FI/CO |

Sự cố có thể có **message success + FI mismatch**; lúc đó cần mở rộng sang business posting, enhancement/derivation, document selection và reconciliation thay vì chạy lại message.

## 7. Phân tích IDoc: trạng thái, dữ liệu và reprocessing

IDoc là một cơ chế trao đổi dữ liệu phổ biến trong hệ thống SAP on-premise; không phải mọi tích hợp SAP đều dùng IDoc. Cần xác định **inbound/outbound direction**, sender–receiver, partner profile, message type, basic type và xử lý application trước khi chọn bước khôi phục.

### 7.1. Một số status thường gặp

| Status | Bối cảnh thường gặp | Ý nghĩa cần kiểm chứng |
| --- | --- | --- |
| **03** | Outbound | Dữ liệu đã được chuyển tới port/subsystem theo IDoc status; **chưa** đảm bảo receiver đã post business document |
| **12** | Outbound trong luồng có xác nhận dispatch | Có dấu hiệu dispatch OK theo cơ chế; vẫn cần business acknowledgment phía đích |
| **30** | Outbound | IDoc sẵn sàng được gửi/dispatch tùy cấu hình; chưa thể coi là phía đích đã nhận |
| **53** | Inbound | Application document đã được post/xử lý thành công theo IDoc application processing; cần đọc reference và FI liên quan |
| **51** | Inbound | Application document **not posted**, có application error cần phân tích |
| **64** | Inbound | IDoc đã sẵn sàng được chuyển cho application processing, chưa hoàn tất business processing |
| **68** | Một số tình huống người dùng xử lý lỗi bằng thao tác quản trị được hỗ trợ | Không coi là đã post; cần đọc lịch sử/ý nghĩa status thực tế |

Status cụ thể phải được **đọc từ status record và xử lý của interface đang dùng**. Không ép mọi hệ thống có cùng status sequence. Nếu inbound IDoc **53** nhưng không tìm thấy FI, có thể application document không phải FI trực tiếp, nằm company khác, chưa chuyển tiếp accounting, đã bị reversal hoặc mapping không tạo FI như mong đợi.

### 7.2. Quy trình Functional + Integration khi inbound IDoc lỗi

1. Từ người dùng/PO/invoice/order xác định **business key**, sender, interface và khoảng thời gian.
2. Tìm **IDoc number**; xem **control record** để xác nhận message type, basic type, sender/receiver/port/direction.
3. Xem **status records theo thời gian**, lấy lỗi nguyên văn, message class/number, segment/field nếu có.
4. So **payload có giá trị nghiệp vụ trọng yếu** với nguồn và mapping specification: company, material/BP, plant, quantity/UoM, currency, tax, posting date.
5. Phân loại lỗi: **master/config thiếu**, **payload mapping sai**, **application validation**, **authorization**, **queue/background job** hoặc **custom enhancement**.
6. Đề xuất cách sửa **nguồn dữ liệu/mapping/config/code** và kiểm tra business owner đã duyệt điều kiện mới chưa.
7. Trước khi reprocess, tìm **document đích hiện có**, duplicate reference và các message khác cùng business key; kiểm tra chính sách **idempotency**.
8. Reprocess **bằng chức năng được phép**, ví dụ **BD87** nếu phù hợp; không sửa trực tiếp status record hoặc segment trong production.
9. Xác minh status mới và **business document → FI/CO**; ghi đầy đủ người thao tác, thời điểm, mã IDoc/doc và số lượng/giá trị.

**WE19** thường dùng làm công cụ test IDoc trong môi trường kiểm thử với phân quyền; không dùng nó để đẩy lại dữ liệu thật trong production như một giải pháp nhanh khi chưa có quy trình phê duyệt.

### 7.3. Vì sao retry là rủi ro kế toán?

Có trường hợp **transport timeout sau khi backend đã commit tài liệu**, nhưng nguồn chưa nhận được acknowledgment. Gửi lại nguyên message có thể gây **duplicate billing, duplicate invoice hoặc duplicate goods movement** nếu interface thiếu cơ chế chống trùng. Ngược lại, chỉ đọc HTTP/RFC success rồi không kiểm tra FI có thể bỏ sót chứng từ chưa post.

Cần giữ **external business key**, message ID, duplicate reference check, application document ID, trạng thái commit/rollback và chính sách retry (manual/automatic, số lần, delay, dead-letter). Không dùng **IDoc number** làm khóa nghiệp vụ duy nhất nếu mỗi lần resend sinh một IDoc mới.

## 8. RFC, tRFC, qRFC, background job và update task

### 8.1. Bản chất từng tầng

- **RFC destination**: thông tin kết nối/hệ đích; kiểm tra với Basis/Security nếu lỗi logon, certificate hoặc network. Kết nối thành công không chứng minh giao dịch đích đã được commit.
- **tRFC**: cơ chế transactional RFC với LUW và retry; **SM58** là điểm giám sát thường gặp các transaction lỗi. Việc xóa hoặc chạy lại LUW phải theo quyền và xem tác động business.
- **qRFC**: RFC xếp hàng có thứ tự; **SMQ1/SMQ2** hiển thị queue outbound/inbound. Một message lỗi có thể **chặn các message sau** trong queue; chạy vượt thứ tự có thể phá consistency.
- **Background jobs**: job chạy theo lịch/variant; cần đọc **SM37 job log/spool và application logs**, không dùng mỗi status “Finished”.
- **Update task**: ghi dữ liệu nghiệp vụ có thể thất bại trong update processing; **SM13** có thể phản ánh termination khi dùng cơ chế tương ứng.

### 8.2. Sơ đồ điều tra queue bị chặn

```mermaid
flowchart TD
    A["Ứng dụng nguồn phát sinh message"] --> B{"Có LUW/queue?"}
    B -- "tRFC" --> C["SM58: destination, error, TID/LUW"]
    B -- "qRFC" --> D["SMQ1/SMQ2: queue, sequence, blocked entry"]
    B -- "Không / cơ chế khác" --> E["Đọc job/API/application monitor tương ứng"]
    C --> F["So business key, số lần gửi, trạng thái đích"]
    D --> F
    E --> F
    F --> G{"Đích đã tạo chứng từ?"}
    G -- "Có" --> H["Không retry mù; đối soát doc/FI, thiết kế acknowledgment/idempotency"]
    G -- "Không" --> I["Xác minh nguyên nhân, sửa theo change control và reprocess được duyệt"]
    H --> J["Kiểm tra full business reconciliation"]
    I --> J
```

Nếu queue đang chặn nhiều documents, **impact assessment** phải bao gồm **những document phía sau chưa xử lý** và thứ tự nghiệp vụ. Một lệnh “restart queue” không được xem là hoàn tất khi chỉ một message đầu có status tốt.

## 9. API, OData, SOAP và SAP Integration Suite

Không dùng cách giám sát IDoc cho một luồng REST/OData/HTTP chỉ vì người dùng gọi chung là “message”.

| Lớp | Thông tin cần ghi | Lưu ý |
| --- | --- | --- |
| **HTTP request/response** | Method, endpoint/service ID, response code, correlation/request ID, timestamp | HTTP 200/201/202 có ý nghĩa khác nhau tùy contract; **202 thường là accepted để xử lý tiếp**, không có nghĩa business posted |
| **OData/Gateway** | Service/entity, request payload key, Gateway/backend error logs nếu có | Kiểm tra cả tầng frontend và backend; error message có thể bị wrap |
| **SOAP/web service** | Service operation, SOAP fault, message ID, certificate/endpoint config | Fault kỹ thuật khác business validation fault |
| **SAP Integration Suite/Cloud Integration** | iFlow, sender/receiver adapter, message processing log, mapping steps, retries | Flow success không mặc nhiên chứng minh số FI/CO đúng |
| **Event-driven integration** | Event ID/type, event broker subscription, consumer ack, idempotency key | Event được publish không đảm bảo consumer đã xử lý cuối cùng |
| **AIF hoặc monitor nghiệp vụ** | Interface name, message application status, error handler, restart | Chỉ dùng nếu dự án có cài/thiết kế AIF |

Đối với HTTP lỗi **401/403**, Security/Integration kiểm tra authentication/authorization, nhưng không ghi token thật vào ticket. Với **400** kiểm tra request contract/field validation; **409** có thể liên quan conflict/duplicate theo định nghĩa API. **5xx** có thể là lỗi server tạm thời hoặc backend processing; không suy nguyên nhân chỉ từ code, phải đọc **response body và server trace**.

### 9.1. Truy vết xuyên hệ

Ví dụ một giao dịch từ e-commerce → middleware → SAP tạo sales order:

```text
External order ID: EXT-ORD-2027-0145
Sender request ID: REQ-100145
Middleware correlation ID: CORR-2027-00701
SAP message/application log reference: <thực tế khi chạy>
SAP sales order: <số do SAP cấp>
SAP delivery/PGI: <nếu đã chạy>
SAP billing/FI: <nếu đã chạy>
Status timeline: request → accepted → mapped → application posted → FI posted
```

Các ID trên là **minh họa**. Khi tạo ticket thực tế, giữ cả **external ID và SAP document ID**; nếu chỉ ghi một trong hai, nhóm middleware có thể không tìm được dòng tương ứng. Lưu **UTC timestamp và local timestamp với timezone rõ ràng**, tránh bỏ qua lỗi do hai hệ báo lệch múi giờ hoặc đổi ngày.

## 10. Enhancement, custom validation và lỗi xuất hiện sau transport

SAP có thể được mở rộng qua **BAdI, user exits, customer exits, BTE, substitutions/validations, enhancement spots, custom programs/API, BRF+ rules** hoặc tích hợp bên ngoài. Tùy module và phiên bản, framework/cơ chế cụ thể khác nhau.

### 10.1. Khi nào nghi enhancement?

- Standard transaction với data thông thường chạy đúng, nhưng lỗi chỉ xuất hiện với **company, plant, business partner hoặc document type đặc biệt**.
- Field đích bị đổi khác so với nguồn/master/config, có dấu hiệu **custom derivation**.
- Sự cố xuất hiện ngay sau **transport/release**, trong khi cùng loại nghiệp vụ trước đó hoạt động.
- Log/stack/job trace chứa **customer namespace Z/Y**, implementation hoặc class custom **có liên quan trực tiếp**, chứ không chỉ tình cờ hiện trong stack.
- Business requirement mô tả quy tắc chưa có ở standard và từng được triển khai bằng extension.

**Chỉ là giả thuyết** nếu chưa có trace/debug/version comparison. Không gán nguyên nhân “do Z-code” chỉ vì chứng từ sai.

### 10.2. Cách phối hợp phân tích enhancement

| Bước | Functional cung cấp | ABAP/Technical kiểm tra |
| --- | --- | --- |
| Xác định hành vi kỳ vọng | Business rule, company/material/BP, before/after values, FI/CO impact | Điểm gọi (call point), implementation active, điều kiện chạy |
| Xác định phạm vi lỗi | Trường hợp lỗi và một trường hợp đối chứng chạy đúng | Compare branch/derivation, context fields và code path |
| Kiểm chứng cấu hình/master | Screens/config values và căn cứ requirement | Logic sử dụng master/config và fallback |
| Truy vết code | Timestamp, source/target document keys, error class/number | Debug trong QA được phép, stack, validation, BAdI implementation |
| Kiểm soát thay đổi | Acceptance criteria, tác động liên phân hệ | Transport versions, change reference, code diff, regression scope |
| Kiểm chứng fix | UAT datasets, expected accounting/quantity và negative cases | Unit tests, technical tests, error-handling và logging |

**SE18/SE19** là ví dụ cho BAdI definition/implementation trong nhiều hệ on-premise; không phải tất cả enhancement đều nằm ở đó. Với S/4HANA Cloud có thể là **custom logic app/business context và released BAdIs**, phải tuân phương thức extensibility được hỗ trợ.

**Không debug trực tiếp production tùy tiện**, không đặt external breakpoint kéo dài trên luồng tài chính đang hoạt động hoặc thay đổi code/activation ngoài change control. Nếu cần quan sát production, Basis/Security cho phép **trace thời gian ngắn có kiểm soát** và che dữ liệu nhạy cảm.

### 10.3. Thiết kế fix theo nguyên tắc phòng lỗi

1. Xác định **root cause** có thể tái hiện, nêu field/condition và bằng chứng.
2. Cập nhật **functional specification** nếu logic yêu cầu thay đổi, không chỉ sửa code theo triệu chứng.
3. Đảm bảo **validation** phát thông báo rõ ràng và có thể tìm trong log, không silently drop.
4. Tránh thay đổi **FI account, posting date, quantity hoặc tax** ngoài quy tắc đã được phê duyệt.
5. Thử **positive, negative, boundary, authorization, reprocessing, reversal** và phạm vi chịu ảnh hưởng của transport.
6. Ghi **transport/change ID**, reviewer, timestamp và kết quả deployment/reconciliation.
7. Nếu lỗi đã tạo tài liệu sai, xử lý **business correction** (reversal/cancel/repost/adjustment có quyền), không mặc nhiên code fix sẽ tự sửa chứng từ cũ.

## 11. Ví dụ A — Billing có nhưng FI chưa được ghi nhận

### 11.1. Bối cảnh và số liệu

Company code **1000**, sales area thuộc company 1000, customer **TEST-C01**, vật tư thành phẩm **FG-100** đã được giao. Giả định một giao dịch bán theo luồng chuẩn delivery-related billing, lượng **10 EA**, đơn giá **2.000.000 VND/EA**, **VAT giả định 10%** và **giá vốn 1.200.000 VND/EA**, không có discount, currency difference, return hay credit memo. Các mã sau chỉ là ví dụ:

- Sales order: **SO-50001001**, item 10.
- Delivery đã PGI: **DN-80001001**, material document có posting ngày 20/03/2027.
- Billing: **BILL-90001001**, người dùng đã tạo, nhưng kiểm tra thấy **accounting document chưa có**.
- Một phần của sự cố: UI báo invoice tạo thành công, báo cáo SD có billing 10 EA, **FI revenue và AR vẫn không ghi nhận từ billing** ở thời điểm điều tra.

### 11.2. Expected tài chính

```text
PGI quantity = 10 EA
COGS = 10 × 1.200.000 = 12.000.000 VND

Billing net value = 10 × 2.000.000 = 20.000.000 VND
Output VAT giả định = 20.000.000 × 10% = 2.000.000 VND
Gross AR = 20.000.000 + 2.000.000 = 22.000.000 VND

At PGI (giả định hàng tồn có định giá):
  Dr COGS                                12.000.000
     Cr Inventory                                     12.000.000

At billing-to-FI successful transfer:
  Dr Customer AR                         22.000.000
     Cr Revenue                                       20.000.000
     Cr Output VAT                                     2.000.000
```

**Chỉ có PGI thành công** thì FI giá vốn có thể đã ghi, nhưng **chưa có billing accounting document** thì không thể kết luận revenue 20 triệu và AR 22 triệu đã post. Không tạo journal doanh thu bằng tay để “bù” khi chưa xác định có billing accounting transfer bị trì hoãn hoặc lỗi.

### 11.3. Chuỗi điều tra

| Bước | Functional xác minh | Technical tham gia khi nào |
| --- | --- | --- |
| 1 | Xem billing/document flow, payer, tax, currency, company, accounting transfer status | Chưa cần nếu nguyên nhân hiển thị rõ ở nghiệp vụ |
| 2 | Kiểm tra account determination cho revenue, tax, AR reconciliation, posting period; đọc error message | ABAP/technical nếu thông báo/field không phù hợp logic chuẩn và có dấu hiệu custom |
| 3 | Kiểm tra billing đã post FI chưa, có reversal/cancellation hoặc người dùng tra sai ledger/period | FI/Integration nếu reference không thống nhất |
| 4 | Nếu phát sinh dump/update error/job failure, lấy timestamp, user, transaction, job và log tương ứng | ABAP/Basis xem ST22/SM13/SM37/SLG1 theo dấu hiệu |
| 5 | Nếu thấy field custom như profit center/reference bị thay sai, đưa mẫu lỗi và mẫu đối chứng | ABAP xác định implementation, code path; Functional duyệt expected derivation |
| 6 | Sửa đúng nguyên nhân, sử dụng chức năng hạch toán lại/chuyển accounting theo quyền | Change/transport hoặc xử lý job lỗi nếu thực sự cần |
| 7 | Mở FI accounting document và đối chiếu 20 triệu revenue, 2 triệu tax, 22 triệu AR | Test + reviewer kiểm tra không duplicate invoice/FI |

**Tránh nhầm lẫn:** **VFX3** là ví dụ transaction thường dùng trong một số hệ để xử lý billing documents bị chặn cho accounting; **VF03** có thể xem billing. Không đảm bảo mọi tenant có cùng giao diện; dùng app/status thực tế. Có billing document không có nghĩa sẽ tìm thấy lỗi trong ST22.

### 11.4. Phân nhánh RCA, không kết luận tùy tiện

- **Nếu log chỉ rõ thiếu account determination** và config thực tế thiếu mapping, root cause hướng **functional configuration**, không cần quy kết enhancement.
- **Nếu log cho thấy custom validation từ chối profit center** mà rule chưa được business phê duyệt, Functional + ABAP cần so **requirement, implementation và data**; có thể là custom logic hoặc dữ liệu nguồn sai.
- **Nếu FI document thực ra đã tạo** nhưng báo cáo chạy sai ledger/company/posting date hoặc selection, đây là **report/scope mismatch**.
- **Nếu update task termination**, Basis/ABAP phải xem update logs và trạng thái commit trước khi chạy lại, tránh nhân đôi.

**Bằng chứng đóng:** billing reference, accounting document key, FI customer line, revenue/tax G/L, posting date, error log trước/sau, kết quả non-duplication. Lỗi chỉ được đánh dấu resolved khi **FI actual khớp expected**, không phải khi “ST22 hết lỗi”.

## 12. Ví dụ B — Inbound IDoc hóa đơn mua lỗi, nguy cơ ghi AP trùng

### 12.1. Dữ kiện

Company code/plant **1000**, supplier **TEST-V01**, material **RM-100**, PO item 10, GR trước đó đã ghi **80 EA** ở **500.000 VND/EA**. Hàng nhập theo giả định **valuated stock**, không QM hold, không price difference; invoice nguồn gửi từ hệ ngoài cho **80 EA**, VAT đầu vào giả định **10%**, đủ điều kiện ghi nhận; không WHT hoặc phí. Giả định hệ thống dùng **inbound IDoc kết nối quy trình invoice verification**, còn message/basic type chính xác được lấy từ interface specification chứ không tự bịa.

Sự cố: inbound IDoc **IDOC-00002001** có application status **51**, ví dụ **message “Tax code TX not defined for company/country”**. Đây là **log minh họa**, không phải thông điệp SAP được xác minh trong hệ thống cụ thể. Số FI invoice chưa xuất hiện trong scope.

### 12.2. Kỳ vọng số lượng và kế toán

```text
GR amount = 80 × 500.000 = 40.000.000 VND
Invoice net = 80 × 500.000 = 40.000.000 VND
Input VAT giả định = 40.000.000 × 10% = 4.000.000 VND
Gross supplier AP = 44.000.000 VND

GR posting trước đó:
  Dr Inventory                         40.000.000
     Cr GR/IR                                       40.000.000

Nếu inbound invoice được post đúng theo thiết kế:
  Dr GR/IR                             40.000.000
  Dr Input VAT                           4.000.000
     Cr Supplier AP                                  44.000.000

GR/IR còn lại (chỉ trong ca này) = 40.000.000 Cr − 40.000.000 Dr = 0
Stock quantity vẫn là 80 EA sau invoice, không tăng thêm 80 EA.
```

Khi inbound IDoc status **51** chưa tạo invoice, không thể coi **AP 44 triệu đã post**. Cũng không được sửa application document bằng một FI journal độc lập để che lỗi IDoc vì có thể tạo AP trùng nếu IDoc được sửa/reprocess sau đó.

### 12.3. Phân công và tiến trình

| Bước | Người thực hiện | Điều phải xác minh |
| --- | --- | --- |
| 1. Chứng từ nguồn | Functional MM/AP | PO/GR đúng quantity, valuation, tax policy và invoice reference |
| 2. IDoc | Integration + Functional | WE02/WE05: status 51, control record, segment/field tax, sender và timestamp |
| 3. Mapping | Integration | Payload nguồn là tax code gì, mapping rule, receiver company/country, external invoice key |
| 4. Config/master | FI/MM Functional | Tax code được phép/đúng policy, posting period, company, supplier; không tự tạo tax code thiếu căn cứ |
| 5. Enhancement (nếu có dấu hiệu) | ABAP | Custom mapping/validation gọi đúng lúc nào, có override tax field không |
| 6. Quyết định sửa | Business owner + Functional/Integration | Sửa dữ liệu nguồn, mapping, config hoặc code sau khi xác minh root cause |
| 7. Chống trùng | FI/AP + Integration | Không có invoice/AP posting tương ứng, duplicate reference và related messages |
| 8. Reprocessing | Integration được ủy quyền | Reprocess theo cơ chế được hỗ trợ (ví dụ BD87 nếu phù hợp), ghi người/time/status |
| 9. Xác nhận kết quả | FI/MM Functional | IDoc success + supplier invoice + FI AP 44 triệu + GR/IR 0 + không duplicate |

**Điểm mấu chốt:** một interface có thể nhận lại cùng external invoice number bằng **IDoc mới**. Trước mọi retry, tìm cả **IDoc cũ, invoice reference ở MM/AP và FI vendor open items**. Chỉ có thể đóng sự cố sau khi **một** invoice hợp lệ đã post, các message khác được xử lý/đánh dấu theo quy trình và stock/AP/GRIR khớp.

### 12.4. Tình huống mở rộng: technical success nhưng accounting mismatch

Nếu IDoc chuyển từ 51 sang 53 và invoice **tạo được chứng từ**, nhưng FI có AP **48.400.000** thay vì **44.000.000**, cần kiểm tra **pricing/tax code/amount, currency, rounding, multiple invoice lines, account determination và prior postings**. Không tự suy sai khác 4,4 triệu do middleware; có thể là **gross tax tính trên một cơ sở khác**, duplicate item hoặc do người đối chiếu đọc nhầm tài khoản. Cần giữ cả mapping payload **và actual FI journal** để RCA.

## 13. Ví dụ C — Queue bị chặn ảnh hưởng GR, sản xuất và reconciliation

Nhà máy **1000** có luồng gửi goods movement từ hệ quản lý kho sang SAP thông qua queue. Một queue bị chặn khiến **hai yêu cầu xác nhận nhập kho tiếp theo** chưa xử lý. Kho vật lý thấy đã nhập **120 EA**, trong khi inventory management tại SAP mới ghi **80 EA** của chứng từ trước đó; cùng scope và giả định không có biến động khác.

```text
Kho vật lý theo kiểm đếm (giả định)  = 120 EA
SAP IM posted inventory             = 80 EA
Chênh tạm thời                      = 120 − 80 = 40 EA
```

**Functional** phải xác định **40 EA** tương ứng message/source documents nào, trạng thái posting tại SAP, có order/batch/stock type liên quan, có GR/inspection lot hoặc FI inventory/GRIR thật chưa. **Integration/Basis** xem queue và LUW theo trình tự; kiểm tra message nào kẹt và lý do. **ABAP** chỉ cần tham gia nếu log/call stack chỉ ra lỗi code/validation.

Không được **post GR thủ công 40 EA rồi restart queue** mà chưa thiết kế cơ chế chống trùng: queue hoạt động lại có thể post thêm 40 EA lần nữa khiến hệ thống tăng thành **160 EA**, nếu không có duplicate check.

| Trạng thái | Kho vật lý | SAP IM | Kết luận kiểm tra |
| --- | ---: | ---: | --- |
| Trước khi sửa queue | 120 EA | 80 EA | Chênh 40 EA, chưa biết backend đã commit một phần không |
| Sau xử lý đúng và xác nhận posting còn thiếu | 120 EA | 120 EA | Chênh 0 EA, kiểm tra material document/FI đi kèm |
| Nếu đã post 40 EA thủ công rồi queue chạy lại không kiểm soát | 120 EA | Có thể 160 EA | **Duplicate** cần xử lý theo chứng từ và reversal có thẩm quyền |

Các con số minh họa đơn giản; khi có EWM, QM stock, batch, special stock hoặc movement chưa hoàn tất, **không cộng tất cả stock type như một** và không đồng nhất “đã putaway” với “ERP GR đã post”. Sự cố liên quan kế toán phải đối chiếu cả **valuation và FI documents**, không chỉ quantity.

## 14. RCA: từ triệu chứng đến nguyên nhân đã chứng minh

### 14.1. Cây giả thuyết

| Nhóm nguyên nhân | Giả thuyết | Bằng chứng ủng hộ hoặc bác bỏ |
| --- | --- | --- |
| **Business process** | Chưa thực hiện bước PGI, UD, release, clearing hoặc posting | Document flow/status, nhiệm vụ còn mở |
| **Master data** | BP/material/plant/tax/valuation/account fields thiếu hoặc sai | Master record, thời điểm hiệu lực, change history |
| **Customizing** | Account determination, tolerance, movement mapping hoặc period rule sai | Config value, business specification, environment compare |
| **Authorization** | User/service account không đủ quyền | SU53/authorization trace, user context, failure time |
| **Application enhancement** | BAdI/user exit/custom validation đổi field hoặc từ chối transaction | Trace/debug trong QA, implementation và code diff |
| **Integration mapping** | Payload sai trường, UoM, currency, tax, partner hoặc document key | Source payload, target payload, mapping step và specification |
| **Transport/connectivity** | RFC/HTTP auth, certificate, network, timeout | SM58/destination/gateway/middleware monitor |
| **Async queue/job** | Queue block, background job cancel, update failure, ordering | SMQ1/SMQ2, SM37, SM13, timestamp |
| **Duplicate/commit uncertainty** | Receiver đã commit nhưng sender timeout, retry tạo lặp | FI/source docs, external reference, TID/correlation và retry records |
| **Reporting scope** | G/L có post nhưng báo cáo sai company/ledger/currency/date | FI accounting doc, reconciliation selection |

### 14.2. Mẫu “5 Whys” có bằng chứng

**Triệu chứng giả định:** inbound invoice đi vào IDoc status 51, không có AP.

1. Vì sao chưa có AP? Vì **inbound application processing** không post invoice (status record 51).
2. Vì sao không post? Vì **tax code trong payload không hợp lệ** cho company/country trong ca minh họa.
3. Vì sao code không hợp lệ? Theo log mapping được xác minh, middleware gửi **mã tax nguồn** chưa được map sang mã SAP nhận.
4. Vì sao mapping thiếu? Interface specification chưa mô tả **trường hợp supplier country mới** được triển khai.
5. Vì sao requirement chưa bao phủ? Change request thêm supplier country không đánh giá impact đến integration/tax mapping và regression.

**RCA cuối** chỉ được chấp nhận khi log, payload, interface specification và change history **thực sự hỗ trợ từng bước**. Nếu bằng chứng mới chỉ đến câu 2, phải ghi “root cause đang điều tra”, không bịa các cấp 3–5 cho đủ phương pháp.

### 14.3. Định dạng kết luận RCA

```text
Problem statement:
Confirmed business impact:
Failed layer / first failed operation:
Confirmed root cause + supporting evidence:
Contributing factors:
Why existing controls did not prevent/detect:
Immediate containment:
Permanent corrective action:
Preventive controls (validation/log/alert/retry/idempotency):
Affected documents and required reversals/adjustments:
Owner, change/transport IDs, rollback plan:
SIT/UAT/regression scope and quantitative success criteria:
Approval and closure references:
```

## 15. Handoff chuẩn từ Functional sang kỹ thuật

### 15.1. Ticket mẫu đầy đủ

```text
ID: INC-SAP-2027-0032
Severity: High (mức minh họa; áp dụng policy dự án)
Process: SD billing → FI accounting
Environment: SAP QA, company 1000
Source billing: BILL-90001001 (minh họa)
Business document date: 20/03/2027
Incident timestamp: <UTC + local timezone, lấy từ hệ thống>
Expected:
  Billing 10 EA × 2.000.000 = 20.000.000 VND net
  Output VAT giả định 10% = 2.000.000 VND
  Customer AR = 22.000.000 VND
  FI accounting reference được tạo theo kỳ hợp lệ
Actual:
  Billing tồn tại, accounting status không hoàn tất
  Không tìm thấy accounting document từ billing ở company/kỳ đã xác minh
  Error text: <chép nguyên văn thông điệp thực tế>
Functional checks:
  Billing type, payer, tax condition, account determination, posting period
  Đã so sánh một billing cùng loại chạy thành công
Requested technical investigation:
  Kiểm tra application/job/update/dump logs tương ứng timestamp
  Nếu có evidence custom logic: xác định enhancement/call point
  Cung cấp log/stack và lý do trước khi đề xuất fix
Safeguard:
  Không manual FI booking/retry cho tới khi xác minh post state
Evidence:
  Link billing doc flow, error screenshot, status, FI search filters
Owner: SD/FI Functional + ABAP nếu có bằng chứng liên quan
Closure:
  Một accounting document hợp lệ, đúng 22 triệu AR,
  20 triệu revenue, 2 triệu VAT và không duplicate
```

**Không dùng mã minh họa để tra trong SAP thật**; khi chuyển thành incident phải thay bằng mã document/timestamp thực tế. Ticket phải nêu điều đã **kiểm tra và loại trừ**, giúp kỹ thuật không lặp lại các bước chức năng.

### 15.2. Hai câu hỏi mà kỹ thuật thường cần Functional trả lời

- “**Hành vi đúng phải là gì?**” — trả bằng business specification, ví dụ định lượng và FI expected, không bằng “hệ thống trước đây làm thế”.
- “**Trường hợp nào đang đúng để so?**” — cung cấp một **control case** cùng process, khác đúng biến nghi vấn (company/material/tax code/plant), có đủ logs và reference.

Ngược lại, Functional nên yêu cầu kỹ thuật cung cấp: **điểm lỗi đầu tiên**, logs cho ID liên quan, lý do code/config/mapping gây ra hành vi, rủi ro phạm vi và **bằng chứng test fix**.

## 16. Xử lý sự cố theo mức ảnh hưởng và change control

| Mức ảnh hưởng minh họa | Ví dụ | Điều phối |
| --- | --- | --- |
| **Critical** | Duplicate payments, data corruption, post sai trọng yếu, logistics an toàn bị ảnh hưởng | Incident owner huy động FI/SD/MM + Basis/Integration/Security ngay theo policy; tạm ngưng luồng nếu được phép |
| **High** | Nhiều billing không vào FI ở kỳ khóa, queue kẹt nhiều chứng từ | Xác định work queue/impact, workaround có thẩm quyền, theo dõi thường xuyên |
| **Medium** | Một interface document lỗi nhưng có cách xử lý thủ công được duyệt, impact kiểm soát được | Ticket, owner, SLA và reconciliation định kỳ |
| **Low** | Lỗi màn hình phụ, không mất dữ liệu và không ảnh hưởng số FI/stock | Xếp backlog, xác nhận acceptance sau change |

Đây là **mức ví dụ**, không phải thang severity chuẩn của SAP. Trong mọi cấp cần ghi **impact số lượng/giá trị và phạm vi**, cutoff, số business keys ảnh hưởng, phát sinh mới hay lịch sử.

### 16.1. Containment trước khi fix

- **Dừng reprocessing tự động có kiểm soát** nếu có nguy cơ nhân đôi chứng từ; cần phê duyệt của người quản lý luồng và Basis/Integration.
- **Khoanh vùng** interface, company, partner, documents và thời gian; lưu log trước khi đổi cấu hình.
- **Bảo toàn liên kết** giữa source message, SAP business document và FI; không xóa dấu vết message cũ.
- **Kiểm tra việc kinh doanh đang diễn ra**: invoice/GR/billing nào đang chờ, có cần dừng billing/payment hay release hàng không.
- **Đưa workaround có thẩm quyền**: nếu nhập thủ công được phê duyệt, cần cơ chế đánh dấu/chặn retry duplicate và đối chiếu sau đó.
- **Theo dõi alert/backlog** để phát hiện khi nhiều message mới bị chặn.

**Workaround không phải root-cause fix**. Nếu sửa message bằng tay rồi tiếp tục mà không điều chỉnh mapping, lỗi có thể lặp với dữ liệu mới.

## 17. Retry, reversal và khôi phục an toàn

### 17.1. Quy tắc xác nhận trước khi reprocess

```text
Before retry/reprocess:
  1. Identify unique business key and all related message IDs.
  2. Check whether target business document already exists.
  3. Check FI/CO and material movements, not just UI status.
  4. Confirm no overlapping automatic job/queue will retry the same item.
  5. Confirm business data/config/root cause has been corrected.
  6. Obtain approval, assign operator, record processing window.
  7. Execute via supported transaction/monitor without DB edits.
  8. Record old/new status, target document key, quantities and amounts.
  9. Reconcile target with source and prove no duplicate postings.
```

Không dùng **reversal** nếu chưa kiểm tra transaction/document dependencies. Ví dụ invoice đã được clearing hoặc delivery đã billing cần thứ tự cancellation/credit/reversal theo thiết kế, có thể phải mở kỳ và xin phê duyệt. **ABAP fix không tự đảo sai số liệu FI của chứng từ cũ**.

### 17.2. Hai dạng phản hồi bất đồng bộ

- **Transport success, business failed:** middleware trả HTTP 200 hoặc IDoc đã gửi, nhưng application validation bị lỗi. Cần xử lý nghiệp vụ và xác nhận business document đích.
- **Transport uncertain, business success:** sender timeout nhưng receiver đã commit. Retry thiếu duplicate check có thể tạo **hai invoices/GRs/payments**. Cần query đích theo **external business key** và kiểm soát reprocess.

Dù ở trường hợp nào, điều kiện đóng cuối cùng là **business result đúng và có reference**, không chỉ “thông điệp đã hết đỏ”.

## 18. Ma trận UAT/SIT liên quan log, enhancement và integration

| ID | Tình huống | Expected result và bằng chứng |
| --- | --- | --- |
| **TC01** | Billing 10 EA tạo, accounting transfer thành công | Billing–FI reference; AR 22 triệu, revenue 20 triệu, VAT 2 triệu theo giả định |
| **TC02** | Billing có nhưng accounting transfer lỗi | Có error/status rõ, không ghi FI doanh thu/AR giả; ticket đầy đủ |
| **TC03** | Billing lỗi do thiếu revenue account mapping | Functional xác định config gap, không gán enhancement khi không có bằng chứng |
| **TC04** | Custom validation làm billing fail trong một case | ABAP xác định implementation/condition, Functional duyệt expected, fix regression PASS |
| **TC05** | ST22 dump khi batch/interface chạy | Có timestamp, program, stack, user, liên kết document; xử lý đúng team |
| **TC06** | SLG1 application error nhưng không dump | Lỗi được tìm theo object/reference; không khẳng định ST22 phải có |
| **TC07** | SM37 job Finished nhưng application item bị skip | Báo business failure trong app log/item result; không kết luận job xanh = pass |
| **TC08** | SM13 update termination liên quan chứng từ | Xác định transaction và trạng thái commit trước bất kỳ repeat |
| **TC09** | Inbound IDoc 51 do tax mapping invalid | Giữ error/status, không tạo AP giả; mapping ticket và evidence |
| **TC10** | Inbound IDoc 64 đang chờ xử lý | Chưa báo application posted chỉ vì IDoc đã tồn tại |
| **TC11** | Inbound IDoc 53 tạo invoice đúng | Verify supplier invoice FI AP 44 triệu, input tax 4 triệu và GR/IR 0 ở ví dụ B |
| **TC12** | Outbound IDoc 03 nhưng receiver chưa có document | Không coi receiver business processing đã hoàn tất |
| **TC13** | Reprocess IDoc sau sửa mapping | Status/target docs khớp và không duplicate FI/stock |
| **TC14** | Hai IDoc mang cùng external invoice key | Chặn/nhận diện duplicate theo thiết kế; không nhân đôi AP |
| **TC15** | Sender timeout sau receiver commit | Query đích trước retry, không tạo duplicate chứng từ |
| **TC16** | tRFC destination lỗi kết nối/logon | SM58/SM59 evidence, xử lý cấu hình/kết nối có quyền |
| **TC17** | qRFC queue có message lỗi trước hai message khác | Giữ thứ tự và xử lý queue an toàn, tính backlog/impact |
| **TC18** | API trả HTTP 202 Accepted | Theo dõi async status đến business document, không đánh dấu post thành công sớm |
| **TC19** | API trả HTTP 401/403 | Tách lỗi auth, không đưa secret vào ticket, xử lý Security |
| **TC20** | API 200 nhưng FI document không tồn tại | Functional kiểm tra business status, technical trace và nghiệp vụ đích |
| **TC21** | CPI iFlow success nhưng target FI amount sai | Đối chiếu payload/mapping, target document và FI journal |
| **TC22** | BAdI đổi account/profit center so với rule | Có before/after, debug/log QA và FI impact; fix regression |
| **TC23** | Thay transport ảnh hưởng một company khác | Regression đủ company/material/tax cases, evidence version |
| **TC24** | Source document 40 EA kho đã putaway, SAP IM chưa GR | Chỉ ghi chênh khi so đúng stock type/warehouse event và material docs |
| **TC25** | Queue replay sau manual GR trước đó | Duplicate risk được kiểm tra; tồn không tăng thành 160 EA trong ví dụ C |
| **TC26** | Message bị lỗi ở ngày chốt kỳ, retry ở kỳ sau | Posting date/cutoff và FI impact được review theo policy |
| **TC27** | Cần reprocess payment hoặc billing đã clear/cancel | Kiểm tra dependencies, rollback/reversal và phê duyệt trước thao tác |
| **TC28** | Functional escalation ticket thiếu correlation ID/timezone | Bị yêu cầu bổ sung khi không thể truy log; không tự đánh dấu RCA |
| **TC29** | Trace production chứa PII hoặc token | Quyền/retention/masking đúng; không lộ secrets trong ticket |
| **TC30** | Incident được fix code nhưng chứng từ cũ còn lệch FI | Ticket chưa Resolved cho đến khi business correction/reconciliation đủ |
| **TC31** | Job retry hai lần cùng business key | Expected idempotency hoặc explicit duplicate handling theo interface contract |
| **TC32** | Lỗi tái hiện QA nhưng không xuất hiện PROD | So versions/master/config/roles, không tự suy deployment xong |
| **TC33** | Một IDoc thành công nhưng post nhầm company | Application status good nhưng business reconciliation FAIL, có reference |
| **TC34** | Lỗi authorization của service account | Security xác minh user/role/SoD, không cấp SAP_ALL như workaround mặc định |
| **TC35** | AIF/application monitor có item error | Tìm message theo business key, reprocess theo framework được triển khai |
| **TC36** | Kết thúc sự cố | Root cause đã chứng minh, target docs khớp, logs/evidence, business sign-off |

Các expected trong bảng phải được chuyển thành **test cases cụ thể** với preconditions, company, material/BP, message ID, integration spec, roles, dữ liệu, steps và quantitative verification. Không chạy thử lỗi nguy hiểm bằng cách ngắt production interface, xóa queue hoặc đưa dữ liệu tài chính thật vào message.

## 19. Bài thực hành: viết ticket, chọn log và kết luận đúng mức

### 19.1. Đề bài

Có hai sự cố **độc lập** trong SAP QA; **không cộng dồn số lượng hoặc số tiền** giữa hai ca.

**Ca 1 — SD billing chưa post FI:**

- Billing 5 EA, unit price trước thuế **3.000.000 VND/EA**, output VAT giả định **10%**.
- Billing document được tạo nhưng accounting status không hoàn tất; không thấy FI document liên kết.
- User nói “lỗi enhancement”, nhưng **chưa có dump, log stack hoặc evidence custom code**.

**Ca 2 — Inbound invoice IDoc 51:**

- PO/GR **60 EA**, unit price **400.000 VND/EA**, invoice cùng 60 EA, input VAT giả định **10%**, không có price difference.
- Inbound IDoc có status **51**, message theo ví dụ “Invalid tax code”; chưa tạo supplier invoice/accounting document.
- Integration đề nghị chạy lại IDoc ngay, trong khi chưa kiểm tra invoice reference/duplicate.

**Yêu cầu:**

1. Tính expected revenue, VAT, AR cho ca 1 và invoice net, VAT, AP cho ca 2.
2. Chỉ ra Functional cần kiểm tra gì trước escalation và công cụ technical nên ưu tiên dựa trên triệu chứng.
3. Viết quyết định **có/không reprocess ngay** cho ca 2 và điều kiện xử lý.
4. Nêu ít nhất **ba bằng chứng đóng sự cố** cho mỗi ca.

### 19.2. Đáp án và lập luận

**Ca 1:**

```text
Net sales = 5 × 3.000.000 = 15.000.000 VND
Output VAT giả định = 15.000.000 × 10% = 1.500.000 VND
Customer gross AR = 16.500.000 VND

Expected at successful billing-to-FI transfer:
  Dr Customer AR            16.500.000
     Cr Revenue                         15.000.000
     Cr Output VAT                       1.500.000
```

- Functional đọc **billing accounting status, document flow, payer, revenue account determination, tax, posting period và FI reference**, so với billing thành công tương đương.
- Nếu có error message trong billing, ưu tiên đọc lỗi đó; dùng **SLG1/job/update log** khi kiến trúc/triệu chứng có sinh log. Chỉ chuyển ABAP kiểm tra **BAdI/exit** khi có dấu hiệu custom validation hoặc code path; **không kết luận enhancement lỗi** chỉ theo lời kể.
- Bằng chứng đóng: billing doc và status, FI accounting document cùng posting date/company, G/L lines có revenue **15 triệu**, VAT **1,5 triệu**, AR **16,5 triệu**, và không có invoice/FI duplicate.

**Ca 2:**

```text
GR amount = 60 × 400.000 = 24.000.000 VND
Invoice net = 24.000.000 VND
Input VAT giả định = 24.000.000 × 10% = 2.400.000 VND
Supplier AP gross = 26.400.000 VND

Expected after correct inbound invoice posting:
  Dr GR/IR                  24.000.000
  Dr Input VAT               2.400.000
     Cr Supplier AP                     26.400.000
```

- Functional/MM/FI kiểm tra **PO/GR, company, supplier, tax policy, source invoice reference**, còn Integration kiểm tra **IDoc control/status, payload tax segment và mapping**; ABAP chỉ tham gia nếu log/trace chỉ ra custom validation.
- **Không reprocess ngay.** Cần sửa nguyên nhân tax code theo rule được phê duyệt, kiểm tra message/invoice đã hoặc chưa post, duplicate references và quyền; sau đó reprocess có kiểm soát.
- Bằng chứng đóng: IDoc status và history, supplier invoice/application document, FI lines **Dr GRIR 24 triệu / Dr VAT 2,4 triệu / Cr AP 26,4 triệu**, PO history/GRIR reconciliation và không có AP invoice trùng.

Nếu chỉ trả lời “mở ST22 rồi BD87 cho chạy lại” là chưa đạt vì bỏ qua chứng cứ chức năng, kiểm soát idempotency, account/tax policy và quy trình FI.

## 20. Checklist trước khi đóng incident và bàn giao RCA

| Điều kiện | Cần thấy gì trong hồ sơ |
| --- | --- |
| **Business scope rõ** | Company/plant/ledger, source–target docs, số lượng, giá trị, currency và kỳ |
| **Lỗi có thể tìm lại** | Timestamp/timezone, application message, IDoc/correlation/job/queue IDs phù hợp |
| **Root cause có chứng cứ** | Log/trace, config/master, mapping/code và control case; giả thuyết không bị trình bày như kết luận |
| **Tác động đã khoanh vùng** | Danh sách documents ảnh hưởng, backlog, duplicate risk và FI/MM/CO implications |
| **Fix đúng quyền** | Change/transport, approval, rollback plan; không sửa database/queue production mù |
| **Reprocessing an toàn** | Đã kiểm tra target docs, chống duplicate, log retry và trách nhiệm |
| **Số liệu sau xử lý khớp** | Material quantities, billing/AP/AR/GRIR/revenue/tax/CO và posting period đúng |
| **Kiểm thử đủ phạm vi** | SIT/UAT, regression, negative/edge/rollback scenarios, tester/reviewer sign-off |
| **Audit trail hoàn chỉnh** | Before/after evidence, message/document references, root cause, preventive actions |
| **Theo dõi tái phát** | Monitoring/alert, owner, thời hạn và tiêu chí xác minh sau release |

**Bài học quan trọng:** phối hợp với kỹ thuật hiệu quả không có nghĩa Functional phải biết toàn bộ ABAP hay hạ tầng, mà là **biết chứng từ nào đang sai, sai bao nhiêu, kỳ và công ty nào, ở tầng nào mất dấu, cần log gì để kiểm chứng, và điều kiện nghiệp vụ nào chứng minh đã sửa xong**. Một sự cố chỉ hoàn thành khi **chuỗi chứng từ, trạng thái message và bút toán liên phân hệ** được đối chiếu đầy đủ, không chỉ khi màn hình kỹ thuật chuyển sang màu xanh.
