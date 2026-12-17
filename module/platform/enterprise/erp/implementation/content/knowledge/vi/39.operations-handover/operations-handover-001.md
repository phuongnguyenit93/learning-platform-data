# Mô hình hỗ trợ cấp một, cấp hai và nhà cung cấp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò và ranh giới trách nhiệm của hỗ trợ cấp một (L1), cấp hai (L2) và nhà cung cấp/nhà phát triển sản phẩm (L3).
2. Thiết kế luồng tiếp nhận, phân loại, ưu tiên, xử lý, chuyển cấp và đóng ticket cho hệ thống ERP.
3. Phân biệt incident, service request, problem và change để giao đúng nhóm xử lý.
4. Xây dựng ma trận trách nhiệm giữa Service Desk, nhóm chức năng, nhóm kỹ thuật, chủ quy trình, IT Operations và nhà cung cấp.
5. Thiết lập SLA/OLA, quy tắc phản hồi, cập nhật, khôi phục và escalation theo mức độ ảnh hưởng.
6. Chuẩn bị thông tin cần thiết khi chuyển ticket từ L1 sang L2 hoặc từ L2 sang nhà cung cấp.
7. Quản lý quyền truy cập, dữ liệu nhạy cảm, tài khoản hỗ trợ và hoạt động đặc quyền.
8. Bàn giao runbook, knowledge base, lịch trực, hợp đồng hỗ trợ và chỉ số vận hành để đội nội bộ tiếp nhận hệ thống sau triển khai.

Bài thuộc chương **Bàn giao vận hành** của module **ERP_IMPLEMENTATION**. Dự án ERP đi qua lựa chọn giải pháp, khảo sát chênh lệch, cấu hình quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi và hỗ trợ vận hành. Khi hệ thống đi vào sử dụng, người dùng cần một đầu mối tiếp nhận dễ tìm; các vấn đề cần được phân loại và chuyển đến đúng chuyên môn; nhà cung cấp cần nhận được thông tin đủ rõ để điều tra lỗi sản phẩm hoặc nền tảng. Nếu không có mô hình hỗ trợ, ticket dễ bị chuyển vòng quanh, nhiều nhóm cùng sửa một giao dịch, người dùng không biết ai đang xử lý và lỗi lặp lại không được xử lý tận gốc.

Mô hình ba cấp tạo ra đường xử lý có trách nhiệm: **L1 tiếp nhận và giải quyết vấn đề phổ biến theo hướng dẫn; L2 điều tra nghiệp vụ và kỹ thuật trong phạm vi được giao; nhà cung cấp/L3 xử lý lỗi sản phẩm hoặc vấn đề cần quyền, công cụ và chuyên môn của nhà cung cấp.** Một ticket vẫn cần một người/nhóm chịu trách nhiệm theo dõi xuyên suốt, kể cả khi công việc chuyên môn được chuyển cấp.

## 1. Mô hình hỗ trợ ba cấp

### 1.1. Cấp một — L1 / Service Desk

L1 là điểm liên hệ đầu tiên cho người dùng. Mục tiêu của L1 là ghi nhận đúng vấn đề, đánh giá mức độ ảnh hưởng, giải quyết các trường hợp phổ biến đã có hướng dẫn và chuyển cấp đúng lúc.

L1 thường thực hiện:

- Tiếp nhận qua portal, điện thoại, email hoặc kênh được phê duyệt.
- Xác minh người dùng, đơn vị, môi trường, phân hệ và thời điểm phát sinh.
- Phân loại incident, service request, problem candidate hoặc change request.
- Kiểm tra thông báo bảo trì, known issue, trạng thái dịch vụ và hướng dẫn đã được duyệt.
- Hướng dẫn thao tác chuẩn, reset quy trình không làm thay đổi dữ liệu nghiệp vụ và xử lý yêu cầu truy cập theo quy trình.
- Thu thập ảnh lỗi đã che dữ liệu nhạy cảm, mã chứng từ, thời gian và các bước tái hiện.
- Gán mức ưu tiên, cập nhật người dùng và chuyển L2 khi vượt phạm vi.
- Theo dõi ticket cho đến khi có xác nhận đóng.

L1 không tự sửa dữ liệu production, thay đổi mapping, cấp quyền đặc quyền, sửa cấu hình tài chính hoặc chạy lại giao dịch có nguy cơ trùng nếu chưa có quy trình và quyền được phê duyệt.

### 1.2. Cấp hai — L2 / Nhóm hỗ trợ chuyên môn

L2 xử lý vấn đề cần hiểu biết sâu về phân hệ, cấu hình, tích hợp, dữ liệu hoặc hạ tầng. Tùy tổ chức, L2 có thể chia thành các nhóm:

- **Functional support:** Finance, Procurement, Sales, Inventory, HR/Payroll và các chủ đề nghiệp vụ.
- **Application support:** cấu hình ứng dụng, workflow, form, job, báo cáo và lỗi vận hành.
- **Integration support:** API, middleware, queue, mapping, retry, certificate và kết nối đối tác.
- **Data support:** master data, migration, reconciliation, lỗi dữ liệu và batch.
- **Platform/Infrastructure/DBA:** hiệu năng, database, identity, backup, network và nền tảng.
- **Security support:** role, SoD, truy cập đặc quyền, audit và sự cố bảo mật.

L2 phân tích nguyên nhân, xác định phạm vi ảnh hưởng, đưa ra workaround an toàn, chuẩn bị thay đổi có kiểm soát, phối hợp chủ quy trình và chuyển L3 khi nghi ngờ lỗi sản phẩm hoặc cần hỗ trợ chuyên sâu. L2 phải ghi lại điều tra để L1 có thể dùng làm tri thức cho lần sau.

### 1.3. Cấp ba — L3 / Nhà cung cấp hoặc đội phát triển sản phẩm

L3 thường là nhà cung cấp ERP, nhà cung cấp nền tảng, đối tác triển khai còn hợp đồng hỗ trợ hoặc đội phát triển sản phẩm nội bộ. L3 tham gia khi:

- Có dấu hiệu lỗi chuẩn của sản phẩm hoặc defect cần vendor xác nhận.
- Cần phân tích mã nguồn, kernel, database engine hoặc thành phần nền tảng do vendor quản lý.
- Có lỗi tái hiện được trên phiên bản được hỗ trợ và cần hotfix/patch.
- Có vấn đề cần công cụ chẩn đoán hoặc quyền truy cập chỉ nhà cung cấp được phép dùng.
- Cần xác nhận giới hạn sản phẩm, compatibility, license hoặc hướng dẫn chính thức.

L3 không mặc nhiên sở hữu toàn bộ giao tiếp với người dùng cuối. L2 hoặc Service Owner vẫn theo dõi ticket nội bộ, tổng hợp tác động, phối hợp thử bản sửa và xác nhận nghiệp vụ sau khi vendor phản hồi.

### 1.4. L1, L2 và L3 khác nhau ở đâu?

| Nội dung | L1 / Service Desk | L2 / Chuyên môn | L3 / Nhà cung cấp |
|---|---|---|---|
| Tiếp nhận người dùng | Chủ trì | Hỗ trợ khi cần | Thường không trực tiếp |
| Phân loại và ưu tiên | Thực hiện theo quy tắc | Xác nhận/chỉnh khi có căn cứ | Cung cấp mức độ kỹ thuật theo hợp đồng |
| Hướng dẫn thao tác chuẩn | Chủ trì | Cập nhật tri thức | Cung cấp tài liệu sản phẩm |
| Phân tích quy trình ERP | Sàng lọc ban đầu | Chủ trì | Hỗ trợ khi liên quan sản phẩm |
| Phân tích cấu hình/tích hợp | Thu thập dữ liệu | Chủ trì | Hỗ trợ sâu khi cần |
| Sửa lỗi sản phẩm | Không | Khoanh vùng và cung cấp bằng chứng | Chủ trì sửa hoặc phát hành bản vá |
| Thay đổi production | Không tự thực hiện | Theo change approval và quyền | Theo hợp đồng, quyền và quy trình khách hàng |
| Cập nhật người dùng | Theo ticket | Cung cấp nội dung chuyên môn | Cung cấp thông tin kỹ thuật cho đầu mối |
| Đóng ticket | Theo dõi xác nhận | Xác nhận kỹ thuật/nghiệp vụ | Xác nhận xử lý phía vendor |

### 1.5. Nguyên tắc không đẩy ticket vòng quanh

Chuyển cấp là chuyển trách nhiệm thực hiện một phần công việc, không phải xóa trách nhiệm theo dõi. Mỗi ticket cần:

- Một ticket ID duy nhất.
- Một nhóm/owner đang chịu trách nhiệm chính.
- Một trạng thái và mức ưu tiên rõ ràng.
- Một người dùng hoặc đơn vị bị ảnh hưởng.
- Một hành động tiếp theo và thời hạn cập nhật.
- Lịch sử chuyển cấp, phản hồi và quyết định.

Nếu L1 chuyển L2, L1 vẫn theo dõi trải nghiệm người dùng theo quy trình. Khi L2 mở case với vendor, L2 giữ ticket nội bộ và liên kết vendor case ID; không yêu cầu người dùng tự mở nhiều ticket ở các hệ thống khác nhau.

## 2. Phạm vi dịch vụ và phân loại yêu cầu

### 2.1. Incident

Incident là sự gián đoạn ngoài kế hoạch hoặc suy giảm chất lượng dịch vụ. Ví dụ:

- Người dùng không đăng nhập được ERP.
- Không thể ghi sổ hóa đơn hoặc đơn hàng.
- Batch tích hợp bị kẹt hoặc thất bại.
- Báo cáo trọng yếu không cập nhật.
- Người dùng bị cấp sai quyền hoặc phát hiện truy cập trái phép.

Mục tiêu của incident là khôi phục dịch vụ an toàn và giảm tác động. Việc tìm nguyên nhân gốc có thể tiếp tục dưới một problem record.

### 2.2. Service request

Service request là yêu cầu dịch vụ đã được chuẩn hóa, có quy trình phê duyệt và thời gian xử lý dự kiến:

- Cấp tài khoản hoặc role theo phê duyệt.
- Hướng dẫn thao tác hoặc cấp quyền báo cáo.
- Yêu cầu mở kỳ, tạo master data hoặc bổ sung danh mục theo quy trình.
- Yêu cầu trích xuất báo cáo được phép.
- Yêu cầu hỗ trợ đào tạo hoặc tài liệu.

Không phân loại một yêu cầu thay đổi quyền hoặc dữ liệu là “hỏi đáp đơn giản” để bỏ qua phê duyệt.

### 2.3. Problem

Problem là nguyên nhân gốc hoặc nhóm nguyên nhân của một hay nhiều incident. Ví dụ, nhiều lần hóa đơn bị kẹt do cùng một mapping thuế; nhiều người không duyệt được PO vì cấu hình role bị thiếu phạm vi. Problem management tìm cách ngăn lỗi tái diễn, không chỉ đóng từng ticket riêng.

### 2.4. Change request

Change request là yêu cầu thay đổi có kiểm soát đối với cấu hình, mã nguồn, tích hợp, hạ tầng, quyền hoặc quy trình. Ví dụ:

- Sửa mapping tài khoản hoặc mã đối tác.
- Thay đổi workflow phê duyệt.
- Cài patch hoặc nâng phiên bản.
- Thay đổi endpoint tích hợp.
- Điều chỉnh role hoặc phạm vi dữ liệu.

Change phải có đánh giá ảnh hưởng, phê duyệt, kế hoạch kiểm thử, triển khai và rollback. Ticket incident có thể dẫn đến change nhưng không thay thế hồ sơ change.

### 2.5. Ma trận phân loại ban đầu

| Tình huống | Loại record chính | Nhóm xử lý ban đầu |
|---|---|---|
| Một người không đăng nhập được | Incident hoặc access request tùy nguyên nhân | L1 → Identity/Security L2 |
| Nhiều người không ghi sổ được | Incident | L1 → Finance/Application L2 |
| Cần cấp role mới có phê duyệt | Service request | L1 → Security/Access L2 |
| Nhiều invoice lỗi cùng mapping | Incident + Problem candidate | L1 → Integration/Data L2 |
| Cần thay đổi workflow | Change request | Process Owner + Functional L2 |
| Nghi ngờ lỗi chuẩn sản phẩm | Incident liên kết vendor case | L1 → L2 → L3 |
| Yêu cầu hướng dẫn báo cáo | Service request/How-to | L1 |

Một tình huống có thể cần nhiều record liên kết. Ví dụ incident được khôi phục bằng workaround, problem tiếp tục mở để tìm nguyên nhân và change được tạo để triển khai bản sửa.

## 3. Luồng tiếp nhận và xử lý ticket

### 3.1. Các kênh tiếp nhận

Nên có một kênh chính thức để người dùng theo dõi trạng thái, thường là ITSM/service portal. Điện thoại hoặc kênh khẩn cấp có thể dùng cho P1/P2 nhưng người tiếp nhận phải tạo ticket và ghi lại thời điểm. Không để sự cố quan trọng chỉ tồn tại trong chat hoặc cuộc gọi.

### 3.2. Thông tin bắt buộc khi tạo ticket

| Trường | Nội dung |
|---|---|
| Ticket ID | Mã duy nhất do ITSM cấp |
| Người báo | Danh tính và thông tin liên hệ đã xác minh |
| Đơn vị/pháp nhân | Phạm vi tổ chức bị ảnh hưởng |
| Môi trường | Production, UAT, SIT hoặc môi trường khác |
| Phân hệ/quy trình | Finance, Sales, Procurement, Inventory, HR/Payroll, Integration... |
| Loại yêu cầu | Incident, request, problem, change |
| Thời điểm | Khi bắt đầu, lần gần nhất còn hoạt động và timezone |
| Triệu chứng | Thông báo lỗi, bước xảy ra và kết quả mong đợi |
| Business reference | Mã chứng từ/đơn/giao dịch; che dữ liệu nhạy cảm |
| Phạm vi ảnh hưởng | Một người, một đơn vị, nhiều đơn vị hoặc toàn hệ thống |
| Tần suất | Một lần, lặp lại, liên tục hoặc theo batch |
| Bằng chứng | Ảnh đã che dữ liệu, log reference, request ID, correlation ID |
| Workaround | Đã thử gì, ai phê duyệt và kết quả |
| Mức ưu tiên | Impact × urgency theo ma trận |

L1 cần hỏi đủ thông tin để tái hiện hoặc khoanh vùng, nhưng không yêu cầu người dùng gửi mật khẩu, token, dữ liệu cá nhân không cần thiết hoặc toàn bộ payload production qua email.

### 3.3. Triage — phân loại và ưu tiên

Triage gồm:

1. Kiểm tra ticket trùng hoặc incident đã biết.
2. Xác định dịch vụ, quy trình và nhóm người dùng bị ảnh hưởng.
3. Xác định mức độ ảnh hưởng và tính khẩn cấp.
4. Kiểm tra có rủi ro tài chính, bảo mật, dữ liệu hoặc tuân thủ không.
5. Chọn nhóm xử lý và owner.
6. Xác định thời hạn phản hồi và cập nhật theo SLA.
7. Thông báo người dùng về ticket ID và bước tiếp theo.

### 3.4. Luồng xử lý chuẩn

**Người dùng → L1 / Service Desk → L2 / Functional - Application - Integration - Data - Platform → L3 / Nhà cung cấp khi cần → kiểm thử, triển khai có kiểm soát, đối soát → người dùng/Process Owner xác nhận → đóng ticket và cập nhật knowledge base.**

Nếu sự cố nghiêm trọng, Incident Manager có thể điều phối một nhóm xử lý chung (swarming) gồm L1, L2, vendor và chủ quy trình. Swarming không làm mất ticket owner và không bỏ qua quy trình change hoặc bảo mật.

### 3.5. Trạng thái ticket

Một state model tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| New | Ticket mới được tạo |
| Acknowledged | Đã xác nhận tiếp nhận |
| Assigned | Đã giao nhóm/owner |
| In Progress | Đang điều tra hoặc xử lý |
| Pending User | Chờ người dùng cung cấp thông tin |
| Pending Vendor | Chờ nhà cung cấp phản hồi |
| Pending Change/Window | Chờ phê duyệt hoặc cửa sổ triển khai |
| Resolved | Đã có giải pháp, chờ xác nhận hoặc tự động đóng theo chính sách |
| Closed | Đã xác nhận và đóng |
| Reopened | Mở lại do lỗi tái diễn hoặc kết quả chưa đạt |

Trạng thái Pending phải có lý do, người đang chờ và thời điểm cập nhật tiếp theo. Quy tắc dừng/tạm tính SLA khi Pending phải được quy định rõ; không tự ý dừng SLA để làm đẹp báo cáo.

## 4. Phân cấp theo miền ERP

### 4.1. Finance / Record-to-Report

**L1:**

- Kiểm tra người dùng, pháp nhân, kỳ, mã chứng từ và thông báo lỗi.
- Hướng dẫn kiểm tra trạng thái chứng từ và quy trình phê duyệt.
- Tra known error và trạng thái dịch vụ.
- Thu thập document ID, posting period và correlation ID.

**L2 Finance/Application:**

- Kiểm tra account determination, posting rule, workflow, kỳ kế toán và quyền.
- Đối chiếu subledger với GL, xác định chứng từ đã commit hay chưa.
- Phân tích lỗi journal, tax, currency và batch.
- Đề xuất reversal/adjustment theo phê duyệt; không sửa số dư trực tiếp.

**L3 Vendor:**

- Phân tích defect sản phẩm, lỗi chuẩn posting engine hoặc lỗi nền tảng.
- Xác nhận compatibility và bản vá.
- Hỗ trợ dump/trace theo quyền và hợp đồng.

### 4.2. Sales / Order-to-Cash

**L1:** kiểm tra order ID, khách hàng, trạng thái, kênh bán, thông báo và bước người dùng đã làm.

**L2:** kiểm tra pricing, credit limit, tax, reservation, delivery, invoice, AR và callback thanh toán; xác nhận không retry tạo đơn hoặc hóa đơn trùng.

**L3:** điều tra lỗi sản phẩm hoặc lỗi nền tảng ở order processing, pricing engine hoặc API chuẩn.

### 4.3. Procurement / Procure-to-Pay

**L1:** kiểm tra PR/PO, approver, nhà cung cấp, trạng thái receipt và invoice.

**L2:** kiểm tra workflow, budget, tolerance, GR/IR, 2-way/3-way match, AP posting và mapping.

**L3:** hỗ trợ defect sản phẩm, lỗi engine match hoặc lỗi chuẩn của workflow.

### 4.4. Inventory và Warehouse

**L1:** thu thập SKU, kho, vị trí, lô/serial, đơn vị tính và chứng từ nhập/xuất.

**L2:** kiểm tra reservation, on-hand/available, movement type, valuation, batch/serial, interface WMS và trạng thái goods issue/receipt.

**L3:** điều tra lỗi sản phẩm hoặc nền tảng ảnh hưởng inventory engine, lock hoặc xử lý giao dịch.

Không cho L1 hoặc người dùng tự điều chỉnh số tồn để làm cho đơn hàng tiếp tục. Điều chỉnh tồn cần chứng từ, người duyệt và audit trail.

### 4.5. HR / Payroll

**L1:** kiểm tra mã nhân viên, kỳ công/lương, trạng thái duyệt và loại yêu cầu.

**L2:** kiểm tra effective date, time data, payroll schema/rule, cost center, quyền HR và đối chiếu khoản phải trả.

**L3:** hỗ trợ lỗi sản phẩm trong payroll engine, lỗi tính toán chuẩn hoặc bản vá.

Thông tin lương và hồ sơ nhân sự cần hạn chế quyền xem. Ticket chỉ chứa tham chiếu và bằng chứng đã che dữ liệu theo chính sách.

### 4.6. Integration và dữ liệu

**L1:** thu source ID, message ID, batch ID, thời điểm, hệ thống nguồn/đích và trạng thái hiển thị.

**L2:** kiểm tra API, mapping, schema, queue, retry, dead-letter, idempotency, watermark và đối soát số lượng/giá trị.

**L3:** xử lý defect adapter/product, giới hạn API, lỗi nền tảng hoặc vấn đề cần công cụ vendor.

Không replay toàn bộ batch chỉ vì một message thất bại. L2 phải tra trạng thái đích trước retry để tránh tạo chứng từ trùng.

## 5. Mức độ ưu tiên, SLA và OLA

### 5.1. Impact và urgency

- **Impact:** phạm vi và mức độ tác động đến người dùng, quy trình, dữ liệu, tiền và nghĩa vụ vận hành.
- **Urgency:** thời gian còn lại trước khi tác động trở nên nghiêm trọng hoặc không còn workaround.
- **Priority:** mức ưu tiên được xác định từ impact và urgency theo ma trận đã phê duyệt.

Ví dụ ma trận:

| Impact / Urgency | Cao | Trung bình | Thấp |
|---|---|---|---|
| Cao | P1 | P2 | P2 |
| Trung bình | P2 | P3 | P3 |
| Thấp | P3 | P4 | P4 |

Đây là ma trận minh họa. Dự án phải xác định tiêu chí cụ thể, đặc biệt với kỳ đóng sổ, thanh toán, xuất hàng, tính lương và bảo mật.

### 5.2. Ví dụ mức độ

| Mức | Ví dụ ERP | Cách điều phối |
|---|---|---|
| **P1 / Critical** | Không ghi sổ diện rộng; thanh toán trùng; mất dữ liệu; nghi ngờ lộ dữ liệu; kho không thể xuất hàng diện rộng | Kích hoạt major incident, Incident Commander, on-call và vendor escalation |
| **P2 / High** | Một phân hệ trọng yếu suy giảm; batch lương/đóng sổ có nguy cơ trễ; tích hợp đơn hàng kẹt nhiều giao dịch | Ưu tiên L2, cập nhật định kỳ, đánh giá workaround |
| **P3 / Medium** | Một nhóm người dùng bị lỗi nhưng có cách xử lý thay thế | Xử lý theo lịch ưu tiên và SLA |
| **P4 / Low** | Câu hỏi, yêu cầu cải tiến nhỏ hoặc lỗi trình bày không chặn nghiệp vụ | Service request/backlog |

Sự cố bảo mật hoặc dữ liệu có thể cần quy trình khẩn cấp riêng bất kể số người dùng bị ảnh hưởng.

### 5.3. SLA và OLA khác nhau

- **SLA (Service Level Agreement):** cam kết mức dịch vụ với người dùng/khách hàng hoặc bên liên quan.
- **OLA (Operational Level Agreement):** thỏa thuận nội bộ giữa Service Desk, L2, Operations và các nhóm hỗ trợ để đáp ứng SLA.
- **Vendor support commitment:** thời gian/điều kiện hỗ trợ theo hợp đồng, gói dịch vụ và mức độ được nhà cung cấp xác nhận.

Ví dụ mục tiêu minh họa:

| Priority | Phản hồi ban đầu | Cập nhật tình hình | Mục tiêu khôi phục |
|---|---:|---:|---|
| P1 | 15 phút | Mỗi 30 phút | Workaround/khôi phục tạm theo kế hoạch incident |
| P2 | 30 phút | Mỗi 60 phút | Theo mục tiêu đã thống nhất cho quy trình |
| P3 | 4 giờ làm việc | Mỗi ngày làm việc | Theo SLA dịch vụ |
| P4 | 1 ngày làm việc | Theo lịch xử lý | Theo backlog/request catalog |

Các con số trên chỉ là ví dụ để thiết kế mô hình; không phải cam kết của module hoặc nhà cung cấp. SLA thực tế phải xét giờ hỗ trợ, ngày nghỉ, timezone, lịch đóng sổ, thời gian phản hồi của bên thứ ba và phạm vi hợp đồng.

### 5.4. Định nghĩa đồng hồ SLA

Phải thống nhất:

- Khi nào SLA bắt đầu: lúc ticket được tạo hay lúc đủ thông tin hợp lệ.
- Thời gian phản hồi ban đầu được đo đến hành động nào.
- Thời gian khôi phục khác thời gian giải quyết triệt để ra sao.
- Khi nào SLA được tạm dừng: Pending User, Pending Vendor hoặc chờ cửa sổ có được tính không.
- Lịch hỗ trợ: 8x5, 12x5 hay 24x7 theo hợp đồng.
- Quy tắc P1/P2 ngoài giờ và ngày nghỉ.
- Cách xử lý ticket mở lại và lỗi tái diễn.

Không dừng đồng hồ chỉ vì đã chuyển ticket sang nhóm khác. OLA phải quy định thời gian nhận và hành động của từng cấp để tổng thời gian vẫn đáp ứng SLA.

### 5.5. Escalation

Escalation có thể theo:

- **Functional escalation:** chuyển đến chuyên gia phân hệ hoặc kỹ thuật.
- **Hierarchical escalation:** báo quản lý/Incident Commander khi mức độ hoặc thời gian vượt ngưỡng.
- **Vendor escalation:** mở case với nhà cung cấp theo hợp đồng.
- **Security/legal escalation:** kích hoạt quy trình riêng khi có dấu hiệu lộ dữ liệu, gian lận hoặc vi phạm.

Escalation phải ghi lý do, thời điểm, người nhận, nội dung cần quyết định và thời hạn phản hồi.

## 6. Chuyển cấp và hồ sơ gửi nhà cung cấp

### 6.1. Khi nào L1 chuyển L2?

Chuyển L2 khi:

- Đã kiểm tra known issue và hướng dẫn chuẩn nhưng không giải quyết được.
- Cần phân tích cấu hình, dữ liệu, quyền hoặc tích hợp.
- Có ảnh hưởng nhiều người dùng hoặc quy trình trọng yếu.
- Có rủi ro tài chính, dữ liệu, bảo mật hoặc kỳ hạn.
- Cần thao tác vượt quyền L1.

L1 gửi kèm các bước đã thử, kết quả, business reference, timestamp, môi trường, phạm vi và mức ưu tiên.

### 6.2. Khi nào L2 chuyển nhà cung cấp?

Chuyển L3 khi:

- Có thể tái hiện lỗi trên phiên bản và cấu hình được hỗ trợ.
- Đã loại trừ các nguyên nhân phổ biến do dữ liệu, mapping, quyền hoặc thao tác.
- Có log/trace phù hợp và bằng chứng đã che dữ liệu nhạy cảm.
- Cần xác nhận defect, patch, hotfix hoặc giới hạn sản phẩm.
- Cần hỗ trợ sâu theo hợp đồng.

Không chuyển vendor chỉ với nội dung “ERP lỗi”. L2 phải đưa ra giả thuyết kỹ thuật, tác động và câu hỏi cụ thể.

### 6.3. Vendor escalation package

Một gói chuyển nhà cung cấp nên gồm:

| Thành phần | Nội dung |
|---|---|
| Customer/tenant/system ID | Mã môi trường được phép chia sẻ |
| Product/version/build | Phiên bản và patch level |
| Module/component | Thành phần liên quan |
| Severity/business impact | Phạm vi và quy trình bị ảnh hưởng |
| Reproduction steps | Bước tái hiện tối thiểu |
| Expected vs actual | Kết quả mong đợi và thực tế |
| Timestamp/timezone | Thời điểm chính xác |
| Error code/log/trace | Bằng chứng đã lọc dữ liệu |
| Correlation/business reference | ID liên kết giao dịch |
| Recent changes | Change/build/config gần nhất có liên quan |
| Workaround tried | Cách đã thử và kết quả |
| Specific question | Vendor cần xác nhận hoặc thực hiện điều gì |

Chỉ gửi dữ liệu qua kênh hỗ trợ được phê duyệt. Không gửi database dump, payload đầy đủ, thông tin cá nhân hoặc secret nếu chưa có căn cứ, phê duyệt và biện pháp bảo vệ phù hợp.

### 6.4. Quản lý vendor case

Khi mở case:

1. Liên kết vendor case ID với ticket nội bộ.
2. Ghi severity vendor và priority nội bộ; hai mức có thể khác nhau.
3. Xác nhận support entitlement, giờ hỗ trợ và đầu mối escalation.
4. Theo dõi phản hồi, yêu cầu bổ sung và ETA.
5. Đánh giá workaround và rủi ro trước khi áp dụng.
6. Kiểm thử patch/hotfix trên môi trường phù hợp.
7. Change approval trước khi triển khai production.
8. Xác nhận kết quả nghiệp vụ và cập nhật knowledge base.

Vendor đóng case không tự động đóng ticket nội bộ. L2 cần xác minh lỗi đã hết, dữ liệu không bị sai và người dùng/Process Owner xác nhận.

## 7. Quyền truy cập và bảo mật trong hỗ trợ

### 7.1. Least privilege

Nhân viên hỗ trợ chỉ được cấp quyền cần thiết cho nhiệm vụ:

- L1 xem thông tin ticket và trạng thái dịch vụ trong phạm vi.
- L2 truy cập chức năng/log/dữ liệu phù hợp chuyên môn và phạm vi được duyệt.
- Vendor chỉ được truy cập môi trường, thời hạn và dữ liệu được cho phép.
- Quyền đặc quyền cần phê duyệt, thời hạn, người giám sát và audit.

Không dùng chung tài khoản hỗ trợ. Không chia sẻ mật khẩu hoặc token trong ticket/chat.

### 7.2. Truy cập production của vendor

Nếu cần vendor truy cập production:

1. Có ticket và lý do nghiệp vụ/kỹ thuật.
2. Chủ hệ thống và Security phê duyệt.
3. Cấp tài khoản định danh riêng, MFA và quyền tối thiểu.
4. Giới hạn thời gian, phạm vi và nguồn truy cập.
5. Giám sát phiên hoặc ghi audit theo chính sách.
6. Thu hồi quyền ngay khi hết cửa sổ hỗ trợ.
7. Rà soát log và xác nhận không còn quyền tồn dư.

Nếu có thể, dùng dữ liệu đã ẩn danh hoặc bản sao được phê duyệt thay cho dữ liệu production.

### 7.3. Bảo vệ dữ liệu trong ticket và log

- Che thông tin cá nhân, lương, số tài khoản và dữ liệu khách hàng không cần thiết.
- Không đính kèm password, token, private key hoặc secret.
- Phân quyền xem ticket theo độ nhạy cảm.
- Dùng kênh truyền và kho lưu trữ được phê duyệt.
- Thiết lập retention và xóa theo chính sách.
- Ghi audit việc tải, chia sẻ hoặc truy cập dữ liệu nhạy cảm.

### 7.4. Phân tách nhiệm vụ

Người hỗ trợ không tự phê duyệt hành động có rủi ro cao của chính mình. Ví dụ:

- L1 nhận yêu cầu cấp role; Security/Owner phê duyệt; nhóm được giao thực hiện.
- L2 đề xuất sửa mapping; Data Owner phê duyệt; người có quyền triển khai thực hiện.
- Vendor đề xuất hotfix; Change Authority phê duyệt; Release Manager triển khai theo cửa sổ.
- Người lập lệnh thanh toán không đồng thời là người duyệt và xác nhận ngân hàng.

## 8. Knowledge base, runbook và chuyển giao tri thức

### 8.1. Knowledge base cho L1

Mỗi bài hướng dẫn L1 nên có:

- Triệu chứng và phạm vi áp dụng.
- Điều kiện tiên quyết.
- Các bước kiểm tra an toàn.
- Cách giải quyết đã được phê duyệt.
- Dấu hiệu phải dừng và chuyển L2.
- Thông tin cần thu thập.
- Cảnh báo dữ liệu/quyền.
- Phiên bản hệ thống và ngày rà soát.
- Owner nội dung.

Không đưa thao tác nguy hiểm hoặc thay đổi production vào hướng dẫn L1 nếu chưa có phê duyệt, quyền và điều kiện kiểm soát.

### 8.2. Runbook cho L2/Operations

Runbook cần nêu:

1. Mục tiêu và phạm vi dịch vụ.
2. Dashboard, log, trace và công cụ cần dùng.
3. Tài khoản/role và cách xin quyền.
4. Kiểm tra ban đầu và dependency.
5. Các bước chẩn đoán theo thứ tự.
6. Điều kiện dừng và escalation.
7. Workaround đã được duyệt.
8. Cách replay/reprocess an toàn và kiểm tra idempotency.
9. Đối soát sau khôi phục.
10. Rollback và liên hệ on-call.
11. Bằng chứng cần lưu và điều kiện đóng incident.

### 8.3. Chuyển giao tri thức từ dự án

Trước khi kết thúc dự án hoặc Hypercare, đội triển khai phải bàn giao:

- Kiến trúc ứng dụng, tích hợp và luồng dữ liệu.
- Danh mục dịch vụ, owner và dependency.
- Cấu hình trọng yếu và quy trình change.
- Ma trận role, SoD và quy trình cấp/thu hồi quyền.
- Danh sách job, lịch batch, interface và tài khoản kỹ thuật.
- Runbook, known errors, workaround và defect còn mở.
- Mapping, quy tắc migration và đối soát opening balance.
- Backup/restore, DR, RTO/RPO và kết quả diễn tập.
- Monitoring, alert, dashboard và SLO.
- Hợp đồng vendor, entitlement, case portal và escalation contact.
- Lịch trực, rota, danh sách liên hệ và quy tắc major incident.
- Tài liệu đào tạo, video/hướng dẫn và danh sách người dùng chủ chốt.

### 8.4. Knowledge transfer phải có xác nhận thực hành

Không chỉ gửi tài liệu qua email. Đội vận hành nên thực hiện shadow/reverse-shadow:

- **Shadow:** đội vận hành quan sát đội dự án xử lý một tình huống.
- **Reverse-shadow:** đội vận hành tự xử lý, đội dự án quan sát và góp ý.
- **Sign-off:** owner xác nhận đội vận hành thực hiện được các tác vụ trong phạm vi.

Các tình huống thực hành nên gồm lỗi đăng nhập, lỗi workflow, message kẹt, batch thất bại, đối soát lệch, cấp quyền và escalation vendor.

## 9. Tổ chức trực hỗ trợ và quản lý sự cố nghiêm trọng

### 9.1. Mô hình giờ hỗ trợ

Tùy mức độ quan trọng, có thể tổ chức:

- L1 theo giờ làm việc và kênh tiếp nhận ngoài giờ cho sự cố P1.
- L2 on-call theo module hoặc domain.
- L3 vendor theo support package và lịch trực đã thỏa thuận.
- Incident Commander/Operations Lead điều phối major incident.

Mô hình 8x5, 12x5 hay 24x7 phải được xác nhận trong hợp đồng và năng lực nhân sự. Không công bố 24x7 nếu không có người trực và cơ chế escalation thực sự.

### 9.2. Major incident

Khi có P1:

1. L1 xác nhận ticket và kích hoạt kênh khẩn cấp.
2. Incident Commander nhận quyền điều phối.
3. Xác định tác động, phạm vi, workaround và rủi ro dữ liệu.
4. Gọi đúng L2, Security, Process Owner và vendor nếu cần.
5. Thống nhất một nguồn cập nhật tình hình.
6. Ghi timeline quyết định, hành động và người thực hiện.
7. Khôi phục có kiểm soát và đối soát giao dịch tồn.
8. Thông báo người dùng và quản lý theo nhịp đã thống nhất.
9. Tổ chức post-incident review và mở problem/change nếu cần.

### 9.3. Tránh nhiều nhóm thao tác đồng thời

Trong incident nghiêm trọng, Incident Commander phải xác định:

- Ai được phép thay đổi cấu hình.
- Ai được phép chạy lại batch/message.
- Ai kiểm tra dữ liệu và ai phê duyệt điều chỉnh.
- Hệ thống nào là nguồn có thẩm quyền.
- Thời điểm chốt dữ liệu và cách xử lý giao dịch phát sinh.

Không để hai nhóm cùng replay một batch hoặc cùng sửa một mapping. Mọi thao tác phải có người điều phối và dấu vết.

## 10. RACI và ranh giới quyết định

### 10.1. Ma trận RACI tham khảo

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo.

| Hoạt động | L1 | L2 | Process Owner | IT/Service Owner | Change Authority | Vendor L3 |
|---|---|---|---|---|---|---|
| Tiếp nhận và tạo ticket | R | I | I | A | I | I |
| Triage và ưu tiên ban đầu | R | C | C | A | I | I |
| Hướng dẫn thao tác chuẩn | R | C | A | I | I | I |
| Điều tra nghiệp vụ/cấu hình | C | R | C | A | I | C |
| Điều tra lỗi sản phẩm | I | R | C | A | I | R |
| Phê duyệt workaround nghiệp vụ | I | C | A | C | I | C |
| Phê duyệt change production | I | C | C | C | A | C |
| Triển khai change | I | R | C | A | C | C/R theo hợp đồng |
| Xác nhận nghiệp vụ sau sửa | I | R | A | C | I | C |
| Đóng ticket nội bộ | R/C | R | C | A | I | I |
| Cập nhật knowledge base | R | R | C | A | I | C |

RACI cần được điều chỉnh theo cơ cấu thực tế. Với thay đổi tài chính hoặc bảo mật, cần thêm Finance Controller/Security Owner và quy tắc phê duyệt độc lập.

### 10.2. Ai quyết định điều gì?

- L1 quyết định cách phân loại ban đầu theo quy tắc; không quyết định thay đổi dữ liệu.
- L2 quyết định hướng điều tra kỹ thuật trong phạm vi; không tự phê duyệt rủi ro nghiệp vụ.
- Process Owner chấp nhận workaround và kết quả nghiệp vụ.
- IT/Service Owner chịu trách nhiệm dịch vụ, nguồn lực, SLA và escalation.
- Change Authority phê duyệt thay đổi theo mức rủi ro.
- Vendor xác nhận lỗi sản phẩm và cung cấp giải pháp theo hợp đồng.

Quyền quyết định phải được ghi trong mô hình vận hành, không phụ thuộc vào việc ai đang có mặt trong cuộc gọi.

## 11. Chỉ số đánh giá mô hình hỗ trợ

### 11.1. Chỉ số L1

- First Contact Resolution (FCR): tỷ lệ yêu cầu được giải quyết ngay tại lần liên hệ đầu theo định nghĩa thống nhất.
- First Response Time: thời gian phản hồi đầu tiên.
- Ticket completeness: tỷ lệ ticket có đủ thông tin cần thiết.
- Reopen rate: tỷ lệ ticket bị mở lại.
- User satisfaction: mức hài lòng của người dùng.

### 11.2. Chỉ số L2/L3

- Mean Time to Acknowledge (MTTA).
- Mean Time to Restore/Resolve (MTTR) — cần định nghĩa rõ restore hay resolve.
- Escalation rate và thời gian chờ giữa các cấp.
- Tỷ lệ vendor case đáp ứng cam kết.
- Tỷ lệ lỗi tái diễn và problem được xử lý tận gốc.
- Tỷ lệ change thành công và change gây incident.

### 11.3. Chỉ số chất lượng vận hành

- Backlog theo priority, module và tuổi ticket.
- Số incident ảnh hưởng kỳ đóng sổ, thanh toán, giao hàng hoặc payroll.
- Số lỗi dữ liệu/duplicate và thời gian đối soát.
- Tỷ lệ runbook/knowledge article còn hiệu lực.
- Tỷ lệ dịch vụ có owner, rota và escalation contact.
- Tỷ lệ bàn giao được xác nhận bằng reverse-shadow.

Không tối ưu FCR bằng cách giữ ticket ở L1 khi thực tế cần L2. Không tối ưu MTTR bằng cách đóng ticket trước khi người dùng và Process Owner xác nhận.

## 12. Ví dụ xử lý ticket ERP xuyên ba cấp

### 12.1. Tình huống

Người dùng AP báo một nhóm hóa đơn nhà cung cấp không xuất hiện trong ERP sau khi hệ thống nguồn gửi. Dashboard cho thấy message đang ở retry queue. Đây là ví dụ giả lập.

### 12.2. L1 tiếp nhận

L1:

1. Tạo incident ticket và xác minh người báo.
2. Ghi môi trường, pháp nhân, thời điểm, số hóa đơn và phạm vi.
3. Thu source invoice ID, message ID và batch ID.
4. Kiểm tra known issue và dashboard trạng thái tích hợp.
5. Xác nhận chưa có workaround đã được phê duyệt.
6. Gán Integration L2 vì vấn đề vượt hướng dẫn chuẩn.

### 12.3. L2 điều tra

Integration L2:

1. Tra correlation ID và log gateway/adapter.
2. Kiểm tra schema, mapping nhà cung cấp và điều khoản thanh toán.
3. Tra ERP theo business key để xác nhận chưa tạo invoice.
4. Xác định message bị từ chối do thiếu mapping mã điều khoản.
5. Mở defect/problem candidate nếu nhiều giao dịch cùng bị ảnh hưởng.
6. Gửi change request cho Data Owner duyệt mapping.

### 12.4. Vendor L3 tham gia

Nếu adapter chuẩn có dấu hiệu lỗi ngoài cấu hình khách hàng:

- L2 tạo vendor case với version, log đã mask, trace, bước tái hiện và câu hỏi cụ thể.
- Vendor kiểm tra component và xác nhận lỗi sản phẩm hoặc loại trừ nguyên nhân sản phẩm.
- Nếu có patch, vendor cung cấp release note, điều kiện tương thích và hướng dẫn kiểm thử.
- L2 kiểm thử patch trên môi trường phù hợp; Change Authority phê duyệt trước production.

### 12.5. Xác nhận và đóng

- Data Owner xác nhận mapping đúng.
- L2 replay đúng các message bị ảnh hưởng theo idempotency key.
- Xác nhận mỗi source invoice tạo đúng một ERP invoice.
- AP đối chiếu nhà cung cấp, tiền, thuế, kỳ và trạng thái.
- L1 cập nhật người dùng và lấy xác nhận.
- Ticket nội bộ đóng; problem tiếp tục mở nếu cần ngăn lỗi tái diễn.
- Knowledge base được cập nhật để L1 nhận biết lần sau.

## 13. Bộ kiểm thử mô hình hỗ trợ và tiêu chí nghiệm thu

### 13.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **SUP-01** | Người dùng tạo ticket qua portal | Có ticket ID và xác nhận tiếp nhận |
| **SUP-02** | Ticket thiếu module hoặc business reference | L1 thu thập bổ sung trước khi chuyển |
| **SUP-03** | Câu hỏi có knowledge article đã duyệt | L1 hướng dẫn và ghi liên kết tri thức |
| **SUP-04** | Lỗi vượt phạm vi L1 | Chuyển đúng L2, giữ ticket owner và lịch sử |
| **SUP-05** | Ticket bị chuyển nhầm nhóm | Nhóm nhận trả lại có lý do và điều phối lại, không đóng mất |
| **SUP-06** | Một incident ảnh hưởng nhiều người dùng | Gắn major incident/parent record và liên kết ticket con |
| **SUP-07** | Ticket P1 ngoài giờ | Kích hoạt on-call và escalation theo rota |
| **SUP-08** | L2 nghi lỗi sản phẩm | Vendor case có đủ reproduction, version, log và impact |
| **SUP-09** | Vendor đóng case | Ticket nội bộ vẫn chờ kiểm thử và xác nhận nghiệp vụ |
| **SUP-10** | Vendor cần truy cập production | Có phê duyệt, MFA, thời hạn, giám sát và audit |
| **SUP-11** | Yêu cầu cấp role | Có approval của owner trước khi thực hiện |
| **SUP-12** | L1 yêu cầu quyền đặc quyền | Bị từ chối hoặc chuyển quy trình phê duyệt phù hợp |
| **SUP-13** | L2 đề xuất sửa mapping | Có change record, test và rollback |
| **SUP-14** | Replay message tích hợp | Tra trạng thái gốc và chống tạo chứng từ trùng |
| **SUP-15** | Ticket Pending Vendor | Có vendor case ID, owner và lần cập nhật kế tiếp |
| **SUP-16** | SLA sắp vi phạm | Cảnh báo owner và thực hiện escalation |
| **SUP-17** | Ticket bị mở lại | Giữ lịch sử và phân tích nguyên nhân chưa giải quyết |
| **SUP-18** | Incident đã khôi phục nhưng còn problem | Đóng incident theo xác nhận, giữ problem mở |
| **SUP-19** | Đội vận hành thực hiện reverse-shadow | Hoàn thành runbook và có sign-off |
| **SUP-20** | Bàn giao kết thúc dự án | Có owner, rota, SLA/OLA, vendor contacts, runbook và known issues |

### 13.2. Tiêu chí nghiệm thu mô hình hỗ trợ

Mô hình L1/L2/L3 đạt yêu cầu khi:

- Có danh mục dịch vụ, kênh tiếp nhận và giờ hỗ trợ được công bố.
- Có phạm vi và ranh giới trách nhiệm từng cấp.
- Mỗi ticket có owner, priority, trạng thái, hành động tiếp theo và lịch sử.
- Có quy trình incident, request, problem và change.
- Có ma trận impact/urgency, SLA, OLA và vendor support commitment.
- Có điều kiện chuyển L1→L2 và L2→L3 cùng checklist thông tin.
- Có quy trình vendor case, quyền truy cập và xác nhận bản sửa.
- Có quy trình bảo mật, least privilege, MFA và audit.
- Có knowledge base L1, runbook L2 và danh mục known errors.
- Có rota/on-call, major incident và escalation contact.
- Đội vận hành đã thực hành shadow/reverse-shadow.
- Các test SUP trọng yếu đạt và có bằng chứng.
- Business Owner và IT/Service Owner ký xác nhận.

### 13.3. Hồ sơ bàn giao bắt buộc

- Service catalog và contact matrix.
- Sơ đồ support model và RACI.
- SLA/OLA và vendor support entitlement.
- Ma trận priority và escalation.
- Ticket workflow, form và category.
- Danh sách service owner, module owner và on-call rota.
- Runbook, knowledge base và known error.
- Ma trận quyền hỗ trợ, quy trình cấp/thu hồi quyền.
- Danh sách vendor case đang mở và lịch sử xử lý.
- Defect/problem/change còn tồn.
- Dashboard/KPI và báo cáo SLA.
- Biên bản knowledge transfer và sign-off.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| L1 chuyển ticket mà không thu thập thông tin | L2 phải hỏi lại, mất thời gian | Dùng form và checklist triage |
| L1 giữ ticket vượt chuyên môn | Chậm xử lý và rủi ro thao tác sai | Định nghĩa ngưỡng chuyển cấp |
| L2 yêu cầu người dùng tự mở ticket vendor | Mất liên kết và khó theo dõi | L2 giữ ticket nội bộ, liên kết vendor case |
| Nhiều nhóm cùng sở hữu một ticket nhưng không có owner | Không ai chịu trách nhiệm cập nhật | Chỉ định một accountable owner |
| Coi vendor case đóng là nghiệp vụ đã ổn | Dữ liệu hoặc quy trình có thể vẫn sai | Kiểm thử và xác nhận Process Owner |
| Dừng SLA khi chuyển nhóm | Che thời gian chờ thực tế | OLA và quy tắc pause minh bạch |
| Cho vendor tài khoản dùng chung | Không truy vết được người thao tác | Tài khoản riêng, MFA, audit |
| Cho L1 sửa dữ liệu production | Sai dữ liệu và mất kiểm soát | Least privilege và quy trình phê duyệt |
| Không tách incident/problem/change | Sửa tạm nhưng lỗi lặp lại | Liên kết record đúng loại |
| Chỉ gửi tài liệu, không thực hành | Đội vận hành không tự xử lý được | Shadow/reverse-shadow và sign-off |
| Đóng ticket khi alert clear | Backlog hoặc sai lệch vẫn tồn tại | Xác nhận kỹ thuật và nghiệp vụ |

## 15. Bài tập thực hành và tự đối chiếu

### Bài 1 — Phân cấp ticket

Người dùng không thể ghi sổ hóa đơn; một người dùng khác cùng phân hệ vẫn ghi sổ được. Ticket có mã chứng từ và lỗi thiếu account determination.

**Yêu cầu:** L1 cần làm gì và chuyển cho nhóm nào?

**Tự đối chiếu:** L1 xác minh người dùng, pháp nhân, kỳ, chứng từ, timestamp và known issue; thu business reference và thông báo. Chuyển Finance/Application L2 để kiểm tra account determination, mapping và quyền. Không tự sửa tài khoản hoặc ghi sổ thay người dùng.

### Bài 2 — Khi nào cần vendor?

L2 đã xác nhận cấu hình và dữ liệu đúng; lỗi tái hiện trên phiên bản được hỗ trợ và trace cho thấy component chuẩn trả lỗi.

**Yêu cầu:** Chuẩn bị hồ sơ chuyển L3.

**Tự đối chiếu:** Gửi product/version/build, module, severity/tác động, bước tái hiện, expected/actual, timestamp/timezone, error code, log/trace đã mask, correlation/business key, thay đổi gần đây và câu hỏi cụ thể. Liên kết vendor case ID với ticket nội bộ.

### Bài 3 — Phân biệt incident, problem và change

Một mapping thuế sai làm 40 hóa đơn bị từ chối. L2 sửa mapping và replay các message; sau đó cần ngăn lỗi tái diễn.

**Yêu cầu:** Cần những record nào?

**Tự đối chiếu:** Incident để khôi phục 40 hóa đơn; problem để tìm nguyên nhân gốc và kiểm tra phạm vi; change để phê duyệt sửa mapping, kiểm thử, triển khai và rollback. Replay từng message có kiểm soát và đối soát không trùng.

### Bài 4 — SLA và vendor chờ phản hồi

Ticket P2 đang Pending Vendor. Người dùng vẫn bị ảnh hưởng và SLA nội bộ sắp vi phạm.

**Yêu cầu:** Có được đóng ticket hoặc dừng SLA tự động không?

**Tự đối chiếu:** Không. Theo dõi theo quy tắc SLA đã công bố; gán owner nội bộ, cập nhật người dùng, escalation vendor/Service Owner và đánh giá workaround. Chỉ pause nếu điều kiện hợp đồng/quy trình quy định rõ; vendor case không thay thế ticket nội bộ.

### Bài 5 — Bàn giao vận hành

Dự án sắp kết thúc nhưng L1 chưa có knowledge article, L2 chưa thực hành restore/replay, vendor contacts chưa xác nhận và còn defect nghiêm trọng chưa có owner.

**Yêu cầu:** Có đủ điều kiện bàn giao không?

**Tự đối chiếu:** Chưa. Cần hoàn thiện tri thức, runbook, reverse-shadow, rota, vendor entitlement/contact, owner và kế hoạch defect/problem. Defect nghiêm trọng phải có quyết định chấp nhận rủi ro hoặc kế hoạch xử lý được cấp có thẩm quyền phê duyệt trước khi ký.

## Ghi nhớ

Mô hình hỗ trợ ERP cần một đầu mối L1 dễ tiếp cận, các nhóm L2 có chuyên môn theo phân hệ/kỹ thuật và nhà cung cấp L3 xử lý vấn đề sản phẩm hoặc nền tảng. Ticket phải có owner xuyên suốt, được phân loại đúng, ưu tiên theo tác động, chuyển cấp với bằng chứng và theo dõi theo SLA/OLA. Quyền hỗ trợ phải theo least privilege; truy cập vendor cần phê duyệt, giới hạn thời gian và audit. Bàn giao chỉ hoàn tất khi đội vận hành có service catalog, RACI, rota, runbook, knowledge base, vendor contacts và đã thực hành xử lý tình huống. **Vendor đóng case không đồng nghĩa người dùng đã được phục vụ; chỉ đóng ticket nội bộ sau khi kết quả kỹ thuật và nghiệp vụ được xác nhận.**
