# Đánh giá rủi ro đồng thời khi nhiều luồng cùng truy cập trạng thái

Một cửa hàng chỉ còn **một sản phẩm** trong kho. Hai khách hàng bấm đặt hàng gần như cùng lúc. Cả hai yêu cầu đều đọc số tồn kho là **1**, đều kiểm tra “còn hàng”, đều giảm số lượng xuống **0** rồi ghi kết quả. Hệ thống đã chấp nhận **hai lượt giữ hàng**, mặc dù thực tế chỉ có một sản phẩm. Không có phép tính riêng lẻ nào sai; lỗi đến từ **thời điểm các thao tác xen kẽ nhau** trên trạng thái dùng chung.

Đây là một rủi ro điển hình khi **Mutable Data (dữ liệu khả biến)** được truy cập đồng thời. Dữ liệu có thể thay đổi không tự động là code smell; nhiều hệ thống cần cập nhật đơn hàng, tồn kho, số dư, bộ đếm và trạng thái công việc. Vấn đề xuất hiện khi **nhiều luồng thực thi cùng quan sát hoặc ghi một trạng thái**, trong khi quy tắc nhất quán lại dựa vào giả định rằng các bước kiểm tra và cập nhật sẽ diễn ra liền mạch.

Trong chương **Dữ liệu khả biến**, bài này tập trung vào cách nhận diện **race condition**, **lost update**, **check-then-act**, trạng thái cũ và các rủi ro tương tự; phân biệt concurrency trong tác vụ bất đồng bộ với song song nhiều thread/process; từ đó đánh giá **nguồn sự thật**, **bất biến**, **ranh giới nguyên tử**, **transaction** và kỹ thuật refactoring thích hợp. Mục tiêu là bảo vệ hành vi bằng test và bằng chứng vận hành, không thay máy móc mọi dữ liệu khả biến bằng một kiểu bất biến hoặc thêm mutex ở khắp nơi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đồng thời (concurrency)**, **song song (parallelism)**, **trạng thái dùng chung** và **điều kiện tranh chấp (race condition)**.
2. Giải thích vì sao **JavaScript chạy một event loop** vẫn có thể gặp race condition khi có các lời gọi bất đồng bộ xen kẽ.
3. Nhận diện **lost update**, **check-then-act/TOCTOU**, **đọc trạng thái cũ**, **ghi một phần** và **xử lý thông điệp trùng** trong một quy trình nghiệp vụ.
4. Xác định bất biến cần giữ, nơi sở hữu trạng thái và **đơn vị thao tác phải có tính nguyên tử**.
5. So sánh **atomic database update**, **transaction**, **optimistic concurrency/version**, **lock**, **kiến trúc không chia sẻ trạng thái** và **idempotency**.
6. Thiết kế test ép lịch thực thi để tái hiện lỗi, integration test cho kho lưu trữ thật và phép đo hỗ trợ đánh giá mức rủi ro.
7. Liên hệ Mutable Data với **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery** để chọn refactoring theo ngữ cảnh.

## 2. Hiểu đúng đồng thời, song song và trạng thái khả biến

### 2.1. Đồng thời không đòi hai CPU thực thi cùng một lệnh

**Concurrency** là tình huống nhiều công việc cùng đang tiến triển, có thể xen kẽ các bước. **Parallelism** là các công việc thực sự chạy cùng lúc trên các tài nguyên xử lý khác nhau. Một chương trình có thể đồng thời mà không song song: tác vụ A chạy một đoạn, chờ I/O, tác vụ B chạy, rồi A tiếp tục.

Điều kiện gây rủi ro là:

- Có một **trạng thái dùng chung** hoặc nguồn dữ liệu chung.
- Có ít nhất hai hoạt động có thể **đọc hoặc thay đổi** trạng thái đó trong khoảng thời gian chồng lấn.
- Kết quả của một hoạt động phụ thuộc vào **thứ tự xen kẽ** các bước.
- Hệ thống chưa có cơ chế bảo đảm tính nhất quán mà nghiệp vụ yêu cầu.

Ví dụ: hai HTTP request cùng truy cập một bản ghi database, hai worker cùng xử lý một sự kiện, một job nền đọc cache trong khi request cập nhật nó, hoặc nhiều thread cùng ghi vùng nhớ được chia sẻ.

### 2.2. JavaScript có thể gặp race condition dù chạy một event loop

Trong một tiến trình Node.js thông thường, các đoạn JavaScript đồng bộ của cùng một event loop không thực thi đồng thời từng câu lệnh. Nhưng khi một hàm **await** thao tác I/O, tác vụ khác có thể tiếp tục và thay đổi cùng trạng thái trước khi hàm đầu quay lại:

~~~ts
let availableSeats = 1;

async function reserveSeat(): Promise<boolean> {
  if (availableSeats < 1) return false;

  await Promise.resolve(); // Tạm nhường cho microtask khác.
  availableSeats -= 1;
  return true;
}

const results = await Promise.all([reserveSeat(), reserveSeat()]);
console.log(results);       // [true, true]
console.log(availableSeats); // -1
~~~

Cả hai lời gọi đều kiểm tra **availableSeats = 1** trước điểm **await**. Sau đó cả hai giảm số lượng. Kết quả vi phạm quy tắc **số ghế không âm**. Đoạn này nhằm minh họa **xen kẽ bất đồng bộ trong một event loop**, không khẳng định hai câu lệnh giảm đã chạy đồng thời trên hai CPU.

Khi ứng dụng có nhiều process/container, các process không mặc nhiên chia sẻ biến JavaScript trong bộ nhớ; nhưng chúng có thể cùng đọc và ghi **database, Redis, file, hàng đợi hoặc dịch vụ ngoài**. Khi dùng **Worker Threads** và bộ nhớ chia sẻ như **SharedArrayBuffer**, còn có nguy cơ tranh chấp ở mức bộ nhớ, cần công cụ đồng bộ thích hợp như **Atomics** hoặc giao thức truyền thông điệp. Hai dạng này phải được đánh giá theo môi trường thật.

### 2.3. Race condition khác data race

**Race condition** là lỗi hoặc hành vi phụ thuộc thứ tự/thời điểm các thao tác. **Data race** là khái niệm chặt hơn trong các mô hình bộ nhớ đa luồng: nhiều truy cập xung đột vào cùng vùng nhớ mà không đồng bộ đúng. Một luồng JavaScript bất đồng bộ có thể gây **race condition logic** qua các lời gọi **await** dù không có data race theo nghĩa hai thread cùng truy cập bộ nhớ.

Không nên dùng “JavaScript đơn luồng nên an toàn” hoặc “mọi race đều do thread chạy song song” để bỏ qua lỗi.

## 3. Các nhóm rủi ro thường gặp

| Hiện tượng | Tình huống điển hình | Bất biến bị đe dọa |
| --- | --- | --- |
| **Lost update** – cập nhật bị mất | Hai yêu cầu đọc cùng số dư 100, lần lượt cộng và ghi đè bản cũ | Mỗi cập nhật hợp lệ phải được phản ánh trong kết quả |
| **Check-then-act / TOCTOU** | Kiểm tra còn tồn kho rồi mới giảm sau một lần chờ | Chỉ chấp nhận đặt giữ khi còn đủ hàng tại lúc cập nhật |
| **Double processing** | Worker nhận lại cùng message và trừ tiền/tồn kho lần thứ hai | Một ý định nghiệp vụ chỉ tạo hiệu ứng được phép một lần |
| **Stale read** – đọc dữ liệu cũ | Cache hoặc replica chưa cập nhật báo trạng thái “chưa thanh toán” | Quyết định cần dựa trên nguồn đủ mới theo yêu cầu |
| **Write skew** | Hai transaction đọc một điều kiện chung rồi thay đổi hai bản ghi khác nhau | Bất biến trên **tập bản ghi** phải luôn đúng |
| **Partial update** | Ghi giữ hàng thành công nhưng lưu đơn thất bại | Các thay đổi phải cùng thành công nếu thuộc một hành động nguyên tử |
| **Out-of-order events** | Sự kiện **confirmed** đến sau **shipped** vì mạng/hàng đợi | Không được áp trạng thái cũ ghi đè trạng thái mới |
| **Mutable aliasing** | Hai thành phần giữ cùng tham chiếu object và cùng sửa field | Không ai được bỏ qua quyền sở hữu và bất biến |

Không phải mọi hệ thống đều cần **nhất quán tức thời** cho mọi dữ liệu. Số lượt xem trang có thể chấp nhận độ trễ hoặc thống kê xấp xỉ; số tồn kho, số dư hay quyền truy cập có thể đòi bảo đảm mạnh hơn. **Mức độ rủi ro bắt đầu từ tác động của bất biến**, không phải từ sự tồn tại của biến **let**.

## 4. Tình huống xuyên suốt: hai yêu cầu giữ cùng hàng tồn kho

Giả sử ứng dụng bán hàng có yêu cầu:

1. Một SKU có trường **availableQty** là số nguyên không âm.
2. Đặt giữ hàng với **quantity** là số nguyên dương.
3. Chỉ trả **thành công** khi hệ thống đã ghi nhận một lần giữ hàng và đủ số lượng tại điểm chấp nhận.
4. Hai lệnh giữ hàng khác nhau phải được tính riêng; cùng một request được gửi lại vì lỗi mạng thì **không được giữ thêm lần thứ hai**.
5. Mỗi lần giữ hàng thành công phải làm giảm tồn kho đúng lượng, đồng thời có thể tạo bản ghi reservation tương ứng.

Các điều kiện là **giả định minh họa**. Trong sản phẩm thật còn cần phân biệt available/on-hand/reserved, kho theo địa điểm, thời hạn reservation, trả hàng, timeout, thanh toán và nhiều SKU. Ta cố ý xét một SKU và một kho để làm rõ lỗi concurrency.

### 4.1. Phiên bản dễ sai: đọc, kiểm tra, chờ, rồi ghi

~~~ts
type InventoryItem = Readonly<{
  sku: string;
  availableQty: number;
}>;

interface InventoryStore {
  load(sku: string): Promise<InventoryItem>;
  save(item: InventoryItem): Promise<void>;
}

async function reserveUnsafe(
  store: InventoryStore,
  sku: string,
  quantity: number,
  afterRead: () => Promise<void> = async () => {}
): Promise<boolean> {
  const item = await store.load(sku);
  if (item.availableQty < quantity) return false;

  await afterRead(); // Điểm xen kẽ: I/O, chờ lock hoặc xử lý khác.
  await store.save({
    ...item,
    availableQty: item.availableQty - quantity
  });
  return true;
}
~~~

Hàm trông có vẻ hợp lý nếu chỉ có một request. Nhưng **load → kiểm tra → save** là **ba phần việc**, không phải một thao tác nguyên tử. Giữa hai lần **await**, một request khác có thể đọc hoặc ghi cùng SKU.

Trong ví dụ, chữ ký **InventoryStore** không hề bảo đảm save sẽ phát hiện bản ghi đã thay đổi. Nếu lưu kiểu “ghi đè bản snapshot cũ”, mọi điều kiện ở **reserveUnsafe** chỉ đúng **tại thời điểm đọc**, không nhất thiết đúng khi ghi.

### 4.2. Thứ tự xen kẽ khiến hai request cùng thành công

Giả sử tồn kho ban đầu **1**, request A và B đều giữ **1**:

| Thứ tự | Request A | Request B | Tồn kho lưu |
| --- | --- | --- | ---: |
| 0 | – | – | 1 |
| 1 | Đọc **availableQty = 1** | – | 1 |
| 2 | – | Đọc **availableQty = 1** | 1 |
| 3 | Kiểm tra đủ, tính 0 | – | 1 |
| 4 | – | Kiểm tra đủ, tính 0 | 1 |
| 5 | Ghi 0, trả thành công | – | 0 |
| 6 | – | Ghi 0, trả thành công | 0 |

Kết quả là **hai yêu cầu thành công**, nhưng tồn kho cuối cùng **0** chỉ phản ánh một đơn vị giảm. Nếu hệ thống tiếp tục tạo hai reservation hoặc hai đơn được chấp nhận, đã **bán vượt số hàng có thể đáp ứng**.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Inventory store
    participant B as Request B
    A->>DB: load(SKU) → 1
    B->>DB: load(SKU) → 1
    A->>A: Kiểm tra đủ hàng
    B->>B: Kiểm tra đủ hàng
    A->>DB: save(availableQty=0)
    DB-->>A: OK
    B->>DB: save(availableQty=0)
    DB-->>B: OK
~~~

**Lỗi không phụ thuộc vào số dòng code hoặc tên hàm.** Đổi **reserveUnsafe** thành nhiều helper, hoặc thêm một **InventoryValidator** chỉ kiểm tra số lượng trước khi save, không sửa được tính nguyên tử.

### 4.3. Hai biến thể lỗi cần phân biệt

Với tồn kho ban đầu **1**, việc cả A/B đều thành công biểu hiện **check-then-act dẫn tới oversell**. Với tồn kho ban đầu **2**, hai request cùng giảm **1**, nhưng đều ghi kết quả **1**, khiến tồn kho cuối là **1** thay vì **0**: đây là biểu hiện trực tiếp của **lost update**.

Cùng kiểu mã nguồn nhưng bất biến bị vi phạm theo các cách khác nhau. Để đánh giá hậu quả, cần xem hệ thống ghi **reservation**, **đơn hàng**, **số dư** và những tác dụng phụ gì sau khi trả thành công.

## 5. Test ép lịch thực thi: tái hiện race mà không dựa vào may mắn

Một unit test gọi **Promise.all** nhiều lần mà không ép được hai luồng cùng đọc một snapshot có thể **không tái hiện lỗi**, rồi tạo cảm giác an toàn sai. Ta có thể dùng một **barrier** trong test để bảo đảm cả hai yêu cầu đã qua bước đọc trước khi cho phép ghi.

### 5.1. Fake store cố ý không kiểm soát xung đột

~~~ts
class FakeInventoryStore implements InventoryStore {
  private item: InventoryItem = {
    sku: "SKU-A",
    availableQty: 1
  };

  async load(sku: string): Promise<InventoryItem> {
    if (sku !== this.item.sku) throw new Error("UNKNOWN_SKU");
    return { ...this.item }; // Hai caller nhận snapshot riêng.
  }

  async save(item: InventoryItem): Promise<void> {
    this.item = { ...item }; // Ghi đè, không so version.
  }
}

function createAfterReadBarrier(expected: number): () => Promise<void> {
  let arrived = 0;
  let release!: () => void;
  const gate = new Promise<void>(resolve => {
    release = resolve;
  });

  return async () => {
    arrived += 1;
    if (arrived === expected) release();
    await gate;
  };
}
~~~

Đây là **fake store trong bộ nhớ dành cho test**, không phải mô phỏng hoàn chỉnh cơ chế transaction của database. Barrier chỉ có mục đích điều khiển thứ tự để chứng minh một thiết kế thiếu kiểm soát xung đột có thể tạo kết quả sai.

### 5.2. Characterization test chứng minh lỗi hiện tại

~~~ts
import assert from "node:assert/strict";

const store = new FakeInventoryStore();
const afterRead = createAfterReadBarrier(2);

const results = await Promise.all([
  reserveUnsafe(store, "SKU-A", 1, afterRead),
  reserveUnsafe(store, "SKU-A", 1, afterRead)
]);

assert.deepEqual(results, [true, true]);
assert.equal((await store.load("SKU-A")).availableQty, 0);
// Hai lần báo giữ thành công dù chỉ có một sản phẩm.
~~~

Các assertion này **cố ý xác nhận hành vi sai** nhằm tái hiện nguyên nhân. Chúng **không phải test chấp nhận kết quả cuối cần có**. Sau khi sửa, test nghiệp vụ phải khẳng định **tối đa một request giữ thành công** khi tồn kho chỉ có một, và số reservation được ghi khớp số lần thành công.

Barrier khiến lỗi dễ tái hiện mà không cần thêm **sleep 100 ms** hoặc chạy thử hàng nghìn lần. Tuy nhiên, test bộ nhớ không thay thế integration test với **database và số worker thật**, vì hành vi khóa, transaction và isolation phụ thuộc công nghệ lưu trữ.

## 6. Bước đầu tiên để sửa: xác định bất biến và nguồn sự thật

Trước khi chọn mutex hoặc transaction, hãy phát biểu chính xác quy tắc:

> Với mỗi SKU, hệ thống không được chấp nhận lượng reservation vượt quá số hàng thực sự có thể giữ; một request được chấp nhận phải được ghi nhất quán và không được xử lý hai lần khi retry.

Trong hệ thống ví dụ, cần làm rõ:

- **Nguồn sự thật** của tồn kho ở đâu: database giao dịch, dịch vụ inventory độc lập hay chỉ cache?
- Ai có quyền **giảm availableQty**, hoàn reservation hoặc điều chỉnh tồn sau kiểm kê?
- **Reservation có cần được ghi cùng transaction với tồn kho không?**
- Một request thất bại ở bước ghi reservation có được trả stock lại không?
- Có nhiều SKU hoặc nhiều kho cần cập nhật như một nhóm nguyên tử không?
- Có hệ thống ngoài tham gia, ví dụ cổng thanh toán hoặc kho vận, không thể nằm chung transaction database không?
- Người gọi có thể **retry** sau timeout mà chưa biết request trước đã thành công không?

**Bất biến và đơn vị nguyên tử** quyết định kỹ thuật. Khóa chỉ một biến trong process nhưng nguồn sự thật nằm ở database dùng chung nhiều process thường không đủ. Ngược lại, dùng distributed lock cho một phép đếm cục bộ không quan trọng có thể làm hệ thống phức tạp không cần thiết.

### 6.1. Sơ đồ ranh giới quyết định

~~~mermaid
flowchart TD
    A["Request giữ hàng"] --> B["Xác thực số lượng và quyền"]
    B --> C["Nguồn sự thật inventory"]
    C --> D["Thao tác giảm tồn có điều kiện"]
    D --> E{"Giữ thành công?"}
    E -->|Không| F["Hết hàng / xung đột / lỗi xác định"]
    E -->|Có| G["Ghi reservation và kết quả"]
    G --> H["Phát sự kiện qua cơ chế tin cậy nếu cần"]
~~~

Đây là luồng **ý niệm**, không phải cam kết mỗi bước đều thuộc một transaction. Với một database, bước **giảm tồn và ghi reservation** thường cần cùng transaction. Với nhiều dịch vụ, cần chính sách nhất quán, bù trừ và idempotency được thiết kế theo yêu cầu.

## 7. Cách 1: cập nhật có điều kiện và nguyên tử trong database

Nếu dữ liệu tồn kho nằm trong database quan hệ, thay vì **đọc rồi tự tính rồi ghi đè**, một phép **UPDATE có điều kiện** có thể cho database quyết định dựa trên trạng thái hiện hành. Ví dụ SQL minh họa kiểu PostgreSQL:

~~~sql
UPDATE inventory
SET available_qty = available_qty - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_qty >= :quantity
RETURNING available_qty, version;
~~~

Trong **một câu UPDATE**, việc kiểm tra đủ tồn kho và giảm số lượng được đánh giá theo cơ chế đồng bộ của database trên bản ghi được cập nhật. Khi hai transaction cùng cố giảm một SKU, database xử lý xung đột ghi theo cơ chế của nó, không cho cả hai cùng ghi đè dựa trên hai snapshot cũ mà không được kiểm soát.

Nếu câu lệnh **không cập nhật hàng nào**, có thể là hết hàng hoặc SKU không tồn tại; ứng dụng cần phân biệt theo hợp đồng nếu phản hồi người dùng khác nhau. Phải kiểm tra **quantity là số nguyên dương**, không chấp nhận số âm hoặc 0 để tránh biến câu lệnh giảm tồn thành tăng tồn.

**Điều quan trọng:** một câu UPDATE nguyên tử mới chỉ bảo vệ **việc giảm tồn của bản ghi tương ứng**. Nếu còn phải tạo reservation ở bảng khác, phát event hoặc ghi order, cần xét **toàn bộ ranh giới nhất quán**, không tự kết luận nghiệp vụ đã được xử lý nguyên tử.

### 7.1. Ghi reservation cùng transaction

~~~sql
BEGIN;

-- Ứng dụng phải kiểm tra có đúng một hàng được trả về.
UPDATE inventory
SET available_qty = available_qty - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_qty >= :quantity
RETURNING available_qty, version;

-- Chỉ thực hiện khi UPDATE thành công.
INSERT INTO reservations (
  reservation_id, sku, quantity, status
) VALUES (
  :reservation_id, :sku, :quantity, 'active'
);

COMMIT;
~~~

Đây là **pseudocode quy trình SQL**, không phải một script có thể chạy trực tiếp: ứng dụng phải kiểm tra kết quả **UPDATE**, xử lý thiếu hàng bằng **ROLLBACK**, và bảo đảm không chạy **INSERT** khi UPDATE không thành công. Mọi lỗi khi ghi reservation phải làm **rollback cả hai thao tác** theo một transaction đúng nghĩa. Cơ chế kiểm soát xung đột và isolation cần được kiểm chứng bằng database thật.

Nếu có thao tác gọi cổng thanh toán hoặc gửi email, nó **không tự tham gia transaction database**. Cần xử lý bằng những kỹ thuật phù hợp như outbox, message delivery, idempotency hoặc bù trừ, tùy chính sách.

### 7.2. Không chỉ chuyển cùng logic vào một class “đẹp”

~~~ts
class InventoryService {
  constructor(private readonly store: InventoryStore) {}

  reserve(sku: string, quantity: number): Promise<boolean> {
    return reserveUnsafe(this.store, sku, quantity);
  }
}
~~~

Đặt tên **InventoryService** không biến thao tác **read-check-write** thành nguyên tử. Nếu một class chỉ chuyển tiếp logic sai, việc Extract Class hoặc Move Method có thể cải thiện tổ chức mã nhưng **không loại bỏ race condition**.

## 8. Cách 2: optimistic concurrency và version

Khi một entity được đọc, sửa rồi ghi lại, **optimistic concurrency control** dùng một trường version để bảo đảm chỉ ghi khi dữ liệu chưa đổi từ lúc đọc:

~~~sql
UPDATE inventory
SET available_qty = :new_available_qty,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version
  AND available_qty >= :quantity
RETURNING version;
~~~

Ứng dụng đã đọc **available_qty** và **version**, kiểm tra đủ hàng, tính **new_available_qty = available_qty - quantity**, rồi gửi các giá trị đó. Nếu có request khác cập nhật bản ghi trước, **version** không còn khớp: kết quả 0 hàng, và request phải xử lý **xung đột** thay vì âm thầm ghi đè.

### 8.1. Phân biệt xung đột và hết hàng

Một update trả **0 hàng** có thể do:

- SKU không tồn tại.
- Version đã đổi vì transaction khác.
- Số hàng hiện tại không còn đủ.

Ứng dụng có thể cần nạp lại nguồn sự thật để phân biệt theo chính sách. **Không nên retry vô hạn** cùng dữ liệu cũ. Nếu retry, cần **đọc lại trạng thái, đánh giá lại điều kiện nghiệp vụ**, giới hạn số lần và xử lý lỗi hợp lý. Trong một hệ thống tải lớn, chiến lược retry nên có backoff và quan sát tỷ lệ xung đột.

### 8.2. Optimistic locking không bảo đảm mọi bất biến liên bản ghi

Version của một bản ghi có thể ngăn lost update trên bản ghi đó. Nhưng nếu một quyết định phụ thuộc **nhiều bản ghi khác nhau** (ví dụ ít nhất một bác sĩ phải trực, hoặc tổng hạn mức của nhiều ví), hai transaction có thể thay đổi hai bản ghi riêng mà mỗi version đều hợp lệ. Đó có thể là **write skew** ở một số mức isolation. Cần đánh giá transaction isolation, row/range lock, constraint hay thiết kế lại đơn vị nhất quán để bảo vệ **bất biến xuyên bản ghi**.

## 9. Cách 3: khóa, tuần tự hóa và giới hạn phạm vi dùng chung

### 9.1. Mutex có thể hợp lý với state trong một process

Nếu một cache hoặc bộ đếm **thực sự chỉ tồn tại trong một process** và nhiều async task có thể xen kẽ, mutex theo một khóa có thể giúp đóng gói thao tác đọc-kiểm tra-ghi:

~~~ts
interface AsyncMutex {
  runExclusive<T>(work: () => Promise<T>): Promise<T>;
}

async function reserveWithLocalMutex(
  mutex: AsyncMutex,
  store: InventoryStore,
  sku: string,
  quantity: number
): Promise<boolean> {
  return mutex.runExclusive(async () => {
    const item = await store.load(sku);
    if (item.availableQty < quantity) return false;
    await store.save({
      ...item,
      availableQty: item.availableQty - quantity
    });
    return true;
  });
}
~~~

**AsyncMutex** là hợp đồng minh họa, chưa cài đặt; không thể coi đoạn code này là khóa sẵn có. Giải pháp chỉ bảo vệ đúng khi **mọi writer có liên quan đều dùng cùng mutex cho cùng state**, lock được giải phóng kể cả khi có exception, và dữ liệu nằm trong một phạm vi mà mutex kiểm soát. Với nhiều instance ứng dụng dùng chung database, **mutex ở từng process không đủ**.

Một mutex toàn cục cho mọi SKU còn có thể gây nghẽn không cần thiết. Nếu mô hình hợp lệ, mutex theo SKU có thể giảm cạnh tranh, nhưng việc tạo/hủy lock, tránh deadlock và phân vùng trách nhiệm phải được thiết kế rõ.

### 9.2. Khóa phân tán không tự bảo đảm đúng

Một distributed lock có thể giúp phối hợp các process, nhưng phải tính tới **TTL, mất kết nối, hết lease khi công việc chưa xong, lock holder cũ tiếp tục ghi, fencing token và nguồn sự thật**. Nếu database hỗ trợ câu UPDATE có điều kiện, đó thường là lựa chọn đơn giản hơn cho một bất biến nằm trong database. Không nên dùng Redis lock như một “miếng vá” mà không chứng minh nó thực sự ngăn được mọi đường ghi cạnh tranh.

### 9.3. Tuần tự hóa theo khóa hoặc actor/queue

Một hệ thống có thể gửi mọi yêu cầu của một SKU vào một consumer thực thi tuần tự; hoặc dùng actor giữ state riêng và nhận message. Cách này **giảm chia sẻ trạng thái** và đơn giản hóa quyết định, nếu hệ thống bảo đảm chỉ có **một người sở hữu hợp lệ** tại một thời điểm.

Khi consumer được nhân bản, failover hoặc partition thay đổi, phải xử lý **ownership, message trùng và trạng thái khôi phục**. Queue không tự làm thao tác nghiệp vụ “exactly once”. Cần thiết kế idempotency và persistence tương ứng.

## 10. Dữ liệu bất biến giúp giảm rủi ro gì, và không giúp gì?

**Immutability** giúp một phần chương trình không thể âm thầm sửa object đang được phần khác đọc. Với bản sao dữ liệu và hàm thuần, có thể lập luận và test phép biến đổi dễ hơn:

~~~ts
type InventorySnapshot = Readonly<{
  sku: string;
  availableQty: number;
  version: number;
}>;

function reservePure(
  state: InventorySnapshot,
  quantity: number
): InventorySnapshot {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new Error("INVALID_QUANTITY");
  }
  if (state.availableQty < quantity) {
    throw new Error("OUT_OF_STOCK");
  }
  return {
    ...state,
    availableQty: state.availableQty - quantity
  };
}
~~~

Hàm **reservePure** không thay đổi **state** đầu vào và có thể test dễ dàng. Nhưng nếu **hai request cùng đọc snapshot version 4**, cả hai vẫn có thể tính ra hai bản kết quả hợp lệ **từ cùng dữ liệu cũ**. **Tính bất biến của object trong bộ nhớ không tự giải quyết xung đột khi ghi vào nguồn sự thật**.

Kết quả của hàm thuần cần được commit bằng cơ chế đúng, ví dụ **compare-and-swap dựa trên version**, cập nhật có điều kiện hoặc transaction. Nếu dùng **Readonly** của TypeScript, cần biết nó bảo vệ tại compile-time chứ không tự đóng băng runtime; object chứa tham chiếu lồng nhau có thể vẫn mutable.

### 10.1. Sao chép dữ liệu thay cho dùng chung tham chiếu

Trong các hệ thống event-driven, có thể gửi **snapshot, event bất biến hoặc message chỉ chứa giá trị** thay vì chia sẻ cùng một object mutable qua module. Điều đó làm rõ ai được phép thay đổi state. Tuy nhiên, các bản sao có thể **cũ**; consumer phải biết version và khả năng chậm đồng bộ.

### 10.2. Một chủ sở hữu cho thay đổi trạng thái

Một **Order** có API **confirm()**, **capture()**, **ship()** có thể bảo vệ chuyển trạng thái trong một object. Nhưng nếu hai request nạp **hai instance Order** từ cùng database, mỗi instance đều tự hợp lệ mà kết quả ghi vẫn có thể xung đột. **Encapsulate Field/Move Method** bảo vệ bất biến cục bộ; **persistence concurrency control** bảo vệ tính nhất quán khi có nhiều người ghi.

## 11. Idempotency: request và message có thể được xử lý lại

Một request gửi đến server có thể thành công, nhưng client hết thời gian chờ trước khi nhận response. Client gửi lại cùng yêu cầu. Nếu server giữ thêm hàng mỗi lần nhận, hai lần xử lý có thể làm giảm stock hai lần dù người dùng chỉ có **một ý định**.

**Idempotency** nghĩa là khi xử lý lại **cùng một lệnh có cùng định danh**, hệ thống không tạo thêm hiệu ứng nghiệp vụ ngoài hiệu ứng của lần xử lý được chấp nhận theo hợp đồng.

### 11.1. Một định danh cho mỗi lệnh giữ hàng

~~~ts
type ReserveCommand = Readonly<{
  requestId: string;
  sku: string;
  quantity: number;
}>;

type ReserveResult =
  | Readonly<{ status: "reserved"; reservationId: string }>
  | Readonly<{ status: "out_of_stock" }>;

interface InventoryReservationPort {
  reserveOnce(command: ReserveCommand): Promise<ReserveResult>;
}
~~~

**reserveOnce** chỉ là hợp đồng: implementation phải nhận diện lệnh đã xử lý và trả kết quả theo chính sách. Một cách thường dùng là **unique constraint trên requestId trong phạm vi tenant/nguồn gọi**, lưu kết quả và cập nhật tồn kho trong **cùng transaction** khi chúng ở cùng database.

Nếu hai request có cùng **requestId** nhưng payload khác **sku/quantity**, phải có chính sách phát hiện **key reuse với payload không khớp**; không được coi chúng là cùng lệnh hợp lệ một cách âm thầm. Dữ liệu idempotency cũng có vòng đời, chính sách lưu trữ và phạm vi khóa.

### 11.2. Thứ tự xử lý quan trọng

Không đủ nếu hệ thống **giảm stock trước, rồi mới kiểm tra requestId đã có chưa**: request trùng có thể gây hiệu ứng đã xảy ra trước khi bị phát hiện. Cần thiết kế việc “claim” request, xử lý và ghi kết quả thành **một quy trình nhất quán**, ví dụ trong một database transaction với unique constraint và xử lý xung đột đúng.

**Exactly-once delivery** ở mức vận chuyển thông điệp không nên được tự giả định. Thực tế thường có **at-least-once delivery** và handler cần **idempotent** hoặc reconciliation theo nghiệp vụ. Idempotency cũng không tự thay thế kiểm soát tồn kho giữa **hai requestId khác nhau**: cả hai vấn đề phải được xử lý.

## 12. Event, cache và replica: quyết định dựa trên trạng thái nào?

Một hệ thống có thể có nhiều bản sao trạng thái:

- **Database chính** chứa tồn kho có thẩm quyền.
- **Cache** giúp hiển thị số hàng nhanh nhưng có thể chậm cập nhật.
- **Read replica** phục vụ truy vấn với độ trễ replication.
- **Search index** chứa bản sao phục vụ lọc và sắp xếp.
- **Event stream** truyền thay đổi cho các consumer ở thời điểm khác nhau.

Chúng đều có thể là dữ liệu hữu ích, nhưng không phải bản nào cũng đủ để quyết định **đặt giữ có thành công**.

### 12.1. Stale read và TOCTOU qua cache

Nếu API đọc cache thấy **availableQty = 1** rồi trả thành công trước khi cập nhật database, nhiều request có thể cùng chấp nhận dựa trên một bản cache cũ. Cache có thể dùng để hiển thị **ước lượng**, nhưng thao tác chấp nhận reservation cần dựa trên nguồn có cơ chế nhất quán tương ứng.

Khi dữ liệu bắt buộc phải mới, cần đọc hoặc cập nhật tại nguồn thích hợp. Không nên chỉ đặt TTL cực thấp rồi tin rằng race condition đã hết: **độ trễ nhỏ không bằng tính nguyên tử**.

### 12.2. Sự kiện đến sai thứ tự

Giả sử một consumer nhận **StockAdjusted(version 7)** trước **StockAdjusted(version 6)**. Nếu cứ lấy giá trị ở mỗi event rồi ghi đè, sau khi xử lý version 6 consumer sẽ trở về trạng thái cũ. Có thể dùng **version/sequence**, thiết kế phép áp dụng idempotent hoặc cơ chế xử lý event theo khóa. Cần kiểm tra thứ tự được bảo đảm trong partition nào, từ nguồn nào và khi retry.

### 12.3. Transactional outbox cho sự kiện gắn với thay đổi database

Nếu cần vừa lưu reservation vừa phát event, không nên ngây thơ coi **save database → publish message** là nguyên tử. Nếu tiến trình chết ở giữa, reservation đã lưu nhưng event bị mất. **Transactional outbox** có thể ghi bản ghi sự kiện vào cùng transaction với thay đổi nghiệp vụ; một publisher riêng gửi event sau, có retry và xử lý trùng.

Outbox hỗ trợ **không mất ý định phát sự kiện** trong ranh giới một database, nhưng consumer vẫn cần idempotency và hệ thống cần cơ chế theo dõi backlog, thứ tự và lỗi phát lại.

## 13. Đánh giá bằng test đồng thời ở tầng lưu trữ thật

Unit test có barrier ở phần 5 cho thấy **một thiết kế không có cơ chế xung đột có thể sai**. Để xác nhận bản sửa, cần test nơi cơ chế đồng bộ thực sự hoạt động.

### 13.1. Một hợp đồng integration test cho phép giữ hàng nguyên tử

~~~ts
// Test pseudocode: db và seedFixture do bộ test tích hợp cung cấp.
await seedFixture({
  sku: "SKU-A",
  availableQty: 1
});

const [first, second] = await Promise.all([
  db.reserveAtomic({
    requestId: "REQ-A",
    sku: "SKU-A",
    quantity: 1
  }),
  db.reserveAtomic({
    requestId: "REQ-B",
    sku: "SKU-A",
    quantity: 1
  })
]);

const successCount = [first, second]
  .filter(result => result.status === "reserved").length;

assert.equal(successCount, 1);
assert.equal(await db.availableQty("SKU-A"), 0);
assert.equal(await db.activeReservationCount("SKU-A"), 1);
~~~

Đây là **pseudocode test tích hợp**: **seedFixture**, **db.reserveAtomic**, **availableQty** và **activeReservationCount** là API giả định, chưa được triển khai trong bài. Khi chạy thật, hãy dùng database/test container phù hợp, hai kết nối có giao dịch chồng lấn và cơ chế ép lịch (barrier) nếu cần để đảm bảo test có cơ hội gặp tranh chấp.

Test còn cần kiểm tra **hai lệnh khác nhau** và **lệnh trùng requestId** tách biệt, vì cập nhật tồn kho nguyên tử không tự đảm bảo idempotency.

### 13.2. Ma trận test tối thiểu theo bất biến

| Kịch bản | Kết quả cần bảo vệ |
| --- | --- |
| Một request giữ 1 từ tồn kho 1 | Thành công, tồn kho 0, một reservation |
| Hai requestId khác nhau cùng giữ 1 từ tồn kho 1 | **Chỉ một** thành công |
| Hai requestId khác nhau cùng giữ 1 từ tồn kho 2 | Cả hai thành công, tồn kho 0, hai reservation |
| RequestId lặp cùng payload sau timeout | Trả kết quả đã chốt, không giảm thêm tồn |
| RequestId lặp nhưng payload khác | Báo xung đột theo hợp đồng, không âm thầm xử lý khác |
| Thêm reservation thất bại sau giảm tồn | Transaction rollback hoặc cơ chế bù được thiết kế đúng |
| Version bị đổi trước khi ghi | Phát hiện xung đột; không ghi đè snapshot cũ |
| Process restart sau commit trước response | Retry vẫn không tạo reservation thứ hai |
| Event đến trễ hoặc trùng | Không đưa projection lùi về trạng thái sai |
| Hết hàng và sai SKU | Phản hồi đúng loại lỗi nếu hợp đồng phân biệt |

Không nên phụ thuộc vào việc test chạy đúng trong một lần hiếm hoi. Tạo **lịch xen kẽ có chủ đích**, dùng transaction thật và xem xét nhiều mức isolation mà hệ thống dùng. Kết quả test còn phụ thuộc DBMS, cấu hình connection pool và cách mock; phải ghi rõ môi trường.

### 13.3. Stress test hỗ trợ nhưng không chứng minh tuyệt đối

Stress test với nhiều request giúp tìm lỗi hiếm và đo throughput, tỉ lệ xung đột, timeout. Nhưng **chạy 10.000 lượt không thấy lỗi** không chứng minh code an toàn trong mọi thứ tự. Kết hợp test có kiểm soát, phân tích bất biến, giới hạn transaction và quan sát production sẽ mạnh hơn.

## 14. Lựa chọn kỹ thuật theo mức độ và nơi chia sẻ trạng thái

| Bối cảnh | Hướng giải quyết thường phù hợp | Điều cần kiểm chứng |
| --- | --- | --- |
| Một state local trong một event loop, mọi writer được kiểm soát | Tránh giữ state qua **await**, mutex/queue nội bộ hoặc hàm cập nhật đồng bộ | Không có writer đi vòng, không có process khác |
| Nhiều request cùng ghi một hàng database | **UPDATE có điều kiện**, CAS/version hoặc transaction | Điều kiện và cập nhật thực sự nguyên tử; xử lý xung đột đúng |
| Nhiều hàng phải thay đổi cùng nhau | **Transaction**, constraint hoặc điều chỉnh ranh giới aggregate | Mức isolation và bất biến liên bản ghi |
| Nhiều process hoặc pod dùng chung kho | Kiểm soát concurrency tại **nguồn sự thật** | Lock local không bị nhầm là lock toàn hệ thống |
| Message có thể phát lại | **Idempotency key**, deduplication, trạng thái đã xử lý | Không tạo hiệu ứng lần hai; payload trùng hợp lệ |
| Cập nhật database kèm phát event | **Transactional outbox** hoặc cơ chế bền vững tương đương | Không mất sự kiện, chấp nhận retry/trùng có kiểm soát |
| Nhiều actor dùng state riêng | Single-writer ownership, message passing | Failover, partition, phục hồi và version |
| Dữ liệu đọc/hiển thị có thể trễ | Snapshot bất biến, cache/projection | Những quyết định nào được phép dùng dữ liệu trễ |

Các kỹ thuật không loại trừ nhau. Ví dụ hệ thống reservation thường cần **atomic update + transaction + idempotency**; nếu có event còn cần outbox và consumer idempotent. Chỉ thêm một lớp abstraction hoặc một khóa không đủ để thay thế các bảo đảm trên.

## 15. Kiểm chứng bằng chỉ số và lịch sử thay đổi

Đánh giá rủi ro không chỉ dựa trên một câu hỏi “có dùng biến mutable không?”. Nên xem những bằng chứng hỗ trợ:

| Tín hiệu | Câu hỏi giúp trả lời | Giới hạn |
| --- | --- | --- |
| Số vị trí ghi cùng một trạng thái | Có nhiều đường cập nhật ngoài chủ sở hữu? | Một số writer có trách nhiệm riêng hợp lý |
| Khoảng thời gian từ đọc tới ghi | Cửa sổ tranh chấp có lớn không? | Cửa sổ nhỏ vẫn có thể gặp race |
| Tần suất xung đột version / deadlock / retry | Có tranh chấp đang ảnh hưởng vận hành? | Số lần retry còn phụ thuộc tải và chiến lược |
| Số reservation/đơn không khớp stock | Có vi phạm bất biến nghiệp vụ? | Cần phân biệt điều chỉnh kho, hết hạn giữ và lỗi |
| Lượt xử lý message trùng | Idempotency có đang thực sự được sử dụng? | At-least-once có thể tạo trùng bình thường |
| Backlog outbox / thời gian trễ projection | Thông tin đọc có lạc hậu đáng kể? | Trễ có thể chấp nhận theo SLA |
| Lịch sử PR sửa nhiều nơi | Quy tắc đồng thời bị lặp hoặc thiếu chủ sở hữu? | PR lớn không tự chứng minh Shotgun Surgery |
| Độ khó viết test tái hiện lỗi | Có thể kiểm soát lịch xen kẽ và bất biến không? | Unit test không tái hiện được DB isolation |
| Thời gian xử lý và lỗi hồi quy | Refactoring có giảm rủi ro mà vẫn giữ hiệu năng? | Phải so sánh tải, hạ tầng và loại yêu cầu tương đương |

Một chỉ số như **tỉ lệ lỗi oversell** gần 0 là tín hiệu tốt, nhưng không được dùng để thay thế chứng minh rằng thao tác **đọc-kiểm tra-ghi** đã được bảo vệ đúng. Các lỗi hiếm có thể chỉ xuất hiện lúc cao điểm.

### 15.1. Một khung chấm mức rủi ro định tính

| Yếu tố | Thấp hơn | Cao hơn |
| --- | --- | --- |
| Hậu quả khi sai | Cache hoặc số liệu có thể tính lại | Thu tiền hai lần, mất dữ liệu, tồn kho âm, sai quyền |
| Mức chia sẻ | Một writer có kiểm soát | Nhiều process/worker hoặc dịch vụ cùng ghi |
| Độ dài chuỗi thao tác | Một phép cập nhật nguyên tử | Đọc, chờ I/O, ghi nhiều bước |
| Mức bảo đảm hiện có | Constraint/version/transaction được test | Chỉ dựa vào điều kiện trong application |
| Khả năng phát hiện/khôi phục | Log, reconciliation, rollback rõ | Không theo dõi được trạng thái sai hoặc tác dụng phụ |

Đây là **khung ưu tiên điều tra**, không phải thang điểm khoa học. Một lỗi ít xảy ra nhưng có thể làm **trừ tiền hai lần** vẫn cần được ưu tiên cao.

## 16. Liên hệ với các code smell khác

| Code smell | Mối liên hệ với Mutable Data và concurrency | Cách kiểm chứng |
| --- | --- | --- |
| **Long Method** | Một luồng dài vừa kiểm tra, chờ I/O vừa thay đổi nhiều field; refactor sai có thể che cửa sổ tranh chấp | Xác định ranh giới nguyên tử trước khi Extract Method |
| **Large Class** | Một class sở hữu nhiều biến mutable và nhiều writer với vòng đời khác nhau | Nhóm trạng thái nào có cùng bất biến, ai thật sự sở hữu chúng? |
| **Duplicate Code** | Nhiều nơi cùng viết lại logic “nếu còn hàng thì giảm”, mỗi nơi bảo vệ khác nhau | Có thể tập trung một thao tác reserve có hợp đồng nguyên tử không? |
| **Feature Envy** | Service ngoài đọc sâu trạng thái Inventory/Order rồi tự sửa field | Quyết định nào nên nằm trong chủ sở hữu state/aggregate? |
| **Shotgun Surgery** | Thêm quy tắc idempotency hoặc version phải chỉnh nhiều writer rải rác | Có nên thu hẹp đường cập nhật vào một API nhất quán không? |

**Không phải cứ Move Method vào entity là hết race.** Một entity có thể bảo vệ bất biến trong bộ nhớ nhưng vẫn bị hai transaction lưu chồng lấn. **Không phải cứ Extract Class hay dùng Immutable Data là hết concurrency**: bản sao dữ liệu cũ vẫn có thể được ghi đè. Kỹ thuật refactoring nên giải quyết **đúng cấp độ nguồn sự thật và tính nhất quán**.

### 16.1. Trường hợp phân mảnh do tách hàm

~~~ts
async function reserveFragmented(
  store: InventoryStore,
  sku: string,
  quantity: number
): Promise<boolean> {
  const snapshot = await store.load(sku);
  if (snapshot.availableQty < quantity) return false;
  await store.save({
    ...snapshot,
    availableQty: snapshot.availableQty - quantity
  });
  return true;
}
~~~

Đổi các bước trên thành **loadState**, **checkStock**, **applyReservation**, **saveState** có thể làm hàm chính ngắn hơn nhưng **không biến bốn thao tác thành một transaction**. Cần làm rõ chữ ký nghiệp vụ như **reserveAtomic** tại nơi thực sự có quyền cập nhật nhất quán.

### 16.2. Trường hợp gộp sai trách nhiệm

Đưa toàn bộ logic inventory, payment, event và shipping vào một **OrderManager** lớn có thể khiến mọi cập nhật rối hơn, không tăng tính nguyên tử giữa các dịch vụ. Cần giữ ranh giới chịu trách nhiệm nhưng thiết kế **cơ chế phối hợp và nhất quán xuyên boundary**.

## 17. Quy trình refactoring an toàn khi phát hiện trạng thái dùng chung

### Bước 1. Mô tả hành vi sai có thể xảy ra

Ví dụ: “Nếu hai request khác nhau cùng giữ sản phẩm cuối cùng, có thể cả hai đều nhận thành công”. Phát biểu **kết quả nào không được phép** rõ hơn nhận xét “có race condition đâu đó”.

### Bước 2. Lập bản đồ mọi writer và nơi lưu trạng thái

Tìm API, background job, consumer event, batch import, admin tool, ORM và script đang sửa cùng SKU. Ghi rõ có bao nhiêu process/pod, có cache/replica không, và mỗi writer có đi qua cùng đường cập nhật không.

### Bước 3. Viết bất biến và mức nhất quán cần thiết

Xác định khi nào được trả thành công, trạng thái nào cần commit chung, dữ liệu nào chỉ hiển thị và có thể trễ. Không áp dụng khóa mạnh cho mọi bản sao nếu nghiệp vụ không cần.

### Bước 4. Tạo test tái hiện được lỗi

Sử dụng barrier/controlled scheduler để ép hai yêu cầu cùng đọc trạng thái; viết characterization test mô tả bug và test kỳ vọng mới. Ở persistence, thêm integration test chạy transaction đồng thời.

### Bước 5. Chọn đơn vị nguyên tử và cơ chế phù hợp

Nếu một hàng DB: cân nhắc **conditional UPDATE**. Nếu cập nhật entity snapshot: **version/CAS**. Nếu nhiều bảng cần commit cùng: **transaction**. Nếu message retry: **idempotency**. Nếu nhiều dịch vụ: chọn cơ chế phối hợp và khôi phục phù hợp thay vì mặc định lock local.

### Bước 6. Giới hạn quyền ghi và refactor từng bước

Tạo một API cập nhật có trách nhiệm như **InventoryRepository.reserveAtomic()**; chuyển từng consumer dùng nó. Loại bỏ đường **save(snapshot cũ)** nếu không còn hợp đồng hợp lệ. Giữ logic kiểm tra số lượng/loại dữ liệu tại biên và bất biến nghiệp vụ tại chủ sở hữu.

### Bước 7. Kiểm tra tác dụng phụ và retry

Đảm bảo request trùng không trừ tồn hai lần; reservation và stock cùng commit nếu thuộc một đơn vị nguyên tử; event không bị mất hoặc áp sai thứ tự; lỗi/timeouts có hành vi khôi phục theo hợp đồng.

### Bước 8. Đo lại qua thay đổi thật

Theo dõi xung đột version, tỷ lệ retry, tồn kho không nhất quán, độ trễ và throughput. Đọc lại như reviewer: “Tôi có biết chính xác nơi ra quyết định và cách thao tác được bảo vệ không?”. Nếu kiến trúc mới quá phức tạp hoặc lock làm nghẽn toàn bộ hàng hóa, cần cân bằng lại.

## 18. Những hiểu lầm thường gặp

**“Node.js đơn luồng nên không có race.”** Không đúng. Các tác vụ async có thể xen kẽ sau await; nhiều process còn chia sẻ database và message broker.

**“Chỉ cần dùng Promise.all là có parallelism.”** Không nhất thiết. Nó cho phép tác vụ tiến triển đồng thời; việc chạy song song thực sự tùy loại tác vụ và runtime.

**“Dùng const/readonly là an toàn đa luồng.”** Không đúng. **const** ngăn gán lại binding; **Readonly** của TypeScript không kiểm soát xung đột khi nhiều snapshot cùng được commit. Object lồng nhau còn có thể mutable.

**“Kiểm tra tồn kho trước save là đủ.”** Không đủ nếu giữa kiểm tra và cập nhật có yêu cầu khác thay đổi cùng state. Điều kiện cần được kiểm tra ở **điểm cập nhật có tính nguyên tử**.

**“Thêm mutex ở service sẽ bảo vệ mọi pod.”** Không đúng. Mutex trong bộ nhớ thường chỉ điều phối các tác vụ trong phạm vi process/instance. Với nguồn chung cần cơ chế đúng tại nguồn sự thật hoặc giải pháp phân tán có chứng minh.

**“Transaction mặc định ngăn mọi anomaly.”** Không đúng. Khả năng bảo vệ phụ thuộc mức isolation, ràng buộc dữ liệu, cách đọc/ghi và bất biến xuyên nhiều bản ghi.

**“Retry xung đột ngay lập tức cho tới khi thành công.”** Không nên. Cần giới hạn số lần, đọc lại và đánh giá lại chính sách, cân nhắc backoff và tác động của side effect.

**“Một request chỉ chạy một lần.”** Không thể tự giả định. Timeout, queue retry và failover có thể dẫn tới xử lý lại; idempotency phải được thiết kế khi nghiệp vụ cần.

**“Có test concurrency xanh là bảo đảm tuyệt đối.”** Không. Test chỉ bao phủ lịch chạy và môi trường cụ thể. Phải hiểu bất biến, cơ chế DB và các đường ghi ngoài test.

**“Cứ biến mọi thứ thành immutable là giải quyết xong.”** Không. Immutability làm rõ biến đổi trong bộ nhớ, nhưng cập nhật nguồn sự thật từ các snapshot cũ vẫn cần version/atomicity.

## 19. Bài tập tình huống và gợi ý lời giải

### Bài 1. Hai lượt tăng số dư

Một tài khoản có số dư **100**. Request A cộng **10**, request B cộng **20**, cả hai đọc 100 rồi lần lượt ghi **110** và **120**.

**Gợi ý:** Kết quả cuối có thể là 110 hoặc 120 thay vì 130: **lost update**. Nếu số dư lưu tại DB, cần cân nhắc cập nhật số học nguyên tử hoặc transaction với concurrency control. Với tiền, còn cần bảo vệ đơn vị, overflow, quyền và lịch sử giao dịch.

### Bài 2. Một process Node.js, hai lời gọi async

Hàm **reserveSeat** kiểm tra ghế trước **await**, sau đó giảm số lượng. Một thành viên nói “không thể race vì Node chỉ chạy một thread”.

**Gợi ý:** Hai lời gọi có thể cùng đi qua kiểm tra trước khi nhường event loop, rồi cả hai giảm khi tiếp tục. Đây là **race condition logic** do interleaving, không cần hai thread cùng chạy câu lệnh JavaScript.

### Bài 3. Đã dùng readonly, sao còn lỗi?

Hai worker cùng nạp **InventorySnapshot(version=5, stock=1)**, tạo hai object mới bằng hàm thuần rồi lần lượt ghi chúng xuống DB.

**Gợi ý:** Mỗi object bất biến riêng, nhưng hai lần tính dựa trên **cùng trạng thái cũ**. Cần **compare-and-swap/version**, atomic update hoặc transaction phù hợp. Readonly không tự kiểm soát xung đột khi commit.

### Bài 4. Có nên dùng distributed lock?

Ứng dụng có tám pod cùng sử dụng PostgreSQL để giảm tồn một SKU. Nhóm định thêm Redis lock, nhưng thao tác hiện tại chỉ là một câu UPDATE có điều kiện.

**Gợi ý:** Cần kiểm tra UPDATE có thực sự bảo đảm bất biến và mọi writer có dùng nó không. Nếu đủ, distributed lock có thể thêm độ phức tạp, TTL, failure mode và độ trễ mà không tăng bảo đảm cần thiết. Nếu có quy tắc xuyên nhiều nguồn, phải phân tích riêng; không kết luận chỉ dựa vào số pod.

### Bài 5. Retry sau timeout

Client gửi **reserve(requestId=ABC)**, server đã commit nhưng response bị mất. Client gửi lại đúng requestId.

**Gợi ý:** Hệ thống phải nhận diện request đã xử lý và trả lại kết quả theo hợp đồng mà **không giảm stock lần hai**. Cần cơ chế dedupe/idempotency có lưu trữ bền vững, thường gắn với cùng transaction. Hai requestId khác nhau vẫn phải cạnh tranh tồn kho hợp lệ.

### Bài 6. Hai bảng đổi cùng lúc

Transaction A cập nhật **inventory** thành công, sau đó insert **reservations** thất bại. Code đang trả lỗi nhưng stock đã giảm.

**Gợi ý:** Nếu nghiệp vụ yêu cầu hai thay đổi cùng có hiệu lực, thực hiện trong một transaction phù hợp với rollback khi một bước lỗi. Nếu các thành phần ở hai hệ thống khác nhau, cần cơ chế bù trừ/reconciliation thay vì giả định có transaction toàn cục.

### Bài 7. Hai nhân viên trực ca

Quy tắc “luôn có ít nhất một người trực” được lưu trên hai bản ghi. Transaction A thấy B còn trực và cho A nghỉ; transaction B thấy A còn trực và cho B nghỉ. Mỗi transaction chỉ sửa bản ghi của mình.

**Gợi ý:** Đây là mô hình minh họa **write skew**: các bản ghi riêng có thể cập nhật mà không xung đột cùng hàng, nhưng bất biến **trên tập** bị vi phạm. Cần mức isolation/constraint/lock hoặc tái thiết kế đơn vị nhất quán bảo vệ điều kiện chung; version riêng từng hàng có thể không đủ.

### Bài 8. Sự kiện đến không đúng thứ tự

Projection nhận **OrderStatusChanged(version=9, shipped)** trước **version=8, confirmed**. Handler cập nhật bằng cách gán state từ mọi event.

**Gợi ý:** Nếu áp version 8 sau, projection lùi về trạng thái confirmed. Consumer nên so sánh version, thiết kế quy tắc chấp nhận event và xử lý thiếu phiên bản theo hợp đồng. Nếu cần khôi phục sự kiện thất lạc, không chỉ bỏ qua version nhỏ hơn mà phải xem cơ chế gap handling.

## 20. Tổng kết

**Mutable Data trở thành rủi ro đồng thời khi nhiều hoạt động có thể đọc hoặc ghi cùng nguồn trạng thái, còn một quyết định nghiệp vụ đòi những bước riêng lẻ phải nhất quán với nhau.** Số dòng code ngắn, một event loop, getter/setter đẹp hoặc object bất biến không tự chứng minh an toàn.

Hãy bắt đầu từ **bất biến, nguồn sự thật, mọi đường ghi và kết quả nào không được phép xảy ra**. Tạo test có lịch xen kẽ để chứng minh lỗi, rồi chọn **UPDATE có điều kiện, transaction, optimistic concurrency, mutex đúng phạm vi, single-writer ownership, idempotency hoặc outbox** theo môi trường và mức nhất quán cần thiết. Đặc biệt phân biệt **hai request khác nhau cạnh tranh nguồn lực** với **cùng một request được xử lý lặp**, vì chúng đòi những bảo đảm bổ sung khác nhau.

Trong học phần Code Smell, refactoring tốt là refactoring làm **nơi chịu trách nhiệm cập nhật trở nên rõ ràng, hành vi sai khó xảy ra hơn và chi phí thay đổi được kiểm soát bằng test cùng bằng chứng**, chứ không phải thêm thật nhiều lớp, khóa hay bất biến theo công thức chung.
