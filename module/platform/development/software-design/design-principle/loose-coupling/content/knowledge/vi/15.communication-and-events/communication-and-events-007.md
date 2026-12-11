# Quản lý thứ tự, trùng lặp và khả năng xử lý lại

Trong hệ thống giao tiếp qua message hoặc event, một thông điệp có thể đến trễ, đến nhiều lần, đến sai thứ tự hoặc không đến được consumer trong lần thử đầu tiên. Consumer có thể đã xử lý xong nghiệp vụ nhưng mất kết nối trước khi xác nhận message; broker vì thế gửi lại. Producer có thể ghi dữ liệu thành công nhưng gặp lỗi khi publish; khi thử lại, cùng một sự kiện có thể được phát lần nữa. Một worker có thể dừng giữa chừng và một worker khác tiếp tục xử lý cùng công việc.

Đây là những tình huống bình thường trong hệ thống phân tán. Thiết kế liên kết lỏng cần làm rõ hợp đồng giao tiếp và cách hệ thống xử lý **thứ tự**, **trùng lặp** và **thử lại**. Consumer phải biết một message đại diện cho điều gì, message nào có thể xử lý lại an toàn, thứ tự nào thực sự quan trọng và lỗi nào cần thử lại hoặc chuyển sang xử lý thủ công.

Không nên dựa vào giả định mọi message chỉ đến một lần và theo đúng thứ tự producer gửi. Thay vào đó, hãy thiết kế handler có tính idempotent, dùng định danh và số thứ tự khi cần, lưu dấu xử lý một cách nhất quán, phân loại lỗi và quan sát được quá trình retry.

## 1. Vì sao message có thể trùng lặp hoặc sai thứ tự?

Một luồng giao tiếp thường có nhiều bước: producer tạo event, ghi dữ liệu, publish, broker lưu, consumer nhận, xử lý nghiệp vụ rồi xác nhận. Lỗi có thể xảy ra giữa bất kỳ hai bước nào.

Ví dụ:

1. Consumer nhận message PaymentCaptured.
2. Consumer ghi nhận thanh toán thành công trong database.
3. Consumer gửi ACK nhưng kết nối bị ngắt trước khi broker nhận được ACK.
4. Broker không biết consumer đã xử lý xong nên giao lại message.
5. Consumer nhận cùng message lần thứ hai.

Nếu handler cộng tiền hoặc phát hành quyền lợi lần nữa, dữ liệu sẽ bị sai. Nếu consumer chỉ ghi nhận kết quả theo một event ID duy nhất và thao tác được bảo vệ bằng transaction, lần giao lại có thể trở thành no-op an toàn.

Các nguồn gây trùng lặp và sai thứ tự thường gặp:

- **At-least-once delivery:** broker giao lại message khi không nhận được ACK hoặc consumer bị lỗi.
- **Retry phía producer:** producer không biết publish trước đã thành công hay chưa nên gửi lại.
- **Timeout không rõ kết quả:** lời gọi từ xa hết thời gian chờ nhưng phía nhận có thể đã hoàn thành thao tác.
- **Nhiều consumer:** các message được xử lý song song và hoàn tất theo thứ tự khác với thứ tự nhận.
- **Nhiều partition hoặc queue:** thứ tự chỉ được đảm bảo trong một phạm vi nhất định.
- **Replay và redrive:** message cũ được phát lại từ log hoặc dead-letter queue.
- **Tác vụ bất đồng bộ:** worker xử lý lâu hơn dự kiến, bị dừng hoặc được chuyển sang instance khác.

Do đó, “đã gửi”, “đã nhận”, “đã xử lý” và “đã xác nhận” là những trạng thái khác nhau. Hợp đồng cần xác định hệ thống chịu trách nhiệm ở từng bước.

## 2. Phân biệt thứ tự nhận, thứ tự xử lý và thứ tự hoàn tất

Ba khái niệm này không đồng nghĩa:

- **Thứ tự nhận:** consumer nhận message theo thứ tự nào.
- **Thứ tự bắt đầu xử lý:** handler bắt đầu chạy theo thứ tự nào.
- **Thứ tự hoàn tất:** các tác động nghiệp vụ được commit theo thứ tự nào.

Ngay cả khi broker giao A trước B, consumer có thể đưa A và B vào hai worker khác nhau. B hoàn tất trước A. Nếu cả hai cập nhật cùng một aggregate, trạng thái cuối cùng có thể không phản ánh trình tự nghiệp vụ mong muốn.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant W1 as Worker 1
    participant W2 as Worker 2
    P->>B: Event A
    P->>B: Event B
    B->>C: Deliver A
    B->>C: Deliver B
    C->>W1: Process A
    C->>W2: Process B
    W2-->>C: B completes first
    W1-->>C: A completes later
~~~

Nếu A và B độc lập, hoàn tất khác thứ tự có thể chấp nhận được. Nếu B yêu cầu trạng thái do A tạo ra, consumer phải bảo vệ thứ tự nghiệp vụ.

Trước khi yêu cầu ordering, hãy xác định phạm vi:

- Toàn hệ thống?
- Theo một khách hàng?
- Theo một đơn hàng hoặc aggregate?
- Theo một tài khoản hoặc partition key?
- Chỉ giữa một số loại event?

Ordering toàn cục thường làm giảm khả năng mở rộng và tăng độ trễ. Nhiều nghiệp vụ chỉ cần thứ tự theo một khóa, chẳng hạn tất cả event của cùng OrderId phải được áp dụng theo sequence.

## 3. Dùng định danh và sequence để nhận diện message

Một event nên có định danh ổn định và metadata đủ để consumer xác định nguồn gốc, thứ tự và phiên bản. Ví dụ:

~~~json
{
  "eventId": "evt-7f21",
  "eventType": "PaymentCaptured",
  "aggregateId": "order-2048",
  "sequence": 12,
  "occurredAt": "2026-12-11T03:15:00Z",
  "schemaVersion": 2,
  "correlationId": "corr-91a2",
  "causationId": "cmd-48d1",
  "payload": {
    "orderId": "order-2048",
    "amountMinor": 12500000,
    "currency": "VND"
  }
}
~~~

Các trường có mục đích khác nhau:

| Trường | Mục đích |
| --- | --- |
| eventId | Định danh duy nhất của một event logic, giữ nguyên khi publish lại |
| eventType | Loại sự kiện và ngữ nghĩa nghiệp vụ |
| aggregateId | Khóa phân vùng hoặc đối tượng mà event tác động |
| sequence | Vị trí của event trong lịch sử aggregate |
| occurredAt | Thời điểm nghiệp vụ xảy ra theo định nghĩa producer |
| schemaVersion | Phiên bản cấu trúc payload |
| correlationId | Liên kết nhiều bước trong cùng một luồng xử lý |
| causationId | Chỉ ra command hoặc event đã gây ra event hiện tại |

Không dùng timestamp làm sequence nếu cần thứ tự chính xác. Hai event có thể có cùng timestamp; đồng hồ của nhiều instance có thể lệch; event được publish trễ hơn thời điểm nghiệp vụ xảy ra. Một sequence được cấp theo aggregate hoặc một phiên bản tăng dần thường phù hợp hơn.

Event ID phải đại diện cho cùng một sự kiện logic qua mọi lần thử gửi. Nếu producer tạo ID mới mỗi lần retry, consumer không thể nhận diện bản sao bằng ID. Ngược lại, hai event nghiệp vụ khác nhau không được dùng chung ID chỉ vì payload giống nhau.

## 4. Idempotency: xử lý cùng một yêu cầu nhiều lần nhưng không lặp tác động

Một thao tác là **idempotent** nếu thực hiện nhiều lần với cùng định danh hoặc cùng điều kiện không làm thay đổi kết quả quan sát được sau lần đầu. Ví dụ, “đặt trạng thái đơn hàng thành PAID” có thể idempotent nếu cập nhật lặp không tạo thêm tác động phụ. “Cộng thêm 100.000 đồng vào số dư” không idempotent nếu mỗi lần gọi đều cộng thêm.

Idempotency rất quan trọng khi hệ thống dùng at-least-once delivery hoặc retry lời gọi từ xa. Consumer nên có cách nhận diện một thao tác đã được xử lý và tránh thực hiện lại tác động nghiệp vụ.

Một cách phổ biến là lưu event ID đã xử lý:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Khóa chính ngăn cùng consumer ghi nhận cùng event ID nhiều lần. Consumer có thể dùng transaction:

~~~text
BEGIN TRANSACTION
  INSERT processed_messages(consumer_name, event_id)
  nếu khóa đã tồn tại:
      bỏ qua tác động nghiệp vụ
  nếu insert thành công:
      áp dụng thay đổi nghiệp vụ
      ghi event tiếp theo vào outbox nếu cần
COMMIT
ACK message
~~~

Điểm quan trọng là dấu xử lý và tác động nghiệp vụ phải được commit trong cùng ranh giới transaction khi chúng nằm trong cùng database. Nếu ghi processed marker trước, rồi crash trước khi cập nhật nghiệp vụ, message được giao lại có thể bị bỏ qua dù tác động chưa hoàn thành. Nếu cập nhật nghiệp vụ trước rồi mới ghi marker trong transaction riêng, crash ở giữa có thể khiến tác động bị lặp.

Ví dụ pseudocode Java:

~~~java
public void handle(PaymentCaptured event) {
    transaction.execute(() -> {
        boolean firstDelivery = inbox.tryRecord(
                "order-projection",
                event.eventId()
        );

        if (!firstDelivery) {
            return;
        }

        orderProjection.applyPaymentCaptured(event);
    });
}
~~~

Trong ví dụ, tryRecord cần thực hiện insert có xử lý unique constraint hoặc thao tác tương đương an toàn khi có nhiều consumer đồng thời. Chỉ kiểm tra “đã tồn tại chưa” rồi insert ở hai câu lệnh riêng mà không có ràng buộc duy nhất là không đủ; hai worker có thể cùng thấy chưa tồn tại.

ACK nên được gửi sau khi transaction commit. Nếu commit thành công nhưng ACK thất bại, broker có thể giao lại; inbox nhận ra event đã được xử lý và handler bỏ qua tác động lần nữa.

## 5. Idempotency key cho command và API

Idempotency không chỉ dành cho event consumer. Client có thể gửi lại yêu cầu tạo thanh toán vì không nhận được phản hồi, dù server đã thực hiện giao dịch. Một idempotency key cho phép server nhận ra các lần gửi lại của cùng một ý định.

Ví dụ request:

~~~http
POST /payments
Idempotency-Key: order-2048-payment-attempt-1
Content-Type: application/json
~~~

Server lưu key, phạm vi người gọi, dấu vân tay request và kết quả. Khi nhận lại key:

- Nếu key đã hoàn tất và request tương đương, trả lại kết quả đã lưu.
- Nếu key đang được xử lý, trả trạng thái đang xử lý hoặc chờ theo hợp đồng.
- Nếu cùng key nhưng payload khác, từ chối vì một key không được đại diện cho hai ý định khác nhau.
- Nếu lần đầu thất bại tạm thời, áp dụng chính sách retry đã định nghĩa; không tự ý tạo giao dịch mới.

Key nên có phạm vi rõ ràng, chẳng hạn tenant, operation hoặc account. Không dùng một chuỗi ngắn có thể trùng giữa các người dùng. Thời gian lưu key phải dài hơn khoảng thời gian client hoặc broker có thể retry, đồng thời cân nhắc yêu cầu kiểm toán và chống gửi lặp muộn.

## 6. Bảo đảm thứ tự theo aggregate

Khi thứ tự có ý nghĩa, producer nên cấp sequence tăng dần cho từng aggregate. Consumer giữ sequence cuối đã áp dụng và so sánh với event mới.

Giả sử một đơn hàng phát ra:

| Sequence | Event | Ý nghĩa |
| --- | --- | --- |
| 10 | OrderCreated | Đơn hàng được tạo |
| 11 | PaymentAuthorized | Thanh toán được cấp phép |
| 12 | PaymentCaptured | Khoản tiền được thu |
| 13 | OrderShipped | Đơn hàng được giao cho đơn vị vận chuyển |

Nếu consumer nhận sequence 12 trước sequence 11, có thể:

- **Buffer:** lưu event 12 vào vùng chờ và đợi event 11.
- **Retry có giới hạn:** trì hoãn event 12 để chờ phần còn thiếu.
- **Rebuild state:** lấy snapshot hoặc lịch sử từ nguồn có thẩm quyền rồi áp dụng event phù hợp.
- **Từ chối và cảnh báo:** nếu event đến sai thứ tự là vi phạm hợp đồng không thể tự phục hồi.

Không nên tự động áp dụng event 12 rồi bỏ qua 11 nếu thứ tự ảnh hưởng đến trạng thái. Cũng không nên retry vô hạn mà không có cơ chế phát hiện sequence bị thiếu.

~~~java
public ApplyResult apply(OrderEvent event) {
    long lastSequence = projection.lastSequence(event.aggregateId());

    if (event.sequence() <= lastSequence) {
        return ApplyResult.alreadyApplied();
    }

    if (event.sequence() > lastSequence + 1) {
        pendingEvents.store(event);
        return ApplyResult.waitingForEarlierEvent();
    }

    projection.apply(event);
    projection.updateSequence(event.aggregateId(), event.sequence());
    return ApplyResult.applied();
}
~~~

Đoạn mã minh họa logic; trong triển khai, thay đổi projection và lastSequence cần nằm trong cùng transaction, có khóa hoặc optimistic concurrency để tránh hai worker áp dụng đồng thời. Sau khi áp dụng một event, worker có thể kiểm tra vùng pending để xử lý tiếp các sequence liên tiếp.

Sequence phải có phạm vi rõ. Nếu mỗi aggregate có sequence riêng, không so sánh sequence của hai aggregate khác nhau. Nếu producer có thể phát event từ nhiều nguồn độc lập, cần một cơ chế phân xử hoặc phiên bản có thẩm quyền thay vì tự ghép các số thứ tự không tương thích.

## 7. Ordering trong broker và partition key

Nhiều broker chỉ đảm bảo thứ tự trong một partition, queue hoặc session, không bảo đảm thứ tự toàn cục giữa mọi message.

Để các event của cùng aggregate đi cùng một luồng có thứ tự, producer thường dùng aggregate ID làm partition key:

~~~text
partitionKey = aggregateId
~~~

Như vậy, event của cùng đơn hàng có thể được đưa vào cùng partition. Tuy nhiên, consumer vẫn cần chú ý:

- Một partition có thể được xử lý tuần tự ở bước nhận nhưng handler bất đồng bộ vẫn làm hoàn tất sai thứ tự.
- Tăng số partition có thể làm thay đổi cách phân phối key khi cấu hình hoặc thuật toán partition thay đổi.
- Nhiều producer ghi cùng aggregate cần phối hợp sequence hoặc quyền sở hữu để tránh xung đột.
- Retry hoặc redrive có thể đưa message cũ vào luồng khác và làm sai thứ tự.
- Consumer group rebalancing có thể thay đổi worker sở hữu partition; trạng thái xử lý phải bền vững.

Hãy đọc đúng bảo đảm ordering của broker đang dùng. Không suy ra broker đảm bảo thứ tự toàn cục chỉ vì một test đơn giản thấy message đến đúng thứ tự.

## 8. Outbox để tránh mất event giữa database và broker

Một vấn đề phổ biến là ứng dụng vừa cập nhật database vừa publish event:

1. Ghi đơn hàng thành PAID vào database.
2. Publish OrderPaid lên broker.

Nếu database commit thành công nhưng publish thất bại, consumer không biết đơn hàng đã được thanh toán. Nếu publish thành công nhưng database rollback, event lại mô tả một thay đổi chưa tồn tại.

Transactional Outbox giải quyết khoảng hở này bằng cách ghi dữ liệu nghiệp vụ và bản ghi outbox trong cùng transaction:

~~~mermaid
flowchart TB
    A[Application Service] --> TX[Database Transaction]
    TX --> O[(Update Order)]
    TX --> E[(Insert Outbox Event)]
    E --> R[Outbox Relay]
    R --> B[Message Broker]
    B --> C[Consumer]
~~~

Outbox relay đọc các bản ghi chưa publish và gửi lên broker. Nếu relay crash sau khi broker nhận event nhưng trước khi đánh dấu outbox đã gửi, relay có thể gửi lại. Vì vậy, outbox giảm nguy cơ mất event nhưng không loại bỏ duplicate delivery. Consumer vẫn cần idempotency.

Outbox record nên có event ID ổn định, aggregate ID, sequence, loại event, payload, thời điểm tạo và trạng thái publish. Nếu cần ordering theo aggregate, relay cần tránh gửi event sequence sau trước event chưa publish của cùng aggregate. Có thể dùng partition key, claim theo aggregate hoặc cơ chế tuần tự hóa thích hợp.

Không nên đánh dấu event đã gửi trước khi broker xác nhận theo giao thức đang dùng. Cũng cần có chính sách cho bản ghi lỗi lâu ngày, retry, cảnh báo và dọn dẹp dữ liệu đã publish.

## 9. Inbox để xử lý message lặp an toàn

Inbox là mẫu ở phía consumer. Consumer ghi nhận message đã nhận/xử lý trong một kho bền vững. Khi message được giao lại, inbox giúp nhận ra event đã hoàn tất.

Một quy trình điển hình:

1. Nhận message và xác thực envelope.
2. Bắt đầu transaction.
3. Thử ghi inbox key duy nhất gồm consumer và event ID.
4. Nếu key đã tồn tại, không lặp tác động; kết thúc transaction.
5. Nếu key mới, áp dụng thay đổi nghiệp vụ.
6. Ghi event tiếp theo vào outbox nếu cần.
7. Commit transaction.
8. ACK message.

Inbox và outbox có thể cùng nằm trong database của consumer để bảo đảm dấu xử lý, thay đổi projection và event phát tiếp theo được commit nhất quán.

Nếu tác động nằm ngoài database, chẳng hạn gọi API thanh toán hoặc gửi email, transaction nội bộ không thể tự hoàn tác tác động đó. Khi ấy cần idempotency key ở hệ thống đích, một quy trình trạng thái rõ ràng hoặc một bước đối soát. Đánh dấu inbox trước khi gọi API có thể làm mất tác động nếu crash; đánh dấu sau khi gọi có thể gây lặp nếu crash trước khi ghi marker. Không có một thứ tự hai bước đơn giản nào giải quyết được ranh giới này nếu phía ngoài không hỗ trợ idempotency hoặc truy vấn kết quả.

## 10. Phân loại lỗi trước khi retry

Không phải mọi lỗi đều nên thử lại. Retry một lỗi dữ liệu vĩnh viễn chỉ tạo tải thêm và trì hoãn việc phát hiện vấn đề.

| Nhóm lỗi | Ví dụ | Hành động thường phù hợp |
| --- | --- | --- |
| Tạm thời | Timeout, mất kết nối, giới hạn tốc độ, dịch vụ tạm unavailable | Retry có backoff và giới hạn |
| Dữ liệu không hợp lệ | Thiếu trường bắt buộc, sai schema, mã enum không hỗ trợ | Không retry vô hạn; cách ly và điều tra |
| Vi phạm nghiệp vụ | Đơn đã hủy, thanh toán bị từ chối | Ghi nhận kết quả nghiệp vụ; không retry kỹ thuật nếu không có chính sách mới |
| Xung đột đồng thời | Optimistic lock conflict, sequence chưa đến | Retry có điều kiện hoặc chờ event trước |
| Lỗi cấu hình/quyền | Credential hết hạn, quyền bị thu hồi | Dừng hoặc retry chậm sau khi cấu hình được sửa; cảnh báo vận hành |
| Lỗi không xác định | Consumer crash hoặc kết quả gọi ngoài không rõ | Tra cứu trạng thái, dùng idempotency và retry an toàn |

Handler cần phân biệt lỗi xử lý message với kết quả nghiệp vụ. Một payment declined có thể là kết quả hợp lệ, không phải lỗi khiến broker phải giao lại mãi.

## 11. Backoff, jitter và giới hạn retry

Retry liên tục có thể làm hệ thống đang lỗi càng quá tải. Exponential backoff tăng dần khoảng chờ theo số lần thử:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n)
\]

Jitter thêm biến thiên ngẫu nhiên để nhiều consumer không cùng retry vào một thời điểm:

\[
actualDelay_n = random(0,\ delay_n)
\]

Đây là một dạng full jitter minh họa; hệ thống có thể dùng công thức khác theo yêu cầu. Cần có:

- Số lần thử tối đa hoặc deadline tổng thể.
- Backoff có giới hạn trên.
- Jitter để tránh retry đồng loạt.
- Phân loại lỗi có thể retry.
- Timeout riêng cho mỗi lần gọi.
- Metric và log về số lần retry, thời gian chờ và kết quả.

Không đặt retry ở nhiều tầng mà không phối hợp. Ví dụ HTTP client retry ba lần, adapter retry ba lần và message consumer cũng retry ba lần có thể tạo ra số lần gọi thực tế lớn hơn dự kiến. Hãy xác định tầng sở hữu retry cho từng loại lỗi.

## 12. Dead-letter queue và khả năng xử lý lại có kiểm soát

Khi message vượt quá số lần retry hoặc không thể xử lý tự động, có thể chuyển nó vào dead-letter queue (DLQ) hoặc vùng cách ly. DLQ giúp giữ message và thông tin lỗi để điều tra, thay vì làm một partition hoặc queue bị chặn vô thời hạn.

Một bản ghi DLQ nên giữ:

- Payload hoặc tham chiếu đến payload gốc.
- Event ID, event type, aggregate ID và sequence.
- Consumer hoặc subscription đã thất bại.
- Số lần thử và thời điểm thử gần nhất.
- Mã lỗi, loại lỗi và correlation ID.
- Phiên bản handler/schema nếu có.
- Thông tin nguồn và thời điểm message ban đầu được tạo.

Quy trình redrive:

1. Xác định nguyên nhân lỗi đã được sửa hay chưa.
2. Xác định message có còn hợp lệ với trạng thái hiện tại không.
3. Kiểm tra event ID và dấu inbox để biết tác động đã xảy ra chưa.
4. Chọn phát lại nguyên bản hay tạo command sửa chữa mới.
5. Giữ correlation và nguồn gốc để truy vết.
6. Theo dõi kết quả redrive và số lượng message còn tồn.

Không nên tự động phát lại toàn bộ DLQ vào production mà không phân tích. Message cũ có thể không còn phù hợp với trạng thái mới; replay sai thứ tự có thể ghi đè dữ liệu hoặc lặp tác động.

## 13. Replay event và xây dựng lại trạng thái

Event log có thể được phát lại để dựng lại projection hoặc khôi phục một consumer. Replay là thao tác có chủ đích và khác với retry một message thất bại.

Khi replay:

- Xác định consumer hoặc projection nào đang được xây dựng lại.
- Dùng checkpoint/offset riêng cho lần replay.
- Cô lập tác động phụ như email, thanh toán hoặc thông báo để không gửi lại ngoài ý muốn.
- Giữ nguyên event ID và sequence gốc.
- Kiểm tra schema version và khả năng tương thích.
- Bảo đảm projection có thể được dựng lại từ snapshot hoặc event history theo thiết kế.

Một consumer tạo read model có thể replay an toàn nếu thao tác cập nhật projection là xác định và event được áp dụng đúng thứ tự. Một consumer gửi tiền hoặc email không thể replay tùy tiện vì tác động bên ngoài có thể không thể hoàn tác.

Nếu cần chạy lại một tác động nghiệp vụ, hãy tạo một command mới có định danh và lý do rõ ràng thay vì giả vờ đó là lần giao message đầu tiên.

## 14. Event versioning và khả năng tương thích

Khi event được giữ lâu hoặc replay, consumer có thể nhận schema cũ. Producer và consumer cần có chính sách tương thích:

- Thêm trường tùy chọn với default có ý nghĩa khi phù hợp.
- Không đổi nghĩa của trường hiện có mà không đổi version hoặc event type.
- Không xóa trường mà consumer cũ vẫn cần.
- Giữ mapper theo version nếu nhiều schema cùng tồn tại.
- Tách event mới nếu ngữ nghĩa nghiệp vụ thay đổi đáng kể.
- Kiểm thử payload mẫu của các version được hỗ trợ.

Không nên dùng một field schemaVersion nhưng không có chính sách xử lý. Consumer cần biết version nào được hỗ trợ, version nào có thể chuyển đổi và version nào phải cách ly.

Nếu một event mới thay đổi ngữ nghĩa, đừng âm thầm ánh xạ vào trạng thái cũ chỉ để giữ consumer chạy. Hãy làm rõ hợp đồng và lộ trình di trú.

## 15. Quan sát thứ tự, duplicate và retry trong vận hành

Để vận hành được, hệ thống cần ghi nhận:

- Số lượng message nhận, xử lý thành công, duplicate và bị từ chối.
- Số lần retry, thời gian từ lần đầu đến lần thành công và số message vào DLQ.
- Độ trễ từ occurredAt đến lúc consumer xử lý.
- Sequence gap hoặc event đến sai thứ tự theo aggregate.
- Số job pending, tuổi của message cũ nhất và thời gian backlog.
- Tỷ lệ lỗi theo event type, consumer, schema version và provider.

Log nên có event ID, aggregate ID, sequence, correlation ID và consumer name. Tránh ghi thông tin nhạy cảm trong payload hoặc secret. Dùng metric để phát hiện xu hướng và trace để nối các bước qua producer, broker và consumer.

Một cảnh báo hữu ích có thể kích hoạt khi số lượng sequence gap tăng, DLQ không giảm, tuổi message cũ nhất vượt ngưỡng hoặc retry tăng bất thường. Cần phân biệt backlog bình thường với tình trạng handler bị kẹt.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Giả định message chỉ giao một lần | Tác động nghiệp vụ có thể bị lặp | Idempotency key và inbox |
| Tạo event ID mới khi retry publish | Không nhận diện được bản sao | Giữ event ID của cùng sự kiện logic |
| Chỉ ACK trước khi commit nghiệp vụ | Message có thể mất dù tác động chưa được lưu | Commit trước, ACK sau |
| Ghi processed marker riêng transaction với tác động | Crash có thể làm marker và dữ liệu lệch nhau | Ghi trong cùng transaction khi có thể |
| Dựa vào timestamp để xác định thứ tự tuyệt đối | Đồng hồ lệch và timestamp trùng gây sai | Sequence theo aggregate |
| Giả định broker giữ thứ tự toàn cục | Consumer áp dụng sai thứ tự | Hiểu ordering scope, partition key và sequence |
| Retry mọi lỗi vô hạn | Tải tăng và poison message chặn luồng | Phân loại lỗi, giới hạn retry, DLQ |
| Replay event có tác động bên ngoài | Gửi email hoặc thu tiền lặp | Tách projection replay khỏi side effect |
| Phát event sau khi commit mà không có outbox | Có thể mất event khi publish lỗi | Transactional Outbox |
| Redrive DLQ mà không kiểm tra trạng thái | Event cũ có thể phá trạng thái hiện tại | Phân tích, xác minh idempotency và ordering |

## 17. Quy trình thiết kế xử lý message an toàn

Khi thiết kế một consumer hoặc luồng event, hãy làm theo các bước:

1. **Xác định ngữ nghĩa message.** Đây là event đã xảy ra hay command yêu cầu hành động? Ai sở hữu hợp đồng?
2. **Chọn delivery semantics.** Hệ thống có thể giao lại không? Consumer cần chịu at-least-once ra sao?
3. **Định danh message ổn định.** Có event ID, aggregate ID, sequence, schema version và correlation ID phù hợp không?
4. **Xác định ordering scope.** Thứ tự toàn cục có thực sự cần hay chỉ theo aggregate/partition?
5. **Thiết kế idempotency.** Dùng inbox, unique constraint, idempotency key hoặc thao tác cập nhật xác định.
6. **Xác định ranh giới transaction.** Dấu xử lý, thay đổi nghiệp vụ và outbox có được commit nhất quán không?
7. **Phân loại lỗi.** Lỗi nào retry, lỗi nào cách ly, lỗi nào là kết quả nghiệp vụ hợp lệ?
8. **Thiết lập retry policy.** Có backoff, jitter, deadline, giới hạn và chủ sở hữu retry không?
9. **Thiết kế DLQ và redrive.** Ai điều tra, điều kiện phát lại và cách giữ nguồn gốc?
10. **Kiểm thử kịch bản lỗi.** Duplicate, out-of-order, crash sau commit trước ACK, timeout không rõ kết quả, replay và retry đồng thời.
11. **Theo dõi vận hành.** Có metric, log và cảnh báo cho backlog, duplicate, sequence gap và DLQ không?

Checklist review:

- Message có định danh logic ổn định qua các lần publish lại không?
- Consumer có an toàn khi nhận cùng message nhiều lần không?
- Dấu xử lý và thay đổi nghiệp vụ có được commit nguyên tử không?
- ACK có chỉ xảy ra sau khi tác động đã được lưu bền vững không?
- Ordering có được giới hạn đúng phạm vi nghiệp vụ không?
- Sequence gap và event cũ được xử lý theo chính sách nào?
- Retry có phân loại lỗi, backoff, jitter và giới hạn không?
- DLQ có quy trình điều tra và redrive rõ ràng không?
- Replay có ngăn side effect ngoài ý muốn không?
- Có thể truy vết một event xuyên suốt producer, broker và consumer không?

## 18. Kết luận

Hệ thống message và event cần giả định rằng thông điệp có thể được giao lại, đến trễ hoặc sai thứ tự. Quản lý an toàn đòi hỏi định danh ổn định, sequence theo phạm vi nghiệp vụ, consumer idempotent, transaction phù hợp và retry có kiểm soát.

Outbox giúp đồng bộ thay đổi database với ý định phát event; inbox giúp consumer nhận diện message đã xử lý; partition key và sequence hỗ trợ ordering; backoff, DLQ và redrive giúp phục hồi lỗi. Các cơ chế này phối hợp với nhau nhưng không thay thế lẫn nhau. Hãy xác định rõ bảo đảm của broker, ranh giới transaction và tác động bên ngoài để thiết kế luồng có thể xử lý lại an toàn, quan sát được và ít phụ thuộc vào thứ tự thực thi tình cờ.
