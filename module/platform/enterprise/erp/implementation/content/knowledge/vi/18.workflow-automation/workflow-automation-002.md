# Cấu hình nhánh duyệt, trả về và duyệt lại khi trường trọng yếu của chứng từ bị thay đổi

## 1. Mục tiêu kiểm soát của workflow ERP

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Workflow tự động hóa là một phần của thiết kế vận hành: hệ thống chuyển chứng từ đến đúng người, áp dụng đúng nhánh phê duyệt, ghi nhận quyết định và bảo đảm chứng từ đã duyệt không bị thay đổi nội dung trọng yếu mà không được kiểm soát.

**Nhánh duyệt (approval branch)** là đường đi được chọn theo điều kiện của chứng từ, người tạo, tổ chức, loại giao dịch hoặc dữ liệu liên quan. **Trả về (return)** là thao tác chuyển chứng từ về người tạo hoặc một bước trước đó để bổ sung/sửa thông tin. **Duyệt lại (reapproval)** là yêu cầu thực hiện lại một phần hoặc toàn bộ quá trình phê duyệt khi nội dung đã thay đổi làm cho quyết định trước không còn phù hợp.

Một workflow tốt cần trả lời được:

- Chứng từ nào phải duyệt, ai là người có thẩm quyền và theo thứ tự nào?
- Điều kiện nào chọn nhánh duyệt, nhánh song song hay tuần tự?
- Người duyệt có thể trả về cho ai, với lý do và yêu cầu bổ sung gì?
- Khi chứng từ được sửa, hệ thống xác định thay đổi nào là trọng yếu bằng cách nào?
- Phê duyệt nào còn hiệu lực, phê duyệt nào phải làm lại và nhánh mới được tính ra sao?
- Làm thế nào để ngăn chứng từ thay đổi sau duyệt đi tiếp sang đặt hàng, xuất kho, thanh toán hoặc ghi sổ?

Nếu chỉ cấu hình luồng duyệt ban đầu mà không xử lý việc sửa chứng từ, hệ thống có thể giữ chữ ký trên một phiên bản cũ trong khi người dùng thực hiện một phiên bản mới. Đây là rủi ro kiểm soát nghiêm trọng: giá trị, nhà cung cấp, tài khoản nhận tiền, pháp nhân hoặc điều kiện giao dịch có thể đã đổi nhưng người có thẩm quyền chưa từng xem nội dung mới.

**Nguyên tắc:** Mỗi quyết định phê duyệt phải gắn với một phiên bản và phạm vi dữ liệu xác định. Khi trường trọng yếu thay đổi, workflow phải đánh giá lại nhánh và hiệu lực của các phê duyệt trước khi cho phép chứng từ tiếp tục.

## 2. Phân biệt nhánh duyệt, trả về, từ chối và duyệt lại

Các trạng thái và thao tác này có mục đích khác nhau; nếu đặt tên hoặc cấu hình lẫn lộn, người dùng khó hiểu chứng từ đang ở đâu và hệ thống không thể kiểm soát chính xác.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Nhánh duyệt** | Chọn người hoặc chuỗi người duyệt dựa trên điều kiện. | Đơn mua dưới ngưỡng chỉ cần quản lý bộ phận; đơn vượt ngưỡng cần thêm kiểm soát tài chính. |
| **Duyệt tuần tự** | Người duyệt sau chỉ nhận việc khi người trước đã chấp thuận. | Trưởng bộ phận duyệt trước, sau đó kế toán kiểm soát ngân sách. |
| **Duyệt song song** | Nhiều vai trò cùng rà soát một phiên bản; điều kiện hoàn tất được xác định trước. | IT security và chủ dữ liệu cùng rà soát yêu cầu cấp quyền đặc biệt. |
| **Trả về (return)** | Gửi lại chứng từ để sửa hoặc bổ sung, có thể tiếp tục cùng quy trình sau khi nộp lại. | Quản lý trả đề nghị mua hàng vì thiếu báo giá. |
| **Từ chối (reject)** | Kết thúc yêu cầu hiện tại vì không chấp thuận. | Đề nghị mua hàng không có nhu cầu hoặc không có ngân sách. |
| **Yêu cầu làm rõ** | Tạm dừng quyết định để hỏi thêm thông tin; có thể không cần sửa dữ liệu chứng từ. | Người duyệt yêu cầu giải thích lý do chọn nhà cung cấp. |
| **Duyệt lại (reapproval)** | Yêu cầu xác nhận lại do phiên bản hoặc trường dữ liệu ảnh hưởng quyết định đã đổi. | Giá trị đơn mua tăng vượt ngưỡng sau khi quản lý đã duyệt. |
| **Thu hồi/hủy (withdraw/cancel)** | Người có quyền rút hoặc hủy chứng từ theo điều kiện; không đồng nghĩa với trả về. | Người yêu cầu hủy đề nghị trước khi phát hành đơn mua. |

**Return không phải Reject.** Trả về thường cho phép sửa và gửi lại; từ chối thường kết thúc phiên xử lý. Quy tắc có thể khác theo loại chứng từ, nhưng phải được mô tả rõ trong thiết kế và hướng dẫn người dùng.

**Reapproval không phải chạy lại toàn bộ workflow một cách máy móc.** Hệ thống cần xác định trường thay đổi ảnh hưởng đến bước nào, phê duyệt nào phụ thuộc vào nội dung đó và chính sách có cho phép giữ lại quyết định độc lập hay không.

## 3. Thiết kế vòng đời chứng từ và trạng thái workflow

Trước khi cấu hình điều kiện, phải định nghĩa vòng đời chứng từ. Mỗi trạng thái cần có ý nghĩa, người được thao tác, điều kiện vào/ra và hành động hệ thống.

### 3.1. Bộ trạng thái tham khảo

| Trạng thái | Ý nghĩa | Hành động thường được phép |
|---|---|---|
| **Draft** | Người tạo đang soạn, chưa gửi duyệt. | Tạo, sửa, lưu và xóa theo quyền. |
| **Submitted** | Đã gửi, đang chờ hệ thống phân tuyến hoặc kiểm tra điều kiện. | Xem, rút lại nếu chính sách cho phép. |
| **In Approval** | Đang ở một hoặc nhiều bước duyệt. | Người được giao duyệt, yêu cầu làm rõ hoặc trả về. |
| **Returned** | Được trả về để sửa/bổ sung. | Người tạo sửa trường được phép và gửi lại. |
| **Resubmitted** | Phiên bản mới đã gửi lại; hệ thống đánh giá lại nhánh. | Chờ phân tuyến và phê duyệt theo chính sách. |
| **Approved** | Phiên bản hiện tại đã đạt tất cả điều kiện phê duyệt. | Chuyển sang bước nghiệp vụ tiếp theo; hạn chế sửa nội dung. |
| **Rejected** | Yêu cầu bị từ chối theo quyết định có lý do. | Đóng, hoặc tạo chứng từ mới nếu chính sách cho phép. |
| **Cancelled/Withdrawn** | Chứng từ bị hủy hoặc rút hợp lệ. | Đóng luồng, ghi lý do và người thực hiện. |
| **Superseded** | Phiên bản cũ được thay thế bởi phiên bản mới. | Chỉ xem lịch sử, không tiếp tục xử lý. |
| **Completed/Posted** | Đã hoàn tất nghiệp vụ hoặc ghi sổ. | Chỉ điều chỉnh qua quy trình chứng từ điều chỉnh phù hợp. |

Tên trạng thái thực tế phụ thuộc nền tảng ERP và workflow engine. Có thể dùng ít trạng thái hơn, nhưng không được để trạng thái “đang duyệt” bao trùm cả trường hợp trả về, chờ bổ sung, bị từ chối và đã duyệt.

### 3.2. Luồng cơ bản

~~~~mermaid
flowchart TD
    A[Draft] --> B[Submit]
    B --> C[Validate và xác định nhánh]
    C --> D[In Approval]
    D --> E{Quyết định}
    E -- Approve --> F{Còn bước duyệt?}
    F -- Có --> D
    F -- Không --> G[Approved]
    E -- Return --> H[Returned]
    H --> I[Người tạo sửa và resubmit]
    I --> C
    E -- Reject --> J[Rejected]
    G --> K[Thực hiện nghiệp vụ tiếp theo]
~~~~

Khi chứng từ đã Approved mà trường trọng yếu bị sửa, cần một luồng kiểm soát bổ sung: khóa hành động tiếp theo, tạo phiên bản mới hoặc đưa chứng từ về trạng thái cần duyệt lại, tính lại nhánh, rồi chỉ mở khóa khi phiên bản mới được duyệt.

### 3.3. Trạng thái chứng từ và trạng thái từng bước

Một chứng từ có thể đang ở trạng thái In Approval trong khi bước của trưởng bộ phận là Approved và bước tài chính là Pending. Cần theo dõi cả:

- **Trạng thái tổng thể:** Draft, In Approval, Returned, Approved, Rejected...
- **Trạng thái từng bước:** Pending, Approved, Returned, Rejected, Skipped, Invalidated hoặc Cancelled.
- **Phiên bản chứng từ:** phiên bản nội dung mà người duyệt đã xem.
- **Trạng thái hiệu lực phê duyệt:** quyết định còn hiệu lực, bị vô hiệu do thay đổi hay được giữ lại theo chính sách.

Không nên chỉ ghi một trường “approved = true” trên chứng từ. Trạng thái đó không thể thể hiện ai đã duyệt phiên bản nào, duyệt trong phạm vi nào và quyết định có còn hiệu lực sau thay đổi hay không.

## 4. Xác định trường trọng yếu và mức độ ảnh hưởng

**Trường trọng yếu (critical field)** là trường mà thay đổi có thể ảnh hưởng đến quyết định phê duyệt, rủi ro, nghĩa vụ pháp lý, ngân sách, quyền, đối tượng giao dịch, kế toán hoặc khả năng thực hiện chứng từ. Danh sách phải được định nghĩa theo loại chứng từ và chính sách của doanh nghiệp; không có một danh sách duy nhất áp dụng cho mọi ERP.

### 4.1. Nhóm trường cần xem xét

| Nhóm trường | Ví dụ | Tác động có thể có |
|---|---|---|
| **Định danh tổ chức** | Pháp nhân, company code, đơn vị mua, nhà máy, kho, cost center, profit center. | Thay đổi chủ thể chịu trách nhiệm, ngân sách, sổ sách hoặc phạm vi quyền. |
| **Đối tác giao dịch** | Nhà cung cấp, khách hàng, người thụ hưởng, tài khoản ngân hàng. | Thay đổi đối tượng nhận tiền/giao hàng, rủi ro gian lận và kiểm tra tuân thủ. |
| **Giá trị và tiền tệ** | Tổng tiền, đơn giá, số lượng, chiết khấu, thuế, phí, tiền tệ. | Có thể vượt ngưỡng duyệt, đổi ngân sách hoặc nghĩa vụ tài chính. |
| **Điều kiện thương mại** | Điều khoản thanh toán, hạn mức, điều kiện giao hàng, thời hạn hợp đồng. | Thay đổi dòng tiền, tín dụng, nghĩa vụ và rủi ro. |
| **Nội dung nghiệp vụ** | Mã hàng/dịch vụ, tài khoản kế toán, loại chứng từ, mục đích chi. | Thay đổi bản chất giao dịch, kiểm soát hoặc cách hạch toán. |
| **Thời gian và kỳ** | Ngày chứng từ, ngày giao, kỳ kế toán, ngày hiệu lực. | Có thể ảnh hưởng ngân sách, kỳ ghi nhận, thuế và lịch thực hiện. |
| **Quyền và phê duyệt** | Người yêu cầu, người nhận, vai trò, đơn vị được ủy quyền. | Có thể tạo xung đột SoD hoặc thay đổi thẩm quyền. |
| **Thông tin mô tả** | Ghi chú nội bộ, tiêu đề, mô tả không ảnh hưởng điều kiện. | Thường chỉ cần lưu lịch sử; tùy chính sách có thể không yêu cầu duyệt lại. |

### 4.2. Phân loại mức độ thay đổi

Có thể dùng ba nhóm để thiết kế:

1. **Critical – bắt buộc đánh giá lại:** thay đổi có thể làm đổi nhánh, ngưỡng, người duyệt, rủi ro, pháp nhân, đối tác, tài khoản nhận tiền, giá trị, tiền tệ, tài khoản kế toán hoặc điều kiện kiểm soát.
2. **Material – cần rà soát theo quy tắc:** thay đổi có thể ảnh hưởng kế hoạch thực hiện, giao hàng, chất lượng hoặc cam kết, nhưng không phải lúc nào cũng làm thay đổi người duyệt. Cần xác định bước cần thông báo/duyệt lại.
3. **Non-critical – không kích hoạt duyệt lại:** thay đổi mô tả hoặc thông tin trình bày không ảnh hưởng quyết định; vẫn ghi log nếu chính sách yêu cầu.

Việc phân nhóm phải có phê duyệt của chủ quy trình và kiểm soát nội bộ. Ví dụ, ngày giao hàng có thể là trường trọng yếu với đơn hàng gắn hợp đồng phạt chậm, nhưng chỉ là trường thông tin với một đề nghị nội bộ chưa cam kết thời hạn.

### 4.3. Ma trận trường trọng yếu theo chứng từ

| Loại chứng từ | Trường thường cần đánh giá lại | Trường có thể không trọng yếu nếu không ảnh hưởng quyết định |
|---|---|---|
| Đề nghị mua hàng (PR) | Pháp nhân, bộ phận, cost center, vật tư/dịch vụ, số lượng, giá ước tính, ngân sách, mức ưu tiên. | Ghi chú nội bộ hoặc cách trình bày. |
| Đơn mua hàng (PO) | Nhà cung cấp, tài khoản nhận tiền, mặt hàng, số lượng, đơn giá, tổng tiền, tiền tệ, thuế, điều khoản thanh toán, địa điểm nhận. | Ghi chú không ràng buộc hoặc mô tả phụ không đổi nghĩa vụ. |
| Đơn bán hàng (SO) | Khách hàng, ship-to, mặt hàng, số lượng, giá/chiết khấu, hạn mức tín dụng, tiền tệ, điều kiện giao hàng. | Ghi chú chăm sóc khách hàng không làm đổi cam kết. |
| Hóa đơn phải trả | Nhà cung cấp, số hóa đơn, pháp nhân, số tiền, thuế, tài khoản hạch toán, ngày/kỳ, thông tin thanh toán. | Mô tả tham chiếu không ảnh hưởng đối chiếu. |
| Bút toán nhật ký | Company code, kỳ, tài khoản, bên nợ/có, số tiền, tiền tệ, đối tượng, mã thuế, cost/profit center. | Diễn giải bổ sung không thay đổi nội dung ghi sổ. |
| Yêu cầu cấp quyền | Người dùng, vai trò, phạm vi tổ chức, quyền nhạy cảm, thời hạn, người phê duyệt. | Lý do mô tả có thể được bổ sung mà không đổi phạm vi quyền. |

Đây là điểm khởi đầu để phân tích, không phải danh sách mặc định để sao chép. Mỗi tổ chức cần xác định trường, nguồn dữ liệu, điều kiện và bước phê duyệt bị ảnh hưởng theo quy trình thực tế.

## 5. Cấu hình nhánh duyệt theo điều kiện

### 5.1. Viết điều kiện thành quy tắc rõ ràng

Mỗi nhánh cần nêu:

- Loại chứng từ và trạng thái được áp dụng.
- Trường dùng để quyết định, nguồn dữ liệu và cách chuẩn hóa.
- Điều kiện so sánh, ngưỡng, đơn vị tiền tệ và thời điểm tính.
- Phạm vi tổ chức, nhóm giao dịch hoặc loại đối tác.
- Vai trò/người duyệt được xác định từ đâu.
- Thứ tự duyệt, duyệt song song hay tuần tự.
- Hành vi khi dữ liệu thiếu, không xác định được người duyệt hoặc điều kiện không khớp.

Ví dụ, “đơn trên 50 triệu cần tài chính duyệt” chưa đủ rõ. Cần làm rõ giá trị trước hay sau thuế, có tính phí vận chuyển không, quy đổi ngoại tệ theo tỷ giá nào, tổng giá trị theo một đơn hay theo hợp đồng, và nếu thiếu tiền tệ thì hệ thống xử lý ra sao.

### 5.2. Bảng quyết định ví dụ cho đơn mua

Giả sử chính sách minh họa quy định:

| Điều kiện | Nhánh phê duyệt |
|---|---|
| Giá trị đến 50 triệu VND, ngân sách hợp lệ, không có ngoại lệ | Trưởng bộ phận yêu cầu. |
| Trên 50 triệu đến 200 triệu VND, ngân sách hợp lệ | Trưởng bộ phận → Kiểm soát tài chính. |
| Trên 200 triệu VND | Trưởng bộ phận → Kiểm soát tài chính → Giám đốc đơn vị. |
| Nhà cung cấp mới hoặc thay đổi tài khoản ngân hàng | Bổ sung bước kiểm tra nhà cung cấp/tài khoản theo chính sách, bất kể giá trị. |
| Thiếu ngân sách hoặc dữ liệu tiền tệ không hợp lệ | Chặn gửi duyệt hoặc chuyển xử lý ngoại lệ; không tự chọn nhánh thấp hơn. |

Các mức 50 triệu và 200 triệu chỉ là **giả định minh họa**, không phải ngưỡng chuẩn. Doanh nghiệp cần phê duyệt ngưỡng, quy tắc quy đổi và vai trò tương ứng.

### 5.3. Thứ tự ưu tiên và xử lý điều kiện giao nhau

Một chứng từ có thể đồng thời thỏa mãn nhiều điều kiện, ví dụ giá trị cao và nhà cung cấp mới. Cần xác định:

- Các nhánh được cộng dồn hay nhánh nào có ưu tiên cao hơn.
- Bước nào chạy song song, bước nào bắt buộc tuần tự.
- Một người giữ nhiều vai trò có được duyệt thay cho hai bước không, hay phải tách người theo SoD.
- Điều kiện nào là hard gate và không thể bỏ qua.
- Nếu một bước bị từ chối/trả về, các bước đang chạy song song sẽ dừng hay được hoàn tất.

Không cấu hình các điều kiện chồng lấn mà không có quy tắc ưu tiên. Nếu nhánh nhà cung cấp mới cần kiểm tra tuân thủ và nhánh giá trị cao cần giám đốc duyệt, chứng từ phải thỏa cả hai nhóm kiểm soát theo thứ tự đã thiết kế.

### 5.4. Mô hình xác định người duyệt

Ưu tiên xác định người duyệt từ dữ liệu tổ chức và ma trận thẩm quyền đã được quản trị, thay vì hard-code tên cá nhân trong workflow. Ví dụ:

- Trưởng bộ phận được tra từ cost center hoặc đơn vị yêu cầu.
- Controller được tra theo company code hoặc đơn vị kế toán.
- Giám đốc đơn vị được tra theo pháp nhân và hiệu lực ủy quyền.
- Người duyệt thay thế được xác định theo delegation có thời hạn.

Nếu không tìm được người duyệt hợp lệ, workflow phải chuyển sang trạng thái lỗi cấu hình hoặc yêu cầu quản trị xử lý; không tự bỏ bước hoặc gửi cho người tạo chứng từ.

## 6. Cấu hình trả về và gửi lại chứng từ

### 6.1. Xác định điểm được phép trả về

Mỗi bước duyệt cần xác định người duyệt có thể:

- Chấp thuận.
- Từ chối.
- Trả về người tạo.
- Trả về bước trước hoặc nhóm chuyên môn chịu trách nhiệm.
- Yêu cầu làm rõ mà không thay đổi dữ liệu.

Không nên cho phép mọi người duyệt trả chứng từ về bất kỳ bước nào. Cần giới hạn đích trả về theo vai trò và quy trình để tránh vòng lặp không có điểm kết thúc.

### 6.2. Nội dung bắt buộc khi trả về

Khi trả về, hệ thống nên yêu cầu:

- Lý do hoặc mã lý do.
- Trường/thông tin cần sửa hoặc tài liệu cần bổ sung.
- Người/bộ phận chịu trách nhiệm.
- Hạn phản hồi nếu có SLA.
- Ghi chú của người duyệt và tài liệu đính kèm.
- Phiên bản chứng từ tại thời điểm trả về.

Người tạo cần thấy rõ điều gì phải sửa và điều gì không được tự ý thay đổi. Nếu người duyệt chỉ cần giải thích, có thể dùng trạng thái clarification pending để tránh tạo một phiên bản chứng từ mới không cần thiết.

### 6.3. Quy tắc khi gửi lại

Khi người tạo resubmit:

1. Kiểm tra quyền sửa và trạng thái hiện tại.
2. Tạo phiên bản mới hoặc ghi nhận thay đổi có thể truy vết.
3. So sánh giá trị cũ/mới của các trường trong danh sách critical/material.
4. Xác định thay đổi có làm đổi nhánh, người duyệt, ngưỡng hoặc rủi ro không.
5. Vô hiệu hóa các phê duyệt bị ảnh hưởng theo chính sách.
6. Tính lại workflow và gửi đến đúng người.
7. Giữ lịch sử các lần trả về, nội dung cũ, nội dung mới và quyết định trước.

Không xóa lịch sử duyệt cũ khi gửi lại. Lịch sử đó là bằng chứng vì sao phiên bản trước chưa được chấp thuận hoặc đã bị thay thế.

## 7. Duyệt lại khi trường trọng yếu thay đổi

### 7.1. Nguyên tắc gắn phê duyệt với phiên bản

Khi người duyệt xác nhận chứng từ, hệ thống cần lưu ít nhất:

- Mã chứng từ và số phiên bản.
- Snapshot hoặc tham chiếu bất biến đến nội dung đã duyệt.
- Danh sách trường trọng yếu và giá trị tại thời điểm duyệt.
- Người duyệt, vai trò, phạm vi ủy quyền, thời gian và quyết định.
- Bước duyệt, điều kiện/nhánh đã áp dụng và lý do.
- Các tài liệu đính kèm hoặc chứng cứ liên quan.

Khi nội dung thay đổi, workflow so sánh phiên bản hiện tại với phiên bản đã được duyệt. Có thể dùng version number, lịch sử field-level hoặc hash trên tập trường được chọn; chỉ dùng hash tổng thể sẽ khó giải thích trường nào thay đổi và vì sao phê duyệt bị vô hiệu.

### 7.2. Xác định phê duyệt nào phải làm lại

Không phải thay đổi nào cũng bắt buộc chạy lại tất cả bước. Có thể áp dụng nguyên tắc:

- **Bước phê duyệt phụ thuộc trực tiếp vào trường đã đổi:** phải đánh giá lại; thường cần duyệt lại.
- **Bước phê duyệt phụ thuộc vào nhánh/ngưỡng bị thay đổi:** phải tính lại nhánh và thực hiện những bước mới bắt buộc.
- **Bước độc lập, không bị ảnh hưởng:** chỉ được giữ lại nếu chính sách cho phép, bằng chứng còn hiệu lực và người sở hữu kiểm soát xác nhận.
- **Không xác định được phạm vi ảnh hưởng:** xử lý thận trọng theo quy tắc đã duyệt, thường vô hiệu hóa các phê duyệt liên quan hoặc toàn bộ phê duyệt của phiên bản cũ.

Ví dụ, thay đổi tài khoản ngân hàng nhà cung cấp có thể yêu cầu kiểm tra lại nhà cung cấp, tài chính và kiểm soát gian lận, dù tổng tiền không đổi. Thay đổi ghi chú không ràng buộc có thể chỉ cần log. Chính sách phải chỉ rõ từng trường tác động đến bước nào.

### 7.3. Khi thay đổi làm đổi nhánh

Hệ thống phải tính lại nhánh từ dữ liệu hiện tại. Ví dụ đơn mua ban đầu 42 triệu VND chỉ cần trưởng bộ phận duyệt; sau đó giá trị tăng lên 68 triệu VND thì cần thêm kiểm soát tài chính. Không được giữ trạng thái Approved của phiên bản 42 triệu rồi chỉ bổ sung một bước tài chính rời rạc nếu quyết định của trưởng bộ phận cũng cần xác nhận lại giá trị mới.

Tương tự, nếu giá trị giảm xuống dưới ngưỡng sau khi đã được duyệt ở nhánh cao hơn, không tự động xóa các bước đã thực hiện hoặc hạ mức kiểm soát. Quy tắc có thể giữ nguyên phê duyệt đã có, nhưng phải được định nghĩa và phê duyệt rõ; hệ thống không nên suy đoán rằng giảm giá trị đồng nghĩa rủi ro đã hết.

### 7.4. Thay đổi sau khi chứng từ đã Approved

Sau khi Approved, nội dung trọng yếu cần được khóa theo chính sách. Nếu vẫn có nhu cầu sửa:

1. Kiểm tra chứng từ đã phát hành, gửi nhà cung cấp, xuất kho, lập hóa đơn, thanh toán hoặc ghi sổ chưa.
2. Nếu chưa thực hiện bước tiếp theo, tạo phiên bản mới, khóa hành động downstream và kích hoạt reapproval.
3. Nếu đã tạo nghĩa vụ với bên ngoài hoặc đã phát sinh giao dịch, không sửa ngược tùy tiện; dùng quy trình sửa đổi, phụ lục, hủy/thay thế hoặc chứng từ điều chỉnh phù hợp.
4. Đối chiếu trạng thái giữa ERP và hệ thống tích hợp để tránh phiên bản cũ tiếp tục được thực hiện.
5. Chỉ mở khóa khi phiên bản mới đạt phê duyệt và các hệ thống liên quan đã nhận đúng trạng thái.

Một PO đã gửi nhà cung cấp có thể cần change order hoặc xác nhận lại với nhà cung cấp, không chỉ chạy lại workflow nội bộ. Thiết kế phải phân biệt thay đổi nội bộ với thay đổi đã tạo cam kết bên ngoài.

### 7.5. Bảng xử lý thay đổi mẫu

| Trường thay đổi | Đánh giá | Xử lý workflow gợi ý |
|---|---|---|
| Tổng giá trị tăng vượt ngưỡng | Đổi nhánh và thẩm quyền. | Khóa downstream; vô hiệu hóa phê duyệt bị ảnh hưởng; chạy lại nhánh mới. |
| Nhà cung cấp thay đổi | Đổi đối tác và rủi ro tuân thủ/thanh toán. | Kiểm tra master data, tuân thủ và phê duyệt mua sắm theo chính sách. |
| Tài khoản ngân hàng thay đổi | Rủi ro chuyển tiền sai/gian lận. | Bắt buộc xác minh độc lập và duyệt lại bước liên quan, bất kể giá trị đơn. |
| Pháp nhân/company code thay đổi | Đổi chủ thể kế toán, thuế, ngân sách và quyền. | Hủy/đóng phiên bản cũ hoặc tạo phiên bản mới; tính lại toàn bộ nhánh chịu tác động. |
| Cost center/ngân sách thay đổi | Đổi nguồn tài trợ và người chịu trách nhiệm. | Kiểm tra ngân sách, chủ cost center và duyệt lại theo ma trận. |
| Số lượng/đơn giá/thuế thay đổi | Đổi tổng tiền và nghĩa vụ giao dịch. | Tính lại giá trị, ngưỡng và các bước phê duyệt liên quan. |
| Ngày giao hàng thay đổi | Có thể ảnh hưởng cam kết, vận chuyển hoặc hợp đồng. | Rà soát mức material; thông báo hoặc yêu cầu duyệt lại theo điều kiện. |
| Ghi chú nội bộ thay đổi | Thường không đổi quyết định. | Ghi audit log; không kích hoạt reapproval nếu đã được phân loại non-critical. |

## 8. Logic cấu hình và giả mã tham khảo

### 8.1. Mô hình dữ liệu tối thiểu

Một workflow có thể cần các thực thể hoặc trường logic sau:

| Thành phần | Vai trò |
|---|---|
| Document ID | Định danh chứng từ xuyên suốt. |
| Document version | Phiên bản nội dung được gửi duyệt. |
| Current status | Trạng thái tổng thể hiện tại. |
| Field change log | Trường cũ, trường mới, người sửa, thời điểm và lý do. |
| Critical field registry | Danh sách trường trọng yếu theo loại chứng từ. |
| Approval route/version | Nhánh và phiên bản quy tắc được áp dụng. |
| Approval task | Người/role được giao, trạng thái, thời hạn và bước. |
| Approval decision | Quyết định, lý do, người duyệt và phiên bản chứng từ. |
| Dependency mapping | Trường nào ảnh hưởng đến bước/role/điều kiện nào. |
| Audit event | Sự kiện gửi, trả về, duyệt, sửa, vô hiệu hóa và phát hành. |

Tên bảng/cột thực tế tùy nền tảng. Điều quan trọng là giữ được quan hệ giữa **document version – approval route – approval decision – downstream action**.

### 8.2. Pseudocode xác định thay đổi trọng yếu

~~~~text
onDocumentChanged(document, oldVersion, newVersion):
    changes = compareFields(oldVersion, newVersion)
    impact = classifyChanges(document.type, changes)

    if impact.hasCriticalChange:
        blockDownstreamActions(document.id)
        affectedApprovals = findApprovalsDependingOn(
            document.type,
            impact.changedFields,
            oldVersion.approvalRoute
        )
        invalidateAccordingToPolicy(affectedApprovals)
        newRoute = evaluateApprovalRoute(newVersion)
        createApprovalTasks(document.id, newVersion, newRoute)
        setStatus(document, "In Approval")
    else if impact.hasMaterialChange:
        applyMaterialChangePolicy(document, changes)
    else:
        recordAuditEvent(document, changes)
~~~~

Đây là logic khái niệm, không phải mã có thể chạy trực tiếp. Hàm phân loại, xác định bước bị ảnh hưởng và chính sách giữ lại phê duyệt phải được cấu hình và kiểm thử theo từng loại chứng từ.

### 8.3. Tránh lỗi do sự kiện lặp và cập nhật đồng thời

Workflow có thể nhận sự kiện thay đổi từ giao diện, API hoặc hệ thống tích hợp. Cần:

- Có event ID hoặc khóa idempotency để không tạo hai bộ approval task cho cùng một thay đổi.
- Kiểm tra document version trước khi áp dụng quyết định; từ chối duyệt trên phiên bản đã cũ.
- Khóa lạc quan hoặc cơ chế kiểm soát đồng thời để hai người không ghi đè thay đổi của nhau.
- Đảm bảo thay đổi dữ liệu và tạo sự kiện workflow được xử lý nhất quán; tránh chứng từ đã đổi nhưng workflow không được kích hoạt.
- Có hàng đợi lỗi, retry có kiểm soát và đối soát trạng thái nếu tích hợp gián đoạn.

Nếu người duyệt mở chứng từ phiên bản 3 nhưng người tạo đã lưu phiên bản 4, nút Approve không được chấp thuận phiên bản 4 bằng nội dung họ chưa xem. Hệ thống phải yêu cầu tải lại và đánh giá phiên bản mới.

## 9. Phân quyền, SoD và kiểm soát người duyệt

### 9.1. Xác định người duyệt theo thẩm quyền

Người duyệt phải được xác định từ ma trận thẩm quyền, cấu trúc tổ chức và phạm vi chứng từ. Cần kiểm tra:

- Người duyệt có đang giữ vai trò hợp lệ tại thời điểm quyết định không?
- Vai trò có áp dụng cho pháp nhân, đơn vị, cost center hoặc loại giao dịch đó không?
- Hạn mức phê duyệt có đủ cho giá trị hiện tại không?
- Người duyệt có phải người tạo, người sửa hoặc người hưởng lợi không?
- Có xung đột SoD giữa tạo, sửa, duyệt, nhận hàng và thanh toán không?

Không gửi phê duyệt cho người tạo chỉ vì hệ thống không tìm thấy quản lý. Nếu không xác định được người duyệt, phải chuyển sang hàng đợi xử lý cấu hình hoặc quản trị có kiểm soát.

### 9.2. Ủy quyền và thay thế

Delegation cần có người ủy quyền, người nhận ủy quyền, phạm vi, thời gian hiệu lực, hạn mức và loại chứng từ. Người nhận không được vượt quá thẩm quyền gốc. Nếu người nhận không đủ quyền với một trường hợp đặc biệt, workflow phải chuyển tiếp đúng cấp thay vì tự nâng quyền.

Khi người duyệt nghỉ phép hoặc rời tổ chức, cần cập nhật delegation và thu hồi quyền theo quy trình IAM. Không để task treo vô thời hạn hoặc tự chuyển cho bất kỳ người dùng nào.

### 9.3. Kiểm soát khi người duyệt sửa chứng từ

Nếu một người duyệt được phép sửa trường nào đó, cần xác định họ đang sửa với tư cách người yêu cầu, người xử lý hay người phê duyệt. Với trường trọng yếu, thay đổi bởi chính người duyệt cũng phải kích hoạt reapproval theo chính sách; người sửa không được tự xác nhận lại nội dung vừa thay đổi nếu vi phạm SoD.

## 10. Tích hợp workflow với dữ liệu và quy trình ERP đầu cuối

### 10.1. Dữ liệu đầu vào phải đủ tin cậy

Nhánh duyệt có thể dựa vào:

- Company code, plant, purchasing/sales organization và cost center.
- Giá trị chứng từ, tiền tệ, thuế và tỷ giá.
- Nhà cung cấp/khách hàng, trạng thái tuân thủ và thông tin thanh toán.
- Ngân sách, hạn mức tín dụng, loại vật tư và mức rủi ro.
- Vai trò, cấp quản lý, delegation và thời gian hiệu lực.

Mỗi trường cần có nguồn chuẩn, quy tắc chuẩn hóa và hành vi khi dữ liệu thiếu/cũ. Ví dụ, nếu tỷ giá chưa có hoặc dữ liệu ngân sách không đồng bộ, không được tự chuyển chứng từ sang nhánh giá trị thấp hơn.

### 10.2. Đồng bộ với hệ thống ngoài

Khi chứng từ được gửi sang hệ thống mua hàng, ngân hàng, hóa đơn điện tử, kho vận hoặc nền tảng ký số, cần bảo đảm chỉ phiên bản được duyệt mới được phát hành. Sự kiện cập nhật phải truyền kèm document ID, version, trạng thái, mã phê duyệt và dấu thời gian theo thiết kế.

Nếu phiên bản mới được tạo trong khi phiên bản cũ đang chờ hệ thống ngoài xử lý, phải có quy tắc hủy/thu hồi hoặc đối soát để tránh cả hai phiên bản cùng thực hiện. Đặc biệt với thanh toán, tài khoản thụ hưởng hoặc hóa đơn, cần xác nhận trạng thái ở cả ERP và hệ thống đích.

### 10.3. Kiểm soát sau khi workflow hoàn tất

Phê duyệt chỉ là một điều kiện để thực hiện giao dịch, không thay thế các kiểm tra nghiệp vụ khác. Trước khi phát hành, ghi sổ, xuất kho hoặc thanh toán, ERP cần kiểm tra:

- Trạng thái chứng từ vẫn là Approved cho đúng phiên bản.
- Không có thay đổi trọng yếu mới hoặc task reapproval còn mở.
- Các điều kiện downstream như tồn kho, ngân sách, tín dụng và master data vẫn hợp lệ.
- Người thực hiện có quyền và chứng từ chưa bị hủy/thay thế.

## 11. Kiểm thử nhánh duyệt, trả về và duyệt lại

Kiểm thử phải chứng minh cả **đường đi đúng** và **các hành vi bị chặn**. Không chỉ thử một chứng từ mẫu đi qua nhánh chuẩn.

### 11.1. Ma trận kiểm thử cơ bản

| Nhóm | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Nhánh theo ngưỡng | Giá trị dưới, bằng và trên ngưỡng. | Chọn đúng nhánh tại từng biên. |
| Nhiều điều kiện | Giá trị cao đồng thời nhà cung cấp mới. | Áp dụng đủ các kiểm soát theo thứ tự đã định nghĩa. |
| Thiếu dữ liệu | Không có tiền tệ, cost center hoặc người duyệt. | Chặn hoặc đưa vào xử lý lỗi; không chọn nhánh mặc định yếu hơn. |
| Duyệt tuần tự | Người duyệt đầu chưa quyết định. | Bước sau chưa được mở nếu quy trình yêu cầu tuần tự. |
| Duyệt song song | Một nhánh duyệt từ chối trong khi nhánh khác đang xử lý. | Áp dụng quy tắc dừng/hủy các task còn lại. |
| Return/resubmit | Trả về, sửa trường và gửi lại. | Tạo phiên bản mới, lưu lý do và đánh giá lại nhánh. |
| Critical field | Tăng giá trị, đổi nhà cung cấp, tài khoản ngân hàng hoặc pháp nhân. | Khóa downstream, vô hiệu hóa phê duyệt bị ảnh hưởng và yêu cầu duyệt lại. |
| Material field | Đổi ngày giao hàng hoặc điều kiện ảnh hưởng theo chính sách. | Thông báo hoặc duyệt lại đúng phạm vi được quy định. |
| Non-critical field | Sửa ghi chú không ảnh hưởng quyết định. | Ghi audit log; không mở lại phê duyệt nếu chính sách cho phép. |
| Sau Approved | Sửa nội dung trước và sau khi đã phát hành. | Trước phát hành thì reapproval; sau phát hành dùng quy trình sửa đổi phù hợp. |
| Quyền và SoD | Người tạo tự duyệt hoặc người ngoài phạm vi duyệt. | Bị từ chối và ghi log. |
| Đồng thời | Người duyệt thao tác trên phiên bản cũ trong khi chứng từ đã đổi. | Không cho duyệt phiên bản mới bằng quyết định cũ. |
| Sự kiện lặp | API gửi lại cùng event thay đổi nhiều lần. | Không tạo task trùng; trạng thái vẫn nhất quán. |
| Tích hợp lỗi | Phiên bản cũ đã gửi sang hệ thống ngoài, phiên bản mới phát sinh. | Có cơ chế thu hồi/đối soát, không xử lý trùng hoặc sai phiên bản. |

### 11.2. Kiểm thử biên và hồi quy

Với mỗi ngưỡng, phải kiểm tra giá trị ngay dưới, bằng và ngay trên ngưỡng, đồng thời kiểm tra quy đổi tiền tệ và làm tròn nếu áp dụng. Kiểm tra cả trường hợp một người giữ nhiều vai trò, người duyệt thay thế, task hết hạn và người duyệt bị thu hồi quyền giữa chừng.

Khi sửa logic reapproval, phải chạy regression cho các nhánh hiện có, chứng từ đã duyệt, chứng từ trả về, giao dịch đang tích hợp và báo cáo theo dõi workflow. Một thay đổi nhỏ trong danh sách critical field có thể ảnh hưởng hàng loạt quy trình.

### 11.3. Bằng chứng nghiệm thu

Bằng chứng nên gồm decision table đã duyệt, cấu hình workflow, ma trận trường trọng yếu, test script, dữ liệu thử, log trạng thái từng bước, ảnh chụp/biên bản quyết định, kết quả retest, negative test, kết quả tích hợp và chữ ký của chủ quy trình, tài chính/kiểm soát, IT và QA theo phạm vi.

## 12. Theo dõi hiệu quả workflow và các chỉ số kiểm soát

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Thời gian phê duyệt | Thời điểm hoàn tất trừ thời điểm gửi duyệt; phân tách thời gian chờ theo vai trò. | Nhận diện nút thắt trong nhánh. |
| Tỷ lệ chứng từ bị trả về | Số chứng từ có ít nhất một lần return / tổng chứng từ gửi duyệt. | Phát hiện yêu cầu đầu vào chưa rõ hoặc chất lượng dữ liệu thấp. |
| Tỷ lệ reapproval | Số chứng từ bị kích hoạt duyệt lại / tổng chứng từ đã duyệt. | Theo dõi thay đổi sau duyệt và chất lượng kiểm soát đầu vào. |
| Tỷ lệ thay đổi trọng yếu được xử lý đúng | Số thay đổi critical kích hoạt đúng chính sách / tổng thay đổi critical được kiểm tra. | Đo hiệu lực cơ chế reapproval. |
| Số trường hợp downstream chạy trên phiên bản cũ | Đếm giao dịch thực hiện khi approval version không khớp document version. | Chỉ số rủi ro cần hướng về 0 theo thiết kế. |
| Tỷ lệ task quá hạn | Task quá SLA / tổng task đến hạn trong kỳ. | Đánh giá khả năng đáp ứng của người duyệt. |
| Tỷ lệ task chuyển sai người | Task được gửi đến người không có quyền/không đúng phạm vi / tổng task kiểm tra. | Đo chất lượng mapping tổ chức và role. |
| Tỷ lệ lỗi workflow | Sự kiện lỗi, task trùng hoặc workflow treo / tổng lượt chạy. | Đánh giá độ ổn định kỹ thuật. |

KPI phải có định nghĩa, nguồn dữ liệu, cửa sổ đo và người sở hữu. Không đặt mục tiêu giảm tỷ lệ reapproval bằng cách loại bỏ trường trọng yếu khỏi danh sách theo dõi; tỷ lệ cao có thể phản ánh kiểm soát đang phát hiện thay đổi đúng lúc. Cần phân tích nguyên nhân thay đổi và chi phí làm lại.

## 13. Các lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Điều kiện nhánh chồng lấn nhưng không có thứ tự ưu tiên. | Chứng từ đi sai nhánh hoặc bỏ sót bước duyệt. | Dùng decision table, kiểm tra giao thoa và có nhánh mặc định an toàn. |
| Không định nghĩa trường trọng yếu theo loại chứng từ. | Thay đổi giá trị/đối tác/quyền không kích hoạt reapproval. | Duy trì critical field registry và dependency mapping. |
| Giữ nguyên tất cả phê duyệt sau khi sửa. | Người duyệt đã ký nội dung cũ nhưng chứng từ mới được thực hiện. | Gắn quyết định với phiên bản và vô hiệu hóa bước bị ảnh hưởng. |
| Xóa mọi phê duyệt khi đổi bất kỳ trường nào. | Tạo nhiều vòng duyệt không cần thiết, tăng thời gian xử lý. | Phân loại critical/material/non-critical và đánh giá dependency. |
| Return không yêu cầu lý do. | Người tạo không biết phải sửa gì, chứng từ bị trả đi trả lại. | Bắt buộc reason, trường cần sửa và người chịu trách nhiệm. |
| Resubmit dùng lại nhánh cũ. | Không phát hiện giá trị mới đã vượt ngưỡng hoặc đổi pháp nhân. | Tính lại nhánh từ phiên bản mới. |
| Không kiểm tra người duyệt còn hiệu lực. | Task gửi đến người nghỉ việc hoặc không có thẩm quyền. | Tra role, scope, delegation và effective date tại thời điểm duyệt. |
| Chỉ kiểm soát trong ERP, không kiểm soát tích hợp. | Hệ thống ngoài tiếp tục xử lý phiên bản cũ. | Truyền version/status, thu hồi hoặc đối soát sự kiện downstream. |
| Không xử lý sự kiện lặp và cập nhật đồng thời. | Task trùng hoặc duyệt nhầm phiên bản. | Idempotency, version check và kiểm soát concurrency. |
| Chỉnh sửa chứng từ đã phát hành như bản nháp. | Mất dấu vết cam kết với nhà cung cấp/khách hàng. | Dùng change order, hủy/thay thế hoặc chứng từ điều chỉnh theo chính sách. |

## 14. Ví dụ xuyên suốt: đơn mua thay đổi sau khi được duyệt

### 14.1. Chính sách giả định

Một doanh nghiệp cấu hình workflow cho đơn mua hàng (PO) với các điều kiện minh họa:

- PO có giá trị đến **50.000.000 VND**: Trưởng bộ phận yêu cầu duyệt.
- PO trên **50.000.000 đến 200.000.000 VND**: Trưởng bộ phận → Kiểm soát tài chính.
- PO trên **200.000.000 VND**: Trưởng bộ phận → Kiểm soát tài chính → Giám đốc đơn vị.
- Nhà cung cấp mới hoặc thay đổi tài khoản ngân hàng: cần bước xác minh theo chính sách nhà cung cấp, bất kể giá trị.
- Thay đổi ghi chú nội bộ không ảnh hưởng nghĩa vụ: chỉ ghi lịch sử.

Các ngưỡng và vai trò là **giả định cho bài tập**, cần được tổ chức phê duyệt trước khi áp dụng thật.

### 14.2. Phiên bản 1 được gửi và duyệt

Người mua tạo PO-1042 với:

| Trường | Giá trị phiên bản 1 |
|---|---|
| Pháp nhân | Company code 1000 |
| Nhà cung cấp | SUP-015, đã được xác minh |
| Tổng giá trị | 42.000.000 VND |
| Cost center | CC-OPS-01 |
| Tài khoản ngân hàng | Tài khoản đã xác minh trong hồ sơ nhà cung cấp |
| Ngày giao dự kiến | 15/06 |
| Ghi chú | Giao tại kho chính |

Vì giá trị 42 triệu không vượt ngưỡng 50 triệu và nhà cung cấp đã xác minh, hệ thống gửi PO đến Trưởng bộ phận. Người này duyệt phiên bản 1; trạng thái chứng từ chuyển Approved cho đúng version 1.

### 14.3. Thay đổi giá trị và nhà cung cấp

Sau khi được duyệt, người mua sửa tổng giá trị từ **42.000.000 lên 68.000.000 VND** và đổi nhà cung cấp từ SUP-015 sang SUP-028. Hai thay đổi này đều trọng yếu:

- Giá trị mới chuyển PO sang nhánh cần Trưởng bộ phận và Kiểm soát tài chính.
- Nhà cung cấp mới cần xác minh master data và điều kiện tuân thủ.
- Quyết định của Trưởng bộ phận trên phiên bản 1 không còn là bằng chứng phê duyệt cho phiên bản 2.

Hệ thống phải khóa phát hành PO, tạo version 2, lưu old/new values, vô hiệu hóa quyết định bị ảnh hưởng, kiểm tra nhà cung cấp mới và chạy lại nhánh. Trưởng bộ phận phải duyệt phiên bản 2; sau đó Kiểm soát tài chính duyệt theo ngưỡng. Nếu nhà cung cấp chưa được xác minh, workflow không được coi bước kiểm soát này là hoàn tất.

### 14.4. Sửa ghi chú sau khi đã duyệt

Giả sử sau khi version 2 được duyệt, người mua chỉ sửa ghi chú nội bộ từ “Giao tại kho chính” thành “Liên hệ thủ kho trước khi giao”. Nếu chính sách đã phân loại trường này là non-critical và nó không làm đổi địa điểm nhận, điều kiện hợp đồng hay nghĩa vụ giao hàng, hệ thống có thể chỉ ghi audit log mà không chạy lại duyệt.

Nếu ghi chú thực tế chứa một thay đổi địa điểm giao hàng hoặc điều kiện giao nhận, đó không còn là thay đổi mô tả đơn thuần; phải phân loại theo trường dữ liệu có ý nghĩa nghiệp vụ và đánh giá lại phê duyệt liên quan.

### 14.5. Bằng chứng cần có để nghiệm thu

- Decision table và ma trận trường trọng yếu của PO.
- Lịch sử version 1/version 2 và old/new values.
- Log cho thấy phê duyệt version 1 bị vô hiệu hóa đúng chính sách.
- Bằng chứng xác minh SUP-028 và tài khoản nhận tiền nếu có thay đổi.
- Task duyệt mới, người duyệt, thời gian, phạm vi và quyết định.
- Kết quả kiểm tra hệ thống không phát hành version 2 trước khi đủ phê duyệt.
- Bằng chứng ghi chú non-critical chỉ tạo audit log.
- Kết quả tích hợp xác nhận hệ thống ngoài nhận đúng phiên bản đã duyệt.

## 15. Bài tập áp dụng và tự đối chiếu

### 15.1. Tình huống

Một đơn mua đã được trưởng bộ phận và kiểm soát tài chính duyệt ở mức **180.000.000 VND**. Trước khi phát hành cho nhà cung cấp, người mua thực hiện ba thay đổi:

1. Tăng tổng giá trị lên **225.000.000 VND** do bổ sung số lượng.
2. Chuyển cost center từ CC-SALES sang CC-OPS.
3. Sửa ghi chú nội bộ về cách đóng gói, không đổi quy cách hợp đồng hoặc địa điểm giao hàng.

Theo chính sách giả định của chương trình, PO trên 200 triệu cần thêm Giám đốc đơn vị phê duyệt; thay đổi cost center cần chủ ngân sách xác nhận; ghi chú không ảnh hưởng nghĩa vụ chỉ cần lưu audit log.

Hãy trả lời:

1. Trường nào là critical, trường nào non-critical trong tình huống này?
2. Những phê duyệt trước đó có còn hiệu lực cho version mới không? Vì sao?
3. Nhánh duyệt mới cần có những vai trò nào và theo thứ tự nào?
4. Khi nào hệ thống được phép phát hành PO sang nhà cung cấp?
5. Cần những ca SIT/UAT nào để chứng minh workflow xử lý đúng?

### 15.2. Gợi ý tự đối chiếu

1. Tổng giá trị và cost center là trường trọng yếu; ghi chú là non-critical theo giả định vì không đổi nghĩa vụ giao hàng.
2. Phê duyệt trước được thực hiện trên nội dung 180 triệu và cost center cũ. Theo chính sách gắn duyệt với phiên bản, phải đánh giá lại; không dùng chữ ký cũ cho phiên bản mới. Các bước độc lập chỉ được giữ nếu dependency policy đã cho phép và có bằng chứng.
3. Tính lại nhánh: Trưởng bộ phận → Kiểm soát tài chính → Giám đốc đơn vị; đồng thời có xác nhận của chủ ngân sách cho cost center mới theo quy tắc. Xác định bước chủ ngân sách chạy song song hay tuần tự trong thiết kế. Ghi chú chỉ tạo audit log.
4. Chỉ phát hành khi version mới đạt tất cả bước phê duyệt bắt buộc, xác nhận ngân sách/cost center hoàn tất, không còn task mở và trạng thái downstream khớp với đúng version.
5. Kiểm thử giá trị 180 triệu, 200 triệu, 200 triệu cộng một đơn vị tiền nhỏ; tăng giá trị vượt ngưỡng; đổi cost center; đổi ghi chú; người không có quyền duyệt; phát hành trước/sau phê duyệt; cập nhật đồng thời; event lặp; và tích hợp nhận đúng version.

## 16. Checklist trước khi đưa workflow vào vận hành

- [ ] Loại chứng từ, vòng đời và trạng thái tổng thể/từng bước đã được định nghĩa.
- [ ] Nhánh duyệt có điều kiện, ngưỡng, tiền tệ, nguồn dữ liệu và nhánh mặc định rõ.
- [ ] Quy tắc giao nhau giữa nhiều điều kiện và duyệt song song/tuần tự đã được xác định.
- [ ] Người duyệt được tra theo vai trò, phạm vi tổ chức, hạn mức và hiệu lực ủy quyền.
- [ ] Ma trận critical/material/non-critical được duyệt theo từng loại chứng từ.
- [ ] Có dependency mapping giữa trường trọng yếu và bước phê duyệt bị ảnh hưởng.
- [ ] Return, reject, clarification, withdraw và resubmit có hành vi riêng, lý do và quyền phù hợp.
- [ ] Quyết định phê duyệt gắn với document version và snapshot nội dung đã duyệt.
- [ ] Khi trường trọng yếu đổi, downstream bị khóa và nhánh được đánh giá lại.
- [ ] Phê duyệt cũ được giữ/vô hiệu hóa theo chính sách có căn cứ; không tự động giữ hoặc xóa toàn bộ.
- [ ] Có kiểm soát đồng thời, event idempotency, retry và đối soát tích hợp.
- [ ] Có kiểm thử biên ngưỡng, trường trọng yếu, quyền, SoD, phiên bản cũ và luồng lỗi.
- [ ] Có audit trail, dashboard, owner và quy trình xử lý task quá hạn/lỗi cấu hình.
- [ ] Hướng dẫn người dùng giải thích rõ cách trả về, sửa, gửi lại và trạng thái phê duyệt.

**Điểm cần ghi nhớ:** Workflow ERP phải kiểm soát toàn bộ vòng đời chứng từ, từ chọn nhánh duyệt đến trả về, gửi lại và thay đổi sau duyệt. Mỗi phê duyệt cần gắn với đúng phiên bản; trường trọng yếu thay đổi phải kích hoạt đánh giá tác động, vô hiệu hóa quyết định không còn phù hợp và chạy lại các bước cần thiết. Cùng với phân quyền, audit trail, kiểm thử và kiểm soát tích hợp, cơ chế này giúp chứng từ được thực hiện đúng nội dung mà người có thẩm quyền đã chấp thuận.
