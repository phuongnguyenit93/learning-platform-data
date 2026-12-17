# Hướng dẫn người dùng và cập nhật kho tri thức từ lỗi lặp

## 1. Mục tiêu của bài học

Trong dịch vụ **ERP_IMPLEMENTATION**, công việc không kết thúc khi ERP được mở cho người dùng. Sau cutover, tổ chức bước vào giai đoạn hypercare để theo dõi giao dịch thực tế, hỗ trợ người dùng, xử lý lỗi phát sinh và ổn định quy trình. Nhiều câu hỏi ban đầu có thể lặp lại: không tìm thấy chức năng, nhập sai trường, không hiểu trạng thái chứng từ, thiếu quyền, dữ liệu chủ chưa đúng, interface bị pending hoặc báo cáo khác kỳ vọng.

Dịch vụ này bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Trong hypercare, tri thức từ lỗi lặp là cầu nối giữa kết quả kiểm thử/cutover với cách vận hành thực tế: các vấn đề được xác minh, hướng dẫn được chuẩn hóa và trách nhiệm được chuyển giao cho đội vận hành.

Nếu mỗi lần xảy ra đều được giải thích riêng trong chat hoặc qua điện thoại, tri thức sẽ nằm trong đầu một vài cá nhân. Người dùng tiếp tục hỏi cùng một câu, service desk phải phân loại lại từ đầu, key user quá tải và các nhóm hỗ trợ khó nhận ra nguyên nhân gốc. Kho tri thức giúp biến câu trả lời đã được xác minh thành hướng dẫn có thể tìm, dùng lại, cập nhật và kiểm soát.

**Hướng dẫn người dùng** là nội dung giúp người dùng thực hiện một nhiệm vụ hoặc xử lý một tình huống trong phạm vi được phép. **Kho tri thức (knowledge base)** là nơi lưu trữ có cấu trúc các bài hướng dẫn, quy trình, câu hỏi thường gặp, known issue và cách xử lý đã được kiểm chứng. **Lỗi lặp** là một vấn đề hoặc câu hỏi có cùng nguyên nhân hay cùng cách xử lý xuất hiện nhiều lần, ở một hoặc nhiều người dùng/đơn vị.

Bài học thuộc chương **Hypercare**, tập trung vào:

- Nhận diện và gom nhóm lỗi lặp từ ticket, cuộc gọi, chat và phản hồi key user.
- Phân biệt câu hỏi thao tác, lỗi dữ liệu, quyền truy cập, cấu hình, tích hợp và defect.
- Xác minh nguyên nhân, phạm vi ảnh hưởng và workaround trước khi viết hướng dẫn.
- Xây dựng bài knowledge có cấu trúc, dễ tìm, dễ làm theo và có giới hạn an toàn.
- Duyệt nội dung theo chủ sở hữu nghiệp vụ, ứng dụng, dữ liệu và bảo mật.
- Quản lý phiên bản, ngày hiệu lực, liên kết ticket và thu hồi nội dung lỗi thời.
- Đưa hướng dẫn trở lại kênh hỗ trợ, đào tạo key user và người dùng.
- Đo hiệu quả bằng tỷ lệ tự phục vụ, lỗi tái diễn, ticket và chất lượng xử lý.

Sau bài học, người học có thể:

1. Thiết lập quy trình chuyển lỗi lặp thành bài tri thức đã xác minh.
2. Phân loại ticket theo nguyên nhân và định tuyến đúng nhóm.
3. Viết hướng dẫn theo nhiệm vụ với điều kiện, bước làm, kết quả và ngoại lệ.
4. Xác định ai có quyền duyệt và ai chịu trách nhiệm cập nhật bài.
5. Phát hành, tìm kiếm, phản hồi và cập nhật bài theo vòng đời.
6. Nhận biết khi nào phải dừng hướng dẫn tự xử lý và chuyển cấp.
7. Đo mức độ sử dụng và tác động của kho tri thức trong hypercare.

**Nguyên tắc:** Chỉ đưa vào kho tri thức cách xử lý đã được xác minh, được người có thẩm quyền duyệt và phù hợp với phiên bản ERP đang vận hành. Một workaround chưa rõ tác động hoặc vượt quyền người dùng không được biến thành hướng dẫn chính thức chỉ vì nó đã giúp một ticket đóng nhanh.

## 2. Vì sao lỗi lặp cần được quản lý bằng tri thức?

Trong giai đoạn đầu sau go-live, số lượng ticket thường tăng vì người dùng làm quen với quy trình, dữ liệu và giao diện mới. Không phải ticket nào cũng là defect. Nhiều ticket là câu hỏi về thao tác hoặc điểm kiểm soát chưa được truyền đạt đủ.

Nếu không có cơ chế tri thức:

- Người dùng hỏi lại cùng một câu qua nhiều kênh.
- Key user và service desk phải giải thích thủ công.
- Các câu trả lời khác nhau gây thao tác không nhất quán.
- Workaround không được duyệt có thể lan rộng.
- Nhóm hỗ trợ khó phân biệt lỗi đơn lẻ với vấn đề hệ thống.
- Kiến thức bị mất khi chuyên gia dự án hoặc vendor rời hypercare.
- Người dùng mới không có tài liệu để tự học.

Kho tri thức tạo ra một vòng lặp cải tiến:

1. Thu thập tín hiệu từ ticket và người dùng.
2. Phân tích tần suất, tác động và nguyên nhân.
3. Xác minh cách xử lý với SME/process owner.
4. Viết bài và duyệt.
5. Phát hành tới đúng nhóm người dùng.
6. Theo dõi lượt xem, phản hồi và lỗi tái diễn.
7. Cập nhật, thay thế hoặc thu hồi khi quy trình thay đổi.

Tri thức không thay thế việc sửa lỗi gốc. Nếu nhiều người gặp cùng một lỗi cấu hình, bài hướng dẫn có thể giúp giảm gián đoạn tạm thời, nhưng vấn đề vẫn cần được xử lý bằng defect/problem/change management.

## 3. Phạm vi tri thức trong hypercare ERP

Kho tri thức cần bao phủ các chủ đề mà người dùng và đội hỗ trợ thường gặp trong triển khai ERP:

| Nhóm tri thức | Ví dụ |
| --- | --- |
| Điều hướng và thao tác | Tìm màn hình, lọc danh sách, lưu chứng từ |
| Quy trình nghiệp vụ | PR/PO, GR, invoice matching, SO, delivery, close |
| Trạng thái chứng từ | Draft, pending approval, posted, blocked, reversed |
| Dữ liệu chủ | Customer, vendor, item, UOM, warehouse, chart of accounts |
| Quyền truy cập | Không thấy chức năng, thiếu company/warehouse scope |
| Báo cáo | Chọn kỳ, bộ lọc, currency, drill-down và export |
| Tích hợp | Message pending, rejected, duplicate, timeout |
| Di chuyển dữ liệu | Cách tra cứu dữ liệu đã nạp, mapping và sai lệch |
| Thiết bị/hiện trường | Máy quét, máy in nhãn, terminal kho |
| Hỗ trợ và sự cố | Cách tạo ticket, mức độ ưu tiên, escalation |
| Known issue | Vấn đề đã biết, tác động và workaround được duyệt |
| Thay đổi quy trình | Release note, thay đổi trường, approval hoặc quyền |

Nội dung phải phù hợp vai trò, pháp nhân, địa điểm, phiên bản và quyền truy cập. Hướng dẫn cho AP không mặc nhiên áp dụng cho AR; thao tác ở kho này có thể khác kho khác do cấu hình và quyền.

## 4. Phân biệt câu hỏi, lỗi lặp, known issue, problem và defect

Phân loại đúng giúp tránh dùng bài hướng dẫn để che giấu lỗi hệ thống.

| Loại | Đặc điểm | Cách xử lý |
| --- | --- | --- |
| **How-to question** | Người dùng chưa biết thao tác hoặc quy tắc | Trả lời bằng bài hướng dẫn đã duyệt hoặc tạo bài mới nếu thiếu |
| **User error** | Thao tác/dữ liệu nhập không đúng hướng dẫn | Hướng dẫn sửa theo quy trình, xem xét đào tạo bổ sung |
| **Data issue** | Master/transaction data sai hoặc thiếu | Chuyển data owner/steward, sửa bằng quy trình kiểm soát |
| **Access issue** | Role, scope, account hoặc xác thực không phù hợp | Chuyển IAM/security theo access request |
| **Configuration issue** | Cấu hình không khớp thiết kế hoặc đơn vị | Chuyển functional/application support |
| **Integration issue** | Message, mapping, endpoint hoặc trạng thái đối tác lỗi | Chuyển integration support và đối soát hệ đích |
| **Defect** | Sản phẩm không hoạt động theo thiết kế/đặc tả | Tạo defect, tái hiện, kiểm thử và chuyển vendor/product team |
| **Problem** | Nguyên nhân gốc của một hoặc nhiều incident chưa được xử lý triệt để | Problem management, root-cause analysis và corrective action |
| **Known issue** | Vấn đề đã được xác nhận, có phạm vi/tác động và hướng xử lý tạm thời | Công bố có kiểm soát, theo dõi fix và ngày xem xét |
| **Change request** | Yêu cầu thay đổi thiết kế hoặc quy trình | Đánh giá tác động, phê duyệt và quản lý change |

### 4.1. Khi nào một lỗi được coi là lặp?

Không chỉ đếm tiêu đề ticket giống nhau. Cần so sánh:

- Triệu chứng và mã lỗi.
- Bước thao tác và điều kiện đầu vào.
- Vai trò, pháp nhân, kho hoặc loại chứng từ.
- Phiên bản ứng dụng và thời điểm xảy ra.
- Nguyên nhân đã xác minh.
- Cách khắc phục và kết quả.

Hai ticket có cùng thông báo nhưng nguyên nhân khác nhau không nên gộp thành một bài. Ngược lại, một lỗi có thể xuất hiện với nhiều thông báo khác nhau nhưng cùng một nguyên nhân gốc.

### 4.2. Ngưỡng tạo bài tri thức

Doanh nghiệp có thể đặt ngưỡng theo tần suất, tác động và mức độ lặp. Ví dụ, cùng một câu hỏi xuất hiện nhiều lần trong một tuần có thể đưa vào backlog tri thức. Tuy nhiên, một lỗi duy nhất nhưng ảnh hưởng thanh toán, chốt sổ, an toàn dữ liệu hoặc nhiều địa điểm có thể cần bài known issue ngay sau khi xác minh.

Không dùng một ngưỡng số lượng cố định cho mọi loại vấn đề. Ưu tiên dựa trên rủi ro và tác động nghiệp vụ.

## 5. Nguồn phát hiện lỗi lặp

Tín hiệu có thể đến từ:

- Ticket service desk và incident system.
- Chat hỗ trợ, cuộc gọi và email được phép lưu vào quy trình.
- Báo cáo của key user/floor walker.
- War room và hypercare daily review.
- Defect log từ UAT, SIT và cutover rehearsal.
- Monitoring, interface log và batch/job failure.
- Kết quả reconciliation và báo cáo ngoại lệ.
- Phản hồi trực tiếp sau lớp đào tạo.
- Tìm kiếm không có kết quả hoặc người dùng xem bài nhưng vẫn mở ticket.

### 5.1. Chuẩn hóa dữ liệu ticket

Ticket nên có các trường tối thiểu:

- Ticket ID, ngày giờ và kênh tiếp nhận.
- Người báo, đơn vị, pháp nhân, địa điểm và vai trò.
- Module/quy trình và loại chứng từ.
- Môi trường và phiên bản.
- Triệu chứng, mã lỗi và mức độ ảnh hưởng.
- Các bước tái hiện và kết quả mong đợi/thực tế.
- Business key/document ID đã được mask phù hợp.
- Ảnh/log/message ID nếu cần và được phép.
- Nhóm xử lý, nguyên nhân và cách khắc phục.
- Có bài knowledge liên quan hay chưa.
- Trạng thái, thời gian xử lý và người xác nhận.

Không thu thập mật khẩu, token, thông tin ngân hàng đầy đủ hoặc dữ liệu cá nhân không cần thiết chỉ để viết bài hướng dẫn.

## 6. Quy trình chuyển lỗi lặp thành bài tri thức

Một quy trình mẫu:

1. **Detect:** nhận diện ticket/câu hỏi có dấu hiệu lặp.
2. **Cluster:** gom theo triệu chứng, quy trình, nguyên nhân và điều kiện.
3. **Prioritize:** đánh giá tần suất, mức ảnh hưởng, phạm vi và rủi ro.
4. **Investigate:** tái hiện và xác định nguyên nhân.
5. **Validate:** SME/process owner xác nhận cách xử lý và giới hạn.
6. **Draft:** viết bài theo template.
7. **Review:** kiểm tra nghiệp vụ, kỹ thuật, quyền và ngôn ngữ.
8. **Approve:** người có thẩm quyền phê duyệt.
9. **Publish:** phát hành đúng nhóm, phiên bản và kênh.
10. **Communicate:** hướng dẫn key user, service desk và người dùng.
11. **Measure:** theo dõi hiệu quả và phản hồi.
12. **Maintain:** cập nhật, thay thế hoặc thu hồi.

~~~mermaid
flowchart TD
    A["Ticket / phản hồi / monitoring"] --> B["Gom nhóm lỗi có cùng nguyên nhân"]
    B --> C{"Đã xác minh nguyên nhân?"}
    C -->|Chưa| D["Điều tra, tái hiện, chuyển Problem/Defect"]
    D --> C
    C -->|Rồi| E["Soạn bài theo template"]
    E --> F["SME + owner rà soát"]
    F --> G{"Được duyệt?"}
    G -->|Không| E
    G -->|Có| H["Phát hành và thông báo"]
    H --> I["Key user / service desk / người dùng áp dụng"]
    I --> J["Đo lượt dùng, ticket lặp và phản hồi"]
    J --> K{"Còn đúng và hiệu quả?"}
    K -->|Có| I
    K -->|Cần sửa| E
    K -->|Hết hiệu lực| L["Thu hồi / thay thế / lưu trữ"]
~~~

## 7. Gom nhóm và ưu tiên lỗi lặp

### 7.1. Các trường phân nhóm

- Module: Finance, Procurement, Sales, Inventory, Manufacturing, HR.
- Quy trình: P2P, O2C, R2R, Plan-to-Produce.
- Loại: thao tác, dữ liệu, quyền, cấu hình, tích hợp, defect.
- Triệu chứng/mã lỗi.
- Root cause hoặc giả thuyết nguyên nhân.
- Phạm vi: một người, một đơn vị, nhiều pháp nhân hay toàn hệ thống.
- Tần suất và xu hướng.
- Mức độ ảnh hưởng và khả năng có workaround an toàn.

### 7.2. Ưu tiên

Một ma trận tham khảo:

| Ưu tiên | Tiêu chí | Hành động |
| --- | --- | --- |
| Critical | Ảnh hưởng tài chính, dữ liệu, bảo mật hoặc quy trình trọng yếu diện rộng | Incident/problem ngay; bài hướng dẫn chỉ khi có workaround được duyệt |
| High | Nhiều người/đơn vị bị ảnh hưởng hoặc lặp thường xuyên | Ưu tiên điều tra và phát hành hướng dẫn/known issue |
| Medium | Ảnh hưởng giới hạn, có cách xử lý an toàn | Bổ sung FAQ/job aid và đào tạo |
| Low | Câu hỏi ít ảnh hưởng hoặc cải tiến tiện ích | Đưa vào backlog tri thức |

Tần suất cao không tự động đồng nghĩa mức độ nghiêm trọng cao. Một lỗi xuất hiện một lần nhưng làm sai thanh toán vẫn cần ưu tiên hơn nhiều câu hỏi giao diện.

### 7.3. Ví dụ bảng backlog tri thức

| ID | Chủ đề | Ticket liên quan | Nguyên nhân | Ưu tiên | Owner |
| --- | --- | --- | --- | --- | --- |
| KB-CAND-01 | Không thấy PO chờ duyệt | INC-101, INC-108, INC-119 | Bộ lọc trạng thái và scope | Medium | Procurement SME |
| KB-CAND-02 | GR bị từ chối do UOM | INC-104, INC-110 | UOM không khớp master | High | Warehouse/Data owner |
| KB-CAND-03 | Invoice không match | INC-115, INC-121 | Lệch PO/GR và tolerance | High | AP lead |
| KB-CAND-04 | Message WMS pending | INC-125, INC-127 | Consumer/endpoint chưa xác nhận | High | Integration lead |

Đây là ví dụ minh họa. ID, dữ liệu và nguyên nhân thực tế phải lấy từ ticket đã xác minh.

## 8. Điều tra và xác minh nguyên nhân

Không viết bài từ một giả thuyết chưa kiểm tra. Trước khi tạo hướng dẫn, nhóm xử lý cần xác định:

- Triệu chứng có thể tái hiện không?
- Điều kiện nào khiến lỗi xảy ra?
- Ai bị ảnh hưởng và trong phạm vi nào?
- Nguyên nhân là thao tác, dữ liệu, quyền, cấu hình, tích hợp hay sản phẩm?
- Cách xử lý có được nhà cung cấp hỗ trợ không?
- Workaround có làm thay đổi số dư, trạng thái, approval hoặc dữ liệu không?
- Có nguy cơ tạo duplicate hoặc bỏ qua kiểm soát không?
- Cần phê duyệt của ai?
- Khi nào phải dừng tự xử lý và escalation?

### 8.1. Dùng môi trường phù hợp

Tái hiện trong sandbox/test hoặc môi trường được phép. Không thử workaround rủi ro trực tiếp trên production chỉ để viết bài. Dùng dữ liệu đã mask và ghi lại phiên bản hệ thống, role, điều kiện đầu vào.

### 8.2. Xác minh kết quả

Một cách xử lý chỉ được coi là đã xác minh khi:

1. Người có chuyên môn tái hiện được triệu chứng.
2. Cách xử lý tạo ra kết quả mong đợi.
3. Không gây tác động phụ không chấp nhận được.
4. Được kiểm tra với các biến thể liên quan.
5. Có owner nghiệp vụ/kỹ thuật xác nhận.
6. Có giới hạn và điều kiện dừng rõ ràng.

### 8.3. Không nhầm symptom với root cause

Ví dụ: “Không thấy nút Post” có thể do role thiếu quyền, kỳ kế toán đóng, trạng thái chứng từ không hợp lệ hoặc bộ lọc màn hình. Bài hướng dẫn chỉ cách bật bộ lọc sẽ không giải quyết trường hợp thiếu quyền hay kỳ đã đóng.

## 9. Cấu trúc chuẩn của một bài knowledge

Một bài hướng dẫn nên giúp người đọc trả lời nhanh: bài này dành cho ai, khi nào dùng, cần gì trước khi bắt đầu, làm như thế nào, kết quả đúng là gì và khi nào cần dừng.

### 9.1. Metadata

- Knowledge ID.
- Tiêu đề mô tả triệu chứng hoặc nhiệm vụ.
- Module/quy trình.
- Nhóm người dùng và role.
- Phiên bản ERP/địa điểm/pháp nhân nếu có khác biệt.
- Loại bài: how-to, FAQ, known issue, troubleshooting, SOP.
- Owner, reviewer, approver.
- Version, ngày phát hành, ngày xem xét tiếp theo.
- Trạng thái: Draft, In Review, Published, Superseded, Retired.
- Ticket/problem/change liên quan.

### 9.2. Nội dung

1. **Mục đích:** giải quyết vấn đề nào.
2. **Đối tượng:** ai được sử dụng.
3. **Triệu chứng/điều kiện:** dấu hiệu nhận biết.
4. **Điều kiện tiên quyết:** quyền, trạng thái chứng từ, dữ liệu và môi trường.
5. **Nguyên nhân đã xác minh:** giải thích ngắn gọn.
6. **Cách thực hiện:** từng bước theo thứ tự.
7. **Kết quả mong đợi:** trạng thái, dữ liệu hoặc màn hình đúng.
8. **Ngoại lệ:** trường hợp không áp dụng.
9. **Không được làm:** thao tác có rủi ro hoặc ngoài thẩm quyền.
10. **Escalation:** thông tin cần gửi và nhóm tiếp nhận.
11. **Liên kết:** SOP, quy trình, bài liên quan, ticket/problem.

## 10. Viết hướng dẫn theo nhiệm vụ

### 10.1. Tiêu đề dễ tìm

Ưu tiên tiêu đề mô tả hành động hoặc triệu chứng mà người dùng thường tìm:

- “Cách tìm PO đang chờ duyệt theo pháp nhân”.
- “Xử lý GR bị từ chối do đơn vị tính không khớp”.
- “Kiểm tra invoice chưa match với PO và GR”.
- “Tra cứu message WMS đang pending và tạo ticket”.

Tránh tiêu đề quá chung như “Lỗi ERP”, “Hướng dẫn hệ thống” hoặc “Các vấn đề thường gặp”.

### 10.2. Viết từng bước có thể thực hiện

Mỗi bước nên:

- Bắt đầu bằng một hành động rõ ràng.
- Nêu đúng tên menu/trường theo phiên bản.
- Chỉ ra dữ liệu cần nhập hoặc điều kiện cần kiểm tra.
- Nêu kết quả mong đợi sau bước.
- Dùng ảnh chụp đã che dữ liệu nhạy cảm khi thực sự hữu ích.
- Có nhánh riêng cho ngoại lệ.

Không viết “kiểm tra lại dữ liệu” mà không nói kiểm tra trường nào, so với nguồn nào và điều kiện nào được xem là đạt.

### 10.3. Phân biệt hướng dẫn và quyết định nghiệp vụ

Hướng dẫn thao tác có thể chỉ cách xem trạng thái hoặc tạo ticket. Hướng dẫn không được tự quyết định:

- Có được bỏ qua bước phê duyệt không.
- Có được thay đổi ngày hạch toán không.
- Có được sửa giá, số lượng hoặc đối tác không.
- Có được gửi lại payment/message không.
- Có được mở kỳ hoặc điều chỉnh tồn kho không.

Những quyết định này thuộc process owner, data owner, Finance hoặc người có thẩm quyền theo governance.

## 11. Mẫu bài hướng dẫn dùng trong kho tri thức

~~~text
KNOWLEDGE ID:
TITLE:
STATUS / VERSION:
MODULE / PROCESS:
AUDIENCE / ROLE:
ERP VERSION / SITE / LEGAL ENTITY:
OWNER:
REVIEWER / APPROVER:
RELATED TICKETS / PROBLEM / CHANGE:
LAST REVIEW / NEXT REVIEW:

PURPOSE:
SYMPTOM / WHEN TO USE:
PRECONDITIONS:
VERIFIED CAUSE:
STEPS:
EXPECTED RESULT:
EXCEPTIONS / NOT APPLICABLE:
DO NOT:
WHEN TO STOP:
ESCALATION GROUP:
INFORMATION TO INCLUDE IN TICKET:
RELATED ARTICLES / SOP:
CHANGE HISTORY:
~~~

Mẫu cần được điều chỉnh theo công cụ knowledge management của doanh nghiệp. Các trường owner, approver, version và trạng thái không nên bỏ vì chúng bảo đảm trách nhiệm và tính cập nhật.

## 12. Ví dụ bài hướng dẫn: PO không xuất hiện trong danh sách chờ duyệt

### 12.1. Mục đích và phạm vi

Bài hướng dẫn dành cho người duyệt PO có quyền truy cập danh sách chứng từ theo pháp nhân và tổ chức được giao.

### 12.2. Triệu chứng

Người duyệt nhận thông báo có PO cần xử lý nhưng không tìm thấy PO trong danh sách công việc.

### 12.3. Kiểm tra theo thứ tự

1. Xác nhận đang đăng nhập đúng tài khoản cá nhân.
2. Kiểm tra pháp nhân/company và phạm vi tổ chức được cấp.
3. Xóa hoặc điều chỉnh bộ lọc ngày, trạng thái và người được giao.
4. Tra cứu bằng PO number nếu người báo cung cấp.
5. Kiểm tra trạng thái PO: Draft, Submitted, Pending Approval, Rejected, Approved hoặc Cancelled theo cấu hình.
6. Kiểm tra người duyệt hiện tại và delegation/assignment đã được phê duyệt.
7. Nếu PO vẫn không hiển thị, ghi ticket kèm PO number, pháp nhân, thời điểm và ảnh đã mask.

### 12.4. Kết quả mong đợi

Nếu PO ở trạng thái Pending Approval và thuộc phạm vi được cấp, người duyệt có thể mở chứng từ và xem thông tin cần phê duyệt.

### 12.5. Khi phải escalation

- PO thuộc pháp nhân khác hoặc người dùng không có scope: chuyển IAM/manager xác minh quyền.
- PO không có approval task: chuyển Procurement functional support kiểm tra workflow.
- PO đã được người khác xử lý: xác nhận audit/status trước khi thao tác.
- Có dấu hiệu workflow hoặc dữ liệu bị lỗi: tạo incident/defect, không tạo PO thay thế.

Không yêu cầu người dùng dùng tài khoản của đồng nghiệp để tìm PO. Không tự chuyển người duyệt hoặc bỏ qua approval.

## 13. Ví dụ bài hướng dẫn: GR bị từ chối do UOM không khớp

### 13.1. Mục đích

Hỗ trợ nhân viên kho nhận diện lỗi đơn vị tính khi ghi nhận goods receipt.

### 13.2. Kiểm tra

1. Mở PO và xác nhận item, số lượng đặt và UOM.
2. So sánh UOM trên chứng từ giao hàng với UOM được phép nhận.
3. Kiểm tra conversion factor nếu quy trình và master data cho phép quy đổi.
4. Kiểm tra item/plant/warehouse có cấu hình đúng.
5. Nếu UOM trên PO hoặc master sai, dừng GR và tạo ticket cho procurement/data steward.
6. Chỉ tiếp tục khi nguồn dữ liệu và cách quy đổi được xác nhận.

### 13.3. Kết quả mong đợi

GR ghi đúng item, quantity, UOM, warehouse/bin và tham chiếu PO; tồn kho tăng theo đơn vị chuẩn đã được phê duyệt.

### 13.4. Không được làm

- Không tự đổi UOM để vượt validation.
- Không nhập số lượng quy đổi bằng phỏng đoán.
- Không tạo GR thứ hai khi chưa kiểm tra trạng thái lần gửi trước.
- Không điều chỉnh tồn kho trực tiếp ngoài quy trình.

## 14. Ví dụ bài hướng dẫn: invoice không match với PO/GR

### 14.1. Triệu chứng

AP nhận hóa đơn nhưng hệ thống báo lệch số lượng, đơn giá, thuế hoặc chưa có GR tham chiếu.

### 14.2. Trình tự kiểm tra

1. Xác nhận supplier, invoice number, currency và company code.
2. Mở PO liên quan và kiểm tra item/quantity/price.
3. Kiểm tra GR đã được ghi nhận, đúng số lượng và UOM.
4. So sánh invoice line với PO/GR theo tolerance được phê duyệt.
5. Kiểm tra credit note, return hoặc invoice đã được ghi nhận trước đó.
6. Ghi rõ trường lệch và số tiền; không sửa số liệu nguồn để làm cho khớp.
7. Chuyển AP lead/Procurement/Warehouse theo loại sai lệch.

### 14.3. Khi nào không được tự xử lý?

Nếu invoice đã post, payment đã phát hoặc có nguy cơ ghi nhận trùng, dừng và kiểm tra trạng thái trước. Việc thay đổi tolerance, supplier, giá hoặc kỳ hạch toán cần người có thẩm quyền.

## 15. Ví dụ bài hướng dẫn: message WMS đang pending

### 15.1. Triệu chứng

ERP đã tạo yêu cầu gửi sang WMS nhưng chưa có trạng thái cuối hoặc người dùng không biết WMS đã xử lý chưa.

### 15.2. Kiểm tra

1. Ghi nhận document/business key, interface, message ID và thời điểm.
2. Kiểm tra trạng thái message trong màn hình/portal được phép.
3. Phân biệt Pending, Sent, Acknowledged, Rejected, Failed và Unknown theo định nghĩa tích hợp.
4. Tra cứu trạng thái tại WMS qua nhóm integration support.
5. Nếu WMS đã xử lý, không gửi lại chỉ vì ERP chưa cập nhật ACK.
6. Nếu chưa xử lý và đã xác minh an toàn, integration support thực hiện replay theo runbook.
7. Nếu chưa rõ trạng thái đích, giữ Unknown và escalation.

### 15.3. Kết quả mong đợi

ERP và WMS có cùng trạng thái nghiệp vụ hoặc có ngoại lệ được ghi nhận với owner. Message replay phải bảo đảm idempotency/deduplication.

Key user không tự restart consumer, sửa offset, xóa queue hoặc replay message production.

## 16. Kiểm soát workaround và known issue

Workaround có thể giúp duy trì hoạt động trong lúc chờ fix, nhưng cần kiểm soát.

Một known issue được phát hành cần:

- Mô tả triệu chứng và phạm vi bị ảnh hưởng.
- Phiên bản/địa điểm/pháp nhân liên quan.
- Nguyên nhân đã biết hoặc trạng thái điều tra.
- Workaround được xác minh và người phê duyệt.
- Rủi ro còn lại và điều kiện không được áp dụng.
- Ticket/problem/defect liên quan.
- Người chịu trách nhiệm và ngày xem xét.
- Kế hoạch fix hoặc thời điểm cập nhật tiếp theo.

### 16.1. Phân loại workaround

- **Safe self-service:** người dùng có thể thực hiện trong quyền hiện có.
- **Key-user assisted:** cần key user hướng dẫn/kiểm tra.
- **Support controlled:** chỉ L2/L3 thực hiện.
- **Business approval required:** cần process owner/Finance/data owner duyệt.
- **Not permitted:** không được sử dụng vì rủi ro.

Không hướng dẫn người dùng chỉnh trực tiếp database, thay đổi role, sửa mapping production hoặc bỏ qua kiểm soát tài chính.

## 17. Duyệt nội dung và trách nhiệm

Một bài knowledge có thể cần nhiều loại xác nhận:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Knowledge author** | Tổng hợp ticket, viết bản nháp và dẫn nguồn |
| **Key user** | Kiểm tra tính dễ hiểu và khả năng áp dụng tại đơn vị |
| **Functional SME** | Xác minh thao tác, trạng thái và cấu hình nghiệp vụ |
| **Process owner** | Duyệt quy tắc, kiểm soát và ngoại lệ nghiệp vụ |
| **Data owner/steward** | Duyệt hướng dẫn sửa/đối chiếu dữ liệu |
| **Integration lead** | Duyệt hướng dẫn message, queue và replay |
| **Security/IAM** | Duyệt nội dung liên quan quyền, định danh và dữ liệu nhạy cảm |
| **Knowledge manager** | Kiểm tra cấu trúc, metadata, version và phát hành |
| **Service desk lead** | Đảm bảo bài phù hợp phân loại và quy trình ticket |

Không phải bài nào cũng cần tất cả vai trò. Người duyệt phải phù hợp loại rủi ro. Bài về thao tác lọc danh sách có thể cần SME và knowledge manager; bài về payment, posting hoặc access cần owner chuyên môn tương ứng.

### 17.1. Trạng thái vòng đời

| Trạng thái | Ý nghĩa |
| --- | --- |
| Draft | Đang soạn, chưa dùng để hướng dẫn chính thức |
| In Review | Đang chờ SME/owner xác minh |
| Approved | Đã duyệt, chờ phát hành hoặc đã đủ điều kiện phát hành |
| Published | Đang có hiệu lực |
| Review Due | Đến hạn rà soát |
| Superseded | Được thay bằng phiên bản/bài khác |
| Retired | Hết hiệu lực, không dùng nữa |

Chỉ nội dung Published mới được dùng làm hướng dẫn chuẩn. Bản Draft/In Review không nên xuất hiện trong kết quả tìm kiếm dành cho người dùng cuối.

## 18. Quản lý phiên bản và ngày rà soát

### 18.1. Khi nào cần cập nhật?

- Thay đổi màn hình, tên trường hoặc menu.
- Thay đổi quy trình, approval hoặc role.
- Thay đổi mapping/master data.
- Fix defect hoặc thay workaround.
- Thay đổi interface/API hoặc trạng thái message.
- Thay đổi pháp nhân, kho hoặc phạm vi áp dụng.
- Có phản hồi bài hướng dẫn gây hiểu nhầm.
- Ticket lặp lại dù người dùng đã làm theo bài.

### 18.2. Quy tắc version

- Sửa lỗi chính tả không ảnh hưởng nghĩa có thể tăng patch version theo policy.
- Thay đổi bước thao tác, điều kiện hoặc kết quả cần version mới và review lại.
- Thay đổi kiểm soát, dữ liệu hoặc quyền cần phê duyệt của owner.
- Bản cũ được đánh dấu Superseded và liên kết tới bản mới.
- Lưu lịch sử thay đổi, người duyệt và ngày hiệu lực.

### 18.3. Review định kỳ

Mỗi bài cần ngày review tiếp theo. Bài về quy trình tài chính, quyền, payment và tích hợp có thể cần chu kỳ rà soát ngắn hơn bài điều hướng cơ bản. Chu kỳ do knowledge governance quy định theo rủi ro và tốc độ thay đổi.

Không để bài quá hạn review tiếp tục được xem là chuẩn mà không có đánh giá.

## 19. Tìm kiếm và phân loại kho tri thức

Kho tri thức nên hỗ trợ tìm theo:

- Từ khóa triệu chứng và mã lỗi.
- Tên giao dịch/chứng từ.
- Module và quy trình.
- Vai trò người dùng.
- Địa điểm/pháp nhân.
- Loại vấn đề.
- Trạng thái Published.
- Phiên bản hoặc ngày cập nhật.

### 19.1. Metadata và tag

Ví dụ tag:

- Module: AP, AR, GL, Procurement, Inventory, Sales, Production.
- Process: P2P, O2C, R2R, Plan-to-Produce.
- Issue type: How-to, Data, Access, Integration, Defect.
- Role: Requester, Approver, Buyer, Warehouse, Accountant.
- Site/entity: theo danh mục được quản lý.

Tránh tạo quá nhiều tag đồng nghĩa hoặc viết tắt tùy tiện khiến kết quả tìm kiếm bị phân mảnh.

### 19.2. Liên kết bài liên quan

Một bài nên liên kết tới:

- SOP hoặc quy trình gốc.
- Bài prerequisite.
- Known issue/defect.
- Form tạo ticket.
- Bài xử lý bước tiếp theo.
- Bài cho vai trò khác trong cùng quy trình.

Ví dụ, bài GR UOM có thể liên kết tới hướng dẫn kiểm tra PO, item master và xử lý invoice matching.

## 20. Phát hành và truyền thông hướng dẫn

### 20.1. Đưa bài tới đúng người

Không gửi mọi bài cho toàn doanh nghiệp. Phân phối theo:

- Role và quy trình liên quan.
- Pháp nhân, nhà máy, kho và ca làm.
- Nhóm người dùng bị ảnh hưởng.
- Mức độ khẩn của known issue.
- Ngày hiệu lực và phiên bản.

### 20.2. Kênh truyền thông

- Knowledge portal/search.
- Service desk suggested article.
- Key-user channel.
- Hypercare daily briefing.
- Email/announcement đã duyệt.
- LMS hoặc khóa đào tạo bổ sung.
- QR/link tại nơi làm việc nếu phù hợp.

### 20.3. Mẫu thông báo

~~~text
[KNOWLEDGE UPDATE]
Knowledge ID / Version:
Title:
Applies to:
Effective from:
What changed:
When to use:
Required action:
Do not:
Escalation contact/group:
Related ticket/problem:
Owner:
~~~

Thông báo cần nêu rõ thay đổi và hành động người dùng phải thực hiện. Không chỉ gửi link mà không giải thích ai cần đọc và từ khi nào.

## 21. Hướng dẫn key user và service desk sử dụng kho tri thức

### 21.1. Key user

Key user cần được hướng dẫn:

- Tìm bài theo triệu chứng và quy trình.
- Kiểm tra trạng thái Published và version.
- Xác nhận bài áp dụng đúng pháp nhân/role.
- Hướng dẫn người dùng theo từng bước.
- Không tự ý sửa nội dung đã duyệt.
- Gửi feedback khi bước không khớp thực tế.
- Tạo ticket khi nguyên nhân khác hoặc hướng dẫn không giải quyết được.
- Đề xuất bài mới nếu vấn đề lặp nhưng chưa có tri thức.

### 21.2. Service desk

Service desk nên:

- Tìm bài trước khi xử lý câu hỏi thường gặp.
- Gắn Knowledge ID vào ticket khi đã dùng bài.
- Ghi rõ người dùng có làm theo được không.
- Không đóng ticket chỉ vì đã gửi link.
- Chuyển ticket nếu bài không áp dụng hoặc không hiệu quả.
- Báo knowledge owner khi có nội dung sai/lỗi thời.

### 21.3. Người dùng cuối

Người dùng cần biết:

- Cách tìm bài trong portal.
- Cách xác định bài có áp dụng cho vai trò của mình.
- Cách kiểm tra phiên bản/ngày hiệu lực.
- Khi nào có thể tự làm và khi nào cần dừng.
- Cách gửi phản hồi hoặc tạo ticket.

### 21.4. Luồng hỗ trợ L1–L3

- **Key user/local support:** giải thích thao tác chuẩn, kiểm tra điều kiện đầu vào và chỉ dẫn tới bài Published.
- **L1/service desk:** ghi nhận ticket, kiểm tra thông tin cơ bản, tìm bài liên quan, gắn Knowledge ID và định tuyến.
- **L2/functional-technical support:** điều tra quy trình, cấu hình, dữ liệu, quyền và tích hợp; xác minh nguyên nhân hoặc workaround.
- **L3/vendor/product specialist:** xử lý defect sản phẩm, lỗi nền tảng hoặc vấn đề cần nhà cung cấp.
- **Process/data owner và Security/IAM:** quyết định nghiệp vụ, dữ liệu và quyền theo thẩm quyền.

Ticket phải có một owner theo dõi đến khi đóng. Chuyển cấp không đồng nghĩa chuyển trách nhiệm cập nhật người dùng; L1 hoặc service desk vẫn giữ liên lạc theo quy trình incident management. Mỗi lần dùng bài tri thức cần ghi nhận bài/version, kết quả và lý do chuyển cấp nếu hướng dẫn không giải quyết được.

## 22. Quản lý phản hồi và cập nhật bài

Phản hồi phải được xử lý thành action cụ thể.

| Phản hồi | Hành động |
| --- | --- |
| Không tìm thấy bài | Bổ sung từ khóa/tag hoặc cải thiện tiêu đề |
| Không hiểu bước | Viết lại, thêm ảnh hoặc ví dụ |
| Bước không đúng màn hình | Xác minh version/site và cập nhật |
| Hướng dẫn không giải quyết | Điều tra nguyên nhân khác hoặc mở problem |
| Workaround không an toàn | Gỡ/đánh dấu bài và thông báo ngay |
| Nhiều ticket vẫn lặp | Kiểm tra chất lượng bài và nguyên nhân gốc |
| Quy trình đã đổi | Supersede/retire bài cũ và đào tạo lại |

Không chỉnh sửa âm thầm bài đang Published nếu thay đổi làm đổi ý nghĩa hoặc bước nghiệp vụ. Dùng quy trình review và version control.

## 23. Đo lường hiệu quả kho tri thức

Không chỉ đo số lượng bài được tạo. Cần biết người dùng có tìm được, làm đúng và giảm được vấn đề lặp hay không.

### 23.1. Chỉ số chính

| Chỉ số | Ý nghĩa |
| --- | --- |
| Article coverage | Tỷ lệ nhóm lỗi lặp có bài tri thức phù hợp |
| Search success rate | Tỷ lệ tìm kiếm dẫn tới bài hữu ích |
| Article helpfulness | Tỷ lệ người dùng đánh giá bài hữu ích |
| Deflection rate | Tỷ lệ câu hỏi được giải quyết qua self-service mà không cần ticket |
| Reopen rate | Tỷ lệ ticket mở lại sau khi được hướng dẫn |
| Repeat incident rate | Tỷ lệ vấn đề cùng nguyên nhân tiếp tục xảy ra |
| Time to resolution | Thời gian từ tiếp nhận đến giải quyết |
| First contact resolution | Tỷ lệ giải quyết ở lần liên hệ đầu |
| Article freshness | Tỷ lệ bài còn hiệu lực và trong hạn review |
| Knowledge reuse | Tỷ lệ ticket có liên kết bài knowledge đã dùng |

### 23.2. Cách đọc số liệu

- Lượt xem cao có thể cho thấy bài hữu ích, nhưng cũng có thể do người dùng phải tra cứu nhiều vì giao diện khó.
- Deflection cao không tốt nếu người dùng tự xử lý sai mà không tạo ticket.
- Ticket giảm có thể do quy trình tốt hơn, nhưng cũng có thể do người dùng không biết cách yêu cầu hỗ trợ.
- Reopen thấp cần xem cùng mức độ hài lòng và kết quả nghiệp vụ.
- Bài được đánh giá hữu ích vẫn cần review khi hệ thống thay đổi.

### 23.3. Theo dõi theo nhóm

Phân tích theo module, site, role, ca làm và nguyên nhân. Ví dụ, lỗi UOM chỉ lặp ở một kho có thể là vấn đề master data địa phương; lỗi trên toàn hệ thống có thể liên quan cấu hình hoặc quy trình chuẩn.

## 24. Nhịp vận hành tri thức trong hypercare

Một nhịp làm việc tham khảo:

### Hằng ngày

- Service desk rà ticket lặp và câu hỏi mới.
- Key user báo vấn đề theo site/ca.
- Knowledge owner xem bài có phản hồi xấu hoặc hướng dẫn không còn đúng.
- War room ưu tiên lỗi có ảnh hưởng go-live/business.

### Hằng tuần

- Review top vấn đề theo tần suất và mức độ.
- Xác nhận root cause và trạng thái problem/defect.
- Phê duyệt bài mới hoặc thay đổi lớn.
- Rà bài quá hạn review.
- Cập nhật FAQ và kế hoạch đào tạo bổ sung.

### Khi có release/change

- Đánh giá bài bị ảnh hưởng.
- Cập nhật trước hoặc đồng thời ngày hiệu lực.
- Thông báo key user và service desk.
- Thu hồi hướng dẫn cũ khi cần.
- Kiểm tra lại các ticket dùng workaround trước đó.

## 25. Kết thúc hypercare và chuyển giao tri thức sang vận hành

Kho tri thức phải được bàn giao như một tài sản vận hành.

Điều kiện chuyển giao có thể gồm:

- Bài Published có owner và approver rõ.
- Known issue còn mở có workaround, risk và ngày review.
- Bài hết hiệu lực đã Superseded/Retired.
- Ticket/problem/defect liên quan được liên kết.
- Service desk và key user biết cách tìm, dùng và phản hồi bài.
- Có quy trình cập nhật khi release thay đổi giao diện/quy trình.
- Có người quản lý knowledge backlog trong BAU.
- Có báo cáo chỉ số và lịch review.
- Có quyền truy cập kho tri thức phù hợp.

Không đóng hypercare chỉ vì đã hết thời hạn hợp đồng nếu tri thức, ticket tồn đọng và trách nhiệm cập nhật chưa được bàn giao.

## 26. Rủi ro và kiểm soát

| Rủi ro | Hệ quả | Kiểm soát |
| --- | --- | --- |
| Viết bài từ giả thuyết | Người dùng làm sai theo hướng dẫn | Root-cause validation và SME approval |
| Gộp các lỗi khác nguyên nhân | Bài không áp dụng đúng trường hợp | Cluster theo nguyên nhân và điều kiện |
| Workaround vượt quyền | Sai dữ liệu, mất kiểm soát | Phân loại phạm vi và approval |
| Bài không có owner | Nội dung lỗi thời | Knowledge owner và review date |
| Bản nháp bị phát hành | Người dùng áp dụng cách xử lý chưa duyệt | Workflow trạng thái Published |
| Ảnh chứa dữ liệu thật | Rò rỉ thông tin | Mask dữ liệu và kiểm tra trước publish |
| Không version control | Hướng dẫn mâu thuẫn | Version, change history và supersede |
| Gửi bài cho sai nhóm | Người dùng làm theo hướng dẫn không phù hợp | Role/site/entity targeting |
| Đóng ticket chỉ bằng link | Vấn đề thật chưa được giải quyết | Xác nhận kết quả và reopen rule |
| Không theo dõi lỗi tái diễn | Bài không hiệu quả vẫn tồn tại | Repeat incident metric |
| Dùng knowledge thay defect fix | Lỗi gốc kéo dài | Problem/defect ownership |
| Không bàn giao BAU | Tri thức mất sau hypercare | Handover owner, backlog và review cadence |

## 27. Bài tập thực hành: xử lý một nhóm lỗi lặp

**Bối cảnh:** Trong hai tuần đầu hypercare, service desk ghi nhận:

- 14 ticket người duyệt không tìm thấy PO.
- 9 ticket GR bị từ chối do UOM.
- 7 ticket invoice không match PO/GR.
- 5 ticket message WMS pending.

Qua điều tra sơ bộ:

- Nhóm PO có cả trường hợp bộ lọc sai và trường hợp thiếu scope quyền.
- Nhóm GR có hai nguyên nhân: UOM master không đúng và người dùng chọn sai UOM.
- Nhóm invoice có trường hợp chưa có GR và trường hợp lệch giá vượt tolerance.
- Nhóm WMS có message đã được WMS xử lý nhưng ERP chưa nhận ACK, cùng một số message thực sự chưa được xử lý.

**Nhiệm vụ:**

1. Phân nhóm ticket theo nguyên nhân, không chỉ theo tiêu đề.
2. Xác định bài nào có thể tạo ngay và bài nào cần thêm xác minh.
3. Chọn owner/reviewer/approver cho từng bài.
4. Viết cấu trúc hướng dẫn cho một trường hợp trong mỗi nhóm.
5. Xác định thao tác người dùng được phép và việc phải chuyển L2/IAM/process owner.
6. Đề xuất metadata, tag và từ khóa tìm kiếm.
7. Lập kế hoạch thông báo cho key user, service desk và người dùng.
8. Đề xuất chỉ số theo dõi sau khi phát hành.

### 27.1. Gợi ý tự đối chiếu

Không tạo một bài duy nhất cho toàn bộ 14 ticket PO. Tách ít nhất:

- Bài kiểm tra bộ lọc/trạng thái PO.
- Bài xử lý trường hợp không có scope quyền, chuyển IAM/manager.

Với GR, tách lỗi master UOM do data owner xử lý khỏi thao tác chọn UOM sai có thể hướng dẫn người dùng. Với invoice, tách trường hợp chờ GR khỏi sai lệch giá vượt tolerance; không hướng dẫn AP thay tolerance. Với WMS, phải tra cứu trạng thái ở đích trước khi replay; message đã xử lý không được gửi lại.

Mỗi bài cần có điều kiện áp dụng, expected result, when to stop và escalation. Ticket liên quan được liên kết với Knowledge ID để đo reuse và repeat incident.

## 28. Checklist nghiệm thu kho tri thức hypercare

- [ ] Có quy trình nhận diện và gom nhóm lỗi lặp.
- [ ] Ticket có đủ trường để phân loại nguyên nhân và phạm vi.
- [ ] How-to, user error, data, access, configuration, integration, defect và problem được phân biệt.
- [ ] Bài viết dựa trên nguyên nhân và cách xử lý đã xác minh.
- [ ] Mỗi bài có audience, role, site/entity/version và điều kiện áp dụng.
- [ ] Nội dung có symptom, precondition, steps, expected result, exception và escalation.
- [ ] Workaround có owner và phê duyệt phù hợp rủi ro.
- [ ] Bài có Knowledge ID, version, owner, reviewer, approver và ngày review.
- [ ] Chỉ bài Published được dùng làm hướng dẫn chuẩn.
- [ ] Dữ liệu nhạy cảm trong ảnh/log đã được mask.
- [ ] Bài liên kết SOP, ticket, problem/defect và nội dung liên quan.
- [ ] Key user/service desk được hướng dẫn tìm và sử dụng bài.
- [ ] Người dùng có kênh feedback và yêu cầu hỗ trợ.
- [ ] Ticket ghi nhận Knowledge ID và kết quả sử dụng bài.
- [ ] Bài lỗi thời được Superseded/Retired và thông báo.
- [ ] Có metric article coverage, search success, helpfulness và repeat incident.
- [ ] Có nhịp review hằng ngày/tuần và khi release thay đổi.
- [ ] Known issue còn mở có workaround, risk, owner và ngày xem xét.
- [ ] Kho tri thức và backlog được bàn giao cho BAU owner.
- [ ] Service owner/process owner xác nhận chuyển giao.

## 29. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| Knowledge base | Kho tri thức có cấu trúc |
| Knowledge article | Bài hướng dẫn/tri thức được quản lý |
| Recurring issue | Vấn đề lặp lại |
| Known error/known issue | Vấn đề đã biết, có thông tin và cách xử lý được xác nhận |
| Workaround | Cách xử lý tạm thời có kiểm soát |
| Root cause | Nguyên nhân gốc |
| Problem management | Quản lý nguyên nhân của một hoặc nhiều incident |
| Defect | Lỗi sản phẩm/hệ thống so với thiết kế |
| Self-service | Người dùng tự tìm và làm theo hướng dẫn |
| Deflection | Yêu cầu được giải quyết mà không cần ticket hỗ trợ |
| Superseded | Được thay thế bởi nội dung mới |
| Retired | Hết hiệu lực, không dùng nữa |
| Hypercare | Giai đoạn hỗ trợ tăng cường sau go-live |

**Kết quả mong đợi:** Khi lỗi lặp được phân loại theo nguyên nhân, cách xử lý được xác minh, bài hướng dẫn có owner và version, key user/service desk biết sử dụng và chỉ số được theo dõi, kho tri thức trở thành một phần của vận hành ERP. Tổ chức giảm câu hỏi lặp, hỗ trợ nhất quán, phát hiện vấn đề gốc tốt hơn và giữ lại kiến thức sau khi hypercare kết thúc.
