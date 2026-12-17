# Thông báo bắt đầu vận hành kèm quy trình tiếp nhận sự cố

## 1. Mục tiêu của thông báo go-live

Thông báo bắt đầu vận hành là thông điệp chính thức xác nhận hệ thống ERP đã được cho phép mở để người dùng thực hiện giao dịch trong phạm vi được phê duyệt. Thông báo phải giúp người dùng biết hệ thống nào được mở, đơn vị và quy trình nào được áp dụng, thời điểm bắt đầu, các giới hạn đã biết, việc cần làm đầu tiên và cách nhận hỗ trợ khi gặp sự cố.

Một thông báo go-live có tác động trực tiếp tới hoạt động kinh doanh. Nếu phát hành quá sớm, người dùng có thể bắt đầu giao dịch khi dữ liệu, quyền, kết nối hoặc nhân sự hỗ trợ chưa sẵn sàng. Nếu phát hành không rõ phạm vi, một đơn vị có thể dùng hệ thống mới trong khi đơn vị khác vẫn đang ở trạng thái chờ. Nếu thông báo không chỉ dẫn cách báo lỗi, người dùng dễ gửi lại giao dịch, tạo chứng từ trùng hoặc xử lý ngoài quy trình.

**Thông báo go-live chỉ được phát hành sau khi quyết định Go đã được người có thẩm quyền phê duyệt.** Khi điều kiện chưa đạt, dự án cần thông báo hoãn hoặc tiếp tục khôi phục theo quyết định No-go. Thông báo hoãn phải nói rõ hệ thống nào được phép sử dụng, giao dịch nào cần giữ lại và thời điểm cập nhật tiếp theo. Không dùng ngôn từ khiến người dùng hiểu nhầm rằng hệ thống mới đã sẵn sàng.

Thông báo mở vận hành và quy trình tiếp nhận sự cố phải được thiết kế cùng nhau. Người dùng cần biết nơi báo sự cố, thông tin cần cung cấp, cách theo dõi ticket và điều gì không nên tự làm khi trạng thái giao dịch chưa rõ. Đội hỗ trợ cần một quy trình chung để tiếp nhận, phân loại, định tuyến, cập nhật, xử lý và đóng sự cố.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — thông báo go-live là điểm bàn giao từ dự án sang vận hành. Nó phải dựa trên bằng chứng dữ liệu, quy trình, phân quyền, kết nối, khả năng phục hồi và nguồn lực hỗ trợ.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định điều kiện và thẩm quyền trước khi phát hành thông báo Go-live.
2. Soạn thông báo bắt đầu vận hành theo đúng phạm vi và trạng thái được duyệt.
3. Phân biệt thông báo Go-live, thông báo hoãn và thông báo sự cố.
4. Thiết kế quy trình tiếp nhận sự cố từ lúc người dùng báo tới khi đóng ticket.
5. Thu thập thông tin đủ để tái hiện lỗi mà không yêu cầu dữ liệu nhạy cảm không cần thiết.
6. Phân loại mức độ ảnh hưởng, xác định owner và escalation.
7. Hướng dẫn người dùng xử lý giao dịch có kết quả chưa rõ mà không tạo trùng.
8. Tổ chức cập nhật tình trạng sự cố, khôi phục dịch vụ và xác nhận nghiệp vụ.
9. Áp dụng tình huống CD-09 để quyết định hoãn, khôi phục và chuẩn bị lần mở vận hành tiếp theo.

## 2. Phân biệt ba loại thông báo

Ba loại thông báo thường xuất hiện gần thời điểm cutover nhưng có mục đích khác nhau.

| Loại thông báo | Khi nào phát hành | Nội dung chính | Người nhận |
|---|---|---|---|
| Go-live notice | Sau quyết định Go được phê duyệt | Hệ thống đã mở, phạm vi, thời điểm, thao tác đầu tiên và hỗ trợ | Người dùng trong phạm vi mở |
| Postponement/No-go notice | Khi chưa đủ điều kiện mở hoặc quyết định hoãn | Hệ thống chưa mở, trạng thái hệ thống được phép dùng, việc cần giữ và cập nhật tiếp theo | Tất cả nhóm bị ảnh hưởng |
| Incident/update notice | Khi phát sinh sự cố trước hoặc sau go-live | Phạm vi ảnh hưởng, hành động an toàn, owner, trạng thái và lần cập nhật tiếp theo | Nhóm chịu ảnh hưởng và các owner |

Không gửi Go-live notice chỉ vì migration job kết thúc hoặc máy chủ đã khởi động. Cần quyết định chính thức và bằng chứng xác nhận các gate bắt buộc. Tương tự, không dùng một thông báo sự cố để thay thế quyết định No-go nếu sự cố làm mất điều kiện mở hệ thống.

## 3. Điều kiện trước khi thông báo mở vận hành

Thông báo phải phản ánh trạng thái thực tế của dự án. Trước khi phát hành, cutover manager tổng hợp evidence pack và xin quyết định theo cơ chế quản trị đã phê duyệt.

### 3.1. Các nhóm điều kiện

| Nhóm điều kiện | Câu hỏi cần xác nhận | Bằng chứng |
|---|---|---|
| Dữ liệu | Số dư, khoản mở và khóa đối tượng đã đúng? | Source-target reconciliation |
| Nghiệp vụ | Chủ quy trình có chấp nhận kết quả? | Business sign-off |
| Tài chính | AR/AP, GL, tồn kho và tài sản khớp? | Finance reconciliation |
| Kho/vận hành | Số lượng, vị trí và quy trình vật lý sẵn sàng? | Warehouse sign-off |
| Phân quyền | Người dùng có đúng quyền và SoD? | Access test và role report |
| Kết nối | Interface, job và thiết bị cần thiết hoạt động? | Connectivity/interface test |
| Phục hồi | Có restore point và khả năng khôi phục đã kiểm chứng? | Backup/restore evidence |
| Nhân sự | Có đủ người trực, owner và người ra quyết định? | Support roster |
| Hỗ trợ | Ticket queue, hotline, phân loại và escalation sẵn sàng? | Support readiness checklist |
| Truyền thông | Người dùng biết phạm vi, giờ mở và cách báo lỗi? | Approved communication plan |

### 3.2. Điều kiện Go

Chỉ phát hành thông báo mở vận hành khi:
- Các lỗi critical đã được xử lý hoặc có quyết định ngoại lệ đúng thẩm quyền.
- Sai lệch dữ liệu không còn hoặc đã được chấp nhận bằng văn bản theo chính sách.
- Các owner nghiệp vụ ký xác nhận kết quả.
- Phân quyền, kết nối và kiểm soát bảo mật đã được kiểm tra.
- Khả năng phục hồi và kế hoạch hỗ trợ được xác nhận.
- Nhân sự trực và đầu mối escalation đã sẵn sàng.
- Ban chỉ đạo hoặc người được ủy quyền ghi quyết định Go.
- Phạm vi và thời điểm mở được xác định rõ.

Một lượt rehearsal thành công là bằng chứng cần thiết nhưng không tự động là quyết định Go. Người có thẩm quyền vẫn phải xem toàn bộ điều kiện và ký quyết định.

### 3.3. Điều kiện No-go hoặc hoãn

Không mở hệ thống nếu:
- Khóa đối tượng hoặc mapping sai.
- Tổng số dư khớp nhưng số dư chi tiết gắn sai khách hàng/nhà cung cấp.
- Dữ liệu tồn kho, tài sản hoặc ngân hàng chưa đối chiếu.
- Phân quyền hoặc kết nối chưa được kiểm chứng.
- Không còn đủ thời gian cho xác minh và rollback.
- Không có người trực hoặc chủ nghiệp vụ không ký.
- Giao dịch ngoại tuyến chưa có cách nhập duy nhất sau khi mở lại.

Khi No-go, phát thông báo hoãn, xác nhận hệ thống được phép hoạt động, bảo vệ dữ liệu và thông báo thời điểm cập nhật tiếp theo. Không tự đặt ngày go-live mới khi lịch chưa được phê duyệt.

## 4. Nội dung bắt buộc của Go-live notice

Thông báo mở vận hành cần ngắn đủ để người dùng đọc nhanh nhưng phải chứa các thông tin quyết định.

1. Tên chương trình và trạng thái đã được phê duyệt.
2. Phạm vi hệ thống, pháp nhân, đơn vị, địa điểm và quy trình được mở.
3. Ngày giờ bắt đầu, timezone và thời điểm hiệu lực.
4. Hệ thống hoặc kênh cũ nào đã dừng đối với phạm vi đó.
5. Việc người dùng cần làm trước giao dịch đầu tiên.
6. Tài khoản, phương thức đăng nhập và nơi tra cứu hướng dẫn.
7. Những giới hạn hoặc sự cố đã biết.
8. Kênh tiếp nhận sự cố và thông tin phải cung cấp.
9. Thời gian hỗ trợ, owner và cách escalation.
10. Link tới nguồn thông tin chính thức và phiên bản tài liệu.

### 4.1. Phạm vi phải cụ thể

Không viết “ERP đã go-live cho toàn công ty” nếu chỉ mở một wave. Nêu rõ:
- Công ty/pháp nhân.
- Đơn vị, plant, kho hoặc văn phòng.
- Module và quy trình được mở.
- Nhóm người dùng.
- Chức năng chưa mở hoặc đang bị giới hạn.
- Hệ thống nguồn/đích nào đang là system of record.

### 4.2. Thời điểm và timezone

Ghi ngày, giờ và timezone. Với rollout nhiều địa điểm, nêu giờ địa phương hoặc mốc quy đổi. Tránh các cụm mơ hồ như “sáng mai” hoặc “sau giờ làm việc”.

### 4.3. Trạng thái và phiên bản

Thông báo phải có:
- Document ID.
- Version.
- Ngày phát hành.
- Owner và approver.
- Trạng thái Approved.
- Link tới runbook/FAQ hiện hành.

Nếu quyết định thay đổi, cập nhật nguồn chuẩn, đánh dấu bản cũ hết hiệu lực và thông báo nhóm bị ảnh hưởng.

## 5. Hướng dẫn người dùng trong ngày đầu

Thông báo cần giúp người dùng biết những hành động đầu tiên sau khi hệ thống mở.

### 5.1. Trước khi đăng nhập

- Kiểm tra tài khoản và phương thức xác thực được cấp.
- Sử dụng thiết bị và kết nối được phê duyệt.
- Không dùng tài khoản đồng nghiệp.
- Không gửi mật khẩu, OTP, token hoặc mã khôi phục cho đội hỗ trợ.
- Đọc hướng dẫn đúng vai trò và đúng phiên bản.
- Kiểm tra hệ thống/môi trường hiển thị là production theo hướng dẫn.

### 5.2. Trước giao dịch đầu tiên

- Xác nhận đúng pháp nhân, đơn vị, plant hoặc kho.
- Kiểm tra quyền thao tác và người phê duyệt.
- Dùng đúng mã nghiệp vụ và tham chiếu.
- Kiểm tra trạng thái dữ liệu đầu vào.
- Không tạo giao dịch thật để “thử” nếu chưa có chỉ dẫn.
- Nếu màn hình treo hoặc mất phản hồi, tra cứu trạng thái trước khi gửi lại.

### 5.3. Sau giao dịch đầu tiên

- Lưu mã chứng từ.
- Kiểm tra trạng thái cuối theo quy trình.
- Xác nhận chứng từ đích hoặc kết quả tiếp theo.
- Báo sự cố qua kênh chính thức nếu kết quả khác kỳ vọng.
- Không tự sửa dữ liệu hoặc tạo chứng từ thay thế khi chưa rõ trạng thái.

## 6. Quy trình tiếp nhận sự cố thống nhất

Một sự cố có thể bắt đầu từ người dùng, monitoring, interface, batch hoặc phát hiện đối soát. Dù nguồn phát hiện khác nhau, tất cả cần được ghi nhận vào một quy trình quản lý có mã tham chiếu duy nhất.

### 6.1. Vòng đời incident

~~~mermaid
flowchart TD
    A[Người dùng hoặc monitoring phát hiện] --> B[Tiếp nhận và tạo ticket]
    B --> C[Phân loại phạm vi và mức độ ảnh hưởng]
    C --> D[Định tuyến tới owner]
    D --> E[Điều tra và cập nhật trạng thái]
    E --> F{Đã có phương án xử lý?}
    F -->|Chưa| G[Escalate và cập nhật người bị ảnh hưởng]
    G --> E
    F -->|Có| H[Khắc phục hoặc workaround được duyệt]
    H --> I[Kiểm tra kỹ thuật và xác nhận nghiệp vụ]
    I --> J{Kết quả đạt?}
    J -->|Không| E
    J -->|Có| K[Thông báo giải quyết và đóng ticket]
~~~

### 6.2. Các trạng thái ticket

| Trạng thái | Ý nghĩa | Owner tiếp theo |
|---|---|---|
| New | Đã tiếp nhận, chưa phân loại | Service desk |
| Triaged | Đã xác định loại và mức ảnh hưởng | Incident coordinator |
| Assigned | Đã giao nhóm xử lý | Resolver group |
| In progress | Đang điều tra/khắc phục | Resolver owner |
| Pending user | Chờ thông tin hoặc xác nhận từ người báo | Người báo/đơn vị |
| Pending vendor/dependency | Chờ bên phụ thuộc | Incident coordinator theo dõi |
| Workaround applied | Có biện pháp tạm được duyệt | Business owner xác nhận |
| Resolved | Đã xử lý, chờ xác nhận | Người báo/owner nghiệp vụ |
| Closed | Đã xác nhận và lưu bằng chứng | Service desk/incident manager |

Không chuyển ticket sang Closed chỉ vì kỹ thuật đã restart service. Phải xác nhận quy trình nghiệp vụ có thể tiếp tục và dữ liệu không bị thiếu hoặc trùng.

## 7. Thông tin cần có khi người dùng báo sự cố

Người dùng không cần tự chẩn đoán nguyên nhân kỹ thuật. Họ cần cung cấp đủ dữ kiện để đội hỗ trợ tái hiện và định tuyến.

### 7.1. Trường thông tin tối thiểu

| Trường | Ví dụ/nội dung |
|---|---|
| Incident ID | Do service desk cấp |
| Người báo | Mã nhân viên/tài khoản công việc theo chính sách |
| Đơn vị/phạm vi | Pháp nhân, phòng ban, plant hoặc kho |
| Hệ thống | ERP, WMS, interface hoặc ứng dụng liên quan |
| Môi trường | Production hoặc môi trường khác |
| Quy trình | P2P, O2C, R2R, inventory, payroll... |
| Thời điểm | Ngày giờ và timezone |
| Mã giao dịch | Document ID, source key hoặc correlation ID |
| Bước thực hiện | Thao tác ngay trước khi phát sinh lỗi |
| Kết quả mong đợi | Điều người dùng cần xảy ra |
| Kết quả thực tế | Thông báo lỗi/trạng thái đang thấy |
| Mức ảnh hưởng | Một người, một đơn vị hay nhiều quy trình |
| Lần thành công gần nhất | Thời điểm/giao dịch gần nhất hoạt động đúng |
| Bằng chứng | Ảnh màn hình đã che dữ liệu nhạy cảm, mã lỗi hoặc log được phép |
| Hành động đã thử | Chỉ liệt kê bước đã làm, không gửi credential |

### 7.2. Điều không được yêu cầu

Không yêu cầu người dùng gửi:
- Mật khẩu, OTP, token hoặc secret.
- Dữ liệu ngân hàng đầy đủ không cần thiết.
- Bảng lương hoặc dữ liệu cá nhân qua kênh công khai.
- Payload chứa thông tin nhạy cảm nếu chưa được phê duyệt.
- Ảnh chụp có dữ liệu của người khác ngoài phạm vi.

Đội hỗ trợ phải dùng công cụ và quyền truy cập được cấp để điều tra. Nếu cần bằng chứng nhạy cảm, chuyển sang kho hoặc kênh an toàn có kiểm soát quyền.

### 7.3. Một ticket cho một sự cố có liên kết

Nếu nhiều người cùng gặp một sự cố chung, incident manager có thể tạo parent incident và liên kết các ticket người dùng. Không gộp các lỗi độc lập chỉ vì chúng xảy ra cùng thời điểm. Giữ mã tham chiếu của từng giao dịch để không mất khả năng truy vết.

## 8. Phân loại sự cố và yêu cầu dịch vụ

Không phải mọi yêu cầu đều là incident. Phân loại đúng giúp định tuyến tới owner phù hợp.

| Loại | Định nghĩa | Ví dụ | Định tuyến |
|---|---|---|---|
| Incident | Dịch vụ hoặc quy trình bị gián đoạn/sai bất thường | Không post được chứng từ, interface lỗi | Service desk/resolver |
| Service request | Yêu cầu chuẩn đã có quy trình | Xin cấp quyền theo role | Request fulfillment/IAM |
| Data issue | Dữ liệu sai, thiếu hoặc trùng | BP mapping sai | Data owner/master data |
| Access issue | Người dùng thiếu hoặc thừa quyền | Không thấy chức năng theo scope | IAM/application owner |
| Integration issue | Dữ liệu không truyền/không có kết quả | Message pending/rejected | Integration operations |
| Business process issue | Quy tắc hoặc hướng dẫn chưa rõ | Không biết xử lý hàng giao thiếu | Process owner |
| Change request | Đề xuất thay đổi chức năng/quy trình | Muốn thêm trường hoặc bước duyệt | Change governance |
| Security incident | Nghi ngờ truy cập trái phép/rò rỉ | Tài khoản bị dùng bất thường | Security incident process |

Một yêu cầu cấp quyền không nên được xử lý như incident khẩn chỉ để bỏ qua phê duyệt. Một sai lệch dữ liệu tài chính không được đóng như câu hỏi sử dụng nếu cần đối soát và điều chỉnh.

## 9. Xác định mức độ nghiêm trọng

Mức độ sự cố dựa trên ảnh hưởng kinh doanh, phạm vi, mức khẩn cấp và khả năng có workaround an toàn. Không chỉ dựa trên số người báo.

| Mức | Mô tả | Ví dụ |
|---|---|---|
| P1 – Critical | Dừng quy trình trọng yếu diện rộng, rủi ro tài chính/dữ liệu nghiêm trọng hoặc không có workaround an toàn | Không thể xử lý giao dịch thiết yếu trên toàn wave; nghi ngờ sai số dư diện rộng |
| P2 – High | Một đơn vị/quy trình quan trọng bị ảnh hưởng đáng kể, thời hạn nghiệp vụ bị đe dọa | Kho không thể xác nhận xuất hàng trong ca; AP không thể xử lý lô thanh toán |
| P3 – Medium | Ảnh hưởng giới hạn, còn cách làm thay thế đã được phê duyệt | Một chức năng báo cáo lỗi nhưng giao dịch nguồn vẫn hoạt động |
| P4 – Low | Câu hỏi, lỗi nhỏ hoặc yêu cầu không làm gián đoạn công việc | Cần giải thích trường dữ liệu hoặc cải thiện tài liệu |

### 9.1. Tiêu chí đánh giá

- **Impact:** số người, đơn vị, pháp nhân, quy trình và giá trị bị ảnh hưởng.
- **Urgency:** thời hạn gần nhất và mức độ chậm trễ.
- **Data integrity:** có nguy cơ mất, trùng hoặc sai dữ liệu không?
- **Financial/control risk:** có thể ghi sổ sai, trả tiền sai hoặc bỏ qua kiểm soát không?
- **Workaround:** có biện pháp thay thế đã được phê duyệt không?
- **Scope:** production hay môi trường test?

Mức ưu tiên có thể thay đổi khi có thêm bằng chứng. Incident coordinator phải ghi lý do thay đổi và thông báo owner liên quan.

### 9.2. Thời gian phản hồi và cập nhật

SLA/OLA phải được phê duyệt trong support model theo từng mức. Không tự đặt cam kết thời gian nếu hợp đồng hoặc chính sách chưa quy định. Thông báo cho người dùng cần nêu thời điểm cập nhật tiếp theo đã được support lead xác nhận, kể cả khi chưa có nguyên nhân cuối cùng.

## 10. Định tuyến sự cố theo owner

| Nhóm vấn đề | Owner xử lý chính | Phối hợp |
|---|---|---|
| Master data/mapping | Data owner | Process owner, migration team |
| Quy tắc nghiệp vụ | Process owner | Key user, functional consultant |
| Quyền truy cập | IAM/application owner | Line manager, security |
| Interface/API/message | Integration operations | Source/target system owner |
| Batch/job | Operations | Data/functional owner |
| Số dư và bút toán | Finance/controller | Functional team, data owner |
| Tồn kho và vị trí | Warehouse owner | Inventory accountant, operations |
| Ngân hàng/thanh toán | Treasury/finance | Integration, bank liaison |
| Hạ tầng/kết nối | IT operations | Network/security/vendor |
| Rò rỉ hoặc truy cập trái phép | Security incident manager | Legal/privacy theo chính sách |
| Tài liệu/đào tạo | Training/OCM owner | Process owner, key user |

Service desk chịu trách nhiệm tiếp nhận và theo dõi tới khi có owner nhận xử lý. Không chuyển ticket đi mà không có xác nhận tiếp nhận hoặc không có incident coordinator theo dõi.

## 11. Xử lý giao dịch có kết quả chưa rõ

Đây là một trong các hướng dẫn an toàn quan trọng nhất trong giai đoạn go-live. Người dùng có thể nhấn gửi, không thấy phản hồi rồi tưởng giao dịch thất bại. Trong thực tế, hệ thống đích có thể đã xử lý nhưng phản hồi bị mất.

### 11.1. Quy tắc

**Không gửi lại ngay giao dịch có kết quả chưa rõ.** Trước tiên:
1. Ghi mã chứng từ hoặc reference.
2. Ghi thời điểm và môi trường.
3. Tra cứu trạng thái ở hệ thống nguồn/đích theo hướng dẫn.
4. Kiểm tra transaction history hoặc inquiry với support.
5. Xác định giao dịch đã tạo, đang chờ, bị từ chối hay chưa được nhận.
6. Chỉ retry khi owner xác nhận an toàn và có cơ chế chống trùng.

### 11.2. Trạng thái và hành động

| Trạng thái | Hành động |
|---|---|
| Submitted, chưa có kết quả | Tra cứu theo reference, chờ theo SLA |
| Received/ACK | Không coi là hoàn tất nghiệp vụ; kiểm tra trạng thái đích |
| Pending | Theo dõi và chuyển owner nếu vượt ngưỡng |
| Rejected | Đọc lý do, sửa qua workflow rồi gửi lại theo hướng dẫn |
| Unknown outcome | Inquiry trước; không tạo giao dịch thay thế |
| Posted/completed | Không gửi lại; kiểm tra chứng từ đích |
| Duplicate detected | Dừng xử lý, mở incident dữ liệu và đối soát |

### 11.3. Những việc người dùng không được làm

- Không bấm gửi nhiều lần để thử.
- Không tạo chứng từ mới với số tiền giống nhau để thay thế.
- Không đăng nhập bằng tài khoản người khác.
- Không sửa trực tiếp bảng dữ liệu hoặc mapping.
- Không yêu cầu support xóa log để chạy lại.
- Không coi email ACK hoặc màn hình thành công kỹ thuật là bằng chứng đã hoàn tất nghiệp vụ.

## 12. Quy trình điều tra và khắc phục

### Bước 1 — Xác nhận phạm vi

Incident coordinator xác định người dùng, đơn vị, quy trình, hệ thống, thời điểm và số giao dịch bị ảnh hưởng.

### Bước 2 — Bảo toàn bằng chứng

Giữ log, transaction ID, message ID, batch ID, screenshot đã mask và trạng thái trước/sau. Không xóa hoặc ghi đè bằng chứng.

### Bước 3 — Xác định nguyên nhân thuộc lớp nào

- Người dùng/thao tác.
- Quy trình hoặc chính sách.
- Master data/mapping.
- Cấu hình/authorization.
- Integration/API.
- Batch/job.
- Hạ tầng/kết nối.
- Dữ liệu nguồn hoặc dữ liệu đích.

### Bước 4 — Đánh giá tác động

Kiểm tra số lượng giao dịch, số dư, chứng từ trùng, dữ liệu sai, thời hạn nghiệp vụ và các đơn vị bị ảnh hưởng.

### Bước 5 — Chọn phương án xử lý

Phương án có thể là hướng dẫn người dùng, sửa master data theo workflow, replay có kiểm soát, reversal, correction, restore hoặc workaround đã được phê duyệt. Mỗi phương án cần owner và đánh giá tác động.

### Bước 6 — Thử trong môi trường phù hợp

Nếu thay đổi có rủi ro, thử trên môi trường test hoặc bản sao. Không thử replay/reset trên production khi chưa có phê duyệt và runbook.

### Bước 7 — Thực hiện và kiểm chứng

Xác nhận trạng thái kỹ thuật, kết quả nghiệp vụ, số dư và không phát sinh duplicate.

### Bước 8 — Người dùng xác nhận

Người báo hoặc process owner xác nhận quy trình đã tiếp tục và kết quả đáp ứng nhu cầu.

### Bước 9 — Đóng và cập nhật tri thức

Lưu root cause, biện pháp, evidence, thời gian, owner và bài học. Cập nhật FAQ/runbook nếu sự cố có khả năng lặp lại.

## 13. Workaround và kiểm soát tạm thời

Workaround giúp duy trì hoạt động khi lỗi chưa được sửa triệt để, nhưng có thể tạo rủi ro nếu không kiểm soát.

Workaround phải có:
- Mô tả tình huống và phạm vi áp dụng.
- Người phê duyệt.
- Owner thực hiện.
- Thời hạn bắt đầu/kết thúc.
- Các bước thao tác.
- Kiểm soát bù.
- Cách đối soát sau khi hệ thống phục hồi.
- Điều kiện dừng workaround.

Không dùng spreadsheet riêng để thay sổ chính thức nếu chưa có phê duyệt. Nếu cần ghi nhận ngoại tuyến, phải có mã tham chiếu, người tạo, thời điểm, trạng thái duyệt và quy trình nhập lại đúng một lần.

## 14. Truyền thông khi có sự cố

Thông báo sự cố cần nói rõ điều đã biết và điều chưa biết. Không suy đoán nguyên nhân hoặc hứa giờ khắc phục khi chưa được owner xác nhận.

### 14.1. Cấu trúc cập nhật

1. Incident ID và tiêu đề.
2. Thời điểm phát hiện.
3. Phạm vi người dùng/quy trình bị ảnh hưởng.
4. Triệu chứng đã xác nhận.
5. Hành động người dùng cần làm hoặc cần tránh.
6. Workaround đã được phê duyệt nếu có.
7. Nhóm đang xử lý và incident owner.
8. Trạng thái hiện tại.
9. Thời điểm cập nhật tiếp theo.
10. Nguồn trạng thái chính thức.

### 14.2. Tần suất cập nhật

Tần suất phải theo mức độ và support model đã phê duyệt. P1/P2 cần cập nhật chủ động hơn P3/P4. Nếu chưa có tiến triển, vẫn cập nhật rằng đang điều tra và nhắc lại hành động an toàn. Không để người dùng phải tự hỏi nhiều kênh khác nhau.

### 14.3. Một nguồn thông tin

Dùng một trang trạng thái, ticket parent hoặc kênh chính thức làm nguồn chuẩn. Các email, chat và briefing phải dẫn về cùng mã incident và cùng trạng thái. Chỉ incident manager hoặc người được ủy quyền phát hành thông báo diện rộng.

## 15. Tổ chức war room và escalation

Với sự cố ảnh hưởng rộng, incident manager lập war room theo support model. Thành phần có thể gồm:
- Incident manager.
- Process owner.
- Functional/application owner.
- Integration/operations.
- Data owner.
- Security nếu có rủi ro bảo mật.
- Finance/warehouse/HR theo quy trình.
- Service desk và người phụ trách truyền thông.
- Vendor/bank liaison nếu cần.

War room phải có:
- Incident objective.
- Phạm vi và mức độ hiện tại.
- Danh sách workstream và owner.
- Decision log.
- Action log và deadline.
- Một người phát ngôn.
- Thời điểm cập nhật tiếp theo.
- Điều kiện phục hồi và đóng sự cố.

Escalate khi tác động tăng, không có workaround an toàn, thời hạn nghiệp vụ bị đe dọa, dữ liệu có thể sai/trùng hoặc nhóm xử lý không đạt SLA/OLA. Không đợi đủ thông tin kỹ thuật mới báo một sự cố nghiêm trọng đã được xác nhận về mặt nghiệp vụ.

## 16. Xác nhận khôi phục và đóng sự cố

Sự cố chỉ được xem là resolved khi:
- Nguyên nhân đã được xử lý hoặc workaround được phê duyệt.
- Dịch vụ hoạt động theo tiêu chí đã định.
- Giao dịch lỗi được xử lý đúng trạng thái.
- Không còn duplicate hoặc dữ liệu sai chưa kiểm soát.
- Số dư và báo cáo liên quan được đối chiếu.
- Người dùng/process owner xác nhận công việc tiếp tục được.
- Bằng chứng và quyết định được lưu.

### 16.1. Đóng ticket

Ticket có thể đóng khi:
- Người báo xác nhận hoặc quy trình xác nhận thay thế đã được định nghĩa.
- Expected result đạt.
- Các ticket liên quan đã liên kết.
- Root cause và resolution code được ghi.
- Nếu cần problem record hoặc change request, đã tạo liên kết.
- FAQ/runbook đã cập nhật khi có bài học.

Nếu người báo không phản hồi, áp dụng chính sách đóng ticket đã được công bố; không tự suy luận rằng nghiệp vụ đã thành công.

### 16.2. Problem management

Một incident đã đóng có thể cần problem record nếu nguyên nhân gốc chưa được loại bỏ hoặc có nguy cơ tái diễn. Problem record theo dõi root cause, corrective action, owner và hạn xử lý. Không dùng nhiều incident lặp để thay thế việc xử lý nguyên nhân hệ thống.

## 17. Vai trò và RACI cho go-live/incident

| Hoạt động | Steering committee | Cutover manager | Service desk | Incident manager | Process owner | Operations |
|---|---|---|---|---|---|---|
| Quyết định Go/No-go | A | R | I | C | C | C |
| Phê duyệt Go-live notice | A | R | I | C | C | C |
| Phát hành thông báo người dùng | I | A | C | C | C | I |
| Tiếp nhận ticket | I | I | A/R | C | I | C |
| Phân loại và ưu tiên | I | I | R | A | C | C |
| Điều tra kỹ thuật | I | I | C | A | C | R |
| Xác nhận nghiệp vụ | I | I | C | C | A/R | C |
| Workaround/rollback | A theo thẩm quyền | R | I | C | C | R |
| Cập nhật sự cố diện rộng | I | C | C | A/R | C | C |
| Xác nhận phục hồi | I | I | C | R | A | R |
| Đóng incident/problem | I | I | R | A | C | C |

A = chịu trách nhiệm cuối cùng; R = thực hiện; C = tham vấn; I = được thông báo. RACI phải phù hợp support model thực tế. Quyết định Go/No-go thuộc người có thẩm quyền, không thuộc service desk hoặc một cá nhân kỹ thuật đơn lẻ.

## 18. Mẫu thông báo bắt đầu vận hành

Mẫu sau chỉ được dùng sau khi có quyết định Go được phê duyệt. Các trường trong ngoặc vuông phải được điền từ kế hoạch đã duyệt.

### 18.1. Go-live notice

**Tiêu đề:** ERP bắt đầu vận hành cho [phạm vi] từ [ngày giờ, timezone]

Doanh nghiệp xác nhận ERP đã được phê duyệt mở vận hành cho [pháp nhân/đơn vị/địa điểm] từ [ngày giờ]. Phạm vi áp dụng gồm [module/quy trình]. Các nhóm người dùng được phép thực hiện giao dịch là [nhóm/role].

Trước giao dịch đầu tiên, đề nghị người dùng:
- Đăng nhập bằng tài khoản được cấp và kiểm tra đúng đơn vị/phạm vi.
- Tra cứu SOP và hướng dẫn hiện hành tại [nguồn chính thức].
- Thực hiện giao dịch theo đúng role và quy trình được duyệt.
- Lưu mã chứng từ và kiểm tra trạng thái sau khi gửi.
- Không gửi lại giao dịch khi kết quả chưa rõ; hãy tra cứu theo reference và tạo ticket.

**Tiếp nhận sự cố:** [service desk/channel]  
**Thời gian hỗ trợ:** [lịch trực đã duyệt]  
**Incident ID/portal:** [link]  
**Owner điều phối:** [team/role]  
**Cập nhật trạng thái:** [nguồn chính thức]

Nếu gặp lỗi, cung cấp mã chứng từ, thời điểm, quy trình, bước thao tác, kết quả mong đợi và thông báo thực tế. Không gửi mật khẩu, OTP hoặc dữ liệu nhạy cảm qua email/chat.

Thông báo này áp dụng cho phạm vi đã nêu. Các đơn vị/quy trình ngoài phạm vi tiếp tục theo hướng dẫn riêng.

### 18.2. Kiểm tra trước khi phát hành

- Quyết định Go có mã và chữ ký.
- Phạm vi, ngày giờ và timezone khớp quyết định.
- System of record được nêu rõ.
- Link SOP và support portal hoạt động.
- Service desk và resolver groups đã trực.
- Known issues đã được process owner phê duyệt.
- Audience list đã được quản lý xác nhận.
- Version và approver của thông báo được lưu.

## 19. Mẫu thông báo hoãn go-live

Mẫu này dùng khi quyết định No-go/hoãn đã được ban chỉ đạo hoặc người có thẩm quyền xác nhận.

**Tiêu đề:** Cập nhật chuyển đổi ERP: hoãn mở vận hành cho [phạm vi]

Sau khi rà soát kết quả chuyển đổi và các điều kiện vận hành, dự án quyết định hoãn mở ERP cho [phạm vi] theo quyết định [mã/quyết định]. Hệ thống mới chưa được phép tiếp nhận giao dịch nghiệp vụ trong phạm vi này.

Người dùng cần:
- Tiếp tục sử dụng [hệ thống được chỉ định] theo hướng dẫn hiện hành cho tới khi có thông báo mới.
- Không nhập cùng một giao dịch vào cả hệ thống nguồn và hệ thống đích.
- Giữ lại các giao dịch ngoại tuyến hoặc đang chờ theo quy trình được hướng dẫn.
- Không tự tạo chứng từ thay thế cho giao dịch có kết quả chưa rõ.
- Báo sự cố hoặc giao dịch bất thường qua [kênh chính thức].

Nhóm dự án đang thực hiện [khôi phục/đối soát/diễn tập lại đã được duyệt]. Thông tin cập nhật tiếp theo sẽ được phát hành tại [nguồn chuẩn] vào [thời điểm đã xác nhận].

Không tự đặt ngày go-live mới trong thông báo nếu lịch chưa được phê duyệt. Khi có quyết định mới, dự án sẽ phát hành thông báo riêng.

## 20. Mẫu tiếp nhận và cập nhật sự cố

### 20.1. Phiếu báo sự cố

**Incident title:** [quy trình] – [triệu chứng ngắn]  
**Người báo/đơn vị:** [theo chính sách]  
**Hệ thống/môi trường:** [ERP/WMS/interface; production/test]  
**Thời điểm:** [ngày giờ, timezone]  
**Transaction/reference ID:** [mã]  
**Bước thực hiện:** [mô tả]  
**Expected result:** [kết quả mong đợi]  
**Actual result:** [kết quả thực tế/thông báo lỗi]  
**Impact:** [người dùng/đơn vị/quy trình/giao dịch]  
**Last known success:** [mã và thời điểm nếu có]  
**Actions already taken:** [các bước đã thử]  
**Evidence:** [link ảnh/log đã mask]  
**Priority proposal:** [P1/P2/P3/P4 và lý do]

Không gửi credential, OTP, token hoặc dữ liệu nhạy cảm trong phiếu.

### 20.2. Mẫu cập nhật incident

**Incident:** [ID – tiêu đề]  
**Trạng thái:** [đang điều tra/đang xử lý/workaround/resolved]  
**Phạm vi ảnh hưởng:** [đơn vị/quy trình]  
**Điều đã xác nhận:** [sự kiện có bằng chứng]  
**Điều chưa xác nhận:** [điểm đang điều tra]  
**Hành động người dùng:** [làm gì/không làm gì]  
**Owner xử lý:** [team]  
**Cập nhật tiếp theo:** [thời điểm]  
**Nguồn chuẩn:** [ticket/status page]

### 20.3. Mẫu xác nhận giải quyết

**Incident:** [ID]  
**Resolution:** [mô tả đã xác nhận]  
**Business validation:** [người/owner xác nhận]  
**Data reconciliation:** [kết quả nếu liên quan]  
**Affected transactions:** [mã và trạng thái]  
**Known residual risk:** [nếu có, owner và thời hạn]  
**Closure approval:** [người có thẩm quyền]  
**Related problem/change:** [ID nếu có]

## 21. Tình huống thực hành CD-09: quyết định hoãn và truyền thông

### 21.1. Bối cảnh và số liệu cần dùng

Công ty CT09 dùng VND, giờ Việt Nam. Nguồn được khóa lúc 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các giá trị dưới đây tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Bảng cân đối thử có Nợ: AR 130, tồn kho 60, nguyên giá tài sản 120, tiền 40. Có: hao mòn 30, AP 70, vốn 250. Tổng Nợ và Có đều 350. Giá trị còn lại FA-01 là 90, không được nhập thêm 90 vào GL ngoài nguyên giá và hao mòn. Nếu khoản mở tạo số dư tài khoản kiểm soát thì không nạp thêm số dư tổng tương ứng.

### 21.2. Sự cố R1

Ở lượt R1, chuẩn hóa sai đã rút A-09 và B-09 thành cùng khóa 09 rồi hoán đổi mapping:
- AR-01 được nạp sang BP-B thay vì BP-A.
- AR-02 được nạp sang BP-A thay vì BP-B.

Tổng AR vẫn 130 và GL vẫn cân. Nhưng theo quy ước đích trừ nguồn:
- BP-A: 50 − 80 = -30 triệu.
- BP-B: 80 − 50 = +30 triệu.

Khoản quá hạn của A-09 bị gắn sai khách hàng. Chủ nghiệp vụ không ký số liệu R1.

### 21.3. Quyết định theo đồng hồ

R1 được đối soát trong khoảng 21:40–22:10. Tại 22:10, sửa và chạy R2 được ước lượng 40 phút, kiểm chứng thêm 20 phút, dự kiến hoàn tất 23:10.

Rollback cần:
- Khôi phục 45 phút.
- Xác minh 15 phút.
- Dự phòng 15 phút.

Tổng 75 phút. Hạn đưa hệ thống đã xác minh trở lại phục vụ là 00:00 ngày 01/10, nên thời điểm bắt đầu rollback muộn nhất là 22:45.

Từ 22:10 đến 22:45 chỉ còn 35 phút, trong khi R2 và xác minh cần 60 phút. Nếu tiếp tục, dự kiến 23:10 mới xác nhận xong, muộn hơn mốc bắt đầu rollback. Quyết định đúng là No-go, hoãn và bắt đầu khôi phục trước hoặc tại 22:45; không chờ tới 23:10.

### 21.4. Lần diễn tập độc lập tiếp theo

Trong lần diễn tập độc lập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Đây chưa phải tự động là Go-live. Chỉ phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận. Không có ngày mở vận hành mới được cung cấp trong dữ kiện; thông báo phải dùng ngày giờ đã được phê duyệt ở lần sau.

### 21.5. Giao dịch ngoại tuyến OFF-09

OFF-09 phát sinh lúc 21:55 trong cửa sổ đóng băng. Phải ghi nhận vào sổ theo dõi ngoại tuyến và chỉ nhập đúng một lần trên hệ thống được chọn sau khi mở lại:
- Nếu rollback và mở lại nguồn, nhập trên nguồn theo quyết định.
- Nếu cutover được phê duyệt và đích được mở, nhập trên đích.
- Không ghi đồng thời trên cả hai.
- Không cộng OFF-09 vào snapshot chốt 20:00.

### 21.6. Bài tập

1. Viết thông báo hoãn sau R1 cho người dùng và các đơn vị bị ảnh hưởng.
2. Nêu rõ tại sao tổng AR 130 và trial balance 350/350 không đủ để cho phép Go.
3. Xác định thời điểm cuối để bắt đầu rollback và giải thích vì sao không được đợi 23:10.
4. Liệt kê thông tin người dùng phải cung cấp nếu báo lỗi mapping hoặc trạng thái giao dịch chưa rõ.
5. Xác định owner tiếp nhận lỗi BP-A/BP-B và bằng chứng cần đính kèm.
6. Soạn nội dung Go-live notice cho lần diễn tập độc lập tiếp theo dưới dạng mẫu có trường ngày giờ chờ phê duyệt.
7. Nêu cách theo dõi OFF-09 và bảo đảm nhập đúng một lần.
8. Xác định các gate phải được ký trước khi phát hành thông báo Go-live.

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Thông báo phải nói rõ quyết định No-go/hoãn, hệ thống mới chưa mở, hệ thống nào tiếp tục được sử dụng, người dùng không nhập song song, giao dịch ngoại tuyến cần giữ lại, kênh báo incident và thời điểm cập nhật tiếp theo. Không tự đặt ngày go-live mới.
2. R1 đã hoán đổi khách hàng. BP-A thiếu 30 và BP-B thừa 30 theo quy ước đích trừ nguồn. Tuổi nợ và trách nhiệm thu hồi sai đối tác dù tổng AR và GL cân.
3. 45+15+15=75 phút. 00:00 trừ 75 phút là 22:45. R2+verify từ 22:10 dự kiến 23:10, vượt mốc 22:45 nên phải hoãn và rollback trước hoặc tại 22:45.
4. Incident ID, đơn vị, hệ thống/môi trường, thời điểm/timezone, source key/target key, bước thao tác, expected/actual, phạm vi ảnh hưởng, lần thành công gần nhất và bằng chứng đã mask. Không gửi credential.
5. Data owner/master data chịu trách nhiệm mapping, phối hợp finance/process owner và migration team. Bằng chứng gồm AR-01/AR-02, A-09/B-09, mapping version, R1 report, variance -30/+30, run ID và quyết định không ký R1.
6. Mẫu chỉ được phát hành sau khi quyết định Go được duyệt. Ngày giờ, phạm vi, system of record, nhóm user, SOP, support channel và known issues lấy từ quyết định sau này; không suy đoán từ mốc rehearsal.
7. Ghi OFF-09 với event time 21:55, người tạo và chứng từ; sau khi hệ thống được chọn mở lại, nhập đúng một lần, giữ posting time và reference, đối chiếu nguồn/đích; không đưa vào snapshot 20:00.
8. Đối soát số dư/chi tiết; finance, warehouse và operations sign-off; quyền, kết nối, khả năng phục hồi, nhân sự trực, support readiness; quyết định Go của ban chỉ đạo.

</details>

## 22. KPI theo dõi go-live và incident intake

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Go-live notice coverage | Người nhận đúng phạm vi / tổng người cần nhận | Độ bao phủ |
| Acknowledgement rate | Người xác nhận đã nhận / người cần nhận | Khả năng tiếp cận |
| Incident intake completeness | Ticket có đủ trường bắt buộc / tổng ticket | Chất lượng thông tin đầu vào |
| Time to triage | Từ lúc ticket tạo tới lúc phân loại | Tốc độ định tuyến |
| Time to owner acceptance | Từ lúc tạo tới lúc resolver nhận | Trách nhiệm tiếp nhận |
| First response attainment | Ticket được phản hồi theo SLA / ticket đến hạn | Chất lượng hỗ trợ |
| Resolution time | Từ lúc tạo tới resolved, theo mức độ | Khả năng khôi phục |
| Reopen rate | Ticket mở lại / ticket đã resolved | Chất lượng xử lý |
| Duplicate transaction incidents | Số incident liên quan giao dịch trùng | Hiệu quả hướng dẫn và idempotency |
| Business validation completion | Incident có xác nhận nghiệp vụ / incident cần xác nhận | Mức hoàn tất đầu-cuối |
| Repeat incident rate | Incident lặp cùng root cause | Hiệu quả problem management |
| Post-go-live backlog | Ticket chưa đóng theo tuổi/mức độ | Khả năng ổn định |

Định nghĩa KPI phải có phạm vi, mẫu số, timezone, owner và nguồn dữ liệu. Không tối ưu time-to-close bằng cách đóng ticket trước khi người dùng và số liệu được xác minh.

## 23. Checklist phát hành Go-live notice và vận hành incident

1. **Quyết định Go:** có mã, người phê duyệt và thời điểm hiệu lực.
2. **Scope rõ:** pháp nhân, đơn vị, quy trình, module và nhóm người dùng.
3. **Dữ liệu đạt:** số dư và mapping chi tiết đã được đối chiếu.
4. **Nghiệp vụ ký:** finance, warehouse và process owner xác nhận.
5. **Quyền đạt:** user role, SoD và access test hoàn tất.
6. **Kết nối đạt:** interface, batch và thiết bị quan trọng được kiểm tra.
7. **Phục hồi đạt:** restore/recovery đã được xác minh.
8. **Nhân sự trực:** owner, service desk và escalation roster sẵn sàng.
9. **Thông báo có nội dung:** ngày giờ, timezone, phạm vi, thao tác đầu tiên và known issues.
10. **Nguồn chuẩn:** SOP, FAQ, status page và ticket portal có link hoạt động.
11. **Audience đúng:** danh sách người nhận được quản lý xác nhận.
12. **Incident intake:** form/ticket có trường dữ liệu cần thiết.
13. **Severity model:** P1–P4 và SLA/OLA đã được phê duyệt.
14. **Routing:** resolver group và owner có xác nhận tiếp nhận.
15. **Unknown outcome:** người dùng được hướng dẫn inquiry trước khi retry.
16. **Workaround:** có owner, thời hạn, phê duyệt và đối soát.
17. **Communication cadence:** incident update có owner và thời điểm tiếp theo.
18. **Resolution:** có xác nhận kỹ thuật và nghiệp vụ trước khi đóng.
19. **Audit trail:** run ID, ticket, transaction reference, log và decision record được lưu.
20. **Post-go-live monitoring:** giao dịch đầu tiên, job, interface và số dư có người theo dõi.
21. **No-go path:** có mẫu thông báo hoãn, hệ thống được phép dùng và cách xử lý giao dịch ngoại tuyến.

Thông báo bắt đầu vận hành có giá trị khi nó phản ánh một quyết định Go đã được phê duyệt và chỉ dẫn người dùng thực hiện đúng phạm vi. Quy trình tiếp nhận sự cố có giá trị khi mọi vấn đề được ghi nhận bằng một mã, có thông tin đủ để điều tra, được giao cho owner, cập nhật minh bạch và chỉ đóng sau khi kết quả nghiệp vụ được xác nhận. Với CD-09, R1 phải dẫn tới thông báo hoãn vì sai mapping ở cấp khách hàng và không đủ cửa sổ rollback; lần diễn tập độc lập sau đó chỉ mở đường cho Go khi toàn bộ gate được xác nhận, không phải chỉ vì R2 đúng khóa.
