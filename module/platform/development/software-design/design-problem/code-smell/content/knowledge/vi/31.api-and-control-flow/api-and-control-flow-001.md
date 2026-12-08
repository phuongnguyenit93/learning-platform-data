# Nhận diện hàm truy vấn có tác dụng phụ gây bất ngờ

Một màn hình gọi `getOrder("ord-42")` để hiển thị thông tin đơn hàng. Nhưng bên trong hàm, hệ thống phát hiện đơn đã quá hạn, tự chuyển trạng thái sang `expired`, giải phóng tồn kho và phát event. Người gọi nghĩ mình chỉ đang **đọc dữ liệu**, trong khi lời gọi thực tế lại **thay đổi trạng thái nghiệp vụ**. Nếu trình duyệt tự tải lại, client retry hoặc một công cụ prefetch gọi endpoint này, hành động hết hạn đơn có thể xảy ra ngoài thời điểm mà người vận hành dự đoán.

Đây là vấn đề của **API và luồng xử lý**: tên và hợp đồng của hàm truy vấn không phản ánh tác dụng phụ mà nó gây ra. Một query có thể đọc database, gọi dịch vụ đọc hoặc cập nhật cache nội bộ; điều đáng lo là nó âm thầm thực hiện **thay đổi trạng thái nghiệp vụ, phát sinh giao dịch hoặc tác động bên ngoài** mà consumer không được báo trước.

Bài thuộc chương **API và luồng xử lý** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Trọng tâm của bài:

> **Một lời gọi truy vấn nên cho consumer biết nó đang đọc gì và những bảo đảm nào đi kèm. Nếu cần thay đổi trạng thái, hãy biểu diễn thay đổi đó bằng một command có tên, input, kết quả, lỗi và chính sách retry rõ ràng.**

Ta sẽ phân biệt query và command theo **Command-Query Separation (CQS)**, nhận diện side effect ẩn trong hàm `get`, getter và HTTP GET, tách truy vấn khỏi hành động hết hạn đơn hàng bằng TypeScript, rồi kiểm chứng bằng test của consumer và các tình huống lỗi/concurrency.

## 1. Query và command khác nhau ở ý định

Một API có thể được gọi từ controller, UI, job, scheduler hoặc module khác. Trước khi thiết kế method, hãy xác định **người gọi muốn biết điều gì hay muốn thay đổi điều gì**.

- **Query** yêu cầu thông tin. Nó trả dữ liệu để caller ra quyết định hoặc hiển thị.
- **Command** yêu cầu thực hiện một hành động. Nó có thể thay đổi trạng thái miền, ghi dữ liệu, gửi yêu cầu tới hệ thống ngoài hoặc phát sinh một sự kiện.

Ví dụ:

| Ý định | Tên API gợi ý | Hành vi mong đợi |
| --- | --- | --- |
| Xem chi tiết đơn | `getOrderDetails(id)` | Đọc dữ liệu đơn |
| Kiểm tra đơn đã hết hạn theo thời điểm | `isOrderExpired(id, asOf)` | Đọc và tính kết quả từ dữ liệu |
| Đánh dấu đơn hết hạn | `expireOrder(id)` | Thay trạng thái, giải phóng reservation theo hợp đồng |
| Xác nhận đơn | `confirmOrder(id)` | Thực hiện chuyển trạng thái có điều kiện |
| Lấy danh sách đơn | `listOrders(filter)` | Trả danh sách phù hợp |
| Hủy đơn | `cancelOrder(id, reason)` | Thực hiện hành động hủy |

Tên không tự bảo đảm hành vi. Một hàm tên `getOrder` vẫn có thể ghi database; một hàm tên `refreshOrder` có thể vừa đọc vừa cập nhật. **Hợp đồng và luồng gọi thực tế** mới là bằng chứng.

### 1.1. Command-Query Separation (CQS)

CQS là nguyên tắc tách lời gọi thành hai nhóm:

1. **Command** thay đổi trạng thái của hệ thống nhưng không được dùng như một phép truy vấn dữ liệu tùy ý.
2. **Query** trả về dữ liệu nhưng không làm thay đổi trạng thái nghiệp vụ mà caller không yêu cầu.

Trong dạng CQS nghiêm ngặt, command không trả dữ liệu truy vấn; trong ứng dụng thực tế, command thường trả một **kết quả thao tác** như `confirmed`, `not_found`, `pending` hoặc ID được tạo. Điều cần giữ là caller hiểu đây là **kết quả của hành động**, không nhầm nó với một query độc lập.

Ví dụ:

~~~ts
// Query: đọc thông tin.
const order = await getOrderDetails("ord-42");

// Command: yêu cầu thay đổi trạng thái.
const outcome = await expireOrder("ord-42");
~~~

Tách như vậy giúp người đọc thấy **điểm nào có thể thay đổi dữ liệu** và điểm nào chỉ cung cấp thông tin.

### 1.2. Query không nhất thiết phải là pure function

Một query có thể:

- Đọc database hoặc gọi một dịch vụ đọc;
- Thực hiện join, lọc, sắp xếp và tính toán projection;
- Đọc cache hoặc điền cache nội bộ;
- Ghi metric kỹ thuật hoặc audit log theo chính sách truy cập;
- Dùng thời điểm hiện tại hoặc dữ liệu snapshot được truyền vào.

Do đó, "query không có side effect" trong CQS chủ yếu nói tới **không thay đổi trạng thái nghiệp vụ mà consumer không yêu cầu**. Cache, metric và audit có thể là tác dụng phụ kỹ thuật hợp lệ, nhưng cần được quản lý để không làm thay đổi semantics, độ nhất quán hoặc quyền riêng tư một cách bất ngờ.

Một query đọc dữ liệu qua network vẫn là query nếu hợp đồng chỉ hứa trả dữ liệu. Ngược lại, một hàm thuần tính toán nhưng ghi vào object input vẫn có side effect dù không có I/O.

## 2. Side effect nào có thể gây bất ngờ?

Side effect là thay đổi quan sát được ngoài giá trị trả về. Không phải mọi side effect đều sai; vấn đề là **consumer không biết hoặc không chủ định yêu cầu nó**.

| Loại tác động | Ví dụ | Rủi ro khi ẩn trong query |
| --- | --- | --- |
| Ghi trạng thái miền | Chuyển đơn pending thành expired | Đọc dữ liệu lại làm thay đổi workflow |
| Thay đổi tồn kho | Giải phóng reservation hoặc trừ stock | Retry có thể làm thao tác lặp hoặc lệch số lượng |
| Giao dịch tài chính | Capture, refund hoặc authorize payment | GET/prefetch có thể gây tác động tiền |
| Phát event | `OrderExpired`, `PaymentCaptured` | Consumer khác phản ứng dù caller chỉ muốn đọc |
| Gửi thông báo | Email, SMS, webhook | Tải trang hoặc retry gửi nhiều lần |
| Tạo dữ liệu | `findOrCreate` tự insert nếu thiếu | Caller không biết đọc có thể tạo record |
| Sửa dữ liệu đầu vào | `sort()` trực tiếp array caller truyền vào | Các caller khác quan sát state đã đổi |
| Thay đổi quyền | Tự gia hạn session hoặc cấp quyền khi đọc | Khó audit và xác định điểm quyết định |
| Lazy initialization có ghi | Getter tự tạo default row hoặc file | Một phép truy cập thuộc tính tạo dữ liệu |
| Cập nhật cache | Cache miss làm ghi cache | Có thể ảnh hưởng hiệu năng/consistency; thường là chi tiết kỹ thuật nếu được kiểm soát |

### 2.1. Phân biệt tác động kỹ thuật và tác động nghiệp vụ

Một query có thể đọc database và ghi cache. Nếu cache là implementation detail, không thay đổi kết quả, quyền truy cập hay cam kết nhất quán, caller thường không cần biết. Nhưng nếu cache làm dữ liệu stale vượt quá hợp đồng hoặc một cache miss tạo record nghiệp vụ, tác động đã trở nên quan trọng.

Một endpoint đọc hồ sơ có thể cần ghi **audit log truy cập** theo yêu cầu bảo mật. Đây là tác động có chủ đích của hệ thống, nên được nêu trong contract/architecture và kiểm thử. Không nên xóa audit chỉ để giữ query "thuần".

### 2.2. Hỏi ba câu trước khi gọi một hàm

1. **Nó có thay đổi trạng thái nghiệp vụ không?** Có ghi order, reservation, balance, permission hay trạng thái payment không?
2. **Nếu gọi hai lần thì điều gì xảy ra?** Kết quả có giống nhau không, event/email có phát hai lần không, tài nguyên có bị giải phóng hai lần không?
3. **Nếu hệ thống gọi lại tự động thì có an toàn không?** Browser refresh, retry middleware, scheduler, cache, prefetch hoặc consumer khác có thể gọi lại không?

Nếu câu trả lời cho thấy có thay đổi trạng thái, hãy cân nhắc một command rõ ràng và quy tắc idempotency.

## 3. Dấu hiệu query đang che giấu command

Những tên sau thường gợi ý query:

- `get`, `find`, `load`, `list`, `search`;
- `read`, `fetch`, `lookup`;
- `is`, `has`, `can`, `count`;
- Getter như `order.status`, `customer.profile`.

Những tên sau thường gợi ý command:

- `create`, `update`, `save`, `delete`;
- `confirm`, `cancel`, `expire`, `release`;
- `reserve`, `capture`, `refund`, `publish`;
- `send`, `approve`, `revoke`.

Đây là **heuristic**, không phải luật dựa vào từ khóa. `getOrCreate` đã nói ngay trong tên rằng có thể tạo dữ liệu; `refreshCache` là một command kỹ thuật; `canCancel` có thể chỉ truy vấn khả năng hoặc có thể tự giữ chỗ nếu thiết kế sai.

### 3.1. Các dấu hiệu trong implementation

- Method `get/find/list` gọi `save/update/delete` trên repository;
- Một query gọi `publish`, `sendEmail`, `capture`, `releaseReservation`;
- Getter gọi network hoặc tự khởi tạo object có persistence;
- Hàm `isAvailable` vừa kiểm tra vừa giảm số lượng tồn kho;
- Hàm `findOrCreate` được dùng ở nơi caller nghĩ chỉ tìm;
- Query sử dụng `Date.now()` rồi tự chuyển state;
- Retry một query có thể tạo record, gửi event hoặc thực hiện side effect lần nữa;
- Test của query phải mock quá nhiều collaborator ghi dữ liệu;
- Controller dùng HTTP GET nhưng service phía sau thay đổi trạng thái.

Một số trường hợp có thể là thiết kế có chủ đích, chẳng hạn read-repair trong hệ phân tán. Khi đó cần **đặt tên, contract, observability và kiểm thử** để consumer không hiểu nhầm.

## 4. Ví dụ trước refactoring: getOrder tự hết hạn đơn

Giả sử một đơn hàng có các trạng thái:

- `pending`: đang chờ xác nhận;
- `confirmed`: đã xác nhận;
- `cancelled`: đã hủy;
- `expired`: đã hết hạn.

Một đơn `pending` có `expiresAtMs`. Khi thời điểm hiện tại lớn hơn hoặc bằng thời điểm hết hạn, workflow cần chuyển trạng thái sang `expired`, giải phóng reservation và ghi một event để các phần khác xử lý.

### 4.1. Model và các dependency

~~~ts
// order-before.ts
export type OrderStatus =
  | "pending"
  | "confirmed"
  | "cancelled"
  | "expired";

export type OrderRecord = {
  id: string;
  status: OrderStatus;
  expiresAtMs: number;
  reservationId: string;
};

export interface OrderRepository {
  findById(id: string): Promise<OrderRecord | undefined>;
  save(order: OrderRecord): Promise<void>;
}

export interface InventoryReservations {
  release(reservationId: string): Promise<void>;
}

export interface EventPublisher {
  publish(event: {
    type: "OrderExpired";
    orderId: string;
  }): Promise<void>;
}
~~~

Các interface này là port minh họa. Chúng chưa quy định transaction, idempotency hoặc bảo đảm publish; những điều đó sẽ được làm rõ ở command sau refactor.

### 4.2. Query gây tác động nghiệp vụ

~~~ts
// order-service-before.ts
import {
  type OrderRecord,
  type OrderRepository,
  type InventoryReservations,
  type EventPublisher,
} from "./order-before";

export class OrderServiceBefore {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory: InventoryReservations,
    private readonly events: EventPublisher
  ) {}

  async getOrder(id: string): Promise<OrderRecord | undefined> {
    const order = await this.orders.findById(id);
    if (!order) return undefined;

    if (
      order.status === "pending" &&
      order.expiresAtMs <= Date.now()
    ) {
      order.status = "expired";
      await this.orders.save(order);
      await this.inventory.release(order.reservationId);
      await this.events.publish({
        type: "OrderExpired",
        orderId: order.id,
      });
    }

    return order;
  }
}
~~~

Tên `getOrder` nói rằng đây là một truy vấn. Nhưng bên trong nó:

1. Đọc order;
2. Đọc đồng hồ hệ thống;
3. Đổi trạng thái order;
4. Ghi order;
5. Giải phóng reservation;
6. Phát event.

Caller không thể biết chỉ từ chữ ký rằng việc xem đơn có thể làm các tác động đó.

### 4.3. Vì sao điều này nguy hiểm?

**Tải lại trang có thể chạy workflow.** Một client gọi GET để hiển thị đơn, vô tình kích hoạt hết hạn. Một công cụ prefetch link hoặc hệ thống preview có thể gọi endpoint mà không có ý định thay đổi dữ liệu.

**Lỗi giữa chừng có thể tạo trạng thái dở dang.** Đoạn code ghi order thành expired trước khi giải phóng reservation. Nếu `inventory.release` lỗi, lần gọi tiếp theo thấy order đã expired và không đi vào nhánh xử lý nữa. Reservation có thể bị giữ mãi.

**Event có thể phát thiếu hoặc lặp.** Nếu release thành công nhưng publish lỗi, hệ thống không có bằng chứng bền vững để retry publish. Nếu retry toàn bộ theo cách khác, có thể phát event lặp.

**Thời điểm không kiểm soát.** `Date.now()` ẩn trong query làm kết quả khó tái hiện và test phụ thuộc đồng hồ hệ thống.

**Luồng điều khiển khó đọc.** Một nơi gọi `getOrder` có thể gây side effect, nơi khác gọi cùng method trong email hoặc báo cáo có thể vô tình kích hoạt workflow.

### 4.4. Sơ đồ luồng trước

~~~mermaid
flowchart TD
    A["GET /orders/:id"] --> B["getOrder(id)"]
    B --> C["Read order"]
    C --> D{"Pending và đã quá hạn?"}
    D -- "Không" --> E["Return order"]
    D -- "Có" --> F["Save status = expired"]
    F --> G["Release inventory reservation"]
    G --> H["Publish OrderExpired"]
    H --> E
~~~

Một request có vẻ là query nhưng thực tế chứa cả một workflow command. **Đây là điểm cần làm rõ trước khi refactor.**

## 5. Sau refactoring: query chỉ đọc, command thực hiện hết hạn

Ta tách hai ý định:

- `GetOrderDetails`: đọc đơn và tính xem đã đến thời điểm hết hạn hay chưa, không ghi trạng thái.
- `ExpireOrder`: thực hiện chuyển trạng thái, giải phóng reservation và ghi event theo một quy trình có kiểm soát.

Query có thể báo `expiryState: "due"` trong khi trạng thái lưu trữ vẫn là `pending`. Điều đó có nghĩa **đã đến lúc command có thể xử lý**, không có nghĩa trạng thái đã được chuyển.

### 5.1. Contract cho query

~~~ts
// order-query.ts
export type StoredOrderStatus =
  | "pending"
  | "confirmed"
  | "cancelled"
  | "expired";

export type OrderDetails = Readonly<{
  id: string;
  storedStatus: StoredOrderStatus;
  expiresAtMs: number;
  expiryState: "not_applicable" | "not_due" | "due" | "expired";
}>;

export interface OrderReader {
  findDetails(id: string): Promise<Readonly<{
    id: string;
    status: StoredOrderStatus;
    expiresAtMs: number;
  }> | undefined>;
}

export class GetOrderDetails {
  constructor(private readonly orders: OrderReader) {}

  async execute(
    id: string,
    asOfMs: number
  ): Promise<OrderDetails | undefined> {
    if (!Number.isFinite(asOfMs)) {
      throw new Error("Invalid asOfMs");
    }

    const order = await this.orders.findDetails(id);
    if (!order) return undefined;

    let expiryState: OrderDetails["expiryState"] =
      "not_applicable";

    if (order.status === "expired") {
      expiryState = "expired";
    } else if (order.status === "pending") {
      expiryState = order.expiresAtMs <= asOfMs
        ? "due"
        : "not_due";
    }

    return {
      id: order.id,
      storedStatus: order.status,
      expiresAtMs: order.expiresAtMs,
      expiryState,
    };
  }
}
~~~

Query nhận `asOfMs` từ caller thay vì tự đọc `Date.now()`. Điều này giúp kết quả **deterministic theo một thời điểm đã xác định**, dễ test và dễ giải thích. Một API có thể lấy thời gian từ `Clock` ở application boundary rồi truyền vào query.

### 5.2. Contract cho command

~~~ts
// expire-order.ts
import {
  type OrderRecord,
} from "./order-before";

export interface TransactionRunner {
  run<T>(work: () => Promise<T>): Promise<T>;
}

export interface LockedOrderRepository {
  findByIdForUpdate(id: string): Promise<OrderRecord | undefined>;
  save(order: OrderRecord): Promise<void>;
}

export interface ReservationRepository {
  releaseForOrder(reservationId: string): Promise<void>;
}

export interface Outbox {
  append(event: {
    type: "OrderExpired";
    orderId: string;
  }): Promise<void>;
}

export interface Clock {
  nowMs(): number;
}

export type ExpireOrderResult =
  | { kind: "not_found" }
  | { kind: "not_due" }
  | { kind: "not_pending" }
  | { kind: "already_expired" }
  | { kind: "expired" };

export class ExpireOrder {
  constructor(
    private readonly transactions: TransactionRunner,
    private readonly orders: LockedOrderRepository,
    private readonly reservations: ReservationRepository,
    private readonly outbox: Outbox,
    private readonly clock: Clock
  ) {}

  async execute(id: string): Promise<ExpireOrderResult> {
    const nowMs = this.clock.nowMs();
    if (!Number.isFinite(nowMs)) {
      throw new Error("Invalid clock value");
    }

    return this.transactions.run(async () => {
      const order = await this.orders.findByIdForUpdate(id);
      if (!order) return { kind: "not_found" };
      if (order.status === "expired") {
        return { kind: "already_expired" };
      }
      if (order.status !== "pending") {
        return { kind: "not_pending" };
      }
      if (order.expiresAtMs > nowMs) {
        return { kind: "not_due" };
      }

      const expiredOrder: OrderRecord = {
        ...order,
        status: "expired",
      };

      await this.orders.save(expiredOrder);
      await this.reservations.releaseForOrder(
        order.reservationId
      );
      await this.outbox.append({
        type: "OrderExpired",
        orderId: order.id,
      });

      return { kind: "expired" };
    });
  }
}
~~~

Đây là một command có tên và kết quả rõ. Nó thực hiện hành động chỉ khi đơn vẫn pending và đã đến hạn. Nó dùng `findByIdForUpdate` để minh họa việc khóa/đọc trạng thái cần thiết khi có nhiều worker xử lý cùng đơn.

**Giả định transaction của ví dụ:** `orders.save`, `reservations.releaseForOrder` và `outbox.append` cùng tham gia một transaction storage cục bộ do `TransactionRunner` quản lý. Nếu reservation nằm ở dịch vụ khác, không thể giả định transaction database này bao trùm network call; khi đó cần outbox/saga hoặc workflow bền vững và thao tác release phải idempotent.

### 5.3. Controller và scheduler có ý định rõ

API đọc:

~~~ts
// GET handler: chỉ trả dữ liệu.
async function getOrderHandler(
  id: string,
  query: GetOrderDetails
) {
  return query.execute(id, Date.now());
}
~~~

Worker hết hạn:

~~~ts
// Scheduled job: yêu cầu command xử lý các đơn đến hạn.
async function expireDueOrderHandler(
  id: string,
  command: ExpireOrder
) {
  return command.execute(id);
}
~~~

Trong production, thời gian nên được inject qua `Clock` nhất quán; đoạn GET handler trên dùng `Date.now()` chỉ để minh họa ranh giới. Có thể tạo một `Clock` dùng chung tại composition root.

Một endpoint chủ động hết hạn đơn, nếu thật sự cần public/internal API, nên là một thao tác command được bảo vệ quyền truy cập, chẳng hạn `POST /orders/{id}/expire`. Việc hết hạn tự động thường do scheduler/worker gọi command, không cần để GET làm việc đó.

### 5.4. Sơ đồ luồng sau

~~~mermaid
flowchart TD
    A["GET /orders/:id"] --> Q["GetOrderDetails"]
    Q --> R["Read order projection"]
    R --> S["Return stored status + expiryState"]
    W["Scheduler / authorized command"] --> C["ExpireOrder.execute"]
    C --> T["Transaction + lock"]
    T --> V{"Pending và đã đến hạn?"}
    V -- "Không" --> N["Return not_due / not_pending"]
    V -- "Có" --> U["Save expired + release reservation"]
    U --> O["Append outbox event"]
    O --> D["Commit"]
~~~

Query và command có thể dùng cùng nguồn dữ liệu, nhưng **khác ý định, hợp đồng và quyền tác động**.

## 6. Điều gì vẫn được phép xảy ra trong một query?

Một query không cần bị giới hạn thành pure function. Cần phân biệt các tác động:

| Hoạt động trong query | Thường có thể chấp nhận? | Điều kiện |
| --- | --- | --- |
| Đọc database | Có | Chỉ đọc theo contract, có authorization |
| Join/filter/sort projection | Có | Không mutate input hoặc state miền |
| Đọc cache | Có | Cache không làm sai semantics đã hứa |
| Điền cache nội bộ | Có thể | Là chi tiết kỹ thuật, có consistency/locking rõ |
| Ghi metric kỹ thuật | Có thể | Không làm request thất bại bất ngờ hoặc lộ dữ liệu |
| Audit log truy cập | Có thể/cần thiết | Được công bố trong chính sách bảo mật và không thay đổi quyền nghiệp vụ |
| Cập nhật trạng thái đơn | Không nên ẩn | Tách command hoặc công bố rõ một thao tác có side effect |
| Trừ tồn kho | Không nên ẩn | Là command có điều kiện, concurrency và idempotency |
| Capture/refund tiền | Không nên ẩn | Là hành động tài chính rõ ràng |
| Gửi email/webhook | Không nên ẩn | Là command/event consumer riêng |
| Tạo row mặc định nếu chưa có | Không nên gọi là query thuần | Dùng `getOrCreate` hoặc command rõ ràng |

### 6.1. Lazy loading và getter

Getter có thể che giấu I/O:

~~~ts
class Customer {
  get profile(): Promise<Profile> {
    // Anti-pattern minh họa: truy cập thuộc tính kích hoạt I/O.
    return this.profileRepository.load(this.id);
  }
}
~~~

Người đọc biểu thức `customer.profile` thường nghĩ đây là truy cập dữ liệu đã có trong object. Khi nó gọi database, lỗi mạng và quyền truy cập trở thành điều khó nhận biết.

Nên biểu diễn rõ:

~~~ts
const profile = await profileReader.getProfile(customer.id);
~~~

Lazy loading có thể là tính năng ORM hợp lệ trong một scope có kiểm soát. Nhưng đừng để nó rò ra API domain/application mà caller không biết **khi nào truy cập thuộc tính sẽ chạy query**.

### 6.2. Query sửa dữ liệu đầu vào

~~~ts
function sortOrdersByDate(orders: OrderSummary[]): OrderSummary[] {
  return orders.sort(
    (a, b) => a.createdAtMs - b.createdAtMs
  );
}
~~~

`Array.sort()` thay đổi mảng gốc. Caller có thể bất ngờ thấy thứ tự danh sách bị thay sau khi gọi một hàm chỉ mang tên `sortOrdersByDate`.

Nếu hợp đồng yêu cầu không thay đổi input, dùng bản sao:

~~~ts
function sortedOrdersByDate(
  orders: readonly OrderSummary[]
): OrderSummary[] {
  return [...orders].sort(
    (a, b) => a.createdAtMs - b.createdAtMs
  );
}
~~~

Đây là side effect trên bộ nhớ, không phải ghi domain/database, nhưng vẫn có thể làm control flow khó hiểu.

### 6.3. Query cập nhật cache

Một query đọc cache, nếu miss thì đọc database rồi ghi cache. Đây thường là tối ưu kỹ thuật:

~~~text
getProduct(id)
  → cache hit: return cached projection
  → cache miss: read database
      → populate cache
      → return projection
~~~

Nó có thể chấp nhận nếu cache không phải nguồn có thẩm quyền và hợp đồng xác định rõ freshness. Nhưng nếu cache write có thể thất bại khiến query trả lỗi dù dữ liệu đã đọc được, hoặc cache chứa dữ liệu tenant khác, tác động kỹ thuật đã ảnh hưởng semantics/bảo mật và phải được thiết kế rõ.

### 6.4. Query có audit log

Đọc hồ sơ y tế, dữ liệu tài chính hoặc tài nguyên nhạy cảm có thể cần audit. Nếu audit là yêu cầu, việc ghi log truy cập là side effect có chủ đích. Hãy xác định:

- Log được ghi đồng bộ hay qua pipeline;
- Điều gì xảy ra nếu audit store unavailable;
- Có cần đảm bảo log tồn tại trước khi trả dữ liệu không;
- Trường nào được ghi và trường nào không được lộ;
- Retry có tạo bản ghi trùng hay không.

Không nên gọi mọi ghi log là sai CQS; điều quan trọng là **ý nghĩa và bảo đảm của nó phải được sở hữu và công bố**.

## 7. HTTP GET và side effect

Trong HTTP, GET được thiết kế cho thao tác **safe**: client yêu cầu biểu diễn tài nguyên, không yêu cầu thay đổi trạng thái của tài nguyên. Server vẫn có thể ghi log truy cập, metric hoặc cập nhật cache; nhưng không nên dùng GET để yêu cầu hủy đơn, trừ tồn kho hoặc capture thanh toán.

Ví dụ:

| HTTP API | Ý định | Có phù hợp? |
| --- | --- | --- |
| `GET /orders/42` | Đọc chi tiết đơn | Có |
| `GET /orders/42/expire` | Chuyển đơn sang expired | Không |
| `POST /orders/42/expire` | Yêu cầu command hết hạn | Có thể, nếu auth/contract phù hợp |
| `GET /inventory/SKU-1/available` | Đọc số lượng khả dụng | Có, nếu không reserve/trừ stock |
| `GET /inventory/SKU-1/reserve` | Giữ tồn kho | Không |
| `POST /inventory/reservations` | Tạo reservation | Có thể |

### 7.1. Safe và idempotent không phải một khái niệm

- **Safe** nói rằng client không yêu cầu thay đổi trạng thái tài nguyên qua method đó.
- **Idempotent** nói rằng thực hiện cùng một request nhiều lần có hiệu quả dự kiến tương đương với thực hiện một lần.

Một query thường dễ retry hơn command, nhưng query vẫn có thể ghi audit log hoặc cập nhật cache. Một command có thể được thiết kế idempotent bằng idempotency key hoặc kiểm tra trạng thái, nhưng nó vẫn là command vì caller yêu cầu thay đổi.

### 7.2. Vì sao GET có side effect đặc biệt nguy hiểm?

GET có thể bị:

- Browser prefetch;
- Link preview/crawler truy cập;
- Proxy/CDN cache hoặc revalidate;
- Client tự retry;
- Monitoring/health check gọi định kỳ;
- Người dùng refresh trang hoặc mở nhiều tab.

Nếu GET kích hoạt command, hành vi thay đổi dữ liệu có thể xảy ra bởi **một tác nhân không có ý định ra lệnh**. Đây là lý do API query cần tránh hidden business writes.

### 7.3. Đừng giấu command sau tên URL hoặc getter

`GET /account/balance?refresh=true` có thể nghe như query nhưng nếu nó capture payment hoặc cập nhật sổ cái, contract sai. Tách endpoint/command rõ và kiểm soát quyền.

## 8. Retry, idempotency và control flow

Một query có side effect làm retry trở nên nguy hiểm:

~~~text
Client gọi getOrder()
  → server lưu trạng thái expired
  → giải phóng reservation
  → response bị mất trên mạng
Client retry getOrder()
  → server không biết caller đã nhận kết quả hay chưa
  → nhánh xử lý có thể chạy lại hoặc bỏ sót phần việc còn dang dở
~~~

Với command, caller biết mình đang yêu cầu một hành động và có thể gửi **idempotency key** hoặc nhận operation ID để tra cứu.

### 8.1. Những thuộc tính command cần xác định

- **Idempotency:** gọi lại cùng command có tạo thêm tác động không?
- **Concurrency:** hai worker cùng thực hiện command có tranh chấp không?
- **Atomicity:** những cập nhật nào phải cùng commit?
- **Failure semantics:** nếu lỗi ở bước giữa, trạng thái nào đã xảy ra?
- **Retry policy:** lỗi nào được retry và lỗi nào cần người xử lý?
- **Observability:** có command ID, correlation ID, operation status để điều tra không?

Không phải mọi command đều cần idempotency key ở API public; nhưng với payment, reservation và workflow có retry, cần một cơ chế tương đương được định nghĩa rõ.

### 8.2. Idempotency không phải "không có side effect"

`expireOrder(id)` có thể được thiết kế để:

- Lần đầu: chuyển pending thành expired, giải phóng reservation và ghi event;
- Lần sau: trả `already_expired`, không giải phóng hoặc phát event lần nữa.

Đó là command **có side effect nhưng an toàn khi lặp**. Nó không trở thành query.

### 8.3. Outbox khi event phải đáng tin cậy

Nếu cập nhật order và ghi event outbox nằm trong cùng transaction database, hệ thống có thể đảm bảo cả hai cùng commit hoặc rollback. Một publisher riêng đọc outbox và gửi event tới broker; consumer cần idempotent vì publish/ack có thể được retry.

Không nên gọi message broker trực tiếp trong transaction rồi giả định database và broker commit nguyên tử. Nếu reservation là một dịch vụ từ xa, cần saga/compensation hoặc workflow bền vững; một transaction local không bao trùm được hệ thống khác.

## 9. Đặt tên API phản ánh ý định và bảo đảm

| Tên mơ hồ | Vấn đề | Tên/hợp đồng rõ hơn |
| --- | --- | --- |
| `getOrder()` tự expire | Query che command | `getOrderDetails()` và `expireOrder()` |
| `checkInventory()` tự reserve | "Check" làm caller nghĩ chỉ đọc | `getAvailability()` và `reserveInventory()` |
| `findOrCreateUser()` | Có thể insert khi không tìm thấy | `findUser()` và `createUser()`, hoặc nêu rõ upsert |
| `refreshPayment()` | Không rõ query trạng thái hay retry charge | `getPaymentStatus()` và `retryPaymentAuthorization()` |
| `isCouponValid()` tự đánh dấu đã dùng | Query gây consume coupon | `checkCouponEligibility()` và `redeemCoupon()` |
| `getReport()` ghi file vào storage | Tên che hành động tạo file | `renderReport()` và `storeReport()` |
| `loadProfile()` tự tạo profile mặc định | Load vừa đọc vừa ghi | `findProfile()` và `createDefaultProfile()` |

Tên không thay thế contract. Một `redeemCoupon` cần nêu rõ coupon có bị tiêu thụ, giới hạn số lần, concurrency và lỗi khi hết hạn. Một `getPaymentStatus` có thể gọi provider bên ngoài để đọc, nhưng không được tự capture payment nếu caller chỉ muốn xem trạng thái.

## 10. Query và command trong luồng xử lý ứng dụng

Một use case có thể gồm cả query và command; CQS không bắt toàn bộ request chỉ được chọn một loại. Điều cần rõ là **điểm nào đọc, điểm nào thay đổi**.

Ví dụ xác nhận đơn:

~~~text
Command: PlaceOrder
  1. Query: load draft và dữ liệu giá có thẩm quyền
  2. Query: lấy tax quote
  3. Command: authorize payment
  4. Command: xác nhận order theo trạng thái hợp lệ
  5. Command: ghi snapshot và outbox
  6. Consumer: gửi email sau commit
~~~

Trong thực tế, một query thuế có thể gọi dịch vụ ngoài; một command payment có thể trả `pending`. Điều quan trọng là caller hiểu **mỗi bước có tác dụng gì và khi nào được xem là hoàn tất**.

### 10.1. CQRS là một mức tổ chức khác

**Command-Query Separation** là nguyên tắc phân biệt ý định của lời gọi. **Command Query Responsibility Segregation (CQRS)** là một mô hình kiến trúc có thể tách model xử lý command và model phục vụ query, đôi khi dùng read store riêng.

Không cần triển khai CQRS hoặc hai database chỉ để sửa một hàm `get` đang ghi trạng thái. Một query handler và một command handler trong cùng application/database có thể đủ.

### 10.2. Query projection có thể khác domain aggregate

Query có thể trả một `OrderDetailsView` đã join dữ liệu cần hiển thị; nó không cần trả toàn bộ aggregate có method thay đổi trạng thái. Projection giúp consumer không có quyền sửa object nội bộ.

Nhưng nếu projection đọc từ read replica eventual consistency, contract cần nói rõ độ trễ. Đừng để caller giả định dữ liệu vừa ghi đã xuất hiện ngay nếu hệ thống không bảo đảm điều đó.

## 11. Kiểm thử query thực sự chỉ đọc

Test không nên chỉ kiểm tra query trả đúng dữ liệu. Cần kiểm tra **các collaborator ghi không bị gọi**.

Các đoạn **Vitest** dưới đây là ví dụ minh họa cách kiểm thử; chúng chưa được thực thi trên codebase này. Khi áp dụng, cần dùng đúng phiên bản thư viện, implementation và fixtures của dự án.

### 11.1. Test query không ghi, không release, không publish

~~~ts
// get-order-details.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  GetOrderDetails,
  type OrderReader,
} from "./order-query";

describe("GetOrderDetails", () => {
  it("trả dữ liệu và đánh dấu đã đến hạn mà không đổi state", async () => {
    const findDetails = vi.fn(async () => ({
      id: "ord-42",
      status: "pending" as const,
      expiresAtMs: 1_000,
    }));
    const reader: OrderReader = { findDetails };
    const query = new GetOrderDetails(reader);

    const result = await query.execute("ord-42", 1_000);

    expect(result).toEqual({
      id: "ord-42",
      storedStatus: "pending",
      expiresAtMs: 1_000,
      expiryState: "due",
    });
    expect(findDetails).toHaveBeenCalledOnce();
  });

  it("không tìm thấy thì trả undefined", async () => {
    const reader: OrderReader = {
      async findDetails() { return undefined; },
    };
    const query = new GetOrderDetails(reader);
    expect(await query.execute("missing", 2_000))
      .toBeUndefined();
  });

  it("từ chối thời điểm không hợp lệ", async () => {
    const reader: OrderReader = {
      async findDetails() {
        throw new Error("Should not be called");
      },
    };
    const query = new GetOrderDetails(reader);
    await expect(query.execute("ord-42", Number.NaN))
      .rejects.toThrow("Invalid asOfMs");
  });
});
~~~

Query chỉ nhận `OrderReader`, không có dependency vào repository ghi, inventory hoặc event publisher. Đây là **giới hạn capability ở compile-time**; test còn xác minh kết quả theo thời điểm. Nếu implementation reader tự ghi database bên trong, contract test của adapter cần phát hiện.

### 11.2. Test command hết hạn đúng điều kiện

~~~ts
// expire-order.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  ExpireOrder,
  type TransactionRunner,
  type LockedOrderRepository,
  type ReservationRepository,
  type Outbox,
  type Clock,
} from "./expire-order";

const pendingOrder = {
  id: "ord-42",
  status: "pending" as const,
  expiresAtMs: 1_000,
  reservationId: "res-42",
};

function makeCommand(nowMs: number) {
  const findByIdForUpdate = vi.fn(async () => pendingOrder);
  const save = vi.fn(async () => {});
  const releaseForOrder = vi.fn(async () => {});
  const append = vi.fn(async () => {});

  const transactions: TransactionRunner = {
    async run<T>(work: () => Promise<T>): Promise<T> {
      return work();
    },
  };
  const orders: LockedOrderRepository = {
    findByIdForUpdate,
    save,
  };
  const reservations: ReservationRepository = {
    releaseForOrder,
  };
  const outbox: Outbox = { append };
  const clock: Clock = { nowMs: () => nowMs };

  return {
    command: new ExpireOrder(
      transactions,
      orders,
      reservations,
      outbox,
      clock
    ),
    findByIdForUpdate,
    save,
    releaseForOrder,
    append,
  };
}

describe("ExpireOrder command", () => {
  it("thực hiện hết hạn khi đơn pending đã đến hạn", async () => {
    const test = makeCommand(1_000);
    await expect(test.command.execute("ord-42"))
      .resolves.toEqual({ kind: "expired" });

    expect(test.save).toHaveBeenCalledWith({
      ...pendingOrder,
      status: "expired",
    });
    expect(test.releaseForOrder).toHaveBeenCalledWith("res-42");
    expect(test.append).toHaveBeenCalledWith({
      type: "OrderExpired",
      orderId: "ord-42",
    });
  });

  it("không thay đổi đơn trước thời điểm hết hạn", async () => {
    const test = makeCommand(999);
    await expect(test.command.execute("ord-42"))
      .resolves.toEqual({ kind: "not_due" });
    expect(test.save).not.toHaveBeenCalled();
    expect(test.releaseForOrder).not.toHaveBeenCalled();
    expect(test.append).not.toHaveBeenCalled();
  });
});
~~~

Trong helper trên, transaction fake chỉ chạy callback; nó **không mô phỏng rollback hoặc row lock thật**. Unit test xác nhận luồng quyết định và các lời gọi. Tính atomicity, concurrency và outbox cần integration tests với storage/transaction implementation thật.

### 11.3. Test command idempotent bằng trạng thái thay đổi

~~~ts
// expire-order-idempotency.test.ts
import { expect, it, vi } from "vitest";
import { type OrderRecord } from "./order-before";
import {
  ExpireOrder,
  type TransactionRunner,
  type LockedOrderRepository,
  type ReservationRepository,
  type Outbox,
  type Clock,
} from "./expire-order";

it("lặp command không release hoặc phát event lần hai", async () => {
  let current: OrderRecord = {
    id: "ord-42",
    status: "pending",
    expiresAtMs: 1_000,
    reservationId: "res-42",
  };

  const transactions: TransactionRunner = {
    async run<T>(work: () => Promise<T>): Promise<T> {
      return work();
    },
  };
  const orders: LockedOrderRepository = {
    async findByIdForUpdate() { return current; },
    async save(order) {
      current = order;
    },
  };
  const reservations: ReservationRepository = {
    releaseForOrder: vi.fn(async () => {}),
  };
  const outbox: Outbox = {
    append: vi.fn(async () => {}),
  };
  const clock: Clock = { nowMs: () => 2_000 };
  const command = new ExpireOrder(
    transactions,
    orders,
    reservations,
    outbox,
    clock
  );

  await expect(command.execute("ord-42"))
    .resolves.toEqual({ kind: "expired" });
  await expect(command.execute("ord-42"))
    .resolves.toEqual({ kind: "already_expired" });

  expect(reservations.releaseForOrder).toHaveBeenCalledTimes(1);
  expect(outbox.append).toHaveBeenCalledTimes(1);
});
~~~

Đây là test với fake repository tuần tự. Nó không chứng minh chống được hai worker chạy đồng thời. Để bảo vệ concurrency, implementation cần row lock/optimistic version hoặc một cơ chế claim phù hợp; test integration phải chạy hai command cạnh tranh và xác minh chỉ có **một lần chuyển trạng thái có hiệu lực**.

### 11.4. Test GET handler không kích hoạt command

Ở tầng HTTP, có thể kiểm tra handler query chỉ gọi query service:

~~~ts
import { expect, it, vi } from "vitest";

it("GET handler chỉ gọi query, không gọi expire command", async () => {
  const executeQuery = vi.fn(async () => ({
    id: "ord-42",
    storedStatus: "pending",
    expiresAtMs: 1_000,
    expiryState: "due",
  }));
  const query = { execute: executeQuery };

  const response = await query.execute("ord-42", 2_000);

  expect(response?.expiryState).toBe("due");
  expect(executeQuery).toHaveBeenCalledOnce();
});
~~~

Đây là test logic query đơn giản. Test router/controller thật nên kiểm tra route GET không inject hoặc gọi `ExpireOrder`, và không phát side effect nghiệp vụ trong middleware/serializer.

## 12. Kiểm thử không chỉ ở unit level

### 12.1. Contract test cho reader adapter

Mỗi `OrderReader` implementation nên giữ các thuộc tính:

- Đọc order tồn tại trả đúng projection;
- ID không tồn tại trả `undefined` hoặc kết quả not-found theo contract;
- Không trả field nhạy cảm không thuộc projection;
- Không sửa order, reservation hoặc trạng thái;
- Tenant scope/authorization được áp dụng đúng;
- Nếu đọc từ replica/cache, freshness được công bố.

Một test có thể snapshot trạng thái database trước và sau query, xác minh không có row nghiệp vụ bị thay đổi. Nếu audit log là bắt buộc, hãy kiểm tra đúng log audit thay vì khẳng định database không có bất kỳ write nào.

### 12.2. Integration test cho command

Test với database/outbox thật hoặc test container phù hợp:

- Transaction rollback khi release reservation hoặc append outbox thất bại;
- Hai worker đồng thời chỉ một worker chuyển trạng thái;
- Outbox event được commit cùng thay đổi order;
- Publisher retry không làm consumer xử lý trùng;
- Reservation release là idempotent;
- Order đã confirmed/cancelled không bị expire.

### 12.3. Failure injection

Một luồng command có thể lỗi sau khi đã làm một phần công việc. Hãy thử:

| Điểm lỗi | Điều phải xác minh |
| --- | --- |
| Đọc order lỗi | Không có side effect |
| Save order lỗi | Transaction rollback hoặc workflow ghi nhận trạng thái cần xử lý |
| Release reservation lỗi | Không để order expired nhưng reservation vẫn bị giữ mà không có retry/reconciliation |
| Append outbox lỗi | Order và outbox phải cùng rollback nếu cùng transaction |
| Publish broker lỗi | Outbox vẫn còn để retry |
| Client timeout sau commit | Retry cùng command không gây side effect lần hai |

Không cần test mọi failure ở một bài unit test. Hãy chọn các boundary có rủi ro thật và dùng integration/contract tests tương ứng.

## 13. Khi nào query có thể tự sửa dữ liệu?

Có một số kiến trúc cố ý dùng **read repair**, **lazy initialization** hoặc **materialized view refresh**. Không nên cấm tuyệt đối, nhưng phải phân biệt:

### 13.1. Read repair trong hệ phân tán

Một query phát hiện replica có dữ liệu cũ và cập nhật bản sao để đồng bộ. Nếu đây là cơ chế nội bộ:

- Contract của query phải vẫn giữ kết quả đúng theo freshness guarantee;
- Repair không được thay đổi sự thật nghiệp vụ có thẩm quyền;
- Retry/concurrency phải an toàn;
- Metric/log cho repair cần quan sát được;
- Caller không nên dựa vào việc mỗi query sẽ kích hoạt workflow nghiệp vụ.

Nếu repair có thể thay đổi trạng thái order hoặc thanh toán, nó không còn là tối ưu đọc vô hại.

### 13.2. Lazy initialization

Một getter có thể tạo cache object hoặc khởi tạo cấu trúc nội bộ khi truy cập. Nếu chỉ là implementation detail không ảnh hưởng dữ liệu miền, có thể chấp nhận. Nhưng nếu getter insert row, cấp ID, gửi event hoặc tạo file, hãy cân nhắc một command/initializer rõ ràng.

### 13.3. Materialized view refresh

Query đọc một materialized view có thể cần refresh theo lịch hoặc theo command riêng. Nếu request đọc đồng thời refresh toàn bộ dữ liệu, nó có thể gây lock, latency và thay đổi vận hành. Tách:

- Query đọc view với freshness được công bố;
- Command/job refresh view;
- Metric quan sát độ trễ.

### 13.4. Audit khi đọc tài nguyên nhạy cảm

Ghi audit là một yêu cầu có thể bắt buộc. Nên nêu rõ audit đồng bộ hay bất đồng bộ, có chặn truy cập nếu audit thất bại hay không. Đây là **side effect có chủ đích**, không phải lý do để giấu các thay đổi domain khác vào query.

## 14. Query và command khi có cache, retry và concurrency

### 14.1. Cache có thể làm query không còn đơn giản

Nếu query đọc cache và database:

~~~text
Query
  → cache hit
      → return snapshot
  → cache miss
      → database read
      → populate cache
      → return snapshot
~~~

Hãy làm rõ:

- Cache key có bao gồm tenant/permission scope không?
- TTL/freshness là bao lâu?
- Khi command cập nhật order, cache được invalidate ở đâu?
- Nếu cache write lỗi, query có được trả kết quả database không?
- Cache có thể trả state đã hết hạn hoặc payment đã thay đổi không?

Không để caller phải tự biết query đã hit cache hay chưa. Hợp đồng trả dữ liệu và freshness cần ổn định.

### 14.2. Retry query

Query đọc thuần thường có thể retry khi lỗi transient, nhưng cần giới hạn số lần và timeout. Nếu query ghi nghiệp vụ ẩn, retry có thể:

- Gửi email lặp;
- Tạo row trùng;
- Capture payment lặp;
- Release reservation lặp;
- Phát event lặp.

Đó là một bằng chứng mạnh rằng **ý định command đang bị che giấu**.

### 14.3. Command cần kiểm soát cạnh tranh

Hai worker có thể cùng đọc `pending`, cùng thấy đã đến hạn rồi cùng giải phóng reservation. Dùng một trong các cách:

- Row lock/transaction phù hợp;
- Optimistic concurrency với version;
- Unique constraint/idempotency record;
- Command claim/lease có thời hạn;
- Outbox và consumer idempotent.

Chọn theo storage và workflow thật. Không chỉ thêm `if (status === "pending")` ở application rồi giả định concurrency đã được xử lý.

## 15. Quan hệ với các code smell khác

| Code smell | Liên hệ với query có side effect | Cách kiểm tra |
| --- | --- | --- |
| **Long Method** | Một `get` vừa đọc, kiểm tra hạn, cập nhật, gửi event và render | Tách query/command theo ý định và trách nhiệm |
| **Large Class** | Một service có cả reader, writer, scheduler, notifier | Phân tích lý do thay đổi và capability |
| **Duplicate Code** | Nhiều query tự hết hạn hoặc release reservation theo điều kiện giống nhau | Đưa command/policy về owner chung |
| **Feature Envy** | Query handler đọc nhiều state nội bộ rồi tự đổi trạng thái aggregate | Cân nhắc domain method/command đúng owner |
| **Shotgun Surgery** | Điều kiện hết hạn bị lặp trong API, job và UI | Tập trung quyết định, caller dùng kết quả |
| **Divergent Change** | Một `getOrder` đổi vì query, expiry workflow, inventory và event | Tách boundary theo lý do thay đổi |
| **Inappropriate Intimacy** | Caller đọc sâu entity rồi sửa field riêng | Định nghĩa query projection và command contract |
| **Middle Man** | Một lớp query chỉ forward nhưng tên gợi ý có side effect | Làm rõ contract hoặc bỏ indirection không có giá trị |

Không phải cứ thấy side effect là phải tạo một service mới. Nếu một domain aggregate sở hữu invariant, command có thể gọi một method trên aggregate; application service điều phối persistence/outbox. Mục tiêu là **đặt tác động ở đúng nơi và làm rõ với caller**.

## 16. Quy trình refactor một query gây tác dụng phụ

~~~mermaid
flowchart TD
    A["Phát hiện get/find/is có ghi hoặc gọi dịch vụ"] --> B["Theo dõi call graph và side effects"]
    B --> C["Xác định caller nghĩ đang đọc gì"]
    C --> D["Viết contract hiện tại và failure modes"]
    D --> E{"Có thay đổi trạng thái nghiệp vụ?"}
    E -- "Không" --> F["Giữ query, làm rõ cache/audit/freshness nếu cần"]
    E -- "Có" --> G["Tách query projection và command có tên"]
    G --> H["Định nghĩa transaction, idempotency, concurrency"]
    H --> I["Viết unit/contract/integration tests"]
    I --> J["Chuyển GET/read caller sang query"]
    J --> K["Chuyển scheduler/action caller sang command"]
    K --> L["Đo lỗi, retry và side effect sau migration"]
    F --> L
~~~

### Bước 1 — Tìm toàn bộ side effect

Theo call graph từ API/getter tới repository, event bus, payment provider, email, inventory, file system và cache. Không chỉ đọc thân method; side effect có thể nằm trong ORM hook, decorator, interceptor hoặc lazy-loading proxy.

### Bước 2 — Hỏi caller thực sự cần gì

UI cần trạng thái đơn? Scheduler cần expire đơn? Email cần snapshot? Ba caller có thể đang dùng cùng `getOrder` nhưng có **ý định khác nhau**. Đừng ép tất cả vào một method vì tiện.

### Bước 3 — Xác định hợp đồng và failure modes

Ghi rõ output, thời điểm, freshness, lỗi, quyền truy cập và side effect. Với command, xác định trạng thái trước/sau, retry, idempotency và concurrency.

### Bước 4 — Tách query và command

Query đọc projection cần thiết và có thể tính trạng thái dẫn xuất từ thời điểm truyền vào. Command thay đổi aggregate, cập nhật các nguồn liên quan và tạo outbox/event theo transaction/workflow.

### Bước 5 — Di chuyển caller

- GET handler, UI read model và report dùng query;
- Scheduler, admin action hoặc workflow dùng command;
- Email history dùng snapshot đã chốt thay vì tự chạy lại command/query hiện hành.

### Bước 6 — Kiểm thử tại đúng boundary

Unit test quyết định; contract test reader/command; integration test transaction, lock, outbox và provider. Test retry/concurrency khi tác động có thể bị lặp.

### Bước 7 — Quan sát sau migration

Đo số lần command, số lần retry, reservation bị release trùng, event duplicate, lỗi transaction và query latency. Nếu một query vẫn gây write nghiệp vụ, tiếp tục kiểm tra call graph.

## 17. Chỉ số và bằng chứng cần xem

| Bằng chứng/chỉ số | Câu hỏi | Giới hạn |
| --- | --- | --- |
| **Số write operation trong call graph của query** | Query có ghi domain/persistence không? | Cache/audit có thể là tác động kỹ thuật hợp lệ |
| **Số event phát ra từ GET/read path** | Read có kích hoạt workflow không? | Audit event có thể được yêu cầu |
| **Số method tên get/find/list gọi command** | Ý định API có khớp implementation? | Tên không đủ kết luận |
| **Retry count và duplicate side effects** | Query có an toàn khi gọi lại không? | Cần phân biệt retry do client/provider |
| **Số test phải mock writer khi test query** | Query có phụ thuộc capability ghi không? | Query có thể cần cache/audit port rõ |
| **Số lần reservation release/payment action** | Có tác động lặp không? | Cần correlation/command ID để đếm đúng |
| **Tỷ lệ GET gây write domain** | HTTP safe semantics có bị vi phạm? | Audit/security log cần phân loại riêng |
| **Transaction rollback/partial failure** | Command có bảo đảm atomicity phù hợp? | Transaction local không bao trùm remote system |
| **Outbox backlog/duplicate delivery** | Event có được phát và xử lý bền vững? | Eventual delivery cần consumer idempotent |
| **Read freshness/replica lag/cache hit** | Query trả dữ liệu đúng mức mới mà contract hứa? | Không nên ép mọi query strong consistency |
| **Co-change query và workflow** | Một thay đổi trạng thái có kéo query/report sửa không? | Có thể là contract thực sự thay đổi |

### 17.1. Trước/sau ví dụ hết hạn đơn

| Mục | Trước | Sau |
| --- | --- | --- |
| `getOrder` có ghi order | Có | Không |
| `getOrder` release inventory | Có | Không |
| `getOrder` publish event | Có | Không |
| Thời gian hiện tại | `Date.now()` ẩn | `asOfMs`/Clock rõ |
| Command hết hạn | Bị giấu trong query | `ExpireOrder.execute` |
| Retry | Khó dự đoán do tác động dở dang | Có kết quả và idempotency cần kiểm chứng |
| Concurrency | Không có cơ chế trong ví dụ cũ | Lock/transaction được biểu diễn trong command contract |
| Atomicity thật | Không được bảo đảm | Phụ thuộc implementation transaction/outbox, cần integration test |

Đây là so sánh cấu trúc của ví dụ, không phải số đo production. Sau refactor cần xác minh implementation thực có lock, transaction và outbox như contract hứa.

## 18. Tình huống thực hành

### Tình huống A — `isAvailable` tự trừ tồn kho

Một hàm `isAvailable(sku, quantity)` kiểm tra tồn kho rồi giảm số lượng để giữ hàng. UI gọi nó khi người dùng mở trang sản phẩm.

**Gợi ý:** tách query `getAvailability` khỏi command `reserveInventory`. Reservation cần expiry, idempotency, concurrency và kết quả rõ; không dùng GET để giữ hàng.

### Tình huống B — `getCoupon` tự đánh dấu đã dùng

Một endpoint lấy thông tin coupon cập nhật `usedAt` để ngăn dùng lại. Trang preview coupon gọi endpoint nhiều lần.

**Gợi ý:** query `getCouponEligibility` đọc trạng thái; command `redeemCoupon` thực hiện consume một cách atomic. Nếu cần giữ chỗ tạm, đó là một command reservation có expiry.

### Tình huống C — Getter tự gọi API ngoài

`customer.profile` là getter nhưng thực hiện HTTP request để lấy profile. Template gọi nó nhiều lần.

**Gợi ý:** dùng query/service rõ ràng, cache/freshness có contract, tránh I/O ẩn trong property access. Test số lần gọi và lỗi mạng.

### Tình huống D — `findOrCreate` trong API đọc

Một trang dashboard gọi `findOrCreateSettings(userId)`, tự tạo settings nếu chưa có. Người dùng chỉ mở trang đã làm database thêm row.

**Gợi ý:** xác định việc tạo default là yêu cầu nghiệp vụ hay chỉ là tiện ích. Có thể trả default projection không persist, hoặc dùng command `createDefaultSettings` rõ ràng. Không để tên `find` che insert.

### Tình huống E — GET tự gửi email

Một endpoint `GET /invoices/:id/send` render hóa đơn rồi gửi email. Browser refresh làm gửi lại.

**Gợi ý:** tách query lấy hóa đơn, renderer tạo nội dung và command `sendInvoice` với trạng thái/idempotency rõ. GET chỉ đọc.

### Tình huống F — Query có audit log bắt buộc

Đọc hồ sơ nhạy cảm phải ghi audit. Nhóm muốn xóa log vì query cần "không có side effect".

**Gợi ý:** audit là side effect có chủ đích theo security policy. Giữ và làm rõ bảo đảm, failure behavior, data minimization; tách nó khỏi việc thay đổi domain state không liên quan.

### Tình huống G — Query điền cache

`getProduct` cache miss thì đọc database và ghi cache. Team muốn tách thành command vì thấy có write.

**Gợi ý:** không máy móc. Nếu cache là implementation detail, không đổi business state và có freshness/consistency rõ, query vẫn phù hợp. Test cache isolation, tenant key và behavior khi cache write lỗi.

### Tình huống H — Scheduler gọi query để hết hạn đơn

Job chạy mỗi phút, gọi `getOrder` trên mọi đơn để kích hoạt hết hạn. Khi chuyển sang query thuần, job không còn expire đơn.

**Gợi ý:** scheduler phải gọi command `ExpireOrder` hoặc một command batch có giới hạn và idempotency. Query có thể tìm danh sách đơn đến hạn; command thực hiện chuyển trạng thái.

### Tình huống I — Timeout khi command đã chạy

Client gọi `expireOrder`, server commit xong nhưng response bị mất. Client retry và thấy `already_expired`.

**Gợi ý:** đó có thể là kết quả idempotent hợp lệ. Nếu client cần biết lần đầu đã hoàn tất, trả command ID/result có thể truy vấn hoặc lưu idempotency record. Không chạy lại release/event.

### Tình huống J — Query trả trạng thái dẫn xuất

Đơn có stored status `pending`, nhưng thời điểm hết hạn đã qua. UI cần hiển thị "Đã quá hạn, chờ xử lý".

**Gợi ý:** query có thể trả `storedStatus: pending` và `expiryState: due`; không tự đổi persisted status. Command/worker sau đó mới expire theo workflow. Phân biệt trạng thái lưu với trạng thái dẫn xuất.

### Tình huống K — Read repair trong hệ phân tán

Query phát hiện replica cũ và cập nhật bản sao để đồng bộ. Nhóm không muốn bỏ cơ chế này.

**Gợi ý:** có thể giữ read repair như một cơ chế hạ tầng có contract, consistency và observability rõ. Không để nó thực hiện nghiệp vụ như charge, cancel hoặc gửi email. Test concurrency, retry và kết quả trả về.

### Tình huống L — Hàm sort làm thay đổi mảng caller

`sortedOrders(orders)` dùng `orders.sort()`; component khác đang giữ cùng array và thấy thứ tự đổi.

**Gợi ý:** dùng bản sao hoặc công bố rõ mutation nếu caller thực sự yêu cầu. Với query/transform thuần, không sửa input.

## 19. Checklist review API và luồng xử lý

- [ ] Tên method phản ánh **ý định đọc hay thay đổi**.
- [ ] Đã lần theo call graph tới repository, event bus, payment, inventory, email, cache và ORM hooks.
- [ ] Query không âm thầm thay đổi trạng thái nghiệp vụ.
- [ ] Getter/property không che I/O hoặc tạo dữ liệu mà caller không biết.
- [ ] Query không mutate input hoặc object được chia sẻ ngoài contract.
- [ ] Nếu có cache, freshness, tenant scope và failure behavior được xác định.
- [ ] Audit log nếu bắt buộc được giữ và công bố như side effect có chủ đích.
- [ ] Command có tên, input, output/status và failure semantics rõ.
- [ ] Retry, idempotency, concurrency và transaction được xem xét theo tác động.
- [ ] GET không được dùng để yêu cầu thay đổi tài nguyên.
- [ ] Query dùng thời điểm/snapshot xác định khi cần kết quả deterministic.
- [ ] Command và query có contract tests riêng.
- [ ] Integration tests xác minh lock, transaction, outbox và provider khi cần.
- [ ] Snapshot lịch sử không bị tính lại bằng trạng thái/policy hiện hành ngoài ý muốn.
- [ ] Caller không cần biết implementation để né một side effect ẩn.
- [ ] Các chỉ số retry, duplicate event, write từ read path và freshness được quan sát phù hợp.

### Ghi nhớ

**Một hàm truy vấn có thể đọc database, gọi dịch vụ đọc hoặc cập nhật cache nội bộ, nhưng không nên âm thầm thực hiện một thay đổi nghiệp vụ mà caller nghĩ mình không yêu cầu.** Hãy phân biệt query và command theo ý định, lần theo side effect trong toàn bộ call graph và làm rõ kết quả, lỗi, thời điểm, retry cùng concurrency. Với ví dụ đơn hàng, `GetOrderDetails` chỉ trả trạng thái lưu và điều kiện đã đến hạn; `ExpireOrder` mới chuyển trạng thái, giải phóng reservation và ghi outbox theo transaction/workflow phù hợp. Kiểm chứng bằng test xác nhận query không gọi writer, command có hành vi idempotent và integration tests bảo vệ atomicity/concurrency. **API tốt giúp người gọi nhìn tên và hợp đồng là hiểu điều gì có thể thay đổi.**
