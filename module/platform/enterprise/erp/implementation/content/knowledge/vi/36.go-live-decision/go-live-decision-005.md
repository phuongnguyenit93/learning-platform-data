# Đủ người hỗ trợ cho ca đầu, địa điểm đầu và quy trình trọng yếu

## 1. Vì sao quyết định go-live phải kiểm tra năng lực hỗ trợ?

Go-live không chỉ là quyết định hệ thống đã sẵn sàng về kỹ thuật. Ngay từ giao dịch đầu tiên, người dùng có thể cần trợ giúp về quy trình, dữ liệu, quyền, tích hợp, thiết bị hoặc cách xử lý ngoại lệ. Nếu không có đúng người tại đúng địa điểm và đúng khung giờ, một lỗi nhỏ có thể làm dừng cả quy trình. Nhân viên kho không biết ai xác nhận hàng nhận thiếu; kế toán không có người kiểm tra khoản mở; người duyệt không có mặt; service desk không tìm được chuyên gia ERP; hoặc nhóm kỹ thuật khôi phục được kết nối nhưng không có chủ nghiệp vụ xác nhận số liệu.

“Đủ người” không đơn giản là có nhiều người trong danh sách trực. Đội hỗ trợ phải có đủ năng lực theo vai trò, có quyền quyết định, biết quy trình trọng yếu, có người thay thế và có thể phản hồi trong khung thời gian doanh nghiệp cần. Cần kiểm tra độ phủ theo ca, địa điểm, quy trình và mức độ sự cố. Một chuyên gia có mặt ở trụ sở không tự động bảo đảm kho ở địa điểm đầu tiên được hỗ trợ kịp thời.

Trong dịch vụ **ERP_IMPLEMENTATION**, quyết định go-live cần dựa trên bằng chứng về cả hệ thống, dữ liệu, quy trình, phân quyền, kết nối, khả năng phục hồi và năng lực con người. Bài này tập trung vào cách xác định và xác nhận đội hỗ trợ cho ca đầu, địa điểm đầu và các quy trình trọng yếu, đồng thời gắn nguồn lực đó với quyền quyết định Go/No-Go.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định phạm vi ca đầu, địa điểm đầu và quy trình trọng yếu.
2. Xây dựng ma trận độ phủ nhân sự theo vai trò, kỹ năng, ca và địa điểm.
3. Phân biệt người thực hiện, người hỗ trợ, người kiểm tra và người có quyền quyết định.
4. Bố trí tuyến hỗ trợ nghiệp vụ, chức năng, kỹ thuật và nhà cung cấp.
5. Xác nhận người trực có quyền truy cập, công cụ, runbook và kênh liên lạc.
6. Đánh giá năng lực dự phòng, bàn giao ca và rủi ro phụ thuộc một cá nhân.
7. Đưa điều kiện nhân sự vào các decision gate và tiêu chí Go/No-Go.
8. Vận dụng dữ kiện CD-09 để quyết định hoãn, khôi phục hoặc phê duyệt go-live.

## 2. Go-live readiness bao gồm con người và quy trình

Một hệ thống có thể vượt qua SIT/UAT nhưng vẫn chưa sẵn sàng vận hành nếu thiếu người tiếp nhận giao dịch và xử lý sự cố. Readiness phải được đánh giá trên các mặt liên kết:

| Miền sẵn sàng | Câu hỏi cần xác nhận | Bằng chứng |
| --- | --- | --- |
| Business process | Quy trình trọng yếu có thể hoàn tất từ đầu đến cuối? | UAT, smoke test, process owner sign-off |
| Data | Số dư, khóa, số lượng và open items có đúng? | Reconciliation và business approval |
| Technology | Ứng dụng, database, interface và batch hoạt động? | Health check, log, integration test |
| Security | Người dùng đúng quyền và kiểm soát SoD đạt? | Role validation, access matrix |
| People | Đủ người có kỹ năng và quyền hỗ trợ theo ca/site? | Roster, competency matrix, attendance |
| Operations | Có service desk, on-call, runbook và escalation? | Support plan, rehearsal |
| Recovery | Có thể khôi phục trong giới hạn đã duyệt? | Restore/DR evidence, recovery plan |
| Change adoption | Người dùng biết cách làm và biết nơi xin trợ giúp? | Training, champion coverage, communication |

Go-live là quyết định tổng hợp. Không được dùng một tiêu chí đạt để bù cho một kiểm soát trọng yếu chưa đạt, ví dụ hệ thống chạy được nhưng không có người xác nhận công nợ hoặc không có người có quyền quyết định khi dữ liệu sai.

## 3. Xác định ca đầu, địa điểm đầu và quy trình trọng yếu

### 3.1. Ca đầu (first shift)

Ca đầu là khung vận hành đầu tiên sau khi hệ thống được mở cho giao dịch thực. Cần xác định rõ:

- Thời điểm bắt đầu nhận giao dịch.
- Giờ kết thúc ca và thời điểm bàn giao.
- Nhóm người dùng tham gia.
- Khối lượng và loại giao dịch dự kiến.
- Các mốc nghiệp vụ có thời hạn, như xuất hàng, nhận hàng hoặc thanh toán.
- Thời gian nghỉ, đổi ca và khoảng thời gian dễ thiếu người.
- Người có quyền quyết định khi xảy ra sự cố.

Nếu go-live diễn ra ngoài giờ hành chính, phải kiểm tra chuyên gia nghiệp vụ, kỹ thuật, bảo mật và nhà cung cấp có thể hỗ trợ trong chính khung giờ đó. Một danh sách liên hệ chỉ có người làm giờ hành chính không phải là kế hoạch trực cho ca đêm.

### 3.2. Địa điểm đầu (first site)

Địa điểm đầu có thể là kho, nhà máy, chi nhánh, văn phòng hoặc một pháp nhân được chọn triển khai trước. Cần đánh giá:

- Quy mô người dùng và thiết bị tại chỗ.
- Chất lượng mạng, VPN, Wi-Fi và đường truyền dự phòng.
- Khoảng cách tới nhóm hỗ trợ tập trung.
- Khả năng hỗ trợ trực tiếp tại hiện trường.
- Quy trình địa phương và khác biệt vận hành.
- Ngôn ngữ, ca làm và đầu mối quản lý tại site.
- Khả năng thực hiện quy trình dự phòng khi mất kết nối.

Không giả định địa điểm đầu có cùng điều kiện với trụ sở. Cần kiểm tra tại nơi làm việc thực tế và xác nhận đầu mối site có mặt trong ca vận hành.

### 3.3. Quy trình trọng yếu

Quy trình trọng yếu là quy trình mà nếu không thể thực hiện sẽ gây gián đoạn lớn, ảnh hưởng tiền, dữ liệu, tuân thủ, giao hàng, sản xuất hoặc nghĩa vụ với khách hàng/nhà cung cấp.

Ví dụ:

- Procure-to-Pay: PO, nhận hàng, hóa đơn nhà cung cấp, AP và thanh toán.
- Order-to-Cash: đơn bán, giao hàng, hóa đơn, AR và thu tiền.
- Inventory/Warehouse: nhập, xuất, chuyển kho, kiểm kê và trạng thái chất lượng.
- Finance: posting, đối soát, số dư và đóng kỳ.
- Manufacturing: cấp phát nguyên liệu, xác nhận sản xuất, WIP và thành phẩm.
- HR/Payroll: chốt lương, khoản phải trả và phân bổ chi phí.
- Integration: WMS, ngân hàng, hóa đơn điện tử, CRM/HR và hệ thống định danh.

Danh sách phải lấy từ phạm vi go-live và đánh giá tác động của doanh nghiệp. Không mặc định tất cả module đều có cùng mức ưu tiên.

## 4. Từ danh sách người trực sang ma trận độ phủ

Một roster chỉ ghi tên và số điện thoại không cho biết liệu đội hỗ trợ có đủ kỹ năng hay không. Cần xây ma trận thể hiện ai chịu trách nhiệm cho từng quy trình, địa điểm, ca và cấp độ hỗ trợ.

### 4.1. Các chiều độ phủ

| Chiều | Nội dung cần ghi |
| --- | --- |
| Time/shift | Giờ bắt đầu, kết thúc, nghỉ và bàn giao ca |
| Location | Site, kho, nhà máy hoặc nhóm người dùng từ xa |
| Process | Quy trình và bước nghiệp vụ cần hỗ trợ |
| Role | Người dùng, approver, key user, process owner |
| Skill | Năng lực nghiệp vụ, ERP module, dữ liệu, tích hợp hoặc hạ tầng |
| Support tier | Tier 1, Tier 2, Tier 3 và vendor |
| Authority | Quyền phê duyệt, quyết định workaround hoặc mở lại giao dịch |
| Availability | Primary, backup, on-call và trạng thái xác nhận |

### 4.2. Nguyên tắc bố trí primary và backup

Với mỗi chức năng hỗ trợ trọng yếu, cần chỉ định người chịu trách nhiệm chính và phương án thay thế phù hợp. Backup phải có năng lực, quyền truy cập và khả năng liên hệ thực tế; ghi tên backup nhưng người đó không biết quy trình hoặc không thể có mặt thì chưa phải dự phòng có hiệu lực.

Không có dữ kiện nào trong đề bài quy định một con số headcount cố định. Số người cần bố trí phải được tính từ khối lượng giao dịch, số site, độ dài ca, mức đồng thời của sự cố, kỹ năng cần thiết và khả năng thay thế. Không tự lấy một tỷ lệ nhân sự chung cho mọi dự án.

### 4.3. Mẫu ma trận độ phủ

| Ca/site | Quy trình | Vai trò cần có | Primary | Backup | Kênh/địa điểm | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| Ca đầu / Site 01 | Nhập kho | Warehouse key user | Chỉ định tên | Chỉ định tên | Tại kho | Confirmed/Pending |
| Ca đầu / Site 01 | P2P/AP | AP functional support | Chỉ định tên | Chỉ định tên | On-site/remote | Confirmed/Pending |
| Ca đầu / Site 01 | O2C/AR | Sales/AR key user | Chỉ định tên | Chỉ định tên | On-site/remote | Confirmed/Pending |
| Ca đầu / Tất cả site | Finance/GL | Finance process owner | Chỉ định tên | Người thay thế có thẩm quyền | War room | Confirmed/Pending |
| Ca đầu / Tất cả site | ERP platform | Technical lead | Chỉ định tên | On-call | Remote/war room | Confirmed/Pending |
| Ca đầu / Tất cả site | Integration | Integration support | Chỉ định tên | On-call/vendor | Remote | Confirmed/Pending |
| Ca đầu / Tất cả site | Access/security | IAM/security owner | Chỉ định tên | On-call | Remote | Confirmed/Pending |

Các ô “chỉ định tên” phải được thay bằng danh sách thực tế, số liên hệ, khung giờ và xác nhận tham gia trước khi đưa ma trận vào biên bản readiness.

## 5. Các vai trò cần có trong đội hỗ trợ go-live

Không phải mọi người đều cần ngồi trong war room liên tục. Cần phân biệt nhóm trực tiếp tại site, nhóm điều phối và nhóm on-call.

### 5.1. Business/process owner

Chịu trách nhiệm về kết quả quy trình và quyết định nghiệp vụ:

- Xác nhận quy trình có thể vận hành.
- Xác nhận số liệu và ngoại lệ trong phạm vi.
- Chấp nhận hoặc từ chối workaround nghiệp vụ.
- Quyết định dừng giao dịch trong quy trình thuộc quyền.
- Ký xác nhận nghiệp vụ và báo cáo rủi ro.

### 5.2. Site lead/shift lead

- Điều phối người dùng tại địa điểm và ca.
- Xác nhận nhân sự có mặt và thiết bị sẵn sàng.
- Theo dõi tiến độ giao dịch đầu tiên.
- Tập hợp vấn đề và chuyển đúng tuyến.
- Tổ chức bàn giao giữa các ca.
- Xác nhận người dùng nhận được thông báo.

### 5.3. Key user/change champion

- Hướng dẫn thao tác theo quy trình đã duyệt.
- Hỗ trợ người dùng xử lý tình huống thông thường.
- Thu thập phản hồi và lỗi lặp.
- Không tự ý cấp quyền, sửa cấu hình hoặc bỏ qua kiểm soát.
- Escalate khi vấn đề vượt năng lực hoặc thẩm quyền.

### 5.4. Service desk/Tier 1

- Tiếp nhận và ghi ticket.
- Xác định người dùng, site, quy trình và mức độ ảnh hưởng.
- Kiểm tra known issue và hướng dẫn đã duyệt.
- Chuyển Tier 2/Tier 3 theo ma trận.
- Theo dõi ticket đến khi có người nhận và kết quả.

### 5.5. Functional support/Tier 2

Chuyên gia theo module như Finance, Procurement, Sales, Warehouse, Manufacturing hoặc HR. Họ phân tích nghiệp vụ/cấu hình, xác định workaround hợp lệ và phối hợp process owner xác nhận kết quả.

### 5.6. Technical/integration support/Tier 3

Bao gồm ERP platform, database, network, identity, middleware, API, batch, reporting và nhà cung cấp. Họ xử lý nguyên nhân kỹ thuật, khôi phục dịch vụ và cung cấp log/evidence cho owner.

### 5.7. Incident commander/cutover manager

- Điều phối war room và ưu tiên nguồn lực.
- Theo dõi timeline, checkpoint và rollback window.
- Ghi quyết định và người phê duyệt.
- Escalate khi vượt ngưỡng hoặc sắp trễ mốc.
- Không thay business owner ký số liệu.

### 5.8. Finance, data và control owners

Finance xác nhận công nợ, GL và số dư; warehouse xác nhận lượng và giá trị; data/migration lead cung cấp mapping và reconciliation; security/IAM xác nhận quyền; operations lead xác nhận thời gian và khả năng phục hồi.

## 6. Đánh giá kỹ năng và khả năng thay thế

### 6.1. Competency matrix

Với mỗi vai trò cần đánh giá:

- Hiểu quy trình và ngoại lệ.
- Có thể thao tác trên ERP theo role được cấp.
- Biết đọc chứng từ, trạng thái và thông báo lỗi.
- Biết thu thập bằng chứng và mã tham chiếu.
- Biết khi nào dừng thao tác và escalate.
- Có thể thực hiện công việc trong ca/site được phân công.
- Có thể thay thế một người khác khi cần.

### 6.2. Mức năng lực

| Mức | Mô tả |
| --- | --- |
| Aware | Biết quy trình và biết tìm tài liệu |
| Assisted | Thực hiện được khi có hướng dẫn |
| Independent | Tự thực hiện và xử lý tình huống thông thường |
| Lead | Hướng dẫn người khác, phân tích ngoại lệ và điều phối |
| Approver/Decision authority | Có thẩm quyền phê duyệt hoặc quyết định theo governance |

Một người được xếp mức Independent không tự động có quyền Approver. Năng lực chuyên môn và thẩm quyền hệ thống là hai điều kiện riêng.

### 6.3. Kiểm tra năng lực trước go-live

Không chỉ dựa vào danh sách tham gia đào tạo. Có thể xác minh bằng:

- Bài thực hành UAT hoặc rehearsal.
- Diễn tập một incident thường gặp.
- Thực hiện quy trình từ đầu đến cuối.
- Kiểm tra cách tra cứu và đối chiếu chứng từ.
- Xác nhận người thay thế xử lý được khi primary vắng mặt.

### 6.4. Rủi ro phụ thuộc một cá nhân

Nếu chỉ một người hiểu mapping, một người có quyền duyệt hoặc một người biết khởi động interface, đó là single point of failure về con người. Cần chuyển giao tri thức, người thay thế và runbook trước khi mở go-live. Nếu không thể có backup, phải ghi nhận rủi ro, đánh giá tác động và xin chấp nhận đúng thẩm quyền; không che giấu bằng cách ghi nhiều người vào danh sách mà không có năng lực thực tế.

## 7. Độ phủ theo địa điểm và ca làm

### 7.1. Hỗ trợ tại chỗ và từ xa

Tại site đầu, các công việc phụ thuộc thiết bị, máy in, máy quét, cân, kết nối hoặc thao tác kho có thể cần hỗ trợ trực tiếp. Các chuyên gia database, integration hoặc nhà cung cấp có thể hỗ trợ từ xa nếu có quyền truy cập an toàn, kênh liên lạc và log phù hợp.

Ma trận cần ghi rõ:

- Ai có mặt tại site.
- Ai hỗ trợ từ xa.
- Thời gian phản hồi và cách liên hệ.
- Ai có thể tới hiện trường khi cần.
- Ai có quyền phê duyệt thay thế.
- Kênh dự phòng nếu mạng hoặc công cụ ticket không hoạt động.

### 7.2. Bàn giao ca

Bàn giao ca phải có:

- Ticket đang mở và mức độ.
- Giao dịch đang chờ hoặc trạng thái chưa rõ.
- Batch/interface đang chạy hoặc lỗi.
- Known issue và workaround đang áp dụng.
- Quyết định đã được phê duyệt.
- Người đang giữ trách nhiệm và người tiếp nhận.
- Mốc cập nhật tiếp theo.

Không chỉ bàn giao bằng trao đổi miệng. Cần ghi nhận trên incident log hoặc shift handover record để tránh mất ngữ cảnh.

### 7.3. Giờ nghỉ và thời điểm cao điểm

Kế hoạch cần tránh để toàn bộ người có cùng kỹ năng nghỉ cùng lúc. Xem xét các mốc nhận hàng, xuất hàng, chốt ca, chạy batch, đối soát hoặc cut-off. Đội hỗ trợ phải có người đủ thẩm quyền trong các mốc ra quyết định, không chỉ có người tiếp nhận ticket.

## 8. Độ phủ theo quy trình trọng yếu

### 8.1. Lập process support map

Với mỗi quy trình, xác định:

- Người dùng thực hiện.
- Người kiểm tra/duyệt.
- Key user.
- Process owner.
- Functional support.
- Technical/integration support.
- Báo cáo và dữ liệu cần xác nhận.
- Workaround và điều kiện dừng.

### 8.2. Ví dụ độ phủ P2P

| Bước | Người dùng chính | Hỗ trợ nghiệp vụ | Hỗ trợ kỹ thuật |
| --- | --- | --- | --- |
| Tạo PO | Buyer | Procurement key user | ERP functional |
| Duyệt PO | Approver | Procurement owner | Workflow support |
| Nhận hàng | Warehouse receiver | Warehouse lead | WMS/integration |
| Nhập invoice | AP accountant | AP key user | Finance functional |
| Đối chiếu và payment block | AP/Finance | Finance controller | ERP/Integration |
| Xác nhận GL | Finance | Finance owner | ERP/DB support |

### 8.3. Ví dụ độ phủ O2C

| Bước | Người dùng chính | Hỗ trợ nghiệp vụ | Hỗ trợ kỹ thuật |
| --- | --- | --- | --- |
| Tạo đơn | Sales | Sales key user | ERP functional |
| Kiểm tra tín dụng/duyệt | Credit approver | Sales/Finance owner | Workflow support |
| Picking/giao hàng | Warehouse | Warehouse lead | WMS/integration |
| Hóa đơn | Billing/AR | Finance key user | Tax/e-invoice support |
| Thu tiền/đối soát | AR/Treasury | Finance owner | Bank interface support |

### 8.4. Quy trình có nhiều phòng ban

Đối với quy trình xuyên phòng ban, không chỉ bố trí chuyên gia từng module. Phải có một process owner hoặc người điều phối end-to-end chịu trách nhiệm nối các bước, vì lỗi thường xuất hiện ở ranh giới giữa hai nhóm.

## 9. Mô hình hỗ trợ nhiều tuyến trong ca đầu

### 9.1. Tier 0–3

| Tuyến | Thành phần | Vai trò trong ca đầu |
| --- | --- | --- |
| Tier 0 | FAQ, job aid, known issues | Giúp người dùng tự xử lý thao tác chuẩn |
| Tier 1 | Service desk/site support | Tiếp nhận, phân loại, hướng dẫn và điều phối |
| Tier 2 | Key user/process owner/functional consultant | Xử lý nghiệp vụ, cấu hình và ngoại lệ |
| Tier 3 | ERP platform, DBA, network, integration, vendor | Xử lý sự cố kỹ thuật phức tạp |
| Command | Cutover manager/incident commander | Điều phối, ưu tiên, escalation và decision log |

### 9.2. Ticket phải có người sở hữu

Ticket có thể chuyển qua nhiều tuyến nhưng phải có người điều phối theo đến khi giải quyết. Ticket cần ghi site, ca, quy trình, user, transaction/document ID, thời điểm, tác động và bằng chứng. Không chuyển ticket chỉ bằng câu “nhờ IT kiểm tra”.

### 9.3. Khi service desk không khả dụng

Phải có kênh dự phòng được phê duyệt, ví dụ hotline hoặc đầu mối site. Người nhận yêu cầu phải ghi lại ticket sau khi công cụ hoạt động trở lại. Không dùng tài khoản dùng chung hoặc kênh cá nhân để né quy trình kiểm soát.

## 10. Quyền truy cập và công cụ của người trực

Đủ người nhưng không có quyền hoặc công cụ thì không thể hỗ trợ.

### 10.1. Kiểm tra trước go-live

- Tài khoản cá nhân của từng người trực hoạt động.
- Role đúng với nhiệm vụ và pháp nhân/site.
- Quyền phê duyệt thuộc đúng người có thẩm quyền.
- Quyền đặc quyền được cấp theo quy trình, có thời hạn nếu cần.
- MFA/SSO hoạt động trong ca trực.
- VPN, jump host hoặc remote support đã được kiểm tra.
- Service account và credential do owner quản lý.
- Công cụ ticket, monitoring, log và dashboard truy cập được.
- Người thay thế có quyền phù hợp khi kích hoạt.

### 10.2. Không dùng chung tài khoản

Không giải quyết thiếu nhân sự bằng cách cho nhiều người dùng chung tài khoản. Cách này làm mất khả năng truy trách nhiệm, phá vỡ SoD và gây khó khăn khi điều tra. Nếu cần quyền khẩn cấp, dùng break-glass theo policy, có người phê duyệt, log và review sau sử dụng.

### 10.3. Quyền quyết định

Phân biệt người có thể thực hiện thao tác kỹ thuật với người có thẩm quyền chấp nhận rủi ro nghiệp vụ. Ví dụ DBA có thể restore database nhưng không tự quyết định số dư công nợ đã đúng; Finance owner xác nhận công nợ, Operations lead xác nhận thời gian và khả năng phục hồi, Steering Committee quyết định Go/No-Go theo governance.

## 11. War room và cơ chế điều phối

### 11.1. Thành phần war room

War room cần đủ vai trò điều phối và chuyên gia theo phạm vi: cutover manager, incident commander, business lead, finance, warehouse/site lead, data/migration, ERP functional, technical/integration, security/IAM và communications/scribe. Không nhất thiết tất cả ngồi tại một phòng; có thể kết hợp tại chỗ và từ xa.

### 11.2. Nhịp điều phối

- Mở ca: xác nhận roster, tình trạng dịch vụ và công việc ưu tiên.
- Trước mỗi gate: rà soát bằng chứng, owner và thời gian còn lại.
- Khi có incident: xác định severity, tác động, người xử lý và quyết định.
- Cuối ca: bàn giao ticket, giao dịch chưa rõ và rủi ro.
- Sau ca: tổng hợp adoption, backlog, lỗi lặp và hành động tiếp theo.

### 11.3. Decision log

Mỗi quyết định cần có:

- Thời điểm và bối cảnh.
- Dữ kiện/bằng chứng.
- Các lựa chọn đã xem xét.
- Người đề xuất và người quyết định.
- Quyết định và lý do.
- Tác động, owner và bước tiếp theo.

Không để quyết định Go/No-Go chỉ nằm trong cuộc gọi hoặc tin nhắn rời rạc.

## 12. Escalation và thời gian phản hồi

Thời gian phản hồi cần dựa trên mức độ sự cố, hợp đồng hỗ trợ và nhu cầu quy trình. Không tự đặt một SLA cố định cho mọi dự án.

### 12.1. Escalation matrix

| Mức | Tình huống | Người điều phối | Quyết định cần có |
| --- | --- | --- | --- |
| Critical | Quy trình trọng yếu dừng, dữ liệu sai nghiêm trọng hoặc rủi ro tiền/dữ liệu | Incident commander | Dừng giao dịch, kích hoạt recovery hoặc đề xuất No-Go |
| High | Một site hoặc quy trình chính không thể tiếp tục | Site/shift lead và functional lead | Workaround, bổ sung người hoặc escalation |
| Medium | Một chức năng bị ảnh hưởng, có cách xử lý được duyệt | Service desk/Tier 2 | Hướng dẫn, workaround và theo dõi |
| Low | Câu hỏi hoặc vấn đề không chặn công việc | Tier 1/champion | Knowledge article hoặc backlog |

### 12.2. Escalation theo thời gian

Kế hoạch phải ghi mốc phản hồi, mốc cập nhật và người thay thế nếu primary không phản hồi. Nếu lỗi nằm trên đường găng hoặc gần mốc rollback, phải escalation ngay theo decision rule, không chờ hết SLA thông thường.

### 12.3. Workaround

Workaround chỉ được dùng khi:

- Có owner nghiệp vụ phê duyệt.
- Không phá vỡ kiểm soát tài chính, bảo mật hoặc pháp lý.
- Có phạm vi, thời hạn và hướng dẫn.
- Có cách ghi nhận và đối soát giao dịch phát sinh.
- Có người kiểm tra độc lập nếu cần.
- Có kế hoạch dừng workaround và xử lý gốc.

## 13. Lập roster và xác nhận tham gia

### 13.1. Trường thông tin roster

| Trường | Mục đích |
| --- | --- |
| Person/role | Ai đảm nhiệm vai trò nào |
| Primary/backup | Người chính và người thay thế |
| Process/module | Phạm vi nghiệp vụ/kỹ thuật |
| Site/shift | Địa điểm và ca được phân công |
| Start/end | Thời gian trực |
| Contact | Kênh liên lạc được duyệt |
| Access readiness | Tài khoản và quyền đã kiểm tra |
| Skill confirmation | Năng lực đã xác nhận bằng thực hành |
| Authority | Quyền quyết định/phê duyệt |
| Attendance status | Confirmed, Pending, Unavailable |

### 13.2. Xác nhận trực

Trước khi mở go-live, từng người trực hoặc quản lý của họ phải xác nhận:

- Đã nhận lịch.
- Có thể tham gia đúng khung giờ.
- Có thiết bị và kết nối.
- Có quyền cần thiết.
- Biết người thay thế và người cần escalation.
- Đã đọc runbook và known issues.

Không coi việc gửi email mời là xác nhận tham gia. Roster phải phản ánh tình trạng thực tế gần thời điểm go-live.

### 13.3. Quản lý vắng mặt

Nếu người primary vắng mặt, kích hoạt backup đã được xác nhận. Nếu không có backup đủ năng lực hoặc thẩm quyền, đánh giá lại readiness của quy trình bị ảnh hưởng. Không tự gán một người chưa được đào tạo vào vai trò phê duyệt hoặc hỗ trợ kỹ thuật.

## 14. Tiêu chí nhân sự trong Go/No-Go

### 14.1. People readiness gate

Trước khi mở giao dịch, xác nhận:

- Mỗi quy trình trọng yếu có owner và người hỗ trợ theo ca.
- Địa điểm đầu có site/shift lead và hỗ trợ tại chỗ phù hợp.
- Có key user/champion cho nhóm người dùng trực tiếp.
- Có Tier 1 tiếp nhận và Tier 2/Tier 3/on-call theo phạm vi.
- Có người phê duyệt nghiệp vụ và người có quyền quyết định.
- Primary và backup đã xác nhận tham gia.
- Người trực có quyền, thiết bị, kết nối và runbook.
- Lịch nghỉ, bàn giao ca và thời gian cao điểm đã được tính.
- Nhà cung cấp có đường escalation khi phụ thuộc hợp đồng.

### 14.2. Go

Chỉ đề xuất Go khi:

- Các vai trò bắt buộc đã có người nhận nhiệm vụ và xác nhận.
- Không có khoảng trống hỗ trợ ở ca đầu/site đầu cho quy trình trọng yếu.
- Người trực đủ kỹ năng và quyền để thực hiện trách nhiệm.
- Các chủ nghiệp vụ có mặt hoặc có người thay thế được ủy quyền.
- Incident commander và decision authority có thể liên lạc.
- Các điều kiện dữ liệu, kỹ thuật, phân quyền, kết nối và phục hồi cũng đạt.

### 14.3. No-Go hoặc hoãn

Đề xuất No-Go/hoãn khi:

- Thiếu process owner hoặc người ký số liệu trọng yếu.
- Không có người hỗ trợ quy trình trong ca đầu.
- Địa điểm đầu không có đầu mối hoặc phương án hỗ trợ khả thi.
- Không có người xử lý tích hợp/kỹ thuật trọng yếu trong thời gian cần thiết.
- Người duyệt vắng mặt và không có ủy quyền hợp lệ.
- Roster chưa xác nhận, người trực không có quyền hoặc không có backup cho năng lực đơn điểm.
- Không đủ nhân lực để kiểm tra dữ liệu, xử lý ngoại lệ và bảo đảm cửa sổ rollback.

### 14.4. Conditional Go

Chỉ dùng khi khoảng trống không ảnh hưởng kiểm soát trọng yếu, có phương án thay thế được kiểm chứng, owner, thời hạn, monitoring và người có thẩm quyền chấp nhận. Không dùng Conditional Go để hợp thức hóa việc thiếu người ký số liệu, thiếu người có quyền quyết định hoặc thiếu chuyên gia cho một quy trình đang có lỗi trọng yếu.

## 15. Kết nối năng lực hỗ trợ với cutover timeline

Đội hỗ trợ phải được bố trí theo mốc công việc, không chỉ theo giờ mở hệ thống.

| Giai đoạn | Vai trò phải sẵn sàng | Bằng chứng |
| --- | --- | --- |
| Freeze | Site lead, process owner, cutover manager, technical lead | Freeze confirmation và roster |
| Snapshot | Data/migration, Finance, Warehouse, Operations | Snapshot ID, control totals, recovery confirmation |
| Load | Data/migration, functional, technical support | Run log và người kiểm tra |
| Reconciliation | Finance, Warehouse, data owner, business owner | Variance report và sign-off |
| Decision gate | Incident/cutover manager, process owners, steering authority | Decision record |
| Open for business | Site/shift lead, key users, service desk, Tier 2/3 | Open checklist và attendance |
| Hypercare | Service desk, champion, functional/technical on-call | Ticket dashboard, handover log |

Không chuyển người chủ chốt sang công việc khác trước khi gate mà họ chịu trách nhiệm hoàn tất. Nếu cùng một chuyên gia phải kiểm tra dữ liệu, xử lý interface và trực sự cố đồng thời, phải đánh giá xung đột thời gian và bố trí thay thế.

## 16. Bài thực hành CD-09: đủ người để quyết định và vận hành

### 16.1. Phạm vi và dữ kiện

**Mã ngữ cảnh thực hành:** id=chuyen-doi.

Công ty CT09 sử dụng VND, giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**; đích là môi trường thử có thể đặt lại. Các số tiền tính bằng triệu đồng. Hai phương án chuyển đổi có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Bài thực hành sử dụng các đối tượng sau:

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Bảng cân đối thử nguồn có Nợ: phải thu 130, tồn kho 60, nguyên giá tài sản 120 và tiền 40. Bên Có: hao mòn 30, phải trả 70 và vốn 250. Kiểm tra tổng:

\[
\text{Nợ} = 130 + 60 + 120 + 40 = 350
\]

\[
\text{Có} = 30 + 70 + 250 = 350
\]

Giá trị còn lại tài sản cố định 90 không được nạp thêm vào sổ cái; nếu open items đã tạo số dư tài khoản đối chiếu thì không nạp thêm số dư tổng tương ứng.

### 16.2. Lỗi R1 và tác động đến quyết định

Ở lượt R1, chuẩn hóa sai rút hai mã A-09 và B-09 thành cùng khóa 09, sau đó ánh xạ nhầm AR-01 sang BP-B và AR-02 sang BP-A. Tổng AR vẫn là 130 triệu và GL vẫn cân, nhưng:

| Đối tác | Số dư nguồn đúng | R1 | Chênh lệch đích trừ nguồn |
| --- | ---: | ---: | ---: |
| BP-A | 80 | 50 | −30 |
| BP-B | 50 | 80 | +30 |

Khoản quá hạn của khách A-09 bị gán sang BP-B. Đây là lỗi dữ liệu trọng yếu; không thể kết luận đạt chỉ vì tổng phải thu và trial balance cân. Finance owner phải xác nhận đối chiếu công nợ và không ký số liệu R1.

### 16.3. Timeline và cửa sổ quyết định

| Giờ Việt Nam | Mốc |
| --- | --- |
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ/giao diện, chụp số dư và xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa/chạy R2 mất 40 phút, kiểm chứng mất 20 phút |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng, tổng cộng 75 phút. Mốc cuối bắt đầu quay lui là **22:45**. Nếu tiếp tục R2 theo ước lượng từ 22:10, kết quả chỉ được xác nhận lúc **23:10**. Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10.

### 16.4. Nhiệm vụ về nhân sự và quyết định

1. Chỉ định vai trò cần có trong ca đầu: cutover manager, operations lead, Finance owner, Warehouse owner, data/migration lead, technical/integration lead, site/shift lead và người điều phối hỗ trợ.
2. Lập ma trận primary/backup cho từng vai trò, ghi rõ người có mặt tại site và người on-call.
3. Xác định ai có quyền ký công nợ/GL, ai ký lượng/giá trị kho, ai xác nhận thời gian/phục hồi và ai quyết định cuối.
4. Đánh giá liệu đội hiện tại có đủ người vừa sửa mapping, vừa chạy R2, vừa kiểm chứng và vẫn giữ được nguồn lực quay lui hay không.
5. Xác định ai phải có mặt tại checkpoint 21:40–22:10 để xác nhận R1.
6. Đặt quy tắc escalation khi R1 sai khóa và thời gian còn lại cho rollback giảm.
7. Đưa ra quyết định tại 22:45 dựa trên số liệu, năng lực hỗ trợ và thẩm quyền ký.
8. Xác định điều kiện staffing phải đạt trước khi mở lại hệ thống.

### 16.5. Hướng dẫn tự đối chiếu

- R1 có tổng AR 130 và GL cân nhưng BP-A thiếu 30, BP-B thừa 30. Phải có Finance owner kiểm tra theo đối tác, chứng từ và hạn thanh toán.
- Operations lead phải theo dõi đồng hồ cutover và xác nhận thời lượng khôi phục; không thể để người đang chạy migration tự quyết định rằng còn đủ thời gian.
- Data/migration lead chịu trách nhiệm giải thích mapping và run log; technical lead chịu trách nhiệm môi trường/công cụ; business owner quyết định số liệu có thể chấp nhận hay không.
- Khi R1 sai và chủ nghiệp vụ không ký, nhân sự có mặt không thể thay thế điều kiện sign-off. Quyết định hoãn/khôi phục phải được ban chỉ đạo thực hiện trước hoặc tại 22:45.
- Nếu người có quyền quyết định hoặc người xác minh dữ liệu không sẵn sàng, đó là khoảng trống readiness độc lập với trạng thái kỹ thuật.

### 16.6. Bảo toàn bằng chứng và chuẩn bị R2

Trước khi chạy lại:

- Giữ nguyên nhật ký R1 và mã lượt chạy để truy vết.
- Đánh dấu hai dòng sai, ghi khóa nguồn và khóa đích đúng/sai.
- Sửa bảng ánh xạ với xác nhận của owner dữ liệu/nghiệp vụ.
- Dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử.
- Xác nhận hai khoản R1 sai đã được xử lý trước khi nạp lại.
- Chạy R2 cùng đầu vào và xác nhận mỗi khóa nguồn chỉ có một dòng đích.
- Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Không nạp chồng hai khoản mới lên hai khoản sai. Không xóa log R1. Không trộn công cụ hoặc nhật ký giữa hai phương án chuyển đổi.

### 16.7. Nhánh thử riêng với BP-B thiếu trường bắt buộc

Trong một nhánh test riêng, bỏ trường bắt buộc của BP-B để xác nhận hệ thống từ chối đối tượng không hợp lệ. Người trực cần xác minh:

- BP-B không được tạo thành bản ghi hợp lệ khi thiếu trường.
- Lỗi chỉ rõ khóa nguồn và nguyên nhân để data/migration lead xử lý.
- Các đối tượng phụ thuộc không được nạp sai thứ tự.
- Có thể sửa dữ liệu và chạy lại theo cơ chế được duyệt.
- Retry không tạo trùng những bản ghi đã nạp thành công.

Nhánh âm này tách khỏi lượt R2 thành công, không dùng dữ liệu của nó để ký số dư nghiệm thu.

## 17. Diễn tập độc lập tiếp theo và điều kiện mở go-live

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước **22:35**. Đây là lượt diễn tập riêng, không thay đổi quyết định hoãn ở lượt R1 trước đó.

Chỉ được phê duyệt khi tất cả điều kiện sau được xác nhận:

- Số dư, khóa và open items đúng.
- Phân quyền và approval đúng.
- Kết nối và interface hoạt động.
- Khả năng phục hồi được xác nhận.
- Nhân sự trực và người thay thế có mặt/sẵn sàng.
- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký số lượng và giá trị.
- Trưởng vận hành xác nhận thời gian và khả năng phục hồi.
- Ban chỉ đạo ký quyết định cuối.

R2 đúng khóa trước 22:35 là bằng chứng thuận lợi, nhưng chưa đủ để tự động Go. Thiếu một trong các xác nhận về số dư, quyền, kết nối, phục hồi hoặc nhân sự trực thì chưa đạt điều kiện phê duyệt.

### 17.1. Kiểm tra giao dịch trên bản sao sau R2

Trong bản sao sau R2, thử thu 20 triệu cho AR-01. Kết quả cần được kiểm tra riêng:

| Chỉ tiêu | Trước giao dịch thử | Sau thu 20 triệu |
| --- | ---: | ---: |
| BP-A / AR-01 | 80 | 60 |
| BP-B / AR-02 | 50 | 50 |
| Tổng AR | 130 | 110 |
| Tiền gửi NH-01 | 40 | 60 |

Đây là giao dịch thử trên bản sao sau R2, không được cộng vào biên bản số dư tại thời điểm chốt nguồn 20:00 ngày 30/09/2026.

## 18. Giao dịch ngoại tuyến và nhân sự sau khi mở hệ thống

Đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55 ngày 30/09/2026**, sau snapshot 20:00. Khi hệ thống được chọn đã mở giao dịch:

1. Site/shift lead xác nhận OFF-09 trong sổ giao dịch ngoại tuyến.
2. Người hỗ trợ tra cứu xem đơn đã được đồng bộ tự động hay chưa.
3. Người dùng được phân quyền nhập OFF-09 đúng một lần.
4. Người kiểm tra đối chiếu original reference và trạng thái đích.
5. Service desk theo dõi ticket/giao dịch cho tới khi đóng.
6. Process owner xác nhận không còn bản ghi trùng hoặc thiếu.

Không cộng OFF-09 vào biên bản số dư chốt lúc 20:00. Không nhập trên cả hệ thống cũ và mới. Kế hoạch nhân sự sau mở hệ thống phải chỉ rõ ai tiếp nhận, ai nhập, ai kiểm tra và ai xác nhận.

## 19. Kiểm tra sau go-live trong ca đầu

### 19.1. Các mốc kiểm tra

- Xác nhận người dùng đăng nhập bằng tài khoản cá nhân và đúng role.
- Chạy giao dịch mẫu theo quy trình trọng yếu.
- Xác nhận chứng từ và trạng thái tại các phân hệ liên quan.
- Đối chiếu số lượng/giá trị hoặc số dư theo owner.
- Kiểm tra interface, queue, batch và tác vụ nền.
- Xác nhận báo cáo có watermark/thời điểm refresh đúng.
- Theo dõi ticket và thời gian phản hồi.
- Kiểm tra người thay thế và bàn giao ca.

### 19.2. Điều kiện kết thúc ca đầu

Ca đầu chỉ được coi là hoàn tất khi:

- Các giao dịch trọng yếu đã được xử lý hoặc có trạng thái/owner rõ.
- Không có giao dịch chưa rõ kết quả bị retry mù.
- Không có sai lệch trọng yếu chưa giải thích.
- Ticket Critical/High có người chịu trách nhiệm và kế hoạch.
- Quy trình ngoại tuyến được đối soát.
- Ca tiếp theo đã nhận đủ ticket, known issue và quyết định.
- Process owner xác nhận tình trạng vận hành.

## 20. Chỉ số đo độ phủ và hiệu quả hỗ trợ

| Chỉ số | Cách đo | Mục đích |
| --- | --- | --- |
| Critical role coverage | Vai trò trọng yếu có primary/backup được xác nhận / tổng vai trò trọng yếu | Phát hiện thiếu người |
| Shift coverage | Khung giờ có đủ vai trò bắt buộc / tổng khung giờ cần hỗ trợ | Kiểm tra độ phủ theo ca |
| Site coverage | Site có site lead và hỗ trợ cần thiết / tổng site go-live | Kiểm tra độ phủ địa điểm |
| Process coverage | Quy trình trọng yếu có đủ owner và support path / tổng quy trình trọng yếu | Không bỏ sót quy trình |
| Skill readiness | Người trực đạt mức năng lực yêu cầu / người được phân công | Xác nhận kỹ năng |
| Backup readiness | Vai trò có backup đã diễn tập / tổng vai trò cần backup | Giảm phụ thuộc cá nhân |
| Attendance confirmation | Người trực xác nhận tham gia / tổng người được phân công | Xác nhận khả năng hiện diện |
| First response time | Thời gian từ ticket đến phản hồi đầu tiên | Hiệu quả tuyến đầu |
| Escalation time | Thời gian từ phân loại đến khi đúng chuyên gia nhận việc | Hiệu quả chuyển tuyến |
| First-shift resolution | Vấn đề được xử lý trong ca đầu / vấn đề phát sinh đủ điều kiện | Khả năng hỗ trợ |
| Handover completeness | Ticket/giao dịch có đủ người nhận và trạng thái | Chất lượng bàn giao |

Không chỉ đo số lượng người trực. Một vai trò có thể được tính là covered khi người được phân công có mặt hoặc on-call theo kế hoạch, đủ kỹ năng, có quyền và có thể phản hồi trong thời gian yêu cầu.

## 21. RACI và quyền quyết định

| Hoạt động | Cutover Manager | Site/Shift Lead | Finance Owner | Warehouse Owner | Technical/Integration Lead | Operations Lead | Steering Committee |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Lập roster và lịch trực | A/R | R | C | C | R | C | I |
| Xác nhận nhân sự site/ca | C | A/R | C | C | C | R | I |
| Xác nhận kỹ năng và role | C | R | R | R | A/R theo kỹ thuật | C | I |
| Xác nhận công nợ và GL | I | I | A/R | I | C | C | I |
| Xác nhận lượng/giá trị kho | I | R | C | A/R | C | C | I |
| Xác nhận kết nối và phục hồi | C | I | I | I | R | A/R | I |
| Điều phối incident | R | R | C | C | R | A | I |
| Đề xuất Go/No-Go | R | C | R | R | C | R | A |
| Quyết định Go/No-Go cuối | C | I | C | C | C | R | A |
| Mở giao dịch và theo dõi ca đầu | A/R | R | C | C | R | R | I |

RACI cần được điều chỉnh theo governance dự án. Người có năng lực kỹ thuật không tự động có quyền chấp nhận số liệu; người có mặt tại site không tự động có quyền quyết định go-live.

## 22. Sai lầm thường gặp khi đánh giá đủ người

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đếm tổng số người | Có thể thiếu kỹ năng hoặc thiếu người đúng ca/site | Dùng coverage matrix |
| Chỉ có primary, không có backup | Một người vắng mặt làm tê liệt hỗ trợ | Xác nhận người thay thế |
| Có người trực nhưng không có quyền | Không xử lý hoặc phê duyệt được | Kiểm tra role và authority |
| Chuyên gia chỉ trực giờ hành chính | Ca đêm không được hỗ trợ | Roster theo khung giờ thật |
| Tất cả hỗ trợ ở trụ sở | Site đầu chờ quá lâu | Site lead và on-site coverage |
| Key user vừa giao dịch vừa hỗ trợ | Quá tải và bỏ sót công việc | Phân bổ capacity riêng |
| Dùng chung tài khoản để thay người | Mất audit và vi phạm SoD | Tài khoản cá nhân, delegation hợp lệ |
| Không có người ký số liệu | Kết quả kỹ thuật không được chấp nhận nghiệp vụ | Chỉ định business signatory |
| Không tính thời gian rollback | Quyết định hoãn quá muộn | Theo dõi rollback time remaining |
| Chỉ kiểm tra roster trước nhiều ngày | Người trực thực tế có thể vắng mặt | Reconfirm gần thời điểm go-live |
| Không bàn giao ca | Ticket/giao dịch bị bỏ quên | Shift handover record |
| Coi R2 đúng là đủ Go | Bỏ qua quyền, kết nối, phục hồi và staffing | Dùng gate tổng hợp |

## 23. Checklist nghiệm thu độ sẵn sàng hỗ trợ go-live

- [ ] Ca đầu, địa điểm đầu và quy trình trọng yếu được xác định.
- [ ] Có process owner và người có thẩm quyền ký cho từng quy trình.
- [ ] Ma trận nhân sự theo ca/site/process/role đã hoàn thiện.
- [ ] Primary và backup được chỉ định và xác nhận tham gia.
- [ ] Năng lực được kiểm tra bằng thực hành hoặc rehearsal.
- [ ] Site/shift lead có mặt và biết cơ chế escalation.
- [ ] Tier 1, Tier 2, Tier 3 và vendor support có lịch trực phù hợp.
- [ ] Người trực có tài khoản cá nhân, role, MFA, thiết bị và kết nối.
- [ ] Không dùng chung tài khoản hoặc cấp quyền vượt kiểm soát để bù thiếu người.
- [ ] War room, contact tree, ticket channel và decision log sẵn sàng.
- [ ] Runbook, known issues, workaround và hướng dẫn người dùng đã bàn giao.
- [ ] Thời gian nghỉ, đổi ca và mốc cao điểm được tính trong roster.
- [ ] Có người xử lý incident và người có quyền quyết định trong cửa sổ cutover.
- [ ] Finance, Warehouse và Operations xác nhận phần việc thuộc trách nhiệm.
- [ ] Dữ liệu, phân quyền, kết nối và khả năng phục hồi đạt các gate liên quan.
- [ ] Rollback window còn đủ tại thời điểm ra quyết định.
- [ ] Giao dịch ngoại tuyến có owner, nhập đúng một lần và đối soát.
- [ ] Ca đầu có checklist mở giao dịch, theo dõi và bàn giao.
- [ ] Rủi ro staffing còn lại có owner, phương án và phê duyệt.

**Nguyên tắc cần nhớ:** đủ người hỗ trợ go-live nghĩa là đủ độ phủ vai trò, kỹ năng, thẩm quyền và khả năng hiện diện tại đúng ca, đúng địa điểm và đúng quy trình trọng yếu. Danh sách tên chỉ có giá trị khi người trực đã xác nhận, có quyền và có thể thực hiện nhiệm vụ. Nếu thiếu người xác minh dữ liệu, chủ nghiệp vụ ký số liệu, chuyên gia xử lý sự cố hoặc người có quyền quyết định trong cửa sổ cutover, đó là khoảng trống readiness và phải được xử lý trước khi Go.
