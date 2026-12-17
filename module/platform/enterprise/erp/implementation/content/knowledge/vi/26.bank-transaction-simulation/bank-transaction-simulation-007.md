# Phân loại một dòng bị trả do sai thông tin và xác định điều kiện được phép sửa

## 1. Mục tiêu kiểm soát trong mô phỏng giao dịch ngân hàng

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Tích hợp ngân hàng là một phần quan trọng của quy trình Procure-to-Pay: ERP lập lệnh thanh toán từ công nợ đã được duyệt, gửi đến ngân hàng, tiếp nhận phản hồi và đối chiếu sao kê để xác nhận tiền thực sự đã ra khỏi tài khoản.

Khi một dòng thanh toán có lỗi, người vận hành cần trả lời ba câu hỏi trước khi sửa hoặc gửi lại:

1. **Ngân hàng đã thực hiện lệnh chưa?** Phải phân biệt lệnh bị từ chối chắc chắn với lệnh chưa rõ kết quả do mất phản hồi.
2. **Thông tin nào sai và ai có thẩm quyền xác nhận giá trị đúng?** Mã thụ hưởng, hồ sơ nhà cung cấp, hóa đơn và tài khoản nhận tiền có thể thuộc các chủ sở hữu khác nhau.
3. **Có thể sửa dòng hiện tại hay phải tạo lệnh mới có tham chiếu đến lệnh cũ?** Quyết định phụ thuộc trạng thái xử lý, bằng chứng ngân hàng, quy tắc của ngân hàng và khả năng chống thanh toán trùng.

**Lệnh thanh toán (payment instruction)** là yêu cầu chuyển tiền đến ngân hàng. **Dòng thanh toán** là một khoản chi riêng trong lô. **Lô thanh toán (payment batch)** gom một hoặc nhiều dòng để kiểm tra, phê duyệt và gửi. **Sao kê ngân hàng** ghi nhận giao dịch thực tế trên tài khoản. Bốn đối tượng này có vòng đời và bằng chứng riêng; không được coi trạng thái của lô là trạng thái cuối cùng của mọi dòng.

Một ACK xác nhận ngân hàng đã nhận tệp không chứng minh tất cả dòng đã được thực hiện. Một phản hồi bị mất cũng không chứng minh ngân hàng chưa chuyển tiền. Sao kê hoặc tra cứu trạng thái theo mã lệnh gốc là bằng chứng quan trọng để phân loại.

**Nguyên tắc:** Chỉ sửa hoặc lập lệnh thay thế khi đã xác định trạng thái của lệnh gốc, kiểm tra không có giao dịch đã thực hiện hoặc đang xử lý có nguy cơ trùng, xác minh dữ liệu thụ hưởng qua nguồn đáng tin cậy và có phê duyệt độc lập. Giữ lịch sử lệnh cũ và liên kết mọi lần sửa/gửi lại.

## 2. Phân biệt trạng thái của lô và trạng thái của từng dòng

### 2.1. Trạng thái lô

Một lô có thể đi qua các trạng thái:

| Trạng thái | Ý nghĩa | Bằng chứng điển hình |
|---|---|---|
| Draft | Đang lập, chưa được phê duyệt. | Bản nháp trong ERP. |
| Validated | Đã qua kiểm tra cấu trúc và quy tắc trước gửi. | Báo cáo validation. |
| Approved | Người có thẩm quyền đã duyệt tổng tiền và các dòng. | Approval record, người duyệt và thời điểm. |
| Submitted | ERP đã gửi tệp/yêu cầu ra kênh ngân hàng. | Send log, file ID hoặc request ID. |
| Received/Accepted for processing | Ngân hàng xác nhận đã tiếp nhận ở cấp lô hoặc kênh truyền. | ACK kỹ thuật. |
| Partially processed | Một số dòng có kết quả, một số dòng đang chờ hoặc bị trả. | Kết quả theo từng instruction. |
| Completed | Các dòng trong phạm vi đã có kết quả cuối và được đối chiếu. | Kết quả ngân hàng, sao kê và reconciliation. |
| Rejected/Cancelled | Lô bị từ chối hoặc hủy theo xác nhận có thẩm quyền. | Phản hồi cuối của ngân hàng và hồ sơ hủy. |

Một lô có thể nhận ACK nhưng vẫn có dòng lỗi. Vì vậy cần lưu trạng thái lô và trạng thái từng dòng riêng biệt.

### 2.2. Trạng thái của một dòng thanh toán

| Trạng thái dòng | Ý nghĩa | Có được gửi lại ngay không? |
|---|---|---|
| Draft | Chưa duyệt, chưa gửi. | Có thể sửa theo workflow trước duyệt. |
| Approved | Đã duyệt, chưa gửi. | Chỉ sửa bằng quy trình thay đổi/hủy phê duyệt và duyệt lại. |
| Submitted | Đã gửi, chưa có kết quả cuối. | Không gửi lại chỉ vì chưa thấy phản hồi. |
| Acknowledged | Ngân hàng/kênh đã nhận lệnh; chưa chắc đã thanh toán. | Không; phải chờ hoặc tra cứu trạng thái. |
| Processing | Ngân hàng đang xử lý. | Không tạo lệnh thay thế khi chưa có kết quả cuối. |
| Unknown/Pending confirmation | Không xác định được kết quả do timeout/mất phản hồi. | Không; phải tra cứu bằng mã lệnh gốc và đối chiếu sao kê. |
| Returned/Rejected | Ngân hàng trả/từ chối dòng, theo phản hồi xác định. | Chỉ sau khi xác minh không ghi nợ và sửa nguyên nhân theo thẩm quyền. |
| Executed/Paid | Ngân hàng đã thực hiện chuyển tiền. | Không gửi lại; đối chiếu và hạch toán đúng một lần. |
| Reconciled | Đã ghép với sao kê và chứng từ công nợ tương ứng. | Không gửi lại. |
| Reversed/Returned after execution | Giao dịch đã ghi nợ nhưng sau đó bị hoàn trả/đảo. | Chỉ xử lý theo chứng từ đảo/hoàn và trạng thái ngân hàng, không coi như lệnh chưa từng xảy ra. |

Tên trạng thái cụ thể phụ thuộc ngân hàng và ERP. Hợp đồng tích hợp phải định nghĩa ý nghĩa, thời điểm, mức độ cuối cùng và bằng chứng của từng mã phản hồi. Không map mọi lỗi vào một trạng thái chung là Failed nếu chưa phân biệt được đã gửi, đã nhận, đang xử lý hay bị trả.

### 2.3. Bốn lớp bằng chứng

- **Bằng chứng tạo lệnh:** người lập, nội dung, mã hóa đơn, người thụ hưởng, số tiền và tài khoản nguồn.
- **Bằng chứng phê duyệt:** người duyệt độc lập, tổng lô, từng dòng và phiên bản dữ liệu đã duyệt.
- **Bằng chứng truyền/nhận:** mã lô, mã lệnh, thời điểm gửi, ACK và phản hồi theo từng dòng.
- **Bằng chứng thực hiện:** trạng thái cuối của ngân hàng, sao kê, mã giao dịch ngân hàng và đối chiếu công nợ.

Không dùng một lớp bằng chứng để thay thế lớp khác. Ví dụ, file đã gửi không chứng minh tiền đã đi; ACK tiếp nhận không chứng minh đã ghi nợ; một dòng sao kê ghi nợ không tự chứng minh khoản chi đã được gán đúng hóa đơn nếu thiếu tham chiếu.

## 3. Quy tắc phân loại trước khi sửa

### 3.1. Cây quyết định

~~~~mermaid
flowchart TD
    A[Phát hiện dòng thanh toán có vấn đề] --> B{Có phản hồi cuối của ngân hàng?}
    B -- Không / mất phản hồi --> C[Đánh dấu Unknown/Pending]
    C --> D[Tra cứu bằng mã lệnh gốc và kiểm tra sao kê]
    D --> E{Có bằng chứng đã ghi nợ?}
    E -- Có --> F[Executed: không gửi lại, đối chiếu một lần]
    E -- Chưa có / ngân hàng xác nhận đang xử lý --> G[Tiếp tục chờ và kiểm soát duplicate]
    E -- Ngân hàng xác nhận chưa thực hiện và đã đóng lệnh --> H[Được đánh giá tạo lệnh thay thế]
    B -- Có --> I{Kết quả là Returned/Rejected?}
    I -- Không, Executed --> F
    I -- Có --> J[Xác minh lý do trả và không có ghi nợ]
    J --> K{Dữ liệu đúng đã được xác minh và duyệt?}
    K -- Không --> L[Giữ khóa, yêu cầu bổ sung bằng chứng]
    K -- Có --> M[Tạo lệnh mới tham chiếu lệnh cũ]
    F --> N[Reconcile với sao kê và công nợ]
    G --> N
    H --> M
    M --> O[Kiểm tra độc lập và phê duyệt trước gửi]
~~~~

### 3.2. Phân biệt lỗi bị trả và mất phản hồi

**Dòng bị trả (returned/rejected):** Có phản hồi xác định từ ngân hàng rằng lệnh không được thực hiện hoặc không được chấp nhận xử lý. Phải đọc đúng mã lỗi, xác nhận trạng thái cuối và kiểm tra sao kê không có khoản ghi nợ tương ứng. Chỉ sau đó mới đánh giá sửa dữ liệu và tạo lệnh mới.

**Dòng mất phản hồi (timeout/unknown):** ERP không nhận được kết quả hoặc kết nối bị gián đoạn. Lệnh có thể đã được ngân hàng xử lý. Không tự kết luận thất bại và không tạo lệnh thay thế. Tra cứu bằng mã lệnh gốc, mã tham chiếu ngân hàng, thời điểm, người thụ hưởng và số tiền; kiểm tra sao kê và yêu cầu ngân hàng xác nhận nếu cần.

**Dòng đã thực hiện:** Có bằng chứng ghi nợ/hoàn tất. Không sửa lệnh gốc để gửi lại. Nếu sai đối tượng hoặc số tiền, xử lý bằng quy trình điều chỉnh, hoàn trả hoặc thu hồi được ngân hàng và doanh nghiệp hỗ trợ, có chứng từ và phê duyệt riêng.

### 3.3. Ma trận quyết định sửa

| Trạng thái đã xác minh | Có ghi nợ? | Điều kiện | Hành động |
|---|---|---|---|
| Draft | Không | Chưa phê duyệt | Sửa theo quyền lập và validation. |
| Approved nhưng chưa gửi | Không | Thay đổi được ghi nhận và duyệt lại | Hủy/thu hồi approval cũ, sửa, kiểm tra và duyệt lại. |
| Submitted/Unknown | Chưa rõ | Chưa có kết quả cuối | Không sửa hoặc gửi thay thế; tra cứu lệnh gốc. |
| Processing | Chưa rõ | Ngân hàng còn xử lý | Chờ kết quả, không tạo lệnh trùng. |
| Returned/Rejected | Không, đã xác nhận | Có mã lỗi rõ, dữ liệu đúng đã xác minh, lệnh gốc đóng | Tạo lệnh mới liên kết lệnh cũ và phê duyệt lại. |
| Executed/Paid | Có | Đã ghi nợ | Không sửa/gửi lại; đối chiếu hóa đơn và xử lý sai sót bằng quy trình riêng. |
| Reversed/Refunded | Có ghi nợ rồi hoàn | Có giao dịch hoàn/đảo xác nhận | Ghi nhận cả khoản chi và khoản hoàn; chỉ thanh toán lại theo quyết định mới. |

Nếu phản hồi không đủ rõ để phân biệt Returned với Processing, coi trạng thái là Unknown cho đến khi có bằng chứng. Không tự diễn giải mã lỗi hoặc trạng thái kỹ thuật của middleware thành kết quả thanh toán cuối.

## 4. Nội dung phải kiểm tra trên một dòng bị trả

### 4.1. Xác định chính xác dòng và nguyên nhân

Thu thập tối thiểu:

- Mã lô, mã dòng và mã lệnh gốc.
- Hệ thống gửi, tài khoản nguồn và thời điểm gửi.
- Mã người thụ hưởng/đối tác và tài khoản đích theo dữ liệu đã được che phù hợp.
- Số hóa đơn, tham chiếu công nợ, số tiền và tiền tệ.
- Mã phản hồi ngân hàng, mô tả lỗi và thời điểm trả.
- Trạng thái cuối của dòng và bằng chứng không ghi nợ.
- Lịch sử sửa, người lập, người duyệt và phiên bản payload.

Không dùng tên nhà cung cấp hoặc số tiền đơn lẻ để xác định dòng cần sửa. Một nhà cung cấp có thể có nhiều hóa đơn cùng số tiền; một lô có thể có nhiều dòng cho cùng đối tác.

### 4.2. Phân loại loại sai thông tin

| Nhóm lỗi | Ví dụ | Cần xác minh với |
|---|---|---|
| Mã thụ hưởng | Mã beneficiary không tồn tại hoặc không khớp hồ sơ ngân hàng. | Danh mục thụ hưởng đã duyệt và ngân hàng. |
| Tên người thụ hưởng | Tên trên lệnh khác tên tài khoản đã xác minh. | Hồ sơ pháp lý và nguồn xác minh được đăng ký. |
| Tài khoản nhận | Số tài khoản không hợp lệ hoặc không thuộc đúng đối tác. | Kênh xác minh độc lập theo chính sách. |
| Ngân hàng/chi nhánh | Mã ngân hàng, routing hoặc chi nhánh không đúng. | Danh mục ngân hàng và thông tin được xác nhận. |
| Tiền tệ | Currency không được hỗ trợ hoặc không phù hợp tài khoản. | Treasury/Finance và ngân hàng. |
| Số tiền/định dạng | Precision, dấu thập phân hoặc giới hạn giao dịch sai. | Hóa đơn, công nợ và đặc tả ngân hàng. |
| Tham chiếu hóa đơn | Số hóa đơn hoặc mã đối chiếu không đúng. | AP và chứng từ gốc. |
| Trạng thái/điều kiện | Người thụ hưởng bị khóa, lệnh trùng hoặc tài khoản không được phép nhận. | Owner dữ liệu, AP/Compliance và ngân hàng theo trường hợp. |

Không gộp “mã thụ hưởng sai” với “tài khoản ngân hàng sai”. Mã thụ hưởng có thể là mã định danh do ngân hàng/định dạng thanh toán yêu cầu; tài khoản nhận là thông tin tài chính khác. Sửa đúng trường bị lỗi và xác minh mọi thuộc tính liên quan theo nguồn có thẩm quyền.

### 4.3. Kiểm tra công nợ trước khi lập lệnh thay thế

Trước khi tạo lại dòng bị trả, AP cần xác nhận:

- Hóa đơn còn mở và chưa được thanh toán bằng kênh khác.
- Không có lệnh khác đang xử lý cho cùng hóa đơn/số tiền.
- Khoản công nợ chưa bị ghi giảm, bù trừ hoặc giữ lại.
- Số tiền thanh toán phù hợp số dư còn phải trả và điều khoản.
- Tham chiếu gốc được giữ để truy vết lệnh cũ.
- Lệnh thay thế không làm tăng tổng công nợ hoặc tạo thêm hóa đơn.

Nếu ngân hàng đã ghi nợ, không lập lại khoản phải trả đã thanh toán. Nếu ngân hàng xác nhận trả lệnh và không ghi nợ, hóa đơn có thể tiếp tục ở trạng thái chưa thanh toán, nhưng cần đối chiếu trước khi tạo lệnh mới.

## 5. Điều kiện được phép sửa thông tin thụ hưởng

### 5.1. Điều kiện bắt buộc

Chỉ cho phép sửa thông tin thụ hưởng khi tất cả điều kiện phù hợp dưới đây được đáp ứng:

1. Dòng cũ có trạng thái cuối Returned/Rejected, hoặc ngân hàng xác nhận bằng văn bản/kênh chính thức rằng lệnh chưa thực hiện và đã đóng.
2. Đã kiểm tra sao kê và không có khoản ghi nợ tương ứng; nếu có ghi nợ thì chuyển sang quy trình hoàn/thu hồi, không sửa để gửi lại.
3. Xác định đúng trường sai và lý do ngân hàng trả.
4. Giá trị mới được xác minh qua nguồn độc lập đã đăng ký, không dựa riêng vào email, tin nhắn hoặc cuộc gọi đến bất ngờ.
5. Hồ sơ đối tác và tài khoản nhận tiền được kiểm tra về pháp nhân, quyền sở hữu và trạng thái hiệu lực.
6. Người yêu cầu, người xác minh và người phê duyệt được phân tách theo SoD.
7. Lệnh mới có mã riêng, tham chiếu lệnh cũ, giữ nguyên chứng từ gốc và được duyệt lại.
8. Có validation, log, kiểm tra duplicate và đối soát sau khi ngân hàng xử lý.

Nếu thiếu một điều kiện trọng yếu, giữ trạng thái chờ xác minh hoặc khóa thanh toán. Không dùng thao tác sửa tay trong file gửi ngân hàng để vượt workflow dữ liệu chủ.

### 5.2. Xác minh qua nguồn độc lập

Khi có yêu cầu đổi tài khoản hoặc mã thụ hưởng:

- Liên hệ đối tác qua đầu mối đã đăng ký trước đó trong hồ sơ, không dùng số điện thoại hoặc đường dẫn chỉ xuất hiện trong yêu cầu thay đổi.
- Yêu cầu chứng từ/hồ sơ theo chính sách của doanh nghiệp.
- So khớp tên pháp lý, mã đăng ký, ngân hàng, tài khoản và phạm vi pháp nhân.
- Ghi lại người xác minh, kênh, thời điểm, bằng chứng và kết quả.
- Nếu có nghi ngờ giả mạo, giữ khóa thanh toán và chuyển Compliance/Finance xử lý.

Ví dụ trong nhánh thương mại, NCC-08 có mã đăng ký DK08 và tài khoản thử TK08 đã được xác minh. Hồ sơ mới NCC-88 có cùng DK08 nhưng khai tài khoản khác. Không cấp mã mới hoặc đổi tài khoản chỉ dựa vào hồ sơ tự gửi; phải chuyển xác minh qua đầu mối đã đăng ký và tách người yêu cầu, người xác minh, trưởng mua phê duyệt. Trong tình huống này, hồ sơ đổi ngân hàng bị bác và tiếp tục dùng tài khoản cũ đã xác minh. Người đề nghị không được tự gỡ khóa thanh toán.

### 5.3. Phân biệt sửa mã thụ hưởng với thay đổi tài khoản ngân hàng

Một phản hồi “sai mã thụ hưởng” không tự động cho phép thay tài khoản ngân hàng. Cần xác định:

- Mã thụ hưởng có phải mã do ngân hàng cấp hay mã đối tác nội bộ?
- Mã đó có gắn với một tài khoản đã xác minh hay không?
- Lỗi nằm ở payload, crosswalk hay dữ liệu chủ?
- Tài khoản nhận có thay đổi thật hay chỉ mã tham chiếu bị sai?
- Sửa mã có làm thay đổi người nhận tiền hoặc phạm vi pháp nhân không?

Nếu chỉ sai mapping mã thụ hưởng, cập nhật crosswalk sau khi xác minh. Nếu tài khoản thực sự thay đổi, áp dụng quy trình thay đổi dữ liệu ngân hàng có kiểm soát rủi ro cao. Hai loại thay đổi không được xử lý như nhau.

## 6. Phân tách nhiệm vụ và quyền phê duyệt

### 6.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Người lập lệnh (NV-LAP) | Chọn hóa đơn đã đến hạn/đủ điều kiện, lập lô và kiểm tra dữ liệu ban đầu. |
| Người duyệt (NV-DUYET) | Kiểm tra tổng lô, từng dòng, người thụ hưởng, số tiền và phê duyệt trước gửi. |
| AP/Finance | Xác nhận hóa đơn, công nợ còn mở, khoản đã thanh toán và hạch toán. |
| Data owner/vendor master | Chịu trách nhiệm định nghĩa và tính đúng của hồ sơ thụ hưởng theo miền. |
| Người xác minh độc lập | Xác minh thay đổi thông tin tài chính qua nguồn đã đăng ký. |
| Treasury/Payment operations | Gửi lệnh, tra cứu trạng thái ngân hàng, xử lý sao kê và đối soát. |
| IT/Integration support | Quản lý kết nối, message ID, retry, log và trạng thái interface. |
| Compliance/Control | Rà soát trường hợp nghi ngờ gian lận hoặc ngoại lệ rủi ro cao. |
| Quản lý có thẩm quyền | Phê duyệt ngoại lệ, mở khóa hoặc chấp nhận rủi ro theo chính sách. |

### 6.2. Ma trận trách nhiệm rút gọn

| Hoạt động | Người lập | Người xác minh | Người duyệt | Treasury/AP |
|---|---|---|---|---|
| Chọn hóa đơn và lập dòng | R | C | I | C |
| Kiểm tra công nợ | R | C | A/C | R |
| Thay đổi mã thụ hưởng | R đề nghị | R xác minh | A | C |
| Duyệt lô thanh toán | C | I | A | R thực hiện sau duyệt |
| Tra cứu dòng mất phản hồi | I | C | I | A/R |
| Đối chiếu sao kê | I | I | I | A/R |
| Xử lý ngoại lệ nghi ngờ gian lận | I | C | A theo thẩm quyền | R phối hợp |

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông báo. Ma trận thực tế phải phù hợp chính sách doanh nghiệp. Người tạo hoặc đề nghị thay đổi không được tự xác minh và tự phê duyệt thông tin thụ hưởng của chính thay đổi đó.

### 6.3. Duyệt tổng và duyệt từng dòng

Người duyệt cần kiểm tra:

- Tổng tiền lô và số lượng dòng.
- Từng người thụ hưởng, mã đối tác và tài khoản đã xác minh.
- Hóa đơn gốc, số tiền còn mở và currency.
- Dòng bị sửa có tham chiếu đến lệnh bị trả hay không.
- Lệnh có nguy cơ trùng với lệnh đang xử lý/đã thực hiện không.
- Phiên bản dữ liệu và payload được duyệt có khớp bản gửi không.

Nếu bất kỳ trường trọng yếu nào thay đổi sau phê duyệt, approval cũ không tự động bao phủ nội dung mới. Phải thu hồi/đánh dấu hết hiệu lực và yêu cầu duyệt lại.

## 7. Quy trình xử lý dòng bị trả

### 7.1. Tiếp nhận và cách ly dòng lỗi

Khi ngân hàng trả một dòng:

1. Ghi nhận mã lô, mã lệnh, mã phản hồi, thời điểm và nội dung lỗi.
2. Chuyển dòng sang Returned/Rejected theo mapping trạng thái đã được duyệt.
3. Cách ly dòng để không tự động retry.
4. Kiểm tra có ghi nợ hay không và xác nhận ngân hàng đã đóng lệnh.
5. Đối chiếu hóa đơn/công nợ và các lệnh khác cùng tham chiếu.
6. Gán owner xử lý và thời hạn.

### 7.2. Xác minh và sửa nguyên nhân

Người xử lý phải xác định lỗi thuộc dữ liệu chủ, mapping, định dạng, quyền hay quy tắc ngân hàng. Sửa tại nguồn có thẩm quyền, giữ giá trị cũ và giá trị mới, lý do, người xác minh, người duyệt và thời điểm. Nếu lỗi do crosswalk, cập nhật phiên bản mapping và kiểm thử các dòng bị ảnh hưởng khác.

Không chỉ sửa payload đã xuất ra file mà không cập nhật dữ liệu chủ/crosswalk nếu nguyên nhân nằm ở đó. Cách sửa tạm trong file có thể khiến lần thanh toán sau lặp lại lỗi.

### 7.3. Tạo lệnh mới có liên kết

Sau khi điều kiện sửa được đáp ứng:

- Giữ dòng cũ ở trạng thái Returned/Rejected.
- Tạo instruction ID mới cho lần thanh toán mới.
- Ghi original instruction reference đến lệnh cũ.
- Giữ tham chiếu hóa đơn và khoản phải trả.
- Dùng dữ liệu thụ hưởng đã xác minh.
- Chỉ đưa dòng lỗi vào lô mới nếu thiết kế và ngân hàng yêu cầu.
- Chạy lại validation, phê duyệt và gửi theo quy trình.

Không thay thế âm thầm nội dung dòng cũ hoặc dùng lại mã lệnh cũ theo cách làm mất lịch sử. Việc tạo lệnh mới phải cho phép người kiểm toán nhìn thấy chuỗi: lệnh gốc bị trả → nguyên nhân → xác minh/sửa → lệnh thay thế → kết quả ngân hàng.

## 8. Quy trình xử lý dòng mất phản hồi

### 8.1. Không suy luận thất bại từ timeout

Timeout có thể xảy ra:

- Trước khi ngân hàng nhận lệnh.
- Sau khi ngân hàng nhận nhưng trước khi xử lý.
- Sau khi ngân hàng thực hiện nhưng trước khi phản hồi về ERP.
- Ở middleware hoặc mạng nội bộ dù ngân hàng đã xử lý bình thường.

Do đó, retry trực tiếp có thể gây chuyển tiền hai lần.

### 8.2. Các bước tra cứu

1. Đóng băng thao tác retry tự động cho dòng đang Unknown.
2. Lấy instruction ID, batch ID, amount, beneficiary, timestamp và reference gốc.
3. Tra cứu trạng thái qua API/portal/kênh chính thức theo đúng mã lệnh.
4. Kiểm tra sao kê tại cửa sổ thời gian phù hợp.
5. Ghép giao dịch theo mã ngân hàng, số tiền, tiền tệ, tài khoản và tham chiếu; không ghép chỉ bằng số tiền.
6. Nếu chưa có bằng chứng, yêu cầu ngân hàng xác nhận trạng thái và tiếp tục giữ lệnh ở Pending.
7. Chỉ khi ngân hàng xác nhận lệnh chưa thực hiện và đã đóng mới đánh giá việc tạo lệnh thay thế.

Nếu sao kê ghi nợ, đánh dấu Executed và đối chiếu đúng một lần. Nếu ngân hàng xác nhận lệnh đang xử lý, tiếp tục chờ. Nếu ngân hàng xác nhận không thực hiện và lệnh đã đóng, mới chuyển sang luồng sửa/tạo lệnh mới.

### 8.3. Không gửi lại cả lô

Nếu lô có nhiều dòng và chỉ một dòng chưa rõ kết quả, không gửi lại toàn bộ file. Phải tách trạng thái từng dòng và chỉ xử lý dòng đủ điều kiện. Gửi lại cả lô có thể trả tiền lần hai cho những dòng đã thực hiện.

## 9. Đối chiếu sao kê và ngăn xử lý thông báo trùng

### 9.1. Khóa đối chiếu giao dịch ngân hàng

Ưu tiên dùng mã giao dịch hoặc reference duy nhất do ngân hàng cung cấp. Nếu không có, dùng tổ hợp thuộc tính đã được quy định và xác minh:

- Tài khoản nguồn.
- Mã giao dịch ngân hàng hoặc payment reference.
- Ngày giá trị/ngày hạch toán.
- Số tiền và tiền tệ.
- Người thụ hưởng hoặc mã thụ hưởng.
- Mã lệnh gốc và mã lô.

Số tiền và ngày đơn lẻ không đủ để xác định duy nhất một giao dịch. Khi có nhiều kết quả gần giống, giữ trạng thái chờ đối soát thủ công.

### 9.2. Xử lý thông báo sao kê bị gửi lặp

Ngân hàng hoặc middleware có thể gửi lại cùng thông báo. Consumer phải nhận diện cùng một giao dịch sao kê và không tạo bút toán ghi nợ lần thứ hai.

Quy tắc:

- Lưu statement ID/transaction reference của ngân hàng.
- Lưu message ID và thời điểm nhận thông báo.
- Kiểm tra giao dịch đã được import/hạch toán chưa.
- Cùng reference và cùng nội dung: ghi nhận là duplicate notification, không hạch toán lại.
- Cùng reference nhưng số tiền/ngày/nội dung khác: đưa vào exception, không tự ghi đè.
- Nếu không có reference duy nhất: áp dụng quy tắc matching được phê duyệt và yêu cầu xác nhận khi không đủ chắc chắn.

### 9.3. Đối chiếu ngân hàng với AP

Với mỗi khoản ghi nợ, xác nhận:

- Có một lệnh đã được duyệt.
- Có một hoặc nhiều hóa đơn được tham chiếu đúng.
- Tổng số tiền khớp lệnh và công nợ.
- Khoản phải trả được giảm đúng một lần.
- Không có lệnh khác đang xử lý cho cùng hóa đơn.
- Sao kê được hạch toán đúng tài khoản tiền và phí (nếu có).

Nếu một lệnh gộp thanh toán nhiều hóa đơn, phải phân bổ khoản ghi nợ về đúng các hóa đơn theo danh sách lệnh đã duyệt. Không coi toàn bộ số tiền là thanh toán cho một hóa đơn chỉ vì cùng nhà cung cấp.

## 10. Mô phỏng PAY-08: phân loại P1 và P2

### 10.1. Dữ kiện của lô

Trong nhánh thực hành thương mại TM-08, ngày **18/06/2026**, NV-LAP lập lô PAY-08 gồm hai dòng. NV-DUYET kiểm tra tổng **11.000.000 VND** và phê duyệt trước khi gửi. Dữ liệu là giả lập trong môi trường thử; không dùng tài khoản ngân hàng thật.

| Dòng | Người thụ hưởng | Hóa đơn | Số tiền | Mục đích |
|---|---|---|---:|---|
| P1 | NCC-08 | IV-81 và IV-82 | 10.000.000 VND | Thanh toán hai hóa đơn mua hàng: 6.000.000 và 4.000.000. |
| P2 | VC-01 | IN-08 | 1.000.000 VND | Thanh toán hóa đơn cước mua. |
| **Tổng** | | | **11.000.000 VND** | Hai dòng được duyệt trước gửi. |

Mẫu dữ liệu dòng gồm mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc. Các mã trên là mã thử để học quy trình.

### 10.2. Nhật ký phản hồi

| Giờ | Sự kiện | Kết luận ban đầu |
|---|---|---|
| 09:00 | ACK-08 xác nhận ngân hàng đã nhận tệp. | Chỉ xác nhận tiếp nhận ở cấp tệp; P1/P2 còn chờ kết quả từng dòng. |
| 09:03 | Mất phản hồi P1; P2 bị trả do sai mã thụ hưởng. | P1 = Unknown/Pending; P2 = Returned/Rejected nếu phản hồi là kết quả cuối. |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1. | P1 đã thực hiện; không gửi lại. Ghép với IV-81 và IV-82. |
| 10:00 | Sửa mã VC-01, duyệt lô PAY-08R chỉ có P2R tham chiếu P2. | P2 cũ giữ trạng thái Returned; P2R là lệnh mới sau xác minh và duyệt. |
| 10:15 | Sao kê BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại. | Ghi nhận BK-82 một lần; thông báo lặp không tạo bút toán thứ hai. |

### 10.3. Phân loại P1: mất phản hồi nhưng đã ghi nợ

P1 gồm hai hóa đơn NCC-08:

- IV-81: 6.000.000 VND.
- IV-82: 4.000.000 VND.
- Tổng P1: 6.000.000 + 4.000.000 = **10.000.000 VND**.

Ở 09:03, phản hồi P1 bị mất nên trạng thái tạm thời là Unknown. Không được kết luận ngân hàng chưa thanh toán và không được gửi lại P1. Tại 09:10, sao kê BK-81 ghi nợ 10.000.000 cho P1. Khi đối chiếu đúng mã tham chiếu và hai hóa đơn, P1 được xác nhận Executed/Paid và sau đó Reconciled.

Hành động đúng:

1. Giữ log timeout và trạng thái Unknown ban đầu.
2. Lưu BK-81 làm bằng chứng ghi nợ.
3. Ghép BK-81 với P1, IV-81 và IV-82.
4. Giảm công nợ NCC-08 đúng 10.000.000 một lần.
5. Đóng điều tra trạng thái P1 sau khi đối soát.
6. Không gửi lại P1 và không gửi lại toàn bộ PAY-08.

Không coi việc nhận ACK-08 là bằng chứng P1 đã trả tiền; bằng chứng thực hiện trong nhánh này là sao kê BK-81 cùng tham chiếu phù hợp.

### 10.4. Phân loại P2: bị trả do sai mã thụ hưởng

P2 là khoản 1.000.000 VND thanh toán hóa đơn IN-08 cho VC-01. Ngân hàng trả P2 vì sai mã thụ hưởng. Đây là kết quả khác với P1 mất phản hồi.

Trước khi sửa, Treasury/AP phải:

1. Lưu phản hồi Returned và mã lỗi của P2.
2. Xác nhận P2 không bị ghi nợ và ngân hàng đã đóng lệnh.
3. Kiểm tra IN-08 còn phải trả 1.000.000, chưa có lệnh khác thanh toán.
4. Xác minh mã thụ hưởng đúng của VC-01 từ hồ sơ đã duyệt và nguồn đáng tin cậy.
5. Nếu thay đổi liên quan đến dữ liệu chủ người thụ hưởng, thực hiện workflow xác minh và phê duyệt độc lập.
6. Giữ nguyên P2 trong lịch sử ở trạng thái Returned.

Sau đó lập PAY-08R chỉ gồm một dòng P2R, số tiền 1.000.000 VND, tham chiếu P2 và IN-08. Người có thẩm quyền duyệt lô mới trước khi gửi. Không thêm lại P1 vào PAY-08R vì P1 đã được xác nhận thanh toán.

### 10.5. Phân loại BK-82 và thông báo lặp

Lúc 10:15, sao kê BK-82 ghi nợ 1.000.000 VND cho P2R. Cùng thông báo này được gửi lại. Hệ thống phải nhận diện đó là thông báo lặp của cùng giao dịch, lưu dấu lần nhận nhưng chỉ ghi nhận một giao dịch ngân hàng và một lần giảm công nợ IN-08.

Sau đối chiếu:

- P2 vẫn là dòng bị trả, được giữ lịch sử.
- P2R là lệnh thay thế đã thực hiện.
- BK-82 là bằng chứng ghi nợ duy nhất cho P2R.
- IN-08 được thanh toán một lần.

### 10.6. Kết quả cuối PAY-08

| Chứng từ ngân hàng | Lệnh liên quan | Nội dung | Ghi nợ (VND) | Số lần ghi nhận |
|---|---|---|---:|---:|
| BK-81 | P1 | IV-81 + IV-82 của NCC-08 | 10.000.000 | 1 |
| BK-82 | P2R | IN-08 của VC-01 | 1.000.000 | 1 |
| **Tổng** | | | **11.000.000** | **2 giao dịch duy nhất** |

Kiểm tra số học: 10.000.000 + 1.000.000 = **11.000.000 VND**. Thông báo BK-82 gửi lặp không làm tổng tăng lên 12.000.000. P2 bị trả không tạo khoản ghi nợ; P1 mất phản hồi nhưng đã được ngân hàng thực hiện.

## 11. Hạch toán và trạng thái công nợ sau đối soát

### 11.1. Nguyên tắc hạch toán

Khi thanh toán được ngân hàng thực hiện và được đối chiếu:

- Ghi giảm tiền gửi ngân hàng theo số tiền ghi nợ.
- Ghi giảm khoản phải trả đúng nhà cung cấp/hóa đơn.
- Giữ liên kết từ sao kê đến lệnh thanh toán và hóa đơn.
- Không ghi nhận chi phí lần nữa nếu chi phí/hóa đơn đã được ghi nhận trước đó.

Với PAY-08:

- P1 ghi giảm AP NCC-08 tổng 10.000.000, phân bổ IV-81 6.000.000 và IV-82 4.000.000.
- P2R ghi giảm AP VC-01 1.000.000 cho IN-08.
- Tổng tiền gửi giảm 11.000.000.
- Thông báo sao kê BK-82 lặp không tạo thêm bút toán.

### 11.2. Trạng thái hóa đơn

| Hóa đơn | Giá trị | Lệnh thanh toán | Trạng thái sau đối soát |
|---|---:|---|---|
| IV-81 | 6.000.000 | P1 / BK-81 | Đã thanh toán theo phần được đối chiếu. |
| IV-82 | 4.000.000 | P1 / BK-81 | Đã thanh toán theo phần được đối chiếu. |
| IN-08 | 1.000.000 | P2 bị trả; P2R / BK-82 | P2 không thanh toán; P2R thanh toán thành công. |

Không đóng IN-08 chỉ vì P2 đã được gửi. Chỉ cập nhật Paid khi P2R có kết quả thực hiện và sao kê khớp.

### 11.3. Phân biệt phí và tiền hóa đơn

Nếu ngân hàng thu phí, phải nhận diện riêng dòng phí, tiền tệ và tài khoản hạch toán. Không cộng phí vào số tiền thanh toán hóa đơn nếu hợp đồng và chứng từ không quy định như vậy. Trong PAY-08, giả định không có phí hoặc chênh lệch; tổng ghi nợ chỉ gồm 10.000.000 và 1.000.000 VND.

## 12. Nhật ký, bằng chứng và khả năng truy vết

Mỗi dòng cần giữ lịch sử:

- Batch ID, instruction ID, original instruction reference và replacement reference.
- Invoice ID, vendor/payee ID và mã thụ hưởng theo phiên bản đã duyệt.
- Số tiền, tiền tệ và tài khoản nguồn đã che phù hợp.
- Người lập, người xác minh, người duyệt và thời điểm.
- Payload hash/version, thời điểm gửi, ACK và phản hồi từng dòng.
- Trạng thái trước/sau, mã lỗi và lý do chuyển trạng thái.
- Tra cứu ngân hàng, sao kê, statement transaction reference.
- Lần retry, replay, sửa, tạo lệnh thay thế và kết quả.
- Bằng chứng đối chiếu công nợ và bút toán.

Không ghi toàn bộ số tài khoản hoặc thông tin xác thực vào log thông thường. Dùng phân quyền, che dữ liệu và chính sách lưu trữ phù hợp.

### 12.1. Chuỗi truy vết cho một dòng bị trả

Một hồ sơ có thể được truy vết theo chuỗi:

~~~~text
Invoice / AP open item
  -> Original payment instruction P2
  -> Bank response: Returned (wrong beneficiary code)
  -> Verification evidence and approved correction
  -> Replacement instruction P2R (references P2)
  -> Bank statement transaction BK-82
  -> AP clearing for IN-08
~~~~

Với dòng mất phản hồi P1, chuỗi khác:

~~~~text
Invoices IV-81 + IV-82
  -> Payment instruction P1
  -> Response timeout / Unknown
  -> Bank statement BK-81 confirms debit
  -> Reconciliation to P1 and both invoices
  -> No resend
~~~~

Hai chuỗi không được gộp thành một loại lỗi. P1 được xác nhận qua sao kê; P2 được trả và cần một lệnh thay thế sau khi sửa.

## 13. KPI và kiểm soát vận hành

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ dòng bị trả | Số dòng Returned/Rejected / tổng dòng gửi. | Theo dõi chất lượng dữ liệu và cấu hình thanh toán. |
| Tỷ lệ Unknown quá SLA | Dòng Unknown quá thời hạn tra cứu / tổng dòng Unknown. | Phát hiện rủi ro gửi trùng hoặc công nợ chưa rõ. |
| Tỷ lệ thanh toán trùng | Số khoản bị ghi nợ trùng cho cùng nghĩa vụ. | Chỉ số rủi ro cần hướng về 0. |
| Tỷ lệ khớp sao kê | Dòng thanh toán khớp statement reference/amount/payee / tổng dòng cần đối chiếu. | Đo chất lượng reconciliation. |
| Thời gian xử lý dòng bị trả | Từ lúc nhận lỗi đến khi đóng hoặc tạo lệnh thay thế hợp lệ. | Theo dõi hiệu quả xử lý ngoại lệ. |
| Tỷ lệ thay đổi thụ hưởng đủ bằng chứng | Thay đổi có xác minh độc lập và phê duyệt / tổng thay đổi. | Kiểm soát gian lận thay đổi tài khoản. |
| Tỷ lệ thông báo trùng không gây hạch toán trùng | Duplicate notification được nhận diện đúng / tổng notification trùng. | Đánh giá idempotency sao kê. |
| Tỷ lệ đối chiếu AP đúng | Khoản thanh toán được phân bổ đúng hóa đơn / tổng khoản đã thực hiện. | Bảo đảm công nợ và báo cáo chính xác. |

KPI phải được phân nhóm theo ngân hàng, loại thanh toán, nguyên nhân trả và mức độ. Không tối ưu tỷ lệ thanh toán thành công bằng cách bỏ qua kiểm tra người thụ hưởng hoặc tự động retry dòng chưa rõ kết quả.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Coi timeout là thất bại. | Gửi lại lệnh đã được ngân hàng thực hiện. | Chuyển Unknown, tra cứu mã lệnh và sao kê trước. |
| Coi ACK cấp lô là mọi dòng đã thanh toán. | Đóng công nợ quá sớm hoặc bỏ qua dòng bị trả. | Theo dõi kết quả từng instruction. |
| Gửi lại toàn bộ lô khi một dòng bị lỗi. | Thanh toán trùng cho các dòng đã thành công. | Tách trạng thái và chỉ lập lệnh thay thế cho dòng đủ điều kiện. |
| Sửa payload mà không xác minh dữ liệu thụ hưởng. | Chuyển tiền đến sai tài khoản hoặc đối tượng giả mạo. | Xác minh qua nguồn độc lập và phê duyệt tách nhiệm vụ. |
| Dùng cùng mã lệnh cho lần gửi mới. | Mất lịch sử và khó phát hiện duplicate. | Tạo instruction ID mới, liên kết original reference. |
| Cho người yêu cầu tự duyệt thay đổi tài khoản. | Rủi ro gian lận nội bộ hoặc giả mạo nhà cung cấp. | Tách requester, verifier và approver. |
| Coi thông báo sao kê gửi lặp là giao dịch mới. | Ghi nợ và giảm AP hai lần. | Idempotency theo statement transaction reference. |
| Đóng hóa đơn khi lệnh mới chỉ được gửi. | Công nợ báo Paid dù ngân hàng chưa chuyển tiền. | Chỉ clearing sau bằng chứng thực hiện và reconciliation. |
| Xóa lệnh cũ bị trả. | Mất audit trail và không giải thích được chuỗi xử lý. | Giữ trạng thái Returned và liên kết lệnh thay thế. |

## 15. Bài tập thực hành và tự đối chiếu

### 15.1. Đề bài PAY-08

Ngày 18/06/2026, NV-LAP lập PAY-08 gồm:

- P1: trả NCC-08 hai hóa đơn IV-81 6.000.000 VND và IV-82 4.000.000 VND, tổng 10.000.000.
- P2: trả VC-01 hóa đơn IN-08 1.000.000 VND.
- NV-DUYET kiểm tra và phê duyệt tổng lô 11.000.000 VND trước khi gửi.

Nhật ký:

- 09:00: ACK-08 xác nhận ngân hàng đã nhận tệp.
- 09:03: mất phản hồi P1; P2 bị trả do sai mã thụ hưởng.
- 09:10: sao kê BK-81 ghi nợ 10.000.000 cho P1.
- 10:00: sau sửa mã VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2.
- 10:15: BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại.

Trong dữ liệu chủ, NCC-08 có hồ sơ đã xác minh; hồ sơ NCC-88 có cùng mã đăng ký nhưng khai tài khoản khác và phải qua xác minh độc lập. Trong tình huống này, yêu cầu đổi ngân hàng bị bác và tiếp tục dùng tài khoản cũ đã xác minh. Người yêu cầu, người xác minh và người duyệt phải tách biệt.

Hãy trả lời:

1. Sau ACK-08, trạng thái P1 và P2 cần được phân loại thế nào?
2. Vì sao không được gửi lại P1 lúc 09:03? Bằng chứng nào làm rõ kết quả?
3. Điều kiện nào phải đạt trước khi sửa P2 và tạo P2R?
4. Vì sao PAY-08R chỉ chứa P2R, không chứa P1?
5. Xử lý thông báo BK-82 bị gửi lặp ra sao?
6. Tổng ghi nợ ngân hàng và cách phân bổ về ba hóa đơn là bao nhiêu?
7. Ai được lập, xác minh, phê duyệt và đối chiếu?
8. Vì sao không được chấp nhận tài khoản mới của NCC-88 chỉ dựa trên hồ sơ tự gửi?

### 15.2. Gợi ý tự đối chiếu

1. ACK-08 chỉ xác nhận tiếp nhận tệp. P1 là Unknown/Pending vì mất phản hồi; P2 là Returned/Rejected do có phản hồi trả dòng.
2. P1 có thể đã được thực hiện dù phản hồi bị mất. BK-81 lúc 09:10 ghi nợ 10.000.000 và khớp P1; do đó không gửi lại. Đối chiếu P1 với IV-81 và IV-82.
3. Phải có phản hồi cuối Returned, xác nhận không ghi nợ và lệnh gốc đã đóng; xác minh đúng mã thụ hưởng qua hồ sơ/nguồn đáng tin cậy; IN-08 còn mở và chưa có lệnh khác; sửa theo workflow, tạo ID mới, tham chiếu P2 và được duyệt độc lập.
4. P1 đã được thực hiện và có BK-81. Đưa P1 vào PAY-08R sẽ có nguy cơ trả lần hai. PAY-08R chỉ xử lý nghĩa vụ của P2 bị trả.
5. Dùng statement transaction reference để nhận diện cùng giao dịch BK-82; ghi nhận một lần, đánh dấu thông báo sau là duplicate notification và không tạo bút toán thứ hai.
6. Tổng ghi nợ = 10.000.000 + 1.000.000 = **11.000.000 VND**. IV-81 được thanh toán 6.000.000; IV-82 được thanh toán 4.000.000; IN-08 được thanh toán 1.000.000 qua P2R. P2 không tạo ghi nợ.
7. NV-LAP lập; người xác minh độc lập kiểm tra thông tin thụ hưởng; NV-DUYET phê duyệt; Treasury tra cứu trạng thái và đối chiếu sao kê; AP/Finance xác nhận hóa đơn và clearing.
8. NCC-88 có cùng mã đăng ký DK08 nhưng tài khoản khác, tạo rủi ro giả mạo hoặc thay đổi dữ liệu chưa xác thực. Phải liên hệ đầu mối đã đăng ký, kiểm tra hồ sơ và tách người đề nghị/xác minh/phê duyệt. Trong nhánh này thay đổi bị bác, tiếp tục dùng tài khoản cũ đã xác minh.

## 16. Checklist trước khi sửa hoặc gửi lại

- [ ] Đã phân biệt trạng thái lô với trạng thái từng dòng.
- [ ] Đã phân loại Returned/Rejected, Unknown, Processing, Executed hoặc Reversed bằng bằng chứng.
- [ ] Với dòng Unknown, đã tra cứu mã lệnh gốc và sao kê; chưa retry khi chưa rõ.
- [ ] Với dòng Returned, đã xác nhận lệnh đóng và không có ghi nợ tương ứng.
- [ ] Đã xác định chính xác trường sai và mã lỗi ngân hàng.
- [ ] Đã kiểm tra hóa đơn còn mở, số tiền và không có lệnh thanh toán khác.
- [ ] Thông tin thụ hưởng được xác minh qua nguồn độc lập đã đăng ký.
- [ ] Người yêu cầu, người xác minh và người phê duyệt được phân tách.
- [ ] Thay đổi dữ liệu chủ/crosswalk có version, bằng chứng và approval.
- [ ] Lệnh mới có instruction ID mới và tham chiếu lệnh gốc.
- [ ] Chỉ dòng đủ điều kiện được đưa vào lô mới; không gửi lại cả lô.
- [ ] Validation và phê duyệt được thực hiện lại sau khi sửa.
- [ ] Sao kê được deduplicate theo reference; thông báo lặp không hạch toán lần hai.
- [ ] Khoản ghi nợ được phân bổ đúng hóa đơn và giảm AP đúng một lần.
- [ ] Log, phản hồi ngân hàng, sao kê, approval và reconciliation được lưu.

**Điểm cần ghi nhớ:** Một dòng bị trả và một dòng mất phản hồi là hai tình huống khác nhau. Dòng bị trả chỉ được sửa sau khi xác nhận lệnh không được thực hiện, dữ liệu thụ hưởng được xác minh và lệnh thay thế được phê duyệt độc lập. Dòng mất phản hồi phải được tra cứu trước, vì ngân hàng có thể đã ghi nợ. Với PAY-08, P1 đã được thanh toán qua BK-81; P2 bị trả và được thay bằng P2R; BK-82 chỉ được hạch toán một lần dù thông báo lặp. Giữ nguyên lệnh gốc, liên kết lệnh thay thế và đối chiếu từng hóa đơn giúp tránh thanh toán trùng và duy trì dấu vết kiểm toán.
