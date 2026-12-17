# Lập hồ sơ đóng sự cố gồm nguyên nhân, quyết định xử lý, bằng chứng và hướng dẫn cho ca sau

## 1. Mục tiêu của hồ sơ đóng sự cố

Một sự cố ERP không kết thúc chỉ vì màn hình hoạt động trở lại hoặc người dùng đã tiếp tục giao dịch. Đội vận hành cần lưu lại điều gì đã xảy ra, ai bị ảnh hưởng, nguyên nhân nào được xác nhận, những quyết định nào đã được đưa ra, bằng chứng nào chứng minh kết quả và công việc gì còn phải tiếp tục. Hồ sơ đóng sự cố giúp người tiếp nhận sau này hiểu được bối cảnh mà không phải dựng lại toàn bộ câu chuyện từ các cuộc gọi, tin nhắn và log rời rạc.

Hồ sơ tốt phục vụ nhiều mục đích: chứng minh dịch vụ đã phục hồi, hỗ trợ kiểm toán, giảm thời gian xử lý sự cố lặp lại, chuyển giao giữa các ca, cung cấp dữ liệu cho Problem Management và cải thiện quy trình. Hồ sơ thiếu timeline hoặc thiếu bằng chứng có thể khiến đội sau lặp lại thao tác nguy hiểm, gửi lại payment chưa rõ trạng thái hoặc mở lại giao dịch khi dữ liệu chưa được đối soát.

Trong dịch vụ **ERP_IMPLEMENTATION**, hồ sơ đóng sự cố cần phản ánh cả tác động kỹ thuật lẫn tác động nghiệp vụ. ERP liên kết tài chính, mua hàng, bán hàng, kho, sản xuất, nhân sự và các hệ thống bên ngoài. Một lỗi queue có thể làm chậm nhận hàng; một lỗi mapping có thể làm sai công nợ dù tổng sổ cái vẫn cân; một timeout có thể khiến người dùng không biết giao dịch đã commit hay chưa. Vì vậy, hồ sơ phải nối được incident, giao dịch, dữ liệu, quyết định và xác nhận của chủ quy trình.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt hồ sơ đóng sự cố với nhật ký thao tác, báo cáo Problem và Change Record.
2. Ghi nhận mã sự cố, mức độ, phạm vi, owner và thời gian theo một chuẩn thống nhất.
3. Xây dựng timeline có múi giờ và phân biệt thời điểm phát hiện, khai báo, xử lý, phục hồi.
4. Mô tả tác động nghiệp vụ bằng dữ liệu có thể kiểm chứng.
5. Phân tích nguyên nhân gốc và phân biệt nguyên nhân đã xác nhận với giả thuyết.
6. Ghi lại quyết định, lựa chọn, người phê duyệt và lý do.
7. Quản lý bằng chứng, tính toàn vẹn và dữ liệu nhạy cảm.
8. Xác minh kết quả khôi phục và rủi ro còn lại.
9. Viết hướng dẫn bàn giao đủ rõ cho ca sau.
10. Hoàn thiện hồ sơ đóng và liên kết các hành động cải tiến.

## 2. Hồ sơ đóng sự cố là gì?

Hồ sơ đóng sự cố (Incident Closure Record) là bản ghi tổng hợp chính thức về một incident sau khi các hoạt động khôi phục và xác minh đã đạt điều kiện đóng theo quy trình. Nó trả lời các câu hỏi:

- Sự cố nào đã xảy ra và khi nào?
- Dịch vụ, quy trình, site và nhóm người dùng nào bị ảnh hưởng?
- Tác động thực tế là gì?
- Đội vận hành đã thực hiện những hành động nào?
- Những quyết định quan trọng do ai đưa ra?
- Nguyên nhân đã được xác nhận tới mức nào?
- Bằng chứng nào chứng minh dịch vụ và dữ liệu đã đúng?
- Rủi ro hoặc công việc nào còn mở?
- Ca sau cần theo dõi điều gì và phải làm gì nếu vấn đề quay lại?

### 2.1. Hồ sơ đóng khác incident log

Incident log ghi diễn biến theo thời gian trong lúc xử lý. Hồ sơ đóng chọn lọc và tổng hợp những thông tin cần thiết để hiểu sự cố, kết quả và phần việc tiếp theo. Hồ sơ đóng không thay thế log gốc; nó tham chiếu tới log, ticket, alert, query và bằng chứng chi tiết.

### 2.2. Hồ sơ đóng khác Problem Record

Incident Management tập trung khôi phục dịch vụ. Problem Management điều tra nguyên nhân nền và ngăn sự cố tái diễn. Có thể đóng incident khi dịch vụ đã phục hồi và rủi ro còn lại được quản lý, trong khi Problem Record vẫn mở để phân tích sâu hoặc triển khai giải pháp dài hạn.

### 2.3. Hồ sơ đóng khác Change Record

Nếu khắc phục cần sửa cấu hình, code, workflow, mapping hoặc hạ tầng, thay đổi phải được quản lý qua Change Management. Hồ sơ incident ghi lại change ID, lý do, người duyệt, thời điểm và kết quả; không dùng hồ sơ đóng để thay thế phê duyệt thay đổi.

## 3. Nguyên tắc lập hồ sơ

### 3.1. Chính xác và có thể kiểm chứng

Ghi điều đã quan sát hoặc đã xác nhận. Phân biệt rõ dữ kiện, suy luận và giả thuyết. Nếu chưa xác định được nguyên nhân gốc, ghi “chưa xác định” cùng kế hoạch điều tra; không chọn một nguyên nhân thuận tiện để đóng ticket.

### 3.2. Có trình tự thời gian

Mỗi sự kiện quan trọng phải có timestamp và timezone. Nếu nguồn log dùng UTC còn nhóm vận hành dùng giờ Việt Nam, cần ghi rõ và quy đổi nhất quán. Không trộn thời gian máy chủ, thời gian người dùng và thời gian ngân hàng mà không nêu nguồn.

### 3.3. Tách hành động khỏi quyết định

Hành động là việc đã thực hiện, ví dụ tạm dừng consumer. Quyết định là lựa chọn được người có thẩm quyền chấp thuận, ví dụ không replay message cho tới khi tra cứu trạng thái giao dịch. Hồ sơ cần ghi cả hai và lý do.

### 3.4. Bảo toàn bằng chứng gốc

Không sửa log gốc, xóa dòng lỗi hoặc chỉnh timestamp để hồ sơ trông gọn hơn. Nếu cần giải thích, bổ sung ghi chú có người ghi và thời điểm. Giữ liên kết tới nguồn evidence và quyền truy cập phù hợp.

### 3.5. Viết cho người không tham gia sự cố

Người trực ca sau có thể chưa biết kiến trúc, thuật ngữ nội bộ hoặc các quyết định trong war room. Viết đủ tên hệ thống, mã giao dịch, phạm vi và bước tiếp theo; tránh viết “đã xử lý như trao đổi” mà không dẫn tới nội dung trao đổi hoặc quyết định.

### 3.6. Không đổ lỗi cá nhân

Phân tích tập trung vào điều kiện hệ thống, quy trình, dữ liệu, quyền, giám sát và yếu tố tổ chức. Nếu thao tác của cá nhân góp phần gây sự cố, mô tả hành vi và điều kiện kiểm soát liên quan bằng ngôn ngữ trung lập, không dùng kết luận quy chụp.

## 4. Cấu trúc tối thiểu của hồ sơ đóng

| Phần | Nội dung bắt buộc |
| --- | --- |
| Incident identity | Incident ID, tiêu đề, loại, severity, trạng thái |
| Ownership | Người điều phối, service owner, process owner, nhóm xử lý |
| Time and scope | Thời gian, timezone, hệ thống, site, quy trình và người dùng |
| Business impact | Giao dịch, số lượng, giá trị, thời gian gián đoạn và tác động |
| Timeline | Phát hiện, khai báo, quyết định, hành động, phục hồi và xác nhận |
| Cause analysis | Triệu chứng, nguyên nhân trực tiếp, nguyên nhân nền, mức độ chắc chắn |
| Decisions | Lựa chọn, lý do, người phê duyệt, thời điểm và rủi ro |
| Resolution | Hành động khôi phục và kết quả |
| Evidence | Log, screenshot, report, reconciliation và sign-off |
| Residual risk | Known issue, workaround, ngoại lệ và kiểm soát tạm |
| Related records | Problem, Change, Security, Vendor hoặc Knowledge Article |
| Follow-up | Action, owner, due date, priority và tiêu chí hoàn tất |
| Next-shift handover | Trạng thái hiện tại, việc cần làm, điều kiện escalation |
| Closure approval | Người xác nhận dịch vụ, nghiệp vụ và đóng incident |

Không phải sự cố nào cũng cần cùng mức chi tiết. Tuy nhiên, các trường về danh tính, tác động, timeline, quyết định, bằng chứng, kết quả và trạng thái phần việc còn lại phải đủ để truy vết.

## 5. Nhận diện và phân loại sự cố

### 5.1. Incident ID và tiêu đề

Incident ID phải duy nhất theo hệ thống quản lý ticket. Tiêu đề nên mô tả dịch vụ và triệu chứng có thể nhận biết, ví dụ:

- “WMS–ERP: goods receipt events bị tồn trong queue tại kho Bắc”.
- “AP payment status không xác định sau timeout khi gửi ngân hàng”.
- “ERP Finance: người dùng không thể post journal trong kỳ hiện tại”.

Tránh tiêu đề mơ hồ như “ERP lỗi”, “cần hỗ trợ gấp” hoặc “đã xử lý”.

### 5.2. Phân loại

Có thể phân loại theo:

- Service/module: Finance, Procurement, Sales, Warehouse, Manufacturing, HR.
- Component: application, database, network, identity, middleware, API, batch.
- Incident type: availability, performance, data integrity, access, integration, security.
- Site/legal entity: địa điểm hoặc pháp nhân bị ảnh hưởng.
- Source: monitoring, user report, vendor alert hoặc reconciliation.

### 5.3. Severity và priority

Severity phản ánh mức tác động và phạm vi; priority xác định thứ tự xử lý dựa trên impact và urgency theo ma trận doanh nghiệp. Ghi mức ban đầu và mức cuối nếu thay đổi trong quá trình xử lý, kèm lý do.

| Mức tham khảo | Đặc điểm |
| --- | --- |
| Critical | Quy trình trọng yếu diện rộng dừng, rủi ro tiền/dữ liệu lớn hoặc nghĩa vụ nghiêm trọng |
| High | Một site hoặc quy trình chính bị gián đoạn, workaround hạn chế |
| Medium | Một chức năng/nhóm người dùng bị ảnh hưởng, có workaround được duyệt |
| Low | Ảnh hưởng nhỏ, không chặn quy trình chính |

Mức cụ thể phải theo incident policy của doanh nghiệp. Không tự đổi severity xuống thấp chỉ để đáp ứng SLA.

## 6. Xác định phạm vi và tác động nghiệp vụ

### 6.1. Phạm vi kỹ thuật

Ghi rõ:

- Environment và phiên bản.
- Application/service/component.
- Database/schema hoặc interface liên quan.
- Site, network zone và endpoint.
- Batch/job/queue và thời điểm cuối chạy thành công.
- Đối tác hoặc dịch vụ bên ngoài.

### 6.2. Phạm vi nghiệp vụ

Ghi:

- Quy trình và bước bị ảnh hưởng.
- Pháp nhân, site, kho, phòng ban.
- Nhóm người dùng và số người bị ảnh hưởng nếu xác định được.
- Loại chứng từ/giao dịch.
- Số lượng giao dịch bị chậm, lỗi, treo hoặc cần kiểm tra.
- Giá trị tiền/số lượng liên quan nếu có thể xác nhận.
- Thời gian gián đoạn và thời gian backlog được xử lý.

### 6.3. Phân biệt tác động đã xác nhận và ước lượng

Ví dụ, “có 120 event trong batch nguồn” là dữ kiện nếu có source manifest. “Có thể ảnh hưởng 120 phiếu nhập kho” chỉ là ước lượng nếu chưa kiểm tra target. Hồ sơ phải ghi nguồn và mức chắc chắn để người đọc không coi số ước lượng là kết quả cuối.

### 6.4. Tác động thứ cấp

Kiểm tra các hệ thống và quy trình phụ thuộc: tồn kho, kế toán, thanh toán, hóa đơn, báo cáo, giao hàng, sản xuất và customer service. Một incident nhỏ ở middleware có thể gây sai lệch downstream dù ERP vẫn đăng nhập bình thường.

## 7. Lập timeline có thể truy vết

### 7.1. Các mốc cần ghi

| Mốc | Ý nghĩa |
| --- | --- |
| First observed | Alert hoặc người dùng đầu tiên phát hiện |
| Incident declared | Thời điểm xác nhận và mở incident |
| Severity assigned | Thời điểm phân loại mức độ |
| Owner assigned | Người điều phối/nhóm chịu trách nhiệm được chỉ định |
| Containment | Ngừng lan rộng hoặc giới hạn tác động |
| Decision points | Các quyết định quan trọng |
| Recovery started | Bắt đầu thao tác khôi phục |
| Technical restored | Thành phần kỹ thuật hoạt động trở lại |
| Business validated | Chủ quy trình xác nhận kết quả |
| Backlog cleared | Giao dịch tồn đọng được xử lý/đối soát |
| Monitoring completed | Theo dõi ổn định đủ điều kiện |
| Incident closed | Người có thẩm quyền đóng incident |

### 7.2. Timeline mẫu

| Thời điểm (ICT, UTC+7) | Sự kiện | Nguồn |
| --- | --- | --- |
| 08:42 | Monitoring cảnh báo queue age vượt ngưỡng | Monitoring alert |
| 08:47 | Service desk nhận báo cáo kho chưa thấy receipt trong ERP | Ticket người dùng |
| 08:55 | Incident được khai báo High; chỉ định incident lead | Incident record |
| 09:03 | Tạm dừng consumer để tránh retry không kiểm soát | Change/technical log |
| 09:12 | Phát hiện message pending và một nhóm event có trạng thái unknown | Broker/ERP log |
| 09:20 | Quyết định tra cứu target theo source event ID trước replay | Decision log |
| 09:38 | Khôi phục consumer sau khi xác nhận dependency | Job log |
| 09:52 | Reconciliation source-to-target hoàn tất | Reconciliation report |
| 10:05 | Warehouse owner xác nhận receipt và tồn kho | Business sign-off |
| 10:30 | Backlog trở về ngưỡng vận hành; kết thúc theo dõi tăng cường | Monitoring |
| 10:40 | Incident đóng, follow-up được chuyển sang Problem Record | Closure approval |

Đây là ví dụ minh họa, không phải dữ kiện của một sự cố thực tế. Thời gian được ghi theo cùng timezone để tránh nhầm giữa log UTC và giờ địa phương.

### 7.3. Ghi thời gian chờ

Nếu xử lý chờ ngân hàng, nhà cung cấp hoặc business approver, ghi rõ thời điểm yêu cầu, thời điểm phản hồi và tác động tới thời gian phục hồi. Điều này giúp phân biệt thời gian thao tác với thời gian chờ phụ thuộc.

## 8. Mô tả triệu chứng và nguyên nhân

### 8.1. Triệu chứng

Triệu chứng là điều người dùng hoặc hệ thống quan sát được: màn hình timeout, queue backlog tăng, payment status pending, journal không post hoặc số dư hiển thị khác báo cáo. Triệu chứng không tự giải thích vì sao sự cố xảy ra.

### 8.2. Nguyên nhân trực tiếp

Nguyên nhân trực tiếp là điều kiện kỹ thuật/nghiệp vụ gần nhất tạo ra lỗi, ví dụ consumer không đọc được message vì credential hết hạn.

### 8.3. Nguyên nhân gốc

Nguyên nhân gốc giải thích vì sao điều kiện trực tiếp xuất hiện và vì sao kiểm soát hiện có không ngăn chặn hoặc phát hiện sớm. Ví dụ quy trình certificate rotation không có owner và cảnh báo hết hạn không được gửi tới nhóm tích hợp.

### 8.4. Yếu tố góp phần

Có thể gồm:

- Thiếu monitoring hoặc alert sai ngưỡng.
- Runbook không có bước xác minh trạng thái.
- Quyền truy cập hoặc trách nhiệm không rõ.
- Kiểm thử không bao phủ tình huống timeout.
- Không có idempotency hoặc correlation ID.
- Thiếu người trực hoặc thiếu escalation.
- Thay đổi cấu hình không được truyền thông.

Không ép buộc phải có một nguyên nhân duy nhất. Một incident có thể phát sinh từ nhiều yếu tố kết hợp.

## 9. Phương pháp phân tích nguyên nhân

### 9.1. Five Whys

Đặt câu hỏi “vì sao” liên tiếp để đi từ triệu chứng tới điều kiện hệ thống cần cải thiện. Không nhất thiết đúng năm câu; dừng khi có nguyên nhân có thể kiểm chứng và có hành động xử lý được.

Ví dụ:

1. Vì sao receipt chưa xuất hiện trong ERP? Vì consumer không xử lý message.
2. Vì sao consumer không xử lý? Vì kết nối tới broker bị từ chối.
3. Vì sao kết nối bị từ chối? Vì credential/certificate đã hết hạn.
4. Vì sao hết hạn không được xử lý trước? Vì lịch rotation không có owner xác nhận.
5. Vì sao không có owner/cảnh báo? Vì quy trình vận hành certificate chưa được bàn giao đầy đủ.

Kết luận cần dựa trên log, cấu hình và xác nhận owner, không chỉ dựa trên chuỗi câu hỏi.

### 9.2. Fishbone

Có thể phân nhóm nguyên nhân theo:

- People: năng lực, lịch trực, bàn giao.
- Process: runbook, approval, escalation, change control.
- Technology: application, database, network, middleware.
- Data: mapping, master, duplicate, missing field.
- Environment: capacity, certificate, endpoint, time zone.
- Measurement: alert, threshold, monitoring và báo cáo.

### 9.3. Phân biệt mức độ chắc chắn

| Trạng thái | Cách ghi |
| --- | --- |
| Confirmed | Có log/bằng chứng và owner xác nhận |
| Probable | Có bằng chứng hỗ trợ nhưng chưa đủ xác nhận đầy đủ |
| Suspected | Giả thuyết cần kiểm tra |
| Unknown | Chưa xác định được |

Hồ sơ có thể đóng về mặt khôi phục khi nguyên nhân nền vẫn đang điều tra, nếu policy cho phép và có Problem Record/owner/follow-up rõ ràng. Không ghi nguyên nhân “confirmed” khi mới là suy đoán.

## 10. Ghi quyết định xử lý

Quyết định cần được ghi riêng khỏi mô tả hành động.

### 10.1. Trường thông tin decision record

| Trường | Nội dung |
| --- | --- |
| Decision ID | Mã quyết định |
| Timestamp/timezone | Thời điểm |
| Context | Dữ kiện tại thời điểm ra quyết định |
| Options considered | Các lựa chọn đã xem xét |
| Selected option | Lựa chọn được chọn |
| Rationale | Lý do và tiêu chí |
| Risk accepted | Rủi ro còn lại được chấp nhận |
| Decision owner | Người có thẩm quyền |
| Consulted parties | Các bên đã tham vấn |
| Approval evidence | Workflow, email chính thức hoặc biên bản |
| Review condition | Điều kiện xem xét lại quyết định |

### 10.2. Ví dụ quyết định

**Tình huống:** middleware timeout sau khi gửi goods receipt event sang ERP; chưa rõ ERP đã commit hay chưa.

- Lựa chọn A: gửi lại toàn bộ batch ngay.
- Lựa chọn B: dừng retry, tra cứu ERP theo source event ID, chỉ replay event chưa commit.
- Lựa chọn C: bỏ các event có trạng thái unknown và xử lý thủ công.

**Quyết định:** chọn B vì giảm nguy cơ tạo goods receipt trùng và vẫn bảo toàn khả năng xử lý các event chưa commit. Business owner và integration owner xác nhận phạm vi đối soát; incident commander ghi nhận quyết định và thời điểm.

### 10.3. Ghi cả quyết định không thực hiện

Nếu nhóm quyết định không restart database, không replay queue hoặc không mở giao dịch, ghi rõ lý do và điều kiện để xem xét lại. Những quyết định “không làm” thường quan trọng để ca sau không lặp lại thao tác đã bị loại trừ.

## 11. Ghi hành động khắc phục và phục hồi

### 11.1. Hành động containment

Containment giới hạn tác động trong khi điều tra, ví dụ tạm dừng consumer, khóa payment run, chặn một endpoint hoặc chuyển quy trình sang chế độ thủ công đã duyệt.

### 11.2. Hành động recovery

Recovery đưa dịch vụ về trạng thái hoạt động: sửa credential, khôi phục kết nối, chạy lại job, phục hồi database hoặc mở lại workflow. Mỗi hành động cần task ID, người thực hiện, thời gian, kết quả và bằng chứng.

### 11.3. Hành động corrective/preventive

Corrective action xử lý nguyên nhân đã xảy ra. Preventive action giảm khả năng tái diễn hoặc phát hiện sớm hơn. Ví dụ:

- Thêm cảnh báo certificate sắp hết hạn.
- Chuyển credential ownership sang nhóm tích hợp.
- Bổ sung idempotency check và replay procedure.
- Cập nhật runbook và đào tạo ca trực.
- Thêm reconciliation tự động.

### 11.4. Không gộp hành động dài hạn vào incident resolution

Nếu incident đã phục hồi nhưng cần triển khai patch vào tuần sau, incident có thể đóng khi điều kiện đóng đạt; patch phải có Change Record, owner, due date và theo dõi riêng. Không ghi “đã khắc phục hoàn toàn” nếu chỉ mới có workaround.

## 12. Quản lý bằng chứng

Bằng chứng phải hỗ trợ các kết luận về phát hiện, nguyên nhân, hành động, khôi phục và tác động.

### 12.1. Các loại bằng chứng

| Nhóm | Ví dụ |
| --- | --- |
| Monitoring | Alert, metric, dashboard, service health |
| Application | Application log, error code, trace/correlation ID |
| Database | Query result được phê duyệt, transaction status, integrity check |
| Integration | Message ID, queue offset, retry/dead-letter, API response |
| Business | Chứng từ, invoice, GR, journal, payment reference |
| Reconciliation | Source-to-target count, quantity/value variance, control total |
| Security | Audit event, access change, privileged session record |
| Communication | Incident update, approval, user notification |
| Recovery | Backup ID, restore log, health check và test result |

### 12.2. Evidence register

| Evidence ID | Mô tả | Nguồn | Thời điểm | Người thu thập | Vị trí/tham chiếu | Kết luận được hỗ trợ |
| --- | --- | --- | --- | --- | --- | --- |
| EV-01 | Alert queue age | Monitoring | 08:42 ICT | Operations | Link/log ID | Thời điểm phát hiện |
| EV-02 | Broker authentication error | Middleware log | 09:12 ICT | Integration | Trace ID | Nguyên nhân trực tiếp |
| EV-03 | ERP transaction lookup | ERP audit/report | 09:20 ICT | Functional support | Event ID list | Trạng thái commit |
| EV-04 | Reconciliation report | Data/Finance | 09:52 ICT | Data owner | Report ID | Không mất/không trùng |
| EV-05 | Business validation | Warehouse owner | 10:05 ICT | Process owner | Sign-off ID | Quy trình phục hồi |

Đây là cấu trúc minh họa. Evidence ID phải liên kết tới nơi lưu trữ thực tế theo quyền truy cập của tổ chức.

### 12.3. Chất lượng bằng chứng

Mỗi bằng chứng cần:

- Có nguồn và thời điểm.
- Liên kết được với Incident ID.
- Có phạm vi rõ: hệ thống, site, giao dịch hoặc đối tượng.
- Không bị chỉnh sửa ngoài quy trình.
- Đủ ngữ cảnh để người khác hiểu.
- Có người thu thập hoặc owner.
- Hỗ trợ một kết luận cụ thể.

### 12.4. Bảo vệ dữ liệu nhạy cảm

Không đưa mật khẩu, token, private key, dữ liệu thẻ, thông tin cá nhân không cần thiết hoặc toàn bộ file tài chính vào ticket. Dùng tham chiếu tới kho evidence có kiểm soát; che/mask dữ liệu trên screenshot; giới hạn quyền theo vai trò và retention policy.

### 12.5. Integrity và chain of custody

Với sự cố nghiêm trọng hoặc có khả năng điều tra bảo mật, lưu bản gốc, checksum/hash nếu quy trình yêu cầu, người thu thập, thời điểm, nơi lưu và mọi lần chuyển giao. Không tự tính hoặc công bố hash như bằng chứng nếu công cụ và quy trình chưa được xác nhận.

## 13. Xác minh dịch vụ và dữ liệu đã phục hồi

### 13.1. Technical restored

Ghi các kiểm tra kỹ thuật:

- Service/process health.
- Database connection và consistency.
- Authentication/authorization.
- API/interface connectivity.
- Queue depth, oldest message age và failed count.
- Batch/scheduler state.
- Error rate và response time.
- Monitoring/alert hoạt động.

### 13.2. Business validated

Chủ quy trình cần xác nhận giao dịch đại diện và dữ liệu:

- Chứng từ được tạo hoặc cập nhật đúng.
- Trạng thái workflow/approval chính xác.
- Số lượng, giá trị và số dư đúng.
- Không mất hoặc tạo trùng giao dịch.
- Các hệ thống phụ thuộc nhất quán.
- Báo cáo phản ánh dữ liệu mới.

### 13.3. Đối soát theo khóa nghiệp vụ

Không chỉ so tổng. Ví dụ AR phải kiểm tra customer, invoice, due date và amount; inventory phải kiểm tra material, warehouse, lot, UOM và quantity; payment phải kiểm tra instruction ID, beneficiary, amount và bank status.

### 13.4. Giao dịch Committed, Pending và Unknown

| Trạng thái | Cách xử lý trong hồ sơ |
| --- | --- |
| Committed | Dẫn chứng từ/transaction ID và xác nhận dữ liệu |
| Not committed | Ghi lý do và bước retry/nhập lại được duyệt |
| Pending | Ghi queue/job/reference, owner và lần kiểm tra tiếp theo |
| Unknown outcome | Không retry mù; ghi bước tra cứu và người chịu trách nhiệm |

### 13.5. Backlog

Nếu dịch vụ đã phục hồi nhưng backlog chưa hết, incident có thể chỉ được chuyển sang monitoring hoặc resolved-pending-follow-up theo policy. Ghi số lượng tồn, tuổi lâu nhất, tốc độ xử lý, ETA có cơ sở và ngưỡng escalation. Không ghi “normal” khi queue vẫn tăng hoặc giao dịch trọng yếu còn chưa rõ.

## 14. Xử lý workaround và rủi ro còn lại

### 14.1. Workaround

Workaround là cách tạm thời giúp duy trì công việc khi nguyên nhân gốc chưa được xử lý hoàn toàn. Hồ sơ phải ghi:

- Lý do cần workaround.
- Quy trình/phạm vi được phép.
- Người phê duyệt.
- Người thực hiện và người kiểm tra.
- Thời hạn hoặc điều kiện dừng.
- Cách đối soát giao dịch phát sinh.
- Kế hoạch thay thế bằng giải pháp chính thức.

### 14.2. Residual risk

Ghi rõ rủi ro chưa được loại bỏ, khả năng xảy ra, tác động, kiểm soát hiện tại, owner, due date và người chấp nhận. Không ghi “không còn rủi ro” nếu còn workaround, defect hoặc action item.

### 14.3. Risk acceptance

Chỉ người có thẩm quyền theo governance mới được chấp nhận rủi ro. Hồ sơ cần liên kết approval và ngày hết hạn/đánh giá lại. Rủi ro vượt ngưỡng phải được escalate, không được coi là đã chấp nhận chỉ vì không ai phản hồi.

## 15. Liên kết Problem, Change và Known Error

### 15.1. Problem Record

Tạo hoặc liên kết Problem Record khi cần điều tra nguyên nhân nền, xu hướng lặp lại hoặc hành động phòng ngừa. Ghi Problem ID, owner, trạng thái và kế hoạch phân tích.

### 15.2. Change Record

Nếu cần thay đổi cấu hình, code, mapping, certificate, firewall, database hoặc workflow, ghi Change ID và trạng thái phê duyệt. Nếu change chưa triển khai, hồ sơ incident phải nêu rõ nguyên nhân chưa được xử lý triệt để.

### 15.3. Known Error/Knowledge Article

Nếu đã biết lỗi và có workaround được xác nhận, liên kết Known Error hoặc bài hướng dẫn để service desk và ca sau xử lý nhất quán. Bài viết cần owner, version, phạm vi áp dụng và ngày rà soát.

### 15.4. Liên kết không thay thế nội dung

Hồ sơ đóng vẫn cần tóm tắt nguyên nhân, quyết định và bằng chứng chính. Chỉ ghi “xem Problem ID” hoặc “đã có Change” là không đủ cho người đọc cần hiểu kết quả incident.

## 16. Hướng dẫn bàn giao cho ca sau

Đây là phần quan trọng khi incident được đóng trong lúc còn công việc theo dõi hoặc khi ca khác tiếp nhận vận hành. Hướng dẫn phải đủ cụ thể để người nhận biết hiện trạng, hành động được phép và điều kiện escalation.

### 16.1. Nội dung bàn giao tối thiểu

- Trạng thái dịch vụ hiện tại và phạm vi đã phục hồi.
- Quy trình/site/người dùng còn bị ảnh hưởng.
- Incident ID và các record liên quan.
- Nguyên nhân đã xác nhận, giả thuyết còn mở.
- Quyết định đã đưa ra và giới hạn của quyết định.
- Workaround đang áp dụng, owner và thời hạn.
- Giao dịch committed/pending/unknown cần theo dõi.
- Queue/backlog, oldest age và ngưỡng cảnh báo.
- Ticket/action còn mở, owner và due date.
- Bằng chứng và dashboard cần theo dõi.
- Thời điểm cập nhật tiếp theo.
- Người cần liên hệ và escalation path.

### 16.2. Viết hành động rõ ràng

Không viết:

- “Theo dõi thêm”.
- “Kiểm tra nếu cần”.
- “Nhờ team tích hợp xem”.
- “Đợi vendor”.

Nên viết:

- “Ca 2 kiểm tra queue WMS-ERP mỗi 15 phút tới khi oldest message age dưới ngưỡng vận hành; nếu tăng liên tiếp hai lần, gọi Integration on-call và cập nhật Incident Commander.”
- “Không replay event có trạng thái Unknown trước khi tra cứu ERP theo source event ID; Finance/Warehouse owner xác nhận danh sách trước khi chạy lại.”
- “Treasury kiểm tra bank reference với ngân hàng trước khi tạo payment instruction mới; không gửi lại file pending.”

Khoảng thời gian và ngưỡng trong ví dụ cần thay bằng giá trị đã được tổ chức phê duyệt.

### 16.3. Handover acknowledgment

Người giao ca và người nhận ca xác nhận:

- Đã đọc nội dung và bằng chứng.
- Hiểu trạng thái và giới hạn thao tác.
- Nhận owner cho từng việc còn mở.
- Biết thời điểm cập nhật và escalation.
- Có quyền/công cụ cần thiết.

Nếu người nhận không xác nhận, ghi rõ tình trạng và escalate tới shift lead/operations manager.

## 17. Quyết định khi nào được đóng incident

### 17.1. Resolved

Dịch vụ hoặc chức năng đã được khôi phục theo tiêu chí kỹ thuật. Có thể còn bước xác nhận nghiệp vụ hoặc monitoring tùy quy trình.

### 17.2. Closed

Incident được đóng khi:

- Phạm vi và tác động đã được ghi nhận.
- Dịch vụ được khôi phục hoặc có quyết định xử lý chính thức theo policy.
- Kết quả kỹ thuật và nghiệp vụ được xác minh ở mức yêu cầu.
- Người dùng/process owner được thông báo.
- Bằng chứng chính được liên kết.
- Workaround/rủi ro còn lại có owner và approval.
- Ticket/action cần theo dõi đã được chuyển sang record phù hợp.
- Hướng dẫn ca sau được hoàn tất nếu còn công việc.
- Người có thẩm quyền đóng đã xác nhận.

### 17.3. Không đóng chỉ vì hết SLA

SLA là cam kết thời gian phản hồi/khôi phục, không phải tiêu chí chứng minh sự cố đã giải quyết. Nếu chưa đủ bằng chứng hoặc còn giao dịch unknown, cần giữ trạng thái phù hợp và escalation.

### 17.4. Reopen

Nếu cùng triệu chứng tái diễn trong thời gian theo dõi hoặc kết quả xác minh không đạt, reopen theo policy hoặc tạo incident mới có liên kết. Ghi lý do, thời điểm và bằng chứng để tránh làm mất lịch sử.

## 18. Mẫu hồ sơ đóng sự cố

Có thể dùng cấu trúc sau trong hệ thống ticket/ITSM. Điều chỉnh trường theo quy trình của doanh nghiệp.

### 18.1. Incident summary

| Trường | Giá trị |
| --- | --- |
| Incident ID | [INC-YYYY-NNNN] |
| Title | [Service + symptom + scope] |
| Service/module | [ERP module/service] |
| Severity/Priority | [Initial → final, rationale] |
| Site/legal entity | [Affected scope] |
| Opened/declared | [Timestamp + timezone] |
| Resolved/closed | [Timestamp + timezone] |
| Incident owner | [Name/role] |
| Process owner | [Name/role] |
| Status | [Resolved/Closed/Monitoring] |

### 18.2. Business impact

- Quy trình bị ảnh hưởng:
- Nhóm người dùng/site:
- Số giao dịch bị ảnh hưởng:
- Giá trị/số lượng liên quan:
- Thời gian gián đoạn:
- Giao dịch đã xác nhận bị mất/trùng:
- Workaround và ảnh hưởng:
- Nguồn xác nhận:

### 18.3. Root cause

- Triệu chứng:
- Nguyên nhân trực tiếp:
- Nguyên nhân gốc:
- Yếu tố góp phần:
- Mức chắc chắn: Confirmed/Probable/Suspected/Unknown
- Bằng chứng hỗ trợ:
- Phần cần Problem Management điều tra thêm:

### 18.4. Decision and action log

| Time | Decision/action | Options/rationale | Owner/approver | Result/evidence |
| --- | --- | --- | --- | --- |
| [Time] | [Action or decision] | [Why selected] | [Role/name] | [Reference] |

### 18.5. Resolution and validation

- Containment:
- Recovery action:
- Technical validation:
- Business validation:
- Reconciliation:
- Backlog status:
- Actual restoration time:
- User/process owner notification:

### 18.6. Evidence register

| Evidence ID | Source | Timestamp | Owner | Storage reference | Supports |
| --- | --- | --- | --- | --- | --- |
| [EV-01] | [System/log/report] | [Time + timezone] | [Name/role] | [Link/ID] | [Finding] |

### 18.7. Residual risk and follow-up

| Item | Type | Owner | Due date | Priority | Completion evidence |
| --- | --- | --- | --- | --- | --- |
| [Action] | [Problem/Change/Knowledge/Risk] | [Owner] | [Date] | [Level] | [Evidence] |

### 18.8. Next-shift instructions

- Trạng thái hiện tại:
- Việc cần tiếp tục:
- Việc không được thực hiện:
- Ngưỡng/điều kiện escalation:
- Người liên hệ:
- Thời điểm cập nhật tiếp theo:
- Người giao ca/người nhận ca:

### 18.9. Closure approval

- Technical owner:
- Process/business owner:
- Service owner/incident manager:
- Approval reference:
- Closure timestamp:

## 19. Ví dụ thực hành: WMS–ERP chậm đồng bộ phiếu nhập kho

### 19.1. Bối cảnh

Một kho dùng WMS để ghi nhận hàng nhận. WMS gửi goods receipt event sang ERP qua middleware. Monitoring phát hiện queue age tăng; nhân viên kho báo một số phiếu chưa xuất hiện trong ERP. Một phần event đã được ERP commit nhưng acknowledgment bị mất; một phần khác vẫn pending. Nếu gửi lại toàn bộ batch ngay, có nguy cơ tạo goods receipt trùng.

Đây là ví dụ minh họa để luyện cách lập hồ sơ; số lượng và mốc thời gian không đại diện cho một incident thực tế.

### 19.2. Phạm vi ảnh hưởng

- Service: ERP Warehouse và WMS integration.
- Site: một kho.
- Quy trình: nhận hàng và cập nhật tồn kho.
- Triệu chứng: receipt event chậm xuất hiện trong ERP.
- Rủi ro: missing/duplicate goods receipt và lệch tồn kho.
- Phạm vi giao dịch: ghi theo source event ID và đối chiếu từng receipt.

### 19.3. Timeline

| Time ICT | Sự kiện |
| --- | --- |
| 08:42 | Alert queue age vượt ngưỡng |
| 08:47 | Kho báo receipt chưa xuất hiện |
| 08:55 | Incident High được mở |
| 09:03 | Tạm dừng consumer để tránh retry không kiểm soát |
| 09:12 | Xác nhận broker authentication error và một nhóm event Unknown |
| 09:20 | Quyết định tra cứu target theo source event ID trước replay |
| 09:38 | Khôi phục kết nối và consumer theo runbook |
| 09:52 | Đối chiếu source-to-target hoàn tất |
| 10:05 | Warehouse owner ký xác nhận |
| 10:30 | Queue backlog trở về ngưỡng |
| 10:40 | Incident đóng; Problem Record tiếp tục theo dõi certificate process |

### 19.4. Nguyên nhân

- Triệu chứng: WMS receipt chưa hiển thị đầy đủ trên ERP.
- Nguyên nhân trực tiếp: consumer không kết nối được broker do credential/certificate hết hạn.
- Nguyên nhân nền: lịch rotation và cảnh báo hết hạn chưa có owner xác nhận đầy đủ.
- Yếu tố góp phần: runbook chưa yêu cầu tra cứu Unknown outcome trước replay.
- Mức chắc chắn: Confirmed sau khi đối chiếu log broker, trạng thái credential và lịch rotation.

### 19.5. Quyết định

Không replay toàn bộ batch. Nhóm dừng consumer, tra cứu ERP theo source event ID, phân loại Committed/Pending/Unknown rồi chỉ xử lý event chưa commit. Integration owner phê duyệt cách replay; Warehouse owner xác nhận kết quả nghiệp vụ; Incident Commander ghi quyết định và thời điểm.

### 19.6. Bằng chứng

- EV-01: Monitoring alert queue age.
- EV-02: Broker authentication log.
- EV-03: Credential/certificate status và rotation record.
- EV-04: Danh sách source event ID và ERP transaction lookup.
- EV-05: Reconciliation report theo receipt, quantity, warehouse và lot.
- EV-06: Warehouse owner sign-off.
- EV-07: Queue health sau khi xử lý backlog.

### 19.7. Kết quả và việc còn lại

- Consumer đã hoạt động trở lại.
- Source events được phân loại và đối chiếu theo từng ID.
- Không replay các event đã commit.
- Pending event được xử lý theo runbook.
- Warehouse owner xác nhận số lượng và trạng thái receipt.
- Problem Record được tạo để hoàn thiện certificate ownership/alert.
- Change Record được yêu cầu nếu cần cập nhật cấu hình cảnh báo hoặc quy trình rotation.

### 19.8. Hướng dẫn cho ca sau

- Theo dõi queue age và oldest message theo dashboard tích hợp.
- Không replay event có trạng thái Unknown trước khi tra cứu ERP theo source event ID.
- Nếu broker authentication error tái diễn, liên hệ Integration on-call và Security/Certificate owner.
- Theo dõi Problem Record về certificate rotation; owner và due date phải được điền trong ITSM.
- Nếu reconciliation lệch hoặc có duplicate, dừng xử lý receipt liên quan và gọi Warehouse owner.
- Cập nhật Incident Commander/Operations Lead theo nhịp đã quy định.

## 20. Chỉ số đánh giá chất lượng hồ sơ đóng

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Closure completeness | Incident có đủ trường bắt buộc / incident đã đóng | Chất lượng hồ sơ |
| Timeline completeness | Mốc có timestamp/source / mốc bắt buộc | Khả năng truy vết |
| Evidence coverage | Kết luận trọng yếu có evidence / tổng kết luận trọng yếu | Mức chứng minh |
| Root-cause quality | Incident có cause status và Problem link khi cần | Chất lượng phân tích |
| Decision traceability | Quyết định trọng yếu có approver/rationale | Trách nhiệm giải trình |
| Business validation rate | Incident cần xác nhận có sign-off / incident thuộc phạm vi | Xác nhận nghiệp vụ |
| Reopen rate | Incident reopen / incident closed | Chất lượng xử lý |
| Repeat incident rate | Incident lặp cùng nguyên nhân / tổng incident | Hiệu quả phòng ngừa |
| Handover completeness | Handover có owner, next action và escalation | Chất lượng bàn giao |
| Action closure rate | Follow-up hoàn tất đúng hạn / follow-up đến hạn | Hiệu quả cải tiến |

Không tối ưu KPI bằng cách đóng incident sớm hoặc giảm severity. Cần kiểm tra chất lượng mẫu hồ sơ và phản hồi của ca nhận.

## 21. RACI và trách nhiệm lập hồ sơ

| Hoạt động | Incident Manager | Technical Lead | Process Owner | Evidence/Scribe | Service Desk | Problem Owner |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Khai báo và phân loại | A/R | C | C | I | R | I |
| Ghi timeline | A | R | C | R | C | I |
| Xác định tác động | C | C | A/R | R | C | I |
| Phân tích nguyên nhân kỹ thuật | C | A/R | C | R | I | C |
| Xác nhận nguyên nhân nghiệp vụ | C | C | A/R | R | I | C |
| Ghi quyết định | A/R | C | C | R | I | I |
| Thu thập bằng chứng | A | R | R | R | C | I |
| Business validation | C | C | A/R | R | I | I |
| Hướng dẫn ca sau | A | R | R | R | C | C |
| Theo dõi corrective action | C | R | C | I | I | A/R |
| Đóng incident | A/R | C | C | R | C | I |

RACI cần được điều chỉnh theo quy mô và policy. Người điều phối không thay thế xác nhận kỹ thuật hoặc sign-off nghiệp vụ; người ghi biên bản không tự quyết định mức chấp nhận rủi ro.

## 22. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ghi “đã xử lý” | Không biết nguyên nhân và kết quả | Ghi hành động, quyết định và evidence |
| Nhầm triệu chứng với nguyên nhân gốc | Sự cố dễ tái diễn | RCA và mức độ chắc chắn |
| Ghi timeline không timezone | Không ghép được log | Ghi timezone/source nhất quán |
| Không lượng hóa tác động | Không biết mức ảnh hưởng thực | Count/value/process/site |
| Chỉ lưu screenshot | Thiếu log và tham chiếu giao dịch | Evidence đa nguồn |
| Sửa/xóa log gốc | Mất tính toàn vẹn | Bảo toàn bản gốc, thêm annotation |
| Đóng khi dữ liệu chưa đối soát | Có thể mất/trùng giao dịch | Business validation |
| Ghi nguyên nhân giả thuyết là confirmed | Quyết định cải tiến sai | Gắn nhãn certainty |
| Không ghi ai phê duyệt | Không truy được trách nhiệm | Decision record |
| Không ghi workaround hết hạn | Ca sau tiếp tục dùng cách tạm | Owner và review date |
| Không tạo Problem/Change khi cần | Không xử lý nguyên nhân dài hạn | Liên kết record |
| Handover ghi “theo dõi thêm” | Ca sau không biết làm gì | Action, owner, threshold, next update |
| Đưa dữ liệu nhạy cảm vào ticket | Rò rỉ thông tin | Masking và controlled evidence |
| Đóng incident để đạt SLA | KPI đẹp nhưng vấn đề còn tồn tại | Closure criteria dựa trên bằng chứng |

## 23. Checklist nghiệm thu hồ sơ đóng sự cố

- [ ] Incident ID, tiêu đề, severity, owner và service được ghi rõ.
- [ ] Phạm vi kỹ thuật và nghiệp vụ được xác định.
- [ ] Tác động được lượng hóa và phân biệt dữ kiện/ước lượng.
- [ ] Timeline có timestamp, timezone và nguồn.
- [ ] Triệu chứng, nguyên nhân trực tiếp, nguyên nhân gốc và yếu tố góp phần được tách riêng.
- [ ] Mức chắc chắn của nguyên nhân được ghi.
- [ ] Quyết định có lựa chọn, lý do, người phê duyệt và thời điểm.
- [ ] Hành động containment/recovery có owner, kết quả và evidence.
- [ ] Evidence register có ID, nguồn, timestamp và tham chiếu.
- [ ] Dữ liệu nhạy cảm được che/mask hoặc lưu ở kho kiểm soát.
- [ ] Technical restoration được xác minh.
- [ ] Business validation và reconciliation được đính kèm khi cần.
- [ ] Giao dịch Committed/Pending/Unknown được phân loại.
- [ ] Backlog và workaround có owner, trạng thái và thời hạn.
- [ ] Residual risk có người chấp nhận đúng thẩm quyền.
- [ ] Problem/Change/Known Error liên quan được liên kết.
- [ ] Hướng dẫn ca sau có hành động, người phụ trách và escalation threshold.
- [ ] Người giao ca/người nhận ca xác nhận khi còn việc theo dõi.
- [ ] Closure approval và thời điểm đóng được lưu.

**Nguyên tắc cần nhớ:** hồ sơ chỉ có giá trị khi người không tham gia sự cố vẫn có thể hiểu điều gì đã xảy ra, vì sao đội vận hành chọn cách xử lý đó, bằng chứng nào chứng minh kết quả và ca sau phải làm gì. Đóng incident là kết thúc một vòng khôi phục có kiểm chứng; các rủi ro, Problem, Change và hành động phòng ngừa còn lại phải tiếp tục có owner và được theo dõi riêng.
