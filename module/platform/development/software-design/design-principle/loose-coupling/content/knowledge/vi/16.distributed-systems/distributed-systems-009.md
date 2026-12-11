# Đánh giá nhất quán dữ liệu và giao dịch xuyên dịch vụ

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt tính nhất quán trong một cơ sở dữ liệu với tính nhất quán giữa nhiều dịch vụ.
- Nhận diện strong consistency, eventual consistency, read-your-writes, monotonic reads và causal consistency.
- Xác định dữ liệu và bất biến thuộc quyền sở hữu của dịch vụ nào.
- Đánh giá lựa chọn giữa giao dịch phân tán, Saga, transactional outbox và thao tác bù trừ.
- Thiết kế consumer idempotent, kiểm soát xung đột bằng version và xử lý retry an toàn.
- Kiểm thử timeout, duplicate, message đến trễ và tình huống một phần quy trình thất bại.

## 1. Vì sao nhất quán xuyên dịch vụ khó hơn transaction cục bộ?

Trong một dịch vụ sử dụng một cơ sở dữ liệu quan hệ, transaction có thể gom nhiều thao tác đọc và ghi thành một đơn vị commit hoặc rollback. Cơ sở dữ liệu chịu trách nhiệm thực thi các bảo đảm ACID trong phạm vi transaction mà nó hỗ trợ.

Khi một nghiệp vụ đi qua nhiều dịch vụ, mỗi dịch vụ thường sở hữu dữ liệu và transaction riêng. Ví dụ, quy trình đặt hàng có thể liên quan đến:

- Order Service tạo đơn hàng.
- Inventory Service giữ hoặc trừ tồn kho.
- Payment Service yêu cầu thanh toán.
- Shipping Service tạo yêu cầu giao hàng.

Không có transaction cục bộ nào tự động bao phủ tất cả các cơ sở dữ liệu đó. Một dịch vụ có thể commit thành công trong khi dịch vụ tiếp theo timeout hoặc từ chối yêu cầu. Mạng có thể mất kết nối sau khi thao tác đã được thực hiện, khiến caller không biết kết quả cuối cùng.

Do đó, nhất quán xuyên dịch vụ là bài toán về **quyền sở hữu dữ liệu, thời điểm quan sát trạng thái, phối hợp nhiều bước và phục hồi khi một phần quy trình thất bại**.

Thiết kế tốt cần trả lời:

1. Bất biến nghiệp vụ nào phải luôn đúng?
2. Dịch vụ nào có thẩm quyền quyết định và cập nhật từng dữ liệu?
3. Consumer có thể quan sát trạng thái tạm thời trong bao lâu?
4. Nếu một bước thất bại sau khi bước trước đã commit, hệ thống sẽ tiếp tục, bù trừ hay yêu cầu can thiệp?
5. Làm sao phân biệt một request mới với một lần retry của request cũ?

Không nên chọn công nghệ trước khi làm rõ các câu hỏi này. Cùng một quy trình có thể cần tính nhất quán mạnh cho một số bất biến, nhưng chấp nhận eventual consistency cho màn hình tổng hợp hoặc thông báo.

## 2. Phân biệt atomicity, consistency, isolation và durability

Các thuộc tính ACID thường được nhắc cùng nhau nhưng giải quyết những vấn đề khác nhau.

### 2.1. Atomicity

Atomicity bảo đảm nhóm thao tác thuộc cùng transaction được commit như một đơn vị hoặc rollback theo cơ chế của hệ thống lưu trữ. Nó không tự động mở rộng qua các dịch vụ có database độc lập.

Ví dụ, một transaction trong Order Service có thể tạo order và ghi outbox record cùng nhau. Transaction đó không thể tự rollback một khoản thanh toán đã được Payment Service chấp nhận.

### 2.2. Consistency

Consistency trong ACID nói đến việc transaction đưa dữ liệu từ một trạng thái hợp lệ sang trạng thái hợp lệ theo các ràng buộc được database và ứng dụng bảo vệ.

Ở cấp nghiệp vụ, một bất biến có thể liên quan đến nhiều dịch vụ. Ví dụ, “không giao hàng nếu đơn chưa được thanh toán hoặc chưa được chấp nhận theo chính sách tín dụng”. Bất biến này cần được diễn đạt thành quy tắc phối hợp; không thể giả định rằng mỗi database transaction riêng đã bảo vệ nó.

### 2.3. Isolation

Isolation mô tả mức độ các transaction đồng thời ảnh hưởng đến nhau trong phạm vi hệ thống lưu trữ. Nó không bảo đảm mọi dịch vụ nhìn thấy cùng một trạng thái tại cùng một thời điểm.

Một màn hình có thể đọc order đã xác nhận nhưng projection tồn kho vẫn chưa nhận event tương ứng. Đây có thể là trạng thái tạm thời hợp lệ nếu quy trình được thiết kế theo eventual consistency và giao diện thể hiện rõ tiến trình.

### 2.4. Durability

Durability bảo đảm dữ liệu đã commit được lưu bền theo các bảo đảm của hệ thống. Trong hệ phân tán, durability của một dịch vụ không có nghĩa các dịch vụ khác đã xử lý event hoặc cập nhật projection của chúng.

Một event đã được ghi vào outbox có thể bền vững trong database của producer nhưng chưa được broker giao. Cần cơ chế phát lại và theo dõi backlog để hoàn thành việc truyền thông tin.

## 3. Các mô hình nhất quán thường gặp

### 3.1. Strong consistency

Strong consistency thường được dùng để mô tả khả năng đọc thấy kết quả mới nhất theo một thứ tự nhất quán được hệ thống cam kết, chẳng hạn thao tác đọc sau khi ghi thành công nhìn thấy giá trị vừa ghi trong phạm vi nhất định.

Đây là lựa chọn quan trọng khi một quyết định không được phép dựa trên dữ liệu cũ. Ví dụ, việc xác nhận một lượt giữ chỗ cuối cùng cần tránh hai khách hàng cùng được cấp một tài nguyên độc quyền.

Để đạt được bảo đảm này, hệ thống có thể cần một nơi điều phối ghi, transaction có isolation phù hợp hoặc cơ chế compare-and-set. Cái giá có thể là độ trễ, khả năng phục vụ khi mạng bị phân vùng hoặc thông lượng.

Không nên dùng từ “strong” mà không nói rõ phạm vi: một bản ghi, một partition, một database, một aggregate hay nhiều dịch vụ.

### 3.2. Eventual consistency

Eventual consistency có nghĩa các bản sao hoặc projection có thể tạm thời khác nhau, nhưng nếu không có cập nhật mới và việc truyền/áp dụng thay đổi tiếp tục thành công, chúng sẽ hội tụ về trạng thái tương ứng.

Ví dụ, Order Service commit OrderConfirmed, sau đó phát event. Analytics Service nhận event và cập nhật bảng tổng hợp sau vài giây. Trong khoảng thời gian đó, trang phân tích có thể chưa hiển thị đơn mới.

Eventual consistency không có nghĩa “hệ thống sẽ tự sửa bất kể điều gì”. Việc hội tụ phụ thuộc vào message không bị mất vĩnh viễn, consumer có thể xử lý, retry hoặc replay hoạt động, và xung đột được giải quyết theo quy tắc rõ ràng.

Phù hợp với:

- Dashboard và báo cáo.
- Search index và read model.
- Thông báo bất đồng bộ.
- Các projection phục vụ truy vấn.
- Đồng bộ dữ liệu mà độ trễ nhỏ có thể chấp nhận.

Không phù hợp nếu consumer cần đưa ra quyết định tức thời dựa trên một bất biến mà projection có thể đang stale.

### 3.3. Read-your-writes

Read-your-writes bảo đảm người dùng hoặc phiên làm việc nhìn thấy thay đổi do chính họ vừa ghi, ngay cả khi các bản sao khác chưa hội tụ.

Ví dụ, sau khi người dùng cập nhật địa chỉ giao hàng, trang chi tiết đơn hàng nên hiển thị địa chỉ mới. Nếu trang đọc từ projection bất đồng bộ, có thể cần đọc từ nguồn ghi trong một khoảng thời gian hoặc mang version của thao tác để chờ projection bắt kịp.

### 3.4. Monotonic reads

Monotonic reads bảo đảm một client không quan sát trạng thái lùi về phiên bản cũ hơn sau khi đã thấy phiên bản mới hơn. Nếu lần đọc đầu thấy order version 8, lần đọc sau không nên trả version 6 trong cùng ngữ cảnh được bảo đảm.

Một cách thực hiện là mang version hoặc consistency token theo client và định tuyến đọc đến replica/projection đã đạt ít nhất version đó.

### 3.5. Causal consistency

Causal consistency giữ thứ tự quan hệ nhân quả giữa các thao tác. Nếu một hành động B được tạo ra do A, consumer không nên quan sát B mà thiếu ngữ cảnh A trong phạm vi bảo đảm của hệ thống.

Ví dụ, PaymentCaptured phát sinh sau OrderConfirmed. Một consumer hiển thị lịch sử giao dịch cần hiểu rằng việc thanh toán thuộc về một đơn đã được xác nhận. Có thể dùng aggregate version, correlation ID, causation ID hoặc ordering key để theo dõi quan hệ này.

### 3.6. Chọn bảo đảm theo use case

| Nhu cầu | Bảo đảm có thể cần | Ví dụ |
| --- | --- | --- |
| Không bán vượt số lượng có thể cấp | Kiểm soát nguyên tử hoặc concurrency tại nơi sở hữu tồn kho | Giữ chỗ mặt hàng cuối cùng. |
| Hiển thị trạng thái cập nhật do chính người dùng thực hiện | Read-your-writes | Vừa đổi địa chỉ thì thấy địa chỉ mới. |
| Báo cáo chấp nhận trễ vài giây | Eventual consistency | Tổng doanh thu trong dashboard. |
| Lịch sử không lùi phiên bản | Monotonic reads | Theo dõi trạng thái xử lý đơn. |
| Giữ thứ tự các thay đổi có quan hệ nhân quả | Causal/order guarantee phù hợp | Tạo đơn rồi mới ghi nhận thanh toán. |

Không phải toàn bộ hệ thống phải dùng cùng một mô hình. Hãy xác định bảo đảm theo từng dữ liệu và từng hành động.

## 4. Xác định quyền sở hữu dữ liệu trước khi phối hợp

Một dịch vụ nên là nơi có thẩm quyền đối với dữ liệu và quy tắc mà nó sở hữu. Dịch vụ khác có thể giữ bản sao phục vụ truy vấn, nhưng cần hiểu đó là projection hoặc cache, không phải nguồn ghi độc lập.

Ví dụ:

- Order Service sở hữu trạng thái vòng đời đơn hàng.
- Inventory Service sở hữu số lượng có thể cấp và các reservation.
- Payment Service sở hữu trạng thái giao dịch với nhà cung cấp thanh toán.
- Shipping Service sở hữu trạng thái vận chuyển.

Nếu nhiều dịch vụ cùng ghi trực tiếp một bảng hoặc cùng quyết định trạng thái cuối cùng của một khái niệm, ownership bị mờ. Khi đó, một thay đổi schema hoặc quy tắc có thể ảnh hưởng nhiều nơi.

### 4.1. Không dùng database chung như hợp đồng tích hợp mặc định

Cho nhiều dịch vụ đọc và ghi trực tiếp các bảng của nhau có vẻ đơn giản, nhưng tạo phụ thuộc vào schema, khóa ngoại, transaction và quy tắc cập nhật nội bộ. Một dịch vụ có thể vô tình bỏ qua invariant mà owner đang bảo vệ.

Ưu tiên API hoặc event contract do owner công bố. Nếu consumer cần truy vấn hiệu quả, owner có thể cung cấp read API hoặc một projection được công bố với cam kết rõ về freshness và schema.

### 4.2. Projection không phải nguồn sự thật

Consumer có thể xây dựng read model riêng từ event để tối ưu truy vấn. Projection có thể được tái tạo từ event log hoặc đồng bộ lại từ nguồn owner theo chính sách.

Khi projection bị stale hoặc lỗi, consumer cần biết cách đánh giá dữ liệu. Không nên dùng projection để quyết định một hành động nhạy cảm với invariant nếu độ trễ cập nhật chưa được kiểm soát.

## 5. Transaction cục bộ và giới hạn của nó

Mỗi dịch vụ thường nên bảo vệ bất biến nội bộ bằng transaction cục bộ. Ví dụ, Order Service có thể:

1. Kiểm tra điều kiện xác nhận đơn.
2. Chuyển trạng thái order từ PENDING sang CONFIRMED.
3. Ghi event OrderConfirmed vào outbox.
4. Commit cả thay đổi order và outbox record trong cùng transaction.

Điều này bảo đảm database của Order Service không rơi vào tình trạng order đã xác nhận nhưng event cần phát lại không có bản ghi bền vững, hoặc ngược lại, trong phạm vi transaction đó.

Tuy nhiên, transaction cục bộ không bảo đảm Inventory, Payment và Shipping đã hoàn thành. Đó là phần cần một quy trình xuyên dịch vụ với trạng thái và chính sách phục hồi riêng.

## 6. Two-phase commit và distributed transaction

Two-phase commit (2PC) là giao thức phối hợp transaction giữa nhiều participant có hỗ trợ cơ chế prepare/commit.

### 6.1. Hai giai đoạn

1. **Prepare:** coordinator yêu cầu các participant chuẩn bị commit và giữ các tài nguyên/khóa cần thiết. Mỗi participant trả lời có thể commit hay không.
2. **Commit hoặc abort:** nếu tất cả participant sẵn sàng, coordinator yêu cầu commit; nếu có participant từ chối, coordinator yêu cầu abort.

2PC có thể cung cấp tính nguyên tử cho một nhóm resource manager hỗ trợ giao thức và cùng tham gia transaction. Nó không phải giải pháp chung để gom tùy ý các HTTP API hoặc nhà cung cấp bên ngoài vào một transaction.

### 6.2. Đánh đổi

- Participant có thể giữ khóa và tài nguyên trong thời gian chờ coordinator.
- Coordinator hoặc mạng gặp sự cố có thể khiến transaction ở trạng thái chờ quyết định.
- Độ trễ và vận hành phức tạp tăng khi nhiều participant tham gia.
- Không phải mọi database, broker hoặc dịch vụ bên ngoài đều hỗ trợ 2PC.
- Tính khả dụng có thể bị ảnh hưởng khi một participant không thể tham gia.

2PC có thể phù hợp trong môi trường được kiểm soát, nơi các participant hỗ trợ giao thức và yêu cầu atomic commit thực sự cần thiết. Với các dịch vụ độc lập, API bên ngoài hoặc quy trình kéo dài, Saga thường phù hợp hơn.

### 6.3. Không nhầm 2PC với Saga

2PC cố gắng quyết định commit/abort cho một transaction phân tán. Saga gồm nhiều transaction cục bộ đã commit riêng, nối với nhau bằng các bước tiếp theo hoặc thao tác bù trừ. Saga không tạo ra một rollback nguyên tử toàn cục.

## 7. Saga: phối hợp nhiều transaction cục bộ

Saga là một chuỗi các bước nghiệp vụ. Mỗi bước thực hiện transaction trong dịch vụ sở hữu dữ liệu. Nếu một bước không thể tiếp tục, quy trình có thể chạy các hành động bù trừ để đưa hệ thống về một trạng thái nghiệp vụ chấp nhận được.

Ví dụ quy trình đặt hàng:

1. Order Service tạo đơn ở trạng thái PENDING.
2. Inventory Service giữ chỗ hàng.
3. Payment Service yêu cầu authorize hoặc capture khoản thanh toán theo chính sách.
4. Order Service chuyển đơn sang CONFIRMED.
5. Shipping Service tạo yêu cầu giao hàng.

Nếu bước thanh toán thất bại sau khi tồn kho đã được giữ, hệ thống có thể yêu cầu Inventory Service giải phóng reservation. Nếu tạo giao hàng thất bại sau khi thanh toán đã capture, quy trình có thể cần hủy shipment và hoàn tiền, tùy chính sách nghiệp vụ.

### 7.1. Choreography

Trong choreography, mỗi dịch vụ phản ứng với event của dịch vụ trước và phát event tiếp theo. Không có một coordinator trung tâm điều khiển mọi bước.

Ưu điểm:

- Các dịch vụ có thể độc lập và chỉ cần biết event contract mà chúng quan tâm.
- Phù hợp với luồng ngắn, ít nhánh và có quan hệ nhân quả rõ.
- Giảm phụ thuộc vào một workflow coordinator duy nhất.

Đánh đổi:

- Luồng nghiệp vụ có thể khó nhìn thấy khi logic phân tán qua nhiều subscriber.
- Vòng lặp event hoặc phụ thuộc vòng có thể khó phát hiện.
- Theo dõi tiến trình và xử lý lỗi cần correlation, trạng thái và quan sát tốt.
- Khi thêm nhánh hoặc thay thứ tự, tác động có thể lan đến nhiều consumer.

### 7.2. Orchestration

Trong orchestration, một orchestrator điều phối các bước bằng cách gửi command hoặc gọi capability của từng dịch vụ và theo dõi kết quả.

Ưu điểm:

- Luồng nghiệp vụ và các nhánh lỗi dễ đọc ở một nơi.
- Có thể quản lý timeout, retry, deadline và compensation tập trung.
- Phù hợp với quy trình dài, nhiều điều kiện hoặc cần trạng thái tiến trình rõ.

Đánh đổi:

- Orchestrator có thể trở thành nơi tập trung nhiều logic nghiệp vụ.
- Các dịch vụ phụ thuộc vào hợp đồng command/event của workflow.
- Cần thiết kế khả năng phục hồi và scale của chính orchestrator.

### 7.3. Chọn cách phối hợp

| Tiêu chí | Choreography | Orchestration |
| --- | --- | --- |
| Luồng đơn giản, ít nhánh | Thường phù hợp | Có thể là thêm một tầng không cần thiết. |
| Nhiều nhánh và điều kiện | Khó quan sát hơn khi phân tán | Dễ biểu diễn tiến trình hơn. |
| Quy trình kéo dài | Cần correlation và theo dõi trạng thái rõ | Thường thuận tiện để quản lý lifecycle. |
| Mức độ độc lập giữa dịch vụ | Consumer phản ứng theo event | Orchestrator cần biết capability của các bên. |
| Debug và audit tiến trình | Cần ghép trace/event | Có thể tập trung trạng thái workflow. |

Không có lựa chọn luôn tốt hơn. Hãy chọn theo số bước, số nhánh, khả năng quan sát, yêu cầu audit và ownership nghiệp vụ.

## 8. Compensation không phải rollback

Một thao tác bù trừ (compensation) là một hành động nghiệp vụ mới nhằm giảm hoặc đảo ngược tác động của bước đã commit trước đó. Nó không xóa lịch sử và không đảm bảo đưa mọi hệ thống trở về đúng byte trạng thái ban đầu.

Ví dụ:

- Hủy reservation tồn kho sau khi một bước tiếp theo thất bại.
- Gửi yêu cầu refund sau khi khoản thanh toán đã capture.
- Hủy shipment nếu hãng vận chuyển cho phép.
- Phát event thông báo đơn hàng bị hủy.

Refund không giống rollback của payment capture: nó có thể mất thời gian, phát sinh phí, bị từ chối hoặc cần xử lý thủ công. Một email đã gửi không thể “thu hồi” như một row database rollback. Vì vậy, compensation phải được thiết kế theo khả năng thực tế và chính sách nghiệp vụ.

### 8.1. Xác định compensation trước khi triển khai

Với mỗi bước đã commit, hãy xác định:

- Hành động bù trừ có tồn tại không?
- Có thể thực hiện bao nhiêu lần mà không gây tác dụng phụ trùng?
- Có giới hạn thời gian hoặc điều kiện nào khiến compensation không còn hợp lệ?
- Nếu compensation thất bại, quy trình sẽ retry, chuyển trạng thái cần can thiệp hay dùng hành động thay thế?
- Người dùng cần nhìn thấy trạng thái trung gian nào?

### 8.2. Không phải bước nào cũng bù trừ hoàn toàn được

Một số tác dụng phụ như gửi email, gửi SMS hoặc thông báo cho đối tác không thể thu hồi. Có thể gửi thông báo đính chính hoặc một event tiếp theo, nhưng đó là hành động mới.

Saga cần phân loại bước:

- Có thể bù trừ tự động.
- Có thể bù trừ một phần.
- Không thể bù trừ và cần một chính sách xử lý tiếp theo.

## 9. Transactional outbox: giữ thay đổi và event nhất quán trong một dịch vụ

Một lỗi phổ biến là cập nhật database thành công nhưng publish event thất bại, hoặc publish event thành công rồi transaction database rollback.

Transactional outbox giải quyết khoảng trống này bằng cách ghi thay đổi nghiệp vụ và một bản ghi message cần phát vào cùng transaction cục bộ.

~~~mermaid
flowchart TD
    A[Business command] --> B[Local database transaction]
    B --> C[Update business state]
    B --> D[Insert outbox record]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Consumer]
~~~

Một publisher nền đọc outbox và gửi message. Sau khi gửi, nó đánh dấu record đã được xử lý hoặc lưu checkpoint theo thiết kế.

### 9.1. Outbox giải quyết điều gì?

- Business state và ý định phát event được commit cùng nhau.
- Nếu process dừng sau commit nhưng trước publish, record vẫn còn để phát lại.
- Có thể retry việc gửi mà không mất dấu sự kiện cần phát.
- Producer không cần giữ transaction database mở trong lúc gọi mạng đến broker.

### 9.2. Outbox không tự bảo đảm exactly-once delivery

Publisher có thể gửi message thành công nhưng bị dừng trước khi đánh dấu outbox record đã gửi. Khi chạy lại, nó có thể gửi cùng message lần nữa.

Do đó, outbox thường tạo điều kiện cho at-least-once delivery. Consumer vẫn phải xử lý duplicate bằng event ID hoặc khóa idempotency. Đừng dựa vào một tuyên bố “exactly once” chung chung nếu chưa xác định phạm vi và bảo đảm thực tế của broker, producer và consumer.

## 10. Inbox và idempotency ở phía consumer

Consumer nhận message có thể gặp retry, redelivery hoặc cùng một event được phát nhiều lần. Một thao tác idempotent cho cùng một khóa nghiệp vụ sẽ có cùng kết quả quan sát được khi được thực hiện lặp lại.

### 10.1. Inbox pattern

Inbox lưu định danh message đã xử lý trong cùng transaction với thay đổi nghiệp vụ của consumer. Khi nhận lại cùng event ID, consumer nhận ra message đã được áp dụng và bỏ qua tác dụng phụ lặp.

~~~sql
BEGIN;

INSERT INTO processed_messages (consumer_name, event_id)
VALUES (:consumer_name, :event_id)
ON CONFLICT DO NOTHING;

-- Chỉ áp dụng thay đổi nếu INSERT vừa tạo được bản ghi.
-- Cập nhật projection hoặc trạng thái nghiệp vụ trong cùng transaction.

COMMIT;
~~~

Đoạn SQL là minh họa; cú pháp và cách kiểm tra số hàng được thêm phụ thuộc database. Điều quan trọng là việc ghi dấu đã xử lý và thay đổi nghiệp vụ phải có ranh giới transaction phù hợp.

### 10.2. Idempotency key cho command

Với một lệnh như CapturePayment, client hoặc orchestrator có thể gửi idempotency key ổn định cho cùng một ý định nghiệp vụ. Payment Service lưu kết quả theo key để retry không tạo thêm một lần capture.

Idempotency key cần được gắn với phạm vi và payload hợp lệ. Nếu cùng key được dùng lại với nội dung khác, dịch vụ nên từ chối hoặc xử lý theo hợp đồng rõ ràng.

### 10.3. Idempotency không phải “bỏ qua mọi request trùng”

Hai lệnh giống nội dung có thể là hai ý định hợp lệ khác nhau. Không nên deduplicate chỉ dựa vào việc hai payload giống nhau. Cần một định danh ổn định cho một ý định nghiệp vụ, chẳng hạn command ID hoặc event ID.

## 11. Kiểm soát xung đột bằng version và optimistic concurrency

Nhiều dịch vụ cập nhật cùng một tài nguyên logic có thể gây lost update hoặc xử lý dựa trên dữ liệu cũ. Nếu dữ liệu thuộc một owner, owner cần bảo vệ thay đổi bằng transaction, version hoặc compare-and-set.

Ví dụ, một inventory item có availableQuantity và version. Khi giữ chỗ, service chỉ cập nhật nếu version vẫn là giá trị đã đọc và số lượng còn đủ:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version
  AND available_quantity >= :quantity;
~~~

Nếu không có hàng nào được cập nhật, dữ liệu đã đổi hoặc số lượng không đủ. Service có thể đọc lại và đánh giá lại, hoặc trả kết quả xung đột theo hợp đồng.

Optimistic concurrency phù hợp khi xung đột tương đối ít và không muốn giữ khóa trong thời gian dài. Nếu xung đột thường xuyên, có thể cần partitioning, queue theo key, khóa ở owner hoặc một cơ chế khác.

Không nên để nhiều dịch vụ cùng cập nhật trực tiếp inventory row. Inventory Service phải là nơi quyết định reservation thành công hay thất bại.

## 12. Xử lý timeout và kết quả không xác định

Timeout không đồng nghĩa thao tác thất bại. Caller có thể hết thời gian chờ sau khi provider đã commit nhưng response chưa đến.

Ví dụ, Payment Service gửi yêu cầu capture đến cổng thanh toán. Cổng đã capture thành công nhưng response bị mất. Nếu Payment Service lập tức gửi một capture mới với idempotency key khác, khách hàng có thể bị tính phí hai lần.

Một quy trình an toàn cần:

1. Gửi command với idempotency key ổn định.
2. Khi timeout, đánh dấu kết quả là UNKNOWN hoặc PENDING_RECONCILIATION, không kết luận thất bại.
3. Truy vấn trạng thái theo key hoặc provider reference.
4. Retry với cùng key nếu hợp đồng provider cho phép.
5. Đối soát các giao dịch không xác định và phát event khi đã biết kết quả.

Tương tự, consumer nhận event có thể timeout khi xử lý. Cần biết liệu tác dụng phụ đã commit chưa trước khi retry. Inbox, idempotency key và trạng thái xử lý bền vững giúp giải quyết sự không chắc chắn.

## 13. Thiết kế trạng thái cho quy trình xuyên dịch vụ

Một workflow dài không nên chỉ có hai trạng thái “thành công” và “thất bại”. Có thể cần trạng thái trung gian để thể hiện điều gì đã hoàn thành và bước nào đang chờ.

Ví dụ:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> INVENTORY_RESERVED
    INVENTORY_RESERVED --> PAYMENT_PENDING
    PAYMENT_PENDING --> PAYMENT_CONFIRMED
    PAYMENT_PENDING --> COMPENSATING
    PAYMENT_CONFIRMED --> CONFIRMED
    COMPENSATING --> CANCELLED
    COMPENSATING --> MANUAL_REVIEW
    CONFIRMED --> [*]
    CANCELLED --> [*]
    MANUAL_REVIEW --> [*]
~~~

Tên trạng thái cần phản ánh sự thật đã được xác nhận. Ví dụ, PAYMENT_PENDING không có nghĩa đã thu tiền; PAYMENT_UNKNOWN có thể cần thiết khi không biết provider đã thực hiện hay chưa.

Lưu trạng thái workflow bền vững giúp:

- Tiếp tục sau khi process khởi động lại.
- Tránh thực hiện lại bước đã hoàn thành mà không có idempotency.
- Theo dõi deadline và timeout.
- Biết compensation nào đã chạy.
- Hỗ trợ vận hành và can thiệp thủ công.

Không nên lưu trạng thái workflow chỉ trong bộ nhớ của orchestrator nếu quy trình có thể kéo dài qua lần deploy hoặc sự cố process.

## 14. Chọn cách phối hợp theo mức nhất quán cần thiết

| Tình huống | Cách tiếp cận có thể phù hợp | Điều cần kiểm soát |
| --- | --- | --- |
| Nhiều thay đổi trong cùng một database | Local ACID transaction | Isolation, constraint và thời gian giữ transaction. |
| Nhiều resource manager hỗ trợ 2PC và cần atomic commit | Distributed transaction/2PC | Blocking, coordinator failure và khả năng participant hỗ trợ. |
| Quy trình nghiệp vụ qua nhiều dịch vụ, có bước bù trừ | Saga | State machine, compensation, timeout và retry. |
| Database commit và publish event cần nhất quán | Transactional outbox | Publisher retry và duplicate delivery. |
| Consumer cần tránh áp dụng event lặp | Inbox/idempotency | Ghi dấu và thay đổi nghiệp vụ trong cùng transaction. |
| Nhiều cập nhật cạnh tranh một bản ghi | Version/optimistic concurrency hoặc khóa tại owner | Conflict handling, retry và invariant. |
| Dashboard chấp nhận trễ | Eventual consistency/read model | Freshness, lag monitoring và replay. |

Có thể kết hợp nhiều cách. Ví dụ, mỗi bước của Saga dùng local transaction và outbox; consumer dùng inbox; một inventory owner dùng optimistic concurrency để bảo vệ số lượng.

## 15. Kịch bản thực tế: đặt hàng, giữ tồn kho và thanh toán

Giả sử khách hàng đặt một sản phẩm còn một đơn vị trong kho. Hai request có thể đến gần như đồng thời, và thanh toán diễn ra ở một provider bên ngoài.

### 15.1. Xác định bất biến

- Không được xác nhận hai đơn cùng giữ một đơn vị tồn kho cuối cùng.
- Không được ghi nhận thanh toán thành công nếu chưa có kết quả được xác nhận từ Payment Service/provider.
- Một lần retry không được tạo reservation hoặc capture trùng.
- Nếu quy trình không thể hoàn tất, trạng thái đơn hàng phải phản ánh rõ phần nào đã xảy ra và compensation nào còn cần thực hiện.

### 15.2. Phân công ownership

- Inventory Service quyết định reservation thành công hay không.
- Payment Service quyết định trạng thái thanh toán và quản lý idempotency với provider.
- Order Service sở hữu trạng thái tổng thể của order workflow.
- Shipping Service chỉ tạo shipment khi nhận được yêu cầu hợp lệ theo hợp đồng.

### 15.3. Một luồng xử lý có thể dùng Saga

1. Order Service tạo order PENDING và ghi command/workflow state.
2. Saga yêu cầu Inventory Service reserve theo orderId và idempotency key.
3. Nếu reservation bị từ chối, order chuyển sang trạng thái từ chối hoặc hết hàng.
4. Nếu reservation thành công, Saga yêu cầu Payment Service authorize/capture theo chính sách.
5. Nếu thanh toán thành công, Order Service chuyển đơn sang CONFIRMED và phát event qua outbox.
6. Nếu thanh toán thất bại chắc chắn, Saga yêu cầu Inventory Service release reservation.
7. Nếu thanh toán timeout và kết quả chưa rõ, Saga giữ trạng thái chờ đối soát, không vội release hoặc capture lại bằng key mới.
8. Sau khi kết quả được xác định, workflow tiếp tục hoặc bù trừ theo chính sách.

### 15.4. Xem xét trạng thái tạm thời

Trong lúc workflow chạy, người dùng có thể thấy “Đang xác nhận đơn hàng” hoặc “Đang xử lý thanh toán”. Đây là trạng thái trung gian có ý nghĩa. Không nên hiển thị “Đã thanh toán” chỉ vì command đã được gửi.

Dashboard analytics có thể cập nhật chậm hơn vài giây. Điều đó có thể chấp nhận nếu giao diện hoặc báo cáo không được dùng để quyết định tồn kho hoặc thu tiền.

### 15.5. Xử lý một phần thất bại

Nếu payment đã capture nhưng việc tạo shipment thất bại, không thể rollback capture bằng database transaction. Saga cần một chính sách: retry tạo shipment, chuyển sang xử lý thủ công hoặc yêu cầu refund. Chính sách phải tính đến việc refund có thể mất thời gian hoặc thất bại.

Kịch bản này minh họa vì sao nhất quán xuyên dịch vụ phải được thiết kế theo bất biến và hành động bù trừ, không chỉ bằng cách thêm một transaction bao quanh các HTTP call.

## 16. Quan sát và vận hành nhất quán phân tán

Một thiết kế có thể đúng trong điều kiện bình thường nhưng khó phục hồi nếu không có dữ liệu vận hành.

Theo dõi:

- **Workflow age:** một quy trình đã ở trạng thái pending bao lâu.
- **Event lag:** khoảng cách giữa thời điểm phát và thời điểm consumer xử lý.
- **Outbox backlog:** số lượng hoặc tuổi của message chưa phát.
- **Retry rate:** tỷ lệ command/message phải thử lại.
- **Duplicate rate:** số lần consumer nhận event đã xử lý.
- **Compensation rate:** tần suất phải bù trừ theo từng bước.
- **Unknown outcome count:** số thao tác có kết quả chưa xác định.
- **Projection freshness:** thời điểm dữ liệu read model được cập nhật gần nhất.
- **Manual intervention queue:** số workflow cần người vận hành xử lý.

Dùng correlation ID và causation ID để liên kết log, trace, command và event của cùng một workflow. Tránh đưa bí mật hoặc PII không cần thiết vào log và trace.

Đặt deadline và cảnh báo cho workflow bị kẹt. Retry vô hạn có thể tạo tải lớn hơn và che giấu lỗi vĩnh viễn. Cần backoff, giới hạn retry, dead-letter hoặc trạng thái chờ can thiệp theo chính sách.

## 17. Kiểm thử nhất quán và giao dịch xuyên dịch vụ

Unit test cho từng service là cần thiết nhưng không đủ để xác minh workflow nhiều bước.

### 17.1. Kiểm thử bất biến tại owner

Gửi nhiều request đồng thời để giữ cùng tài nguyên. Xác minh chỉ số lượng hợp lệ được reserve và mọi request còn lại nhận kết quả từ chối rõ ràng.

### 17.2. Kiểm thử duplicate và idempotency

Gửi lại cùng command hoặc event ID nhiều lần. Xác minh không tạo thêm payment capture, reservation hoặc shipment ngoài ý muốn.

### 17.3. Kiểm thử lỗi giữa các bước

Giả lập Inventory thành công nhưng Payment thất bại; Payment timeout sau khi provider đã xử lý; publisher dừng sau khi broker nhận message; consumer dừng sau commit nhưng trước acknowledgement. Xác minh workflow có thể tiếp tục hoặc đối soát mà không nhân đôi tác dụng phụ.

### 17.4. Kiểm thử compensation

Xác minh mỗi compensation:

- Được gọi đúng khi điều kiện thất bại xảy ra.
- Có idempotency khi retry.
- Không phá trạng thái đã tiến xa hơn trong workflow.
- Có trạng thái lỗi rõ nếu không thể hoàn thành.

### 17.5. Kiểm thử eventual consistency

Đo thời gian từ commit ở producer đến khi projection consumer cập nhật. Kiểm tra hệ thống có thể replay hoặc rebuild projection sau khi consumer ngừng hoạt động. Xác minh UI và API không tuyên bố freshness cao hơn bảo đảm thực tế.

### 17.6. Kiểm thử contract giữa dịch vụ

Kiểm tra command, event và API có cùng ngữ nghĩa về trạng thái, version, lỗi, retry và idempotency. Một schema hợp lệ về cú pháp vẫn có thể sai về semantics.

## 18. Những sai lầm thường gặp

**Giả định local transaction bảo vệ toàn bộ workflow.** Transaction chỉ bao phủ resource tham gia vào transaction đó. Các dịch vụ khác cần cơ chế phối hợp riêng.

**Dùng 2PC cho mọi HTTP call.** Các API thông thường không tham gia giao thức prepare/commit. 2PC có điều kiện hỗ trợ và đánh đổi vận hành cụ thể.

**Coi Saga là rollback toàn cục.** Compensation là hành động nghiệp vụ mới, có thể thất bại hoặc không đảo ngược hoàn toàn tác dụng phụ.

**Không lưu trạng thái workflow bền vững.** Process restart có thể làm mất tiến trình và khiến bước đã hoàn thành bị thực hiện lại.

**Retry command với idempotency key mới.** Một thao tác chưa rõ kết quả có thể bị thực hiện hai lần. Retry cùng ý định cần dùng cùng key.

**Coi timeout là thất bại chắc chắn.** Provider có thể đã commit. Cần trạng thái unknown và đối soát.

**Cho nhiều dịch vụ ghi cùng dữ liệu.** Ownership mờ làm khó bảo vệ invariant và tiến hóa schema. Để một owner quyết định ghi.

**Dùng projection stale cho quyết định cần nhất quán mạnh.** Read model phục vụ truy vấn không tự thay thế nguồn ghi có thẩm quyền.

**Tin rằng outbox tạo exactly-once delivery.** Publisher có thể gửi lặp. Consumer vẫn cần inbox hoặc idempotency.

**Không có chính sách cho compensation thất bại.** Workflow có thể bị kẹt vô thời hạn. Cần retry có giới hạn, trạng thái manual review và khả năng can thiệp.

## 19. Checklist review

- Các bất biến nghiệp vụ xuyên dịch vụ đã được viết rõ chưa?
- Mỗi dữ liệu có một owner chịu trách nhiệm quyết định và cập nhật chưa?
- Đã xác định nơi cần strong consistency và nơi có thể chấp nhận eventual consistency chưa?
- Consumer có cần read-your-writes, monotonic reads hoặc causal ordering không?
- Local transaction có bao phủ đúng dữ liệu và outbox record cần thiết không?
- 2PC có thực sự được các participant hỗ trợ và phù hợp với yêu cầu không?
- Saga có state machine bền vững và chính sách orchestration/choreography rõ không?
- Mỗi bước đã có timeout, retry, idempotency và compensation phù hợp chưa?
- Compensation có thể thất bại hoặc không đảo ngược hoàn toàn không?
- Timeout có được phân biệt với thất bại chắc chắn không?
- Outbox và inbox có xử lý duplicate và crash window không?
- Version hoặc concurrency control có bảo vệ cập nhật cạnh tranh không?
- Projection có công bố freshness và có thể replay/rebuild không?
- Log, trace và metric có đủ để theo dõi workflow mà không làm lộ dữ liệu nhạy cảm không?
- Integration test đã bao gồm lỗi giữa bước, duplicate, message trễ và restart chưa?

Nhất quán xuyên dịch vụ cần được thiết kế từ bất biến và quyền sở hữu dữ liệu. Transaction cục bộ bảo vệ từng bước; Saga phối hợp các bước đã commit; outbox/inbox và idempotency giúp truyền, xử lý message có thể lặp; version và concurrency control bảo vệ dữ liệu tại owner. Khi chấp nhận eventual consistency, hệ thống cần công bố trạng thái trung gian, theo dõi độ trễ và có đường phục hồi rõ ràng. Khi cần tính nguyên tử mạnh, phải xác minh các participant thực sự hỗ trợ distributed transaction và hiểu rõ chi phí của nó.
