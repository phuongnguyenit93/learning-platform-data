# Kiểm chứng hướng phụ thuộc và phạm vi thay đổi sau điều chỉnh

Một lần refactoring được xem là cải thiện ranh giới mô-đun khi **hướng phụ thuộc trở nên rõ ràng hơn, các hợp đồng công khai được giữ đúng và thay đổi tương lai chỉ lan tới những thành phần có lý do liên quan**. Chỉ chuyển file sang thư mục khác hoặc tạo thêm interface chưa chứng minh ranh giới đã tốt. Cần kiểm tra ai import ai, ai sở hữu quy tắc, caller đang phụ thuộc vào hợp đồng nào và điều gì sẽ phải sửa khi một chính sách đổi.

**Module boundary** là ranh giới giữa những nhóm mã có trách nhiệm và quyền thay đổi tương đối độc lập. Trong một modular monolith, các module có thể chạy trong cùng process và cùng deploy nhưng vẫn cần giữ API, dependency direction và dữ liệu nội bộ riêng. Trong hệ thống nhiều service, ranh giới còn liên quan tới network, versioning và độ tin cậy của giao tiếp; không nên suy luận rằng mọi module đều cần trở thành microservice.

Trong chương **Ranh giới mô-đun** thuộc học phần Code Smell, bài này tập trung vào việc **kiểm chứng hướng phụ thuộc và phạm vi thay đổi sau điều chỉnh**. Nội dung liên hệ với Shotgun Surgery, Divergent Change, Feature Envy, Message Chains và Inappropriate Inheritance: một module có thể biết quá nhiều về cấu trúc nội bộ của module khác, phụ thuộc ngược vào hạ tầng, hoặc khiến một thay đổi nhỏ buộc nhiều module cùng sửa.

Sau bài học, bạn có thể:

- Phân biệt **dependency direction**, **runtime call flow** và **quyền sở hữu dữ liệu/quy tắc**.
- Đọc dependency graph để nhận ra vòng phụ thuộc, phụ thuộc ngược và rò rỉ API nội bộ.
- Xác định module nào sở hữu hợp đồng, module nào chỉ sử dụng hợp đồng và nơi nào được phép lắp ghép implementation.
- Dùng ví dụ TypeScript trước/sau để tách điều phối checkout khỏi các module Order, Inventory và Notification.
- Kiểm tra ranh giới bằng static architecture tests, contract tests, integration tests và change-impact analysis.
- Đánh giá phạm vi ảnh hưởng sau refactoring bằng lịch sử thay đổi, dependency graph và các kịch bản thay đổi cụ thể.

## 1. Module boundary không chỉ là cấu trúc thư mục

Một thư mục tên `orders/` chưa chắc là một module có ranh giới tốt. Nếu code bên ngoài có thể import mọi file bên trong, đọc trực tiếp bảng dữ liệu, sửa state hoặc gọi các class nội bộ, thư mục ấy chủ yếu là **cách sắp xếp file**.

Một module có ranh giới có thể kiểm chứng thường có:

1. **Trách nhiệm và từ vựng rõ:** module sở hữu một nhóm quy tắc hoặc capability có ý nghĩa trong domain.
2. **API công khai có chủ đích:** consumer biết những thao tác và kiểu dữ liệu được hỗ trợ; chi tiết triển khai có thể đổi nội bộ.
3. **Quyền sở hữu dữ liệu:** module quyết định cách tạo, kiểm tra và thay đổi dữ liệu thuộc phạm vi của nó.
4. **Hướng phụ thuộc được xác định:** module nào được import module nào, và các phụ thuộc ngoài đi qua port/adapter ra sao.
5. **Kiểm thử được:** hợp đồng công khai, quy tắc nội bộ và phối hợp giữa module có cách kiểm tra phù hợp.
6. **Phạm vi thay đổi có thể giải thích:** khi một chính sách đổi, những module phải sửa đều có lý do liên quan.

### Ví dụ về ranh giới hình thức và ranh giới thực

```text
Chỉ chia thư mục:
src/
  orders/
    Order.ts
    OrderService.ts
  inventory/
    Inventory.ts
    InventoryService.ts

Nhưng mọi nơi đều import file nội bộ:
orders/OrderService -> inventory/InventoryRepository
inventory/InventoryService -> orders/Order
api/OrderController -> orders/Order + inventory/InventoryTable

Ranh giới thực:
checkout/       -> public contract của Orders
checkout/       -> public contract của Inventory
notifications/  -> event contract được công bố
bootstrap/      -> lắp ghép implementation và adapter
```

Điều cần kiểm tra là **các module có thể thay đổi nội bộ mà không buộc consumer biết cấu trúc ấy không**. Tên thư mục, số file hoặc số class không đủ trả lời.

## 2. Ba đồ thị cần phân biệt

Khi đánh giá ranh giới, đừng gộp mọi mũi tên thành một khái niệm.

### 2.1. Source dependency graph — đồ thị phụ thuộc mã nguồn

Đồ thị này thể hiện module nào import type, function, class hoặc package của module nào. Nó ảnh hưởng đến khả năng biên dịch, tái sử dụng, vòng phụ thuộc và phạm vi cần sửa khi API thay đổi.

Ví dụ:

```text
checkout  ---> orders/public
checkout  ---> inventory/public
notifications ---> orders/events
bootstrap ---> checkout, orders, inventory, notifications, adapters
```

Mũi tên biểu thị **module ở bên trái cần hợp đồng/kiểu do module bên phải cung cấp**. Đồ thị này không nhất thiết mô tả thứ tự gọi ở runtime.

### 2.2. Runtime call graph — đồ thị lời gọi khi chạy

Một use case có thể chạy theo thứ tự:

```text
HTTP request
  -> Checkout.PlaceOrder
    -> Inventory.reserve
    -> Orders.create
    -> Outbox.append(OrderPlaced)
  -> HTTP response

Sau đó:
Outbox dispatcher
  -> Notifications.consume(OrderPlaced)
```

Runtime flow cho biết **ai gọi ai và khi nào**. Nó có thể đi qua một interface mà source dependency hướng ngược lại theo Dependency Inversion.

### 2.3. Data ownership — ai sở hữu dữ liệu và invariant?

Orders sở hữu trạng thái đơn và quy tắc chuyển trạng thái của đơn. Inventory sở hữu số lượng khả dụng và reservation. Notifications sở hữu cách chuyển event thành thông báo. Checkout điều phối use case nhưng không nên tự sửa trực tiếp bảng của các module kia.

Một module có thể gọi API của module khác nhưng **không vì thế sở hữu dữ liệu của module kia**. Đây là điểm quan trọng để tránh truy cập bảng nội bộ hoặc chia sẻ mutable entity qua ranh giới.

| Góc nhìn | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Source dependency | Ai import module/kiểu của ai? | Import graph, package exports, build config |
| Runtime call | Ai gọi ai, theo thứ tự nào? | Trace, call stack, integration tests |
| Data ownership | Ai được phép tạo/sửa invariant? | API command, repository owner, schema/write path |

Một refactoring tốt cần **đúng ở cả ba góc nhìn**. Static graph không thể tự chứng minh runtime flow đúng; trace runtime không thể chứng minh source dependency không bị đảo ngược; API hẹp không tự bảo đảm dữ liệu không bị sửa qua SQL trực tiếp.

## 3. Hướng phụ thuộc: consumer cần hợp đồng, không cần chi tiết nội bộ

Một nguyên tắc thực dụng của kiến trúc mô-đun là **module sử dụng chỉ phụ thuộc vào hợp đồng công khai mà module sở hữu cung cấp**. Không nên import file nội bộ hoặc biết cách module kia lưu trữ dữ liệu.

Trong ví dụ:

- Checkout cần biết cách yêu cầu giữ hàng và tạo đơn.
- Checkout không cần biết Inventory lưu stock trong bảng nào.
- Notifications cần biết sự kiện đơn được tạo theo schema nào.
- Notifications không cần import aggregate `Order` để đọc mọi field nội bộ.
- Orders không cần import Notifications để gửi email trực tiếp.
- Bootstrap được phép biết implementation cụ thể để lắp ghép.

### Hướng phụ thuộc không đồng nghĩa với thứ tự gọi

Giả sử `Checkout` gọi `Inventory.reserve()`. Source code `Checkout` import `Inventory/public`, nên dependency hướng từ Checkout sang Inventory. Runtime cũng gọi Inventory. Nhưng nếu Inventory cần phát một event, nó không cần import Checkout hoặc Notifications; nó có thể phát contract event do chính Inventory sở hữu hoặc thông qua outbox.

Ở hệ thống khác, một port có thể được đặt ở phía consumer. Ví dụ `Orders` định nghĩa `OrderRepository` port, adapter database implement port ấy. Source dependency của adapter hướng tới port, trong khi runtime call từ Orders gọi implementation đã được inject. **Dependency direction và runtime call direction có thể khác nhau**.

### Dependency Inversion không có nghĩa tạo interface cho mọi class

Một port hữu ích khi nó biểu đạt **ranh giới có lý do thay đổi độc lập**: database, message broker, payment provider hoặc module khác. Một interface chỉ có một implementation nội bộ ổn định, không tạo điểm kiểm soát dependency hay testability rõ ràng, có thể chỉ tăng ceremony.

Đừng tạo interface cho từng method để làm sơ đồ trông “đảo chiều”. Hãy bắt đầu từ câu hỏi: **consumer cần hợp đồng gì và ai nên sở hữu hợp đồng đó?**

## 4. Hợp đồng ví dụ: checkout đặt đơn và giữ hàng

Ta dùng một modular monolith bán hàng với bốn module:

- **Checkout:** sở hữu use case đặt hàng và điều phối bước giữ hàng, tạo đơn.
- **Inventory:** sở hữu số lượng khả dụng, reservation và thời hạn giữ hàng.
- **Orders:** sở hữu aggregate đơn hàng, trạng thái và dữ liệu đơn.
- **Notifications:** tiêu thụ sự kiện để gửi thông báo cho khách.

Một composition root ở bootstrap lắp ghép các implementation. Các module có thể dùng cùng process và cùng database vật lý trong ví dụ, nhưng **chỉ module sở hữu mới được ghi dữ liệu của nó**.

Các quy ước **chỉ dành cho ví dụ**:

1. Mã đơn và mã SKU không rỗng sau `trim()`.
2. Số lượng đặt là số nguyên an toàn dương.
3. Inventory chỉ giữ hàng khi số lượng khả dụng đủ; reservation có ID và thời hạn.
4. Orders chỉ tạo đơn sau khi có reservation hợp lệ.
5. Nếu tạo đơn thất bại sau khi giữ hàng, Checkout yêu cầu Inventory giải phóng reservation theo hợp đồng.
6. `OrderPlaced` được công bố qua outbox sau khi đơn được commit; Notifications nhận event và xử lý idempotently.
7. Checkout không đọc trực tiếp bảng Inventory/Orders và không tự cập nhật số lượng.
8. Ví dụ không mô tả đầy đủ saga phân tán, thanh toán, vận chuyển, thuế hoặc bảo đảm exactly-once. Nếu triển khai qua nhiều process/database, cần xác định rõ consistency, timeout, retry, idempotency và bù trừ.

### Các kiểu dữ liệu hợp đồng

```ts
type PlaceOrderInput = Readonly<{
  customerId: string;
  sku: string;
  quantity: number;
}>;

type Reservation = Readonly<{
  reservationId: string;
  sku: string;
  quantity: number;
  expiresAtMs: number;
}>;

type OrderReceipt = Readonly<{
  orderId: string;
  customerId: string;
  reservationId: string;
  status: "placed";
}>;

type OrderPlacedEvent = Readonly<{
  eventId: string;
  orderId: string;
  customerId: string;
  occurredAtMs: number;
  schemaVersion: 1;
}>;

function validatePlaceOrderInput(input: PlaceOrderInput): void {
  if (!input.customerId.trim()) {
    throw new Error("EMPTY_CUSTOMER_ID");
  }
  if (!input.sku.trim()) {
    throw new Error("EMPTY_SKU");
  }
  if (!Number.isSafeInteger(input.quantity) || input.quantity <= 0) {
    throw new Error("INVALID_QUANTITY");
  }
}
```

Các type này là **hợp đồng ví dụ**. Trong sản phẩm thật, cần parser runtime cho dữ liệu ngoài, xác định ID/version, thời gian, đơn vị và quy tắc bảo mật. `Readonly` trong TypeScript chỉ là ràng buộc ở compile time; nó không thay thế validation hay quyền sở hữu dữ liệu.

## 5. Trước điều chỉnh: module import chi tiết nội bộ của nhau

Trong thiết kế ban đầu, nhóm triển khai nhanh bằng cách để Order service gọi thẳng Inventory repository và gửi email. Sau đó Inventory cũng import Order repository để đọc trạng thái đơn trước khi giải phóng reservation. Notifications import aggregate Order để dựng nội dung email.

```text
orders/OrderService.ts
  -> inventory/internal/InventoryRepository
  -> notifications/internal/EmailSender

inventory/InventoryService.ts
  -> orders/internal/OrderRepository

notifications/OrderEmailHandler.ts
  -> orders/internal/OrderEntity

api/OrderController.ts
  -> orders/internal/OrderEntity
  -> inventory/internal/InventoryTable
```

Các mũi tên này cho thấy consumer biết **file, class và dữ liệu nội bộ** của module khác. Đặc biệt, Orders và Inventory phụ thuộc qua lại; đây là một vòng phụ thuộc mã nguồn.

### 5.1. Một phiên bản code minh họa

```ts
// orders/internal/OrderServiceBefore.ts
import { InventoryRepository } from
  "../../inventory/internal/InventoryRepository";
import { EmailSender } from
  "../../notifications/internal/EmailSender";

class OrderServiceBefore {
  constructor(
    private readonly inventory: InventoryRepository,
    private readonly email: EmailSender
  ) {}

  async place(input: PlaceOrderInput): Promise<OrderReceipt> {
    validatePlaceOrderInput(input);

    const reservation = await this.inventory.reserve(
      input.sku,
      input.quantity
    );
    const order = await this.createOrderRecord(input, reservation.reservationId);
    await this.email.send(
      input.customerId,
      "Order placed: " + order.id
    );
    return order;
  }

  private async createOrderRecord(
    input: PlaceOrderInput,
    reservationId: string
  ): Promise<OrderReceipt> {
    // Ghi Order vào repository nội bộ.
    return {
      orderId: "order-1",
      customerId: input.customerId,
      reservationId,
      status: "placed",
    };
  }
}
```

`OrderServiceBefore` đang biết:

- Inventory dùng một `InventoryRepository` cụ thể, thay vì một hợp đồng nghiệp vụ giữ hàng.
- Notifications có một `EmailSender` và cách gửi trực tiếp.
- Thứ tự giữ hàng, ghi đơn và gửi email được gắn với implementation cụ thể của các module.

Đây không chỉ là vấn đề test. Khi Inventory đổi schema hoặc cách lưu reservation, Orders có thể phải sửa import và cách gọi repository. Khi Notifications đổi từ email sang queue, Orders phải biết adapter mới.

### 5.2. Vòng phụ thuộc Orders ↔ Inventory

```ts
// inventory/internal/InventoryServiceBefore.ts
import { OrderRepository } from
  "../../orders/internal/OrderRepository";

class InventoryServiceBefore {
  constructor(private readonly orders: OrderRepository) {}

  async releaseIfOrderCancelled(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);
    if (order?.status === "cancelled") {
      // Cập nhật reservation trong module Inventory.
    }
  }
}
```

Giờ Orders import Inventory để giữ hàng, còn Inventory import Orders để đọc trạng thái. Hai module khó biên dịch, kiểm thử hoặc thay đổi độc lập. **Vòng phụ thuộc thường khiến ranh giới mờ đi**: module nào là owner của workflow, ai quyết định khi đơn hủy, và module nào được quyền cập nhật reservation?

### 5.3. Rò rỉ dữ liệu nội bộ sang Notifications

```ts
// notifications/internal/OrderEmailHandlerBefore.ts
import { OrderEntity } from "../../orders/internal/OrderEntity";

function buildOrderEmail(order: OrderEntity): string {
  return [
    "Đơn: " + order.id,
    "Trạng thái nội bộ: " + order.status,
    "Reservation key: " + order.inventoryReservation.internalKey,
  ].join("\n");
}
```

Notifications biết quá nhiều về cấu trúc aggregate, thậm chí một trường nội bộ của reservation. Khi Orders thay đổi cách lưu hoặc đổi tên property, Notification bị kéo theo dù hợp đồng thông báo có thể không đổi. Đây là biểu hiện của **coupling xuyên module** và có thể đi cùng Message Chains/Feature Envy.

## 6. Sau điều chỉnh: module công bố API và giữ quyền sở hữu

Ta đặt ranh giới như sau:

| Module | Sở hữu | Công bố cho consumer |
| --- | --- | --- |
| Checkout | Use case điều phối đặt đơn | `PlaceOrderUseCase` hoặc command API |
| Inventory | Stock, reservation, thời hạn giữ hàng | `InventoryReservationApi` |
| Orders | Aggregate, trạng thái và việc tạo đơn | `OrdersApi`, event contract |
| Notifications | Template/kênh gửi và xử lý idempotent | Consumer nội bộ; không cần cho Orders gọi |
| Bootstrap | Cấu hình và lắp ghép implementation | Entry point khởi động |

**API công khai của module không nhất thiết là HTTP API.** Trong modular monolith, đó có thể là package export, interface TypeScript hoặc facade có kiểm soát. Điều quan trọng là consumer không import `internal/` hoặc đọc trực tiếp bảng của module khác.

### 6.1. Inventory công bố capability giữ/giải phóng hàng

```ts
// inventory/public.ts
export type ReserveStockInput = Readonly<{
  sku: string;
  quantity: number;
}>;

export type ReservationReceipt = Readonly<{
  reservationId: string;
  sku: string;
  quantity: number;
  expiresAtMs: number;
}>;

export interface InventoryReservationApi {
  reserve(input: ReserveStockInput): Promise<ReservationReceipt>;
  release(reservationId: string): Promise<void>;
}
```

Hợp đồng chỉ cho biết **điều consumer cần làm**. Nó không lộ `InventoryRepository`, bảng stock, lock strategy hoặc thuật toán chọn vị trí kho. Inventory có thể đổi cách lưu reservation miễn giữ contract và semantics.

### 6.2. Orders công bố API tạo đơn và event contract

```ts
// orders/public.ts
export type CreateOrderInput = Readonly<{
  customerId: string;
  sku: string;
  quantity: number;
  reservationId: string;
}>;

export type OrderReceipt = Readonly<{
  orderId: string;
  customerId: string;
  reservationId: string;
  status: "placed";
}>;

export interface OrdersApi {
  create(input: CreateOrderInput): Promise<OrderReceipt>;
}

// orders/events.ts
export type OrderPlacedEvent = Readonly<{
  eventId: string;
  orderId: string;
  customerId: string;
  occurredAtMs: number;
  schemaVersion: 1;
}>;
```

Orders giữ quyền tạo aggregate và phát sự kiện `OrderPlaced` theo hợp đồng versioned. Nó không cần import Notifications hoặc biết email sẽ được gửi bằng nhà cung cấp nào.

### 6.3. Checkout điều phối qua public contracts

```ts
// checkout/PlaceOrderUseCase.ts
import type {
  InventoryReservationApi,
} from "../inventory/public";
import type {
  OrdersApi,
  OrderReceipt,
} from "../orders/public";

class PlaceOrderUseCase {
  constructor(
    private readonly inventory: InventoryReservationApi,
    private readonly orders: OrdersApi
  ) {}

  async execute(input: PlaceOrderInput): Promise<OrderReceipt> {
    validatePlaceOrderInput(input);

    const reservation = await this.inventory.reserve({
      sku: input.sku,
      quantity: input.quantity,
    });

    try {
      return await this.orders.create({
        customerId: input.customerId,
        sku: input.sku,
        quantity: input.quantity,
        reservationId: reservation.reservationId,
      });
    } catch (error) {
      await this.inventory.release(reservation.reservationId);
      throw error;
    }
  }
}
```

Checkout sở hữu **thứ tự điều phối**: giữ hàng trước, tạo đơn sau, nếu tạo đơn thất bại thì yêu cầu giải phóng reservation. Nó không cần biết cách Inventory cập nhật stock hoặc Orders ghi aggregate.

Đoạn code này là ví dụ tuần tự để giải thích boundary. Trong hệ thống nhiều database/service, `reserve`, `create` và `release` không nằm trong một transaction ACID chung. Thực tế cần idempotency key, timeout, retry, trạng thái workflow/saga, xử lý lỗi bù trừ và reconciliation. Cũng phải xử lý trường hợp `release` thất bại; không nên để lỗi bù trừ âm thầm ghi đè lỗi gốc mà không log/đưa vào retry queue.

### 6.4. Notifications tiêu thụ event thay vì đọc OrderEntity

```ts
// notifications/OrderPlacedHandler.ts
import type { OrderPlacedEvent } from "../orders/events";

interface NotificationSender {
  sendOrderPlaced(
    customerId: string,
    orderId: string
  ): Promise<void>;
}

class OrderPlacedHandler {
  constructor(private readonly sender: NotificationSender) {}

  async handle(event: OrderPlacedEvent): Promise<void> {
    await this.sender.sendOrderPlaced(
      event.customerId,
      event.orderId
    );
  }
}
```

Notifications nhận đúng dữ liệu cần cho nhiệm vụ của nó. Nếu cần tên khách hàng hoặc ngôn ngữ, có thể mở rộng event contract hoặc gọi một customer-facing API phù hợp; không nên import aggregate Order và đi sâu vào state nội bộ.

## 7. Dependency graph sau điều chỉnh

### 7.1. Source dependencies

```text
checkout
  ├──> inventory/public
  └──> orders/public

notifications
  └──> orders/events

orders
  └──> own domain + own persistence/outbox ports

inventory
  └──> own domain + own persistence ports

bootstrap
  ├──> checkout
  ├──> orders
  ├──> inventory
  ├──> notifications
  └──> infrastructure adapters

Không có:
orders -> inventory/internal
inventory -> orders/internal
orders -> notifications/internal
```

Đây là hướng phụ thuộc mong muốn cho ví dụ. `Checkout` là orchestration module nên được phép biết public contracts của Orders và Inventory. Orders và Inventory không import nội bộ của nhau. Notifications chỉ phụ thuộc event contract mà nó tiêu thụ.

### 7.2. Runtime flow vẫn có thể đi qua nhiều module

```mermaid
flowchart TB
  U["API / caller"] --> C["Checkout: PlaceOrderUseCase"]
  C --> I["Inventory public API"]
  C --> O["Orders public API"]
  O --> OB["Orders outbox"]
  OB --> D["Event dispatcher"]
  D --> N["Notifications handler"]
  N --> S["Notification sender"]
  B["Bootstrap"] -. "lắp ghép" .-> C
  B -. "lắp ghép" .-> I
  B -. "lắp ghép" .-> O
  B -. "lắp ghép" .-> N
```

Việc Checkout gọi hai module khác nhau **không phải vòng phụ thuộc**. Source graph có hướng một chiều từ Checkout tới public contracts. Runtime flow có nhiều bước vì use case cần phối hợp. Notifications chạy sau thông qua event dispatcher.

### 7.3. Ai được quyền import gì?

| Consumer | Được import | Không nên import |
| --- | --- | --- |
| Checkout | `inventory/public`, `orders/public` | `inventory/internal/*`, `orders/internal/*` |
| Inventory | nội bộ Inventory, port hạ tầng do Inventory sở hữu | `orders/internal/*`, `checkout/*` |
| Orders | nội bộ Orders, port persistence/outbox | `inventory/internal/*`, `notifications/internal/*` |
| Notifications | event contracts, sender port và nội bộ Notifications | `orders/internal/OrderEntity` |
| API controller | public use case/API | repository/table nội bộ |
| Bootstrap | public entrypoints và adapters cần lắp ghép | business rule đặt trong composition root |

Bootstrap là một ngoại lệ có chủ đích: nó có thể biết nhiều implementation để cấu hình hệ thống, nhưng không nên trở thành nơi chứa logic nghiệp vụ.

## 8. Kiểm chứng hướng phụ thuộc bằng công cụ tĩnh

Một sơ đồ vẽ tay giúp thống nhất ý định, nhưng sau khi refactor cần có cách **ngăn code mới vi phạm lại ranh giới**. Static checks có thể phát hiện import trái phép, vòng dependency và truy cập file nội bộ.

### 8.1. Quy tắc import ở mức khái niệm

Với cấu trúc thư mục ví dụ, có thể định nghĩa:

```text
ALLOW:
  checkout -> inventory/public
  checkout -> orders/public
  notifications -> orders/events
  orders -> orders/internal
  inventory -> inventory/internal
  bootstrap -> public module entrypoints + adapters

DENY:
  orders -> inventory/*
  orders -> notifications/*
  inventory -> orders/internal/*
  checkout -> inventory/internal/*
  checkout -> orders/internal/*
  notifications -> orders/internal/*
  any business module -> bootstrap/*
```

Danh sách này phải phản ánh kiến trúc **đã được chọn cho dự án**. Không copy máy móc sang hệ thống khác nếu module ownership và luồng use case khác.

### 8.2. ESLint no-restricted-imports

Một phần cấu hình minh họa để chặn một số import nội bộ:

```js
// eslint.config.js — cấu hình minh họa, cần điều chỉnh alias.
export default [
  {
    files: ["src/checkout/**/*.ts"],
    rules: {
      "no-restricted-imports": ["error", {
        patterns: [
          {
            group: [
              "../inventory/internal/**",
              "../../inventory/internal/**",
              "../orders/internal/**",
              "../../orders/internal/**",
            ],
            message: "Checkout chỉ dùng public contract của module.",
          },
        ],
      }],
    },
  },
  {
    files: ["src/orders/**/*.ts"],
    rules: {
      "no-restricted-imports": ["error", {
        patterns: [
          {
            group: [
              "../inventory/**",
              "../../inventory/**",
              "../notifications/**",
              "../../notifications/**",
            ],
            message: "Orders không phụ thuộc nội bộ module khác.",
          },
        ],
      }],
    },
  },
];
```

Đây chỉ là **một lớp bảo vệ**. Cấu hình cần tính đến path alias, import tương đối nhiều cấp, package name, barrel file và các cách import khác của repository thật. Một rule không khớp đường dẫn thực tế có thể tạo cảm giác an toàn giả.

### 8.3. Dependency graph và phát hiện cycle

Các công cụ phân tích dependency graph có thể liệt kê module import và phát hiện cycle. Một cấu hình minh họa bằng dependency-cruiser:

```js
// .dependency-cruiser.cjs — minh họa rút gọn.
module.exports = {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      from: {},
      to: { circular: true },
    },
    {
      name: "checkout-no-internals",
      severity: "error",
      from: { path: "^src/checkout" },
      to: { path: "^src/(orders|inventory)/internal" },
    },
    {
      name: "orders-no-inventory",
      severity: "error",
      from: { path: "^src/orders" },
      to: { path: "^src/inventory" },
    },
  ],
};
```

Tên rule, cú pháp matcher và đường dẫn cần được xác nhận theo **phiên bản công cụ** và cấu trúc repo. Cấu hình minh họa không được coi là đã chạy hay đã chứng minh kiến trúc hiện tại đạt.

### 8.4. Package exports giúp giới hạn API

Nếu mỗi module là package nội bộ, package metadata có thể chỉ export entrypoint công khai:

```json
{
  "name": "@app/orders",
  "exports": {
    ".": "./dist/public.js",
    "./events": "./dist/events.js"
  }
}
```

Khi đó consumer có thể import `@app/orders` hoặc `@app/orders/events`, còn file nội bộ không được công bố như API package. Cần kiểm tra cách bundler, TypeScript resolution và runtime loader của dự án thực sự xử lý exports; alias trong tsconfig hoặc import path tương đối có thể vẫn mở đường vào file nội bộ nếu cấu trúc không được bảo vệ đồng bộ.

### 8.5. Kiểm tra import type và dynamic dependency

`import type` vẫn tạo **source dependency** dù import có thể bị xóa khỏi JavaScript runtime. Nó vẫn ràng buộc consumer với kiểu được export, nên cần tuân thủ module boundary. Ngược lại, một import động, DI token dạng chuỗi, reflection hoặc registry có thể tạo runtime dependency mà static import scanner không thấy đầy đủ.

Vì vậy nên kết hợp:

- Static import rules cho dependency tĩnh.
- Build/package checks cho API exports và type resolution.
- Test container/DI để xác nhận wiring thực tế.
- Integration tests hoặc trace để kiểm tra runtime path quan trọng.
- Code review cho dynamic loading, plugin registry và tên module được cấu hình.

## 9. Test ranh giới module ở nhiều cấp

Không một loại test nào chứng minh mọi khía cạnh của boundary. Cần chọn test theo hợp đồng đang được bảo vệ.

### 9.1. Unit tests cho module nội bộ

Inventory có thể test reservation và release mà không khởi tạo Orders hoặc Notifications. Orders có thể test tạo aggregate và trạng thái mà không cần database thật. Đây là cách kiểm tra **quy tắc thuộc owner**.

### 9.2. Contract tests cho public API

Consumer nên test qua API công khai, không import repository nội bộ để dựng fixture. Ví dụ một contract test cho `InventoryReservationApi`:

```ts
import { describe, expect, it } from "vitest";

function inventoryContract(
  createApi: () => InventoryReservationApi
): void {
  describe("InventoryReservationApi contract", () => {
    it("reserve trả receipt cho số lượng hợp lệ", async () => {
      const api = createApi();
      const result = await api.reserve({
        sku: "SKU-1",
        quantity: 2,
      });
      expect(result.sku).toBe("SKU-1");
      expect(result.quantity).toBe(2);
      expect(result.reservationId.length).toBeGreaterThan(0);
    });

    it("release chấp nhận reservation hợp lệ", async () => {
      const api = createApi();
      const reservation = await api.reserve({
        sku: "SKU-1",
        quantity: 1,
      });
      await expect(
        api.release(reservation.reservationId)
      ).resolves.toBeUndefined();
    });
  });
}
```

`inventoryContract` có thể chạy với implementation in-memory và adapter persistence. Trong dự án thật, contract phải bổ sung lỗi không đủ stock, reservation hết hạn, release lặp, concurrency và idempotency theo cam kết API. Ví dụ ngắn này **không đặc tả đầy đủ** những trường hợp đó.

### 9.3. Integration test cho use case Checkout

Test use case cần kiểm tra thứ tự giữ hàng, tạo đơn và bù trừ khi thất bại. Có thể dùng fake public APIs:

```ts
describe("PlaceOrderUseCase", () => {
  it("giữ hàng rồi tạo đơn bằng reservation id", async () => {
    const calls: string[] = [];
    const inventory: InventoryReservationApi = {
      async reserve(input) {
        calls.push("reserve:" + input.sku);
        return {
          reservationId: "reservation-7",
          sku: input.sku,
          quantity: input.quantity,
          expiresAtMs: 10_000,
        };
      },
      async release(id) {
        calls.push("release:" + id);
      },
    };
    const orders: OrdersApi = {
      async create(input) {
        calls.push("create:" + input.reservationId);
        return {
          orderId: "order-7",
          customerId: input.customerId,
          reservationId: input.reservationId,
          status: "placed",
        };
      },
    };

    const result = await new PlaceOrderUseCase(
      inventory,
      orders
    ).execute({
      customerId: "customer-1",
      sku: "SKU-1",
      quantity: 2,
    });

    expect(result.orderId).toBe("order-7");
    expect(calls).toEqual([
      "reserve:SKU-1",
      "create:reservation-7",
    ]);
  });

  it("yêu cầu giải phóng reservation khi tạo đơn thất bại", async () => {
    const calls: string[] = [];
    const inventory: InventoryReservationApi = {
      async reserve() {
        calls.push("reserve");
        return {
          reservationId: "reservation-8",
          sku: "SKU-1",
          quantity: 1,
          expiresAtMs: 10_000,
        };
      },
      async release(id) {
        calls.push("release:" + id);
      },
    };
    const orders: OrdersApi = {
      async create() {
        calls.push("create");
        throw new Error("ORDER_WRITE_FAILED");
      },
    };

    await expect(new PlaceOrderUseCase(inventory, orders).execute({
      customerId: "customer-1",
      sku: "SKU-1",
      quantity: 1,
    })).rejects.toThrow("ORDER_WRITE_FAILED");
    expect(calls).toEqual([
      "reserve",
      "create",
      "release:reservation-8",
    ]);
  });
});
```

Test này kiểm tra **hợp đồng điều phối** của Checkout, không kiểm tra Inventory lưu dữ liệu bằng cách nào. Test integration bổ sung với database thật cần xác nhận reservation và order được commit/compensate đúng, đặc biệt khi process dừng hoặc network timeout.

### 9.4. Test event contract và consumer

Notifications nên test với `OrderPlacedEvent` version cụ thể, không cần tạo `OrderEntity` nội bộ. Contract test có thể kiểm tra:

- Trường bắt buộc và `schemaVersion`.
- Ý nghĩa `occurredAtMs` và đơn vị thời gian.
- Consumer xử lý event trùng lặp theo `eventId`.
- Event version mới có tương thích ngược hoặc có migration/adapter không.
- Lỗi gửi thông báo được retry/dead-letter theo chính sách của Notifications.

Event là hợp đồng giữa module phát và module tiêu thụ. Thay schema có thể hợp lý làm nhiều consumer cần cập nhật; điều cần tránh là consumer import aggregate nội bộ để né một event contract được thiết kế chưa đủ.

### 9.5. Architecture tests cho import rules

Ngoài unit/contract/integration tests, CI nên chạy static dependency rules. Khi một developer import `inventory/internal/InventoryRepository` từ Checkout, CI phải báo lỗi dù unit tests vẫn xanh. Đây là **test của ranh giới**, không phải test của nghiệp vụ.

## 10. Kiểm chứng phạm vi thay đổi sau điều chỉnh

Sau khi thay đổi ranh giới, ta cần trả lời: **một yêu cầu mới có còn lan sang module không liên quan không?** Không nên chỉ so sánh số file trước/sau. Hãy chọn một số kịch bản thay đổi đại diện rồi dự đoán và kiểm tra phạm vi tác động.

### 10.1. Change-impact matrix cho ví dụ

| Thay đổi | Module dự kiến thay đổi | Module thường không cần sửa | Lý do |
| --- | --- | --- | --- |
| Đổi cách Inventory chọn vị trí giữ hàng | Inventory + test/adapter của Inventory | Orders, Notifications, Checkout nếu contract giữ nguyên | Chi tiết stock thuộc Inventory |
| Đổi cấu trúc lưu Order | Orders + migration/repository tests | Inventory, Notifications nếu public contract/event không đổi | Orders sở hữu aggregate và persistence |
| Đổi template email | Notifications | Orders, Inventory, Checkout | Notification sở hữu nội dung/kênh |
| Đổi thứ tự giữ hàng và tạo đơn | Checkout | Nội bộ Inventory/Orders | Workflow thuộc Checkout |
| Thêm field vào `OrderPlacedEvent` | Orders event contract và consumer bị ảnh hưởng | Internal repository không nhất thiết đổi | Event là public contract |
| Đổi thuật toán reservation hết hạn | Inventory; consumer chỉ đổi nếu semantics/API thay | Orders nếu không biết policy nội bộ | Reservation policy thuộc Inventory |

Đây là **dự đoán theo boundary đã thiết kế**, không phải cam kết số file thực tế. Nếu một thay đổi cần sửa module khác, hãy hỏi đó là consumer hợp lệ của contract mới hay đang phụ thuộc nội bộ không cần thiết.

### 10.2. Thay đổi cần lan truyền là điều bình thường

Nếu `OrderPlacedEvent` bổ sung trường bắt buộc, producer và consumer có thể cần phối hợp version. Nếu `OrdersApi.create()` đổi semantics, Checkout phải điều chỉnh. Đây là **phụ thuộc hợp đồng có chủ đích**. Boundary tốt không có nghĩa module có thể đổi API mà không ảnh hưởng ai; nó làm cho ảnh hưởng **hiển thị, có kiểm soát và tương xứng** với hợp đồng đã thay.

### 10.3. Phạm vi thay đổi bất thường

Các dấu hiệu cần điều tra:

- Đổi tên một field nội bộ của Order khiến Notifications, Checkout và Inventory phải sửa dù public contract không đổi.
- Đổi bảng Inventory làm Orders phải import repository mới.
- Thêm một email template khiến Orders phải thay logic tạo đơn.
- Đổi một helper private làm nhiều module khác compile fail.
- Một module không thể test nếu dựng toàn bộ implementation của các module khác.

Những trường hợp này có thể phản ánh **leaky abstraction, Message Chains, Shotgun Surgery hoặc dependency direction sai**.

## 11. Không dùng Shared Kernel để che một ranh giới yếu

Một số kiểu dữ liệu có thể được chia sẻ có chủ đích, ví dụ primitive ID, tiền tệ hoặc event envelope. Nhưng nếu một package `shared` chứa mọi entity, repository, enum và helper được nhiều module dùng, nó dễ trở thành **một module chung không có owner rõ**.

### Khi Shared Kernel có thể hợp lý

- Một tập kiểu nhỏ có ý nghĩa ổn định và được nhiều module hiểu giống nhau.
- Có owner, versioning và quy trình thay đổi rõ.
- Không chứa implementation nội bộ hoặc state mutable mà nhiều module cùng sửa.
- Các consumer chấp nhận cùng semantics; không có một module âm thầm diễn giải khác.

### Khi Shared Kernel trở thành điểm coupling

- Mọi thay đổi trong một module phải chỉnh package shared.
- Shared package import ngược module business để tạo helper.
- Entity Order/Inventory bị đưa vào shared để tránh thiết kế contract.
- Mọi enum trạng thái của mọi bounded context bị gom chung dù ý nghĩa khác nhau.
- Không ai chịu trách nhiệm tương thích hoặc review thay đổi.

Ví dụ, Notifications cần `orderId` và `customerId` trong event; nó không cần import `OrderEntity`. Một primitive string có thể đủ, hoặc event contract có thể khai báo kiểu ID riêng nếu có lợi. Đừng chia sẻ toàn bộ aggregate chỉ để tiết kiệm vài dòng mapping.

### Không lạm dụng một module Common/Utils

`common`, `shared` hoặc `utils` nên có phạm vi cụ thể và owner. Nếu mọi module đều có thể đưa bất kỳ thứ gì vào đó, ranh giới thực tế bị xóa. Trước khi đưa một kiểu vào shared, hãy hỏi:

1. Các consumer có cùng cách hiểu và cùng vòng đời của kiểu không?
2. Ai quyết định khi contract thay đổi?
3. Thay đổi kiểu này có buộc mọi module phải phát hành cùng nhau không?
4. Có thể giữ kiểu riêng ở module owner và công bố DTO/contract hẹp hơn không?

## 12. Ranh giới module không đồng nghĩa ranh giới microservice

Modular monolith và microservices giải quyết những ràng buộc triển khai khác nhau. Một module có thể có boundary tốt trong cùng process mà không cần tách deploy.

| Khía cạnh | Modular monolith | Microservices |
| --- | --- | --- |
| Giao tiếp | Function/API nội bộ, event trong process hoặc outbox | Network, broker, RPC/HTTP |
| Failure mode | Exception, process failure, transaction chung nếu thiết kế cho phép | Timeout, partial failure, retry, network partition |
| Data | Có thể chung DB vật lý nhưng ownership tách rõ | Thường có database ownership riêng |
| Contract | Type/API package và event schema | API schema, message schema, version compatibility |
| Test | Unit, architecture, contract, integration trong process | Contract, component, integration, deployment/operational tests |
| Thay đổi đồng thời | Có thể build/deploy cùng nhau | Phải quản lý version và rollout độc lập |

**Không tách microservice chỉ vì import graph có một mũi tên.** Tách deploy có chi phí vận hành, observability, network, dữ liệu phân tán và failure handling. Trước hết, làm ranh giới logic rõ; chỉ tách process khi có lý do về scaling, ownership, release cadence, fault isolation hoặc yêu cầu tổ chức đủ mạnh.

### Khi module dùng chung database

Một modular monolith có thể dùng chung database vật lý nhưng vẫn cần quy định:

- Mỗi module sở hữu bảng hoặc schema nào.
- Module khác được đọc qua view/projection/API nào.
- Module khác có được ghi trực tiếp không (thường không).
- Migration và rollback do ai quản lý.
- Cross-module query được thực hiện qua read model hay join được kiểm soát.

Nếu Orders ghi thẳng bảng reservation của Inventory, quyền sở hữu đã bị phá dù source imports không có vòng. **Database access graph** cũng là một phần của dependency/ownership audit.

### Khi chuyển sang service phân tán

Một method nội bộ đồng bộ có thể trở thành lời gọi mạng bất đồng bộ, kéo theo:

- Timeout và trạng thái không chắc chắn.
- Retry và idempotency key.
- Saga/compensation hoặc workflow bền vững.
- Event versioning và consumer compatibility.
- Observability qua correlation/trace ID.
- Bảo mật service-to-service và quyền truy cập dữ liệu.

Không thể coi việc đổi `inventory.reserve()` thành HTTP POST là refactor thuần giữ nguyên hành vi. Đây là thay đổi kiến trúc và failure model, cần tiêu chí chấp nhận riêng.

## 13. Những phản mẫu khi điều chỉnh module boundaries

### 13.1. Chuyển file sang thư mục public nhưng vẫn export internals

Một barrel file export toàn bộ class nội bộ làm mọi consumer tiếp tục phụ thuộc implementation. Public entrypoint cần **chủ động chọn hợp đồng**.

### 13.2. Tạo vòng phụ thuộc mới qua Shared

Đưa interface vào `shared` nhưng shared lại import Orders và Inventory để tạo factory có thể tạo vòng mới. Hợp đồng nên được đặt ở nơi có owner rõ, còn bootstrap lắp implementation.

### 13.3. Tạo interface cho mọi dependency

Interface không tự tạo boundary nếu nó chỉ phản chiếu class nội bộ, không có contract rõ và không giới hạn consumer. Hãy dùng abstraction khi nó bảo vệ một lý do thay đổi hoặc điểm thay thế có thật.

### 13.4. Bỏ hết phụ thuộc và tạo event cho mọi lời gọi

Event không phải cách thay thế mọi function call. Nếu một use case cần kết quả đồng bộ để tiếp tục, event bất đồng bộ có thể làm thay đổi semantics, ordering và failure handling. Chọn command/query/event theo nhu cầu và hợp đồng.

### 13.5. Để Bootstrap chứa nghiệp vụ

Composition root có quyền biết implementation nhưng không nên quyết định giá, trạng thái đơn hoặc policy reservation. Nếu business rules tràn vào bootstrap, nơi lắp ghép trở thành module có nhiều lý do thay đổi.

### 13.6. Công bố toàn bộ entity để tránh mapping

Export `OrderEntity` cho Notifications giúp tiết kiệm DTO, nhưng tạo coupling với state và cấu trúc nội bộ. Public event/DTO nên mang đúng dữ liệu consumer cần.

### 13.7. Tạo một facade quá rộng

Một `CommerceFacade` có hàng trăm method gọi sang Orders, Inventory, Billing và Notifications có thể trở thành API chung khổng lồ. Tách public contract theo capability/use case; không thay một vòng import bằng một facade chứa mọi thứ.

### 13.8. Đặt port ở module sai owner

Nếu `Inventory` định nghĩa interface chứa mọi nghiệp vụ của Checkout, Inventory có thể trở thành owner không phù hợp. Hợp đồng nên nằm ở module sở hữu capability hoặc phía consumer khi port là nhu cầu của use case; cần cân nhắc ngôn ngữ domain và lý do thay đổi.

### 13.9. Dùng type-only import để né architecture rule

`import type` vẫn tạo dependency ở mức source. Nếu một module phải biết type nội bộ của module khác, boundary vẫn bị rò dù JavaScript output không còn import runtime.

### 13.10. Chỉ kiểm tra static graph

Dynamic DI, reflection, database direct access và message routing có thể vi phạm ownership mà import graph không thấy. Cần test wiring, query/write access và runtime path.

### 13.11. Chỉ kiểm tra runtime path

Integration test có thể xanh dù source module import trực tiếp file nội bộ. Một lần đổi implementation có thể làm hàng loạt consumer compile fail. Static dependency checks bảo vệ một khía cạnh khác.

### 13.12. Cấm mọi phụ thuộc xuyên module

Một kiến trúc không có module nào được dùng module nào sẽ dẫn đến duplicate logic hoặc giao tiếp vòng vo. Mục tiêu là **phụ thuộc có hướng, qua hợp đồng rõ và có owner**, không phải không có mũi tên.

### 13.13. Dùng chung database nhưng không có quyền sở hữu

Nếu mọi module đều ghi mọi bảng, API boundary chỉ là hình thức. Cần kiểm tra migration, repository và quyền database, không chỉ import.

### 13.14. Tách microservice để che coupling

Chuyển một vòng phụ thuộc thành hai HTTP service có thể biến compile-time cycle thành runtime call cycle với timeout và distributed failure. Làm rõ ownership và contract trước khi tách process.

## 14. Quy trình kiểm chứng sau khi điều chỉnh ranh giới

Một quy trình có thể dùng trong code review hoặc khi tách module:

1. **Ghi mục tiêu thay đổi.** Nêu module nào đang phụ thuộc sai, dữ liệu/quy tắc nào bị lộ và thay đổi tương lai nào đang quá lan rộng. Tránh mục tiêu chung chung như “làm kiến trúc sạch hơn”.
2. **Xác định owner.** Với mỗi entity, policy, repository và event, xác định module sở hữu và quyền được tạo/sửa. Không bắt đầu bằng việc chuyển file.
3. **Vẽ ba góc nhìn.** Source dependency graph, runtime call flow và data ownership. Đánh dấu cycle, import nội bộ, write path và những ngoại lệ có chủ đích.
4. **Chốt public contracts.** Xác định command/query/event/port cần công bố; chỉ đưa những kiểu và operation consumer thực sự cần. Xác định version và semantics.
5. **Thiết kế hướng phụ thuộc.** Module consumer import public contract; implementation nằm trong module owner hoặc adapter; bootstrap lắp ghép. Kiểm tra không tạo vòng mới.
6. **Viết characterization tests.** Bảo vệ kết quả, lỗi, thứ tự gọi, side effect và contract cũ trước khi chuyển implementation.
7. **Chuyển một đường use case.** Thay import nội bộ bằng API công khai, giữ data ownership. Không đồng thời thay semantics, storage schema và giao thức nếu không cần thiết.
8. **Thêm architecture rules.** Cấm import nội bộ và cycle theo cấu trúc repo; cấu hình rule có test/fixture để chứng minh rule bắt được vi phạm mẫu.
9. **Kiểm tra runtime wiring.** Test DI, event dispatch, database write ownership và đường lỗi. Static graph không thay thế bước này.
10. **Lập change-impact matrix.** Chọn các thay đổi đại diện và dự đoán module cần sửa; đối chiếu với lịch sử/PR tiếp theo khi có dữ liệu.
11. **Đánh giá chi phí mới.** Kiểm tra số lớp forwarding, DTO mapping, event versioning, latency, retry và độ phức tạp vận hành. Ranh giới mới phải giảm coupling tổng thể, không chỉ giảm import.
12. **Ghi rõ ngoại lệ.** Nếu một module được phép phụ thuộc module khác qua một contract cụ thể, ghi lý do và owner. Tránh những ngoại lệ không có thời hạn hoặc không được kiểm tra.

### Tiêu chí hoàn thành

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Source dependency | Không có cycle bị cấm; consumer không import file nội bộ |
| Public API | Hợp đồng có tên, semantics, version và owner rõ |
| Data ownership | Chỉ module owner thay đổi invariant và ghi dữ liệu của nó |
| Runtime flow | Thứ tự use case, lỗi và compensation được test |
| Integration | DI/event/adapter được cấu hình đúng |
| Change impact | Thay đổi nội bộ không lan ra consumer nếu contract giữ nguyên |
| Compatibility | Thay đổi public contract có migration/version plan |
| Observability | Trace/log/metric cần thiết vẫn có ở boundary phù hợp |

Không phải mọi dự án đều cần 12 bước thành quy trình cứng. Với một module nhỏ nội bộ, có thể kiểm tra trong một PR; với module public hoặc nhiều consumer, cần kiểm soát version và compatibility chặt hơn.

## 15. Bài tập tình huống: đọc hướng phụ thuộc và phạm vi thay đổi

### Tình huống A — module import repository nội bộ

Checkout gọi thẳng `InventoryRepository.reserveStock()` và truyền một entity database nội bộ vào Orders.

**Hỏi:** Ranh giới nào bị rò và nên thay bằng gì?

Gợi ý: Checkout đang phụ thuộc implementation lưu trữ và schema Inventory. Công bố `InventoryReservationApi` với input/output theo capability, và `OrdersApi` nhận dữ liệu cần thiết theo contract. Không truyền entity database qua module.

### Tình huống B — dependency cycle

Orders import Inventory để giữ hàng. Inventory import Orders để đọc trạng thái đơn khi giải phóng reservation.

**Hỏi:** Có thể chỉ đổi một import thành `import type` để xóa cycle không?

Gợi ý: `import type` có thể loại runtime import nhưng source dependency vẫn còn. Phải xác định ai điều phối workflow và ai sở hữu reservation/order. Một checkout/application module có thể phối hợp; event hoặc contract phù hợp có thể loại dependency ngược. Không chỉ đổi cú pháp import.

### Tình huống C — đổi bảng Inventory làm Orders phải sửa

Inventory chuyển từ một bảng reservation sang hai bảng theo warehouse. Public API vẫn giữ nguyên nhưng Orders phải đổi truy vấn.

**Hỏi:** Đây là tín hiệu gì?

Gợi ý: Orders đang truy cập storage nội bộ thay vì public API. Nếu contract giữ nguyên, đổi schema thuộc Inventory và không nên buộc Orders sửa. Cần kiểm tra cả SQL, ORM mapping và repository injection, không chỉ import graph.

### Tình huống D — thêm trường event

Orders thêm `warehouseId` vào `OrderPlacedEvent`; Notifications dùng trường mới để chọn template theo vùng.

**Hỏi:** Notifications phải thay đổi có chứng minh boundary yếu không?

Gợi ý: không nhất thiết. Notifications là consumer hợp lệ của event contract; khi contract mở rộng theo nhu cầu, producer và consumer có thể phối hợp. Cần versioning, semantics và backward compatibility rõ, không import `OrderEntity` nội bộ.

### Tình huống E — event consumer cần tên khách hàng

Notifications import `OrderEntity` để đọc `customer.name` và `customer.locale`.

**Hỏi:** Những lựa chọn nào có thể tốt hơn?

Gợi ý: event có thể mang snapshot dữ liệu cần cho thông báo, hoặc Notifications gọi một Customer public API/read model. Chọn theo độ nhất quán và freshness cần thiết. Tránh lộ toàn bộ aggregate chỉ để lấy hai field.

### Tình huống F — shared package có mọi entity

Team chuyển `OrderEntity`, `InventoryItem`, `ReservationRepository` và các enum vào `shared` để xóa vòng import.

**Hỏi:** Vì sao đây có thể chỉ che vấn đề?

Gợi ý: shared package trở thành nơi mọi module phụ thuộc và có thể mất owner. Chia hợp đồng nhỏ theo capability/event; dữ liệu và repository nội bộ ở module sở hữu. Một shared kernel chỉ hợp lý khi tập kiểu nhỏ, semantics chung và governance rõ.

### Tình huống G — nhiều file đổi trong một use case

Thêm bước giữ hàng yêu cầu sửa Checkout, Inventory API, Orders contract và integration tests. Không có module nào import file nội bộ của module khác.

**Hỏi:** Có phải Shotgun Surgery không?

Gợi ý: không tự động. Đây có thể là phối hợp hợp lý qua public contracts. Đánh giá xem có bản sao cùng một chính sách hoặc phụ thuộc nội bộ không cần thiết không; số file không đủ kết luận.

### Tình huống H — một thay đổi nhỏ sửa rất nhiều module

Đổi tên field private trong Order làm 14 module compile fail vì tất cả import `OrderEntity`.

**Hỏi:** Điều gì cần điều chỉnh?

Gợi ý: module khác đang phụ thuộc implementation. Orders cần công bố contract/read model/event phù hợp; consumer chỉ phụ thuộc dữ liệu cần thiết. Sau đó thêm architecture rule để chặn import `orders/internal`.

### Tình huống I — bootstrap chứa quy tắc

Composition root kiểm tra stock, quyết định trạng thái Order và gửi email trực tiếp trước khi tạo controller.

**Hỏi:** Vì sao bootstrap không phải nơi phù hợp?

Gợi ý: bootstrap có quyền lắp ghép implementation, không sở hữu business policy. Đưa orchestration vào Checkout use case và policy vào module owner; bootstrap chỉ cấu hình dependency.

### Tình huống J — static rules xanh nhưng runtime sai

Không còn import nội bộ, nhưng DI container resolve `InventoryReservationApi` thành một fake adapter trong production do token cấu hình sai.

**Hỏi:** Thiếu loại kiểm chứng nào?

Gợi ý: test wiring/container theo cấu hình production, smoke/integration test và observability. Static graph chỉ kiểm tra source dependencies, không chứng minh instance runtime được chọn đúng.

### Tình huống K — module gọi nhau bằng event cho mọi thao tác

Checkout cần kết quả giữ hàng ngay để tiếp tục, nhưng team đổi `reserve()` thành event bất đồng bộ không có response correlation.

**Hỏi:** Đây có phải boundary tốt hơn không?

Gợi ý: không nhất thiết. Use case cần biết reservation thành công hay thất bại trước khi tạo Order. Có thể cần command/response đồng bộ hoặc workflow bền vững có correlation; event phù hợp cho thông báo sự kiện đã xảy ra, không phải thay thế mọi query/command.

### Tình huống L — chuyển sang microservice

Sau khi tạo boundary logic, nhóm muốn tách Inventory thành service riêng. Một lời gọi nội bộ hiện là function call và transaction chung.

**Hỏi:** Những điều gì phải được thiết kế lại?

Gợi ý: timeout, partial failure, idempotency, reservation lease, retry, compensation, event/version, observability, service authentication và database ownership. Tách process là thay đổi failure model, không chỉ đổi import path.

## 16. Checklist review: hướng phụ thuộc và phạm vi thay đổi đã đúng chưa?

### A. Module ownership

- Mỗi module có trách nhiệm và từ vựng rõ ràng không?
- Ai sở hữu dữ liệu, invariant, repository và event contract?
- Có module nào đang ghi trực tiếp dữ liệu nội bộ của module khác không?
- Shared kernel có thật sự là tập kiểu chung ổn định, có owner và version không?

### B. Source dependencies

- Consumer chỉ import public API/contracts cần thiết không?
- Có cycle hoặc dependency ngược từ domain/business sang infrastructure/bootstrap không?
- Import type, alias, barrel file, dynamic import và reflection đã được xem xét chưa?
- Package exports hoặc architecture rules có thực sự chặn đường import nội bộ không?
- Có interface nào chỉ tăng ceremony mà không bảo vệ boundary có thật không?

### C. Runtime và integration

- Runtime call flow có đúng thứ tự và xử lý lỗi theo contract không?
- DI/composition root có resolve đúng implementation theo môi trường không?
- Event schema, version, idempotency và consumer behavior có được kiểm tra không?
- Database access, transaction, reservation và compensation có đúng owner không?
- Logging/tracing/metrics và quyền truy cập có còn ở boundary thích hợp không?

### D. Change impact

- Thay đổi nội bộ của một module có buộc consumer sửa khi public contract không đổi không?
- Khi contract đổi, những consumer bị ảnh hưởng có phải là consumer hợp lệ không?
- Số nơi cùng định nghĩa một business rule có giảm không?
- Có tạo một facade/shared module quá rộng hoặc một chuỗi event không cần thiết không?
- Đã dùng lịch sử issue/PR và kịch bản thay đổi để kiểm chứng dự đoán chưa?

### E. Test strategy

- Unit tests kiểm tra quy tắc của từng owner?
- Contract tests bảo vệ public API/event?
- Integration tests bảo vệ use case và runtime wiring?
- Architecture tests bắt import nội bộ/cycle?
- Có test lỗi, timeout, retry, duplicate event và compensation ở mức phù hợp?

**Điểm cần nhớ:** Một boundary tốt không cấm module phụ thuộc nhau; nó xác định **ai được phụ thuộc vào hợp đồng nào, ai sở hữu dữ liệu và thay đổi nào có quyền lan truyền**. Sau refactoring, hãy kiểm chứng source graph, runtime flow và data ownership riêng biệt; dùng architecture tests, contract tests và change-impact scenarios để chứng minh ranh giới thực sự được giữ. Mục tiêu không phải giảm mọi mũi tên hay mọi file được sửa, mà là làm cho mỗi phụ thuộc và mỗi thay đổi **có lý do rõ, có owner và có kiểm tra**.
