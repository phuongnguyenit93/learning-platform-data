# Phân biệt chiều gọi lúc chạy với chiều phụ thuộc mã nguồn

## Mục tiêu bài học

Khi đọc một hệ thống, ta thường thấy thành phần A gọi thành phần B và kết luận rằng A phụ thuộc vào B. Kết luận này có thể đúng trong một thiết kế gọi trực tiếp, nhưng không phải lúc nào cũng đúng với thành phần triển khai cụ thể đang được gọi lúc chạy. Khi một lời gọi đi qua interface, port, callback hoặc cơ chế dependency injection, **chiều điều khiển lúc chạy** và **chiều phụ thuộc trong mã nguồn** có thể khác nhau.

Trong thiết kế liên kết lỏng (Loose Coupling), cần hiểu rõ hai chiều này để biết module nghiệp vụ có đang phụ thuộc vào chi tiết kỹ thuật hay không. Sau bài học, bạn có thể:

- Phân biệt call flow/runtime call với source-code dependency.
- Vẽ riêng đồ thị lời gọi lúc chạy và đồ thị phụ thuộc mã nguồn.
- Giải thích vì sao một service có thể gọi adapter lúc chạy nhưng chỉ phụ thuộc vào abstraction trong mã nguồn.
- Áp dụng Dependency Inversion Principle (DIP), port/adapter và Dependency Injection (DI) để kiểm soát hướng phụ thuộc.
- Kiểm tra kiến trúc bằng import rule, architecture test và cấu hình composition root.

## 1. Hai câu hỏi khác nhau

Khi hai thành phần cộng tác, hãy tách hai câu hỏi:

1. **Lúc chương trình chạy, ai gọi ai?** Câu hỏi này nói về luồng điều khiển: thành phần nào khởi tạo một hành động, gọi phương thức, gửi request hoặc phát thông điệp để thành phần khác xử lý.
2. **Khi biên dịch hoặc phân tích mã nguồn, module nào cần biết định nghĩa của module nào?** Câu hỏi này nói về phụ thuộc mã nguồn: import, tham chiếu kiểu, package reference, API client, annotation, schema hoặc cấu hình liên kết module.

Hai quan hệ có thể trùng nhau, nhưng không bắt buộc. Một caller có thể gọi một đối tượng cụ thể được cung cấp qua interface, trong khi mã nguồn của caller chỉ tham chiếu interface đó.

### 1.1. Chiều gọi lúc chạy (runtime call direction)

Chiều gọi lúc chạy mô tả hướng điều khiển tại một thời điểm thực thi. Theo quy ước của bài này:

> **A → B trong đồ thị runtime nghĩa là A khởi tạo lời gọi hoặc yêu cầu B thực hiện công việc.**

Ví dụ:

```typescript
class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
```

Khi `checkout()` gọi `orders.save()`, luồng điều khiển đi từ `CheckoutService` đến đối tượng đang được giữ trong `orders`. Nếu đối tượng đó là `MySqlOrderRepository`, lời gọi runtime được thực thi bởi adapter MySQL.

Runtime graph hữu ích khi muốn hiểu:

- luồng nghiệp vụ đi qua những thành phần nào;
- thành phần nào gọi dịch vụ hoặc API bên ngoài;
- thứ tự gọi, callback, event handler và phản hồi;
- một request có thể đi qua những nhánh xử lý nào;
- lỗi hoặc độ trễ có thể lan theo luồng điều khiển nào.

### 1.2. Chiều phụ thuộc mã nguồn (source-code dependency direction)

Chiều phụ thuộc mã nguồn mô tả module nào cần biết định nghĩa, hợp đồng hoặc cấu trúc của module khác để biên dịch, kiểm tra kiểu, đóng gói hoặc chạy.

Theo quy ước của bài này:

> **A → B trong đồ thị source dependency nghĩa là mã nguồn của A cần tham chiếu đến định nghĩa hoặc hợp đồng do B cung cấp.**

Các bằng chứng thường gặp:

- `import`, `using`, `require` hoặc package reference;
- tham chiếu đến class, interface, type, function hoặc annotation;
- phụ thuộc vào schema, generated client hoặc SDK;
- cấu hình build/module khai báo một package cần thiết;
- cấu hình framework hoặc DI container liên kết tên implementation với một abstraction.

Đồ thị này hữu ích khi đánh giá module nào bị ảnh hưởng nếu một API hoặc kiểu dữ liệu thay đổi, module nghiệp vụ có biết chi tiết hạ tầng không và có chu trình phụ thuộc ở cấp package hay không.

## 2. Khi hai chiều trùng nhau: gọi trực tiếp lớp cụ thể

Xét một service tự tạo và sử dụng repository cụ thể:

```typescript
import { MySqlOrderRepository } from "./mysql-order-repository";

class CheckoutService {
  private readonly orders = new MySqlOrderRepository();

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
```

Ở đây:

- Runtime: `CheckoutService` gọi `MySqlOrderRepository.save()`.
- Source dependency: module `CheckoutService` import và tạo `MySqlOrderRepository`.

Hai đồ thị đều có quan hệ từ service đến adapter cụ thể. Nếu đổi MySQL sang một hệ lưu trữ khác, module nghiệp vụ phải biết class mới hoặc thay cách khởi tạo. Nếu constructor của adapter đổi do cấu hình kết nối, service cũng có thể phải thay đổi.

Đây là dấu hiệu liên kết chặt khi chi tiết lưu trữ biến động nhưng logic nghiệp vụ phải sửa theo. Vấn đề không nằm ở việc service gọi một repository; vấn đề là mã nguồn nghiệp vụ phụ thuộc trực tiếp vào chi tiết triển khai cụ thể.

## 3. Khi hai chiều khác nhau: gọi qua abstraction

Hãy để module nghiệp vụ định nghĩa khả năng nó cần dưới dạng một hợp đồng nhỏ:

```typescript
// application/ports/order-repository.ts
export interface OrderRepository {
  save(order: Order): Promise<void>;
}

// application/checkout-service.ts
import type { OrderRepository } from "./ports/order-repository";

export class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}

// adapters/mysql/mysql-order-repository.ts
import type { OrderRepository } from "../../application/ports/order-repository";

export class MySqlOrderRepository implements OrderRepository {
  async save(order: Order): Promise<void> {
    // Chuyển Order thành câu lệnh và ghi vào MySQL.
  }
}
```

`CheckoutService` chỉ biết `OrderRepository`. Adapter MySQL biết abstraction để thực hiện hợp đồng đó. Một adapter khác, chẳng hạn `InMemoryOrderRepository`, cũng có thể triển khai cùng hợp đồng.

### 3.1. Đồ thị lời gọi lúc chạy

Khi composition root truyền `MySqlOrderRepository` vào constructor, đối tượng service giữ reference đến adapter. Lúc gọi `save()`, runtime dispatch chuyển lời gọi đến phương thức của adapter:

```mermaid
sequenceDiagram
    participant C as CheckoutService
    participant M as MySqlOrderRepository
    participant DB as MySQL
    Note over C,M: Service gọi qua port OrderRepository; object được inject là MySqlOrderRepository
    C->>M: save(order)
    M->>DB: INSERT order
    DB-->>M: Kết quả lưu
    M-->>C: Hoàn tất lưu
```

Trong mô hình này, **luồng gọi lúc chạy** đi từ `CheckoutService` đến implementation `MySqlOrderRepository`, rồi adapter gọi MySQL. Port biểu diễn hợp đồng mà service sử dụng; nó không nhất thiết là một đối tượng riêng tồn tại lúc chạy. Với TypeScript, interface bị loại khỏi JavaScript sau biên dịch, còn lời gọi phương thức diễn ra trên object adapter thực tế.

### 3.2. Đồ thị phụ thuộc mã nguồn

Đồ thị phụ thuộc mã nguồn lại có hướng khác:

```mermaid
flowchart TB
    C[CheckoutService] -->|imports / refers to| P[OrderRepository port]
    M[MySqlOrderRepository] -->|implements / refers to| P
    R[Composition Root] -->|creates and wires| C
    R -->|creates and wires| M
```

Theo quy ước A → B là A phụ thuộc mã nguồn vào B:

- `CheckoutService` → `OrderRepository` vì service cần hợp đồng để khai báo constructor và gọi phương thức.
- `MySqlOrderRepository` → `OrderRepository` vì adapter cần biết hợp đồng mà nó triển khai.
- `CompositionRoot` → `CheckoutService` và `MySqlOrderRepository` vì điểm lắp ghép cần tạo hai đối tượng cụ thể.
- Không có cạnh source dependency từ `CheckoutService` đến `MySqlOrderRepository` trong thiết kế này.

Như vậy, adapter được gọi lúc chạy nhưng service không cần import adapter cụ thể. Đây là điểm quan trọng của đảo chiều phụ thuộc.

## 4. Dependency Inversion Principle giải thích điều gì?

Dependency Inversion Principle (DIP) là một nguyên tắc SOLID. Có thể diễn đạt thành hai ý:

1. Module cấp cao chứa chính sách hoặc quy tắc nghiệp vụ không nên phụ thuộc trực tiếp vào module cấp thấp chứa chi tiết kỹ thuật. Cả hai nên phụ thuộc vào abstraction phù hợp.
2. Abstraction không nên phụ thuộc vào chi tiết; chi tiết triển khai nên phụ thuộc vào abstraction.

Trong ví dụ trên:

- `CheckoutService` là module cấp cao vì nó điều phối use case thanh toán đơn hàng.
- `MySqlOrderRepository` là chi tiết cấp thấp vì nó thực hiện lưu trữ bằng một công nghệ cụ thể.
- `OrderRepository` là abstraction thể hiện nhu cầu lưu đơn hàng của use case.

Điểm quan trọng là **abstraction thuộc về nhu cầu của module sử dụng nó**. Port `OrderRepository` nên mô tả các thao tác mà ứng dụng cần, không nhất thiết sao chép toàn bộ API của một thư viện ORM hoặc repository cụ thể.

### 4.1. Đảo chiều nào?

Trong thiết kế gọi trực tiếp, module nghiệp vụ tham chiếu lớp hạ tầng. Trong thiết kế đảo chiều, module nghiệp vụ tham chiếu abstraction của chính nó, còn adapter hạ tầng phụ thuộc vào abstraction đó để triển khai.

```mermaid
flowchart LR
    subgraph Before[Phụ thuộc trực tiếp]
      direction LR
      H1[CheckoutService] --> L1[MySqlRepository]
    end
    subgraph After[Phụ thuộc vào abstraction]
      direction LR
      H2[CheckoutService] --> P[OrderRepository]
      L2[MySqlRepository] --> P
    end
```

Điều được đảo chiều là **quan hệ phụ thuộc mã nguồn**. Luồng điều khiển nghiệp vụ vẫn có thể đi từ `CheckoutService` đến `MySqlOrderRepository` khi chạy. Không nên nhầm DIP với việc bắt chương trình phải gọi ngược từ adapter về service ở mọi thao tác.

### 4.2. Không phải interface nào cũng tạo ra DIP

Nếu ta tạo một interface trong package hạ tầng rồi module nghiệp vụ import interface đó, module cấp cao vẫn phụ thuộc vào package cấp thấp. Tên kiểu là `IOrderRepository` hay `OrderRepository` không tự quyết định hướng phụ thuộc.

Hãy xem:

- Ai sở hữu hợp đồng và định nghĩa hành vi cần thiết?
- Package nào chứa abstraction?
- Module nghiệp vụ import abstraction từ đâu?
- Adapter có phụ thuộc vào abstraction hay abstraction lại import kiểu của adapter?
- Hợp đồng có chứa kiểu ORM, HTTP client hoặc chi tiết của nhà cung cấp không?

Một abstraction tốt giúp giữ ngôn ngữ và kiểu dữ liệu của module nghiệp vụ ở phía trong ranh giới, đồng thời cho phép adapter chuyển đổi sang chi tiết kỹ thuật của nó.

## 5. Dependency Injection và composition root

DIP quy định hướng phụ thuộc mong muốn. Dependency Injection là kỹ thuật cung cấp một đối tượng phụ thuộc từ bên ngoài vào thành phần cần nó. Composition root là điểm tập trung việc tạo và nối các đối tượng của ứng dụng.

### 5.1. Constructor injection

```typescript
class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly receipts: ReceiptSender,
  ) {}
}
```

Các phụ thuộc bắt buộc được thể hiện ngay tại constructor. Người đọc biết service cần những khả năng nào và test có thể cung cấp fake hoặc stub phù hợp.

### 5.2. Lắp ghép tại composition root

```typescript
const orderRepository = new MySqlOrderRepository(databasePool);
const receiptSender = new SmtpReceiptSender(smtpClient);

const checkoutService = new CheckoutService(
  orderRepository,
  receiptSender,
);
```

Composition root là nơi biết cả các lớp cụ thể lẫn service cần abstraction. Đây là vị trí hợp lý để import implementation, đọc cấu hình và quản lý vòng đời đối tượng.

Trong ứng dụng nhỏ, composition root có thể là file bootstrap. Trong ứng dụng lớn, DI container có thể tự động tạo object graph. Dù dùng container hay lắp ghép thủ công, nguyên tắc vẫn giống nhau: service công bố các phụ thuộc cần thiết, còn điểm khởi tạo chọn implementation.

### 5.3. DI không đồng nghĩa với Service Locator

Với DI, phụ thuộc được truyền vào constructor hoặc phương thức:

```typescript
class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}
}
```

Với Service Locator, service tự tra cứu dependency ẩn bên trong:

```typescript
class CheckoutService {
  async checkout(order: Order): Promise<void> {
    const orders = ServiceLocator.get<OrderRepository>("orders");
    await orders.save(order);
  }
}
```

Service Locator che giấu danh sách phụ thuộc và khiến test cần cấu hình trạng thái locator toàn cục. DI làm dependency rõ ngay trong API của class. Một DI container vẫn có thể được dùng ở composition root; điều cần tránh là để mọi class tự truy vấn container như một service locator.

## 6. Những trường hợp runtime call và source dependency khác nhau

Không chỉ DIP mới làm hai chiều khác nhau. Một số cơ chế phổ biến:

| Cơ chế | Chiều runtime/control flow | Phụ thuộc mã nguồn thường thấy |
|---|---|---|
| Interface + implementation injection | Service gọi object adapter được inject. | Service và adapter cùng tham chiếu abstraction. |
| Callback | Framework hoặc thư viện gọi callback do ứng dụng cung cấp. | Ứng dụng tham chiếu kiểu callback/API framework; framework không nhất thiết phụ thuộc module ứng dụng cụ thể. |
| Plugin/hook | Host gọi plugin khi điểm mở rộng được kích hoạt. | Plugin phụ thuộc hợp đồng extension; host nạp plugin qua registry hoặc cấu hình. |
| Event/message | Producer phát event, consumer nhận và xử lý sau đó. | Hai bên phụ thuộc schema/topic contract; không nhất thiết có lời gọi trực tiếp giữa module. |
| RPC/HTTP | Service A gửi request đến service B. | A thường phụ thuộc client/contract/schema; không import source code nội bộ của B. |
| Framework lifecycle | Framework gọi handler hoặc controller. | Ứng dụng tham chiếu framework API; framework gọi mã ứng dụng qua điểm mở rộng. |

### 6.1. Callback đảo chiều điều khiển

Ví dụ một thư viện sắp xếp nhận hàm so sánh từ ứng dụng:

```typescript
items.sort((left, right) => compareByPriority(left, right));
```

Ứng dụng cung cấp callback, nhưng trong lúc sắp xếp, thư viện gọi callback đó. Luồng điều khiển đi từ thư viện đến hàm ứng dụng. Source dependency có thể chỉ gồm ứng dụng import API `sort` của thư viện và truyền một hàm phù hợp với kiểu callback. Thư viện không cần import module chứa callback cụ thể.

### 6.2. Event không phải lời gọi đồng bộ

Khi `OrderService` publish `OrderPaid`, nó không nhất thiết gọi `ReportingService` trực tiếp. Broker chuyển event đến consumer sau đó. Có thể vẽ quan hệ runtime/message flow từ producer đến broker rồi đến consumer, nhưng cần ghi rõ đây là publish/consume chứ không phải call stack đồng bộ.

Hai module thường phụ thuộc vào event contract. Nếu consumer cần thêm field, producer và consumer phải phối hợp version schema, dù không có import trực tiếp giữa hai service.

## 7. Cách đọc hai đồ thị mà không nhầm lẫn

Khi khảo sát một luồng, hãy tạo hai sơ đồ riêng hoặc dùng hai kiểu cạnh khác nhau.

| Thuộc tính | Đồ thị runtime | Đồ thị source dependency |
|---|---|---|
| Câu hỏi | Ai gọi/yêu cầu ai khi chạy? | Module nào cần biết định nghĩa/hợp đồng của module nào? |
| Cạnh | Call, dispatch, callback, publish, consume | Import, type reference, implements, package/build reference |
| Bằng chứng | Trace, call stack, sequence, log, cấu hình runtime | Import graph, package manifest, compiler/build graph, architecture rule |
| Biến động theo | Request, nhánh xử lý, cấu hình và thời điểm | Cấu trúc package, kiểu, API và cấu hình build |
| Dùng để | Hiểu luồng nghiệp vụ, thứ tự, lỗi và độ trễ | Đánh giá coupling, ranh giới module, chu trình và khả năng thay đổi |

### Quy trình phân tích

1. **Chọn một use case:** ví dụ checkout cần lưu đơn hàng và gửi biên nhận.
2. **Vẽ runtime flow:** theo dõi các lời gọi, dispatch, callback và thông điệp thực tế.
3. **Vẽ source dependencies:** kiểm tra import, type reference, package và hợp đồng được dùng.
4. **Đánh dấu abstraction:** chỉ ra port/interface mà module cấp cao sử dụng.
5. **Tìm implementation được nối:** đọc composition root hoặc cấu hình DI để biết object nào được cung cấp lúc chạy.
6. **So sánh hai đồ thị:** tìm nơi module nghiệp vụ đang import trực tiếp chi tiết kỹ thuật hoặc nơi cấu hình tạo ra implementation ngoài dự kiến.
7. **Đánh giá ranh giới:** kiểm tra hợp đồng có nhỏ, ổn định và thuộc đúng module không.

Ví dụ ghi nhận cho use case checkout:

| Quan hệ | Runtime | Source dependency |
|---|---|---|
| Checkout gọi repository | `CheckoutService` gọi method trên adapter đang được inject. | `CheckoutService` tham chiếu `OrderRepository` port. |
| Adapter lưu dữ liệu | `MySqlOrderRepository` gọi database client. | Adapter tham chiếu port, đồng thời import driver/SDK MySQL. |
| Chọn implementation | Composition root tạo và truyền adapter vào service. | Composition root import service và adapter cụ thể. |
| Đổi MySQL sang in-memory | Runtime dispatch chuyển sang object in-memory sau khi lắp ghép lại. | Chỉ composition root/configuration thay implementation; service tiếp tục phụ thuộc port. |

## 8. Đánh giá hướng phụ thuộc trong kiến trúc

Khi đọc source dependency graph, hãy tìm các dấu hiệu sau:

- **Module nghiệp vụ import hạ tầng:** ví dụ domain hoặc application package import ORM, HTTP framework hay SDK nhà cung cấp.
- **Abstraction nằm sai phía:** port được khai báo trong package hạ tầng khiến module nghiệp vụ phải phụ thuộc vào package đó.
- **Kiểu nội bộ rò qua hợp đồng:** interface chứa ORM entity, database transaction hoặc kiểu riêng của nhà cung cấp.
- **Chu trình package:** module A import B, B lại import A, khiến việc tách, kiểm thử và build độc lập khó hơn.
- **Composition root phân tán:** nhiều nơi tự tạo adapter khiến lựa chọn implementation và vòng đời đối tượng khó kiểm soát.
- **Dependency ẩn:** Service Locator, global singleton hoặc static factory làm phụ thuộc không thể hiện trong constructor/API.

Một số chỉ dấu cần diễn giải theo bối cảnh. Module application có thể cần một thư viện logging hoặc clock qua abstraction; không phải mọi import thư viện ngoài đều vi phạm DIP. Hãy xem đó có phải chi tiết dễ biến động, có kéo theo nhiều kiểu kỹ thuật và có làm chính sách nghiệp vụ phụ thuộc vào framework không.

## 9. Kiểm tra hướng phụ thuộc bằng công cụ và test

### 9.1. Kiểm tra import và package graph

Phân tích import tĩnh để tìm module nào tham chiếu package nào. Với mỗi cạnh đáng chú ý, xác định:

- import là type-only hay runtime;
- module nào sở hữu định nghĩa;
- dependency là trực tiếp hay thông qua barrel/re-export;
- package có kéo theo một framework hoặc SDK vào lớp nghiệp vụ không.

Type-only import vẫn là phụ thuộc mã nguồn vì module cần kiểu để kiểm tra/biên dịch, dù có thể không tạo import runtime trong JavaScript sau transpile.

### 9.2. Kiểm tra composition root và binding

Đọc nơi khởi tạo ứng dụng, cấu hình DI container, factory hoặc plugin registry. Xác minh abstraction nào được nối với implementation nào trong từng môi trường. Đừng kết luận implementation runtime chỉ từ tên interface hoặc type annotation.

### 9.3. Architecture test

Có thể tự động kiểm tra quy tắc như:

- domain không import infrastructure;
- application chỉ tham chiếu domain và port được phép;
- adapter có thể phụ thuộc vào port nhưng port không import adapter;
- package không tạo chu trình ngoài các ngoại lệ đã chấp thuận;
- module nghiệp vụ không import SDK của nhà cung cấp trực tiếp.

Ví dụ quy tắc ở mức khái niệm:

```text
ALLOW: application -> domain
ALLOW: application -> application.ports
ALLOW: infrastructure.adapters -> application.ports
FORBID: domain -> infrastructure
FORBID: application -> infrastructure.adapters
```

Các quy tắc cụ thể cần phù hợp cấu trúc package của dự án. Architecture test kiểm tra source dependency; nó không thay thế integration test xác nhận adapter thực sự được nối và hoạt động lúc chạy.

### 9.4. Kiểm thử runtime behavior

Unit test của service có thể inject fake để xác nhận service gọi đúng hợp đồng và xử lý kết quả/lỗi. Contract test kiểm tra adapter tuân thủ port. Integration test kiểm tra adapter với hạ tầng thật. Ba loại test này bổ sung cho architecture test thay vì thay thế lẫn nhau.

## 10. Những nhầm lẫn thường gặp

- **Cho rằng ai được gọi thì source code phải import class cụ thể của bên được gọi:** khi dùng abstraction và DI, caller có thể chỉ tham chiếu port.
- **Cho rằng đảo chiều phụ thuộc nghĩa là đảo ngược luồng nghiệp vụ:** service vẫn có thể gọi adapter lúc chạy; thứ thay đổi là hướng tham chiếu mã nguồn.
- **Cho rằng đặt interface ở đâu cũng được:** nếu abstraction thuộc package hạ tầng, module nghiệp vụ vẫn bị kéo theo chi tiết cấp thấp.
- **Cho rằng DI container tự tạo ra DIP:** container chỉ lắp ghép object; service vẫn có thể phụ thuộc trực tiếp vào class cụ thể.
- **Nhầm callback/event với lời gọi đồng bộ:** framework có thể gọi callback sau đó, còn event consumer xử lý độc lập qua broker.
- **Chỉ đọc sequence diagram để kết luận coupling:** sequence diagram cho biết runtime flow, không cho thấy đầy đủ import/package dependency.
- **Chỉ đọc import graph để kết luận runtime:** import không chứng minh method nào được gọi trong một request cụ thể hoặc implementation nào được inject.
- **Bỏ qua type-only import:** không tạo runtime import vẫn có thể tạo phụ thuộc biên dịch và ràng buộc hợp đồng.
- **Coi mọi dependency đều xấu:** module cần phụ thuộc vào hợp đồng để cộng tác. Mục tiêu là hướng phụ thuộc đến abstraction ổn định và giới hạn chi tiết cần biết.

## 11. Checklist tự đánh giá

- [ ] Tôi đã xác định rõ cạnh runtime là lời gọi từ bên khởi tạo đến bên xử lý chưa?
- [ ] Tôi đã xác định rõ cạnh source dependency là module cần tham chiếu đến định nghĩa/hợp đồng nào chưa?
- [ ] Hai đồ thị được phân biệt và dùng quy ước mũi tên nhất quán chưa?
- [ ] Module nghiệp vụ có tham chiếu abstraction phù hợp thay vì implementation hạ tầng không?
- [ ] Abstraction có nằm ở phía sở hữu nhu cầu sử dụng và giữ hợp đồng nhỏ không?
- [ ] Adapter có phụ thuộc vào abstraction để triển khai hợp đồng không?
- [ ] Composition root có tập trung việc chọn và nối implementation không?
- [ ] Có dependency ẩn qua Service Locator, global state hoặc static factory không?
- [ ] Import/package rules có được kiểm tra tự động khi cần không?
- [ ] Unit, contract và integration test có xác nhận cả hành vi lẫn adapter runtime không?

Phân biệt chiều gọi lúc chạy với chiều phụ thuộc mã nguồn giúp ta hiểu vì sao một service có thể gọi một adapter mà không phụ thuộc vào lớp cụ thể của adapter đó. Hãy quan sát runtime flow để hiểu chương trình cộng tác, quan sát source dependency graph để hiểu module bị ràng buộc bởi định nghĩa nào, rồi dùng DIP và DI để hướng các phụ thuộc mã nguồn về những hợp đồng ổn định.
