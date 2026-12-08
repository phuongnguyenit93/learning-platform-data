# Phát hiện logic nghiệp vụ bị đặt rải rác ở các lớp bên ngoài

Một lớp có các trường dữ liệu, constructor, getter và setter nhưng hầu như không có hành vi có thể được gọi là **Data Class** (*lớp chỉ chứa dữ liệu*). Điều đó **không tự động là thiết kế sai**: DTO để truyền dữ liệu qua HTTP, record ORM hay read model dùng cho báo cáo thường cố ý chỉ mang dữ liệu. Rủi ro xuất hiện khi một đối tượng được xem là **mô hình miền nghiệp vụ**, nhưng các quy tắc và bất biến của nó lại do nhiều lớp bên ngoài tự kiểm tra, tính toán và thay đổi trạng thái.

Giả sử `Order` có trường `status`, `lines` và `tier`. Một service xác nhận đơn, service khác hủy đơn, controller thứ ba tự gán `status = "confirmed"`, trong khi các màn hình tính tổng tiền theo công thức riêng. Lúc này, đối tượng đơn hàng không còn kiểm soát được **trạng thái hợp lệ** của chính mình. Sự thiếu tập trung có thể gây **Feature Envy**, **Duplicate Code**, **Shotgun Surgery** và rủi ro sửa một nhánh nhưng quên nhánh khác.

Bài học thuộc chương **Lớp chỉ chứa dữ liệu** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp thay vì sửa máy móc. Mục tiêu riêng của bài là:

> **Phát hiện khi tri thức và hành vi nghiệp vụ liên quan đến một đối tượng đang bị phân tán ở các lớp bên ngoài; xác định đúng chủ sở hữu quy tắc trước khi quyết định di chuyển hành vi hay giữ dữ liệu thụ động.**

## 1. Data Class là gì và tại sao cần chẩn đoán?

Trong cách nói về code smell, **Data Class** thường chỉ lớp chủ yếu lưu trường dữ liệu và cung cấp getter/setter, còn các hành vi thực sự liên quan đến dữ liệu đó nằm ở nơi khác. Một phiên bản phổ biến là **anemic domain model**: mô hình miền có tên của thực thể nghiệp vụ, nhưng gần như chỉ đóng vai container; service bên ngoài quyết định mọi quy tắc thay đổi trạng thái.

Ví dụ:

~~~ts
export class OrderData {
  constructor(
    public id: string,
    public status: "draft" | "confirmed" | "cancelled",
    public lines: Array<{
      unitPriceCents: number;
      quantity: number;
    }>
  ) {}
}

// Bất kỳ caller nào có tham chiếu đều có thể làm điều này:
const order = new OrderData("o-1", "draft", []);
order.status = "confirmed"; // Xác nhận đơn rỗng, không kiểm tra gì.
~~~

Vấn đề ở đây không phải việc lớp có ít phương thức, mà là **quy tắc "chỉ xác nhận đơn hợp lệ" không được bảo vệ tại điểm thay đổi trạng thái**. Một controller mới có thể bỏ qua service đang kiểm tra quy tắc. Nếu có nhiều nơi tự cập nhật `status`, càng khó đảm bảo bất biến.

### 1.1. Phân biệt biểu hiện với nguyên nhân

| Quan sát | Có thể là vấn đề | Chưa thể kết luận |
| --- | --- | --- |
| Lớp chỉ có getter và setter | Bất biến có thể bị đẩy sang consumer | Không phải mọi lớp thụ động đều là smell |
| Nhiều service đọc cùng nhiều trường | Có thể xuất hiện **Feature Envy** | Một mapper/serializer có lý do chính đáng để đọc nhiều trường |
| Các lớp ngoài tự gán trạng thái | Quy tắc chuyển trạng thái có thể bị phân tán | Có thể có một tầng điều phối được thiết kế có kiểm soát |
| Nhiều nơi lặp `if (order.status === ...)` | Có thể là cùng một quy tắc bị lặp | Các nhánh có thể thuộc mục đích khác nhau: hiển thị, quyền, lưu trữ |
| Thay một quy tắc cần sửa nhiều nơi | Nguy cơ **Shotgun Surgery** | Thay đổi giao thức có thể hợp lệ khi nhiều adapter cần cập nhật |
| Domain object rất lớn, nhiều phương thức | Có thể đã gom quá nhiều trách nhiệm | Thêm hành vi không luôn làm cohesion tốt hơn |

**Kích thước không phải tiêu chí chính.** Một class dài 500 dòng có thể chỉ là generated DTO; một class gồm ba trường với setter mở và quy tắc quan trọng nằm ở bảy nơi có thể là rủi ro thiết kế lớn hơn.

### 1.2. Chẩn đoán dựa trên quyền sở hữu bất biến

**Bất biến (invariant)** là điều phải đúng đối với mọi trạng thái hợp lệ trong một phạm vi nghiệp vụ. Ví dụ:

- Một đơn đã xác nhận không được chuyển về `draft` chỉ bằng phép gán trường.
- Đơn không có dòng hàng không được xác nhận nếu chính sách quy định phải có sản phẩm.
- Tổng tiền phải dùng cùng đơn vị cent và quy tắc làm tròn.
- Hóa đơn đã phát hành phải giữ số tiền đã chốt, không tính lại tùy ý bằng chính sách hôm nay.

Hỏi: **Ai bảo vệ các bất biến này?** Nếu câu trả lời là "mỗi service tự nhớ gọi validator trước khi gán", ta có một giả thuyết rõ ràng về Data Class mang quá ít trách nhiệm.

## 2. Cách phát hiện logic nghiệp vụ đang bị đặt rải rác

Đừng dừng ở việc nhìn vào class; hãy đọc **những nơi sử dụng đối tượng** và hỏi hành vi nào thật sự thuộc về nó.

### 2.1. Dấu hiệu 1 — Getter/setter phục vụ những quyết định nằm ngoài

~~~ts
function confirmOrder(order: OrderData): void {
  if (order.status !== "draft") {
    throw new Error("Only draft orders can be confirmed");
  }
  if (order.lines.length === 0) {
    throw new Error("Empty order cannot be confirmed");
  }
  order.status = "confirmed";
}
~~~

Hàm ngoài vừa kiểm tra trạng thái, vừa đọc các trường liên quan, vừa trực tiếp thay đổi trạng thái. Nếu `OrderData` thực sự đại diện cho **đơn hàng có vòng đời và bất biến**, hành vi `confirm` có thể thuộc về đối tượng đó. Một caller khác dùng setter trực tiếp có thể đi vòng qua quy tắc.

### 2.2. Dấu hiệu 2 — Cùng quy tắc xuất hiện ở nhiều service

~~~ts
class CheckoutController {
  canConfirm(order: OrderData): boolean {
    return order.status === "draft" &&
      order.lines.length > 0;
  }
}

class OrderBatchJob {
  canConfirm(order: OrderData): boolean {
    return order.lines.length !== 0 &&
      order.status === "draft";
  }
}
~~~

Hai phương thức diễn đạt gần như cùng **quy tắc đủ điều kiện xác nhận**, nhưng một thay đổi như "đơn phải có ít nhất một dòng với số lượng dương" có thể được áp dụng ở một nơi mà quên nơi kia.

Tuy nhiên, cần xác nhận cả hai thật sự có **cùng semantics**. Nếu controller chỉ bật/tắt nút UI còn batch job chịu trách nhiệm bảo vệ thao tác trên server, UI có thể dùng phép kiểm tra để hỗ trợ trải nghiệm, nhưng **phía server vẫn phải thực thi bất biến**. Không nên coi validation phía UI là nguồn bảo vệ duy nhất.

### 2.3. Dấu hiệu 3 — Một thao tác nhỏ tạo nhiều sửa đổi cùng lý do

Khi đổi quy tắc hủy đơn từ "chỉ hủy bản nháp" thành "cho phép hủy đơn đã xác nhận nếu chưa thanh toán", team phải sửa:

- `OrderCancellationService.cancel`;
- `OrderController.cancel`;
- `OrderBatchJob.cancel`;
- `OrderRepository.updateStatus` nếu repository đang tự áp quy tắc;
- nhiều đoạn test dùng cùng các hằng và điều kiện.

Đây là ứng viên **Shotgun Surgery**: một quy tắc phân tán qua nhiều chủ sở hữu. Đọc lịch sử PR và test để phân biệt những nơi **quyết định điều kiện** với những nơi chỉ **hiển thị trạng thái** hoặc **lưu kết quả**.

### 2.4. Dấu hiệu 4 — Service vừa làm chính sách vừa làm hạ tầng

Một `OrderService` có 800 dòng vừa tính giá, kiểm tra trạng thái, viết SQL, gọi cổng thanh toán và gửi mail. Nhiều thao tác nghiệp vụ đọc toàn bộ trường `OrderData` và tự cập nhật chúng. Lúc này có thể đồng thời thấy:

- **Data Class:** thực thể không bảo vệ quy tắc của nó;
- **Large Class:** service ôm nhiều lý do thay đổi;
- **Long Method:** use case chứa cả kiểm tra, tính toán và I/O;
- **Feature Envy:** service thường xuyên truy cập trường của đối tượng khác;
- **Duplicate Code:** cùng điều kiện xuất hiện ở nhiều luồng.

Vì vậy, "thêm vài phương thức vào `OrderData`" chưa chắc đủ; cần xác định **ranh giới trách nhiệm** của domain model, application service và tầng hạ tầng.

## 3. Ma trận trách nhiệm: ai sở hữu dữ liệu, hành vi và thay đổi?

Một bước đơn giản là lập bảng các **quy tắc** và **nơi chúng được thực thi**.

| Quy tắc hoặc hành vi | Nơi đang xuất hiện | Chủ sở hữu có thể phù hợp | Câu hỏi cần xác minh |
| --- | --- | --- | --- |
| Đơn phải ở trạng thái draft trước khi xác nhận | Checkout, batch, controller | Domain object `Order` hoặc module miền đơn hàng | Đây có phải một bất biến chung cho mọi con đường xác nhận? |
| Không xác nhận đơn rỗng | Checkout, batch | `Order.confirm()` / `canConfirm()` | Dòng hàng nào được coi là hợp lệ? |
| Hủy chỉ khi còn draft | Cancellation service, job | `Order.cancel()` | Có phiên bản hợp đồng hoặc trạng thái hoàn tiền riêng? |
| Tổng tiền theo hạng thành viên | Presenter, checkout, report | Pricing policy/domain service hoặc `Order` nếu quy tắc thực sự thuộc nó | Giá là hiện hành hay snapshot giao dịch đã chốt? |
| Lưu đơn vào database | Repository | Tầng persistence | Có transaction/optimistic lock không? |
| Gửi email sau xác nhận | Application service / message handler | Tầng điều phối/integration | Retry, idempotency, lỗi gửi được xử lý thế nào? |
| Biến order thành JSON | Mapper/serializer | Adapter ở boundary | Có phiên bản và contract DTO nào cần giữ không? |

Không phải mọi thao tác **đọc** `Order` đều phải được chuyển vào `Order`. Chẳng hạn:

- `OrderRepository.save(order)` thuộc hạ tầng lưu trữ, dù cần đọc trạng thái.
- `OrderDtoMapper.toResponse(order)` thuộc ranh giới biểu diễn dữ liệu.
- `CheckoutApplicationService` điều phối persistence, payment và publish event.
- `FraudDecisionService` có thể cần dữ liệu từ nhiều aggregate hoặc một dịch vụ bên ngoài.

Điều nên cân nhắc chuyển vào domain object là **hành vi có cùng bất biến và cùng lý do thay đổi với trạng thái mà đối tượng sở hữu**.

## 4. Ví dụ trước refactoring: Order chỉ là túi dữ liệu

Giả sử một ứng dụng có đơn hàng ở ba trạng thái `draft`, `confirmed`, `cancelled`. Chính sách minh họa:

1. Chỉ **đơn nháp** mới được xác nhận; đơn nháp phải có ít nhất một dòng hàng.
2. Chỉ **đơn nháp** mới được hủy.
3. Khách VIP trả 90% tổng tiền hàng, khách standard trả 100%.
4. Đơn giá biểu diễn bằng **cent**, số lượng là số nguyên dương; tổng nằm trong miền số an toàn của JavaScript.

Ta chưa đưa quy tắc tồn kho, thanh toán, tỷ giá hoặc hoàn tiền vào ví dụ; chúng cần hợp đồng riêng trong hệ thống thực.

~~~ts
// model/order-data.ts
export type Tier = "standard" | "vip";
export type OrderStatus = "draft" | "confirmed" | "cancelled";

export type OrderLine = {
  unitPriceCents: number;
  quantity: number;
};

export class OrderData {
  constructor(
    public id: string,
    public tier: Tier,
    public status: OrderStatus,
    public lines: OrderLine[]
  ) {}
}
~~~

Các nơi bên ngoài chứa quy tắc:

~~~ts
// application/order-confirmation-service.ts
import { OrderData } from "../model/order-data";

export class OrderConfirmationService {
  confirm(order: OrderData): void {
    if (order.status !== "draft") {
      throw new Error("Only draft orders can be confirmed");
    }
    if (order.lines.length === 0) {
      throw new Error("Empty order cannot be confirmed");
    }
    order.status = "confirmed";
  }
}
~~~

~~~ts
// application/order-cancellation-service.ts
import { OrderData } from "../model/order-data";

export class OrderCancellationService {
  cancel(order: OrderData): void {
    if (order.status !== "draft") {
      throw new Error("Only draft orders can be cancelled");
    }
    order.status = "cancelled";
  }
}
~~~

~~~ts
// presentation/order-price-presenter.ts
import { OrderData } from "../model/order-data";

export class OrderPricePresenter {
  payableCents(order: OrderData): number {
    const subtotal = order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
    const payableBps = order.tier === "vip" ? 9_000 : 10_000;
    return Math.round(subtotal * payableBps / 10_000);
  }
}
~~~

Ở một endpoint chưa được kiểm soát, developer có thể bỏ qua `OrderConfirmationService`:

~~~ts
// Cách gọi làm lộ vấn đề thiết kế, KHÔNG nên sao chép:
const order = new OrderData("ord_1", "vip", "draft", []);
order.status = "confirmed"; // Đơn rỗng vẫn được xác nhận.
order.lines.push({ unitPriceCents: -10, quantity: 3 });
~~~

Trong một ứng dụng thực, code còn có thể gán các giá trị sai sau khi đã chạy validator một lần. **Quy tắc kiểm tra rải ở service không đủ bảo vệ dữ liệu khi đối tượng cho phép mutation tự do.**

### 4.1. Những giả thuyết cần điều tra trước khi sửa

- `OrderData` có thật sự được thiết kế là **domain entity**, hay chỉ là **DTO nhận từ API**?
- Có những nơi nào đang đọc/ghi `status`, `tier`, `lines`? Nơi nào là điểm thay đổi trạng thái hợp lệ?
- `OrderConfirmationService` và `OrderCancellationService` có logic khác ngoài guard và phép gán không?
- Một quy tắc chuyển trạng thái có được kiểm tra ở một **transaction/aggregate boundary** duy nhất không?
- Công thức giá thuộc vòng đời của đơn hay một **pricing policy** thay đổi độc lập?
- Caller, serializer và ORM đang phụ thuộc vào public mutable fields hoặc constructor nào?

Chỉ khi đã trả lời, ta mới quyết định chuyển hành vi, đóng gói dữ liệu hay giữ DTO riêng biệt.

## 5. Hình ảnh trực quan: từ hành vi phân tán đến chủ sở hữu rõ ràng

~~~mermaid
flowchart TD
    subgraph Before["Trước: domain data không tự bảo vệ"]
        D["OrderData<br/>status / lines / tier"]
        C1["ConfirmationService<br/>tự kiểm tra và gán"]
        C2["CancellationService<br/>tự kiểm tra và gán"]
        C3["PricePresenter<br/>tự tính giá"]
        C4["Controller khác<br/>gán status trực tiếp"]
        C1 --> D
        C2 --> D
        C3 --> D
        C4 --> D
    end
    subgraph After["Sau: trách nhiệm được đặt tên"]
        O["Order<br/>confirm / cancel / payableCents"]
        A["Application Service<br/>điều phối"]
        R["Repository<br/>lưu snapshot"]
        M["DTO Mapper<br/>chuyển đổi biên"]
        A --> O
        A --> R
        M --> O
    end
~~~

Sơ đồ sau không hứa hẹn rằng mọi ứng dụng phải theo mô hình lớp hướng đối tượng. Nó minh họa **một phương án**: tập trung những bất biến cùng thuộc vòng đời `Order`, giữ nghiệp vụ điều phối bên ngoài và để DTO/ORM ở ranh giới.

## 6. Refactoring có chủ đích: Order bảo vệ hành vi của mình

Để minh họa một đích đến, ta giữ nguyên chính sách xác nhận, hủy và tính tiền. Phiên bản mới:

- Che trạng thái và danh sách dòng hàng khỏi phép gán trực tiếp của caller;
- Sao chép dữ liệu đầu vào để việc sửa mảng bên ngoài không làm thay đổi trạng thái bên trong;
- Xác thực dữ liệu cơ bản tại điểm tái tạo domain object;
- Cung cấp các thao tác có ý nghĩa như `confirm()`, `cancel()`, `payableCents()`;
- Cho phép xuất một **snapshot** để lưu hoặc biểu diễn, không lộ tham chiếu có thể sửa được vào dữ liệu nội bộ.

### 6.1. Ví dụ TypeScript: domain object có bất biến

~~~ts
// domain/order.ts
export type Tier = "standard" | "vip";
export type OrderStatus = "draft" | "confirmed" | "cancelled";

export type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

export type OrderSnapshot = Readonly<{
  id: string;
  tier: Tier;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

export class Order {
  private readonly id: string;
  private readonly tier: Tier;
  private status: OrderStatus;
  private readonly lines: readonly OrderLine[];

  private constructor(data: OrderSnapshot) {
    if (!data.id.trim()) {
      throw new Error("Order id is required");
    }
    if (data.tier !== "standard" && data.tier !== "vip") {
      throw new Error("Unsupported tier");
    }
    if (
      data.status !== "draft" &&
      data.status !== "confirmed" &&
      data.status !== "cancelled"
    ) {
      throw new Error("Unsupported order status");
    }
    if (!Array.isArray(data.lines)) {
      throw new Error("Order lines must be an array");
    }

    // Chặn các trường hợp sai dạng số trong ví dụ.
    let subtotalCents = 0;
    const validatedLines = data.lines.map((line) => {
      if (
        !Number.isSafeInteger(line.unitPriceCents) ||
        line.unitPriceCents < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("Invalid order line");
      }
      const lineTotal = line.unitPriceCents * line.quantity;
      if (!Number.isSafeInteger(lineTotal)) {
        throw new Error("Line total exceeds safe integer range");
      }
      subtotalCents += lineTotal;
      if (!Number.isSafeInteger(subtotalCents)) {
        throw new Error("Subtotal exceeds safe integer range");
      }
      return Object.freeze({
        unitPriceCents: line.unitPriceCents,
        quantity: line.quantity,
      });
    });

    if (data.status === "confirmed" && validatedLines.length === 0) {
      throw new Error("Confirmed order cannot be empty");
    }

    this.id = data.id;
    this.tier = data.tier;
    this.status = data.status;
    this.lines = Object.freeze(validatedLines);
  }

  static fromSnapshot(data: OrderSnapshot): Order {
    return new Order(data);
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  confirm(): void {
    if (this.status !== "draft") {
      throw new Error("Only draft orders can be confirmed");
    }
    if (this.lines.length === 0) {
      throw new Error("Empty order cannot be confirmed");
    }
    this.status = "confirmed";
  }

  cancel(): void {
    if (this.status !== "draft") {
      throw new Error("Only draft orders can be cancelled");
    }
    this.status = "cancelled";
  }

  payableCents(): number {
    const subtotal = this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
    const payableBps = this.tier === "vip" ? 9_000 : 10_000;
    return Math.round(subtotal * payableBps / 10_000);
  }

  snapshot(): OrderSnapshot {
    return {
      id: this.id,
      tier: this.tier,
      status: this.status,
      lines: this.lines.map((line) => ({ ...line })),
    };
  }
}
~~~

Giờ đây, người gọi không thể gán `order.status = "confirmed"` bằng TypeScript bình thường vì trường là `private`. Phương thức `confirm()` là **điểm sở hữu bất biến** của quá trình xác nhận; `cancel()` sở hữu điều kiện hủy. `payableCents()` trả về cùng phép tính đã được xác nhận trong ví dụ.

**Giới hạn cần nói rõ:**

- `private` của TypeScript là ràng buộc ở cấp kiểu; JavaScript, ép kiểu không an toàn hoặc các cơ chế runtime khác có thể đi vòng qua bảo vệ. Nếu cần private ở runtime, có thể dùng trường `#private` và vẫn phải kiểm tra dữ liệu ở boundary.
- `readonly` không tự làm object bất biến lúc chạy. Ví dụ dùng **bản sao** và `Object.freeze` cho mảng và từng dòng trong phạm vi đơn giản này; `snapshot()` trả bản sao mới.
- Factory `fromSnapshot` được gán kiểu `OrderSnapshot`, **không đồng nghĩa có thể truyền trực tiếp `unknown` từ HTTP/JSON**. Phải validate hình dạng dữ liệu tại ranh giới trước khi gọi; constructor kiểm tra một số bất biến nhưng không thay thế toàn bộ schema validation.
- Ví dụ dùng phép tính số nguyên trong giới hạn an toàn và `Math.round` theo chính sách đã nêu. Ứng dụng thanh toán thật phải xử lý tiền tệ, thuế, giảm giá chồng nhau, thời điểm chính sách và làm tròn bằng hợp đồng riêng.
- `fromSnapshot` dùng để tái tạo cả trạng thái `confirmed`/`cancelled`; **không nên mở endpoint công khai cho client gửi tùy ý trạng thái này**. Chỉ nơi tin cậy, như repository, được phép hydrate snapshot đã xác minh.

### 6.2. Đặt service điều phối ở đâu sau refactoring?

~~~ts
// application/confirm-order.ts
import { Order } from "../domain/order";

export interface OrderRepository {
  load(orderId: string): Promise<Order>;
  save(order: Order): Promise<void>;
}

export class ConfirmOrderUseCase {
  constructor(private readonly orders: OrderRepository) {}

  async execute(orderId: string): Promise<void> {
    const order = await this.orders.load(orderId);
    order.confirm();
    await this.orders.save(order);
  }
}
~~~

**`ConfirmOrderUseCase` không phải một Data Class khác**. Nó chịu trách nhiệm **điều phối I/O** (load → thực hiện hành vi → save), còn điều kiện được phép chuyển từ `draft` sang `confirmed` do `Order` bảo vệ.

Đoạn mã chỉ minh họa cách chia trách nhiệm, **chưa xử lý các yêu cầu quan trọng của hệ thống thực**: hai request xác nhận đồng thời, optimistic locking, transaction, authorization, event publishing và idempotency. Những vấn đề ấy có thể cần repository, application service hoặc domain service phối hợp; chuyển một guard vào entity không tự động giải quyết race condition.

### 6.3. Điều gì được giữ, điều gì không tự động được bảo toàn?

| Khía cạnh | Mục tiêu sau refactor | Cần kiểm chứng |
| --- | --- | --- |
| Điều kiện xác nhận/hủy | Giữ nguyên chính sách nghiệp vụ | Test từng chuyển trạng thái và trường hợp lỗi |
| Công thức VIP | Giữ 90% tổng và `Math.round` | Test ở ranh giới làm tròn và nhiều dòng |
| Tính toàn vẹn trong bộ nhớ | Không cho caller gán trạng thái trực tiếp | Test với dữ liệu/mảng đầu vào bị sửa |
| API cũ nhận `OrderData` | Có thể cần adapter trong giai đoạn chuyển đổi | Caller có phụ thuộc vào object bị mutate tại chỗ không? |
| Persistence | Domain không chứa ORM/SQL | Mapping DTO, concurrency và transaction có hoạt động đúng? |
| Dữ liệu lịch sử | Không tự tính lại khi không được phép | Snapshot, phiên bản policy và migration cần thiết |

**Quan trọng:** đổi từ `OrderData` mutable sang `Order` đóng gói **có thể thay đổi hành vi quan sát được**. Caller cũ có thể giữ tham chiếu tới `OrderData` rồi mong `status` bị thay đổi trực tiếp. Nếu chỉ thay kiểu đối tượng và trả một snapshot mới, caller đó có thể không nhận được cập nhật. Vì vậy, cần **lộ trình migration hoặc facade tương thích**, không thể mặc định đây là một refactoring thuần cấu trúc cho mọi consumer.

## 7. Kiểm chứng bằng test trước và sau khi chuyển hành vi

Trước khi tách, các test nên ghi nhận hợp đồng của từng service bên ngoài. Sau khi tách, kiểm thử trực tiếp **hành vi công khai của domain object** và thêm contract/integration tests ở ranh giới sử dụng.

Ví dụ với Vitest, giả sử `Order` được export từ `domain/order.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import { Order } from "./domain/order";

function makeDraftOrder() {
  return Order.fromSnapshot({
    id: "ord_1",
    tier: "vip",
    status: "draft",
    lines: [
      { unitPriceCents: 1_000, quantity: 2 },
      { unitPriceCents: 500, quantity: 1 },
    ],
  });
}

describe("Order: bất biến và hành vi", () => {
  it("xác nhận đơn draft có hàng", () => {
    const order = makeDraftOrder();
    order.confirm();
    expect(order.getStatus()).toBe("confirmed");
  });

  it("không xác nhận đơn rỗng", () => {
    const order = Order.fromSnapshot({
      id: "ord_empty",
      tier: "standard",
      status: "draft",
      lines: [],
    });
    expect(() => order.confirm())
      .toThrow("Empty order cannot be confirmed");
    expect(order.getStatus()).toBe("draft");
  });

  it("không hủy đơn đã xác nhận", () => {
    const order = makeDraftOrder();
    order.confirm();
    expect(() => order.cancel())
      .toThrow("Only draft orders can be cancelled");
    expect(order.getStatus()).toBe("confirmed");
  });

  it("không xác nhận đơn đã hủy", () => {
    const order = makeDraftOrder();
    order.cancel();
    expect(() => order.confirm())
      .toThrow("Only draft orders can be confirmed");
  });

  it("tính số tiền phải trả giống chính sách đã xác nhận", () => {
    const order = makeDraftOrder();
    // Tổng 2_500 cent; VIP trả 90% = 2_250 cent.
    expect(order.payableCents()).toBe(2_250);

    const smallOrder = Order.fromSnapshot({
      id: "ord_small",
      tier: "vip",
      status: "draft",
      lines: [{ unitPriceCents: 105, quantity: 1 }],
    });
    expect(smallOrder.payableCents()).toBe(95);
  });

  it("không phụ thuộc vào mutation của mảng đầu vào", () => {
    const inputLines = [
      { unitPriceCents: 1_000, quantity: 1 },
    ];
    const order = Order.fromSnapshot({
      id: "ord_copy",
      tier: "standard",
      status: "draft",
      lines: inputLines,
    });

    inputLines[0].quantity = 100;
    inputLines.push({ unitPriceCents: 2_000, quantity: 1 });
    expect(order.payableCents()).toBe(1_000);
  });

  it("không cho tạo giá trị dòng hàng sai bất biến", () => {
    expect(() => Order.fromSnapshot({
      id: "ord_bad",
      tier: "standard",
      status: "draft",
      lines: [{ unitPriceCents: 100, quantity: -1 }],
    })).toThrow("Invalid order line");
  });
});
~~~

Test này bảo vệ **quy tắc minh họa** và chứng minh trạng thái được bảo vệ trong phạm vi kiểu và đối tượng hợp lệ. Không nên chỉ viết test kiểm tra `getStatus()`: cần test cả **đường hợp lệ, đường bị từ chối, trạng thái sau khi lỗi xảy ra** và dữ liệu đầu vào.

### 7.1. Characterization test khác contract test

- **Characterization test:** ghi lại behavior hiện có trước refactor, kể cả hành vi đáng nghi, để biết thay đổi cấu trúc có tạo khác biệt hay không.
- **Contract test:** kiểm tra behavior được các consumer hoặc hệ thống bên ngoài cam kết sử dụng, chẳng hạn DTO response, error code hoặc API tương thích.
- **Test nghiệp vụ được xác nhận:** bảo vệ quy tắc đúng theo yêu cầu, ví dụ "đơn rỗng không thể xác nhận".
- **Integration test:** kiểm tra thực tế quá trình load/save, ánh xạ dữ liệu, transaction và các adapter.

Một characterization test đang bảo vệ bug **không phải** lý do giữ bug mãi mãi; nhưng nếu muốn sửa bug, phải ghi rõ đó là thay đổi chức năng và kiểm chứng kỳ vọng mới.

### 7.2. Test riêng không thay thế kiểm soát đồng thời

Hai request có thể cùng đọc một đơn `draft`, mỗi request gọi `confirm()` trên hai instance độc lập rồi cùng lưu. Đối tượng trong bộ nhớ tự bảo vệ trạng thái của từng instance nhưng không thể ngăn **race condition giữa giao dịch**. Hệ thống thực có thể cần versioning/optimistic locking, unique constraints, idempotency và transaction. Đây là những trách nhiệm cần giữ ở đúng ranh giới, không nhồi toàn bộ vào `Order.confirm()`.

## 8. Khi nào không nên chuyển hành vi vào Data Class?

### 8.1. DTO và lớp biểu diễn dữ liệu ở ranh giới

Một DTO dùng để nhận JSON:

~~~ts
export type CreateOrderRequestDto = {
  customerId: string;
  items: Array<{
    sku: string;
    quantity: number;
  }>;
};
~~~

Đây là cấu trúc dữ liệu thụ động **có mục đích rõ**. Nó giúp serialization và versioning. Không nên ép nó thành domain entity chứa phương thức thanh toán, kiểm tra tồn kho hoặc ghi database. Một adapter có thể validate DTO rồi chuyển sang command/value object phù hợp.

### 8.2. ORM entity và persistence model

Một model ORM có getter/setter để mapper hoạt động và phục vụ quan hệ bảng. Nó không nhất thiết phải chứa toàn bộ quy tắc nghiệp vụ. Một kiến trúc hợp lý có thể tách `OrderRow` (dữ liệu lưu trữ) khỏi `Order` (domain object), với repository chuyển đổi có kiểm tra.

Chẩn đoán vấn đề ở chỗ **logic nghiệp vụ không có điểm sở hữu đáng tin cậy**, chứ không phải ở việc mọi ORM class phải có phương thức `confirm`.

### 8.3. Read model và báo cáo theo CQRS

Trong hệ thống dùng **CQRS**, read model có thể được tối ưu cho truy vấn và hiển thị, chỉ chứa dữ liệu. Nó không phải nơi bảo vệ bất biến khi thay đổi trạng thái; command/domain model hoặc handler tương ứng chịu trách nhiệm đó.

Ví dụ `OrderSummaryView` chứa tổng tiền đã ghi nhận, tên khách và trạng thái để hiện dashboard. Không nên đưa thao tác `cancel()` vào read model chỉ vì nó thiếu hành vi.

### 8.4. Thiết kế functional core với dữ liệu bất biến

Không phải mọi mô hình miền đều cần class hướng đối tượng. Một kiến trúc dùng **dữ liệu bất biến + các hàm thuần có tên theo nghiệp vụ**, tập trung trong một module, có thể bảo vệ bất biến tốt:

~~~ts
type OrderState = Readonly<{
  status: "draft" | "confirmed" | "cancelled";
  lineCount: number;
}>;

export function confirmOrder(
  state: OrderState
): OrderState {
  if (state.status !== "draft") {
    throw new Error("Only draft orders can be confirmed");
  }
  if (state.lineCount === 0) {
    throw new Error("Empty order cannot be confirmed");
  }
  return { ...state, status: "confirmed" };
}
~~~

Đây **không tự động là Data Class smell** nếu các thao tác nằm trong một module miền có hợp đồng rõ, đường cập nhật trạng thái được kiểm soát và không có nhiều caller tự gán/sửa quy tắc. Điều quan trọng là **tập trung trách nhiệm và bảo vệ bất biến**, không phải cú pháp `order.confirm()` so với `confirmOrder(order)`.

### 8.5. Logic thật sự cần nhiều đối tượng hoặc phụ thuộc bên ngoài

Ví dụ quyết định hạn mức tín dụng dựa trên `Customer`, `Order`, chính sách vùng và phản hồi của dịch vụ rủi ro. Ép tất cả vào `Order` khiến entity phụ thuộc mạng, quyền truy cập và dữ liệu của aggregate khác.

Ở đây một **domain service**, policy hoặc application service có thể phù hợp. Entity giữ các bất biến nội tại; service phối hợp các dữ kiện bên ngoài và ranh giới transaction. Không nên giải quyết Data Class bằng cách tạo một **God Object** có quá nhiều trách nhiệm.

## 9. Một chiến lược di chuyển an toàn từ anemic model

Tách ranh giới theo từng bước giúp tránh tạo thay đổi API bất ngờ.

~~~mermaid
flowchart TD
    A["Nghi ngờ Data Class"] --> B["Lập danh sách trường và nơi đọc/ghi"]
    B --> C["Nhóm hành vi theo bất biến và lý do thay đổi"]
    C --> D{"Đây có phải domain owner thực sự?"}
    D -- "Không: DTO/read model" --> E["Giữ dữ liệu thụ động; làm rõ ranh giới"]
    D -- "Có" --> F["Viết test cho hành vi và hợp đồng hiện tại"]
    F --> G["Chọn một hành vi có ranh giới rõ"]
    G --> H["Move Method / Encapsulate Field hoặc module thuần"]
    H --> I["Giữ facade/adapter cho caller cũ nếu cần"]
    I --> J["Chạy unit, contract và integration tests"]
    J --> K{"Bất biến tập trung, hành vi và consumer an toàn?"}
    K -- "Có" --> L["Tiếp tục từng cụm hoặc dừng khi đủ"]
    K -- "Chưa" --> M["Điều chỉnh ranh giới hoặc hoàn tác"]
~~~

### Bước 1 — Kiểm kê các điểm thay đổi trạng thái

Tìm các phép gán như `order.status = ...`, `order.lines.push(...)`, các setter và các hàm tính cùng một quy tắc. Ghi vị trí theo **use case**, loại consumer và dữ liệu được sử dụng. Với hệ thống có code gọi động, tìm kiếm tĩnh chỉ là điểm bắt đầu.

### Bước 2 — Viết bất biến và xác định chủ sở hữu

Ví dụ: "chỉ đơn draft có ít nhất một dòng mới được xác nhận". Quy tắc này mô tả **vòng đời đơn hàng**, nên đặt ở nơi mà mọi đường xác nhận đều đi qua. Nếu quy tắc phụ thuộc thanh toán hoặc tồn kho bên ngoài, chia rõ phần bất biến nội tại và điều phối xuyên hệ thống.

### Bước 3 — Ghi nhận hành vi hiện tại bằng test

Test các luồng cũ, error messages nếu là contract, thứ tự lưu/truyền event, dữ liệu sau cập nhật và trường hợp biên. Khi thấy bug, ghi riêng để quyết định có sửa trong một thay đổi chức năng khác không.

### Bước 4 — Di chuyển một hành vi rồi hạn chế đường đi vòng

Thực hiện **Move Method**, **Encapsulate Field** hoặc đưa phép kiểm tra vào module hàm thuần tương ứng. Đổi các caller nội bộ sang dùng một API có ý nghĩa. Giảm hoặc đóng quyền truy cập trực tiếp khi đã kiểm soát được mọi consumer. Không tách hàng chục phương thức cùng lúc nếu chưa có lưới an toàn.

### Bước 5 — Duy trì hợp đồng ở ranh giới

Nếu consumer cũ phụ thuộc `OrderData` mutable, có thể giữ một adapter tạm thời gọi domain object rồi **đồng bộ giá trị trở lại DTO** theo contract cũ:

~~~ts
type LegacyOrderData = {
  id: string;
  tier: "standard" | "vip";
  status: "draft" | "confirmed" | "cancelled";
  lines: Array<{
    unitPriceCents: number;
    quantity: number;
  }>;
};

function confirmLegacyOrderData(data: LegacyOrderData): void {
  const order = Order.fromSnapshot(data);
  order.confirm();
  // Giữ thay đổi trực tiếp vào object cũ cho caller đã phụ thuộc.
  data.status = order.getStatus();
}
~~~

Ví dụ adapter trên dùng `Order` ở mục 6 và chỉ mô tả **trường hợp chuyển trạng thái đơn giản trong bộ nhớ**. Nếu lời gọi trước kia có thêm I/O, sự kiện hoặc bảo đảm atomicity, adapter phải giữ các hành vi đó; không được coi chỉ một phép gán là bảo toàn toàn bộ hợp đồng. Việc để lại một DTO mutable bên ngoài cũng là **rủi ro còn tồn tại có chủ đích trong giai đoạn migration**.

### Bước 6 — Kiểm thử và dừng đúng lúc

Sau mỗi bước, kiểm tra nơi sở hữu quy tắc đã rõ hơn chưa, test có ít mock phụ thuộc không liên quan hơn không, và việc đổi chính sách cần sửa ít nơi hơn chưa. Không cố di chuyển mọi phép chuyển đổi JSON, SQL hay hiển thị vào entity chỉ để làm nó "có nhiều hành vi".

## 10. Chỉ số và bằng chứng để ưu tiên chẩn đoán

Các công cụ static analysis có thể báo Data Class khi thấy nhiều field, getter/setter và ít behavior. Đây là heuristic; chúng không biết một class là DTO, ORM row hay domain entity.

| Dữ kiện | Câu hỏi giúp trả lời | Hạn chế |
| --- | --- | --- |
| **Số field/getter/setter so với hành vi** | Có vẻ chỉ chứa dữ liệu không? | DTO hợp lệ cũng thường giống như vậy |
| **Số nơi đọc/ghi trực tiếp một trường** | Có nhiều đường vượt qua bất biến không? | Serializer và mapper có thể cần đọc nhiều trường |
| **Method–field affinity / Feature Envy** | Những hàm ngoài có liên tục xử lý các trường của cùng object không? | Hành vi chỉ đọc để trình bày không nhất thiết thuộc domain object |
| **Lịch sử co-change** | Đổi một quy tắc có phải sửa nhiều service không? | Một thay đổi giao thức có thể cần nhiều adapter hợp lệ |
| **Code churn và lỗi hồi quy** | Có thường xuyên thiếu một nơi cập nhật điều kiện không? | Cần đọc nguyên nhân bug, không chỉ đếm commit |
| **Cyclomatic/cognitive complexity** | Các quy tắc lồng ở service ngoài có khó hiểu không? | Không xác định trực tiếp nơi nên sở hữu quy tắc |
| **Test và độ phức tạp fixture** | Test một bất biến có phải dựng database/mail/network giả không? | Test tích hợp vẫn cần cho đúng ranh giới |
| **Số điểm thay đổi một chính sách** | Có một nguồn chân lý hay nhiều bản sao? | Chỉ là chỉ báo; vẫn phải phân biệt các biến thể hợp đồng |

### 10.1. So sánh chi phí theo một yêu cầu thực

Giả sử có yêu cầu: **"Đơn xác nhận không thể hủy sau khi đã phát hành biên nhận."**

Nếu trước kia nhóm phải sửa `OrderCancellationService`, `BatchCancelJob`, `AdminController` và `OrderStateValidator` vì mỗi nơi tự quyết định hủy, đó là bằng chứng về quy tắc phân tán.

Sau khi xác định đúng chủ sở hữu, một bất biến nội tại có thể được đặt ở `Order.cancel()`. Nhưng vì điều kiện "biên nhận đã phát hành" có thể thuộc một aggregate khác hoặc dữ liệu bên ngoài, cần xem trạng thái nào thật sự do `Order` nắm và liệu có cần application/domain service phối hợp. Không nên chỉ thêm `order.receiptExists` giả định luôn đúng mà không thiết kế nguồn dữ liệu và tính đồng thời.

Đánh giá kết quả bằng **số nơi quyết định quy tắc**, mức độ dễ test, lỗi do bypass và chi phí thay đổi qua các PR tiếp theo; đừng chỉ đo số phương thức chuyển vào `Order`.

## 11. Rủi ro khi chuyển logic sai chỗ

### 11.1. God Object thay thế Data Class

Nếu mọi controller, repository, mapper, validator, presenter và payment gateway đều bị chuyển vào `Order`, class có thể trở thành **Large Class** mới, phụ thuộc vào nhiều framework và dịch vụ. Chỉ chuyển hành vi có cùng **bất biến và lý do thay đổi**; giữ orchestration và I/O ở những ranh giới phù hợp.

### 11.2. Logic tính giá thay đổi theo thời điểm

Đưa `payableCents()` vào `Order` là cách minh họa khi chính sách giá hiện hành rất đơn giản và có thể được sở hữu ở đây. Nếu ứng dụng hỗ trợ nhiều quốc gia, phiên bản thuế, ưu đãi theo thời điểm, hoặc báo giá phải dùng policy được cung cấp từ bên ngoài, có thể nên dùng **`PricingPolicy`** hoặc **domain service** và truyền snapshot chính sách hợp lệ.

Một hóa đơn lịch sử đã chốt cũng không được tính lại theo tỷ lệ mới chỉ vì `Order.payableCents()` trả giá hiện hành. Cần phân biệt **current quote** với **issued amount snapshot**.

### 11.3. Vi phạm hướng phụ thuộc

Một domain object mà tự import ORM, HTTP client hoặc UI framework để thực hiện logic sẽ khó test và dễ bị kéo theo thay đổi hạ tầng. Nếu domain cần một kết quả từ bên ngoài, phần lấy dữ liệu có thể thuộc use case hoặc port; domain nhận dữ liệu đã xác nhận và thực thi quy tắc của mình.

### 11.4. Cấm mọi read access khiến mã khó sử dụng

Encapsulation không có nghĩa không được đọc trạng thái. Có thể cung cấp **snapshot chỉ đọc** hoặc query method có tên rõ, không cho consumer thay đổi bất biến. Nếu tạo hàng chục forwarding getter `getX` mà không che được rủi ro nào, chi phí điều hướng có thể tăng. Cần thiết kế API đủ rõ cho những nhu cầu hợp lệ như hiển thị và lưu trữ.

### 11.5. Bỏ qua giới hạn runtime

Trong JavaScript, một object có thể bị tạo từ JSON, prototype có thể bị mất khi deserialize, và `private` TypeScript không tự xác thực dữ liệu. Không nên ép kiểu `as Order` lên dữ liệu mạng rồi tin rằng `confirm()` sẽ tồn tại và các bất biến được kiểm tra. Cần adapter/mapper tái tạo object qua factory hợp lệ.

## 12. Liên hệ với các code smell cần phát hiện

| Smell | Quan hệ có thể gặp với Data Class | Hướng điều tra |
| --- | --- | --- |
| **Long Method** | Service chứa rất nhiều bước kiểm tra và sửa trường của đối tượng khác | Phần nào là bất biến của domain object, phần nào là orchestration? |
| **Large Class** | Một service lớn trở thành nơi tập trung mọi quy tắc mà domain object không giữ | Nhóm hành vi theo bất biến và lý do thay đổi, không chuyển tất cả vào một God Object |
| **Duplicate Code** | Nhiều caller tự tính giá hoặc kiểm tra cùng điều kiện chuyển trạng thái | Xác minh cùng semantics và tập trung một nguồn chân lý |
| **Feature Envy** | Phương thức ngoài liên tục đọc/sửa nhiều thuộc tính của một entity | Xem **Move Method** vào đúng nơi sở hữu dữ liệu, hoặc giữ mapper có mục đích |
| **Shotgun Surgery** | Một chính sách cần sửa nhiều controller/service/validator | Giảm số nơi **quyết định quy tắc**, giữ adapter tương thích khi cần |
| **Primitive Obsession** | Các trường như `status: string` hoặc `amount: number` không bảo vệ ngữ nghĩa | Dùng union, value object hoặc validation phù hợp, không tạo class cho mọi số |
| **Data Class** | Đối tượng domain chỉ mang dữ liệu và cho phép các nơi tự cập nhật | Xác định bất biến, quyền sở hữu hành vi và ranh giới DTO/entity |

**Không có phép biến đổi cố định "Data Class → thêm thật nhiều method".** Đôi khi đưa quy tắc vào một module hàm thuần với dữ liệu bất biến tốt hơn; đôi khi giữ DTO và chuyển validation về một domain service. Mục tiêu là **không để mọi caller phải tự nhớ và tự duy trì cùng một quy tắc**.

## 13. Bài tập tình huống

### Tình huống A — Customer có 20 getter và setter

`Customer` là domain entity chứa `email`, `status`, `verifiedAt`. Controller tự gọi `setStatus("verified")` và gán `verifiedAt` tại các nơi khác nhau. Đôi khi `status` đã verified nhưng `verifiedAt` vẫn `null`.

**Câu hỏi:** Data Class smell xuất hiện ở đâu?

**Gợi ý:** bất biến giữa `status` và `verifiedAt` không được bảo vệ tại điểm đổi trạng thái. Một thao tác `customer.verify(at)` hoặc hàm domain thuần tập trung chuyển trạng thái có thể hợp lý. Cần test thời điểm, idempotency và quyền được xác thực ở tầng phù hợp; đừng tự nhét logic gửi email vào entity chỉ vì cùng use case.

### Tình huống B — DTO API chỉ có trường dữ liệu

Một lớp `OrderResponseDto` chứa `id`, `totalCents`, `status` và không có phương thức. Static analyzer báo "Data Class".

**Câu hỏi:** có nên thêm `confirm()`, `cancel()`?

**Gợi ý:** không nếu nó chỉ là DTO để serialize. Cần kiểm tra **domain/command handler thực** có bảo vệ bất biến không. Thêm hành vi vào DTO có thể nhầm ranh giới và làm lỗi API.

### Tình huống C — Phép tính cùng xuất hiện trong ba service

Checkout, preview và màn hình quản trị đều tự dùng `Math.round(subtotal * 0.9)` cho VIP. Một service khác dùng `subtotal - Math.round(subtotal * 0.1)`.

**Câu hỏi:** lỗi thiết kế có thể là gì?

**Gợi ý:** có thể là Duplicate Code và logic miền phân tán. Hai biểu thức có thể khác ở ca biên làm tròn. Xác minh chính sách và thời điểm áp dụng, viết test nghiệp vụ, rồi chọn **pricing policy có một nguồn chân lý**. Không tự động đưa tất cả vào một entity nếu phiên bản chính sách thay đổi độc lập với vòng đời đơn.

### Tình huống D — ORM entity có setter công khai

ORM sinh `OrderRow` với setter và field public. Ứng dụng muốn giữ persistence độc lập với domain; repo map `OrderRow` thành `Order` có hành vi.

**Câu hỏi:** `OrderRow` có cần trở thành rich domain model?

**Gợi ý:** không bắt buộc. Nếu repository và use case bảo đảm đường ghi qua domain hợp lệ, persistence model có thể thụ động. Cần chặn mọi con đường ghi ngoài ý muốn hoặc đưa ra quy định rõ cho migration/maintenance job; không dùng ORM row trực tiếp như domain entity ở mọi nơi.

### Tình huống E — Hủy đơn phụ thuộc thanh toán bên ngoài

Quy tắc hủy cần biết một khoản thanh toán đã được settlement hay chưa, thông tin do payment provider nắm giữ. Developer muốn gọi HTTP trực tiếp trong `Order.cancel()`.

**Câu hỏi:** hành vi nên đặt đâu?

**Gợi ý:** domain object có thể bảo vệ trạng thái nội tại và thực hiện chuyển trạng thái khi đã có **quyết định được xác nhận**. Application service hoặc domain service phối hợp dữ liệu thanh toán, xử lý lỗi và tính đồng thời. Đừng chuyển phụ thuộc mạng vào entity chỉ để làm nó "giàu hành vi".

### Tình huống F — Functional domain module không có class

Một team dùng `OrderState` bất biến, thao tác duy nhất là `confirmOrder(state)`, `cancelOrder(state)` trong module `order-domain`, có test hành vi và boundary chỉ chấp nhận state được parser tạo. Có người nhận xét "chỉ có struct dữ liệu nên chắc chắn anemic".

**Gợi ý:** kiểm tra ranh giới thực trước khi kết luận. Nếu quy tắc tập trung, đầu vào hợp lệ và caller không thể tùy tiện làm hỏng state trong các đường ghi được kiểm soát, **thiết kế hàm thuần có thể hoàn toàn hợp lý**. Smell không phụ thuộc việc có gọi bằng dấu chấm hay không.

## 14. Checklist review Data Class

- [ ] Đã xác định lớp đang xét là **domain entity, DTO, ORM model, read model hay value object**.
- [ ] Đã liệt kê các **bất biến nghiệp vụ** liên quan tới dữ liệu mà lớp biểu diễn.
- [ ] Đã tìm các nơi **đọc, ghi, kiểm tra, tính toán và chuyển trạng thái** từ bên ngoài.
- [ ] Đã so sánh những điều kiện trùng lặp, hành vi gần nhau và lịch sử lỗi do sửa lệch.
- [ ] Đã xác định **ai sở hữu quy tắc** và liệu nó có cần phụ thuộc bên ngoài không.
- [ ] Đã tránh chuyển serialization, SQL, UI, network hay transaction orchestration vào domain entity một cách máy móc.
- [ ] Đã có test cho trạng thái hợp lệ, chuyển trạng thái bị từ chối và dữ liệu không hợp lệ.
- [ ] Đã kiểm tra caller có phụ thuộc vào **public mutable fields, reference identity, DTO shape hoặc API cũ**.
- [ ] Đã dùng adapter/facade hoặc migration theo phiên bản khi thay đổi hợp đồng.
- [ ] Đã đánh giá **đồng thời, transaction, snapshot lịch sử và serialization** ở boundary.
- [ ] Đã so sánh khả năng hiểu, số nơi sửa, test và lỗi hồi quy sau refactor.

### Ghi nhớ

**Data Class trở thành code smell khi dữ liệu của một khái niệm miền nghiệp vụ không được bảo vệ bởi một điểm sở hữu quy tắc đáng tin cậy, khiến nhiều lớp bên ngoài phải tự suy luận và cập nhật cùng các bất biến.** Hãy tìm hành vi bị phân tán, phân biệt nó với các mapper/DTO cố ý thụ động, và chỉ di chuyển những quy tắc thật sự thuộc cùng trách nhiệm. Một refactoring tốt giúp **giảm các đường đi vòng qua bất biến**, giảm Duplicate Code và Shotgun Surgery, đồng thời vẫn giữ những ranh giới cần thiết giữa domain, application và hạ tầng.
