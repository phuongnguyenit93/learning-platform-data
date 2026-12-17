# Đối soát hai phía và phục hồi khi một hệ thống ngừng hoạt động

## 1. Vì sao tích hợp phải đối soát ở cả hai phía?

Một yêu cầu có thể rời khỏi hệ thống nguồn, đi qua middleware và được hệ thống đích xử lý thành công, nhưng phản hồi lại bị mất trên đường về. Khi đó, bên gửi chỉ thấy timeout và không biết đơn hàng đã được tạo hay chưa. Nếu gửi lại như một yêu cầu mới, hệ thống đích có thể tạo thêm chứng từ. Ngược lại, nếu người dùng nghĩ yêu cầu đã thành công và không kiểm tra, giao dịch có thể bị bỏ sót.

Đây là tình huống thường gặp trong tích hợp ERP: **kết quả nghiệp vụ tại đích và trạng thái mà nguồn quan sát được có thể tạm thời khác nhau**. Mất phản hồi không đồng nghĩa giao dịch thất bại; nhận được biên nhận kỹ thuật cũng không đồng nghĩa giao dịch nghiệp vụ đã hoàn tất.

Trong dịch vụ **ERP_IMPLEMENTATION**, đối soát hai phía là cơ chế kiểm soát xuyên suốt API, EDI, message broker, middleware, ERP và các hệ thống đối tác. Nó phải trả lời được:

- Hệ thống nguồn đã gửi yêu cầu nào, cho đối tác nào, với nội dung nào?
- Middleware đã nhận, chuyển tiếp, retry hoặc giữ thông điệp ở trạng thái nào?
- Hệ thống đích đã tạo/cập nhật đối tượng nghiệp vụ nào, vào thời điểm nào?
- Phản hồi kỹ thuật và kết quả nghiệp vụ đã về nguồn chưa?
- Nếu chưa rõ kết quả, ai truy vấn, ai được phép chạy lại và dựa trên bằng chứng nào?
- Làm sao bảo đảm một yêu cầu nghiệp vụ chỉ tạo một tác động dù có nhiều lần truyền?

**Đối soát hai phía (two-sided reconciliation)** là việc so sánh trạng thái và bằng chứng ở nguồn, lớp tích hợp và đích theo cùng khóa nghiệp vụ, lần truyền, phiên bản và đối tượng đích. Kết quả đối soát phải phân biệt thành công, thất bại, đang xử lý, xung đột và chưa xác định; mỗi trạng thái cần hành động và chủ sở hữu rõ ràng.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt business key, message ID, correlation ID và target document ID.
- Thiết kế idempotency để gửi lại không tạo thêm chứng từ.
- Phân biệt technical acknowledgement với business response.
- Xây dựng trạng thái end-to-end và bảng đối soát nguồn–middleware–đích.
- Xử lý timeout, phản hồi muộn, gửi đồng thời, retry và replay an toàn.
- Phục hồi sau khi một hệ thống ngừng hoạt động mà không mất hoặc nhân đôi giao dịch.
- Kiểm soát chấp nhận một phần, thứ tự sự kiện, phiên bản và sửa đổi đồng thời.
- Đo tải, độ trễ, backlog và thời gian phục hồi bằng số liệu kiểm thử.

## 2. Mô hình giao dịch xuyên hệ thống

Một giao dịch tích hợp thường đi qua các thành phần:

1. **Source system:** hệ thống đối tác hoặc ứng dụng khởi tạo yêu cầu.
2. **Integration layer:** API gateway, EDI translator, middleware hoặc message broker.
3. **Target system:** ERP hoặc ứng dụng có thẩm quyền tạo/cập nhật chứng từ nghiệp vụ.
4. **Response path:** phản hồi kỹ thuật và nghiệp vụ quay lại nguồn qua lớp tích hợp.
5. **Reconciliation/monitoring:** nơi đối chiếu trạng thái, xử lý ngoại lệ và lưu bằng chứng.

Luồng logic: Source gửi request và business key → Integration tiếp nhận/kiểm tra/chuyển tiếp → Target xử lý và tạo document ID → Integration chuyển business response → Source cập nhật trạng thái. Song song, mỗi lớp ghi nhật ký của mình; tác vụ reconciliation ghép các nhật ký theo business key, message ID, correlation ID và target document ID.

Sơ đồ logic này áp dụng cho API đồng bộ, EDI file, message queue hoặc event-driven integration. Dù dùng công nghệ nào, cần có khóa tương quan đủ để truy lại cùng một giao dịch từ nguồn đến đích.

### 2.1. Ba lớp trạng thái

| Lớp | Ví dụ trạng thái | Ý nghĩa |
|---|---|---|
| Truyền thông | Sent, received, delivered, timeout, retrying | Thông điệp đã đi qua kênh đến đâu |
| Xử lý tích hợp | Validated, transformed, queued, forwarded, rejected | Middleware đã kiểm tra và xử lý thông điệp ra sao |
| Nghiệp vụ đích | Created, accepted, partially accepted, rejected, updated | ERP đã tạo hoặc thay đổi chứng từ gì |

Không gộp các lớp này thành một cờ SUCCESS/FAILED duy nhất. Một thông điệp có thể được broker nhận thành công nhưng ERP từ chối do thiếu mapping vật tư. Một API có thể trả timeout sau khi ERP đã commit đơn hàng. Một đơn có thể được chấp nhận một phần theo hợp đồng giao diện.

## 3. Thiết kế các khóa đối soát

### 3.1. Business key

Business key xác định yêu cầu nghiệp vụ cần được xử lý một lần. Với đơn PO trong bài thực hành, khóa yêu cầu gồm:

- Hệ thống nguồn: EXT.
- Đối tác: A hoặc B.
- Tổ chức bán: VN01.
- Loại thao tác: tạo đơn.
- Số PO của đối tác.

Có thể biểu diễn:

**Business key = Source system + Partner + Sales organization + Operation type + Partner PO number.**

Khóa này giúp phân biệt PO-4711 của A với PO-4711 của B. Không dùng riêng số PO vì hai đối tác có thể dùng cùng số. Không dùng riêng message ID vì mỗi lần truyền lại có thể có mã thông điệp mới. Không dùng riêng tổng tiền vì nhiều đơn khác nhau có thể cùng tổng giá trị.

Business key phải được chuẩn hóa theo hợp đồng, nhưng không được xóa thành phần có ý nghĩa. Cần xác định phạm vi duy nhất, thời gian lưu, xử lý khi đối tác tái sử dụng số PO và loại thao tác tạo/sửa/hủy.

### 3.2. Message ID

Message ID phân biệt từng lần truyền hoặc từng thông điệp. Trong case:

- MSG-A1 là lần gửi đầu của A.
- MSG-A2 là lần gửi lại cùng yêu cầu.
- MSG-A3 là thông điệp mới của A nhưng nội dung đã thay đổi.
- MSG-B1 là lần gửi của đối tác B.

Message ID dùng để trace một lần truyền, phát hiện retry trùng và giữ lịch sử. Nó không thay thế business key. Hai message ID khác nhau có thể đại diện cùng một yêu cầu nghiệp vụ.

### 3.3. Correlation ID

Correlation ID liên kết các sự kiện thuộc cùng một hành trình xử lý. Trong bài thực hành, A dùng COR-A và B dùng COR-B. Correlation ID có thể đi qua nhiều service và log, nhưng phải tránh dùng chung giữa các đối tác hoặc các yêu cầu khác nhau.

### 3.4. Target document ID

Target document ID là mã chứng từ được hệ thống đích cấp sau khi tạo thành công, ví dụ SO-8101 hoặc SO-8102. Đây là bằng chứng quan trọng để trả lời nguồn rằng yêu cầu đã tạo ra đối tượng nào.

### 3.5. Không nhầm bốn loại định danh

| Định danh | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Business key | Yêu cầu nghiệp vụ nào? | EXT + A + VN01 + CREATE + PO-4711 |
| Message ID | Lần truyền nào? | MSG-A1, MSG-A2 |
| Correlation ID | Các bước/log nào thuộc cùng hành trình? | COR-A |
| Target document ID | ERP đã tạo chứng từ nào? | SO-8101 |

Lưu cả bốn loại cùng quan hệ giữa chúng. Nếu chỉ lưu message ID, khó nhận ra hai lần gửi là cùng một yêu cầu. Nếu chỉ lưu business key, khó phân biệt các lần truyền, phản hồi muộn và thứ tự sự kiện.

## 4. So sánh nội dung yêu cầu và phát hiện xung đột

Idempotency chỉ an toàn khi hệ thống biết một yêu cầu mới là bản gửi lại cùng nội dung hay là một yêu cầu sửa đổi khác nội dung.

### 4.1. Chuẩn hóa trước khi so sánh

Trong case PO-4711, nội dung được so sánh sau khi chuẩn hóa:

- Số lượng theo kiểu số và độ chính xác đã thỏa thuận.
- Đơn vị tính theo mã UOM chuẩn.
- Thứ tự dòng không làm thay đổi ý nghĩa; dùng số dòng hoặc khóa dòng nghiệp vụ ổn định.
- Mã vật tư theo mapping đã được phê duyệt.
- Tiền tệ, đơn giá, thuế và điều kiện giao dịch theo hợp đồng.

Không được chuẩn hóa bằng cách xóa mọi khác biệt. Ví dụ 5 chiếc và 6 chiếc là nội dung khác; M2 và M1 là hai vật tư khác; VND và USD không thể coi là tương đương.

### 4.2. Content fingerprint/hash

Có thể tạo fingerprint từ payload nghiệp vụ đã chuẩn hóa để so sánh nội dung giữa các lần gửi. Hash hỗ trợ phát hiện payload giống nhau nhưng không tự xác định quyền sửa hoặc tính hợp lệ của giao dịch.

Nên lưu:

- Hash của payload gốc để audit.
- Hash của nội dung chuẩn hóa để so sánh.
- Phiên bản schema và phiên bản quy tắc chuẩn hóa.
- Business key và Message ID.
- Thời điểm nhận và nguồn gửi.

Nếu cùng business key nhưng hash nội dung khác, không tự coi là retry. Phải áp dụng hợp đồng nghiệp vụ: từ chối xung đột, yêu cầu thao tác sửa có thẩm quyền hoặc xử lý theo version.

### 4.3. Ví dụ PO-4711

| Lần gửi | Business key | Message ID | Nội dung | Kết quả |
|---|---|---|---|---|
| A gửi lần đầu | EXT + A + VN01 + CREATE + PO-4711 | MSG-A1 | M1: 3 × 100.000; M2: 5 × 80.000 | Tạo SO-8101 |
| A gửi lại | Cùng khóa, cùng nội dung | MSG-A2 | Giống A1 sau chuẩn hóa | Trả lại SO-8101, không tạo đơn mới |
| A gửi thay đổi | Cùng khóa tạo, nội dung khác | MSG-A3 | M2 đổi thành 6 chiếc | Trả xung đột theo hợp đồng mẫu |
| B gửi | EXT + B + VN01 + CREATE + PO-4711 | MSG-B1 | Cùng hai dòng và tổng tiền | Tạo SO-8102 riêng cho B |

Tổng giá trị đơn gốc:

\[
3\times100.000+5\times80.000=700.000\text{ VND}.
\]

Tổng số lượng là 8 chiếc. Đối với A3, nếu M2 là 6 chiếc thì tổng sẽ là:

\[
3\times100.000+6\times80.000=780.000\text{ VND}.
\]

Đây là payload khác nội dung. Theo hợp đồng của ca chính, phải trả xung đột; muốn sửa đơn đã tạo phải đi qua quy trình thay đổi có thẩm quyền. Không dùng message ID mới để lách kiểm soát business key.

## 5. Idempotency và chống tạo chứng từ trùng

### 5.1. Ý nghĩa

Một thao tác là **idempotent** khi thực hiện lặp lại với cùng định danh và cùng nội dung không làm tăng thêm tác động nghiệp vụ sau lần thành công đầu tiên.

Với lệnh tạo đơn:

- Lần đầu: tạo SO-8101 và lưu quan hệ với business key.
- Lần gửi lại cùng nội dung: tra cứu business key, trả lại SO-8101.
- Không tạo SO mới.
- Lưu message ID mới như một lần truyền khác của cùng yêu cầu.

### 5.2. Bảng idempotency

Một bảng kiểm soát có thể gồm:

| Trường | Mục đích |
|---|---|
| Business key | Khóa duy nhất của yêu cầu nghiệp vụ |
| Payload hash | Phân biệt cùng nội dung và nội dung khác |
| First message ID | Lần truyền đầu |
| Related message IDs | Các lần gửi lại |
| Correlation ID | Liên kết log xuyên hệ thống |
| Processing status | Received, processing, committed, rejected, unknown |
| Target document ID | Chứng từ đích nếu đã tạo |
| Created/updated timestamp | Thời điểm nhận và cập nhật |
| Response status/body reference | Kết quả đã trả về nguồn |
| Lock/version | Kiểm soát cạnh tranh và thứ tự cập nhật |

Ràng buộc duy nhất nên đặt ở nơi có thẩm quyền bảo đảm tạo chứng từ một lần, thường là ERP/target hoặc một cơ chế phối hợp có tính nhất quán với target. Bảng idempotency riêng ở middleware có thể giúp giảm tải và trace, nhưng không chứng minh target chưa commit nếu trạng thái trong middleware bị mất.

### 5.3. Xử lý cùng khóa, cùng nội dung

| Trạng thái đã lưu | Yêu cầu mới | Hành động |
|---|---|---|
| Chưa tồn tại | Yêu cầu hợp lệ | Đăng ký xử lý và tạo chứng từ |
| Processing | Cùng khóa, cùng hash | Trả trạng thái đang xử lý hoặc cho truy vấn; không tạo lần hai |
| Committed | Cùng khóa, cùng hash | Trả lại target document ID và kết quả đã lưu |
| Rejected | Cùng khóa, cùng hash | Trả lại kết quả từ chối theo hợp đồng; chỉ thử lại sau khi điều kiện thay đổi được phép |
| Committed | Cùng khóa, hash khác | Xung đột nội dung; không tự ghi đè |
| Unknown | Cùng khóa, bất kỳ hash nào | Tra cứu trạng thái tại target trước khi quyết định |

### 5.4. Ranh giới transaction

Nếu middleware ghi trạng thái COMMITTED trước khi ERP commit, nguồn có thể nhận kết quả thành công dù target chưa tạo đơn. Nếu middleware chỉ ghi sau khi nhận phản hồi, phản hồi có thể mất sau khi ERP đã commit. Do đó cần thiết kế theo hướng:

- Target kiểm tra business key hoặc external reference trước khi tạo.
- Ghi nhận business key và target document ID trong cùng ranh giới nhất quán với việc tạo chứng từ, nếu nền tảng hỗ trợ.
- Nếu không thể cùng transaction, dùng trạng thái PROCESSING/UNKNOWN và quy trình truy vấn đối tượng đích.
- Có unique constraint hoặc cơ chế chống tạo trùng tại target khi phù hợp.
- Lưu kết quả đã tạo để retry có thể trả cùng kết quả.

Không tuyên bố exactly-once delivery chỉ vì broker hoặc middleware có retry. Mạng có thể gửi lặp; mục tiêu thực tế là **tác động nghiệp vụ một lần nhờ idempotency và đối soát**.

## 6. Tách technical ACK và business response

### 6.1. Technical ACK

ACK kỹ thuật xác nhận một thông điệp đã được nhận ở một tầng truyền thông hoặc giao diện. Nó có thể chỉ có nghĩa:

- File đã tới cổng EDI.
- Message broker đã nhận và lưu message.
- API gateway đã nhận request.
- Middleware đã tiếp nhận payload vào queue.

ACK không tự chứng minh ERP đã tạo chứng từ.

### 6.2. Business response

Business response xác nhận kết quả xử lý nghiệp vụ:

- Đã tạo chứng từ và cấp target document ID.
- Chấp nhận một phần, nêu rõ dòng nào thành công/thất bại.
- Từ chối vì validation, mapping, quyền hoặc trạng thái.
- Xung đột do cùng business key nhưng nội dung khác.

### 6.3. Ví dụ PO-4711 và EDI-12

Ở ca chính PO-4711, nguồn cần kết quả nghiệp vụ để biết A đã có SO-8101. Việc middleware nhận MSG-A2 hoặc ACK truyền thông không đủ để xác nhận đơn mới đã được tạo.

Ở nhánh chấp nhận một phần của PO-4712:

- ACK-12 lúc 10:00 chỉ xác nhận tệp EDI-12 đã tới.
- ORD-12 lúc 10:02 là business response: SO-8201 được tạo với dòng 10 được chấp nhận trị giá 300.000 VND, dòng 20 bị từ chối do thiếu mapping M2.
- Lúc 10:10, sau khi sửa mapping, gửi bù riêng dòng 20 trị giá 400.000 VND vào SO-8201 bằng thao tác bổ sung được hỗ trợ.
- Phát lại cùng mã bổ sung không tạo dòng thứ ba.
- Kết quả cuối có một đơn, hai dòng, tổng 700.000 VND.

Nếu hợp đồng yêu cầu nguyên đơn, lần gửi đầu phải bị từ chối toàn bộ và không tạo chứng từ. Không được tự áp dụng partial acceptance nếu hợp đồng đối tác không cho phép.

## 7. Đối soát hai phía theo trạng thái

### 7.1. Bảng đối soát tối thiểu

| Source | Integration | Target | Diễn giải | Hành động |
|---|---|---|---|---|
| Sent | Received/Queued | Chưa có | Đang chờ xử lý | Theo dõi trong SLA |
| Sent | Forwarded | Processing | Đang xử lý | Chờ business response hoặc query |
| Timeout/Unknown | Delivered | Document exists | Target đã commit, phản hồi bị mất | Truy vấn và trả lại document ID |
| Sent | Failed before delivery | No document | Chưa tới target | Retry có kiểm soát |
| Sent | Delivered | Rejected | Target đã xử lý và từ chối | Sửa dữ liệu theo quy trình rồi gửi thao tác hợp lệ |
| Sent | Partial | Partially accepted | Một phần dòng được nhận | Đối soát theo từng dòng |
| Sent | Duplicate delivery | Existing document | Cùng yêu cầu đã xử lý | Trả kết quả cũ, không tạo mới |
| Sent | No reliable status | Unknown | Chưa đủ bằng chứng | Đưa vào reconciliation queue |

### 7.2. Đối soát theo khóa, không chỉ theo tổng

Với đơn hàng, tối thiểu phải đối chiếu:

- Đối tác và tổ chức bán.
- Business key và Message ID.
- PO number và loại thao tác.
- Payload hash hoặc các dòng đã chuẩn hóa.
- Target document ID.
- Số dòng, mã vật tư, quantity, UOM, đơn giá và tổng giá trị.
- Trạng thái nghiệp vụ, timestamp và kết quả phản hồi.

Tổng tiền có thể giống nhau dù dòng hàng hoặc đối tác sai. Vì vậy phải đối chiếu ở mức header và line; khi có partial acceptance phải đối chiếu từng dòng.

### 7.3. Quy tắc kết luận

- **Reconciled success:** target document tồn tại, nội dung đúng, nguồn đã có kết quả nghiệp vụ.
- **Reconciled rejection:** target xác nhận từ chối và không có tác động nghiệp vụ ngoài dự kiến.
- **Pending:** đang xử lý trong thời gian SLA.
- **Unknown:** chưa thể chứng minh target đã hoặc chưa commit.
- **Conflict:** cùng business key nhưng payload hoặc version không phù hợp.
- **Partial:** chỉ một phần dòng được chấp nhận theo hợp đồng.

Không đóng một giao dịch UNKNOWN chỉ vì đã retry đủ số lần. Phải truy vấn target hoặc chuyển xử lý thủ công có kiểm soát.

### 7.4. Bảng đối soát cho PO-4711

| Message | Business key | Target evidence | Source response | Kết luận |
|---|---|---|---|---|
| MSG-A1 | EXT + A + VN01 + CREATE + PO-4711 | SO-8101 đã commit lúc 09:00:02 | Phản hồi bị mất | UNKNOWN tại nguồn, committed tại target |
| MSG-A2 | Cùng business key và payload A1 | Tra cứu thấy SO-8101 | Trả SO-8101 cho A | Reconciled success; không tạo thêm đơn |
| Response A1 muộn | Cùng hành trình COR-A | Cùng SO-8101 | Ghi nhận phản hồi muộn | Không đổi document ID hoặc tạo tác động mới |
| MSG-B1 | EXT + B + VN01 + CREATE + PO-4711 | SO-8102 đã commit | Trả SO-8102 cho B | Reconciled success độc lập |
| MSG-A3 | Cùng khóa tạo của A, payload hash khác | SO-8101 vẫn giữ nội dung ban đầu | Trả conflict cho A | Không tạo đơn và không sửa SO-8101 |

Kênh trả kết quả phải lấy từ hồ sơ đối tác đã xác minh. A mua cho account A-01 và chỉ nhận kết quả SO-8101 của A; B mua cho account B-01 và chỉ nhận SO-8102 của B. Không định tuyến phản hồi chỉ theo PO number hoặc nội dung payload. Khi gửi kết quả, kiểm tra partner identity, endpoint/callback đã đăng ký và correlation ID để tránh lộ số chứng từ của đối tác khác.

## 8. Phục hồi khi một hệ thống ngừng hoạt động

### 8.1. Phân biệt lỗi trước và sau khi target commit

| Tình huống | Có thể kết luận chưa tạo chứng từ? | Hướng xử lý |
|---|---|---|
| Request chưa rời source | Có, nếu source chứng minh chưa gửi | Gửi theo lịch khi kết nối phục hồi |
| Middleware từ chối trước khi forward | Có, nếu log xác nhận chưa chuyển target | Sửa lỗi validation/mapping rồi gửi lại theo hợp đồng |
| Target không khả dụng và không nhận request | Có thể, nếu có bằng chứng chắc chắn chưa nhận/commit | Retry có kiểm soát sau khi target phục hồi |
| Target nhận request nhưng timeout trước response | Không | Tra cứu business key tại target trước khi retry |
| Target đã commit, response bị mất | Không; chứng từ đã tồn tại | Lấy lại kết quả và target document ID |
| Middleware lưu response lỗi sau khi target commit | Không | Reconcile target, sửa trạng thái middleware và trả kết quả đúng |
| Không thể xác định target có commit hay không | Không | Đặt UNKNOWN, ngăn tạo mới, chuyển queue xác minh |

Điểm quyết định là **ranh giới commit của hệ thống đích**. Nếu không biết request đã vượt qua ranh giới này chưa, không được suy luận thất bại chỉ từ timeout.

### 8.2. State machine đề xuất

Một luồng tạo đơn có thể dùng các trạng thái:

| Trạng thái | Điều kiện vào | Hành động/điều kiện ra |
|---|---|---|
| RECEIVED | Middleware nhận payload | Kiểm tra schema, đối tác, business key |
| VALIDATED | Payload hợp lệ | Chuẩn hóa và tính fingerprint |
| REGISTERED | Đã đăng ký business key | Kiểm tra khóa trùng/đang xử lý |
| FORWARDED | Request đã gửi tới target | Chờ kết quả hoặc query |
| PROCESSING | Target đang xử lý | Theo dõi theo SLA |
| COMMITTED | Target xác nhận đã tạo/cập nhật | Lưu target ID và business response |
| REJECTED | Target từ chối nghiệp vụ | Lưu mã lỗi và nguyên nhân |
| PARTIAL | Target chấp nhận một phần | Đối soát theo từng dòng |
| UNKNOWN | Timeout hoặc trạng thái không chắc chắn | Không tạo mới; query/reconcile |
| RECONCILED | Nguồn, integration và target đã khớp | Đóng giao dịch |

Không phải mọi hệ thống đều cần đúng tên trạng thái này. Điều cần thiết là các trạng thái có định nghĩa, chủ sở hữu, timeout, hành động tiếp theo và bằng chứng kết thúc.

### 8.3. Quy trình phục hồi khi target ngừng hoạt động

1. Phát hiện outage qua health check, timeout rate, queue lag hoặc lỗi kết nối.
2. Dừng gửi đồng bộ tới target nếu circuit breaker hoặc chính sách vận hành yêu cầu.
3. Giữ request trong durable queue/outbox, bảo toàn business key, message ID, hash và thứ tự cần thiết.
4. Phân loại request chưa gửi, đã gửi nhưng chưa rõ kết quả và đã commit.
5. Khi target phục hồi, kiểm tra sức khỏe và khả năng tiếp nhận trước khi mở lại luồng.
6. Với trạng thái UNKNOWN, query target theo business key/external reference trước khi retry.
7. Replay theo thứ tự phụ thuộc, có giới hạn tốc độ và idempotency.
8. Thu nhận business response, cập nhật source status và đối soát.
9. Xác nhận queue đã xử lý hết hoặc còn backlog có owner/SLA.
10. Lưu biên bản phục hồi và theo dõi lỗi tái diễn.

### 8.4. Durable queue và transactional outbox

Nếu source cần bảo đảm một yêu cầu đã được ghi nhận để gửi sau, có thể dùng transactional outbox: ghi thay đổi nghiệp vụ và bản ghi outbox trong cùng transaction của source, sau đó worker gửi outbox qua middleware. Điều này giảm nguy cơ source commit dữ liệu nhưng quên phát message.

Ở phía consumer, inbox/idempotency ledger giúp ghi nhận message đã xử lý. Tuy nhiên, inbox riêng và target document commit vẫn có thể lệch nếu không có ranh giới transaction chung hoặc cơ chế tra cứu/đối soát. Vì vậy phải có business key tại target và trạng thái UNKNOWN cho trường hợp không thể kết luận.

## 9. Retry, replay và xử lý timeout an toàn

### 9.1. Retry chỉ dành cho lỗi có thể thử lại

Có thể retry khi:

- Lỗi kết nối tạm thời trước khi target nhận request.
- HTTP 429 hoặc giới hạn tải có chỉ dẫn retry.
- HTTP 5xx theo hợp đồng API, sau khi xác định cơ chế idempotency.
- Broker/consumer tạm ngừng nhưng message còn trong durable queue.

Không tự retry vô hạn khi:

- Target trả lỗi nghiệp vụ như thiếu mapping vật tư hoặc sai tổ chức bán.
- Cùng business key nhưng payload khác.
- Quyền hoặc trạng thái chứng từ không cho phép.
- Kết quả commit chưa rõ và target chưa được query.

### 9.2. Exponential backoff và jitter

Retry nên có khoảng chờ tăng dần, giới hạn số lần và thêm jitter để nhiều consumer không cùng dồn request vào target khi vừa phục hồi. Thời gian retry cụ thể phải dựa trên SLA, giới hạn API, khả năng queue và chính sách đối tác.

Ví dụ lịch thử có thể là 1 giây, 2 giây, 4 giây, 8 giây, sau đó đưa vào queue theo dõi. Đây chỉ là cấu hình minh họa; không dùng lịch này nếu hợp đồng hoặc giới hạn target yêu cầu khác.

### 9.3. Quy tắc trước mỗi lần retry

- Kiểm tra trạng thái message và business key.
- Kiểm tra payload hash/version.
- Query target nếu request có thể đã được commit.
- Giữ nguyên business key và nội dung cho retry cùng yêu cầu.
- Dùng message ID mới cho lần truyền mới nhưng liên kết với message gốc.
- Không tạo business key mới để né duplicate check.
- Ghi rõ retry count, lý do, thời điểm và người/ứng dụng kích hoạt.

### 9.4. Query 5, 15 và 30 giây trong nhánh tạm ngừng

Theo nhánh thực hành:

- Lần đầu query kết quả sau 5 giây từ lúc mất phản hồi.
- Nếu chưa xác định, query lại sau 15 giây.
- Nếu vẫn chưa xác định, query lần thứ ba sau 30 giây.
- Sau lần thứ ba vẫn chưa rõ, đưa vào danh sách cần xác minh, giao ca kèm business key và người phụ trách.

Không được để tác vụ nền và nhân viên cùng xử lý một giao dịch UNKNOWN. Cần một chủ sở hữu hoặc cơ chế claim/lease để chỉ một bên thực hiện bước phục hồi tại một thời điểm.

### 9.5. Xóa trạng thái tạm và tra cứu lại target

Nhánh thử yêu cầu xóa trạng thái tạm trong bộ mô phỏng để kiểm tra khả năng tra cứu chứng từ đích khi hết hạn lưu khóa. Khi trạng thái tạm biến mất:

- Không mặc định business key chưa từng được xử lý.
- Tra cứu ERP theo external reference/business key và đối tác.
- Đối chiếu target document ID, đối tác, dòng hàng, số lượng và thời điểm.
- Nếu tìm thấy một chứng từ đúng, khôi phục mapping và trả kết quả cũ.
- Nếu tìm thấy nhiều chứng từ, mở incident duplicate và dừng xử lý tự động.
- Nếu không tìm thấy và có bằng chứng target đã truy vấn đầy đủ, mới xem xét retry theo phê duyệt.

Bộ nhớ khóa riêng của iFlow/middleware không chứng minh được SAP chưa ghi đơn. Trạng thái nghiệp vụ ở hệ thống đích là bằng chứng quyết định.

## 10. Gửi đồng thời và chống race condition

### 10.1. Hai request cùng business key đến gần như cùng lúc

Nếu hai request của A cùng tới trước khi có đơn, cả hai có thể cùng kiểm tra “chưa tồn tại” rồi cùng tạo chứng từ. Đây là race condition. Chỉ kiểm tra bằng câu lệnh đọc trước khi tạo là chưa đủ.

Cần một cơ chế đồng bộ hóa có thẩm quyền:

- Unique constraint/unique external reference ở target.
- Atomic create-if-absent hoặc upsert có điều kiện.
- Lock theo business key với thời hạn, fencing token và xử lý lock hết hạn.
- Transaction hoặc cơ chế serialize command tại target.
- Khi một request đang processing, request còn lại chờ hoặc query kết quả; không tự tạo mới.

### 10.2. Tại sao lock riêng ở iFlow chưa đủ?

Middleware có thể có nhiều instance hoặc restart; lock trong bộ nhớ có thể mất khi process chết. SAP/ERP vẫn có thể đã commit trong khi iFlow chưa lưu trạng thái. Vì vậy lock ở middleware chỉ là tối ưu điều phối; target phải có cơ chế bảo đảm cuối cùng hoặc có thể truy vấn bằng external reference duy nhất.

### 10.3. Kết quả mong đợi trong nhánh gửi đồng thời

Hai lần gửi của A cùng business key và cùng payload:

- Một lượt được quyền tạo chứng từ.
- Lượt còn lại nhận trạng thái đang xử lý hoặc chờ truy vấn.
- Sau khi target commit, cả hai lần gửi đều quy về cùng target document ID.
- Chỉ có một SO-8101.

Thử cả trường hợp dừng sau khi SAP ghi thành công nhưng trước khi middleware lưu kết quả. Sau restart, middleware phải query target và khôi phục liên kết; không được tạo SO thứ hai.

## 11. Chấp nhận một phần và bổ sung dòng

Chấp nhận một phần là khả năng của hợp đồng giao diện, không phải cách chữa lỗi tùy ý.

### 11.1. Nhánh EDI-12 / PO-4712

EDI-12 chứa PO-4712 với hai dòng tương tự PO-4711:

| Dòng | Vật tư | Số lượng | Đơn giá | Giá trị |
|---|---|---:|---:|---:|
| 10 | M1 | 3 | 100.000 | 300.000 |
| 20 | M2 | 5 | 80.000 | 400.000 |
| **Tổng** | | **8** | | **700.000 VND** |

Diễn biến:

1. 10:00: ACK-12 xác nhận file đã tới.
2. 10:02: ORD-12 xác nhận SO-8201 được tạo; dòng 10 chấp nhận 300.000 VND; dòng 20 từ chối do thiếu mapping M2.
3. 10:10: sửa mapping và gửi bù riêng dòng 20 trị giá 400.000 VND vào SO-8201 bằng thao tác bổ sung.
4. Phát lại cùng mã bổ sung không tạo dòng thứ ba.
5. Đối soát cuối: một đơn, hai dòng, tổng 700.000 VND.

### 11.2. Khóa chống trùng ở cấp dòng

Khi giao diện hỗ trợ bổ sung từng dòng, cần khóa idempotency cấp line, ví dụ:

**Order business key + partner line ID + operation type + amendment ID.**

Không dùng riêng số dòng nếu đối tác có thể tái sử dụng số dòng qua version khác nhau. Bổ sung phải tham chiếu đúng SO-8201, đúng line identity và đúng mã sửa đổi.

### 11.3. Khi hợp đồng yêu cầu nguyên đơn

Nếu hợp đồng yêu cầu toàn bộ đơn phải hợp lệ mới tạo chứng từ, khi dòng 20 thiếu mapping:

- Từ chối toàn bộ đơn.
- Không tạo SO với riêng dòng 10.
- Trả lỗi nghiệp vụ đủ chi tiết để đối tác sửa.
- Sau khi sửa, gửi lại theo quy trình và khóa đã thỏa thuận.

Không trộn hai chính sách partial và all-or-nothing trong cùng endpoint nếu không có version/operation rõ.

## 12. Thứ tự sự kiện và quản lý phiên bản

### 12.1. Vấn đề sự kiện đến sai thứ tự

Trong tích hợp bất đồng bộ, phiên bản 2 có thể đến trước phiên bản 1 do retry, độ trễ mạng hoặc nhiều partition. Nếu hệ thống chỉ áp dụng “message đến sau cùng”, dữ liệu mới có thể bị ghi lùi bởi sự kiện cũ.

Mỗi yêu cầu sửa đổi nên có:

- Business key của đối tượng.
- Operation type: create, change, cancel hoặc append line.
- Version/sequence number.
- Base version hoặc ETag mà người gửi đã đọc.
- Effective timestamp nếu nghiệp vụ cần ngày hiệu lực.
- Message ID và correlation ID.
- Quy tắc xử lý version cũ, version trùng và version bị thiếu.

### 12.2. Nhánh phiên bản 2 đến trước phiên bản 1

Theo ngữ cảnh thực hành, bản sửa hợp lệ phiên bản 2 đổi M2 thành 6 chiếc đến trước bản tạo phiên bản 1 với 5 chiếc M2. Đây là nhánh độc lập với MSG-A3.

Xử lý:

1. Không áp dụng version 2 như một yêu cầu tạo đơn nếu đối tượng gốc chưa tồn tại và hợp đồng chưa cho phép lưu change trước create.
2. Tra cứu trạng thái gốc hoặc giữ version 2 ở trạng thái chờ.
3. Khi version 1 đến, xử lý tạo đơn theo hợp đồng.
4. Sau đó kiểm tra quyền và điều kiện để áp dụng version 2 như một thay đổi đơn.
5. Retry version 2 phải trả lại kết quả của lần cập nhật đã commit.
6. Version 1 đến muộn sau khi version 2 đã commit không được làm lùi đơn về số lượng 5 chiếc M2.

Nếu giao diện hỗ trợ lưu change trước create, cần một quy tắc rõ về buffering, version dependency và thời gian chờ. Không áp dụng bản sửa khi chưa có base object trừ khi hợp đồng cho phép.

### 12.3. Không nhầm sự kiện cũ với yêu cầu sửa mới

MSG-A3 là lần gửi tạo có cùng business key nhưng nội dung khác và bị từ chối theo ca chính. Bản sửa version 2 là một thao tác sửa đơn có thẩm quyền. Hai tình huống khác nhau về operation type và quyền nghiệp vụ; không dùng cơ chế version để biến một lần gửi tạo xung đột thành thay đổi hợp lệ.

## 13. Hai người sửa cùng một đơn: optimistic concurrency

### 13.1. Tình huống

Dùng bản sao SO-8101 của A sau MSG-A2, tách khỏi yêu cầu tạo MSG-A3. Hai người SUA-1 và SUA-2 được phép sửa đơn của A. Tài khoản XEM chỉ được đọc.

Theo hợp đồng thử, mỗi lần sửa phải kèm phiên bản đã đọc, ví dụ ETag qua header If-Match khi giao diện hỗ trợ. Hệ thống chỉ chấp nhận cập nhật nếu version hiện tại vẫn bằng version mà người dùng đã đọc.

### 13.2. Diễn biến và kết quả

| Lúc | Thao tác | Trạng thái tại đích |
|---|---|---|
| 11:00 | Hai người cùng đọc V1 | 3 M1, 5 M2, tổng 700.000 VND |
| 11:01 | SUA-1 ghi 6 M2 với V1, mạng mất phản hồi sau khi lưu | V2, 3 M1, 6 M2, tổng 780.000 VND |
| 11:02 | SUA-2 gửi 4 M2 với V1 | Từ chối phiên bản cũ, giữ V2 và 780.000 VND |
| 11:03 | SUA-1 tra cứu lại, SUA-2 tải bản mới và bỏ thay đổi cũ | Một đơn, một lần sửa thành công |
| 11:04 | XEM thử sửa bằng V2 hợp lệ | Từ chối vì thiếu quyền, dữ liệu giữ nguyên |

### 13.3. Quy tắc kiểm soát

- Cập nhật phải kiểm tra version/ETag tại thời điểm commit, không chỉ lúc đọc.
- Version mismatch trả lỗi conflict (ví dụ HTTP 409/412 theo hợp đồng).
- Người dùng phải tải bản mới và quyết định lại; không tự phát lại thay đổi cũ trên version mới.
- Retry của SUA-1 phải tra cứu kết quả lần cập nhật trước, không áp dụng tăng số lượng lần hai.
- XEM bị từ chối do quyền dù đã có version hợp lệ.
- Audit log ghi người sửa, version trước/sau, thay đổi trường/dòng và thời điểm.

Đây là optimistic concurrency control: nhiều người có thể đọc cùng lúc nhưng chỉ một cập nhật dựa trên version hiện hành được commit. Nếu nghiệp vụ yêu cầu khóa bi quan, phải có lý do và cơ chế giải phóng lock khi timeout.

## 14. Hóa đơn mua vào đến trước phiếu nhận hàng

Đây là luồng mua hàng độc lập, không được liên kết với đơn bán SO-8101.

### 14.1. Tình huống INV-C / GR-C / PO-C

Nhà cung cấp C gửi hóa đơn INV-C trước phiếu nhận hàng GR-C của đơn mua PO-C. Theo quy tắc bài tập, doanh nghiệp chờ nhận đủ 4 chiếc với đơn giá 50.000 VND/chiếc rồi mới xét ghi nhận.

Giá trị hóa đơn:

\[
4\times50.000=200.000\text{ VND}.
\]

### 14.2. Quy trình xử lý

1. Nhận INV-C, ghi nhận invoice reference và trạng thái pending receipt theo hợp đồng.
2. Kiểm tra PO-C, nhà cung cấp, mã vật tư, quantity, price và currency.
3. Chưa ghi nhận khoản phải trả theo quy tắc của bài khi GR-C chưa xác nhận đủ hàng.
4. Khi GR-C đến, kiểm tra số lượng nhận đủ 4 chiếc và tham chiếu đúng PO-C.
5. Thực hiện đối chiếu PO–GR–Invoice (three-way match) theo chính sách.
6. Nếu các điều kiện đạt, ghi nhận một khoản phải trả 200.000 VND.
7. Gửi lặp INV-C phải trả kết quả cũ hoặc trạng thái đã ghi nhận, không tạo khoản AP thứ hai.

### 14.3. Điểm kiểm soát

- Invoice ID và supplier business key phải ổn định.
- Duplicate invoice check cần phạm vi pháp nhân, supplier, invoice number, fiscal year và các trường theo chính sách.
- GR-C là bằng chứng nhận hàng; ACK nhận invoice không thay thế GR.
- Nếu GR nhận thiếu hoặc sai giá, chuyển exception để xử lý chênh lệch.
- Không tự ghép INV-C với SO-8101; đó là hai luồng nghiệp vụ và hai đối tác khác nhau.

## 15. Kiểm thử tải và năng lực phục hồi

### 15.1. Kịch bản tải trong bài thực hành

Phát:

- 1.000 yêu cầu tạo có business key khác nhau.
- Sau đó gửi lặp 100 yêu cầu trong số đó bằng Message ID mới.
- Mỗi yêu cầu có cùng hai dòng mẫu: M1 3 chiếc × 100.000 VND và M2 5 chiếc × 80.000 VND.

Kết quả mong đợi:

| Chỉ tiêu | Giá trị |
|---|---:|
| Tổng lượt gửi | 1.100 |
| Business key duy nhất | 1.000 |
| Số đơn đích | 1.000 |
| Số dòng đích | 2.000 |
| Giá trị mỗi đơn | 700.000 VND |
| Tổng giá trị đơn | **700.000.000 VND (700 triệu)** |

100 lần gửi lặp là retry cùng 100 business key đã có; không tạo thêm 100 đơn. Nếu mỗi yêu cầu có 2 dòng, số dòng cuối là 1.000 × 2 = 2.000.

### 15.2. Mục tiêu đo hiệu năng

Mục tiêu mô phỏng được giao:

- Throughput đầu vào: 20 lượt/giây.
- P95 từ lúc nhận đến kết quả nghiệp vụ: không quá 3 giây.
- Sau khi dừng gửi, backlog phải được xử lý hết trong 120 giây.

Đây là **mục tiêu cần kiểm thử**, không phải kết quả đã đo. Không được ghi “đạt” nếu chưa chạy test và lưu số liệu.

### 15.3. Chỉ số phải báo cáo

- Throughput nhận, forward và business completion.
- P50, P95, P99 latency từ source đến business response.
- Số request timeout, retry, rejected, unknown và partial.
- Queue depth, oldest message age và drain time.
- Số business key duy nhất và số target document thực tế.
- Số duplicate bị chặn và số duplicate tạo nhầm.
- Tỷ lệ lỗi theo đối tác, endpoint và mã lỗi.
- Tỷ lệ yêu cầu chưa rõ kết quả khi kết thúc bài test.

Đo cả tải bình thường, burst, target outage, middleware restart và phục hồi queue. Độ trễ kỹ thuật ACK phải báo riêng với độ trễ business response.

## 16. Giám sát, cảnh báo và vận hành hàng ngày

### 16.1. Dashboard vận hành

Dashboard tích hợp nên có các nhóm:

| Nhóm | Metric/cảnh báo | Hành động |
|---|---|---|
| Availability | Target/API unavailable, connection error | Kích hoạt incident và circuit breaker |
| Delivery | Sent/received/forwarded, delivery failure | Kiểm tra kênh và queue |
| Business result | Created/rejected/partial/unknown | Phân loại theo mã lỗi và owner |
| Latency | P95/P99, time-to-business-response | Điều tra bottleneck |
| Backlog | Queue depth, oldest age, drain rate | Điều tiết tải và ưu tiên xử lý |
| Idempotency | Duplicate request, conflict, duplicate target document | Kiểm tra business key và target guard |
| Reconciliation | Unmatched source/target, unknown aging | Giao queue cho người phụ trách |
| Recovery | Retry count, replay count, recovery time | Đánh giá phục hồi và nguyên nhân gốc |

### 16.2. SLA và escalation

Mỗi loại giao dịch cần SLA theo nghiệp vụ. Ví dụ đơn bán có thể cần phản hồi nhanh hơn một batch cập nhật danh mục; hóa đơn cần thời hạn xử lý theo kỳ kế toán. Đặt:

- Thời gian chờ business response.
- Số lần query trước khi chuyển UNKNOWN.
- Thời gian tối đa nằm trong queue.
- Owner theo domain/đối tác.
- Cấp escalation khi quá SLA.
- Điều kiện đóng incident và xác nhận của business owner.

Không dùng một retry policy chung cho mọi endpoint. Retry create order, retry invoice posting và replay master-data event có rủi ro khác nhau.

### 16.3. Quy trình giao ca

Mỗi giao dịch chưa rõ kết quả khi giao ca phải có:

- Business key, message ID, correlation ID.
- Đối tác, loại thao tác và target document ID nếu có.
- Trạng thái nguồn, middleware, target.
- Payload hash/version và thời điểm gửi gần nhất.
- Các lần query/retry và kết quả.
- Việc đã làm, việc chưa được phép làm.
- Người nhận trách nhiệm và thời điểm phải kiểm tra tiếp.

Một giao dịch UNKNOWN chỉ có một owner/claim tại một thời điểm. Nhân viên trực không được chạy lại nếu tác vụ nền đang giữ lease hoặc đã có lệnh xử lý đang thực hiện.

## 17. Bảo mật, audit và kiểm soát thao tác phục hồi

Đối soát cần đủ dữ liệu để truy nguyên nhưng không nên sao chép toàn bộ thông tin nhạy cảm vào log.

### 17.1. Nguyên tắc bảo mật

- Xác thực đối tác và ứng dụng gửi; kiểm tra chữ ký/chứng thư hoặc cơ chế bảo vệ kênh theo hợp đồng.
- Phân quyền theo partner, operation type và phạm vi pháp nhân.
- Bảo vệ thông tin giá, địa chỉ, người liên hệ, tài khoản ngân hàng và dữ liệu cá nhân.
- Masking hoặc tokenization các trường nhạy cảm trong log và dashboard.
- Không ghi access token, mật khẩu, secret hoặc payload nhạy cảm đầy đủ vào log phổ thông.
- Bảo vệ message ledger và reconciliation report khỏi sửa trái phép.
- Đồng bộ thời gian các hệ thống và lưu timestamp có múi giờ/UTC offset.
- Rà soát quyền truy vấn, replay, cancel, manual resolve và sửa mapping.

### 17.2. Phân tách nhiệm vụ

| Thao tác | Vai trò có thể thực hiện | Kiểm soát |
|---|---|---|
| Xem trạng thái | Support/operations theo phạm vi | Mask dữ liệu nhạy cảm |
| Query target | Integration support/authorized service | Read-only, log query |
| Retry kỹ thuật | Integration operator | Chỉ retry khi phân loại an toàn |
| Replay giao dịch UNKNOWN | Authorized operator + business owner khi cần | Có bằng chứng target và phê duyệt |
| Sửa mapping master | Data steward/owner | Change approval và version |
| Thay đổi chứng từ đã tạo | Business role có thẩm quyền | Workflow nghiệp vụ, không dùng retry tạo mới |
| Đóng incident | Operations + business owner theo SLA | Đối soát đủ nguồn, middleware, target |

Không để người phát hiện lỗi, người sửa mapping và người phê duyệt replay rủi ro cao mặc nhiên là cùng một người nếu chính sách yêu cầu SoD.

### 17.3. Audit trail

Mỗi hành động phục hồi cần lưu:

- Ai thực hiện và theo vai trò nào.
- Business key, Message ID, Correlation ID và target ID.
- Trạng thái trước/sau.
- Lý do retry/replay/manual resolve.
- Bằng chứng query target.
- Payload hash/version, không cần lưu toàn bộ dữ liệu nhạy cảm.
- Thời điểm, kết quả và người phê duyệt.

## 18. Quy trình vận hành và runbook phục hồi

Một runbook có thể được tổ chức theo các bước sau:

1. **Detect:** cảnh báo outage, timeout tăng, queue backlog hoặc business response trễ.
2. **Contain:** ngăn gửi mới nếu target đang không ổn định; giữ durable queue và tránh tạo thêm trạng thái không rõ.
3. **Classify:** chia request thành chưa gửi, chưa tới target, đang xử lý, đã commit, rejected, partial và unknown.
4. **Query:** truy vấn target theo business key/external reference cho mọi trạng thái có thể đã commit.
5. **Decide:** xác định retry, trả lại kết quả cũ, sửa dữ liệu theo workflow hay chuyển xử lý thủ công.
6. **Recover:** khôi phục kết nối, kiểm tra capacity và replay theo thứ tự, rate limit, idempotency.
7. **Reconcile:** đối chiếu nguồn, integration ledger, target document và line detail.
8. **Release:** mở lại luồng theo từng nhóm/đối tác và theo dõi canary.
9. **Close:** business owner xác nhận, đóng backlog, lưu RCA và hành động phòng ngừa.

### 18.1. Điều kiện mở lại luồng

- Target health check ổn định.
- Kết nối và xác thực đối tác hoạt động.
- Query theo business key có kết quả tin cậy.
- Idempotency/unique reference đang hoạt động.
- Queue có capacity và rate limit.
- Người trực và business owner sẵn sàng xử lý exception.
- Có dashboard theo dõi latency, backlog, duplicate và unknown.

### 18.2. Điều kiện dừng replay

Dừng replay khi:

- Target tiếp tục trả lỗi hoặc latency vượt ngưỡng.
- Duplicate target document xuất hiện.
- Số lượng UNKNOWN tăng bất thường.
- Mapping hoặc payload sai theo diện rộng.
- Queue oldest age vượt SLA.
- Business owner chưa xác nhận chính sách xử lý partial/unknown.

Không cố làm hết backlog bằng cách tăng tốc replay nếu target chưa ổn định; điều đó có thể làm outage kéo dài hoặc tăng tác động trùng.

## 19. Kiểm thử SIT/UAT và tiêu chí nghiệm thu

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **INT-REC-01** | A gửi MSG-A1, target tạo SO-8101 nhưng response mất | Trạng thái UNKNOWN; target vẫn có một đơn |
| **INT-REC-02** | A gửi MSG-A2 cùng business key và payload | Trả SO-8101; không tạo đơn thứ hai |
| **INT-REC-03** | A nhận response A1 muộn sau A2 | Giữ một kết quả cuối và lịch sử hai lần truyền |
| **INT-REC-04** | B gửi cùng PO-4711 nhưng partner khác | Tạo SO-8102 riêng cho B |
| **INT-REC-05** | A gửi MSG-A3 đổi M2 từ 5 lên 6 chiếc | Trả conflict theo hợp đồng; không tăng số đơn |
| **INT-REC-06** | Hai request A cùng business key đến đồng thời | Chỉ một lượt tạo đơn; lượt kia query/trả cùng document ID |
| **INT-REC-07** | Middleware dừng sau target commit, trước khi lưu response | Restart query target và khôi phục mapping; không tạo thêm |
| **INT-REC-08** | Xóa trạng thái tạm ở middleware | Tra cứu target; không mặc định request thất bại |
| **INT-REC-09** | Query sau 5, 15, 30 giây vẫn UNKNOWN | Đưa queue xác minh, giao owner; không có hai worker cùng xử lý |
| **INT-REC-10** | EDI-12 có ACK-12 nhưng chưa có ORD-12 | Chỉ ghi nhận technical receipt, chưa kết luận business success |
| **INT-REC-11** | PO-4712 partial: line 10 nhận, line 20 thiếu mapping | Trả rõ SO-8201, trạng thái từng dòng và lỗi |
| **INT-REC-12** | Gửi bù line 20 sau khi sửa mapping | Bổ sung vào SO-8201; retry cùng amendment không tạo dòng thứ ba |
| **INT-REC-13** | Hợp đồng all-or-nothing nhưng một dòng lỗi | Không tạo chứng từ một phần |
| **INT-REC-14** | Version 2 đến trước version 1 | Chờ hoặc xử lý theo dependency; version 1 muộn không ghi lùi dữ liệu |
| **INT-REC-15** | SUA-1/SUA-2 cùng sửa từ V1 | Một cập nhật commit; cập nhật còn lại nhận version conflict |
| **INT-REC-16** | XEM sửa đơn dù chỉ có quyền đọc | Bị từ chối, dữ liệu không đổi |
| **INT-REC-17** | INV-C đến trước GR-C | Pending; chỉ ghi nhận theo điều kiện sau khi GR đủ 4 chiếc |
| **INT-REC-18** | INV-C được gửi lặp | Chỉ một khoản AP 200.000 VND |
| **INT-REC-19** | 1.000 create + 100 retry có Message ID mới | 1.100 lượt gửi, 1.000 đơn, 2.000 dòng |
| **INT-REC-20** | Kiểm thử 20 lượt/giây và drain backlog | Đo P95 và drain time; báo cáo số liệu thực, không suy diễn |
| **INT-REC-21** | Target outage rồi phục hồi | Durable queue giữ request, replay idempotent, reconciliation hoàn tất |
| **INT-REC-22** | Manual replay khi tác vụ nền đang xử lý | Claim/lease ngăn hai bên cùng replay |

### 19.1. Tiêu chí nghiệm thu

- Business key, Message ID, Correlation ID và Target document ID được lưu và liên kết.
- Cùng business key/cùng payload không tạo thêm tác động nghiệp vụ.
- Cùng business key/khác payload được xử lý theo conflict/version workflow.
- Technical ACK và business response được phân biệt.
- Timeout sau commit được xử lý bằng query/reconciliation, không suy đoán thất bại.
- Hai đối tác dùng cùng PO number vẫn có giao dịch độc lập.
- Partial acceptance hoặc all-or-nothing tuân đúng hợp đồng.
- Retry/replay có giới hạn, backoff, idempotency, audit và owner.
- Event ordering/versioning không làm lùi trạng thái.
- Concurrent update có optimistic concurrency và kiểm soát quyền.
- Invoice-before-GR được xử lý theo PO/GR/Invoice match, không nhầm với luồng bán.
- Outage recovery giữ durable messages, phục hồi có kiểm soát và đóng được backlog.
- KPI tải có số đo P95, throughput, retry, error, unknown và drain time.
- Có runbook, dashboard, escalation, giao ca và phân quyền vận hành.

## 20. Bài tập vận dụng: PO-4711 và các nhánh phục hồi

### 20.1. Ca chính

Ngữ cảnh thực hành có mã **don-gui-lai**, tình huống **PO-4711**. Môi trường mô phỏng, giờ Việt Nam ngày 18/06/2026. Đối tác A gửi đơn mua cho công ty bán VN01; ở phía SAP, kết quả là đơn bán. A mua cho account A-01; B mua cho account B-01. Khóa nghiệp vụ gồm hệ thống nguồn EXT, đối tác, tổ chức bán VN01, loại thao tác tạo và số PO. Mã thông điệp phân biệt từng lần truyền. Dòng 10 là M1, 3 chiếc × 100.000 VND; dòng 20 là M2, 5 chiếc × 80.000 VND. Tổng 700.000 VND, không thuế. So nội dung sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng. Không dùng riêng số PO, message ID hoặc tổng tiền làm khóa. Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh.

| Giờ | Sự kiện | Kết quả cần đạt |
|---|---|---|
| 09:00:00 | A gửi MSG-A1 cho PO-4711 | Ghi nhận business key; correlation ID COR-A |
| 09:00:02 | SAP lưu SO-8101 rồi mất phản hồi | Target có một đơn; nguồn chưa biết kết quả |
| 09:00:10 | A gửi MSG-A2 cùng nội dung | Tra cứu business key, trả SO-8101; không tạo đơn mới |
| 09:00:12 | Phản hồi A1 về muộn | Giữ một kết quả cuối và lịch sử hai lần truyền |
| 09:01:00 | B gửi MSG-B1 cũng dùng PO-4711 với cùng hai dòng | Tạo SO-8102 riêng cho B; correlation ID COR-B |
| 09:02:00 | A gửi MSG-A3 cùng khóa tạo, đổi M2 thành 6 chiếc | Trả conflict theo hợp đồng mẫu; không sửa SO-8101 |

Sau A2 có đúng một đơn của A, hai dòng, 8 chiếc và 700.000 VND. Sau B1 có hai đơn độc lập, tổng 16 chiếc và 1.400.000 VND. A3 không làm tăng số đơn hay thay đổi số lượng. Nếu không kiểm chứng được trạng thái tại target, giữ yêu cầu ở UNKNOWN và query; không mặc định đã thất bại.

### 20.2. Các nhánh thử độc lập

Mỗi nhánh phải reset trạng thái trước khi chạy; không cộng kết quả các nhánh vào ca chính.

**Nhánh gửi đồng thời.** Hai lần gửi của A tới khi chưa có đơn. Tạo tranh chấp có kiểm soát. Chỉ một lượt được tạo đơn, lượt kia chờ hoặc truy vấn lại. Thử dừng sau khi SAP ghi thành công nhưng trước khi middleware lưu kết quả. Kết luận dựa trên chứng từ đích. Bộ nhớ khóa của riêng iFlow không chứng minh được SAP chưa ghi đơn.

**Nhánh chấp nhận một phần.** Tệp EDI-12 chứa PO-4712 với hai dòng như PO-4711. ACK-12 lúc 10:00 chỉ cho biết tệp đã tới. ORD-12 lúc 10:02 gắn đơn SO-8201 với dòng 10 được chấp nhận trị giá 300.000 VND và từ chối dòng 20 do thiếu ánh xạ M2. Lúc 10:10, sửa ánh xạ và gửi bù riêng dòng 20 trị giá 400.000 VND cho SO-8201 bằng thao tác bổ sung. Phát lại cùng mã bổ sung không tạo dòng thứ ba. Cuối cùng có một đơn đủ hai dòng, tổng 700.000 VND. Nếu hợp đồng yêu cầu nguyên đơn thì lần đầu không tạo chứng từ.

**Nhánh tạm ngừng.** Thử query kết quả sau 5, 15 và 30 giây tính từ lúc mất phản hồi. Sau lần thứ ba vẫn chưa xác định thì đưa vào danh sách cần xác minh, giao ca kèm khóa và người phụ trách. Không để tác vụ nền và nhân viên cùng xử lý. Thử xóa trạng thái tạm trong bộ mô phỏng để kiểm tra việc tra cứu chứng từ đích khi hết hạn lưu khóa.

**Nhánh sự kiện sai thứ tự.** Bản sửa hợp lệ version 2 với 6 chiếc M2 đến trước bản tạo version 1 với 5 chiếc M2. Version 2 phải được duyệt theo quy trình sửa đơn, độc lập với MSG-A3. Đọc trạng thái gốc hoặc giữ chờ theo hợp đồng. Thử dừng sau khi API mô phỏng đã cập nhật nhưng trước khi xác nhận thông điệp. Phát lại version 2 và gửi version 1 muộn không được làm lùi trạng thái hoặc lặp tác động.

**Nhánh tải.** Phát 1.000 yêu cầu tạo có khóa khác nhau, sau đó gửi lặp 100 yêu cầu trong số đó bằng mã mới. Mỗi đơn dùng cùng hai dòng mẫu. Hoàn tất phải có 1.100 lượt gửi, 1.000 đơn, 2.000 dòng, tổng 700 triệu VND. Đo từ lúc nhận đến kết quả nghiệp vụ. Mục tiêu mô phỏng là P95 không quá 3 giây ở 20 lượt/giây và hết tồn trong 120 giây sau khi dừng gửi. Báo riêng lỗi và yêu cầu chưa rõ kết quả. Không ghi là đã đạt nếu chưa có số đo.

**Nhánh hóa đơn mua vào.** Trong luồng độc lập, nhà cung cấp C gửi INV-C trước phiếu nhận GR-C của đơn mua PO-C. Theo quy tắc bài tập, chờ nhận đủ 4 chiếc giá 50.000 VND/chiếc rồi mới xét ghi nhận. Khi GR-C đến, kiểm tra lại đơn, số lượng, giá và tham chiếu. Gửi lặp INV-C chỉ tạo một khoản phải trả 200.000 VND. Không liên kết hóa đơn này với SO-8101.

### 20.3. Hai người sửa cùng một đơn

Dùng bản sao SO-8101 của A sau MSG-A2, tách khỏi yêu cầu tạo MSG-A3. Theo hợp đồng thử, hai người SUA-1 và SUA-2 được phép sửa đơn của A. Tài khoản XEM chỉ được đọc. Mỗi lần sửa phải kèm version đã đọc, chẳng hạn ETag qua If-Match khi giao diện hỗ trợ.

| Lúc | Thao tác | Trạng thái tại đích |
|---|---|---|
| 11:00 | Hai người cùng đọc V1 | 3 M1, 5 M2, tổng 700.000 |
| 11:01 | SUA-1 ghi 6 M2 với V1, mạng mất phản hồi sau khi lưu | V2, 3 M1, 6 M2, tổng 780.000 |
| 11:02 | SUA-2 gửi 4 M2 với V1 | Từ chối version cũ, giữ V2 và 780.000 |
| 11:03 | SUA-1 tra cứu lại, SUA-2 tải bản mới và bỏ thay đổi cũ | Một đơn, một lần sửa thành công |
| 11:04 | XEM thử sửa bằng V2 hợp lệ | Từ chối vì thiếu quyền, dữ liệu giữ nguyên |

Đối chiếu lịch sử theo người sửa, khóa đơn và version trước/sau. Không tự gửi lại thay đổi của SUA-2 bằng version mới. Phân biệt lỗi quyền, xung đột version và phản hồi bị mất. Trong bài kiểm thử RAP, kiểm tra trạng thái đối tượng trước và sau mỗi yêu cầu. Ở dự án ứng dụng, nộp thêm phản hồi API, bằng chứng đọc lại và cách giao diện xử lý thông báo.

### 20.4. Yêu cầu người học

1. Xác định business key, message ID, correlation ID và target document ID cho A1, A2, A3 và B1.
2. Giải thích vì sao timeout ở 09:00:02 không cho phép kết luận tạo đơn thất bại.
3. Nêu quy trình xử lý A2 và phản hồi A1 đến muộn.
4. Giải thích vì sao B được tạo SO-8102 dù dùng cùng PO-4711.
5. Tính tổng tiền A3 và giải thích vì sao phải trả conflict trong ca chính.
6. Thiết kế cách xử lý gửi đồng thời và mất trạng thái tạm ở middleware.
7. Phân biệt ACK-12 với ORD-12; mô tả cách bổ sung dòng 20 mà không tạo dòng thứ ba.
8. Nêu cách giữ version 2 khi đến trước version 1.
9. Phân tích cập nhật đồng thời của SUA-1/SUA-2 và quyền của XEM.
10. Tính số đơn, số dòng và tổng giá trị ở nhánh tải; nêu metric cần đo.
11. Xử lý INV-C đến trước GR-C và giải thích vì sao không liên kết với SO-8101.
12. Nêu bằng chứng cần lưu khi giao dịch vẫn UNKNOWN sau lần query thứ ba.

### 20.5. Gợi ý tự đối chiếu

- Business key của A là EXT + A + VN01 + CREATE + PO-4711; B có partner B nên business key khác. A1/A2/A3/B1 có message ID riêng; COR-A và COR-B liên kết hành trình; SO-8101 và SO-8102 là document ID ở target.
- A1 đã commit tại SAP. A2 phải query business key, tìm SO-8101 và trả lại kết quả; phản hồi A1 về muộn chỉ cập nhật lịch sử truyền, không tạo chứng từ khác.
- B là đối tác khác nên tạo SO-8102 dù số PO và nội dung dòng giống A. Tổng hai đơn là 16 chiếc, 1.400.000 VND.
- A3 có 3 × 100.000 + 6 × 80.000 = 780.000 VND. Payload khác nội dung; theo hợp đồng ca chính, trả conflict và yêu cầu quy trình change có thẩm quyền.
- Gửi đồng thời cần target guard/unique external reference hoặc cơ chế atomic create; middleware lock đơn lẻ chưa đủ. Khi trạng thái tạm bị xóa, query ERP theo external reference trước khi retry.
- ACK-12 là biên nhận kỹ thuật; ORD-12 mới xác nhận dòng nào được nhận. Bổ sung line 20 phải có amendment/line key idempotent và tham chiếu SO-8201.
- Version 2 đến trước version 1 phải chờ hoặc được lưu theo quy tắc dependency. Version 1 muộn không được ghi lùi đơn đã cập nhật.
- SUA-1 commit V2; SUA-2 gửi V1 nên nhận conflict; XEM bị từ chối do quyền. Retry SUA-1 phải tra cứu kết quả, không cộng thêm quantity lần nữa.
- Nhánh tải có 1.100 lượt gửi, 1.000 business key, 1.000 đơn, 2.000 dòng và 700.000.000 VND. P95 ≤ 3 giây tại 20 lượt/giây và drain ≤ 120 giây là mục tiêu test, không phải số đo mặc định.
- INV-C chỉ được ghi nhận sau khi GR-C xác nhận đủ 4 chiếc theo quy tắc bài; giá trị 200.000 VND; duplicate invoice không tạo AP lần hai.
- UNKNOWN sau lần query thứ ba phải có business key, message IDs, correlation ID, target query evidence, hash/version, các mốc thời gian, owner và hành động tiếp theo; không để worker và người trực cùng replay.

## 21. Checklist trước khi nghiệm thu đối soát hai phía

- [ ] Business key có phạm vi duy nhất và gồm đủ nguồn, đối tác, tổ chức, thao tác và số tham chiếu.
- [ ] Message ID, correlation ID và target document ID được lưu, liên kết.
- [ ] Payload hash được tính trên nội dung đã chuẩn hóa và có version của schema/rule.
- [ ] Cùng business key/cùng payload trả lại kết quả cũ, không tạo thêm tác động.
- [ ] Cùng business key/khác payload đi vào conflict hoặc change workflow.
- [ ] Target có guard chống duplicate; middleware lock không phải lớp bảo vệ duy nhất.
- [ ] Technical ACK được tách khỏi business response.
- [ ] Timeout sau commit chuyển UNKNOWN và query target trước retry.
- [ ] Phản hồi muộn không ghi đè kết quả cuối hoặc tạo chứng từ mới.
- [ ] Hai đối tác cùng số PO được phân biệt bằng partner trong business key.
- [ ] Partial acceptance/all-or-nothing tuân đúng hợp đồng và đối soát theo dòng.
- [ ] Retry có backoff, jitter, giới hạn, audit và phân loại lỗi.
- [ ] Durable queue/outbox và quy trình replay có runbook.
- [ ] Giao dịch UNKNOWN có một owner/claim; không chạy song song bởi worker và người trực.
- [ ] Version ordering và optimistic concurrency được kiểm thử.
- [ ] Invoice-before-GR được đối soát theo PO–GR–Invoice và đúng luồng AP.
- [ ] Dashboard có latency, throughput, backlog, duplicate, unknown và error.
- [ ] Có số đo tải thật cho P95, throughput và drain time.
- [ ] Phân quyền query/retry/replay/manual resolve được rà soát.
- [ ] Audit trail, giao ca, escalation và xác nhận business owner đầy đủ.

## Kết luận

Đối soát hai phía phải nối được **yêu cầu nghiệp vụ, từng lần truyền, trạng thái middleware và chứng từ thực tế tại hệ thống đích**. Business key cùng payload fingerprint giúp nhận diện retry và phát hiện xung đột; message ID và correlation ID giúp truy vết; target document ID xác nhận kết quả nghiệp vụ. Khi timeout xảy ra sau commit, hệ thống phải query và reconcile trước khi retry. Khi một hệ thống ngừng hoạt động, durable queue, idempotency, version control, owner rõ ràng và runbook giúp phục hồi mà không mất hoặc nhân đôi giao dịch. Việc nghiệm thu cần dựa trên đối soát từng khóa và từng dòng, kết quả tải đo được và bằng chứng do cả nhóm tích hợp lẫn chủ nghiệp vụ xác nhận.
