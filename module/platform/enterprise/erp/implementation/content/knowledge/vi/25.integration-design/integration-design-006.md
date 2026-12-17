# Idempotency để tránh tạo giao dịch trùng khi gửi lại

## 1. Mục tiêu của bài học

Trong dự án **ERP_IMPLEMENTATION**, các hệ thống bên ngoài thường gửi đơn hàng, hóa đơn, phiếu nhận, lệnh thanh toán hoặc sự kiện cập nhật vào ERP qua API, middleware, EDI hay message broker. Một tình huống phổ biến là hệ thống đích đã lưu giao dịch nhưng phản hồi bị mất trên đường truyền. Bên gửi chỉ thấy timeout và không biết giao dịch đã được tạo hay chưa. Nếu gửi lại như một yêu cầu mới, ERP có thể tạo chứng từ thứ hai cho cùng một nghiệp vụ.

**Idempotency** là nguyên tắc thiết kế để một ý định nghiệp vụ được gửi hoặc xử lý lặp lại mà không tạo thêm hiệu ứng nghiệp vụ ngoài kết quả đã định. Trong tích hợp ERP, nguyên tắc này giúp xử lý an toàn khi timeout, mất ACK, retry tự động, người dùng bấm gửi lại hoặc message broker phát lại thông điệp.

Bài học thuộc chương **Thiết kế tích hợp**, tập trung vào:

- Đưa yêu cầu idempotency vào thiết kế giải pháp, đặc tả interface, phân quyền, data migration, SIT/UAT, cutover và bàn giao vận hành của dự án ERP.
- Phân biệt khóa nghiệp vụ, mã thông điệp, correlation ID và idempotency key.
- Nhận diện một yêu cầu gửi lại có cùng ý định hay là một giao dịch mới.
- Tra cứu chứng từ đích khi phản hồi bị mất hoặc trạng thái chưa rõ.
- Xử lý đồng thời, xung đột payload, phiên bản cũ và gửi bù một phần.
- Lưu trạng thái idempotency bền vững, chống trùng xuyên nhiều instance và sau khi khởi động lại.
- Tách biên nhận kỹ thuật khỏi kết quả nghiệp vụ.
- Thiết kế kiểm thử, giám sát, quy trình vận hành và bằng chứng nghiệm thu.

Sau bài học, người học có thể:

1. Thiết kế idempotency key theo phạm vi nguồn, đối tác, tổ chức, thao tác và khóa nghiệp vụ.
2. Chuẩn hóa payload và so sánh nội dung để phát hiện cùng khóa nhưng khác dữ liệu.
3. Thiết kế luồng xử lý khi đích đã commit nhưng phản hồi bị mất.
4. Xử lý hai yêu cầu đồng thời, retry, replay, phản hồi đến muộn và trạng thái không xác định.
5. Phân biệt tạo mới, thay đổi có thẩm quyền, bổ sung dòng và hóa đơn đến trước phiếu nhận.
6. Xây dựng test case về tính duy nhất, version conflict, quyền, tải và khả năng phục hồi.

**Nguyên tắc:** Không được suy luận “timeout = chưa tạo chứng từ”. Khi chưa xác định được trạng thái tại hệ đích, giữ yêu cầu ở trạng thái chờ xác minh. Chỉ tạo mới khi đã chứng minh yêu cầu trước chưa tạo hiệu ứng nghiệp vụ và hợp đồng cho phép tiếp tục.

## 2. Vì sao retry có thể tạo giao dịch trùng?

Một request đi qua nhiều thành phần: hệ thống đối tác, mạng, API gateway, middleware/iFlow, adapter và ERP. Có thể xảy ra:

1. Đối tác gửi request.
2. Middleware nhận request và chuyển vào ERP.
3. ERP tạo chứng từ và commit thành công.
4. Phản hồi từ ERP hoặc middleware bị mất.
5. Đối tác hết thời gian chờ và gửi lại.

Ở bước 5, đối tác không biết bước 3 đã thành công. Nếu ERP chỉ nhìn request mới và không nhận diện ý định nghiệp vụ cũ, hệ thống có thể tạo chứng từ thứ hai.

Các tình huống tương tự:

- API đã lưu đơn nhưng client timeout.
- Message broker giao lại message vì consumer chưa ACK.
- Worker khởi động lại sau khi xử lý nhưng trước khi lưu checkpoint.
- Người dùng nhấn nút gửi nhiều lần vì màn hình chưa cập nhật.
- Middleware retry sau lỗi mạng mà không biết target đã commit.
- Hai instance nhận cùng một yêu cầu gần như đồng thời.
- Phản hồi của lần gửi đầu đến muộn sau khi lần gửi lại đã hoàn tất.

Đây là vấn đề của ranh giới giao dịch phân tán. Một bên có thể đã commit trong khi bên kia chưa lưu được kết quả. Thiết kế phải hỗ trợ tra cứu và khôi phục từ trạng thái thực tế của đích.

## 3. Idempotency, deduplication và exactly-once

Các khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Vai trò |
| --- | --- | --- |
| **Idempotency** | Xử lý lặp cùng một ý định không tạo thêm hiệu ứng nghiệp vụ | Bảo vệ thao tác tạo/cập nhật chứng từ |
| **Deduplication** | Nhận diện và loại bỏ thông điệp/bản ghi trùng theo một khóa | Tránh xử lý cùng event nhiều lần |
| **Retry** | Thử lại sau lỗi hoặc chưa có kết quả | Tăng khả năng hoàn tất khi lỗi tạm thời |
| **Replay** | Phát lại thông điệp hoặc yêu cầu đã lưu | Phục hồi, kiểm thử hoặc xử lý lỗi có kiểm soát |
| **Correlation** | Liên kết các bước xử lý của một luồng | Truy vết đầu cuối |
| **Exactly-once delivery** | Mỗi thông điệp được giao đúng một lần theo một phạm vi kỹ thuật cụ thể | Tính năng có giới hạn của từng nền tảng |
| **Effectively-once business outcome** | Kết hợp định danh, lưu trạng thái, idempotency và đối soát để không lặp hiệu ứng nghiệp vụ | Mục tiêu thực tế cho tích hợp xuyên hệ thống |

Không hứa “exactly once end-to-end” chỉ vì broker có cơ chế exactly-once trong một phạm vi. ERP, middleware, database và hệ thống đối tác có các ranh giới commit độc lập. Mục tiêu là bảo đảm một business key chỉ tạo đúng chứng từ theo hợp đồng, kể cả khi có nhiều lần truyền.

Ví dụ, một thông điệp có thể được giao ba lần nhưng ERP vẫn chỉ có một sales order. Đó là hiệu ứng nghiệp vụ idempotent; không có nghĩa mạng chỉ truyền một lần.

## 4. Phân biệt khóa nghiệp vụ và mã truyền thông

Một lỗi thiết kế thường gặp là dùng mã thông điệp làm khóa duy nhất của giao dịch. Mỗi lần retry thường tạo một mã message mới, vì vậy hệ thống không nhận ra hai lần gửi thuộc cùng một ý định.

| Thành phần | Ví dụ | Có thay đổi khi retry? | Mục đích |
| --- | --- | --- | --- |
| Source system | EXT | Không trong cùng luồng | Xác định hệ gửi |
| Partner | A hoặc B | Không trong cùng luồng | Phân biệt đối tác |
| Sales organization | VN01 | Không trong cùng phạm vi | Phân định tổ chức xử lý |
| Operation | CREATE | Không trong cùng ý định tạo | Phân biệt tạo với sửa/bổ sung |
| Business document key | PO-4711 | Không trong cùng ý định | Nhận diện chứng từ nghiệp vụ phía nguồn |
| Message ID | MSG-A1, MSG-A2 | Có | Phân biệt từng lần truyền |
| Correlation ID | COR-A | Giữ theo luồng đối tác | Liên kết log và phản hồi |
| Target document ID | SO-8101 | Được sinh ở đích | Tham chiếu chứng từ ERP |
| Payload fingerprint | Hash/nội dung chuẩn hóa | Không nếu nội dung nghiệp vụ không đổi | Phát hiện cùng khóa nhưng payload khác |

### 4.1. Khóa idempotency phải đại diện cho ý định nghiệp vụ

Trong tình huống thực hành, khóa yêu cầu gồm:

- Hệ thống nguồn: EXT.
- Đối tác.
- Tổ chức bán: VN01.
- Loại thao tác: tạo.
- Số PO phía đối tác.

Có thể biểu diễn khóa logic:

\[
K=(Source,\ Partner,\ SalesOrg,\ Operation,\ SourceDocument)
\]

Với đối tác A:

\[
K_A=(EXT,\ A,\ VN01,\ CREATE,\ PO\text{-}4711)
\]

Với đối tác B:

\[
K_B=(EXT,\ B,\ VN01,\ CREATE,\ PO\text{-}4711)
\]

Hai khóa khác nhau vì đối tác khác nhau. Do đó A và B có thể cùng sử dụng số PO PO-4711 mà không nhận nhầm chứng từ của nhau.

### 4.2. Không dùng một trường đơn lẻ làm khóa

- **Chỉ dùng PO number:** có thể trùng giữa các đối tác, hệ thống nguồn hoặc tổ chức.
- **Chỉ dùng message ID:** retry có message ID mới sẽ bị xem là giao dịch mới.
- **Chỉ dùng tổng tiền:** nhiều đơn khác nhau có thể cùng tổng giá trị.
- **Chỉ dùng partner:** một đối tác có nhiều đơn hợp lệ.
- **Chỉ dùng correlation ID:** correlation thường phục vụ truy vết luồng, không nhất thiết định danh một ý định tạo chứng từ.

Khóa phải đủ phạm vi để phân biệt các giao dịch hợp lệ và đủ ổn định để nhận ra lần gửi lại.

## 5. Tạo khóa idempotency an toàn

### 5.1. Dùng các thành phần có ý nghĩa ổn định

Khóa nên được tạo từ các trường đã được hợp đồng tích hợp phê duyệt. Mỗi trường phải có quy tắc:

- Source system có mã chuẩn, không thay đổi tùy tên máy chủ.
- Partner dùng định danh đối tác đã xác minh, không dùng tên hiển thị tự do.
- Tổ chức bán/pháp nhân dùng mã trong danh mục chuẩn.
- Operation là mã thao tác cố định như CREATE, AMEND hoặc ADD_LINE.
- Source document key được giữ nguyên theo quy tắc của hệ nguồn.

Không đưa message ID, thời điểm gửi, số lần retry hoặc dữ liệu có thể thay đổi vào khóa. Nếu đưa các trường đó vào, mỗi lần gửi lại có thể sinh một khóa mới và làm mất khả năng chống trùng.

### 5.2. Biểu diễn khóa

Có thể lưu từng thành phần trong các cột riêng hoặc tạo một biểu diễn chuẩn hóa rồi băm. Nếu ghép chuỗi, phải có delimiter/length encoding để tránh hai bộ giá trị khác nhau tạo cùng chuỗi ghép.

Ví dụ minh họa:

~~~text
EXT|A|VN01|CREATE|PO-4711
~~~

Nếu lưu dạng hash, vẫn cần lưu các thành phần gốc hoặc đủ thông tin để truy vấn, kiểm toán và giải thích. Hash không thay thế business key.

### 5.3. Phạm vi duy nhất

Định nghĩa rõ khóa duy nhất ở đâu:

- Theo tenant hay toàn hệ thống?
- Theo source system hay theo partner?
- Theo pháp nhân/tổ chức bán?
- Theo loại thao tác?
- Theo document type?
- Có phân biệt môi trường test và production?

Không để dữ liệu thử nghiệm chiếm khóa production. Không dùng chung namespace giữa các đối tác nếu hợp đồng cho phép số chứng từ bị trùng.

## 6. Chuẩn hóa payload trước khi so sánh

Cùng một ý định có thể được biểu diễn khác nhau về định dạng:

- Thứ tự dòng trong JSON khác nhau.
- Số lượng 3, 3.0 hoặc 3.000 biểu diễn cùng giá trị theo quy tắc số.
- UOM có thể có alias hoặc mã quy đổi.
- Khoảng trắng, chữ hoa/thường hoặc format ngày khác nhau.
- Trường không được gửi và trường null có thể có ý nghĩa khác nhau.

Trước khi tính fingerprint, cần canonicalize payload theo hợp đồng.

### 6.1. Quy tắc chuẩn hóa

1. Xác thực schema và phiên bản.
2. Chuẩn hóa mã theo danh mục được duyệt; không tự đổi mã không rõ nghĩa.
3. Chuẩn hóa số lượng, đơn vị tính và độ chính xác.
4. Sắp xếp dòng theo line key ổn định nếu thứ tự dòng không mang ý nghĩa.
5. Chuẩn hóa ngày/giờ và timezone.
6. Phân biệt trường thiếu, null, rỗng và giá trị mặc định.
7. Chọn các trường nghiệp vụ có ý nghĩa để so sánh.
8. Loại metadata truyền thông không làm thay đổi nghiệp vụ như message ID, retry count, thời điểm gửi và correlation ID khỏi fingerprint.

Trong tình huống PO-4711, phải so nội dung sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng. Hai dòng có khóa dòng, mã hàng, số lượng, UOM và giá trị tương ứng. Không dùng tổng tiền 700.000 đồng làm bằng chứng duy nhất vì hai tập dòng khác nhau có thể có cùng tổng.

### 6.2. Payload fingerprint

Có thể tính fingerprint từ payload đã chuẩn hóa:

\[
F=Hash(Canonicalize(BusinessPayload))
\]

Fingerprint hỗ trợ so sánh nhanh, nhưng khi có xung đột cần lưu/đối chiếu các trường nghiệp vụ đủ để giải thích. Không đưa dữ liệu nhạy cảm nguyên văn vào log chỉ để phục vụ so sánh.

### 6.3. Trường nào thuộc payload nghiệp vụ?

Ví dụ đơn bán được tạo từ PO đối tác có thể cần:

- Partner và source document reference.
- Buyer/destination được xác minh.
- Sales organization và loại chứng từ.
- Currency, ngày yêu cầu và điều kiện giao hàng nếu hợp đồng có.
- Line key, item, quantity, UOM, unit price, discount/tax theo phạm vi.

Các trường nào được đưa vào fingerprint phải được thống nhất. Một trường thay đổi nhưng không nằm trong fingerprint có thể làm hệ thống coi hai payload khác nhau là giống nhau. Ngược lại, đưa metadata truyền thông vào fingerprint sẽ tạo conflict giả khi retry.

## 7. Phân biệt retry, sửa đổi và giao dịch mới

Không phải mọi request có cùng business key đều nên trả lại kết quả cũ. Cần phân biệt:

| Trường hợp | Khóa nghiệp vụ | Payload | Cách xử lý |
| --- | --- | --- | --- |
| Retry đúng cùng ý định | Giống | Giống sau chuẩn hóa | Trả lại kết quả đã có hoặc tiếp tục tra cứu |
| Cùng khóa nhưng dữ liệu khác | Giống | Khác | Conflict; không tạo mới/ghi đè |
| Sửa chứng từ được duyệt | Theo hợp đồng thao tác sửa và version | Có thay đổi | Đi qua quy trình amendment/change order |
| Bổ sung dòng được hỗ trợ | Theo thao tác ADD_LINE và line key | Chỉ có phần bổ sung | Bổ sung đúng một lần vào chứng từ đã có |
| Giao dịch mới | Khác khóa nghiệp vụ | Có thể giống | Tạo chứng từ mới nếu hợp đồng cho phép |
| Đối tác khác, cùng số PO | Khác partner trong khóa | Có thể giống | Xử lý độc lập |

Một request CREATE cùng khóa nhưng thay đổi số lượng không tự biến thành lệnh sửa. Muốn sửa phải có thao tác, quyền, phiên bản và phê duyệt theo hợp đồng.

## 8. Vòng đời trạng thái idempotency

Một registry idempotency nên lưu trạng thái theo từng khóa và lần truyền.

| Trạng thái | Ý nghĩa | Hành động khi nhận lại cùng khóa |
| --- | --- | --- |
| NEW | Chưa có yêu cầu nào được nhận diện | Tạo bản ghi khóa và bắt đầu xử lý |
| IN_PROGRESS | Một tiến trình đang xử lý | Chờ, trả trạng thái đang xử lý hoặc tra cứu theo policy |
| COMMITTED | Đích đã tạo/cập nhật chứng từ và có tham chiếu | Trả lại cùng kết quả |
| REJECTED | Đã có kết quả từ chối nghiệp vụ cuối | Trả lại lỗi đã ghi; thay đổi cần request/quy trình mới |
| UNKNOWN | Chưa xác định được đích đã commit hay chưa | Tra cứu đích; không tạo mới theo kiểu mù |
| CONFLICT | Cùng khóa nhưng payload/version không tương thích | Trả conflict và tạo exception |
| PARTIAL | Một phần được chấp nhận theo hợp đồng partial | Trả trạng thái từng dòng và chỉ cho phép bổ sung theo policy |
| EXPIRED | Bản ghi khóa hết thời hạn lưu | Tra cứu chứng từ đích bằng business key trước khi quyết định |

Không gộp UNKNOWN với FAILED. FAILED chỉ nên dùng khi có bằng chứng thao tác không tạo hiệu ứng ở đích hoặc đã được xử lý theo kết quả cuối được xác nhận.

## 9. Idempotency registry và lưu trạng thái bền vững

Registry có thể nằm trong integration platform, database nghiệp vụ được hỗ trợ hoặc dịch vụ idempotency chuyên dụng. Tối thiểu cần lưu:

| Trường | Mục đích |
| --- | --- |
| Idempotency key components | Phạm vi và khóa nghiệp vụ |
| Canonical payload fingerprint | So sánh nội dung |
| Source document ID | Tham chiếu nguồn |
| Message ID/attempt ID | Lịch sử từng lần truyền |
| Correlation ID | Truy vết luồng |
| Target document type/ID | Chứng từ ERP đã tạo |
| Processing status | NEW/IN_PROGRESS/COMMITTED/UNKNOWN/... |
| Target response/reference | Kết quả đã xác nhận |
| First/last received time | Thời điểm nhận |
| Commit/response time | Thời điểm xử lý và phản hồi |
| Retry count | Số lần thử lại |
| Owner/exception ID | Người xử lý trường hợp cần xác minh |
| Retention expiry | Thời hạn lưu khóa và lịch sử |

### 9.1. Unique constraint hoặc atomic claim

Khi hai instance cùng nhận một khóa, cần cơ chế atomic claim:

1. Cả hai cùng kiểm tra khóa.
2. Một instance thắng thao tác tạo/claim khóa duy nhất.
3. Instance còn lại nhận conflict/duplicate claim và chuyển sang chờ hoặc tra cứu.
4. Chỉ một tiến trình được quyền thực hiện thao tác tạo chứng từ.

Kiểm tra rồi mới insert theo hai bước không có tính nguyên tử: cả hai instance có thể cùng thấy chưa tồn tại rồi cùng tạo. Dùng unique constraint, compare-and-set, transaction hoặc cơ chế lock bền vững phù hợp nền tảng.

### 9.2. Lưu kết quả và tham chiếu đích

Sau khi ERP commit, cần lưu liên kết từ idempotency key đến target document ID. Nếu integration service chết sau khi ERP tạo chứng từ nhưng trước khi ghi registry, lần gửi lại phải tra cứu được chứng từ ở ERP bằng external reference hoặc cơ chế đối soát đã thiết kế.

Không dựa vào bộ nhớ tạm của iFlow, biến cục bộ hoặc cache không bền vững làm nguồn sự thật duy nhất. Khi restart, scale-out hoặc chuyển node, khóa và kết quả phải còn truy cập được.

## 10. Luồng xử lý CREATE an toàn

~~~mermaid
flowchart TD
    A["Nhận request"] --> B["Xác thực partner, scope và schema"]
    B --> C["Tạo business idempotency key"]
    C --> D["Canonicalize payload và fingerprint"]
    D --> E{"Khóa đã tồn tại?"}
    E -->|Không| F["Atomic claim / tạo IN_PROGRESS"]
    F --> G["Kiểm tra nghiệp vụ và gọi ERP"]
    G --> H{"Đích đã commit?"}
    H -->|Có| I["Lưu target document ID và COMMITTED"]
    H -->|Không rõ| J["Đánh dấu UNKNOWN và tra cứu đích"]
    H -->|Chắc chắn không| K["Lưu kết quả lỗi cuối theo contract"]
    J --> L{"Tra cứu được chứng từ?"}
    L -->|Có| I
    L -->|Không xác định| M["Chờ xác minh, không tạo lại"]
    L -->|Đã xác nhận chưa tạo| G
    E -->|Có, cùng fingerprint| N["Trả kết quả đã lưu / trạng thái hiện tại"]
    E -->|Có, khác fingerprint| O["CONFLICT, không tạo hoặc ghi đè"]
    I --> P["Trả business result"]
    K --> Q["Trả lỗi nghiệp vụ đã xác nhận"]
~~~

Sơ đồ mô tả logic. Điểm quan trọng là kết quả commit tại ERP phải có cách tra cứu bền vững, kể cả khi bước lưu response ở middleware thất bại.

### 10.1. Trình tự chi tiết

1. Xác thực danh tính đối tác và quyền trên tổ chức bán.
2. Kiểm tra schema, document type và operation.
3. Tạo idempotency key từ các trường khóa đã thống nhất.
4. Canonicalize payload và tính fingerprint.
5. Claim khóa một cách nguyên tử.
6. Nếu khóa đã có, so fingerprint và trạng thái.
7. Nếu là request mới, validate nghiệp vụ và gọi ERP.
8. Xác nhận target commit hoặc tra cứu trạng thái.
9. Lưu target document ID, business result và lịch sử attempt.
10. Trả phản hồi đúng đối tác và correlation ID.

## 11. Timeout và kết quả chưa xác định

Timeout chỉ nói rằng bên gọi không nhận được phản hồi trong khoảng chờ. Nó không chứng minh hệ thống đích chưa xử lý.

### 11.1. Phân loại sau timeout

- **Chưa gửi đến đích:** Có bằng chứng request chưa rời middleware hoặc bị từ chối trước khi gọi target.
- **Đích từ chối trước commit:** Có business/technical response xác nhận không tạo chứng từ.
- **Đích đã commit, response mất:** Tra cứu target và trả lại chứng từ đã có.
- **Đang xử lý:** Đích hoặc middleware xác nhận trạng thái pending.
- **Không rõ:** Không có đủ bằng chứng; giữ UNKNOWN và đưa vào đối chiếu.

### 11.2. Quy trình truy vấn lại

1. Giữ nguyên idempotency key, source document key và correlation ID.
2. Tra cứu registry và trạng thái target.
3. Nếu đã có chứng từ, liên kết lại kết quả; không tạo mới.
4. Nếu đang xử lý, chờ theo lịch truy vấn được thống nhất.
5. Nếu xác nhận chưa tạo, chỉ retry khi policy cho phép.
6. Nếu hết số lần truy vấn mà vẫn không rõ, chuyển danh sách cần xác minh cho người phụ trách.

### 11.3. Ví dụ lịch xác minh

Trong tình huống thực hành, thử truy vấn sau **5, 15 và 30 giây** tính từ lúc mất phản hồi. Nếu sau lần thứ ba vẫn chưa xác định được:

- Đưa giao dịch vào danh sách cần xác minh.
- Bàn giao khóa, đối tác, message ID, correlation ID và người phụ trách.
- Không để tác vụ nền và nhân viên cùng xử lý một giao dịch.
- Tra cứu chứng từ đích trước khi quyết định gửi lại.

Đây là lịch của bài mô phỏng, không phải timeout mặc định cho mọi dự án. Thời gian thực tế phải theo SLA, độ trễ ERP và hợp đồng đối tác.

## 12. Gửi đồng thời và chống race condition

Hai request cùng khóa có thể đến trước khi bản ghi idempotency được tạo. Nếu mỗi request tự kiểm tra rồi tiếp tục, cả hai có thể cùng tạo chứng từ.

### 12.1. Cơ chế xử lý

- Unique constraint hoặc atomic claim cho khóa.
- Một owner xử lý khóa trong một thời điểm.
- Request còn lại chờ hoặc tra cứu trạng thái.
- Khóa phải bền vững qua nhiều instance và restart.
- Sau khi ERP commit, target reference phải được lưu hoặc có thể tra cứu lại.

### 12.2. Vì sao in-memory lock không đủ?

Lock trong bộ nhớ của một iFlow/worker chỉ bảo vệ instance đó. Khi có hai instance, autoscaling, restart hoặc failover, mỗi instance có thể giữ một lock riêng. Nếu SAP đã ghi đơn nhưng middleware chưa lưu kết quả, trạng thái lock cục bộ không chứng minh SAP chưa tạo chứng từ.

Trong nhánh gửi đồng thời của bài thực hành:

- Hai lần gửi của A dùng cùng khóa khi chưa có đơn.
- Chỉ một lượt được phép tạo đơn.
- Lượt còn lại chờ hoặc truy vấn lại.
- Thử dừng tiến trình sau khi SAP ghi thành công nhưng trước khi middleware lưu kết quả.
- Kết luận phải dựa trên chứng từ tại SAP, không dựa vào bộ nhớ khóa của iFlow.

## 13. Ranh giới giao dịch, outbox và inbox

Một hệ thống tích hợp có thể gặp khoảng trống giữa commit nghiệp vụ và lưu trạng thái truyền thông.

### 13.1. Transactional outbox

Nếu ứng dụng nguồn hỗ trợ, có thể ghi thay đổi nghiệp vụ và bản ghi outbox trong cùng transaction nội bộ. Tiến trình phát event đọc outbox sau commit. Nhờ vậy, ứng dụng không rơi vào tình huống đã commit đơn nhưng quên phát thông điệp.

Không tự sửa database lõi ERP để triển khai outbox nếu nhà cung cấp không hỗ trợ. Dùng event/API/extension point được công bố.

### 13.2. Consumer inbox/deduplication

Consumer lưu event ID, business key, fingerprint, trạng thái xử lý và kết quả. Khi event được giao lại, consumer nhận diện event đã xử lý và trả kết quả cũ.

Inbox chống giao lặp ở phía consumer; idempotency ở thao tác ERP vẫn cần được bảo đảm tại ranh giới tạo chứng từ. Hai cơ chế bổ trợ nhau.

### 13.3. Không có transaction phân tán thì cần recovery

Nếu không thể commit ERP và integration registry trong cùng transaction:

- Lưu target external reference có thể tra cứu.
- Ghi attempt và correlation trước khi gọi target.
- Sau timeout, query-by-key hoặc reconciliation.
- Chỉ commit trạng thái cuối ở registry khi có bằng chứng.
- Có job đối soát những bản ghi IN_PROGRESS/UNKNOWN quá hạn.

Không đánh dấu COMMITTED chỉ vì đã gửi request; cũng không đánh dấu FAILED chỉ vì mất response.

## 14. Tách ACK kỹ thuật và kết quả nghiệp vụ

Một file EDI hoặc message có thể được nhận ở tầng truyền thông nhưng chưa tạo chứng từ nghiệp vụ.

| Phản hồi | Ý nghĩa | Không được suy diễn thành |
| --- | --- | --- |
| Transport receipt | File/message đã tới endpoint hoặc broker | Đơn đã được tạo |
| Technical ACK | Payload được nhận/đọc qua kiểm tra kỹ thuật ban đầu | ERP đã chấp nhận nghiệp vụ |
| Business acceptance | Nghiệp vụ được chấp nhận theo hợp đồng | Tất cả bước downstream đã hoàn tất |
| Business rejection | Nghiệp vụ bị từ chối, có mã lỗi | Mạng hoặc transport bị lỗi |
| Processing/pending | Đang xử lý hoặc chờ điều kiện | Thành công hoặc thất bại cuối |
| Final business result | Có kết quả nghiệp vụ và tham chiếu chứng từ | Chỉ là biên nhận kỹ thuật |

Trong nhánh EDI của bài thực hành, ACK-12 lúc 10:00 chỉ cho biết tệp đã tới. Phản hồi ORD-12 lúc 10:02 mới nêu kết quả nghiệp vụ, số đơn và trạng thái từng dòng. Không được đóng yêu cầu chỉ dựa trên ACK-12.

## 15. Cùng khóa nhưng payload khác: conflict

Nếu idempotency key đã tồn tại mà payload fingerprint khác, hệ thống cần trả conflict theo hợp đồng. Không tự động:

- Tạo chứng từ thứ hai.
- Ghi đè chứng từ đã tạo.
- Trả kết quả cũ như thể payload mới đã được xử lý.
- Sinh một khóa mới chỉ vì message ID khác.
- Chuyển request CREATE thành thao tác sửa mà không có quyền và quy trình.

### 15.1. Quy trình conflict

1. Ghi nhận khóa và fingerprint hiện tại/đã lưu.
2. Lưu message ID, partner, correlation ID và thời điểm.
3. Trả mã lỗi ổn định, ví dụ IDEMPOTENCY_PAYLOAD_MISMATCH.
4. Liên kết đến target document ID nếu đã tồn tại.
5. Giao process owner/đối tác xác minh ý định.
6. Nếu cần sửa, dùng change order/amendment được phê duyệt với version và thao tác riêng.

### 15.2. Không dùng tổng tiền để so nội dung

Hai đơn có thể cùng tổng 700.000 đồng nhưng khác mặt hàng, số lượng hoặc giá. Cần so từng dòng và trường nghiệp vụ sau chuẩn hóa. Trong ví dụ:

- Dòng 10: M1, 3 chiếc × 100.000 đồng.
- Dòng 20: M2, 5 chiếc × 80.000 đồng.
- Tổng: 700.000 đồng, không thuế.

Nếu M2 đổi từ 5 lên 6 chiếc, tổng mới là 780.000 đồng. Đây là payload khác và phải được xử lý theo quy trình sửa đơn, không phải retry cùng payload.

## 16. Sửa đổi hợp lệ và quản lý phiên bản

Idempotency ngăn một yêu cầu tạo bị thực hiện lặp. Nó không thay thế kiểm soát thay đổi chứng từ.

### 16.1. Tách CREATE và AMEND

- CREATE tạo chứng từ mới theo khóa tạo.
- AMEND thay đổi chứng từ hiện hữu theo target document ID, version và quyền.
- ADD_LINE bổ sung dòng nếu giao diện và hợp đồng cho phép.
- CANCEL/REVERSE có thao tác và kiểm soát riêng.

Không gửi một payload CREATE với cùng khóa nhưng dữ liệu đã sửa rồi kỳ vọng ERP tự hiểu là amendment.

### 16.2. Version sequence

Mỗi thay đổi hợp lệ cần version hoặc sequence tăng đơn điệu trong phạm vi chứng từ. Khi nhận version:

- Version mới hơn: xử lý theo quy trình và kiểm tra quyền.
- Version bằng version đã áp dụng, cùng payload: trả kết quả cũ.
- Version bằng nhưng payload khác: conflict.
- Version cũ hơn: từ chối hoặc giữ chờ theo contract; không ghi lùi trạng thái.
- Thiếu version gốc: tra cứu trạng thái hoặc chờ dữ liệu nền.

### 16.3. Sự kiện đến sai thứ tự

Trong nhánh sự kiện của bài thực hành, bản sửa hợp lệ version 2 với 6 chiếc M2 có thể đến trước bản tạo version 1 với 5 chiếc M2. Version 2 phải được duyệt theo quy trình sửa đơn, độc lập với request MSG-A3.

Consumer cần đọc trạng thái gốc hoặc giữ version 2 chờ theo hợp đồng. Nếu API mô phỏng đã cập nhật nhưng phản hồi bị mất, replay version 2 không được lặp hiệu ứng; version 1 đến muộn không được làm lùi trạng thái về 5 chiếc M2.

## 17. Gửi bù một phần và idempotency theo dòng

Một số giao diện chấp nhận một phần chứng từ. Khi đó, idempotency phải xác định phạm vi ở cấp header, line và thao tác bổ sung.

### 17.1. Khi nào cho phép partial acceptance?

Chỉ cho phép nếu hợp đồng tích hợp, ERP API và quy trình nghiệp vụ hỗ trợ. Cần xác định:

- Có tạo header khi một dòng bị từ chối không?
- Dòng nào đã được tạo và có target line ID nào?
- Dòng lỗi có thể gửi bù riêng không?
- Add operation có khóa riêng hay dùng cùng khóa header kết hợp line key?
- Replay cùng add request có tạo thêm dòng không?
- Tổng trạng thái cuối được xác nhận ở đâu?

Nếu hợp đồng yêu cầu nguyên đơn (all-or-nothing), lần đầu phải không tạo chứng từ khi một dòng không hợp lệ.

### 17.2. Ví dụ EDI-12 / PO-4712

Nhánh độc lập trong bài thực hành quy định:

- Tệp EDI-12 chứa PO-4712 với hai dòng như PO-4711.
- ACK-12 lúc **10:00** chỉ xác nhận tệp đã tới.
- ORD-12 lúc **10:02** gắn kết quả với đơn SO-8201.
- Dòng 10 được chấp nhận, trị giá **300.000 đồng**.
- Dòng 20 bị từ chối do thiếu ánh xạ M2.
- Phản hồi phải có số đơn, dòng 10 đã nhận và lỗi dòng 20.
- Lúc **10:10**, sau khi sửa mapping, gửi bù riêng dòng 20 trị giá **400.000 đồng** cho SO-8201 bằng thao tác bổ sung.
- Phát lại cùng mã bổ sung không tạo dòng thứ ba.
- Kết quả cuối là một đơn, đủ hai dòng, tổng **700.000 đồng**.

Nếu hợp đồng yêu cầu nguyên đơn, lần đầu không tạo chứng từ; không áp dụng quy trình bổ sung dòng này.

### 17.3. Khóa bổ sung dòng

Một add request nên có định danh ổn định theo document, operation và line key/version. Không dùng message ID mới làm bằng chứng đó là dòng mới. Cần giữ:

- Target order ID: SO-8201.
- Source PO: PO-4712.
- Operation: ADD_LINE.
- Source line key: dòng 20.
- Supplement request ID ổn định.
- Payload fingerprint của dòng M2 và số lượng/giá.
- Kết quả thêm dòng và target line ID.

## 18. Hóa đơn đến trước phiếu nhận

Idempotency cũng cần phối hợp với kiểm soát thứ tự nghiệp vụ. Một hóa đơn nhà cung cấp đến trước GR không nhất thiết được ghi nhận ngay.

Trong nhánh độc lập:

- Nhà cung cấp C gửi INV-C trước phiếu nhận GR-C của PO-C.
- Theo quy tắc bài tập, chờ nhận đủ **4 chiếc**, giá **50.000 đồng/chiếc**, rồi mới xét ghi nhận.
- Khi GR-C đến, kiểm tra lại PO, số lượng, giá và tham chiếu.
- Gửi lặp INV-C chỉ tạo một khoản phải trả **200.000 đồng**.
- Không liên kết hóa đơn này với SO-8101.

### 18.1. Trạng thái chờ invoice

Có thể lưu hóa đơn ở trạng thái received/parked/pending match theo khả năng ERP. Cần giữ invoice ID, supplier, PO, line, quantity, unit price, amount, receipt dependency và trạng thái kiểm tra.

Khi GR đến:

1. Kiểm tra đúng supplier và PO.
2. Kiểm tra dòng, số lượng đã nhận và số còn lại.
3. Kiểm tra giá, currency và điều kiện dung sai.
4. Kiểm tra invoice ID đã được xử lý chưa.
5. Ghi nhận một khoản phải trả theo workflow được duyệt.
6. Trả cùng kết quả nếu invoice được gửi lại.

Idempotency chống tạo khoản phải trả lặp; three-way match kiểm tra hóa đơn có phù hợp với PO và GR hay không. Hai kiểm soát bổ trợ nhau.

## 19. Hai người cùng sửa một chứng từ: optimistic concurrency

Idempotency chống lặp cùng một request. Khi hai người dùng khác nhau sửa cùng một chứng từ dựa trên cùng phiên bản, cần thêm kiểm soát đồng thời.

### 19.1. Optimistic concurrency

Khi người dùng đọc chứng từ, hệ thống trả version hoặc ETag. Khi cập nhật, client gửi lại version đã đọc, ví dụ qua If-Match nếu API hỗ trợ. Server chỉ nhận cập nhật nếu version hiện tại vẫn khớp.

Nếu version đã thay đổi, trả conflict/stale version. Người dùng phải đọc lại trạng thái mới và quyết định sửa tiếp; không tự áp dụng thay đổi cũ lên version mới.

### 19.2. Tình huống SUA-1 và SUA-2

Theo bài thực hành, dùng bản sao SO-8101 của A sau MSG-A2, tách khỏi yêu cầu tạo MSG-A3:

| Lúc | Thao tác | Trạng thái tại đích |
| --- | --- | --- |
| 11:00 | Hai người cùng đọc V1 | 3 M1, 5 M2, tổng 700.000 |
| 11:01 | SUA-1 ghi 6 M2 với V1, mạng mất phản hồi sau khi lưu | V2, 3 M1, 6 M2, tổng 780.000 |
| 11:02 | SUA-2 gửi 4 M2 với V1 | Từ chối phiên bản cũ, giữ V2 và 780.000 |
| 11:03 | SUA-1 tra cứu lại, SUA-2 tải bản mới và bỏ thay đổi cũ | Một đơn, một lần sửa thành công |
| 11:04 | XEM thử sửa bằng V2 hợp lệ | Từ chối vì thiếu quyền, dữ liệu giữ nguyên |

### 19.3. Quy tắc xử lý

- SUA-1 phải tra cứu kết quả cập nhật trước khi gửi lại vì response bị mất sau khi lưu.
- SUA-2 không được tự gửi lại thay đổi 4 M2 bằng version mới; phải tải trạng thái mới và quyết định lại.
- XEM bị từ chối vì quyền, dù version gửi lên hợp lệ.
- Ghi lịch sử người sửa, khóa đơn, version trước/sau và kết quả.
- Phân biệt lỗi quyền, xung đột phiên bản và phản hồi bị mất.

Idempotency key cho request cập nhật của SUA-1 giúp retry cùng một lần sửa không lặp hiệu ứng. ETag/version ngăn SUA-2 ghi đè dữ liệu mới. Authorization kiểm tra XEM có quyền sửa hay không. Đây là ba kiểm soát khác nhau.

## 20. Response contract và phản hồi đến muộn

Kết quả cần được lưu theo business key và từng attempt. Khi lần gửi đầu phản hồi muộn sau lần retry:

- Không tạo lại chứng từ.
- Không ghi đè kết quả cuối bằng một trạng thái cũ hơn.
- Liên kết phản hồi với attempt/message tương ứng.
- Nếu cả hai attempt cùng trỏ một target document, duy trì một business result.
- Có thể trả lại cùng số chứng từ cho đối tác theo hợp đồng.
- Lưu lịch sử hai lần truyền để điều tra.

Trong tình huống chính:

- A gửi MSG-A1 lúc **09:00:00**, hệ thống ghi nhận yêu cầu, khóa nghiệp vụ và correlation COR-A.
- SAP lưu SO-8101 lúc **09:00:02** nhưng phản hồi bị mất.
- A gửi MSG-A2 lúc **09:00:10** cùng nội dung.
- Hệ thống tra cứu khóa tại đích, liên kết lại SO-8101 và trả đúng số đơn cho A.
- Kết quả của A1 về muộn lúc **09:00:12**.

Kết quả cuối của A vẫn là một đơn SO-8101; lịch sử có hai lần truyền. Phản hồi muộn của A1 không tạo chứng từ mới và không thay đổi trạng thái đã xác nhận.

## 21. Bảo đảm phản hồi đúng đối tác

Khi nhiều đối tác dùng cùng số chứng từ nguồn, phản hồi phải được định tuyến theo hồ sơ đối tác đã xác minh.

Trong tình huống:

- A mua cho A-01.
- B mua cho B-01.
- Cả hai dùng số PO PO-4711.
- A theo dõi bằng COR-A; B theo dõi bằng COR-B.
- A nhận số đơn SO-8101.
- B nhận số đơn SO-8102.

Không chỉ kiểm tra số PO để định tuyến response. Cần kiểm tra partner identity, channel, endpoint/callback profile, tổ chức bán và correlation. Không gửi target document ID của A cho B dù số PO trùng.

Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh. Không lấy địa chỉ callback từ payload không tin cậy rồi gửi dữ liệu chứng từ đến đó.

## 22. Bảo mật, audit và dữ liệu log

Idempotency registry chứa tham chiếu giao dịch và dữ liệu tích hợp, vì vậy cần bảo vệ:

- Xác thực đối tác và kiểm tra quyền theo partner/organization/document type.
- Tách namespace idempotency theo đối tác và môi trường.
- Không để đối tác đoán hoặc tra cứu khóa của đối tác khác.
- Mask thông tin cá nhân, tài khoản ngân hàng và dữ liệu nhạy cảm trong log.
- Không lưu toàn bộ payload nhạy cảm trong registry nếu không cần.
- Mã hóa dữ liệu lưu và truyền theo chính sách.
- Kiểm soát quyền tra cứu, replay, hủy khóa và xử lý conflict.
- Lưu audit cho người thao tác, phê duyệt và kết quả.

### 22.1. Bằng chứng cần lưu

Theo khóa, lần gửi, thời điểm ghi nhận, đối tác và số chứng từ đích, lưu:

- Business key components.
- Message ID/attempt ID và correlation ID.
- Partner identity đã xác thực.
- Payload fingerprint và schema version.
- Target document type/ID.
- Trạng thái từng lần truyền và business result cuối.
- Thời điểm nhận, commit, response và lần tra cứu.
- Người xử lý/duyệt nếu có can thiệp thủ công.

Không chép dữ liệu nhạy cảm nguyên văn vào nhật ký. Chỉ lưu field cần thiết, fingerprint hoặc reference được kiểm soát.

## 23. Retention và hết hạn khóa idempotency

Không thể lưu mọi khóa vô thời hạn trong mọi hệ thống, nhưng xóa khóa quá sớm có thể làm retry muộn tạo giao dịch trùng.

### 23.1. Xác định retention

Thời hạn lưu phụ thuộc:

- SLA retry của đối tác.
- Thời gian broker có thể redeliver/replay.
- Thời gian xử lý sự cố và đối soát.
- Quy định lưu chứng từ và kiểm toán.
- Khả năng tra cứu target document theo external reference.
- Tính chất nghiệp vụ và nguy cơ duplicate.

Retention cần được phê duyệt theo loại giao dịch. Không dùng một TTL ngắn giống nhau cho đơn hàng, thanh toán và hóa đơn nếu rủi ro khác nhau.

### 23.2. Khi khóa đã hết hạn

Nếu registry không còn bản ghi khóa:

1. Tra cứu target theo external business reference và phạm vi đối tác.
2. Kiểm tra chứng từ, trạng thái, dòng và nội dung.
3. Nếu tìm thấy, khôi phục liên kết và trả kết quả cũ.
4. Nếu không tìm thấy nhưng chưa đủ bằng chứng, giữ UNKNOWN và chuyển xác minh.
5. Chỉ tạo mới khi có bằng chứng chưa tồn tại và policy cho phép.

Nhánh tạm ngừng yêu cầu xóa trạng thái tạm trong bộ mô phỏng để kiểm tra việc tra cứu chứng từ đích khi hết hạn lưu khóa. Đây là kiểm thử quan trọng: registry hết hạn không được biến thành quyền tạo chứng từ mù.

## 24. Quan sát vận hành và chỉ số

Theo dõi idempotency ở cả lớp kỹ thuật và nghiệp vụ:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Request attempts | Tổng số lần truyền |
| Unique business keys | Số ý định nghiệp vụ khác nhau |
| Duplicate attempts | Số lần gửi lại được nhận diện |
| Duplicate document prevented | Số lần tránh được hiệu ứng tạo trùng |
| Idempotency conflict | Cùng khóa nhưng payload khác |
| Unknown outcome count/age | Giao dịch chưa xác định kết quả và tuổi chờ |
| In-progress age | Thời gian khóa ở trạng thái đang xử lý |
| Target lookup success | Tỷ lệ tra cứu được chứng từ đích |
| Late response count | Phản hồi đến muộn sau retry |
| Stale version conflict | Cập nhật dựa trên version cũ |
| Authorization rejection | Request bị từ chối vì quyền |
| Partial acceptance/rejection | Kết quả theo dòng |
| Queue depth/drain time | Tồn đọng và thời gian xử lý sau khi dừng gửi |

### 24.1. Cảnh báo

Nên cảnh báo khi:

- UNKNOWN tồn tại quá SLA.
- Một business key có nhiều target document ID.
- Conflict payload tăng bất thường.
- Registry có IN_PROGRESS quá lâu.
- Tỷ lệ duplicate tăng đột biến.
- Response đến muộn làm thay đổi trạng thái đã chốt.
- Target lookup thất bại hoặc không tìm thấy chứng từ cho một request đã commit.
- Có request từ partner không khớp hồ sơ phản hồi.

Mỗi alert cần owner và runbook. Không tự động xóa khóa hoặc phát lại toàn bộ UNKNOWN chỉ để làm giảm số cảnh báo.

## 25. Kiểm thử tải và năng lực

Idempotency phải được thử dưới tải, đặc biệt khi có nhiều request trùng, concurrency cao và kết quả trả về chậm.

### 25.1. Bộ tải của tình huống

Nhánh tải độc lập quy định:

- Gửi **1.000 yêu cầu tạo** với khóa khác nhau.
- Sau đó gửi lặp **100 yêu cầu** trong số đó bằng message code mới.
- Mỗi đơn dùng cùng hai dòng mẫu: M1 3 chiếc × 100.000 đồng và M2 5 chiếc × 80.000 đồng.
- Có tổng cộng **1.100 lượt gửi**.
- Kết quả cần có **1.000 đơn**, **2.000 dòng**, tổng **700.000.000 đồng**.
- Đo từ lúc nhận request đến kết quả nghiệp vụ.
- Mục tiêu mô phỏng: P95 không quá **3 giây** ở **20 lượt/giây**.
- Hết tồn trong **120 giây** sau khi dừng gửi.
- Báo riêng lỗi và yêu cầu chưa rõ kết quả.

### 25.2. Cách đánh giá

Không lấy số lần HTTP 200 làm số đơn tạo thành công. Phải đối chiếu:

- 1.100 attempts được ghi nhận.
- 1.000 unique business keys.
- 1.000 target orders.
- 2.000 order lines.
- Tổng giá trị 700.000.000 đồng.
- 100 lần gửi lại được liên kết với kết quả đã có.
- Không có duplicate target document.
- Error và UNKNOWN được báo cáo riêng.

Mục tiêu P95 và thời gian drain là ngưỡng mô phỏng, không phải kết quả đo. Chỉ kết luận đạt khi có dữ liệu benchmark với môi trường, payload, cấu hình, thời gian đo và phân vị rõ ràng.

## 26. Tình huống chính: đối tác gửi lại PO-4711 sau khi mất phản hồi

### 26.1. Hợp đồng giả lập

Mã tình huống thực hành: **don-gui-lai**.

Môi trường mô phỏng, giờ Việt Nam ngày **18/06/2026**. Đối tác A gửi đơn mua tới công ty bán VN01. Ở phía SAP, kết quả là đơn bán.

Hai dòng dữ liệu:

| Dòng | Mã hàng | Số lượng | Đơn giá | Thành tiền |
| --- | --- | ---: | ---: | ---: |
| 10 | M1 | 3 chiếc | 100.000 VND | 300.000 VND |
| 20 | M2 | 5 chiếc | 80.000 VND | 400.000 VND |
| **Tổng** |  | **8 chiếc** |  | **700.000 VND** |

Không thuế. So nội dung sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng. Không dùng một mình số PO, mã thông điệp hoặc tổng tiền làm khóa.

Khóa yêu cầu gồm hệ thống nguồn EXT, đối tác, tổ chức bán VN01, loại thao tác tạo và số PO. Mã thông điệp phân biệt từng lượt truyền. A mua cho A-01, B mua cho B-01. Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh.

### 26.2. Diễn biến và kết quả mong đợi

| Giờ | Lần gửi hoặc sự kiện | Bằng chứng cần có |
| --- | --- | --- |
| 09:00:00 | A gửi MSG-A1 cho PO-4711 | Ghi nhận yêu cầu và khóa nghiệp vụ. Dùng mã theo dõi COR-A. |
| 09:00:02 | SAP lưu SO-8101 rồi mất phản hồi | Đích có một đơn. Bên gửi hết thời gian chờ, trung gian chưa xác định kết quả. |
| 09:00:10 | A gửi MSG-A2 cùng nội dung | Tra cứu khóa tại đích, liên kết lại SO-8101 và trả đúng số đơn cho A. |
| 09:00:12 | Thông báo kết quả của A1 về muộn | Giữ một kết quả cuối và lịch sử hai lần truyền, không tạo thêm đơn. |
| 09:01:00 | B gửi MSG-B1 cũng dùng PO-4711 với cùng hai dòng | Tạo SO-8102 cho B, theo dõi bằng COR-B. B không được nhận số đơn của A. |
| 09:02:00 | A gửi MSG-A3 cùng khóa tạo, đổi M2 thành 6 chiếc | Trả xung đột theo hợp đồng mẫu. Muốn sửa đơn phải dùng quy trình thay đổi có thẩm quyền. |

### 26.3. Kiểm tra kết quả cuối

Sau A2:

- Có đúng một đơn của A.
- Target document là SO-8101.
- Có đủ hai dòng, tổng 8 chiếc và 700.000 đồng.
- A1 và A2 có lịch sử truyền riêng nhưng cùng tham chiếu một kết quả nghiệp vụ.

Sau B1:

- Có hai đơn độc lập: SO-8101 của A và SO-8102 của B.
- Mỗi đơn có 8 chiếc, trị giá 700.000 đồng.
- Tổng hai đơn là 16 chiếc và 1.400.000 đồng.

A3 không làm tăng số đơn hoặc thay đổi số lượng. Nếu không kiểm chứng được trạng thái tại đích, giữ yêu cầu chờ đối chiếu, không mặc định đã thất bại. Tách biên nhận kỹ thuật khỏi kết quả nghiệp vụ.

## 27. Các nhánh thử độc lập

**Đặt lại trạng thái trước mỗi nhánh. Không cộng kết quả các nhánh vào ca chính.**

### 27.1. Gửi đồng thời

Hai lần gửi của A tới khi chưa có đơn. Tạo tranh chấp có kiểm soát. Chỉ một lượt được tạo đơn, lượt kia chờ hoặc truy vấn lại.

Thử dừng sau khi SAP ghi thành công nhưng trước khi middleware/iFlow lưu kết quả. Kết luận dựa trên chứng từ đích. Bộ nhớ khóa của riêng iFlow không chứng minh được SAP chưa ghi đơn.

### 27.2. Chấp nhận một phần

Chỉ dùng khi giao diện thử hỗ trợ bổ sung dòng vào đơn đã có. Tệp EDI-12 chứa PO-4712 với hai dòng như PO-4711. Biên nhận ACK-12 lúc 10:00 chỉ cho biết tệp đã tới. Phản hồi ORD-12 lúc 10:02 gắn đơn SO-8201 với dòng 10 được chấp nhận và từ chối dòng 20 do thiếu ánh xạ M2.

Phản hồi phải có số đơn, dòng 10 đã nhận trị giá 300.000 đồng và lỗi dòng 20. Lúc 10:10, sửa ánh xạ và gửi bù riêng dòng 20 trị giá 400.000 đồng cho SO-8201 bằng thao tác bổ sung. Phát lại cùng mã bổ sung không tạo dòng thứ ba. Cuối cùng có một đơn đủ hai dòng, tổng 700.000 đồng. Nếu hợp đồng yêu cầu nguyên đơn thì lần đầu không tạo chứng từ.

### 27.3. Tạm ngừng và truy vấn kết quả

Thử truy vấn kết quả sau 5, 15 và 30 giây tính từ lúc mất phản hồi. Sau lần thứ ba vẫn chưa xác định thì đưa vào danh sách cần xác minh, giao ca kèm khóa và người phụ trách. Không để tác vụ nền và nhân viên cùng xử lý.

Thử xóa trạng thái tạm trong bộ mô phỏng để kiểm tra việc tra cứu chứng từ đích khi hết hạn lưu khóa.

### 27.4. Sự kiện đến sai thứ tự

Bản sửa hợp lệ version 2 với 6 chiếc M2 đến trước bản tạo version 1 với 5 chiếc M2. Version 2 phải được duyệt theo quy trình sửa đơn, độc lập với MSG-A3.

Đọc trạng thái gốc hoặc giữ chờ theo hợp đồng. Thử dừng sau khi API mô phỏng đã cập nhật nhưng trước khi xác nhận thông điệp. Phát lại version 2 và gửi version 1 muộn không được làm lùi trạng thái hoặc lặp tác động.

### 27.5. Tải

Phát 1.000 yêu cầu tạo có khóa khác nhau, sau đó gửi lặp 100 yêu cầu trong số đó bằng mã mới. Mỗi đơn dùng cùng hai dòng mẫu. Hoàn tất phải có 1.100 lượt gửi, 1.000 đơn, 2.000 dòng, tổng 700 triệu đồng.

Đo từ lúc nhận đến kết quả nghiệp vụ. Mục tiêu mô phỏng là phân vị 95 không quá 3 giây ở 20 lượt/giây và hết tồn trong 120 giây sau khi dừng gửi. Báo riêng lỗi và yêu cầu chưa rõ kết quả. Không ghi là đã đạt nếu chưa có số đo.

### 27.6. Hóa đơn mua vào

Trong luồng độc lập, nhà cung cấp C gửi INV-C trước phiếu nhận GR-C của đơn mua PO-C. Theo quy tắc bài tập, chờ nhận đủ 4 chiếc giá 50.000 đồng/chiếc rồi mới xét ghi nhận. Khi GR-C đến, kiểm tra lại đơn, số lượng, giá và tham chiếu.

Gửi lặp INV-C chỉ tạo một khoản phải trả 200.000 đồng. Không liên kết hóa đơn này với SO-8101.

## 28. Hai người sửa cùng một đơn

Dùng bản sao SO-8101 của A sau MSG-A2, tách khỏi yêu cầu tạo MSG-A3. Theo hợp đồng thử, hai người SUA-1 và SUA-2 được phép sửa đơn của A. Tài khoản XEM chỉ được đọc. Mỗi lần sửa phải kèm phiên bản đã đọc, chẳng hạn ETag qua If-Match khi giao diện hỗ trợ. V1 và V2 là ký hiệu cho hai giá trị trả về trong bài thử.

| Lúc | Thao tác | Trạng thái tại đích |
| --- | --- | --- |
| 11:00 | Hai người cùng đọc V1 | 3 M1, 5 M2, tổng 700.000 |
| 11:01 | SUA-1 ghi 6 M2 với V1, mạng mất phản hồi sau khi lưu | V2, 3 M1, 6 M2, tổng 780.000 |
| 11:02 | SUA-2 gửi 4 M2 với V1 | Từ chối phiên bản cũ, giữ V2 và 780.000 |
| 11:03 | SUA-1 tra cứu lại, SUA-2 tải bản mới và bỏ thay đổi cũ | Một đơn, một lần sửa thành công |
| 11:04 | XEM thử sửa bằng V2 hợp lệ | Từ chối vì thiếu quyền, dữ liệu giữ nguyên |

Đối chiếu lịch sử theo người sửa, khóa đơn và phiên bản trước/sau. Không tự gửi lại thay đổi của SUA-2 bằng phiên bản mới. Phân biệt lỗi quyền, xung đột phiên bản và phản hồi bị mất.

Ở bài kiểm thử RAP, kiểm tra trạng thái đối tượng trước và sau mỗi yêu cầu. Ở dự án ứng dụng, nộp thêm phản hồi API, bằng chứng đọc lại và cách giao diện xử lý thông báo.

## 29. Bộ kiểm thử idempotency và concurrency

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **IDEM-01** | Gửi CREATE lần đầu | Một chứng từ được tạo và lưu target ID |
| **IDEM-02** | Retry cùng key, cùng payload, message ID mới | Trả lại cùng target ID, không tạo chứng từ thứ hai |
| **IDEM-03** | Response mất sau target commit | Tra cứu target và khôi phục kết quả |
| **IDEM-04** | Response lần đầu đến muộn sau retry | Một business result, lưu lịch sử cả hai attempts |
| **IDEM-05** | Cùng PO nhưng partner khác | Tạo giao dịch độc lập đúng partner |
| **IDEM-06** | Cùng key nhưng payload khác | Conflict, không ghi đè hoặc tạo mới |
| **IDEM-07** | Hai request đồng thời cùng key | Chỉ một request tạo chứng từ |
| **IDEM-08** | Restart/scale-out sau khi claim khóa | Không mất khóa, không tạo duplicate |
| **IDEM-09** | Xóa trạng thái tạm/registry hết TTL | Tra cứu target trước khi quyết định tạo |
| **IDEM-10** | ACK kỹ thuật có nhưng business result chưa có | Tiếp tục chờ kết quả nghiệp vụ |
| **IDEM-11** | EDI partial line rejection | Trả trạng thái từng dòng và target order ID |
| **IDEM-12** | Replay cùng ADD_LINE request | Không tạo dòng thứ ba |
| **IDEM-13** | Version 2 đến trước version 1 | Không ghi lùi trạng thái; giữ/chờ theo contract |
| **IDEM-14** | Replay version 2 sau khi response mất | Không lặp hiệu ứng cập nhật |
| **IDEM-15** | SUA-2 cập nhật với version cũ | Stale version conflict, giữ dữ liệu V2 |
| **IDEM-16** | User chỉ có quyền đọc gửi update | Authorization rejection, dữ liệu không đổi |
| **IDEM-17** | INV-C gửi trước GR-C rồi gửi lặp | Chờ match GR; chỉ một khoản phải trả 200.000 |
| **IDEM-18** | 1.000 key mới và 100 retry | 1.000 đơn, 2.000 dòng, tổng 700 triệu |

### 29.1. Bằng chứng kiểm thử

Mỗi test cần lưu:

- Input và phiên bản schema.
- Business key, message ID và correlation ID.
- Thời điểm gửi/nhận/commit/response.
- API/EDI technical response và business response.
- Trạng thái registry trước/sau.
- Target document ID và trạng thái chứng từ.
- Số dòng, số lượng và giá trị trước/sau.
- Log/tracing đã mask dữ liệu nhạy cảm.
- Kết quả đối chiếu và người xác nhận.

Không đánh dấu PASS chỉ dựa trên HTTP status hoặc log middleware. Cần đọc trạng thái đối tượng tại ERP và xác nhận số lượng chứng từ/dòng.

## 30. Quy trình vận hành khi gặp yêu cầu chưa rõ kết quả

1. Nhận cảnh báo hoặc ticket với business key, partner và correlation ID.
2. Xác định request đang ở NEW, IN_PROGRESS, UNKNOWN hay COMMITTED.
3. Tra cứu ERP bằng external reference và target document ID nếu đã có.
4. So payload fingerprint và lịch sử các lần truyền.
5. Nếu target đã commit, liên kết kết quả và phản hồi theo đúng partner.
6. Nếu target chắc chắn chưa tạo, kiểm tra lỗi và retry theo policy.
7. Nếu chưa xác định, giữ UNKNOWN và giao một owner xử lý.
8. Nếu payload khác, chuyển conflict cho process owner; không tự sửa.
9. Sau xử lý, kiểm tra một lần duy nhất về chứng từ, dòng và giá trị.
10. Đóng ticket với bằng chứng và nguyên nhân.

### 30.1. Quy tắc giao ca

Danh sách bàn giao cần có:

- Partner và source system.
- Business key/idempotency key.
- Message ID của từng attempt.
- Correlation ID.
- Target document ID nếu tìm thấy.
- Payload fingerprint và version.
- Trạng thái đã xác nhận/chưa xác định.
- Lần truy vấn gần nhất và kết quả.
- Owner hiện tại và bước tiếp theo.

Không để tác vụ nền và nhân viên cùng phát lại một yêu cầu. Phải có cơ chế claim/assignment hoặc trạng thái xử lý độc quyền.

## 31. Vai trò và sản phẩm bàn giao

| Nhóm | Trách nhiệm | Bằng chứng bàn giao |
| --- | --- | --- |
| **Nhóm phát triển ứng dụng** | Thiết kế API, trạng thái ứng dụng, idempotency và optimistic concurrency | API contract, state tests, phản hồi API và bằng chứng đọc lại |
| **Nhóm tích hợp** | Mapping, business key, message ID, retry, lịch sử gửi lại và target reference | Mapping spec, retry history, bảng khóa tới chứng từ |
| **Nhóm ERP** | Xác nhận cách tạo/tra cứu chứng từ và khả năng chống trùng ở đích | Target document evidence, API/query behavior |
| **Nhóm vận hành** | Cảnh báo, quyết định retry, xử lý UNKNOWN và giao ca | Alert/runbook, approver, recovery confirmation |
| **Security/IAM** | Xác thực partner, quyền và bảo vệ dữ liệu | Access matrix, audit evidence |
| **QA/Test lead** | Kiểm thử RAP/SIT/UAT và quản lý defect | Test result, state comparison, sign-off |
| **Process owner** | Phê duyệt thay đổi nghiệp vụ và ngoại lệ | Change approval, conflict decision |
| **PM/PMO** | Quản lý phụ thuộc, tiêu chí nghiệm thu và quyết định go-live | Decision log, acceptance record |

## 32. Checklist thiết kế và nghiệm thu

- [ ] Khóa idempotency gồm source system, partner, tổ chức, operation và business document key theo hợp đồng.
- [ ] Message ID phân biệt từng lần truyền, không thay thế business key.
- [ ] Correlation ID được dùng để truy vết toàn luồng.
- [ ] Payload được canonicalize trước khi so sánh fingerprint.
- [ ] Quy tắc chuẩn hóa số lượng, UOM, line order, null và precision được định nghĩa.
- [ ] Cùng key/cùng payload trả lại cùng kết quả.
- [ ] Cùng key/khác payload trả conflict và không tạo/ghi đè chứng từ.
- [ ] Unique constraint/atomic claim xử lý request đồng thời.
- [ ] Registry bền vững qua restart, scale-out và failover.
- [ ] Target document ID có thể tra cứu sau khi response mất hoặc registry hết hạn.
- [ ] UNKNOWN được phân biệt với FAILED và có owner/SLA.
- [ ] ACK kỹ thuật được tách khỏi kết quả nghiệp vụ.
- [ ] Late response không làm thay đổi kết quả cuối hoặc tạo duplicate.
- [ ] Partner routing được xác minh; đối tác khác cùng số PO được xử lý độc lập.
- [ ] CREATE, AMEND, ADD_LINE và CANCEL có quy tắc riêng.
- [ ] Version sequence ngăn cập nhật cũ ghi đè trạng thái mới.
- [ ] Optimistic concurrency và authorization được kiểm thử độc lập.
- [ ] Partial acceptance chỉ bật khi contract/API hỗ trợ; all-or-nothing không tạo chứng từ một phần.
- [ ] Invoice-before-GR có trạng thái chờ và idempotency riêng.
- [ ] Retention đủ dài; hết TTL vẫn có quy trình tra cứu target.
- [ ] Log, audit và alert không để lộ dữ liệu nhạy cảm.
- [ ] Tải, P95 và backlog drain được đo bằng kết quả thực tế.
- [ ] Test evidence xác nhận trạng thái đối tượng ERP, không chỉ response kỹ thuật.
- [ ] Runbook UNKNOWN, replay, conflict, giao ca và escalation được bàn giao.

**Kết quả mong đợi:** Idempotency được thiết kế đúng giúp hệ thống tiếp nhận nhiều lần truyền nhưng chỉ tạo đúng chứng từ theo ý định nghiệp vụ. Khi khóa, fingerprint, trạng thái bền vững, tra cứu đích, version và quyền được quản lý cùng nhau, doanh nghiệp có thể phục hồi sau mất phản hồi, xử lý đồng thời và gửi bù mà vẫn giữ được tính toàn vẹn của đơn hàng, hóa đơn và dữ liệu ERP.
