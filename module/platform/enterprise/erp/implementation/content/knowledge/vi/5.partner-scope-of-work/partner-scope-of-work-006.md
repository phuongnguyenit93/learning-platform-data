# Quy trình change request cùng cách đánh giá tác động

## 1. Change request đóng vai trò gì trong phạm vi đối tác ERP?

Trong **ERP_IMPLEMENTATION**, doanh nghiệp triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*), thiết kế, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu đến kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống (*cutover*) và hỗ trợ vận hành. Các công việc này liên quan nhiều phòng ban và thường trải qua nhiều tháng. Khi hiểu biết về nghiệp vụ tăng lên, yêu cầu mới hoặc nhu cầu sửa một quyết định đã chốt có thể xuất hiện.

**Change request (CR)** là yêu cầu thay đổi có kiểm soát đối với **đường cơ sở đã phê duyệt** (*approved baseline*) của dự án: phạm vi, đầu ra, yêu cầu, thiết kế, tiến độ, ngân sách, nguồn lực hoặc điều kiện nghiệm thu. CR giúp các bên thống nhất thay đổi cần làm, giá trị mang lại, chi phí, thời gian, rủi ro và người có quyền chấp thuận **trước khi** đối tác triển khai.

Trong chương **Phạm vi đối tác**, CR đặc biệt quan trọng vì doanh nghiệp và đối tác thực hiện ERP có thể hiểu khác nhau về ranh giới trách nhiệm. Một yêu cầu nhìn trên màn hình chỉ là “thêm một trường” có thể kéo theo thay đổi cơ sở dữ liệu, tích hợp, phân quyền, báo cáo, kiểm thử, đào tạo và khối lượng hỗ trợ. Nếu chỉ trao đổi miệng, dự án dễ gặp **scope creep** (phạm vi tăng dần không được kiểm soát), tranh chấp chi phí hoặc bàn giao thiếu bằng chứng.

CR **không phải** thủ tục để đối tác thu thêm phí cho mọi việc phát sinh. Trước tiên phải xác định công việc đã nằm trong hợp đồng/phạm vi được duyệt, là sửa lỗi không đáp ứng yêu cầu đã ký, hay thực sự là yêu cầu mới.

### 1.1. Phân biệt CR với những công việc khác

| Tình huống | Xử lý phù hợp | Ví dụ trong ERP |
|---|---|---|
| Chức năng đã thuộc yêu cầu nghiệm thu nhưng hoạt động sai. | Ghi nhận **defect/bug**, sửa và kiểm thử lại theo nghĩa vụ hiện hành; không tự động tính là CR có phí. | Đơn mua đã quy định phải kiểm tra quyền duyệt nhưng người không có quyền vẫn duyệt được. |
| Yêu cầu mới nằm ngoài phạm vi/phương án đã ký. | Lập CR, phân tích tác động và xin quyết định. | Thêm quy trình duyệt nhiều tầng cho đơn bán vượt hạn mức mà trước đó không có trong thiết kế đã duyệt. |
| Chi tiết triển khai cần làm rõ nhưng không đổi đầu ra đã cam kết. | Quản lý câu hỏi, quyết định thiết kế hoặc danh sách công việc hiện hữu; có thể cần cập nhật tài liệu. | Chọn tên hiển thị tiếng Việt cho trường đã nằm trong phạm vi. |
| Rủi ro hoặc sự cố vận hành cần xử lý ngay. | Xử lý theo quy trình sự cố; nếu cần thay đổi cấu hình/giải pháp lâu dài, lập thay đổi khẩn cấp hoặc CR hồi tố theo cơ chế đã duyệt. | Tạm khóa giao diện gửi trùng hóa đơn để ngăn tiếp tục phát sinh sai dữ liệu. |
| Thay đổi giả định hoặc ràng buộc của hợp đồng. | Đánh giá như CR và điều chỉnh hợp đồng/phụ lục khi cần. | Thêm pháp nhân, kho, quốc gia hoặc giai đoạn triển khai mới. |
| Muốn miễn trừ một tiêu chí nghiệm thu trong thời gian ngắn. | Ghi **ngoại lệ/waiver** có hạn và người phê duyệt; nếu thay đổi tiêu chí đã chốt thì còn phải tuân thủ cơ chế CR. | Chấp nhận tạm thời báo cáo phụ chưa có trong ngày go-live, với biện pháp thủ công và hạn hoàn tất. |

**Nguyên tắc:** Xác định **nghĩa vụ ban đầu và nguyên nhân phát sinh** trước khi phân loại. Nhà cung cấp không được tự chuyển một lỗi thành CR; ngược lại, khách hàng cũng không nên coi một quy trình hoàn toàn mới là “sửa lỗi” chỉ vì phát hiện trong UAT.

## 2. Cần có đường cơ sở rõ ràng trước khi đánh giá thay đổi

Để biết “thay đổi so với cái gì”, dự án cần một **baseline có phiên bản và phê duyệt**. Với ERP, baseline thường phân tán ở nhiều tài liệu được viện dẫn trong hợp đồng và phụ lục. Người đánh giá CR cần dùng phiên bản đã hiệu lực tại thời điểm đề xuất.

| Thành phần baseline | Nội dung cần kiểm tra khi có CR |
|---|---|
| Hợp đồng, *Statement of Work* (SOW) và phụ lục | Phân hệ, pháp nhân, địa điểm, số lượng người dùng, trách nhiệm, các hạng mục bao gồm/loại trừ, cơ chế báo giá và thay đổi. |
| Danh mục yêu cầu, fit–gap và thiết kế đã duyệt | Yêu cầu nghiệp vụ, giải pháp chuẩn/cấu hình/tùy biến, quy trình đầu cuối, biểu mẫu và báo cáo đã cam kết. |
| Ma trận tích hợp | Hệ thống nguồn–đích, dữ liệu trao đổi, tần suất, phương thức kết nối, đối soát và xử lý lỗi. |
| Danh mục chuyển đổi dữ liệu | Nguồn dữ liệu, nhóm đối tượng, lịch sử cần tải, đợt di chuyển, quy tắc làm sạch/đối soát. |
| Ma trận vai trò và kiểm soát | Quyền truy cập, phân tách nhiệm vụ, quy trình phê duyệt, nhật ký kiểm toán. |
| Kế hoạch và ngân sách đã duyệt | Mốc SIT/UAT, đóng băng thay đổi, diễn tập, go-live, hỗ trợ sau go-live, ngân sách và nguồn lực. |
| Tiêu chí nghiệm thu và bàn giao | Kịch bản trọng yếu, bằng chứng, lỗi được phép tồn tại, điều kiện go/no-go và thời hạn hỗ trợ. |

**Hai tình huống thường gặp:**

1. SOW ghi “triển khai phân hệ bán hàng”, nhưng phụ lục yêu cầu mô tả rõ các bước xác nhận tín dụng và ma trận UAT đã có kiểm thử hạn mức. Nếu quy trình này chưa chạy đúng thì cần xem xét **lỗi chưa đáp ứng**, không kết luận ngay là phát sinh phạm vi.
2. SOW và thiết kế chỉ có một cấp phê duyệt đơn bán. Sau khi đã chốt thiết kế, doanh nghiệp yêu cầu ba cấp phê duyệt dựa trên nhóm khách hàng, hạn mức và giá trị đơn. Đây có dấu hiệu **thay đổi yêu cầu**; cần CR để đánh giá đầy đủ, kể cả khi cấu hình ERP hỗ trợ sẵn tính năng.

Nếu các tài liệu mâu thuẫn, cần viện dẫn điều khoản về thứ tự ưu tiên tài liệu, lịch sử quyết định và người có thẩm quyền giải quyết. **Không chọn một phiên bản thuận lợi cho một bên rồi tự xác định CR.** Chưa thống nhất baseline thì phải ghi nhận điểm tranh chấp và xử lý trước khi ước tính khoản phát sinh.

## 3. Quy trình CR từ đề xuất đến đóng yêu cầu

Quy trình thực tế cần phù hợp hợp đồng và mô hình quản trị của từng doanh nghiệp. Dưới đây là luồng chuẩn có thể điều chỉnh; các bước phê duyệt không có nghĩa tất cả CR đều phải đưa lên ban chỉ đạo nếu dự án đã phân quyền rõ.

~~~~mermaid
flowchart TD
    A[Người yêu cầu gửi CR] --> B[Đăng ký mã, phiên bản và baseline]
    B --> C{Đúng là thay đổi phạm vi?}
    C -- Không --> D[Chuyển xử lý lỗi, vấn đề hoặc làm rõ]
    C -- Có --> E[Phân tích phương án và tác động]
    E --> F[Khách hàng và đối tác rà soát ước tính]
    F --> G{Cấp có thẩm quyền quyết định}
    G -- Từ chối --> H[Đóng CR, lưu lý do]
    G -- Cần sửa --> E
    G -- Hoãn --> I[Đưa vào backlog với điều kiện xem lại]
    G -- Phê duyệt --> J[Ký phê duyệt và phụ lục nếu cần]
    J --> K[Cập nhật baseline và triển khai]
    K --> L[Kiểm thử, nghiệm thu tác động]
    L --> M{Đạt tiêu chí CR?}
    M -- Chưa --> N[Khắc phục, kiểm thử lại]
    N --> L
    M -- Đạt --> O[Bàn giao và đóng CR có bằng chứng]
~~~~

### Bước 1 — Tiếp nhận và đăng ký

Bất kỳ bên liên quan có quyền đề xuất đều có thể khởi tạo CR: chủ quy trình, quản lý dự án, CNTT, kiểm soát nội bộ hoặc đối tác. Nhưng **người đề xuất không mặc nhiên có quyền phê duyệt**. Thư ký dự án hoặc PMO ghi mã duy nhất (ví dụ CR-017), ngày nhận, người yêu cầu, mô tả, lý do kinh doanh, mức cấp thiết, tài liệu tham chiếu và trạng thái ban đầu.

Mô tả nên bắt đầu từ vấn đề và kết quả cần đạt, không chỉ từ giải pháp được người yêu cầu nghĩ ra. Ví dụ: “Đơn bán vượt hạn mức tín dụng cần được bộ phận tài chính duyệt trước khi xuất kho” rõ ràng hơn “thêm một nút duyệt”.

### Bước 2 — Sàng lọc và phân loại

Quản lý dự án của hai bên cùng chủ quy trình tra baseline để xác định: đây là defect, điểm cần làm rõ, thay đổi trong phạm vi nhưng cần sắp xếp lại kế hoạch, hay thay đổi ngoài phạm vi/giả định hợp đồng. Ghi rõ **điều khoản, yêu cầu hoặc thiết kế nào** là cơ sở phân loại.

Nếu không phải CR, vẫn chuyển đến luồng xử lý có người sở hữu và hạn xử lý. Trường hợp chưa đủ dữ liệu để phân loại, giữ trạng thái **cần làm rõ**, không coi như đã được chấp thuận.

### Bước 3 — Làm rõ yêu cầu, phạm vi và tiêu chí chấp nhận

Chủ quy trình phối hợp với chuyên gia giải pháp xác định trạng thái hiện tại và trạng thái mong muốn, tình huống thông thường, tình huống ngoại lệ, đối tượng dữ liệu, vai trò, báo cáo, giao diện liên quan và cách chứng minh thay đổi đã hoàn tất.

Một CR tốt trả lời được: **Ai cần làm gì, khi nào, với điều kiện nào, xảy ra lỗi thì xử lý thế nào, ai xác nhận kết quả?** Nếu các câu hỏi đó chưa rõ, ước tính nỗ lực chỉ mang tính sơ bộ và phải ghi các giả định.

### Bước 4 — Phân tích phương án và đánh giá tác động

Đối tác cùng nhóm nội bộ rà soát tác động đến thiết kế, cấu hình, tích hợp, dữ liệu, phân quyền, kiểm thử, đào tạo, cutover, hỗ trợ vận hành và tài liệu bàn giao. Lập ít nhất một **phương án thực hiện**; với thay đổi lớn nên so sánh cả phương án **không làm ngay**, giải pháp tạm hoặc chuyển sang đợt sau.

Đầu ra là một **bản đánh giá tác động** có giả định, ước tính nguồn lực–chi phí–thời gian, rủi ro, phụ thuộc và đề xuất quyết định. Không chỉ ghi “tăng 5 ngày, thêm 100 triệu” mà không có phân rã công việc.

### Bước 5 — Rà soát chéo và thương thảo

Chủ quy trình xác nhận giá trị và nhu cầu; kiến trúc sư/CNTT xác nhận phương án kỹ thuật; an toàn thông tin và kiểm soát nội bộ xác nhận rủi ro quyền; nhóm dữ liệu xác nhận đối soát; quản lý dự án kiểm tra lịch; tài chính/mua sắm đối chiếu đơn giá và điều kiện thanh toán.

Với đối tác, cần thống nhất rõ **đầu ra bổ sung, phần việc của mỗi bên, giả định khách hàng phải cung cấp, điều kiện nghiệm thu, phí một lần, phí duy trì, quyền sở hữu tài liệu và hỗ trợ sau bàn giao**. Thời gian chờ khách hàng cung cấp dữ liệu hoặc môi trường cũng phải phản ánh trong lịch.

### Bước 6 — Ra quyết định đúng thẩm quyền

Người hoặc hội đồng kiểm soát thay đổi (*Change Control Board*, CCB) ra một trong bốn quyết định: **Phê duyệt**, **Từ chối**, **Hoãn**, hoặc **Yêu cầu phân tích lại**. Cấp thẩm quyền phụ thuộc mức chi phí, tác động go-live, an toàn, phạm vi hợp đồng và các giới hạn đã được dự án quy định.

Quyết định phải có ngày, phiên bản CR, người chấp thuận, điều kiện đi kèm và nguồn ngân sách. Sự im lặng, tin nhắn “cứ làm đi” của người không có thẩm quyền hoặc một cuộc họp chưa có biên bản **không tự tạo phê duyệt hợp lệ**.

### Bước 7 — Điều chỉnh cam kết trước khi làm

Nếu CR ảnh hưởng giá hợp đồng, mốc thanh toán, phạm vi cung cấp hoặc trách nhiệm pháp lý, thực hiện **đơn thay đổi/phụ lục hợp đồng** theo quy trình mua sắm và thẩm quyền ký phù hợp. Một quyết định kỹ thuật được duyệt chưa chắc đủ để đối tác xuất hóa đơn hoặc khách hàng tăng cam kết ngân sách.

Sau khi phê duyệt cần cập nhật các baseline liên quan: danh mục yêu cầu, thiết kế, backlog, lịch nguồn lực, ngân sách, kế hoạch kiểm thử, cutover và tài liệu đào tạo. Gắn cùng mã CR ở tất cả hồ sơ để truy vết.

### Bước 8 — Thực hiện và kiểm soát phát sinh thứ cấp

Nhóm triển khai làm theo phương án được duyệt; ghi thời gian thực hiện, phiên bản cấu hình, mã thay đổi và kết quả kiểm thử. Nếu trong khi làm phát hiện tác động mới vượt quá giả định/giới hạn đã duyệt, phải **đánh giá và phê duyệt phần chênh lệch** trước khi mở rộng thực hiện.

Không tự động hợp thức hóa mọi phần việc vượt dự toán vào cùng một CR. Cũng không cho phép CR đã phê duyệt trở thành “vùng trắng” bỏ qua kiểm soát phân quyền, dữ liệu hoặc quy trình nghiệm thu.

### Bước 9 — Kiểm thử, nghiệm thu và đóng

Chủ quy trình cùng các bộ phận chịu tác động thực hiện các ca thử đã thỏa thuận, gồm kiểm thử hồi quy (*regression testing*) để đảm bảo thay đổi không làm hỏng luồng hiện có. Xác nhận tài liệu, quyền, dữ liệu, hướng dẫn người dùng và công tác hỗ trợ đã được cập nhật.

CR chỉ đóng khi có **biên bản đạt tiêu chí**, các lỗi còn tồn có phương án xử lý được phê duyệt và chi phí/trạng thái hợp đồng được đối soát. Lưu dấu vết từ đề xuất → quyết định → triển khai → kết quả nghiệm thu.

### 3.1. Trạng thái và thời hạn xử lý

Một danh sách trạng thái nhất quán có thể gồm: **Draft → Submitted → Triage → Impact Analysis → Pending Decision → Approved/Rejected/Deferred → In Progress → Validation → Closed**. Có thể thêm **Need Information** và **Cancelled** khi cần. Đừng để một CR được gắn “Approved” trong bảng theo dõi nhưng hợp đồng và tài trợ ngân sách vẫn đang chờ xác nhận.

Ví dụ quy định nội bộ: ghi nhận trong **1 ngày làm việc**, phân loại trong **2 ngày**, lập đánh giá tác động ban đầu trong **5 ngày** sau khi nhận đủ dữ liệu; đây là mốc minh họa, **không phải SLA mặc định của ERP**. CR phức tạp phải có lịch đánh giá riêng và chỉ rõ thời gian nào đang chờ đối tác hay khách hàng.

## 4. Đánh giá tác động: phải nhìn xuyên suốt các luồng ERP

Đánh giá tác động (*impact assessment*) trả lời: **Nếu chấp thuận thay đổi này, điều gì khác sẽ phải sửa, ai làm, mất bao lâu, tốn bao nhiêu, rủi ro gì và điều kiện nghiệm thu nào cần đổi?** Khi đánh giá phạm vi đối tác, cần bao gồm cả khối lượng **khách hàng phải tham gia**, không chỉ số ngày công của nhà cung cấp.

### 4.1. Ma trận các chiều tác động

| Chiều tác động | Câu hỏi cần trả lời | Bằng chứng nên có |
|---|---|---|
| **Nghiệp vụ và phạm vi** | Quy trình nào đổi? Pháp nhân, phòng ban, kho, nhóm khách hàng nào bị ảnh hưởng? Có yêu cầu mới hay bỏ yêu cầu cũ? | Sơ đồ as-is/to-be, ma trận yêu cầu, danh sách bên liên quan. |
| **Giải pháp và kiến trúc** | Dùng chức năng chuẩn, cấu hình, tùy biến hay tích hợp? Có ảnh hưởng đường nâng cấp hoặc bản quyền không? | Phương án thiết kế, đánh giá kiến trúc, danh mục thành phần. |
| **Tích hợp** | Có đổi API, trường dữ liệu, quy tắc mapping, trạng thái, độ trễ hoặc xử lý lỗi/gửi lại không? | Interface specification, ma trận mapping và kịch bản SIT. |
| **Dữ liệu** | Cần thêm trường master data, tải lại dữ liệu, chuyển lịch sử, làm sạch hay đối soát số dư không? | Danh mục đối tượng, mapping, kế hoạch migration/reconciliation. |
| **Quyền và kiểm soát** | Vai trò nào được xem/sửa/duyệt? Có xung đột phân tách nhiệm vụ (SoD) hay lộ thông tin nhạy cảm không? | Ma trận vai trò, kết quả thử quyền, phương án giám sát. |
| **Kiểm thử và chất lượng** | Ca unit/SIT/UAT nào mới? Luồng nào phải kiểm thử hồi quy? Có đổi yêu cầu hiệu năng, bảo mật hoặc sao lưu không? | Ma trận test case, ước tính kiểm thử và chuẩn nghiệm thu. |
| **Tiến độ và phụ thuộc** | Việc mới nằm trên đường găng không? Có trùng thời gian freeze, UAT, cutover hoặc kỳ chốt số liệu? | Lịch phụ thuộc, mốc baseline và phương án thay thế. |
| **Chi phí và nguồn lực** | Bao nhiêu ngày công theo vai trò? Có phát sinh license, hạ tầng, phí thuê bao, chi phí của khách hàng và dự phòng rủi ro? | Bảng phân rã nỗ lực và báo giá có giả định. |
| **Vận hành và hỗ trợ** | Ai giám sát, xử lý lỗi, duy trì và đào tạo? Có thay đổi SLA, tài liệu vận hành hoặc phí duy trì không? | Runbook, mô hình hỗ trợ, chi phí vận hành. |
| **Rủi ro và tuân thủ** | Có thay đổi luồng hạch toán, đối soát, kiểm toán, quyền phê duyệt hay nghĩa vụ pháp lý không? | Risk register, kiểm soát bù trừ và người chấp thuận. |

Một thay đổi có thể không ảnh hưởng trực tiếp đến từng chiều; khi đó ghi **“không tác động” kèm lý do**, thay vì bỏ trống ô. Đây là cách giảm nguy cơ quên các phụ thuộc xuyên phân hệ.

### 4.2. Đánh giá từ quy trình đầu cuối, không từ một màn hình

Ví dụ CR thêm bước duyệt khi đơn bán vượt hạn mức:

1. **Bán hàng:** Khi nào hệ thống chặn? Nếu không đủ công nợ thì đơn ở trạng thái nào? Người nào có thể gửi yêu cầu?
2. **Tài chính:** Lấy số dư phải thu và hạn mức từ nguồn nào, theo thời điểm nào? Khoản thanh toán chưa đối soát có được tính không?
3. **Kho/vận chuyển:** Có cho phép giữ hàng, xuất kho hoặc giao hàng khi chờ duyệt không?
4. **Tích hợp:** Đơn bán từ ứng dụng ngoài gửi sang ERP có đi qua cùng kiểm soát không? Cơ chế gửi lại có làm trùng phê duyệt không?
5. **Phân quyền:** Người tạo đơn có được tự nâng hạn mức hoặc tự duyệt không? Có log ai phê duyệt, lúc nào, theo căn cứ nào không?
6. **Dữ liệu:** Có cần làm sạch hạn mức, gắn người phê duyệt, tải lại đơn đang mở hoặc điều chỉnh quyền đối với khách hàng hiện hữu không?
7. **Kiểm thử:** Cần ca trong hạn mức, vượt hạn mức, từ chối, người không có quyền, nhiều tiền tệ, đơn sửa sau duyệt và giao diện lỗi.
8. **Cutover/hỗ trợ:** Có đơn đang chờ tại thời điểm chuyển đổi? Ai xử lý trường hợp hệ thống tài chính chưa trả về số dư?

Chỉ đánh giá “thêm quy tắc duyệt mất 2 ngày cấu hình” sẽ bỏ sót phần lớn hệ quả của CR.

### 4.3. Lượng hóa khối lượng công việc và chi phí

Trước khi báo giá, chia thay đổi thành **work breakdown structure** theo đầu ra: phân tích, thiết kế, cấu hình/phát triển, tích hợp, dữ liệu, phân quyền, thử nghiệm, tài liệu, đào tạo, triển khai và hỗ trợ. Với mỗi công việc cần có vai trò, ngày công, đơn giá, giả định và người xác nhận.

\[
\text{Chi phí nhân công} = \sum_{i=1}^{n} \bigl(\text{Ngày công}_i \times \text{Đơn giá}_i\bigr)
\]

\[
\text{Tổng chi phí CR dự kiến} = \text{Nhân công} + \text{License/hạ tầng} + \text{Chi phí khác} + \text{Dự phòng được duyệt}
\]

Lưu ý:

- **Ngày công (*person-day*)** là mức nỗ lực, không phải số ngày lịch. Hai người có thể làm 10 ngày công trong 5 ngày nếu công việc chia song song được và đủ năng lực.
- **Giá một lần** và **chi phí lặp lại** phải tách riêng: thuê bao, vận hành API, dịch vụ hỗ trợ mở rộng, bảo trì tùy biến và phí nâng cấp trong tương lai.
- Dự phòng không mặc nhiên thành phí phải trả; cần ghi rõ ai sở hữu khoản dự phòng, điều kiện sử dụng và quy tắc thanh toán theo hợp đồng.
- Với hợp đồng **fixed-price**, chỉ điều chỉnh giá sau khi có căn cứ phạm vi và điều khoản thay đổi; với **time & materials**, vẫn cần phê duyệt hạn mức công việc và cơ chế kiểm soát thời gian.
- Kiểm tra công việc đã được tính trong SOW hoặc CR khác để tránh **tính phí hai lần**. Ngược lại, nỗ lực của bên khách hàng (UAT, dữ liệu, đào tạo) có thể ảnh hưởng lịch dù không nằm trong hóa đơn đối tác.

### 4.4. Lượng hóa tác động tiến độ bằng phụ thuộc và đường găng

**Không cộng thẳng tổng ngày công vào số ngày trễ go-live.** Phải đưa công việc vào lịch, xác định thứ tự, khả năng làm song song, năng lực nhân sự, mốc chốt và phần dự trữ tiến độ (*float/slack*) còn dùng được.

Cách làm:

1. Lấy lịch đã phê duyệt tại thời điểm nhận CR, bao gồm deadline và các mốc SIT, UAT, freeze, cutover.
2. Liệt kê công việc mới, phụ thuộc trước/sau, thời lượng thực hiện và người thực hiện.
3. Nối công việc mới vào lịch gốc; tìm chuỗi công việc giới hạn mốc hoàn thành (đường găng).
4. So sánh ngày kết thúc **trước và sau** khi thêm CR, tính cả các xung đột nguồn lực và thời gian cần phê duyệt/mua sắm.
5. Báo cả phương án giảm tác động: làm song song có kiểm soát, tăng nguồn lực phù hợp, giảm phạm vi có thỏa thuận hoặc dời CR sang đợt sau.

Trong một trường hợp đơn giản, nếu thay đổi làm tăng **18 ngày làm việc trên đường găng** nhưng lịch còn **10 ngày dự trữ thực sự có thể dùng**, ảnh hưởng mốc có thể là **8 ngày làm việc**. Công thức minh họa:

\[
\text{Độ trễ thuần} = \max\bigl(0,\ \text{Thời lượng tăng trên đường găng} - \text{Dự trữ tiến độ khả dụng}\bigr)
\]

Công thức chỉ phù hợp với giả định đơn giản nêu trên. Với mạng phụ thuộc phức tạp, phải tính lại lịch; không áp dụng máy móc khi có công việc song song, ngày nghỉ, giới hạn tài nguyên hoặc mốc cố định.

### 4.5. Lượng hóa rủi ro và điều kiện chấp nhận

Đánh giá rủi ro nên phân biệt **xác suất**, **mức ảnh hưởng** và **khả năng kiểm soát**. Một cách làm nội bộ là chấm xác suất 1–5, ảnh hưởng 1–5, sau đó tính **điểm ưu tiên = xác suất × ảnh hưởng**. Các mức như 1–5 thấp, 6–12 trung bình, 15–25 cao chỉ là **khung minh họa**; tổ chức phải tự chuẩn hóa định nghĩa và tiêu chí leo thang.

| Rủi ro | Tác động có thể xảy ra | Cách giảm thiểu và điều kiện kiểm tra |
|---|---|---|
| Tùy biến luồng duyệt gây lỗi đơn bán. | Đơn hợp lệ bị giữ hoặc đơn không hợp lệ được xuất hàng. | Kiểm thử kịch bản chuẩn, biên, âm, hiệu năng; kiểm thử hồi quy đơn–xuất kho–hóa đơn. |
| Đồng bộ công nợ chậm hoặc sai. | Quyết định phê duyệt dựa trên hạn mức không cập nhật. | Quy định độ mới của dữ liệu, cảnh báo, cơ chế fail-safe và đối soát. |
| Phân quyền không đúng. | Người tự tạo đơn đồng thời tự duyệt ngoại lệ. | SoD, thử vai trò và nhật ký người duyệt. |
| Thay đổi sát cutover. | Không đủ thời gian kiểm thử và diễn tập. | Áp dụng thời điểm freeze, tiêu chí go/no-go, phương án hoãn. |
| Không đủ nhân sự UAT. | Lịch triển khai xong nhưng chưa có xác nhận nghiệp vụ. | Đặt trước lịch chủ quy trình, người thay thế và tiêu chí nghiệm thu. |

Nếu rủi ro còn lại không chấp nhận được hoặc chưa có bằng chứng đáp ứng điều kiện chặn như số dư trọng yếu, bảo mật hay phê duyệt, **không dùng điểm lợi ích cao để tự bỏ qua**. Cấp có thẩm quyền phải quyết định theo ngưỡng chấp nhận rủi ro hiện hành.

## 5. Thẩm quyền quyết định và trách nhiệm hai bên

Đối tác thường chịu trách nhiệm **đề xuất giải pháp và ước tính triển khai**; khách hàng chịu trách nhiệm **quyết định nhu cầu kinh doanh, ưu tiên, ngân sách, rủi ro chấp nhận được và nghiệm thu**. Trách nhiệm chi tiết phải khớp với SOW, RACI và quy chế ký kết.

### 5.1. Vai trò trong quản trị CR

| Vai trò | Trách nhiệm chính |
|---|---|
| **Người yêu cầu/chủ quy trình** | Mô tả nhu cầu, lợi ích, độ ưu tiên, tiêu chí chấp nhận; cung cấp đại diện nghiệp vụ kiểm thử. |
| **PM khách hàng/PMO** | Quản lý mã CR, kiểm tra baseline, điều phối đánh giá, tổng hợp lịch và thay đổi đã duyệt. |
| **PM đối tác/solution lead** | Đề xuất phương án, nỗ lực, phụ thuộc, rủi ro kỹ thuật, trách nhiệm và điều kiện bàn giao. |
| **Kiến trúc sư, tích hợp, dữ liệu, an toàn thông tin** | Thẩm định tác động lên hệ thống, giao diện, chuyển đổi dữ liệu, phân quyền và khả năng vận hành. |
| **Tài chính/mua sắm/pháp chế khi có liên quan** | Kiểm tra nguồn chi, đơn giá, cơ chế thanh toán, hợp đồng và phụ lục thay đổi. |
| **CCB hoặc người được phân quyền** | Chấp thuận, từ chối, hoãn hoặc yêu cầu đánh giá lại theo mức ảnh hưởng. |
| **Chủ nghiệm thu và IT vận hành** | Xác nhận kết quả, kiểm thử hồi quy và khả năng hỗ trợ sau bàn giao. |

### 5.2. Một ma trận quyết định minh họa

| Mức tác động | Ví dụ | Cấp quyết định thường cần |
|---|---|---|
| **Nhỏ, trong hạn mức đã ủy quyền** | Điều chỉnh cấu hình không làm đổi quy trình trọng yếu, lịch go-live hay chi phí ngoài ngưỡng phân quyền. | PM khách hàng và chủ quy trình theo văn bản phân quyền. |
| **Trung bình, phát sinh chi phí hoặc nguồn lực** | Bổ sung báo cáo hoặc workflow có phí, cần UAT và điều chỉnh phân bổ nhân lực. | Chủ ngân sách và CCB/nhà tài trợ theo ngưỡng phê duyệt. |
| **Lớn, tác động mốc hoặc kiểm soát** | Dời go-live, thay đổi kiến trúc, phạm vi pháp nhân, số dư hoặc phân quyền trọng yếu. | Ban chỉ đạo/nhà tài trợ cùng các bộ phận kiểm soát và người ký có thẩm quyền. |
| **Khẩn cấp** | Thay đổi nhằm chặn sự cố gây hại ngay đến dữ liệu hoặc hoạt động. | Người phê duyệt thay đổi khẩn cấp được chỉ định; lưu chứng cứ và hậu kiểm bắt buộc. |

Đây là **ma trận nguyên tắc**, không phải các ngưỡng tiền cụ thể áp dụng cho mọi dự án. Dự án nên quy định bằng văn bản: giới hạn tiền, số ngày ảnh hưởng mốc, rủi ro bảo mật/kế toán, người có quyền ký và trường hợp phải thông qua quy trình hợp đồng riêng. **Người chấp thuận nghiệp vụ không nhất thiết là người có thẩm quyền ký tăng giá hợp đồng.**

## 6. Ví dụ tính tác động của một CR trong dự án ERP

### 6.1. Bối cảnh và yêu cầu

Một doanh nghiệp phân phối đang triển khai ERP cho bán hàng, kho, mua hàng và kế toán. Baseline giả định:

- **Ngân sách dự án đã duyệt:** 3.000.000.000 VND.
- **Mốc go-live dự kiến:** 30/09/2027.
- **Phạm vi đã ký:** Luồng đơn bán đến ghi nhận công nợ; chỉ có một cơ chế duyệt đơn hàng thông thường.
- **Dự trữ tiến độ còn khả dụng trên đường găng:** 10 ngày làm việc, theo lịch tại thời điểm đề xuất.

Chủ quy trình bán hàng yêu cầu bổ sung hai tầng phê duyệt cho **đơn bán vượt hạn mức tín dụng**, kiểm tra dữ liệu công nợ tại thời điểm duyệt, khóa xuất kho trước khi được duyệt và ghi dấu vết người phê duyệt. Yêu cầu này chưa có trong thiết kế đã ký; PM hai bên phân loại là **CR-017**, với điều kiện việc đối chiếu SOW xác nhận phạm vi mới.

Mục tiêu kinh doanh: giảm nguy cơ giao hàng cho khách hàng vượt hạn mức và giúp tài chính kiểm soát ngoại lệ. Điều kiện nghiệm thu dự kiến gồm: đơn trong hạn mức được xử lý bình thường; đơn vượt hạn mức bị chặn đúng; chỉ người có quyền được duyệt; khi từ chối không thể xuất kho; thay đổi hạn mức có dấu vết; tích hợp đơn ngoài ERP cũng phải tuân thủ; số dư sử dụng để quyết định có thời điểm cập nhật rõ ràng.

### 6.2. Ước tính nỗ lực và tiền

Đội dự án phân rã khối lượng, giả định cùng **đơn giá nhân công minh họa 4.000.000 VND/ngày công** và chưa có phí bản quyền/hạ tầng phát sinh.

| Công việc bổ sung | Ngày công | Thành tiền (VND) |
|---|---:|---:|
| Khảo sát, phân tích và chốt thiết kế nghiệp vụ | 3 | 12.000.000 |
| Cấu hình/tùy biến workflow và phân quyền | 8 | 32.000.000 |
| Điều chỉnh tích hợp kiểm tra công nợ và trạng thái đơn | 5 | 20.000.000 |
| Unit test, SIT, UAT và kiểm thử hồi quy | 6 | 24.000.000 |
| Tài liệu sử dụng và đào tạo vai trò liên quan | 2 | 8.000.000 |
| Diễn tập chuyển đổi và triển khai | 1 | 4.000.000 |
| **Tổng công sức** | **25** | **100.000.000** |

Giả định dự phòng cho rủi ro ước tính bằng **10% chi phí nhân công** và được cấp quyết định chấp thuận:

\[
\text{Dự phòng} = 100.000.000 \times 10\% = 10.000.000\ \text{VND}
\]

\[
\text{Tổng mức tác động đề xuất} = 100.000.000 + 10.000.000 = 110.000.000\ \text{VND}
\]

Nếu toàn bộ mức tác động được phê duyệt cộng vào ngân sách hiện tại:

\[
\text{Ngân sách dự kiến mới} = 3.000.000.000 + 110.000.000 = 3.110.000.000\ \text{VND}
\]

Mức tăng dự kiến so với baseline là **110/3.000 ≈ 3,67%**. Đây là **đề xuất để quyết định**, không phải mức phí tự động được phát sinh. Ví dụ không tính thuế, chênh lệch license, chi phí vận hành hằng năm hoặc lương nhân sự nội bộ; nếu có thì phải bổ sung và ghi rõ là chi phí hợp đồng hay chi phí dự án nội bộ.

### 6.3. Ước tính tiến độ và tác động dây chuyền

Giả sử nhóm có thể triển khai các công việc **tích hợp** song song với 5 ngày cuối của **cấu hình/tùy biến**, và **tài liệu/đào tạo** nằm song song với phần cuối của kiểm thử khi chức năng đã đủ ổn định. Phụ thuộc chính khi đó:

~~~~text
Phân tích (3 ngày) → Cấu hình (8 ngày) → Kiểm thử (6 ngày)
                          └─ Tích hợp (5 ngày, song song phần cuối cấu hình)
                                         → Diễn tập/triển khai (1 ngày)
Tài liệu/đào tạo (2 ngày) song song với phần cuối kiểm thử
~~~~

Theo giả định này, đường găng bổ sung dài **3 + 8 + 6 + 1 = 18 ngày làm việc**, dù tổng khối lượng là 25 ngày công. Nếu **10 ngày dự trữ** thực sự còn khả dụng và không có phụ thuộc mới:

\[
\text{Tác động mốc dự kiến} = 18 - 10 = 8\ \text{ngày làm việc}
\]

PM phải tính lại ngày cụ thể trên lịch có ngày nghỉ, nguồn lực và thời gian phê duyệt. **Không tự suy ra ngày go-live mới** chỉ bằng cộng 8 ngày lịch vào 30/09/2027. Cần đánh giá thêm liệu thay đổi có rơi vào kỳ chốt dữ liệu, đợt freeze hoặc lịch UAT của phòng tài chính hay không.

### 6.4. Đối chiếu ba phương án quyết định

| Phương án | Lợi ích | Giới hạn và đánh đổi |
|---|---|---|
| **A — Biện pháp kiểm soát thủ công tạm thời** | Có thể tránh đổi cấu hình ngay, giữ được mốc go-live nếu kiểm soát được. | Tăng thao tác, có rủi ro bỏ sót; cần chủ sở hữu, bằng chứng và ngày hết hiệu lực; không phù hợp nếu rủi ro còn lại vượt giới hạn cho phép. |
| **B — Phê duyệt CR-017 trước go-live** | Kiểm soát tự động ngay khi vận hành; có luồng duyệt và log tích hợp trong ERP. | Ước tính 110 triệu VND và có thể ảnh hưởng 8 ngày làm việc; tăng nhu cầu UAT liên phòng ban. |
| **C — Hoãn thay đổi sang giai đoạn sau** | Bảo vệ lịch triển khai ban đầu, cho phép thiết kế và kiểm thử thêm. | Lợi ích kiểm soát đến muộn; cần xác định giải pháp tạm, nguồn ngân sách và thời điểm thực hiện riêng. |

**Quyết định minh họa:** Nếu ban chỉ đạo coi rủi ro tín dụng là trọng yếu và biện pháp thủ công không đạt mức chấp nhận, có thể ưu tiên B, nhưng chỉ sau khi tài trợ ngân sách, đổi mốc và kế hoạch kiểm thử được duyệt. Nếu A đủ kiểm soát trong thời gian giới hạn, có thể tạm chọn A và lên lịch B/C sau go-live. Người viết đánh giá **không được tự thay quyết định của người có thẩm quyền**.

### 6.5. Bằng chứng để đóng CR-017

Để nghiệm thu B, cần có: thiết kế đã ký, ma trận quyền phê duyệt, dữ liệu thử cho đơn trong/vượt hạn mức, kiểm thử trường hợp từ chối và sửa đơn, kiểm thử tích hợp, kiểm thử hồi quy luồng xuất kho–hóa đơn–công nợ, nhật ký người duyệt, hướng dẫn nghiệp vụ và biên bản chủ quy trình xác nhận. Nếu còn lỗi có thể gây xuất kho khi chưa được phê duyệt, CR **chưa đạt điều kiện chặn** dù đã dùng hết 25 ngày công.

## 7. Mẫu phiếu CR và hồ sơ ra quyết định

Phiếu CR phải đủ thông tin để bên phê duyệt so sánh **lợi ích, chi phí, lịch, mức rủi ro còn lại và phương án thay thế**. Có thể sử dụng cấu trúc sau trong hệ thống quản lý dự án.

| Nhóm trường | Nội dung bắt buộc |
|---|---|
| Định danh | Mã CR, tiêu đề, phiên bản, ngày gửi, người đề xuất, tổ chức/chức danh. |
| Lý do và giá trị | Vấn đề, hậu quả nếu không làm, lợi ích/KPI kỳ vọng, mức ưu tiên và hạn cần có. |
| Tham chiếu baseline | SOW/điều khoản, yêu cầu và thiết kế liên quan, phiên bản, lý do phân loại là CR. |
| Phạm vi thay đổi | Trạng thái trước/sau, đối tượng áp dụng, điều kiện ngoại lệ, hạng mục không bao gồm. |
| Phương án | Ít nhất một phương án thực hiện; với CR lớn có so sánh hoãn/giải pháp tạm. |
| Tác động | Chức năng, tích hợp, dữ liệu, quyền, kiểm thử, cutover, hỗ trợ, nhân lực khách hàng/đối tác. |
| Ước tính | Bảng công việc–ngày công–đơn giá, license/hạ tầng, chi phí lặp lại, dự phòng và giả định. |
| Lịch và phụ thuộc | Mốc cũ/mới, công việc trên đường găng, dự trữ thời gian, điều kiện cần khách hàng đáp ứng. |
| Rủi ro | Rủi ro trước/sau giảm thiểu, chủ rủi ro, điều kiện chặn, phương án khôi phục. |
| Tiêu chí nghiệm thu | Kịch bản kiểm thử, bằng chứng bắt buộc, người ký nghiệm thu, cách xử lý lỗi. |
| Phê duyệt | Quyết định, người/cấp có thẩm quyền, ngày ký, ngân sách, điều kiện và phụ lục hợp đồng liên quan. |
| Thực hiện và đóng | Chủ triển khai, lịch thực tế, phiên bản triển khai, kết quả nghiệm thu, chênh lệch, ngày đóng. |

### Mẫu thông tin tóm tắt cho cuộc họp CCB

~~~text
Mã: CR-017                       Trạng thái: Pending Decision
Baseline tham chiếu: SOW v1.2 + Thiết kế bán hàng v1.1
Đề nghị: Thêm hai tầng phê duyệt đơn vượt hạn mức tín dụng
Giá trị: Kiểm soát rủi ro giao hàng cho khách hàng vượt hạn mức
Các bên chịu tác động: Bán hàng, Tài chính, Kho, CNTT, Đối tác
Phạm vi bổ sung: Workflow, phân quyền, tích hợp công nợ, UAT, đào tạo
Ước tính: 25 ngày công; 100 triệu VND công sức + 10 triệu dự phòng
Lịch: Có thể ảnh hưởng mốc go-live 8 ngày làm việc (giả định đã nêu)
Rủi ro cao nhất: Chặn sai đơn hoặc cho xuất hàng thiếu phê duyệt
Phương án: Thủ công tạm / Triển khai ngay / Hoãn sau go-live
Đề xuất của nhóm: Trình CCB đánh giá quyền lợi và rủi ro
Quyết định: [Để trống đến khi cấp có thẩm quyền ký]
Người phê duyệt, ngày, điều kiện, nguồn ngân sách: [Chưa xác định]
~~~

**Quản trị phiên bản:** Khi thay đổi giả định, khối lượng hoặc tổng tiền, tăng phiên bản CR và gửi lại các bên cần phê duyệt. Không âm thầm sửa ước tính sau khi đã ký. Lưu lịch sử bản cũ và quyết định tương ứng để kiểm toán được diễn biến.

## 8. Xử lý CR khẩn cấp và thay đổi sát go-live

Gần thời điểm cutover, một thay đổi nhỏ có thể gây tác động lớn vì không còn thời gian kiểm thử và đối soát. Dự án nên công bố **change freeze** theo loại thay đổi và mốc lịch, kèm cơ chế ngoại lệ. Điều này không có nghĩa mọi lỗi đều để sau go-live; lỗi nghiêm trọng vẫn phải xử lý theo mức rủi ro và cổng go/no-go.

Với CR khẩn cấp cần:

1. Ghi rõ sự cố/nguy cơ cần ngăn ngay và mức thiệt hại nếu không xử lý.
2. Chỉ định người phê duyệt khẩn cấp theo quy chế; mô tả phạm vi nhỏ nhất để khống chế rủi ro.
3. Lập kiểm tra tác động tối thiểu: dữ liệu, quyền, quy trình trọng yếu, giao diện và khả năng khôi phục.
4. Thử thay đổi trong môi trường phù hợp nếu khả thi, sao lưu và chuẩn bị *rollback/restore* với điểm quyết định rõ.
5. Ghi log triển khai, xác nhận kết quả, đánh giá hậu kiểm và cập nhật hồ sơ/hợp đồng nếu tác động lâu dài.

Đối với thay đổi ảnh hưởng số dư, hạch toán, hóa đơn hoặc phân quyền nhạy cảm, cơ chế khẩn cấp **không được biến thành đường tắt bỏ qua chủ dữ liệu và chủ kiểm soát**. Nếu mức rủi ro không chấp nhận được, phương án hợp lý có thể là dừng hoặc dời mốc thay vì đưa một CR chưa kiểm chứng vào sản xuất.

## 9. Những lỗi quản trị CR thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Không xác định baseline, nhận yêu cầu qua tin nhắn rời rạc. | Tranh chấp việc đã có trong hợp đồng hay chưa. | Viện dẫn điều khoản và phiên bản tài liệu trong mỗi CR. |
| Cho triển khai rồi mới xin duyệt phí. | Vượt ngân sách, khó từ chối và khó xác định nghĩa vụ thanh toán. | Cần phê duyệt đúng thẩm quyền và hoàn tất điều kiện thương mại trước khi mở việc. |
| Tính phí sửa lỗi như yêu cầu mới. | Tăng chi phí và mất niềm tin giữa hai bên. | Phân loại defect/CR theo yêu cầu và tiêu chí nghiệm thu gốc. |
| Chỉ tính công phát triển. | Thiếu SIT/UAT, dữ liệu, phân quyền, tài liệu, đào tạo và hỗ trợ. | Dùng ma trận tác động xuyên vòng đời ERP. |
| Lấy tổng ngày công làm số ngày trễ. | Lịch sai vì bỏ qua công việc song song và nguồn lực. | Tính lại phụ thuộc, đường găng và dự trữ thời gian. |
| Cấp duyệt không có quyền tài trợ ngân sách. | CR được thực hiện nhưng không thể thanh toán hoặc ký nghiệm thu. | Phân biệt phê duyệt nghiệp vụ, kỹ thuật và hợp đồng. |
| Gộp CR vào UAT mà không cập nhật tiêu chí. | Không có kịch bản xác nhận và khó đóng tranh chấp. | Bổ sung truy vết yêu cầu–test–bằng chứng–nghiệm thu. |
| Không ghi chi phí vận hành dài hạn. | Hệ thống được triển khai nhưng tăng chi phí duy trì không dự kiến. | Phân biệt chi phí một lần và chi phí lặp lại; chỉ rõ chủ vận hành. |
| Chỉ ghi “đã duyệt” mà không cập nhật baseline. | Kế hoạch, thiết kế và hợp đồng lệch nhau. | Cập nhật các tài liệu phụ thuộc cùng mã CR và phiên bản. |
| Đóng CR ngay khi đối tác triển khai xong. | Phòng ban còn lỗi, quyền sai hoặc không biết vận hành. | Yêu cầu chủ nghiệp vụ xác nhận nghiệm thu và IT nhận bàn giao. |

## 10. Bài tập áp dụng

### Tình huống

Dự án ERP đang ở tuần cuối UAT. SOW đã ký có luồng “đơn mua → nhận hàng → hóa đơn nhà cung cấp → ghi công nợ”. Người dùng yêu cầu thêm ba báo cáo phân tích mua hàng chưa có trong danh mục báo cáo; đồng thời phát hiện hệ thống đang cho ghi nhận hai lần một hóa đơn nhà cung cấp có cùng mã và số chứng từ, trái tiêu chí nghiệm thu đã ký.

Hãy trả lời:

1. Nội dung nào cần xem là CR và nội dung nào cần ghi nhận là defect? Cần tra những tài liệu nào để xác nhận?
2. Nếu thêm ba báo cáo phải sửa dữ liệu tổng hợp và phân quyền, những nhóm tác động nào cần đánh giá trước khi ra quyết định?
3. Nếu ngày công phát triển thêm là 12, ngày công kiểm thử là 4 và một người có thể làm tối đa 1 ngày công/ngày, có thể kết luận go-live sẽ trễ 16 ngày không? Vì sao?
4. Ai cần ký xác nhận kết quả kiểm thử báo cáo và ai có thẩm quyền chấp thuận chi phí phát sinh?

### Gợi ý tự đối chiếu

1. **Ba báo cáo mới** có dấu hiệu là CR nếu thật sự ngoài baseline; lỗi **ghi trùng hóa đơn** thuộc luồng đã cam kết là defect cần sửa theo trách nhiệm hiện hành. Phải đọc SOW, danh mục báo cáo/yêu cầu và tiêu chí UAT đã phê duyệt trước khi chốt phân loại.
2. Cần đánh giá nghiệp vụ và nguồn dữ liệu, mapping/tích hợp, công thức tổng hợp, phân quyền xem dữ liệu mua hàng, chất lượng dữ liệu, hiệu năng, kiểm thử hồi quy, đào tạo, tài liệu, lịch UAT, chi phí và hỗ trợ.
3. **Không.** 16 là **ngày công**, chưa phải số ngày trễ. Cần biết số người, việc nào song song, phụ thuộc, đường găng, thời gian dự trữ và mốc freeze/cutover.
4. Chủ quy trình mua hàng và các chủ dữ liệu liên quan xác nhận nghiệp vụ/kết quả UAT; người có quyền phê duyệt chi phí và ký thay đổi hợp đồng được xác định trong ma trận thẩm quyền của khách hàng, có thể khác người nghiệm thu.

## 11. Checklist trước khi trình phê duyệt CR

- [ ] Có mã CR, người yêu cầu, lý do và kết quả kỳ vọng.
- [ ] Đã xác định baseline hợp lệ và phân loại đúng CR/defect/làm rõ.
- [ ] Đã mô tả thay đổi, hạng mục không bao gồm và tiêu chí nghiệm thu.
- [ ] Đã xem tác động liên phòng ban, tích hợp, dữ liệu, phân quyền, kiểm thử, cutover và vận hành.
- [ ] Có phân rã ngày công, chi phí một lần/lặp lại, giả định và mức dự phòng.
- [ ] Đã tính lại lịch phụ thuộc/đường găng và nêu tác động mốc.
- [ ] Đã đánh giá rủi ro còn lại, phương án thay thế và điều kiện chặn.
- [ ] Đã có ý kiến chủ quy trình, CNTT, tài chính và nhóm kiểm soát theo mức ảnh hưởng.
- [ ] Cấp phê duyệt đúng thẩm quyền; hợp đồng/phụ lục và nguồn ngân sách được xử lý khi cần.
- [ ] Có kế hoạch cập nhật baseline, thực hiện, kiểm thử, nghiệm thu và đóng CR.

**Điểm cần nhớ:** Trong triển khai ERP, quản trị CR là cơ chế giữ ranh giới phạm vi đối tác **rõ ràng, có bằng chứng và được các bên thống nhất**. Mỗi thay đổi phải được đối chiếu baseline, đánh giá đồng thời lợi ích–chi phí–lịch–rủi ro, phê duyệt đúng thẩm quyền rồi kiểm thử và bàn giao theo tiêu chí xác định trước. Một CR được ký không đồng nghĩa với đã hoàn tất; chỉ có bằng chứng nghiệm thu và hồ sơ cập nhật mới khép lại trách nhiệm thực hiện.
