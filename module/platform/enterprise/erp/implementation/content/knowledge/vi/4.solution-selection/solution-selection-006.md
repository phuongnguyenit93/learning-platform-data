# Đánh giá mô hình triển khai và khả năng mở rộng theo lộ trình

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **mô hình cung cấp/vận hành ERP** (SaaS, môi trường riêng do nhà cung cấp quản lý, tại chỗ, kết hợp) với **chiến lược đưa ERP vào sử dụng** (đồng loạt, thí điểm, theo giai đoạn).
2. Đánh giá mô hình triển khai dựa trên nhu cầu nghiệp vụ, kiến trúc tích hợp, dữ liệu, phân quyền, an toàn, tính sẵn sàng, nguồn lực vận hành và tổng chi phí sở hữu.
3. Chuyển kế hoạch phát triển doanh nghiệp thành các yêu cầu mở rộng **có thể kiểm chứng** về người dùng, đơn vị tổ chức, lưu lượng giao dịch, khối lượng dữ liệu và tích hợp.
4. Áp dụng tiêu chí bắt buộc, chấm điểm có trọng số và bằng chứng từ nhà cung cấp để lựa chọn giải pháp ERP phù hợp từng giai đoạn.
5. Xây dựng lộ trình triển khai gắn với kiểm thử liên phòng ban, di chuyển và đối soát dữ liệu, điều kiện go/no-go, hỗ trợ vận hành và khả năng nâng cấp/mở rộng về sau.

Bài thuộc chương **Lựa chọn giải pháp** trong **ERP_IMPLEMENTATION**: lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit-gap*) đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Hai loại quyết định thường bị gọi chung là “mô hình triển khai”

Khi chọn ERP, cần tách ít nhất hai trục quyết định:

- **Triển khai và vận hành hệ thống ở đâu, do ai chịu trách nhiệm?** Đây là mô hình cung cấp và vận hành công nghệ: dịch vụ phần mềm SaaS, môi trường riêng được quản lý, hệ thống tại trung tâm dữ liệu doanh nghiệp, hoặc một kiến trúc kết hợp.
- **Đưa ERP vào hoạt động theo cách nào?** Đây là chiến lược triển khai nghiệp vụ: đưa toàn bộ phạm vi vào sử dụng trong một đợt (*big bang*), theo phân hệ/quy trình/chi nhánh (*phased rollout*), hoặc triển khai thí điểm trước khi nhân rộng (*pilot then rollout*).

Hai trục **độc lập tương đối**: một giải pháp SaaS có thể triển khai từng chi nhánh; một ERP tại chỗ cũng có thể chạy big bang. Chọn “cloud” không tự động xác định được kế hoạch chuyển dữ liệu, lịch UAT hay thứ tự mở rộng nghiệp vụ.

~~~mermaid
flowchart TD
    A["Mục tiêu kinh doanh và yêu cầu ERP"] --> B["Chọn mô hình cung cấp/vận hành"]
    A --> C["Chọn chiến lược chuyển đổi nghiệp vụ"]
    B --> D["Thiết kế kiến trúc, dữ liệu và tích hợp"]
    C --> E["Lộ trình phân hệ, chi nhánh và đợt go-live"]
    D --> F["Kiểm thử năng lực và rủi ro"]
    E --> F
    F --> G["Quyết định có điều kiện và tiêu chí từng giai đoạn"]
~~~

**Ví dụ:** doanh nghiệp dùng ERP SaaS nhưng chỉ thí điểm quy trình mua hàng–nhập kho tại một chi nhánh. Sau khi đối soát và UAT đạt, họ mở rộng sang những chi nhánh khác. Kiến trúc vẫn là SaaS; chiến lược chuyển đổi là thí điểm rồi triển khai theo đợt.

## 2. Đánh giá các mô hình cung cấp và vận hành ERP

Tên mô hình thường bị nhà cung cấp sử dụng không thống nhất. Khi so sánh, cần ghi rõ **ranh giới trách nhiệm thực tế trong hợp đồng**, không chỉ dựa vào nhãn “cloud” hoặc “on-premises”.

| Mô hình | Đặc điểm điển hình | Điểm mạnh tiềm năng | Điều phải xác minh / giới hạn có thể gặp |
|---|---|---|---|
| **ERP SaaS** (Software as a Service) | Nhà cung cấp vận hành ứng dụng và phần lớn nền tảng; khách hàng sử dụng theo gói dịch vụ. Có thể dùng hạ tầng chia sẻ đa khách hàng (*multi-tenant*) hoặc kiến trúc khác theo sản phẩm. | Giảm khối lượng tự quản hạ tầng, dễ bổ sung người dùng/gói chức năng nếu được hỗ trợ, có lịch bảo trì/nâng cấp dịch vụ. | Chính sách nâng cấp, phạm vi tùy biến, vị trí dữ liệu, giới hạn API, quota, xuất dữ liệu, SLA và chi phí khi mở rộng. |
| **ERP trên môi trường riêng do nhà cung cấp/đối tác quản lý** (*managed private/dedicated hosting*) | Môi trường được dành riêng ở mức nhất định; bên cung cấp thực hiện một phần quản trị vận hành. Mức riêng biệt thay đổi theo hợp đồng. | Linh hoạt hơn về một số cấu hình hoặc tích hợp; có thể chọn mức cô lập tài nguyên và lịch thay đổi. | Ai chịu trách nhiệm nâng cấp ERP, vá lỗi, sao lưu, giám sát, mở rộng tài nguyên và khôi phục; năng lực nhà quản lý dịch vụ; chi phí nhân lực. |
| **ERP tại chỗ** (*on-premises*) | Doanh nghiệp hoặc đơn vị được thuê vận hành ERP trên hạ tầng do doanh nghiệp kiểm soát tại cơ sở được chỉ định. | Kiểm soát trực tiếp hơn hạ tầng, mạng và lịch thay đổi; phù hợp khi yêu cầu kỹ thuật/nghiệp vụ cần mô hình này. | Chi phí và năng lực vận hành, dự phòng thảm họa, sao lưu, vá lỗi, nâng cấp, mở rộng máy chủ/cơ sở dữ liệu, đội ngũ trực sự cố. |
| **Mô hình kết hợp** (*hybrid*) | Một phần chức năng, dữ liệu hoặc hệ thống vệ tinh ở môi trường khác và được tích hợp; có thể kết hợp ERP với hệ thống tại chỗ. | Cho phép chuyển đổi từng bước và duy trì hệ thống chuyên biệt cần thiết. | Độ trễ, đường truyền, quản trị định danh, đồng bộ dữ liệu, lỗi giao dịch phân tán, nhiều đầu mối chịu trách nhiệm và chi phí tích hợp. |

**Lưu ý về cách gọi:** “ERP trên máy ảo cloud” chưa chắc là **SaaS**. Nếu doanh nghiệp vẫn phải tự cài ứng dụng, vá lỗi, quản trị cơ sở dữ liệu và nâng cấp, đó có thể là môi trường ERP tự quản/được thuê quản lý trên hạ tầng đám mây. “Private cloud” cũng không mặc nhiên đồng nghĩa với một phiên bản phần mềm riêng có thể tùy biến không giới hạn.

### 2.1. Ranh giới trách nhiệm phải được thể hiện bằng tài liệu

Trong yêu cầu báo giá (RFP) hoặc hợp đồng, cần hỏi ai **thực hiện**, ai **phê duyệt** và ai **chịu trách nhiệm kết quả** đối với:

| Hạng mục | Câu hỏi cần có câu trả lời rõ |
|---|---|
| Cài đặt và nâng cấp phiên bản | Ai nâng cấp? Có môi trường thử và thời gian thông báo trước không? Ai sửa tích hợp/tùy biến bị ảnh hưởng? |
| An toàn và quản lý quyền | Ai bảo vệ hạ tầng, ai thiết kế vai trò nghiệp vụ, ai cấp/thu hồi tài khoản và kiểm tra phân tách nhiệm vụ? |
| Sao lưu và khôi phục | Sao lưu những thành phần nào, tần suất và thời gian lưu bao lâu; ai thực hiện thử khôi phục? |
| Giám sát và sự cố | Ai phát hiện lỗi, tiếp nhận yêu cầu, khắc phục và thông báo mức độ ảnh hưởng? |
| Hiệu năng và năng lực | Ai dự báo nhu cầu, tăng dung lượng, kiểm tra giới hạn dịch vụ và tính chi phí? |
| Tích hợp | Ai quản lý đầu nối, thông tin xác thực, hàng đợi, lỗi đồng bộ, thử lại và tránh trùng? |
| Dữ liệu khi chấm dứt hợp đồng | Xuất được những bảng, tệp đính kèm, lịch sử và nhật ký nào; thời hạn cung cấp và xóa dữ liệu thế nào? |

Ngay cả khi nhà cung cấp vận hành hạ tầng, **chủ quy trình doanh nghiệp vẫn phải duyệt quy tắc nghiệp vụ, chất lượng dữ liệu, phân quyền và kết quả UAT**. Trách nhiệm cụ thể về an toàn, sẵn sàng và dữ liệu phải đối chiếu với điều khoản dịch vụ, đặc tính sản phẩm và yêu cầu áp dụng của doanh nghiệp.

## 3. “Có thể mở rộng” nghĩa là mở rộng những gì?

Mở rộng ERP không chỉ là tăng CPU, RAM hoặc mua thêm tài khoản. Một giải pháp có thể xử lý thêm nhiều người đăng nhập nhưng không hỗ trợ quy trình mới, pháp nhân mới hoặc tích hợp kênh bán hàng lớn hơn.

| Chiều mở rộng | Cần dự báo và kiểm chứng | Ví dụ điểm nghẽn |
|---|---|---|
| **Người dùng và phiên đồng thời** | Tài khoản được cấp phép, người dùng hoạt động cùng lúc, vai trò, thiết bị và thời điểm cao điểm | Đủ 600 giấy phép nhưng chỉ 100 người có thể hoàn tất giao dịch trong giờ cao điểm với thời gian đáp ứng yêu cầu |
| **Giao dịch** | Đơn hàng/ngày, dòng chứng từ, truy vấn tra cứu, xử lý đồng thời, xử lý theo lô | Chốt đơn nhanh nhưng chạy kết chuyển cuối tháng làm chậm toàn bộ hệ thống |
| **Dữ liệu** | Tồn tại thời điểm hiện tại, tăng trưởng hằng tháng, tệp đính kèm, lịch sử, lưu trữ và trích xuất | Chi phí lưu trữ tăng mạnh hoặc tra cứu lịch sử vượt ngưỡng thời gian |
| **Tổ chức và nghiệp vụ** | Số công ty, chi nhánh, kho, tiền tệ, nhóm sản phẩm, vai trò, quy trình phê duyệt | Mỗi chi nhánh mới phải tùy biến lại quy tắc mã hàng, báo cáo hoặc phân quyền |
| **Tích hợp** | Số hệ thống kết nối, API, thông điệp/giây, giới hạn truy cập, phản hồi lỗi và tái xử lý | Đỉnh đơn hàng từ thương mại điện tử vượt giới hạn API |
| **Thay đổi chức năng** | Module mở thêm, quy trình sản xuất/dịch vụ, cấu hình theo đơn vị, thay đổi pháp lý | Chức năng cần ở giai đoạn 2 đòi hỏi tùy biến lõi khó nâng cấp |
| **Vận hành và độ tin cậy** | Mục tiêu sẵn sàng, thời gian phục hồi, khôi phục dữ liệu, bảo trì và nhân sự vận hành | Nâng tài nguyên được nhưng không có phương án hoạt động khi đường truyền mất |
| **Kinh tế** | Giá theo tài khoản, giao dịch, dữ liệu, môi trường, API, hỗ trợ, vùng địa lý | Giá mỗi gói ổn ở hiện tại nhưng tổng chi phí tăng không chấp nhận được khi mở rộng |

### 3.1. Yêu cầu đo được thay cho mô tả chung chung

| Phát biểu khó kiểm chứng | Cách viết có thể kiểm chứng hơn |
|---|---|
| “Hệ thống phải chạy nhanh.” | “Ở tải nghiệp vụ đỉnh đã mô tả, thời gian phản hồi p95 của thao tác xác nhận đơn hàng không quá 3 giây, đo tại điểm người dùng sau khi loại trừ lỗi mạng thử nghiệm được thống nhất.” |
| “Sẵn sàng cho tăng trưởng.” | “Đánh giá tải cho 600 tài khoản, 180 phiên nghiệp vụ đồng thời và 8.000 chứng từ/ngày theo hỗn hợp giao dịch của doanh nghiệp.” |
| “Tích hợp tốt.” | “Cung cấp API hoặc cơ chế tích hợp được hỗ trợ cho các sự kiện đơn hàng, tồn kho và công nợ; mô tả quota, định danh, retry, đối soát và kiểm tra trùng.” |
| “Phục hồi nhanh.” | “Thiết kế và xác minh phương án đạt mục tiêu RTO không quá 4 giờ, RPO không quá 1 giờ đối với sự cố đã định nghĩa.” |
| “Có thể thêm chi nhánh.” | “Chứng minh việc tạo thêm chi nhánh/kho/pháp nhân trong giới hạn hỗ trợ, quy tắc phân quyền và báo cáo hợp nhất theo mô hình vận hành đã chọn.” |

Các ngưỡng trong bảng **chỉ là ví dụ**, cần xuất phát từ nhu cầu và chi phí chấp nhận được. Không nên lấy một con số kiểm thử tổng hợp của nhà cung cấp rồi suy ra mọi nghiệp vụ của khách hàng đều đạt ngưỡng ấy.

**p95** là mức mà 95% số phép đo phản hồi không vượt quá trong mẫu đo đã định nghĩa. Khi kiểm thử cần ghi rõ môi trường, cấu hình, dữ liệu mẫu, thời gian, thao tác, tỷ lệ người dùng đồng thời và cách tính; nếu không, các kết quả p95 rất khó so sánh.

### 3.2. Khả năng mở rộng chức năng và tổ chức

Cần chứng minh doanh nghiệp có thể mở thêm nhóm hoạt động **trong phạm vi kiến trúc cho phép**: chi nhánh, kho, công ty, sản phẩm, quy trình phê duyệt, báo cáo và tích hợp. Vấn đề thường không nằm ở số lượng bản ghi mà ở **thiết kế dữ liệu và tổ chức từ giai đoạn đầu**:

- Mã hàng, khách hàng và nhà cung cấp dùng chung hay do từng pháp nhân quản lý?
- Dữ liệu giao dịch có luôn mang chiều công ty/chi nhánh/kho cần cho phân quyền và báo cáo?
- Quy trình được cấu hình theo đơn vị hay phải sao chép tùy biến cho mỗi nơi?
- Báo cáo hợp nhất và kiểm soát giao dịch giữa các đơn vị đã có khả năng hỗ trợ đúng yêu cầu chưa?
- Nếu sau này phát sinh đơn vị tiền tệ, địa phương hoặc yêu cầu báo cáo mới, sản phẩm và phiên bản hiện tại có tính năng tương ứng không?

Không được mặc định một ERP hỗ trợ “đa công ty” là đã tự động đáp ứng mọi quy tắc kế toán, thuế hoặc lưu trữ dữ liệu ở mọi nơi. Mỗi yêu cầu đặc thù phải được chuyên gia phù hợp xác nhận theo quốc gia, thời điểm và phạm vi dự án.

### 3.3. Mở rộng kỹ thuật và chi phí

Một hệ thống có thể có năng lực mở rộng theo chiều dọc (*scale up*: nâng tài nguyên một nút) hoặc chiều ngang (*scale out*: thêm nút xử lý) ở **một số thành phần**. Khả năng đó không đảm bảo toàn bộ ứng dụng, cơ sở dữ liệu và tích hợp mở rộng tuyến tính. Cần hỏi nhà cung cấp hỗ trợ cách nào, giới hạn nào và yêu cầu gián đoạn khi mở rộng.

Tương tự, giấy phép tăng từ 120 lên 600 người có thể kéo theo thay đổi cấp dịch vụ, cấu hình môi trường, phí API, phí lưu dữ liệu, hỗ trợ và thời gian xử lý. Yêu cầu **báo giá theo các mốc tăng trưởng**, bao gồm cả môi trường kiểm thử và vận hành dự phòng, để tránh chỉ nhìn giá khởi tạo.

## 4. Xác định lộ trình kinh doanh trước khi chấm giải pháp

Lộ trình chọn ERP cần nối được **mốc phát triển kinh doanh** với **năng lực hệ thống phải có ở mốc đó**. Có thể chia yêu cầu thành:

- **Giai đoạn bắt buộc hiện tại:** nếu thiếu thì không thể triển khai nghiệp vụ đã phê duyệt.
- **Giai đoạn phát triển đã có kế hoạch:** cần năng lực/kiến trúc đã được nhà cung cấp chứng minh hoặc cam kết có điều kiện.
- **Nhu cầu có thể phát sinh:** khảo sát phương án và chi phí, chưa xem là chức năng được bảo đảm.

Mẫu đăng ký nhu cầu:

| Trường | Câu hỏi điều phối |
|---|---|
| Mốc thời gian | Khi nào sẽ phát sinh yêu cầu và mốc này đã được phê duyệt hay chỉ là giả định? |
| Chỉ số tăng trưởng | Bao nhiêu người dùng đồng thời, chứng từ/ngày, kho/chi nhánh, dữ liệu và tích hợp? |
| Quy trình/phân hệ | Cần thêm chức năng nào, quy trình nào phải xuyên bộ phận? |
| Điều kiện bắt buộc | Yêu cầu bảo mật, lưu trữ, phục hồi, báo cáo, phê duyệt và trách nhiệm vận hành nào không thể đánh đổi? |
| Phụ thuộc | Dữ liệu chủ, tích hợp, phân quyền, đào tạo và người dùng nghiệp vụ nào phải sẵn sàng trước? |
| Bằng chứng | Chức năng hiện có, tài liệu API, demo theo tình huống, kiểm thử tải hay cam kết hợp đồng nào? |
| Phương án dự phòng | Nếu tính năng/đợt mở rộng không đạt, có thể đổi trình tự, cấu hình, bổ sung giải pháp hay dời phạm vi không? |

Phải phân biệt **được giới thiệu trong roadmap của nhà cung cấp** với **đã có trong phiên bản được mua và được hỗ trợ**. Tính năng chưa phát hành hoặc chưa cam kết không nên dùng để vượt qua yêu cầu bắt buộc ở mốc gần.

## 5. Ví dụ xuyên suốt: từ ba lên mười chi nhánh

**Tình huống minh họa, hoàn toàn giả định:** Doanh nghiệp phân phối Hải Minh hiện có **3 chi nhánh**, **120 tài khoản ERP dự kiến**, khoảng **1.000 chứng từ/ngày**. Trong 36 tháng, doanh nghiệp dự kiến mở rộng thành **10 chi nhánh**, **600 tài khoản**, khoảng **8.000 chứng từ/ngày**, bổ sung kênh bán hàng B2B tích hợp qua API. Đội dự án dự báo **180 phiên nghiệp vụ đồng thời** ở thời điểm cao điểm; dung lượng dữ liệu và tệp đính kèm tăng từ mức giả định **1 TB lên 4 TB**. Các giả định phải được xác nhận lại trong khảo sát thực tế.

Yêu cầu vận hành mục tiêu (giả định để học phương pháp):

- Quy trình quan trọng: mua hàng → nhận kho → đối chiếu hóa đơn; bán hàng → xuất kho → hóa đơn → công nợ.
- Ở tải đỉnh của giai đoạn 36 tháng: thao tác xác nhận đơn hàng có **p95 ≤ 3 giây** trong điều kiện đo được thống nhất.
- Từng ứng dụng/tích hợp cần phương án chống ghi trùng, kiểm tra giao dịch thất bại và đối soát số lượng/giá trị.
- Với các sự cố được xác định trong hợp đồng, mục tiêu phục hồi **RTO ≤ 4 giờ** và mục tiêu mất dữ liệu chấp nhận được **RPO ≤ 1 giờ**.
- Có phân quyền theo công ty/chi nhánh/kho và báo cáo tổng hợp; hỗ trợ thêm chi nhánh mà không phải viết lại toàn bộ phần mềm.
- Nền tảng đáp ứng các yêu cầu về bảo mật, quyền truy cập, xử lý dữ liệu và yêu cầu áp dụng của doanh nghiệp sau khi được đánh giá.

**RTO** (*Recovery Time Objective*) là thời lượng mục tiêu để khôi phục dịch vụ sau sự cố đã định nghĩa; **RPO** (*Recovery Point Objective*) là khoảng dữ liệu có thể bị mất, đo theo thời điểm khôi phục. RPO 1 giờ **không có nghĩa** hệ thống sẽ chắc chắn chỉ mất đúng một giờ dữ liệu trong mọi tình huống. Hai mục tiêu cần được thiết kế, kiểm tra và ràng buộc phù hợp trong hợp đồng/SLA.

### 5.1. Đổi tăng trưởng thành các phép kiểm chứng

| Nhu cầu giai đoạn 36 tháng | Phép kiểm chứng nhà cung cấp phải hỗ trợ |
|---|---|
| Từ 3 lên 10 chi nhánh | Demo cấu trúc tổ chức, phân quyền dữ liệu, luồng phê duyệt và báo cáo đa chi nhánh; xác định giới hạn hoặc chi phí mỗi đơn vị |
| Từ 120 lên 600 tài khoản | Làm rõ loại giấy phép, số người dùng đồng thời, khả năng quản lý tài khoản và chi phí tại các bậc tăng trưởng |
| Từ 1.000 lên 8.000 chứng từ/ngày | Kiểm thử với hỗn hợp giao dịch và dữ liệu mẫu tương đương; đo cả giao dịch nhập, truy vấn, chốt sổ và tác vụ nền |
| 180 phiên đồng thời | Xác nhận số phiên thực sự hoạt động theo kịch bản; đo độ trễ p95, lỗi, năng lực API và tác động của tác vụ theo lô |
| Dữ liệu từ 1 TB lên 4 TB | Xem chính sách lưu trữ, truy xuất, sao lưu, phục hồi, lưu trữ lịch sử và chi phí tăng dung lượng |
| Kênh B2B qua API | Kiểm tra tài liệu API, giới hạn lưu lượng, xác thực, retry, idempotency, cách xử lý đồng bộ chậm và đối soát |
| RTO/RPO mục tiêu | Yêu cầu tài liệu kiến trúc DR, quy trình khôi phục và bằng chứng thử nghiệm phù hợp phạm vi dịch vụ |

Dự án không nên suy ra “8.000 chứng từ/ngày chia cho 24 giờ là lưu lượng API cần đáp ứng”. Thực tế giao dịch có thể dồn trong vài giờ, có nhiều dòng hàng và nhiều lần gọi API trên mỗi chứng từ. Cần dự báo **lưu lượng đỉnh**, **số lần gọi cho từng quy trình**, **độ lớn dữ liệu** và **khả năng xử lý khi tích hợp bị gián đoạn**.

### 5.2. Đề xuất lộ trình theo năng lực đã kiểm chứng

Lộ trình minh họa, cần điều chỉnh theo kết quả fit-gap và nguồn lực nghiệp vụ:

| Đợt | Phạm vi dự kiến | Điều kiện quyết định mở rộng |
|---|---|---|
| **0–6 tháng: thí điểm** | 1/3 chi nhánh hiện có; tài chính–mua hàng–kho theo luồng nghiệp vụ trọng yếu; thiết lập dữ liệu chủ, phân quyền, tích hợp ban đầu | Quy trình đầu–cuối đạt UAT; số dư/tồn và đơn mở đối soát; cutover thành công; lỗi nghiêm trọng được xử lý theo tiêu chí nghiệm thu |
| **6–18 tháng: nhân rộng có kiểm soát** | Hai chi nhánh hiện có còn lại và ba chi nhánh mới theo các đợt phù hợp; mở rộng bán hàng/công nợ và báo cáo tập trung | Mẫu cấu hình chi nhánh dùng lại được; có đủ key user, hỗ trợ, dữ liệu và năng lực tại từng đợt; kiểm thử không suy giảm hiệu năng |
| **18–36 tháng: đạt quy mô mục tiêu** | Bổ sung bốn chi nhánh mới, đạt 10 chi nhánh; phát triển tích hợp B2B và nâng năng lực theo tải thực tế | Thử tải theo kịch bản mục tiêu, tích hợp B2B qua kiểm thử lỗi/khôi phục, chi phí mở rộng được chấp thuận; hỗ trợ vận hành đạt yêu cầu |

Tổng số chi nhánh của ví dụ: sau thí điểm vẫn là 3 chi nhánh đang tồn tại (một nơi đã dùng ERP), sau đợt 2 là \(3+3=6\), sau đợt 3 là \(6+4=10\). Không nên cộng số chi nhánh thí điểm thêm vào tổng hiện có.

**Điểm kiểm soát quan trọng:** “triển khai xong một chi nhánh” khác với “mô hình đủ sức nhân rộng”. Cần chứng minh các thao tác tạo đơn vị, nạp dữ liệu, cấp vai trò, tích hợp và báo cáo có thể lặp lại với quy trình và công sức dự báo được.

## 6. Lựa chọn chiến lược đưa ERP vào hoạt động

Một mô hình vận hành công nghệ có thể đi với nhiều cách triển khai nghiệp vụ:

| Chiến lược | Tình huống cân nhắc | Lợi thế | Rủi ro và điều kiện |
|---|---|---|---|
| **Big bang** – đồng loạt | Phạm vi có nhiều phụ thuộc chặt, muốn tránh vận hành hai cách kéo dài; nguồn lực và dữ liệu đã đủ sẵn sàng | Thời gian chuyển đổi giao diện vận hành có thể ngắn, tránh một số tích hợp tạm giữa hệ thống cũ–mới | Phạm vi lỗi có thể rộng; cần diễn tập cutover, UAT toàn luồng, phương án quay lui và hỗ trợ mạnh |
| **Theo giai đoạn** – *phased rollout* | Nhiều đơn vị/phân hệ, nguồn lực hạn chế, có thể xác định ranh giới bàn giao | Học từ đợt trước, phân tán khối lượng đào tạo và hỗ trợ | Có thể phải làm giao diện tạm, đồng bộ dữ liệu và quản lý quy trình giữa hệ thống cũ–mới |
| **Thí điểm rồi nhân rộng** | Mẫu quy trình có thể dùng lại cho chi nhánh/nhà máy tương tự | Kiểm chứng giải pháp, mẫu dữ liệu, vai trò và quy trình cutover ở quy mô giới hạn | Chi nhánh thí điểm phải đủ đại diện; ngoại lệ của đơn vị khác có thể chưa được bao phủ |
| **Chạy song song có kiểm soát** (*parallel run*) | Nghiệp vụ cần thêm bằng chứng trước khi ngừng hệ thống cũ, ví dụ một phần số liệu tài chính | Cho phép đối chiếu kết quả thực tế ở giai đoạn chuyển tiếp | Nhập liệu trùng, dữ liệu không đồng bộ, tăng gánh nặng vận hành; cần quy tắc nguồn dữ liệu chính thức và ngày kết thúc |

**Không có phương án tốt nhất cho mọi dự án.** Một dự án có thể kết hợp nhiều chiến lược: thí điểm ở một chi nhánh, triển khai các chi nhánh sau theo đợt, chạy song song đối chiếu một số báo cáo trong thời gian giới hạn. Tuy nhiên, phạm vi và phương thức phải rõ đối với từng dữ liệu và từng quy trình.

### 6.1. Tiêu chí xác định thứ tự triển khai

Khi chọn thứ tự các đợt, cân nhắc:

1. **Phụ thuộc dữ liệu và quy trình:** có thể xử lý đơn hàng nếu chưa có tồn kho chính xác không? Phân hệ nào phải có trước để không phát sinh nhập liệu lặp?
2. **Mức giống nhau giữa đơn vị:** đơn vị thí điểm đại diện được bao nhiêu phần trăm tình huống nghiệp vụ; đơn vị khác có chính sách phê duyệt hoặc sản xuất đặc thù không?
3. **Rủi ro di chuyển:** số lượng giao dịch mở, chất lượng danh mục, số dư, tồn kho, kỳ khóa sổ và thời điểm hoạt động cao điểm.
4. **Nguồn lực nghiệp vụ:** chủ quy trình, key user và người thay công việc thường nhật có đủ thời gian khảo sát, UAT và hỗ trợ sau go-live không?
5. **Tích hợp cần chuyển tiếp:** hệ thống cũ sẽ còn hoạt động ở đơn vị nào; ai là nguồn dữ liệu chính thức; làm sao phòng giao dịch trùng hoặc mất đồng bộ?
6. **Điều kiện có thể quay lui hoặc cô lập lỗi:** điểm quyết định go/no-go, dữ liệu cần chốt, phạm vi ảnh hưởng nếu dừng một đợt.

Một chiến lược theo giai đoạn chỉ giảm rủi ro nếu doanh nghiệp có thể quản lý **ranh giới giữa những phần đã và chưa chuyển sang ERP**.

## 7. Bộ tiêu chí lựa chọn: phải qua “cổng” bắt buộc rồi mới chấm điểm

Chấm điểm có trọng số hỗ trợ lựa chọn nhưng không được dùng để che một điều kiện không thể đánh đổi. Nên thực hiện theo hai vòng.

### 7.1. Vòng 1 – điều kiện bắt buộc (*hard gates*)

Ví dụ đối với tình huống Hải Minh:

- Đáp ứng hoặc có phương án được chấp thuận cho các quy trình tài chính, mua hàng, kho và luồng tích hợp cần ở đợt đầu.
- Có khả năng được hỗ trợ để vận hành mô hình 10 chi nhánh và phân quyền theo phạm vi đã mô tả.
- Đáp ứng yêu cầu bắt buộc về bảo mật, dữ liệu, lưu trữ, kiểm soát và quyền truy cập theo đánh giá phù hợp.
- Có bằng chứng/đề xuất ràng buộc để đáp ứng mục tiêu RTO, RPO đã thống nhất, trong phạm vi sự cố và điều khoản rõ ràng.
- Có cơ chế tích hợp được hỗ trợ và đường đi khả thi để đạt lưu lượng B2B dự kiến; không dựa vào API không được phép sử dụng.
- Có phương án trích xuất dữ liệu, bàn giao và chấm dứt dịch vụ được chấp nhận để tránh mắc kẹt khi thay đổi giải pháp.

**Kết quả vòng 1** phải là **đạt / không đạt / chưa đủ bằng chứng** theo từng nhà cung cấp. “Chưa đủ bằng chứng” cần hành động và thời hạn xác minh, không được mặc định là đạt. Nếu nhà cung cấp không đáp ứng điều kiện bắt buộc, chỉ tiếp tục khi doanh nghiệp chính thức điều chỉnh yêu cầu hoặc có biện pháp khắc phục được xác nhận.

### 7.2. Vòng 2 – chấm điểm theo trọng số

Giả sử có ba phương án **SaaS**, **môi trường riêng được quản lý** và **tại chỗ** đã vượt vòng điều kiện bắt buộc. Dự án chọn thang điểm **1–5**, trong đó **1 = đáp ứng yếu**, **3 = đáp ứng ở mức chấp nhận**, **5 = đáp ứng rất tốt** dựa trên bằng chứng. Trọng số cộng lại bằng **100%**.

Điểm dưới đây **hoàn toàn minh họa**, không đại diện cho mọi sản phẩm cùng mô hình.

| Nhóm tiêu chí | Trọng số (%) | SaaS | Môi trường riêng quản lý | Tại chỗ |
|---|---:|---:|---:|---:|
| Phù hợp quy trình và yêu cầu ERP | 25 | 4 | 4 | 4 |
| Tổng chi phí vòng đời | 15 | 4 | 3 | 2 |
| Khả năng mở rộng theo lộ trình | 20 | 5 | 4 | 2 |
| Tích hợp và khả năng mở rộng API | 15 | 4 | 4 | 4 |
| Kiểm soát, an toàn, yêu cầu áp dụng | 15 | 3 | 4 | 5 |
| Vận hành, thay đổi và sẵn sàng nguồn lực | 10 | 5 | 3 | 2 |
| **Tổng trọng số** | **100** | | | |

Với tiêu chí \(j\), trọng số \(w_j\) và điểm \(s_{j,k}\) của phương án \(k\):

\[
S_k=\frac{\sum_j w_j \times s_{j,k}}{100}
\]

Kết quả tính:

- **SaaS:** \((25×4+15×4+20×5+15×4+15×3+10×5)/100=\mathbf{4{,}15}\).
- **Môi trường riêng quản lý:** \((25×4+15×3+20×4+15×4+15×4+10×3)/100=\mathbf{3{,}75}\).
- **Tại chỗ:** \((25×4+15×2+20×2+15×4+15×5+10×2)/100=\mathbf{3{,}25}\).

Trong **bộ giả định minh họa này**, SaaS có điểm cao nhất. Điều đó **chỉ cho phép đưa SaaS vào phương án ưu tiên xem xét**, không tự động kết luận mọi SaaS tốt hơn hoặc nên ký hợp đồng ngay. Nếu SaaS không đáp ứng điều kiện bắt buộc, thiếu bằng chứng hoặc rủi ro không được chấp thuận, thứ hạng phải được xem xét lại. Cần ghi cả **nguồn bằng chứng và người chấm** cho từng điểm để hạn chế cảm tính.

### 7.3. Kiểm tra độ nhạy của kết quả

Thử thay trọng số khi chiến lược kinh doanh đổi:

- Nếu mở rộng chi nhánh nhanh là ưu tiên, trọng số năng lực mở rộng và tích hợp có thể tăng.
- Nếu yêu cầu kiểm soát dữ liệu hoặc đặc thù vận hành là điều kiện then chốt, phải đánh giá lại **cổng bắt buộc** trước khi điều chỉnh điểm.
- Nếu ngân sách vận hành dài hạn bị giới hạn, kiểm tra chi phí năm 3–5 và các khoản phí tăng theo lưu lượng.

Một kết quả chênh lệch nhỏ, thay hạng khi thay trọng số vừa phải hoặc dựa nhiều trên cam kết chưa chứng minh cần được **gắn điều kiện xác minh**, không coi là kết luận chắc chắn.

## 8. Tổng chi phí sở hữu và khả năng thay đổi nhà cung cấp

Để đánh giá mô hình triển khai theo lộ trình, nên so sánh tổng chi phí trên cùng khoảng thời gian, ví dụ **5 năm** nếu phù hợp với chu kỳ đầu tư, theo cùng giả định tăng trưởng và cùng phạm vi chức năng.

\[
TCO_{5n}=C_{\text{ban đầu}}+\sum_{t=1}^{5}
(C_{\text{dịch vụ/giấy phép},t}+C_{\text{vận hành},t}+C_{\text{tích hợp},t}
+C_{\text{dữ liệu},t}+C_{\text{hỗ trợ},t}+C_{\text{thay đổi},t})
+C_{\text{kết thúc/chuyển đổi}}
\]

Các nhóm chi phí có thể cần điều chỉnh để **không tính trùng**:

- **Ban đầu:** chọn giải pháp, khảo sát fit-gap, cấu hình, tùy biến, chuyển dữ liệu, kiểm thử, đào tạo, cutover.
- **Theo kỳ:** đăng ký dịch vụ/giấy phép, máy chủ và mạng nếu tự quản, sao lưu/DR, nhân sự IT, hỗ trợ, quản trị dữ liệu và an toàn.
- **Mở rộng:** tài khoản và phân hệ mới, tăng dung lượng, gọi API, giao diện bên ngoài, chi nhánh mới, báo cáo/hệ thống phân tích.
- **Thay đổi:** nâng cấp phiên bản, sửa tùy biến hoặc tích hợp, đào tạo lại, kiểm thử hồi quy.
- **Khi kết thúc:** trích xuất dữ liệu, chuyển hợp đồng, chuyển môi trường, đối soát, lưu trữ và loại bỏ quyền truy cập.

Báo giá phải nêu **đơn vị tính**, giá theo bậc quy mô, giới hạn sử dụng, điều kiện tăng giá, phí hỗ trợ, điều kiện đổi gói, chi phí môi trường thử, định dạng xuất dữ liệu và quyền truy cập khi kết thúc. Không nên lấy tiền mua giấy phép một lần so với phí SaaS một năm để kết luận rẻ hơn.

**Rủi ro phụ thuộc nhà cung cấp (*vendor lock-in*)** cần kiểm tra qua API, định dạng và độ đầy đủ của dữ liệu xuất, tài liệu cấu hình/tùy biến, sở hữu mã nguồn nếu có, điều khoản cấp phép, năng lực đối tác thay thế và khối lượng công việc phải làm khi rời hệ thống. “Có nút Export CSV” chưa chứng minh có thể mang theo quan hệ dữ liệu, lịch sử duyệt, chứng từ đính kèm và nhật ký cần thiết.

## 9. Thu thập bằng chứng thay cho nhận định từ bản trình bày

Trong bước lựa chọn giải pháp, nên dùng **kịch bản doanh nghiệp tự đưa ra** để yêu cầu nhà cung cấp trình diễn và kiểm tra.

| Nội dung thử nghiệm / xác minh | Bằng chứng cần thu |
|---|---|
| **Demo nghiệp vụ theo kịch bản** | Từ tạo yêu cầu mua, duyệt, nhận kho, hóa đơn đến thanh toán; tình huống thiếu hàng hoặc trả hàng; ghi nhận các bước thủ công |
| **Fit-gap** | Từng yêu cầu được phân loại: chuẩn / cấu hình / tích hợp / tùy biến / chưa đáp ứng; chi phí, rủi ro và chủ quyết định |
| **Tạo thêm chi nhánh/pháp nhân** | Demo dữ liệu tổ chức, quyền, luồng phê duyệt, danh mục và báo cáo; số thao tác, điều kiện cấp phép và giới hạn |
| **Kiểm thử tải và hiệu năng** | Kịch bản tương ứng 180 phiên đồng thời và 8.000 chứng từ/ngày, dữ liệu đủ lớn, thời gian phản hồi p95, lỗi và tác động của batch |
| **Tích hợp** | API được hỗ trợ, quota, kiểm soát truy cập, giám sát, idempotency, retry, đối soát và xử lý hàng đợi |
| **Phân quyền và kiểm soát** | Ma trận vai trò; thử truy cập hợp lệ và bị từ chối; phân tách nhiệm vụ, lịch sử thay đổi và phê duyệt |
| **Di chuyển dữ liệu** | Chuyển mẫu danh mục, số dư, đơn mở; kết quả đối soát theo số lượng, giá trị, khóa và trạng thái |
| **Sao lưu, phục hồi và vận hành** | Thiết kế khôi phục, báo cáo thử DR hoặc diễn tập phù hợp, trách nhiệm sự cố, SLA và quy trình hỗ trợ |
| **Nâng cấp và thay đổi** | Lịch phát hành, kiểm thử trên môi trường đại diện, ảnh hưởng cấu hình/tùy biến, phương án quay lui nâng cấp nếu hỗ trợ |
| **Rời nhà cung cấp** | Gói dữ liệu xuất mẫu, tệp đính kèm, quan hệ và nhật ký; thời hạn, định dạng và trách nhiệm xóa dữ liệu |

Ở bước lựa chọn, có thể dùng bằng chứng từ tài liệu, khách hàng tham chiếu, nguyên mẫu thử (*proof of concept – PoC*) hoặc điều kiện cam kết hợp đồng. Một PoC **không thay thế** SIT/UAT chính thức và kiểm thử tải trên môi trường triển khai được cấu hình thực tế.

### 9.1. Hỏi đúng về giới hạn tích hợp

Ví dụ, kênh B2B tạo đơn qua API. Cần hỏi:

- **Số yêu cầu API đỉnh theo phút**, không chỉ số đơn/ngày.
- API có **giới hạn theo người dùng, tổ chức, môi trường hoặc hợp đồng** không? Có mở rộng quota được không?
- Khi lỗi mạng sau khi ERP đã ghi đơn nhưng trước khi hệ thống gửi phản hồi, gửi lại có tạo đơn trùng không?
- Có khóa định danh giao dịch, kiểm tra trạng thái và cơ chế **idempotency** (xử lý lại cùng yêu cầu mà không tạo tác động lặp không mong muốn) không?
- Khi hệ thống ngoài hoặc ERP ngừng tạm thời, có hàng đợi, retry theo quy tắc, nhật ký và đối soát giao dịch bị treo không?
- Ai theo dõi, xử lý lỗi và phối hợp giữa nhà cung cấp ERP với chủ hệ thống bên ngoài?

Không thể kết luận “hỗ trợ API” là đủ khi chưa xét giao dịch đỉnh, tính nhất quán dữ liệu và cơ chế phục hồi lỗi tích hợp.

## 10. Gắn lựa chọn giải pháp với quản trị triển khai và nghiệm thu

Một phương án tốt ở bước mua sắm chỉ có giá trị khi **có kế hoạch triển khai thực thi được**. Nên giữ mối liên hệ giữa tiêu chí lựa chọn và các hạng mục bắt buộc trong quá trình làm ERP:

| Cam kết lúc chọn giải pháp | Kiểm chứng trong triển khai | Điểm chấp nhận |
|---|---|---|
| Hỗ trợ quy trình liên phòng ban | Fit-gap, cấu hình, SIT, kịch bản UAT đầy đủ vai trò | Chủ quy trình duyệt kết quả và tồn đọng |
| Có thể mở rộng chi nhánh | Mô hình tổ chức, cấu hình mẫu, tải, quyền, báo cáo và cutover theo đơn vị | Nghiệm thu thí điểm và điều kiện nhân rộng |
| Hỗ trợ chuyển dữ liệu | Ánh xạ, làm sạch, chuyển thử nhiều vòng, đối soát số dư/đơn mở | Chủ dữ liệu và kế toán/kho xác nhận theo phạm vi |
| Có sẵn tích hợp | Phát triển đầu nối, thử lỗi, thử tải, giám sát, retry và xử lý trùng | Chủ hệ thống hai phía và chủ quy trình chấp nhận |
| Bảo đảm quyền và an toàn | Ma trận vai trò, kiểm thử phân tách nhiệm vụ, xác thực và nhật ký | Chủ nghiệp vụ, IT/bảo mật xác nhận |
| Đáp ứng vận hành và phục hồi | Kế hoạch giám sát, sao lưu, diễn tập phục hồi và hỗ trợ sự cố | IT/vận hành xác nhận; quyết định go/no-go dựa trên tiêu chí phê duyệt |
| Giữ khả năng nâng cấp về sau | Thiết kế cấu hình/tích hợp hạn chế phụ thuộc lõi, hướng dẫn kiểm thử hồi quy | Có hồ sơ kiến trúc, phạm vi bảo trì và bàn giao |

Cần có **đăng ký rủi ro và quyết định** riêng cho những năng lực chỉ mới được hứa hoặc cần phát triển về sau. Nếu phiên bản dự kiến không kịp đợt go-live, phương án thay thế phải được phê duyệt trước khi cam kết triển khai.

### 10.1. Kiểm soát mở rộng theo từng đợt

Mỗi đợt nên có **cổng vào** và **cổng ra**:

- **Trước đợt:** mục tiêu, phạm vi, cấu hình, hạ tầng/quota, người dùng chủ chốt, dữ liệu nguồn và tích hợp sẵn sàng.
- **Sau kiểm thử:** các kịch bản trọng yếu và lỗi nghiêm trọng đạt tiêu chí đã thống nhất; dữ liệu được đối soát; phân quyền đúng vai trò.
- **Trước go-live:** cutover đã diễn tập hoặc được rà soát mức phù hợp, trách nhiệm hỗ trợ và quyết định go/no-go rõ ràng.
- **Sau go-live:** giao dịch thực tế được theo dõi, lỗi được xử lý, hiệu năng và chi phí vận hành không vượt mức chấp thuận; bài học được cập nhật vào mẫu nhân rộng.

Với lộ trình dài, nên định kỳ đối chiếu lại **giả định tăng trưởng ban đầu** bằng số liệu vận hành thực tế. Nếu lượng đơn hoặc chi nhánh tăng nhanh hơn kế hoạch, điều chỉnh năng lực và ngân sách **trước khi** phát sinh quá tải.

## 11. Những sai lầm khi chọn mô hình triển khai

**Sai lầm 1 – “Dùng cloud thì tự động mở rộng vô hạn.”**  
Khả năng mở rộng phụ thuộc sản phẩm, kiến trúc, giới hạn tài khoản/API, hợp đồng, dữ liệu và quy trình. Yêu cầu kiểm chứng tại quy mô mục tiêu.

**Sai lầm 2 – “Đặt ERP tại chỗ thì chắc chắn bảo mật hơn.”**  
Mức kiểm soát hạ tầng cao hơn không đồng nghĩa với an toàn tốt hơn. Phải đánh giá thiết kế phân quyền, năng lực vận hành, vá lỗi, giám sát, sao lưu, DR và các biện pháp kiểm soát của từng phương án.

**Sai lầm 3 – “Giải pháp hỗ trợ 10.000 người dùng thì 600 người dùng chắc chắn đủ.”**  
Số tài khoản danh nghĩa không cho biết số phiên đồng thời, hỗn hợp giao dịch, độ trễ, tải batch hay giới hạn tích hợp. Cần thử theo workload thực tế.

**Sai lầm 4 – “Làm từng giai đoạn luôn ít rủi ro hơn big bang.”**  
Triển khai từng giai đoạn giúp cô lập một số lỗi nhưng có thể tăng độ phức tạp đồng bộ và vận hành song song; phải đánh giá ranh giới dữ liệu và quy trình.

**Sai lầm 5 – “Demo có tính năng giai đoạn ba nghĩa là đã đáp ứng lộ trình.”**  
Chức năng có thể chưa được cấp phép, chưa hỗ trợ API, chưa đáp ứng quy mô hoặc đang nằm trong roadmap. Yêu cầu phiên bản, phạm vi dịch vụ, bằng chứng và điều kiện thương mại.

**Sai lầm 6 – “Chỉ cần so phí giấy phép.”**  
Tổng chi phí vòng đời gồm vận hành, tích hợp, chuyển đổi, đào tạo, môi trường thử, nâng cấp và mở rộng; phải so cùng thời hạn và cùng giả định.

**Sai lầm 7 – “Thí điểm đạt là cứ triển khai toàn bộ.”**  
Đơn vị thí điểm có thể không đại diện cho các ngoại lệ còn lại. Cần đánh giá khác biệt quy trình, dữ liệu, hệ thống ngoài, công suất nhân sự và yêu cầu hỗ trợ trước từng đợt.

## 12. Bài tập áp dụng

### Đề bài: chọn phương án đáp ứng kế hoạch mở rộng

Một doanh nghiệp đang xem xét hai đề xuất ERP cho đợt triển khai 18 tháng. Các số liệu sau là **giả định để thực hành**:

- Nhu cầu tích hợp ở thời điểm đỉnh: **180 yêu cầu API/phút**; đây là ngưỡng bắt buộc và nhà cung cấp cần chứng minh đáp ứng được theo điều kiện tải định nghĩa.
- Mục tiêu **RTO ≤ 4 giờ** và **RPO ≤ 1 giờ** cho phạm vi sự cố đã mô tả; đều là điều kiện bắt buộc.
- Phương án A (SaaS): được chứng minh hỗ trợ 250 yêu cầu API/phút, RTO 2 giờ, RPO 30 phút; điểm TCO dự kiến tốt hơn B nhưng có giới hạn tùy biến cần khảo sát.
- Phương án B (môi trường riêng được quản lý): được chứng minh hỗ trợ 300 yêu cầu API/phút, RTO 3 giờ, RPO 2 giờ; cho phép cấu hình đặc thù rộng hơn A.
- Các tiêu chí bắt buộc khác đều đã được kiểm chứng đạt; riêng các năng lực nghiệp vụ phải được đánh giá fit-gap chi tiết trước hợp đồng.

**Câu hỏi:**

1. Đề xuất nào qua được ba điều kiện bắt buộc về API, RTO, RPO?
2. Có nên chấm điểm có trọng số rồi chọn B vì khả năng cấu hình tốt hơn không?
3. Nêu ít nhất bốn bằng chứng khác cần có trước khi phê duyệt phương án và lộ trình nhân rộng.

### Tự đối chiếu

1. **A vượt ba điều kiện:** \(250 \ge 180\) yêu cầu/phút; \(2 \le 4\) giờ RTO; 30 phút \(\le\) 1 giờ RPO. **B không vượt điều kiện RPO:** 2 giờ \(>\) 1 giờ, dù API và RTO đạt.
2. **Không nên dùng điểm cộng bù cho RPO không đạt.** B chỉ được tiếp tục xem xét khi có một phương án kỹ thuật/điều khoản được chứng minh, được phê duyệt và đáp ứng mục tiêu RPO, hoặc khi doanh nghiệp chính thức xem xét thay đổi yêu cầu dựa trên rủi ro được chấp nhận. A được xem xét tiếp nhưng cần kết luận về giới hạn tùy biến và các nội dung chưa hoàn tất.
3. Bằng chứng cần thu có thể gồm: demo quy trình mua–kho–kế toán với ngoại lệ; kết quả fit-gap; thử tải với dữ liệu và tỷ lệ giao dịch đại diện; hồ sơ quyền truy cập; thử tích hợp lỗi và chống trùng; kế hoạch chuyển/đối soát dữ liệu; chi phí theo mốc tăng trưởng; điều khoản nâng cấp, hỗ trợ và xuất dữ liệu; kế hoạch pilot, UAT và cutover.

Tình huống cho thấy **mô hình công nghệ được chọn dựa trên điều kiện nghiệp vụ và rủi ro có thể kiểm chứng**, còn chiến lược triển khai từng giai đoạn là một quyết định cần thiết kế và nghiệm thu riêng.

## 13. Danh sách câu hỏi kiểm tra trước khi ra quyết định

- **Nhu cầu:** Quy trình nào phải chạy ngay, quy trình nào nằm ở giai đoạn sau; chỉ tiêu tăng trưởng và thời điểm đến từ đâu?
- **Phạm vi cung cấp:** SaaS, môi trường riêng hay tại chỗ; ai nâng cấp, khôi phục, quản trị quyền, giám sát và chịu trách nhiệm khi có sự cố?
- **Mở rộng:** Có bằng chứng về tăng tài khoản, phiên đồng thời, giao dịch, dữ liệu, chi nhánh và tích hợp không; các giới hạn và bậc giá cụ thể là gì?
- **Dữ liệu và tích hợp:** Nguồn dữ liệu chính thức ở đâu, xử lý lỗi đồng bộ ra sao, xuất được dữ liệu gì khi kết thúc?
- **An toàn và vận hành:** RTO/RPO, bảo vệ dữ liệu, lưu trữ, quyền và SLA có phù hợp mục tiêu và yêu cầu áp dụng không?
- **Triển khai:** Big bang, theo đợt hay thí điểm; dữ liệu cũ–mới giao tiếp ra sao, ai ký UAT và ai quyết định go/no-go?
- **Tổng chi phí:** Đã tính khởi tạo, vận hành, nâng cấp, mở rộng và chuyển đổi trong cùng thời hạn chưa?
- **Bằng chứng:** Phần nào đã được trình diễn/kiểm thử, phần nào mới là dự kiến hoặc cam kết; ai chịu trách nhiệm xác minh?
- **Khả năng nhân rộng:** Mỗi đợt có điều kiện vào/ra, nguồn lực nghiệp vụ và kế hoạch hỗ trợ sau go-live không?

## Ghi nhớ

Đánh giá **mô hình triển khai ERP** cần tách **nơi và cách hệ thống được vận hành** khỏi **cách doanh nghiệp chuyển sang sử dụng ERP**. Lựa chọn đúng là lựa chọn đáp ứng yêu cầu hiện tại, có cơ sở mở rộng theo các mốc tăng trưởng, rủi ro và tổng chi phí được chấp nhận, cùng khả năng kiểm chứng thông qua demo, PoC, thử tải, fit-gap, UAT, đối soát dữ liệu và nghiệm thu. **Không gọi một hệ thống là “có thể mở rộng” chỉ vì nó chạy trên cloud hoặc nhà cung cấp tuyên bố hỗ trợ nhiều người dùng; phải chứng minh được năng lực tại thời điểm và quy mô mà doanh nghiệp cần.**
