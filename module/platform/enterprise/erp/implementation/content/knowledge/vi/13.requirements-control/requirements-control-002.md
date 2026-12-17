# Tiêu chí chấp nhận có thể kiểm chứng cho từng yêu cầu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **yêu cầu nghiệp vụ**, **tiêu chí chấp nhận** (*acceptance criteria*), **kịch bản kiểm thử** và **điều kiện hoàn thành** (*Definition of Done*).
2. Chuyển các câu yêu cầu mơ hồ thành điều kiện có thể quan sát, đo lường và xác nhận trên quy trình ERP.
3. Viết tiêu chí theo cấu trúc điều kiện đầu vào – hành động – kết quả, đồng thời bao phủ dữ liệu, vai trò, trạng thái, ngoại lệ và các tình huống biên.
4. Xác định tiêu chí định lượng cho thời gian, độ chính xác, khối lượng, đối soát và yêu cầu phi chức năng mà không tự đặt ngưỡng khi chưa có người có thẩm quyền phê duyệt.
5. Liên kết mỗi tiêu chí với yêu cầu, quy trình TO-BE, quyết định fit-gap, cấu hình/tích hợp, dữ liệu, SIT/UAT và bằng chứng nghiệm thu.
6. Quản lý tiêu chí khi yêu cầu thay đổi, phát hiện tiêu chí không kiểm thử được và tổ chức xác nhận với đúng chủ thể nghiệp vụ.

Bài thuộc chương **Kiểm soát yêu cầu** của **ERP_IMPLEMENTATION**. Dự án ERP bao gồm lập kế hoạch, lựa chọn giải pháp, khảo sát chênh lệch, triển khai quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống và hỗ trợ vận hành. Tiêu chí chấp nhận giúp các bên thống nhất **thế nào là đáp ứng yêu cầu** trước khi cấu hình, phát triển và nghiệm thu.

## 1. Tiêu chí chấp nhận là gì?

**Tiêu chí chấp nhận** là những điều kiện cụ thể mà một kết quả phải đáp ứng để người có trách nhiệm xác nhận nó phù hợp với yêu cầu đã thống nhất. Tiêu chí cần mô tả được **đầu vào, điều kiện, hành vi/kết quả mong đợi và cách kiểm tra**.

Ví dụ, yêu cầu “ERP phải kiểm soát đơn mua hàng” chưa đủ rõ. Tiêu chí có thể cụ thể hóa:

- Đơn mua trên ngưỡng được phê duyệt phải chuyển sang trạng thái chờ đúng cấp có thẩm quyền.
- Người không có quyền không thể phê duyệt đơn.
- Khi đơn bị từ chối, hệ thống lưu người quyết định, thời điểm và lý do.
- Nếu thay đổi giá trị hoặc nhà cung cấp sau khi duyệt, đơn phải quay lại bước kiểm soát theo quy tắc đã phê duyệt.

Những điều kiện này có thể được kiểm thử bằng dữ liệu, tài khoản, trạng thái và bằng chứng xác định.

**Tiêu chí chấp nhận không phải lời mô tả mong muốn chung chung.** Các từ như “nhanh”, “đầy đủ”, “chính xác”, “thân thiện”, “linh hoạt” hoặc “đảm bảo an toàn” chỉ có ý nghĩa khi được định nghĩa theo điều kiện đo và phạm vi cụ thể.

### 1.1. Phân biệt bốn khái niệm

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Yêu cầu** (*requirement*) | Doanh nghiệp cần năng lực hoặc kết quả gì, vì sao? | Chỉ người có thẩm quyền mới được duyệt đơn mua vượt hạn mức. |
| **Tiêu chí chấp nhận** (*acceptance criteria*) | Điều kiện nào phải đúng để xác nhận yêu cầu đã đáp ứng? | Người mua không thể tự duyệt đơn của mình; người duyệt hợp lệ có thể duyệt; nhật ký lưu đúng người và thời điểm. |
| **Kịch bản kiểm thử** (*test case*) | Cần chuẩn bị dữ liệu và thực hiện bước nào để kiểm tra tiêu chí? | Đăng nhập bằng tài khoản nhân viên mua hàng, tạo đơn vượt ngưỡng, thử tự duyệt và xác minh hệ thống từ chối. |
| **Definition of Done** | Nhóm thực hiện phải hoàn tất những gì trước khi coi deliverable đã xong? | Cấu hình được quản lý phiên bản, kiểm thử đạt, tài liệu cập nhật, lỗi được phân loại và bằng chứng lưu. |

Một yêu cầu có thể có nhiều tiêu chí chấp nhận; mỗi tiêu chí có thể cần nhiều test case. Ví dụ kiểm soát hạn mức cần kiểm tra dưới ngưỡng, bằng ngưỡng, vượt ngưỡng, người duyệt đúng quyền, người không có quyền và thay đổi dữ liệu sau duyệt.

### 1.2. Tiêu chí chấp nhận không thay thế kiểm thử

Tiêu chí chấp nhận định nghĩa **điều kiện đạt**. Test case xác định **cách tạo tình huống và thu kết quả**. Trong dự án ERP:

- Workshop fit-to-standard có thể xác minh sơ bộ năng lực chuẩn.
- Kiểm thử cấu hình kiểm tra hành vi tại môi trường phát triển/thử nghiệm.
- SIT kiểm tra trao đổi dữ liệu và trạng thái giữa các thành phần.
- UAT xác nhận người dùng nghiệp vụ chấp nhận quy trình và ngoại lệ.
- Kiểm thử phi chức năng, bảo mật, phục hồi hoặc hiệu năng cần phương pháp và môi trường phù hợp riêng.
- Nghiệm thu hợp đồng cần tuân thủ phạm vi, bằng chứng và thẩm quyền được thỏa thuận.

Một tiêu chí được demo một lần không có nghĩa đã đạt toàn bộ SIT/UAT hoặc đã đủ điều kiện go-live.

## 2. Vì sao phải viết tiêu chí trước khi xây dựng?

Khi tiêu chí chỉ được thảo luận ở cuối dự án, mỗi bên có thể hiểu “hoàn thành” khác nhau. Người dùng chờ một báo cáo có thể đối soát, còn đội triển khai nghĩ chỉ cần màn hình hiển thị dữ liệu. Đối tác hiểu một luồng thuận lợi là đủ, trong khi doanh nghiệp cần xử lý giao dịch thiếu hàng, sai quyền và lỗi tích hợp.

Viết tiêu chí sớm giúp:

- **Thống nhất kỳ vọng:** biết điều gì được bao gồm và điều gì ngoài phạm vi.
- **Chọn giải pháp đúng:** kiểm tra tính năng chuẩn, cấu hình, tích hợp hay khoảng chênh lệch thật.
- **Ước lượng công việc:** nhìn thấy dữ liệu, quyền, ngoại lệ và phụ thuộc cần xử lý.
- **Thiết kế kiểm thử:** chuẩn bị dữ liệu, vai trò, môi trường và người xác nhận.
- **Kiểm soát thay đổi:** biết tiêu chí nào bị ảnh hưởng khi quy trình hoặc phiên bản thay đổi.
- **Nghiệm thu minh bạch:** có kết quả quan sát được thay vì đánh giá cảm tính.

Tiêu chí cũng có thể làm lộ yêu cầu chưa được quyết định. Ví dụ, yêu cầu “duyệt đơn trên 50 triệu” chưa rõ là **lớn hơn 50 triệu** hay **từ 50 triệu trở lên**; ai duyệt; giá trị tính trước hay sau thuế; thay đổi đơn sau duyệt có cần duyệt lại không. Đây là câu hỏi nghiệp vụ phải được giải quyết trước khi cấu hình.

## 3. Các đặc tính của một tiêu chí chấp nhận tốt

Một tiêu chí tốt nên có các đặc tính sau:

| Đặc tính | Ý nghĩa | Câu hỏi tự kiểm tra |
|---|---|---|
| **Cụ thể** | Nêu đúng đối tượng, điều kiện và kết quả. | Có biết chính xác giao dịch, vai trò và trạng thái nào đang được nói đến không? |
| **Quan sát được** | Có thể nhìn thấy qua chứng từ, dữ liệu, log, báo cáo hoặc hành vi. | Người kiểm thử có thể thu bằng chứng gì? |
| **Đo lường được** | Có con số, quy tắc, ngưỡng, kỳ hoặc phương pháp đo khi cần. | “Nhanh” được đo bằng thời gian nào và ở tải nào? |
| **Không mơ hồ** | Tránh từ có nhiều cách hiểu và quy định ranh giới. | Hai người đọc có đưa ra cùng kết luận không? |
| **Có thể kiểm thử** | Có cách tạo điều kiện và so kết quả. | Có thể dựng dữ liệu và môi trường để xác minh không? |
| **Khả thi** | Phù hợp khả năng hệ thống, nguồn lực và phạm vi. | Có cần dữ liệu, quyền hoặc tích hợp chưa được cung cấp không? |
| **Có thể truy vết** | Gắn với một yêu cầu và chủ thể chịu trách nhiệm. | Biết tiêu chí này phục vụ yêu cầu nào và ai duyệt không? |
| **Độc lập tương đối** | Mỗi tiêu chí kiểm tra một điều kiện rõ; tránh gộp nhiều kết quả không liên quan. | Nếu một phần thất bại, có xác định được chính xác phần nào không đạt không? |
| **Có ngoại lệ** | Nêu tình huống sai, biên, bị từ chối hoặc xử lý lại khi liên quan. | Chỉ chạy đường đi thuận lợi có đủ không? |

Không phải tiêu chí nào cũng cần con số. Một quy tắc “người tạo không được tự phê duyệt” có thể kiểm tra bằng quyền và hành vi. Tuy nhiên, các yêu cầu thời gian, khối lượng, độ chính xác, dung lượng và mức dịch vụ thường cần chỉ số định lượng, đơn vị và điều kiện đo.

### 3.1. Dùng ngôn ngữ có thể xác nhận

| Câu mơ hồ | Câu rõ hơn |
|---|---|
| Hệ thống xử lý nhanh. | Với tải, môi trường và tập giao dịch đã thống nhất, 95% yêu cầu tìm kiếm hoàn tất trong không quá **2 giây**. Ngưỡng này chỉ là ví dụ, cần được chủ yêu cầu phê duyệt. |
| Dữ liệu phải chính xác. | Sau khi tải dữ liệu đầu kỳ, tổng số lượng theo mã hàng × kho và tổng giá trị theo phạm vi đối soát phải khớp nguồn đã được chủ dữ liệu ký; mọi chênh lệch có mã lỗi, owner và quyết định xử lý. |
| Chỉ người phù hợp mới được duyệt. | Vai trò Trưởng bộ phận mua hàng được phép duyệt đơn thuộc phạm vi; vai trò Nhân viên mua hàng và người tạo đơn không được tự duyệt theo quy tắc SoD đã duyệt. |
| Báo cáo phải đầy đủ. | Báo cáo hiển thị các trường đã liệt kê, đúng phạm vi pháp nhân/kỳ, có tổng kiểm soát và cho phép truy ngược mã chứng từ nguồn. |
| Tích hợp phải ổn định. | Mỗi giao dịch có mã định danh xuyên hệ thống; thông điệp gửi lại không tạo bản ghi trùng; lỗi không xử lý được vào hàng đợi có chủ và được cảnh báo theo thời hạn đã thống nhất. |

Khi yêu cầu có điều kiện định lượng, ghi rõ **đơn vị, điểm bắt đầu/kết thúc, phương pháp lấy mẫu, môi trường, tải, khoảng thời gian và quy tắc loại trừ**. Không tự đặt SLA hoặc ngưỡng pháp lý thay cho doanh nghiệp.

## 4. Cấu trúc viết tiêu chí theo điều kiện – hành động – kết quả

Có thể dùng cấu trúc **Given – When – Then**:

- **Given (Với điều kiện):** trạng thái nền, dữ liệu, vai trò, quyền và giả định.
- **When (Khi):** hành động hoặc sự kiện kích hoạt.
- **Then (Thì):** kết quả quan sát được, bao gồm trạng thái, dữ liệu, thông báo, quyền và bằng chứng.

Ví dụ:

> **Given:** Đơn mua PR-001 có giá trị 80.000.000 VND, chính sách yêu cầu trưởng bộ phận duyệt đơn trên 50.000.000 VND; người dùng hiện đăng nhập bằng vai trò Nhân viên mua hàng.  
> **When:** Người dùng gửi đơn để xác nhận.  
> **Then:** Đơn chuyển sang trạng thái Chờ duyệt, không được phát hành cho nhà cung cấp; hệ thống ghi người gửi và thời điểm. Người dùng Nhân viên mua hàng không thể tự duyệt đơn.

Cấu trúc này buộc người viết nêu điều kiện nền và kết quả, giảm nguy cơ tiêu chí chỉ mô tả nút bấm.

### 4.1. Một yêu cầu, nhiều tiêu chí độc lập

**Yêu cầu REQ-P2P-010:** Hệ thống kiểm soát phê duyệt đơn mua theo hạn mức và vai trò.

| AC ID | Tiêu chí chấp nhận |
|---|---|
| AC-010-01 | Đơn có giá trị nằm trong phạm vi nhân viên được phép xử lý có thể tiếp tục theo ma trận quyền đã duyệt. |
| AC-010-02 | Đơn vượt ngưỡng phải chuyển sang đúng vai trò phê duyệt; trạng thái chờ không được coi là đã phát hành. |
| AC-010-03 | Người tạo đơn không thể tự phê duyệt nếu chính sách SoD cấm. |
| AC-010-04 | Người không có quyền không thể duyệt dù biết mã chứng từ hoặc truy cập đường dẫn trực tiếp. |
| AC-010-05 | Quyết định duyệt/từ chối lưu người thực hiện, thời điểm, kết quả và lý do theo quy định. |
| AC-010-06 | Thay đổi trường ảnh hưởng đến giá trị hoặc nhà cung cấp sau duyệt kích hoạt quy trình phê duyệt lại nếu chính sách yêu cầu. |

Không gộp sáu điều kiện này vào một câu “đơn mua được duyệt đúng”. Nếu AC-010-04 thất bại, nhóm có thể ghi nhận chính xác lỗi phân quyền mà không làm mờ kết quả của các tiêu chí khác.

## 5. Xác định phạm vi yêu cầu trước khi viết tiêu chí

Mỗi yêu cầu cần được hiểu trong ngữ cảnh:

1. **Quy trình:** P2P, O2C, kho, sản xuất, kế toán, dữ liệu chủ hoặc báo cáo.
2. **Đơn vị tổ chức:** công ty, chi nhánh, kho, bộ phận hoặc nhóm người dùng.
3. **Đối tượng dữ liệu:** khách hàng, nhà cung cấp, mặt hàng, đơn hàng, phiếu nhận, hóa đơn, bút toán.
4. **Vai trò:** người tạo, người kiểm tra, người duyệt, người thực hiện, người giám sát và quản trị.
5. **Sự kiện/trạng thái:** tạo, lưu nháp, gửi duyệt, duyệt, từ chối, xác nhận, ghi sổ, giao, hủy hoặc đóng.
6. **Nguồn và đích:** ERP, CRM, WMS, hệ thống ngân hàng, hóa đơn điện tử hoặc nền tảng bên ngoài.
7. **Điều kiện và ngoại lệ:** ngưỡng, thời hạn, hàng thiếu, dữ liệu không hợp lệ, giao dịch lặp, mất kết nối.
8. **Phiên bản/phạm vi giải pháp:** sản phẩm, module, edition, giấy phép, cấu hình và phần mở rộng dự kiến.

Một tiêu chí thiếu phạm vi có thể đúng ở trụ sở nhưng sai ở chi nhánh; đúng với nhân viên nhưng sai với người được ủy quyền; đúng khi tạo mới nhưng sai khi chỉnh sửa sau duyệt.

### 5.1. Xác định nguồn sự thật của dữ liệu

Khi một yêu cầu dựa trên nhiều hệ thống, cần ghi rõ dữ liệu nào được coi là nguồn chính thức.

Ví dụ: WMS xác nhận số lượng đã xuất; ERP nhận trạng thái và tạo hóa đơn. Nếu ERP chưa nhận được sự kiện giao hàng, tiêu chí không thể chỉ nói “hóa đơn không vượt lượng giao” mà cần xác định:

- Sự kiện giao hàng hợp lệ được lấy từ hệ thống nào?
- Mã đơn/mã dòng nào nối hai hệ thống?
- Khi WMS đã ghi xuất nhưng ERP chưa nhận, trạng thái nào được hiển thị?
- Hệ thống xử lý thông điệp gửi lại thế nào?
- Ai đối soát khi trạng thái hai bên khác nhau?

Nguồn dữ liệu, thời điểm chốt và quyền sửa cần được chủ dữ liệu/kiến trúc xác nhận trước khi nghiệm thu.

## 6. Viết tiêu chí cho các nhóm yêu cầu ERP

### 6.1. Yêu cầu chức năng

Mô tả thao tác nghiệp vụ và kết quả:

- Tạo đơn mua từ yêu cầu mua đã duyệt.
- Nhận hàng một phần hoặc toàn bộ.
- Đối chiếu đơn mua, phiếu nhận và hóa đơn.
- Tạo đơn bán, giữ hàng, xuất kho và ghi nhận giao hàng.
- Hạch toán chứng từ và khóa kỳ theo quy tắc.

Tiêu chí phải nêu **trạng thái trước/sau**, dữ liệu và điều kiện ngoại lệ. “Người dùng tạo được đơn mua” chưa chứng minh đơn có thể đi qua duyệt, nhận hàng, đối chiếu và thanh toán.

### 6.2. Yêu cầu dữ liệu và chuyển đổi

Các tiêu chí có thể bao gồm:

- Mã nguồn được ánh xạ duy nhất sang mã đích theo quy tắc đã duyệt.
- Trường bắt buộc, kiểu dữ liệu, đơn vị tính, tiền tệ, ngày hiệu lực và quan hệ tham chiếu được kiểm tra.
- Tổng số bản ghi, số lượng tồn, số dư, giá trị và trạng thái chứng từ mở được đối soát theo phạm vi.
- Bản ghi lỗi có lý do, dòng nguồn, owner và cách sửa/thử lại.
- Tải lại không tạo dữ liệu trùng hoặc ghi đè trái phép.
- Chủ dữ liệu ký xác nhận chênh lệch còn lại hoặc kết quả đạt.

**Không chỉ dùng số dòng import thành công** làm tiêu chí dữ liệu. 1.000 dòng được nạp vẫn có thể sai đơn vị tính, kho, số dư hoặc quan hệ chứng từ.

### 6.3. Yêu cầu phân quyền và kiểm soát

Cần có cả hành vi **được phép** và **bị từ chối**:

- Người dùng đúng vai trò được tạo, xem hoặc duyệt giao dịch trong phạm vi.
- Người dùng sai vai trò không thể thực hiện thao tác nhạy cảm.
- Người tạo không tự duyệt khi SoD cấm.
- Dữ liệu được giới hạn theo pháp nhân/chi nhánh/kho theo chính sách.
- Thay đổi quyền có người phê duyệt và dấu vết.
- Tài khoản dịch vụ chỉ có quyền tối thiểu cần thiết.

Tiêu chí nên kiểm tra cả giao diện và đường truy cập được hỗ trợ; chỉ ẩn nút trên màn hình chưa chứng minh thao tác bị chặn ở phía hệ thống.

### 6.4. Yêu cầu tích hợp

Một tiêu chí tích hợp cần làm rõ:

- Định danh giao dịch xuyên hệ thống.
- Schema, trường bắt buộc, mã trạng thái và quy tắc chuyển đổi.
- Điều kiện được gửi và điều kiện được coi là xử lý nghiệp vụ thành công.
- Retry, idempotency, timeout, thông điệp trùng và thứ tự sự kiện.
- Cơ chế cảnh báo, hàng đợi lỗi, đối soát và chủ xử lý.
- Quyền API, bảo mật thông tin xác thực và log truy vết.

Ví dụ:

> Khi ERP phát hành một đơn bán hợp lệ, connector gửi mã đơn, mã dòng, mặt hàng, số lượng và địa điểm giao theo hợp đồng dữ liệu đã duyệt. WMS phản hồi trạng thái tiếp nhận có định danh tương ứng. Nếu thông điệp được gửi lại do timeout, hệ thống đích không tạo đơn trùng. Nếu không thể xử lý, giao dịch được đưa vào hàng đợi lỗi có mã, owner và cảnh báo theo thời hạn đã thống nhất.

Không coi HTTP 200/202 là bằng chứng duy nhất rằng WMS đã ghi nhận và xử lý giao dịch.

### 6.5. Yêu cầu báo cáo

Một báo cáo cần có tiêu chí về:

- Người dùng/role nào xem được.
- Phạm vi công ty, kho, kỳ và trạng thái nào được lọc.
- Định nghĩa chỉ tiêu và công thức tính.
- Nguồn dữ liệu, thời điểm cập nhật và múi giờ.
- Tổng kiểm soát hoặc cách đối chiếu với nguồn.
- Khả năng truy ngược đến chứng từ chi tiết.
- Định dạng xuất và quyền chia sẻ.

Ví dụ “báo cáo tồn kho chính xác” cần định nghĩa tồn **on-hand**, available hay forecasted; thời điểm chụp; có bao gồm hàng đang đi đường, giữ chỗ, cách ly hoặc hàng ký gửi không.

### 6.6. Yêu cầu phi chức năng

| Nhóm | Nội dung cần định lượng hoặc xác định |
|---|---|
| **Hiệu năng** | Thời gian phản hồi, thông lượng, số người dùng đồng thời, kích thước dữ liệu, p95/p99 nếu phù hợp, điều kiện tải. |
| **Tính sẵn sàng** | Thời gian phục vụ, cửa sổ bảo trì, cách tính uptime và nguồn đo. |
| **Phục hồi** | RPO, RTO, phạm vi backup, kịch bản mất dịch vụ và bằng chứng diễn tập. |
| **Bảo mật** | Cơ chế xác thực, phân quyền, mã hóa, audit log, quản lý secret và kết quả kiểm tra theo phạm vi. |
| **Khả năng mở rộng** | Số pháp nhân, chi nhánh, kho, người dùng, giao dịch hoặc dữ liệu dự kiến; cách kiểm tra. |
| **Khả năng sử dụng** | Vai trò người dùng, nhiệm vụ, ngôn ngữ, khả năng hoàn thành thao tác và tiêu chí đánh giá. |
| **Tương thích** | Trình duyệt, thiết bị, API, định dạng, phiên bản và giới hạn được hỗ trợ. |
| **Vận hành** | Giám sát, cảnh báo, log, backup, runbook, quyền quản trị và hỗ trợ. |

Các ngưỡng như 2 giây, 99,9%, RTO 4 giờ hoặc RPO 15 phút chỉ nên dùng khi **được dự án phê duyệt và có phương pháp đo**. Không tự lấy ví dụ trong tài liệu làm cam kết cho hợp đồng.

## 7. Viết tiêu chí định lượng đúng cách

Khi có chỉ số số học hoặc thời gian, ghi đủ sáu thành phần:

1. **Chỉ số:** đo cái gì?
2. **Phạm vi:** giao dịch, người dùng, môi trường hoặc dữ liệu nào?
3. **Đơn vị:** giây, phút làm việc, bản ghi, VND, phần trăm, giao dịch/giây?
4. **Điều kiện đo:** tải, thiết bị, mạng, giờ làm việc, kỳ hoặc trạng thái nào?
5. **Ngưỡng:** bằng, nhỏ hơn, lớn hơn, trong khoảng hay không vượt quá?
6. **Nguồn bằng chứng:** log, báo cáo, truy vấn, công cụ đo, biên bản hoặc người xác nhận nào?

### 7.1. Ví dụ thời gian phản hồi

**Mơ hồ:** “Màn hình tra cứu phải nhanh.”

**Cụ thể hơn (ngưỡng giả định):**

> Với môi trường UAT có cấu hình tài nguyên đã ghi nhận, 50 người dùng đồng thời và tập dữ liệu 500.000 giao dịch đại diện, trong bài đo 30 phút sau khi hoàn tất thời gian làm nóng, ít nhất 95% yêu cầu tra cứu theo mã chứng từ hoàn tất trong không quá 2 giây; báo cáo phải lưu p50, p95, tỷ lệ lỗi, tải và cấu hình môi trường.

Các con số trên là **ví dụ để minh họa cách viết**, không phải ngưỡng khuyến nghị chung. Chủ yêu cầu phải xác nhận ngưỡng phù hợp với tác động nghiệp vụ và năng lực giải pháp.

### 7.2. Ví dụ đối soát dữ liệu

**Mơ hồ:** “Chuyển dữ liệu chính xác 100%.”

**Cụ thể hơn:**

- Tất cả mã hàng thuộc phạm vi được ánh xạ duy nhất; không có mã trùng ngoài danh sách ngoại lệ được phê duyệt.
- Số lượng tồn theo **mã hàng × kho × đơn vị tính** khớp nguồn đã chốt hoặc có sai lệch được ghi nhận, giải thích và ký xác nhận.
- Tổng số dư theo tài khoản/pháp nhân/kỳ và trạng thái chứng từ mở được đối soát theo quy tắc đã duyệt.
- Mỗi dòng lỗi có mã nguồn, lý do, owner, trạng thái sửa và kết quả tải lại.
- Không phát sinh bản ghi trùng khi chạy lại batch theo quy trình thử lại.

Cụm “100%” chỉ có ý nghĩa khi xác định rõ **tổng thể, cách tính và ngoại lệ**. Nếu dữ liệu có ngoại lệ được chấp thuận, cần báo số lượng và giá trị ngoại lệ riêng, không che chúng trong tỷ lệ tổng.

### 7.3. Ví dụ ngưỡng phê duyệt

Giả định chính sách yêu cầu trưởng bộ phận duyệt đơn mua **từ 50.000.000 VND trở lên**:

- 49.999.999 VND: đi theo luồng trong thẩm quyền nhân viên nếu không có điều kiện khác.
- 50.000.000 VND: phải chờ trưởng bộ phận.
- 50.000.001 VND: phải chờ trưởng bộ phận.
- Thay đổi giá từ 49.000.000 lên 51.000.000 sau khi duyệt: đánh giá và kích hoạt duyệt lại theo chính sách.
- Người tạo đơn thử tự duyệt: bị từ chối nếu SoD quy định không cho phép.

Cần thống nhất giá trị dùng để so ngưỡng là trước hay sau thuế/phí, quy đổi tiền tệ theo tỷ giá nào, thời điểm lấy tỷ giá, và cách tính khi đơn có nhiều dòng. Không để mỗi nhóm hiểu một cách.

## 8. Bao phủ đường đi thuận lợi, ngoại lệ và tình huống biên

Một bộ tiêu chí chỉ kiểm tra giao dịch thành công thường bỏ qua rủi ro quan trọng. Với mỗi yêu cầu, xem xét:

| Loại tình huống | Câu hỏi |
|---|---|
| **Đường đi thuận lợi** | Dữ liệu hợp lệ, đủ quyền, điều kiện được đáp ứng thì kết quả là gì? |
| **Dữ liệu thiếu/sai** | Trường nào bị thiếu, sai kiểu, sai tham chiếu hoặc không còn hiệu lực? |
| **Ngưỡng biên** | Bằng, thấp hơn, cao hơn ngưỡng có hành vi đúng không? |
| **Sai quyền** | Người không có quyền, người tạo tự duyệt, quyền tạm hết hạn thì sao? |
| **Thay đổi sau duyệt** | Sửa số lượng, giá, pháp nhân, nhà cung cấp hoặc điều khoản có yêu cầu duyệt lại không? |
| **Lỗi hệ thống/tích hợp** | Timeout, mất kết nối, gửi trùng, phản hồi đến muộn hoặc thứ tự sự kiện khác dự kiến? |
| **Hủy/hoàn/đảo** | Có giữ được liên kết với giao dịch gốc và nhật ký không? |
| **Khối lượng lớn** | Có ảnh hưởng thời gian, xử lý batch, timeout hoặc chất lượng đối soát? |
| **Phân tách tổ chức** | Người dùng chi nhánh A có nhìn thấy/sửa dữ liệu chi nhánh B trái chính sách không? |

Không nhất thiết mọi yêu cầu đều cần mọi loại ca. Hãy chọn theo rủi ro và ghi rõ vì sao một loại ngoại lệ nằm ngoài phạm vi.

## 9. Tình huống xuyên suốt: mua hàng, nhận thiếu và hóa đơn

**Tình huống giả định:** Công ty phân phối Sao Mai đặt mua **100 chiếc SP-A** từ nhà cung cấp NCC-01, đơn giá **80.000 VND/chiếc**. Kho thực nhận **95 chiếc**, còn **5 chiếc chưa nhận**. Nhà cung cấp gửi hóa đơn **100 chiếc**. Chính sách doanh nghiệp trong bài yêu cầu hóa đơn phải được đối chiếu với đơn mua và lượng nhận; phần chênh lệch chưa được giải quyết phải được giữ lại để xử lý theo thẩm quyền. **Không xét thuế, chiết khấu và phí**.

### 9.1. Yêu cầu gốc

**REQ-P2P-020:** Hệ thống phải hỗ trợ kiểm soát hóa đơn nhà cung cấp theo đơn mua và lượng hàng đã nhận, đồng thời cho phép xử lý ngoại lệ có thẩm quyền.

Nếu chỉ viết yêu cầu này, nhóm triển khai vẫn chưa biết dữ liệu nào so với dữ liệu nào, dung sai nào được phép, ai được duyệt hoặc trạng thái nào được coi là hoàn tất.

### 9.2. Tiêu chí chấp nhận

| AC ID | Tiêu chí |
|---|---|
| **AC-020-01** | Đơn mua thể hiện 100 chiếc SP-A, đơn giá 80.000 VND và tổng giá trị tham chiếu **8.000.000 VND**. |
| **AC-020-02** | Khi kho xác nhận nhận 95 chiếc, chứng từ nhận ghi 95; số chưa nhận là 5; tồn kho tăng đúng 95 tại kho nhận. |
| **AC-020-03** | Khi kế toán nhập hóa đơn 100 chiếc và liên kết với đơn mua/phiếu nhận, hệ thống hoặc quy trình kiểm soát phải chỉ ra chênh lệch **5 chiếc** so với lượng đã nhận. |
| **AC-020-04** | Hóa đơn có chênh lệch chưa giải quyết không được chuyển sang trạng thái đủ điều kiện thanh toán trái chính sách đã duyệt. |
| **AC-020-05** | Người không có quyền không thể tự giải phóng ngoại lệ; quyết định của người có thẩm quyền được lưu người, thời điểm và lý do. |
| **AC-020-06** | Sau khi nhận bổ sung, điều chỉnh hóa đơn hoặc có quyết định ngoại lệ hợp lệ, hệ thống lưu liên kết chứng từ và trạng thái xử lý cuối. |
| **AC-020-07** | Báo cáo ngoại lệ hiển thị mã nhà cung cấp, mã đơn, mã phiếu nhận, mã hóa đơn, số lượng đặt/nhận/hóa đơn và tuổi tồn đọng. |

### 9.3. Tính toán dùng để kiểm tra

\[
V_{\text{đặt}}=100\times80.000=8.000.000\ \text{VND}
\]

\[
V_{\text{nhận}}=95\times80.000=7.600.000\ \text{VND}
\]

\[
\Delta Q=100-95=5\ \text{chiếc}
\]

\[
\Delta V=5\times80.000=400.000\ \text{VND}
\]

Giá trị trên là **tham chiếu thương mại trước thuế/phí**, không mặc định là số phải trả hoặc bút toán cuối cùng trong mọi cấu hình ERP.

### 9.4. Kịch bản kiểm thử minh họa

| Test ID | Dữ liệu/hành động | Kết quả mong đợi |
|---|---|---|
| **UAT-P2P-020-01** | Tạo đơn mua 100 chiếc với giá 80.000. | Đơn có tổng tham chiếu 8.000.000 VND. |
| **UAT-P2P-020-02** | Kho nhận 95 chiếc vào WH-01. | Phiếu nhận 95; tồn tăng 95; còn 5 chưa nhận. |
| **UAT-P2P-020-03** | Kế toán nhập hóa đơn 100. | Hiển thị/ghi nhận chênh 5 chiếc; không đánh dấu đủ điều kiện thanh toán trái chính sách. |
| **UAT-P2P-020-04** | Nhân viên không có quyền thử giải phóng ngoại lệ. | Bị từ chối; trạng thái hóa đơn không thay đổi trái phép. |
| **UAT-P2P-020-05** | Người có thẩm quyền xử lý ngoại lệ với lý do hợp lệ. | Trạng thái và quyết định được lưu; chỉ tiếp tục trong phạm vi được duyệt. |
| **UAT-P2P-020-06** | Chạy báo cáo ngoại lệ. | Đúng mã chứng từ, số lượng đặt/nhận/hóa đơn, chênh lệch và người xử lý. |

Kịch bản phải được điều chỉnh theo chính sách thật, loại hóa đơn và khả năng của ERP. Không mặc định một tính năng đối chiếu ba chứng từ của sản phẩm cụ thể có cùng logic hoặc cùng cách cấu hình.

## 10. Tiêu chí cho báo cáo và chỉ tiêu quản trị

Một báo cáo quản trị thường cần nhiều tiêu chí riêng:

- **Định nghĩa:** chỉ tiêu đo gì, đơn vị và công thức.
- **Phạm vi:** pháp nhân, kho, nhóm hàng, loại chứng từ, kỳ.
- **Thời điểm:** dữ liệu cập nhật gần thời gian thực hay theo batch; thời điểm chốt.
- **Đối soát:** tổng báo cáo có thể đối chiếu với nguồn nào?
- **Quyền:** ai được xem, lọc, xuất và chia sẻ?
- **Truy vết:** từ số tổng có mở ra chứng từ nguồn được không?
- **Ngoại lệ:** dữ liệu thiếu hoặc không cập nhật có được hiển thị cảnh báo?
- **Hiệu năng:** thời gian tải và số lượng dòng ở điều kiện đo đã duyệt.

Ví dụ tiêu chí:

> Báo cáo đơn mua còn mở phải liệt kê mã đơn, nhà cung cấp, pháp nhân, ngày đặt, số lượng đặt, số lượng nhận, số lượng còn lại, giá trị còn lại và trạng thái duyệt. Người dùng chỉ xem các pháp nhân trong phạm vi quyền. Tổng số lượng còn lại của mỗi dòng phải bằng số lượng đặt trừ lượng nhận hợp lệ, có xử lý điều chỉnh/hủy theo định nghĩa nghiệp vụ đã phê duyệt. Người dùng có thể truy ngược tới đơn mua và phiếu nhận liên quan.

Nếu báo cáo có thể xuất Excel, cần xác định quyền xuất, cột, định dạng, bộ lọc và giới hạn dữ liệu; “có nút Export” chưa chứng minh báo cáo dùng được.

## 11. Tiêu chí cho yêu cầu phi chức năng

### 11.1. Hiệu năng

Một yêu cầu hiệu năng nên nêu:

- Tác vụ và điểm bắt đầu/kết thúc đo.
- Môi trường, cấu hình hạ tầng và phiên bản.
- Số người dùng đồng thời, khối lượng dữ liệu và tốc độ giao dịch.
- Thời gian làm nóng, thời lượng đo, percentile hoặc cách tổng hợp.
- Tỷ lệ lỗi và điều kiện loại trừ.
- Công cụ, log và người xác nhận.

Ví dụ giả định: “Với 40 người dùng đồng thời và 200.000 dòng giao dịch trong môi trường UAT có cấu hình được ghi nhận, 95% thao tác mở chi tiết đơn mua hoàn tất trong không quá 3 giây trong bài đo 20 phút; tỷ lệ lỗi dưới 1%.” Đây chỉ là ví dụ định dạng; ngưỡng phải do dự án quyết định.

### 11.2. Tính sẵn sàng và phục hồi

Có thể mô tả:

- Phạm vi dịch vụ được đo uptime.
- Cửa sổ bảo trì được loại trừ hay tính vào.
- RTO/RPO mục tiêu và phạm vi hệ thống/dữ liệu.
- Tần suất backup, nơi lưu và cách bảo vệ.
- Kịch bản phục hồi, người thực hiện và bằng chứng diễn tập.
- Cách xác minh dữ liệu sau restore, không chỉ thời điểm dịch vụ khởi động lại.

RTO/RPO là mục tiêu phải được thống nhất theo tác động nghiệp vụ, năng lực hạ tầng và chi phí; không sao chép một con số ví dụ vào hợp đồng.

### 11.3. Bảo mật và audit

Tiêu chí có thể yêu cầu:

- Người dùng xác thực bằng phương thức được phê duyệt.
- Quyền theo vai trò, công ty, chi nhánh và kho đúng ma trận.
- Hành động nhạy cảm lưu được ai làm, lúc nào, trên đối tượng nào và thay đổi gì.
- Tài khoản tích hợp dùng quyền tối thiểu, có quy trình cấp/thu hồi.
- Secret không xuất hiện trong log hoặc báo cáo không được bảo vệ.
- Kết quả kiểm tra bảo mật theo phạm vi và mức rủi ro đã được chấp thuận.

Các tiêu chí pháp lý/tuân thủ cần được pháp chế hoặc chuyên gia có trách nhiệm xác nhận theo bối cảnh doanh nghiệp; không suy luận chỉ từ một màn hình demo.

## 12. Từ tiêu chí đến kế hoạch kiểm thử và bằng chứng

Một tiêu chí chỉ có thể nghiệm thu khi biết **ai kiểm tra, kiểm tra ở đâu, bằng dữ liệu gì và lưu kết quả tại đâu**.

### 12.1. Ma trận truy vết

| Mã yêu cầu | AC ID | Test ID | Giai đoạn | Bằng chứng |
|---|---|---|---|---|
| REQ-P2P-020 | AC-020-01 | UAT-P2P-020-01 | UAT | Mã đơn và tổng giá trị |
| REQ-P2P-020 | AC-020-02 | SIT-P2P-020-02 | SIT | Phiếu nhận, tồn kho và log |
| REQ-P2P-020 | AC-020-03/04 | UAT-P2P-020-03 | UAT | Hóa đơn, cảnh báo/chặn và trạng thái |
| REQ-P2P-020 | AC-020-05 | UAT-P2P-020-04 | UAT | Kết quả từ chối, tài khoản và log |
| REQ-P2P-020 | AC-020-06 | UAT-P2P-020-05 | UAT | Quyết định ngoại lệ và liên kết chứng từ |
| REQ-P2P-020 | AC-020-07 | UAT-P2P-020-06 | UAT | Báo cáo và kết quả đối soát |

Trong dự án thực tế, một AC có thể được kiểm tra ở nhiều giai đoạn. Ví dụ, logic mapping có thể được thử ở migration rehearsal, sau đó xác nhận lại trong cutover. Ma trận giúp phát hiện tiêu chí chưa có test hoặc test không truy về yêu cầu.

### 12.2. Hồ sơ bằng chứng cần lưu

- Requirement ID và AC ID.
- Phiên bản ERP, module, cấu hình và release.
- Môi trường, ngày giờ, người thực hiện và người quan sát.
- Mã dữ liệu/chứng từ, vai trò và quyền sử dụng.
- Các bước kiểm thử và điều kiện đầu vào.
- Kết quả mong đợi so với kết quả thực tế.
- Log, báo cáo, ảnh màn hình hoặc biên bản đã che bí mật/dữ liệu nhạy cảm.
- Trạng thái PASS/FAIL/BLOCKED, lỗi và mức độ ảnh hưởng.
- Người chịu trách nhiệm khắc phục, hạn và kết quả retest.
- Người có thẩm quyền chấp nhận và ngày ký.

Không nên lưu ảnh màn hình đơn lẻ nếu không có mã chứng từ, phiên bản và ngữ cảnh. Bằng chứng phải đủ để người khác xem lại và hiểu điều gì đã được kiểm tra.

## 13. Quy trình xây dựng và phê duyệt tiêu chí chấp nhận

1. **Thu nhận yêu cầu:** lấy từ khảo sát AS-IS, workshop fit-to-standard, chính sách, hợp đồng hoặc yêu cầu kiểm soát.
2. **Gán ID và chủ sở hữu:** mỗi yêu cầu có người chịu trách nhiệm quyết định nghiệp vụ.
3. **Làm rõ phạm vi:** đối tượng, vai trò, pháp nhân, kho, hệ thống, trạng thái và ngoại lệ.
4. **Viết tiêu chí:** tách từng điều kiện quan trọng; dùng điều kiện–hành động–kết quả hoặc bảng quy tắc.
5. **Xác nhận dữ liệu và ngưỡng:** chủ quy trình, chủ dữ liệu, kế toán, IT hoặc pháp chế tùy nội dung.
6. **Kiểm tra khả năng kiểm thử:** BA/QA/đội triển khai xác định dữ liệu, môi trường, quyền và bằng chứng cần có.
7. **Rà soát giải pháp:** kiểm tra chuẩn/cấu hình/tích hợp/extension; ghi gap và điều kiện.
8. **Phê duyệt baseline:** chủ quy trình và cấp có thẩm quyền chốt phiên bản yêu cầu/tiêu chí.
9. **Liên kết test và thực hiện:** tạo test case SIT/UAT, migration, performance hoặc security khi cần.
10. **Nghiệm thu và quản lý thay đổi:** lưu kết quả, quyết định tồn đọng, cập nhật phiên bản và đánh giá tác động.

### 13.1. Phân vai

| Vai trò | Trách nhiệm chính |
|---|---|
| **Chủ quy trình** | Xác nhận mục tiêu, quy tắc, ngoại lệ và kết quả nghiệp vụ chấp nhận. |
| **BA/Business Analyst** | Làm rõ yêu cầu, viết tiêu chí, quản lý ID và truy vết. |
| **Key user** | Kiểm tra tính thực tế, dữ liệu và thao tác trong quy trình. |
| **IT/kiến trúc/tích hợp** | Xác nhận tính khả thi, hợp đồng dữ liệu, trạng thái và yêu cầu kỹ thuật. |
| **QA/test lead** | Rà tính kiểm thử được, xây test case, quản lý bằng chứng và retest. |
| **Chủ dữ liệu** | Duyệt nguồn, mapping, chất lượng và đối soát. |
| **Quản lý dự án** | Điều phối phụ thuộc, thay đổi, thời hạn và quyết định vượt phạm vi. |
| **Người có thẩm quyền nghiệm thu** | Chấp nhận kết quả trong phạm vi được giao và quyết định rủi ro tồn. |

Người viết tiêu chí không nhất thiết là người có quyền phê duyệt chính sách. Ví dụ, BA có thể soạn tiêu chí ngưỡng mua hàng, nhưng chủ quy trình/ban có thẩm quyền phải xác nhận con số và quy tắc.

## 14. Quản lý tiêu chí khi yêu cầu thay đổi

Khi thay đổi giá trị ngưỡng, vai trò, trường dữ liệu, tích hợp hoặc phiên bản ERP, không chỉ sửa câu mô tả. Cần đánh giá:

- Tiêu chí nào thay đổi và vì sao?
- Dữ liệu/test case nào cần cập nhật?
- Cấu hình, API, báo cáo và quyền nào bị ảnh hưởng?
- SIT/UAT/regression nào phải chạy lại?
- Kết quả nghiệm thu trước còn hiệu lực ở phạm vi nào?
- Có tác động đến migration, cutover hoặc training không?
- Ai duyệt thay đổi, thời điểm có hiệu lực và release áp dụng?

Nên quản lý phiên bản, ví dụ **REQ-P2P-020 v1.0** và **v1.1**, kèm ngày hiệu lực, người duyệt và lịch sử thay đổi. Không chỉnh tiêu chí sau khi test thất bại để biến kết quả thành PASS mà không qua quy trình thay đổi và phê duyệt.

### 14.1. Điều kiện khi có tiêu chí chưa thể kiểm thử

Một tiêu chí có thể ở trạng thái **BLOCKED/UNVERIFIED** nếu:

- Chưa có dữ liệu đại diện.
- Chưa cấp tài khoản/role phù hợp.
- Hệ thống ngoài chưa sẵn sàng.
- Ngưỡng nghiệp vụ chưa được chủ thể phê duyệt.
- Chưa có công cụ đo hoặc môi trường phù hợp.

Cần ghi nguyên nhân, người xử lý, hạn, điều kiện mở khóa và rủi ro nếu không giải quyết. Không đánh dấu PASS vì “sẽ kiểm tra sau”. Nếu điều kiện chưa thể hoàn tất trước go-live, cần quyết định phạm vi/ngoại lệ theo thẩm quyền, không tự hạ tiêu chí.

## 15. Các lỗi thường gặp khi viết tiêu chí

**Lỗi 1: Dùng tính từ thay cho kết quả.**  
“Dễ dùng”, “nhanh”, “đầy đủ”, “chính xác” không đủ nếu thiếu cách đo, đối tượng và phạm vi.

**Lỗi 2: Gộp nhiều yêu cầu vào một tiêu chí.**  
Một tiêu chí vừa nói quyền, thời gian, dữ liệu và báo cáo khiến khi thất bại không rõ nguyên nhân. Tách thành các AC có thể kiểm tra độc lập.

**Lỗi 3: Chỉ mô tả đường đi thuận lợi.**  
Cần xem dữ liệu sai, người sai quyền, ngưỡng biên, sửa sau duyệt, giao dịch trùng và lỗi tích hợp theo mức rủi ro.

**Lỗi 4: Thiếu định nghĩa trạng thái.**  
“Đơn đã gửi” có thể là đã tạo thông điệp, đã nhận ở hệ thống đích hay đã xử lý nghiệp vụ. Phải định nghĩa trạng thái và sự kiện.

**Lỗi 5: Đưa ngưỡng chưa được phê duyệt vào yêu cầu.**  
Con số do người viết tự đặt có thể làm thay đổi chính sách. Đánh dấu giả định và lấy xác nhận từ người có thẩm quyền.

**Lỗi 6: Chỉ kiểm thử bằng tài khoản admin.**  
Không chứng minh được ma trận quyền hoặc SoD. Dùng vai trò đại diện và thử hành vi bị từ chối.

**Lỗi 7: Dùng số dòng import làm bằng chứng dữ liệu đúng.**  
Phải đối soát mã, số lượng, giá trị, trạng thái, khóa liên kết và đơn vị tính.

**Lỗi 8: Chỉ dựa vào HTTP response của API.**  
Cần xác nhận trạng thái nghiệp vụ ở hệ thống đích, chống trùng và cách xử lý retry.

**Lỗi 9: Không liên kết tiêu chí với test.**  
Không có Test ID, người xác nhận và bằng chứng thì khó nghiệm thu hoặc tái kiểm tra.

**Lỗi 10: Tiêu chí không cập nhật theo baseline.**  
Đổi phiên bản/cấu hình mà không đánh giá regression có thể làm bằng chứng cũ không còn phù hợp.

## 16. Bài tập thực hành: viết và phân loại tiêu chí chấp nhận

### Đề bài

Doanh nghiệp giả định có yêu cầu:

**REQ-O2C-015:** ERP phải kiểm soát giao hàng và lập hóa đơn theo số lượng thực giao.

Dữ kiện:

- Đơn bán **SO-015** có **80 chiếc SP-X**, đơn giá **250.000 VND/chiếc**.
- Kho xác nhận giao **72 chiếc**; **8 chiếc chưa giao**.
- Không xét thuế, chiết khấu hoặc phí.
- Chính sách giả định yêu cầu hóa đơn theo số lượng đã giao được xác nhận; phần chưa giao tiếp tục theo dõi trên đơn mở.
- Nhân viên bán hàng có quyền tạo đơn; kho xác nhận giao; kế toán lập hóa đơn.
- Người dùng không có quyền không được sửa số lượng đã giao.

**Yêu cầu bài tập:**

1. Viết ít nhất **năm tiêu chí chấp nhận riêng biệt** cho REQ-O2C-015.
2. Có ít nhất một tiêu chí về dữ liệu/số lượng, một tiêu chí về quyền, một tiêu chí về trạng thái và một tiêu chí về ngoại lệ.
3. Tạo tối thiểu **bốn test case** với dữ liệu và kết quả mong đợi.
4. Tính giá trị đơn, giá trị phần đã giao và giá trị phần chưa giao.
5. Nêu bằng chứng cần lưu để chủ quy trình ký UAT.

### Tự đối chiếu

Giá trị đơn:

\[
80\times250.000=20.000.000\ \text{VND}
\]

Giá trị phần đã giao:

\[
72\times250.000=18.000.000\ \text{VND}
\]

Giá trị phần chưa giao:

\[
8\times250.000=2.000.000\ \text{VND}
\]

Một bộ tiêu chí mẫu:

| AC ID | Tiêu chí chấp nhận |
|---|---|
| **AC-015-01** | Đơn SO-015 ghi 80 chiếc SP-X, đơn giá 250.000 VND và tổng tham chiếu 20.000.000 VND. |
| **AC-015-02** | Khi kho xác nhận giao 72 chiếc, chứng từ giao ghi 72; đơn còn 8 chiếc chưa giao theo trạng thái được định nghĩa. |
| **AC-015-03** | Kế toán chỉ được xác nhận hóa đơn 72 chiếc theo chính sách; yêu cầu hóa đơn 80 chiếc bị giữ hoặc từ chối với lý do rõ. |
| **AC-015-04** | Nhân viên bán hàng và người không có quyền kho không thể tự sửa số lượng thực giao đã xác nhận. |
| **AC-015-05** | Mọi thay đổi số lượng giao/hóa đơn có người thực hiện, thời điểm, lý do và liên kết chứng từ. |
| **AC-015-06** | Báo cáo đơn mở hiển thị 8 chiếc còn chưa giao, có thể truy ngược SO-015 và chứng từ giao 72 chiếc. |

Test case gợi ý:

| Test ID | Hành động | Kết quả mong đợi |
|---|---|---|
| **UAT-O2C-015-01** | Tạo SO-015 với 80 chiếc. | Đơn và tổng giá trị đúng. |
| **UAT-O2C-015-02** | Kho xác nhận giao 72. | Tồn giảm đúng 72; còn 8 chưa giao. |
| **UAT-O2C-015-03** | Kế toán thử lập hóa đơn 80. | Bị giữ/từ chối theo chính sách; hiển thị chênh 8 chiếc. |
| **UAT-O2C-015-04** | Nhân viên bán thử sửa số lượng đã giao. | Bị từ chối; dữ liệu và lịch sử không thay đổi trái phép. |
| **UAT-O2C-015-05** | Kế toán lập hóa đơn 72 theo luồng hợp lệ. | Chứng từ có số lượng 72, liên kết với đơn và giao hàng. |

Bằng chứng UAT nên có mã đơn, phiếu giao, hóa đơn, ảnh/log trạng thái, tài khoản/role, kết quả thử từ chối, số lượng tồn/đơn mở, phiên bản ERP/cấu hình và chữ ký chủ quy trình bán hàng, kho, kế toán theo phạm vi.

## 17. Checklist rà soát tiêu chí trước khi phê duyệt

1. **ID và chủ sở hữu:** yêu cầu có mã duy nhất, người quyết định và đơn vị chịu trách nhiệm chưa?
2. **Mục tiêu:** đã mô tả kết quả nghiệp vụ và rủi ro cần kiểm soát chưa?
3. **Phạm vi:** pháp nhân, chi nhánh, kho, người dùng, dữ liệu và hệ thống có rõ không?
4. **Điều kiện nền:** trạng thái, quyền, dữ liệu, ngày hiệu lực và giả định có đầy đủ không?
5. **Kết quả:** hành vi, dữ liệu, trạng thái, báo cáo hoặc thông báo mong đợi có quan sát được không?
6. **Định lượng:** chỉ số, đơn vị, ngưỡng, điểm đo, tải và phương pháp đo có được thống nhất không?
7. **Ngưỡng biên:** bằng, dưới, trên, tiền tệ khác, dữ liệu thiếu và sửa sau duyệt đã được xem xét chưa?
8. **Quyền:** có kiểm tra cả hành vi được phép và bị từ chối, kể cả SoD/ủy quyền không?
9. **Ngoại lệ:** có xử lý lỗi, giao dịch trùng, hủy/hoàn, retry và trạng thái không rõ khi liên quan không?
10. **Dữ liệu/tích hợp:** nguồn sự thật, khóa tham chiếu, đối soát và owner đã xác định chưa?
11. **Khả năng kiểm thử:** có thể chuẩn bị dữ liệu, role, môi trường và cách thu bằng chứng không?
12. **Truy vết:** tiêu chí đã liên kết với test, cấu hình, migration, SIT/UAT và nghiệm thu chưa?
13. **Phê duyệt:** chủ quy trình/chủ dữ liệu/IT hoặc người có thẩm quyền đã xác nhận phần thuộc trách nhiệm chưa?
14. **Quản lý thay đổi:** phiên bản, lịch sử và tác động khi tiêu chí thay đổi đã được quản lý chưa?

## Ghi nhớ

**Yêu cầu nói doanh nghiệp cần gì; tiêu chí chấp nhận nói điều kiện nào phải đúng để xác nhận đã đáp ứng; test case nói cách kiểm tra điều kiện ấy.** Một tiêu chí tốt phải cụ thể, quan sát được, đo lường được khi cần, có phạm vi, dữ liệu, vai trò, trạng thái, ngoại lệ và bằng chứng. Với ERP, hãy kiểm tra cả quy trình đầu–cuối, phân quyền, dữ liệu chuyển đổi, tích hợp, báo cáo và yêu cầu phi chức năng. Liên kết tiêu chí với yêu cầu, cấu hình, SIT/UAT, cutover và nghiệm thu giúp dự án biết rõ điều gì đã đạt, điều gì còn mở và ai có quyền quyết định.
