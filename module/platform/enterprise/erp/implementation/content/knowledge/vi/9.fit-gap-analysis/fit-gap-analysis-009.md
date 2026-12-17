# Kiểm soát gap chưa có phương án trước khi chốt blueprint

## 1. Vì sao gap chưa có phương án có thể làm hỏng blueprint?

Trong dự án ERP, **fit-gap analysis** đối chiếu yêu cầu nghiệp vụ đã thống nhất với khả năng của giải pháp dự kiến: chức năng chuẩn đáp ứng đến đâu, có thể cấu hình phần nào, chỗ nào phải đổi quy trình, tích hợp hoặc phát triển thêm. Kết quả khảo sát thường chưa hoàn toàn rõ ngay sau workshop. Một số yêu cầu thiếu bằng chứng, phương án phụ thuộc bên thứ ba, dữ liệu không đủ hoặc các phòng ban chưa đồng ý cách kiểm soát. Những điểm đó được gọi trong bài là **gap chưa có phương án được phê duyệt** (*unresolved gaps*).

**Blueprint** là thiết kế nghiệp vụ và giải pháp được thống nhất để triển khai: luồng xử lý, vai trò, cấu hình, tích hợp, dữ liệu, kiểm soát và cách kiểm thử. Khi ký blueprint, các bên thường sử dụng tài liệu này để tính ngày công, khóa phạm vi, xây cấu hình và chuẩn bị nghiệm thu. Nếu một gap trọng yếu còn mơ hồ, việc ký blueprint có thể biến một câu hỏi chưa giải quyết thành giả định ngầm. Hậu quả là cấu hình phải làm lại, tích hợp thiếu dữ liệu, không thể đối soát số dư hoặc phát hiện rủi ro phân quyền ngay trước go-live.

Trong phạm vi **ERP_IMPLEMENTATION**, từ lựa chọn giải pháp, khảo sát chênh lệch, thiết kế đến tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và hỗ trợ vận hành, quản lý gap là một **cơ chế kiểm soát quyết định thiết kế**. Mục tiêu không phải ép mọi yêu cầu đều được xây ngay, mà đảm bảo trước khi chốt blueprint, mỗi gap nằm trong phạm vi chốt đều có **quyết định rõ, bằng chứng, trách nhiệm và cách xử lý rủi ro**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt gap chưa có phương án, gap đã chọn phương án nhưng chưa thực hiện, giả định chưa xác minh và yêu cầu mới ngoài phạm vi.
2. Thiết lập **gap register** với mức độ ảnh hưởng, nguồn bằng chứng, chủ sở hữu, hạn quyết định và dấu vết phê duyệt.
3. Xây danh mục lựa chọn dùng chuẩn, cấu hình, thay đổi quy trình, tích hợp, phát triển bổ sung, hoãn giai đoạn hoặc loại khỏi phạm vi.
4. Tổ chức cổng phê duyệt blueprint (*blueprint approval gate*) với quy tắc **go / conditional go / no-go** phù hợp rủi ro.
5. Liên kết gap với quyết định thiết kế, SOW, kế hoạch dữ liệu, SIT/UAT, ngân sách và cutover.
6. Phân tích một tình huống có số liệu, ra quyết định cho gap chưa có phương án và ghi lại hồ sơ cần ký.

## 2. Phân biệt các trạng thái để không hiểu sai tiến độ

Một gap không phải cứ chưa được lập trình thì bị coi là chưa giải quyết. Điều quan trọng trước khi chốt blueprint là **đã có quyết định thiết kế hợp lệ hay chưa**.

| Trạng thái đề xuất | Ý nghĩa | Có đủ điều kiện chốt thiết kế phần liên quan? |
|---|---|---|
| **New** | Điểm khác biệt mới phát hiện, chưa được phân tích | Chưa. Cần người nhận và bước xác minh. |
| **Under analysis** | Đang kiểm tra yêu cầu, chức năng và tác động | Chưa, nếu còn ảnh hưởng quyết định thiết kế. |
| **Options evaluated** | Đã có các phương án và ước lượng nhưng chưa có người có quyền quyết định | Chưa. Có đề xuất không bằng đã phê duyệt. |
| **Decision pending** | Phương án được đề xuất, còn chờ phê duyệt nghiệp vụ, kỹ thuật, tài chính hoặc bảo mật | Chưa, với gap trọng yếu. |
| **Resolved — approved** | Đã chọn và ký phương án, có người thực hiện, tiêu chí kiểm chứng và phụ thuộc rõ | Có thể chốt thiết kế; phần thực thi vẫn có thể ở phía trước. |
| **Deferred — approved** | Đã quyết định không triển khai trong phạm vi chốt, có lý do, phương án vận hành tạm nếu cần và người chấp nhận rủi ro | Chỉ được chốt nếu không làm hỏng quy trình hay kiểm soát bắt buộc của giai đoạn đó. |
| **Rejected — out of scope** | Yêu cầu không thuộc phạm vi sau quyết định có thẩm quyền | Có thể chốt phần liên quan nếu hồ sơ loại trừ và tác động đã rõ. |
| **Reopened** | Quyết định cũ không còn đúng do phát hiện mới hoặc thay đổi có phê duyệt | Phải đánh giá lại tác động lên blueprint đã/chưa ký. |

Tên trạng thái có thể được dự án tùy chỉnh; **định nghĩa và quyền chuyển trạng thái phải cố định**. Không dùng trạng thái “Closed” cho cả ba việc: phương án đã chọn, hạng mục đã làm xong và kịch bản đã nghiệm thu. Nên quản lý riêng:

- **Decision status:** phương án đã được phê duyệt chưa?
- **Implementation status:** thiết kế/cấu hình/tích hợp đã hoàn thành chưa?
- **Verification status:** SIT/UAT, kiểm soát và đối soát đã đạt chưa?

Ví dụ, gap “ERP chưa có báo cáo công nợ theo mã dự án” có thể đã được phê duyệt phương án dùng báo cáo BI lấy dữ liệu ERP (decision resolved), trong khi giao diện và báo cáo chưa xây (implementation open). Blueprint có thể ghi đầy đủ phương án và đường dữ liệu, nhưng **không được báo cáo nhầm là chức năng đã hoàn thành**.

## 3. Thế nào là gap phải chặn ký blueprint?

Không thể quyết định chỉ bằng mức ưu tiên “High/Medium/Low” của người gửi yêu cầu. Hãy xét cả tác động nghiệp vụ, khả năng vận hành an toàn, quyền kiểm soát, dữ liệu, phụ thuộc và phạm vi thiết kế.

### Nhóm gap thường cần xử lý trước khi ký

| Nhóm | Ví dụ | Vì sao ảnh hưởng blueprint? |
|---|---|---|
| **Giao dịch nghiệp vụ cốt lõi** | ERP không xử lý được xuất một phần đơn bán thuộc phạm vi go-live | Chưa xác định được luồng O2C, trạng thái đơn và bàn giao với kho. |
| **Kế toán và đối soát** | Chưa thống nhất cách xử lý hàng đã nhận nhưng hóa đơn chưa đến | Ảnh hưởng tài khoản, khóa sổ, đối soát và dữ liệu mở. |
| **Phân quyền/SoD** | Người tạo nhà cung cấp có thể tự phê duyệt thay đổi tài khoản ngân hàng | Tạo rủi ro kiểm soát không thể bỏ qua chỉ bằng đào tạo. |
| **Tích hợp bắt buộc** | Chưa có phương thức nhận đơn từ CRM hoặc xác nhận xuất từ WMS | Không biết nguồn dữ liệu có thẩm quyền, xử lý lỗi và khả năng chạy đầu-cuối. |
| **Dữ liệu chuyển đổi** | Không có khóa ghép công nợ nguồn sang khách hàng đích | Không đủ cơ sở xác nhận số dư đầu kỳ, có thể không cutover được. |
| **Yêu cầu bắt buộc/tuân thủ** | Chưa rõ cách lưu và truy vết chứng từ theo nghĩa vụ của doanh nghiệp | Không thể xác nhận giải pháp vận hành đáp ứng yêu cầu đã phê duyệt. |
| **Phi chức năng trọng yếu** | Chưa xác minh tính sẵn sàng, khả năng khôi phục, tải cao điểm đối với luồng thiết yếu | Kiến trúc và dịch vụ vận hành chưa thể chốt một cách có cơ sở. |

Một gap có thể **không chặn** nếu được loại khỏi giai đoạn chốt bằng quyết định chính thức, không làm mất điều kiện vận hành an toàn, và các phụ thuộc đã được giải quyết. Chẳng hạn, “dashboard nâng cao theo khu vực” có thể dời sau go-live nếu báo cáo tối thiểu cho tài chính và vận hành vẫn đáp ứng yêu cầu.

**Nguyên tắc:** chặn khi thiếu quyết định cần thiết để các nhóm khác thiết kế đúng và vận hành trong giới hạn rủi ro được chấp nhận. Một bảng trạng thái toàn màu xanh không có giá trị nếu các giả định quan trọng chưa được kiểm chứng.

## 4. Một gap register đủ để quản trị quyết định

Mỗi gap cần có **mã định danh ổn định**, không dùng tên workshop làm khóa vì một vấn đề có thể xuất hiện ở nhiều buổi. Hồ sơ tối thiểu:

| Trường | Nội dung bắt buộc |
|---|---|
| Gap ID / version | Ví dụ GAP-P2P-014; ngày phát hiện và phiên bản cập nhật |
| Quy trình và phạm vi | P2P, O2C, R2R, tồn kho; pháp nhân, kho, chi nhánh, giai đoạn triển khai |
| Yêu cầu và lý do | Giao dịch nào phải xử lý, vì sao cần, kết quả kinh doanh/kiểm soát liên quan |
| Hiện trạng và chức năng chuẩn | As-is có bằng chứng; to-be chuẩn đã demo ở phiên bản ERP dự kiến |
| Mô tả chênh lệch | Khả năng thiếu ở bước nào, với dữ liệu và điều kiện nào |
| Ảnh hưởng | Giao dịch, tài chính, tuân thủ, người dùng, dữ liệu, tích hợp, hiệu năng |
| Mức nghiêm trọng và điều kiện chặn | Critical/High/Medium/Low, nguyên nhân phân loại, ngưỡng/cổng bị chặn |
| Các phương án | Dùng chuẩn, cấu hình, đổi quy trình, tích hợp, tùy chỉnh, hoãn hoặc loại |
| Bằng chứng | Demo, yêu cầu có chữ ký, màn hình, API spec, số liệu mẫu, thử nghiệm khả thi |
| Quyết định/ngoại lệ | Phương án chọn, người duyệt, ngày, giới hạn chấp nhận và điều kiện đi kèm |
| Owner và hạn | Người chịu trách nhiệm quyết định, người thực hiện phân tích, hạn quyết định |
| Phụ thuộc và tác động | Hệ thống, dữ liệu, cấu hình, ngân sách, nhà cung cấp, timeline |
| Xác minh | Test case SIT/UAT, tài liệu đối soát, chỉ số kiểm soát, người ký kết quả |
| Liên kết | Blueprint section, SOW item, CR, risk ID, issue/ticket, decision log |

**Không trộn ba lớp nội dung**: phát biểu về yêu cầu, giả thuyết nguyên nhân, và phương án đề xuất. Ví dụ “phải viết API mới” là một phương án, chưa hẳn là gap. Gap đúng phải mô tả nhu cầu và khả năng thiếu: “CRM phải chuyển đơn đã xác nhận vào ERP trong 5 phút nhưng luồng chuẩn chỉ hỗ trợ đồng bộ theo lô mỗi giờ trong cấu hình hiện tại”; cần kiểm chứng giới hạn sản phẩm trước khi kết luận phải phát triển API.

### Mẫu một dòng gap rút gọn

| Trường | Dữ kiện minh họa |
|---|---|
| Gap ID | GAP-O2C-017 |
| Yêu cầu | Đơn CRM được tạo trong ERP một lần, có trạng thái lỗi và đối soát |
| Gap | Chưa có cơ chế xác nhận ghi nhận và phát lại lỗi không tạo đơn trùng |
| Mức ảnh hưởng | Critical cho go-live giai đoạn 1 |
| Phương án A | API chuẩn + middleware có idempotency, retry và đối soát |
| Phương án B | Nhập file kiểm soát cuối ngày, chỉ khả thi nếu nghiệp vụ chấp nhận trễ |
| Trạng thái | Options evaluated — chưa phê duyệt |
| Người quyết định | Chủ quy trình bán hàng K, tham vấn kiến trúc/bảo mật |
| Phụ thuộc | API spec của nhà cung cấp, quota và sandbox |
| Bằng chứng cần có | PoC gửi trùng, timeout, báo lỗi, đối soát CRM–ERP |
| Hạn | Trước buổi ký blueprint luồng O2C |

Trong thực tế, mức Critical phải gắn với hậu quả đã được thống nhất, ví dụ không có kênh nhận đơn đủ an toàn để vận hành. Một giải pháp tạm có thể được xem xét, nhưng phải chứng minh năng lực thực hiện, thời hạn, kiểm soát và người chấp nhận rủi ro.

## 5. Phân tích mức ảnh hưởng và ưu tiên xử lý

### 5.1. Đánh giá có cấu trúc

Một rubric minh họa có thể chấm mỗi chiều 1–3 điểm:

| Chiều | 1 — Thấp | 2 — Trung bình | 3 — Cao |
|---|---|---|---|
| Tác động nghiệp vụ | Bất tiện, có cách xử lý đơn giản | Chậm quy trình chính hoặc tăng xử lý lại | Không thể chạy luồng cốt lõi/ảnh hưởng khách hàng nghiêm trọng |
| Tài chính và dữ liệu | Sai lệch nhỏ, dễ phát hiện | Ảnh hưởng báo cáo cần đối chiếu bổ sung | Rủi ro số dư trọng yếu, chứng từ mất/trùng |
| Bảo mật và kiểm soát | Không thay quyền nhạy cảm | Cần kiểm soát bổ sung được xác minh | Vượt quyền/SoD trọng yếu chưa có biện pháp |
| Phụ thuộc và lịch | Ít phụ thuộc, dễ đổi | Cần nhiều nhóm hoặc hệ thống | Chặn thiết kế nền, cutover hoặc nhà cung cấp thứ ba |

Tổng 4–12 điểm có thể **hỗ trợ xếp thứ tự phân tích**, nhưng **không thay thế quy tắc chặn**. Một gap có rủi ro kiểm soát nghiêm trọng vẫn phải đưa vào diện chặn dù các chiều còn lại thấp. Ngưỡng do dự án phê duyệt trước; không tự chọn thang để hợp thức hóa quyết định.

### 5.2. Tách ưu tiên xử lý khỏi lựa chọn phương án

**Mức ảnh hưởng** trả lời “nếu không xử lý thì điều gì xảy ra?”. **Độ khẩn cấp** trả lời “cần quyết định trước mốc nào?”. **Độ chắc chắn của giải pháp** trả lời “có đủ bằng chứng lựa chọn này sẽ hoạt động không?”. **Chi phí** trả lời “cần nguồn lực nào?”. Không gộp bốn câu thành một nhãn “High”.

Ví dụ, một báo cáo cần cho kiểm toán có thể chưa cấp thiết trong tuần này nhưng **bắt buộc phải có phương án kiến trúc và nguồn dữ liệu trước khi ký blueprint**. Ngược lại, đổi màu giao diện có thể cần phản hồi sớm cho người dùng nhưng không nhất thiết là blocker.

## 6. Đánh giá phương án cho gap chưa giải quyết

Tổ chức một vòng đánh giá phương án có sự tham gia của chủ quy trình, solution architect, nhóm tích hợp, dữ liệu, bảo mật, tài chính và nhà cung cấp khi cần. Không chỉ yêu cầu một nhà tư vấn “đề xuất nhanh” mà không thử khả năng thực tế.

| Phương án | Khi nào hợp lý | Điều phải kiểm chứng | Rủi ro/chi phí thường phát sinh |
|---|---|---|---|
| **Dùng chức năng chuẩn** | Nghiệp vụ có thể thực hiện đúng bằng luồng ERP có sẵn | Demo đúng phiên bản, role, nghiệp vụ và ngoại lệ | Thay đổi thói quen, đào tạo, thiết kế kiểm soát |
| **Cấu hình chuẩn** | ERP có tùy chọn workflow, tham số, điều kiện, báo cáo | PoC hoặc cấu hình mẫu; không phá chức năng khác | Công cấu hình, kiểm thử regression, bảo trì tham số |
| **Đổi quy trình** | Quy trình hiện tại là nguyên nhân chênh lệch, không phải yêu cầu bắt buộc | Người quyết định, chính sách mới, trách nhiệm và tác động KPI | Đào tạo, quản trị thay đổi, vận hành giai đoạn đầu |
| **Tích hợp hệ thống** | Dữ liệu/sự kiện đang được hệ thống khác quản lý | API, khóa, mapping, độ trễ, retry, đối soát, phân quyền | Phí giao diện, dịch vụ trung gian, vận hành lỗi |
| **Tùy chỉnh/extension** | Yêu cầu thực sự cần và không đáp ứng bằng phương án ít rủi ro hơn | Thiết kế, PoC, tương thích nâng cấp, test và quyền sở hữu | Chi phí phát triển/bảo trì, nợ kỹ thuật, thay đổi phiên bản |
| **Workaround có kiểm soát** | Nhu cầu tạm thời, khối lượng thấp, rủi ro được duyệt | Công suất xử lý, SoD, kiểm tra chéo, nhật ký, hạn kết thúc | Giờ thủ công, sai sót, phụ thuộc con người |
| **Hoãn/loại khỏi phạm vi** | Không bắt buộc với đợt chốt và không gây hỏng quy trình phụ thuộc | Phạm vi giai đoạn, biện pháp tạm, chủ rủi ro, CR/backlog | Lợi ích chưa đạt, tăng chi phí giai đoạn sau |

Với mỗi phương án, ghi **cái được, cái mất, tiền/nguồn lực, ngày hoàn thành, người thực hiện, kiểm soát còn thiếu và bằng chứng**. Nếu giải pháp chuẩn không được nhà cung cấp chứng minh trong phiên bản được báo giá, đừng đánh dấu “fit” chỉ dựa trên tài liệu quảng cáo. Nếu chọn tích hợp, phải xác định hệ thống nguồn có quyền cung cấp sự kiện và trách nhiệm nhà cung cấp thứ ba.

### Ma trận quyết định rút gọn

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| Đúng nghiệp vụ | Có đáp ứng ca chuẩn và ngoại lệ liên phòng ban? |
| An toàn và tuân thủ | Có giữ phân quyền, SoD, audit, đối soát theo mức rủi ro đã duyệt? |
| Tính khả thi | Đã demo/PoC với dữ liệu, phiên bản, API và quyền thật gần thực tế? |
| Thời hạn | Có hoàn tất trước SIT/UAT và cutover của đợt triển khai? |
| Chi phí sở hữu | Có đủ license, cấu hình, phát triển, tích hợp, migration, support và nâng cấp? |
| Dữ liệu | Có nguồn dữ liệu, khóa, thời điểm ghi nhận và cách khắc phục ngoại lệ? |
| Trách nhiệm | Ai triển khai, ai phê duyệt nghiệp vụ, ai xử lý ticket sau go-live? |

**Quy tắc quan trọng:** một phương án có tổng điểm cao nhưng vi phạm yêu cầu bắt buộc về kế toán, bảo mật hoặc vận hành không được tự động thông qua. Các điều kiện bắt buộc cần được đánh dấu đạt/không đạt **trước** khi cân nhắc điểm số và chi phí.

## 7. Quy trình xử lý gap từ khi phát hiện đến khi đủ điều kiện ký

### Bước 1 — Ghi nhận và chống trùng

Mỗi workshop cập nhật gap register tập trung. Tạo một gap ID cho một vấn đề thật; liên kết các yêu cầu hoặc ý kiến trùng về cùng mã. Ghi hiện trạng, hệ thống, giao dịch mẫu và bằng chứng. Không tạo nhiều gap chỉ vì bán hàng, kho và kế toán mô tả cùng một lỗi từ các góc nhìn khác nhau.

### Bước 2 — Xác minh yêu cầu và nguồn sự thật

Chủ quy trình xác nhận **đó có phải nhu cầu cần giải quyết trong đợt triển khai hay không**. Phân biệt luật/chính sách bắt buộc, mong muốn cải tiến và thói quen cũ. Đội giải pháp xác minh chức năng ERP đúng phiên bản và license dự kiến. Dùng dữ liệu giao dịch thực hoặc dữ liệu thử đại diện; nếu chưa rõ nguyên nhân, ghi giả thuyết cần thử.

### Bước 3 — Xác định mức ảnh hưởng và chủ quyết định

Gán độ nghiêm trọng, quy trình phụ thuộc, mốc chặn và **một accountable owner** cho quyết định. Người thực hiện phân tích có thể là tư vấn của đơn vị triển khai nhưng **người quyết định quy tắc nghiệp vụ thường là chủ quy trình khách hàng**. Quyết định về kiến trúc, bảo mật, tài chính hoặc tuân thủ có thể cần chữ ký từ vai trò chuyên trách theo ma trận thẩm quyền.

### Bước 4 — Tìm và kiểm thử các lựa chọn

Không bắt buộc mọi gap đều có ba lựa chọn; quan trọng là đã đánh giá **các lựa chọn có thể thực hiện thực sự**, gồm biện pháp vận hành và không triển khai ngay. Với điểm chưa chắc, chạy demo/PoC ngắn có tiêu chí pass/fail, dữ liệu và người kiểm chứng. Từ chối chấp nhận mệnh đề “sẽ làm được ở giai đoạn xây dựng” nếu chưa có thiết kế hoặc bằng chứng đủ cho quyết định chốt.

### Bước 5 — Phê duyệt, ghi dấu và ràng buộc triển khai

Ghi phương án được chọn, lý do, chủ quyết định, ngày, điều kiện/ngoại lệ, thời điểm hoàn tất, tiêu chí test. Liên kết sang blueprint, backlog, SOW và ngân sách. Mỗi quyết định phải có một người chịu trách nhiệm **đảm bảo hạng mục được thực thi và xác minh**, kể cả khi công việc nằm ở nhà thầu.

### Bước 6 — Rà cổng blueprint theo phạm vi

Trước buổi ký, xuất báo cáo riêng các gap **New/Under analysis/Options evaluated/Decision pending/Reopened** và những deferred cần chấp nhận rủi ro. Xem mức ảnh hưởng và phụ thuộc chứ không chỉ số lượng. Cổng quyết định ghi rõ **phần blueprint được ký, phần chưa được ký và hiệu lực của điều kiện**. Một gap có thể được đóng về mặt quyết định nhưng vẫn là công việc kỹ thuật phải hoàn tất và test ở giai đoạn sau.

### Bước 7 — Kiểm soát khi phát hiện thêm sau ký

Sau khi blueprint đã khóa phiên bản, nếu xuất hiện dữ kiện làm thay đổi thiết kế, **reopen gap** và đánh giá thay đổi (CR) theo quyền hạn. Ghi phần blueprint, cấu hình, mapping, SIT/UAT, tiến độ, tiền và rủi ro bị ảnh hưởng. Không cập nhật âm thầm tài liệu thiết kế rồi xem như đã được phê duyệt.

## 8. Cổng phê duyệt blueprint: go, conditional go và no-go

Việc ký blueprint nên được quyết định bằng **bộ điều kiện đầu vào có thể xác minh**, thay vì câu “mọi phòng đã đồng ý về cơ bản”.

| Điều kiện kiểm tra | Bằng chứng | Hướng xử lý nếu thiếu |
|---|---|---|
| Phạm vi, quy trình và nhóm pháp nhân đã chốt | Scope baseline, process map và chủ quy trình ký | Chưa thể xác nhận thiết kế phần không rõ phạm vi. |
| Gap Critical/High trong phạm vi chốt đã có quyết định hợp lệ | Gap register có option, approval, kế hoạch và điều kiện test | No-go cho phần phụ thuộc cho đến khi quyết định xong. |
| Gap Medium/Low còn mở được kiểm soát | Owner, thời hạn, chứng minh không chặn phụ thuộc, rủi ro được chấp nhận | Có thể xem xét conditional go đối với phần độc lập. |
| Ma trận dữ liệu và nguyên tắc đối soát đủ thiết kế | Data inventory, mapping, chủ dữ liệu và mẫu đối soát | Chưa ký migration design nếu thiếu khóa/chính sách số dư. |
| Kiến trúc tích hợp bắt buộc có đầu mối và hợp đồng giao diện | Interface list, API spec, phụ thuộc và kế hoạch lỗi/retry | Không chốt luồng phụ thuộc vào giao diện chưa biết. |
| Phân quyền và kiểm soát trọng yếu được duyệt | Role matrix/SoD, người phê duyệt, cách kiểm thử | Không ký phần có rủi ro truy cập chưa kiểm soát. |
| Giả định, phụ thuộc và tác động nguồn lực có owner | Assumption/dependency/risk register, SOW/CR nếu cần | Cần chốt điều kiện trước khi lập kế hoạch chắc chắn. |
| Kịch bản nghiệm thu có thể truy về gap/yêu cầu | Requirement traceability matrix và tiêu chí SIT/UAT | Không thể khẳng định phương án có thể kiểm chứng. |

### Quyết định cổng

- **Go:** các điều kiện bắt buộc cho phạm vi ký đều đạt; mọi gap còn lại đã được xử lý về mặt quyết định hoặc có loại trừ hợp lệ; kế hoạch triển khai và kiểm thử rõ.
- **Conditional go:** có thể ký **một phần thiết kế độc lập** hoặc ký với **điều kiện cụ thể không ảnh hưởng kiểm soát bắt buộc**, người chịu trách nhiệm và thời hạn xử lý; ghi ranh giới không được xây/chi tiêu cho phần còn thiếu nếu chưa duyệt. Conditional go không tự động biến một gap Critical thành rủi ro có thể bỏ qua.
- **No-go:** thiếu phương án hợp lệ cho một giao dịch cốt lõi, đối soát số dư trọng yếu, phân quyền nghiêm trọng hoặc tích hợp bắt buộc; chưa có bằng chứng để thiết kế an toàn; cần quyết định lại trước khi ký phần liên quan.

**Ví dụ phần độc lập:** có thể chốt blueprint phân hệ nhân sự đã được kiểm chứng nếu gap điều chuyển hàng giữa hai pháp nhân còn chờ tài chính và chỉ ảnh hưởng luồng kho/kế toán chưa ký. Biên bản phải nói rõ phạm vi nhân sự được ký và phần kho/kế toán đang giữ; không coi toàn bộ chương trình đã qua cổng.

### Hồ sơ quyết định cổng

1. Blueprint version và danh mục quy trình/pháp nhân/kho/module trong phạm vi ký.
2. Danh mục gap theo trạng thái, số lượng, mức độ, owner và tham chiếu quyết định.
3. Danh sách **open blockers** và phần thiết kế bị giữ lại; nếu không có, ghi rõ căn cứ.
4. Các ngoại lệ có điều kiện, rủi ro còn lại, giới hạn sử dụng, người chấp nhận, ngày kiểm tra lại.
5. Những đầu việc triển khai còn mở, SIT/UAT và kế hoạch đối soát tương ứng.
6. Người ký và thẩm quyền; ngày hiệu lực, cơ chế reopen/CR sau khóa phiên bản.

## 9. RACI: ai có quyền chuyển gap sang Resolved?

| Hoạt động | Chủ quy trình K | PM/ban chỉ đạo K | Solution architect / bên triển khai T | Nhà cung cấp ERP N | Dữ liệu / bảo mật / tài chính K |
|---|---|---|---|---|---|
| Phát hiện và mô tả gap | R | I | R | C | C |
| Xác minh khả năng chuẩn và giới hạn nền tảng | C | I | R | A/R | C |
| Phân tích phương án và tác động triển khai | C | I | A/R | C | C |
| Chọn quy tắc nghiệp vụ trong thẩm quyền | A/R | I | C | C | C |
| Phê duyệt thay đổi ngân sách hoặc mốc trọng yếu | C | A/R | C | C | C |
| Phê duyệt kiểm soát dữ liệu, SoD hoặc số dư | C | I | R | C | A/R |
| Chốt blueprint trong phạm vi được ủy quyền | R | A | R | C | C |
| Xây dựng và thử giải pháp đã duyệt trong SOW | C | I | A/R | C | C |
| Ký UAT nghiệm vụ | A/R | I | R | C | C |

**Lưu ý:** đây là ma trận **minh họa**. RACI cấp nhóm có thể xuất hiện nhiều R nhưng mỗi hoạt động chỉ có **một A**, gắn với vai trò cụ thể trong bản dự án thật. Nếu một hàng bao gồm nhiều quyền phê duyệt khác nhau thì tách thành nhiều hàng. N có thể kiêm T; một số yêu cầu bắt buộc bảo mật/tài chính cần quy trình phê duyệt riêng. Không để tư vấn tích hợp tự ký chấp nhận rủi ro nghiệp vụ thay khách hàng.

## 10. Các tình huống gap đặc biệt trước khi chốt blueprint

### 10.1. Không đủ bằng chứng về chức năng chuẩn

Nhà cung cấp nói ERP hỗ trợ đối soát ba chiều (PO–nhận–hóa đơn) nhưng chưa chứng minh được hóa đơn có giá lệch trong phạm vi mua hàng thật. Không đánh dấu “fit” ngay. Ghi **Decision pending**, tạo demo dùng dữ liệu mẫu có chênh giá/số lượng, yêu cầu kiểm tra bút toán và quyền duyệt. Nếu kết quả sai, mở phương án cấu hình hoặc thay quy trình kèm đánh giá kiểm soát.

### 10.2. Gap phụ thuộc hệ thống ngoài ERP

ERP xử lý đơn bán nhưng CRM hiện tại không cung cấp mã giao dịch duy nhất hoặc API xác nhận ghi nhận. Đội tích hợp không thể đảm bảo retry không tạo trùng nếu không có thiết kế khóa định danh và trạng thái. Cần làm rõ trách nhiệm với chủ CRM, interface contract, luật idempotency, khả năng truy log và đối soát. Không ký luồng O2C chỉ dựa trên lời hứa “sẽ đồng bộ được”.

### 10.3. Gap do dữ liệu chuyển đổi chưa sạch

ERP đích có danh mục vật tư đúng nhưng dữ liệu nguồn có đơn vị tính không đồng nhất. Đây có thể là **data readiness gap**, không phải thiếu tính năng phần mềm. Cần phân công chủ dữ liệu, quy tắc làm sạch, ánh xạ, thử chuyển, ngưỡng đối soát và hạn khóa dữ liệu. Nếu sai quy đổi có thể làm lệch tồn, giá vốn và công nợ, không chuyển trạng thái resolved khi chỉ ghi “sẽ làm sạch sau”.

### 10.4. Gap về phân quyền có rủi ro kiểm soát

Khách hàng cần tách quyền tạo nhà cung cấp với duyệt thay đổi tài khoản thanh toán. Nếu ERP chuẩn không đáp ứng role chi tiết, phân tích workflow phê duyệt bổ sung, kiểm soát độc lập hoặc giải pháp khác. Workaround “quản lý kiểm tra email cuối tháng” có thể không phù hợp rủi ro đã xác định. Cần người sở hữu rủi ro có quyền ký, kiểm thử người dùng được phép/bị cấm và nhật ký thay đổi.

### 10.5. Gap chưa thuộc giai đoạn triển khai

Báo cáo quản trị theo dòng sản phẩm cần dữ liệu lịch sử nhiều năm, trong khi giai đoạn đầu chỉ chuyển số dư và đơn đang mở. Nếu báo cáo không bắt buộc để vận hành an toàn, có thể **defer** nhưng phải công bố giới hạn báo cáo, nguồn lưu lịch sử, người nhận trách nhiệm và kế hoạch triển khai sau. Không tự quảng bá KPI mà hệ thống giai đoạn đầu chưa đo được.

### 10.6. Hai phòng ban bất đồng quy tắc

Sales muốn cho phép xuất bán khi tồn khả dụng âm để không trễ giao; kho và tài chính yêu cầu cấm âm nhằm giữ sổ đáng tin. Đây **không phải gap kỹ thuật thuần túy**. Phải làm rõ chính sách chấp nhận đơn, reservation, backorder, phê duyệt giao một phần và thời điểm giảm tồn. Chủ quy trình liên phòng ban hoặc sponsor ra quyết định có kiểm soát trước khi T cấu hình.

## 11. Tình huống thực hành: chốt blueprint bán hàng và kho

**Bối cảnh giả định:** Công ty phân phối Minh Phát chuẩn bị triển khai ERP cho bán hàng, kho và kế toán tại hai kho trong một pháp nhân. CRM là hệ thống nhận đơn; WMS xác nhận xuất; ERP là hệ thống quản trị và ghi sổ. Dự án đặt mục tiêu xử lý **1.000 đơn hợp lệ/ngày** và dự kiến ký blueprint luồng O2C vào cuối giai đoạn khảo sát. Tất cả số liệu dưới đây dùng để luyện phân tích, không phải SLA ngành.

Nhóm fit-gap ghi nhận:

| ID | Phát hiện | Trạng thái đầu bài | Rủi ro nếu chốt khi còn mơ hồ |
|---|---|---|---|
| GAP-01 | CRM gửi đơn qua API; chưa rõ khóa chống ghi trùng và cách phát lại khi timeout | Options evaluated | Có thể tạo trùng đơn, đặt giữ tồn hai lần hoặc làm lệch doanh thu/đối soát. |
| GAP-02 | WMS gửi số thực xuất nhưng thiếu tham chiếu lô khi mặt hàng bắt buộc truy lô | Under analysis | Không thể truy lô đã xuất hoặc đối soát đúng dòng đơn. |
| GAP-03 | Bán hàng muốn vượt tồn khả dụng; kế toán và kho không đồng ý | Decision pending | Không rõ chính sách reservation, xuất âm và bảo vệ dữ liệu. |
| GAP-04 | Dashboard doanh thu theo khu vực cần thêm phân cấp quản trị | Options evaluated | Chậm báo cáo quản trị, nhưng không nhất thiết chặn luồng cốt lõi. |

**Thông tin phục vụ GAP-01:** giả định **2%** của 1.000 đơn/ngày gặp timeout mạng khi gửi. Mỗi đơn cần **10 phút** xử lý thủ công nếu không có cách tự động xác nhận và retry an toàn. Các timeout không đồng nghĩa chắc chắn đơn bị mất hoặc trùng: cần kiểm tra trạng thái ERP trước khi gửi lại.

### 11.1. Định lượng để hiểu tác động và không nhầm với nguyên nhân

Nếu chưa có giải pháp, số đơn cần điều tra theo giả định:

```text
1.000 đơn/ngày × 2% = 20 đơn/ngày
20 đơn × 10 phút/đơn = 200 phút/ngày = 3 giờ 20 phút/ngày
```

Đây là **ước lượng công sức xử lý trường hợp timeout**, không phải “20 đơn chắc chắn bị tạo trùng”. Để xác định rủi ro ghi trùng, phải đo số yêu cầu gửi lại, số đơn ERP thực sự tạo, độ trễ xác nhận và tỷ lệ idempotency sai. Không dùng xác suất timeout làm tỷ lệ lỗi ghi sổ.

### 11.2. Đề xuất và kiểm chứng phương án

| Gap | Phương án khả thi đề xuất | Kiểm chứng trước khi ra quyết định | Ai quyết định |
|---|---|---|---|
| GAP-01 | Dùng mã yêu cầu duy nhất từ CRM; middleware lưu trạng thái, tra cứu ERP trước retry; đối soát cuối ngày | PoC timeout, retry ba lần, gửi lặp, tình huống ERP đã tạo đơn nhưng CRM chưa nhận phản hồi; đối soát mã và lượng | Chủ O2C K phê duyệt nghiệp vụ; kiến trúc/bảo mật xác nhận cơ chế; T/N chứng minh kỹ thuật |
| GAP-02 | WMS ghi lot thực xuất cho SKU bắt buộc; truyền cả lot và tham chiếu delivery line về ERP | SIT xuất nhiều lô cho một đơn, đổi lô khi picking, gửi lặp và xử lý thiếu lot | Chủ kho/chủ dữ liệu K; T và bên WMS xây/kiểm thử |
| GAP-03 | Cấm goods issue âm; đơn có thể backorder/giao một phần theo quyền duyệt; quy tắc reservation rõ | Workshop bán hàng–kho–kế toán; UAT hết tồn, hàng bị hold, đơn xuất một phần | Sponsor/chủ quy trình được ủy quyền K |
| GAP-04 | Dời dashboard nâng cao sang giai đoạn 2; vẫn giữ báo cáo doanh thu pháp nhân tối thiểu cần vận hành | Chứng minh báo cáo bắt buộc vẫn có, nguồn dữ liệu lịch sử được lưu và ai chịu trách nhiệm hạng mục sau | Chủ quản trị báo cáo K và PM theo thẩm quyền |

Các phương án ở bảng **chưa tự động được coi là đã phê duyệt**. Để chuyển từ “đề xuất” sang Resolved/Deferred, phải có biên bản quyết định, phạm vi, phụ thuộc kỹ thuật, chi phí, lịch, người thực hiện và tiêu chí SIT/UAT tương ứng.

### 11.3. Buổi họp gate và kết quả minh họa

Giả sử trước ngày ký blueprint, nhóm dự án đã:

- Chạy PoC GAP-01: yêu cầu có cùng khóa giao dịch khi gửi lại chỉ tạo **một** đơn ERP; log tra cứu trạng thái và đối soát đầy đủ trong tập thử. K/N/T ký kết quả kỹ thuật và nghiệp vụ.
- Chốt interface contract GAP-02, chứng minh bản thử gửi được lot theo dòng thực xuất; xác nhận bên WMS chịu phát sự kiện và T chịu mapping/đối soát.
- Được chủ quy trình liên phòng ban phê duyệt GAP-03: không cho phép goods issue âm, dùng backorder và giao một phần với điều kiện/role xác định.
- Được cấp có thẩm quyền duyệt hoãn GAP-04 sang giai đoạn 2; báo cáo tối thiểu vẫn đáp ứng, có owner và ngày rà lại.

Khi đó **có thể xem xét Go cho thiết kế O2C trong phạm vi đã xác minh**, dù code tích hợp cuối cùng chưa triển khai. Hồ sơ vẫn phải đưa các test bắt buộc của GAP-01/02/03 sang SIT/UAT và điều kiện trước go-live; GAP-04 vào backlog có kiểm soát.

Nếu GAP-02 **chưa** xác nhận WMS có thể cấp lot thực xuất, nhóm **không nên ký phần thiết kế truy lô và xuất kho phụ thuộc**, vì việc mất dữ liệu lot có thể làm hỏng yêu cầu cốt lõi. Có thể chốt riêng một phần nghiệp vụ độc lập nếu biên bản chỉ rõ ranh giới, người chấp nhận và phần còn bị giữ. Không đánh dấu toàn bộ blueprint của ba phân hệ là “Approved” khi còn blocker.

### 11.4. Dòng gap register sau quyết định — ví dụ

| ID | Decision status sau gate | Đầu ra còn phải thực hiện | Điều kiện test/giai đoạn |
|---|---|---|---|
| GAP-01 | Resolved — approved | Hoàn thiện middleware, monitoring, tài liệu retry | SIT timeout và gửi lặp; UAT đối soát CRM–ERP |
| GAP-02 | Resolved — approved, nếu PoC đạt | Xây giao diện xuất theo lot, định nghĩa reject thiếu lot | SIT nhiều lô/đổi lô; UAT xuất đúng lot |
| GAP-03 | Resolved — approved | Cấu hình backorder, rule quyền duyệt | UAT hết hàng, giao một phần, negative permission test |
| GAP-04 | Deferred — approved | Thêm backlog và mốc giai đoạn 2 | Xác nhận báo cáo tối thiểu giai đoạn 1 đạt |

Trạng thái **Resolved** ở đây chỉ nói quyết định thiết kế đã đủ căn cứ, không phải các test đã Pass. Nếu phát hiện sau đó API/giới hạn sản phẩm không giống PoC, reopen GAP-01 và đánh giá lại thiết kế/CR.

## 12. Liên kết gap với tài liệu và kế hoạch thực thi

Một gap được giải quyết phải để lại **dấu vết từ nhu cầu đến bằng chứng nghiệm thu**.

```mermaid
flowchart TD
    A[Yêu cầu và bằng chứng hiện trạng] --> B[Gap register: nguyên nhân và ảnh hưởng]
    B --> C[Phương án, PoC và đánh giá rủi ro]
    C --> D{Có quyết định hợp lệ?}
    D -->|Không| E[Giữ phần blueprint phụ thuộc, escalations]
    E --> C
    D -->|Có| F[Blueprint + SOW + backlog có phiên bản]
    F --> G[Cấu hình, tích hợp, migration, phân quyền]
    G --> H[SIT, UAT, đối soát]
    H --> I{Đạt tiêu chí?}
    I -->|Không| J[Defect/CR, đánh giá lại gap nếu thiết kế sai]
    J --> C
    I -->|Có| K[Readiness gate, cutover, hỗ trợ vận hành]
```

| Hồ sơ nhận thông tin từ gap | Nội dung phải cập nhật |
|---|---|
| **Blueprint** | Quy trình to-be, sự kiện, điểm kiểm soát, màn hình/role, sơ đồ dữ liệu, ngoại lệ, giả định |
| **SOW/hợp đồng** | Phần việc của nhà cung cấp, sản phẩm bàn giao, điều kiện nghiệm thu, đầu vào của khách hàng |
| **Solution backlog/WBS** | ID hạng mục, owner, ước tính ngày công, phụ thuộc, thời hạn |
| **Data migration plan** | Mã nguồn–đích, làm sạch, quy tắc mapping, đối soát, người ký số dư |
| **Interface catalog** | Hệ thống nguồn/đích, API, event key, retry, hàng đợi lỗi, reconciliation |
| **Security/SoD matrix** | Vai trò được tạo/duyệt/sửa/hủy, trường hợp quyền bị cấm, audit |
| **SIT/UAT** | Test case liên kết Gap ID, dữ liệu và expected result, lỗi phải đóng |
| **Risk and change log** | Rủi ro còn lại, giải pháp tạm, người chấp nhận, CR, chi phí và lịch |
| **Cutover & hypercare runbook** | Điều kiện chuyển đổi, thao tác ngoại lệ, đầu mối và quy trình xử lý sự cố |

**Ví dụ ma trận truy vết:**

| Gap | Blueprint | Hạng mục thực thi | Test | Người ký |
|---|---|---|---|---|
| GAP-01 | BP-O2C-4.2 | INT-CRM-01 | SIT-INT-08, UAT-O2C-12 | Chủ O2C và IT K |
| GAP-02 | BP-WMS-3.1 | INT-WMS-03 | SIT-WMS-07, UAT-WHS-09 | Trưởng kho và chủ dữ liệu K |
| GAP-03 | BP-O2C-5.4 | CFG-ATP-02 | UAT-O2C-15, SEC-ROLE-06 | Chủ bán hàng–kho theo phân quyền |
| GAP-04 | BP-REPORT-EXCL-01 | BACKLOG-RPT-22 | Giai đoạn 2 | Chủ báo cáo K |

Các mã là giả định để minh họa cách liên kết; không thuộc bất kỳ hệ thống triển khai thực tế nào. Một điều kiện test có thể liên kết nhiều gap nếu là luồng đầu-cuối, nhưng phải đọc ra được từng tiêu chí nào đã đạt.

## 13. Kiểm soát thay đổi sau khi chốt blueprint

Blueprint chỉ có ý nghĩa khi quản lý phiên bản. Nếu một gap phát hiện sau khi ký buộc đổi chính sách hoặc kiến trúc, hãy xử lý qua các bước:

1. **Ghi phát hiện mới**: Gap ID cũ được reopen hay tạo ID mới có tham chiếu; dữ kiện nào làm thay đổi kết luận trước?
2. **Đánh giá tác động**: quy trình, dữ liệu, tích hợp, phân quyền, cấu hình, tài liệu, chi phí, lịch và các test đã chạy.
3. **Xác định trách nhiệm**: nếu thiết kế đã duyệt thiếu do phạm vi mới hay lỗi thực hiện trong SOW? Không mặc định mọi thay đổi đều tính phí.
4. **Đưa ra lựa chọn**: sửa thiết kế ngay, giải pháp tạm có kiểm soát, chuyển giai đoạn hoặc không chấp nhận.
5. **Phê duyệt CR/ngoại lệ**: theo ngưỡng và điều kiện hợp đồng, có owner và hạn; cập nhật bản blueprint/scope được kiểm soát.
6. **Kiểm thử lại và đóng**: chạy regression cho luồng bị ảnh hưởng, xác minh dữ liệu/migration và cập nhật runbook trước go-live.

Một gap mới về phân quyền khi đã hoàn tất UAT có thể đòi hỏi mở thêm **negative permission test** và chạy lại các ca nhạy cảm. Không xem việc sửa một màn hình cấu hình là đủ khi thay đổi làm ảnh hưởng nhiều phân hệ.

## 14. Những sai lầm thường gặp và cách ngăn chặn

| Sai lầm | Hậu quả | Biện pháp |
|---|---|---|
| Đánh dấu gap “Resolved” vì đã viết ý tưởng | Người thực hiện tưởng thiết kế đã được phê duyệt | Bắt buộc decision owner, ngày, chữ ký và bằng chứng option |
| Chốt blueprint khi gap Critical chưa có phương án | Thiết kế phụ thuộc thiếu logic, làm lại sau này | No-go phần liên quan, chốt riêng phần độc lập nếu có thể |
| Nhầm thiếu dữ liệu nguồn với thiếu tính năng ERP | Tùy chỉnh vô ích, vẫn không migrate được | Profiling và mapping dữ liệu trước khi quyết định giải pháp |
| Đánh giá chỉ theo số gap chưa đóng | Một blocker lớn bị che bởi nhiều gap nhỏ | Báo theo mức độ, phụ thuộc và quyền chặn, không chỉ tổng số |
| Không đưa workaround vào kiểm thử | Giải pháp tạm bị quá tải hoặc bỏ kiểm soát | Định lượng công suất, SoD, owner, hạn kết thúc và UAT |
| Cho nhà tích hợp tự quyết định thay đổi chính sách nghiệp vụ | Cấu hình không được các phòng ban chấp nhận | Chủ quy trình K ký quyết định, kiến trúc/T/N tư vấn |
| Tách fit-gap khỏi hợp đồng và ngân sách | Có thiết kế nhưng không có bên nhận làm | Liên kết SOW, WBS, báo giá, phụ thuộc và CR |
| Dùng “ngoài phạm vi” để bỏ qua nhu cầu bắt buộc | Go-live không an toàn hoặc vi phạm cam kết | Chỉ hoãn khi được chủ rủi ro phù hợp chấp nhận và có giải pháp hợp lệ |
| Không ghi phiên bản decision log | Mỗi nhóm triển khai theo kết luận khác nhau | Khóa version, lịch review và quy trình reopen |
| Không chuyển gap sang SIT/UAT | Thiếu bằng chứng phương án chạy được | Mỗi gap có test ID, expected result và người ký |

## 15. Bài tập tự thực hành

**Tình huống độc lập với ví dụ trên:** Công ty dịch vụ thiết bị triển khai ERP cho mua hàng, kho phụ tùng, công việc kỹ thuật viên và kế toán. Trong fit-gap có ba điểm:

- **GAP-S01:** phiếu dịch vụ đã hoàn thành phải truy được serial thiết bị và lô phụ tùng thực dùng; ứng dụng hiện trường hiện chỉ ghi SKU, chưa có LotID. Giai đoạn 1 gồm dịch vụ cần truy lô theo chính sách nội bộ. Chưa có phương án tích hợp được phê duyệt.
- **GAP-S02:** trưởng bộ phận muốn dashboard thời gian hoàn tất dịch vụ theo tổ kỹ thuật, nhưng báo cáo này chưa cần cho điều hành tuần đầu; dữ liệu nguồn vẫn được lưu và có báo cáo tối thiểu. Đã có đề xuất dời giai đoạn 2, chưa ký.
- **GAP-S03:** ERP chuẩn cho phép người tạo phiếu điều chỉnh tồn tự phê duyệt nếu cấu hình role mặc định; chủ kho đề nghị tách quyền tạo và duyệt, đội cấu hình đã demo được nhưng chờ chủ kiểm soát nội bộ phê duyệt ma trận quyền.

Giả định ngày ký blueprint toàn bộ quy trình dịch vụ–kho chỉ còn ba ngày làm việc; bên tích hợp có thể thực hiện một PoC hai ngày nếu được cấp API ứng dụng hiện trường. Các mức thời gian chỉ là dữ kiện của bài tập.

**Yêu cầu:**

1. Xác định trạng thái quyết định phù hợp cho từng gap và gap nào phải chặn phần blueprint liên quan.
2. Với GAP-S01, ghi tối thiểu hai phương án có thể đánh giá và bằng chứng cần có để chọn phương án.
3. Ai phải ra quyết định với GAP-S02 và GAP-S03? Vì sao “đã demo được” chưa đồng nghĩa được chốt?
4. Đề xuất một phương án gate decision nếu S01 chưa có API và chưa chạy PoC tới hạn ký; có thể ký riêng phần nào nếu độc lập?
5. Với S01 đã được phê duyệt phương án tích hợp sau đó, hãy nêu ba kịch bản SIT/UAT và hồ sơ phải cập nhật.

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. **S01 Under analysis/Decision pending** tùy mức đã có option, nhưng chưa có phương án được phê duyệt: chặn thiết kế phần truy lô và phiếu dịch vụ liên quan. **S02 Decision pending** cho đề xuất defer: chưa được coi là hoãn chính thức nếu chưa duyệt. **S03 Decision pending:** cần chủ kiểm soát có thẩm quyền ký SoD; nếu tách quyền là yêu cầu kiểm soát bắt buộc, chặn phần role/adjustment trước khi ký.
2. S01 có thể chọn **bổ sung LotID bắt buộc trên ứng dụng hiện trường và đồng bộ theo WorkOrderID/UsageID** hoặc **chuyển ghi nhận tiêu hao lô vào ERP/mobile ERP có kiểm soát**; đánh giá khả năng kỹ thuật, công suất thực tế và trải nghiệm kỹ thuật viên. PoC cần ghi đúng lô thực dùng, chống ghi trùng, xử lý offline/retry, truy ngược từ phiếu dịch vụ về lô nhận và truy xuôi từ lô tới thiết bị/khách.
3. S02 do chủ báo cáo và người được phân quyền duyệt phạm vi/giai đoạn quyết định; phải xác nhận tác động lợi ích và mốc giai đoạn 2. S03 do chủ kho cùng kiểm soát nội bộ/bảo mật theo thẩm quyền phê duyệt; demo kỹ thuật chứng minh khả năng, **không thay chữ ký quyết định kiểm soát**.
4. Nếu S01 chưa có API/PoC, **No-go cho thiết kế truy lô dịch vụ phụ thuộc S01**. Chỉ có thể ký một phần độc lập, ví dụ phân hệ kế toán hoặc dữ liệu danh mục không bị S01 chi phối, khi điều kiện và ranh giới được ghi rõ; không ký toàn bộ dưới nhãn conditional go để bỏ qua thiếu kiểm soát.
5. Có thể thử: (i) xuất dùng hai lô cùng SKU cho một work order và truy về đúng lô; (ii) bản ghi offline được gửi lặp không tạo hai lần tiêu hao; (iii) một lô cảnh báo truy xuôi tới đúng phiếu dịch vụ/serial và không lấy lô khác. Cập nhật gap register, decision log, blueprint dữ liệu, interface contract, SOW/WBS/chi phí, mapping, SIT/UAT, quyền, kế hoạch migration và runbook hypercare.

</details>

## 16. Checklist trước buổi ký blueprint

Người điều phối và chủ quy trình có thể kiểm tra nhanh:

1. **Danh sách gap được chốt phiên bản:** có mã, phạm vi, vấn đề, bằng chứng, độ nghiêm trọng và trạng thái hiện tại.
2. **Không còn blocker thiếu quyết định** trong phạm vi ký; nếu có, phần thiết kế đó được giữ lại và ghi rõ trong biên bản.
3. **Mọi gap được đánh dấu Resolved** đều có phương án đã duyệt, người ký, giới hạn, đầu việc, hạn và tiêu chí kiểm chứng.
4. **Gap Deferred/Out of scope** có phê duyệt, ảnh hưởng được đánh giá, kế hoạch/biện pháp nếu cần và không phá yêu cầu bắt buộc của đợt triển khai.
5. **Phụ thuộc quan trọng đã có đầu vào được kiểm chứng:** API, dữ liệu, role, nhà cung cấp thứ ba, bằng chứng PoC, môi trường.
6. **Blueprint, SOW, WBS và chi phí** thống nhất với quyết định; không còn công việc phải làm mà không ai nhận trách nhiệm.
7. **Migration, tích hợp và phân quyền** có mapping, nguyên tắc đối soát, kiểm soát lỗi và người phê duyệt.
8. **SIT/UAT có đường truy vết về gap** và chỉ tiêu đạt rõ ràng; điều kiện nghiệm thu nghiệp vụ không bị nhầm với trạng thái lập trình.
9. **Rủi ro và giả định còn lại** có owner, người chấp nhận đúng quyền, ngày xem lại và tiêu chí dừng/leo thang.
10. **Biên bản gate** ghi rõ Go, Conditional go hoặc No-go theo từng phần, người ký, phiên bản và cách xử lý gap mới sau khi khóa.

**Thông điệp cốt lõi:** blueprint chỉ đáng ký khi các quyết định cần thiết đã đủ chắc để giao việc, kiểm thử và vận hành một cách có kiểm soát. Gap chưa có phương án không mất đi khi đổi trạng thái; nó chỉ được giải quyết khi **phương án, bằng chứng, quyền phê duyệt, rủi ro và điểm kiểm chứng** đã được thể hiện trong hồ sơ dự án.
