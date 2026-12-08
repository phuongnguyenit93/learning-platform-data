# Đánh giá thay đổi về đồng thời, tính nguyên tử và đồng bộ hóa

Một chức năng đặt hàng kiểm tra kho còn đủ hàng, sau đó trừ số lượng, tạo đơn và phát thông báo. Khi chỉ có một request, luồng có vẻ đúng. Nhưng nếu hai khách hàng cùng mua sản phẩm cuối cùng, cả hai request có thể cùng đọc số lượng là 1 rồi cùng xác nhận đơn. Một thay đổi nhỏ như tách method, chuyển repository hoặc thêm bước gọi dịch vụ ngoài có thể làm khoảng thời gian giữa kiểm tra và ghi dữ liệu dài hơn, khiến lỗi chỉ xuất hiện khi có tải đồng thời.

Đây là rủi ro về **đồng thời (concurrency), tính nguyên tử (atomicity) và đồng bộ hóa (synchronization)**. Các khái niệm này liên quan nhưng không đồng nghĩa: đồng thời là nhiều thao tác tiến triển chồng lấn; tính nguyên tử xác định một nhóm thay đổi có được quan sát như một đơn vị hay không; đồng bộ hóa điều phối thứ tự hoặc quyền truy cập để bảo vệ invariant. Một transaction database không tự động bảo vệ side effect ở payment provider, và một mutex trong process không bảo vệ dữ liệu khi có nhiều instance ứng dụng.

Bài học thuộc chương **Rủi ro và đánh đổi** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Học phần giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; người học kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp. Trọng tâm bài này là **đánh giá invariant và ranh giới đồng bộ trước khi thay đổi cấu trúc hoặc luồng xử lý**, để không vô tình tạo race condition, lost update, trạng thái nửa chừng hoặc deadlock.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định invariant cần được bảo vệ khi nhiều request hoặc worker cùng thay đổi dữ liệu.
2. Phân biệt concurrency, atomicity, isolation và synchronization.
3. Nhận diện lost update, check-then-act race, write skew, duplicate execution và event ordering bug.
4. Chọn ranh giới transaction phù hợp với invariant và dữ liệu được cập nhật.
5. So sánh atomic SQL update, optimistic concurrency control và pessimistic locking.
6. Hiểu giới hạn của mutex trong process, transaction database và distributed lock.
7. Đánh giá retry, idempotency, outbox và compensation trong workflow nhiều hệ thống.
8. Thiết kế test race có kiểm soát, tránh dựa vào sleep hoặc may rủi của scheduler.
9. Đọc metrics/log để nhận diện contention, deadlock, retry storm và consistency issue.
10. Đánh giá trade-off về độ đúng, throughput, latency, độ phức tạp vận hành và khả năng bảo trì trước khi refactor.

## 2. Bốn khái niệm cần phân biệt

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Concurrency** | Nhiều thao tác có thể tiến triển chồng lấn không? | Hai request cùng mua một SKU |
| **Atomicity** | Một nhóm thay đổi có được commit hoặc rollback như một đơn vị không? | Trừ tồn kho và tạo reservation trong một transaction |
| **Isolation** | Một thao tác đồng thời nhìn thấy thay đổi của thao tác khác ở mức nào? | Hai transaction cùng đọc số lượng trước khi cập nhật |
| **Synchronization** | Cơ chế nào điều phối quyền truy cập hoặc thứ tự? | Row lock, version check, queue theo key |

### 2.1. Atomicity không đồng nghĩa với concurrency safety

Một transaction có thể atomic nhưng vẫn cho phép hai transaction cùng đọc một giá trị cũ và ghi đè nhau nếu isolation/locking không đủ bảo vệ invariant. Ngược lại, một thao tác SQL đơn lẻ có thể cập nhật một hàng an toàn theo điều kiện nhưng không bảo đảm nhiều bảng được cập nhật cùng nhau.

### 2.2. Synchronization không tự động tạo atomicity

Một mutex có thể buộc hai đoạn code trong cùng process chạy lần lượt, nhưng nếu thao tác đầu tiên ghi database rồi process crash trước khi ghi bảng thứ hai, dữ liệu vẫn ở trạng thái nửa chừng. Muốn có atomicity cho nhiều thay đổi database, cần transaction phù hợp.

### 2.3. Transaction không bao trùm mọi hệ thống

Transaction PostgreSQL không thể tự rollback một khoản tiền đã được payment provider authorize hoặc một email đã gửi. Workflow xuyên nhiều hệ thống cần idempotency, outbox, compensation hoặc saga tùy nghiệp vụ.

## 3. Bắt đầu từ invariant, không bắt đầu từ lock

Invariant là điều kiện phải luôn đúng đối với trạng thái nghiệp vụ. Trước khi chọn transaction hoặc lock, hãy viết rõ điều kiện cần giữ.

Ví dụ kho:

- available quantity không âm.
- Một reservation không giữ nhiều hơn số lượng còn có thể cấp.
- Một order chỉ được confirm khi reservation hợp lệ.
- Một request retry không được trừ kho hai lần.

Ví dụ thanh toán:

- Tổng số tiền đã refund không vượt số tiền đã capture.
- Một payment authorization không bị capture hai lần do retry.
- Một order không phát trạng thái confirmed trước khi điều kiện thanh toán được đáp ứng.

Ví dụ giới hạn sử dụng:

- Số lượt đổi voucher không vượt quota.
- Một mã idempotency chỉ gắn với một payload nghiệp vụ tương ứng.
- Một trạng thái terminal không quay về trạng thái trước nếu domain không cho phép.

### 3.1. Viết invariant có thể kiểm tra

Một câu như “kho phải nhất quán” quá chung. Viết cụ thể hơn:

1. Với mỗi SKU, available >= 0.
2. Tổng quantity của reservation active không vượt stock được phép cấp.
3. Khi reservation thành công, quantity đã được giữ trước khi order được xác nhận.
4. Khi reservation thất bại, không có order confirmed.

Invariant cụ thể giúp quyết định cần atomic update, constraint, transaction, lock hay workflow bù trừ.

### 3.2. Xác định owner của invariant

Nếu Inventory sở hữu số lượng khả dụng, Order không nên tự đọc bảng stock rồi cập nhật. Order gửi yêu cầu reserve qua contract; Inventory kiểm tra và bảo vệ invariant của nó. Ranh giới ownership cũng là ranh giới quyết định đồng bộ.

## 4. Tình huống xuyên suốt: hai khách cùng mua sản phẩm cuối

Giả sử SKU-RED có available = 1. Hai request A và B chạy gần như cùng lúc:

1. A đọc available = 1.
2. B đọc available = 1.
3. A kết luận còn hàng.
4. B kết luận còn hàng.
5. A trừ 1 và tạo order.
6. B trừ 1 và tạo order.

Nếu mỗi bước được thực hiện bằng query riêng mà không có cơ chế bảo vệ, hai order có thể cùng được xác nhận trong khi kho chỉ có một sản phẩm.

### 4.1. Minh họa race condition

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Inventory DB
    A->>DB: Read available = 1
    B->>DB: Read available = 1
    A->>A: Check available > 0
    B->>B: Check available > 0
    A->>DB: Decrement quantity
    B->>DB: Decrement quantity
    Note over A,B: Cả hai đã quyết định dựa trên cùng snapshot cũ
~~~

Lỗi không nằm ở phép trừ riêng lẻ. Lỗi nằm ở việc kiểm tra điều kiện và thay đổi trạng thái không được bảo vệ như một thao tác có ý nghĩa nghiệp vụ.

## 5. Lost update: cập nhật mới ghi đè cập nhật cũ

Một ví dụ khác là hai request cùng sửa số dư hoặc thông tin hồ sơ:

- Ban đầu balance = 100.
- Request A đọc 100 và muốn cộng 20.
- Request B đọc 100 và muốn trừ 10.
- A ghi 120.
- B ghi 90.

Kết quả cuối 90 làm mất cập nhật của A. Nếu nghiệp vụ cần cả hai thay đổi, số đúng phải là 110.

### 5.1. Cách đọc-sửa-ghi gây lost update

~~~ts
async function addBalance(
  accountId: string,
  delta: number,
  repository: AccountRepository
): Promise<void> {
  const account = await repository.find(accountId);
  if (!account) throw new Error("ACCOUNT_NOT_FOUND");

  account.balanceCents += delta;
  await repository.save(account);
}
~~~

Nếu find và save là hai thao tác riêng không có version check hoặc lock, hai request có thể ghi đè nhau.

### 5.2. Chọn phép cập nhật nguyên tử nếu nghiệp vụ cho phép

~~~sql
UPDATE account
SET balance_cents = balance_cents + :delta
WHERE account_id = :account_id;
~~~

Một câu lệnh cộng trực tiếp trong database tránh pattern đọc giá trị cũ ở application rồi ghi một giá trị tuyệt đối. Tuy nhiên, nếu cần kiểm tra giới hạn, currency hoặc ghi ledger cùng transaction, phải mở rộng thiết kế tương ứng.

### 5.3. Không phải mọi phép cộng đều là nghiệp vụ hợp lệ

Với tài khoản không được âm, điều kiện phải nằm cùng thao tác cập nhật:

~~~sql
UPDATE account
SET balance_cents = balance_cents - :amount
WHERE account_id = :account_id
  AND :amount > 0
  AND balance_cents >= :amount
RETURNING balance_cents;
~~~

Điều kiện amount > 0 bảo vệ ví dụ khỏi một đầu vào âm biến phép trừ thành cộng tiền. Trong hệ thống thực, validate amount và currency ở boundary, đồng thời dùng constraint phù hợp nếu invariant thuộc database. Nếu không có hàng được trả về, tài khoản không tồn tại, số dư không đủ hoặc amount không hợp lệ; caller cần phân biệt các trường hợp theo contract nếu nghiệp vụ yêu cầu. Không đọc số dư trước rồi mới trừ bằng hai câu lệnh không được bảo vệ.

## 6. Check-then-act: kiểm tra xong mới thực hiện

Check-then-act xảy ra khi code kiểm tra điều kiện, sau đó thực hiện hành động dựa trên kết quả nhưng trạng thái có thể thay đổi giữa hai bước.

Ví dụ:

~~~ts
if (await inventory.hasAvailable(sku, quantity)) {
  await inventory.decrease(sku, quantity);
}
~~~

Giữa hasAvailable và decrease, một request khác có thể lấy mất số lượng. Tách method không làm thao tác trở nên atomic; thậm chí thêm một network call có thể kéo dài cửa sổ race.

### 6.1. Đưa điều kiện vào câu lệnh thay đổi

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
RETURNING available, version;
~~~

Database đánh giá điều kiện và cập nhật hàng trong cùng statement. Nếu không có row trả về, không có reservation thành công. Với một SKU và một hàng, đây thường là cách đơn giản hơn việc tự dựng lock ở application.

### 6.2. Dùng constraint làm lớp bảo vệ cuối

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT inventory_available_nonnegative
CHECK (available >= 0);
~~~

Constraint ngăn trạng thái âm được commit ngay cả khi một đường ghi khác bỏ qua validation ở application. Constraint không thay thế nghiệp vụ reserve, nhưng là một lớp bảo vệ invariant quan trọng.

## 7. Atomicity: xác định thay đổi nào phải cùng commit

Một nghiệp vụ có thể thay đổi nhiều bản ghi:

- Trừ inventory available.
- Tạo reservation.
- Tạo order line hoặc order record.
- Ghi audit/outbox record.

Nếu các thay đổi này cùng thuộc một database và cần thành công/thất bại cùng nhau, transaction có thể bảo đảm atomicity.

### 7.1. Transaction minh họa

~~~sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;

-- Ứng dụng phải kiểm tra số hàng được cập nhật.
-- Nếu không cập nhật đúng một hàng, rollback.

INSERT INTO reservation (
  reservation_id,
  order_id,
  sku,
  quantity,
  status
) VALUES (
  :reservation_id,
  :order_id,
  :sku,
  :quantity,
  'active'
);

INSERT INTO orders (
  order_id,
  status
) VALUES (
  :order_id,
  'pending'
);

COMMIT;
~~~

Đoạn SQL là phác thảo transaction; code thực tế phải kiểm tra row count của UPDATE và rollback nếu không đủ hàng. Nếu một lệnh insert thất bại, transaction rollback các thay đổi trước đó trong cùng transaction.

### 7.2. Atomicity không tự bảo đảm business ordering

Transaction có thể commit tất cả thay đổi cùng lúc nhưng vẫn không bảo đảm một thao tác bên ngoài đã hoàn tất trước đó. Nếu workflow gọi payment provider trước transaction, kết quả authorize có thể tồn tại dù transaction thất bại. Cần compensation hoặc trạng thái workflow để xử lý.

### 7.3. Không giữ transaction mở qua network call dài

Gọi payment provider hoặc gửi email khi đang giữ row lock có thể kéo dài thời gian lock, tăng contention và deadlock. Thường nên:

1. Xác minh dữ liệu và tạo intent/command có idempotency.
2. Thực hiện thao tác ngoài transaction theo workflow có thể phục hồi.
3. Commit trạng thái phù hợp.
4. Dùng outbox/worker để giao event sau commit.

Thứ tự cụ thể phụ thuộc nghiệp vụ và khả năng compensation; không có một trình tự áp dụng cho mọi hệ thống.

## 8. Isolation level và các anomaly phổ biến

Isolation quyết định transaction đồng thời nhìn thấy dữ liệu của nhau như thế nào. Tên và guarantee chi tiết phụ thuộc database; cần đọc tài liệu của hệ quản trị đang dùng.

| Anomaly | Mô tả ngắn | Ví dụ |
| --- | --- | --- |
| Dirty read | Đọc dữ liệu chưa commit | Transaction B thấy số dư tạm thời của A |
| Non-repeatable read | Đọc cùng row hai lần, giá trị khác | Giá sản phẩm đổi giữa hai query |
| Phantom read | Cùng predicate query nhưng tập row thay đổi | Số reservation active thay đổi |
| Lost update | Ghi đè cập nhật của transaction khác | Hai request sửa cùng balance |
| Write skew | Các transaction sửa row khác nhau nhưng cùng phá invariant | Hai bác sĩ cùng tự tắt ca trực cuối cùng |

Không phải database nào cũng cho phép mọi anomaly ở mọi isolation level. Ví dụ một số hệ quản trị dùng MVCC và có cách xử lý riêng. Không suy diễn guarantee chỉ từ tên isolation; kiểm tra database, driver và transaction mode thực tế.

### 8.1. Write skew: mỗi transaction sửa row khác nhau

Giả sử cần luôn có ít nhất một bác sĩ trực. Hai bác sĩ A và B đều đang trực. Hai transaction đồng thời:

1. A kiểm tra thấy B vẫn trực, nên A có thể nghỉ.
2. B kiểm tra thấy A vẫn trực, nên B có thể nghỉ.
3. A cập nhật row của A thành off.
4. B cập nhật row của B thành off.

Hai transaction sửa hai row khác nhau nên một cơ chế chỉ khóa row được cập nhật có thể chưa đủ để bảo vệ invariant tổng thể. Cần một cơ chế khóa/constraint/serializable strategy bảo vệ predicate hoặc invariant toàn nhóm.

### 8.2. Serializable có chi phí

Serializable có thể phát hiện hoặc ngăn một số lịch thực thi không tương đương thứ tự tuần tự, nhưng có thể abort transaction để caller retry. Nó không có nghĩa “không bao giờ có lỗi concurrency”. Code phải xử lý serialization failure và retry an toàn.

## 9. Optimistic concurrency control

Optimistic locking phù hợp khi xung đột không thường xuyên và có thể phát hiện cập nhật dựa trên version cũ.

### 9.1. Version column

~~~sql
UPDATE orders
SET status = :new_status,
    version = version + 1
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

Nếu số row được cập nhật bằng 0, một request khác đã thay đổi version hoặc order không tồn tại. Caller cần đọc lại và quyết định có thể áp dụng command trên state mới hay phải trả conflict.

### 9.2. TypeScript contract

~~~ts
type OrderSnapshot = Readonly<{
  id: string;
  status: "pending" | "confirmed" | "cancelled";
  version: number;
}>;

interface OrderRepository {
  find(id: string): Promise<OrderSnapshot | null>;
  updateStatus(
    id: string,
    expectedVersion: number,
    status: OrderSnapshot["status"]
  ): Promise<"updated" | "conflict" | "not_found">;
}
~~~

### 9.3. Khi optimistic locking phù hợp

- Xung đột hiếm.
- Có thể báo conflict để người dùng hoặc caller quyết định.
- Operation có thể đọc lại và thử lại an toàn.
- Transaction ngắn.

### 9.4. Trade-off

- Request có thể phải retry khi conflict.
- Caller cần xử lý stale data.
- Nếu conflict thường xuyên, retry có thể làm tăng tải và latency.
- Version cần được cập nhật nhất quán qua mọi đường ghi.

## 10. Pessimistic locking

Pessimistic locking khóa tài nguyên trước khi thay đổi để transaction khác phải chờ hoặc thất bại tùy database.

~~~sql
BEGIN;

SELECT available
FROM inventory
WHERE sku = :sku
FOR UPDATE;

-- Kiểm tra available và cập nhật trong cùng transaction.
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;

COMMIT;
~~~

Row lock giúp hai transaction không đồng thời thực hiện phần critical section trên cùng row theo cách không được điều phối. Tuy nhiên, cần kiểm tra row count, xử lý row không tồn tại và giữ transaction ngắn.

### 10.1. Khi pessimistic locking phù hợp

- Xung đột thường xuyên.
- Critical section ngắn và rõ.
- Cần tuần tự hóa thao tác trên một tài nguyên.
- Chờ lock chấp nhận được so với retry conflict.

### 10.2. Chi phí

- Request chờ lâu khi contention cao.
- Lock giữ lâu có thể giảm throughput.
- Có nguy cơ deadlock nếu transaction khóa tài nguyên theo thứ tự khác nhau.
- Lock timeout cần được xử lý rõ.
- Một transaction bị treo có thể làm nhiều request xếp hàng.

## 11. Chọn atomic statement, optimistic hay pessimistic?

| Tình huống | Lựa chọn ban đầu có thể phù hợp | Điều cần xác minh |
| --- | --- | --- |
| Trừ tồn kho một SKU nếu đủ hàng | Atomic conditional UPDATE | Row count, constraint, transaction liên quan |
| Cập nhật một order ít xung đột | Optimistic version check | Conflict response và retry |
| Nhiều request tranh một quota nóng | Atomic counter hoặc lock phù hợp | Hot row, throughput, fairness |
| Cần đọc nhiều row rồi quyết định một invariant chung | Transaction với isolation/locking phù hợp | Predicate protection, write skew |
| Một quy trình gọi provider ngoài | Workflow + idempotency/compensation | Timeout ambiguity và recovery |
| Nhiều worker xử lý cùng message | Claim/lease + idempotency | Duplicate delivery, lease expiry |

Không chọn lock chỉ vì “an toàn hơn”. Chọn cơ chế đơn giản nhất có thể chứng minh invariant được giữ trong điều kiện concurrency dự kiến.

## 12. Deadlock và lock ordering

Deadlock xảy ra khi các transaction chờ nhau theo vòng:

- Transaction A khóa row 1, chờ row 2.
- Transaction B khóa row 2, chờ row 1.

Database có thể phát hiện và abort một transaction. Ứng dụng cần xử lý lỗi deadlock có thể retry theo chính sách giới hạn nếu transaction có thể chạy lại an toàn.

### 12.1. Quy tắc thứ tự khóa

Nếu nhiều transaction phải khóa nhiều tài nguyên, cố gắng lấy lock theo một thứ tự nhất quán, ví dụ sort SKU hoặc account ID trước khi khóa. Điều này giảm khả năng tạo vòng chờ nhưng không loại bỏ mọi deadlock.

### 12.2. Giữ critical section ngắn

Không gọi HTTP, gửi email hoặc chờ người dùng trong khi giữ database lock. Đọc/ghi phần cần thiết, commit sớm, rồi xử lý tác vụ ngoài transaction theo workflow.

### 12.3. Retry deadlock có giới hạn

Retry cần:

- Chỉ retry loại lỗi được xác định là transient.
- Có số lần tối đa và backoff.
- Dùng idempotency hoặc transaction boundary an toàn.
- Ghi metric số lần retry và số lần thất bại cuối.
- Tránh retry đồng loạt làm tăng tải khi database đang quá tải.

## 13. Idempotency và duplicate execution

Concurrency không chỉ là hai request cập nhật cùng một row. Một request có thể được gửi lại do timeout, worker có thể nhận cùng message nhiều lần, hoặc client nhấn nút hai lần.

### 13.1. Idempotency key

Một lệnh tạo reservation hoặc authorize payment nên có key ổn định đại diện cho ý định nghiệp vụ. Database có thể lưu key với unique constraint và kết quả tương ứng.

~~~sql
CREATE TABLE idempotency_record (
  idempotency_key TEXT PRIMARY KEY,
  request_hash TEXT NOT NULL,
  response_json JSONB,
  status TEXT NOT NULL
);
~~~

Khi request lặp:

- Cùng key và cùng payload: trả lại kết quả đã lưu hoặc trạng thái đang xử lý.
- Cùng key nhưng payload khác: từ chối theo contract.
- Key chưa tồn tại: tạo record và xử lý trong transaction phù hợp.

### 13.2. Idempotency không miễn phí

Phải xác định thời hạn lưu key, payload hash, quyền truy cập, trạng thái pending và cách phục hồi khi process crash. Nếu xóa key quá sớm, một retry muộn có thể thực hiện side effect lần nữa.

### 13.3. Idempotent consumer

Consumer event có thể ghi eventId vào inbox table với unique constraint cùng transaction với side effect nội bộ. Nếu nhận duplicate, nó nhận ra event đã xử lý. Side effect ra hệ thống khác vẫn cần idempotency ở boundary đó.

## 14. Event ordering và đồng bộ hóa bất đồng bộ

Message broker thường bảo đảm thứ tự trong một phạm vi cụ thể, chẳng hạn partition hoặc key, không nhất thiết theo toàn hệ thống. Nếu OrderConfirmed và OrderCancelled đến sai thứ tự, consumer có thể hiển thị trạng thái cũ.

### 14.1. Dùng aggregate version hoặc sequence

Event có thể mang:

~~~ts
type OrderEvent = Readonly<{
  eventId: string;
  orderId: string;
  aggregateVersion: number;
  type: "OrderConfirmed" | "OrderCancelled";
  occurredAt: string;
}>;
~~~

Consumer kiểm tra version và áp dụng theo contract. Event đến muộn có version thấp hơn state đã xử lý có thể bị bỏ qua hoặc đưa vào luồng reconciliation. Timestamp đơn thuần không luôn đủ vì clock có thể lệch.

### 14.2. Outbox bảo vệ ghi dữ liệu và ghi nhận event

Ghi domain state và outbox record trong cùng database transaction giúp tránh trạng thái “đã commit nhưng quên ghi nhận event”. Publisher giao event sau commit và có thể gửi lặp; consumer phải idempotent.

### 14.3. Chọn đồng bộ hay bất đồng bộ

- Đồng bộ phù hợp khi caller cần kết quả ngay và transaction/latency cho phép.
- Bất đồng bộ phù hợp khi có thể chấp nhận eventual consistency và cần tách thời gian xử lý.
- Không dùng event chỉ để tránh gọi method; event thêm retry, ordering, observability và vận hành.

## 15. Mutex trong process và distributed coordination

Một mutex trong memory chỉ điều phối các task chia sẻ cùng instance mutex trong một process. Nếu ứng dụng chạy nhiều container/VM, mỗi instance có mutex riêng.

### 15.1. Mutex local phù hợp khi

- State được chia sẻ trong một process.
- Tài nguyên không cần phối hợp giữa nhiều instance.
- Thời gian giữ lock ngắn.
- Lifecycle của process và state được kiểm soát.

### 15.2. Mutex local không bảo vệ database nhiều instance

Nếu hai pod cùng ghi một bảng inventory, mutex ở từng pod không ngăn pod A và pod B chạy cùng lúc. Cần cơ chế ở nơi sở hữu state như atomic database update, row lock, unique constraint hoặc distributed coordination có semantics rõ.

### 15.3. Distributed lock có trade-off riêng

Distributed lock có thể gặp lease expiry, network partition, clock assumptions và client cũ tiếp tục ghi sau khi lease hết. Với tài nguyên quan trọng, fencing token hoặc version check có thể cần để từ chối writer cũ. Không dùng distributed lock như một primitive thần kỳ mà không kiểm tra failure mode.

## 16. Async code và race condition trong một process

JavaScript chạy một đoạn synchronous code đến khi nhường quyền, nhưng nhiều async task có thể xen kẽ tại await. Vì vậy check-then-act qua nhiều await vẫn có thể race.

~~~ts
let available = 1;

async function reserveOne(): Promise<boolean> {
  const observed = available;
  await Promise.resolve();
  if (observed < 1) return false;
  available = observed - 1;
  return true;
}

const results = await Promise.all([reserveOne(), reserveOne()]);
// Cả hai có thể trả true dù available cuối cùng chỉ còn 0.
~~~

Hai lời gọi có thể cùng đọc observed = 1 trước khi một lời gọi ghi lại available. Cả hai cùng trả true dù chỉ có một đơn vị.

### 16.1. Giải pháp tùy ownership

- Nếu state chỉ thuộc một process, có thể dùng queue/mutex local hoặc biến thao tác thành synchronous critical section.
- Nếu state nằm trong database hoặc nhiều instance cùng truy cập, dùng atomic update/transaction ở database.
- Nếu workflow nhiều service, dùng reservation/lease/idempotency và compensation.

Đừng chọn mutex local nếu state canonical nằm trong database được nhiều instance truy cập.

## 17. Refactoring có thể làm thay đổi cửa sổ concurrency

Một thay đổi cấu trúc có thể vô tình thay đổi thời điểm đọc/ghi hoặc thời gian giữ lock:

- Tách một transaction thành hai repository call.
- Di chuyển network call vào trong transaction.
- Extract Method nhưng chuyển một query ra trước lock.
- Thay atomic UPDATE bằng read-modify-write ở application.
- Thêm event async nhưng bỏ ordering key.
- Thay một lệnh idempotent bằng nhiều side effect không có key.

### 17.1. Trước và sau phải giữ cùng invariant

Khi refactor:

1. Vẽ thứ tự đọc/ghi hiện tại.
2. Xác định critical section và transaction boundary.
3. Ghi side effect trước/sau từng điểm lỗi.
4. Viết test concurrency cho invariant.
5. Thay đổi một ranh giới tại một thời điểm.
6. So sánh behavior dưới concurrency trước/sau.

### 17.2. Tách method không tự động làm thao tác atomic

Extract Method có thể cải thiện readability nhưng không tạo transaction hoặc lock. Nếu method mới được gọi ở nơi khác, cần bảo đảm mọi caller vẫn đi qua cùng cơ chế bảo vệ invariant.

### 17.3. Di chuyển trách nhiệm phải đi cùng quyền đồng bộ

Move Method sang module sở hữu dữ liệu có thể làm invariant rõ hơn, nhưng cần xem transaction và caller. Nếu module mới không thể atomically cập nhật dữ liệu liên quan, có thể cần command/transaction contract hoặc workflow bù trừ.

## 18. Kiểm thử concurrency có kiểm soát

Test concurrency không nên dựa vào sleep hoặc hy vọng scheduler tạo đúng race. Hãy tạo một điểm đồng bộ để cả hai worker cùng tới trước khi tiếp tục.

### 18.1. Barrier đơn giản cho test async

~~~ts
class Barrier {
  private waiting = 0;
  private release!: () => void;
  private readonly gate = new Promise<void>(resolve => {
    this.release = resolve;
  });

  constructor(private readonly parties: number) {}

  async wait(): Promise<void> {
    this.waiting += 1;
    if (this.waiting === this.parties) this.release();
    await this.gate;
  }
}
~~~

Test có thể cho hai operation cùng đọc snapshot, chờ barrier rồi cùng ghi. Với test database thật, dùng hook/barrier ở tầng test để đồng bộ hai connection tại điểm đã xác định.

### 18.2. Điều gì cần assert?

- Tổng reservation không vượt stock.
- Chỉ một request nhận thành công nếu chỉ còn một item.
- Không có available âm.
- Conflict được trả về đúng contract.
- Retry không tạo reservation/payment trùng.
- Một transaction rollback không để lại outbox record.

### 18.3. Integration test cần database thật

Fake repository không mô phỏng đầy đủ lock, isolation, unique constraint hoặc serialization failure. Dùng database test tương thích production để xác minh behavior của query và transaction. Giữ test deterministic bằng barrier, timeout và cleanup.

### 18.4. Không dùng sleep để chứng minh race

Sleep 100 ms có thể chạy khác trên CI, máy dev và khi tải cao. Dùng latch, barrier, controlled promise hoặc database lock hook để điều phối thứ tự. Timeout chỉ là giới hạn để test không treo, không phải cơ chế tạo race.

## 19. Test optimistic conflict và retry

Một repository fake có thể mô phỏng version conflict để kiểm tra caller:

~~~ts
async function confirmWithRetry(
  repository: OrderRepository,
  orderId: string,
  maxAttempts: number
): Promise<void> {
  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    const order = await repository.find(orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");
    if (order.status !== "pending") {
      throw new Error("ORDER_NOT_PENDING");
    }

    const result = await repository.updateStatus(
      orderId,
      order.version,
      "confirmed"
    );
    if (result === "updated") return;
    if (result === "not_found") throw new Error("ORDER_NOT_FOUND");
  }

  throw new Error("ORDER_CONCURRENCY_CONFLICT");
}
~~~

Retry loop phải có giới hạn. Trong thực tế, caller cần backoff/jitter nếu contention cao, phân biệt conflict với lỗi khác và bảo đảm side effect ngoài database chưa được thực hiện trước khi version update thành công.

## 20. Quan sát hệ thống khi concurrency tăng

| Chỉ số/bằng chứng | Có thể chỉ ra | Cần xem thêm |
| --- | --- | --- |
| Lock wait duration | Contention trên row/table | Query giữ lock, transaction duration |
| Deadlock count | Lock ordering hoặc transaction overlap | Deadlock graph và resource order |
| Optimistic conflict rate | Nhiều writer cập nhật cùng version | Có nên retry, serialize hoặc đổi data partition |
| Serialization failure rate | Isolation strategy abort transaction | Retry safety và transaction size |
| Inventory invariant violation | Race hoặc đường ghi bypass owner | Atomic update, constraint, data repair |
| Duplicate idempotency key/payload mismatch | Retry/client behavior không nhất quán | Request hash, retention và caller |
| Outbox lag | Publisher/consumer chậm | Broker availability, batch size, retry |
| Event duplicate/out-of-order | Delivery semantics và consumer handling | eventId, aggregateVersion, partition key |
| Transaction duration | Critical section dài | Network call/CPU work trong transaction |
| Retry rate và retry depth | Conflict/transient failure hoặc retry storm | Backoff, cap, idempotency |

Không có một ngưỡng lock wait hoặc conflict rate phù hợp cho mọi hệ thống. So sánh theo baseline, latency objective, tải thực tế và hậu quả nghiệp vụ.

## 21. Trade-off khi chọn cơ chế đồng bộ

| Cơ chế | Ưu điểm | Chi phí/rủi ro | Phù hợp khi |
| --- | --- | --- | --- |
| Atomic conditional update | Ít round trip, bảo vệ một điều kiện cùng một hàng | Logic nhiều bước có thể khó biểu đạt | Một invariant gọn trong database |
| Database transaction | Atomicity cho nhiều thay đổi trong cùng DB | Lock, contention, transaction failure | Các thay đổi phải cùng commit |
| Optimistic version | Không giữ lock lâu khi ít conflict | Conflict/retry và stale state | Xung đột thấp, caller xử lý được |
| Pessimistic row lock | Tuần tự hóa critical section | Wait, deadlock, giảm throughput | Xung đột cao, critical section ngắn |
| Queue theo key | Tuần tự hóa xử lý theo aggregate/key | Throughput theo key, lag và vận hành broker | Workload bất đồng bộ, có thể xếp hàng |
| Mutex local | Đơn giản trong một process | Không bảo vệ multi-instance hoặc DB ngoài process | State local và lifecycle rõ |
| Distributed lock | Phối hợp nhiều instance | Lease/partition/fencing phức tạp | Có lý do rõ và failure semantics được thiết kế |
| Saga/compensation | Quản lý workflow nhiều hệ thống | Trạng thái trung gian, recovery phức tạp | Không có transaction phân tán chung |

### 21.1. Tối ưu throughput có thể làm tăng độ phức tạp

Sharding counter hoặc chia inventory theo bucket có thể giảm hot row nhưng tăng complexity khi tổng hợp và đảm bảo invariant. Chỉ áp dụng khi metrics cho thấy bottleneck thật và có thể định nghĩa chính xác semantics.

### 21.2. Strong consistency có chi phí

Đợi mọi consumer cập nhật trước khi trả response có thể tăng latency và giảm availability. Nếu nghiệp vụ cho phép eventual consistency, event-driven projection có thể phù hợp. Nhưng cần xác định rõ trạng thái tạm thời, khả năng stale read và cách reconciliation.

### 21.3. Không tối ưu lock trước khi hiểu invariant

Giảm thời gian lock bằng cách chuyển kiểm tra ra ngoài transaction có thể tạo race. Tối ưu phải giữ invariant và đo trên workload đại diện.

## 22. Liên hệ với code smell và trách nhiệm

| Code smell | Rủi ro concurrency có thể bị che | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| **Long Method** | Đọc/ghi/side effect đan xen, khó xác định critical section | Những bước nào phải atomic? |
| **Large Class** | Nhiều đường ghi cùng state, nhiều policy đồng bộ khác nhau | Ai sở hữu invariant và lock? |
| **Duplicate Code** | Các caller dùng transaction/locking khác nhau cho cùng quy tắc | Có nhiều bản sao bảo vệ cùng invariant không? |
| **Feature Envy** | Module đọc state rồi tự kiểm tra trước khi ghi | Owner có thể cung cấp atomic command không? |
| **Shotgun Surgery** | Một thay đổi lock/version phải cập nhật nhiều caller | Có contract đồng bộ tập trung không? |
| **Data Class** | Caller sửa collection/state mà không qua invariant | Encapsulate state hoặc atomic command? |
| **Inappropriate Intimacy** | Consumer biết chi tiết transaction/state nội bộ | Ranh giới module có bảo vệ ownership? |

Một method dài không tự động gây race. Một class lớn không tự động cần lock. Smell chỉ giúp đặt câu hỏi về nơi đặt invariant, nơi sở hữu state và cách các thao tác phối hợp.

## 23. Quy trình đánh giá một thay đổi có concurrency risk

1. **Xác định state canonical:** dữ liệu nào là nguồn sự thật và module nào sở hữu?
2. **Viết invariant:** điều kiện nào phải luôn đúng khi có nhiều request/worker?
3. **Vẽ thao tác đọc/ghi:** ghi rõ thứ tự query, await, commit và side effect.
4. **Đánh dấu critical section:** phần nào phải được bảo vệ cùng nhau?
5. **Xác định phạm vi atomicity:** một statement, một transaction hay workflow nhiều hệ thống?
6. **Liệt kê failure mode:** timeout, conflict, deadlock, duplicate, out-of-order, crash.
7. **Chọn cơ chế tối thiểu:** conditional update, constraint, version, lock, queue hoặc compensation.
8. **Kiểm tra retry/idempotency:** caller có thể lặp request không và side effect có bị nhân đôi?
9. **Viết test có kiểm soát:** barrier/latch, hai connection thật, cleanup và assertions về invariant.
10. **Đo sau thay đổi:** lock wait, conflict, retry, transaction duration, event lag và lỗi nghiệp vụ.
11. **Đánh giá trade-off:** latency, throughput, consistency, vận hành và độ phức tạp.
12. **Cập nhật contract:** caller biết cách xử lý conflict, pending state và retry như thế nào?

## 24. Bài tập tình huống và gợi ý lời giải

### Bài 1. Hai request mua sản phẩm cuối

available = 1. Hai request cùng đọc giá trị 1 rồi cùng tạo reservation.

**Gợi ý:** Đây là check-then-act race. Đưa điều kiện available >= quantity vào atomic conditional UPDATE hoặc dùng row lock trong transaction. Kiểm tra row count và constraint available không âm; test bằng hai connection đồng thời.

### Bài 2. Hai request cộng/trừ số dư

Balance ban đầu 100. Một request cộng 20, request khác trừ 10; kết quả cuối là 90.

**Gợi ý:** Có thể là lost update do read-modify-write. Dùng atomic increment/decrement có điều kiện hoặc optimistic version. Nếu có ledger và balance projection, cập nhật theo transaction/invariant tương ứng.

### Bài 3. Hai bác sĩ cùng tắt ca trực

Mỗi transaction kiểm tra còn người trực khác rồi cập nhật row của mình. Cuối cùng không còn ai trực.

**Gợi ý:** Đây có thể là write skew vì hai transaction sửa row khác nhau nhưng vi phạm invariant chung. Bảo vệ predicate bằng serializable/locking strategy hoặc mô hình hóa invariant bằng một row/constraint phù hợp.

### Bài 4. Retry payment sau timeout

Provider đã authorize nhưng response timeout. Client retry với key mới và tạo authorization thứ hai.

**Gợi ý:** Key phải ổn định cho cùng ý định nghiệp vụ. Truy vấn trạng thái hoặc retry cùng key; nếu kết quả chưa rõ, đánh dấu pending/reconciliation thay vì giả định thao tác chưa xảy ra.

### Bài 5. Mutex local nhưng vẫn oversell

Ứng dụng chạy ba pod, mỗi pod có mutex riêng quanh inventory update.

**Gợi ý:** Mutex chỉ điều phối trong một process. Bảo vệ invariant ở database bằng atomic update/transaction/constraint hoặc cơ chế phân tán có fencing và semantics rõ.

### Bài 6. Deadlock khi chuyển tiền

Transaction A khóa account A rồi B; transaction B khóa B rồi A.

**Gợi ý:** Khóa theo thứ tự account ID nhất quán, giữ transaction ngắn, xử lý deadlock retry có giới hạn và idempotency. Vẫn cần theo dõi deadlock graph.

### Bài 7. Event đến sai thứ tự

Consumer nhận OrderCancelled trước OrderConfirmed do retry hoặc partitioning khác nhau.

**Gợi ý:** Dùng aggregateVersion/sequence và policy chuyển trạng thái; partition theo aggregate key nếu broker hỗ trợ ordering trong partition. Event cũ cần bỏ qua hoặc reconciliation theo contract.

### Bài 8. Refactor tách transaction

Trước đây trừ kho và tạo reservation trong một transaction. Sau refactor, hai repository method tự mở transaction riêng.

**Gợi ý:** Atomicity đã thay đổi. Xác định invariant và transaction owner; khôi phục một transaction chung hoặc thiết kế workflow/compensation rõ nếu boundary phải tách. Test lỗi giữa hai bước.

### Bài 9. Test race dùng sleep

Test chạy hai promise rồi sleep 100 ms, sau đó assert chỉ một reservation thành công. CI đôi khi fail.

**Gợi ý:** Sleep không điều khiển được interleaving. Dùng barrier/latch hoặc hook test ở database để đồng bộ hai worker tại điểm đọc/ghi; dùng timeout chỉ để tránh treo.

### Bài 10. Optimistic conflict tăng cao

Version conflict tăng từ 1% lên 35% sau khi thêm nhiều worker cập nhật cùng một aggregate.

**Gợi ý:** Kiểm tra contention và pattern retry. Có thể partition queue theo aggregate key, serialize một số command hoặc dùng lock ngắn; không tăng số lần retry vô hạn. Đo latency và throughput sau thay đổi.

## 25. Checklist review concurrency và atomicity

Trước khi merge một thay đổi liên quan state hoặc side effect, hãy hỏi:

1. Invariant nào phải giữ khi có request/worker đồng thời?
2. Module nào sở hữu state và có quyền thay đổi?
3. Có check-then-act hoặc read-modify-write qua nhiều await/query không?
4. Những thay đổi nào phải cùng commit trong một transaction?
5. Transaction có bao trùm network call hoặc giữ lock quá lâu không?
6. Atomic statement/constraint có thể bảo vệ invariant đơn giản hơn không?
7. Optimistic version hay pessimistic lock phù hợp với mức contention?
8. Có nguy cơ write skew, lost update hoặc deadlock không?
9. Retry có idempotency key và giới hạn/backoff không?
10. Timeout có thể xảy ra sau khi side effect đã thành công không?
11. Event có ordering/version và consumer idempotency không?
12. Mutex có phạm vi process hay thực sự bảo vệ mọi instance?
13. Test có mô phỏng concurrency bằng barrier hoặc nhiều DB connection không?
14. Metrics nào chứng minh cơ chế mới hoạt động và không tạo bottleneck?

## 26. Tổng kết

Đánh giá thay đổi về concurrency bắt đầu từ **invariant và ownership**. Sau đó xác định thao tác đọc/ghi, phạm vi atomicity và failure mode. Một atomic conditional update có thể giải quyết việc trừ một SKU; transaction bảo vệ nhiều thay đổi trong cùng database; optimistic version phù hợp khi xung đột hiếm; pessimistic lock hữu ích khi cần tuần tự hóa critical section; workflow nhiều hệ thống cần idempotency, outbox hoặc compensation.

Không có một cơ chế đồng bộ tối ưu cho mọi tình huống. Lock mạnh hơn có thể giảm race nhưng tăng contention; retry tăng khả năng phục hồi nhưng có thể nhân side effect; event tách thời gian xử lý nhưng đưa vào eventual consistency và ordering; distributed lock phối hợp nhiều instance nhưng thêm failure mode. Hãy chọn cơ chế nhỏ nhất có thể chứng minh invariant, kiểm tra bằng test concurrency có điều khiển và đo trên tải thực tế.

Một refactor an toàn phải giữ rõ **ai sở hữu state, bước nào phải atomic, khi nào được retry và cách phục hồi khi một phần workflow đã xảy ra**. Nếu thay đổi cấu trúc làm mất những guarantee này, code có thể đẹp hơn nhưng hệ thống trở nên kém đúng và khó vận hành hơn.
