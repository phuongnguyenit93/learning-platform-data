# Loại chứng từ, dãy số và quy tắc chuyển trạng thái

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **loại chứng từ**, **mẫu số/dãy số**, **mã định danh kỹ thuật** và **số hiển thị nghiệp vụ** trong ERP.
2. Thiết kế loại chứng từ theo mục đích nghiệp vụ, phạm vi pháp nhân, quy trình, tác động kho/kế toán, quyền và yêu cầu lưu vết.
3. Xây dựng dãy số có quy tắc rõ về tiền tố, phạm vi duy nhất, thời điểm cấp số, kỳ đánh số, tính đồng thời và xử lý số bị hủy hoặc bỏ trống.
4. Mô hình hóa trạng thái chứng từ và các chuyển trạng thái hợp lệ, điều kiện trước, vai trò được phép, tác động dữ liệu và bằng chứng audit.
5. Phân biệt trạng thái nháp, chờ duyệt, đã xác nhận, đã ghi sổ, đã giao/nhận, đã đóng, bị từ chối, bị hủy và được đảo/điều chỉnh.
6. Thiết kế kiểm soát để tránh cấp trùng số, bỏ qua phê duyệt, ghi sổ sai kỳ, sửa chứng từ đã hoàn tất hoặc phát sinh tác động kho/kế toán hai lần.
7. Viết tiêu chí chấp nhận và test case cho cấu hình loại chứng từ, dãy số và workflow trước khi nghiệm thu ERP.

Bài thuộc chương **Cấu hình nghiệp vụ** của **ERP_IMPLEMENTATION**. Trong triển khai ERP, loại chứng từ, dãy số và trạng thái là nền tảng cho mua hàng, bán hàng, kho, kế toán và tích hợp. Cấu hình không nhất quán có thể làm sai dấu vết giao dịch, gây trùng số, bỏ qua kiểm soát, khó đối soát và ảnh hưởng nghiệm thu/chuyển đổi hệ thống.

## 1. Ba khái niệm phải phân biệt

Một giao dịch ERP thường có nhiều loại mã. Không nên gọi tất cả là “số chứng từ”.

| Khái niệm | Mục đích | Ví dụ minh họa |
|---|---|---|
| **Loại chứng từ (Document Type)** | Xác định chứng từ thuộc nghiệp vụ nào, quy tắc và xử lý nào được áp dụng. | Đơn mua hàng, phiếu nhận hàng, đơn bán hàng, phiếu xuất kho, hóa đơn mua, bút toán nhật ký. |
| **Dãy số (Number Series / Sequence)** | Cấp số hiển thị theo quy tắc trong một phạm vi được xác định. | PO-HN-2026-000125. |
| **Mã định danh kỹ thuật (Internal ID)** | Định danh bản ghi ổn định trong database/API để liên kết và truy cập. | Một UUID hoặc khóa số do hệ thống sinh. |
| **Số chứng từ nghiệp vụ (Document Number)** | Mã con người dùng để tra cứu, tham chiếu và đối soát theo chính sách. | PO-HN-2026-000125. |
| **Trạng thái (Status)** | Cho biết chứng từ đang ở giai đoạn nào và hành động nào được phép tiếp theo. | Nháp, chờ duyệt, đã duyệt, đã xác nhận, đã ghi sổ, đã hủy. |

Một bản ghi có thể có internal ID ngay khi được tạo, nhưng chưa được cấp số nghiệp vụ chính thức cho tới khi đạt điều kiện nhất định. Ví dụ, đơn mua đang ở trạng thái nháp có thể dùng mã tạm để người dùng lưu và tiếp tục sửa; khi gửi duyệt hoặc phát hành, hệ thống mới cấp số theo chính sách.

**Không dùng số hiển thị làm khóa liên kết kỹ thuật duy nhất nếu hệ thống có internal ID ổn định.** Số chứng từ có thể thay đổi theo quy tắc, có thể có tiền tố theo năm/chi nhánh và có thể được đánh số lại khi chuyển đổi dữ liệu theo chính sách. Các quan hệ dữ liệu và API nên dựa trên định danh ổn định cùng khóa nghiệp vụ đã được quản lý.

## 2. Thiết kế loại chứng từ

Loại chứng từ định nghĩa một nhóm giao dịch có cùng ý nghĩa nghiệp vụ và cách xử lý. Cấu hình loại chứng từ cần xác định ít nhất:

- **Mục đích:** chứng từ ghi nhận yêu cầu, cam kết, giao nhận, thanh toán, điều chỉnh hay ghi sổ?
- **Quy trình sở hữu:** mua hàng, bán hàng, kho, kế toán, tài sản, sản xuất hay tích hợp?
- **Phạm vi tổ chức:** pháp nhân, chi nhánh, kho, bộ phận hoặc đơn vị chịu trách nhiệm.
- **Đối tượng và dữ liệu bắt buộc:** đối tác, mặt hàng, UOM, tiền tệ, ngày chứng từ, tài khoản, kho, mã tham chiếu.
- **Tác động:** có làm thay đổi tồn kho, công nợ, sổ cái, trạng thái đơn nguồn hay chỉ ghi nhận thông tin?
- **Workflow:** ai tạo, kiểm tra, duyệt, xác nhận, ghi sổ, hủy hoặc đảo?
- **Dãy số:** dùng sequence nào, phạm vi duy nhất ra sao và cấp số tại bước nào?
- **Quyền và audit:** ai được xem/sửa, trường nào khóa sau duyệt, thay đổi nào phải lưu dấu vết?
- **Quan hệ chứng từ:** chứng từ nguồn, chứng từ đích, chứng từ thay thế/đảo và các dòng liên quan.
- **Báo cáo và lưu trữ:** xuất hiện ở báo cáo nào, thời hạn lưu và cách tra cứu.

### 2.1. Phân biệt chứng từ yêu cầu, thực hiện và ghi nhận

Ví dụ trong mua hàng:

| Loại chứng từ | Ý nghĩa | Tác động thường gặp |
|---|---|---|
| Yêu cầu mua hàng | Đề xuất nhu cầu mua | Chưa tạo nghĩa vụ mua với nhà cung cấp; chờ phê duyệt nhu cầu. |
| Đơn mua hàng | Cam kết/đặt hàng theo quy trình mua | Theo dõi số lượng/giá đặt; có thể tạo cam kết nhưng chưa nhất thiết làm tăng tồn. |
| Phiếu nhận hàng | Ghi nhận hàng thực tế đã nhận | Có thể cập nhật tồn kho và trạng thái nhận; có thể phát sinh bút toán tùy cấu hình. |
| Hóa đơn nhà cung cấp | Ghi nhận yêu cầu thanh toán/nghĩa vụ theo hóa đơn | Có thể cập nhật công nợ và thuế theo chính sách. |
| Phiếu thanh toán | Ghi nhận thanh toán | Tác động tiền và công nợ theo quy trình kế toán. |

Không nên gộp các sự kiện này vào một chứng từ chỉ vì chúng liên quan cùng đơn mua. Nếu đơn mua được coi là đã nhận hàng hoặc đã ghi nhận công nợ khi chưa có sự kiện tương ứng, số liệu kho/kế toán có thể sai.

### 2.2. Khi nào nên tạo loại chứng từ riêng?

Nên cân nhắc loại riêng khi có khác biệt có ý nghĩa về:

- Mục đích hoặc tác động nghiệp vụ.
- Quyền, cấp duyệt hoặc phân tách nhiệm vụ.
- Dãy số, phạm vi pháp nhân hoặc yêu cầu lưu trữ.
- Điều kiện dữ liệu, kiểm soát, báo cáo hoặc tích hợp.
- Cách xử lý hủy, đảo, trả hàng hoặc điều chỉnh.

Không tạo loại chứng từ mới chỉ để có màu sắc, tên gọi hoặc một trường bổ sung nếu cấu hình chuẩn đã hỗ trợ phân loại bằng thuộc tính. Quá nhiều loại chứng từ tương tự sẽ làm phức tạp phân quyền, báo cáo, đào tạo, dãy số và kiểm thử.

## 3. Thiết kế dãy số chứng từ

Dãy số là quy tắc cấp số cho một nhóm chứng từ. Một thiết kế tốt phải giải quyết **tính duy nhất, khả năng đọc, phạm vi, thời điểm cấp số, đồng thời, tính liên tục nếu được yêu cầu và khả năng truy vết**.

### 3.1. Cấu trúc số chứng từ

Một số chứng từ có thể gồm:

- Tiền tố loại chứng từ.
- Mã pháp nhân/chi nhánh/kho nếu cần.
- Năm hoặc kỳ đánh số.
- Số thứ tự tăng.
- Hậu tố hoặc mã phân loại nếu thực sự cần.

Ví dụ minh họa:

| Loại | Mẫu số |
|---|---|
| Đơn mua | PO-HN-2026-000125 |
| Phiếu nhận | GR-HN-2026-000083 |
| Đơn bán | SO-HCM-2026-000341 |
| Phiếu xuất | DN-HCM-2026-000227 |
| Điều chỉnh tồn | IA-HN-2026-000019 |

Đây là **mẫu minh họa nội bộ**, không phải định dạng bắt buộc hoặc định dạng hóa đơn điện tử theo quy định pháp luật. Số chứng từ pháp lý/thuế cần tuân thủ quy định áp dụng tại thời điểm triển khai và được chuyên gia kế toán/pháp chế xác nhận riêng.

### 3.2. Xác định phạm vi duy nhất

Trước khi chọn tiền tố, cần trả lời số phải duy nhất trong phạm vi nào:

- Toàn bộ tenant/hệ thống?
- Theo pháp nhân?
- Theo loại chứng từ?
- Theo chi nhánh?
- Theo năm tài chính/năm dương lịch?
- Theo sổ kế toán hoặc bộ phận phát hành?

Ví dụ, nếu mỗi pháp nhân có dãy riêng, số 000125 có thể xuất hiện ở hai pháp nhân khác nhau mà vẫn hợp lệ nếu khóa duy nhất bao gồm pháp nhân và loại chứng từ. Ngược lại, nếu báo cáo và hệ thống ngoài chỉ lưu số mà không lưu pháp nhân, có thể gây nhầm lẫn. Cần thiết kế phạm vi duy nhất phù hợp cách tra cứu, đối soát và yêu cầu quản lý.

### 3.3. Quy tắc tăng số và reset

Cần quy định:

- Số tăng liên tục theo từng sequence hay theo kỳ?
- Có reset đầu năm, đầu kỳ tài chính hoặc không bao giờ reset?
- Năm hiển thị lấy theo ngày tạo, ngày chứng từ hay ngày phát hành?
- Nếu chứng từ được tạo trước giao thừa nhưng phát hành sau giao thừa thì dùng kỳ nào?
- Khi đổi pháp nhân/chi nhánh trên chứng từ nháp, sequence có đổi không?
- Khi khôi phục backup hoặc chuyển dữ liệu, cách ngăn cấp lại số đã sử dụng là gì?

Không reset dãy số chỉ vì đổi năm nếu chính sách không yêu cầu. Nếu reset theo kỳ, phải xác định **ranh giới kỳ và timezone** để tránh hai tiến trình ở hai múi giờ cấp số không nhất quán.

### 3.4. Tính dễ đọc và giới hạn độ dài

Số chứng từ cần đủ ngắn để nhập, tìm kiếm, in và trao đổi với đối tác. Tiền tố nên có ý nghĩa và ổn định; không đưa quá nhiều thông tin có thể thay đổi như tên người tạo hoặc tên sản phẩm vào số. Tên chi nhánh có thể đổi; nếu cần mã tổ chức, dùng mã ổn định đã được quản trị.

Cần xác nhận giới hạn độ dài ở ERP, API, barcode/QR, báo cáo và hệ thống nhận. Tránh tạo số dài đến mức bị cắt ở hệ thống tích hợp hoặc biểu mẫu.

## 4. Thời điểm cấp số: nháp, gửi duyệt hay phát hành?

Một quyết định quan trọng là **khi nào số chính thức được cấp**. Không có một thời điểm đúng cho mọi loại chứng từ.

| Thời điểm | Ưu điểm | Rủi ro/cần kiểm soát |
|---|---|---|
| Khi tạo bản nháp | Người dùng có số sớm để trao đổi | Nháp bị xóa/bỏ có thể tạo khoảng trống; số có thể bị tiêu thụ bởi giao dịch chưa phát hành. |
| Khi gửi duyệt | Có số ổn định để theo dõi workflow | Bị từ chối/hủy có thể để lại số đã cấp; cần quy tắc lưu dấu vết. |
| Khi duyệt | Chỉ chứng từ đủ điều kiện mới nhận số chính thức | Cần internal ID để theo dõi trước duyệt; thao tác cấp số phải đồng bộ với bước duyệt. |
| Khi xác nhận/phát hành/ghi sổ | Số gắn với sự kiện nghiệp vụ chính thức | Phải bảo đảm cấp số nguyên tử và không tạo tác động lặp khi retry. |

Cần phân biệt **mã tạm/internal ID** và **số chính thức**. Với chứng từ có yêu cầu kiểm soát số phát hành hoặc pháp lý, cấp số ở đúng sự kiện được quy định, theo quy trình đã được chuyên gia có thẩm quyền xác nhận. Không giả định mọi chứng từ đều phải có số chính thức ngay khi lưu nháp.

### 4.1. Khoảng trống số và chứng từ bị hủy

Trong hệ thống thực tế, có thể xuất hiện số bị bỏ trống do:

- Người dùng tạo nháp rồi xóa.
- Giao dịch cấp số thành công nhưng bước lưu chứng từ thất bại.
- Transaction bị rollback sau khi sequence đã tăng.
- Người dùng hủy chứng từ sau khi phát hành.
- Hai tiến trình tranh chấp hoặc hệ thống khởi động lại.
- Chuyển dữ liệu hoặc phục hồi backup làm thay đổi trạng thái sequence.

Không phải mọi sequence kỹ thuật đều bảo đảm không có khoảng trống. Một số cơ chế database cấp số không rollback giá trị đã dùng; vì vậy không nên cam kết “không bao giờ có số thiếu” nếu nền tảng không hỗ trợ và không có thiết kế phù hợp.

**Không tự tái sử dụng số đã phát hành hoặc đã được ghi nhận chính thức.** Với số đã cấp nhưng chứng từ bị hủy/từ chối, lưu trạng thái, lý do và tham chiếu audit theo chính sách. Nếu có yêu cầu đánh số liên tục theo quy định, phải dùng cơ chế và quy trình đã được phê duyệt cho đúng loại chứng từ; không tự sửa sequence để lấp khoảng trống.

### 4.2. Dãy số pháp lý và số nội bộ

Một số tài liệu có thể chịu quy tắc phát hành, ký hiệu, mẫu số, thời điểm cấp và lưu trữ theo pháp luật. Dãy số đơn mua hoặc phiếu kho nội bộ không tự động là số hóa đơn pháp lý. Nếu ERP kết nối dịch vụ hóa đơn điện tử, phải phân biệt:

- Mã chứng từ nội bộ của ERP.
- Số/serial do quy trình phát hành hóa đơn quản lý.
- Mã giao dịch hoặc mã tra cứu do nhà cung cấp dịch vụ trả về.
- Trạng thái gửi, ký, cấp mã, phát hành, thay thế hoặc điều chỉnh theo cơ chế áp dụng.

Các chi tiết pháp lý thay đổi theo loại chứng từ và quy định hiện hành. Phạm vi này cần được kế toán/pháp chế xác nhận trước khi cấu hình production.

## 5. Cấp số an toàn khi nhiều người dùng đồng thời

ERP thường có nhiều người tạo chứng từ cùng lúc, nhiều chi nhánh và cả API/job nền. Dãy số phải tránh cấp trùng khi hai giao dịch diễn ra đồng thời.

### 5.1. Nguyên tắc kỹ thuật

Một thiết kế cấp số cần:

- Có **nguồn cấp số tập trung hoặc cơ chế phân vùng được kiểm soát**.
- Thao tác cấp số có tính nguyên tử/đồng bộ phù hợp với database và nền tảng.
- Có ràng buộc unique ở phạm vi được xác định, không chỉ kiểm tra bằng giao diện.
- Xử lý retry/idempotency để một yêu cầu tạo chứng từ lặp không nhận số mới và tạo hai bản ghi ngoài ý muốn.
- Có quy tắc khi nhiều node/worker/chi nhánh cùng yêu cầu số.
- Có cơ chế audit ai/luồng nào lấy số, lúc nào, cho chứng từ nào.
- Có kiểm tra sau restore/migration để sequence không lùi về giá trị đã sử dụng.

**Không tự viết cơ chế cấp số bằng cách đọc số lớn nhất hiện tại rồi cộng một** nếu không có khóa hoặc transaction bảo vệ. Hai tiến trình có thể cùng đọc một số lớn nhất và cùng tạo số kế tiếp, gây trùng. Cần sử dụng sequence/numbering service hoặc cơ chế được sản phẩm hỗ trợ, kèm unique constraint và xử lý xung đột.

### 5.2. Ví dụ race condition

Giả sử số cuối cùng hiện tại là 000125:

1. Người A đọc số lớn nhất: 000125.
2. Người B gần như đồng thời cũng đọc 000125.
3. Cả hai cùng tính số tiếp theo là 000126.
4. Nếu không có kiểm soát nguyên tử và ràng buộc duy nhất, hai chứng từ có thể cùng mang số 000126.

Kết quả cần đạt là chỉ một yêu cầu được nhận 000126; yêu cầu còn lại được cấp số kế tiếp hoặc được retry theo cơ chế an toàn, không tạo chứng từ trùng.

### 5.3. Đánh số phân vùng theo chi nhánh

Nếu mỗi chi nhánh có sequence riêng, cần bảo đảm mã chi nhánh là một phần của phạm vi duy nhất và không bị thay đổi tùy tiện. Nếu cấp số offline khi mất kết nối, phải có **block/range được phân bổ trước**, owner và cách đồng bộ, tránh hai thiết bị cùng dùng một dải. Sau khi đồng bộ lại, phải đối soát số đã cấp, số đã sử dụng và số còn giữ.

Phân vùng giúp giảm phụ thuộc dịch vụ cấp số tập trung nhưng làm phức tạp quản trị, báo cáo và xử lý khi chi nhánh đổi mã hoặc hợp nhất. Chỉ chọn khi có nhu cầu vận hành rõ.

## 6. Quy tắc trạng thái chứng từ

Trạng thái thể hiện vị trí của chứng từ trong vòng đời nghiệp vụ. Nó quyết định người dùng được phép làm gì tiếp theo, tác động dữ liệu nào đã xảy ra và điều kiện nào phải được đáp ứng.

Một vòng đời đơn mua minh họa:

| Trạng thái | Ý nghĩa | Hành động thường được phép |
|---|---|---|
| Nháp | Người tạo đang chuẩn bị dữ liệu | Sửa/xóa trong phạm vi quyền; chưa phát hành. |
| Chờ duyệt | Đã gửi và đang chờ người có thẩm quyền | Người tạo có thể xem; người duyệt được duyệt/từ chối/trả lại. |
| Bị trả lại | Cần người tạo bổ sung hoặc sửa | Sửa trường được phép, gửi lại và lưu lịch sử. |
| Bị từ chối | Yêu cầu không được chấp nhận | Đóng hoặc tạo yêu cầu mới theo chính sách; không tự sửa thành đã duyệt. |
| Đã duyệt | Đạt điều kiện phê duyệt | Có thể xác nhận/phát hành nếu các điều kiện khác đạt. |
| Đã phát hành/xác nhận | Chứng từ có hiệu lực nghiệp vụ | Theo dõi nhận/giao, sửa theo quy trình điều chỉnh; không xóa tùy tiện. |
| Đang thực hiện một phần | Một phần số lượng/giá trị đã được xử lý | Tiếp tục phần còn lại hoặc đóng theo chính sách. |
| Hoàn tất/đã đóng | Nghĩa vụ trong phạm vi chứng từ đã kết thúc | Chỉ xem; thay đổi qua chứng từ điều chỉnh/đảo hợp lệ. |
| Đã hủy | Chứng từ được hủy theo thẩm quyền | Giữ dấu vết, lý do và tham chiếu; không tái sử dụng số đã phát hành nếu chính sách cấm. |

Không phải mọi ERP dùng đúng các tên trạng thái trên. Điều quan trọng là định nghĩa **ý nghĩa và điều kiện chuyển**, không chỉ chọn nhãn hiển thị.

### 6.1. Trạng thái nghiệp vụ và trạng thái kỹ thuật

Một chứng từ có thể có nhiều chiều trạng thái:

- **Workflow status:** nháp, chờ duyệt, đã duyệt, từ chối.
- **Execution status:** chưa xử lý, xử lý một phần, hoàn tất.
- **Posting status:** chưa ghi sổ, đã ghi sổ, đã đảo.
- **Integration status:** chưa gửi, đang gửi, đã nhận, đã xử lý, lỗi, cần đối soát.
- **Document lifecycle status:** mở, đóng, hủy.

Không nên ép tất cả vào một trường status nếu các chiều có thể thay đổi độc lập. Ví dụ, đơn bán đã duyệt nhưng chưa giao; thông điệp gửi WMS có thể lỗi trong khi đơn vẫn ở trạng thái đã duyệt. Một trường duy nhất sẽ khó diễn tả đúng tình trạng.

## 7. Mô hình hóa state machine và chuyển trạng thái

Có thể mô hình hóa vòng đời chứng từ bằng **state machine**: tập trạng thái hợp lệ, sự kiện kích hoạt, điều kiện trước, vai trò được phép và tác động sau chuyển.

Một ví dụ đơn mua:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingApproval: Submit
    PendingApproval --> Approved: Approve
    PendingApproval --> Returned: ReturnForCorrection
    PendingApproval --> Rejected: Reject
    Returned --> PendingApproval: Resubmit
    Approved --> Confirmed: Confirm
    Approved --> Cancelled: CancelWithAuthority
    Confirmed --> PartiallyReceived: ReceivePartial
    Confirmed --> FullyReceived: ReceiveComplete
    PartiallyReceived --> PartiallyReceived: ReceiveMore
    PartiallyReceived --> FullyReceived: ReceiveRemainder
    PartiallyReceived --> Closed: CloseRemainderWithApproval
    FullyReceived --> Closed: Close
    Rejected --> [*]
    Cancelled --> [*]
    Closed --> [*]
~~~

Sơ đồ chỉ minh họa logic đơn mua; không áp dụng nguyên xi cho mọi loại chứng từ. Với từng loại, cần thiết kế các chuyển hợp lệ, kể cả trả hàng, sửa, đảo hoặc mở lại nếu nghiệp vụ cho phép.

### 7.1. Định nghĩa một transition

Mỗi chuyển trạng thái nên có:

1. **Transition ID:** mã định danh.
2. **Trạng thái nguồn và đích:** ví dụ Draft → Pending Approval.
3. **Sự kiện:** người dùng gửi duyệt, hệ thống nhận xác nhận, job xử lý.
4. **Điều kiện trước (guard):** trường bắt buộc, số lượng, hạn mức, quyền, kỳ kế toán.
5. **Vai trò:** ai được kích hoạt chuyển.
6. **Tác động:** khóa trường, cấp số, tạo chứng từ liên quan, ghi tồn, hạch toán hoặc gửi API.
7. **Bằng chứng:** người thực hiện, thời điểm, lý do, dữ liệu trước/sau và correlation ID.
8. **Xử lý lỗi:** transaction rollback, retry, trạng thái lỗi hoặc quy trình bù.
9. **Thông báo:** người nhận và nội dung thông báo.
10. **Test:** trường hợp hợp lệ, không hợp lệ, biên, đồng thời và retry.

### 7.2. Điều kiện guard trước khi chuyển

Ví dụ chuyển đơn mua từ Đã duyệt sang Đã xác nhận:

- Có nhà cung cấp còn hiệu lực.
- Có pháp nhân, kho nhận, tiền tệ và ngày giao dự kiến hợp lệ.
- Các dòng hàng có mã và UOM hợp lệ.
- Người thực hiện có quyền xác nhận.
- Đơn chưa bị hủy/đóng và chưa xác nhận trước đó.
- Mọi phê duyệt bắt buộc đã hoàn tất.
- Thay đổi sau duyệt đã được xử lý theo chính sách.

Nếu một điều kiện không đạt, hệ thống cần từ chối chuyển trạng thái, nêu lý do có thể hành động và không tạo tác động phụ như phát hành thông điệp hoặc cập nhật tồn.

## 8. Trạng thái và tác động kho/kế toán

Một sai lầm phổ biến là đồng nhất “đã duyệt” với “đã ghi nhận”. Mỗi trạng thái cần quy định rõ tác động.

| Sự kiện | Tác động có thể có | Điều không nên mặc định |
|---|---|---|
| Tạo đơn mua | Ghi nhận nhu cầu/đặt hàng và cam kết theo dõi | Không tự tăng tồn kho thực tế. |
| Duyệt đơn mua | Cho phép phát hành/đặt hàng | Không đồng nghĩa đã nhận hàng hoặc phát sinh hóa đơn. |
| Xác nhận phiếu nhận | Ghi nhận số lượng thực nhận; cập nhật tồn theo chính sách | Không tự khẳng định hóa đơn đã hợp lệ. |
| Ghi nhận hóa đơn mua | Ghi nhận công nợ/thuế theo quy trình | Không tự làm tăng số lượng hàng đã nhận nếu không có sự kiện nhận. |
| Tạo đơn bán | Ghi nhận nhu cầu khách hàng | Không nhất thiết trừ tồn thực tế. |
| Giữ hàng | Giảm lượng khả dụng theo quy tắc | Không nhất thiết làm giảm on-hand. |
| Xác nhận xuất/giao | Ghi nhận lượng hàng rời kho theo quy trình | Không tự khẳng định hóa đơn đã phát hành. |
| Ghi sổ kế toán | Tạo tác động sổ cái theo bút toán | Không được thực hiện lặp nếu cùng chứng từ retry. |

Tác động thực tế phụ thuộc sản phẩm, module, cấu hình tồn kho/kế toán và chính sách doanh nghiệp. Mỗi transition có tác động phải được xác minh trên đúng phiên bản và quy trình dự kiến triển khai.

## 9. Không xóa chứng từ đã có tác động: hủy, đảo và điều chỉnh

Khi chứng từ còn ở nháp, có thể cho phép xóa theo quyền và chính sách. Khi đã phát hành, ghi sổ, cập nhật tồn hoặc gửi sang hệ thống ngoài, xóa bản ghi có thể làm mất dấu vết và khiến các hệ thống không còn khớp.

Phân biệt:

- **Hủy (Cancel):** ngừng hiệu lực hoặc phần còn lại của chứng từ theo quy tắc; lưu lý do và người có thẩm quyền.
- **Đảo (Reverse):** tạo giao dịch đối ứng để triệt tiêu tác động của giao dịch đã ghi nhận, giữ liên kết với chứng từ gốc.
- **Điều chỉnh (Adjust):** tạo chứng từ bổ sung/thay thế theo quy trình được duyệt.
- **Trả hàng (Return):** ghi nhận sự kiện hàng quay lại hoặc trả nhà cung cấp, có số lượng và tham chiếu nguồn.
- **Đóng (Close):** kết thúc xử lý phần còn lại theo điều kiện, không nhất thiết đồng nghĩa hủy toàn bộ lịch sử.

Ví dụ, phiếu xuất đã trừ tồn và được WMS xác nhận không nên bị xóa trực tiếp chỉ để sửa số lượng. Cần quy trình đảo/điều chỉnh hoặc trả hàng có quyền, tham chiếu và đối soát phù hợp.

## 10. Quan hệ giữa loại chứng từ và dãy số

Một loại chứng từ có thể dùng một dãy số hoặc nhiều dãy theo phạm vi. Một dãy cũng có thể được chia theo pháp nhân/chi nhánh nếu thiết kế hỗ trợ và chính sách yêu cầu.

Ví dụ ma trận cấu hình:

| Document Type | Sequence | Phạm vi duy nhất | Thời điểm cấp số |
|---|---|---|---|
| Purchase Request | PR-SEQ | Toàn hệ thống | Khi gửi duyệt |
| Purchase Order | PO-SEQ | Pháp nhân + năm | Khi phát hành đơn |
| Goods Receipt | GR-SEQ | Pháp nhân + kho + năm | Khi xác nhận nhận hàng |
| Sales Order | SO-SEQ | Pháp nhân + năm | Khi xác nhận đơn |
| Delivery Note | DN-SEQ | Pháp nhân + kho + năm | Khi xác nhận xuất |
| Inventory Adjustment | IA-SEQ | Pháp nhân + năm | Khi duyệt điều chỉnh |
| Journal Entry | JE-SEQ | Pháp nhân + kỳ kế toán | Khi ghi sổ |

Bảng là ví dụ thiết kế. Cần kiểm tra khả năng của ERP và yêu cầu kế toán/pháp lý để chọn phạm vi và thời điểm cấp số. Không nhất thiết tách dãy theo mọi kho nếu việc đó không có giá trị và gây phức tạp báo cáo.

### 10.1. Các quy tắc cần ghi trong đặc tả

- Loại chứng từ nào được gán sequence nào?
- Phạm vi duy nhất gồm những khóa nào?
- Số có reset theo kỳ không; kỳ được xác định bằng ngày nào?
- Số tạm và số chính thức khác nhau ra sao?
- Cấp số ở transition nào?
- Khi transaction lỗi/retry, có cấp số mới không?
- Số đã cấp nhưng chứng từ bị hủy được xử lý thế nào?
- Có cần dãy riêng cho chứng từ đảo/điều chỉnh không?
- API và hệ thống ngoài tham chiếu số nào?
- Sau backup/restore, migration hoặc merge chi nhánh, cách bảo đảm không trùng là gì?

## 11. Kiểm soát quyền và audit cho chứng từ

Cấu hình loại chứng từ và workflow phải gắn với ma trận vai trò:

| Vai trò | Tạo | Sửa nháp | Gửi duyệt | Duyệt | Xác nhận/ghi sổ | Hủy/đảo |
|---|---:|---:|---:|---:|---:|---:|
| Nhân viên mua hàng | Có | Có | Có | Không | Theo phạm vi | Không |
| Trưởng bộ phận | Theo chính sách | Có thể | Có thể | Có trong thẩm quyền | Theo phân quyền | Có thể duyệt yêu cầu hủy |
| Nhân viên kho | Không tạo đơn mua | Không | Không | Không | Xác nhận nhận hàng | Theo quy trình trả/điều chỉnh |
| Kế toán phải trả | Theo chính sách | Chỉnh trường kế toán được phép | Theo quy trình | Duyệt phần được giao | Ghi nhận hóa đơn/thanh toán theo quyền | Theo quy trình kế toán |
| Quản trị ERP | Không mặc nhiên có quyền nghiệp vụ | Cấu hình theo change | Không tự duyệt nghiệp vụ | Không tự duyệt nghiệp vụ | Không mặc nhiên ghi sổ | Hỗ trợ kỹ thuật có audit |

Ma trận là ví dụ, phải điều chỉnh theo cơ cấu doanh nghiệp và SoD. Quyền quản trị kỹ thuật không nên tự động đồng nghĩa với quyền phê duyệt nghiệp vụ hoặc ghi sổ.

Audit log nên ghi tối thiểu:

- Người dùng hoặc service account.
- Thời điểm và timezone.
- Chứng từ, loại, internal ID và số hiển thị.
- Trạng thái trước/sau và transition ID.
- Trường thay đổi, giá trị trước/sau phù hợp chính sách bảo vệ dữ liệu.
- Lý do, người duyệt, tham chiếu change/exception.
- Correlation ID cho giao dịch qua tích hợp.
- Kết quả thành công/thất bại và thông tin lỗi phù hợp.

Không ghi mật khẩu, token, thông tin thanh toán nhạy cảm hoặc dữ liệu không cần thiết vào audit log.

## 12. Tích hợp và chuyển trạng thái bất đồng bộ

Trong ERP nhiều hệ thống, một transition có thể phát sinh sự kiện sang WMS, CRM, ngân hàng hoặc dịch vụ hóa đơn. Gửi thông điệp thành công không đồng nghĩa hệ thống đích đã hoàn thành nghiệp vụ.

Ví dụ, đơn bán chuyển từ Đã duyệt sang Chờ giải phóng kho. ERP gửi sự kiện sang WMS:

1. ERP tạo một sự kiện có mã duy nhất và tham chiếu đơn/dòng.
2. Connector gửi thông điệp theo contract đã duyệt.
3. WMS xác nhận đã nhận kỹ thuật.
4. WMS xử lý và trả trạng thái nghiệp vụ.
5. ERP cập nhật trạng thái tích hợp/thi hành theo kết quả.
6. Nếu timeout hoặc lỗi, giao dịch vào queue/retry; việc gửi lại không tạo đơn hoặc phiếu trùng.
7. Báo cáo đối soát xác định thông điệp chưa xử lý, xử lý trùng hoặc sai trạng thái.

### 12.1. Tách trạng thái gửi và trạng thái nghiệp vụ

| Integration status | Ý nghĩa |
|---|---|
| Chưa gửi | Chưa có thông điệp gửi đi. |
| Đang gửi | Đã đưa vào quá trình gửi hoặc đang chờ xử lý. |
| Đã nhận | Hệ thống đích xác nhận nhận thông điệp; chưa chắc nghiệp vụ đã hoàn tất. |
| Đã xử lý | Hệ thống đích xác nhận kết quả nghiệp vụ theo contract. |
| Lỗi có thể retry | Lỗi tạm thời, có chính sách gửi lại. |
| Lỗi cần xử lý | Dữ liệu/điều kiện không hợp lệ, cần người xử lý. |
| Chưa rõ kết quả | Timeout sau khi gửi; phải truy vấn/đối soát trước khi gửi lại nếu không có idempotency. |

Không dùng một trạng thái “Đã gửi” để kết luận đơn đã xuất kho. Cần xác định sự kiện nào là bằng chứng đủ để chuyển trạng thái nghiệp vụ.

## 13. Ví dụ xuyên suốt: từ yêu cầu mua đến nhận hàng và hóa đơn

**Tình huống giả định:** Công ty An Phú mua hàng từ NCC-01:

- Mặt hàng SP-A: **100 chiếc**, đơn giá **80.000 VND/chiếc**.
- Không xét thuế, chiết khấu hoặc phí.
- Kho WH-01 thực nhận **95 chiếc**; còn **5 chiếc chưa nhận**.
- Nhà cung cấp gửi hóa đơn ghi **100 chiếc**.
- Chính sách giả định yêu cầu kiểm tra hóa đơn với đơn mua và lượng nhận; phần chênh lệch chưa được xử lý không được chuyển sang thanh toán trái quy tắc.
- Nhân viên mua hàng tạo/gửi đơn; Trưởng bộ phận duyệt; kho xác nhận lượng thực nhận; kế toán xử lý hóa đơn.

### 13.1. Loại chứng từ và dãy số

| Chứng từ | Ví dụ số | Thời điểm cấp số minh họa |
|---|---|---|
| Yêu cầu mua | PR-HN-2026-000041 | Khi gửi duyệt |
| Đơn mua | PO-HN-2026-000125 | Khi phát hành sau duyệt |
| Phiếu nhận | GR-HN-2026-000083 | Khi xác nhận nhận thực tế |
| Hóa đơn mua nội bộ | PI-HN-2026-000057 | Theo quy trình ghi nhận hóa đơn |
| Đề nghị xử lý chênh lệch | EX-HN-2026-000009 | Khi tạo ngoại lệ |

Các số chỉ minh họa; hóa đơn pháp lý có thể theo cơ chế đánh số riêng của doanh nghiệp/dịch vụ phát hành. Internal ID của từng chứng từ vẫn được dùng để liên kết bản ghi.

### 13.2. Trạng thái và tác động

| Bước | Loại chứng từ | Chuyển trạng thái | Kết quả nghiệp vụ |
|---|---|---|---|
| 1 | Yêu cầu mua | Nháp → Chờ duyệt → Đã duyệt | Nhu cầu được chấp thuận. |
| 2 | Đơn mua | Nháp → Chờ duyệt → Đã duyệt → Đã phát hành | Ghi nhận đặt 100 chiếc; chưa tăng tồn thực tế. |
| 3 | Phiếu nhận | Nháp → Đã xác nhận | Ghi nhận nhận 95 chiếc vào WH-01; còn 5 chưa nhận. |
| 4 | Hóa đơn mua | Nháp → Chờ đối chiếu | Hóa đơn ghi 100; hệ thống so với 95 đã nhận. |
| 5 | Ngoại lệ | Mở → Chờ xử lý | Chênh lệch 5 chiếc được giao owner; chưa giải phóng thanh toán trái chính sách. |
| 6 | Xử lý | Được duyệt/điều chỉnh theo phương án | Cập nhật trạng thái, chứng từ liên quan và audit. |

### 13.3. Phép tính đối chiếu

\[
V_{\text{đơn mua}}=100\times80.000=8.000.000\ \text{VND}
\]

\[
V_{\text{đã nhận}}=95\times80.000=7.600.000\ \text{VND}
\]

\[
\Delta Q=100-95=5\ \text{chiếc}
\]

\[
\Delta V=5\times80.000=400.000\ \text{VND}
\]

Giá trị là tham chiếu thương mại trước thuế/phí, không mặc định là số công nợ cuối cùng. Kết quả xử lý phụ thuộc chứng từ điều chỉnh, điều khoản giao hàng và chính sách kế toán được phê duyệt.

### 13.4. Điều kiện kiểm soát

- Người tạo không tự duyệt yêu cầu/đơn nếu SoD cấm.
- Đơn chỉ phát hành khi đủ dữ liệu và phê duyệt.
- Phiếu nhận ghi đúng lượng thực tế, không tự nhận đủ 100.
- Hóa đơn 100 được đối chiếu với lượng nhận 95.
- Ngoại lệ có owner, lý do, thời hạn và người có thẩm quyền.
- Sửa số lượng/giá/nhà cung cấp sau duyệt kích hoạt kiểm tra lại theo chính sách.
- Hủy/đảo chứng từ đã tác động kho/kế toán phải có liên kết và đối soát.
- Các số đã cấp được lưu vết; không tái sử dụng tùy tiện.

## 14. Tiêu chí chấp nhận cho cấu hình loại chứng từ, dãy số và trạng thái

Mỗi cấu hình cần có yêu cầu ID, tiêu chí, test ID và bằng chứng.

| Mã | Tiêu chí chấp nhận | Cách kiểm tra |
|---|---|---|
| AC-DOC-01 | Mỗi loại chứng từ có mục đích, owner, phạm vi, dữ liệu bắt buộc và tác động nghiệp vụ được phê duyệt. | Rà catalog và thử giao dịch đại diện. |
| AC-DOC-02 | Chứng từ mua, nhận, hóa đơn và thanh toán có loại riêng hoặc phân biệt rõ theo mô hình sản phẩm đã duyệt. | Kiểm tra luồng đầu-cuối và báo cáo. |
| AC-SEQ-01 | Số được cấp duy nhất trong phạm vi đã định nghĩa khi nhiều người dùng tạo đồng thời. | Chạy kiểm thử đồng thời, kiểm tra unique và không trùng. |
| AC-SEQ-02 | Số chính thức được cấp tại đúng transition theo chính sách. | Thử tạo nháp, gửi duyệt, từ chối và phát hành. |
| AC-SEQ-03 | Số đã phát hành bị hủy vẫn lưu dấu vết và không bị tái sử dụng trái chính sách. | Hủy chứng từ test và thử cấp số tiếp theo. |
| AC-SEQ-04 | Reset kỳ/năm dùng đúng timezone và quy tắc ngày nghiệp vụ. | Thử sát ranh giới kỳ và kiểm tra hai tiến trình đồng thời. |
| AC-STATE-01 | Chỉ transition được định nghĩa mới có thể chuyển trạng thái. | Thử gọi hành động hợp lệ và hành động bị cấm. |
| AC-STATE-02 | Guard kiểm tra dữ liệu, quyền và phê duyệt trước khi có tác động kho/kế toán. | Dùng dữ liệu thiếu/sai và tài khoản không đủ quyền. |
| AC-STATE-03 | Chứng từ đã ghi sổ không thể bị xóa trực tiếp; đảo/điều chỉnh có tham chiếu và audit. | Thử xóa, hủy và đảo trên giao dịch test. |
| AC-INT-01 | Retry thông điệp không tạo giao dịch đích trùng; trạng thái nhận và xử lý được phân biệt. | Mô phỏng timeout, gửi lại và đối soát hai phía. |
| AC-AUD-01 | Mọi cấp số, duyệt, từ chối, xác nhận, hủy và đảo nhạy cảm có dấu vết theo yêu cầu. | Truy vấn audit và so với hành động test. |

### 14.1. Test case quan trọng

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| TC-SEQ-01 | 50 người dùng đồng thời phát hành chứng từ cùng loại/phạm vi | Không có số trùng; mỗi chứng từ có một số duy nhất. |
| TC-SEQ-02 | Tạo nháp rồi bỏ, sau đó phát hành chứng từ mới | Xử lý số theo chính sách; không tái sử dụng số đã phát hành. |
| TC-SEQ-03 | Cấp số sát thời điểm chuyển năm/kỳ | Số thuộc đúng kỳ theo ngày nghiệp vụ/timezone đã định nghĩa. |
| TC-STATE-01 | Nhân viên mua hàng tự duyệt đơn | Bị từ chối theo SoD; trạng thái và audit đúng. |
| TC-STATE-02 | Đơn thiếu nhà cung cấp hoặc dòng hàng không hợp lệ được gửi duyệt | Không chuyển trạng thái; nêu lỗi và không phát sinh tác động phụ. |
| TC-STATE-03 | Phiếu nhận 95 chiếc cho đơn 100 | Ghi nhận 95, còn 5; không tự hoàn tất nhận đủ. |
| TC-STATE-04 | Xóa chứng từ đã ghi sổ | Bị từ chối; phải dùng quy trình đảo/điều chỉnh. |
| TC-INT-01 | Gửi thông điệp, timeout sau khi đích đã ghi nhận rồi retry | Không tạo chứng từ đích trùng; truy vết được kết quả. |
| TC-AUD-01 | Duyệt, từ chối, hủy và điều chỉnh chứng từ | Log có người, thời điểm, lý do, transition và tham chiếu. |

Test cần chạy trên phiên bản, module, cấu hình và quyền đại diện cho môi trường dự kiến triển khai. Các test sequence concurrency hoặc failover phải được thực hiện trong môi trường được phép, có giới hạn tải và dữ liệu thử.

## 15. Quản trị thay đổi và vận hành dãy số/trạng thái

Sau go-live, dãy số và workflow có thể thay đổi khi thêm pháp nhân, chi nhánh, kho, loại chứng từ hoặc chính sách. Mọi thay đổi cần:

1. Có yêu cầu và lý do nghiệp vụ.
2. Xác định phạm vi sequence/type/transition bị ảnh hưởng.
3. Kiểm tra số đã cấp và chứng từ đang mở.
4. Đánh giá tác động báo cáo, tích hợp, biểu mẫu, API và đối soát.
5. Có người duyệt nghiệp vụ, kế toán, IT/bảo mật theo phạm vi.
6. Thử ở môi trường phù hợp với dữ liệu và role đại diện.
7. Lên kế hoạch chuyển đổi sequence mà không tạo trùng hoặc mất liên tục ngoài chính sách.
8. Lưu baseline, thời điểm hiệu lực và audit.
9. Theo dõi giao dịch đầu tiên sau thay đổi.

### 15.1. Khi thêm chi nhánh hoặc pháp nhân

Không chỉ thêm tiền tố vào số. Cần kiểm tra:

- Phạm vi duy nhất của sequence mới.
- Pháp nhân sở hữu chứng từ và dữ liệu liên quan.
- Quyền người dùng và người duyệt.
- Kỳ kế toán, timezone, tiền tệ và quy tắc đánh số.
- Tích hợp có nhận mã pháp nhân/chi nhánh không.
- Báo cáo tổng hợp có phân biệt đơn vị không.
- Chứng từ đang mở có được chuyển hoặc giữ ở đơn vị cũ?
- Các sequence hiện tại có nguy cơ trùng sau khi hợp nhất không?

### 15.2. Kiểm tra sau backup/restore và migration

Sau khi phục hồi môi trường hoặc chuyển dữ liệu:

- Đối soát số lớn nhất đã phát hành theo từng phạm vi sequence.
- Kiểm tra counter/sequence nội bộ không lùi về số đã sử dụng.
- Xác minh số chứng từ, internal ID và quan hệ tham chiếu.
- Kiểm tra chứng từ bị hủy/đảo và trạng thái audit.
- Chạy thử cấp số đồng thời trong môi trường kiểm chứng.
- Đối soát giao dịch tích hợp để tránh gửi lại chứng từ đã được xử lý.

Nếu backup được phục hồi về một thời điểm cũ hơn thời điểm cấp số cuối, cần xử lý các giao dịch phát sinh sau backup theo kế hoạch recovery và đối soát; không đơn giản đặt sequence về giá trị thấp hơn.

## 16. Các lỗi thường gặp

**Lỗi 1: Dùng một dãy số cho nhiều loại chứng từ không cùng ý nghĩa.**  
Khó tra cứu, khó phân quyền và dễ nhầm trạng thái. Phân loại theo mục đích và phạm vi nghiệp vụ.

**Lỗi 2: Coi số chứng từ là internal ID.**  
Số hiển thị có thể thay đổi theo quy tắc và không luôn duy nhất toàn hệ thống. Dùng định danh kỹ thuật ổn định để liên kết.

**Lỗi 3: Cấp số khi lưu nháp cho mọi chứng từ.**  
Tạo nhiều khoảng trống và khó kiểm soát số phát hành. Chọn thời điểm cấp theo bản chất chứng từ và yêu cầu áp dụng.

**Lỗi 4: Dùng MAX(number)+1 mà không khóa.**  
Hai người dùng có thể lấy cùng số. Dùng cơ chế sequence nguyên tử, ràng buộc unique và xử lý retry.

**Lỗi 5: Tái sử dụng số chứng từ đã hủy.**  
Có thể phá dấu vết audit hoặc vi phạm quy tắc đánh số áp dụng. Lưu số và trạng thái hủy theo chính sách.

**Lỗi 6: Dùng một trường status cho mọi trạng thái kỹ thuật/nghiệp vụ.**  
Không phân biệt đã duyệt, đã gửi WMS, đã xử lý ở đích, đã ghi sổ. Tách chiều trạng thái khi cần.

**Lỗi 7: Cho phép chuyển thẳng từ nháp sang đã ghi sổ.**  
Bỏ qua điều kiện dữ liệu, phê duyệt hoặc xác nhận. Định nghĩa state machine và guard.

**Lỗi 8: Xóa chứng từ đã tác động kho/kế toán.**  
Mất lịch sử và làm lệch hệ thống liên quan. Dùng hủy, đảo hoặc điều chỉnh có tham chiếu.

**Lỗi 9: Không kiểm tra thay đổi sau duyệt.**  
Đơn đã được duyệt có thể bị sửa giá trị hoặc nhà cung cấp mà không duyệt lại. Định nghĩa trường nhạy cảm và transition quay lại.

**Lỗi 10: Không kiểm tra sequence sau restore/migration.**  
Có thể cấp trùng số đã dùng. Đối soát counter và số lớn nhất trước khi mở giao dịch.

## 17. Bài tập thực hành: xác định dãy số và chuyển trạng thái cho đơn mua

### Đề bài

Doanh nghiệp giả định có hai chi nhánh HN và HCM, dùng cùng một ERP. Chính sách yêu cầu:

- Đơn mua của mỗi chi nhánh có dãy số riêng theo năm.
- Số đơn mua chính thức được cấp khi đơn được phát hành sau khi duyệt.
- Người tạo đơn không được tự duyệt.
- Đơn trên **50.000.000 VND** phải có Trưởng bộ phận duyệt.
- Đơn đã phát hành không được xóa trực tiếp; hủy phải có lý do và người có thẩm quyền.
- Hệ thống có 20 người dùng có thể phát hành đơn đồng thời.
- Không xét thuế và phí.

Một đơn mua có dữ liệu: **75.000.000 VND**, chi nhánh HN, được tạo bởi nhân viên mua hàng A. Người dùng A thử tự duyệt; sau đó Trưởng bộ phận B duyệt hợp lệ. Hệ thống phát hành đơn. Nhà cung cấp yêu cầu hủy sau khi đơn đã phát hành nhưng chưa nhận hàng.

**Yêu cầu:**

1. Đề xuất mẫu số và phạm vi duy nhất cho hai chi nhánh.
2. Xác định thời điểm cấp số và xử lý khi đơn bị từ chối/hủy.
3. Mô tả các trạng thái và transition hợp lệ.
4. Nêu ít nhất bốn guard/kiểm soát trước khi phát hành.
5. Đề xuất tối thiểu bốn test case gồm concurrency, SoD, ngưỡng và hủy.
6. Nêu cách kiểm tra sequence sau restore.

### Tự đối chiếu

Một thiết kế tham khảo:

- Dãy HN: PO-HN-2026-000001, PO-HN-2026-000002...
- Dãy HCM: PO-HCM-2026-000001, PO-HCM-2026-000002...
- Phạm vi duy nhất: loại chứng từ + chi nhánh + năm; nếu hệ thống quản lý nhiều pháp nhân, cần thêm pháp nhân vào phạm vi.
- Số chính thức được cấp khi phát hành sau duyệt. Bản nháp dùng internal ID hoặc mã tạm.
- Người A tự duyệt bị từ chối. Người B có thẩm quyền duyệt; hệ thống lưu lịch sử.
- Sau khi phát hành, yêu cầu hủy chuyển sang luồng hủy có thẩm quyền, lưu lý do, người duyệt và tham chiếu. Không xóa bản ghi hoặc tái sử dụng số đã phát hành.

State flow gợi ý:

Nháp → Chờ duyệt → Đã duyệt → Đã phát hành → Yêu cầu hủy → Đã hủy theo thẩm quyền.

Nếu người duyệt từ chối: Chờ duyệt → Bị từ chối. Nếu cần sửa: Chờ duyệt → Trả lại → Chờ duyệt sau khi gửi lại.

Guard trước phát hành:

- Đơn có nhà cung cấp, pháp nhân, chi nhánh, tiền tệ và dòng hàng hợp lệ.
- Giá trị 75 triệu lớn hơn ngưỡng 50 triệu nên phải có duyệt của Trưởng bộ phận.
- Người duyệt không phải người tạo theo SoD.
- Đơn chưa phát hành/hủy và chưa có số chính thức.
- Các thay đổi sau duyệt không làm mất hiệu lực phê duyệt.
- Sequence thuộc đúng chi nhánh/năm và không trùng.

Test case:

| Test ID | Hành động | Kết quả mong đợi |
|---|---|---|
| TC-01 | A tạo đơn 75 triệu và thử tự duyệt | Bị từ chối; đơn vẫn chờ duyệt; audit ghi hành động bị từ chối. |
| TC-02 | B duyệt đơn 75 triệu và phát hành | Đơn được phát hành, có số HN đúng năm và không trùng. |
| TC-03 | 20 người dùng đồng thời phát hành đơn HN | Mỗi đơn có số duy nhất, không có bản ghi trùng. |
| TC-04 | Yêu cầu hủy đơn đã phát hành | Không xóa trực tiếp; đi qua luồng hủy có lý do và thẩm quyền. Số đã cấp được giữ dấu vết. |
| TC-05 | Phát hành đơn tại HCM | Dùng sequence HCM riêng theo phạm vi đã thiết kế. |
| TC-06 | Restore backup có trước một số giao dịch mới | Đối soát giao dịch sau backup, số đã sử dụng và counter trước khi mở cấp số; không cấp lại số đã phát hành. |

Sau restore, so sánh sequence counter với danh sách số chứng từ thực tế và các giao dịch phát sinh trong khoảng backup đến sự cố; xác định nguồn dữ liệu cần phục hồi/đối soát, khóa phát hành trong khi kiểm tra và chỉ mở lại khi chủ hệ thống xác nhận không có nguy cơ trùng.

## 18. Checklist nghiệm thu cấu hình chứng từ

1. **Catalog:** mỗi loại chứng từ có mục đích, owner, phạm vi, dữ liệu và tác động rõ ràng?
2. **Phân biệt:** internal ID, số hiển thị, mã tích hợp và số pháp lý có được tách đúng?
3. **Sequence scope:** phạm vi duy nhất theo hệ thống/pháp nhân/chi nhánh/loại/năm đã được duyệt?
4. **Format:** tiền tố, chiều dài, năm, kỳ, timezone và quy tắc reset có rõ?
5. **Allocation timing:** số tạm và số chính thức; thời điểm cấp; xử lý nháp/từ chối/hủy có rõ?
6. **Concurrency:** nhiều người dùng, API và worker có thể cấp số đồng thời mà không trùng?
7. **Gap/void:** số đã cấp nhưng bị hủy/lỗi được lưu vết và xử lý theo chính sách?
8. **State machine:** trạng thái, transition hợp lệ, guard và tác động đã được mô tả?
9. **Permissions:** người tạo, người duyệt, người ghi sổ, người hủy/đảo và admin có được phân quyền đúng?
10. **Business effects:** thời điểm tác động tồn kho, công nợ, sổ cái và tích hợp có rõ?
11. **Audit:** ai, lúc nào, trạng thái trước/sau, lý do và tham chiếu có được lưu?
12. **Integration:** gửi/nhận/đã xử lý, retry, idempotency và đối soát có được kiểm thử?
13. **Migration/restore:** sequence không lùi, không cấp trùng và quan hệ chứng từ được bảo toàn?
14. **Testing:** có test đúng/sai, ngưỡng biên, SoD, concurrency, retry, hủy/đảo và kỳ mới?
15. **Approval:** chủ quy trình, kế toán, IT/bảo mật và người có thẩm quyền đã ký đúng phần trách nhiệm?
16. **Operations:** có runbook xử lý sequence lỗi, chứng từ treo, hủy/đảo và đối soát sau sự cố?

## Ghi nhớ

**Loại chứng từ** xác định nghiệp vụ và quy tắc xử lý; **dãy số** cung cấp số tham chiếu duy nhất trong phạm vi được định nghĩa; **trạng thái** xác định chứng từ được phép làm gì và tác động nào đã xảy ra. Thiết kế tốt phải tách internal ID khỏi số hiển thị, chọn thời điểm cấp số phù hợp, xử lý đồng thời và số bị hủy có audit, đồng thời mô hình hóa transition với guard, vai trò và tác động rõ ràng. Trong ERP, cấu hình chứng từ cần được kiểm thử xuyên suốt mua hàng, kho, bán hàng, kế toán và tích hợp; sau migration/restore phải đối soát sequence trước khi mở giao dịch. Chỉ nghiệm thu khi **số không trùng, trạng thái đúng, quyền đúng, tác động nghiệp vụ đúng và có thể truy vết**.
