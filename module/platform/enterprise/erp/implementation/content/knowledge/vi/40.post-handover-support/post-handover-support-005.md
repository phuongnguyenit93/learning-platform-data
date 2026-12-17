# Xác định bước đã hoàn thành trước khi xử lý lại một chuỗi giao dịch dở dang

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao phải xác định trạng thái từng bước trước khi xử lý lại chuỗi giao dịch ERP bị gián đoạn.
2. Phân biệt bước đã hoàn tất, đang xử lý, thất bại, bị chặn, xử lý một phần và chưa rõ kết quả.
3. Xác định nguồn bằng chứng có thẩm quyền cho từng bước trong ERP và hệ thống tích hợp.
4. Dùng business key, document ID, message ID và correlation ID để truy vết giao dịch xuyên hệ thống.
5. Xác định checkpoint cuối cùng đã hoàn tất và bước đầu tiên chưa hoàn tất.
6. Ngăn tạo trùng chứng từ, ghi sổ hai lần, xuất hàng hai lần hoặc phát hành payment lặp.
7. Quyết định khi nào được retry, resume, replay, reverse, reconcile hoặc cần escalation.
8. Xử lý giao dịch một phần và trạng thái không xác định sau timeout, mất kết nối hoặc lỗi batch.
9. Áp dụng quy trình xử lý lại cho P2P, O2C, kho, AP/AR và thanh toán.
10. Phân công trách nhiệm hỗ trợ sau bàn giao giữa L1, L2, L3, process owner và integration owner.
11. Lưu bằng chứng, audit trail, incident và kết quả đối soát khi phục hồi.
12. Xây dựng runbook để xử lý nhất quán, an toàn và có thể kiểm tra lại.

Bài thuộc chương **Hỗ trợ ERP sau bàn giao** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Sau bàn giao, người dùng có thể gặp chuỗi giao dịch dở dang do mất kết nối, timeout, batch dừng giữa chừng, message đến trễ, quyền bị thay đổi hoặc hệ thống ngoài phản hồi chậm. Nếu bấm lại toàn bộ quy trình khi chưa xác định bước đã hoàn thành, doanh nghiệp có thể tạo duplicate PO, receipt, invoice, shipment, receipt tiền hoặc payment. Cách xử lý đúng là truy vết từng bước bằng bằng chứng có thẩm quyền, xác định checkpoint cuối cùng đã commit, rồi chỉ tiếp tục từ bước đầu tiên chưa hoàn tất theo quy trình được phê duyệt.

## 1. Vì sao phải xác định bước đã hoàn thành trước khi chạy lại?

Một chuỗi nghiệp vụ ERP thường đi qua nhiều người dùng, module và hệ thống. Mỗi bước có thể tạo ra chứng từ, cập nhật số dư, gửi message hoặc kích hoạt tác động bên ngoài. Khi màn hình báo lỗi, không thể suy ra rằng bước trước đó chưa được thực hiện.

Ví dụ:
- Người dùng bấm Post invoice, server ghi AP thành công nhưng phản hồi bị mất.
- Middleware gửi payment request, ngân hàng đã nhận lệnh nhưng ACK trả về ERP bị timeout.
- WMS đã xác nhận shipment, nhưng ERP chưa nhận event.
- Batch import xử lý 700 trong 1.000 dòng rồi dừng.
- Workflow approval đã hoàn tất nhưng trang giao diện chưa refresh.
- Request tạo sales order được gửi hai lần do người dùng bấm lại sau khi chờ lâu.

Nếu chạy lại toàn bộ chuỗi mà không kiểm tra, có thể:
- Tạo hai chứng từ cùng nghiệp vụ.
- Ghi sổ hai lần vào AP/AR/GL.
- Trừ tồn hoặc xuất kho hai lần.
- Phát hành hai payment.
- Gửi hai hóa đơn hoặc thông báo cho khách hàng.
- Làm sai trạng thái workflow.
- Khiến người hỗ trợ xóa hoặc đảo nhầm giao dịch đã hợp lệ.

### 1.1. Nguyên tắc cốt lõi

**Không xử lý lại chỉ vì người dùng chưa nhìn thấy kết quả.** Trước tiên phải xác minh hành động đã được commit ở hệ thống có thẩm quyền hay chưa.

Một thông báo lỗi có thể xảy ra:
- Trước khi server nhận request.
- Trong lúc xử lý.
- Sau khi database commit nhưng trước khi response về client.
- Sau khi hệ thống gửi message sang hệ thống khác.
- Sau khi đối tác thực hiện giao dịch nhưng trước khi ERP nhận ACK.

Mỗi trường hợp có cách phục hồi khác nhau.

### 1.2. Mục tiêu của việc xác định checkpoint

Người hỗ trợ phải trả lời được:
1. Giao dịch gốc là giao dịch nào?
2. Những bước nào đã hoàn tất và bằng chứng ở đâu?
3. Bước nào đang xử lý hoặc có trạng thái chưa rõ?
4. Bước đầu tiên nào chưa hoàn tất?
5. Có side effect nào đã xảy ra ở hệ thống ngoài không?
6. Có thể tiếp tục an toàn từ bước nào?
7. Cần ai phê duyệt hoặc xác nhận trước khi chạy lại?
8. Sau khi tiếp tục, phải đối soát kết quả nào để đóng incident?

## 2. Mô hình trạng thái của một bước giao dịch

Không nên chỉ dùng hai trạng thái thành công/thất bại. Trong vận hành thực tế cần phân biệt:

| Trạng thái | Ý nghĩa | Hành động ban đầu |
|---|---|---|
| Completed/Committed | Bước đã ghi nhận thành công ở hệ thống có thẩm quyền | Không chạy lại; xác minh output và bước kế |
| In progress | Đang xử lý; chưa có kết quả cuối | Theo dõi, không gửi request trùng |
| Failed before commit | Xử lý thất bại và không có side effect | Sửa nguyên nhân rồi retry theo policy |
| Rejected | Bị từ chối do rule nghiệp vụ, quyền hoặc dữ liệu | Xử lý lý do từ chối; không retry nguyên request |
| Blocked/On hold | Đang chờ dependency, approval hoặc điều kiện | Gỡ điều kiện theo quy trình rồi tiếp tục |
| Partial | Một phần record/line đã hoàn tất | Tách phần thành công và phần còn lại; xử lý theo từng key |
| Unknown/Indeterminate | Chưa thể xác định đã commit hay chưa | Tra cứu hệ thống có thẩm quyền trước khi retry |
| Reversed/Cancelled | Đã đảo hoặc hủy hợp lệ | Kiểm tra chứng từ đảo và quyết định bước tiếp theo |
| Duplicate detected | Đã có giao dịch cùng business key hoặc hiệu ứng tương đương | Dừng, đối chiếu và xác định bản ghi chuẩn |

### 2.1. Completed phải có bằng chứng

Một bước chỉ được đánh dấu Completed khi có bằng chứng phù hợp với loại hành động:
- Document ID được lưu và truy xuất được.
- Trạng thái commit/post được đọc lại từ ERP.
- Ledger hoặc stock movement có record tương ứng.
- Workflow history cho thấy đúng actor và trạng thái cuối.
- Hệ thống đích/đối tác xác nhận kết quả nghiệp vụ.
- Message được liên kết với target document.
- Reconciliation xác nhận số lượng/giá trị đúng.

Ảnh chụp màn hình Success có thể hỗ trợ, nhưng với giao dịch trọng yếu cần kiểm tra document, ledger, statement hoặc target status.

### 2.2. Unknown không phải Failed

Unknown có nghĩa là thiếu bằng chứng để biết hành động đã commit hay chưa. Đây là trạng thái nguy hiểm nhất khi retry:
- Nếu chưa commit, không retry có thể làm giao dịch bị bỏ sót.
- Nếu đã commit, retry có thể tạo duplicate.

Giữ trạng thái Unknown cho đến khi tra cứu được nguồn có thẩm quyền. Nếu không thể tra cứu, cần escalation và disposition có phê duyệt, không tự suy đoán.

## 3. Nhận diện một chuỗi giao dịch và checkpoint

### 3.1. Chuỗi gồm các bước có quan hệ

Ví dụ P2P:

1. PR được tạo.
2. PR được duyệt.
3. PO được tạo.
4. PO được duyệt/gửi nhà cung cấp.
5. Hàng được nhận.
6. Invoice được matching.
7. AP được post.
8. Payment được tạo và phê duyệt.
9. Payment được gửi ngân hàng.
10. Bank status được nhận và AP được clearing.
11. GL/bank reconciliation được hoàn tất.

Mỗi bước có trạng thái riêng. Một chuỗi không nên được coi là một transaction duy nhất nếu thực tế có nhiều commit ở các hệ thống khác nhau.

### 3.2. Checkpoint cuối cùng đã hoàn tất

Checkpoint là bước cuối cùng đã có bằng chứng xác nhận hoàn tất. Khi xử lý lại, xác định:
- Bước cuối cùng Completed.
- Các bước sau đó In progress, Failed, Blocked hoặc Unknown.
- Những side effect đã phát sinh.
- Bước đầu tiên được phép tiếp tục.

Ví dụ:
- PO đã duyệt.
- GR đã post.
- Invoice đã post AP.
- Payment request đã gửi nhưng chưa rõ ngân hàng đã thực hiện chưa.

Checkpoint nội bộ là AP invoice posting. Payment chưa thể đánh dấu Failed vì ngân hàng có thể đã nhận lệnh. Bước tiếp theo là tra cứu trạng thái payment theo reference; không chạy lại tạo payment ngay.

### 3.3. Không dựa vào thứ tự màn hình

Màn hình có thể hiển thị dữ liệu trễ hoặc cache. Chuỗi giao dịch phải được truy vết bằng:
- Business key.
- Source document/reference.
- Target document ID.
- Message/correlation ID.
- Timestamp.
- Actor/service account.
- Status history.
- Ledger/statement/target record.

Một màn hình không hiện chứng từ có thể do filter, quyền hoặc độ trễ đồng bộ. Kiểm tra bằng transaction report hoặc nguồn đọc có thẩm quyền trước khi kết luận record không tồn tại.

## 4. Các định danh cần thu thập

### 4.1. Business key

Business key định danh nghiệp vụ mà người dùng muốn thực hiện, ví dụ:
- PO number hoặc PR reference.
- Supplier invoice number + supplier + legal entity.
- Sales order reference.
- Shipment reference.
- Payment instruction reference.
- Receipt reference.
- Item + warehouse + lot + movement reference.

Business key phải ổn định giữa các lần gửi lại. Không chỉ dựa vào timestamp hoặc message ID vì mỗi lần retry có thể tạo ID mới.

### 4.2. Document ID

Document ID là mã chứng từ được hệ thống cấp sau khi tạo record. Cần ghi:
- Hệ thống tạo.
- Loại chứng từ.
- ID.
- Trạng thái.
- Ngày ghi sổ.
- Legal entity.
- Reference về chứng từ trước.
- User/service account tạo.

### 4.3. Message ID và correlation ID

- Message ID nhận diện một message cụ thể.
- Correlation ID nối các message thuộc cùng một luồng xử lý.
- Business key nhận diện cùng một giao dịch nghiệp vụ.

Một giao dịch có thể có nhiều message ID do retry nhưng chỉ nên có một business effect. Khi truy vết, dùng cả ba loại định danh.

### 4.4. Timestamp

Thu thập tối thiểu:
- Request created time.
- Sent time.
- Received time.
- Processing start/end.
- Commit time.
- ACK time.
- Business effective date.
- Posting date.
- Timezone.

Không so sánh timestamp khác timezone hoặc khác ý nghĩa. Ví dụ message nhận lúc 10:05 không có nghĩa giao dịch có hiệu lực nghiệp vụ lúc 10:05.

## 5. Nguồn bằng chứng có thẩm quyền

### 5.1. Xác định theo loại bước

| Bước | Bằng chứng ưu tiên |
|---|---|
| Tạo chứng từ ERP | Document read-back, status history, record qua công cụ được hỗ trợ |
| Post AP/AR/GL | Accounting document, subledger, GL line và posting status |
| Nhận/xuất kho | Material/stock movement, warehouse task, quantity và location |
| Workflow approval | Approval history, actor, timestamp, decision và audit |
| Middleware send | Message ledger, queue status, correlation ID |
| Hệ thống ngoài | Target transaction status, partner ACK nghiệp vụ, statement hoặc đối soát |
| Thanh toán | Bank reference, bank status/statement và payment reconciliation |
| Hóa đơn điện tử | Mã/response của nhà cung cấp dịch vụ và trạng thái phát hành |
| Báo cáo | Data-as-of, source, refresh status và drill-down đến chứng từ |

### 5.2. Technical ACK khác business ACK

- Technical ACK cho biết message đã được nhận ở tầng truyền tải hoặc endpoint theo định nghĩa kỹ thuật.
- Business ACK cho biết hệ thống nhận đã xử lý nghiệp vụ và trả kết quả.
- Target document/status là bằng chứng mạnh hơn về kết quả được ghi nhận.
- Reconciliation xác nhận kết quả giữa các hệ thống.

Không kết luận payment đã thanh toán chỉ vì API trả HTTP 200. Cũng không kết luận hóa đơn đã phát hành chỉ vì file đã được gửi đến nhà cung cấp.

### 5.3. Bằng chứng có thể bị trễ

Một số hệ thống xử lý bất đồng bộ:
- Message vào queue nhưng chưa được consume.
- Target đã commit nhưng callback chưa tới.
- Report chưa refresh.
- Dashboard dùng snapshot cũ.
- Log đến sau do batch hoặc collector chậm.

Ghi rõ thời điểm kiểm tra và độ trễ dự kiến. Nếu chưa đến thời gian SLA của callback, theo dõi theo runbook trước khi kết luận lỗi.

## 6. Quy trình chuẩn trước khi xử lý lại

### 6.1. Bước 1 — Dừng hành động có nguy cơ tạo duplicate

- Hướng dẫn người dùng không bấm lại hoặc tạo chứng từ mới.
- Tạm dừng retry tự động nếu có dấu hiệu duplicate/unknown, theo quyền và quy trình.
- Giữ nguyên chứng từ, log và queue để điều tra.
- Không xóa record hoặc sửa trạng thái trực tiếp.
- Nếu có nguy cơ thanh toán/xuất hàng lặp, escalation ngay cho owner liên quan.

### 6.2. Bước 2 — Ghi nhận incident và phạm vi

Ghi:
- Người báo và thời điểm.
- Quy trình bị ảnh hưởng.
- Legal entity, customer/supplier, item và amount/quantity.
- Business key và document IDs đã biết.
- Bước người dùng đã thực hiện.
- Thông báo/lỗi nhìn thấy.
- Tác động kinh doanh.
- Có giao dịch ngoài ERP hay không.
- Các lần retry đã xảy ra.

### 6.3. Bước 3 — Truy vết chuỗi

Tra cứu lần lượt:
1. ERP source document.
2. Workflow/approval history.
3. Accounting/stock ledger.
4. Integration message ledger/queue.
5. Target system hoặc đối tác.
6. Report/reconciliation có thẩm quyền.

Không chỉ xem log của lớp đang báo lỗi. Ví dụ lỗi hiển thị ở ERP có thể phát sinh sau khi ngân hàng đã nhận payment.

### 6.4. Bước 4 — Lập trạng thái từng bước

Tạo bảng trạng thái cho toàn chuỗi, kèm evidence reference. Không đánh dấu Completed nếu chỉ có lời kể của người dùng hoặc một thông báo trung gian.

### 6.5. Bước 5 — Xác định checkpoint và disposition

Chọn một trong các hành động:
- Continue/resume: tiếp tục từ bước đầu tiên chưa hoàn tất.
- Retry: gửi lại cùng thao tác khi chứng minh lần trước chưa commit và retry được phép.
- Replay: phát lại message/event theo cơ chế được kiểm soát.
- Reconcile: đối chiếu để xác định kết quả trước khi làm tiếp.
- Reverse/cancel: đảo/hủy bằng chứng từ nghiệp vụ hợp lệ.
- Hold/escalate: giữ giao dịch và chuyển owner khi trạng thái chưa rõ hoặc cần phê duyệt.

### 6.6. Bước 6 — Thực hiện có kiểm soát

- Người có đúng role thực hiện.
- Dùng business key gốc hoặc idempotency key đã thiết kế.
- Chỉ chạy phần chưa hoàn tất.
- Theo dõi target document/status.
- Ghi execution ID, timestamp và actor.
- Kiểm tra side effect sau thao tác.
- Không chạy batch toàn bộ nếu chỉ một phần bị lỗi trừ khi restart semantics đã được xác minh.

### 6.7. Bước 7 — Đối soát và đóng incident

- So expected/actual.
- Kiểm tra record count, amount và quantity.
- Kiểm tra không duplicate.
- Kiểm tra subledger/GL/stock hoặc statement liên quan.
- Lưu evidence và disposition.
- Người owner xác nhận.
- Ghi root cause và prevention action nếu cần.

## 7. Quy tắc quyết định: Retry, Resume, Replay hay Reverse?

| Tình trạng đã xác minh | Hành động phù hợp | Điều kiện |
|---|---|---|
| Request chưa đến hệ thống nhận | Retry | Dùng cùng business key/idempotency key; kiểm tra không có target record |
| Target đã commit, response bị mất | Không retry tạo mới; resume bước sau | Đọc target record/status và xác nhận một business effect |
| Message nằm trong queue, chưa xử lý | Theo dõi hoặc replay theo runbook | Xác minh queue ownership, retry policy và idempotency |
| Target đã reject nghiệp vụ | Sửa dữ liệu/điều kiện rồi submit theo quy trình | Không gửi lại nguyên payload sai |
| Một phần batch đã commit | Resume phần chưa xử lý | Có record-level result và cơ chế skip thành công |
| Trạng thái target chưa rõ | Reconcile/escalate | Không retry cho tới khi xác định trạng thái |
| Giao dịch đã thực hiện nhưng sai | Reverse/adjust | Có approval và chứng từ đảo hợp lệ |
| Đã có duplicate | Dừng chuỗi, xác định bản ghi chuẩn | Không xóa trực tiếp; đảo/hủy theo quy trình |
| Approval đang chờ | Resume workflow | Không tạo chứng từ mới để né approval |
| Dependency chưa sẵn sàng | Hold | Gỡ dependency, kiểm tra lại trước khi tiếp tục |

### 7.1. Retry không phải là sửa lỗi

Retry chỉ phù hợp khi lỗi có thể phục hồi và lần trước chưa tạo business effect. Nếu nguyên nhân là thiếu master data, sai giá hoặc thiếu quyền, retry nguyên request sẽ tiếp tục thất bại. Phải sửa nguyên nhân theo quy trình rồi mới submit.

### 7.2. Idempotency

Idempotency giúp cùng một yêu cầu được gửi nhiều lần nhưng không tạo thêm hiệu ứng nghiệp vụ. Cần:
- Business key ổn định.
- Idempotency key theo thiết kế.
- Kiểm tra target trước khi tạo.
- Lưu kết quả xử lý cho request gốc.
- Xử lý concurrent request.
- Có retention đủ dài cho retry window.
- Báo duplicate rõ ràng.

Không tự tạo idempotency key mới mỗi lần bấm retry nếu mục tiêu là nhận diện cùng giao dịch. Nếu hệ thống không hỗ trợ idempotency, phải có kiểm tra thủ công hoặc cơ chế chống duplicate đã phê duyệt.

## 8. Ví dụ truy vết P2P sau timeout khi post invoice

Tình huống giả định:
- PO-410 đã được duyệt: 100 EA.
- GR-410: đã nhận 60 EA.
- Invoice INV-410: 60 EA.
- AP Clerk bấm Post, giao diện timeout.
- Người dùng không biết invoice đã post hay chưa.

### 8.1. Bảng kiểm tra

| Bước | Trạng thái cần xác minh | Evidence |
|---|---|---|
| PO-410 | Approved | PO status/approval history |
| GR-410 | Posted 60 EA | GR document/stock movement |
| INV-410 | Có document ID và posting status? | Invoice read-back |
| AP posting | Có accounting document/open item? | AP subledger/GL |
| Payment | Chưa nằm trong phạm vi bước này | Không tạo payment trong lúc điều tra |

### 8.2. Nhánh A — Invoice đã post

Nếu invoice read-back cho thấy INV-410 đã Posted, có accounting document và một AP open item:
- Đánh dấu invoice posting Completed.
- Không bấm Post lại.
- Xác minh AP open item theo supplier, invoice, amount và due date.
- Tiếp tục bước kế tiếp, ví dụ approval hoặc payment theo workflow.
- Ghi incident là response timeout sau commit.
- Theo dõi nguyên nhân response/UX timeout.

### 8.3. Nhánh B — Invoice chưa được tạo hoặc chưa commit

Nếu tra cứu bằng business key cho thấy không có invoice document, không có AP posting và log xác nhận request thất bại trước commit:
- Xác minh không có bản ghi ở trạng thái pending hoặc queue.
- Kiểm tra invoice reference chưa bị dùng.
- Submit lại theo quy trình.
- Ghi document ID mới và kết quả.
- Đối chiếu đúng một AP open item.

### 8.4. Nhánh C — Không xác định được

Nếu ERP report và log chưa thống nhất:
- Đặt trạng thái Unknown.
- Không submit lại.
- Chuyển L2/Finance/Application Support.
- Tra cứu application log, accounting document và database view được hỗ trợ.
- Nếu cần, vendor kiểm tra transaction commit.
- Chỉ quyết định sau khi có bằng chứng hoặc disposition được phê duyệt.

## 9. Ví dụ O2C: shipment đã xảy ra nhưng ERP chưa cập nhật

Tình huống:
- SO-520 có 50 EA.
- WMS/3PL thực hiện shipment SHP-520.
- Event gửi về ERP nhưng middleware timeout.
- Sales nhìn thấy delivery chưa cập nhật và muốn tạo delivery mới.

Cách xử lý:
1. Dừng tạo delivery mới.
2. Tra cứu SHP-520 bằng source reference và correlation ID ở WMS/3PL.
3. Xác minh shipment quantity, item, lot, warehouse và thời điểm.
4. Kiểm tra ERP đã có delivery document hay stock issue chưa.
5. Nếu ERP đã ghi nhận delivery, không replay tạo mới; xác minh downstream billing.
6. Nếu target chưa commit và event còn trong queue, replay theo runbook.
7. Nếu WMS đã ship nhưng ERP chưa ghi, tiếp nhận event gốc hoặc tạo chứng từ đồng bộ theo quy trình được phê duyệt.
8. Kiểm tra chỉ có một stock issue và một delivery cho SHP-520.
9. Kiểm tra billing chỉ tham chiếu delivery hợp lệ.
10. Ghi incident, evidence và reconciliation.

Không coi event gửi thành công là bằng chứng hàng đã giao; phải xác minh POD/shipment record ở hệ thống có thẩm quyền.

## 10. Ví dụ payment: trạng thái chưa rõ không được gửi lại ngay

Tình huống:
- Payment instruction PAY-701 trị giá 10.000.000 VND.
- ERP gửi lệnh đến ngân hàng.
- Kết nối timeout trước khi ERP nhận response.
- Treasury thấy trạng thái Submitted hoặc Unknown.

Trình tự:
1. Tạm dừng retry tự động theo quy trình incident.
2. Ghi payment reference, beneficiary, amount, currency và thời điểm.
3. Tra cứu trạng thái bằng reference ở ngân hàng/portal/API được phê duyệt.
4. Kiểm tra statement hoặc bank transaction ID.
5. Nếu ngân hàng đã thực hiện: liên kết status với PAY-701, không gửi lại.
6. Nếu ngân hàng từ chối: ghi rejection reason và xử lý theo quy trình.
7. Nếu ngân hàng xác nhận chưa nhận/chưa thực hiện: kiểm tra ERP và queue trước khi retry.
8. Nếu không thể xác minh: giữ Unknown và escalation; không tạo lệnh mới.
9. Đối chiếu AP clearing, bank statement và GL.
10. Đóng incident sau khi Treasury/Finance owner xác nhận.

Một payment request có thể đã được ngân hàng thực hiện dù ERP chưa cập nhật. Không dùng trạng thái giao diện làm nguồn duy nhất.

## 11. Xử lý batch và giao dịch một phần

Batch có thể xử lý thành công một phần trước khi dừng. Không giả định tất cả dòng đều rollback cùng nhau.

### 11.1. Phải lấy record-level result

Thu thập:
- Batch/run ID.
- Input file/version.
- Tổng dòng đầu vào.
- Dòng thành công.
- Dòng reject.
- Dòng chưa xử lý.
- Dòng đang xử lý.
- Business key từng dòng.
- Target document ID.
- Error code.
- Thời điểm commit.
- Retry/restart policy.

### 11.2. Ví dụ batch 1.000 dòng

- 700 dòng đã tạo target document.
- 180 dòng bị reject do master data.
- 100 dòng chưa xử lý.
- 20 dòng có trạng thái unknown do worker mất kết nối.

Xử lý:
- 700 dòng: xác minh target và không tạo lại.
- 180 dòng: sửa nguyên nhân, sau đó reprocess theo business key.
- 100 dòng: xác minh chưa có target record rồi mới xử lý.
- 20 dòng: tra cứu target/commit status trước khi quyết định.
- Tổng kiểm soát phải bằng 1.000 dòng và mọi dòng có disposition.

Không gửi lại toàn bộ file nếu chưa chứng minh công cụ có thể skip các dòng đã thành công một cách idempotent.

### 11.3. Batch restart

Trước khi restart:
- Đọc runbook và xác định restart semantics.
- Kiểm tra checkpoint của batch.
- Xác định commit boundary.
- Kiểm tra transaction được commit theo từng record hay toàn batch.
- Kiểm tra file có thể bị đọc lại không.
- Kiểm tra duplicate handling.
- Có phê duyệt owner nếu ảnh hưởng tài chính/kho.
- Ghi run ID mới hoặc restart ID theo chuẩn.
- Đối soát sau restart.

## 12. Vai trò hỗ trợ sau bàn giao

Mô hình L1/L2/L3 có thể được tổ chức khác nhau theo doanh nghiệp, nhưng phải xác định rõ ai được phép điều tra, ai được phép sửa và ai chấp nhận kết quả.

| Vai trò | Phạm vi trách nhiệm |
|---|---|
| L1 Service Desk/Business Support | Tiếp nhận, xác minh thông tin ban đầu, hướng dẫn không retry, phân loại và chuyển đúng nhóm |
| L2 Functional/Application Support | Truy vết chứng từ, workflow, cấu hình, dữ liệu và hỗ trợ tiếp tục quy trình |
| L2 Integration Support | Kiểm tra queue, message, mapping, retry và target response |
| L3 Technical/Vendor | Phân tích lỗi code, database, platform hoặc lỗi phức tạp cần chuyên môn sâu |
| Process Owner | Quyết định nghiệp vụ, chấp nhận disposition và xác nhận hoàn tất |
| Finance/Control Owner | Xác nhận posting, payment, AR/AP, GL và kiểm soát |
| Warehouse/Operations Owner | Xác nhận quantity, shipment, stock và khả năng vận hành |
| Incident Manager | Điều phối mức độ, thời gian, escalation và communication |
| Service Owner | Chịu trách nhiệm chất lượng dịch vụ và xu hướng sự cố |

L1 không tự tạo chứng từ thay thế khi chưa xác minh trạng thái. L2 không tự đảo giao dịch tài chính nếu thiếu quyền và phê duyệt. L3 sửa lỗi kỹ thuật nhưng không tự quyết định nghiệp vụ đã được chấp nhận.

## 13. Phân loại Incident, Problem, Defect và Service Request

- **Incident:** chuỗi giao dịch hoặc dịch vụ bị gián đoạn/suy giảm và cần khôi phục.
- **Problem:** nguyên nhân gốc hoặc xu hướng gây nhiều incident.
- **Defect:** hành vi hệ thống khác yêu cầu/thiết kế đã duyệt.
- **Service Request:** yêu cầu thao tác hoặc hỗ trợ chuẩn.
- **Change:** thay đổi cấu hình, code, workflow hoặc quy trình.

Một incident có thể kết thúc khi dịch vụ phục hồi, nhưng problem/defect vẫn cần theo dõi để ngăn tái diễn. Không đóng incident chỉ vì đã chuyển ticket sang vendor. Cần xác nhận giao dịch nghiệp vụ đã an toàn và owner đã nhận kết quả.

### 13.1. Mức độ ưu tiên

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Nguy cơ payment/shipment duplicate, mất số dư, nhiều quy trình trọng yếu dừng | Dừng retry/batch có rủi ro, escalation ngay |
| High | Một quy trình/pháp nhân không thể hoàn tất, backlog tăng | L2/L3 xử lý ưu tiên, cập nhật owner |
| Medium | Có workaround được kiểm soát, phạm vi giới hạn | Theo SLA và theo dõi |
| Low | Câu hỏi, lỗi hiển thị không ảnh hưởng dữ liệu | Hướng dẫn hoặc đưa backlog cải tiến |

Severity dựa trên tác động, khả năng tạo side effect, phạm vi và nghĩa vụ nghiệp vụ, không chỉ dựa trên số lượng người báo lỗi.

## 14. Runbook xử lý lại một chuỗi giao dịch

### 14.1. Mẫu thông tin đầu vào

- Incident ID.
- Process/cycle ID.
- Business key.
- Legal entity.
- Customer/supplier.
- Amount/quantity/currency.
- Source document ID.
- Target document ID nếu có.
- Message/correlation ID.
- User/service account.
- Timestamp và timezone.
- Lỗi/triệu chứng.
- Các lần retry đã thực hiện.
- Tác động bên ngoài có thể xảy ra.

### 14.2. Bảng checkpoint

| Step ID | Hệ thống | Hành động | Business key | Trạng thái | Evidence | Next action |
|---|---|---|---|---|---|---|
| S01 | ERP | Tạo PO | PO-410 | Completed | PO ID/status | Không chạy lại |
| S02 | ERP Workflow | Duyệt PO | PO-410 | Completed | Approval history | Tiếp tục |
| S03 | WMS | Nhận hàng | GR-410 | Completed | GR/stock movement | Tiếp tục |
| S04 | ERP AP | Post invoice | INV-410 | Unknown | Timeout, cần read-back | Tra cứu trước retry |
| S05 | Bank | Payment | PAY-410 | Not started | Chưa có request | Chưa thực hiện |

Mẫu trên minh họa cách ghi. Trạng thái phải dựa trên evidence thực tế, không điền sẵn theo giả định.

### 14.3. Checklist trước retry

1. Đã xác định đúng business key chưa?
2. Đã tra cứu target record chưa?
3. Đã kiểm tra ledger/stock/statement liên quan chưa?
4. Đã kiểm tra message queue và correlation ID chưa?
5. Đã xác định request trước commit hay sau commit chưa?
6. Đã xác minh side effect ở đối tác chưa?
7. Đã kiểm tra duplicate chưa?
8. Nguyên nhân lỗi đã được xử lý chưa?
9. Retry có được phép theo policy không?
10. Đã có owner/reviewer phê duyệt nếu giao dịch trọng yếu chưa?
11. Đã chọn cùng idempotency key/business reference chưa?
12. Có kế hoạch đối soát ngay sau retry chưa?

Nếu câu trả lời cho một kiểm tra trọng yếu là chưa biết, giữ trạng thái Unknown và escalation.

### 14.4. Checklist sau retry/resume

- Chỉ một business effect tồn tại.
- Chứng từ tham chiếu đúng nguồn.
- Trạng thái cuối đúng.
- Số lượng/giá trị không bị cộng hai lần.
- Workflow và approval history đầy đủ.
- Queue không còn message chưa được disposition.
- Subledger/GL/stock/bank khớp.
- User và timestamp được ghi.
- Incident có root cause hoặc problem link.
- Process owner xác nhận kết quả.

## 15. Mẫu báo cáo incident và disposition

~~~yaml
incident_id: INC-ERP-2026-0041
process: P2P
business_key: INV-410
legal_entity: CT01
symptom: UI timeout after invoice post request
identifiers:
  source_document: PO-410
  receipt_document: GR-410
  invoice_reference: INV-410
  target_document: pending_lookup
  message_id: MSG-410-02
  correlation_id: CORR-410
step_assessment:
  - step: PO approval
    status: completed
    evidence: PO-410-approval-history
    action: none
  - step: goods receipt
    status: completed
    evidence: GR-410-stock-movement
    action: none
  - step: AP invoice posting
    status: unknown
    evidence: timeout-log-and-readback-pending
    action: reconcile-before-retry
decision:
  disposition: hold
  reason: target commit status not yet verified
  approver: AP_process_owner
  next_review: pending
closure:
  target_document_id: ""
  reconciliation_reference: ""
  reviewer: ""
  status: open
~~~

Đây là mẫu tham khảo. Không điền completed hoặc failed nếu chưa có bằng chứng; không coi các mã ví dụ là ID của hệ thống thật.

## 16. Quản trị và cải tiến sau bàn giao

### 16.1. Knowledge base

Mỗi incident đã xử lý nên đóng góp vào knowledge base:
- Triệu chứng.
- Phạm vi và điều kiện xảy ra.
- Cách tra cứu trạng thái.
- Bằng chứng có thẩm quyền.
- Nguyên nhân.
- Cách resume/retry an toàn.
- Cách đối soát.
- Điều không được làm.
- Escalation owner.
- Phiên bản ERP/interface liên quan.

Không lưu secret, token hoặc dữ liệu cá nhân không cần thiết trong bài hướng dẫn.

### 16.2. Chỉ số hỗ trợ

- Số incident có nguy cơ duplicate.
- Tỷ lệ giao dịch Unknown và thời gian ở trạng thái Unknown.
- Mean time to identify last completed step.
- Mean time to restore business transaction.
- Retry success rate.
- Duplicate rate sau retry.
- Số lần đảo/điều chỉnh do reprocessing sai.
- Batch partial failure rate.
- Backlog aging.
- Tỷ lệ incident tái diễn.
- Tỷ lệ incident có runbook/knowledge article.

Không tối ưu thời gian xử lý bằng cách bỏ qua bước xác minh. Mục tiêu là khôi phục đúng và an toàn, không chỉ đóng ticket nhanh.

### 16.3. Problem management

Nếu cùng lỗi timeout hoặc duplicate lặp lại:
- Phân tích root cause.
- Kiểm tra idempotency và retry policy.
- Xem xét transaction boundary và outbox/inbox.
- Cải thiện message observability.
- Bổ sung alert cho trạng thái Unknown.
- Cải thiện UI để hiển thị document ID/status sau timeout.
- Tự động đối chiếu và phát hiện duplicate.
- Cập nhật runbook và đào tạo L1/L2.

### 16.4. Thay đổi phải được kiểm soát

Nếu cần sửa dữ liệu trực tiếp, thay đổi cấu hình hoặc chạy script:
- Có change/incident record.
- Có phê duyệt phù hợp.
- Có backup/rollback plan.
- Xác định record và phạm vi tác động.
- Thử trên môi trường phù hợp.
- Có reviewer độc lập.
- Đối soát trước/sau.
- Lưu audit và kết quả.

Không thực hiện update trực tiếp database hoặc xóa queue tùy tiện để làm cho màn hình hết lỗi.

## 17. Bài tập thực hành: xác định checkpoint trước khi xử lý lại

### Đề bài

Công ty Minh Phát gặp sự cố trong chuỗi P2P:
- PO-410 đã được duyệt, quantity 100 EA.
- GR-410 đã được post, nhận 60 EA.
- AP Clerk nhập invoice INV-410 cho 60 EA và bấm Post.
- Giao diện timeout sau khi gửi request.
- Middleware log cho thấy không có payment request nào được gửi.
- Người dùng không nhìn thấy invoice trong danh sách gần đây.
- Finance report refresh lần cuối cách đây 20 phút.
- AP subledger read-back có một open item INV-410 trị giá 6.000.000 VND, supplier SUP-01, due date 30 ngày.
- Accounting document AP-610 đã được tạo và tham chiếu INV-410.
- Một người dùng khác đề nghị nhập lại invoice vì không thấy trên màn hình.

**Yêu cầu:**

1. Xác định checkpoint cuối cùng đã hoàn tất.
2. Phân loại trạng thái của PO, GR, invoice posting và payment.
3. Chọn bằng chứng có thẩm quyền.
4. Quyết định có được nhập lại INV-410 không.
5. Xác định bước đầu tiên cần tiếp tục.
6. Nêu kiểm tra cần làm trước khi chuyển sang payment.
7. Nêu cách xử lý nếu AP subledger và accounting document không khớp.
8. Viết disposition và bằng chứng cần lưu.

### Tự đối chiếu

**1. Checkpoint**

- PO-410: Completed, có approval history.
- GR-410: Completed, có stock movement 60 EA.
- Invoice INV-410: đã post vì AP subledger có open item và accounting document AP-610 tham chiếu đúng invoice.
- Payment: Not started vì không có payment request.

Checkpoint cuối cùng là AP invoice posting.

**2. Có nhập lại INV-410 không?**

Không. Đã có một open item và accounting document. Nhập lại có thể tạo duplicate AP.

**3. Bước tiếp theo**

- Xác minh invoice amount, supplier, due date, legal entity và matching detail.
- Kiểm tra AP open item chỉ có một dòng cho business key.
- Kiểm tra accounting document và GL/control account.
- Đối chiếu PO/GR/invoice quantity 60 EA.
- Nếu đạt, tiếp tục approval/payment theo workflow và quyền đã duyệt.

**4. Finance report trễ**

Report refresh 20 phút trước không phải nguồn có thẩm quyền cho trạng thái mới nhất. Cần kiểm tra data-as-of và dùng AP subledger/accounting document read-back.

**5. Nếu subledger và accounting document không khớp**

- Giữ incident mở.
- Không post lại.
- Kiểm tra posting status, interface/batch và commit log.
- Escalate L2 Finance/Application Support.
- Nếu cần, L3/vendor xác minh transaction commit.
- Finance owner quyết định disposition sau khi có bằng chứng.
- Chỉ điều chỉnh/đảo theo quy trình có phê duyệt.

**6. Disposition mẫu**

- Incident: INC-P2P-410.
- Business key: INV-410 + SUP-01 + CT01.
- PO: Completed.
- GR: Completed.
- Invoice posting: Completed.
- Payment: Not started.
- Decision: Do not repost; resume from next approval/payment step.
- Evidence: PO approval history, GR stock movement, AP open item, accounting document AP-610, matching detail.
- Reviewer: AP Process Owner/Finance.
- Closure: sau khi xác nhận không duplicate và bước tiếp theo được thực hiện đúng.

## 18. Checklist nghiệm thu xử lý lại giao dịch

1. **Incident:** có incident ID và mô tả triệu chứng?
2. **Business key:** định danh giao dịch gốc đã xác định?
3. **Scope:** pháp nhân, đối tác, amount/quantity và quy trình rõ?
4. **Identifiers:** source/target document, message và correlation ID đã thu thập?
5. **Checkpoint:** bước cuối cùng Completed có evidence?
6. **Unknown:** trạng thái không rõ đã được giữ lại và escalation?
7. **Authoritative source:** dùng ledger, document hoặc target status đúng?
8. **External side effect:** ngân hàng, kho hoặc đối tác đã được tra cứu?
9. **Duplicate:** đã kiểm tra business key và hiệu ứng nghiệp vụ?
10. **Disposition:** retry/resume/replay/reverse/hold có lý do?
11. **Authorization:** người thực hiện có role và approval?
12. **Idempotency:** business key/idempotency key được giữ đúng?
13. **Partial batch:** record-level result đã phân loại?
14. **Execution:** chỉ bước chưa hoàn tất được chạy?
15. **Reconciliation:** quantity, amount, status và ledger khớp sau xử lý?
16. **Audit:** actor, timestamp, document ID và decision được lưu?
17. **Owner:** process/finance/integration owner xác nhận?
18. **Incident closure:** root cause và action được ghi?
19. **Knowledge:** runbook/FAQ được cập nhật nếu lỗi có khả năng lặp?
20. **Monitoring:** có theo dõi trạng thái sau khi tiếp tục?

## Ghi nhớ

Khi chuỗi giao dịch ERP bị gián đoạn, không được chạy lại toàn bộ chỉ vì người dùng chưa nhìn thấy kết quả. Hãy dừng thao tác có thể tạo duplicate, thu business key và các ID liên quan, tra cứu bằng chứng có thẩm quyền ở ERP, ledger, middleware và hệ thống ngoài, rồi phân loại từng bước Completed, In progress, Failed, Blocked, Partial hoặc Unknown. Xác định checkpoint cuối cùng đã commit và chỉ tiếp tục từ bước đầu tiên chưa hoàn tất. Với trạng thái Unknown, phải reconcile trước retry; với giao dịch đã commit, không tạo lại; với giao dịch sai đã thực hiện, chỉ reverse bằng quy trình được phê duyệt. Sau khi resume, kiểm tra side effect, số dư, quantity, duplicate và audit trail, rồi để process owner xác nhận kết quả trước khi đóng incident.
