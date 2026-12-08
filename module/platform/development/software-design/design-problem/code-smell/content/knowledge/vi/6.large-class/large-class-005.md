# Chuyển dữ liệu và hành vi liên quan cùng nhau khi tách lớp

> **Chương:** Lớp quá lớn  
> **Chuyên đề:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL`

Một lớp có nhiều trường dữ liệu và phương thức chưa chắc là thiết kế xấu. **Large Class** trở thành dấu hiệu cần xem xét khi lớp phải quản lý nhiều trách nhiệm không liên quan, thường thay đổi vì các lý do khác nhau và khiến mỗi lần sửa phải hiểu, kiểm thử quá nhiều thứ. Kỹ thuật **Extract Class** có thể cải thiện thiết kế bằng cách trao một nhóm trách nhiệm cho lớp mới. Tuy nhiên, nếu chỉ chuyển phương thức mà bỏ dữ liệu ở lại, hoặc chỉ chuyển dữ liệu mà để quy tắc ở lớp cũ, ta có thể tạo thêm **Feature Envy, phụ thuộc hai chiều và nguy cơ phá vỡ bất biến**.

Bài này giải thích cách tìm **nhóm dữ liệu và hành vi có cùng trách nhiệm**, chuyển chúng cùng nhau, giữ lại những ranh giới nghiệp vụ thực sự cần thiết và kiểm chứng việc tách lớp bằng ngữ cảnh, test và chỉ số. Đây là một trường hợp cụ thể của tư duy nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery **trước khi chọn refactoring**, thay vì chia lớp máy móc theo số dòng.

Sau khi học, bạn có thể:

- Phân biệt **lớp lớn vì chức năng thống nhất** với **lớp lớn vì trộn trách nhiệm**.
- Dùng ma trận *phương thức – trường dữ liệu – lý do thay đổi* để tìm ranh giới Extract Class.
- Tách **trạng thái, quy tắc và những phương thức bảo vệ trạng thái** vào cùng một nơi.
- Giữ nguyên API cần thiết, trình tự thực thi, bất biến, tính đóng gói và hành vi quan sát được.
- Phát hiện các lỗi khi tách: chia sẻ tham chiếu mutable, getter/setter tràn lan, vòng phụ thuộc, thay đổi persistence và transaction.
- Viết test trước/sau để đánh giá lợi ích thay vì chỉ tin vào việc số dòng đã giảm.

## 1. Tại sao phải chuyển dữ liệu và hành vi cùng nhau?

Xét một lớp `Order` vừa giữ danh sách mặt hàng và quy tắc giảm giá, vừa theo dõi trạng thái đặt hàng và phát sự kiện. Nếu tách mọi phép tính giá vào `OrderCalculator` nhưng vẫn để `lines`, `discountCents` và các quy tắc kiểm tra ở `Order`, lớp mới phải hỏi `Order` rất nhiều:

```ts
// Minh họa một thiết kế dễ phát sinh Feature Envy.
class OrderCalculator {
  amountDueCents(order: OrderData): number {
    const subtotal = order.getLines().reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity, 0
    );
    return subtotal - order.getDiscountCents();
  }
}
```

Nếu `OrderData` cung cấp `setDiscountCents` hoặc trả về mảng `lines` để bên ngoài thay đổi, **ai chịu trách nhiệm bảo vệ quy tắc “giảm giá không vượt tiền hàng”?** Nếu `Order` và `OrderCalculator` mỗi bên giữ một phần của bất biến, mọi thay đổi sẽ phải phối hợp nhiều nơi. Trước khi tách, trách nhiệm vốn còn nằm trong một lớp; sau khi tách sai, các lớp có thể **phụ thuộc chặt hơn**.

Một hướng tốt hơn là để lớp mới **sở hữu dữ liệu liên quan, hành vi cập nhật dữ liệu, phép tính và kiểm tra bất biến**. Lớp cũ giữ vai trò điều phối phần còn lại và chỉ gọi **các phương thức có ý nghĩa nghiệp vụ**.

| Cách tách | Ai sở hữu dữ liệu? | Ai quyết định quy tắc? | Nguy cơ |
| --- | --- | --- | --- |
| **Chỉ chuyển phương thức** | Lớp cũ | Lớp mới đọc sâu dữ liệu lớp cũ | Feature Envy, quá nhiều getter |
| **Chỉ chuyển trường dữ liệu** | Lớp mới | Lớp cũ liên tục lấy và sửa dữ liệu lớp mới | Anemic model không phù hợp, rò rỉ trạng thái |
| **Chuyển cả dữ liệu và hành vi liên quan** | Lớp mới | Lớp mới chịu trách nhiệm cho bất biến thuộc nhóm dữ liệu đó | Có cơ sở tăng cohesion nếu ranh giới đúng |
| **Chuyển mọi thứ sang lớp mới** | Lớp mới | Lớp mới ôm luôn các trách nhiệm không liên quan | Chỉ dời Large Class sang chỗ khác |

**Mục tiêu:** tạo được nơi sở hữu rõ ràng cho mỗi chính sách, đồng thời duy trì những bất biến có phạm vi lớn hơn ở lớp hoặc aggregate phù hợp.

## 2. Dấu hiệu nào cho thấy một lớp đang trộn trách nhiệm?

Thay vì hỏi “lớp có hơn 300 dòng không?”, hãy hỏi **điều gì khiến nó phải thay đổi**.

| Dấu hiệu quan sát | Giả thuyết về trách nhiệm | Bằng chứng cần tìm |
| --- | --- | --- |
| Một nhóm phương thức chỉ dùng các trường tính giá; nhóm khác chỉ dùng trạng thái gửi hàng | Có hai cụm trách nhiệm tương đối độc lập | Ma trận phương thức–trường, luồng gọi, test của từng chính sách |
| Sửa thuật toán giảm giá thường làm đổi lớp chứa cả thông báo và báo cáo | Lớp có **Divergent Change** | Lịch sử yêu cầu/PR; lý do cụ thể của từng thay đổi |
| Một số phương thức của `ReceiptService` liên tục thao tác vào `Order.lines` và `Order.discount` | Logic thuộc một đối tượng/policy khác | Quy tắc có thực sự thuộc về đơn hàng, bảng giá hay biên nhận? |
| Nhiều lớp tự tính cùng khoản phí | Có **Duplicate Code** và nguy cơ **Shotgun Surgery** | Hai phép tính có cùng hợp đồng về giá, thời điểm, làm tròn? |
| Rất khó viết test giảm giá mà không dựng cả database, email và workflow | Ranh giới trách nhiệm có thể chưa tốt | Có thể tách phép tính thuần và bất biến để test độc lập không? |

**Không phải cứ dùng chung một trường là cùng trách nhiệm**, và cũng không phải hai phương thức không dùng chung trường thì phải tách. Ví dụ một lớp điều phối use case có thể không giữ trạng thái nội bộ nhưng vẫn có một mục tiêu rất rõ. Ngược lại, một “god class” có mọi phương thức cùng đọc `context` vẫn có thể trộn nhiều chính sách độc lập.

### Trách nhiệm và bất biến

**Bất biến (invariant)** là điều kiện phải đúng tại những thời điểm hợp đồng quy định, ví dụ:

- Số lượng mua phải là số nguyên dương.
- Giá đơn vị phải được biểu diễn theo đơn vị tiền và không âm trong bài toán minh họa.
- Khoản giảm giá đã áp dụng không vượt tổng tiền hàng.
- Đơn ở trạng thái `PLACED` không được sửa các mặt hàng hoặc giảm giá.

Ba điều đầu liên quan đến **dữ liệu tính giá**. Điều cuối là **quy tắc vòng đời của đơn hàng**. Khi tách, đừng ép cả bốn điều vào một lớp chỉ để mọi kiểm tra nằm cạnh nhau. Cần giữ **ai có quyền thực hiện thay đổi**: `Order` có thể bảo vệ việc đơn đang ở trạng thái cho phép cập nhật, trong khi `OrderPricing` bảo vệ tính đúng đắn của dữ liệu tính giá.

## 3. Tìm ranh giới qua ma trận dữ liệu – phương thức – lý do thay đổi

Giả sử lớp `Order` chứa các trường `lines`, `discountCents`, `status`, `publisher` và các phương thức bên dưới.

| Phương thức | `lines` | `discountCents` | `status` | `publisher` | Lý do thay đổi chính |
| --- | :---: | :---: | :---: | :---: | --- |
| `addItem` | ✓ |  | ✓ |  | Cấu trúc/kiểm tra mặt hàng và quyền sửa đơn |
| `applyDiscountCents` | ✓ | ✓ | ✓ |  | Chính sách giảm giá và quyền sửa đơn |
| `subtotalCents` | ✓ |  |  |  | Cách cộng tiền các dòng hàng |
| `amountDueCents` | ✓ | ✓ |  |  | Quy tắc xác định số phải thanh toán |
| `place` | ✓ | ✓ | ✓ | ✓ | Chuyển trạng thái và phát sự kiện đặt hàng |
| `getStatus` |  |  | ✓ |  | Tra cứu vòng đời đơn hàng |

Ma trận gợi ý **cụm `lines` + `discountCents` + tính tiền** và **cụm `status` + điều phối đặt hàng**. Nhưng `addItem` và `applyDiscountCents` nằm ở giao điểm hai trách nhiệm: vừa áp dụng quy tắc dữ liệu, vừa phải kiểm tra quyền chỉnh sửa theo vòng đời.

Đây chính là điểm cần **phân chia trách nhiệm tinh tế**: lớp mới sẽ nhận **phép tính và kiểm tra dữ liệu**, còn `Order` tiếp tục chặn thao tác nếu đơn đã được đặt. Việc một lời gọi đi qua hai lớp là hợp lý khi mỗi lớp bảo vệ một bất biến khác nhau.

```mermaid
flowchart TD
    A["Quan sát Large Class"] --> B["Liệt kê trường + phương thức"]
    B --> C["Nhóm theo dữ liệu và bất biến"]
    C --> D["Nhóm theo lý do thay đổi"]
    D --> E{"Ranh giới trách nhiệm rõ?"}
    E -- "Chưa" --> F["Kiểm chứng thêm với call sites, test, lịch sử"]
    F --> C
    E -- "Có" --> G["Chuyển dữ liệu và hành vi liên quan"]
    G --> H["Giữ invariant liên thành phần"]
    H --> I["Test hành vi, API, persistence"]
```

## 4. Ví dụ trước khi tách: một `Order` làm quá nhiều việc

Ví dụ TypeScript sau là một mô hình đơn hàng **tối giản**. Số tiền sử dụng số nguyên `cents` cho một loại tiền duy nhất và không có thuế, phí vận chuyển, điều chỉnh sau khi đặt hoặc refund. Trong hệ thống thật, cần kiểu tiền tệ và quy tắc overflow/làm tròn chính xác. Sự kiện được phát qua một dependency `publisher` để minh họa tác dụng phụ.

```ts
type OrderLine = {
  sku: string;
  unitPriceCents: number;
  quantity: number;
};

type OrderStatus = "DRAFT" | "PLACED";

interface EventPublisher {
  publishPlaced(
    event: { orderId: string; amountCents: number }
  ): Promise<void>;
}

class Order {
  private readonly lines: OrderLine[] = [];
  private discountCents = 0;
  private status: OrderStatus = "DRAFT";

  constructor(
    readonly id: string,
    private readonly publisher: EventPublisher
  ) {}

  addItem(sku: string, unitPriceCents: number, quantity: number): void {
    this.ensureDraft();
    if (!sku.trim() || !Number.isSafeInteger(unitPriceCents)
        || unitPriceCents < 0 || !Number.isSafeInteger(quantity)
        || quantity <= 0) {
      throw new Error("Invalid order line");
    }
    this.lines.push({ sku, unitPriceCents, quantity });
  }

  applyDiscountCents(value: number): void {
    this.ensureDraft();
    if (!Number.isSafeInteger(value) || value < 0
        || value > this.subtotalCents()) {
      throw new Error("Invalid discount");
    }
    this.discountCents = value;
  }

  subtotalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity, 0
    );
  }

  amountDueCents(): number {
    return this.subtotalCents() - this.discountCents;
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  async place(): Promise<void> {
    this.ensureDraft();
    if (this.lines.length === 0) {
      throw new Error("Empty order");
    }
    await this.publisher.publishPlaced({
      orderId: this.id,
      amountCents: this.amountDueCents()
    });
    this.status = "PLACED";
  }

  private ensureDraft(): void {
    if (this.status !== "DRAFT") {
      throw new Error("Order is not editable");
    }
  }
}
```

### Điều đáng quan sát

**Nhóm trách nhiệm tính giá:** `lines`, `discountCents`, `addItem` (kiểm tra dòng), `applyDiscountCents` (kiểm tra ngưỡng), `subtotalCents`, `amountDueCents`. **Nhóm trách nhiệm vòng đời:** `status`, `ensureDraft`, `place`, `getStatus`. `publisher` liên quan tới tác dụng phụ khi đơn chuyển trạng thái.

Đây **chưa phải kết luận** rằng `Order` bắt buộc tách: trong nhiều mô hình miền, một aggregate `Order` cùng sở hữu cả giá và vòng đời có thể hoàn toàn hợp lý. Hãy kiểm chứng xem quy tắc tính giá có thay đổi độc lập, khó kiểm thử hay thường làm lớp phải sửa cùng các xử lý vòng đời hay không. Giả sử bằng chứng cho thấy phần định giá là một trách nhiệm có thể tách, ta thực hiện phần tiếp theo.

### Hợp đồng hiện tại cần bảo vệ

| Hành vi | Kỳ vọng trước tách |
| --- | --- |
| Tạo đơn | Bắt đầu ở `DRAFT` |
| Thêm mặt hàng hợp lệ | Số lượng nguyên dương, giá đơn vị nguyên không âm |
| Thêm mặt hàng không hợp lệ | Ném `Invalid order line`; không thêm dòng |
| Áp giảm giá không hợp lệ | Ném `Invalid discount`; giữ khoản giảm giá cũ |
| Tính tiền | `subtotal = Σ(unitPriceCents × quantity)`; `amountDue = subtotal - discount` |
| Đặt đơn rỗng | Ném `Empty order`; không phát sự kiện |
| Đặt đơn hợp lệ | Phát sự kiện với `orderId` và số tiền, sau đó đổi `status` sang `PLACED` |
| Publisher lỗi | Promise `place` reject, `status` vẫn là `DRAFT` trong bản minh họa |
| Chỉnh sửa sau đặt | Ném `Order is not editable` |

Lưu ý: `publisher` có thể đã thực hiện tác dụng phụ bên ngoài rồi mới báo lỗi; ví dụ chỉ khẳng định trạng thái **trong bộ nhớ** nếu Promise reject. Trong hệ thống thật cần xem transaction/outbox/idempotency, không được tự suy ra “không có sự kiện đã phát”.

## 5. Tách lớp đúng: `OrderPricing` sở hữu cả dữ liệu và quy tắc

Ta tạo lớp `OrderPricing` và di chuyển **cùng lúc** `lines`, `discountCents`, các phép tính và các kiểm tra thuộc chính sách giá. `Order` vẫn bảo vệ quyền chỉnh sửa và điều phối việc đặt hàng.

```ts
class OrderPricing {
  private readonly lines: OrderLine[] = [];
  private discountCents = 0;

  addItem(sku: string, unitPriceCents: number, quantity: number): void {
    if (!sku.trim() || !Number.isSafeInteger(unitPriceCents)
        || unitPriceCents < 0 || !Number.isSafeInteger(quantity)
        || quantity <= 0) {
      throw new Error("Invalid order line");
    }
    this.lines.push({ sku, unitPriceCents, quantity });
  }

  applyDiscountCents(value: number): void {
    if (!Number.isSafeInteger(value) || value < 0
        || value > this.subtotalCents()) {
      throw new Error("Invalid discount");
    }
    this.discountCents = value;
  }

  subtotalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity, 0
    );
  }

  amountDueCents(): number {
    return this.subtotalCents() - this.discountCents;
  }

  hasItems(): boolean {
    return this.lines.length > 0;
  }
}

class Order {
  private readonly pricing = new OrderPricing();
  private status: OrderStatus = "DRAFT";

  constructor(
    readonly id: string,
    private readonly publisher: EventPublisher
  ) {}

  addItem(sku: string, unitPriceCents: number, quantity: number): void {
    this.ensureDraft();
    this.pricing.addItem(sku, unitPriceCents, quantity);
  }

  applyDiscountCents(value: number): void {
    this.ensureDraft();
    this.pricing.applyDiscountCents(value);
  }

  subtotalCents(): number {
    return this.pricing.subtotalCents();
  }

  amountDueCents(): number {
    return this.pricing.amountDueCents();
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  async place(): Promise<void> {
    this.ensureDraft();
    if (!this.pricing.hasItems()) {
      throw new Error("Empty order");
    }
    await this.publisher.publishPlaced({
      orderId: this.id,
      amountCents: this.pricing.amountDueCents()
    });
    this.status = "PLACED";
  }

  private ensureDraft(): void {
    if (this.status !== "DRAFT") {
      throw new Error("Order is not editable");
    }
  }
}
```

### Vì sao cách này cải thiện ranh giới?

- `OrderPricing` **sở hữu trạng thái** `lines` và `discountCents`, **sở hữu quy tắc** tính tiền và kiểm tra dữ liệu giá. Lớp khác không được trực tiếp sửa các trường này.
- `Order` **sở hữu trạng thái vòng đời** và quyết định khi nào cho phép chỉnh sửa. Các phương thức cũ vẫn có thể được gọi bởi caller; `Order` kiểm tra `DRAFT` rồi ủy quyền.
- `OrderPricing` không biết đến `OrderStatus`, email hay publisher; tính giá có thể được kiểm thử độc lập với giao tiếp bên ngoài.
- `Order` không tự lặp lại công thức tính tiền; nó chỉ hỏi lớp sở hữu chính sách số tiền cần đưa vào sự kiện.

Các phương thức ủy quyền như `Order.amountDueCents()` **không nhất thiết là code smell**: chúng có thể là một phần hợp đồng công khai hợp lý của `Order`. Khi không cần giữ API này, nhóm có thể thu gọn adapter theo một thay đổi được kiểm chứng riêng. Đừng bỏ ngay mọi phương thức ở lớp cũ chỉ để “giảm số dòng”.

```mermaid
classDiagram
    class Order {
        -OrderStatus status
        -OrderPricing pricing
        -EventPublisher publisher
        +addItem()
        +applyDiscountCents()
        +amountDueCents()
        +place()
    }
    class OrderPricing {
        -OrderLine[] lines
        -number discountCents
        +addItem()
        +applyDiscountCents()
        +subtotalCents()
        +amountDueCents()
        +hasItems()
    }
    class EventPublisher {
        <<interface>>
        +publishPlaced()
    }
    Order *-- OrderPricing : sở hữu
    Order --> EventPublisher : phát sự kiện
```

**Điểm quan trọng:** không công khai `pricing` để mọi caller thoải mái sửa giá. Nếu `Order` trả về đối tượng mutable `OrderPricing`, caller có thể gọi `pricing.addItem()` ngay cả khi đơn đã `PLACED`, bỏ qua `ensureDraft()`. Cần giữ trách nhiệm bảo vệ vòng đời tại đúng ranh giới.

## 6. Các lựa chọn ranh giới và tình huống không nên tách

**Extract Class không đồng nghĩa với chuyển mọi phương thức giống nhau vào một helper.** Có thể có vài mô hình hợp lý:

| Hoàn cảnh | Cách tiếp cận khả thi | Điều phải xem xét |
| --- | --- | --- |
| Một cụm dữ liệu và quy tắc chỉ thuộc một đơn, thay đổi cùng nhau | Lớp `OrderPricing` được `Order` sở hữu | Không để dữ liệu mutable rò qua ranh giới |
| Bảng phí phụ thuộc thị trường, khách hàng và thời điểm | Tách `PricingPolicy`/domain service; giữ snapshot giá trong đơn | Phân biệt chính sách tính giá với giá đã chốt |
| Nhiều lớp cùng dùng một thuật toán thuần | Extract Function với đối số rõ hoặc value object | Không cần tạo lớp có trạng thái khi chưa có trách nhiệm sở hữu |
| Một aggregate bảo vệ bất biến giữa giá, tồn kho và trạng thái | Giữ phần bất biến liên quan tại aggregate root; tách nội bộ cẩn thận | Không chia transaction/invariant ra nhiều chủ sở hữu độc lập |
| Lớp nhiều dòng nhưng là thuật toán kết dính cao, ổn định và dễ test | Giữ nguyên hoặc Extract Method cục bộ | Chi phí thêm lớp có thể lớn hơn lợi ích |

Một câu hỏi quan trọng: **lớp mới có thể mô tả bằng một câu cụ thể mà không liệt kê những việc không liên quan không?** `OrderPricing` chịu trách nhiệm “duy trì dữ liệu dòng hàng, khoản giảm giá và tính số tiền đơn theo quy tắc của ví dụ”. Câu đó phù hợp với nhóm dữ liệu và hành vi đã chuyển.

## 7. Những lỗi thường gặp khi chuyển dữ liệu và hành vi

### 7.1. Chuyển dữ liệu nhưng giữ quy tắc ở lớp cũ

```ts
// Thiết kế dễ tạo phụ thuộc không cần thiết.
class PricingData {
  lines: OrderLine[] = [];
  discountCents = 0;
}

class OrderCalculator {
  amountDueCents(data: PricingData): number {
    return data.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity, 0
    ) - data.discountCents;
  }
}
```

Mọi caller đều có thể sửa `data.discountCents` thành số âm hoặc lớn hơn subtotal. Nếu đây chỉ là **DTO bất biến được xác thực ở ranh giới khác**, nó có thể hợp lệ; nhưng với trạng thái mutable cần bảo vệ invariant, mô hình này dễ tạo lỗi. Hãy đặt hành vi cập nhật và kiểm tra cùng nơi sở hữu dữ liệu hoặc chuyển sang giá trị bất biến có hàm tạo được kiểm soát.

### 7.2. Chuyển phương thức nhưng để dữ liệu ở lớp cũ

Lớp mới nhận `getLines()`, `getDiscount()` và nhiều accessor để tự tính toán. Khi phát triển, nó cần hiểu cả cấu trúc nội bộ của `Order` và có thể phải đồng bộ nhiều lần đọc. Nếu một hàm chỉ biến đổi dữ liệu độc lập, truyền **snapshot/DTO rõ nghĩa** có thể đúng; nếu lớp mới được kỳ vọng **sở hữu chính sách cập nhật** thì nên chuyển các dữ liệu liên quan và bất biến cùng với hành vi.

### 7.3. Trả về tham chiếu có thể sửa từ bên ngoài

```ts
// Tránh khi danh sách là trạng thái nội bộ cần bảo vệ.
getLines(): OrderLine[] {
  return this.lines;
}
```

Caller có thể `push`, `splice`, sửa `quantity` hoặc `unitPriceCents` mà không qua kiểm tra. Một hàm trả về `ReadonlyArray<OrderLine>` chỉ cung cấp ràng buộc **kiểu** trong TypeScript; nó không tự tạo bản sao hay bảo đảm bất biến tại runtime, nhất là nếu phần tử vẫn mutable hoặc có mã JavaScript ngoài hệ thống. Nếu cần xuất dữ liệu, cân nhắc snapshot được copy phù hợp, giá trị bất biến hoặc API đọc chuyên biệt.

### 7.4. Bỏ qua bất biến liên lớp

Sau khi tách, `OrderPricing.addItem()` có thể hợp lệ về giá nhưng vẫn **không được phép** gọi sau khi đơn đã được đặt. Do đó `Order.addItem()` vẫn phải thực thi `ensureDraft()`. Nếu chuyển cả `ensureDraft()` vào pricing, lớp pricing buộc biết trạng thái Order; đó có thể là dấu hiệu ranh giới sai. Nếu nghiệp vụ đòi một bất biến xuyên nhiều đối tượng, cần duy trì sự phối hợp ở aggregate/transaction thích hợp.

### 7.5. Tạo hai nguồn dữ liệu cho cùng một trạng thái

Nếu sau tách cả `Order.lines` **và** `OrderPricing.lines` cùng tồn tại, hai bên có thể lệch nhau. Cần xác định **một chủ sở hữu duy nhất**, còn lớp khác truy cập qua hợp đồng đã định. Trong quá trình migration có thể tạm giữ representation cũ và mới, nhưng phải có kế hoạch đồng bộ/đối chiếu và thời điểm bỏ dữ liệu dư.

### 7.6. Lạm dụng kế thừa hoặc tạo vòng phụ thuộc

Đừng biến `OrderPricing` thành lớp con của `Order` chỉ để dùng được vài trường `protected`. Quan hệ “là một đơn hàng” không đúng nghĩa của pricing. Đồng thời, nếu `Order` giữ `OrderPricing` và `OrderPricing` giữ ngược tham chiếu tới toàn bộ `Order`, việc tái sử dụng/test và quản lý vòng đời sẽ khó hơn. Ưu tiên quan hệ **thành phần được sở hữu (composition)** và giao tiếp bằng hợp đồng hẹp, khi phù hợp.

### 7.7. Đổi transaction, async hoặc thời điểm đọc dữ liệu

Refactoring có thể di chuyển `loadPrice()` từ trong transaction ra ngoài, hoặc chuyển `await save()` sang sau `publish()`. Khi đó snapshot, thứ tự tác dụng phụ và cách xử lý lỗi có thể thay đổi. Việc giữ nguyên phương thức tính tiền chưa đủ: phải kiểm tra luồng gọi, persistence, rollback/commit, retry và những trường hợp lỗi. Đặt tên mới không phải là bằng chứng tương đương hành vi.

## 8. Cách kiểm chứng sau khi tách bằng test

Trước khi sửa, hãy viết **characterization test** mô tả hành vi hiện hữu đã được xác nhận với người hiểu nghiệp vụ. Sau khi tách, dùng chính các test đó cho API cũ, bổ sung test độc lập cho trách nhiệm mới.

### Một số ca kiểm thử nền

| Tình huống | Dữ liệu đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Tính tiền nhiều mặt hàng | `A: 2 × 300`, `B: 1 × 400` | Subtotal `1000` cents |
| Giảm giá hợp lệ | Subtotal `1000`, discount `150` | Amount due `850` cents |
| Giảm giá vượt tiền hàng | Subtotal `1000`, discount `1100` | `Invalid discount`, giữ giá trị trước đó |
| Số lượng không hợp lệ | `quantity = 0` | `Invalid order line`, không đổi subtotal |
| Đặt đơn rỗng | Chưa có dòng | `Empty order`, không publish |
| Đặt đơn hợp lệ | Amount due `850` | Phát sự kiện số tiền `850` rồi trạng thái `PLACED` |
| Publisher thất bại | Promise `publishPlaced` reject | `place` reject; trạng thái trong bộ nhớ còn `DRAFT` |
| Sửa giá sau khi đặt | Gọi `applyDiscountCents` hoặc `addItem` | `Order is not editable` |

### Test hành vi ở biên lớp `Order`

Đoạn dưới minh họa bằng **Vitest**, dùng các kiểu/lớp ở ví dụ phía trên (trong dự án thực tế cần import tương ứng):

```ts
import { describe, expect, it, vi } from "vitest";

describe("Order after Extract Class", () => {
  it("tính giá và phát sự kiện đúng thứ tự nghiệp vụ", async () => {
    const publishPlaced = vi.fn(async () => {});
    const order = new Order("O-100", { publishPlaced });

    order.addItem("A", 300, 2);
    order.addItem("B", 400, 1);
    order.applyDiscountCents(150);

    expect(order.subtotalCents()).toBe(1000);
    expect(order.amountDueCents()).toBe(850);
    expect(order.getStatus()).toBe("DRAFT");
    expect(publishPlaced).not.toHaveBeenCalled();

    await order.place();

    expect(publishPlaced).toHaveBeenCalledExactlyOnceWith({
      orderId: "O-100",
      amountCents: 850
    });
    expect(order.getStatus()).toBe("PLACED");
    expect(() => order.addItem("C", 100, 1))
      .toThrow("Order is not editable");
    expect(() => order.applyDiscountCents(100))
      .toThrow("Order is not editable");
  });

  it("giảm giá lỗi không làm hỏng trạng thái tính tiền", () => {
    const order = new Order("O-101", {
      async publishPlaced() {}
    });
    order.addItem("A", 500, 2);
    order.applyDiscountCents(100);

    expect(() => order.applyDiscountCents(1100))
      .toThrow("Invalid discount");
    expect(order.amountDueCents()).toBe(900);
    expect(() => order.addItem("B", 100, 0))
      .toThrow("Invalid order line");
    expect(order.subtotalCents()).toBe(1000);
  });

  it("publisher lỗi thì giữ hành vi từ chối đặt đơn", async () => {
    const order = new Order("O-102", {
      async publishPlaced() { throw new Error("Publisher failed"); }
    });
    order.addItem("A", 200, 1);

    await expect(order.place()).rejects.toThrow("Publisher failed");
    expect(order.getStatus()).toBe("DRAFT");
  });
});
```

**Giới hạn của test:** Fake publisher giúp kiểm tra payload và trạng thái trong bộ nhớ, không chứng minh hệ thống phát sự kiện *exactly once* hay rollback được trên mạng. Nếu sự kiện hoặc database là một phần của hợp đồng cần giữ, phải có integration/contract test phù hợp. Tránh thay kỳ vọng test chỉ vì code vừa được tách: khi kỳ vọng thay đổi, cần có lý do nghiệp vụ độc lập.

### Test riêng cho lớp được tách

Ví dụ dưới kiểm tra quy tắc giá mà không dựng `EventPublisher`:

```ts
it("OrderPricing bảo vệ dữ liệu giảm giá của chính nó", () => {
  const pricing = new OrderPricing();
  pricing.addItem("A", 600, 1);
  pricing.applyDiscountCents(250);

  expect(pricing.amountDueCents()).toBe(350);
  expect(() => pricing.applyDiscountCents(-1))
    .toThrow("Invalid discount");
  expect(pricing.amountDueCents()).toBe(350);
});
```

Lợi ích kiểm chứng được là **test tính tiền không phụ thuộc tới trạng thái đơn và publisher**, trong khi test ở ranh giới `Order` vẫn đảm bảo quy tắc “đã đặt thì không được sửa”. Nếu kết quả là phải dựng nhiều lớp và mock hơn trước chỉ để tính một subtotal, cần xem lại ranh giới.

## 9. Persistence và migration: dữ liệu di chuyển trong code chưa chắc di chuyển trong storage

Trong ví dụ, `lines` và `discountCents` được lưu trong bộ nhớ. Trong dự án thật, các trường đó có thể xuất hiện trong database, JSON, ORM entity, event hoặc cache. **Extract Class là thay đổi cấu trúc code, không mặc nhiên yêu cầu đổi schema lưu trữ.**

Hãy chọn chiến lược phù hợp:

| Tình huống | Hướng xử lý có thể phù hợp | Kiểm chứng bắt buộc |
| --- | --- | --- |
| Mã mới nhưng bảng DB cũ vẫn lưu `order_lines`, `discount` | Repository/mapper ánh xạ dữ liệu cũ vào `OrderPricing` | Đọc–ghi round trip không mất trường |
| DTO/API vẫn có `lines`, `discountCents` ở cấp `Order` | Adapter chuyển đổi tại ranh giới API | Client cũ đọc/ghi được như trước |
| ORM tự ánh xạ field theo cấu trúc class | Điều chỉnh mapping/embedded type theo framework | Migration, transaction và lazy loading không đổi ngoài ý muốn |
| Có event `OrderPlaced` với `amountCents` | Giữ schema, ngữ nghĩa và thời điểm phát event | Contract test payload và thứ tự side effect |
| Cần đổi schema thực sự | Lập kế hoạch tương thích theo phiên bản/expand–migrate–contract nếu cần | Dữ liệu cũ, client cũ, khả năng rollback |

**Một lỗi dễ xảy ra:** lớp mới giữ tham chiếu đến một mảng do mapper bên ngoài cung cấp rồi chỉnh sửa trực tiếp. Nếu repository/caller còn giữ mảng đó, mọi cập nhật có thể xảy ra ngoài API nghiệp vụ. Khi thiết kế rehydration từ storage, quyết định rõ **copy hay chia sẻ**, validation nào chạy khi nạp và sự khác biệt giữa “nạp snapshot đã được xác nhận” với “thực hiện nghiệp vụ thêm mặt hàng”.

Nếu `OrderPricing` trở thành một đối tượng được chia sẻ bởi nhiều đơn hàng, thay đổi một đơn có thể ảnh hưởng đơn khác. Trong ví dụ, mỗi `Order` tạo **một** `OrderPricing` riêng. Chia sẻ một service **không trạng thái** về chính sách giá là trường hợp khác với chia sẻ **trạng thái mutable** của từng đơn hàng.

## 10. Chỉ số để định hướng, không thay thế quyết định thiết kế

| Tín hiệu | Có thể giúp phát hiện | Không chứng minh được |
| --- | --- | --- |
| **Số dòng/số phương thức/số trường** | Lớp có quá nhiều thứ để đọc cùng lúc | Cohesion thấp hoặc buộc phải Extract Class |
| **LCOM và các biến thể** | Nhóm phương thức ít chia sẻ trường dữ liệu | Ranh giới nghiệp vụ đúng; các biến thể có công thức khác nhau |
| **Coupling / số dependency** | Lớp biết quá nhiều hạ tầng hoặc domain khác | Phụ thuộc nào là cần thiết hay rủi ro |
| **Lịch sử commit/PR** | Nhiều lý do thay đổi tập trung trong một lớp | Mỗi commit sửa nhiều vùng có phải do trách nhiệm bị trộn |
| **Thời gian/test fixture** | Muốn test tính tiền phải dựng cả workflow | Mọi sự phụ thuộc kiểm thử là thiết kế sai |
| **Bug regression / change impact** | Những thay đổi giá thường làm hỏng phần không liên quan | Quan hệ nhân quả nếu không đọc tình huống cụ thể |

Sau Extract Class, đo **nỗ lực thay đổi một chính sách**, số điểm phải sửa, khả năng viết test độc lập và các phụ thuộc mới. Nếu số dòng giảm nhưng có thêm vòng phụ thuộc, getter/setter công khai và bug về trạng thái, refactoring đã đi sai hướng.

## 11. Quy trình thực hành tách lớp từng bước

```mermaid
flowchart TD
    A["Chọn tình huống thay đổi thực tế"] --> B["Đánh dấu field, method, invariant, side effect"]
    B --> C["Nhóm theo dữ liệu và lý do thay đổi"]
    C --> D["Kiểm chứng bằng code, test, lịch sử"]
    D --> E{"Có ranh giới rõ và lợi ích?"}
    E -- "Chưa" --> F["Giữ nguyên hoặc thu thập thêm bằng chứng"]
    E -- "Có" --> G["Tạo characterization test"]
    G --> H["Extract Class: chuyển data + behavior"]
    H --> I["Giữ invariant liên lớp và API cần thiết"]
    I --> J["Test logic, hợp đồng, transaction"]
    J --> K{"Hành vi và thiết kế đạt mục tiêu?"}
    K -- "Chưa" --> L["Điều chỉnh ranh giới / hoàn tác bước nhỏ"]
    L --> H
    K -- "Đạt" --> M["Ghi nhận quyết định và giới hạn"]
```

### Bước 1 — Nêu lý do cần tách

Ví dụ: “Thay chính sách giảm giá phải chỉnh và test một lớp quản lý cả vòng đời đơn; khi muốn test giá cần fake publisher”. Xác định tác động mong muốn: **test pricing riêng** và **chỉ một nơi sở hữu tính tiền**.

### Bước 2 — Vẽ cụm trách nhiệm và invariant

Liệt kê phương thức, trường đọc/ghi, lý do đổi, caller, event, transaction. Ghi rõ invariant nào chỉ nằm trong nhóm được tách và invariant nào phải giữ tại `Order`. Đừng dùng việc “hai hàm đều nhận `Order`” làm bằng chứng chúng thuộc cùng lớp.

### Bước 3 — Khóa hợp đồng hiện tại

Viết test cho công thức, lỗi, trạng thái, side effect và trường hợp biên. Nếu hành vi cũ có bug được xác nhận, lên kế hoạch sửa bug riêng; tránh trộn với refactoring khiến khó biết nguyên nhân test khác đi.

### Bước 4 — Di chuyển một nhóm nhất quán

Đưa **dữ liệu riêng tư**, **phương thức thao tác dữ liệu** và **quy tắc xác thực** vào lớp mới. Giữ cách khởi tạo và truyền dữ liệu rõ ràng. Nếu lớp cũ có public API, dùng các phương thức ủy quyền có kiểm soát trước khi chuyển caller sang API mới.

### Bước 5 — Kiểm tra ranh giới sau tách

Tìm chỗ rò dữ liệu mutable, getter/setter mới, lớp mới phải đọc sâu vào lớp cũ, logic cùng quy tắc bị nhân đôi, tham chiếu vòng, transaction bị tách ngoài ý muốn. Nếu hai lớp cùng cập nhật một bất biến mà không có nơi điều phối, xem lại phân chia trách nhiệm.

### Bước 6 — Chạy test và đánh giá lại mục tiêu

So sánh đầu ra và lỗi trước/sau, chạy test hợp đồng/tích hợp nếu ảnh hưởng DB, API hoặc event. Kiểm tra tác động một thay đổi giá giả định: file nào cần sửa? Test nào phải thiết lập? Thiết kế chỉ đáng giữ khi **trách nhiệm rõ hơn và chi phí thay đổi giảm**.

## 12. Bài tập vận dụng

### Bài tập A — Chỉ chuyển phương thức có đủ không?

Một `CustomerService` chứa `loyaltyPoints`, `tier`, `emailTemplate` cùng các phương thức `addPoints`, `upgradeTier`, `sendNewsletter`. Nhóm quyết định tách `LoyaltyCalculator` nhưng vẫn để `loyaltyPoints` và `tier` ở `CustomerService`, cấp getter/setter cho lớp mới. Hãy nêu hai rủi ro và phác thảo cách chia tốt hơn.

**Gợi ý:** `LoyaltyCalculator` có thể Feature Envy và nhiều caller có thể bỏ qua invariant của điểm/tier. Cân nhắc `LoyaltyAccount` sở hữu điểm, hạng và phương thức cập nhật; kênh newsletter vẫn thuộc một trách nhiệm khác. Xác nhận ranh giới theo quy tắc và vòng đời trước khi tách.

### Bài tập B — Bất biến ở đâu?

`OrderPricing` cho phép `addItem()`, còn `Order` có `status = PLACED`. Nếu trả `getPricing(): OrderPricing` cho caller ngoài, họ có thể thêm hàng sau khi đặt. Cần sửa thiết kế ở đâu?

**Gợi ý:** Không lộ API mutate của pricing ra ngoài ranh giới Order. Giữ các lệnh sửa giá qua `Order` để kiểm tra vòng đời; chỉ cung cấp dữ liệu đọc an toàn nếu có nhu cầu thật sự.

### Bài tập C — Có nên tách vì LCOM cao?

Một `OrderWorkflow` là lớp điều phối không giữ state, các phương thức ít dùng chung trường nên công cụ báo LCOM cao. Lớp xử lý một use case rõ ràng, có test độc lập và ít thay đổi. Nên Extract Class ngay không?

**Gợi ý:** Chưa có đủ bằng chứng. LCOM dựa trên truy cập field có giới hạn với lớp không trạng thái. Xem lý do thay đổi, độ rõ luồng nghiệp vụ và chi phí test trước khi quyết định.

### Bài tập D — Chuyển field và thay đổi persistence

Sau khi trích `OrderPricing`, ORM không còn ghi `discountCents` vào cột cũ. Unit test tính giá vẫn xanh. Refactoring đã hoàn tất chưa?

**Gợi ý:** Chưa. Hành vi lưu/đọc là một phần hợp đồng cần kiểm chứng. Phải xem mapping, round trip dữ liệu cũ/mới, transaction và contract của repository. Test thuần không phát hiện lỗi ORM.

### Bài tập E — Lớp mới có tốt hơn thật không?

Trước khi tách, `Order` có 250 dòng, nhóm chỉ cần thay một công thức. Sau khi tách, mỗi thay đổi giá phải sửa `OrderPricing`, `OrderMapper`, `Order` và `OrderPricingAdapter`; ba lớp dùng chung một mutable object. Bạn đánh giá kết quả ra sao?

**Gợi ý:** Số dòng ở lớp gốc giảm chưa chứng minh cải thiện. Kiểm tra liệu quy tắc thực sự đã tập trung, tại sao cần sửa nhiều lớp, có thể loại bỏ mapping thừa hay dùng hợp đồng ổn định. Rủi ro đồng bộ dữ liệu có thể đã tăng.

### Mẫu phiếu review Extract Class

```text
Ứng viên Large Class: Order
Thay đổi cần hỗ trợ: Chỉnh sửa quy tắc tính giá
Cụm dữ liệu:         lines, discountCents
Cụm hành vi:         addItem/validate, applyDiscount, subtotal, amountDue
Lớp nhận trách nhiệm: OrderPricing
Bất biến tại pricing: quantity > 0, discount trong giới hạn
Bất biến tại Order:   Đơn PLACED không được sửa
Biên giao tiếp:       Order ủy quyền có kiểm soát, không lộ mutable pricing
Hành vi phải giữ:     Kết quả tiền, lỗi, sự kiện, thứ tự thay trạng thái
Rủi ro:               Persistence, tham chiếu mutable, transaction/event
Test:                 Logic pricing, trạng thái Order, public API, mapping
Tiêu chí thành công:  Một nguồn quy tắc, test độc lập, không tăng coupling xấu
```

## Ghi nhớ

**Extract Class hiệu quả khi chuyển cả dữ liệu, hành vi và bất biến thuộc cùng trách nhiệm đến một chủ sở hữu rõ ràng.** Chỉ di chuyển field hoặc method riêng lẻ dễ tạo Feature Envy, lộ mutable state và tăng coupling. Với **Large Class**, hãy đánh giá bằng nhóm phương thức–trường dữ liệu, lý do thay đổi, test và chỉ số; giữ những bất biến xuyên trách nhiệm tại đúng ranh giới; kiểm chứng lại API, persistence, tác dụng phụ và lỗi. Đích đến là **mã dễ hiểu, dễ sửa, dễ kiểm thử và ít phải đồng bộ**, không phải một lớp thật ngắn bằng mọi giá.
