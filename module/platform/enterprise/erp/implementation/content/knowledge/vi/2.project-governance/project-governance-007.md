# Quản lý quyết định và lưu vết cơ sở lựa chọn trong dự án triển khai ERP

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt quyết định dự án với vấn đề, giả định, yêu cầu, thay đổi phạm vi và biên bản họp.
2. Xây dựng **sổ đăng ký quyết định** (decision register) và một **hồ sơ cơ sở lựa chọn** (decision rationale) có thể kiểm tra về sau.
3. Xác định người đề xuất, người đánh giá, người có thẩm quyền phê duyệt và thời điểm cần chuyển cấp quyết định.
4. So sánh các phương án bằng ràng buộc bắt buộc, tiêu chí có trọng số, rủi ro và bằng chứng kiểm chứng.
5. Truy vết quyết định từ yêu cầu kinh doanh đến thiết kế, cấu hình, tích hợp, dữ liệu, kiểm thử, chuyển đổi và hỗ trợ vận hành.
6. Quản lý thay đổi hoặc thay thế quyết định mà không làm mất lịch sử.

## 1. Vì sao quyết định cần được quản trị riêng?

Dự án triển khai ERP bao gồm lựa chọn giải pháp, khảo sát chênh lệch (fit-gap), thiết kế quy trình, cấu hình, phát triển mở rộng, phân quyền, tích hợp, chuyển đổi dữ liệu, kiểm thử liên phòng ban, nghiệm thu và hỗ trợ sau khi đưa vào sử dụng. Những hoạt động này thường phụ thuộc lẫn nhau: một lựa chọn trong phân hệ bán hàng có thể làm thay đổi cách ghi nhận công nợ, luồng tích hợp kho hoặc kịch bản đối soát kế toán.

Một dự án có thể có nhiều cuộc họp nhưng vẫn thiếu cơ sở để trả lời các câu hỏi quan trọng:

- **Đã chọn gì?** Phạm vi, phương án và điều kiện áp dụng cụ thể là gì?
- **Vì sao chọn?** Những tiêu chí, giả định, ràng buộc, dữ kiện và lựa chọn thay thế nào đã được cân nhắc?
- **Ai có quyền chọn?** Ai khuyến nghị, ai phản biện và ai chịu trách nhiệm phê duyệt?
- **Quyết định có hiệu lực từ khi nào?** Áp dụng cho đợt triển khai, đơn vị, môi trường và phiên bản nào?
- **Hệ quả là gì?** Những yêu cầu, thiết kế, ngân sách, kiểm thử và kế hoạch chuyển đổi nào bị ảnh hưởng?
- **Điều gì khiến phải xem xét lại?** Điều kiện kiểm chứng, thời hạn và sự kiện kích hoạt là gì?

**Quản lý quyết định** là quy trình kiểm soát việc hình thành, phê duyệt, thực thi và rà soát các lựa chọn ảnh hưởng đến dự án. **Lưu vết cơ sở lựa chọn** là việc lưu lại lý do và bằng chứng đủ rõ để người khác hiểu vì sao một phương án được chọn tại thời điểm đó, kể cả khi những người tham gia ban đầu không còn làm dự án.

Một quyết định được ghi nhận tốt giúp hạn chế tranh luận lại từ đầu, tránh các nhóm triển khai theo nhiều cách khác nhau, làm rõ trách nhiệm và cung cấp bằng chứng cho kiểm toán, nghiệm thu hoặc phân tích sự cố. Tuy nhiên, hồ sơ quyết định **không thay thế** tài liệu yêu cầu, kế hoạch dự án, phê duyệt thay đổi hay biên bản kiểm thử; nó liên kết đến các tài liệu đó.

## 2. Phân biệt những loại thông tin thường bị nhầm lẫn

| Loại thông tin | Câu hỏi chính | Ví dụ trong dự án ERP | Cách quản lý |
|---|---|---|---|
| **Yêu cầu** | Hệ thống cần đáp ứng điều gì? | Đơn hàng đã xác nhận phải được cập nhật vào ERP trong tối đa 15 phút. | Danh mục yêu cầu, tiêu chí nghiệm thu và truy vết yêu cầu |
| **Vấn đề (issue)** | Điều gì đang cản trở tiến độ hoặc chất lượng? | Tích hợp đơn hàng hiện có độ trễ 4 giờ. | Issue log, chủ sở hữu, hạn xử lý |
| **Rủi ro (risk)** | Điều gì có thể xảy ra và gây tác động? | API có thể bị giới hạn lưu lượng trong giờ cao điểm. | Risk register, biện pháp ứng phó |
| **Giả định** | Điều gì được tạm xem là đúng và phải kiểm chứng? | Nhà cung cấp cho phép 20.000 yêu cầu API mỗi giờ. | Assumption log, nguồn xác nhận, thời hạn |
| **Quyết định** | Phương án nào được chấp thuận, bởi ai và vì sao? | Chọn tích hợp API có hàng đợi, retry và đối soát thay cho batch ban đêm. | Decision register và hồ sơ lý do |
| **Yêu cầu thay đổi (change request)** | Cần điều chỉnh đường cơ sở nào? | Bổ sung ngân sách vận hành hàng đợi và giám sát tích hợp. | Quy trình kiểm soát thay đổi, phê duyệt đúng thẩm quyền |
| **Hành động (action)** | Ai thực hiện việc gì, trước khi nào? | Nhóm tích hợp thực hiện thử tải trước ngày chốt thiết kế. | Action log và kế hoạch thực hiện |

Ví dụ, câu “Thống nhất dùng API” trong biên bản họp chỉ là **tín hiệu** rằng một quyết định có thể đã được đưa ra. Muốn coi đó là quyết định có hiệu lực, cần biết nội dung chính xác, người có thẩm quyền, tiêu chí đánh giá, phạm vi áp dụng và bằng chứng phê duyệt. Nếu cuộc họp chỉ đồng ý “nghiên cứu thêm API”, đó là một hành động hoặc đề xuất, chưa phải quyết định cuối cùng.

## 3. Những quyết định cần được ghi nhận

Không cần tạo hồ sơ nặng nề cho mọi lựa chọn nhỏ. Ưu tiên đưa vào sổ quyết định khi lựa chọn thỏa ít nhất một điều kiện sau:

- Thay đổi hoặc khóa phạm vi, lịch trình, ngân sách, yêu cầu hay tiêu chí nghiệm thu.
- Ảnh hưởng nhiều phòng ban, pháp nhân, địa điểm, phân hệ hoặc nhà cung cấp.
- Ảnh hưởng đến tính đúng đắn của hạch toán, đối soát số liệu, dữ liệu gốc hoặc báo cáo.
- Liên quan bảo mật, phân quyền, phân tách nhiệm vụ, quyền riêng tư hoặc yêu cầu kiểm soát bắt buộc.
- Định hình kiến trúc, phương án tích hợp, chiến lược chuyển đổi dữ liệu hoặc kế hoạch cutover.
- Có chi phí đảo ngược lớn, khó hoàn tác hoặc làm phát sinh phụ thuộc lâu dài.
- Có bất đồng giữa các bên hoặc phải chấp nhận một rủi ro ngoại lệ.

Một số nhóm quyết định tiêu biểu:

| Nhóm | Quyết định điển hình | Bên cần tham gia đánh giá |
|---|---|---|
| Phạm vi và quy trình | Giữ quy trình chuẩn của ERP hay chấp thuận tùy biến | Chủ quy trình, quản lý sản phẩm, tư vấn triển khai |
| Kiến trúc và tích hợp | API, sự kiện hay xử lý theo lô; chiến lược xử lý lỗi | Kiến trúc sư, chủ hệ thống nguồn/đích, vận hành |
| Dữ liệu | Chọn nguồn chuẩn, quy tắc ánh xạ, xử lý dữ liệu thiếu | Data owner, kế toán, chủ quy trình, nhóm migration |
| Phân quyền | Quyền phê duyệt chứng từ và phân tách nhiệm vụ | Chủ quy trình, an toàn thông tin, kiểm soát nội bộ |
| Kiểm thử | Chấp nhận điều kiện nghiệm thu hay mở rộng vòng kiểm thử | UAT lead, chủ nghiệp vụ, QA, chủ rủi ro |
| Cutover | Thứ tự chuyển đổi, tiêu chí go/no-go, kế hoạch quay lui | Quản lý triển khai, vận hành, lãnh đạo được ủy quyền |
| Nhà cung cấp | Chấp nhận giải pháp thay thế hoặc điều khoản triển khai | Mua sắm, pháp chế, chủ ngân sách, sponsor |

**Nguyên tắc phân loại:** Ghi nhận quyết định ở mức đủ để thay đổi hành vi của nhóm triển khai. Một quyết định lớn có thể có các quyết định con được liên kết với nhau; tránh ghi gộp những lựa chọn có chủ sở hữu và thẩm quyền khác nhau vào một dòng duy nhất.

## 4. Mô hình quản trị quyền quyết định

Quyền quyết định phải dựa trên **điều lệ dự án, ma trận phân quyền được phê duyệt và quy trình quản lý thay đổi** của tổ chức. Bảng sau là mô hình minh họa để xây dựng ma trận phù hợp; không phải quy định mặc định cho mọi doanh nghiệp.

| Vai trò | Trách nhiệm thường gặp | Ví dụ thẩm quyền cần quy định rõ |
|---|---|---|
| Sponsor / Ban chỉ đạo | Xử lý đánh đổi cấp chiến lược, cấp vốn, ưu tiên giữa đơn vị | Thay đổi đáng kể phạm vi, chi phí, mốc triển khai |
| Business process owner | Xác nhận nghiệp vụ, kiểm soát và mức độ chấp nhận giải pháp | Quyết định nghiệp vụ trong phạm vi được ủy quyền |
| Solution / Design Authority | Đánh giá kiến trúc, khả năng tương thích và nợ kỹ thuật | Chấp thuận thiết kế theo tiêu chuẩn kiến trúc |
| Data owner | Quyết định định nghĩa dữ liệu, nguồn chuẩn và đối soát thuộc miền quản lý | Quy tắc quản trị, làm sạch, đối chiếu dữ liệu |
| Security / Internal Control | Đánh giá rủi ro phân quyền, tuân thủ và ngoại lệ kiểm soát | Phê duyệt hoặc từ chối theo chính sách hiện hành |
| Project manager / PMO | Điều phối hồ sơ, hạn quyết định, tác động và truyền thông | Quyết định vận hành trong giới hạn đã ủy quyền |
| Change Control Board (nếu có) | Xem xét yêu cầu thay đổi đường cơ sở | Chấp thuận thay đổi theo ngưỡng được giao |
| Đối tác triển khai | Phân tích phương án, đưa khuyến nghị và bằng chứng | Chỉ có quyền quyết định khi được ủy quyền chính thức |

Với mỗi hồ sơ, phân biệt ít nhất bốn vai trò: **người đề xuất** (đặt vấn đề), **người chịu trách nhiệm phân tích** (gom bằng chứng), **người ra quyết định** (có thẩm quyền chấp thuận) và **người triển khai/kiểm chứng** (thực hiện và đo kết quả). Có thể dùng DACI hoặc RACI nếu dự án đã thống nhất, nhưng phải nêu **một chủ thể phê duyệt cuối cùng** hoặc quy tắc đồng phê duyệt rõ ràng.

Ba tình huống phải **chuyển cấp** thay vì tự quyết ở nhóm triển khai:

1. Lựa chọn vượt ngân sách, phạm vi hay thời hạn được ủy quyền.
2. Các chủ quy trình có lợi ích xung đột, không tìm được phương án trong quyền hạn hiện có.
3. Lựa chọn tác động tới kiểm soát bắt buộc, số liệu tài chính, bảo mật hoặc quyết định go-live mà người đang xử lý không có quyền miễn trừ.

PMO có thể quản lý sổ đăng ký, theo dõi quá hạn và nhắc họp; **quản trị sổ không tự động đồng nghĩa có quyền phê duyệt nội dung**. Người tham gia họp không mặc nhiên là người phê duyệt.

## 5. Quy trình vòng đời quyết định

Quy trình dưới đây dùng được cho cả quyết định nghiệp vụ và kỹ thuật, với mức tài liệu hóa tương ứng với rủi ro.

### Bước 1. Khởi tạo và khoanh phạm vi

Ghi rõ câu hỏi cần giải quyết, nguyên nhân, deadline, phạm vi đơn vị/phân hệ/đợt triển khai và hệ quả nếu chưa quyết. Liên kết yêu cầu hoặc issue phát sinh. Viết câu hỏi để có thể đưa ra lựa chọn cụ thể, ví dụ: “Làm thế nào đồng bộ đơn hàng đã xác nhận vào ERP trong tối đa 15 phút?” thay vì “Xử lý tích hợp”.

### Bước 2. Xác định ràng buộc và tiêu chí

Tách **điều kiện bắt buộc** khỏi tiêu chí ưu tiên:

- Điều kiện bắt buộc: tuân thủ quy định, nguyên tắc kiểm soát, yêu cầu an ninh, SLA đã phê duyệt, tương thích hợp đồng hoặc giới hạn dữ liệu.
- Tiêu chí ưu tiên: tổng chi phí sở hữu, khả năng bảo trì, tốc độ triển khai, mức phù hợp với quy trình chuẩn, trải nghiệm người dùng, khả năng mở rộng.

Nêu nguồn và người xác nhận từng điều kiện. Không dùng tổng điểm để hợp thức hóa một phương án đã vi phạm yêu cầu bắt buộc.

### Bước 3. Đề xuất và thu thập bằng chứng

Mô tả ít nhất hai phương án khả thi khi tình huống cho phép, gồm cả phương án giữ nguyên trạng thái nếu hợp lý. Thu thập ước tính chi phí, phân tích fit-gap, thử nghiệm ý tưởng (proof of concept), số liệu hiệu năng, ý kiến chuyên môn, rủi ro và phụ thuộc. Gắn nguồn, người cung cấp, ngày thu thập và phiên bản; phân biệt số liệu **đã kiểm chứng** với **giả định**.

### Bước 4. Đánh giá phương án và tác động

Loại phương án vi phạm điều kiện bắt buộc, sau đó chấm các phương án còn lại bằng tiêu chí có trọng số hoặc phân tích định tính. Xem tác động đến quy trình xuyên phòng ban, dữ liệu, kiến trúc, ngân sách, kiểm thử, đào tạo, cutover và vận hành. Thể hiện rõ những điểm bất lợi của phương án khuyến nghị.

### Bước 5. Xin phê duyệt đúng thẩm quyền

Đưa đề xuất, ý kiến phản biện và các ngoại lệ chưa được xử lý đến đúng người quyết định. Ghi bằng chứng phê duyệt theo kênh hợp lệ của tổ chức: workflow phê duyệt, văn bản, chữ ký số hoặc biên bản có xác nhận. “Không ai phản đối” chỉ được coi là chấp thuận nếu quy tắc phê duyệt im lặng đã được quy định chính thức.

### Bước 6. Công bố, triển khai và liên kết truy vết

Công bố quyết định đến các bên bị ảnh hưởng, chỉ định action owner, hạn thực hiện và cập nhật tài liệu liên quan. Liên kết hồ sơ quyết định tới yêu cầu, thiết kế, cấu hình/mã nguồn, quy tắc dữ liệu, test case và mục cutover. Nếu quyết định thay đổi đường cơ sở, khởi tạo yêu cầu thay đổi theo quy trình tương ứng.

### Bước 7. Kiểm chứng kết quả

Đo xem điều kiện chấp thuận có đạt được không: kết quả SIT/UAT, số liệu đối soát, thử tải, kiểm tra phân quyền hoặc kết quả diễn tập cutover. Quyết định đã được duyệt **không đồng nghĩa phương án đã đáp ứng trong thực tế**.

### Bước 8. Rà soát, thay thế hoặc đóng

Rà soát khi xuất hiện thông tin mới, giả định không còn đúng, điều kiện kiểm chứng thất bại, yêu cầu thay đổi hoặc tới mốc định kỳ đã quy định. Nếu cần thay đổi lựa chọn, tạo hồ sơ quyết định mới hoặc phiên bản có lịch sử đầy đủ, liên kết “thay thế / bị thay thế” và thực hiện kiểm soát thay đổi. Không sửa âm thầm lý do của quyết định cũ để phù hợp với thực tế mới.

### Trạng thái nên được định nghĩa rõ

Một bộ trạng thái tham khảo gồm:

- **DRAFT:** Đang hình thành câu hỏi và bằng chứng.
- **UNDER_REVIEW:** Đang lấy ý kiến chuyên môn và đánh giá phương án.
- **PENDING_APPROVAL:** Đã có khuyến nghị, chờ người có thẩm quyền.
- **APPROVED / REJECTED / DEFERRED:** Đã chấp thuận, bác bỏ hoặc hoãn có lý do và mốc xem xét lại.
- **IMPLEMENTING:** Quyết định đã duyệt và đang được thực hiện.
- **VERIFIED:** Đã có bằng chứng thực hiện và kiểm chứng điều kiện.
- **SUPERSEDED:** Được quyết định khác thay thế, vẫn giữ lịch sử.

Đây là trạng thái của **quyết định**, không phải tiến độ hoàn thành của toàn dự án. Tránh một nhãn mơ hồ “Done” cho cả việc phê duyệt, triển khai và nghiệm thu.

## 6. Cấu trúc hồ sơ quyết định có thể truy xuất

Một dòng sổ đăng ký giúp tra cứu nhanh; hồ sơ chi tiết có thể nằm ở trang hoặc tệp có mã định danh ổn định. Tối thiểu nên quản lý các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và tiêu đề | Mã duy nhất, mô tả một lựa chọn cụ thể; ví dụ DEC-ERP-014 |
| Câu hỏi / vấn đề | Tại sao phải quyết định, cần chọn giữa những gì |
| Phạm vi, độ ưu tiên | Phân hệ, pháp nhân, wave, môi trường, mức tác động |
| Nguồn phát sinh | Mã yêu cầu, issue, risk, fit-gap hoặc change request |
| Người đề xuất và phân tích | Cá nhân/nhóm chịu trách nhiệm tổng hợp dữ kiện |
| Người quyết định | Vai trò và người có thẩm quyền theo ma trận phân quyền |
| Mốc thời gian | Ngày yêu cầu, hạn quyết định, ngày phê duyệt, ngày hiệu lực |
| Ràng buộc bắt buộc | Điều kiện loại trừ phương án không đủ điều kiện |
| Tiêu chí và trọng số | Định nghĩa tiêu chí, đơn vị đo, quy tắc chấm |
| Các phương án | Kể cả phương án bị loại và lý do bị loại |
| Bằng chứng | Link tới POC, báo giá, thử tải, phân tích rủi ro, phản biện |
| Quyết định và lý do | Phương án được chọn, đánh đổi được chấp nhận, giới hạn |
| Điều kiện / giả định | Điều kiện trước hiệu lực, cách kiểm chứng, thời hạn |
| Tác động và hành động | Thiết kế, dữ liệu, kiểm thử, chi phí, chủ sở hữu, hạn |
| Xác nhận phê duyệt | Thời điểm, người phê duyệt và bản ghi có thể kiểm tra |
| Trạng thái / lịch sử | Các mốc, lý do cập nhật, hồ sơ bị thay thế hoặc thay thế |
| Đường liên kết | Yêu cầu, thay đổi, thiết kế, test, cutover, vận hành |

Các trường cần **nhất quán về mã ID** và có đường dẫn tồn tại bền vững. Nếu dùng bảng tính làm sổ đăng ký, không nên chỉ lưu một cột “Ghi chú”; hồ sơ lý do và chứng cứ nên có liên kết riêng. Nếu dùng hệ thống quản lý công việc, tránh dựa vào đường dẫn tạm hoặc file đính kèm không được cấp quyền cho người cần nghiệm thu.

Có thể áp dụng nguyên tắc: **một quyết định — một mã — một nguồn ghi nhận chính thức — nhiều liên kết sử dụng**. Tránh duy trì nhiều phiên bản không đồng bộ ở email, bảng tính và trang nhóm.

## 7. Ví dụ xuyên suốt: chọn phương án tích hợp đơn hàng

*Tình huống và số liệu sau chỉ để minh họa cách ra quyết định, không phải cấu hình bắt buộc cho một nền tảng ERP cụ thể.*

Doanh nghiệp đang triển khai ERP đồng bộ với hệ thống nhận đơn. Yêu cầu **REQ-INT-008** quy định đơn hàng đã xác nhận ở hệ thống nguồn phải có mặt trong ERP **không quá 15 phút** sau sự kiện xác nhận, để các bộ phận bán hàng, kho và kế toán có dữ liệu nhất quán trước bước xử lý tiếp theo.

Nhóm dự án đề xuất:

- **A — API có cơ chế hàng đợi, thử lại và đối soát:** cập nhật gần thời gian thực; phát sinh chi phí triển khai/giám sát và cần xử lý lỗi trùng lặp.
- **B — Batch mỗi đêm:** chi phí triển khai thấp và vận hành quen thuộc; không đáp ứng độ trễ 15 phút.

Các bên xác nhận điều kiện bắt buộc trước khi chấm điểm: độ trễ tối đa 15 phút, dữ liệu truyền được bảo vệ, có nhật ký lỗi/đối soát và không tạo chứng từ trùng. Phương án B đã **không đạt điều kiện bắt buộc về độ trễ**; không được chọn chỉ vì rẻ hoặc có tổng điểm cao.

Để làm rõ cách lượng hóa đánh đổi, nhóm vẫn thực hiện bảng chấm điểm minh họa sau (điểm 1–5: 5 là tốt nhất; trọng số tổng 100%). Điểm chưa phải bằng chứng cuối cùng và cần được chủ tiêu chí xác nhận.

| Tiêu chí ưu tiên | Trọng số | A: API | B: Batch đêm |
|---|---:|---:|---:|
| Độ chính xác và khả năng xử lý nhất quán | 30% | 5 | 3 |
| Khả năng phục hồi khi xảy ra lỗi | 25% | 3 | 4 |
| Tổng chi phí sở hữu | 20% | 3 | 5 |
| Khả năng vận hành, giám sát | 15% | 3 | 4 |
| Thời gian triển khai | 10% | 3 | 5 |
| **Điểm trọng số** | **100%** | **3,60** | **4,00** |
| **Đạt điều kiện tối đa 15 phút?** | **Bắt buộc** | **Có điều kiện, cần kiểm chứng** | **Không** |

Cách tính điểm A: 5 × 0,30 + 3 × 0,25 + 3 × 0,20 + 3 × 0,15 + 3 × 0,10 = **3,60**. Điểm B là 4,00 nhưng chỉ có giá trị tham khảo, vì phương án B không qua vòng điều kiện bắt buộc. Phương án A chỉ đủ điều kiện phê duyệt thực thi khi kiểm thử xác minh giới hạn 15 phút, xử lý trùng lặp, khôi phục lỗi và đối soát được đáp ứng.

Không nên dùng bảng điểm để tạo vẻ khách quan giả. Nếu hai phương án đều đạt điều kiện, cần kiểm tra độ nhạy: thay đổi trọng số, chi phí hoặc khối lượng giao dịch có đảo thứ hạng không? Nếu có, trình bày khoảng bất định, người xác nhận dữ kiện và phép thử bổ sung trước khi chọn.

### Hồ sơ quyết định minh họa

~~~yaml
decisionId: DEC-ERP-014
title: "Phương án đồng bộ đơn hàng đã xác nhận vào ERP"
sourceRequirement: REQ-INT-008
scope: "Tích hợp đơn hàng; wave triển khai đầu tiên"
question: "Đồng bộ cách nào để độ trễ tối đa 15 phút?"
requestedBy: "Chủ quy trình bán hàng"
analysisOwner: "Trưởng nhóm tích hợp"
decisionAuthority: "Hội đồng thiết kế theo phân quyền dự án"
options:
  - "A: API + hàng đợi + retry + đối soát"
  - "B: Batch mỗi đêm"
mandatoryConstraints:
  - "Độ trễ tối đa 15 phút"
  - "Không tạo chứng từ trùng"
  - "Có nhật ký lỗi và cơ chế đối soát"
recommendation: "A"
rationale: >
  B không đáp ứng điều kiện về độ trễ; A cho phép thiết kế
  cơ chế cập nhật, chống trùng và theo dõi dữ liệu.
requiredEvidence:
  - "POC xác minh độ trễ và tải cực đại"
  - "Kết quả SIT cho retry, chống trùng và đối soát"
proposedDecision: "Đề nghị chấp thuận A sau khi hoàn tất các điều kiện kiểm chứng"
status: "PENDING_APPROVAL"
relatedArtifacts:
  - "ARCH-INT-02"
  - "SIT-INT-041"
  - "UAT-SALES-017"
reviewTrigger: "POC/SIT không đạt điều kiện hoặc SLA kinh doanh thay đổi"
~~~

Trong ví dụ này, trạng thái **PENDING_APPROVAL** có chủ ý: đây là bản đề xuất gửi người có thẩm quyền. Chỉ chuyển sang **APPROVED** khi có phê duyệt hợp lệ và ghi lại ngày, người phê duyệt, chứng cứ. Nếu phê duyệt có điều kiện, phải ghi rõ ai kiểm chứng điều kiện và điều gì xảy ra nếu không đạt; không mặc định coi điều kiện chưa hoàn tất là đã nghiệm thu.

### Từ đề xuất đến triển khai

Giả sử POC sau đó cho thấy API xử lý được tải thử nghiệm, độ trễ đo được nằm trong 15 phút và không phát sinh chứng từ trùng trong bộ kiểm thử đã xác định. Hồ sơ quyết định cần bổ sung **bằng chứng cụ thể**: phiên bản hệ thống, mẫu dữ liệu, tải thử, mốc thời gian, kết quả đo, lỗi còn mở và người xác nhận. Đây vẫn là bằng chứng trong phạm vi thử nghiệm, chưa tự bảo đảm mọi điều kiện vận hành thực tế.

Khi phê duyệt chính thức, nhóm thực hiện phải cập nhật thiết kế tích hợp, phương án monitoring, các test case, kế hoạch triển khai và hướng dẫn xử lý giao dịch lỗi. Nếu cần tăng ngân sách hoặc thay đổi đường cơ sở, hồ sơ quyết định **liên kết đến** yêu cầu thay đổi đã được duyệt; bản thân quyết định kiến trúc không tự cấp thêm ngân sách.

## 8. Truy vết từ cơ sở lựa chọn tới nghiệm thu

Giá trị của decision register tăng mạnh khi mỗi quyết định nối được tới các tạo phẩm triển khai. Một chuỗi minh họa:

~~~text
REQ-INT-008 (yêu cầu cập nhật trong 15 phút)
       |
       v
DEC-ERP-014 (quyết định dùng API có đối soát)
       |
       v
ARCH-INT-02 (thiết kế tích hợp được duyệt)
       |
       v
CFG-INT-03 (cấu hình và triển khai luồng)
       |
       +--> SIT-INT-041 (thử lỗi, tải và chống trùng)
       |
       +--> UAT-SALES-017 (nghiệp vụ xác nhận dữ liệu)
       |
       +--> CUT-INT-009 (cutover, giám sát và quay lui)
       |
       v
HC-023 (theo dõi sự cố trong giai đoạn hỗ trợ)
~~~

Các mã trên là ví dụ. Tên, cấu trúc và công cụ của tổ chức có thể khác, nhưng quan hệ cần trả lời được ít nhất ba kiểu câu hỏi:

- **Truy xuôi:** Khi DEC-ERP-014 thay đổi, những thiết kế, kiểm thử, tài liệu vận hành hoặc hoạt động cutover nào cần cập nhật?
- **Truy ngược:** Vì sao ARCH-INT-02 yêu cầu hàng đợi và chống trùng? Nguồn yêu cầu và quyết định nào cho phép?
- **Đối chiếu thực tế:** Có bằng chứng SIT/UAT xác nhận những điều kiện quyết định đã dựa vào không? Những lỗi tồn đọng đã được chấp thuận ở đúng cấp chưa?

Một quyết định liên quan dữ liệu cũng cần nối tới định nghĩa trường dữ liệu, quy tắc mapping, kết quả migration rehearsal và biên bản đối soát. Quyết định về quyền truy cập cần nối tới ma trận vai trò, nguyên tắc phân tách nhiệm vụ và kết quả kiểm tra quyền. Trong các luồng tài chính, mối liên kết đến bằng chứng kiểm soát và người xác nhận nghiệp vụ đặc biệt quan trọng.

**Không đánh đồng “có đường link” với “đã truy vết đủ”.** Liên kết phải đúng phiên bản, chỉ đến nội dung có thể kiểm tra và được cập nhật khi quyết định thay đổi. Khi một hồ sơ bị thay thế, các hạng mục chịu ảnh hưởng phải được đánh giá lại thay vì chỉ sửa tên quyết định trong tài liệu.

## 9. Xử lý bất đồng, ngoại lệ và quyết định tạm thời

### Khi các phòng ban không thống nhất

Ghi nhận từng phương án và tác động theo góc nhìn của các nhóm. Ví dụ, bán hàng muốn thao tác ít bước, kế toán muốn điểm kiểm soát trước khi ghi nhận doanh thu, còn kho muốn chứng từ xuất phát hành đúng thời điểm. Cần đối chiếu yêu cầu, quy định kiểm soát, thời gian xử lý và kịch bản xuyên phòng ban; sau đó chuyển người có thẩm quyền quyết định phần đánh đổi vượt quyền của từng nhóm.

Hồ sơ phải lưu ý kiến phản biện có ý nghĩa cùng lý do chấp thuận hoặc bác bỏ. Không biến “đã đồng thuận” thành câu che đi xung đột chưa giải quyết.

### Khi cần quyết định tạm thời

Có thể sử dụng một quyết định **tạm thời, có thời hạn** để tránh chặn toàn bộ dự án, nhưng phải kèm:

- Phạm vi và thời hạn hiệu lực.
- Giả định chưa kiểm chứng.
- Kiểm soát bù trừ và mức rủi ro được người có thẩm quyền chấp thuận.
- Kết quả thử nghiệm hoặc sự kiện buộc phải xem xét lại.
- Người sở hữu và ngày chốt quyết định cuối.

Không dùng nhãn “tạm thời” để tự ý bỏ qua phân tách nhiệm vụ, yêu cầu bảo mật, cân đối sổ sách hoặc điều kiện bắt buộc của go-live.

### Khi một quyết định bị thay thế

Giả sử yêu cầu đồng bộ thay từ 15 phút thành vài giây sau một đợt mở rộng nghiệp vụ. DEC-ERP-014 có thể không còn phù hợp; tạo quyết định tiếp theo, chẳng hạn DEC-ERP-026, ghi rõ yêu cầu mới, bằng chứng mới và những tác động cần xử lý. Gắn quan hệ “DEC-ERP-026 thay thế DEC-ERP-014” và giữ nguyên lý do lịch sử của DEC-ERP-014. Ngày hiệu lực, phiên bản và phạm vi từng quyết định phải phân biệt được.

## 10. Gắn quyết định với quản trị dữ liệu và chuyển đổi hệ thống

Một tình huống khác trong ERP là dữ liệu số dư đầu kỳ và các khoản công nợ còn mở. Khi diễn tập migration, tổng số dư công nợ phải thu trong ERP mới khác dữ liệu nguồn tại thời điểm chốt. Đừng ghi vội “chấp nhận số chênh và go-live”.

Trước khi đề xuất quyết định, nhóm phải xác định:

1. **Phạm vi đối soát:** Công ty, loại tiền, ngày chốt, nguồn dữ liệu, tài khoản tổng hợp và danh sách khoản mở.
2. **Chênh lệch:** Giá trị và số lượng bản ghi; phân rã theo đối tượng, loại tiền, kỳ và nguyên nhân.
3. **Tiêu chí chấp nhận:** Quy định kế toán, kiểm soát và ngưỡng đã được phê duyệt; không tự nghĩ ra ngưỡng dung sai.
4. **Phương án:** Sửa dữ liệu nguồn, sửa mapping, chạy lại migration hoặc trì hoãn bước liên quan; mỗi phương án có chi phí và rủi ro.
5. **Thẩm quyền:** Chủ dữ liệu, kế toán và người có trách nhiệm phê duyệt cutover theo quy định.
6. **Bằng chứng:** Báo cáo đối soát trước/sau xử lý, nhật ký migration, biên bản xác nhận và test hồi quy.

Nếu một kiểm soát bắt buộc yêu cầu đối soát khớp hoàn toàn, không được dùng tổng điểm phương án hay áp lực tiến độ để bỏ qua. Hồ sơ quyết định lúc đó nên ghi **kế hoạch xử lý chênh lệch, thay đổi cutover hoặc hoãn go-live**, cùng nguồn phê duyệt phù hợp.

Từ góc nhìn quản trị, đây là điểm giao giữa decision register, issue log, kết quả kiểm thử, báo cáo đối soát và hồ sơ quyết định go/no-go. Liên kết chính xác giúp giải thích vì sao một đợt chuyển đổi được phép tiếp tục hoặc phải dừng.

## 11. Tổ chức vận hành sổ quyết định

### Quy ước và nhịp làm việc

- **Định danh:** Mã duy nhất, không tái sử dụng; quy tắc đặt mã áp dụng xuyên các nhóm.
- **Nguồn chính thức:** Một nơi quản lý trạng thái, chủ sở hữu và liên kết đến hồ sơ chi tiết.
- **Thời hạn:** Mỗi yêu cầu quyết định có ngày cần quyết và hệ quả nếu trễ; PMO tổng hợp các mục quá hạn.
- **Rà soát trong họp quản trị:** Xem những quyết định đang chờ, có bất đồng, quá hạn hoặc cần chuyển cấp; không đọc lại mọi quyết định đã đóng.
- **Quản lý phiên bản:** Theo dõi ai thay đổi trường nào, khi nào và vì sao. Với các quyết định có ảnh hưởng lớn, lưu bản chụp bằng chứng tại thời điểm duyệt theo chính sách lưu trữ.
- **Kiểm soát truy cập:** Hạn chế chỉnh sửa cho người được phân quyền; cung cấp quyền xem cho bên cần thực hiện và kiểm toán. Bảo vệ dữ liệu nhạy cảm, thông tin giá mua, dữ liệu cá nhân và thông tin an ninh theo chính sách doanh nghiệp.
- **Bàn giao:** Chuyển danh sách quyết định còn điều kiện, nợ kỹ thuật, ngoại lệ, giả định chưa đóng và lịch rà soát cho nhóm vận hành/hypercare.

Một công cụ đơn giản như bảng quyết định liên kết đến hồ sơ và bằng chứng đã có thể đủ cho dự án nhỏ. Với dự án nhiều đơn vị hoặc nhiều đợt, thường cần phân quyền, lịch sử cập nhật, workflow phê duyệt và tra cứu theo yêu cầu/phân hệ/đợt triển khai.

### Chỉ số theo dõi chất lượng quản trị

| Chỉ số | Cách hiểu và lưu ý |
|---|---|
| Thời gian chờ quyết định | Từ ngày hồ sơ đủ điều kiện trình duyệt đến ngày có kết luận; phân tích theo cấp phê duyệt |
| Quyết định quá hạn | Số hồ sơ còn mở đã quá ngày cần quyết; ưu tiên theo tác động tới đường găng |
| Tỷ lệ hồ sơ có cơ sở lựa chọn | Hồ sơ đủ tiêu chí, phương án, bằng chứng và lý do / tổng hồ sơ thuộc diện bắt buộc |
| Tỷ lệ liên kết truy vết đầy đủ | Hồ sơ thuộc phạm vi kiểm tra có đủ liên kết cần thiết / tổng hồ sơ được kiểm tra |
| Số quyết định bị mở lại | Đánh giá nguyên nhân: dữ liệu thiếu, thay đổi yêu cầu, thử nghiệm thất bại hoặc thay đổi bên ngoài |
| Quyết định có điều kiện chưa được kiểm chứng | Số hồ sơ đã phê duyệt có điều kiện nhưng chưa có bằng chứng kiểm chứng đúng hạn |

Chỉ số dùng để phát hiện nút thắt và cải thiện cách ra quyết định. **Nhiều quyết định được phê duyệt nhanh không chắc tốt hơn** nếu thông tin yếu, sai thẩm quyền hoặc chưa kiểm tra hệ quả. Khi báo cáo tỷ lệ, phải chỉ rõ kỳ đo, tập hồ sơ và tiêu chuẩn “đủ”.

## 12. Sai sót thường gặp và cách khắc phục

| Sai sót | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu “đồng ý phương án A” | Mất lý do, không biết các điều kiện đã xét | Lưu câu hỏi, tiêu chí, phương án bị loại và bằng chứng |
| Người chủ trì họp tự xem là người duyệt | Phê duyệt vượt thẩm quyền | Kiểm tra ma trận ủy quyền, ghi người ký và thời điểm |
| Chấm điểm trước khi xét điều kiện bắt buộc | Chọn phương án vi phạm SLA/kiểm soát | Loại phương án không hợp lệ trước bước xếp hạng |
| Tiêu chí không có nguồn, số liệu không có ngày | Quyết định dựa trên giả định cũ | Gắn chủ sở hữu giả định, nguồn và thời hạn kiểm chứng |
| Nhiều bảng quyết định riêng lẻ | Phát sinh bản ghi mâu thuẫn | Thống nhất một nguồn chính thức và mã ID |
| Cập nhật quyết định nhưng không cập nhật test/cutover | Triển khai trái với lựa chọn đã duyệt | Truy vết hai chiều và đưa tác động vào change control |
| Sửa đè lý do quyết định cũ | Mất lịch sử kiểm toán | Lưu phiên bản, hồ sơ thay thế và ngày hiệu lực |
| Xem phê duyệt là hoàn thành triển khai | Không chứng minh được kết quả | Theo dõi riêng bước triển khai và kiểm chứng |

## 13. Mẫu ngắn dùng khi lập một quyết định mới

Sử dụng cấu trúc sau trong công cụ quản trị của dự án, điều chỉnh cho đúng vai trò và kênh phê duyệt đã thống nhất:

~~~text
MÃ QUYẾT ĐỊNH:
TIÊU ĐỀ / CÂU HỎI CẦN CHỐT:
PHẠM VI / WAVE / NGÀY CẦN QUYẾT:
YÊU CẦU, VẤN ĐỀ, RỦI RO LIÊN QUAN:
NGƯỜI ĐỀ XUẤT / NGƯỜI PHÂN TÍCH:
NGƯỜI CÓ THẨM QUYỀN PHÊ DUYỆT:
RÀNG BUỘC BẮT BUỘC (KÈM NGUỒN):
CÁC TIÊU CHÍ, TRỌNG SỐ, QUY TẮC ĐÁNH GIÁ:
PHƯƠNG ÁN 1 / ƯU, NHƯỢC / BẰNG CHỨNG:
PHƯƠNG ÁN 2 / ƯU, NHƯỢC / BẰNG CHỨNG:
RỦI RO, GIẢ ĐỊNH VÀ Ý KIẾN PHẢN BIỆN:
KHUYẾN NGHỊ VÀ CƠ SỞ LỰA CHỌN:
KẾT LUẬN / NGÀY HIỆU LỰC / ĐIỀU KIỆN:
BẰNG CHỨNG PHÊ DUYỆT:
TÁC ĐỘNG / NGƯỜI THỰC HIỆN / THỜI HẠN:
LIÊN KẾT THIẾT KẾ, TEST, CHANGE, CUTOVER:
ĐIỀU KIỆN KIỂM CHỨNG / NGÀY RÀ SOÁT:
TRẠNG THÁI / LỊCH SỬ / QUYẾT ĐỊNH THAY THẾ:
~~~

Trước khi chuyển hồ sơ từ đề xuất sang phê duyệt, người điều phối nên tự kiểm tra: câu hỏi có đủ hẹp để chọn không; điều kiện bắt buộc đã được xác nhận chưa; người ký có đúng quyền không; lựa chọn bị bác có giải thích không; chứng cứ đủ mới và đáng tin không; tác động tới các phòng ban đã rà soát chưa; ai cập nhật các tài liệu phụ thuộc; và bằng chứng nào chứng tỏ quyết định đã được thực hiện thành công.

## 14. Bài tập vận dụng

Một doanh nghiệp muốn rút ngắn thời gian phê duyệt mua hàng. Nhóm dự án đề xuất bỏ bước phê duyệt thứ hai trong ERP để đạt mục tiêu xử lý nhanh hơn, nhưng kiểm soát nội bộ cho rằng bước này bắt buộc ở một số loại giao dịch.

Hãy xây dựng một hồ sơ quyết định gồm: câu hỏi cần chốt; hai đến ba phương án; điều kiện bắt buộc cần xác minh; người có thẩm quyền; bằng chứng phải có; các hệ thống/tài liệu cần cập nhật khi lựa chọn được duyệt; và điều kiện xem xét lại.

**Gợi ý tự đối chiếu:** Không nên chỉ so sánh số phút xử lý. Cần kiểm tra chính sách phân quyền, phân tách nhiệm vụ, ngưỡng và loại giao dịch, tần suất ngoại lệ, lịch sử gian lận/sai sót (nếu được phép truy cập) và mục tiêu kiểm soát. Những phương án đáng cân nhắc có thể gồm giữ phê duyệt hai cấp cho giao dịch rủi ro cao, định tuyến tự động theo ngưỡng đã được phê duyệt hoặc cải thiện thông báo/ủy quyền hợp lệ. Kết luận phải do cấp có thẩm quyền theo chính sách doanh nghiệp chấp thuận, sau đó kiểm chứng bằng test workflow, kiểm tra quyền và kết quả UAT.

**Điểm cần ghi nhớ:** Trong triển khai ERP, quyết định tốt là quyết định có phạm vi rõ, căn cứ có thể xác minh, đúng thẩm quyền, được truyền đạt và có truy vết đến kết quả thực tế. Hồ sơ lưu vết khiến một lựa chọn có thể được đánh giá lại khi điều kiện thay đổi, đồng thời giữ được lịch sử vì sao nó hợp lý tại thời điểm được đưa ra.
