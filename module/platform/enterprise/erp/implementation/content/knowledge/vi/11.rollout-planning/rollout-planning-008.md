# Tiêu chí cho phép bắt đầu hoặc kết thúc từng giai đoạn

## 1. Mục đích của tiêu chí vào/ra giai đoạn

Trong dịch vụ **ERP_IMPLEMENTATION**, kế hoạch triển khai ERP đi qua nhiều công đoạn liên quan chặt chẽ: lựa chọn giải pháp, khảo sát hiện trạng và chênh lệch (fit-gap), thiết kế quy trình đích, cấu hình, tích hợp, phân quyền, làm sạch và di chuyển dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Một giai đoạn chỉ nên bắt đầu khi đầu vào, nhân sự và quyết định cần thiết đã sẵn sàng; chỉ nên kết thúc khi sản phẩm bàn giao và bằng chứng đạt tiêu chí đã được người có thẩm quyền chấp nhận.

**Tiêu chí vào (entry criteria)** trả lời: *đã có đủ điều kiện để khởi động công việc của giai đoạn này chưa?* **Tiêu chí ra (exit criteria)** trả lời: *đầu ra của giai đoạn đã hoàn thành và đủ tin cậy để bàn giao sang giai đoạn tiếp theo chưa?* Hai nhóm tiêu chí này tạo thành các **cổng kiểm soát giai đoạn (stage gates)** trong kế hoạch tổng thể.

Ví dụ, đội dự án có thể hoàn tất cấu hình một phân hệ trên môi trường phát triển, nhưng chưa đủ điều kiện bắt đầu SIT nếu giao diện chưa kết nối, dữ liệu thử chưa được chuẩn bị và kịch bản đầu-cuối chưa được duyệt. Tương tự, UAT có thể hoàn thành phần lớn trường hợp nhưng chưa được kết thúc nếu còn lỗi chặn liên quan đến ghi nhận công nợ hoặc phân quyền.

Tiêu chí vào/ra có ba mục đích:

1. **Bảo vệ tính phụ thuộc:** không bắt đầu công việc khi đầu vào của nó chưa được chốt hoặc chưa có người chịu trách nhiệm.
2. **Tạo căn cứ quyết định:** trạng thái giai đoạn được xác định bằng bằng chứng, không chỉ bằng tỷ lệ công việc được đánh dấu hoàn thành.
3. **Giữ kế hoạch có thể kiểm soát:** phát hiện sớm tác động đến phạm vi, chi phí, nguồn lực, chất lượng, dữ liệu và ngày go-live.

## 2. Cấu trúc của một tiêu chí có thể nghiệm thu

Một câu như “thiết kế đã hoàn tất” quá chung chung để làm cổng kiểm soát. Tiêu chí nên mô tả **điều kiện quan sát được**, cách chứng minh, người thực hiện và người chấp nhận.

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| ID và tên cổng | Đang kiểm tra giai đoạn/mốc nào? | GATE-DESIGN-EXIT. |
| Điều kiện cụ thể | Trạng thái nào phải đạt? | Quy trình mua hàng TO-BE, ma trận quyền và giao diện liên quan đã được chủ quy trình duyệt. |
| Phạm vi áp dụng | Pháp nhân, phân hệ, địa điểm, đợt nào? | TM01, mua hàng và kho tại K01, đợt 1. |
| Bằng chứng | Tài liệu, báo cáo hoặc kết quả kiểm thử nào chứng minh? | Phiên bản quy trình, biên bản workshop, quyết định fit-gap, sơ đồ tích hợp đã duyệt. |
| Người chịu trách nhiệm | Ai chuẩn bị và ai xác nhận? | Đối tác lập tài liệu; chủ quy trình nghiệp vụ chấp nhận. |
| Hạn và phụ thuộc | Cần có trước hoạt động nào? | Trước khi cấu hình workflow và phát triển tích hợp. |
| Ngưỡng chấp nhận | Đạt ở mức nào, lỗi nào chặn? | Không còn quyết định thiết kế trọng yếu chưa có owner hoặc ngày chốt. |
| Ngoại lệ | Nếu chưa đạt thì ai được quyết định và điều kiện gì? | Sponsor phê duyệt có điều kiện, nêu rõ phạm vi giới hạn và hạn đóng tồn đọng. |

Một tiêu chí tốt có thể kiểm tra lặp lại bởi người khác và cho kết quả nhất quán. Nếu hai người xem cùng bằng chứng nhưng đưa ra hai kết luận khác nhau, tiêu chí hoặc cách đo chưa đủ rõ.

### 2.1. Phân biệt hoàn thành công việc với vượt qua cổng

- **Task complete:** một nhiệm vụ cụ thể đã được người thực hiện hoàn tất, ví dụ viết xong tài liệu mapping.
- **Deliverable submitted:** sản phẩm đã được gửi để xem xét, nhưng chưa chắc đã được chấp nhận.
- **Exit criteria met:** toàn bộ điều kiện bắt buộc của giai đoạn có bằng chứng và được đúng vai trò chấp nhận.
- **Gate approved:** người/cơ quan có thẩm quyền ra quyết định cho phép kết thúc giai đoạn hoặc bắt đầu giai đoạn kế tiếp.

Vì vậy, việc đối tác tải tài liệu lên kho dự án không đồng nghĩa tài liệu đã được duyệt; một test script được viết xong không đồng nghĩa kiểm thử đã chạy; một biên bản UAT được gửi ký không đồng nghĩa UAT đã qua.

### 2.2. Các trạng thái cổng nên dùng

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **PASS / APPROVED** | Tất cả điều kiện bắt buộc đạt và có phê duyệt hợp lệ. | Được phép chuyển sang giai đoạn tiếp theo theo kế hoạch. |
| **CONDITIONAL / APPROVED WITH ACTIONS** | Chỉ còn tồn đọng không chặn, có người xử lý, hạn, biện pháp kiểm soát và người chấp thuận ngoại lệ. | Chỉ tiếp tục trong phạm vi điều kiện được ghi; theo dõi đến hạn. |
| **HOLD / NOT READY** | Thiếu đầu vào hoặc bằng chứng; chưa thể ra quyết định. | Hoãn cổng, bổ sung dữ liệu hoặc nguồn lực, đánh giá lại ngày mốc. |
| **FAIL / REJECTED** | Có tiêu chí bắt buộc không đạt hoặc rủi ro không thể chấp nhận. | Không chuyển giai đoạn; lập phương án khắc phục và chạy lại kiểm tra. |

**Không dùng CONDITIONAL để bỏ qua yêu cầu pháp lý, bảo mật, đối soát tài chính trọng yếu hoặc lỗi chặn đã được xác định.** Ngoại lệ chỉ áp dụng cho điều kiện mà điều lệ dự án cho phép miễn/hoãn và phải có cấp phê duyệt phù hợp.

## 3. Tổng quan các cổng trong vòng đời triển khai ERP

Bảng dưới đây là một khung gợi ý. Dự án có thể gộp hoặc tách giai đoạn theo quy mô, phương pháp triển khai, giải pháp được chọn và cách tổ chức hợp đồng. Tuy nhiên, các đầu vào, đầu ra và quyết định kiểm soát vẫn cần được xác định.

| Giai đoạn | Cổng cho phép bắt đầu | Cổng cho phép kết thúc |
|---|---|---|
| 0. Khởi động và huy động | Có quyết định đầu tư/tài trợ, sponsor, phạm vi sơ bộ và đầu mối các bên. | Điều lệ dự án, quản trị, kế hoạch, vai trò và cơ chế quyết định được phê duyệt. |
| 1. Khảo sát và fit-gap | Kế hoạch khảo sát, quyền tiếp cận, người dùng chủ chốt và tài liệu hiện trạng sẵn sàng. | Quy trình AS-IS, yêu cầu, fit-gap, rủi ro và phạm vi được chủ nghiệp vụ xác nhận. |
| 2. Thiết kế giải pháp đích | Yêu cầu và quyết định trọng yếu của khảo sát đã được chốt hoặc có cách xử lý rõ. | Thiết kế quy trình, dữ liệu, tích hợp, quyền và tiêu chí nghiệm thu được duyệt. |
| 3. Cấu hình/phát triển/tích hợp | Thiết kế baseline, môi trường, backlog, nguồn lực và quyền truy cập đã sẵn sàng. | Cấu hình, mở rộng, giao diện và tài liệu kỹ thuật đạt kiểm tra nội bộ; sẵn sàng SIT. |
| 4. Chuẩn bị và diễn tập dữ liệu | Data owner, phạm vi dữ liệu, nguồn trích xuất, mapping và môi trường migration được xác nhận. | Kết quả rehearsal, log, đối soát và xử lý lỗi đạt ngưỡng được duyệt. |
| 5. SIT | Build tích hợp có thể triển khai; dữ liệu và test case đủ; môi trường ổn định. | Kịch bản tích hợp trọng yếu đạt; lỗi chặn đã đóng; kết quả được xác nhận. |
| 6. UAT và sẵn sàng nghiệp vụ | SIT đạt điều kiện; người dùng, dữ liệu, vai trò và kịch bản UAT sẵn sàng. | Chủ quy trình ký UAT; đào tạo, SOP, hỗ trợ và kiểm soát vận hành đã chuẩn bị. |
| 7. Cutover và quyết định go-live | UAT và các cổng sẵn sàng đạt; runbook, dữ liệu cuối, nguồn lực và phương án quay lui đã duyệt. | Cutover hoàn tất, kiểm tra sau chuyển đổi đạt và người có thẩm quyền xác nhận go-live. |
| 8. Hypercare và đóng dự án | Hệ thống đã go-live; đội hỗ trợ, kênh sự cố và tiêu chí ổn định hoạt động. | Sự cố/tồn đọng được bàn giao, vận hành tiếp nhận, nghiệm thu và đóng dự án theo điều kiện. |

Một giai đoạn có thể có nhiều **cổng con**. Ví dụ, dữ liệu cần có cổng riêng cho mapping, chất lượng nguồn, rehearsal và nạp cuối; không chờ đến ngày go-live mới kiểm tra tất cả.

## 4. Giai đoạn 0 — Khởi động và huy động dự án

### 4.1. Điều kiện cho phép bắt đầu

- Có quyết định khởi động hoặc phê duyệt ngân sách/ủy quyền phù hợp; xác định sponsor và người bảo trợ nghiệp vụ.
- Mục tiêu cấp cao, phạm vi dự kiến, pháp nhân/địa điểm, nhóm phân hệ và các mốc ràng buộc đã được nêu.
- Có đầu mối doanh nghiệp và đối tác triển khai; biết người quyết định các vấn đề nghiệp vụ, kỹ thuật, dữ liệu và thương mại.
- Có khả năng tiếp cận hệ thống, địa điểm, tài liệu và người dùng chủ chốt theo kế hoạch ban đầu.

### 4.2. Điều kiện cho phép kết thúc

| Tiêu chí ra | Bằng chứng |
|---|---|
| Điều lệ dự án nêu mục tiêu, phạm vi sơ bộ, kết quả mong đợi và tiêu chí thành công. | Project charter được sponsor duyệt. |
| Cơ chế quản trị và ra quyết định được thiết lập. | Sơ đồ tổ chức dự án, RACI, escalation path, lịch họp/gate review. |
| Kế hoạch cấp cao và phụ thuộc chính đã được lập. | Milestone plan, risk/issue log, dependency register. |
| Nguồn lực và vai trò chủ chốt đã được xác nhận. | Danh sách PM, process owner, data owner, IT, key user và lịch tham gia. |
| Quản lý tài liệu và thay đổi có hiệu lực. | Kho tài liệu, quy tắc phiên bản, change request process. |

**Không kết thúc khởi động** nếu chưa xác định ai có quyền chốt phạm vi, ai chấp nhận sản phẩm bàn giao và ai quyết định khi nghiệp vụ các phòng ban xung đột. Thiếu các vai trò này sẽ làm khảo sát và thiết kế không có người chịu trách nhiệm.

## 5. Giai đoạn 1 — Khảo sát hiện trạng và fit-gap

### 5.1. Điều kiện cho phép bắt đầu

1. Kế hoạch workshop đã được các chủ quy trình và người dùng chủ chốt xác nhận.
2. Danh mục hệ thống hiện tại, tài liệu quy trình, biểu mẫu, báo cáo, dữ liệu mẫu và vấn đề tồn tại đã được cung cấp ở mức đủ để khảo sát.
3. Có quyền tiếp cận môi trường hoặc người hiểu hệ thống nguồn; các giới hạn bảo mật và dữ liệu nhạy cảm đã được thống nhất.
4. Có phạm vi khảo sát theo pháp nhân, địa điểm, phân hệ và quy trình; có mẫu ghi nhận yêu cầu và quyết định.

### 5.2. Điều kiện cho phép kết thúc

- Các quy trình hiện tại (AS-IS), vai trò, đầu vào/đầu ra, ngoại lệ và điểm giao liên phòng ban đã được ghi nhận.
- Yêu cầu nghiệp vụ, báo cáo, kiểm soát, dữ liệu và tích hợp có mã định danh, mức ưu tiên và người sở hữu.
- Mỗi khoảng cách với khả năng chuẩn của giải pháp được phân loại: đáp ứng chuẩn, cấu hình, thay đổi quy trình, mở rộng, tích hợp hoặc chưa đáp ứng.
- Rủi ro, giả định, phụ thuộc và vấn đề chưa quyết định có owner và hạn chốt.
- Chủ quy trình xác nhận tính đúng đắn của yêu cầu và phạm vi khảo sát; sponsor/ban chỉ đạo chấp thuận các quyết định phạm vi lớn.

**Bằng chứng:** biên bản workshop, process map, requirement register, fit-gap log, danh mục hệ thống, data inventory, interface inventory và quyết định nghiệp vụ.

Không coi fit-gap hoàn tất chỉ vì đã phỏng vấn đủ phòng ban. Phải có **quyết định xử lý cho từng khoảng cách trọng yếu** và đánh giá tác động lên ngân sách, lịch, dữ liệu, bảo mật, tích hợp và nghiệm thu.

## 6. Giai đoạn 2 — Thiết kế giải pháp đích

### 6.1. Điều kiện cho phép bắt đầu

- Yêu cầu trọng yếu và phạm vi nghiệp vụ đã được xác nhận; những vấn đề còn mở có phương án quyết định và người chịu trách nhiệm.
- Có kiến trúc giải pháp dự kiến, thông tin phiên bản/nền tảng và giới hạn kỹ thuật đã biết.
- Các chủ sở hữu quy trình, dữ liệu, tích hợp, bảo mật, tài chính và vận hành tham gia review đúng nội dung.

### 6.2. Điều kiện cho phép kết thúc

| Miền thiết kế | Tiêu chí ra | Bằng chứng |
|---|---|---|
| Quy trình TO-BE | Luồng chuẩn và ngoại lệ, vai trò, phê duyệt, trạng thái và đầu ra được duyệt. | Sơ đồ quy trình, decision table, biên bản chủ quy trình. |
| Dữ liệu | System of record, khóa, mapping, chất lượng, lịch sử, số dư và tiêu chí đối soát được xác định. | Data design, mapping specification, data ownership matrix. |
| Tích hợp | Nguồn/đích, chiều, trường, giao thức, tần suất, xử lý lỗi và chống trùng được thiết kế. | Interface design, sequence/data-flow, hợp đồng giao tiếp. |
| Phân quyền | Vai trò, quyền, SoD, tài khoản dịch vụ và cơ chế phê duyệt được mô tả. | Role matrix, SoD matrix, security design. |
| Báo cáo và tài chính | Chỉ tiêu, nguồn dữ liệu, quy tắc hạch toán/đối soát và báo cáo được xác nhận. | Reporting catalogue, accounting design, reconciliation rules. |
| Kiểm thử/nghiệm thu | Điều kiện đạt, kịch bản SIT/UAT và bằng chứng cần lưu được xác định. | Test strategy, acceptance criteria, traceability matrix. |
| Chuyển đổi/vận hành | Lộ trình, cutover, rollback, hỗ trợ và bàn giao được thiết kế ở mức đủ để lập kế hoạch. | Migration/cutover strategy, operating model, support concept. |

Các thiết kế phải có phiên bản, người phê duyệt và truy vết tới yêu cầu. Nếu một quyết định còn ảnh hưởng lớn tới kiến trúc hoặc chi phí, không đánh dấu “đã chốt” chỉ vì đã có tài liệu nháp.

## 7. Giai đoạn 3 — Cấu hình, phát triển và tích hợp

### 7.1. Điều kiện cho phép bắt đầu

- Thiết kế baseline và backlog công việc đã được duyệt; có tiêu chí hoàn thành cho từng cấu hình, phát triển và giao diện.
- Môi trường phát triển/kiểm thử, quyền truy cập, dữ liệu mẫu và công cụ quản lý mã/cấu hình đã sẵn sàng.
- Có người phụ trách từng phân hệ/giao diện và lịch phối hợp với chủ hệ thống nguồn, đối tác thứ ba.
- Quy tắc quản lý thay đổi, review, kiểm soát phiên bản và triển khai build đã được thống nhất.

### 7.2. Điều kiện cho phép kết thúc

1. Cấu hình phân hệ và workflow hoàn thành theo thiết kế được duyệt; các thay đổi ngoài thiết kế có quyết định change request.
2. Giao diện có thể trao đổi dữ liệu theo hợp đồng, xử lý được lỗi, timeout, gửi lại và thông điệp trùng theo yêu cầu.
3. Vai trò và quyền đã được cấu hình; các xung đột SoD trọng yếu đã được xử lý hoặc ghi nhận có kiểm soát.
4. Kiểm thử đơn vị/kiểm tra nội bộ đạt; lỗi chặn chức năng đã đóng; kết quả có log và phiên bản build.
5. Tài liệu cấu hình, giao diện, script, hướng dẫn triển khai và danh sách tồn đọng được cập nhật.
6. Môi trường SIT có thể nhận build, dữ liệu thử và tài khoản vai trò theo kế hoạch.

**Không kết thúc build chỉ dựa trên báo cáo phần trăm cấu hình.** Cần chứng minh mỗi chức năng trọng yếu hoạt động theo tiêu chí, giao diện được kiểm tra và không còn lỗi chặn khiến SIT không thể thực hiện.

## 8. Giai đoạn 4 — Chuẩn bị và diễn tập di chuyển dữ liệu

Di chuyển dữ liệu thường là một luồng công việc xuyên nhiều giai đoạn, nhưng cần có cổng riêng vì dữ liệu không đạt có thể làm sai nghiệp vụ và báo cáo sau go-live.

### 8.1. Điều kiện cho phép bắt đầu

- Data owner cho từng miền đã được chỉ định; danh sách dữ liệu trong/ngoài phạm vi, thời điểm chốt và hệ thống nguồn đã được duyệt.
- Có quyền trích xuất, cấu trúc file/schema, định dạng, khóa định danh, dung lượng và chất lượng dữ liệu sơ bộ.
- Quy tắc làm sạch, mapping, transformation, lưu trữ lịch sử và xử lý ngoại lệ được thống nhất.
- Môi trường migration và ERP đích sẵn sàng; có kế hoạch bảo vệ dữ liệu, truy cập, log và khôi phục.
- Có tiêu chí đối soát cho danh mục, số dư mở và giao dịch còn mở; có người ký xác nhận theo miền.

### 8.2. Điều kiện cho phép kết thúc rehearsal

| Kiểm tra | Tiêu chí ra | Bằng chứng |
|---|---|---|
| Đầy đủ nguồn | Tệp được trích xuất đúng snapshot, bộ lọc và phạm vi đã duyệt. | Snapshot ID, log trích xuất, checksum/control totals nếu áp dụng. |
| Chất lượng | Lỗi dữ liệu đã được phân loại, sửa hoặc có ngoại lệ được duyệt. | Data quality report, exception log, lịch sử sửa. |
| Mapping | Các trường/giá trị trọng yếu có mapping được duyệt và kiểm thử. | Mapping version, test result. |
| Nạp dữ liệu | Thứ tự nạp, khóa tham chiếu và hành vi chạy lại đạt. | Load log, reject report, bằng chứng chống trùng. |
| Đối soát | Số lượng, số dư, giá trị và quan hệ nguồn–đích khớp theo ngưỡng được duyệt. | Reconciliation report, chữ ký data owner/kế toán. |
| Hiệu năng | Thời lượng rehearsal phù hợp cửa sổ cutover dự kiến hoặc có phương án cải thiện. | Thời gian chạy, bottleneck, kế hoạch tối ưu. |

Không yêu cầu “100% mọi bản ghi” nếu phạm vi có dữ liệu bị loại theo quy tắc đã duyệt; nhưng **mọi bản ghi bị loại hoặc lỗi phải có lý do, số lượng, chủ xử lý và quyết định**. Số dư và dữ liệu trọng yếu phải theo ngưỡng kiểm soát tài chính đã phê duyệt.

Kết thúc rehearsal không có nghĩa dữ liệu cuối cùng đã sẵn sàng. Trước go-live vẫn phải chạy snapshot cuối, đối soát lại và ký xác nhận dữ liệu sản xuất.

## 9. Giai đoạn 5 — Kiểm thử tích hợp hệ thống (SIT)

### 9.1. Điều kiện cho phép bắt đầu

- Build và giao diện đã qua kiểm tra nội bộ; phiên bản đưa vào SIT được khóa và nhận diện.
- Môi trường SIT, endpoint, tài khoản dịch vụ, quyền người dùng, lịch kết nối và hệ thống bên thứ ba sẵn sàng.
- Test strategy, test case đầu-cuối, dữ liệu kiểm thử, expected results và người chạy/người xác nhận đã được phê duyệt.
- Các phụ thuộc ngoài nhóm dự án có lịch hỗ trợ và cơ chế xử lý sự cố.

### 9.2. Điều kiện cho phép kết thúc

- Các luồng liên phòng ban trọng yếu đã chạy qua hệ thống nguồn/ERP/đích theo thiết kế.
- Dữ liệu trao đổi đúng trường, định danh, trạng thái, giá trị và quy tắc thời gian.
- Kiểm thử lỗi, timeout, gửi lại, trùng, đảo thứ tự và phục hồi được thực hiện ở mức cần thiết.
- Các lỗi nghiêm trọng/chặn quy trình đã đóng và được chạy kiểm thử lại; lỗi còn lại có mức độ, tác động, owner và hạn.
- Kết quả test, log tích hợp, đối soát và báo cáo lỗi được lưu theo phiên bản build.
- Chủ tích hợp, chủ hệ thống liên quan và PM xác nhận điều kiện chuyển sang UAT.

SIT không chỉ là kiểm tra API trả mã thành công. Ví dụ, luồng **đơn mua → nhận hàng → hóa đơn → công nợ** chỉ đạt khi lượng nhận, giá trị, tham chiếu chứng từ, trạng thái và hạch toán đúng qua các phân hệ liên quan.

## 10. Giai đoạn 6 — UAT và sẵn sàng nghiệp vụ

### 10.1. Điều kiện cho phép bắt đầu

1. SIT đã qua cổng; các lỗi chặn luồng nghiệp vụ cần UAT đã được xử lý.
2. Kịch bản UAT được process owner duyệt, bao gồm tình huống chuẩn, ngoại lệ và kiểm soát trọng yếu.
3. Key user/người dùng đại diện đã được phân công và có đủ thời gian; dữ liệu UAT và tài khoản theo vai trò đã chuẩn bị.
4. Quy trình, phân quyền, báo cáo, biểu mẫu và hướng dẫn đã ở phiên bản có thể đánh giá.
5. Cơ chế ghi lỗi, phân loại mức độ, phê duyệt kết quả và xử lý retest đã được thống nhất.

### 10.2. Điều kiện cho phép kết thúc

- Chủ quy trình và người dùng có thẩm quyền đã chạy, ghi kết quả và ký nhận các kịch bản bắt buộc.
- Các lỗi chặn vận hành, tài chính, bảo mật hoặc tuân thủ đã được đóng; lỗi còn lại được chấp nhận theo cơ chế và không phá vỡ tiêu chí bắt buộc.
- Vai trò người dùng, phân tách nhiệm vụ, báo cáo và kiểm soát được xác nhận bằng tài khoản thực tế theo vai trò.
- Đào tạo người dùng, tài liệu thao tác, SOP và hướng dẫn xử lý sự cố đã hoàn thành theo phạm vi.
- Các nhóm vận hành, hỗ trợ, IT, tài chính và chủ quy trình biết cách tiếp nhận và xử lý công việc ngày đầu.
- Có biên bản UAT và khuyến nghị readiness để trình cổng cutover/go-live.

**Không đồng nhất UAT pass với go-live approved.** UAT chứng minh nghiệp vụ đáp ứng yêu cầu; go-live còn cần dữ liệu cuối, hạ tầng, cutover, bảo mật, nguồn lực hỗ trợ và quyết định rủi ro tổng thể.

## 11. Giai đoạn 7 — Cutover và quyết định go-live

Đây là cổng có rủi ro cao vì chuyển giao dịch thật sang hệ thống mới. Quyết định phải tổng hợp bằng chứng của các giai đoạn trước, không chỉ dựa vào áp lực ngày triển khai.

### 11.1. Điều kiện cho phép bắt đầu cutover

- UAT, SIT, migration rehearsal và các cổng sẵn sàng nghiệp vụ đạt theo điều lệ dự án.
- Danh sách lỗi mở được phân loại; không còn lỗi chặn hoặc ngoại lệ chưa có phê duyệt đúng thẩm quyền.
- Cutover runbook có bước, thời lượng, người thực hiện, người xác nhận, thứ tự phụ thuộc và điểm kiểm tra.
- Kế hoạch đóng băng giao dịch nguồn, trích xuất cuối, nạp, đối soát, chuyển quyền và thông báo người dùng được duyệt.
- Kế hoạch backup/restore hoặc rollback xác định điều kiện kích hoạt, người ra quyết định, giới hạn và cách xử lý giao dịch phát sinh.
- Đã bố trí key user, IT, đối tác, nhà cung cấp bên thứ ba và đội hỗ trợ trong cửa sổ chuyển đổi.
- Có quyết định về license, môi trường sản xuất, giám sát, bảo mật, quyền truy cập và hỗ trợ sau go-live.

### 11.2. Điều kiện cho phép tuyên bố go-live

| Nhóm | Điều kiện cần chứng minh |
|---|---|
| Hệ thống | Môi trường production hoạt động, kết nối và giám sát trọng yếu sẵn sàng; quyền người dùng đã được cấp đúng. |
| Dữ liệu | Snapshot cuối đã nạp; số dư mở, tồn kho, công nợ và giao dịch đang xử lý được đối soát, người có thẩm quyền ký. |
| Quy trình | Smoke test đầu-cuối đạt; các giao dịch đầu tiên có thể thực hiện và theo dõi. |
| Bảo mật/kiểm soát | Tài khoản đặc quyền, SoD, truy cập dữ liệu nhạy cảm và log được kiểm tra. |
| Vận hành | Service desk, đầu mối hỗ trợ, runbook, SLA và lịch hypercare sẵn sàng. |
| Rủi ro/tồn đọng | Không còn blocker; ngoại lệ được duyệt có kiểm soát, owner và thời hạn; không ảnh hưởng yêu cầu bắt buộc. |
| Quyết định | Sponsor/ban chỉ đạo hoặc người được ủy quyền ký quyết định go/no-go theo governance. |

**GO** chỉ khi các điều kiện bắt buộc đạt và quyết định có hiệu lực. **NO-GO** nếu dữ liệu trọng yếu chưa đối soát, giao dịch tài chính không đúng, kiểm soát bảo mật/phân quyền có lỗ hổng nghiêm trọng, hệ thống không ổn định hoặc không có khả năng hỗ trợ vận hành. Nếu quyết định **GO WITH CONDITIONS** được governance cho phép, phải ghi rõ điều kiện không chặn, phạm vi được phép, người chịu trách nhiệm, hạn hoàn tất và cách giám sát.

### 11.3. Sau khi mở hệ thống

Ngay sau go-live, chạy smoke test trên các giao dịch được chọn: đăng nhập theo vai trò, tạo/duyệt chứng từ, kiểm tra kho, hóa đơn/công nợ, tích hợp và báo cáo trọng yếu. So sánh với tổng kiểm soát, theo dõi lỗi hàng đợi, giao dịch trùng và giao dịch chưa đồng bộ. Nếu phát hiện sự cố vượt ngưỡng, kích hoạt cơ chế incident/escalation hoặc rollback đã duyệt.

## 12. Giai đoạn 8 — Hypercare, bàn giao và đóng dự án

### 12.1. Điều kiện cho phép bắt đầu hypercare

- Quyết định go-live đã được ký; hệ thống production mở cho người dùng theo phạm vi.
- Có danh sách người trực và đầu mối quyết định; phân loại mức độ sự cố và thời gian phản hồi đã thống nhất.
- Có kênh tiếp nhận, công cụ theo dõi, runbook, escalation và quyền hỗ trợ phù hợp.
- Các chỉ số vận hành và tiêu chí ổn định cần theo dõi đã được định nghĩa.

### 12.2. Điều kiện cho phép kết thúc hypercare/đóng dự án

| Tiêu chí ra | Bằng chứng |
|---|---|
| Quy trình trọng yếu hoạt động ổn định theo ngưỡng đã duyệt trong khoảng theo dõi. | Báo cáo giao dịch, lỗi, hiệu năng, tồn đọng và đối soát. |
| Sự cố nghiêm trọng đã được giải quyết; lỗi còn lại có kế hoạch bàn giao. | Incident log, problem record, owner và hạn. |
| Dữ liệu và số dư sau vận hành đầu kỳ được kiểm tra. | Báo cáo đối soát, biên bản tài chính/kho. |
| Đội vận hành tiếp nhận hệ thống. | Runbook, cấu hình, quyền, sơ đồ tích hợp, backup/restore và biên bản bàn giao. |
| Người dùng và đơn vị hỗ trợ biết trách nhiệm sau dự án. | Danh sách liên hệ, lịch hỗ trợ, SOP và tài liệu đào tạo. |
| Hợp đồng, nghiệm thu và tồn đọng được chốt. | Biên bản nghiệm thu, danh sách deliverable, change/claim và quyết định đóng. |

Đóng dự án không có nghĩa mọi cải tiến tương lai đã hoàn tất. Những hạng mục ngoài phạm vi, tối ưu sau go-live và backlog còn lại phải có chủ sở hữu, thứ tự ưu tiên và cơ chế vận hành riêng.

## 13. Quy trình tổ chức và phê duyệt stage gate

### 13.1. Vai trò điển hình

| Vai trò | Trách nhiệm ở cổng |
|---|---|
| Sponsor/ban chỉ đạo | Quyết định các cổng chiến lược, phạm vi lớn, go/no-go và ngoại lệ vượt thẩm quyền PM. |
| PM doanh nghiệp và PM đối tác | Tổng hợp readiness, phụ thuộc, kế hoạch, rủi ro, bằng chứng và khuyến nghị. |
| Process owner | Chấp nhận quy trình, yêu cầu, thiết kế nghiệp vụ và kết quả UAT. |
| Data owner/kế toán/kho | Xác nhận dữ liệu, số dư, tồn kho, công nợ và đối soát theo miền. |
| IT/kiến trúc/tích hợp/bảo mật | Xác nhận môi trường, giao diện, quyền, vận hành kỹ thuật và kiểm soát an ninh. |
| QA/test lead | Tổng hợp kết quả kiểm thử, lỗi, retest và tính đầy đủ bằng chứng. |
| Đối tác triển khai | Cung cấp sản phẩm, cấu hình, tài liệu, log và phương án khắc phục thuộc phạm vi hợp đồng. |
| Đội vận hành/support | Xác nhận khả năng tiếp nhận, giám sát, hỗ trợ và khôi phục. |

Người thực hiện không nhất thiết là người chấp nhận. Một process owner có thể ký nghiệm thu nghiệp vụ nhưng không thay CFO xác nhận số dư; đối tác có thể xác nhận script đã chạy nhưng không thay data owner xác nhận ý nghĩa dữ liệu.

### 13.2. Nhịp kiểm tra cổng

1. **Chuẩn bị hồ sơ:** PM yêu cầu owner cập nhật checklist, bằng chứng, lỗi mở và các phụ thuộc.
2. **Tự đánh giá:** người thực hiện kiểm tra từng tiêu chí, đánh dấu đạt/chưa đạt và đính kèm đường dẫn bằng chứng.
3. **Review chuyên môn:** process owner, IT, dữ liệu, tài chính, QA và vận hành xem phần thuộc trách nhiệm.
4. **Đánh giá tác động:** PM tổng hợp ảnh hưởng lên ngày mốc, nguồn lực, chi phí, phạm vi và rủi ro.
5. **Ra quyết định:** cấp có thẩm quyền chọn PASS, CONDITIONAL, HOLD hoặc FAIL; ghi điều kiện và lý do.
6. **Theo dõi hành động:** cập nhật action log, owner, deadline, bằng chứng đóng và lịch review tiếp theo.

Không tổ chức họp cổng chỉ để “báo cáo tiến độ”. Hồ sơ phải được gửi trước đủ thời gian để người ký xem bằng chứng; vấn đề còn tranh luận phải có người quyết định và phương án.

### 13.3. Mẫu biên bản stage gate

~~~text
Project / release / entity: <dự án, đợt, pháp nhân>
Gate ID and phase: <mã cổng, giai đoạn>
Gate date and baseline version: <ngày, phiên bản kế hoạch>
Entry criteria: <danh sách điều kiện trước khi bắt đầu>
Exit criteria: <danh sách điều kiện cần chấp nhận>
Evidence references: <tài liệu, báo cáo, log, test run IDs>
Open defects / risks / dependencies: <ID, mức độ, tác động>
Exceptions requested: <phạm vi, lý do, kiểm soát, thời hạn>
Recommendation: PASS / CONDITIONAL / HOLD / FAIL
Decision: <quyết định chính thức>
Decision owner and approvers: <vai trò, người ký>
Actions: <owner, due date, closure evidence>
Next gate / milestone: <mã cổng và ngày dự kiến>
~~~

Mẫu này nên lưu cùng phiên bản tài liệu được xem xét. Nếu tiêu chí hoặc baseline đổi sau cuộc họp, phải lưu quyết định mới và lý do; không sửa biên bản cũ để làm như thể cổng đã đạt ngay từ đầu.

## 14. Quản lý ngoại lệ, thay đổi và điều kiện tái mở cổng

Một giai đoạn đã PASS vẫn có thể phải **mở lại** nếu phát hiện thay đổi làm mất hiệu lực của bằng chứng. Ví dụ:

- Fit-gap đã duyệt nhưng sponsor thay đổi phạm vi pháp nhân hoặc quy trình trọng yếu.
- Mapping thay đổi sau khi SIT đã chạy và có thể làm thay đổi số liệu đầu ra.
- Thay phiên bản build hoặc cấu hình bảo mật sau UAT.
- Dữ liệu nguồn thay đổi quy mô lớn sau rehearsal hoặc phát sinh thêm hệ thống nguồn.
- Người duyệt, quyền hoặc chính sách tài chính thay đổi trước cutover.

Khi đó, PM xác định **phạm vi ảnh hưởng** và yêu cầu chạy lại đúng phần kiểm tra liên quan: không nhất thiết mở lại toàn bộ dự án, nhưng không được giữ nguyên kết luận cũ nếu điều kiện đã đổi.

Mọi ngoại lệ cần tối thiểu: tiêu chí chưa đạt, lý do, mức ảnh hưởng, biện pháp giảm thiểu, phạm vi được phép tiếp tục, người chịu trách nhiệm, người phê duyệt, hạn đóng và điều kiện thu hồi ngoại lệ. Nếu không thể chứng minh rủi ro ở mức chấp nhận, trạng thái phải là HOLD hoặc FAIL.

Thay đổi baseline về phạm vi, lịch, ngân sách hoặc kiến trúc phải theo change control. Sau phê duyệt, cập nhật các cổng, tiêu chí, kế hoạch, nguồn lực và đường truy vết; không tự thay tiêu chí giữa lúc kiểm thử để biến kết quả FAIL thành PASS.

## 15. Ví dụ thực hành: quyết định có được chuyển từ SIT sang UAT?

**Bối cảnh giả định:** Dự án triển khai ERP cho công ty phân phối TM01, đợt 1 gồm mua hàng, kho, công nợ phải trả và sổ cái. SIT có 120 test case; 114 PASS, 4 FAIL và 2 BLOCKED. Trong bốn lỗi FAIL:

- Một lỗi giao diện gửi lại thông điệp nhận hàng có thể tạo giao dịch kho trùng.
- Một lỗi phân quyền cho phép người tạo tự duyệt PO.
- Hai lỗi hiển thị định dạng báo cáo không ảnh hưởng giá trị dữ liệu và có phương án xử lý tạm được process owner chấp thuận.

Hai test BLOCKED do môi trường nhà cung cấp vận tải chưa cấp tài khoản; giao diện đó được xác định thuộc đợt 2, ngoài phạm vi SIT của đợt 1 theo baseline.

### 15.1. Phân loại bằng chứng

| Phát hiện | Phân loại | Cách xử lý ở cổng |
|---|---|---|
| Gửi lại receipt có nguy cơ ghi tồn trùng. | Lỗi chặn dữ liệu/kho. | Không thể PASS; sửa cơ chế chống trùng và chạy lại test liên quan. |
| Người tạo tự duyệt PO. | Lỗi chặn SoD. | Không thể PASS; sửa role/workflow, kiểm thử lại theo vai trò. |
| Hai lỗi định dạng báo cáo. | Có thể là lỗi không chặn nếu số liệu đúng và ngoại lệ được duyệt. | Chỉ CONDITIONAL nếu tiêu chí dự án cho phép; có owner và hạn. |
| Hai test vận tải BLOCKED ngoài phạm vi đợt 1. | Không thuộc mẫu số SIT baseline của đợt 1 nếu việc loại trừ được phê duyệt rõ. | Ghi phạm vi, quyết định và phụ thuộc đợt 2; không tính như test PASS. |

### 15.2. Quyết định

**Kết luận: HOLD / NOT READY để chuyển UAT.** Không được lấy 114/120 = 95% test PASS làm căn cứ cho qua cổng vì còn hai lỗi chặn về giao dịch kho và phân tách nhiệm vụ. Cần sửa, chạy lại và lưu bằng chứng; hai lỗi báo cáo chỉ có thể được xem là ngoại lệ có điều kiện sau khi xác nhận số liệu đúng. Hai test ngoài phạm vi được quản lý riêng và không dùng để làm đẹp tỷ lệ.

Ví dụ này minh họa nguyên tắc: **mức độ nghiêm trọng và tính bắt buộc của tiêu chí quan trọng hơn tỷ lệ hoàn thành tổng hợp**. Một lỗi duy nhất có thể chặn go-live nếu ảnh hưởng dữ liệu tài chính, an ninh, tuân thủ hoặc giao dịch trọng yếu.

## 16. Sai lầm thường gặp khi đặt cổng

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi “giai đoạn hoàn thành 100%”. | Không biết đầu ra có được chấp nhận và lỗi nào còn mở. | Dùng tiêu chí ra, bằng chứng và người ký. |
| Đặt tiêu chí sau khi đã làm xong. | Điều chỉnh chuẩn để hợp thức hóa kết quả. | Duyệt tiêu chí trước khi bắt đầu giai đoạn. |
| Coi đã gửi tài liệu là đã được duyệt. | Quyết định dựa trên bản nháp. | Ghi trạng thái submitted/reviewed/approved và phiên bản. |
| Dùng một ngưỡng lỗi chung cho mọi giai đoạn. | Bỏ qua lỗi chặn có mức rủi ro cao. | Phân loại theo tác động nghiệp vụ, dữ liệu, tài chính và bảo mật. |
| Để PM tự phê duyệt mọi đầu ra. | Thiếu xác nhận chuyên môn của chủ quy trình, tài chính, dữ liệu và IT. | Xác định đúng authority theo từng miền. |
| Cho phép CONDITIONAL nhưng không có hạn/owner. | Ngoại lệ trở thành tồn đọng vô thời hạn. | Ghi hành động, thời hạn, người duyệt và cách theo dõi. |
| Không tái mở cổng khi build hoặc mapping đổi. | Bằng chứng kiểm thử cũ không còn phù hợp. | Đánh giá ảnh hưởng và chạy lại kiểm tra liên quan. |
| Coi UAT pass là tự động được go-live. | Bỏ qua dữ liệu cuối, cutover, bảo mật và hỗ trợ. | Có cổng readiness/go-live riêng. |
| Không quản lý tiêu chí sau go-live. | Hệ thống chưa ổn định nhưng hypercare bị kết thúc. | Đặt tiêu chí ổn định và bàn giao vận hành trước khi đóng. |

## 17. Checklist thiết lập tiêu chí vào/ra cho dự án ERP

Trước khi phê duyệt kế hoạch triển khai, PM và các chủ sở hữu rà soát:

- [ ] Danh sách giai đoạn, cổng con, phụ thuộc và mốc chính được xác định theo phạm vi thực tế.
- [ ] Mỗi giai đoạn có **entry criteria và exit criteria** riêng; tiêu chí được duyệt trước khi thực hiện.
- [ ] Mỗi tiêu chí có ID, phạm vi, cách đo, bằng chứng, owner, approver và hạn.
- [ ] Đầu ra có phiên bản và trạng thái rõ: đang soạn, đã gửi, đang review, được chấp nhận hoặc bị trả lại.
- [ ] Các điều kiện bắt buộc về nghiệp vụ, dữ liệu, tài chính, tích hợp, bảo mật và tuân thủ được phân loại lỗi chặn.
- [ ] Các ngưỡng định lượng (nếu có) có mẫu số, cách tính, thời điểm đo và cơ sở phê duyệt.
- [ ] Có cách xử lý PASS, CONDITIONAL, HOLD, FAIL và điều kiện tái mở cổng.
- [ ] Có cơ chế change control để không tự sửa baseline hoặc tiêu chí sau khi đã có kết quả.
- [ ] Cổng SIT, UAT, migration, cutover/go-live và hypercare có owner chuyên môn phù hợp.
- [ ] Các giao dịch, dữ liệu và vai trò đang mở trong giai đoạn chuyển tiếp có phương án kiểm soát.
- [ ] Biên bản quyết định và hành động còn lại có thể truy vết tới bằng chứng và người ký.

**Kết quả cần đạt:** mỗi giai đoạn triển khai ERP có điều kiện vào rõ ràng, điều kiện ra có thể đo, bằng chứng đủ tin cậy và người có thẩm quyền chấp nhận. Khi một cổng chưa đạt, dự án biết chính xác thiếu gì, ai xử lý và ảnh hưởng đến kế hoạch; khi cổng được thông qua, nhóm tiếp theo có đủ đầu vào để tiếp tục mà không phải dựa vào giả định hoặc quyết định miệng.
