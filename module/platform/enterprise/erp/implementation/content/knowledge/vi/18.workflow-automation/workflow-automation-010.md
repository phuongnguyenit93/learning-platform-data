# Thực hành luồng hóa đơn có AI đề xuất và workflow phê duyệt, gồm từ chối, gửi lại sau lỗi và kiểm chứng không ghi nhận trùng

## 1. Mục tiêu của luồng hóa đơn có AI hỗ trợ

Trong dự án **ERP_IMPLEMENTATION**, hóa đơn nhà cung cấp đi qua nhiều bước: tiếp nhận chứng từ, trích xuất dữ liệu, đối chiếu đơn mua và nhận hàng, kiểm tra điều kiện, phê duyệt, ghi nhận công nợ và chuyển sang thanh toán. AI có thể hỗ trợ đọc hóa đơn, phân loại, gợi ý nhà cung cấp, ghép chứng từ và đề xuất tài khoản hoặc trung tâm chi phí. Workflow điều phối người thực hiện, điều kiện kiểm soát, trạng thái, từ chối, gửi lại và xử lý lỗi.

Hai cơ chế có vai trò khác nhau:

- **AI đưa ra đề xuất có căn cứ** từ nội dung chứng từ, dữ liệu ERP và quy tắc được cung cấp. Đề xuất có thể sai, thiếu hoặc không chắc chắn.
- **Workflow thực thi quy trình đã được phê duyệt**: xác định ai kiểm tra, ai có quyền duyệt, khi nào được ghi sổ và phải xử lý thế nào khi bị từ chối hoặc xảy ra lỗi.

AI không tự trở thành người phê duyệt nghiệp vụ. Việc trích xuất đúng số hóa đơn không chứng minh hóa đơn hợp lệ; việc AI gợi ý khớp PO không chứng minh hàng đã nhận; điểm tin cậy cao không thay thế quyền phê duyệt, kiểm soát phân nhiệm hoặc đối soát.

Bài thực hành này đi qua một luồng hoàn chỉnh, gồm:

1. Tiếp nhận hóa đơn và lưu bản gốc.
2. Dùng AI trích xuất, phân loại và gợi ý đối chiếu.
3. Kiểm tra dữ liệu, phát hiện trùng và xác định ngoại lệ.
4. Gửi workflow phê duyệt theo đúng thẩm quyền.
5. Từ chối có lý do và gửi lại phiên bản đã sửa.
6. Xử lý lỗi kỹ thuật, retry an toàn và xác minh không ghi nhận hai lần.
7. Ghi sổ, đối soát, lưu bằng chứng và theo dõi trạng thái thanh toán.

Sau bài học, người học có thể thiết kế trạng thái, điều kiện chuyển bước, vai trò, dữ liệu, khóa chống trùng, tiêu chí kiểm thử và bằng chứng nghiệm thu cho một workflow hóa đơn có AI hỗ trợ.

## 2. Phạm vi nghiệp vụ và nguyên tắc kiểm soát

### 2.1. Phạm vi ví dụ

Tình huống minh họa là hóa đơn mua hàng trong một pháp nhân, đi qua quy trình Procure-to-Pay (P2P). Hệ thống có ERP, kho chứng từ, dịch vụ AI/OCR và workflow phê duyệt. Hệ thống nhận hóa đơn có thể qua upload, email gateway hoặc tích hợp hóa đơn điện tử.

Luồng tối thiểu:

~~~text
Nhận hóa đơn
  -> Lưu bản gốc và định danh chứng từ
  -> AI trích xuất và đề xuất
  -> Kiểm tra quy tắc / đối chiếu PO-GR
  -> Kế toán công nợ xác nhận
  -> Workflow phê duyệt
  -> Ghi nhận hóa đơn vào ERP
  -> Đối soát và theo dõi thanh toán
~~~

Tùy doanh nghiệp, hóa đơn dịch vụ, chi phí không có PO, hóa đơn nhập khẩu, hóa đơn điều chỉnh và hóa đơn liên công ty có thể cần nhánh riêng. Không ép mọi loại hóa đơn vào cùng một quy tắc đối chiếu ba chứng từ.

### 2.2. Các nguyên tắc bắt buộc

1. Bản gốc hóa đơn được lưu bất biến hoặc có kiểm soát phiên bản; mọi bản thay thế phải có liên kết và lý do.
2. AI chỉ đề xuất; người có thẩm quyền xác nhận dữ liệu và quyết định nghiệp vụ theo chính sách.
3. Không ghi sổ khi còn lỗi kiểm soát trọng yếu, chưa đủ phê duyệt hoặc chưa xác minh trạng thái ghi nhận trước đó.
4. Mỗi hóa đơn có định danh nghiệp vụ và mỗi lần gửi/xử lý có mã tương quan để truy vết.
5. Retry kỹ thuật phải an toàn; gửi lại sau từ chối nghiệp vụ phải tạo phiên bản hoặc lần xử lý mới có liên kết với lịch sử cũ.
6. Phát hiện trùng phải xét cả định danh pháp lý, nội dung và trạng thái, không dựa riêng vào tên tệp hoặc kết quả AI.
7. Lịch sử sửa, phê duyệt, từ chối, retry và ghi sổ phải có người, thời gian, lý do và bằng chứng.

## 3. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm | Không được mặc định có quyền |
|---|---|---|
| **Nhà cung cấp / nguồn gửi** | Gửi hóa đơn và chứng từ liên quan; sửa hoặc phát hành lại theo quy định áp dụng. | Truy cập workflow nội bộ hoặc tự thay dữ liệu ERP. |
| **Nhân viên AP / kế toán công nợ** | Tiếp nhận, kiểm tra đề xuất AI, xử lý ngoại lệ, gửi phê duyệt và theo dõi ghi sổ. | Tự duyệt giao dịch thuộc diện phải duyệt hoặc tự bỏ qua kiểm soát. |
| **AI service** | Trích xuất trường, phân loại, gợi ý ghép chứng từ và nêu độ tin cậy/căn cứ. | Phê duyệt, sửa bản gốc, ghi sổ hoặc tự giải phóng chặn kiểm soát. |
| **Process owner / kế toán trưởng** | Sở hữu quy tắc nghiệp vụ, ngưỡng, ngoại lệ và tiêu chí chấp nhận. | Thay thế kiểm soát pháp lý hoặc thẩm quyền khác khi không được ủy quyền. |
| **Người phê duyệt** | Kiểm tra nội dung và quyết định duyệt/từ chối trong hạn mức được giao. | Duyệt giao dịch ngoài pháp nhân, hạn mức hoặc phạm vi quyền. |
| **ERP/workflow service** | Kiểm tra điều kiện, điều phối trạng thái, khóa giao dịch và ghi nhận kết quả. | Tự suy đoán quyết định khi dịch vụ AI hoặc người dùng không phản hồi. |
| **Integration/Platform owner** | Quản lý API, message, retry, idempotency, giám sát và phục hồi lỗi. | Gửi lại mù quáng khi chưa xác định giao dịch đã được ghi nhận hay chưa. |
| **Security/Audit** | Kiểm soát quyền, dữ liệu nhạy cảm, log và khả năng truy vết. | Sửa nội dung nghiệp vụ hoặc xóa dấu vết kiểm toán. |

Phân nhiệm tối thiểu cần xem xét: người tạo/sửa hóa đơn không tự phê duyệt nếu chính sách yêu cầu độc lập; người duyệt không tự sửa dữ liệu nguồn; người quản trị kỹ thuật không mặc nhiên có quyền duyệt công nợ hoặc thanh toán.

## 4. Dữ liệu đầu vào và ví dụ thực hành

### 4.1. Dữ kiện minh họa

Doanh nghiệp A nhận hóa đơn từ nhà cung cấp **NCC-017**. Hệ thống có dữ liệu tham chiếu:

| Đối tượng | Mã | Dữ kiện |
|---|---|---|
| Pháp nhân mua | LE-A | Công ty A |
| Nhà cung cấp | NCC-017 | Mã đối tác đã được xác minh trong ERP |
| Đơn mua | PO-1042 | 10 chiếc HH-01, đơn giá 1.200.000 VND/chiếc |
| Phiếu nhận | GR-059 | Đã xác nhận nhận đủ 10 chiếc tại kho K01 |
| Hóa đơn nhà cung cấp | INV-NCC-042 | 10 chiếc HH-01, giá trị hàng trước thuế 12.000.000 VND |
| Người tạo AP | AP-USER-03 | Có quyền tiếp nhận và xử lý hóa đơn |
| Người duyệt | AP-APPROVER-02 | Được ủy quyền duyệt trong hạn mức áp dụng |

Đây là dữ liệu giả định để học. Không giả định thuế suất, tài khoản kế toán, hạn mức duyệt hay quy định pháp lý của doanh nghiệp; các giá trị đó phải được xác nhận theo chính sách và cấu hình thực tế.

### 4.2. Hai nhánh lỗi cần thực hành

**Nhánh A – Từ chối nghiệp vụ:** AI đọc hóa đơn là 11 chiếc, trong khi GR-059 chỉ xác nhận 10 chiếc. AP kiểm tra và xác định cần nhà cung cấp sửa chứng từ hoặc cung cấp căn cứ hợp lệ. Người duyệt từ chối có lý do. Sau khi nhận bản hóa đơn đã sửa với 10 chiếc, AP tạo phiên bản xử lý mới và gửi lại workflow.

**Nhánh B – Lỗi kỹ thuật không rõ kết quả:** hóa đơn đã được phê duyệt; ERP gửi yêu cầu ghi sổ nhưng kết nối bị timeout. Hệ thống chưa biết chắc giao dịch đã commit hay chưa. Khi retry, hệ thống phải kiểm tra khóa idempotency và trạng thái chứng từ để không tạo thêm một hóa đơn phải trả.

Hai nhánh này phải được kiểm thử độc lập. Từ chối nghiệp vụ là quyết định có chủ đích; timeout là tình trạng kỹ thuật chưa rõ kết quả. Không chuyển lỗi kỹ thuật thành từ chối, và không dùng retry kỹ thuật để bỏ qua một lần từ chối.

## 5. AI trích xuất và đề xuất dữ liệu hóa đơn

### 5.1. Các trường AI có thể đề xuất

| Nhóm | Trường ví dụ | Kiểm tra bắt buộc |
|---|---|---|
| Định danh hóa đơn | Số hóa đơn, ký hiệu/series, ngày lập, loại hóa đơn. | So với bản gốc, nhà cung cấp và định danh đã có. |
| Nhà cung cấp | Tên, mã số thuế/định danh, địa chỉ. | Khớp hồ sơ pháp nhân, không chỉ dựa vào tên gần giống. |
| Tiền tệ và giá trị | Đồng tiền, tiền hàng, thuế, tổng thanh toán, chiết khấu. | Kiểm tra phép tính, làm tròn, tiền tệ và cấu hình thuế. |
| Dòng hàng/dịch vụ | Mã/diễn giải, số lượng, đơn vị, đơn giá, thành tiền. | Đối chiếu danh mục, PO, GR, hợp đồng và dung sai. |
| Phân bổ kế toán | Tài khoản, cost center, project, dimension. | AI chỉ gợi ý; người có quyền xác nhận theo chính sách. |
| Tham chiếu | PO, GR, hợp đồng, đơn giao hàng. | Kiểm tra sự tồn tại, trạng thái và quan hệ giữa chứng từ. |

### 5.2. Kết quả AI cần lưu

Không chỉ lưu các trường được điền vào form. Để kiểm tra và cải thiện, nên lưu:

- Mã tài liệu nguồn, checksum/hash hoặc định danh bản gốc.
- Phiên bản model/dịch vụ và thời điểm xử lý.
- Giá trị AI trích xuất, tọa độ/vùng nguồn hoặc tham chiếu trang khi có.
- Điểm tin cậy theo trường hoặc theo nhóm trường, cùng ngưỡng đã cấu hình.
- Đề xuất ghép nhà cung cấp, PO, GR và lý do gợi ý.
- Cảnh báo mơ hồ, thiếu trường, mâu thuẫn và ngoại lệ.
- Giá trị người dùng xác nhận/sửa, người sửa, thời gian và lý do.

Điểm tin cậy không phải xác suất đúng đã được bảo đảm. Ngưỡng cần được hiệu chỉnh theo dữ liệu, loại hóa đơn, chất lượng scan và mức rủi ro. Trường định danh pháp lý, số hóa đơn, tiền tệ, tổng tiền và tài khoản ngân hàng có thể cần xác nhận độc lập ngay cả khi điểm AI cao.

### 5.3. Quy tắc dùng đề xuất AI

| Kết quả AI | Hành động workflow |
|---|---|
| Đủ trường, tin cậy đạt ngưỡng, không có cảnh báo trọng yếu | Chuyển sang bước kiểm tra quy tắc; không tự động ghi sổ. |
| Thiếu trường hoặc điểm thấp | Đưa vào hàng chờ AP review; yêu cầu xác nhận thủ công. |
| Nhà cung cấp hoặc số hóa đơn không khớp | Chặn tự động; yêu cầu kiểm tra hồ sơ và định danh. |
| PO/GR không khớp | Tạo exception với trường chênh lệch; không tự chọn chứng từ gần giống. |
| Có dấu hiệu trùng | Đưa vào duplicate review; không tạo bản ghi công nợ mới trước khi phân loại. |
| AI service lỗi/không phản hồi | Giữ trạng thái chờ hoặc chuyển quy trình thủ công; không coi là dữ liệu hợp lệ. |

Không cho phép model tự thay đổi quy tắc workflow, hạn mức duyệt, phân quyền hoặc chính sách kế toán. Thay đổi ngưỡng và hành vi tự động phải qua quản lý cấu hình và phê duyệt riêng.

## 6. Định danh hóa đơn và phát hiện trùng

Phải phân biệt **trùng tài liệu**, **trùng hóa đơn nghiệp vụ** và **gửi lại một yêu cầu kỹ thuật**.

- Trùng tài liệu: cùng một file được upload nhiều lần hoặc cùng nội dung byte.
- Trùng hóa đơn nghiệp vụ: cùng một hóa đơn hợp pháp được gửi qua nhiều kênh hoặc nhập nhiều lần.
- Retry kỹ thuật: một yêu cầu xử lý được gửi lại vì chưa nhận được phản hồi; không nhất thiết là hóa đơn mới.

### 6.1. Khóa nghiệp vụ và dấu vân tay nội dung

Một khóa nghiệp vụ tham khảo có thể kết hợp:

- Pháp nhân nhận hóa đơn.
- Mã định danh pháp lý của nhà cung cấp.
- Loại chứng từ, ký hiệu/series và số hóa đơn.
- Ngày lập hoặc thuộc tính định danh khác theo chính sách.

Không có một khóa duy nhất phù hợp mọi quốc gia và loại hóa đơn. Cần xác định theo định dạng chứng từ, quy định áp dụng, hệ thống nguồn và cách xử lý hóa đơn điều chỉnh/thay thế. Dùng checksum file để phát hiện file giống hệt; dùng khóa nghiệp vụ để phát hiện cùng hóa đơn dù file PDF hoặc cách gửi khác nhau.

### 6.2. Phát hiện trùng nhiều lớp

| Lớp | Cách kiểm tra | Kết quả |
|---|---|---|
| File | Hash/checksum, kích thước và metadata. | Nhận diện upload cùng tệp. |
| Định danh | Nhà cung cấp, pháp nhân, series, số hóa đơn, loại và ngày. | Tìm ứng viên trùng nghiệp vụ. |
| Nội dung | Tổng tiền, thuế, dòng hàng, PO/GR và tham chiếu. | Phát hiện trường hợp cùng hóa đơn nhưng file thay đổi. |
| Trạng thái ERP | Đã nhận, đang duyệt, đã từ chối, đã ghi sổ, đã hủy hoặc thay thế. | Quyết định chặn, liên kết bản cũ hay cho phép xử lý có điều kiện. |

AI có thể gợi ý hai hóa đơn có vẻ trùng, nhưng kết luận phải dựa trên quy tắc định danh và kiểm tra trạng thái. Hai hóa đơn có cùng tổng tiền không mặc nhiên là trùng; hai file khác nhau không chứng minh đó là hai hóa đơn khác nhau.

### 6.3. Xử lý ứng viên trùng

1. Giữ bản upload mới ở trạng thái duplicate review hoặc quarantine.
2. Hiển thị bản ghi ứng viên cùng định danh, nhà cung cấp, pháp nhân, số tiền và trạng thái.
3. Người xử lý xác minh cùng hóa đơn, hóa đơn điều chỉnh/thay thế hay chứng từ độc lập.
4. Nếu trùng, liên kết bản upload mới với bản ghi đã có và không tạo thêm công nợ.
5. Nếu là chứng từ thay thế/điều chỉnh hợp lệ, tạo quan hệ với chứng từ trước và đi theo loại quy trình tương ứng.
6. Lưu người quyết định, lý do và bằng chứng.

## 7. Thiết kế workflow và trạng thái hóa đơn

### 7.1. Mô hình trạng thái gợi ý

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| **Received** | Đã tiếp nhận và lưu bản gốc. | Có định danh upload và nguồn gửi. |
| **Quarantined** | Có dấu hiệu trùng, dữ liệu nhạy cảm bất thường hoặc nguồn cần xác minh. | Được phân loại và giải phóng bởi người có quyền. |
| **Extracting** | AI/OCR đang xử lý. | Có job ID và giới hạn thời gian. |
| **NeedsReview** | Thiếu trường, điểm thấp hoặc có cảnh báo. | AP xác nhận/sửa và lưu lịch sử. |
| **Validated** | Dữ liệu và quy tắc cơ bản đạt. | Nhà cung cấp, hóa đơn, số tiền và đối chiếu được kiểm tra. |
| **PendingApproval** | Đang chờ người duyệt. | Đủ hồ sơ và tuyến duyệt xác định được. |
| **Rejected** | Bị từ chối nghiệp vụ có lý do. | Có người từ chối, reason code và hướng xử lý. |
| **Resubmitted** | Phiên bản/lần xử lý mới được gửi lại sau sửa. | Liên kết bản trước, nội dung thay đổi và kiểm tra lại đạt. |
| **Approved** | Đã đủ phê duyệt theo thẩm quyền. | Tất cả approver bắt buộc đã duyệt. |
| **Posting** | Đang gửi yêu cầu ghi sổ. | Có posting request ID và idempotency key. |
| **PostingUnknown** | Timeout hoặc mất phản hồi; chưa xác định commit. | Phải tra cứu trạng thái trước khi retry. |
| **Posted** | ERP xác nhận đã ghi sổ một lần. | Có document ID, journal/reference và thời điểm. |
| **FailedRetryable** | Lỗi kỹ thuật tạm thời, có thể thử lại an toàn. | Lỗi được phân loại retryable và giữ nguyên khóa. |
| **FailedPermanent** | Lỗi không thể tự retry, cần xử lý. | Có mã lỗi, owner và hướng khắc phục. |
| **Cancelled** | Quy trình được hủy theo thẩm quyền. | Có lý do, người hủy và kiểm tra không còn giao dịch đã ghi sổ. |

Trạng thái thực tế có thể khác tùy sản phẩm. Không nên gộp Rejected với Failed: một trạng thái là quyết định nghiệp vụ, trạng thái còn lại là lỗi xử lý. Cũng không đánh dấu FailedPermanent chỉ vì timeout nếu chưa biết ERP đã commit hay chưa.

### 7.2. Sơ đồ workflow

~~~mermaid
flowchart TD
    A["Nhận hóa đơn và lưu bản gốc"] --> B["Kiểm tra định danh và ứng viên trùng"]
    B --> C{"Có thể là hóa đơn trùng?"}
    C -->|Có| D["Quarantine / Duplicate review"]
    D -->|Đã trùng| X["Liên kết bản cũ, không tạo công nợ mới"]
    D -->|Không trùng| E["AI trích xuất và đề xuất"]
    C -->|Không| E
    E --> F["AP review và kiểm tra PO-GR-quy tắc"]
    F --> G{"Dữ liệu và kiểm soát đạt?"}
    G -->|Không| H["NeedsReview / yêu cầu bổ sung"]
    H --> F
    G -->|Có| I["PendingApproval"]
    I --> J{"Người có thẩm quyền quyết định"}
    J -->|Từ chối| K["Rejected + reason code"]
    K --> L["Sửa / nhận bản thay thế / gửi lại"]
    L --> B
    J -->|Duyệt| M["Approved"]
    M --> N["Posting với khóa idempotency"]
    N --> O{"ERP xác nhận kết quả?"}
    O -->|Đã ghi sổ| P["Posted"]
    O -->|Timeout chưa rõ| Q["PostingUnknown: tra cứu trạng thái"]
    Q -->|Đã commit| P
    Q -->|Chưa commit| R["Retry cùng khóa"]
    R --> N
    Q -->|Không thể xác định| S["Manual reconciliation / giữ chặn"]
~~~

### 7.3. Điều kiện chuyển trạng thái phải kiểm tra ở server

Không chỉ ẩn nút trên giao diện. Backend/workflow service phải kiểm tra:

- Người dùng có quyền trên đúng pháp nhân và loại chứng từ không?
- Trạng thái hiện tại có cho phép hành động không?
- Tất cả trường bắt buộc và quy tắc nghiệp vụ đã đạt chưa?
- Hóa đơn có ứng viên trùng hoặc bản ghi đã Posted không?
- Các phê duyệt bắt buộc đã đủ và còn hiệu lực không?
- Phiên bản nội dung đang duyệt có còn là phiên bản hiện hành không?
- Yêu cầu ghi sổ có khóa chống trùng và correlation ID hợp lệ không?

Nếu hai người cùng bấm duyệt hoặc retry đồng thời, server phải xử lý cạnh tranh trạng thái một cách an toàn. Không dựa vào trạng thái giao diện đã tải từ trước.

## 8. Đối chiếu PO – GR – hóa đơn và xử lý ngoại lệ

### 8.1. Đối chiếu ba chứng từ

Với hóa đơn hàng hóa có PO và GR, kiểm tra:

1. Nhà cung cấp và pháp nhân trên hóa đơn có đúng với PO không?
2. PO có được phê duyệt và còn hiệu lực không?
3. Hàng đã nhận hợp lệ chưa; số lượng nhận có liên kết đúng PO không?
4. Số lượng, đơn giá, tiền hàng, chiết khấu, thuế và tiền tệ có trong dung sai đã duyệt không?
5. Số lượng đã lập hóa đơn trước đó có bị tính lại không?
6. Hóa đơn có bị hủy, điều chỉnh, thay thế hoặc ghi sổ trước đó không?

### 8.2. Kết quả AI và kết quả kiểm soát

Ví dụ AI đọc 11 chiếc, trong khi PO-1042 và GR-059 đều là 10 chiếc. Workflow phải:

- Hiển thị số lượng AI trích xuất, vị trí trên hóa đơn và điểm tin cậy.
- Hiển thị số lượng PO, GR và số đã lập hóa đơn trước đó.
- Tạo exception rõ: Invoice quantity 11, received quantity 10, variance 1.
- Không tự điều chỉnh số lượng xuống 10 để ép khớp.
- Yêu cầu AP xác minh chứng từ; nếu cần, liên hệ nhà cung cấp theo quy trình ngoài hệ thống.
- Chỉ chuyển phê duyệt sau khi có dữ liệu đúng và bằng chứng xử lý ngoại lệ.

### 8.3. Các trường hợp không nên tự động đối chiếu như hóa đơn hàng hóa chuẩn

- Hóa đơn dịch vụ không có GR.
- Chi phí định kỳ theo hợp đồng.
- Hóa đơn trả trước hoặc thanh toán theo tiến độ.
- Hóa đơn điều chỉnh, thay thế hoặc ghi giảm.
- Chi phí nhập khẩu, vận chuyển hoặc phân bổ nhiều PO.
- Chênh lệch thuế, ngoại tệ hoặc làm tròn.

Mỗi nhánh cần rule, chủ sở hữu, tiêu chí chấp nhận và test riêng. AI có thể phân loại gợi ý loại chứng từ, nhưng người dùng hoặc quy tắc xác định phải xác nhận nhánh áp dụng.

## 9. Workflow từ chối và gửi lại sau lỗi nghiệp vụ

### 9.1. Từ chối phải có lý do có cấu trúc

Người duyệt cần chọn reason code và bổ sung diễn giải:

| Reason code | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| **QTY_MISMATCH** | Số lượng hóa đơn khác số lượng nhận/được duyệt. | AP kiểm tra GR và yêu cầu chứng từ đúng hoặc căn cứ ngoại lệ. |
| **PRICE_MISMATCH** | Đơn giá/giá trị vượt quy tắc. | Kiểm tra PO, hợp đồng và phê duyệt thay đổi giá. |
| **SUPPLIER_MISMATCH** | Nhà cung cấp hoặc pháp nhân không khớp. | Xác minh định danh và quan hệ mua hàng. |
| **MISSING_SUPPORT** | Thiếu PO, GR, hợp đồng hoặc tài liệu bắt buộc. | Bổ sung chứng từ và kiểm tra lại. |
| **DUPLICATE_SUSPECTED** | Có ứng viên hóa đơn đã tiếp nhận/ghi sổ. | Duplicate review, không tạo bản ghi công nợ mới. |
| **TAX_OR_AMOUNT_ERROR** | Thuế, tiền tệ, tổng tiền hoặc phép tính không đúng. | Kiểm tra bản gốc và xử lý theo chính sách. |
| **OTHER** | Lý do khác. | Bắt buộc ghi diễn giải và owner xử lý. |

Từ chối không được chỉ là một nút bấm không có lý do. Phải ghi người từ chối, thời điểm, phiên bản hóa đơn, reason code, diễn giải, bằng chứng và người/nhóm nhận việc tiếp theo.

### 9.2. Gửi lại là phiên bản xử lý mới, không xóa lịch sử

Khi hóa đơn bị từ chối:

1. Giữ nguyên bản gốc và kết quả xử lý đã từ chối.
2. Ghi rõ việc cần sửa và người chịu trách nhiệm.
3. Nếu nhà cung cấp phát hành hóa đơn sửa/thay thế, lưu file mới, định danh và quan hệ với bản trước.
4. Nếu chỉ sửa dữ liệu nhập do OCR đọc sai, lưu giá trị cũ, giá trị mới, người sửa và căn cứ; không sửa bản gốc.
5. Tăng revision hoặc tạo submission attempt mới theo mô hình dữ liệu đã thiết kế.
6. Chạy lại kiểm tra định danh trùng, đối chiếu PO-GR, rule và phê duyệt.
7. Gửi lại workflow và thông báo cho đúng nhóm duyệt.

Nếu hóa đơn pháp lý mới có số/series khác, phải lưu đúng định danh mới và liên kết chứng từ trước theo quy tắc điều chỉnh/thay thế. Không tái sử dụng số hóa đơn cũ để làm cho hệ thống chấp nhận bản mới.

### 9.3. Phân biệt sửa dữ liệu trích xuất và sửa chứng từ nguồn

Nếu AI đọc nhầm 10 thành 11 nhưng file gốc thể hiện 10, AP có thể sửa trường trích xuất với audit trail; không cần yêu cầu nhà cung cấp phát hành hóa đơn mới. Nếu file gốc thật sự ghi 11 trong khi GR là 10, người xử lý không được tự sửa trường trích xuất thành 10; cần quy trình xử lý sai lệch chứng từ.

## 10. Xử lý lỗi kỹ thuật, retry và idempotency

### 10.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| **Lỗi nghiệp vụ** | Thiếu GR, sai số tiền, không đủ phê duyệt. | Chuyển NeedsReview/Rejected; không retry tự động để vượt điều kiện. |
| **Lỗi dữ liệu đầu vào** | File hỏng, thiếu trang, định dạng không đọc được. | Yêu cầu upload/bổ sung; giữ bản cũ và ghi lý do. |
| **Lỗi tạm thời** | Timeout, rate limit, dịch vụ AI tạm ngừng. | Retry có giới hạn, backoff và cùng mã tương quan phù hợp. |
| **Lỗi xác thực/quyền** | Token hết hạn, tài khoản không có quyền ghi. | Sửa cấu hình/quyền; không retry liên tục. |
| **Lỗi không rõ kết quả** | Request ghi sổ timeout sau khi gửi; không biết ERP đã commit chưa. | Đưa PostingUnknown; tra cứu trạng thái trước khi gửi lại. |
| **Lỗi vĩnh viễn** | Schema không tương thích, dữ liệu bắt buộc sai định dạng. | FailedPermanent; cần xử lý nguyên nhân và xác minh trước khi gửi lại. |

### 10.2. Idempotency là gì?

**Idempotency** bảo đảm một yêu cầu được gửi lặp lại với cùng định danh xử lý không tạo nhiều tác động nghiệp vụ ngoài ý muốn. Với thao tác ghi hóa đơn, retry cùng một yêu cầu sau timeout phải dẫn tới một kết quả ghi sổ duy nhất.

Một thiết kế thường có:

- Idempotency key ổn định cho một ý định ghi sổ của một phiên bản hóa đơn.
- Ràng buộc duy nhất ở tầng dữ liệu cho khóa hoặc định danh nghiệp vụ phù hợp.
- Bảng/record lưu trạng thái request, thời điểm, payload hash và kết quả.
- Cơ chế kiểm tra trạng thái ERP trước khi retry nếu kết quả trước chưa rõ.
- Correlation ID để truy vết xuyên workflow, API, queue và ERP.
- Quy tắc xử lý khi cùng key nhưng payload khác nhau: từ chối hoặc đưa vào điều tra, không coi là request lặp hợp lệ.

Idempotency key không nên thay đổi mỗi lần retry kỹ thuật. Nếu mỗi lần gửi lại tạo key mới, cơ chế chống trùng không còn tác dụng. Ngược lại, khi nội dung hóa đơn đã thay đổi hợp lệ sau từ chối, hệ thống phải phân biệt revision nghiệp vụ mới với retry của payload cũ.

### 10.3. Quy trình xử lý timeout khi ghi sổ

1. Chuyển trạng thái sang PostingUnknown, giữ nguyên posting request ID và idempotency key.
2. Không tạo invoice record mới và không sinh key mới.
3. Tra cứu ERP bằng key, external reference, document ID hoặc API trạng thái.
4. Nếu ERP đã ghi sổ, nhận lại document ID/journal reference và chuyển Posted.
5. Nếu ERP xác nhận chưa ghi sổ, retry cùng key và payload đã duyệt.
6. Nếu trạng thái vẫn không xác định, giữ chặn và chuyển người vận hành đối soát thủ công.
7. Lưu response, log, thời gian, số lần retry và người quyết định.

Không được xem việc không nhận được HTTP response là bằng chứng giao dịch thất bại. Request có thể đã được xử lý trước khi kết nối bị ngắt.

### 10.4. Kiểm soát retry

- Chỉ retry lỗi được phân loại là tạm thời hoặc đã xác nhận chưa commit.
- Dùng giới hạn số lần, khoảng chờ tăng dần và cảnh báo khi vượt ngưỡng.
- Không retry lỗi nghiệp vụ, lỗi quyền hoặc payload không hợp lệ.
- Không chạy song song nhiều request ghi sổ cho cùng hóa đơn/revision.
- Nếu queue phát lại message, consumer phải kiểm tra idempotency và trạng thái hiện tại.
- Có hàng chờ xử lý thủ công cho trường hợp không xác định.

## 11. Chống ghi nhận trùng ở nhiều tầng

Không chỉ dựa vào một kiểm tra ở giao diện. Cần nhiều lớp phòng vệ:

| Tầng | Cơ chế | Điều cần xác minh |
|---|---|---|
| Upload | Hash file, upload ID, chống gửi lặp trong thời gian ngắn. | Upload lại cùng file không tạo nhiều workflow độc lập không cần thiết. |
| Business validation | Khóa hóa đơn theo pháp nhân/nhà cung cấp/series/số và loại. | Cùng hóa đơn qua email và upload được nhận diện. |
| Workflow | Khóa một quy trình active cho cùng invoice/revision. | Hai người không tạo hai approval flow cho cùng một ý định xử lý. |
| API/queue | Idempotency key, message ID, deduplication và correlation ID. | Retry hoặc redelivery không tạo thêm lệnh ghi sổ. |
| ERP database | Unique constraint hoặc cơ chế kiểm soát ghi sổ theo khóa nghiệp vụ. | Hai request đồng thời không tạo hai invoice payable. |
| Đối soát | So external invoice reference với document đã Posted. | Phát hiện trùng sau sự kiện nếu lớp trước bị bỏ sót. |

Các lớp phải bổ trợ nhau. Hash file không đủ vì cùng hóa đơn có thể được scan lại thành file khác. Khóa nghiệp vụ không đủ nếu nhà cung cấp gửi hóa đơn điều chỉnh hợp lệ. Idempotency không đủ nếu hai upload độc lập tạo hai key khác nhau cho cùng một hóa đơn. Vì vậy cần cả định danh nghiệp vụ lẫn khóa kỹ thuật.

### 11.1. Xử lý request đồng thời

Giả sử hai worker cùng nhận message cho hóa đơn INV-NCC-042:

1. Cả hai đọc trạng thái chưa Posted.
2. Nếu không có khóa/transaction phù hợp, cả hai có thể cùng gửi ghi sổ.
3. Hệ thống cần atomic claim/lock hoặc unique constraint để chỉ một worker sở hữu lần xử lý.
4. Worker còn lại đọc kết quả đã có và trả về cùng document reference.

Kiểm tra đồng thời cần chạy trong SIT hoặc môi trường thử với dữ liệu riêng. Chỉ test hai lần tuần tự chưa chứng minh hệ thống an toàn khi hai request cùng đến.

### 11.2. Quy tắc payload thay đổi

Nếu cùng invoice key nhưng payload khác:

- Không tự ghi đè dữ liệu đã duyệt.
- So sánh hash và các trường nghiệp vụ thay đổi.
- Xác định đó là sửa lỗi OCR, phiên bản hóa đơn mới, hóa đơn thay thế hay một hóa đơn độc lập.
- Nếu cần, mở revision mới, chạy lại kiểm tra và phê duyệt.
- Giữ quan hệ với bản cũ và không để cả hai cùng ghi nhận công nợ nếu quy tắc không cho phép.

## 12. Bằng chứng, audit trail và khả năng giải trình AI

Một luồng có AI cần giải trình được cả **AI đã đề xuất gì** và **con người/hệ thống đã quyết định gì**.

### 12.1. Hồ sơ cần lưu

| Nhóm bằng chứng | Trường cần lưu |
|---|---|
| Bản gốc | File ID, hash, nguồn, thời điểm nhận, loại chứng từ. |
| AI result | Model/version, thời điểm, trường trích xuất, confidence, nguồn tham chiếu và cảnh báo. |
| Human review | Giá trị sửa, người sửa, lý do, thời gian và bằng chứng. |
| Matching | PO/GR được đề xuất và được xác nhận, số lượng/giá trị chênh lệch. |
| Approval | Người duyệt, vai trò, hạn mức, quyết định, reason code, thời gian và comment. |
| Resubmission | Revision, file mới, liên kết bản trước, payload hash và lý do gửi lại. |
| Posting | Idempotency key, request ID, ERP document ID, journal reference và kết quả. |
| Retry/error | Mã lỗi, retry count, trạng thái trước/sau, correlation ID và người xử lý. |
| Duplicate review | Bản ghi ứng viên, quyết định trùng/không trùng và căn cứ. |

### 12.2. Bảo vệ dữ liệu và giới hạn sử dụng AI

- Chỉ gửi các trường/tài liệu cần thiết đến dịch vụ AI theo chính sách dữ liệu đã duyệt.
- Áp dụng quyền truy cập, mã hóa, thời hạn lưu và quy tắc xử lý dữ liệu của nhà cung cấp.
- Không để AI service có credential ghi sổ hoặc phê duyệt vượt nhu cầu.
- Không đưa bí mật, token hoặc dữ liệu nhạy cảm không cần thiết vào prompt/log.
- Có cách xử lý thủ công khi AI không sẵn sàng hoặc chất lượng không đạt.
- Lưu phiên bản model và kết quả để có thể giải thích thay đổi hành vi giữa các lần phát hành.

## 13. Thiết kế test case đầu cuối

### 13.1. Ma trận test

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **TC-INV-001** | Upload hóa đơn hợp lệ, AI đọc đúng 10 chiếc, khớp PO/GR. | AP xác nhận; workflow gửi đúng người duyệt; chỉ ghi sổ sau khi duyệt. |
| **TC-INV-002** | AI đọc thiếu hoặc sai trường số hóa đơn. | NeedsReview; không tự gửi phê duyệt hoặc ghi sổ. |
| **TC-INV-003** | AI gợi ý nhà cung cấp gần giống nhưng mã số thuế không khớp. | Chặn và yêu cầu xác minh; không tự gán NCC-017. |
| **TC-INV-004** | Hóa đơn 11 chiếc, GR chỉ 10; người duyệt từ chối QTY_MISMATCH. | Rejected, có reason code/comment; không ghi công nợ. |
| **TC-INV-005** | Nhận bản sửa hợp lệ 10 chiếc và gửi lại. | Tạo revision/attempt mới có liên kết bản trước; chạy lại kiểm tra và approval. |
| **TC-INV-006** | Upload lại cùng file INV-NCC-042. | Phát hiện trùng file hoặc nghiệp vụ; không tạo công nợ/workflow thứ hai. |
| **TC-INV-007** | Cùng hóa đơn gửi qua email và portal với file khác hash. | Khóa nghiệp vụ nhận diện ứng viên; duplicate review. |
| **TC-INV-008** | Hai worker gửi cùng posting request đồng thời. | Chỉ một hóa đơn được ghi sổ; request còn lại nhận cùng kết quả. |
| **TC-INV-009** | ERP commit nhưng response timeout. | PostingUnknown; tra cứu trạng thái và chuyển Posted mà không ghi lần hai. |
| **TC-INV-010** | ERP xác nhận chưa commit, retry cùng key. | Ghi sổ một lần sau retry; giữ nguyên idempotency key. |
| **TC-INV-011** | Cùng key nhưng payload thay đổi. | Từ chối hoặc đưa điều tra; không ghi đè bản đã duyệt. |
| **TC-INV-012** | Người tạo hóa đơn thử tự duyệt. | Bị chặn theo SoD và có audit log. |
| **TC-INV-013** | Người duyệt ngoài hạn mức/pháp nhân. | Không thể phê duyệt; workflow chuyển đúng cấp. |
| **TC-INV-014** | Dịch vụ AI timeout hoặc không khả dụng. | Giữ chờ hoặc chuyển xử lý thủ công; không tự coi là hợp lệ. |
| **TC-INV-015** | Hóa đơn điều chỉnh/thay thế có định danh mới và tham chiếu bản cũ. | Chạy nhánh chứng từ điều chỉnh/thay thế, giữ liên kết và tránh ghi nhận trùng. |

### 13.2. Test từ chối và gửi lại theo từng bước

**Lần xử lý đầu:**

1. Upload file INV-NCC-042.
2. AI trích xuất 11 chiếc.
3. AP đối chiếu PO-1042 và GR-059: mỗi chứng từ chỉ có 10 chiếc.
4. AP ghi exception QTY_MISMATCH và gửi phê duyệt theo workflow hoặc yêu cầu bổ sung tùy quy trình.
5. Người duyệt từ chối, nhập lý do và trả về AP.
6. Hệ thống ghi trạng thái Rejected, người duyệt, thời gian, phiên bản và reason code.
7. Không có ERP invoice payable được tạo.

**Lần gửi lại:**

1. AP nhận bản hóa đơn sửa từ nhà cung cấp hoặc sửa dữ liệu trích xuất nếu lỗi nằm ở OCR.
2. Hệ thống lưu bản gốc/bản mới, hash, revision và quan hệ với lần trước.
3. AI trích xuất lại hoặc AP xác nhận lại các trường bị ảnh hưởng.
4. Chạy lại duplicate detection, PO-GR matching, thuế và quy tắc bắt buộc.
5. Gửi lại đúng tuyến phê duyệt; không tái sử dụng chữ ký cũ cho nội dung đã thay đổi nếu chính sách yêu cầu duyệt lại.
6. Sau khi đủ phê duyệt, tạo một posting intent với khóa idempotency ổn định.
7. ERP trả document reference; trạng thái chuyển Posted.

### 13.3. Test timeout và retry

**Tình huống:** ERP đã ghi sổ INV-NCC-042 nhưng phản hồi API bị mất.

1. Workflow giữ PostingUnknown, không tạo hóa đơn thứ hai.
2. Worker truy vấn theo idempotency key hoặc external invoice reference.
3. ERP trả về document ID đã tồn tại.
4. Workflow cập nhật Posted và lưu response phục hồi.
5. Báo cáo kiểm tra chỉ có một khoản phải trả cho định danh hóa đơn đó.

**Tình huống khác:** ERP chưa commit vì request chưa tới transaction boundary.

1. API tra cứu xác nhận chưa có document.
2. Worker retry cùng key và payload.
3. ERP ghi nhận một document.
4. Các lần retry sau nhận lại cùng document reference.

Nếu không có API tra cứu trạng thái, cần một cơ chế đối soát có thẩm quyền hoặc hàng chờ xử lý thủ công; không được suy đoán từ timeout.

## 14. Chỉ số theo dõi workflow và chất lượng AI

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| Tỷ lệ trích xuất đúng | Trường AI được người kiểm tra xác nhận đúng / tổng trường được đánh giá. | Đo chất lượng theo từng trường, không chỉ theo toàn hóa đơn. |
| Tỷ lệ cần review thủ công | Hóa đơn vào NeedsReview / tổng hóa đơn tiếp nhận. | Theo dõi tải công việc và ngưỡng AI. |
| Tỷ lệ match PO-GR đạt | Hóa đơn có đối chiếu đạt / hóa đơn thuộc nhánh PO-GR. | Đo chất lượng dữ liệu và quy trình mua hàng. |
| Tỷ lệ từ chối | Hóa đơn bị Rejected / tổng hóa đơn gửi duyệt. | Tìm nguyên nhân lỗi đầu vào hoặc thiết kế quy trình. |
| Tỷ lệ gửi lại thành công | Hồ sơ resubmitted được duyệt / tổng hồ sơ gửi lại. | Đánh giá hiệu quả xử lý ngoại lệ. |
| Tỷ lệ ghi sổ trùng | Số hóa đơn nghiệp vụ bị ghi nhiều lần. | Chỉ số kiểm soát trọng yếu; mục tiêu theo chính sách phải ngăn ghi trùng. |
| Retry không tạo bản ghi mới | Số retry được xử lý idempotent / tổng retry ghi sổ. | Kiểm tra độ an toàn của tích hợp. |
| Thời gian xử lý | Từ Received đến Posted, tách thời gian chờ người và thời gian hệ thống. | Tìm điểm nghẽn thực tế. |
| Tỷ lệ AI override | Trường AI bị người dùng sửa / trường AI được review. | Phát hiện loại trường/model cần cải thiện. |

Không tối ưu chỉ số tốc độ bằng cách bỏ review hoặc tự động phê duyệt. Theo dõi cả sai lệch, khiếu nại, giao dịch trùng, lỗi quyền và chất lượng đối soát.

## 15. Bài tập thực hành

Một công ty nhận hóa đơn từ NCC-017. PO-1042 được duyệt cho 10 chiếc HH-01 với đơn giá 1.200.000 VND/chiếc. GR-059 xác nhận đã nhận 10 chiếc tại K01. Hóa đơn INV-NCC-042 được upload hai lần qua hai kênh. Bản AI đọc đầu tiên là 11 chiếc; người duyệt từ chối với reason code QTY_MISMATCH. Nhà cung cấp gửi bản sửa có 10 chiếc. Sau khi được duyệt, ERP nhận yêu cầu ghi sổ nhưng phản hồi API timeout.

**Yêu cầu:**

1. Liệt kê dữ liệu và bằng chứng cần lưu từ lúc upload đầu tiên.
2. Xác định trạng thái workflow sau mỗi sự kiện: upload, AI extraction, review, từ chối, gửi lại, phê duyệt, posting timeout và xác minh kết quả.
3. Giải thích vì sao hai upload không được tạo hai công nợ.
4. Nêu cách lưu bản sửa và phân biệt lỗi OCR với hóa đơn pháp lý được thay thế.
5. Mô tả cách retry sau timeout mà không tạo hóa đơn lần hai.
6. Đề xuất ít nhất năm test case và bằng chứng tương ứng.

### Hướng tự đối chiếu

| Sự kiện | Trạng thái/kết quả phù hợp |
|---|---|
| Upload lần đầu | Received; lưu file ID/hash, nguồn gửi và định danh nghiệp vụ. |
| AI đọc 11 chiếc | NeedsReview hoặc Validated có exception; chưa được phê duyệt/ghi sổ. |
| Upload lần hai cùng hóa đơn | Duplicate review; liên kết cùng hồ sơ, không tạo workflow/công nợ thứ hai. |
| Người duyệt từ chối | Rejected với QTY_MISMATCH, người duyệt, thời gian và lý do; không có posting. |
| Nhận bản sửa | Tạo revision/attempt mới, giữ lịch sử bản trước và chạy lại duplicate/matching. |
| Phê duyệt | Approved sau khi đúng 10 chiếc, khớp GR-059 và đủ quyền. |
| API timeout | PostingUnknown; giữ nguyên idempotency key, truy vấn trạng thái ERP. |
| ERP đã commit | Nhận document ID và chuyển Posted; không retry tạo bản mới. |
| ERP chưa commit | Retry cùng key/payload; xác minh chỉ có một document được tạo. |

Nếu AI đọc sai nhưng bản gốc ghi 10, AP có thể sửa dữ liệu trích xuất với audit trail. Nếu bản gốc thực sự ghi 11 và nhà cung cấp phát hành chứng từ sửa, lưu bản mới và quan hệ với chứng từ trước theo quy trình áp dụng. Không sửa bản gốc hoặc đổi số hóa đơn để né duplicate check.

## 16. Checklist nghiệm thu workflow hóa đơn có AI

### Dữ liệu và AI

- [ ] Bản gốc có định danh, hash, nguồn và thời điểm nhận.
- [ ] AI result lưu model/version, trường trích xuất, confidence, cảnh báo và tham chiếu nguồn.
- [ ] Người dùng có thể xác nhận/sửa với audit trail.
- [ ] AI không tự phê duyệt, ghi sổ hoặc bỏ qua kiểm soát.
- [ ] Có nhánh thủ công khi AI lỗi hoặc độ tin cậy thấp.

### Workflow và phê duyệt

- [ ] Trạng thái, điều kiện chuyển bước và người chịu trách nhiệm được định nghĩa.
- [ ] Từ chối có reason code, diễn giải, người duyệt và thời gian.
- [ ] Gửi lại giữ lịch sử, tạo revision/attempt mới và chạy lại kiểm tra.
- [ ] Tuyến duyệt theo pháp nhân, hạn mức và SoD được kiểm thử.
- [ ] Không dùng chữ ký cũ cho nội dung đã thay đổi trái chính sách.

### Chống trùng và retry

- [ ] Có khóa nghiệp vụ phù hợp loại hóa đơn và pháp nhân.
- [ ] Có kiểm tra file trùng, hóa đơn trùng và trạng thái đã ghi sổ.
- [ ] Retry kỹ thuật giữ nguyên idempotency key và payload.
- [ ] Timeout được đưa vào trạng thái chưa rõ, phải tra cứu trước khi retry.
- [ ] Request đồng thời và message redelivery không tạo hai khoản phải trả.
- [ ] Payload thay đổi cùng key bị chặn hoặc đưa điều tra.

### Ghi sổ và bằng chứng

- [ ] Chỉ ghi sổ khi đủ kiểm tra và phê duyệt.
- [ ] ERP document ID, journal reference và posting response được lưu.
- [ ] PO-GR-Invoice, số lượng, giá trị và tài khoản được đối soát.
- [ ] Log, evidence, approval, AI output và resubmission có liên kết.
- [ ] Có cảnh báo, hàng chờ xử lý thủ công và owner cho lỗi không xác định.

**Đầu ra cần đạt:** một workflow hóa đơn có AI hỗ trợ nhưng giữ được quyền quyết định nghiệp vụ, xử lý từ chối và gửi lại có lịch sử, retry an toàn khi lỗi kỹ thuật, phát hiện hóa đơn trùng ở cả tầng nghiệp vụ và kỹ thuật, và chỉ ghi nhận công nợ một lần với bằng chứng có thể truy vết.
