# Kiểm chứng hợp đồng và trách nhiệm của các lớp sau khi di chuyển hành vi

> **Chương:** Hành vi đặt sai chỗ  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery; kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi refactoring, thay vì sửa mã máy móc.

**Move Method** là một kỹ thuật quen thuộc khi hành vi của một phương thức dường như thuộc về đối tượng khác. Một service liên tục đọc nhiều trường của `Order` để quyết định có thể hủy đơn hay không có thể đang có dấu hiệu **Feature Envy**: quy tắc về trạng thái của `Order` nằm ngoài nơi sở hữu trạng thái. Chuyển quy tắc vào `Order.cancel()` có thể cải thiện tính gắn kết và giảm khả năng nhiều caller tự tạo trạng thái không hợp lệ.

Nhưng đổi chỗ phương thức không tự bảo đảm thiết kế đã tốt. Ta có thể vô tình làm **Order** phụ thuộc database, payment gateway và event bus; đổi thứ tự đọc/ghi; chuyển sai trách nhiệm xác thực; làm lỗi từ chối hủy thay đổi; bỏ qua kiểm tra thời điểm hoặc tạo hai nguồn trạng thái. Code “sau” nhìn gọn hơn nhưng hợp đồng của các lớp và hành vi quan sát được có thể đã bị phá.

Bài học này tập trung vào hai phép kiểm chứng phải đi cùng nhau:

1. **Hợp đồng (contract):** điều kiện đầu vào, trạng thái, kết quả, lỗi, thứ tự tác dụng phụ, thời điểm, khả năng tương thích và quyền truy cập có còn đúng?
2. **Trách nhiệm (responsibility):** ai sở hữu bất biến, ai quyết định chính sách, ai điều phối I/O, ai chịu trách nhiệm về transaction và sự thay đổi trong tương lai?

Mục tiêu cuối cùng không phải “chuyển càng nhiều method vào entity càng tốt”, mà là **mỗi quy tắc có một nơi chịu trách nhiệm rõ ràng, các lớp có hợp đồng dễ kiểm thử và không tạo hành vi ngoài ý muốn khi di chuyển mã**.

Sau bài này, bạn có thể:

- Tìm hành vi bị đặt sai chỗ qua **method–field–reason-to-change matrix**, caller và lịch sử thay đổi.
- Phân biệt **Move Method**, **Extract Method**, **Extract Class**, **Encapsulate Field** và việc giữ một **domain/application service** độc lập.
- Viết **bảng hợp đồng trước/sau** cho kết quả, mutation, ngoại lệ, I/O, thứ tự và điều kiện biên.
- Di chuyển hành vi nghiệp vụ về đối tượng sở hữu trạng thái mà không đưa repository hoặc event publisher vào entity.
- Kiểm thử trước/sau với Vitest, fake repository, fake clock và trace tác dụng phụ.
- Phát hiện thay đổi ngầm trong transaction, ORM tracking, concurrency, serialization, API và event contract.
- Review chất lượng ranh giới lớp bằng bằng chứng, thay vì dựa vào số method đã được chuyển.

## 1. Hành vi “đặt sai chỗ” nghĩa là gì?

Trong thiết kế hướng đối tượng, một phương thức có thể đang **đưa ra quyết định dựa trên dữ liệu thuộc đối tượng khác**, hoặc liên tục thay đổi trạng thái của đối tượng đó qua getter/setter. Nếu trách nhiệm được đặt không đúng chỗ, mỗi caller phải biết **bên trong đối tượng đang có những trạng thái gì và cách giữ chúng hợp lệ**.

Ví dụ nhỏ:

```ts
type OrderStatus = "PLACED" | "SHIPPED" | "CANCELLED";

type OrderData = {
  id: string;
  status: OrderStatus;
};

class CheckoutCoordinator {
  // Cách tiếp cận phân tán: caller tự quyết định trạng thái Order.
  markCancelled(order: OrderData): void {
    if (order.status !== "PLACED") {
      throw new Error("Order is not cancellable");
    }
    order.status = "CANCELLED";
  }
}
```

Nếu `OrderData` là **domain object sở hữu vòng đời đơn hàng**, việc `CheckoutCoordinator` đọc trạng thái và sửa trực tiếp có thể là dấu hiệu hành vi bị đặt sai chỗ. Nhưng nếu `OrderData` chỉ là **DTO/record truyền qua một API**, bản thân nó không cần method. Có thể phải tạo một domain entity/aggregate riêng, thay vì thêm logic vào DTO.

Để kết luận, cần hỏi **người sở hữu dữ liệu** là ai, **bất biến** nào cần giữ và **các quyết định nghiệp vụ thực sự có cùng một lý do thay đổi hay không**.

### Dấu hiệu gợi ý, chưa phải bằng chứng đủ

| Quan sát | Code smell có thể liên quan | Cần kiểm chứng |
| --- | --- | --- |
| Service liên tục đọc `order.status`, `order.placedAt` rồi tự sửa trạng thái | **Feature Envy / Misplaced Behavior** | Quy tắc có thuộc vòng đời của Order không? |
| Nhiều controller tự áp điều kiện hủy đơn | **Duplicate Code** | Chúng có cùng một hợp đồng hủy hay khác kênh/người dùng? |
| Đổi thời hạn hủy phải sửa controller, batch job, API | **Shotgun Surgery** | Có một nguồn chính sách chung hay nhiều quy tắc riêng? |
| Entity có nhiều getter/setter nhưng ít API mang ý nghĩa | **Data Class** | Entity có cần bảo vệ bất biến không, hay chỉ là DTO? |
| Application service có validation, tính toán, I/O, publish trong một method dài | **Long Method** | Phần nào là quy tắc miền, phần nào là điều phối? |
| Sau Move Method, entity biết database, email, payment, analytics | **Large Class / Coupling** | Ta đã đưa quá nhiều trách nhiệm về entity chưa? |
| Một method đọc dữ liệu từ hai aggregate khác nhau | Có thể là domain policy hợp lệ | Không được ép vào một aggregate chỉ vì nó truy cập nhiều trường |

Không dùng luật đơn giản “method dùng nhiều trường của class B hơn class A thì luôn phải chuyển sang B”. Đó chỉ là **dấu hiệu điều tra**. Một chính sách phân phối kho có thể đọc nhiều `Warehouse` nhưng vẫn thuộc một domain service vì không kho riêng lẻ nào sở hữu quyết định phân phối.

## 2. Hợp đồng cần kiểm chứng rộng hơn chữ ký hàm

Khi di chuyển `calculate()` hay `cancel()`, compiler chỉ phát hiện một phần của thay đổi. Hai method có cùng kiểu trả về có thể **khác hẳn hành vi**.

| Khía cạnh hợp đồng | Câu hỏi trước và sau Move Method |
| --- | --- |
| **Tiền điều kiện** | Những trạng thái, quyền, thời điểm hoặc dữ liệu nào được phép? |
| **Kết quả trả về** | Kiểu và giá trị có giữ nguyên? Có trả snapshot, ID hay object mutable? |
| **Bất biến trạng thái** | Sau thành công, trạng thái nào đổi? Trạng thái nào bắt buộc không đổi? |
| **Đường lỗi** | Thông báo/loại lỗi nào xuất hiện, ở bước nào? Có save/publish khi lỗi? |
| **Trình tự I/O** | Load, đọc clock, kiểm tra, save, publish có giữ đúng thứ tự? |
| **Số lần gọi và đồng bộ** | Có gọi gateway/repository thêm lần? Có mất `await`? |
| **Thời điểm quan sát** | Clock/config/rate được lấy một lần hay nhiều lần? |
| **Identity và aliasing** | Chuyển từ cùng reference sang copy có làm ORM hoặc caller khác thay đổi hành vi? |
| **Transaction** | Logic còn nằm đúng unit of work; lỗi có rollback như trước? |
| **API/event** | JSON shape, event type, thứ tự publish, điều kiện tương thích có thay không? |
| **Tính đồng thời** | Hai request có vượt qua bất biến khi đọc cùng phiên bản record? |
| **Bảo mật** | Authorization có còn ở ranh giới đáng tin cậy, không bị bỏ quên? |

Để bảo toàn hành vi, phải bảo vệ **hành vi quan sát được**, không chỉ bảo đảm code sau refactor vẫn compile hoặc unit test happy path còn xanh.

### Hai mục tiêu khác nhau cần tách biệt

- **Refactoring thuần:** di chuyển trách nhiệm nhưng giữ kết quả, lỗi và side effects theo hợp đồng hiện hữu.
- **Sửa bug/cải tiến nghiệp vụ:** đổi điều kiện hủy, thay thứ tự phát event, thêm validation, hạn chế race hay đổi giao thức lưu trữ.

Có thể thực hiện hai loại thay đổi trong cùng dự án nhưng nên **nêu rõ phạm vi và kiểm thử riêng**. Nếu vừa Move Method vừa sửa transaction, một regression rất khó xác định nguyên nhân.

## 3. Ca nghiên cứu: điều kiện hủy đơn đang nằm trong service

Giả sử hệ thống cho phép hủy đơn trong **24 giờ kể từ khi đặt**, với điều kiện đơn đang ở trạng thái `PLACED`. Khi thành công, trạng thái thành `CANCELLED`, repository lưu lại rồi publisher phát sự kiện `OrderCancelled`.

Đây là **quy tắc minh họa**; không phải chính sách của một sàn thương mại cụ thể. Các số thời gian biểu diễn bằng Unix milliseconds. Để tập trung vào Move Method, giả định repository trả về một **record rời (detached copy) hợp lệ**, thao tác `save` lưu theo giá trị và dữ liệu bên ngoài đã được xác thực/ủy quyền.

### 3.1. Các kiểu, phụ thuộc và hằng số chung

```ts
type OrderStatus = "DRAFT" | "PLACED" | "SHIPPED" | "CANCELLED";

type OrderRecord = {
  id: string;
  placedAtEpochMs: number;
  status: OrderStatus;
};

type CancelledEvent = Readonly<{
  type: "OrderCancelled";
  orderId: string;
  cancelledAtEpochMs: number;
}>;

interface OrderRepository {
  load(id: string): Promise<OrderRecord>;
  save(record: OrderRecord): Promise<void>;
}

interface OrderEventPublisher {
  publish(event: CancelledEvent): Promise<void>;
}

interface Clock {
  nowEpochMs(): number;
}

const CANCELLATION_WINDOW_MS = 24 * 60 * 60 * 1000;
```

Giả định của repository quan trọng: `load()` trả một bản sao không dùng cơ chế ORM identity map hay proxy lazy-loading, `save()` nhận một bản record đầy đủ. Nếu hệ thống thực sử dụng entity tracking theo reference, việc thay object bằng snapshot mới **có thể đổi persistence semantics**; cần đánh giá ở phần kiểm chứng tích hợp.

### 3.2. Trước Move Method: service quyết định và cập nhật tất cả

```ts
class CancelOrderServiceBefore {
  constructor(
    private readonly repo: OrderRepository,
    private readonly publisher: OrderEventPublisher,
    private readonly clock: Clock
  ) {}

  async cancel(orderId: string): Promise<void> {
    const record = await this.repo.load(orderId);
    const nowMs = this.clock.nowEpochMs();

    if (record.status !== "PLACED") {
      throw new Error("Order is not cancellable");
    }
    if (nowMs - record.placedAtEpochMs > CANCELLATION_WINDOW_MS) {
      throw new Error("Cancellation window expired");
    }

    record.status = "CANCELLED";
    await this.repo.save(record);

    await this.publisher.publish({
      type: "OrderCancelled",
      orderId: record.id,
      cancelledAtEpochMs: nowMs
    });
  }
}
```

Đọc một method, ta thấy hai trách nhiệm:

1. **Quy tắc của đơn hàng:** trạng thái nào được hủy, thời hạn 24 giờ, cập nhật `status`.
2. **Điều phối hệ thống:** tải đơn, lấy thời điểm, lưu thay đổi, phát event.

Một service có quyền điều phối cả hai **không tự động là lỗi**, nhưng nếu các luồng API, admin job và batch cùng phải tự triển khai quy tắc trạng thái, logic dễ bị sao chép. Thêm một điều kiện mới như “đơn đã bàn giao vận chuyển không được hủy” có thể phải sửa nhiều chỗ.

### 3.3. Hợp đồng quan sát được của phiên bản trước

| Tình huống | Trạng thái lưu | Event | Lỗi/kết quả |
| --- | --- | --- | --- |
| `PLACED`, thời điểm còn trong 24 giờ | `CANCELLED` | 1 `OrderCancelled` | Resolve `void` |
| `PLACED`, **đúng** 24 giờ | `CANCELLED` | 1 event | Resolve; vì điều kiện dùng `>` |
| `PLACED`, **quá** 24 giờ 1 ms | Không save | Không publish | `Cancellation window expired` |
| `DRAFT`, `SHIPPED` hoặc `CANCELLED` | Không save | Không publish | `Order is not cancellable` |
| `repo.load` reject | Không save | Không publish | Truyền tiếp lỗi load |
| `repo.save` reject | Không có publish | Không publish | Truyền tiếp lỗi save |
| `publisher.publish` reject sau save | Record đã save | Publish đã được thử | Truyền tiếp lỗi publish |
| `clock.nowEpochMs()` | Gọi **một lần sau load** | Cùng giá trị dùng trong event | Không lấy lại trong helper mới |

Lưu ý về **thời điểm trước lúc đặt**: code minh họa chưa kiểm tra `nowMs < placedAtEpochMs` nên với dữ liệu/timestamp bất thường, nó vẫn có thể cho phép hủy nếu status hợp lệ. Đây là giới hạn của hợp đồng **hiện hành**, không phải lời khuyên giữ lỗi mãi. Nếu thêm validation clock, hãy nêu đó là **thay đổi hành vi** và có test riêng.

Tương tự, đoạn code không xử lý transaction/outbox; nếu `save` thành công nhưng `publish` thất bại, đơn có thể đã bị hủy dù event chưa được gửi. Move Method **không tự sửa rủi ro này**.

## 4. Sau Move Method: Order sở hữu quy tắc trạng thái, service sở hữu I/O

Một cách phân chia trách nhiệm là đưa thao tác `cancel(nowMs)` vào **Order**. Service tiếp tục giữ repository, clock và publisher, cũng như xác định luồng thực thi. Entity không tự tải, tự lưu hay gửi event.

### 4.1. Order là nơi bảo vệ bất biến hủy đơn

```ts
class Order {
  private constructor(
    readonly id: string,
    readonly placedAtEpochMs: number,
    private status: OrderStatus
  ) {}

  // Trong ví dụ, dữ liệu repository đã được kiểm chứng hợp lệ.
  static restore(record: Readonly<OrderRecord>): Order {
    return new Order(
      record.id,
      record.placedAtEpochMs,
      record.status
    );
  }

  cancel(nowMs: number): void {
    if (this.status !== "PLACED") {
      throw new Error("Order is not cancellable");
    }
    if (nowMs - this.placedAtEpochMs > CANCELLATION_WINDOW_MS) {
      throw new Error("Cancellation window expired");
    }

    this.status = "CANCELLED";
  }

  snapshot(): OrderRecord {
    return {
      id: this.id,
      placedAtEpochMs: this.placedAtEpochMs,
      status: this.status
    };
  }
}
```

**Điều không thay đổi:** cùng thứ tự hai điều kiện, cùng toán tử `>`, cùng lỗi và cùng cập nhật `status` **sau khi cả hai điều kiện được thỏa**. `cancel()` không truy cập database, event bus hoặc clock toàn cục; thời điểm được truyền **một lần** qua tham số.

**Điều đã cải thiện:** caller không thể yêu cầu entity hủy bằng cách tự gán `status` qua một API public bình thường. Các caller có thể tái sử dụng `order.cancel(nowMs)` để giữ cùng quy tắc. Không tạo cặp `setStatus()` và `getStatus()` rồi để service tiếp tục tự quyết định; như vậy chỉ đổi cú pháp chứ chưa đặt lại trách nhiệm.

`private` trong TypeScript là hàng rào ở **compile time**, không phải cơ chế an ninh chống JavaScript độc hại. Trong hệ thống thực, cần kiểm soát API tại ranh giới module, validation runtime và quyền truy cập từ client. `snapshot()` trả một object mới với ba field primitive, nên caller sửa snapshot không sửa entity trong ví dụ; nếu chứa object/mảng lồng nhau, cần xem khả năng copy sâu hoặc dữ liệu bất biến.

### 4.2. Service sau Move Method vẫn có trách nhiệm rõ

```ts
class CancelOrderServiceAfter {
  constructor(
    private readonly repo: OrderRepository,
    private readonly publisher: OrderEventPublisher,
    private readonly clock: Clock
  ) {}

  async cancel(orderId: string): Promise<void> {
    const order = Order.restore(await this.repo.load(orderId));
    const nowMs = this.clock.nowEpochMs();

    order.cancel(nowMs);
    await this.repo.save(order.snapshot());

    await this.publisher.publish({
      type: "OrderCancelled",
      orderId: order.id,
      cancelledAtEpochMs: nowMs
    });
  }
}
```

Phiên bản này giữ trình tự:

```text
load(orderId)
  -> lấy nowMs một lần
  -> Order.cancel(nowMs) [kiểm tra trạng thái, thời hạn, mutate]
  -> save(snapshot)
  -> publish(OrderCancelled)
  -> resolve
```

Nếu `order.cancel()` ném lỗi, **không** save và **không** publish. Nếu save lỗi, **không** publish. Nếu publish lỗi sau save, trạng thái đã được lưu theo giả định của repository. Bản mới **không hứa bảo đảm nhất quán giữa database và event bus** mà code trước không có.

Không phải mọi thiết kế cần tách entity và application service theo đúng số class này. Điều quan trọng là ranh giới **quy tắc biến đổi trạng thái** được sở hữu bởi domain model, còn **I/O và thời điểm tổ chức tác dụng phụ** được quản lý ở use case.

### 4.3. Ma trận trách nhiệm trước và sau

| Trách nhiệm | Trước Move Method | Sau Move Method |
| --- | --- | --- |
| Kiểm tra `status === "PLACED"` | `CancelOrderServiceBefore` | `Order.cancel()` |
| Kiểm tra giới hạn 24 giờ | `CancelOrderServiceBefore` | `Order.cancel(nowMs)` |
| Cập nhật trạng thái `CANCELLED` | Service sửa record | Order sửa trạng thái nội tại |
| Load/save record | Repository được service gọi | **Không đổi:** service gọi repository |
| Lấy thời điểm hiện tại | Clock được service gọi | **Không đổi:** service gọi clock |
| Phát event sau save | Service | **Không đổi:** service |
| Áp authorization cho người gọi | Ngoài ví dụ, ở boundary/use case tin cậy | **Không tự chuyển vào Order** nếu cần identity/quyền ngoài |
| Kiểm soát transaction và retry | Chưa xử lý trong ví dụ | Chưa xử lý; cần thiết kế riêng |
| Mapping ORM/JSON | Repository/adapter | Repository/adapter; cần bảo đảm snapshot tương thích |

Điều mong đợi không phải entity chứa nhiều method hơn, mà là **những thay đổi liên quan trạng thái đơn cùng có một chủ sở hữu** và **không tạo phụ thuộc ngược từ domain sang hạ tầng**.

### 4.4. Sơ đồ lớp và luồng phụ thuộc

```mermaid
flowchart LR
    API["HTTP/API Adapter"] --> S["CancelOrderService"]
    S --> R["OrderRepository"]
    S --> C["Clock"]
    S --> P["OrderEventPublisher"]
    R --> REC["OrderRecord - DTO"]
    S --> O["Order - domain owner"]
    O --> INV["cancel(nowMs): bảo vệ bất biến"]
    O --> SNAP["snapshot(): record mới"]
    SNAP --> R
```

Không có mũi tên từ `Order` đến repository, publisher hay API adapter. Sơ đồ không nói rằng domain luôn phải không phụ thuộc bất kỳ abstraction nào; nó nhấn mạnh **tách yêu cầu hạ tầng khỏi luật trạng thái cục bộ** trong ca cụ thể này.

## 5. Kiểm chứng kết quả và lỗi bằng Vitest

Một refactoring cần **behavior baseline** được xác nhận trước khi di chuyển mã. Với ví dụ, ta dùng Vitest, fake repository, fake clock và fake publisher. Mục tiêu là chạy **cùng bộ test hợp đồng** cho hai phiên bản Service mà không cần database hoặc message broker thật.

### 5.1. Fixture quan sát I/O, trạng thái lưu và lỗi

```ts
import { describe, expect, it } from "vitest";

type FailurePoint = "load" | "save" | "publish" | undefined;

function createFixture(
  initial: OrderRecord,
  nowMs: number,
  failure?: FailurePoint
) {
  let stored = { ...initial };
  const trace: string[] = [];
  const events: CancelledEvent[] = [];

  const repo: OrderRepository = {
    async load(id) {
      trace.push("load");
      if (failure === "load") throw new Error("Load failed");
      if (id !== stored.id) throw new Error("Order not found");
      return { ...stored };
    },
    async save(record) {
      trace.push("save");
      if (failure === "save") throw new Error("Save failed");
      stored = { ...record };
    }
  };

  const clock: Clock = {
    nowEpochMs() {
      trace.push("clock");
      return nowMs;
    }
  };

  const publisher: OrderEventPublisher = {
    async publish(event) {
      trace.push("publish");
      if (failure === "publish") throw new Error("Publish failed");
      events.push({ ...event });
    }
  };

  return {
    repo,
    publisher,
    clock,
    trace,
    events,
    stored: () => ({ ...stored })
  };
}

const placedAtMs = Date.parse("2025-03-01T12:00:00.000Z");

const startingOrder: OrderRecord = {
  id: "ORDER-100",
  placedAtEpochMs: placedAtMs,
  status: "PLACED"
};
```

Fixture **cố ý trả bản sao** ở `load()` và lưu **bản sao** ở `save()`. Đây không phải mô phỏng mọi ORM, mà là baseline khớp giả định của ca nghiên cứu. Nếu repository thực có identity map, unit of work, dirty checking hoặc save theo patch, phải bổ sung test ở đúng adapter thực.

### 5.2. Chạy một contract suite trên hai phiên bản

```ts
const serviceVersions = [
  { name: "before", Service: CancelOrderServiceBefore },
  { name: "after", Service: CancelOrderServiceAfter }
] as const;

describe.each(serviceVersions)(
  "CancelOrderService $name contract",
  ({ Service }) => {
    it("hủy trong thời hạn, lưu trước rồi mới publish", async () => {
      const nowMs = placedAtMs + 2 * 60 * 60 * 1000;
      const f = createFixture(startingOrder, nowMs);
      const service = new Service(f.repo, f.publisher, f.clock);

      await service.cancel("ORDER-100");

      expect(f.stored().status).toBe("CANCELLED");
      expect(f.trace).toEqual(["load", "clock", "save", "publish"]);
      expect(f.events).toEqual([
        {
          type: "OrderCancelled",
          orderId: "ORDER-100",
          cancelledAtEpochMs: nowMs
        }
      ]);
    });

    it("đúng 24 giờ vẫn cho hủy", async () => {
      const f = createFixture(
        startingOrder,
        placedAtMs + CANCELLATION_WINDOW_MS
      );
      const service = new Service(f.repo, f.publisher, f.clock);

      await service.cancel("ORDER-100");

      expect(f.stored().status).toBe("CANCELLED");
      expect(f.events).toHaveLength(1);
    });

    it("quá 24 giờ 1 ms thì không lưu hoặc publish", async () => {
      const f = createFixture(
        startingOrder,
        placedAtMs + CANCELLATION_WINDOW_MS + 1
      );
      const service = new Service(f.repo, f.publisher, f.clock);

      await expect(service.cancel("ORDER-100"))
        .rejects.toThrow("Cancellation window expired");

      expect(f.stored().status).toBe("PLACED");
      expect(f.trace).toEqual(["load", "clock"]);
      expect(f.events).toEqual([]);
    });

    it.each(["DRAFT", "SHIPPED", "CANCELLED"] as const)(
      "trạng thái %s bị từ chối",
      async status => {
        const f = createFixture(
          { ...startingOrder, status },
          placedAtMs + 1000
        );
        const service = new Service(f.repo, f.publisher, f.clock);

        await expect(service.cancel("ORDER-100"))
          .rejects.toThrow("Order is not cancellable");

        expect(f.trace).toEqual(["load", "clock"]);
        expect(f.events).toEqual([]);
        expect(f.stored().status).toBe(status);
      }
    );
  }
);
```

Điểm biên `24 giờ` và `24 giờ + 1 ms` phát hiện một refactoring vô tình đổi `>` thành `>=` hoặc đổi thứ tự điều kiện. Test trace giúp nhận ra chuyển `clock.nowEpochMs()` lên trước `load`, bỏ `await save` hoặc publish trước save, những khác biệt mà test chỉ kiểm tra status không thấy.

### 5.3. Test từng đường lỗi từ dependency

```ts
describe.each(serviceVersions)(
  "CancelOrderService $name failures",
  ({ Service }) => {
    it("load lỗi thì không đọc clock, lưu hay publish", async () => {
      const f = createFixture(startingOrder, placedAtMs, "load");
      const service = new Service(f.repo, f.publisher, f.clock);

      await expect(service.cancel("ORDER-100"))
        .rejects.toThrow("Load failed");

      expect(f.trace).toEqual(["load"]);
      expect(f.events).toEqual([]);
    });

    it("save lỗi thì không phát event", async () => {
      const f = createFixture(startingOrder, placedAtMs, "save");
      const service = new Service(f.repo, f.publisher, f.clock);

      await expect(service.cancel("ORDER-100"))
        .rejects.toThrow("Save failed");

      expect(f.trace).toEqual(["load", "clock", "save"]);
      expect(f.stored().status).toBe("PLACED");
      expect(f.events).toEqual([]);
    });

    it("publish lỗi sau save vẫn giữ trạng thái đã lưu", async () => {
      const f = createFixture(startingOrder, placedAtMs, "publish");
      const service = new Service(f.repo, f.publisher, f.clock);

      await expect(service.cancel("ORDER-100"))
        .rejects.toThrow("Publish failed");

      expect(f.trace)
        .toEqual(["load", "clock", "save", "publish"]);
      expect(f.stored().status).toBe("CANCELLED");
      expect(f.events).toEqual([]);
    });
  }
);
```

Test cuối **không khẳng định đây là kiến trúc bảo đảm giao sự kiện**; nó mô tả đúng một rủi ro đã có. Nếu hệ thống cần event không mất sau khi lưu, có thể phải dùng **transactional outbox**, cơ chế phát lại/idempotency hoặc thiết kế giao dịch khác, kèm integration test riêng. Không nên lén thay đổi semantics đó trong PR chỉ chuyển method.

### 5.4. Test riêng ranh giới entity sau khi chuyển

```ts
describe("Order domain responsibility", () => {
  it("cancel cập nhật trạng thái bằng một hành vi có nghĩa", () => {
    const order = Order.restore(startingOrder);

    order.cancel(placedAtMs + 1000);

    expect(order.snapshot()).toEqual({
      ...startingOrder,
      status: "CANCELLED"
    });
  });

  it("không mutate khi vượt cửa sổ hủy", () => {
    const order = Order.restore(startingOrder);

    expect(() =>
      order.cancel(placedAtMs + CANCELLATION_WINDOW_MS + 1)
    ).toThrow("Cancellation window expired");

    expect(order.snapshot().status).toBe("PLACED");
  });

  it("snapshot không làm lộ đường sửa trạng thái của entity", () => {
    const order = Order.restore(startingOrder);
    const exported = order.snapshot();

    exported.status = "SHIPPED";

    expect(order.snapshot().status).toBe("PLACED");
  });
});
```

Entity test giúp khẳng định **quy tắc đã ở nơi mới và được bảo vệ tại đó**. Nhưng entity test **không thay thế** contract test của application service, vì thứ tự load/save/publish và lỗi hạ tầng vẫn thuộc service.

### 5.5. Không so hai phiên bản bằng một expected chung được tạo từ code mới

Một test chỉ viết:

```ts
// Không đủ để chứng minh nghiệp vụ đúng nếu cả hai cùng sai.
expect(afterResult).toEqual(beforeResult);
```

có thể so khớp hai implementation cùng dùng công thức sai. Khi chuyển method, nên có **expected độc lập** từ hợp đồng đã xác nhận (ví dụ 24 giờ còn cho hủy, 24 giờ + 1 ms không), test caller và trace. Khi hợp đồng trước có bug, cần **test mô tả bug trước, test mong muốn sau** với phạm vi sửa lỗi được nêu rõ.

## 6. Xác minh trách nhiệm: lớp nào có quyền quyết định điều gì?

Kỹ thuật Move Method là một quyết định về **quyền sở hữu quy tắc**, không phải thao tác copy/paste thuần túy. Sau khi chuyển, review từng class bằng những câu hỏi sau.

### 6.1. Domain object có sở hữu đúng bất biến cục bộ không?

`Order.cancel(nowMs)` dùng các field thuộc Order để bảo vệ **quy tắc chuyển trạng thái** và thay đổi `status`. Đây là nơi hợp lý nếu nghiệp vụ coi Order/aggregate là chủ sở hữu vòng đời hủy. Hành vi liên quan có cùng **lý do thay đổi**.

Tuy nhiên, nếu chính sách hủy khác nhau theo hãng vận chuyển, loại hàng, hợp đồng người bán hoặc yêu cầu đối soát nhiều aggregate, toàn bộ quyết định có thể không thuộc một Order đơn lẻ. Khi đó có thể cần:

- `CancellationPolicy` nhận dữ liệu rõ nghĩa và trả quyết định.
- Application/domain service tải các nguồn cần thiết.
- `Order.cancel(...)` chỉ thực hiện chuyển trạng thái hợp lệ sau khi có kết quả của policy.
- Transaction/unit of work phù hợp để bảo vệ thay đổi.

Không nên nhét payment gateway, API client và repository vào entity chỉ vì phương thức liên quan tới Order.

### 6.2. Application service còn đảm nhiệm điều phối đúng không?

Service nên nói rõ luồng use case: lấy record, lấy thời điểm, yêu cầu entity thực hiện hành vi, lưu, phát event theo hợp đồng. Một service chỉ gọi vài phương thức không phải “thừa” nếu nó quản lý **ranh giới tác dụng phụ và giao dịch**.

Ngược lại, một service có hàng chục `if (order.status === ...)` và tự gán trạng thái ở nhiều nhánh có thể cho thấy quy tắc chưa được chuyển về owner. Mục tiêu là tránh cả hai thái cực:

- **Anemic domain model:** entity chỉ có getters/setters, toàn bộ quy tắc ở service.
- **God entity:** entity biết cả database, auth, email, payment, billing, vận chuyển và UI.

### 6.3. Repository/adapter có còn chỉ giữ trách nhiệm lưu trữ?

Repository biết **cách** đọc/ghi state. Nó có thể cần mapping, concurrency token, transaction hoặc tối ưu truy vấn, nhưng không nên trở thành nơi duy nhất áp “chỉ đơn PLACED mới được hủy” nếu quy tắc này thuộc aggregate. Việc di chuyển rule vào lớp ORM không phải lúc nào cũng đúng: nếu ORM entity là DTO kỹ thuật với lazy loading, cân nhắc domain model và mapper riêng.

### 6.4. Publisher và thời điểm vẫn do ai sở hữu?

Publisher gửi sự kiện; service quyết định **khi nào gửi**. Nếu `Order.cancel()` muốn tạo một **domain event thuần dữ liệu**, có thể cân nhắc trả event hoặc ghi nhận event nội bộ để application service/outbox xử lý. Nhưng không mặc định đưa một `EventBus` vào entity và gọi nó ngay trong method miền.

Việc **điều phối event sau commit** là hợp đồng xuyên ranh giới; di chuyển một method không làm bảo đảm ấy tự xuất hiện.

## 7. Ma trận method–field–reason to change trước khi Move Method

Để tránh chuyển theo cảm tính, có thể lập một bảng ngắn:

| Method hoặc bước | Field/data chính | Dependency khác | Lý do thay đổi | Nơi phù hợp |
| --- | --- | --- | --- | --- |
| Kiểm tra `status === PLACED` | `Order.status` | Không | Quy tắc vòng đời Order | Order |
| Kiểm tra giới hạn 24 giờ | `placedAtEpochMs`, `nowMs` | Chính sách thời hạn có thể đổi | Quy tắc hủy Order hoặc CancellationPolicy | Order/Policy |
| Đổi `status = CANCELLED` | `Order.status` | Không | Chuyển trạng thái aggregate | Order |
| Lấy thời điểm hiện tại | Không thuộc Order | Clock | Hạ tầng/time source | Application service |
| Load/save | OrderRecord | Database/ORM | Persistence schema và transaction | Repository/service |
| Publish `OrderCancelled` | Event data | Broker/outbox | Hợp đồng tích hợp | Application service/outbox |
| Xác thực người dùng được hủy | Identity, quyền, ownership | Authz/policy | Security và use case | Boundary/service/policy |
| Hoàn tiền khi hủy | Order + payment state | Payment gateway/ledger | Payment/compensation | Use case/domain policy riêng |

**Câu hỏi then chốt:** nếu thay quy tắc 24 giờ thành 12 giờ thì class nào phải sửa? Nếu thay message broker hoặc ORM thì `Order.cancel()` có bị sửa không? Một ranh giới hợp lý thường giúp hai loại thay đổi này độc lập hơn.

Không có “số dòng đọc field” hay chỉ số nào một mình quyết định owner đúng. Bằng chứng đến từ **ngữ nghĩa, vòng đời, lý do thay đổi và test**.

## 8. Những hợp đồng dễ vỡ dù unit test xanh

### 8.1. ORM tracking và identity map

Ở ví dụ, `Order.restore(record)` tạo instance miền mới, `snapshot()` tạo record mới và `repo.save(record)` nhận theo giá trị. Nếu repository thực **track entity qua reference**, bước thay đổi này có thể làm ORM không phát hiện dirty field, hoặc mất các relation/lazy proxy cần thiết.

Cần xác minh:

- `load()` trả DTO rời hay managed entity?
- `save()` update theo ID, merge, dirty check hay insert?
- Version field, optimistic lock, updatedAt, audit fields có được giữ?
- Mapping status/enum và nullable fields có giữ nguyên schema?
- Có caller khác đang giữ reference tới record cũ và mong nó bị mutate?
- Transaction có bao gồm load và save theo cùng unit of work không?

Nếu câu trả lời khác giả định, có thể cần **mapper/adapter hoặc phương án refactoring khác**. Không sửa ORM code ngoài phạm vi yêu cầu chỉ để làm entity “đẹp”.

### 8.2. Concurrency và race khi hai request cùng hủy

Hai request đọc cùng `PLACED`, cả hai gọi `order.cancel()` trên hai instance rồi save. **Cả hai có thể publish OrderCancelled** nếu không có kiểm soát đồng thời ở persistence. Việc chuyển logic vào Order chỉ bảo vệ invariant **trong một instance**, không tạo atomicity giữa hai instance.

Giải pháp tùy hệ thống:

- Optimistic concurrency/version field và compare-and-swap khi save.
- Transaction isolation/row lock hoặc lệnh update có điều kiện.
- Event/outbox và idempotency để ngăn publish trùng.
- Test integration với hai transaction hoặc request xen kẽ.

**Đây là bài toán độc lập** cần phát biểu rõ nếu đang phát sinh bug; không tuyên bố Move Method đã giải quyết.

### 8.3. Transaction, save và publish

Nếu `repo.save()` resolve khi dữ liệu mới chỉ **staged** trong transaction chưa commit, code gọi `publish()` ngay sau có thể làm consumer nhận event trước khi thấy Order đã bị hủy. Nếu publish thất bại sau commit, event có thể mất. Điều kiện “publish sau save” **không tự đồng nghĩa publish sau commit**.

Vì vậy, cần integration test về commit visibility, rollback và outbox theo hợp đồng hệ thống. Không đổi thứ tự publish/commit ngẫu nhiên trong cùng một thay đổi chỉ chuyển rule trạng thái.

### 8.4. Thời điểm đọc clock và chính sách thời gian

Nếu bản trước gọi clock **một lần sau load**, bản sau gọi `Date.now()` ngay trong `Order.cancel()` và lại gọi `Date.now()` khi publish, hai giá trị có thể khác nhau. Ở mốc 24 giờ, khoảng cách rất nhỏ cũng đủ thay đổi kết quả; event timestamp còn có thể khác thời điểm kiểm tra.

Truyền `nowMs` rõ nghĩa hoặc dùng domain policy với clock được kiểm soát. Nếu cần TimeZone, daylight-saving hoặc business calendar, dùng representation và rule tương ứng; ví dụ này dùng elapsed milliseconds, không có khái niệm “24 giờ theo lịch địa phương”.

### 8.5. Authorization và dữ liệu không tin cậy

`Order.cancel()` biết trạng thái và thời điểm, **không biết** người gọi có quyền hủy. Nếu trước khi chuyển, service kiểm tra tenant/owner ở adapter hoặc policy, phải bảo đảm đường kiểm tra ấy **không bị bỏ qua**. Không cho phép client trực tiếp gọi entity method và coi đây là xác thực.

Tương tự, dữ liệu JSON/JavaScript không tự được type-check. `restore()` trong ví dụ tin vào repository. Nếu đọc record từ nguồn không tin cậy, cần validation/hydration policy và test riêng. Thêm validation ở constructor khi trước đây không có có thể làm đường đọc dữ liệu lịch sử bắt đầu thất bại — đó là thay đổi hành vi cần quản lý.

### 8.6. API, serialization và compatibility

Việc thay `OrderRecord` bằng `Order` ở boundary có thể đổi hình dạng JSON (`status` có thể không enumerable, method không serialize), lỗi không đúng kiểu, hoặc làm mất field mà client đang dùng. Một hướng an toàn là **giữ DTO/contract ở biên**, dùng entity để bảo vệ quy tắc ở lõi và mapper rõ ràng.

Với public API đã phát hành, cần contract test, migration/deprecation và kiểm tra consumer ngoài repo, không chỉ unit test entity.

### 8.7. Lỗi và mutation chưa được rollback trong memory

`Order.cancel()` đặt `status = CANCELLED` trước khi `repo.save`. Nếu `save` lỗi, **instance Order trong memory** vẫn là CANCELLED, dù storage chưa cập nhật. Trong ví dụ, instance chỉ sống trong lời gọi nên không ảnh hưởng caller khác; nhưng một long-lived cache/shared entity có thể bị lệch.

Với event-sourced/ORM tracked aggregate hoặc session giữ entity lâu, cần thiết kế commit/rollback hoặc snapshot hợp lệ. Việc “move” thay owner của mutation nên khiến reviewer đặt câu hỏi về vòng đời instance.

## 9. Phản ví dụ: đưa cả service vào entity là đặt hành vi sai chỗ lần nữa

Một bản “after” nhìn có vẻ giàu domain method nhưng tạo coupling ngược:

```ts
// Phản ví dụ: Order biết quá nhiều về hạ tầng và vòng đời use case.
class OverloadedOrder {
  constructor(private readonly record: OrderRecord) {}

  async cancel(
    repo: OrderRepository,
    publisher: OrderEventPublisher,
    clock: Clock
  ): Promise<void> {
    // Validate, thay trạng thái, save và publish...
    // Gộp các trách nhiệm không chứng minh cùng owner.
  }
}
```

Rủi ro:

- Domain object cần mock repository/publisher để test điều kiện trạng thái đơn giản.
- Thay broker hoặc transaction làm thay entity, tăng coupling.
- Không rõ ai kiểm soát authorization, retry, idempotency, event delivery.
- Phát sinh vòng phụ thuộc nếu repository lại dùng entity/mapper.
- Có thể tạo **Large Class** mới thay vì giải quyết Misplaced Behavior.

Tốt hơn là **Move Method phần sở hữu trạng thái**, giữ side effects ở tầng thích hợp. Nếu workflow phức tạp, application service dài hơn vài dòng vẫn có thể là **điều phối đúng trách nhiệm**, không phải smell.

## 10. Khi nào không nên Move Method?

| Trường hợp | Vì sao không nên chuyển máy móc? | Lựa chọn khác |
| --- | --- | --- |
| **DTO/API payload chỉ chứa dữ liệu** | DTO không sở hữu vòng đời miền | Mapper, validator, domain entity/policy riêng |
| **Tính toán giữa nhiều aggregate** | Không object đơn lẻ nào sở hữu toàn bộ quy tắc | Domain service/policy có input rõ |
| **Report/query projection** | Đọc nhiều field để hiển thị không nhất thiết là Feature Envy | Query/read model hoặc hàm thuần |
| **Chọn chiến lược dựa trên tenant/sản phẩm** | Chính sách có vòng đời và owner ngoài entity | Strategy/policy được cung cấp cho use case |
| **Orchestration nhiều API/gateway** | Thứ tự I/O, retry, transaction thuộc use case | Application service và adapter |
| **Logic trùng cú pháp nhưng khác ngữ nghĩa** | Gộp sẽ buộc hai chính sách thay đổi cùng nhau | Giữ riêng, đặt tên/hợp đồng đúng |
| **Một method ngắn tự giải thích đã đúng nơi** | Không có vấn đề bảo trì thực tế | Có thể giữ nguyên |
| **ORM model được sinh tự động** | Sửa class generated có thể mất khi generate | Domain model/adapter hoặc rule phù hợp framework |

### Phân biệt “Move Method” với “đặt một hàm chung”

Nếu `formatOrderId()` chỉ nhận string và không cần trạng thái nội tại, một **hàm thuần** ở module đúng ngữ nghĩa có thể tốt hơn việc ép nó vào `Order`. Nếu một helper dùng cả Order lẫn Customer để tính quyền hoàn tiền, có thể là **domain policy**; việc đặt trong Order chỉ vì có trường `status` không tự đúng.

**Đặt hành vi gần dữ liệu** là một nguyên tắc để suy luận, không phải yêu cầu mọi code phải theo object-oriented style.

## 11. Quy trình kiểm chứng từng bước sau khi di chuyển hành vi

```mermaid
flowchart TD
    A["Thấy hành vi ở lớp lạ"] --> B["Tìm caller, field đọc/ghi, side effects"]
    B --> C["Xác định bất biến và người sở hữu"]
    C --> D{"Có đủ bằng chứng về trách nhiệm?"}
    D -- "Chưa" --> E["Xem use case, hợp đồng, test, lịch sử"]
    E --> C
    D -- "Có" --> F["Viết bảng hợp đồng trước/sau"]
    F --> G["Khóa behavior bằng test biên và trace"]
    G --> H["Move Method phần logic thuộc owner"]
    H --> I["Giữ orchestration và I/O ở service"]
    I --> J["Chạy test class và service"]
    J --> K["Kiểm tra ORM, transaction, API, concurrency"]
    K --> L{"Hành vi đúng và trách nhiệm rõ?"}
    L -- "Không" --> M["Sửa ranh giới / hoàn tác thay đổi nhỏ"]
    M --> H
    L -- "Có" --> N["Chuyển caller và bỏ đường sửa trực tiếp"]
```

### Bước 1 — Ghi rõ vấn đề và lý do thay đổi

Ví dụ: “Ba caller kiểm tra và cập nhật `Order.status` theo cùng một quy tắc; thay thời hạn hủy phải sửa nhiều nơi.” Đây là giả thuyết có thể kiểm chứng, tốt hơn câu “service có nhiều if nên chuyển vào entity”.

### Bước 2 — Lập bản đồ dữ liệu, hành vi và dependency

Với mỗi method, ghi **trường nào được đọc/ghi**, nguồn ngoài nào được sử dụng, thời điểm đọc và side effects. Đánh dấu phần nào là **bất biến nội tại** và phần nào cần nhiều thành phần. Nếu một method phụ thuộc nhiều dữ liệu ngoài, cân nhắc policy hoặc service riêng.

### Bước 3 — Chốt contract, bao gồm lỗi và thứ tự

Ghi table cho status, thời hạn, boundary, lỗi, số lần gọi, transaction và event. Xác nhận với yêu cầu nghiệp vụ/contract thay vì chỉ tin implementation cũ. Những giới hạn/bất thường của implementation cũ phải được **nêu riêng**, không lén sửa trong một refactoring được quảng cáo là bảo toàn hành vi.

### Bước 4 — Viết characterization test và test ranh giới

Dùng test baseline từ expected độc lập. Với case hủy đơn, kiểm tra đúng 24 giờ, 24 giờ + 1 ms, các trạng thái không hợp lệ, lỗi load/save/publish và trace. Nếu test phát hiện bug cũ, tạo test regression cho hợp đồng mong muốn trong thay đổi xử lý bug riêng.

### Bước 5 — Move một quy tắc có chủ sở hữu rõ

Chuyển check và mutation vào `Order.cancel()`; không đưa repo/publisher/clock vào entity. Đảm bảo không vô tình mở đường gọi `setStatus()` public làm caller vượt qua invariant. Nếu cần tương thích API cũ, dùng adapter có mục tiêu và lộ trình migration, không duy trì hai nguồn policy lâu dài.

### Bước 6 — Kiểm tra các lớp sau Move Method

- **Order:** chỉ biết trạng thái và quy tắc của chính nó?
- **Service:** luồng load → thời điểm → domain → save → publish còn rõ?
- **Repository:** contract save và identity có đúng khi dùng snapshot?
- **Publisher:** chỉ nhận event sau điều kiện đã thỏa và sau save theo hợp đồng?
- **Controller/adapter:** authorization, mapping lỗi và JSON có giữ nguyên?
- **Integration boundary:** transaction/outbox/concurrency có được kiểm chứng nếu cần?

### Bước 7 — So sánh tình huống thay đổi giả định

Hỏi:

- Đổi thời hạn hủy 24 giờ thành 12 giờ: phải sửa ở đâu?
- Đổi database từ ORM A sang ORM B: entity có bị sửa không?
- Đổi broker: domain method có bị sửa không?
- Thêm trạng thái `DELIVERED`: còn chỗ nào tự gán status?
- Cần xác minh chủ đơn: authorization nằm ở đâu?
- Hai yêu cầu hủy cùng lúc: save có đảm bảo chỉ một thành công không?

Ranh giới tốt giúp **những quyết định khác lý do thay đổi không dính nhau một cách vô ích**. Nhưng không biến một entity nhỏ thành registry của mọi policy tương lai.

### Bước 8 — Đọc diff và xem “trách nhiệm đã chuyển hết chưa?”

Nếu service vẫn có `if (order.status === "PLACED")` rồi gọi `order.cancel()`, có thể đang **lặp cùng một rule** ở hai nơi. Nếu các caller khác vẫn có thể sửa `status` trực tiếp, Move Method chưa bảo vệ invariant. Nếu entity mới phải import repository, có thể đã chuyển quá nhiều. Cần kiểm kê **call sites thực tế**, không chỉ nhìn method vừa sửa.

## 12. Một số bài kiểm tra hợp đồng thường bị bỏ sót

### 12.1. Method trả về giá trị hay mutate đối tượng?

Trước refactor, helper `approve(order)` có thể trả một **record mới** và không mutate input. Chuyển vào `order.approve()` rồi đổi sang mutation có thể phá caller đang dựa vào tính bất biến. Phải ghi rõ **postcondition và aliasing**, kể cả khi kết quả JSON hiển thị giống nhau.

### 12.2. Lỗi có được ném ở cùng thời điểm không?

Chuyển validation vào constructor hoặc `restore()` có thể khiến **load xong là throw** trước khi service gọi `clock`, thay vì chỉ throw khi thực hiện `cancel`. Loại lỗi, lời gọi hạ tầng và khả năng bắt lỗi ở caller có thể đổi. Giữ validation đúng ranh giới hoặc chủ động thông báo thay đổi hợp đồng.

### 12.3. Có chuyển mất tính idempotent không?

Nếu trước đó hủy một đơn đã CANCELLED là no-op, nhưng method mới throw `Order is not cancellable`, hợp đồng đã đổi; ngược lại cũng vậy. Ví dụ bài này từ chối trạng thái CANCELLED, vì vậy test phải xác nhận rõ. Đừng suy idempotency từ tên `cancel`.

### 12.4. Dữ liệu “hiện tại” có đúng phiên bản không?

Một thay đổi chính sách có thể khiến các đơn lịch sử cần thời hạn khác, hoặc một status bị migrate. `Order.cancel(nowMs)` có thể cần tham số policy/version hoặc snapshot, không tự dùng hằng số hiện hành cho mọi dữ liệu. Điều này là **quyết định nghiệp vụ** phải có bằng chứng; không mặc định Move Method khôi phục lịch sử.

### 12.5. Có làm mất contract khi publish event không?

Event type, `orderId`, timestamp, số event, thứ tự và delivery guarantee là hợp đồng cho consumer. Nếu sau Move Method entity tạo event với tên khác hoặc service publish hai lần, integration test có thể phát hiện thứ mà unit test Order không phát hiện.

### 12.6. Test giả có che đi vấn đề thật không?

Fake repository trong bài dùng bản sao và save trực tiếp. Nó không mô phỏng lock, transaction, ORM proxy hoặc schema cũ. Unit test xanh là **một phần bằng chứng**, không cho phép suy rằng persistence migration và concurrency đã an toàn. Test tích hợp phải phản ánh công nghệ/kiến trúc thực tế khi rủi ro liên quan.

## 13. Chỉ số hỗ trợ đánh giá sau Move Method

| Tín hiệu | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| Số caller tự sửa trực tiếp `Order.status` | Mức độ bypass bất biến | DTO/ORM mapper có thể có lý do ghi field |
| Số nơi cùng kiểm tra cửa sổ hủy | Duplicate Code/Shotgun Surgery | Các kênh có thể có chính sách hủy khác nhau |
| Cohesion của Order và service | Ranh giới trách nhiệm có rõ hơn không | LCOM/chỉ số cấu trúc không hiểu nghiệp vụ |
| Số dependency của entity | Có đang kéo hạ tầng vào domain? | Một dependency hợp lệ không tự là smell |
| Số mock cần cho domain unit test | Testability của quy tắc thuần | Không phải mọi mock đều xấu |
| Số file phải sửa khi đổi quy tắc 24 giờ | Phân tán policy | Thay contract có thể hợp lệ chạm nhiều tầng |
| Số regression trong lỗi và I/O trace | Hành vi có bị đổi ngoài ý muốn? | Test chưa đủ có thể bỏ sót race/ORM |
| Độ ổn định của event/API consumers | Tác động tương thích sau refactor | Không có báo lỗi chưa chắc consumer đều an toàn |
| Lịch sử PR và nguyên nhân bug | Bằng chứng thực tế về chi phí bảo trì | Các commit trùng nhau chưa chứng minh chung một lý do thay đổi |

Không dùng KPI **“di chuyển được bao nhiêu method”** hay **“service còn bao nhiêu dòng”**. Thành công là **quy tắc có chủ sở hữu rõ, trách nhiệm độc lập không bị trộn và thay đổi hành vi được kiểm soát bằng hợp đồng/test**.

## 14. Bài tập vận dụng

### Bài tập A — Phân loại phần nên Move Method

`CheckoutService.cancelOrder()` đọc `Order.status`, `Order.placedAt`, cập nhật trạng thái, lưu DB và gửi email. Hãy lập hai nhóm: quy tắc nên đưa về `Order` và hành vi nên ở service/adapter.

*Gợi ý:* Kiểm tra cửa sổ hủy và chuyển trạng thái thuộc candidate Order. Tải/lưu, gửi email và điều phối transaction thuộc use case/hạ tầng. Nếu policy phụ thuộc bên vận chuyển hoặc quyền truy cập, xem xét policy/service ngoài.

### Bài tập B — Kiểm thử điều kiện biên

Hợp đồng cho phép hủy trong vòng **24 giờ kể từ khi đặt, tính cả đúng mốc 24 giờ**. Một PR đổi `> CANCELLATION_WINDOW_MS` thành `>= CANCELLATION_WINDOW_MS`. Vì sao test “hủy sau 1 giờ” vẫn xanh và bạn thêm test gì?

*Gợi ý:* Kiểm tra `placedAt + 24h` được phép, `placedAt + 24h + 1ms` bị từ chối; dùng Clock cố định để không phụ thuộc thời gian chạy test.

### Bài tập C — Save trước hay publish trước?

Sau Move Method, một developer viết `await publisher.publish(event)` rồi `await repo.save(snapshot)` vì muốn “gửi sự kiện sớm”. Kết quả trạng thái ở happy path vẫn CANCELLED. Hợp đồng nào đã đổi?

*Gợi ý:* Trình tự tác dụng phụ; consumer có thể đọc record chưa lưu. Nếu save lỗi, event đã gửi sai. Viết fake trace và integration test theo transaction/broker; không tự đổi thứ tự trong refactoring thuần.

### Bài tập D — ORM theo reference

Repository cũ trả managed entity và ORM tự dirty-check, nhưng bản mới dùng `Order.restore()` rồi trả `snapshot()` không đi qua entity tracked. Unit test với fake clone vẫn xanh, production không cập nhật DB. Cần làm gì?

*Gợi ý:* Đọc contract thực của ORM/repository, mapping ID/version và cách save. Có thể cần mapper hoặc save explicit theo giá trị/patch. Integration test là bắt buộc với thay đổi persistence semantics.

### Bài tập E — Chính sách xuyên nhiều đối tượng

Quyết định hủy đơn cần kiểm tra `Order.status`, số lần vận chuyển thất bại, trạng thái thanh toán và chính sách người bán. Có nên chuyển toàn bộ vào `Order.cancel()`?

*Gợi ý:* Chưa chắc. Phần bất biến nội tại của Order có thể ở Order; quyết định liên aggregate hoặc chính sách đối tác có thể ở CancellationPolicy/domain service được application service điều phối. Tránh entity gọi mọi gateway.

### Bài tập F — Hai request đồng thời

Hai request cùng đọc `PLACED`, cả hai gọi `Order.cancel()` và cả hai publish event. Nếu domain method đã đúng thì còn lỗi ở đâu?

*Gợi ý:* Bảo vệ trạng thái trong từng instance không đủ. Cần optimistic locking, transaction có điều kiện, idempotency/outbox và integration test hai request cùng lúc.

### Bài tập G — Mất kiểm tra authorization

Trước đó service chỉ cho chủ đơn hủy. Sau khi Move Method, controller gọi trực tiếp `Order.cancel(nowMs)` mà không xác thực người dùng. Đây có phải cải thiện vì “đưa behavior về đúng entity” không?

*Gợi ý:* Không. Quyền truy cập thuộc trusted boundary/application policy; di chuyển bất biến trạng thái không cho phép bỏ authorization. Test cả owner, người dùng khác tenant và dữ liệu không tin cậy theo threat model.

### Bài tập H — DTO có nhất thiết phải có hành vi không?

Một class `OrderResponseDto` chỉ chứa `id`, `status`, `totalCents` để serialize ra HTTP. Reviewer yêu cầu thêm `cancel()` vì “Data Class smell”. Bạn phản biện thế nào?

*Gợi ý:* DTO cố ý là hợp đồng chuyển dữ liệu; domain entity/aggregate mới là ứng viên bảo vệ bất biến. Chọn nơi đặt hành vi theo **vòng đời và trách nhiệm**, không theo số getter/setter.

### Bài tập I — Hai chính sách giống nhau nhưng khác chủ sở hữu

`Order.canCancel()` và `Subscription.canCancel()` đều đang kiểm tra `status === "ACTIVE"`. Có nên gom thành một hàm `canCancel(anything)`?

*Gợi ý:* Không đủ bằng chứng. Đơn và subscription có lý do thay đổi, trạng thái, thời hạn và side effects khác nhau. Chỉ chia sẻ primitive khi có ngữ nghĩa thật sự chung; tránh abstraction dựa vào trùng cú pháp.

### Mẫu phiếu review trước/sau Move Method

```text
Ứng viên:             CancelOrderService.cancel
Dấu hiệu:             Service đọc/ghi trạng thái Order trực tiếp
Trách nhiệm dữ liệu:  Order sở hữu status và placedAtEpochMs
Bất biến:             PLACED + trong 24 giờ mới được hủy
Hành vi chuyển:       Validate status/time và mutate thành CANCELLED
Hành vi giữ ngoài:    Load, clock, save, publish, auth/transaction
Hợp đồng kết quả:     Promise<void>, trạng thái sau save
Điều kiện biên:       24h cho phép; 24h+1ms bị từ chối
Lỗi:                  Status / expiry / load / save / publish
I/O trace:            load -> clock -> domain -> save -> publish
Ngữ nghĩa persistence: Repo load detached copy, save theo giá trị
API/event contract:   OrderCancelled, orderId, cancelledAtEpochMs
Phạm vi chưa giải:    Concurrency, atomic outbox, dữ liệu lịch sử
Test:                 Domain invariant + service contract + integration
Tiêu chí thành công:  Một owner cho luật trạng thái; I/O đúng ranh giới
Không làm:            Không tiện tay đổi business rule hoặc transaction
```

## Ghi nhớ

**Sau khi di chuyển hành vi, phải kiểm chứng cả hợp đồng lẫn trách nhiệm của từng lớp.** Chuyển quy tắc về nơi sở hữu dữ liệu có thể giảm Feature Envy, Duplicate Code và Shotgun Surgery, nhưng chỉ đúng khi nơi mới thực sự bảo vệ bất biến và không kéo theo hạ tầng không thuộc nó. Hãy kiểm tra **tiền điều kiện, trạng thái sau thay đổi, điều kiện biên, lỗi, thứ tự I/O, thời điểm đọc, identity, transaction, API/event và concurrency** bằng test trước/sau cùng bằng chứng hệ thống. Giữ điều phối ở application service, lưu trữ ở repository, tích hợp ở adapter và chính sách xuyên nhiều đối tượng ở nơi phù hợp. Refactoring tốt không phải đặt method trong một class trông “đúng tên” mà là **mỗi quy tắc có trách nhiệm rõ ràng, các lớp ít phụ thuộc không cần thiết và hành vi quan sát được không đổi ngoài ý muốn**.
