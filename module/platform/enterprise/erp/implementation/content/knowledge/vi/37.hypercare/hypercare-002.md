# Tiếp nhận, phân loại và ưu tiên sự cố theo tác động kinh doanh

## 1. Mục tiêu của quy trình quản lý sự cố trong Hypercare

Trong dự án **ERP_IMPLEMENTATION**, sau khi hệ thống được đưa vào sử dụng, người dùng có thể gặp lỗi giao dịch, dữ liệu không khớp, quyền truy cập sai, tích hợp chậm, báo cáo bất thường hoặc quy trình bị gián đoạn. Giai đoạn **Hypercare** cung cấp hỗ trợ tăng cường để nhận diện và xử lý nhanh các vấn đề phát sinh trong hoạt động thực tế, bảo vệ tính liên tục của nghiệp vụ và ổn định hệ thống.

**Tiếp nhận, phân loại và ưu tiên sự cố theo tác động kinh doanh** là quy trình ghi nhận yêu cầu hỗ trợ, xác định đúng loại vấn đề, đánh giá phạm vi và mức độ ảnh hưởng, xếp thứ tự xử lý, giao owner, theo dõi tiến độ, thông báo cho người bị ảnh hưởng và xác nhận kết quả trước khi đóng ticket.

Không phải ticket nào cũng là lỗi phần mềm. Người dùng có thể cần hướng dẫn thao tác, yêu cầu cấp quyền, yêu cầu dữ liệu, báo cáo sai, thay đổi quy trình hoặc phản ánh một giao dịch đang chờ phê duyệt. Phân loại đúng ngay từ đầu giúp vấn đề tới đúng nhóm xử lý và tránh làm chậm các sự cố ảnh hưởng lớn tới vận hành.

Sau bài học, người học có thể:

1. Tiếp nhận sự cố qua các kênh được phê duyệt và tạo ticket đủ thông tin.
2. Phân biệt incident, service request, problem, change và câu hỏi hướng dẫn.
3. Đánh giá impact, urgency và phạm vi ảnh hưởng dựa trên bằng chứng.
4. Gán severity/priority theo ma trận đã thống nhất.
5. Nhận diện major incident và kích hoạt escalation.
6. Điều phối xử lý liên phòng ban, cập nhật người dùng và xác nhận phục hồi.
7. Theo dõi SLA, backlog, lỗi lặp và chỉ số ổn định Hypercare.
8. Bàn giao vấn đề còn mở sang service desk và process owner.

## 2. Phạm vi và định nghĩa

### 2.1. Incident

Incident là sự kiện làm gián đoạn hoặc suy giảm một dịch vụ CNTT hay quy trình nghiệp vụ đã được cung cấp, hoặc một lỗi có khả năng gây tác động không mong muốn tới hoạt động. Mục tiêu xử lý incident là khôi phục dịch vụ và giảm tác động trong thời gian phù hợp.

Ví dụ:

- Người dùng không thể ghi sổ hóa đơn AP.
- Kho không thể ghi nhận goods issue khiến giao hàng bị chậm.
- Interface từ MES không chuyển xác nhận sản xuất sang ERP.
- Payment proposal đưa nhầm hóa đơn đang bị block.
- Một nhóm người dùng mất quyền truy cập chức năng cần thiết.
- Báo cáo tồn kho không khớp số liệu vận hành.

### 2.2. Các loại ticket cần phân biệt

| Loại | Ý nghĩa | Ví dụ | Cách quản lý |
|---|---|---|---|
| Incident | Sự cố hoặc suy giảm dịch vụ/quy trình. | Không ghi sổ được, giao dịch bị lỗi, dữ liệu sai. | Ưu tiên khôi phục và giảm tác động. |
| Service request | Yêu cầu dịch vụ chuẩn, đã có quy trình phê duyệt. | Cấp quyền theo role catalog, tạo user, yêu cầu thiết bị. | Thực hiện theo catalog và approval. |
| Problem | Nguyên nhân gốc hoặc xu hướng đứng sau một hay nhiều incident. | Nhiều lần interface timeout cùng một nguyên nhân. | Phân tích root cause và ngăn tái diễn. |
| Change request | Yêu cầu thay đổi cấu hình, chức năng, quy trình hoặc dữ liệu chuẩn. | Thay approval workflow, thêm trường, đổi tolerance. | Qua change control, đánh giá và phê duyệt. |
| How-to/question | Người dùng cần hướng dẫn hoặc giải thích quy trình. | Không biết tra cứu trạng thái PO. | Hướng dẫn bằng tài liệu/đào tạo; ghi nhận xu hướng nếu lặp. |
| Data correction | Yêu cầu sửa dữ liệu sai đã được xác minh. | Sửa partner mapping hoặc master data. | Theo quy trình data governance, phê duyệt và audit trail. |

Một incident có thể dẫn tới problem record hoặc change request. Không chuyển incident thành change chỉ để giảm số lượng lỗi đang mở. Nếu có nguy cơ dữ liệu hoặc giao dịch bị sai, phải giữ liên kết giữa incident và hành động khắc phục dài hạn.

### 2.3. Phạm vi Hypercare

Hypercare thường tập trung vào:

- Lỗi ảnh hưởng tới quy trình vừa go-live.
- Vấn đề dữ liệu di chuyển, số dư đầu kỳ và mapping.
- Lỗi tích hợp, job, workflow và báo cáo.
- Phân quyền, vai trò và khả năng truy cập.
- Câu hỏi thao tác lặp lại và thiếu hụt tài liệu/đào tạo.
- Sự cố vận hành cần điều phối giữa nhiều phân hệ.
- Theo dõi workaround và rủi ro còn tồn tại.

Phạm vi, thời gian và giờ hỗ trợ phải được dự án công bố. Yêu cầu ngoài phạm vi vẫn cần được định tuyến tới kênh hỗ trợ phù hợp, không bị bỏ qua.

## 3. Nguyên tắc tiếp nhận và xử lý

1. **Một vấn đề – một ticket chính:** tránh tạo nhiều ticket cho cùng một sự cố; liên kết các báo cáo trùng vào ticket gốc.
2. **Ghi nhận trước, phân tích sau:** tạo ticket sớm với dữ liệu tối thiểu, sau đó bổ sung thông tin; không để người dùng phải tự chẩn đoán mới được tiếp nhận.
3. **Đánh giá theo tác động nghiệp vụ:** ưu tiên dựa trên quy trình, giao dịch, khách hàng, tài chính, kiểm soát và thời gian ảnh hưởng.
4. **Không suy đoán nguyên nhân:** ghi triệu chứng và bằng chứng trước khi kết luận lỗi do người dùng, dữ liệu hay phần mềm.
5. **Bảo vệ dữ liệu:** không yêu cầu mật khẩu, token hoặc file chứa thông tin nhạy cảm qua kênh không được phép.
6. **Không tạo thêm rủi ro:** tránh retry, sửa dữ liệu, đảo chứng từ hoặc cấp quyền khi chưa xác minh trạng thái và thẩm quyền.
7. **Có owner xuyên suốt:** mỗi ticket đang mở phải có người/nhóm chịu trách nhiệm và thời điểm cập nhật tiếp theo.
8. **Giao tiếp chủ động:** người báo sự cố biết ticket ID, mức ưu tiên, owner/kênh liên hệ và lần cập nhật tiếp theo.
9. **Xác nhận phục hồi:** chỉ đóng khi kết quả nghiệp vụ được kiểm tra và người dùng/owner xác nhận theo quy trình.
10. **Học từ sự cố:** vấn đề lặp lại phải được phân tích problem, cập nhật tài liệu hoặc thay đổi kiểm soát.

## 4. Kênh tiếp nhận và tạo ticket

### 4.1. Kênh tiếp nhận

Có thể sử dụng:

- Service desk/ITSM portal.
- Hotline Hypercare theo giờ hỗ trợ công bố.
- Kênh hỗ trợ nội bộ được phê duyệt.
- Đầu mối key user tại nhà máy, kho và văn phòng.
- Cơ chế major incident được công bố cho quản lý.

Các kênh phụ như điện thoại hoặc trao đổi trực tiếp vẫn phải được chuyển thành ticket để theo dõi, đo SLA và lưu bằng chứng. Không để xử lý chỉ nằm trong tin nhắn cá nhân.

### 4.2. Thông tin tối thiểu khi tiếp nhận

| Trường | Nội dung cần ghi |
|---|---|
| Ticket ID | Mã duy nhất do hệ thống cấp. |
| Reported by | Người báo sự cố và thông tin liên hệ phù hợp. |
| Business unit/site | Pháp nhân, nhà máy, kho hoặc đơn vị. |
| Process/module | P2P, O2C, R2R, Inventory, Production, HR hoặc module liên quan. |
| Environment | Production, UAT, training hoặc môi trường khác. |
| Occurred at | Thời điểm xảy ra, kèm timezone nếu cần. |
| Symptom | Điều người dùng quan sát được, thông báo hoặc kết quả bất thường. |
| Business impact | Giao dịch/quy trình nào bị ảnh hưởng, số người và thời hạn. |
| Transaction reference | Document ID, order ID, material document hoặc correlation ID. |
| Reproducibility | Luôn xảy ra, thỉnh thoảng hay chỉ một lần. |
| Workaround | Có hay không; ai phê duyệt và kiểm soát ra sao. |
| Evidence | Ảnh/log đã mask, bước tái hiện và kết quả mong đợi/thực tế. |
| Contact window | Thời điểm có thể liên hệ người báo. |

Nếu chưa có đủ thông tin, service desk tạo ticket với trạng thái cần bổ sung và hỗ trợ người báo thu thập dữ liệu. Không trì hoãn tiếp nhận sự cố nghiêm trọng chỉ vì thiếu một trường không thiết yếu.

### 4.3. Câu hỏi tiếp nhận ngắn

Người tiếp nhận nên hỏi:

1. Bạn đang cố hoàn thành công việc gì?
2. Điều gì xảy ra và điều gì đáng lẽ phải xảy ra?
3. Từ khi nào và có còn xảy ra không?
4. Ai/đơn vị/quy trình nào đang bị ảnh hưởng?
5. Có giao dịch nào đã được lưu, gửi, ghi sổ hoặc chuyển sang hệ thống khác chưa?
6. Có mã chứng từ hoặc thông báo nào để tra cứu không?
7. Có cách làm việc tạm thời nào đã được phê duyệt không?

Không yêu cầu người dùng gửi mật khẩu, mã xác thực, token, dữ liệu thẻ hoặc toàn bộ file giao dịch thật qua chat/email không an toàn.

## 5. Phân loại ticket ban đầu

### 5.1. Cây phân loại

~~~text
Người dùng báo vấn đề
        |
        v
Có gián đoạn hoặc suy giảm dịch vụ/quy trình?
       / \
     Có   Không
     |      |
     v      v
 Incident  Yêu cầu chuẩn theo catalog?
              / \
            Có   Không
            |      |
            v      v
      Service request  Cần thay đổi hệ thống/quy trình?
                         / \
                       Có   Không
                       |      |
                       v      v
                  Change request  How-to / data issue / tư vấn
~~~

Nếu có lỗi lặp hoặc nhiều incident cùng triệu chứng, mở/liên kết problem record để điều tra nguyên nhân gốc. Một ticket có thể được phân loại lại sau triage, nhưng phải lưu lịch sử và lý do thay đổi.

### 5.2. Xác định phạm vi hệ thống

Phân loại theo điểm có khả năng phát sinh:

- Ứng dụng ERP và cấu hình.
- Master data/reference data.
- Migration/opening balance.
- Interface/API/EDI/MES/WMS/bank.
- Job/batch và workflow.
- Authorization/identity.
- Report/analytics.
- Network, device, printer, scanner hoặc endpoint.
- Quy trình nghiệp vụ, dữ liệu đầu vào hoặc đào tạo.

Không giao ticket cho đội ERP chỉ vì người dùng nói “ERP lỗi”. Cần xác định triệu chứng, điểm phát sinh và hệ thống liên quan; nếu chưa rõ, service desk giữ vai trò điều phối tới khi xác định được owner.

### 5.3. Phân loại theo quy trình nghiệp vụ

| Quy trình | Ví dụ sự cố | Nhóm cần tham gia |
|---|---|---|
| Procure-to-Pay (P2P) | Không tạo PO, hóa đơn bị block sai, payment proposal lỗi. | Procurement, AP, workflow, Finance, IT. |
| Order-to-Cash (O2C) | Không tạo delivery, credit hold sai, hóa đơn không phát hành. | Sales, warehouse, credit control, Finance. |
| Record-to-Report (R2R) | Không ghi sổ, kỳ đóng, trial balance không khớp. | Finance, CO, FI, data/reporting. |
| Inventory/Warehouse | Tồn không khớp, batch bị giữ, goods movement lỗi. | Warehouse, inventory control, QM, integration. |
| Plan-to-Produce | Lệnh sản xuất, BOM, confirmation hoặc tiêu hao sai. | Planning, production, MM, MES, QM, CO. |
| Asset/maintenance | Không ghi nhận tài sản hoặc lệnh bảo trì bị treo. | Asset accounting, maintenance, procurement. |
| HR/Payroll | Quyền, dữ liệu nhân viên hoặc kết quả tính lương bất thường. | HR, payroll, security, IT. |

## 6. Đánh giá tác động kinh doanh (Impact)

### 6.1. Các chiều impact

Impact mô tả hậu quả nếu sự cố tiếp tục tồn tại. Đánh giá ít nhất:

- **Process continuity:** quy trình có dừng hoàn toàn, chậm hoặc vẫn chạy được không?
- **Scope:** bao nhiêu người, đơn vị, nhà máy, khách hàng hoặc giao dịch bị ảnh hưởng?
- **Financial:** có nguy cơ thanh toán sai, ghi nhận sai, mất doanh thu, tồn kho sai hoặc chi phí phát sinh không?
- **Customer/supplier:** giao hàng, dịch vụ, thanh toán hoặc cam kết với đối tác có bị ảnh hưởng không?
- **Compliance/control:** có vi phạm phê duyệt, phân quyền, thuế, kiểm toán hoặc chính sách không?
- **Data integrity:** có mất, trùng, sai hoặc không truy vết được dữ liệu không?
- **Safety/operations:** có ảnh hưởng an toàn, sản xuất hoặc vận hành hiện trường không?
- **Workaround:** có cách thay thế an toàn và đủ công suất không?

### 6.2. Quy mô ảnh hưởng

Không chỉ đếm số ticket. Một ticket có thể đại diện cho sự cố chung ảnh hưởng hàng trăm người; nhiều ticket có thể chỉ là một lỗi hướng dẫn nhỏ. Cần xác định:

- Một người hay nhiều người?
- Một giao dịch hay toàn bộ giao dịch của quy trình?
- Một địa điểm hay nhiều pháp nhân?
- Một nhóm role hay mọi người dùng?
- Một chức năng phụ hay quy trình trọng yếu?
- Ảnh hưởng đã xảy ra hay mới là rủi ro tiềm ẩn?

### 6.3. Ví dụ đánh giá impact

| Tình huống | Impact sơ bộ | Lý do |
|---|---|---|
| Một người không thấy nút xuất báo cáo nhưng có thể dùng báo cáo chuẩn khác. | Thấp | Workaround sẵn có, không ảnh hưởng số liệu. |
| Một kho không thể ghi goods issue, xe giao hàng đang chờ. | Cao | Hoạt động giao hàng bị gián đoạn tại địa điểm. |
| Payment proposal có nguy cơ thanh toán hóa đơn đang block. | Nghiêm trọng | Rủi ro tài chính và kiểm soát. |
| Interface MES ngừng nhận confirmation ở nhiều dây chuyền. | Nghiêm trọng/Cao | Sản xuất và dữ liệu WIP/tiêu hao có thể bị ảnh hưởng. |
| Báo cáo tổng hợp chậm nhưng giao dịch nền vẫn hoạt động và có báo cáo thay thế được kiểm soát. | Trung bình hoặc thấp | Tác động chủ yếu tới thời gian ra quyết định; cần xác nhận số liệu thay thế. |

Mức impact cuối cùng phải dựa trên phạm vi, thời gian và kiểm soát thực tế của tổ chức.

## 7. Đánh giá tính khẩn cấp (Urgency)

Urgency phản ánh thời gian còn lại trước khi tác động trở nên nghiêm trọng hoặc khó khắc phục. Cần xem:

- Deadline nghiệp vụ: cutoff thanh toán, đóng sổ, giao hàng, ca sản xuất.
- Thời gian hàng hóa hoặc giao dịch bị giữ.
- Có thể chờ tới ca/giờ làm tiếp theo không?
- Tác động có tăng theo thời gian không?
- Workaround có thời hạn hoặc công suất giới hạn không?
- Có rủi ro phát sinh giao dịch trùng hoặc mất dữ liệu nếu chờ không?

| Mức urgency | Mô tả |
|---|---|
| Immediate | Cần hành động ngay để tránh hậu quả nghiêm trọng hoặc lan rộng. |
| High | Cần xử lý trong thời gian ngắn, trước một mốc vận hành gần. |
| Medium | Có thể chờ trong cửa sổ hỗ trợ đã định nhưng cần theo dõi. |
| Low | Có thể lên lịch mà chưa gây ảnh hưởng đáng kể. |

Không nhầm urgency với việc người báo muốn được xử lý ngay. Cần hỏi deadline và hậu quả cụ thể nếu không xử lý trong khoảng thời gian đó.

## 8. Xếp mức ưu tiên (Priority)

### 8.1. Phân biệt impact, urgency, severity và priority

- **Impact:** mức độ ảnh hưởng tới nghiệp vụ.
- **Urgency:** thời gian còn lại trước khi hậu quả trở nên nghiêm trọng.
- **Severity:** mức độ nghiêm trọng của sự cố theo tiêu chuẩn vận hành đã thống nhất.
- **Priority:** thứ tự và tốc độ xử lý so với các ticket khác.

Priority thường được xác định từ impact và urgency, có xét thêm kiểm soát, thời hạn và dependency. Người báo không tự đặt priority cuối cùng; service desk/incident manager xác nhận theo ma trận và có thể nâng mức khi có bằng chứng mới.

### 8.2. Ma trận ưu tiên tham khảo

| Impact \ Urgency | Immediate | High | Medium | Low |
|---|---|---|---|---|
| Critical | P1 | P1 | P2 | P2 |
| High | P1 | P2 | P2 | P3 |
| Medium | P2 | P3 | P3 | P4 |
| Low | P3 | P4 | P4 | P4 |

Ma trận trên là ví dụ để thiết kế. Dự án cần phê duyệt định nghĩa impact/urgency, SLA, giờ hỗ trợ và quy tắc override trước go-live. Một số sự cố bảo mật, an toàn hoặc tuân thủ có thể được nâng priority theo chính sách dù số người dùng bị ảnh hưởng ít.

### 8.3. Định nghĩa priority tham khảo

| Priority | Mô tả | Ví dụ |
|---|---|---|
| P1 – Critical | Quy trình trọng yếu dừng hoặc có nguy cơ gây thiệt hại nghiêm trọng; không có workaround an toàn; cần điều phối tức thời. | Không thể xử lý thanh toán/ghi sổ trọng yếu tại hạn chốt; nhiều dây chuyền dừng do ERP/interface; nghi ngờ giao dịch tài chính sai diện rộng. |
| P2 – High | Một quy trình hoặc địa điểm quan trọng bị ảnh hưởng đáng kể; workaround hạn chế hoặc có deadline gần. | Một kho không thể xuất hàng cho đơn giao trong ngày; workflow phê duyệt của một pháp nhân bị treo. |
| P3 – Medium | Ảnh hưởng có giới hạn, có workaround được kiểm soát và chưa gây dừng quy trình trọng yếu. | Một nhóm người dùng không chạy được báo cáo phụ nhưng có báo cáo thay thế đã xác nhận. |
| P4 – Low | Câu hỏi, lỗi trình bày hoặc tiện ích có tác động thấp và không chặn công việc. | Nhãn trường khó hiểu hoặc yêu cầu cải thiện bố cục. |

### 8.4. Quy tắc nâng/hạ priority

- Nâng priority khi phạm vi lan rộng, workaround thất bại, deadline tới gần hoặc phát hiện rủi ro tài chính/kiểm soát.
- Hạ priority chỉ khi có bằng chứng tác động đã giảm, workaround được xác nhận và người có thẩm quyền đồng ý.
- Ghi lý do, người quyết định và thời điểm thay đổi.
- Không hạ priority chỉ để làm đẹp dashboard hoặc tránh vi phạm SLA.
- Một ticket P1/P2 cần được xem xét lại định kỳ trong suốt thời gian mở.

## 9. SLA, thời gian phản hồi và thời gian khôi phục

### 9.1. Phân biệt các mốc SLA

| Mốc | Ý nghĩa |
|---|---|
| Acknowledge/response | Thời gian từ lúc tiếp nhận đến khi người dùng được xác nhận đã có ticket và đầu mối. |
| Triage | Thời gian để xác định loại, impact, urgency, priority và owner ban đầu. |
| Update interval | Khoảng thời gian tối đa giữa các lần cập nhật cho người báo/nhóm bị ảnh hưởng. |
| Workaround/restore target | Mục tiêu giảm tác động hoặc khôi phục dịch vụ. |
| Resolution target | Mục tiêu xử lý nguyên nhân hoặc hoàn thành yêu cầu, nếu có thể cam kết. |

Khôi phục dịch vụ và sửa triệt để có thể là hai mốc khác nhau. Không giữ incident mở mà không có thông tin chỉ vì permanent fix cần một release sau; có thể khôi phục bằng workaround an toàn, sau đó liên kết problem/change để xử lý dài hạn.

### 9.2. Ví dụ SLA để dự án cấu hình

| Priority | Phản hồi ban đầu | Triage/owner | Cập nhật người dùng | Mục tiêu khôi phục |
|---|---:|---:|---:|---|
| P1 | 15 phút | 30 phút | 30 phút | Liên tục điều phối, mục tiêu theo major incident plan |
| P2 | 30 phút | 1 giờ | 1 giờ | Trong cùng cửa sổ vận hành nếu khả thi |
| P3 | 4 giờ làm việc | 1 ngày làm việc | Mỗi ngày làm việc | Theo kế hoạch đã thống nhất |
| P4 | 1 ngày làm việc | 2 ngày làm việc | Theo mốc xử lý | Theo backlog/lịch phát hành |

Các thời gian này chỉ là ví dụ. Tổ chức phải phê duyệt SLA theo giờ hoạt động, hợp đồng hỗ trợ, múi giờ, lịch ca và năng lực vendor. P1 có thể cần hỗ trợ 24/7 trong giai đoạn go-live nếu phạm vi vận hành yêu cầu.

### 9.3. Đồng hồ SLA

- Ghi timestamp khi ticket được tạo và khi được tiếp nhận.
- Xác định lịch làm việc và ngày nghỉ áp dụng.
- Ghi rõ thời gian chờ người dùng, vendor hoặc quyết định nghiệp vụ.
- Chỉ pause SLA theo quy tắc đã công bố, có lý do và thời điểm.
- Không pause SLA vì ticket bị chuyển nhóm nội bộ.
- Theo dõi cả thời gian khôi phục lẫn thời gian đóng hoàn toàn.

## 10. Triage và giao owner

### 10.1. Các bước triage

1. Xác nhận ticket có phải bản trùng không; nếu trùng, liên kết vào ticket gốc.
2. Kiểm tra người báo, đơn vị, quy trình, môi trường và thời điểm.
3. Xác minh giao dịch đã được lưu/gửi/ghi sổ hay chưa.
4. Xác định loại ticket và phạm vi ảnh hưởng.
5. Đánh giá impact, urgency, priority và rủi ro kiểm soát.
6. Xác định nhóm xử lý đầu tiên và các nhóm cần phối hợp.
7. Ghi next action, owner, due time và lần cập nhật tiếp theo.
8. Thông báo ticket ID, mức ưu tiên và thông tin liên hệ cho người báo.

### 10.2. Ma trận owner theo vấn đề

| Vấn đề | Owner chính | Nhóm phối hợp |
|---|---|---|
| Quy trình nghiệp vụ không đúng | Process owner/workstream functional lead | Key user, ERP functional, OCM |
| Cấu hình ERP | ERP functional/configuration owner | Process owner, technical lead |
| Phân quyền | IAM/security owner | Process owner, service desk |
| Master data | Data owner/steward | Business owner, migration/data team |
| Migration/opening balance | Data migration lead | Finance, warehouse, asset owner |
| Interface/API | Integration lead | Source/target application owner, vendor |
| Báo cáo | Reporting/data owner | Finance/process owner, analytics team |
| Hạ tầng/network/device | Infrastructure/service desk | Site IT, vendor |
| Câu hỏi thao tác | Key user/training lead | Process owner, OCM |
| Rủi ro tài chính/kiểm soát | Control owner/Finance | Security, process owner, project lead |

Ticket có thể có nhiều assignee hoặc resolver group, nhưng phải có một accountable owner điều phối tới khi có quyết định hoặc bàn giao rõ ràng.

### 10.3. Handoff giữa các nhóm

Khi chuyển ticket, nhóm gửi cần cung cấp:

- Triệu chứng và bước tái hiện.
- Các kiểm tra đã thực hiện và kết quả.
- Document ID, event/correlation ID và timestamp.
- Impact/priority hiện tại.
- Rủi ro nếu thao tác tiếp.
- Hành động cần nhóm nhận thực hiện.
- Thời điểm cập nhật tiếp theo.

Nhóm nhận xác nhận đã nhận ownership. Không coi ticket đã được giao chỉ vì đổi assignment group trong công cụ.

## 11. Major Incident và escalation

### 11.1. Khi nào kích hoạt major incident?

Major incident là sự cố có tác động lớn hoặc rủi ro lan rộng cần cơ chế điều phối đặc biệt. Dấu hiệu có thể gồm:

- Nhiều pháp nhân/nhà máy hoặc nhiều quy trình trọng yếu cùng bị ảnh hưởng.
- ERP production không khả dụng hoặc chức năng thiết yếu ngừng trên diện rộng.
- Nguy cơ ghi nhận trùng, sai lệch tài chính hoặc mất toàn vẹn dữ liệu.
- Sự cố ảnh hưởng thanh toán, đóng sổ, giao hàng hoặc sản xuất có deadline gần.
- Nghi ngờ truy cập trái phép hoặc lộ dữ liệu.
- Không có workaround an toàn và tác động đang tăng.

Số lượng người dùng không phải điều kiện duy nhất. Một sự cố chỉ ảnh hưởng một giao dịch có giá trị lớn hoặc kiểm soát trọng yếu vẫn có thể cần escalation ngay.

### 11.2. Vai trò trong major incident

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander | Điều phối tổng thể, quyết định nhịp họp, ưu tiên và escalation. |
| Technical lead | Điều phối chẩn đoán và khôi phục kỹ thuật. |
| Business/process lead | Đánh giá tác động và quyết định nghiệp vụ trong thẩm quyền. |
| Communications lead | Soạn và phát hành cập nhật đã được xác nhận. |
| Scribe/ticket manager | Ghi timeline, quyết định, owner, action và bằng chứng. |
| Vendor lead | Điều phối nhà cung cấp và theo dõi cam kết hỗ trợ. |

Một người có thể kiêm nhiệm khi quy mô nhỏ, nhưng vai trò phải được chỉ định. Incident commander không nhất thiết là người trực tiếp sửa lỗi.

### 11.3. Quy trình escalation

1. Người tiếp nhận nhận diện dấu hiệu nghiêm trọng và thông báo incident manager.
2. Incident manager xác nhận major incident hoặc yêu cầu đánh giá nhanh.
3. Kích hoạt bridge/call và chỉ định các vai trò.
4. Xác định phạm vi, dịch vụ bị ảnh hưởng, workaround và rủi ro.
5. Cập nhật sponsor, process owner, site lead và người dùng theo nhịp.
6. Theo dõi quyết định khôi phục, rollback hoặc dừng giao dịch.
7. Khi dịch vụ phục hồi, thông báo trạng thái và tiếp tục giám sát.
8. Tổ chức post-incident review và mở problem record nếu cần.

### 11.4. Quy tắc dừng và bảo toàn bằng chứng

Trong sự cố có rủi ro dữ liệu hoặc tài chính:

- Không retry giao dịch khi chưa xác minh trạng thái ở hệ thống nguồn và đích.
- Không xóa log, sửa trực tiếp database hoặc đảo chứng từ ngoài quy trình.
- Không mở quyền rộng chỉ để khắc phục nhanh.
- Giữ correlation ID, document ID, timestamp và log liên quan.
- Nếu nghi ngờ sự cố bảo mật, chuyển ngay theo security incident procedure.
- Nếu có nguy cơ ghi nhận sai hàng loạt, xem xét dừng luồng giao dịch bị ảnh hưởng theo quyết định của owner.

## 12. Vòng đời ticket và trạng thái xử lý

### 12.1. Trạng thái tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| New | Ticket mới được ghi nhận. |
| Acknowledged | Đã xác nhận với người báo. |
| Triage | Đang phân loại và đánh giá. |
| Assigned | Đã giao owner/resolver group. |
| In progress | Đang chẩn đoán hoặc xử lý. |
| Pending user | Cần người báo bổ sung thông tin hoặc thực hiện bước xác minh. |
| Pending vendor | Đang chờ nhà cung cấp. |
| Pending business decision | Cần process/control owner quyết định. |
| Workaround applied | Đã áp dụng biện pháp tạm thời, đang xác minh. |
| Resolved | Dịch vụ hoặc quy trình đã được khôi phục và có bằng chứng. |
| Closed | Người dùng/owner xác nhận hoặc hết thời gian phản hồi theo chính sách. |
| Reopened | Vấn đề tái diễn hoặc kết quả khôi phục không đạt. |

### 12.2. Trạng thái không được dùng để che giấu backlog

- Pending phải có người/đơn vị đang chờ, lý do và ngày nhắc lại.
- Workaround applied không đồng nghĩa permanent fix hoàn tất.
- Resolved cần bằng chứng khôi phục; không chỉ là thông báo “đã deploy”.
- Closed cần tiêu chí đóng và lịch sử trao đổi.
- Reopened phải liên kết lần xử lý trước và phân tích vì sao khôi phục chưa bền vững.

### 12.3. Khi nào được đóng incident?

Chỉ đóng khi:

- Tác động ban đầu đã được khôi phục hoặc được chấp nhận theo quy trình.
- Người dùng/owner xác nhận giao dịch có thể tiếp tục.
- Số dư, chứng từ và dữ liệu liên quan đã được kiểm tra nếu có rủi ro.
- Không còn thao tác nhập lại hoặc retry đang chờ.
- Workaround và residual risk đã có owner, hạn và problem/change liên quan nếu cần.
- Bằng chứng và nguyên nhân sơ bộ được lưu.

Permanent fix có thể được quản lý trong problem/change riêng, nhưng phải giữ liên kết để không mất trách nhiệm xử lý dài hạn.

## 13. Giao tiếp trong quá trình xử lý

### 13.1. Nội dung cập nhật

Mỗi cập nhật cho người dùng/đơn vị bị ảnh hưởng nên trả lời:

- Ticket/major incident ID nào?
- Quy trình, địa điểm hoặc nhóm nào bị ảnh hưởng?
- Hiện đã xác minh được điều gì?
- Người dùng cần dừng hoặc tiếp tục thao tác nào?
- Có workaround nào được phê duyệt không?
- Ai đang điều phối xử lý?
- Khi nào có lần cập nhật tiếp theo?

Không đưa giả thuyết chưa xác minh thành kết luận. Nếu chưa có nguyên nhân, nói rõ đang điều tra và nêu bước tiếp theo.

### 13.2. Nhịp cập nhật

Nhịp cập nhật nên phù hợp với priority và mức độ thay đổi:

| Priority | Nhịp cập nhật tham khảo | Kênh |
|---|---|---|
| P1 | 30 phút hoặc theo major incident commander | Bridge, kênh incident và thông báo tới nhóm bị ảnh hưởng |
| P2 | 1 giờ hoặc khi có thay đổi quan trọng | Ticket và kênh Hypercare |
| P3 | Mỗi ngày làm việc hoặc khi có tiến triển | Ticket/email nội bộ |
| P4 | Theo mốc kế hoạch | Ticket/knowledge base |

Nhịp này cần thống nhất với SLA và giờ vận hành. Với P1, nếu không có thay đổi kỹ thuật mới, vẫn cần cập nhật rằng nhóm đang tiếp tục xử lý.

### 13.3. Mẫu thông báo sự cố

**Thông báo ban đầu:**

~~~text
Incident ID: [ticket ID]
Priority: [P1/P2/P3/P4]
Affected process/site: [quy trình, địa điểm]
Observed impact: [tác động đã xác minh]
User action: [dừng/tiếp tục thao tác nào]
Approved workaround: [nếu có]
Incident owner: [đầu mối]
Next update: [thời điểm]
~~~

**Thông báo khôi phục:**

~~~text
Incident ID: [ticket ID]
Service/process status: [đã khôi phục/phục hồi một phần]
Validation: [giao dịch hoặc kiểm tra đã xác minh]
User action: [có thể tiếp tục theo hướng dẫn nào]
Remaining risk/follow-up: [nếu có]
Next step: [giám sát/problem/change]
~~~

Thông báo phải được kiểm tra nội dung và đối tượng nhận, đặc biệt khi có dữ liệu tài chính, khách hàng, nhân viên hoặc thông tin bảo mật.

## 14. Khắc phục, workaround và xác minh phục hồi

### 14.1. Thứ tự xử lý

1. Bảo đảm an toàn và ngăn tác động lan rộng.
2. Xác minh trạng thái giao dịch và dữ liệu.
3. Áp dụng containment/workaround đã được phê duyệt nếu cần.
4. Chẩn đoán nguyên nhân và xác định resolver group.
5. Sửa cấu hình, dữ liệu hoặc lỗi theo change control.
6. Kiểm tra trên môi trường phù hợp trước khi triển khai.
7. Retest với tình huống tái hiện và tình huống liên quan.
8. Xác minh kết quả nghiệp vụ và các hệ thống downstream.
9. Thông báo phục hồi và theo dõi sau xử lý.
10. Mở problem/change nếu cần ngăn tái diễn.

### 14.2. Workaround có kiểm soát

Workaround phải ghi:

- Lý do cần sử dụng và phạm vi áp dụng.
- Người phê duyệt và người thực hiện.
- Giao dịch/đối tượng được phép.
- Các bước và giới hạn số lượng/giá trị.
- Kiểm soát bù và người kiểm tra độc lập.
- Cách đối chiếu sau khi hệ thống phục hồi.
- Thời hạn kết thúc và owner loại bỏ.

Không sử dụng file Excel cá nhân để thay sổ chính thức nếu chưa được phê duyệt. Không cho phép workaround bỏ qua phê duyệt, segregation of duties hoặc kiểm soát thanh toán.

### 14.3. Xác minh phục hồi theo quy trình

Tùy loại sự cố, cần kiểm tra:

- Chứng từ có trạng thái đúng không?
- Giao dịch có được ghi nhận đúng một lần không?
- Số lượng và giá trị có khớp không?
- Tài khoản, đối tác, batch và pháp nhân có đúng không?
- Workflow đã tới đúng approver chưa?
- Interface nguồn/đích đã đồng bộ chưa?
- Báo cáo downstream có phản ánh đúng không?
- Người dùng có thể tiếp tục công việc mà không cần quyền tạm vượt mức không?

Không kết luận phục hồi chỉ dựa vào việc màn hình mở lại hoặc thông báo lỗi biến mất.

## 15. Ví dụ sự cố theo quy trình ERP

### 15.1. P2P – Payment proposal có hóa đơn bị block

**Triệu chứng:** Hóa đơn đang bị payment block vẫn xuất hiện trong payment proposal.

**Tác động:** Có nguy cơ thanh toán sai và vi phạm kiểm soát. Nếu proposal chưa được phát hành, có thể containment bằng cách dừng proposal và giữ payment block theo chính sách.

**Phân loại:** Incident; nếu phát hiện selection rule sai, mở defect/problem và change nếu cần sửa cấu hình.

**Priority sơ bộ:** P1 hoặc P2 tùy phạm vi, khả năng tạo payment instruction, giá trị và thời hạn thanh toán.

**Xử lý ban đầu:**

1. Yêu cầu người dùng không phát hành payment instruction.
2. Ghi invoice ID, supplier, company code, block reason và proposal ID.
3. Kiểm tra có payment instruction/bank file đã tạo hay chưa.
4. Escalate AP/Finance control owner và ERP functional owner.
5. Chỉ gỡ block hoặc sửa proposal theo quyền/phê duyệt.
6. Kiểm tra proposal mới loại đúng hóa đơn bị block và không có thanh toán trùng.

**Đóng ticket khi:** Finance xác nhận proposal và trạng thái thanh toán an toàn, người dùng xác nhận quy trình tiếp tục, evidence được lưu; lỗi cấu hình dài hạn được liên kết problem/change.

### 15.2. Inventory – Goods issue không ghi nhận

**Triệu chứng:** Kho không thể ghi goods issue cho lệnh sản xuất hoặc delivery.

**Tác động:** Có thể dừng chuyền, chậm giao hàng hoặc số tồn ERP lệch tồn vật lý nếu hàng đã di chuyển.

**Thông tin cần thu thập:** plant, storage location, material, batch, quantity/UOM, order/delivery ID, movement type, thời điểm và thông báo.

**Xử lý ban đầu:**

1. Xác minh hàng đã thực sự rời kho hay chưa.
2. Tra cứu material document để tránh ghi nhận lại.
3. Kiểm tra stock type, batch status, reservation, quyền và kỳ.
4. Nếu cần ghi nhận ngoại tuyến, chỉ dùng phiếu được phê duyệt và sổ có ID duy nhất.
5. Sau phục hồi, nhập đúng một lần và đối chiếu tồn vật lý với ERP.

**Priority:** P1/P2 nếu ảnh hưởng nhiều chuyền hoặc giao hàng trọng yếu; mức thấp hơn nếu có workaround kiểm soát và không có deadline gần.

### 15.3. Production – MES confirmation bị pending

**Triệu chứng:** MES đã gửi confirmation nhưng ERP chưa hiển thị hoặc chưa cập nhật sản lượng/tiêu hao.

**Rủi ro:** Retry mù có thể tạo confirmation hoặc goods movement trùng; không retry có thể làm WIP và báo cáo sản xuất sai.

**Xử lý:**

1. Thu thập production order, operation, event ID, correlation ID và timestamp.
2. Kiểm tra trạng thái ở MES, middleware/queue và ERP.
3. Xác định message chưa gửi, đang chờ, bị reject hay đã commit ở ERP.
4. Nếu đã commit, lấy kết quả hiện có; không gửi giao dịch mới.
5. Nếu chưa commit, dùng retry có kiểm soát theo runbook tích hợp.
6. Đối chiếu good quantity, scrap, rework, component consumption và cost.

**Priority:** Theo số dây chuyền, sản lượng bị ảnh hưởng, khả năng tiếp tục ghi nhận và nguy cơ trùng dữ liệu.

### 15.4. R2R – Không ghi sổ được do kỳ đóng

**Triệu chứng:** Người dùng không thể post journal hoặc invoice vì fiscal period đã đóng.

**Tác động:** Có thể ảnh hưởng cutoff, closing và báo cáo tài chính.

**Xử lý:**

1. Thu thập company code, document type, posting date, fiscal period và lỗi.
2. Xác định giao dịch có thể ghi vào kỳ hiện tại theo chính sách hay không.
3. Chuyển Finance controller quyết định.
4. Không tự mở kỳ hoặc đổi posting date.
5. Sau quyết định, chạy lại giao dịch và đối chiếu tài khoản/kỳ.

**Priority:** Cao nếu gần hạn đóng sổ hoặc ảnh hưởng nhiều giao dịch; phải dựa vào quyết định Finance và lịch closing.

### 15.5. Integration – Timeout sau khi gửi giao dịch

**Triệu chứng:** Người dùng không nhận được phản hồi sau khi gửi giao dịch từ hệ thống nguồn.

**Rủi ro:** Giao dịch có thể đã được xử lý ở đích; gửi lại có thể tạo duplicate.

**Xử lý:** Tra cứu source ID, correlation ID, queue, acknowledgment và target document. Chỉ retry theo quy trình idempotency/replay được phê duyệt. Lưu bằng chứng trước/sau và đối chiếu hai đầu.

### 15.6. Authorization – Người dùng bị từ chối truy cập

**Triệu chứng:** Người dùng nhận lỗi quyền khi thực hiện nhiệm vụ.

**Xử lý:** Xác nhận user, role baseline, pháp nhân, tổ chức, chức năng và thời điểm phát sinh. Phân biệt thiếu role với dữ liệu nằm ngoài phạm vi. Cấp quyền qua IAM/approval process; không dùng tài khoản của người khác hoặc role rộng tạm thời không kiểm soát.

## 16. Quản lý problem và lỗi lặp

### 16.1. Khi nào mở problem record?

Mở problem khi:

- Nhiều incident có cùng triệu chứng/nguyên nhân nghi ngờ.
- Sự cố tái diễn sau khi đã khôi phục.
- Workaround phải dùng thường xuyên.
- Nguyên nhân gốc chưa rõ hoặc cần điều tra liên phòng ban.
- Cần thay đổi kiến trúc, cấu hình, dữ liệu hoặc quy trình để ngăn tái diễn.

### 16.2. Nội dung problem record

- Problem ID và incident liên quan.
- Mô tả xu hướng, phạm vi và timeline.
- Root cause đã xác nhận hoặc giả thuyết cần kiểm chứng.
- Workaround hiện tại và rủi ro.
- Corrective/preventive action.
- Owner, due date, dependency và change record.
- Cách đo hiệu quả sau khi triển khai.

### 16.3. Post-incident review

Với sự cố nghiêm trọng, tổ chức review:

1. Điều gì đã xảy ra và tác động thực tế?
2. Phát hiện và phản ứng có nhanh không?
3. Quyết định nào giúp giảm tác động?
4. Điểm nào trong giám sát, dữ liệu, quyền hoặc quy trình còn thiếu?
5. Root cause và yếu tố góp phần là gì?
6. Cần thay đổi tài liệu, đào tạo, cấu hình hoặc kiểm soát nào?
7. Ai chịu trách nhiệm và khi nào hoàn tất?

Review tập trung vào cải thiện hệ thống và quy trình, không tìm người để đổ lỗi. Các hành động phải được theo dõi đến khi xác minh hiệu quả.

## 17. Dashboard và chỉ số Hypercare

### 17.1. Chỉ số vận hành

| Chỉ số | Cách tính gợi ý | Ý nghĩa |
|---|---|---|
| Ticket volume | Số ticket mới theo ngày/tuần/quy trình/site. | Khối lượng hỗ trợ. |
| Priority mix | Số ticket P1/P2/P3/P4. | Mức độ nghiêm trọng của tồn đọng. |
| First response time | Thời gian từ tạo tới phản hồi đầu tiên. | Khả năng tiếp nhận. |
| Time to triage | Thời gian tới khi có phân loại/owner. | Hiệu quả phân tuyến. |
| Time to restore | Thời gian tới khi quy trình/dịch vụ phục hồi. | Tác động vận hành. |
| Time to resolve | Thời gian tới khi xử lý hoàn tất theo định nghĩa. | Hiệu quả giải quyết. |
| SLA attainment | Ticket đáp ứng SLA / ticket đến hạn. | Mức tuân thủ cam kết. |
| Backlog aging | Ticket đang mở theo nhóm tuổi. | Vấn đề tồn đọng lâu. |
| Reopen rate | Ticket mở lại / ticket đã resolved/closed. | Chất lượng khôi phục. |
| Repeat incident rate | Sự cố lặp cùng nguyên nhân / tổng incident. | Hiệu quả problem management. |
| Workaround count | Số workaround đang có hiệu lực. | Rủi ro vận hành tạm thời. |
| User satisfaction | Phản hồi sau hỗ trợ. | Trải nghiệm người dùng. |

### 17.2. Phân tích theo lát cắt

Dashboard nên lọc theo:

- Quy trình/module và interface.
- Pháp nhân, nhà máy, kho và ca.
- Priority, impact, urgency và severity.
- Resolver group, vendor và owner.
- Incident type/root cause.
- Status, backlog age và SLA.
- Workaround và problem liên quan.

Không chỉ xem tổng số ticket. Cần nhận diện nhóm ticket lặp lại, lỗi ảnh hưởng cùng quy trình, ticket P1/P2 tồn lâu và nhóm người dùng liên tục phải dùng workaround.

### 17.3. Cảnh báo sớm

- Số P1/P2 tăng đột biến.
- Ticket cùng module tăng nhanh theo ca.
- Một interface có nhiều message pending/rejected.
- Backlog vượt năng lực nhóm hỗ trợ.
- SLA bị vi phạm liên tục.
- Workaround tồn tại quá hạn.
- Reopen rate tăng sau mỗi đợt fix.
- Ticket do thiếu tài liệu/đào tạo lặp lại.

Khi phát hiện xu hướng, mở problem hoặc điều chỉnh kế hoạch hypercare thay vì xử lý từng ticket như sự cố độc lập.

## 18. Tổ chức ca trực và mô hình hỗ trợ

### 18.1. Cơ cấu hỗ trợ

~~~text
End users / business sites
          |
          v
Service desk / Hypercare intake
          |
          v
L1 triage and user guidance
          |
          v
L2 process / ERP functional / data / integration
          |
          v
L3 technical team / vendor / product support
          |
          v
Process owner / incident manager / governance
~~~

L1 tiếp nhận và xử lý hướng dẫn chuẩn; L2 xử lý quy trình, cấu hình, dữ liệu và tích hợp; L3 xử lý kỹ thuật sâu hoặc vendor. Mô hình thực tế có thể khác, nhưng phải chỉ rõ owner và escalation path.

### 18.2. Roster và bàn giao ca

Roster cần có:

- Người trực theo giờ và địa điểm.
- Nhóm xử lý P1/P2 và người thay thế.
- Incident commander/on-call lead.
- Process owner và key user.
- Vendor contact và điều kiện kích hoạt.
- Kênh liên hệ và bridge.

Bàn giao ca phải nêu ticket mở, priority, tác động, workaround, hành động đang chạy, deadline, người cần liên hệ và lần cập nhật tiếp theo. Không chỉ gửi danh sách ticket mà không có ngữ cảnh.

### 18.3. Năng lực và quyền truy cập

Người trực phải được đào tạo theo phạm vi, có quyền tối thiểu cần thiết và biết quy trình khẩn cấp. Quyền admin hoặc quyền sửa dữ liệu nhạy cảm phải được cấp riêng, giới hạn thời gian và có audit trail.

## 19. Kết thúc Hypercare và bàn giao hỗ trợ thường xuyên

### 19.1. Điều kiện chuyển tiếp

Chỉ đề xuất kết thúc Hypercare khi:

- Số lượng và mức độ incident giảm ổn định theo ngưỡng đã thống nhất.
- Không còn P1 mở; P2 còn lại có quyết định, owner và kế hoạch rõ.
- Các workaround có owner, hạn và kế hoạch loại bỏ.
- Problem record và change cần thiết đã được chuyển giao.
- Service desk/process support có đủ tài liệu và năng lực.
- Roster, escalation và vendor support đã được xác nhận.
- KPI, known error và knowledge article đã cập nhật.
- Business owner xác nhận quy trình vận hành ổn định.

Không kết thúc Hypercare chỉ vì đã hết số tuần dự kiến nếu backlog trọng yếu vẫn chưa được kiểm soát.

### 19.2. Hồ sơ bàn giao

| Hồ sơ | Nội dung |
|---|---|
| Open ticket register | Ticket, priority, owner, due date, impact và next action. |
| Major incident/problem register | Root cause, review và preventive action. |
| Known errors/workarounds | Cách nhận diện, giới hạn, owner và expiry date. |
| Knowledge base | FAQ, troubleshooting, work instruction và hướng dẫn người dùng. |
| SLA/support model | Giờ hỗ trợ, mức ưu tiên, escalation và vendor contact. |
| Monitoring/runbook | Job, interface, queue, batch và cảnh báo. |
| Access/roster | Người trực, quyền cần giữ/thu hồi và người thay thế. |
| Residual risks | Rủi ro còn lại, approver và kế hoạch theo dõi. |

### 19.3. Xác nhận bàn giao

Service desk xác nhận tiếp nhận ticket và knowledge; process owner xác nhận quy trình và workaround; system owner xác nhận giám sát và vận hành kỹ thuật; project/Hypercare lead xác nhận backlog và trách nhiệm; business owner xác nhận mức độ ổn định.

## 20. Mẫu biểu tiếp nhận và triage

### 20.1. Incident intake form

| Trường | Giá trị mẫu |
|---|---|
| Ticket ID | INC-ERP-0001 |
| Reported by | Người dùng/đơn vị được xác định |
| Process/site | Inventory / Kho K01 |
| Environment | Production |
| Occurred at | Ngày giờ và timezone |
| Symptom | Không ghi nhận được goods issue |
| Expected result | Chứng từ goods issue được tạo một lần |
| Actual result | Thông báo lỗi hoặc trạng thái chưa rõ |
| Transaction reference | Delivery/order/material document ID |
| Business impact | Xe giao hàng đang chờ; số lượng bị ảnh hưởng |
| Urgency | Theo cutoff giao hàng |
| Workaround | Chỉ ghi nếu được phê duyệt |
| Evidence | Ảnh/log đã mask |
| Owner/next update | Nhóm xử lý và thời điểm cập nhật |

### 20.2. Triage record

| Trường | Nội dung |
|---|---|
| Ticket type | Incident/service request/problem/change/how-to |
| Impact | Critical/High/Medium/Low theo định nghĩa dự án |
| Urgency | Immediate/High/Medium/Low |
| Priority | P1/P2/P3/P4 theo ma trận |
| Scope | Người dùng, giao dịch, site và quy trình |
| Safety/data risk | Rủi ro giao dịch trùng, dữ liệu sai hoặc kiểm soát |
| Resolver group | Nhóm xử lý chính |
| Accountable owner | Một đầu mối điều phối |
| Workaround decision | Approved/Not approved/Not available |
| SLA target | Response/update/restore target |
| Next action | Hành động, owner và due time |

### 20.3. Ticket closure record

- Nguyên nhân đã xác nhận hoặc trạng thái điều tra còn lại.
- Hành động khắc phục/workaround và người phê duyệt.
- Kết quả retest/validation.
- Chứng từ và dữ liệu đã đối chiếu.
- Người dùng/process owner xác nhận.
- Problem/change/knowledge article liên quan.
- Rủi ro còn lại và owner theo dõi.
- Thời điểm resolved/closed và người đóng.

## 21. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Ưu tiên theo người báo lớn tiếng nhất | Sự cố ảnh hưởng rộng có thể bị bỏ qua. | Dùng impact/urgency matrix. |
| Coi mọi ticket là incident | Sai quy trình xử lý và số liệu support. | Phân biệt incident, request, problem và change. |
| Chỉ đếm số người dùng | Bỏ sót rủi ro tài chính/kiểm soát chỉ ảnh hưởng một giao dịch. | Đánh giá nhiều chiều impact. |
| Không xác minh giao dịch đã commit | Retry tạo giao dịch trùng. | Tra cứu ID, queue và trạng thái nguồn/đích. |
| Chuyển ticket mà không có owner | Ticket bị bỏ quên giữa các nhóm. | Handoff có xác nhận và accountable owner. |
| Dùng workaround không phê duyệt | Phát sinh rủi ro kiểm soát và dữ liệu. | Ghi phạm vi, owner, approver và hạn. |
| Hạ priority để tránh SLA breach | Dashboard không phản ánh rủi ro thật. | Lưu lý do thay đổi và audit trail. |
| Đóng ticket khi mới deploy | Không biết quy trình thực tế đã phục hồi chưa. | Xác minh giao dịch và người dùng. |
| Không mở problem cho lỗi lặp | Hypercare xử lý cùng một lỗi nhiều lần. | Theo dõi xu hướng và root cause. |
| Kết thúc Hypercare theo ngày cố định | Backlog trọng yếu bị bỏ lại. | Dùng exit criteria và sign-off. |

## 22. Bài tập thực hành

Một doanh nghiệp vừa go-live ERP cho văn phòng và hai nhà máy. Trong cùng ca trực, Hypercare nhận bốn báo cáo:

1. Một người dùng không mở được báo cáo phụ, nhưng có báo cáo chuẩn thay thế đã được Finance xác nhận.
2. Một kho không thể ghi goods issue cho lô hàng cần giao trong ngày; hàng đã được chuẩn bị tại khu vực xuất.
3. Payment proposal có thể bao gồm hóa đơn đang bị payment block; proposal chưa được phát hành.
4. MES gửi confirmation nhưng ERP chưa phản hồi; chưa xác định message đã được ghi nhận ở đích hay chưa.

**Yêu cầu:**

1. Phân loại từng ticket là incident, request, problem, change hay how-to.
2. Đánh giá impact và urgency riêng cho từng tình huống.
3. Xếp priority sơ bộ và nêu thông tin cần xác minh.
4. Xác định ticket nào cần major incident/escalation.
5. Đề xuất hành động an toàn đầu tiên và điều người dùng cần dừng.
6. Gán resolver group và accountable owner.
7. Nêu bằng chứng cần thu thập trước khi đóng.
8. Xác định khi nào cần mở problem record hoặc change request.

### 22.1. Hướng tự đối chiếu

| Báo cáo | Phân loại/priority sơ bộ | Hành động đầu tiên |
|---|---|---|
| Không mở báo cáo phụ, có báo cáo thay thế đã xác nhận | How-to hoặc incident mức thấp tùy nguyên nhân; P4/P3. | Kiểm tra quyền/bộ lọc và hướng dẫn dùng báo cáo chuẩn. |
| Kho không ghi goods issue, giao hàng trong ngày | Incident; P1/P2 tùy số đơn, cutoff và workaround. | Xác minh hàng đã rời kho và tra material document trước khi ghi lại. |
| Payment proposal có hóa đơn bị block | Incident kiểm soát; P1/P2 tùy phạm vi/khả năng phát hành. | Dừng phát hành proposal/payment instruction; báo Finance control owner. |
| MES confirmation chưa có phản hồi | Incident tích hợp; P1/P2 tùy số dây chuyền và sản lượng. | Tra source ID/correlation ID/queue/ERP target trước retry. |

Priority cuối cùng phụ thuộc dữ liệu về phạm vi, thời hạn, tác động và khả năng workaround. Không tự kết luận major incident chỉ từ mô tả ngắn; incident manager đánh giá theo tiêu chí đã phê duyệt. Ticket lặp cùng nguyên nhân được liên kết problem; thay đổi cấu hình dài hạn cần change control.

## 23. Checklist tiếp nhận, phân loại và ưu tiên

### Tiếp nhận

- [ ] Ticket có ID, người báo, đơn vị, quy trình, môi trường và thời điểm.
- [ ] Có triệu chứng, kết quả mong đợi và kết quả thực tế.
- [ ] Có reference ID, thông báo hoặc evidence đã mask khi có thể.
- [ ] Đã hỏi giao dịch có được lưu/gửi/ghi sổ chưa.
- [ ] Người báo nhận ticket ID và lần cập nhật tiếp theo.

### Phân loại và đánh giá

- [ ] Phân biệt incident/request/problem/change/how-to.
- [ ] Xác định quy trình, module, interface và resolver group.
- [ ] Impact đánh giá theo quy trình, phạm vi, tài chính, khách hàng, kiểm soát và dữ liệu.
- [ ] Urgency gắn với deadline và hậu quả nếu chờ.
- [ ] Priority theo ma trận và có lý do.
- [ ] Major incident/escalation được xem xét khi đủ điều kiện.

### Xử lý và giao tiếp

- [ ] Có accountable owner, next action và due time.
- [ ] Handoff có đủ thông tin và được nhóm nhận xác nhận.
- [ ] Workaround có phê duyệt, phạm vi và hạn.
- [ ] Không retry hoặc sửa dữ liệu khi trạng thái giao dịch chưa rõ.
- [ ] SLA và nhịp cập nhật được theo dõi.
- [ ] Người dùng được cập nhật khi có thay đổi hoặc trễ hạn.

### Đóng và bàn giao

- [ ] Kết quả phục hồi được xác minh ở cấp giao dịch/quy trình.
- [ ] Người dùng/process owner xác nhận theo quy định.
- [ ] Evidence, root cause và residual risk được lưu.
- [ ] Lỗi lặp có problem record và hành động ngăn tái diễn.
- [ ] Ticket mở, workaround và risk được bàn giao khi kết thúc Hypercare.
- [ ] Exit criteria và sign-off Hypercare được đáp ứng.

**Đầu ra cần đạt:** quy trình tiếp nhận ticket thống nhất; ma trận phân loại và ưu tiên dựa trên impact/urgency; SLA và escalation path; major incident runbook; ticket record có owner, next action và evidence; báo cáo backlog/KPI; cùng bộ điều kiện đóng và bàn giao Hypercare. Người dùng phải biết vấn đề đã được ghi nhận, ai đang xử lý, mức độ ưu tiên dựa trên tác động nào và khi nào họ sẽ nhận cập nhật tiếp theo.
