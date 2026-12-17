# Kế hoạch mốc khảo sát, thiết kế, build, test và cutover

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế lộ trình triển khai ERP từ **khảo sát hiện trạng → thiết kế giải pháp → build/cấu hình → kiểm thử → cutover → hỗ trợ sau go-live** với mốc, đầu ra và người chấp nhận rõ ràng.
2. Phân biệt **hoạt động**, **mốc (milestone)**, **cổng quyết định (stage gate)** và **đường cơ sở tiến độ (schedule baseline)**.
3. Xác định quan hệ phụ thuộc của yêu cầu nghiệp vụ, fit-gap, tích hợp, phân quyền, dữ liệu, SIT/UAT, đào tạo và quyết định go/no-go.
4. Lập lịch mẫu theo tuần, có điểm kiểm tra chất lượng, nguồn lực, buffer và phương án xử lý khi một công việc trên đường găng bị trễ.
5. Xây dựng bảng kiểm cutover, tiêu chí sẵn sàng và cơ chế theo dõi chuyển sang vận hành mà không đánh đồng ngày cài đặt với ngày triển khai thành công.

Trong module **ERP_IMPLEMENTATION**, kế hoạch không chỉ xác định ngày phần mềm được cài hoặc bàn giao. Dự án triển khai ERP tổ chức cả quá trình lựa chọn giải pháp, khảo sát chênh lệch, nghiệm thu và hỗ trợ vận hành; gắn với **tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống**. Vì vậy, một mốc đúng nghĩa phải được gắn với **kết quả kiểm chứng được** và **người có quyền chấp nhận**, không chỉ một ngày trên biểu đồ Gantt.

## 1. Phân biệt công việc, mốc, cổng quyết định và baseline

| Khái niệm | Ý nghĩa | Ví dụ trong triển khai ERP |
|---|---|---|
| **Công việc (activity/task)** | Hoạt động cần thời gian, người và đầu vào để hoàn thành. | Phỏng vấn kế toán, chuẩn hóa mã vật tư, cấu hình workflow duyệt PO, chạy SIT. |
| **Đầu ra (deliverable)** | Tài liệu, cấu hình, dữ liệu hoặc kết quả có thể kiểm tra. | Sơ đồ as-is đã rà soát, thiết kế to-be, ma trận quyền, báo cáo migration, biên bản UAT. |
| **Mốc (milestone)** | Điểm thời gian đánh dấu hoàn thành một kết quả quan trọng; bản thân mốc thường có thời lượng bằng 0. | “Chốt fit-gap”, “SIT hoàn tất”, “Go-live”. |
| **Cổng quyết định (stage gate)** | Điểm kiểm tra tiêu chí, hồ sơ và thẩm quyền trước khi được phép chuyển sang bước rủi ro cao hơn. | Không cho triển khai build diện rộng khi thiết kế trọng yếu chưa được duyệt; không cutover khi đối soát công nợ thất bại. |
| **Schedule baseline** | Lịch chính thức đã phê duyệt để đo chênh lệch tiến độ. | Mốc chốt thiết kế tuần 8, hoàn tất SIT tuần 18, go-live tuần 24. |
| **Dự phòng tiến độ (schedule buffer)** | Thời gian có chủ đích để hấp thụ biến động được phân tích. | Khoảng bảo vệ trước cửa sổ go-live, thời lượng cho sửa lỗi và chạy lại migration. |

**Mốc khác với công việc:** “Chạy UAT 3 tuần” là hoạt động; “UAT được process owner chấp nhận với lỗi tồn đọng trong ngưỡng duyệt” là một mốc có điều kiện đạt. Đánh dấu 100% thời lượng thực hiện không có nghĩa đầu ra đạt tiêu chí.

**Mốc khác với cổng:** một báo cáo SIT có thể được lập đúng ngày nhưng vẫn ghi lỗi nghiêm trọng chưa xử lý. Cổng trước UAT cần xem cả **chất lượng, dữ liệu, môi trường và phạm vi kiểm thử** để quyết định có được chuyển bước hay không.

### 1.1. Các tài liệu nền cần có trước khi chốt lịch

- **Project charter và phạm vi:** mục tiêu, pháp nhân/chi nhánh/phân hệ, ưu tiên, ngân sách, nhà bảo trợ, thẩm quyền và mô hình triển khai theo đợt.
- **WBS và danh sách deliverable:** phân rã công việc ở mức có owner, đầu ra, công sức và phụ thuộc.
- **SOW/hợp đồng đối tác:** phần việc của doanh nghiệp và nhà cung cấp, thời gian phản hồi, số vòng hỗ trợ, điều kiện nghiệm thu, quy trình change request.
- **Bản đồ quy trình và requirement backlog:** ai sở hữu từng luồng nghiệp vụ, gap nào phải được quyết định trước thiết kế/build.
- **Danh mục giao diện, dữ liệu và phân quyền:** hệ thống nguồn/đích, data owner, mapping, phương án tích hợp, role và kiểm soát xung đột nhiệm vụ.
- **Lịch vận hành của doanh nghiệp:** kỳ đóng sổ, kiểm kê, mùa cao điểm, nghỉ lễ, thời điểm ngừng hệ thống và mức sẵn sàng của key user.

Chốt lịch chỉ từ đề xuất của đối tác mà chưa xác nhận **khả năng huy động nhân sự nghiệp vụ và dữ liệu** thường tạo ra một baseline không thực tế.

## 2. Các chặng chính của kế hoạch

### 2.1. Khảo sát (discovery/as-is) và xác nhận nhu cầu

**Mục tiêu:** hiểu cách doanh nghiệp đang vận hành và các kết quả nghiệp vụ cần đạt, không chỉ liệt kê màn hình phần mềm cũ.

Công việc gồm phỏng vấn, walkthrough liên phòng ban, phân tích tài liệu hiện trạng, thống kê giao dịch/ngoại lệ, lập sơ đồ as-is, xác nhận đầu mối process owner, key user, data owner và IT. Đồng thời xác định ranh giới các pháp nhân/kho, nguồn dữ liệu, tích hợp hiện hữu, vấn đề phân quyền và mục tiêu đo được.

**Đầu ra cần có:** sơ đồ quy trình và điểm bàn giao đã được chủ nghiệp vụ rà soát; requirement backlog có độ ưu tiên và tiêu chí chấp nhận sơ bộ; danh mục dữ liệu, hệ thống và vấn đề mở; phạm vi khảo sát và các giới hạn bằng chứng.

**Cổng khảo sát:** Process owner xác nhận as-is đúng trong phạm vi đã khảo sát. Các điểm chưa xác minh quan trọng phải có issue, owner, hạn và ảnh hưởng; không ký “đầy đủ” khi còn mâu thuẫn có thể thay đổi thiết kế.

### 2.2. Thiết kế (fit-gap/to-be/solution design)

**Mục tiêu:** quyết định quy trình đích, cách dùng chức năng chuẩn và xử lý từng gap. Một gap có thể được giải quyết bằng thay quy trình, cấu hình, làm sạch dữ liệu, tích hợp, phần mở rộng hoặc thay đổi phạm vi được phê duyệt.

Đầu ra thường gồm:

| Thiết kế | Nội dung cần chốt trước build |
|---|---|
| **Quy trình to-be** | Vai trò, trình tự, bước duyệt, ngoại lệ, chứng từ và điểm kiểm soát. |
| **Fit-gap decision log** | Yêu cầu, mức ưu tiên, phương án, lý do, tác động, người phê duyệt, tiêu chí đóng. |
| **Thiết kế chức năng/cấu hình** | Quy tắc workflow, tham số, biểu mẫu, báo cáo, kế toán và kho. |
| **Thiết kế tích hợp** | Interface inventory, nguồn/đích, chiều dữ liệu, API, mã giao dịch, xử lý lỗi và gửi lại. |
| **Thiết kế dữ liệu** | Nguồn chuẩn, làm sạch, mapping, số kỳ lịch sử cần chuyển, đối soát và thời điểm chốt. |
| **Thiết kế phân quyền** | Vai trò, tài khoản, người duyệt, segregation of duties (SoD), quyền nhạy cảm và kiểm tra. |
| **Chiến lược kiểm thử và cutover sơ bộ** | Luồng end-to-end, môi trường, dữ liệu thử, tiêu chí SIT/UAT, bước nạp cuối, rollback. |

**Cổng thiết kế:** Chủ quy trình duyệt nghiệp vụ; data owner duyệt định nghĩa và quy tắc dữ liệu; IT duyệt thiết kế kỹ thuật trong thẩm quyền; sponsor/hội đồng thay đổi duyệt các gap làm đổi phạm vi, ngân sách hay mốc. Không để một yêu cầu trọng yếu “để build rồi tính” mà không ghi rủi ro hoặc quyết định.

### 2.3. Build, cấu hình và tích hợp

**Mục tiêu:** hiện thực hóa thiết kế đã chốt trong môi trường có quản lý phiên bản, bao gồm cấu hình ERP, workflow, báo cáo, giao diện tích hợp và công cụ migration.

Hoạt động thường gồm: tạo môi trường, phân quyền phát triển, cấu hình từng luồng, xây interface, viết mapping/ETL, kiểm thử đơn vị, code review (nếu có phát triển), kiểm tra bảo mật và chuẩn bị tài liệu cấu hình. Có thể triển khai theo từng gói công việc thay vì chờ tất cả cùng hoàn tất.

**Đầu ra:** cấu hình có phiên bản, tài liệu và source/bản build được kiểm soát, danh sách unit test pass, interface có thông số và log, tài liệu triển khai, test data và kế hoạch xử lý lỗi.

**Cổng sẵn sàng cho SIT:** gói chức năng thuộc phạm vi SIT được đóng băng ở phiên bản đã xác định, các lỗi chặn kiểm thử đã xử lý, dữ liệu thử và giao diện sẵn sàng. SIT theo đợt có thể bắt đầu với phần **ổn định**, nhưng không được tuyên bố hoàn tất kiểm thử toàn giải pháp khi các thay đổi quan trọng còn chưa vào bản build.

### 2.4. Kiểm thử: unit → SIT → UAT → hồi quy

| Lớp kiểm thử | Mục đích | Người thực hiện/xác nhận chính |
|---|---|---|
| **Unit/configuration test** | Một chức năng, quy tắc hoặc cấu hình làm đúng theo thiết kế. | Đối tác, IT/QA kỹ thuật. |
| **SIT – System Integration Testing** | Luồng dữ liệu và trạng thái đi đúng giữa phân hệ/hệ thống; kiểm tra lỗi, gửi lại, quyền và đối soát. | IT/nhóm tích hợp cùng đối tác; nghiệp vụ tham gia ca quan trọng. |
| **UAT – User Acceptance Testing** | Người dùng thực sự thực hiện được quy trình end-to-end và ngoại lệ theo tiêu chí nghiệp vụ. | Key user thực thi, process owner chấp nhận theo thẩm quyền. |
| **Regression test** | Thay đổi/sửa lỗi không làm hỏng những ca trước đó đã đạt. | QA/IT, key user với các luồng nghiệp vụ bị ảnh hưởng. |
| **Diễn tập cutover** | Thử toàn bộ chuỗi ngừng cũ, nạp dữ liệu, kiểm tra, chuyển kết nối và khôi phục trong cửa sổ thời gian. | PM, IT, data owner, nghiệp vụ, đối tác; sponsor quan sát/duyệt theo phân quyền. |

**Không nên nhập nhằng SIT và UAT:** SIT pass chỉ cho thấy thiết kế tích hợp hoạt động theo phép thử; UAT mới xác nhận người dùng có thể hoàn thành công việc theo tiêu chí chấp nhận. Một ca bán–kho–kế toán cần bằng chứng từ các vai trò liên quan, không thể được ký đầy đủ chỉ bởi bộ phận IT.

**Cổng UAT:** phạm vi ca trọng yếu hoàn tất theo ngưỡng đã duyệt, không còn lỗi chặn go-live chưa được xử lý, các lỗi còn lại có phân loại và quyết định chấp nhận rủi ro, người dùng và tài liệu hướng dẫn sẵn sàng. Không có một tỷ lệ pass cố định đúng với mọi doanh nghiệp.

### 2.5. Cutover và go-live

**Cutover** là chuỗi thao tác được điều phối để chuyển từ hệ thống cũ sang hệ thống mới: chốt giao dịch và dữ liệu, sao lưu, di chuyển số dư và giao dịch mở, đối soát, kích hoạt kết nối sản xuất, kiểm tra nghiệp vụ tối thiểu và quyết định tiếp tục hay quay lui theo kế hoạch.

**Go-live** là thời điểm chính thức mở hệ thống mới cho phạm vi vận hành đã phê duyệt. Không đồng nghĩa cutover chỉ diễn ra trong một ngày hoặc hệ thống đã ổn định ngay sau khi mở. Cần chuẩn bị **hypercare** sau go-live để xử lý sự cố, phân luồng ticket, theo dõi số liệu và chuyển giao sang đội vận hành.

## 3. Lịch mẫu 24 tuần và bốn tuần hypercare

Đây là lịch **giả định để luyện lập kế hoạch**, không phải thời lượng chuẩn của mọi dự án ERP. Giả sử doanh nghiệp triển khai mua hàng, bán hàng, kho và kế toán trong **một đợt**; có đối tác triển khai, IT nội bộ, process owner và key user được phân bổ thời gian. Phạm vi, khả năng làm song song và hạn thực tế phải được xác minh khi triển khai.

| Giai đoạn / công việc | Tuần dự kiến | Mốc/cổng chính | Người sở hữu đầu ra |
|---|---|---|---|
| Khởi động, chốt governance, WBS và kế hoạch nguồn lực | **1–2** | M0 – Project charter và kế hoạch khảo sát được duyệt, cuối tuần 2 | Sponsor, PM |
| Khảo sát hiện trạng và thu thập yêu cầu | **2–4** | Hồ sơ as-is, danh mục dữ liệu/hệ thống, backlog yêu cầu | Process owner, key user, PM |
| Rà soát, xác nhận khảo sát | **5** | **M1 – As-is và yêu cầu được xác nhận**, cuối tuần 5 | Process owner |
| Fit-gap, thiết kế to-be và phương án dữ liệu/tích hợp/quyền | **5–8** | Hồ sơ thiết kế và quyết định gap | Process owner, IT, data owner, đối tác |
| Chốt thiết kế chi tiết, thay đổi lớn | **9** | **M2 – Design baseline được duyệt**, cuối tuần 9 | Process owner, IT, cấp duyệt |
| Build/cấu hình, tích hợp và unit test | **9–15** | **M3 – Gói build sẵn sàng SIT**, cuối tuần 15 | Đối tác, IT |
| Chuẩn bị dữ liệu và chạy migration thử lần 1 | **11–16** | Báo cáo mock migration 1, cuối tuần 16 | Data owner, IT, đối tác |
| SIT các luồng xuyên phòng ban và retest | **16–18** | **M4 – SIT đạt tiêu chí thoát**, cuối tuần 18 | IT, đối tác, QA |
| Migration thử lần 2, đối soát, chuẩn bị dữ liệu UAT | **18–20** | Báo cáo dữ liệu đạt tiêu chí sử dụng cho UAT và cutover | Data owner, key user, IT |
| UAT nghiệp vụ và hồi quy ưu tiên | **19–21** | **M5 – UAT được chấp nhận**, cuối tuần 21 | Process owner, UAT lead |
| Đào tạo người dùng cuối, tài liệu vận hành | **19–22** | Sổ đào tạo, tài liệu và đội hỗ trợ sẵn sàng | Change lead, key user |
| Diễn tập cutover toàn chuỗi, đo thời lượng/rollback | **22** | **M6 – Cutover rehearsal đạt**, cuối tuần 22 | PM, IT, data owner, đối tác |
| Đóng lỗi, kiểm tra readiness và go/no-go | **23** | **M7 – Quyết định go/no-go**, cuối tuần 23 | Sponsor/ban chỉ đạo |
| Thực thi cutover và mở hệ thống sản xuất | **24** | **M8 – Go-live** sau kiểm tra và phê duyệt | PM, IT, nghiệp vụ, đối tác |
| Hypercare và bàn giao vận hành | **25–28** | **M9 – Exit hypercare**, cuối tuần 28 khi đủ tiêu chí | Chủ vận hành, process owner, PM |

**Cách đọc lịch:**

- Các khoảng **chồng lấn không có nghĩa được bỏ cổng**. Fit-gap có thể bắt đầu từ tuần 5 khi một phần khảo sát đã đủ rõ, nhưng thiết kế cuối không được ký trước khi các yêu cầu ảnh hưởng đã được xác nhận.
- Build có thể khởi động với gói thiết kế đã chốt trong tuần 9; mọi phần build chưa chốt phải có kiểm soát thay đổi và không bị coi là đã baseline.
- Mock migration lần 1, lần 2 và UAT có thể có phần chuẩn bị song song. **Dữ liệu cho ca UAT liên quan phải sẵn sàng và đối soát trước khi chạy ca đó**; không được dùng dữ liệu sai để tạo bằng chứng nghiệm thu.
- Diễn tập cutover tuần 22 dựa trên **bản build và dữ liệu gần thực tế**, kịch bản đã được cập nhật sau SIT/UAT, không phải buổi trình diễn không có log thời gian.
- Tuần 23 là **cửa sổ hoàn tất các điều kiện và ra quyết định**, không mặc định là một tuần buffer rảnh. Nếu muốn có buffer riêng phải nêu rõ nó nằm ở đâu, được dùng theo quy tắc nào và ảnh hưởng thế nào đến mốc cam kết.
- Hypercare tuần 25–28 **không bị bỏ** chỉ vì sau go-live chưa ghi nhận lỗi lớn trong ngày đầu.

### 3.1. Dữ liệu là luồng công việc xuyên suốt, không chờ đến cuối

Để tránh xếp “migration” thành một bước cuối tuần 23, cần có kế hoạch riêng:

| Mốc dữ liệu | Mục đích và bằng chứng |
|---|---|
| Trong khảo sát | Data inventory, nguồn tin cậy, người sở hữu, tình trạng mã trùng/thiếu, báo cáo profiling. |
| Khi chốt thiết kế | Mapping nguồn–đích, quy tắc làm sạch, cấu trúc dữ liệu mở, tiêu chí đối soát và người ký. |
| Mock migration 1 | Kiểm tra ETL, phân loại lỗi, kiểm tra số bản ghi, khóa, quan hệ và số dư. |
| Mock migration 2 | Chạy lại với dữ liệu đã cải thiện, đo thời gian, chứng minh kiểm soát và đối soát theo ngưỡng. |
| Diễn tập cutover | Mô phỏng thời điểm chốt, nạp cuối, số dư/chứng từ mở, thời lượng và khả năng quay lui. |
| Cutover thực | Chốt nguồn, nạp đích, log và biên bản ký; chỉ cho sử dụng khi tiêu chí quan trọng đạt. |

**Không chỉ kiểm “nạp đủ số dòng”:** phải đối soát số lượng, tổng giá trị, liên kết lô/kho, trạng thái chứng từ, công nợ theo đối tượng và ngày khóa. Một số dư tổng đúng nhưng gán sai khách hàng hoặc kho vẫn là lỗi trọng yếu.

## 4. Phụ thuộc và đường găng

**Phụ thuộc** là điều kiện một công việc cần từ công việc khác. **Đường găng (critical path)** là chuỗi công việc mà độ trễ không được bù bằng phần linh hoạt hiện có sẽ làm lùi mốc kết thúc dự án. Nó có thể thay đổi khi kế hoạch được cập nhật.

| Việc cần hoàn thành | Phụ thuộc bắt buộc | Nếu đầu vào chậm |
|---|---|---|
| Chốt thiết kế quy trình | As-is, yêu cầu, quyết định fit-gap và process owner | Build dễ làm sai, phải sửa nhiều, cần trình thay đổi. |
| Cấu hình workflow và quyền | Chính sách phê duyệt, role, ma trận quyền, dữ liệu tổ chức | SIT/UAT theo vai trò không có cơ sở đúng. |
| Kết nối ERP–WMS/CRM/ngân hàng | Đặc tả, endpoint thử, khóa sự kiện, chủ hệ thống ngoài, bảo mật | Không thể kiểm thử giao dịch end-to-end. |
| Chạy mock migration | Nguồn, mapping, công cụ, môi trường và data owner | Thiếu dữ liệu/đối soát cho SIT/UAT và cutover. |
| Hoàn tất SIT | Gói build ổn định, giao diện, môi trường và dữ liệu thử đúng | UAT có nguy cơ bị chặn, nhiều lỗi hồi quy. |
| Hoàn tất UAT | Luồng trọng yếu qua SIT, dữ liệu có giá trị, key user sẵn sàng | Chưa thể xác nhận quy trình kinh doanh; go/no-go thiếu căn cứ. |
| Diễn tập cutover | Kịch bản và bản build mục tiêu, dữ liệu, quyền, sao lưu/rollback | Chưa chứng minh được cửa sổ chuyển đổi và khả năng phục hồi. |
| Go/no-go | UAT, dữ liệu, bảo mật/quyền, readiness hỗ trợ và cutover rehearsal | Không được coi “đúng ngày lịch” là đủ để go-live. |

### 4.1. Dùng sơ đồ phụ thuộc đơn giản

Luồng tối thiểu thường là:

**Khảo sát và phê duyệt yêu cầu → Thiết kế/fit-gap → Build ổn định → SIT → UAT → Diễn tập cutover → Go/no-go → Cutover → Hypercare.**

Song song với luồng trên là **làm sạch dữ liệu, xây mapping, thử migration, thiết kế quyền/tích hợp, chuẩn bị đào tạo và vận hành**. Các luồng giao nhau tại cổng SIT, UAT và cutover. Một công việc “chạy song song” nhưng thiếu đầu vào cho các cổng vẫn có thể là nút thắt trên đường găng.

### 4.2. Khi tăng người không rút ngắn được thời gian

Ví dụ dữ liệu đầu kỳ chưa được data owner xác nhận. Dù thuê thêm chuyên gia kỹ thuật, quyết định nguồn chuẩn hoặc cách xử lý một số dư chênh lệch vẫn cần **người có quyền xác nhận**. Tương tự, chỉ tăng số lập trình viên không thay thế được một buổi UAT có mặt các phòng bán–kho–kế toán. Khi lập kế hoạch nguồn lực, phải ghi thời lượng **người phê duyệt và key user**, không chỉ số ngày công của đối tác.

## 5. Tiêu chí vào/ra (entry/exit criteria) và quyền ký tại từng cổng

| Cổng | Điều kiện vào tối thiểu | Điều kiện ra có thể kiểm chứng | Người xác nhận chính |
|---|---|---|---|
| **M1 – Khảo sát** | Phạm vi và người tham gia được xác định | As-is, mục tiêu, yêu cầu và ngoại lệ có bằng chứng; vấn đề mở trọng yếu có owner | Process owner, PM |
| **M2 – Thiết kế** | Yêu cầu đủ rõ, gap có phương án | To-be, rule, interface/data/role design, tiêu chí test được duyệt; CR lớn được quyết định | Process owner, IT, data owner, cấp duyệt |
| **M3 – Build sẵn sàng SIT** | Thiết kế gói trong phạm vi đã chốt | Build/version kiểm soát, unit test, môi trường, API và dữ liệu test sẵn sàng | IT, đối tác, QA |
| **M4 – SIT** | Build ổn định, kịch bản liên hệ thống, kết nối hoạt động | Luồng bắt buộc được thực thi; lỗi nghiêm trọng/chặn đã xử lý; retest có bằng chứng | IT/QA, đối tác |
| **M5 – UAT** | SIT đã đạt cho phạm vi liên quan, dữ liệu nghiệp vụ hợp lệ, người dùng sẵn sàng | Kịch bản trọng yếu và ngoại lệ đạt; tồn đọng có quyết định; process owner ký | Process owner, key user |
| **M6 – Diễn tập cutover** | Bản build mục tiêu, dữ liệu và lịch chuyển đổi | Thời lượng đo thực tế nằm trong cửa sổ; đối soát, quyền, kết nối, rollback đã diễn tập phù hợp | PM, IT, data owner, nghiệp vụ |
| **M7 – Go/no-go** | Bộ hồ sơ readiness và danh sách rủi ro còn lại | Quyết định có thẩm quyền, điều kiện thực thi và phương án dự phòng rõ | Sponsor/ban chỉ đạo |
| **M8 – Go-live** | Quyết định Go, nguồn lực trực, backup, mốc chuyển đổi | Tác vụ cutover đã được kiểm tra, giao dịch kiểm chứng đạt, hỗ trợ nhận bàn giao | PM, IT, process owner |
| **M9 – Exit hypercare** | Hệ thống đã vận hành và có nhật ký ticket | Mức độ ổn định/đầu việc mở đạt ngưỡng được duyệt, vận hành sở hữu và tiếp nhận | Process owner, IT operations |

**Ngưỡng định lượng phải được các bên phê duyệt**, ví dụ quy định ca trọng yếu đạt 100%, không còn lỗi Sev-1, các Sev-2 có workaround được chấp nhận, hoặc số dư công nợ trọng yếu phải khớp tuyệt đối tại mốc chốt. Đây chỉ là **ví dụ về cách xây tiêu chí**, không phải ngưỡng ngành bắt buộc cho mọi dự án. Một lỗi quyền cho phép duyệt thanh toán trái thẩm quyền không nên được bù bởi hàng trăm ca giao diện pass.

### 5.1. Trạng thái cổng rõ hơn “xong/chưa xong”

- **Pass/Go:** đủ bằng chứng và người có thẩm quyền đã duyệt.
- **Conditional pass:** chỉ khi quy chế dự án cho phép, có điều kiện, owner, hạn, giám sát và mức rủi ro được chấp nhận rõ; không áp dụng để bỏ qua kiểm soát an toàn trọng yếu.
- **Fail/No-go:** thiếu điều kiện bắt buộc hoặc còn rủi ro không thể chấp nhận.
- **Not assessed/Blocked:** không có bằng chứng, môi trường, dữ liệu hay nguồn lực để đánh giá; không biến thành Pass vì gần hạn.

Giữ **hồ sơ quyết định có ngày, người ký, phiên bản tài liệu và ngoại lệ**. Đối tác có thể đề xuất đã sẵn sàng, nhưng không tự quyết thay doanh nghiệp về mức rủi ro chấp nhận khi cutover.

## 6. Lập kế hoạch cutover cụ thể

### 6.1. Xác định cửa sổ chuyển đổi và đường quay lui

Một cutover plan tốt phải nêu:

1. **Cửa sổ:** thời gian bắt đầu/kết thúc, múi giờ, hệ thống và bộ phận bị tạm ngưng.
2. **Điểm chốt dữ liệu:** giao dịch nào được ngừng ở hệ thống cũ, giao dịch nào còn mở, số dư/chứng từ nào phải mang sang.
3. **Nhiệm vụ có thứ tự:** sao lưu, khóa nguồn, trích xuất, kiểm tra dữ liệu, nạp đích, đối soát, bật kết nối, kiểm chứng nghiệp vụ.
4. **Owner, người duyệt và người thay thế:** ai chạy từng job, ai xem kết quả, ai được quyết định tiếp tục/rollback.
5. **Thời lượng thực tế đo từ diễn tập:** gồm thời gian chạy, sửa lỗi có dự phòng và phụ thuộc hệ thống thứ ba.
6. **Tiêu chí dừng hoặc rollback:** mức sai lệch dữ liệu, lỗi giao dịch trọng yếu, lỗi phân quyền hay quá hạn cutover; thời điểm “không thể quay lui đơn giản”.
7. **Kênh liên lạc và chứng cứ:** runbook, log, thời điểm thực hiện, bảng theo dõi vấn đề, người nhận thông báo.

### 6.2. Mẫu runbook cutover (thời gian minh họa)

Ví dụ một doanh nghiệp chọn cửa sổ từ **20:00 thứ Sáu đến 08:00 Chủ nhật**. Thời gian dưới đây để học cách xếp thứ tự, không phải cam kết kỹ thuật cho một dự án thật.

| Mốc trong cửa sổ | Công việc | Điều kiện hoàn thành/điểm kiểm | Owner chính |
|---|---|---|---|
| T0 – Thứ Sáu 20:00 | Thông báo ngừng nhập giao dịch phạm vi chuyển đổi, ghi nhận giao dịch đang mở | Có xác nhận từng bộ phận và thời điểm cut-off | Process owner, PM |
| T0 + 1 giờ | Sao lưu và chụp số dư/trạng thái hệ thống cũ | Backup có kết quả kiểm tra, số liệu tham chiếu đã chốt | IT, data owner |
| T0 + 3 giờ | Trích xuất và nạp dữ liệu master, giao dịch mở, số dư | Log số bản ghi, lỗi nạp, phiên bản mapping | IT, đối tác |
| T0 + 8 giờ | Đối soát kho, khách hàng, công nợ, chứng từ mở | Đạt tiêu chí đã duyệt; ngoại lệ có quyết định | Data owner, kế toán/kho |
| T0 + 12 giờ | Kiểm tra role, quyền, tích hợp với hệ thống ngoài | Truy cập đúng vai trò, kết nối đúng, không phát sinh trùng | IT, đại diện nghiệp vụ |
| T0 + 18 giờ | Chạy smoke test đơn mua/bán/kho/hóa đơn và đối soát | Giao dịch mẫu đúng, không có lỗi chặn trọng yếu | Key user, process owner |
| T0 + 24 giờ | Đánh giá tình trạng và khả năng rollback | Tổng hợp readiness, rủi ro, thời gian còn lại | PM, IT, sponsor |
| Trước mở sản xuất | Quyết định mở quyền giao dịch hoặc quay lui | Có quyết định Go/No-go theo thẩm quyền | Sponsor/ban chỉ đạo |
| Sau mở sản xuất | Theo dõi giao dịch đầu, chuyển ticket sang hypercare | Dashboard vận hành, đầu mối trực và SLA hoạt động | IT operations, nghiệp vụ, đối tác |

**Mốc T0 + 24 giờ chỉ là một điểm đánh giá minh họa**, không phải thời điểm mặc định bắt buộc phải quyết định rollback. Giới hạn thực tế phải dựa trên khả năng phục hồi và giao dịch có thể đã phát sinh ở hệ thống mới. Khi hệ thống đích bắt đầu nhận giao dịch thật, khôi phục sang nguồn cũ có thể cần **đối chiếu và chuyển ngược các giao dịch mới**, không thể chỉ bấm nút bật lại.

### 6.3. Những yếu tố thường bị bỏ sót

- Thời điểm ngân hàng, đơn vị vận tải hoặc nhà cung cấp hệ thống ngoài có nhân sự hỗ trợ.
- Chốt giao dịch đang dở và chứng từ chưa duyệt tại thời điểm cut-off.
- Chênh lệch múi giờ, ngày chứng từ và ngày hệ thống nhận bản tin trễ.
- Quyền của tài khoản kỹ thuật và người dùng; xác nhận truy cập sản xuất không dùng tài khoản chung.
- Bộ đếm, mã chứng từ, khóa chống gửi trùng và giao dịch cần tái xử lý.
- Phương án liên lạc khi một phòng ban chưa xác nhận kết quả đối soát.
- Hướng dẫn người dùng xử lý công việc trong giai đoạn ngừng hệ thống, nhập bù sau cutover và tránh ghi trùng.

## 7. Quản lý thay đổi và tiến độ khi mốc bị trễ

### 7.1. Phát hiện sớm trước khi báo “trễ go-live”

Theo dõi hằng tuần ở giai đoạn đầu, tăng nhịp khi build/test/cutover:

| Tín hiệu | Cách đo | Phản ứng quản trị |
|---|---|---|
| Thiết kế chưa chốt | Số gap trọng yếu chờ quyết định, số quy trình chưa ký | Chuyển cấp process owner/sponsor, khóa yêu cầu thay đổi theo mốc |
| Build thiếu ổn định | Tỷ lệ gói build đạt unit test, lỗi blocker, số lần thay cấu hình | Điều chỉnh thứ tự build, cô lập thay đổi, chuẩn bị lại SIT |
| Dữ liệu không đạt | Mức sai lệch, bản ghi thiếu/trùng, thời gian nạp, data owner chưa ký | Tăng làm sạch, xác định nguồn chuẩn, chạy lại mock migration |
| SIT kẹt | Ca chưa chạy vì tích hợp, lỗi mở/đóng theo mức nghiêm trọng | Huy động chuyên gia giao diện, ưu tiên lỗi chặn end-to-end |
| UAT kéo dài | Ca trọng yếu pass, key user tham gia, lỗi cần retest | Điều phối nguồn lực, phân loại defect/CR, dự báo mốc mới |
| Cutover vượt cửa sổ | Thời gian nạp/đối soát thực tế cao hơn rehearsal | Tối ưu tác vụ an toàn, sửa runbook, bổ sung buffer hoặc đổi lịch |

Mỗi báo cáo nên phân biệt **đã hoàn tất**, **đang thực hiện**, **chưa thể bắt đầu vì phụ thuộc**, **dự báo ngày hoàn thành** và **quyết định đang chờ**. Màu xanh trong slide không thay được bằng chứng hoàn tất.

### 7.2. Ví dụ tính tác động lên đường găng

Giữ lịch mẫu:

- Baseline UAT **tuần 19–21**, diễn tập cutover **tuần 22**, go/no-go **tuần 23**, go-live **tuần 24**.
- Cuối tuần 18, dữ liệu nghiệp vụ dự định dùng cho UAT vẫn không đạt đối soát; data owner xác nhận dữ liệu chỉ sẵn sàng **cuối tuần 20**.
- Giả sử UAT cần **đủ ba tuần sau khi dữ liệu đã sẵn sàng**, không thể rút ngắn an toàn hoặc thực hiện trước bằng dữ liệu thay thế.

Với giả định này, UAT dịch sang **tuần 21–23**. Diễn tập cutover phụ thuộc việc kết thúc UAT nên chuyển sang **tuần 24**; go/no-go sang **tuần 25** và go-live sớm nhất **tuần 26**. Độ trễ **2 tuần** so với baseline tuần 24. Đây là ví dụ chuỗi phụ thuộc **nối tiếp**, không phải một nguyên tắc tự động cộng mọi ngày trễ của mọi công việc.

**Cách xử lý:** PM lập lịch dự báo mới, xác nhận tác động đối với hợp đồng, key user, cửa sổ chốt sổ và hypercare; đề xuất biện pháp khả thi như chuẩn bị đào tạo hoặc chạy các test không phụ thuộc dữ liệu **song song** nếu vẫn đáp ứng tiêu chí. Nếu không khôi phục được mốc, phải trình cấp có thẩm quyền quyết định thay đổi baseline/cửa sổ go-live; không tự đánh dấu UAT pass hoặc bỏ đối soát dữ liệu để giữ lịch.

### 7.3. Tính năng lực bổ sung, không chỉ tiền

Ví dụ UAT kéo dài **2 tuần** với **4 key user** dành **50%** thời lượng, cần thêm:

\[
4\ \text{người} \times 0{,}5\ \text{FTE} \times 2\ \text{tuần}
=\mathbf{4\ \text{người-tuần}}
\]

Đây là nhu cầu **năng lực nghiệp vụ**, không tự động thành chi phí tiền mặt. Nếu phải huy động thêm hai tư vấn cho **10 ngày làm việc/người** với đơn giá giả định **3 triệu đồng/ngày** thì khoản tăng riêng của tư vấn là \(2\times10\times3=\mathbf{60}\) triệu đồng. Nếu môi trường thử tăng thêm **5 triệu đồng/tuần** trong hai tuần, tổng nhu cầu chi mới ước tính là **70 triệu đồng**, trước khi trừ các khoản đã có trong hợp đồng. Các con số chỉ nhằm minh họa; phải tránh tính tiền tư vấn hoặc công sức người dùng trùng với nguồn đã dự toán.

## 8. Quản trị trách nhiệm và nhịp điều hành

| Vai trò | Trách nhiệm then chốt đối với lịch |
|---|---|
| **Sponsor/ban chỉ đạo** | Duyệt baseline và thay đổi vượt thẩm quyền; quyết định Go/No-go và ưu tiên kinh doanh. |
| **PM/PMO** | Tổ chức WBS, lịch phụ thuộc, milestone, báo cáo tiến độ/rủi ro/chi phí, điều phối cổng và quyết định. |
| **Process owner** | Chốt quy trình, phân bổ key user, chấp nhận thiết kế và UAT nghiệp vụ, phê duyệt ngoại lệ theo quyền hạn. |
| **Key user/UAT lead** | Chuẩn bị/chạy ca thử, cung cấp bằng chứng, báo lỗi, đào tạo người dùng, xác nhận mức sẵn sàng nghiệp vụ. |
| **Data owner** | Chốt nguồn, mapping, chất lượng và báo cáo đối soát, ký readiness dữ liệu theo miền. |
| **IT/kiến trúc/bảo mật** | Quản lý môi trường, tích hợp, quyền, SIT, sao lưu, phục hồi, cutover và sẵn sàng vận hành kỹ thuật. |
| **Đối tác ERP** | Xây/cấu hình theo SOW, giải quyết lỗi, bàn giao bản build, hỗ trợ test, cutover và hypercare theo cam kết. |
| **Finance/procurement** | Kiểm soát ngân sách, thay đổi hợp đồng, thanh toán, phụ thuộc kỳ khóa sổ và chứng từ tài chính. |

**Nhịp phối hợp đề xuất:** họp nhóm công việc hằng tuần giai đoạn khảo sát–thiết kế; rà lỗi và dữ liệu thường xuyên hơn trong SIT/UAT; war room với đầu mối và kênh escalation rõ khi cutover; báo cáo sponsor ở các cổng và khi có dự báo ảnh hưởng mốc cam kết. Tần suất là đề xuất, cần phù hợp quy mô/độ rủi ro.

### 8.1. Một mẫu bảng milestone register

| ID | Mốc | Ngày/tuần baseline | Tiêu chí đạt | Chủ sở hữu | Ngày forecast | Trạng thái / bằng chứng |
|---|---|---|---|---|---|---|
| M1 | As-is được xác nhận | W5 | Chủ quy trình rà soát, issue trọng yếu có owner | Process owner | Điền thực tế | Chưa đánh giá |
| M2 | Design baseline | W9 | Quyết định fit-gap, thiết kế dữ liệu/tích hợp/quyền được duyệt | Solution lead/owner | Điền thực tế | Chưa đánh giá |
| M3 | Build sẵn sàng SIT | W15 | Bản build có phiên bản và unit test đạt | IT/đối tác | Điền thực tế | Chưa đánh giá |
| M4 | SIT hoàn tất | W18 | Ca tích hợp bắt buộc pass, không còn blocker chưa xử lý | IT/QA | Điền thực tế | Chưa đánh giá |
| M5 | UAT đạt | W21 | Nghiệp vụ ký, lỗi còn lại có quyết định | Process owner | Điền thực tế | Chưa đánh giá |
| M6 | Cutover rehearsal đạt | W22 | Nạp–đối soát–rollback thử trong cửa sổ | PM/IT/data owner | Điền thực tế | Chưa đánh giá |
| M7 | Go/no-go | W23 | Hồ sơ readiness và quyết định có thẩm quyền | Sponsor | Điền thực tế | Chưa đánh giá |
| M8 | Go-live | W24 | Checklist cutover và smoke test được duyệt | PM/IT/nghiệp vụ | Điền thực tế | Chưa đánh giá |
| M9 | Exit hypercare | W28 | Đạt tiêu chí hỗ trợ và bàn giao vận hành | IT operations/owner | Điền thực tế | Chưa đánh giá |

Khi có thay đổi chính thức, giữ cả **baseline cũ, quyết định và baseline mới**; không âm thầm ghi đè mốc gốc khiến không thể phân tích vì sao dự án trễ.

## 9. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Vẽ Gantt đủ màu nhưng không có tiêu chí thoát | Bước sau bắt đầu trên đầu ra chưa đủ chất lượng | Gắn từng milestone với deliverable, người ký và bằng chứng |
| Chỉ dựa vào lịch của đối tác | Thiếu giờ process owner, data owner, key user | Xác nhận cam kết nguồn lực nội bộ khi baseline |
| Để data migration sát go-live mới chạy lần đầu | Phát hiện trùng mã và chênh lệch quá muộn | Profiling sớm, hai hoặc nhiều vòng mock phù hợp rủi ro |
| Chạy UAT khi tích hợp và dữ liệu trọng yếu chưa sẵn sàng | Nhiều test fail giả, mất công thử lại | Áp dụng entry criteria, phân tách test nào có thể chạy trước |
| Cho rằng SIT đạt tức là nghiệp vụ đã nghiệm thu | Thiếu kiểm soát thực tế và ngoại lệ end-to-end | Để process owner và key user chịu trách nhiệm UAT |
| Cắt bỏ retest, rollback để giữ ngày go-live | Rủi ro giao dịch trùng, mất dữ liệu, gián đoạn vận hành | Có cổng chất lượng và quyết định dời lịch khi cần |
| Gộp go-live với kết thúc dự án | Thiếu hỗ trợ, không ai sở hữu lỗi sau sản xuất | Lập hypercare, tiêu chí thoát và kế hoạch bàn giao |
| Không lưu baseline trước khi điều chỉnh | Không biết độ trễ thực và trách nhiệm quyết định | Lưu phiên bản, CR, forecast và phê duyệt |

## 10. Bài tập thực hành

### Bài 1 — Xác định cổng trước UAT

Nhóm dự án đã hoàn tất phần lớn cấu hình. SIT chạy đạt các luồng mua–kho–kế toán, nhưng giao diện nhận trạng thái xuất kho từ WMS vẫn chưa được thử xử lý bản tin gửi lại; dữ liệu công nợ đích còn chênh so với số nguồn; process owner muốn bắt đầu UAT toàn bộ vì đã đến tuần 19.

**Yêu cầu:** Có thể tuyên bố UAT đã sẵn sàng cho tất cả kịch bản không? Phần nào có thể xử lý song song? Ai cần ra quyết định?

**Tự đối chiếu:** Chưa đủ căn cứ cho **toàn bộ** UAT. Luồng tích hợp gửi lại và kịch bản cần dữ liệu công nợ đúng có thể bị chặn theo entry criteria. PM cùng IT/đối tác điều tra bản tin lặp; data owner xử lý đối soát; UAT lead có thể tổ chức các ca độc lập đã đủ đầu vào nếu kế hoạch cho phép. Process owner/ban có thẩm quyền chấp nhận phạm vi và rủi ro theo cổng. Không gắn Pass cho ca chưa thử.

### Bài 2 — Tính ngày go-live dự báo

Baseline: UAT W19–W21, diễn tập W22, go/no-go W23, go-live W24. Do dữ liệu chưa đạt, UAT chỉ bắt đầu W21 và vẫn cần đủ ba tuần; giả định diễn tập, go/no-go và cutover phải nối tiếp, mỗi bước một tuần, không có phần dự phòng còn lại.

**Yêu cầu:** Xác định tuần hoàn thành UAT, diễn tập, go/no-go và go-live; so với baseline trễ mấy tuần?

**Tự đối chiếu:** UAT **W21–W23**, diễn tập **W24**, go/no-go **W25**, go-live **W26**: trễ **2 tuần** so với W24. PM cần lập forecast, phân tích đường găng/nguồn lực, trình phương án khắc phục hoặc đổi lịch được duyệt; không tự đổi baseline.

### Bài 3 — Viết mốc thay cho hoạt động

Một lịch ghi “Tuần 20: Migration xong” và “Tuần 21: Kiểm thử xong”.

**Yêu cầu:** Viết lại hai dòng thành milestone có thể kiểm tra và có owner xác nhận.

**Tự đối chiếu:** Có thể viết “**M-DATA:** dữ liệu master, số dư và chứng từ mở được nạp trong phạm vi, đối soát số lượng/giá trị/khóa/đối tượng theo tiêu chí duyệt; sai lệch trọng yếu được xử lý, data owner ký, có log và phiên bản mapping”. “**M-UAT:** toàn bộ ca ưu tiên bắt buộc có kết quả và bằng chứng, lỗi blocker được đóng, các ngoại lệ còn lại được phê duyệt, process owner ký chấp nhận quy trình”. Tuần chỉ là thời hạn; **đầu ra, tiêu chí, người ký** mới quyết định đạt mốc.

### Bài 4 — Một rủi ro làm trễ cả lịch và nguồn lực

Doanh nghiệp cần thêm 2 tuần UAT, có 4 key user chỉ dành 50% thời gian. Hai tư vấn tăng cường làm 10 ngày/người, đơn giá 3 triệu đồng/ngày; môi trường thử tăng 5 triệu đồng/tuần. Giả định toàn bộ là khoản tăng thực và chưa nằm trong hợp đồng.

**Yêu cầu:** Tính số người-tuần nghiệp vụ cần huy động và chi phí tiền mặt tăng thêm của tư vấn cùng môi trường. Vì sao còn đủ ngân sách vẫn chưa bảo đảm giữ lịch?

**Tự đối chiếu:** Key user: \(4\times0{,}5\times2=\mathbf{4}\) người-tuần. Tư vấn: \(2\times10\times3=\mathbf{60}\) triệu đồng. Môi trường: \(2\times5=\mathbf{10}\) triệu đồng. Tổng tăng tiền mặt theo giả định **70 triệu đồng**. Ngân sách không thay được thời gian phê duyệt nghiệp vụ, tính phụ thuộc UAT–cutover hay lịch đóng sổ. PM phải xác nhận nhân lực và forecast mốc trước quyết định.

### Bài 5 — Go hay no-go khi còn lỗi?

Trước cutover, đã có backup và rehearsal đúng cửa sổ. Tuy nhiên, một lỗi quyền cho phép người tạo nhà cung cấp cũng tự duyệt thanh toán còn chưa có phương án xử lý; 98% tổng số test case đã pass và nhà cung cấp đề nghị go-live đúng ngày.

**Yêu cầu:** Có nên căn cứ 98% để quyết định Go? Những ai cần tham gia?

**Tự đối chiếu:** Không thể dùng tỷ lệ pass tổng để bỏ qua **lỗi kiểm soát bắt buộc**. IT/bảo mật, process owner, finance/kiểm soát nội bộ và đối tác phải phân tích, sửa và retest hoặc trình một biện pháp kiểm soát bù trừ có thể chấp nhận theo đúng quy chế; sponsor/ban chỉ đạo quyết định go/no-go trên hồ sơ rủi ro. Nếu không có biện pháp được phê duyệt đáp ứng yêu cầu an toàn, đề xuất **No-go** và dời lịch.

## Ghi nhớ

Kế hoạch triển khai ERP có giá trị khi **mỗi mốc khảo sát, thiết kế, build, test và cutover đều có đầu ra, phụ thuộc, tiêu chí và người chấp nhận**. Lịch phải gắn với nguồn lực nghiệp vụ, chất lượng dữ liệu, tích hợp, phân quyền, kiểm thử và khả năng phục hồi chứ không chỉ số ngày công của đối tác. Hãy giữ baseline để đo tiến độ, cập nhật forecast khi đường găng thay đổi, ra quyết định bằng bằng chứng tại các cổng và luôn chuẩn bị hỗ trợ sau go-live. **Đúng ngày nhưng chưa đúng điều kiện không phải triển khai thành công.**
