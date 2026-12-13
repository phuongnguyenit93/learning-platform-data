# Giữ thứ tự các bản cập nhật thuộc cùng một thông báo

Một cảnh báo Slack thường không chỉ có một message. Một sự cố có thể bắt đầu bằng thông báo phát hiện, sau đó có cập nhật phân công, kết quả điều tra, trạng thái khắc phục và thông báo đóng sự cố. Nếu các bản cập nhật được gửi song song hoặc retry không đúng cách, người nhận có thể thấy kết quả khắc phục trước thông báo phát hiện, hoặc thấy một trạng thái cũ xuất hiện sau trạng thái mới.

Để giữ thứ tự, ứng dụng cần coi các bản cập nhật thuộc cùng một thông báo là một **notification stream** có thứ tự riêng. Mỗi cập nhật có sequence number được cấp bền vững; worker chỉ gửi bản tiếp theo sau khi bản trước đã được xác nhận hoặc được xử lý bằng một quyết định bỏ qua có kiểm toán. Các stream độc lập vẫn có thể chạy song song.

## 1. Vì sao thứ tự gửi có thể bị đảo?

Thứ tự phát sinh sự kiện ở nghiệp vụ không tự động trở thành thứ tự Slack hiển thị. Một số nguyên nhân thường gặp:

- Nhiều worker lấy các message cùng sự cố và gửi đồng thời.
- Request đầu chậm hoặc bị retry trong khi request sau đã được gửi thành công.
- Broker phân phối message tới nhiều consumer mà không giữ cùng partition key.
- Event tới trễ hoặc được xử lý lại sau một lần timeout.
- Worker cũ vẫn đang gửi khi lease đã hết hạn và worker mới bắt đầu xử lý cùng stream.
- Ứng dụng dùng thời điểm nhận request làm thứ tự, dù sự kiện nguồn có thể đến sai thứ tự.

Ví dụ, sự cố **INC-4821** có ba cập nhật:

| Thứ tự nghiệp vụ | Nội dung | Nếu gửi sai thứ tự |
|---:|---|---|
| 1 | Phát hiện tỷ lệ lỗi tăng | Có thể đến sau kết quả điều tra |
| 2 | Đã xác định nguyên nhân | Có thể đến sau thông báo đã khắc phục |
| 3 | Dịch vụ đã phục hồi | Người đọc có thể hiểu nhầm sự cố vẫn đang diễn tiến |

Nếu worker A đang gửi cập nhật số 1 nhưng bị chậm, worker B không nên gửi số 2 trước. Đối với một stream, cần tuần tự hóa lời gọi Slack và trạng thái gửi.

## 2. Xác định phạm vi của một notification stream

Trước khi tạo sequence number, hãy xác định những message nào cần giữ thứ tự với nhau. Một stream là tập các bản cập nhật cùng thuộc một thông báo logic và cùng một luồng người nhận.

Ví dụ khóa stream:

- Cập nhật của một sự cố trong một Slack thread: **workspaceId + channelId + incidentId**.
- Các trạng thái của một yêu cầu hỗ trợ gửi riêng cho một người: **workspaceId + recipientId + supportRequestId**.
- Các cập nhật của một đợt triển khai trong channel phát hành: **workspaceId + channelId + deploymentId**.

Không nên dùng một khóa chung cho toàn bộ module Slack nếu chỉ cần giữ thứ tự theo từng sự cố. Khóa quá rộng sẽ khiến các thông báo độc lập phải chờ nhau. Khóa quá hẹp có thể chia các cập nhật của cùng một thông báo sang nhiều worker và làm mất thứ tự.

| Nhu cầu | Khóa stream phù hợp |
|---|---|
| Cùng thread của một incident | Workspace + channel + incident ID |
| DM riêng về một ticket | Workspace + Slack user ID + ticket ID |
| Một luồng cập nhật triển khai | Workspace + channel + deployment ID |
| Mọi message trong một channel phải theo thứ tự toàn cục | Workspace + channel ID |

Chỉ chọn thứ tự toàn cục theo channel khi nghiệp vụ thật sự yêu cầu. Thông thường, các thread độc lập trong cùng channel không cần chặn lẫn nhau.

## 3. Phân biệt thứ tự nghiệp vụ với thời điểm đến

Không dùng timestamp máy chủ làm sequence number. Đồng hồ giữa các máy có thể lệch, sự kiện có thể được chuyển qua broker với độ trễ khác nhau và retry có thể khiến event cũ đến sau event mới.

Ưu tiên một trong các nguồn thứ tự sau:

1. **Version hoặc sequence từ aggregate nghiệp vụ:** ví dụ phiên bản của incident hoặc ticket tăng mỗi lần trạng thái thay đổi.
2. **Sequence được cấp trong transaction tạo outbox:** ứng dụng khóa stream row, tăng bộ đếm và ghi event cùng transaction.
3. **Offset của broker trong cùng partition:** dùng khi partition key được chọn đúng và broker bảo đảm thứ tự trong partition.

Thời điểm **occurredAt** vẫn hữu ích để hiển thị cho người nhận và điều tra, nhưng không nên là cơ chế duy nhất quyết định thứ tự gửi. Nếu nguồn đã có version, hãy dùng version đó làm cơ sở phát hiện event đến trễ hoặc bị thiếu.

Ví dụ:

| Event | occurredAt | sequence | Ý nghĩa |
|---|---|---:|---|
| Phát hiện sự cố | 10:00:02 | 1 | Bản đầu tiên |
| Đã phân công | 10:00:05 | 2 | Cập nhật tiếp theo |
| Đã xác định nguyên nhân | 10:00:04 | 3 | Đến sau nhưng có thời điểm nghiệp vụ sớm hơn |

Trong bảng minh họa, sequence là thứ tự đã được hệ thống nghiệp vụ xác nhận. Nếu sự kiện số 3 thực sự phải đứng trước số 2, nguồn phải cấp version phản ánh điều đó. Worker không thể tự suy luận đúng thứ tự chỉ từ thời gian nhận event.

## 4. Lưu sequence bền vững cùng outbox

Để nhiều worker cùng hoạt động mà không cấp trùng sequence, lưu bộ đếm của stream trong database. Việc tăng sequence và tạo outbox record cần nằm trong cùng transaction.

Một cấu trúc dữ liệu tham khảo:

| Bảng | Trường quan trọng | Vai trò |
|---|---|---|
| **notification_stream** | stream_key, next_sequence, last_sent_sequence, root_ts, lease_owner, lease_until, lease_version | Giữ bộ đếm, trạng thái và quyền xử lý của stream |
| **notification_outbox** | stream_key, sequence_no, event_id, payload, status, available_at, attempts, slack_ts | Giữ từng bản cập nhật theo thứ tự |

Tạo các ràng buộc duy nhất:

- **UNIQUE(stream_key, sequence_no)** để không có hai message cùng vị trí trong stream.
- **UNIQUE(event_id)** hoặc khóa idempotency phù hợp để cùng một sự kiện không được enqueue lặp.

Sequence phải được cấp nguyên tử. Không dùng **SELECT MAX(sequence_no) + 1** mà không khóa hoặc cập nhật có điều kiện; hai transaction đồng thời có thể đọc cùng giá trị lớn nhất và tạo sequence trùng.

Một transaction có thể thực hiện theo logic:

1. Khóa bản ghi **notification_stream** tương ứng.
2. Tăng **next_sequence**.
3. Ghi outbox event với sequence vừa cấp.
4. Commit cả bộ đếm và outbox cùng nhau.

Ví dụ SQL khái niệm:

~~~sql
BEGIN;

UPDATE notification_stream
SET next_sequence = next_sequence + 1
WHERE stream_key = :stream_key
RETURNING next_sequence;

INSERT INTO notification_outbox (
    stream_key, sequence_no, event_id, payload, status
) VALUES (
    :stream_key, :allocated_sequence, :event_id, :payload, 'PENDING'
);

COMMIT;
~~~

Đây là SQL minh họa theo database hỗ trợ **UPDATE ... RETURNING**. Ứng dụng lấy giá trị trả về làm **allocated_sequence** rồi insert outbox trong cùng transaction. Với database khác, dùng cơ chế trả về giá trị vừa cập nhật tương đương. Phải xử lý trường hợp stream chưa tồn tại bằng thao tác insert/upsert có khóa phù hợp. Không giữ transaction này mở trong lúc gọi Slack.

## 5. Dùng sequence để chặn bản cập nhật đến sai thứ tự

Worker chỉ được gửi sequence kế tiếp của stream. Nếu **last_sent_sequence = 4**, sequence đủ điều kiện tiếp theo là 5. Nếu sequence 6 đã sẵn sàng nhưng sequence 5 còn chờ retry, worker phải đợi.

Quy tắc:

- **sequence_no = last_sent_sequence + 1:** có thể xử lý nếu trạng thái và thời điểm retry cho phép.
- **sequence_no > last_sent_sequence + 1:** có khoảng trống; dừng stream và tìm event bị thiếu.
- **sequence_no <= last_sent_sequence:** event cũ hoặc đã xử lý; kiểm tra idempotency và không gửi lại như một cập nhật mới.

Không tự bỏ qua một sequence bị thiếu chỉ để tiếp tục gửi message mới hơn. Nếu nghiệp vụ quyết định bỏ qua một cập nhật, ghi nhận một trạng thái skip có lý do và audit trail, sau đó mới tăng con trỏ stream.

## 6. Tuần tự hóa worker theo từng stream

Có nhiều cách để đảm bảo một stream chỉ có một worker gửi tại một thời điểm:

| Cách | Cách giữ thứ tự | Phù hợp khi |
|---|---|---|
| Database lease theo stream | Worker claim stream bằng cập nhật nguyên tử và lease | Đang dùng database/outbox |
| Broker partition key | Các event cùng stream đi vào một partition và được xử lý theo thứ tự | Dùng Kafka hoặc broker có thứ tự theo partition |
| Keyed serial executor | Một khóa chỉ có một tác vụ chạy tại một thời điểm trong JVM | Điều phối ngắn hạn sau khi đã đọc từ queue bền vững |
| Distributed lock | Một worker giữ khóa cho stream trong thời gian xử lý | Có hạ tầng lock dùng chung và fencing phù hợp |

Với Spring Boot chạy nhiều instance, khóa trong bộ nhớ của một JVM không đủ. Cần lease hoặc partitioning có hiệu lực trên toàn cụm. Nếu dùng keyed executor, mỗi stream phải được gắn vào một lane tuần tự và capacity phải được giới hạn.

### Claim stream, không claim tùy ý từng message

Một cách triển khai dễ hiểu là worker claim stream trước, rồi lấy đúng message kế tiếp của stream. Điều này ngăn hai worker khác nhau cùng lấy sequence 5 và 6 trong khi sequence 5 chưa hoàn tất.

~~~mermaid
flowchart TD
    A["Worker claim stream K"] --> B["Đọc last_sent_sequence + 1"]
    B --> C{"Có message kế tiếp?"}
    C -->|Không| D["Nhả lease / chờ"]
    C -->|Có| E["Gửi đúng một message"]
    E --> F{"Slack xác nhận ok?"}
    F -->|Có| G["Lưu slack_ts và tăng last_sent_sequence"]
    G --> B
    F -->|Lỗi tạm thời| H["Lên lịch retry; giữ stream bị chặn"]
    F -->|Lỗi cấu hình| I["Chuyển cần xử lý; không vượt sequence"]
~~~

Worker có thể xử lý nhiều stream khác nhau song song. Điều kiện là mỗi stream chỉ có một chủ sở hữu hợp lệ tại một thời điểm và chỉ gửi sequence kế tiếp.

## 7. Không giữ transaction database trong lúc gọi Slack

Gọi Slack là thao tác mạng có độ trễ và có thể timeout. Không nên giữ row lock hoặc transaction database mở suốt thời gian request.

Luồng xử lý phù hợp:

1. Transaction ngắn claim stream, cấp lease và commit.
2. Đọc message kế tiếp cùng dữ liệu cần thiết.
3. Gọi Slack bên ngoài transaction.
4. Sau response, mở transaction ngắn để cập nhật kết quả và sequence.
5. Tiếp tục message kế tiếp nếu kết quả cho phép.

Khi cập nhật kết quả, kiểm tra **lease_owner** và **lease_version** vẫn thuộc worker hiện tại. Nếu lease đã chuyển sang worker khác, worker cũ không được ghi đè trạng thái mới.

Lease cần dài hơn timeout tối đa của request cộng khoảng dự phòng, hoặc được gia hạn bằng heartbeat. Nếu worker có thể gửi lâu hơn lease, một worker mới có thể bắt đầu cùng stream trong khi request cũ vẫn đang chạy.

## 8. Gửi message gốc trước các reply trong thread

Nếu một notification stream dùng Slack thread, message gốc phải được tạo và lưu timestamp trước khi gửi các bản cập nhật tiếp theo.

Luồng chuẩn:

1. Sequence đầu tiên gửi message gốc bằng **chat.postMessage**.
2. Slack trả response thành công với **ts**.
3. Ứng dụng lưu **channel_id**, **root_ts** và sequence đã gửi.
4. Các sequence tiếp theo dùng **thread_ts = root_ts**.
5. Chờ Slack xác nhận mỗi reply trước khi gửi sequence kế tiếp.

Ví dụ:

~~~java
ChatPostMessageResponse root = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("Sự cố INC-4821 đã được phát hiện. Các cập nhật tiếp theo nằm trong thread.")
);

if (!root.isOk() || root.getTs() == null) {
    throw new SlackDeliveryException("Không tạo được message gốc");
}

String rootTs = root.getTs();
// Lưu rootTs trước khi cho phép worker gửi sequence tiếp theo.

ChatPostMessageResponse update = methods.chatPostMessage(request ->
    request.channel(channelId)
        .threadTs(rootTs)
        .text("Đã xác định nguyên nhân và đang khắc phục.")
);
~~~

Ví dụ chỉ minh họa hai request thành công. Trong hệ thống thật, bước lưu **rootTs** phải được commit trước khi worker xử lý reply. Không truyền timestamp của reply mới nhất làm **thread_ts**; mọi reply của cùng stream đều trỏ về timestamp message gốc.

Nếu message gốc được tạo bằng Incoming Webhook, webhook không trả timestamp message mới trong response thành công thông thường. Ứng dụng phải lấy **root_ts** từ Web API, event đã xác thực hoặc một cách tra cứu lịch sử có quyền phù hợp trước khi gửi reply bằng webhook.

## 9. Retry của message đầu phải chặn các message sau

Giả sử sequence 7 bị HTTP 429 và Slack yêu cầu chờ theo **Retry-After**. Sequence 8 không được gửi trong lúc sequence 7 chưa hoàn tất, dù payload sequence 8 đã sẵn sàng.

Chính sách theo stream:

- **429:** giữ sequence hiện tại ở trạng thái retry_wait và đặt **available_at** theo **Retry-After**.
- **HTTP 5xx hoặc lỗi mạng:** retry có giới hạn bằng backoff và jitter.
- **Lỗi payload hoặc thiếu scope:** đánh dấu cần sửa, giữ stream tại sequence bị lỗi.
- **Timeout chưa rõ kết quả:** đánh dấu **UNKNOWN**; đối soát trước khi quyết định gửi lại.
- **Hết số lần thử:** chuyển dead-letter hoặc cần can thiệp; không âm thầm cho sequence sau vượt qua.

Đây là head-of-line blocking có chủ đích: một cập nhật bị lỗi sẽ chặn các cập nhật mới hơn trong cùng stream để bảo toàn thứ tự. Các stream khác vẫn được xử lý bình thường.

Nếu một message lỗi vĩnh viễn nhưng nghiệp vụ cho phép bỏ qua, thao tác skip cần có người hoặc quy tắc được ủy quyền, lý do, thời điểm và sequence được bỏ. Sau đó mới cho phép con trỏ tiến tới message tiếp theo.

## 10. Xử lý timeout và nguy cơ gửi trùng

Timeout không chứng minh Slack chưa nhận message. Slack có thể đã tạo message nhưng response bị mất trên đường về. Nếu worker gửi lại ngay, người nhận có thể thấy hai message có cùng sequence.

Một số biện pháp:

- Gắn **event_id** và sequence number vào nội dung hoặc metadata phù hợp để người đọc nhận biết bản cập nhật.
- Lưu attempt ID, thời điểm gửi và trạng thái **UNKNOWN**.
- Nếu có thể, tra cứu message trong đúng channel/thread để đối soát trước khi gửi lại.
- Chỉ tăng **last_sent_sequence** khi đã xác nhận message được gửi hoặc có quyết định skip được kiểm toán.
- Không coi unique constraint ở outbox là bảo đảm Slack chỉ hiển thị một message.

Idempotency của enqueue ngăn cùng event tạo hai job. Nó không tự tạo exactly-once delivery giữa database và Slack. Hãy mô tả guarantee thực tế là tuần tự theo sequence với retry/đối soát, và có thể có duplicate trong trường hợp kết quả request không xác định.

## 11. Khi event đến trễ hoặc thiếu sequence

Nếu worker nhận sequence 12 nhưng sequence 11 chưa xuất hiện, đừng gửi 12 ngay. Có thể event 11 đang trên đường tới, bị chậm hoặc đã bị mất.

Quy trình:

1. Đưa sequence 12 vào trạng thái chờ.
2. Kiểm tra outbox/broker xem sequence 11 đã được ghi hoặc publish chưa.
3. Nếu có sequence 11, chờ nó đủ điều kiện gửi.
4. Nếu không có sau thời hạn hợp lý, phát cảnh báo gap cho hệ thống vận hành.
5. Chỉ tiếp tục sau khi event bị thiếu được khôi phục hoặc có quyết định skip được ghi nhận.

Nếu nguồn nghiệp vụ cấp version, có thể phát hiện event cũ tới sau event mới. Ví dụ version 9 đã gửi nhưng version 8 mới xuất hiện; không nên hiển thị version 8 như trạng thái hiện tại. Đưa event đó vào luồng xử lý sự kiện đến trễ: bỏ qua nếu chỉ là snapshot trạng thái cũ, hoặc lưu audit riêng nếu nó là một sự kiện lịch sử cần thiết.

## 12. Giữ thứ tự với Kafka hoặc broker khác

Với Kafka, đặt key của record bằng stream key để các event thuộc cùng một stream được đưa vào cùng partition. Kafka giữ thứ tự record trong một partition. Consumer group thường giao mỗi partition cho một consumer tại một thời điểm.

Tuy vậy, thứ tự trong broker chỉ là thứ tự nhận và xử lý record. Ứng dụng vẫn cần:

- Cấp sequence đúng từ nguồn nghiệp vụ.
- Không commit offset trước khi việc gửi Slack và trạng thái liên quan được xử lý theo chính sách.
- Khi retry một record, không cho record sau cùng stream vượt qua record đang lỗi.
- Xử lý rebalance và consumer restart mà không làm mất trạng thái gửi.
- Dùng idempotent producer/transaction theo nhu cầu publish, nhưng không xem đó là exactly-once với Slack API.

Nếu một consumer xử lý bất đồng bộ nhiều record trong cùng partition rồi hoàn tất không theo thứ tự, thứ tự Kafka không còn đảm bảo thứ tự Slack. Muốn giữ thứ tự, xử lý tuần tự trong partition hoặc dùng dispatcher theo key có cơ chế chỉ hoàn tất offset khi các record trước đã được xử lý.

Với RabbitMQ hoặc broker khác, kiểm tra rõ guarantee ordering, prefetch, acknowledgement, redelivery và nhiều consumer. Không giả định mọi broker đều có cùng quy tắc partition như Kafka.

## 13. Gửi nhiều stream song song nhưng giữ thứ tự bên trong từng stream

Mục tiêu không phải tuần tự hóa toàn bộ hệ thống. Các thông báo độc lập nên tiếp tục chạy song song:

~~~mermaid
flowchart LR
    Q["Durable queue"] --> A["Stream A: INC-4821"]
    Q --> B["Stream B: INC-4900"]
    Q --> C["Stream C: Ticket SUP-204"]
    A --> A1["Seq 1"] --> A2["Seq 2"] --> A3["Seq 3"]
    B --> B1["Seq 1"] --> B2["Seq 2"]
    C --> C1["Seq 1"] --> C2["Seq 2"]
~~~

Worker pool có thể xử lý stream A, B và C cùng lúc. Trong từng stream, sequence vẫn đi lần lượt. Đây là cách cân bằng giữa tính đúng thứ tự và thông lượng.

Khi backlog tăng, scale số worker hoặc partition theo stream key. Đừng scale bằng cách cho nhiều worker cùng claim các message bất kỳ trong một stream. Cần giám sát cả số stream đang hoạt động và độ dài của stream bị chặn lâu nhất.

## 14. Coalesce các cập nhật trạng thái khi phù hợp

Không phải mọi cập nhật đều cần gửi thành một message riêng. Ví dụ một dashboard gửi trạng thái tiến trình mỗi vài giây có thể tạo quá nhiều reply. Nếu nghiệp vụ cho phép, có thể gộp các cập nhật trạng thái trung gian và chỉ gửi trạng thái mới nhất.

Chỉ coalesce khi:

- Các cập nhật là snapshot trạng thái có thể thay thế nhau.
- Không bỏ mất sự kiện audit, quyết định hoặc hành động cần người nhận biết.
- Có quy tắc rõ ràng xác định sequence nào được thay thế.
- Message cuối vẫn cho biết khoảng thời gian hoặc số cập nhật đã gộp nếu điều đó quan trọng.

Không gộp các sự kiện như “đã phê duyệt”, “đã thu hồi”, “đã hoàn tiền” hoặc “đã đóng sự cố” nếu từng hành động cần được lưu dấu. Khi coalesce, ghi nhận các sequence bị gộp trong trạng thái nội bộ để không tạo khoảng trống khó giải thích.

## 15. Ví dụ mô hình và worker tuần tự trong Spring

Mô hình dữ liệu gửi có thể biểu diễn stream và từng cập nhật:

~~~java
public record NotificationUpdate(
    String streamKey,
    long sequence,
    String eventId,
    String text,
    String channelId
) {}

public record NotificationStreamState(
    String streamKey,
    long lastSentSequence,
    String rootTs,
    long leaseVersion
) {}
~~~

Worker xử lý từng stream theo thứ tự:

~~~java
public void processStream(String streamKey, String workerId) {
    StreamLease lease = streamRepository.claim(streamKey, workerId);
    if (lease == null) {
        return;
    }

    try {
        while (lease.isOwnedBy(workerId)) {
            long expected = streamRepository.lastSentSequence(streamKey) + 1;
            NotificationUpdate update =
                outboxRepository.findReady(streamKey, expected);

            if (update == null) {
                return; // Không có sequence kế tiếp; chờ lần poll sau.
            }

            SlackSendResult result = slackTransport.sendInOrder(
                update,
                streamRepository.rootTs(streamKey)
            );

            streamRepository.markSent(
                streamKey,
                expected,
                result.messageTs(),
                lease.version()
            );
        }
    } finally {
        streamRepository.releaseIfOwned(streamKey, workerId, lease.version());
    }
}
~~~

Đây là pseudocode thể hiện luồng điều khiển; repository cần thực hiện claim, cập nhật sequence và kiểm tra lease bằng transaction/compare-and-set nguyên tử. Không giữ transaction mở quanh **slackTransport.sendInOrder**. Nếu update là sequence đầu và chưa có **rootTs**, transport gửi message gốc, nhận timestamp rồi lưu nó trước khi vòng lặp lấy sequence kế tiếp.

Nếu gửi thất bại, transport ném exception đã phân loại. Worker phải lưu retry time hoặc trạng thái cần xử lý cho chính sequence đó rồi dừng stream. Không bắt lỗi rồi tiếp tục vòng lặp với sequence mới hơn.

## 16. Quan sát stream bị chậm hoặc mất thứ tự

Theo dõi metric theo stream và workspace, không chỉ đếm tổng số message:

| Metric | Ý nghĩa |
|---|---|
| **notification_stream_pending** | Số stream còn bản cập nhật chưa gửi |
| **notification_stream_oldest_age** | Tuổi của cập nhật cũ nhất chưa gửi |
| **notification_sequence_gap** | Có sequence bị thiếu so với sequence kế tiếp mong đợi |
| **notification_stream_blocked** | Stream đang bị chặn bởi retry hoặc lỗi cần xử lý |
| **notification_send_out_of_order** | Phát hiện attempt có sequence không đúng thứ tự |
| **notification_unknown_delivery** | Request timeout và chưa xác định Slack đã nhận hay chưa |
| **notification_stream_lease_expired** | Lease hết hạn khi stream còn đang xử lý |

Trong log có cấu trúc, ghi **stream_key** đã được làm sạch, event ID, sequence, attempt ID, worker ID, destination key và mã lỗi. Không ghi bot token, webhook URL hoặc nội dung nhạy cảm. Tránh dùng stream key có cardinality quá lớn làm metric label; dùng log/trace cho chi tiết từng stream và metric tổng hợp theo workspace/destination.

Một cảnh báo vận hành nên phát ra khi sequence gap tồn tại quá lâu, stream bị block vượt ngưỡng, lease liên tục hết hạn hoặc số request **UNKNOWN** tăng. Điều này giúp phát hiện thứ tự bị đình trệ trước khi người nhận phản ánh.

## 17. Kiểm thử thứ tự và tình huống cạnh tranh

Kiểm thử bằng database/broker test và mock Slack transport trước khi gửi thử trong workspace sandbox:

1. Hai cập nhật cùng stream được enqueue đồng thời nhận sequence khác nhau, không trùng.
2. Worker gửi sequence 1 trước sequence 2 dù sequence 2 đã sẵn sàng sớm hơn.
3. Sequence 2 không được gửi khi sequence 1 đang retry.
4. HTTP 429 ở sequence 1 giữ stream chờ theo **Retry-After**.
5. Lỗi vĩnh viễn ở sequence 1 chặn sequence sau cho tới khi có quyết định xử lý.
6. Một sequence bị thiếu làm stream dừng và phát hiện gap.
7. Event trùng event ID không tạo cập nhật thứ hai.
8. Worker chết sau khi claim; lease hết hạn cho phép worker khác tiếp tục.
9. Worker cũ không được cập nhật trạng thái sau khi lease version đã đổi.
10. Message gốc được gửi và **root_ts** lưu thành công trước reply đầu tiên.
11. Tất cả reply cùng stream dùng đúng **thread_ts** của message gốc.
12. Timeout sau khi Slack có thể đã nhận message tạo trạng thái **UNKNOWN** để đối soát.
13. Hai stream khác nhau vẫn được xử lý song song.
14. Event đến sai thứ tự không làm trạng thái cũ ghi đè trạng thái mới.
15. Coalesce chỉ áp dụng với loại cập nhật được chính sách cho phép.

Một bài test cạnh tranh hữu ích là cho hai worker cùng cố claim một stream. Chỉ một worker được phép gửi sequence kế tiếp. Sau đó làm worker đang giữ lease bị dừng, đợi lease hết hạn và xác nhận worker mới tiếp tục từ đúng sequence chưa hoàn tất.

## 18. Checklist giữ thứ tự cập nhật

- [ ] Đã xác định notification stream và khóa định danh của stream.
- [ ] Sequence phản ánh thứ tự nghiệp vụ, không chỉ dựa vào thời điểm nhận event.
- [ ] Sequence được cấp nguyên tử cùng outbox record.
- [ ] Có unique constraint cho stream key + sequence number và event ID.
- [ ] Worker chỉ claim sequence kế tiếp của stream.
- [ ] Một stream chỉ có một worker owner hợp lệ tại một thời điểm.
- [ ] Các stream độc lập vẫn có thể chạy song song.
- [ ] Không giữ transaction database trong lúc gọi Slack.
- [ ] Retry hoặc lỗi chưa xác định chặn các sequence mới hơn trong cùng stream.
- [ ] Có quy trình skip được ủy quyền và ghi audit nếu phải bỏ một sequence.
- [ ] Message gốc và root timestamp được lưu trước khi gửi reply.
- [ ] Mọi reply dùng timestamp gốc của cùng thread.
- [ ] Có lease/fencing để worker cũ không ghi đè trạng thái mới.
- [ ] Đã kiểm thử gap, retry, timeout, restart và hai worker cạnh tranh.

Giữ thứ tự cập nhật không có nghĩa là chỉ chạy một worker cho toàn hệ thống. Hãy cấp sequence theo từng notification stream, tuần tự hóa việc gửi trong stream đó và cho phép các stream độc lập chạy song song. Như vậy, người nhận thấy tiến trình của cùng một sự cố hoặc yêu cầu theo đúng thứ tự, trong khi hệ thống vẫn tận dụng được nhiều worker.
