# Phân biệt extension, báo cáo, giao diện và sửa mã lõi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt cấu hình chuẩn, extension, báo cáo, thay đổi giao diện và sửa mã lõi trong một dự án ERP.
2. Nhận diện đúng nhu cầu nghiệp vụ phía sau yêu cầu “thêm chức năng”, “sửa màn hình” hoặc “làm báo cáo”.
3. Chọn phương án đáp ứng yêu cầu với mức can thiệp thấp nhất nhưng vẫn bảo đảm kiểm soát, khả năng nâng cấp và vận hành.
4. Đánh giá ảnh hưởng của từng phương án đến kiến trúc, dữ liệu, tích hợp, phân quyền, hiệu năng, kiểm thử và hỗ trợ sau go-live.
5. Thiết lập hồ sơ phê duyệt, tiêu chí nghiệm thu, quản lý phiên bản và kế hoạch bảo trì cho phần mở rộng/tùy chỉnh.
6. Giải thích vì sao sửa trực tiếp mã lõi thường có rủi ro cao và xác định khi nào cần xem xét ngoại lệ này.

Bài thuộc chương **Mở rộng và tùy chỉnh** của module **ERP_IMPLEMENTATION**. Triển khai ERP bao gồm lựa chọn giải pháp, khảo sát chênh lệch, thiết kế, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu và hỗ trợ vận hành. Trong quá trình này, doanh nghiệp thường gặp yêu cầu mà cấu hình chuẩn chưa đáp ứng ngay. Cách phân loại đúng giúp chọn giải pháp phù hợp, tránh biến mọi khác biệt nghiệp vụ thành phần mềm viết riêng và giảm chi phí bảo trì qua nhiều lần nâng cấp.

## 1. Bốn loại thay đổi thường gặp

Các thuật ngữ có thể được nhà cung cấp sử dụng khác nhau. Bài này dùng cách phân biệt theo **phần nào của sản phẩm được thay đổi và mục tiêu chính của thay đổi**:

| Loại | Bản chất | Ví dụ | Tác động điển hình |
|---|---|---|---|
| **Extension (mở rộng)** | Bổ sung năng lực bên ngoài hoặc bên cạnh sản phẩm lõi thông qua điểm mở/giao diện được hỗ trợ | API adapter, workflow bổ sung, plugin, dịch vụ tính toán, event handler, ứng dụng phụ trợ | Có mã và vận hành riêng; thường tách khỏi chu kỳ phát hành lõi hơn nếu tuân thủ hợp đồng API |
| **Báo cáo (reporting)** | Trình bày, tổng hợp hoặc phân tích dữ liệu để hỗ trợ quyết định/kiểm soát | Báo cáo tuổi nợ, dashboard tồn kho, danh sách đơn vượt hạn mức | Phụ thuộc định nghĩa chỉ tiêu, nguồn dữ liệu, quyền xem và thời điểm cập nhật |
| **Thay đổi giao diện (UI customization)** | Điều chỉnh cách người dùng nhìn và thao tác trên giao diện | Bố cục màn hình, trường hiển thị, nhãn, form, menu, biểu mẫu in | Tác động trải nghiệm và luồng nhập liệu; có thể ảnh hưởng hỗ trợ tiếp cận và nâng cấp giao diện |
| **Sửa mã lõi (core modification)** | Thay đổi mã nguồn, đối tượng hoặc hành vi bên trong lõi sản phẩm ngoài cơ chế mở rộng được hỗ trợ | Sửa logic xử lý đơn trực tiếp trong module chuẩn, thay đổi đối tượng lõi, chèn patch vào mã nhà cung cấp | Rủi ro tương thích, bảo trì, kiểm thử hồi quy và phụ thuộc phiên bản cao |

**Cấu hình chuẩn** là một lựa chọn nền tảng cần kiểm tra trước khi chọn bốn loại trên. Cấu hình thay đổi tham số, workflow, role, quy tắc hoặc metadata trong phạm vi sản phẩm hỗ trợ mà không phải viết mã riêng. Ví dụ: bật quy tắc duyệt đơn theo hạn mức đã có sẵn.

Các nhóm không hoàn toàn loại trừ nhau. Một báo cáo mới có thể được triển khai dưới dạng extension trên nền tảng báo cáo; một giao diện riêng có thể gọi API của extension. Khi ghi fit-gap hoặc change request, nên ghi **mục tiêu chính**, thành phần kỹ thuật bị tác động và các phần phụ thuộc, thay vì chỉ ghi một nhãn chung là “customization”.

### 1.1. Cấu hình, extension và core modification khác nhau ở đâu?

- **Cấu hình:** chọn cách vận hành đã được sản phẩm hỗ trợ, ví dụ thay đổi ngưỡng phê duyệt qua màn hình quản trị.
- **Extension:** thêm hành vi thông qua cơ chế mở rộng có hợp đồng rõ ràng, ví dụ nhận sự kiện đơn hàng đã duyệt và gửi yêu cầu kiểm tra bảo lãnh tới dịch vụ ngoài.
- **Core modification:** sửa chính logic bên trong module chuẩn, ví dụ thay đổi trực tiếp cách lõi tính hạn mức tín dụng.

Một đoạn mã không tự động là extension chỉ vì được viết ở một tệp riêng. Nếu nó gọi các hàm nội bộ không được hỗ trợ, ghi trực tiếp vào bảng lõi hoặc thay thế đối tượng lõi bằng kỹ thuật không có hợp đồng tương thích, nó vẫn có thể là sửa lõi về mặt rủi ro.

### 1.2. Báo cáo và giao diện không thay thế quy tắc nghiệp vụ

Báo cáo có thể cho biết đơn hàng đã vượt hạn mức, nhưng bản thân báo cáo không ngăn đơn được xác nhận. Giao diện có thể hiển thị cảnh báo, nhưng nếu backend không kiểm tra thì người dùng hoặc tích hợp khác vẫn có thể bỏ qua. Nếu yêu cầu là **không cho phát hành đơn vượt hạn mức**, cần xác định quy tắc thực thi ở lớp nghiệp vụ; báo cáo và giao diện chỉ hỗ trợ quan sát, nhập liệu và giải thích.

## 2. Bắt đầu từ nhu cầu, không bắt đầu từ giải pháp

Khi người dùng yêu cầu “thêm một nút”, “sửa báo cáo” hoặc “viết một đoạn code”, nhóm dự án nên hỏi:

1. Người dùng đang cố hoàn thành công việc nào?
2. Điều gì đang cản trở: thiếu quy trình, dữ liệu, cấu hình, báo cáo, trải nghiệm hay năng lực kỹ thuật?
3. Kết quả mong đợi có thể đo được bằng tiêu chí nào?
4. Ai chịu trách nhiệm nghiệp vụ và ai được quyền chấp nhận thay đổi?
5. Có thể đáp ứng bằng quy trình chuẩn hoặc cấu hình hiện có không?
6. Thay đổi cần hoạt động với những pháp nhân, vai trò, phân hệ, hệ thống tích hợp và phiên bản nào?

### 2.1. Ví dụ chuyển yêu cầu mơ hồ thành yêu cầu có thể đánh giá

**Yêu cầu ban đầu:** “Màn hình đơn bán quá khó dùng, cần thêm nút duyệt và báo cáo đơn rủi ro.”

Yêu cầu này có ít nhất ba nhu cầu khác nhau:

| Nhu cầu thực | Câu hỏi làm rõ | Có thể dẫn đến |
|---|---|---|
| Người duyệt không tìm được đơn cần xử lý | Cần danh sách theo vai trò, trạng thái, giá trị và hạn xử lý? | Báo cáo/queue công việc, có thể dùng chức năng chuẩn |
| Người dùng khó nhập đủ thông tin | Trường nào bắt buộc, thứ tự nào hợp lý, có cần nhãn/hướng dẫn? | Cấu hình form hoặc UI customization |
| Đơn vượt hạn mức không được xác nhận | Backend đã có kiểm tra hạn mức chưa? Cần ngoại lệ và người duyệt nào? | Cấu hình workflow hoặc extension tại điểm kiểm tra được hỗ trợ |

Không nên chỉ thêm nút “Duyệt” trên giao diện rồi coi vấn đề kiểm soát đã được giải quyết. Quyền duyệt, điều kiện chuyển trạng thái và audit trail phải được thực thi ở hệ thống.

### 2.2. Viết tiêu chí kết quả trước khi chọn kỹ thuật

Ví dụ yêu cầu có thể kiểm chứng:

“Khi người dùng xác nhận đơn bán, ERP phải kiểm tra hạn mức tín dụng đã được phê duyệt. Nếu tổng exposure sau đơn vượt hạn mức, đơn chuyển sang On hold và hiển thị lý do; chỉ người có thẩm quyền mới được giải phóng đơn. Mọi quyết định phải lưu người duyệt, thời điểm, số tiền, phiên bản hạn mức và lý do.”

Tiêu chí này mô tả:

- Sự kiện kích hoạt: xác nhận đơn.
- Dữ liệu đầu vào: exposure, hạn mức, khách hàng và trạng thái công nợ.
- Hành vi: release hoặc hold.
- Quyền: người được duyệt mới giải phóng.
- Bằng chứng: trạng thái, lý do và audit trail.

Từ đó mới đánh giá chức năng chuẩn, cấu hình, extension hay core modification.

## 3. Extension: mở rộng qua điểm tích hợp được hỗ trợ

### 3.1. Đặc điểm

Extension bổ sung năng lực mà không sửa trực tiếp mã lõi, thường thông qua một hoặc nhiều cơ chế:

- API công khai có phiên bản và hợp đồng dữ liệu.
- Event, webhook hoặc message queue được nhà cung cấp hỗ trợ.
- Plugin/module extension theo SDK hoặc framework chính thức.
- Dịch vụ ngoài xử lý nghiệp vụ chuyên biệt và trao đổi dữ liệu với ERP.
- Custom object/field/logic được nền tảng cho phép quản lý như thành phần riêng.

Ví dụ: khi ERP phát sự kiện đơn hàng đã được duyệt, một dịch vụ mở rộng kiểm tra điều kiện giao hàng đặc thù, sau đó trả kết quả theo API được hỗ trợ. ERP vẫn giữ vai trò nguồn dữ liệu và thực thi quyền/luồng chính theo thiết kế.

### 3.2. Điều kiện để gọi là extension có thể bảo trì

Trước khi chọn extension, xác minh:

1. **Điểm mở có được hỗ trợ không?** Có tài liệu, phiên bản, giới hạn và cam kết tương thích từ nhà cung cấp?
2. **Hợp đồng dữ liệu có rõ không?** Schema, mã lỗi, xác thực, timeout, retry, idempotency và versioning.
3. **Ranh giới trách nhiệm ở đâu?** ERP sở hữu dữ liệu nào, extension sở hữu dữ liệu nào, ai xử lý khi một bên ngừng hoạt động?
4. **Quyền và bảo mật thế nào?** Service account tối thiểu, secret management, mã hóa, log và kiểm soát dữ liệu cá nhân.
5. **Có vận hành độc lập được không?** Giám sát, cảnh báo, sao lưu cấu hình, triển khai, rollback và người trực.
6. **Có kiểm thử được không?** Unit, contract, integration, failure/retry, regression và kiểm tra tải.

### 3.3. Ví dụ: kiểm tra điều kiện bảo lãnh

Doanh nghiệp cần kiểm tra một số đơn dự án có thư bảo lãnh còn hiệu lực trước khi giải phóng giao hàng. Giải pháp minh họa:

1. ERP giữ khách hàng, đơn bán, giá trị, trạng thái và quyền phê duyệt.
2. Khi đơn đạt trạng thái chờ kiểm tra, ERP phát một sự kiện hoặc gọi API được hỗ trợ.
3. Extension nhận mã đơn, pháp nhân, giá trị cần bảo lãnh và mã hồ sơ tham chiếu; không gửi dữ liệu không cần thiết.
4. Dịch vụ mở rộng tra cứu trạng thái hồ sơ trong hệ thống quản lý bảo lãnh.
5. Kết quả trả về gồm trạng thái, ngày hết hạn, số tiền được bảo lãnh, mã tham chiếu và lý do.
6. ERP áp dụng quy tắc đã được process owner duyệt: đủ điều kiện thì chuyển bước; thiếu/hết hạn thì hold hoặc yêu cầu duyệt ngoại lệ.
7. Log ghi lại request ID, response, phiên bản quy tắc và người giải phóng đơn.

**Ranh giới quan trọng:** extension cung cấp kết quả tra cứu; ERP vẫn kiểm soát việc chuyển trạng thái đơn và quyền giải phóng. Nếu extension tự ghi trực tiếp vào bảng trạng thái nội bộ không được hỗ trợ, ranh giới này bị phá vỡ.

### 3.4. Rủi ro của extension

- API thay đổi hoặc bị giới hạn tốc độ.
- Dịch vụ ngoài ngừng hoạt động làm quy trình ERP bị chặn.
- Retry sai tạo giao dịch lặp hoặc ghi đè trạng thái mới hơn.
- Hai hệ thống không thống nhất nguồn dữ liệu chuẩn.
- Secret, token hoặc dữ liệu nhạy cảm bị lộ qua log.
- Extension không được đưa vào kế hoạch nâng cấp, giám sát và hỗ trợ.

Thiết kế cần có timeout, retry có kiểm soát, idempotency key, dead-letter queue nếu dùng message, cơ chế đối soát và hành vi dự phòng. Không được cho phép “fail open” trong một kiểm soát bắt buộc nếu chưa có quyết định rủi ro của cấp có thẩm quyền.

## 4. Báo cáo: trình bày dữ liệu đúng nghĩa và đúng thời điểm

### 4.1. Báo cáo trả lời câu hỏi nào?

Trước khi thiết kế báo cáo, xác định:

- Người dùng cần ra quyết định gì?
- Chỉ tiêu được định nghĩa như thế nào?
- Nguồn dữ liệu và chủ sở hữu là ai?
- Dữ liệu cập nhật theo thời gian thực, gần thời gian thực hay theo lô?
- Phạm vi pháp nhân, chi nhánh, tiền tệ và kỳ báo cáo?
- Có cần drill-down tới chứng từ gốc không?
- Người xem có được quyền xem tất cả khách hàng/nhân viên/đơn vị không?

### 4.2. Các kiểu báo cáo

| Kiểu | Mục đích | Ví dụ |
|---|---|---|
| **Operational report** | Theo dõi công việc hằng ngày | Đơn chờ duyệt, giao hàng trễ, hóa đơn chưa gửi |
| **Management report** | Theo dõi hiệu quả và xu hướng | Doanh thu theo vùng, biên lợi nhuận, tồn kho chậm luân chuyển |
| **Financial/statutory report** | Đối soát hoặc lập báo cáo theo quy định/chính sách | Sổ cái, công nợ, bảng cân đối, báo cáo thuế |
| **Exception report** | Tìm sai lệch cần xử lý | Đơn vượt hạn mức, hóa đơn lệch PO/GR, giao dịch trùng |
| **Analytical dashboard** | Phân tích nhiều chiều và xu hướng | Doanh thu theo kênh, tuổi nợ theo nhóm khách |

Một báo cáo không chỉ là bố cục cột. Cần định nghĩa rõ công thức chỉ tiêu, kỳ chốt, cách xử lý giao dịch hủy/điều chỉnh, tiền tệ, dữ liệu trễ và bộ lọc.

### 4.3. Ví dụ: báo cáo đơn vượt hạn mức

Yêu cầu báo cáo:

| Trường | Ý nghĩa |
|---|---|
| Pháp nhân | Đơn thuộc công ty nào |
| Mã khách hàng | Định danh khách theo quyền xem |
| Mã đơn/ngày xác nhận | Truy vết giao dịch |
| Hạn mức được duyệt | Hạn mức hiệu lực tại thời điểm kiểm tra |
| Exposure trước đơn | Tổng rủi ro tín dụng trước giao dịch |
| Giá trị exposure của đơn | Phần đơn mới làm tăng rủi ro |
| Exposure sau đơn | Tổng sau khi tính đơn mới |
| Phần vượt | Exposure sau đơn trừ hạn mức nếu dương |
| Trạng thái | On hold, Pending approval, Released |
| Người duyệt/lý do | Bằng chứng xử lý ngoại lệ |

Phải xác định exposure có tính cả đơn đã xác nhận chưa giao, hàng đã giao chưa lập hóa đơn, AR chưa thu, khoản thu chưa phân bổ và các khoản giảm trừ hay không. Không cộng trùng một đơn khi trạng thái chuyển giai đoạn.

### 4.4. Kiểm soát chất lượng báo cáo

- Đối chiếu tổng với sổ/nguồn dữ liệu có thẩm quyền.
- Kiểm tra bộ lọc ngày, kỳ, pháp nhân và tiền tệ.
- Kiểm tra giao dịch điều chỉnh, hủy, hoàn trả và ghi nhận trễ.
- Kiểm tra phân quyền theo hàng (row-level) và theo trường (field-level) nếu cần.
- Kiểm tra refresh time, múi giờ, cache và độ trễ.
- Kiểm tra drill-down để người dùng truy về chứng từ có quyền xem.
- Kiểm tra hiệu năng khi dữ liệu tăng và khi nhiều người chạy cùng lúc.

Không dùng dashboard thay thế báo cáo pháp định hoặc báo cáo kế toán đã được phê duyệt nếu chưa xác minh đầy đủ định nghĩa và quy trình kiểm soát.

## 5. Thay đổi giao diện: làm cho người dùng thao tác đúng

### 5.1. Phạm vi UI customization

UI customization có thể bao gồm:

- Ẩn/hiện trường theo vai trò hoặc trạng thái.
- Sắp xếp lại bố cục, nhóm trường và tab.
- Đổi nhãn, hướng dẫn, định dạng và thông báo lỗi.
- Bổ sung trường hiển thị lấy từ dữ liệu đã có.
- Tạo form hoặc trang làm việc riêng qua framework được hỗ trợ.
- Điều chỉnh danh sách, bộ lọc, menu và biểu mẫu in.

UI không nên là nơi duy nhất thực thi kiểm soát quan trọng. Nếu trường “Hạn mức còn lại” bị ẩn ở màn hình nhưng API vẫn cho phép ghi nhận đơn vượt hạn mức, kiểm soát chưa được bảo vệ.

### 5.2. Ví dụ cải tiến form đơn bán

Người dùng thường nhập sai đơn vị tính và quên chọn địa điểm giao. Một cải tiến giao diện có thể:

1. Hiển thị pháp nhân, khách hàng, địa điểm giao và tiền tệ ở đầu form.
2. Hiển thị đơn vị cơ sở và hệ số quy đổi ngay cạnh số lượng.
3. Tự điền các giá trị mặc định từ master data nhưng cho phép sửa theo quyền.
4. Đánh dấu trường bắt buộc và nêu lý do khi thiếu.
5. Hiển thị nguồn giá và chiết khấu đã áp dụng.
6. Hiển thị cảnh báo hạn mức kèm số tiền vượt và trạng thái phê duyệt.
7. Chặn nút xác nhận khi backend trả về trạng thái hold.

Phần hiển thị và cách thao tác là UI; việc tính giá, xác thực quyền, kiểm tra hạn mức và chuyển trạng thái phải nằm ở dịch vụ/quy tắc nghiệp vụ phù hợp.

### 5.3. Tiêu chí chất lượng giao diện

- Nhãn và thông báo dùng ngôn ngữ rõ ràng, nhất quán.
- Người dùng hiểu trường nào bắt buộc, vì sao bị chặn và bước tiếp theo.
- Không phụ thuộc màu sắc duy nhất để biểu thị trạng thái.
- Có thể dùng bằng bàn phím, hỗ trợ phóng to và công nghệ hỗ trợ theo yêu cầu dự án.
- Không hiển thị dữ liệu nhạy cảm cho vai trò không được phép.
- Thay đổi không phá vỡ luồng chuẩn, thiết bị hoặc độ phân giải được hỗ trợ.
- Kiểm thử các trạng thái rỗng, lỗi, tải chậm, dữ liệu dài và nhiều ngôn ngữ.

## 6. Sửa mã lõi: vì sao rủi ro cao?

### 6.1. Bản chất

Sửa mã lõi là thay đổi trực tiếp mã nguồn hoặc thành phần bên trong của sản phẩm chuẩn ngoài cơ chế extension được nhà cung cấp hỗ trợ. Tùy sản phẩm, nó có thể gồm:

- Sửa logic của module chuẩn.
- Thay đổi bảng/đối tượng nội bộ mà nhà cung cấp quản lý.
- Chèn patch vào mã sản phẩm hoặc ghi đè lớp lõi.
- Thay đổi quy tắc xử lý nội bộ mà không có API/extension point công khai.
- Sửa cơ chế nâng cấp hoặc script dữ liệu do nhà cung cấp phát hành.

### 6.2. Hệ quả qua vòng đời

| Rủi ro | Vì sao phát sinh | Hệ quả |
|---|---|---|
| Xung đột nâng cấp | Bản mới thay đổi cùng tệp, đối tượng hoặc logic đã sửa | Phải merge lại, sửa lại hoặc mất thay đổi |
| Không được hỗ trợ | Nhà cung cấp không chịu trách nhiệm cho mã đã bị sửa ngoài phạm vi | Khó nhận bản vá và xử lý sự cố |
| Regression khó đoán | Thay đổi một nhánh lõi ảnh hưởng nhiều module | Lỗi xuất hiện ở quy trình không liên quan trực tiếp |
| Bảo mật | Patch có thể bỏ qua kiểm tra quyền hoặc xác thực chuẩn | Lỗ hổng và rủi ro kiểm toán |
| Hiệu năng | Đường xử lý lõi chạy thường xuyên hoặc khóa dữ liệu lâu | Giảm thông lượng toàn hệ thống |
| Phụ thuộc nhân sự | Chỉ một người hiểu patch hoặc thiếu tài liệu | Chi phí hỗ trợ tăng, rủi ro khi nhân sự rời dự án |
| Dữ liệu | Migration riêng không theo script chuẩn | Khó chuyển phiên bản và đối soát |

### 6.3. Khi nào mới cân nhắc?

Chỉ đưa core modification vào xem xét khi:

1. Yêu cầu nghiệp vụ bắt buộc, đã được process owner xác nhận và có tiêu chí đo được.
2. Cấu hình chuẩn, quy trình thay thế, extension, tích hợp, báo cáo và UI đã được đánh giá có bằng chứng là không đáp ứng.
3. Nhà cung cấp xác nhận ranh giới hỗ trợ và khả năng tương thích; nếu không xác nhận, rủi ro phải được nêu rõ.
4. Có đánh giá kiến trúc, bảo mật, hiệu năng, dữ liệu, nâng cấp và chi phí vòng đời.
5. Sponsor/ban chỉ đạo hoặc cấp được ủy quyền chấp nhận rủi ro và ngân sách.
6. Có source control, tài liệu patch, test tự động, regression đầy đủ, kế hoạch merge/port và rollback.

Không chọn sửa lõi chỉ vì đây là cách làm nhanh nhất cho một bản demo. Tốc độ ban đầu có thể tạo nghĩa vụ bảo trì kéo dài qua nhiều năm.

## 7. Khung quyết định chọn phương án

### 7.1. Thứ tự đánh giá

Có thể dùng chuỗi quyết định sau:

1. **Chuẩn hóa quy trình:** yêu cầu có phải chỉ là thói quen cũ? Có thể thay đổi cách làm mà vẫn đáp ứng kiểm soát?
2. **Cấu hình chuẩn:** sản phẩm có workflow, rule, field hoặc chức năng sẵn có không?
3. **Báo cáo/analytics:** nhu cầu có chỉ là xem, tổng hợp, cảnh báo hay phân tích dữ liệu?
4. **UI customization:** vấn đề có chủ yếu là cách hiển thị, nhập liệu và điều hướng?
5. **Extension/integration:** có cần hành vi mới hoặc kết nối hệ thống ngoài qua điểm mở được hỗ trợ?
6. **Core modification:** chỉ xem xét nếu các phương án trước không đáp ứng yêu cầu bắt buộc và rủi ro được duyệt.

Đây là thứ tự ưu tiên để phân tích, không phải quy tắc cứng rằng mọi dự án phải đi qua từng bước. Một yêu cầu có thể cần nhiều thành phần, nhưng phải chỉ ra tại sao mỗi thành phần cần thiết.

### 7.2. Ma trận so sánh

| Tiêu chí | Extension | Báo cáo | UI customization | Core modification |
|---|---|---|---|---|
| Bổ sung logic nghiệp vụ | Có thể, qua API/event/SDK hỗ trợ | Không nên dùng làm nơi thực thi logic giao dịch | Không; chỉ hỗ trợ thao tác | Có, trực tiếp trong lõi |
| Trình bày dữ liệu | Có thể có giao diện riêng | Là mục tiêu chính | Là mục tiêu chính | Không phải mục tiêu chính |
| Tác động tới lõi | Thấp hơn nếu tách ranh giới tốt | Thường thấp, phụ thuộc truy vấn | Thấp đến trung bình, tùy cơ chế | Cao |
| Khả năng nâng cấp | Phụ thuộc hợp đồng API/SDK | Phụ thuộc schema/semantic model | Phụ thuộc framework/theme | Thường khó nhất |
| Kiểm thử chính | Contract, integration, failure, security | Định nghĩa chỉ tiêu, đối soát, quyền, hiệu năng | Usability, role, accessibility, regression | Full regression, integration, security, migration |
| Vận hành | Có dịch vụ/queue/monitor riêng | Có lịch refresh và quản trị dữ liệu | Có quản trị phiên bản giao diện | Phải duy trì patch qua phiên bản |
| Chi phí vòng đời | Trung bình, phụ thuộc tích hợp | Thấp đến trung bình | Thấp đến trung bình | Thường cao và khó dự báo |

### 7.3. Chấm điểm có điều kiện

Có thể đánh giá mỗi phương án theo thang 1–5 cho các tiêu chí: đáp ứng nghiệp vụ, rủi ro kiểm soát, tương thích nâng cấp, bảo mật, hiệu năng, khả năng vận hành, thời gian, chi phí vòng đời. Tuy nhiên:

- Một yêu cầu pháp lý/kiểm soát bắt buộc là **điều kiện loại trừ**, không được bù bằng điểm tốt ở giao diện hoặc chi phí.
- Phải ghi giả định và bằng chứng cho từng điểm.
- Đánh giá chi phí cần tính cả triển khai, giấy phép, kiểm thử, giám sát, hỗ trợ, nâng cấp và thay thế.
- Điểm tổng chỉ hỗ trợ quyết định; người có thẩm quyền vẫn phải chấp nhận rủi ro và ký phương án.

## 8. Ví dụ lựa chọn giải pháp theo yêu cầu

### 8.1. Tình huống A — Cần danh sách đơn hàng chờ duyệt

**Nhu cầu:** Trưởng phòng muốn xem đơn chờ duyệt theo giá trị, người tạo, khách hàng và số ngày chờ.

**Đánh giá:** Nếu chỉ cần xem và lọc dữ liệu, ưu tiên báo cáo hoặc queue công việc chuẩn. Nếu báo cáo cần một chỉ tiêu mới, xác định công thức và nguồn dữ liệu. Chưa cần extension hay sửa lõi nếu không có hành vi giao dịch mới.

**Tiêu chí nghiệm thu:** Tổng số đơn và giá trị đối chiếu với danh sách đơn trong ERP; lọc theo pháp nhân/role đúng; drill-down không vượt quyền; thời điểm refresh được hiển thị.

### 8.2. Tình huống B — Cần trường bổ sung trên form

**Nhu cầu:** Bộ phận bán hàng muốn hiển thị “Mã dự án” và “Ngày cam kết giao” trên form đơn.

**Đánh giá:** Nếu nền tảng cho phép custom field và bố cục qua metadata, dùng cấu hình/UI extension chuẩn. Nếu trường cần đi qua tích hợp hoặc ảnh hưởng đến kiểm soát giao hàng, phải xác định thêm logic backend và mapping; không chỉ thêm một ô hiển thị.

**Tiêu chí nghiệm thu:** Trường được lưu đúng đối tượng, có quyền xem/sửa, bắt buộc theo đúng điều kiện, xuất hiện trong báo cáo/tích hợp liên quan và được kiểm thử với đơn cũ.

### 8.3. Tình huống C — Cần tính phí giao hàng đặc thù

**Nhu cầu:** Phí phụ thuộc vùng, trọng lượng, loại hàng và đối tác vận tải.

**Đánh giá:** Kiểm tra engine phí/cước chuẩn và khả năng cấu hình bảng điều kiện. Nếu thuật toán đặc thù cần dữ liệu từ hệ thống vận tải, cân nhắc extension qua API có hỗ trợ. Báo cáo chỉ dùng để giải thích phí sau khi tính; UI giúp nhập dữ liệu. Sửa lõi chỉ xem xét nếu không có điểm mở phù hợp và yêu cầu thực sự bắt buộc.

**Tiêu chí nghiệm thu:** Bảng test vùng/trọng lượng/loại hàng, giá trị biên, phí tối thiểu/tối đa, timeout hệ thống vận tải, retry và đối soát hóa đơn.

### 8.4. Tình huống D — Yêu cầu sửa trực tiếp cách tính hạn mức

**Nhu cầu:** Doanh nghiệp muốn tính exposure gồm AR chưa thu, hàng đã giao chưa hóa đơn và đơn đã xác nhận chưa giao; không tính trùng khi trạng thái chuyển bước.

**Đánh giá:** Trước hết xem ERP có cấu hình credit exposure hoặc điểm mở cho rule kiểm tra không. Nếu cần tổng hợp dữ liệu nhiều hệ thống, có thể tạo dịch vụ/extension tính toán và trả kết quả có kiểm soát. Nếu chỉ cần xem phân tích, báo cáo là bổ sung. Chỉ xem xét sửa lõi khi đã chứng minh không có cấu hình/extension được hỗ trợ và rủi ro được duyệt.

**Tiêu chí nghiệm thu:** Đối chiếu exposure theo trạng thái, chuyển trạng thái không tính trùng, hai đơn đồng thời không cùng dùng vượt hạn mức, quyền override và audit trail.

## 9. Kiến trúc, dữ liệu và bảo mật

### 9.1. Nguyên tắc ranh giới

- ERP giữ nguồn dữ liệu chuẩn cho các đối tượng mà doanh nghiệp đã chỉ định.
- Extension chỉ lưu dữ liệu riêng khi có chủ sở hữu, mục đích và quy tắc đồng bộ rõ.
- Báo cáo dùng semantic layer hoặc nguồn dữ liệu đã được kiểm soát; tránh truy vấn trực tiếp gây tải lên production.
- UI không chứa bí mật, khóa API hoặc logic kiểm soát có thể bị bỏ qua.
- Core modification phải được quản lý như một nhánh sản phẩm riêng có chủ sở hữu và kế hoạch nâng cấp.

### 9.2. Kiểm soát API và tích hợp

Đối với extension:

- Dùng API có xác thực và phân quyền theo scope tối thiểu.
- Quản lý secret trong kho phù hợp; không hard-code trong source hoặc log.
- Xác định schema/version, timeout, retry, idempotency và mã lỗi.
- Giới hạn dữ liệu gửi ra ngoài theo nguyên tắc tối thiểu cần thiết.
- Ghi log có mã tương quan, loại bỏ thông tin nhạy cảm không cần thiết.
- Có giám sát, cảnh báo, cơ chế ngắt kết nối và xử lý khi dịch vụ ngoài không sẵn sàng.

### 9.3. Phân quyền báo cáo và giao diện

Báo cáo có thể chứa dữ liệu lương, giá mua, tài khoản ngân hàng hoặc công nợ. Cần kiểm soát quyền theo pháp nhân, đơn vị, khách hàng, trường dữ liệu và khả năng export. Giao diện không được tiết lộ dữ liệu chỉ bằng cách ẩn trường trên màn hình nếu API vẫn trả toàn bộ payload cho người dùng.

### 9.4. Bảo vệ tính toàn vẹn

Không cho extension hoặc báo cáo ghi trực tiếp vào bảng giao dịch lõi nếu nhà cung cấp không hỗ trợ. Dùng API/command được thiết kế cho ghi nhận để hệ thống áp dụng validation, transaction, audit, workflow và kiểm tra quyền. Nếu cần cập nhật hàng loạt, phải có cơ chế kiểm soát, preview, phê duyệt, idempotency và đối soát.

## 10. Kiểm thử và nghiệm thu

### 10.1. Bộ kiểm thử theo loại thay đổi

| Loại | Kiểm thử cần có |
|---|---|
| **Extension** | Unit, API contract, auth, integration, timeout, retry, duplicate, concurrency, audit, performance, failure/recovery |
| **Báo cáo** | Công thức chỉ tiêu, tổng đối chiếu, filter, kỳ, timezone, drill-down, quyền, export, refresh time, hiệu năng |
| **UI customization** | Trường/nhãn, role, validation, keyboard, accessibility, độ phân giải, dữ liệu dài, lỗi/tải chậm, regression |
| **Core modification** | Unit và full regression liên module, integration, security, performance, migration, upgrade compatibility, rollback |

### 10.2. Kiểm thử xuyên phòng ban

Một thay đổi nhỏ trên đơn bán có thể ảnh hưởng bán hàng, kho, vận tải, kế toán, công nợ và báo cáo quản trị. Vì vậy, cần kiểm thử end-to-end:

**Báo giá → đơn bán → duyệt → giữ hàng → giao hàng → hóa đơn → công nợ → thu tiền → báo cáo.**

Kiểm tra cả luồng chuẩn, ngoại lệ, hủy, trả hàng, sửa đơn, gửi lại tích hợp, quyền bị từ chối và giao dịch đồng thời.

### 10.3. Tiêu chí nghiệm thu

Không nghiệm thu chỉ vì chức năng chạy được trên máy lập trình viên. Hồ sơ cần có:

1. Requirement ID và quyết định fit-gap/change request đã duyệt.
2. Thiết kế, sơ đồ thành phần, API/schema hoặc mô tả báo cáo/UI/patch.
3. Phiên bản source, package, cấu hình và phụ thuộc.
4. Test case, kết quả, log và bằng chứng đối soát.
5. Kiểm tra quyền, bảo mật, dữ liệu, hiệu năng và lỗi ngoại lệ.
6. Tài liệu triển khai, cấu hình, giám sát, khôi phục và hỗ trợ.
7. Người sở hữu vận hành, SLA/đầu mối hỗ trợ và kế hoạch nâng cấp.
8. Người có thẩm quyền xác nhận tiêu chí chấp nhận.

## 11. Quản lý vòng đời và nâng cấp

### 11.1. Extension và dependency register

Mỗi thành phần mở rộng cần ghi:

| Trường | Nội dung |
|---|---|
| ID/tên thành phần | Mã định danh duy nhất và mô tả mục đích |
| Chủ sở hữu nghiệp vụ | Ai chịu trách nhiệm khi quy tắc thay đổi |
| Chủ sở hữu kỹ thuật | Nhóm bảo trì, người trực và repository |
| Phiên bản tương thích | Phiên bản ERP, API, SDK và hệ điều hành/dịch vụ phụ thuộc |
| Dữ liệu sở hữu | Đối tượng/bảng do ERP hoặc extension quản lý |
| Quyền và secret | Scope, service account, nơi lưu secret và cách xoay vòng |
| Vận hành | Monitoring, alert, log, backup, RTO/RPO nếu áp dụng |
| Kiểm thử | Bộ test và môi trường chạy trước mỗi release |
| Hỗ trợ | Nhà cung cấp, SLA, thời hạn bảo trì và lịch hết hỗ trợ |

### 11.2. Kiểm tra trước khi nâng cấp ERP

1. Đọc release notes và danh sách API/SDK/schema thay đổi.
2. Lập danh sách extension, báo cáo, UI customization và core modification đang dùng.
3. Đánh giá tương thích và các dependency đã ngừng hỗ trợ.
4. Chạy contract test, regression và kiểm tra quyền trên môi trường nâng cấp.
5. Kiểm tra dữ liệu migration, báo cáo, giao diện và tích hợp.
6. Chuẩn bị kế hoạch rollback/restore và tiêu chí dừng.
7. Chỉ phát hành khi owner chấp nhận kết quả và lịch hỗ trợ sẵn sàng.

Với core modification, cần có kế hoạch port/merge từng patch hoặc lộ trình loại bỏ; không giả định nhà cung cấp sẽ tự giữ nguyên phần sửa riêng.

### 11.3. Ngừng sử dụng phần mở rộng

Khi một extension hoặc báo cáo không còn cần:

- Xác nhận người dùng và quy trình nào đang phụ thuộc.
- Ngừng tạo giao dịch mới, xử lý hàng đợi và dữ liệu đang dở.
- Chuyển dữ liệu cần giữ về nguồn có thẩm quyền theo thiết kế.
- Thu hồi credential, quyền, webhook và lịch chạy.
- Lưu hồ sơ, log cần thiết theo chính sách; xóa dữ liệu không còn mục đích.
- Cập nhật dependency register, hướng dẫn và sơ đồ kiến trúc.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Gọi mọi đoạn code riêng là extension | Đánh giá thấp rủi ro khi code phụ thuộc internals | Xác minh điểm mở có được hỗ trợ và có hợp đồng tương thích |
| Dùng báo cáo để thay kiểm soát giao dịch | Người dùng vẫn có thể thực hiện giao dịch sai | Thực thi rule ở backend/workflow |
| Chỉ ẩn trường trên UI | API hoặc export vẫn lộ dữ liệu | Kiểm tra quyền ở backend và data layer |
| Sửa lõi vì nhanh hơn | Nâng cấp tốn kém, dễ xung đột và mất hỗ trợ | Đánh giá cấu hình, quy trình và extension trước |
| Extension ghi thẳng vào bảng lõi | Bỏ qua validation, transaction và audit | Dùng API/command được hỗ trợ |
| Không xác định nguồn dữ liệu chuẩn | Hai hệ thống ghi đè hoặc lệch dữ liệu | Chỉ định system of record và owner |
| Không có timeout/retry/idempotency | Treo quy trình hoặc ghi trùng | Thiết kế lỗi và phục hồi từ đầu |
| Không đưa thành phần riêng vào release plan | Bản nâng cấp làm hỏng tích hợp/báo cáo | Dependency register và regression trước release |
| Chỉ kiểm thử một phân hệ | Lỗi lan sang kho, kế toán hoặc công nợ | SIT/UAT end-to-end và owner liên phòng ban |
| Không có chủ sở hữu vận hành | Thành phần chạy nhưng không ai xử lý sự cố | RACI, monitoring, SLA và handover |

## 13. Bài tập ứng dụng và tự đối chiếu

### Bài 1 — Phân loại yêu cầu

Một phòng ban có ba đề nghị:

1. Muốn xem danh sách đơn quá hạn duyệt theo người phụ trách.
2. Muốn đổi bố cục form đơn mua, đưa trường nhà cung cấp và ngày cần hàng lên đầu.
3. Muốn kiểm tra tự động hạn mức tín dụng từ hệ thống bên ngoài trước khi xác nhận đơn.

**Yêu cầu:** Phân loại phương án chính và nêu điều cần xác minh.

**Tự đối chiếu:** (1) ưu tiên báo cáo/queue chuẩn, xác minh định nghĩa quá hạn và quyền xem. (2) ưu tiên cấu hình hoặc UI customization được hỗ trợ, kiểm tra validation và role. (3) đánh giá extension/integration qua API/event; xác định timeout, retry, idempotency, nguồn dữ liệu và hành vi hold. Không mặc định phải sửa lõi.

### Bài 2 — Báo cáo hay kiểm soát?

Người quản lý muốn có dashboard hiển thị đơn vượt hạn mức. Sau khi dashboard có dữ liệu, họ yêu cầu không cho nhân viên xác nhận các đơn đó.

**Yêu cầu:** Vì sao dashboard chưa đáp ứng yêu cầu thứ hai? Cần bổ sung lớp nào?

**Tự đối chiếu:** Dashboard chỉ trình bày và phát hiện. Muốn ngăn giao dịch, phải có rule/workflow ở backend hoặc cơ chế kiểm soát được hỗ trợ; dashboard có thể tiếp tục giải thích lý do hold. Test cả giao diện lẫn API/tích hợp để chứng minh không thể bỏ qua.

### Bài 3 — Extension gọi hệ thống ngoài

Extension tra cứu hạn mức từ dịch vụ tín dụng. Dịch vụ timeout và ERP tự gửi lại yêu cầu ba lần. Lần đầu đã xử lý nhưng phản hồi bị mất; các lần sau tạo ba bản ghi kiểm tra và trả về kết quả khác nhau.

**Yêu cầu:** Nêu nguyên nhân và biện pháp thiết kế.

**Tự đối chiếu:** Thiếu idempotency và mã tương quan; có thể thiếu cơ chế truy vấn trạng thái. Dùng request ID duy nhất theo giao dịch, retry có kiểm soát, truy vấn kết quả trước khi tạo mới, lưu trạng thái và thời điểm, giới hạn retry, xử lý hàng đợi lỗi và đối soát. Không cho kết quả cũ ghi đè kết quả mới hơn.

### Bài 4 — Có nên sửa mã lõi?

Một doanh nghiệp muốn thay logic chuẩn tính exposure tín dụng. Đối tác đề nghị sửa trực tiếp module lõi vì dự kiến chỉ mất hai ngày. Không có tài liệu về tác động nâng cấp hoặc regression.

**Yêu cầu:** Có đủ cơ sở duyệt không? Cần thêm bằng chứng gì?

**Tự đối chiếu:** Chưa đủ. Cần xác minh cấu hình/extension point/API, đặc tả quy tắc, kiến trúc, phạm vi module ảnh hưởng, bảo mật, hiệu năng, nâng cấp, test regression, chi phí vòng đời, hỗ trợ nhà cung cấp và rollback. Sponsor chỉ quyết định sau khi có đánh giá và chấp nhận rủi ro.

### Bài 5 — Kiểm tra trước release

ERP chuẩn sắp nâng cấp phiên bản. Danh sách thành phần riêng gồm một extension tính phí, hai báo cáo quản trị, một form đã thay đổi và một patch lõi. Đội dự án mới chỉ kiểm thử chức năng chuẩn.

**Yêu cầu:** Lập danh sách kiểm tra tối thiểu trước khi nâng cấp.

**Tự đối chiếu:** Lập dependency register và đối chiếu release notes/API/SDK/schema; contract/integration test cho extension; đối soát chỉ tiêu, quyền và hiệu năng báo cáo; kiểm thử role, validation và regression cho form; port/merge patch lõi và full regression liên module; kiểm tra migration, security, rollback, monitoring và owner vận hành. Chỉ go-live khi tất cả thành phần trong phạm vi có bằng chứng và được duyệt.

## Ghi nhớ

Hãy phân biệt rõ **extension** bổ sung năng lực qua điểm mở được hỗ trợ, **báo cáo** trình bày dữ liệu, **UI customization** cải thiện cách thao tác và **core modification** thay đổi trực tiếp sản phẩm lõi. Bắt đầu từ nhu cầu và tiêu chí nghiệp vụ, kiểm tra cấu hình chuẩn trước, rồi chọn phương án có ranh giới dữ liệu, quyền và trách nhiệm rõ. Báo cáo không thay thế kiểm soát giao dịch; giao diện không thay thế validation backend; extension không nên ghi trực tiếp vào bảng lõi; sửa lõi cần được xem là ngoại lệ có phân tích nâng cấp và chi phí vòng đời. Mọi thay đổi phải có owner, phiên bản, test xuyên phòng ban, tài liệu vận hành và kế hoạch hỗ trợ trước khi phát hành.
