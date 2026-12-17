# Điều phối phòng chỉ huy cùng kênh báo cáo trạng thái

## 1. Mục tiêu của bài học

Trong dự án **ERP_IMPLEMENTATION**, cutover là giai đoạn chuyển quyền vận hành từ hệ thống cũ sang ERP mới theo một kế hoạch có thời điểm, điều kiện và người chịu trách nhiệm. Nhiều luồng công việc phải diễn ra đồng thời: khóa giao dịch, chụp số dư, dừng tác vụ, di chuyển dữ liệu, kiểm tra tích hợp, xác nhận phân quyền, kiểm thử nghiệp vụ, quyết định go/no-go và mở hệ thống.

Dịch vụ bao phủ việc lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Phòng chỉ huy cutover kết nối các hoạt động này thành một kế hoạch có trạng thái, người chịu trách nhiệm, bằng chứng và quyết định nhất quán.

**Phòng chỉ huy cutover (cutover command center/war room)** là cơ chế điều phối tập trung để các nhóm chia sẻ cùng một trạng thái, xử lý phụ thuộc, báo cáo rủi ro và đưa ra quyết định đúng hạn. **Kênh báo cáo trạng thái** là tập hợp các phương tiện và quy tắc giúp thông tin từ nhóm thực hiện được ghi nhận, kiểm chứng, tổng hợp, chuyển cấp và lưu thành bằng chứng.

Bài học thuộc chương **Kế hoạch cutover**, tập trung vào:

- Thiết lập phòng chỉ huy, vai trò, quyền quyết định và nhịp điều phối.
- Chia cutover thành workstream, task, dependency, milestone và decision gate.
- Thiết kế một nguồn trạng thái chuẩn cùng các kênh cập nhật phù hợp.
- Báo cáo tiến độ, RAG, blocker, rủi ro, chất lượng dữ liệu và thời gian dự phòng.
- Điều phối các cuộc họp ngắn, escalation và quyết định go/no-go/rollback.
- Phân biệt nhật ký kỹ thuật, nhật ký quyết định và xác nhận nghiệp vụ.
- Duy trì thông tin nhất quán cho ban chỉ đạo, đội thực hiện, key user và người dùng.
- Áp dụng vào diễn tập chuyển đổi CT09 với dữ liệu và mốc thời gian được cung cấp.

Sau bài học, người học có thể:

1. Xác định thành phần và trách nhiệm của phòng chỉ huy cutover.
2. Lập ma trận workstream, owner, dependency, deadline và bằng chứng hoàn thành.
3. Thiết kế mẫu báo cáo trạng thái ngắn, có dữ kiện và có thể hành động.
4. Chọn kênh báo cáo theo loại thông tin và mức độ khẩn cấp.
5. Tính thời điểm quyết định cuối dựa trên thời gian quay lui và thời gian dự phòng.
6. Điều phối phát hiện sai lệch dữ liệu, yêu cầu sửa, chạy lại và xác nhận.
7. Lưu quyết định, chữ ký nghiệp vụ và nhật ký vận hành có thể kiểm toán.

**Nguyên tắc:** Phòng chỉ huy không thay người thực hiện làm công việc chuyên môn. Phòng chỉ huy bảo đảm đúng người, đúng trạng thái, đúng bằng chứng và đúng thời điểm ra quyết định; mỗi workstream vẫn chịu trách nhiệm về chất lượng kết quả của mình.

## 2. Vì sao cần phòng chỉ huy cutover?

Cutover khác một đợt triển khai phần mềm thông thường vì thời gian thường bị giới hạn bởi cửa sổ dừng hệ thống. Một nhóm có thể hoàn thành việc nạp dữ liệu nhưng nhóm khác chưa đối chiếu; hệ thống có thể đăng nhập được nhưng phân quyền chưa đúng; message có thể đã gửi sang hệ thống ngoài nhưng trạng thái trong ERP chưa cập nhật.

Nếu các nhóm báo cáo rời rạc:

- Ban chỉ đạo nhận nhiều phiên bản trạng thái khác nhau.
- Một phụ thuộc bị chậm nhưng không được nhận diện trước khi ảnh hưởng đường găng.
- Rủi ro dữ liệu bị xem nhẹ vì tổng số dư vẫn cân.
- Nhóm kỹ thuật tiếp tục chạy bước tiếp theo khi điều kiện nghiệp vụ chưa đạt.
- Quyết định rollback bị trì hoãn vì không ai tổng hợp thời gian còn lại.
- Người dùng không biết hệ thống nào đang là nguồn ghi nhận chính thức.
- Nhật ký chat không đủ để chứng minh ai đã phê duyệt điều gì.

Phòng chỉ huy tạo một điểm phối hợp và một bộ dữ kiện chuẩn. Mục tiêu không phải tổ chức thật nhiều cuộc họp, mà là giúp mọi người nhìn thấy tiến độ thực tế, sai lệch, quyết định cần đưa ra và tác động nếu chậm.

## 3. Nguyên tắc tổ chức phòng chỉ huy

### 3.1. Một trạng thái chuẩn

Mỗi task có một ID, owner, trạng thái, mốc hoàn thành, dependency, bằng chứng và thời điểm cập nhật. Các kênh chat, họp và cuộc gọi dùng để trao đổi; trạng thái chính thức phải được cập nhật vào nơi quản lý cutover đã thống nhất.

Không để một workstream báo “Done” trong chat trong khi dashboard vẫn “In progress” mà không có người chịu trách nhiệm đồng bộ.

### 3.2. Báo cáo theo ngoại lệ

Nhóm đang chạy đúng kế hoạch có thể cập nhật ngắn. Thời gian phòng chỉ huy nên tập trung vào:

- Task trễ hoặc có nguy cơ trễ.
- Dependency chưa được giải phóng.
- Sai lệch dữ liệu hoặc kết quả kiểm thử không đạt.
- Rủi ro ảnh hưởng thời điểm mở hệ thống.
- Quyết định vượt thẩm quyền của workstream.
- Thời gian dự phòng đang giảm.

### 3.3. Phân biệt sự kiện, nhận định và quyết định

- **Sự kiện:** dữ liệu quan sát được, ví dụ “R1 có hai khoản phải thu gán sai BP”.
- **Nhận định:** đánh giá tác động, ví dụ “tổng phải thu vẫn 130 nhưng số dư theo khách hàng không đúng”.
- **Đề xuất:** phương án, ví dụ “giữ log R1, sửa mapping và chạy R2 trong môi trường thử”.
- **Quyết định:** người có thẩm quyền chọn phương án, ghi thời điểm và điều kiện.

Không ghi nhận một đề xuất như thể đã được phê duyệt.

### 3.4. Mỗi quyết định có người sở hữu

Mỗi decision item cần:

- Nội dung cần quyết định.
- Các phương án và tác động.
- Người đề xuất.
- Người có thẩm quyền quyết định.
- Hạn quyết định.
- Bằng chứng cần xem.
- Quyết định cuối, lý do và điều kiện đi kèm.
- Người chịu trách nhiệm thực hiện.

## 4. Cấu trúc phòng chỉ huy

Một mô hình điển hình:

| Vai trò | Trách nhiệm trong phòng chỉ huy |
| --- | --- |
| **Cutover manager/command lead** | Điều phối tổng thể, duy trì timeline, triệu tập họp, tổng hợp trạng thái và đề xuất quyết định |
| **Incident/operations lead** | Đánh giá sự cố, thời gian phục hồi, khả năng quay lui và điều kiện an toàn vận hành |
| **Workstream lead** | Chịu trách nhiệm tiến độ và chất lượng của workstream |
| **Data migration lead** | Theo dõi extract, transform, load, reconciliation và exception |
| **Business/process owner** | Xác nhận kết quả nghiệp vụ và chấp nhận rủi ro thuộc quy trình |
| **Finance lead** | Ký đối chiếu GL, AR/AP, tiền và số dư tài chính |
| **Warehouse/inventory lead** | Ký số lượng, vị trí, trạng thái và giá trị tồn kho |
| **Integration lead** | Theo dõi interface, queue, message, endpoint và đối soát hệ thống ngoài |
| **Security/IAM lead** | Xác nhận user, role, service account, quyền và kiểm soát truy cập |
| **Infrastructure/application lead** | Xác nhận hạ tầng, database, ứng dụng, backup/restore và health check |
| **Communications lead** | Phát thông báo đã duyệt cho người dùng, quản lý và bên liên quan |
| **Scribe/PMO coordinator** | Ghi action log, decision log, timestamp, bằng chứng và phiên bản báo cáo |
| **Steering committee/sponsor** | Quyết định go/no-go/rollback và chấp nhận ngoại lệ theo thẩm quyền |

### 4.1. Quy mô và thành phần tham gia

Không phải mọi chuyên gia đều cần tham gia mọi cuộc gọi. Có thể chia:

- **Core command team:** cutover manager, operations lead, PMO/scribe và các lead trọng yếu.
- **Workstream teams:** tham gia khi có task, blocker hoặc decision liên quan.
- **Business approvers:** tham gia các cổng xác nhận dữ liệu/quy trình.
- **Steering committee:** nhận báo cáo tổng hợp và quyết định theo ngưỡng.
- **Vendor/partner contacts:** tham gia theo hợp đồng, phạm vi và thời điểm cần hỗ trợ.

Danh sách liên lạc phải có người chính, người dự phòng, số liên hệ, múi giờ và cách kích hoạt.

## 5. Phân chia workstream và trách nhiệm

Workstream phải bao phủ toàn bộ điều kiện mở ERP, không chỉ công việc kỹ thuật.

| Workstream | Phạm vi điển hình | Bằng chứng hoàn thành |
| --- | --- | --- |
| Cutover governance | Lịch, task, decision gate, war room | Cutover plan, action/decision log |
| Source freeze | Khóa giao dịch, dừng job/interface, xác nhận người dùng | Freeze confirmation, source snapshot |
| Data migration | Master, balances, open items, mapping và load | Run log, object counts, reconciliation |
| Finance validation | GL, AR, AP, tài sản, tiền | Trial balance, subledger sign-off |
| Inventory validation | Số lượng, vị trí, lot/serial và giá trị | Stock reconciliation, warehouse sign-off |
| Application/technical | Database, runtime, configuration, performance | Health check, technical smoke test |
| Integration | Inbound/outbound, queue, message, endpoint | Interface status, external confirmation |
| Security/access | User, role, SoD, service account | Access validation, approval evidence |
| Business readiness | UAT, quy trình, key user, operating procedure | Business acceptance |
| Communications | Thông báo dừng/mở, tình trạng và hướng dẫn | Approved communication record |
| Support/hypercare | Rota, service desk, escalation | Support roster, runbook, readiness |

Mỗi workstream có một lead chịu trách nhiệm cuối cùng về báo cáo. Người làm task có thể khác người phê duyệt kết quả.

## 6. Thiết kế cutover task và dependency

Một task nên được viết đủ cụ thể để người khác biết khi nào bắt đầu, khi nào được xem là xong và bằng chứng nào cần nộp.

### 6.1. Trường thông tin tối thiểu

- Task ID và tên task.
- Workstream.
- Owner và người xác nhận.
- Start/end planned, actual.
- Duration và deadline.
- Dependency/predecessor.
- Trạng thái và RAG.
- Điều kiện bắt đầu.
- Expected output/evidence.
- Risk, blocker và action.
- Rollback/contingency nếu task có rủi ro.

### 6.2. Không đánh dấu hoàn tất chỉ vì thao tác chạy xong

Ví dụ task “Load AR open items” không thể đánh dấu Done chỉ vì job trả SUCCESS. Cần:

- Số dòng nạp và số dòng bị từ chối.
- Đối chiếu theo customer, document, due date và amount.
- Xác nhận tổng theo từng đối tác.
- Kiểm tra không trùng khóa nguồn.
- Finance/AR owner ký xác nhận.

### 6.3. Dependency và đường găng

Một số phụ thuộc thường gặp:

1. Source freeze trước extract cuối.
2. Master data mapping trước khi nạp open items.
3. Opening balances và subledger trước reconciliation.
4. Technical smoke test trước business validation.
5. Access validation trước người dùng thực hiện giao dịch.
6. Integration reconciliation trước khi mở outbound.
7. Business sign-off trước go/no-go.

Task không có dependency rõ có thể khiến nhóm thực hiện quá sớm hoặc chờ không đúng người.

## 7. Một nguồn trạng thái chuẩn và các kênh báo cáo

Không có một công cụ duy nhất phù hợp mọi doanh nghiệp. Điều quan trọng là phân biệt nơi trao đổi, nơi lưu trạng thái và nơi lưu bằng chứng chính thức.

| Kênh | Dùng cho | Quy tắc |
| --- | --- | --- |
| **Cutover dashboard/plan** | Trạng thái task, RAG, dependency, milestone | Là nguồn chuẩn của tiến độ |
| **Command bridge/war-room call** | Điều phối trực tiếp, xử lý blocker và quyết định khẩn | Có chair, agenda, timebox và scribe |
| **Dedicated status channel** | Cập nhật ngắn, thông báo thay đổi và nhắc action | Dùng ID task/decision; không thay dashboard |
| **Incident/ticket system** | Sự cố, defect, access, interface và yêu cầu hỗ trợ | Có severity, owner, SLA và lịch sử |
| **Decision log** | Go/no-go, rollback, chấp nhận ngoại lệ | Chỉ người có thẩm quyền ghi/duyệt |
| **Evidence repository** | Log, reconciliation, screenshot, file sign-off | Có quyền, version và timestamp |
| **Business sign-off record** | Xác nhận dữ liệu và quy trình | Có phạm vi, người ký và thời điểm |
| **Broadcast channel/email** | Thông báo chính thức cho người dùng/lãnh đạo | Chỉ phát nội dung đã được duyệt |

### 7.1. Quy tắc một nguồn sự thật

- Dashboard có một owner quản trị và một cấu trúc status thống nhất.
- Mọi update gắn task ID/workstream ID.
- Báo cáo có timestamp và múi giờ.
- Bằng chứng lưu ở vị trí đã thống nhất, không chỉ đính kèm trong chat.
- Khi dashboard và thông tin trao đổi mâu thuẫn, workstream owner phải xác minh và cập nhật nguồn chuẩn.
- Không dùng tin nhắn riêng làm phê duyệt chính thức nếu governance yêu cầu decision log.

### 7.2. Phân loại kênh theo mức khẩn

- Cập nhật thường lệ: dashboard và status channel.
- Blocker có thể ảnh hưởng milestone: báo trực tiếp cutover manager và workstream lead.
- Sự cố P1 hoặc nguy cơ an toàn dữ liệu: kích hoạt incident bridge ngay theo quy trình.
- Quyết định go/no-go/rollback: họp/bridge có đúng người quyết định, sau đó ghi decision log.
- Thông báo toàn doanh nghiệp: communications lead phát theo nội dung đã duyệt.

## 8. Chuẩn trạng thái và RAG

Trạng thái phải có định nghĩa rõ để các workstream không tự diễn giải.

| Status | Ý nghĩa | Điều kiện sử dụng |
| --- | --- | --- |
| NOT STARTED | Chưa bắt đầu | Dependency hoặc thời điểm chưa đến |
| READY | Đủ điều kiện bắt đầu | Precondition và owner đã xác nhận |
| IN PROGRESS | Đang thực hiện | Có người làm và cập nhật tiến độ |
| BLOCKED | Không thể tiếp tục | Có blocker cụ thể, owner và escalation |
| AT RISK | Có nguy cơ trễ/không đạt | Có tác động tiềm ẩn và action giảm thiểu |
| COMPLETED | Đã thực hiện xong | Output và evidence sẵn sàng |
| VERIFIED | Đã được người có thẩm quyền xác nhận | Kết quả và acceptance evidence đạt |
| DEFERRED | Hoãn theo quyết định | Có approver, lý do và kế hoạch mới |
| CANCELLED | Hủy hợp lệ | Có quyết định và ghi nhận tác động |

COMPLETED và VERIFIED phải khác nhau. Một task kỹ thuật có thể chạy xong nhưng chưa được Finance hoặc process owner xác nhận.

### 8.1. RAG

- **Green:** đúng kế hoạch, dependency sẵn sàng, không có rủi ro vượt ngưỡng.
- **Amber:** có nguy cơ ảnh hưởng deadline hoặc chất lượng nhưng còn phương án giảm thiểu trong cửa sổ cho phép.
- **Red:** không đạt điều kiện, blocker nghiêm trọng, deadline không thể đáp ứng hoặc cần quyết định cấp cao.

RAG cần dựa trên tiêu chí đã thống nhất như thời gian còn lại, độ lệch, chất lượng, mức ảnh hưởng và khả năng phục hồi. Không để lead tự đổi Red thành Green chỉ vì đã có người nhận xử lý.

### 8.2. RAG của cutover tổng thể

Trạng thái tổng không phải phép bình quân màu của các workstream. Một blocker đỏ trong Finance, dữ liệu khách hàng, phân quyền hoặc payment có thể khiến toàn bộ cutover Red dù nhiều workstream khác Green.

## 9. Mẫu báo cáo trạng thái workstream

Mỗi cập nhật nên ngắn nhưng đủ dữ kiện để quyết định:

| Trường | Nội dung |
| --- | --- |
| Report ID | Mã báo cáo và phiên bản |
| Timestamp | Thời điểm cập nhật và múi giờ |
| Workstream/Task | Phạm vi được báo cáo |
| Owner | Người chịu trách nhiệm |
| Status/RAG | Trạng thái hiện tại |
| Planned vs actual | Mốc kế hoạch và thực tế |
| Progress | Sản lượng/khối lượng đã hoàn tất |
| Evidence | Link hoặc ID bằng chứng |
| Blocker/risk | Mô tả, tác động, deadline |
| Next action | Việc tiếp theo, owner và hạn |
| Decision required | Quyết định cần ai đưa ra trước lúc nào |
| Forecast | Dự báo thời điểm hoàn tất và độ tin cậy |

### 9.1. Ví dụ cập nhật tốt

> **WS-DATA / R1 – Red – 22:10 ICT**
>
> Đã nạp các khoản mở và cân tổng trial balance 350/350. Đối chiếu theo customer phát hiện AR-01 và AR-02 bị hoán đổi BP do chuẩn hóa mã A-09/B-09 thành cùng khóa 09. BP-A lệch -30 và BP-B lệch +30 triệu đồng theo quy ước đích trừ nguồn. AR-01 quá hạn đang gán sai khách hàng. R1 giữ nguyên log, hai dòng lỗi đã được đánh dấu. Đề xuất sửa mapping và chạy R2 trong môi trường thử. Ước lượng 40 phút chạy lại và 20 phút xác minh; hoàn tất dự kiến 23:10. Quyết định tiếp tục hay quay lui phải đưa ra trước 22:45. Owner: Data Migration Lead; xác nhận: Finance Lead.

Thông tin này tốt vì nêu rõ kết quả, sai lệch, tác động, bằng chứng, hành động, owner và hạn quyết định. Không chỉ viết “migration 95%, đang xử lý”.

## 10. Mẫu báo cáo tổng hợp cho ban chỉ đạo

Báo cáo steering nên có:

1. **Overall status:** Green/Amber/Red và lý do.
2. **Milestone:** mốc đã đạt, mốc kế tiếp, forecast.
3. **Critical path:** task và dependency đang quyết định thời gian mở.
4. **Data/business validation:** số lượng, giá trị, sai lệch và sign-off.
5. **Technical/integration:** health, interface, queue và trạng thái bên ngoài.
6. **Security/access:** quyền trọng yếu và ngoại lệ.
7. **Risks/issues:** top blocker, tác động và phương án.
8. **Time remaining:** thời gian tới deadline và thời gian cần cho rollback.
9. **Decision required:** nội dung, người quyết định, hạn cuối.
10. **Recommendation:** tiếp tục, giữ, hoãn hoặc rollback; căn cứ và điều kiện.

Không đưa quá nhiều log kỹ thuật vào báo cáo lãnh đạo. Giữ phần chi tiết trong workstream/evidence repository và dẫn link hoặc ID để truy xuất.

## 11. Nhịp điều phối và cuộc họp trong cutover

### 11.1. Trước cửa sổ cutover

- Daily readiness review để xác nhận task, dependency, owner và risk.
- Rehearsal review để kiểm tra duration thực tế và runbook.
- Go/no-go readiness meeting để xem bằng chứng trước ngày cutover.
- Chốt contact tree, war-room channel và lịch trực.

### 11.2. Trong cửa sổ cutover

Nhịp tham khảo:

- Workstream cập nhật khi bắt đầu, hoàn thành, gặp blocker hoặc có thay đổi forecast.
- Core command team họp ngắn theo mốc hoặc mỗi 15–30 phút tùy mức biến động.
- Blocker trọng yếu được báo ngay, không chờ tới kỳ status tiếp theo.
- Scribe ghi quyết định và action ngay trong cuộc họp.
- Communications lead chỉ phát thông báo theo mốc đã duyệt.

Nhịp 15–30 phút là ví dụ; phải phù hợp với tốc độ cutover và độ nghiêm trọng.

### 11.3. Cấu trúc cuộc họp 10 phút

1. Overall status và thời gian còn lại.
2. Milestone vừa hoàn tất, bằng chứng.
3. Workstream Amber/Red và blocker.
4. Dependency cần giải phóng.
5. Quyết định cần đưa ra ngay.
6. Action, owner và deadline.
7. Xác nhận thời điểm cập nhật tiếp theo.

Không biến war room thành buổi thảo luận dài về nguyên nhân kỹ thuật chưa có dữ kiện. Chuyển điều tra sâu sang breakout room, giữ một owner báo lại kết quả và thời hạn.

## 12. Quản lý action, issue, risk và decision log

### 12.1. Action log

Ghi task cần làm, owner, due time, status, dependency và evidence. Một action không có owner hoặc hạn hoàn thành sẽ khó điều phối.

### 12.2. Issue log

Ghi vấn đề đã xảy ra, tác động, severity, workaround, owner và trạng thái xử lý. Không trộn issue thực tế với risk chưa xảy ra.

### 12.3. Risk log

Ghi khả năng xảy ra, mức tác động, trigger, mitigation, contingency và risk owner. Ví dụ “R2 có thể không hoàn tất trước hạn quyết định 22:45” là risk có trigger theo tiến độ.

### 12.4. Decision log

Ghi:

- Decision ID.
- Nội dung cần quyết định.
- Bằng chứng và phương án.
- Người đề xuất và người quyết định.
- Timestamp.
- Quyết định/điều kiện.
- Người thực hiện.
- Link tới biên bản và dữ liệu liên quan.

### 12.5. Không xóa lịch sử

Khi một status hoặc quyết định thay đổi, giữ lịch sử trước/sau và lý do. Không sửa ngược timestamp hoặc xóa báo cáo lỗi để dashboard trông tốt hơn.

## 13. Điều phối chất lượng dữ liệu trong phòng chỉ huy

Data migration thường là workstream có nhiều phụ thuộc và rủi ro. Báo cáo phải nhìn cả tổng thể lẫn chi tiết đối tượng.

### 13.1. Các lớp đối chiếu

- **Completeness:** số lượng đối tượng nguồn/đích và số bị từ chối.
- **Uniqueness:** mỗi khóa nguồn có đúng một đối tượng đích theo quy tắc.
- **Mapping:** khóa nguồn nối đúng khóa đích và đúng đối tượng nghiệp vụ.
- **Value:** số tiền, số lượng, giá trị gốc và giá trị quy đổi.
- **Status:** trạng thái mở/đóng, overdue, blocked, paid hoặc cleared.
- **Relationship:** liên kết header/line, customer/vendor, warehouse/bin và tài khoản.
- **Control total:** tổng theo pháp nhân, đối tác, tài khoản, currency và loại dữ liệu.

Tổng sổ cái cân không chứng minh mapping chi tiết đúng. Sai khách hàng có thể làm AR tổng vẫn đúng nhưng aging, collection và người chịu trách nhiệm bị sai.

### 13.2. Báo cáo ngoại lệ

Mỗi exception nên có source key, target key, loại lỗi, expected/actual, amount/quantity, owner, quyết định và trạng thái. Không chỉ báo “có hai dòng sai”; cần nêu hai dòng nào, sai ra sao và ảnh hưởng gì.

## 14. Các decision gate của cutover

Một số gate thường gặp:

| Gate | Điều kiện cần xem | Người xác nhận |
| --- | --- | --- |
| Source freeze | Giao dịch/job/interface đã dừng, snapshot hợp lệ | Cutover manager và system owner |
| Migration complete | Các batch hoàn tất, log và exception có kiểm soát | Data migration lead |
| Reconciliation passed | Tổng và chi tiết theo đối tượng khớp | Finance/warehouse/process owner |
| Technical ready | Database, app, network, integration health đạt | Technical/application lead |
| Access ready | User/role/SoD đúng và được phê duyệt | Security/IAM và manager |
| Business ready | Quy trình trọng yếu và key user sẵn sàng | Process owner |
| Go/no-go | Bằng chứng và risk được tổng hợp | Sponsor/steering theo governance |
| Open operations | Runbook, support rota và giám sát sẵn sàng | Service/operations owner |

Không thay thế sign-off nghiệp vụ bằng xác nhận của đội kỹ thuật hoặc ngược lại.

## 15. Tính thời điểm quyết định cuối và cửa sổ rollback

Phòng chỉ huy phải tính ngược từ deadline vận hành.

### 15.1. Công thức

\[
T_{decision\ deadline}=T_{service\ deadline}-
(T_{rollback}+T_{verification}+T_{reserve})
\]

Trong đó:

- Thời điểm phục vụ: thời điểm muộn nhất phải có dịch vụ phục hồi/mở theo kế hoạch.
- Thời gian rollback: thời gian thực hiện quay lui hoặc khôi phục.
- Thời gian xác minh: thời gian kiểm chứng sau quay lui.
- Dự phòng: khoảng thời gian dành cho sự cố phát sinh.

Đây là hạn ra quyết định, không phải thời điểm bắt đầu nghĩ về rollback. Phải theo dõi forecast và quyết định trước khi vượt qua hạn này.

### 15.2. Quy tắc điều phối

- Chốt trước ai có quyền ra quyết định cuối.
- Tính thời gian còn lại định kỳ.
- Nếu forecast vượt cửa sổ cho phép, chuyển trạng thái Red và escalate ngay.
- Không chờ một phương án tiếp tục hoàn tất nếu việc chờ làm mất khả năng quay lui an toàn.
- Khi rollback được quyết định, dừng các hoạt động có thể làm phức tạp việc khôi phục và kích hoạt runbook.

## 16. Quy trình go/no-go và rollback

### 16.1. Go

Chỉ đề xuất Go khi:

- Task đường găng đã Verified.
- Số dư và dữ liệu chi tiết đạt ngưỡng được phê duyệt.
- Phân quyền và kiểm soát truy cập đạt.
- Kết nối và giao dịch tích hợp được xác nhận.
- Backup/restore và khả năng phục hồi được xác nhận.
- Key user, service desk và ca trực sẵn sàng.
- Không còn blocker vượt ngưỡng chấp nhận.
- Người có thẩm quyền ký quyết định.

### 16.2. No-go/hold

Dùng khi còn khả năng khắc phục trong cửa sổ nhưng chưa đủ điều kiện mở. Phải ghi rõ thời hạn xem xét lại, owner và điểm không thể vượt qua.

### 16.3. Rollback

Kích hoạt khi:

- Dữ liệu trọng yếu không đạt và không thể xác minh kịp.
- Không còn đủ thời gian quay lui an toàn.
- Sự cố kỹ thuật hoặc bảo mật khiến vận hành không an toàn.
- Không có business sign-off bắt buộc.
- Tích hợp có nguy cơ gây giao dịch sai hoặc lặp không kiểm soát.

Rollback phải có thứ tự, người thực hiện, kiểm tra sau khôi phục và truyền thông cho người dùng. Không chỉ tắt ERP mới; phải xác định nguồn nào trở lại là system of record và cách xử lý giao dịch phát sinh trong cửa sổ cutover.

## 17. Kênh báo cáo và thông điệp cho từng đối tượng

Các nhóm cần thông tin khác nhau:

| Đối tượng | Nội dung cần nhận | Kênh/hình thức |
| --- | --- | --- |
| Steering/sponsor | Overall RAG, milestone, risk, decision cần ký | Executive status report và decision meeting |
| Workstream leads | Task, dependency, blocker, deadline | Dashboard và command bridge |
| Key user | Thời điểm dừng/mở, quy trình, workaround được duyệt | Key-user channel/briefing |
| End user | Hệ thống nào được dùng, thời gian, hướng dẫn và nơi hỗ trợ | Thông báo chính thức |
| Vendor/partner | Lỗi, log, ticket, SLA và hành động yêu cầu | Support portal/bridge theo hợp đồng |
| Finance/warehouse owner | Đối chiếu, sai lệch, phạm vi ký | Reconciliation pack và sign-off record |
| Operations/service desk | Runbook, known issue, rota, escalation | Handover pack và operational channel |

Không gửi thông tin nhạy cảm hoặc log có dữ liệu cá nhân vào kênh rộng. Link tới kho bằng chứng có kiểm soát quyền.

## 18. Mẫu báo cáo cập nhật nhanh

Một status message có thể dùng cấu trúc:

~~~text
[CUTOVER STATUS]
Timestamp / Timezone:
Workstream / Task ID:
Owner:
Status / RAG:
Planned finish:
Forecast finish:
Completed output:
Evidence ID / link:
Blocker / impact:
Next action / owner / due:
Decision required / approver / deadline:
Rollback time remaining:
Next update:
~~~

### 18.1. Mẫu báo cáo tổng thể

~~~text
[COMMAND CENTER SUMMARY]
Overall RAG:
Current phase:
Last verified milestone:
Critical path:
Data / business validation:
Technical / integration:
Security / access:
Top blockers:
Time to service deadline:
Rollback window / decision deadline:
Recommendation:
Decision owner:
Next checkpoint:
~~~

Mẫu chỉ có giá trị khi các trường được điền bằng số liệu và link bằng chứng. Không dùng phần trăm tiến độ cảm tính thay cho kết quả có thể kiểm tra.

## 19. Nhật ký kỹ thuật, quyết định và xác nhận nghiệp vụ

Ba loại hồ sơ này có mục đích khác nhau:

### 19.1. Technical run log

Ghi lệnh/job/batch, thời điểm bắt đầu/kết thúc, môi trường, phiên bản, số dòng đọc/ghi/reject, return code, lỗi và người chạy. Đây là bằng chứng hệ thống đã thực hiện gì.

### 19.2. Decision log

Ghi ai có thẩm quyền đã chọn phương án nào, lúc nào, dựa trên dữ kiện gì và điều kiện đi kèm. Đây là bằng chứng quản trị.

### 19.3. Business sign-off

Ghi người có trách nhiệm nghiệp vụ xác nhận phạm vi dữ liệu/quy trình nào, control total nào, ngoại lệ nào còn lại và chấp nhận hay từ chối. Đây là bằng chứng nghiệp vụ.

Không dùng log job thành công thay cho chữ ký Finance; cũng không dùng biên bản họp chung thay cho chi tiết log chạy migration.

## 20. Điều phối R1/R2 và quản lý chạy lại

Khi một lượt migration phát hiện lỗi:

1. Giữ nguyên log và bằng chứng của lượt chạy.
2. Đánh dấu rõ bản ghi sai và phạm vi bị ảnh hưởng.
3. Phân tích nguyên nhân gốc và phạm vi tác động.
4. Quyết định reset hoặc đảo hợp lệ trong môi trường thử.
5. Sửa mapping/logic theo change control.
6. Chạy lại bằng cùng bộ đầu vào có định danh.
7. Xác minh không nạp chồng hoặc tạo duplicate.
8. Đối chiếu chi tiết và tổng thể.
9. Lưu riêng kết quả từng lượt và người xác nhận.

Không xóa log R1 để chỉ giữ kết quả R2. Không chạy lại đè lên dữ liệu cũ khi chưa biết công cụ có idempotent hay không. Mỗi phương án/tool migration cần có nhật ký và quy trình reset riêng.

## 21. Bài học từ diễn tập CD-09: dữ liệu và mapping

### 21.1. Phạm vi diễn tập

Công ty **CT09** dùng VND. Giờ Việt Nam, chốt nguồn lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các số tiền trong bảng dưới đây tính bằng **triệu đồng**.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 21.2. Đối chiếu bảng cân đối thử

Bảng cân đối thử có:

| Bên Nợ | Triệu đồng | Bên Có | Triệu đồng |
| --- | ---: | --- | ---: |
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền | 40 |  |  |
| **Tổng Nợ** | **350** | **Tổng Có** | **350** |

Dòng tài sản FA-01 có giá trị còn lại **90 triệu đồng** = nguyên giá 120 trừ hao mòn lũy kế 30. Không ghi thêm 90 vào sổ cái vì bảng cân đối thử đã thể hiện nguyên giá và hao mòn riêng. Nếu nạp khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

Điều phối viên cần yêu cầu Finance xác nhận cả số dư theo đối tượng lẫn tổng Nợ/Có. Tổng 350 cân không đủ để chứng minh AR-01 và AR-02 được gán đúng khách.

### 21.3. Lỗi ở lượt R1

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách **A-09** và **B-09** thành cùng khóa **09**. Bảng ánh xạ được sửa tay nhưng ghép nhầm:

- AR-01 sang BP-B.
- AR-02 sang BP-A.

Vẫn có hai khoản phải thu, tổng 130 và sổ cái cân. Tuy nhiên, chênh lệch theo quy ước **đích trừ nguồn** là:

| Khóa đích | Số dư đích | Số dư nguồn đúng | Chênh lệch |
| --- | ---: | ---: | ---: |
| BP-A | 50 | 80 | **-30** |
| BP-B | 80 | 50 | **+30** |

Khoản quá hạn thuộc AR-01 đang bị gán sai khách hàng. Đây là lỗi dữ liệu nghiệp vụ dù control total tổng hợp vẫn cân. Không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử.

### 21.4. Điều phối xử lý R1 và chuẩn bị R2

Phòng chỉ huy cần:

1. Giữ nguyên nhật ký R1.
2. Đánh dấu hai dòng sai và ghi rõ source key/target key.
3. Không cho phép ký xác nhận nghiệp vụ R1.
4. Sửa bảng ánh xạ để A-09 và B-09 có khóa riêng, không rút về cùng mã 09.
5. Dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử trước lượt R2.
6. Chạy lại cùng đầu vào R2.
7. Kiểm tra mỗi source key có đúng một dòng đích.
8. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Không nạp chồng hai khoản mới lên kết quả R1. Không xóa lịch sử R1. Hai phương án migration có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

### 21.5. Nhánh thử riêng về dữ liệu bắt buộc

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra:

- Đối tượng bị từ chối có được ghi nhận rõ trong log?
- Thông báo có nêu đúng trường thiếu và source key?
- Có thể tải lại đối tượng sau khi sửa dữ liệu không?
- Thứ tự tải lại có bảo đảm quan hệ phụ thuộc?
- Chạy lại có tạo đúng một đối tượng hay không?

Đây là nhánh thử riêng, không cộng kết quả vào lượt R1/R2 chính.

### 21.6. Nhánh thử thu tiền trên bản sao sau R2

Trong bản sao sau R2, thử thu **20 triệu đồng** cho khoản AR-01:

- AR-01/BP-A ban đầu là 80 triệu đồng; sau thu còn **60 triệu đồng**.
- AR-02/BP-B giữ nguyên **50 triệu đồng**.
- Tiền gửi tăng từ **40 triệu đồng lên 60 triệu đồng**.
- Đối chiếu receipt với đúng khách hàng và khoản phải thu AR-01.
- Kiểm tra số dư sau thu và nhật ký giao dịch.

Đây là giao dịch thử trong bản sao sau R2, không thuộc ảnh chốt nguồn lúc 20:00 và không cộng vào biên bản số dư tại thời điểm chốt. Phòng chỉ huy phải giữ rõ ranh giới giữa số liệu cutover và giao dịch kiểm thử phát sinh sau đó.

## 22. Đồng hồ diễn tập và quyết định rollback

### 22.1. Timeline CD-09

| Giờ Việt Nam | Mốc và bằng chứng |
| --- | --- |
| **20:00–20:30** | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi |
| **20:30–21:40** | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử |
| **21:40–22:10** | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi |
| **22:10** | Ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng lại mất 20 phút |
| **23:10** | Thời điểm dự kiến xác nhận R2 nếu tiếp tục theo ước lượng tại 22:10 |
| **00:00 ngày 01/10** | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

### 22.2. Tính hạn quyết định cuối

Quay lui cần:

- 45 phút khôi phục.
- 15 phút xác minh.
- 15 phút dự phòng.

Tổng cửa sổ cần giữ:

\[
45+15+15=75\ \text{phút}
\]

Hạn quyết định cuối:

\[
00{:}00-75\ \text{phút}=\mathbf{22{:}45}
\]

Nếu tiếp tục theo ước lượng tại 22:10:

\[
22{:}10+40+20=\mathbf{23{:}10}
\]

R2 chỉ được xác nhận lúc 23:10, muộn hơn hạn quyết định cuối 22:45. Vì vậy, tại 22:10, phòng chỉ huy phải ghi nhận forecast 23:10 và yêu cầu quyết định trước 22:45. Không đợi đến 23:10 mới xem xét rollback.

### 22.3. Quyết định trong lần diễn tập này

Ở mốc quyết định:

- Trưởng vận hành báo không còn đủ cửa sổ dự phòng nếu tiếp tục.
- Chủ nghiệp vụ không ký số liệu R1.
- Ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại **22:45**.

Phòng chỉ huy phải ghi quyết định, người phê duyệt, thời điểm và lệnh kích hoạt rollback. Không tiếp tục migration chỉ vì đội kỹ thuật tin rằng có thể hoàn tất; điều kiện nghiệp vụ và thời gian phục hồi đều phải được đáp ứng.

## 23. Lần diễn tập tiếp theo và đơn ngoại tuyến OFF-09

Trong lần diễn tập độc lập tiếp theo:

- R2 đúng khóa.
- Thử giao dịch hoàn tất trước **22:35**.
- Chỉ được phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận.
- Đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55** phải được nhập đúng một lần trên hệ thống được chọn, sau khi mở giao dịch.
- Không cộng OFF-09 vào ảnh chốt nguồn lúc **20:00**.

### 23.1. Cách điều phối OFF-09

1. Ghi nhận OFF-09 trong danh sách giao dịch ngoại tuyến, gồm thời điểm, nguồn, người lập và bằng chứng.
2. Xác định hệ thống được chọn làm system of record sau quyết định mở.
3. Kiểm tra OFF-09 chưa được nhập ở hệ thống còn lại.
4. Dùng khóa nghiệp vụ để nhập đúng một lần.
5. Đối chiếu kết quả và tham chiếu chứng từ đích.
6. Ghi rõ giao dịch phát sinh trong cửa sổ cutover, không sửa ngược ảnh chốt 20:00.

Nếu nhập ở cả legacy và ERP mới, có nguy cơ tạo giao dịch trùng. Phòng chỉ huy phải chỉ định một hệ thống nhận giao dịch và thông báo cho người liên quan.

## 24. Kênh báo cáo trong diễn tập CD-09

Với tình huống CD-09, nên tổ chức:

- **Dashboard cutover:** timeline, trạng thái từng workstream, R1/R2, forecast và thời gian còn lại tới 22:45.
- **Command bridge:** cutover manager, data lead, Finance, Operations và PMO/scribe.
- **Data exception register:** AR-01/AR-02, khóa khách, BP đích, expected/actual và trạng thái sửa.
- **Decision log:** tiếp tục/hold/rollback, người quyết định, thời điểm và lý do.
- **Finance sign-off pack:** bảng cân đối thử, AR/AP, tài sản, tiền và đối chiếu chi tiết.
- **Operations log:** thời điểm khóa nguồn, dừng job/interface, backup/restore và trạng thái mở lại.
- **Communications channel:** thông báo trạng thái cho key user và người dùng, không gửi log nhạy cảm.

### 24.1. Ví dụ báo cáo ở 22:10

> **CD-09 / COMMAND STATUS – 22:10 ICT**
>
> Overall: RED / decision required. Source freeze và load theo timeline đã hoàn thành. R1 có trial balance 350/350 nhưng AR-01 và AR-02 bị hoán đổi BP do A-09/B-09 cùng chuẩn hóa thành 09. Chênh lệch target-minus-source: BP-A -30, BP-B +30 triệu đồng. Khoản AR-01 quá hạn đang ở sai khách hàng; Finance chưa ký R1. R2 dự kiến cần 40 phút chạy và 20 phút xác minh, forecast 23:10. Hạn quyết định cuối 22:45 do rollback cần 45 phút khôi phục +15 phút xác minh +15 phút dự phòng. Data lead giữ log R1 và chuẩn bị phương án sửa; Operations lead xác nhận cửa sổ rollback; Steering phải quyết định trước 22:45.

### 24.2. Ví dụ decision log

| Trường | Nội dung |
| --- | --- |
| Decision ID | CD09-DEC-ROLLBACK |
| Thời điểm | Trước hoặc tại 22:45 ICT |
| Bằng chứng | R1 mapping sai, Finance chưa ký, R2 forecast 23:10 |
| Phương án | Tiếp tục R2 hoặc hoãn và rollback |
| Đánh giá | Tiếp tục làm mất cửa sổ dự phòng 75 phút |
| Quyết định | Hoãn và bắt đầu khôi phục |
| Người quyết định | Ban chỉ đạo |
| Người thực hiện | Operations/Cutover lead |
| Hồ sơ | Decision log, R1 report, timeline, rollback verification |

## 25. Bàn giao và lưu bằng chứng

Trước khi đóng phòng chỉ huy, cần hoàn tất:

- Mã lượt chạy, môi trường, thời điểm và phiên bản công cụ.
- Snapshot/chốt nguồn và xác nhận backup/restore.
- Log từng batch, số lượng đọc/nạp/từ chối.
- Khóa sai và khóa đúng, bảng mapping trước/sau.
- Báo cáo chênh lệch trước và sau.
- Người thực hiện và người kiểm tra.
- Quyết định tiếp tục, hoãn hoặc rollback.
- Business sign-off theo từng miền.
- Danh sách giao dịch ngoại tuyến và giao dịch cần nhập bù.
- Trạng thái tác vụ nền, interface và số dư sau khi mở lại.
- Danh sách action còn mở, owner và hạn xử lý.

Trong CD-09:

- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký số lượng và giá trị.
- Trưởng vận hành xác nhận thời gian và khả năng phục hồi.
- Ban chỉ đạo ký quyết định cuối.
- Theo dõi đơn OFF-09, tác vụ nền, giao diện và số dư sau khi mở lại.

Phân biệt biên bản quyết định của dự án với nhật ký kỹ thuật và xác nhận nghiệp vụ. Không thay chữ ký của người chịu trách nhiệm bằng dòng chat “OK”.

## 26. Rủi ro thường gặp khi điều phối và báo cáo

| Rủi ro | Hệ quả | Kiểm soát |
| --- | --- | --- |
| Nhiều kênh có trạng thái khác nhau | Ban chỉ đạo nhận thông tin mâu thuẫn | Một dashboard chuẩn, owner cập nhật |
| Báo cáo chỉ có phần trăm | Không biết dữ liệu nào đã kiểm tra | Báo số lượng, giá trị, exception và evidence |
| Tổng trial balance cân được coi là đủ | Sai mapping theo khách/vendor bị bỏ sót | Reconciliation theo đối tượng |
| Không có người quyết định | Trễ go/no-go/rollback | Decision owner và deadline từ trước |
| Không tính cửa sổ rollback | Mất khả năng quay lui an toàn | Tính decision deadline và cập nhật forecast |
| R1 bị xóa khi chạy R2 | Mất bằng chứng và không truy vết được | Giữ run log và đánh dấu dòng sai |
| Rerun không reset đúng | Nạp chồng/duplicate | Reset hoặc reverse hợp lệ theo tool |
| Chat bị dùng làm phê duyệt | Thiếu audit và thẩm quyền | Decision log và sign-off chính thức |
| Key user nhận thông tin quá muộn | Người dùng tiếp tục thao tác sai | Kênh broadcast và briefing theo mốc |
| OFF-09 nhập hai hệ thống | Giao dịch ngoại tuyến bị trùng | Chọn một system of record và idempotency key |
| Không có handover | Vận hành không biết trạng thái sau cutover | Handover pack và support owner |

## 27. Bộ chỉ số điều phối phòng chỉ huy

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Milestone adherence | Tỷ lệ milestone đạt đúng giờ | Mức tuân thủ kế hoạch |
| Critical task variance | Chênh lệch planned/actual của task đường găng | Nguy cơ trễ mở hệ thống |
| Blocker aging | Thời gian blocker chưa giải quyết | Khả năng điều phối/escalation |
| Status freshness | Tuổi của lần cập nhật trạng thái gần nhất | Độ tin cậy dashboard |
| Decision lead time | Thời gian từ lúc yêu cầu đến quyết định | Khả năng ra quyết định |
| Evidence completeness | Tỷ lệ task có đủ evidence | Khả năng kiểm chứng |
| Reconciliation pass rate | Tỷ lệ đối tượng/giá trị đạt đối chiếu | Chất lượng dữ liệu |
| Rollback reserve | Thời gian còn lại so với cửa sổ rollback | Khả năng quay lui |
| Open action count | Số action chưa đóng theo mức độ | Khối lượng còn lại |
| Sign-off coverage | Tỷ lệ miền nghiệp vụ đã ký | Mức sẵn sàng vận hành |

Không tối ưu một metric riêng lẻ. Ví dụ tăng tỷ lệ task Done bằng cách giảm tiêu chí xác minh sẽ làm giảm chất lượng cutover.

## 28. Checklist nghiệm thu phòng chỉ huy và kênh báo cáo

- [ ] Cutover command center có charter, lead, contact tree và người dự phòng.
- [ ] Vai trò workstream, business approver, technical owner và decision owner được xác định.
- [ ] Workstream bao phủ source freeze, migration, finance, inventory, technical, integration, security, business và support.
- [ ] Task có ID, owner, deadline, dependency, expected output và evidence.
- [ ] Dashboard là nguồn trạng thái chuẩn và có owner quản trị.
- [ ] Status, RAG và định nghĩa Completed/Verified được thống nhất.
- [ ] Kênh bridge, status, incident, decision, evidence và broadcast được phân định.
- [ ] Mẫu báo cáo có timestamp, owner, status, forecast, blocker và next action.
- [ ] Nhịp họp và quy tắc escalation được thông báo.
- [ ] Action, issue, risk và decision log được duy trì riêng.
- [ ] Data reconciliation có kiểm tra theo đối tượng, không chỉ tổng.
- [ ] Cổng sign-off Finance, Warehouse, Security, Integration và Business có người ký.
- [ ] Công thức decision deadline và cửa sổ rollback đã được diễn tập.
- [ ] Quyền go/no-go/rollback và hạn quyết định cuối được xác định.
- [ ] Technical log, decision log và business sign-off được lưu riêng.
- [ ] Quy trình giữ R1, reset/reverse và chạy R2 được định nghĩa.
- [ ] Kênh thông báo người dùng và key user có nội dung được phê duyệt.
- [ ] Giao dịch ngoại tuyến có system of record và quy tắc nhập một lần.
- [ ] Handover pack có trạng thái hệ thống, action còn mở, owner và escalation.
- [ ] Ban chỉ đạo, trưởng tài chính, trưởng kho và trưởng vận hành ký đúng phạm vi.

## 29. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| Cutover command center | Phòng chỉ huy điều phối chuyển đổi |
| War room | Kênh/phòng phối hợp tập trung trong thời gian sự kiện |
| Workstream | Nhóm công việc theo phạm vi chuyên môn |
| RAG | Red/Amber/Green – trạng thái rủi ro/tiến độ |
| Critical path | Chuỗi task quyết định thời điểm hoàn tất |
| Dependency | Công việc hoặc điều kiện tiên quyết |
| Decision gate | Cổng quyết định dựa trên điều kiện và bằng chứng |
| Go/no-go | Quyết định mở hay chưa mở hệ thống |
| Rollback | Quay lui về trạng thái/hệ thống đã chọn |
| Reconciliation | Đối chiếu số lượng, giá trị, khóa và trạng thái |
| Action log | Nhật ký việc cần làm |
| Decision log | Nhật ký quyết định |
| Business sign-off | Xác nhận chính thức của chủ sở hữu nghiệp vụ |
| OFF-09 | Mã đơn ngoại tuyến trong diễn tập CD-09 |

**Kết quả mong đợi:** Phòng chỉ huy cutover và các kênh báo cáo được tổ chức tốt giúp đội dự án có cùng một bức tranh trạng thái, nhận diện sai lệch trước khi vượt cửa sổ an toàn và đưa ra quyết định có bằng chứng. Khi task, owner, status, RAG, decision deadline, log kỹ thuật và business sign-off được quản lý nhất quán, việc chuyển đổi ERP có thể được điều phối minh bạch, kiểm chứng được và bàn giao có trách nhiệm.
