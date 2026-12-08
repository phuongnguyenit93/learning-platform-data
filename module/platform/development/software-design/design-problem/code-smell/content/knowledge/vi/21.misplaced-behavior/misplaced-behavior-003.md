# Phân biệt phối hợp nghiệp vụ với truy cập sâu vào chi tiết của đối tượng khác

**Misplaced Behavior** (hành vi đặt sai chỗ) là dấu hiệu một đoạn mã đang gánh trách nhiệm lẽ ra thuộc về một đối tượng hoặc thành phần khác. Một trường hợp thường gặp là **Feature Envy**: một phương thức liên tục lấy dữ liệu của đối tượng khác, phân tích các trường bên trong rồi tự quyết định thay cho đối tượng đang sở hữu quy tắc. Khi chính sách đổi, những nơi hiểu chi tiết đó phải sửa theo, khiến hệ thống dễ xuất hiện **Duplicate Code** hoặc **Shotgun Surgery**.

Tuy nhiên, **không phải mọi phương thức gọi sang nhiều đối tượng đều là Feature Envy**. Application service có thể cần nạp đơn hàng, yêu cầu tính số tiền, gọi cổng thanh toán, lưu trạng thái và thông báo kết quả. Đó là **phối hợp nghiệp vụ** (*orchestration*) đúng trách nhiệm nếu service chỉ điều phối các hợp đồng có ý nghĩa, không tự tái dựng những bất biến nội bộ của đối tượng khác.

Trong chương **Hành vi đặt sai chỗ** của học phần Code Smell, ta sẽ học cách nhận diện ranh giới trách nhiệm bằng ngữ cảnh, test và chi phí bảo trì. Giống Long Method, Large Class, Duplicate Code hay Shotgun Surgery, dấu hiệu về số lần truy cập field hoặc số lời gọi method chỉ là điểm bắt đầu khảo sát; **đừng Move Method một cách máy móc**.

Mục tiêu cụ thể:

- Nhận ra sự khác nhau giữa **“điều phối một use case”** và **“tự làm thay quy tắc bên trong một đối tượng khác”**.
- Tìm **chủ sở hữu dữ liệu, bất biến và lý do thay đổi**, không chỉ đếm getter.
- So sánh ví dụ TypeScript trước/sau khi chuyển logic tính tiền từ checkout service vào đơn hàng.
- Phân định phần phải giữ ở application service: I/O, phân quyền, giao dịch, retry, lưu trữ và phối hợp nhiều hệ thống.
- Dùng characterization test, sơ đồ phụ thuộc và câu hỏi review để chọn **Move Method**, **Extract Function**, domain policy hay **giữ nguyên**.

## 1. Hai kiểu cộng tác nhìn giống nhau nhưng khác trách nhiệm

Giả sử một service checkout có thể gọi:

```ts
// Tín hiệu cần xem xét: service tự biết mọi trường của từng dòng đơn.
const amount = order.getLineSnapshots().reduce(
  (sum, line) =>
    sum + line.quantity * (line.unitPriceVnd - line.discountPerUnitVnd),
  0
);

// Một hình thức phối hợp rõ ràng hơn:
const amountToCharge = order.amountToChargeVnd();
await paymentPort.charge(order.id, amountToCharge);
order.markPaid();
```

Đoạn thứ nhất biết cách đọc `quantity`, `unitPriceVnd` và `discountPerUnitVnd`, biết phép tính giá và điều kiện cộng tiền. Nếu một quy tắc tính giảm giá thay đổi, service cũng phải đổi. Đoạn thứ hai yêu cầu đơn hàng tự tính **giá trị phải thu** theo hợp đồng của nó; service phối hợp bước thu tiền và cập nhật kết quả.

Sự khác biệt không phải chỉ là “ít dấu chấm hơn”:

| Dấu hiệu trong mã | Câu hỏi về trách nhiệm | Hướng xử lý ban đầu |
| --- | --- | --- |
| Service lặp qua mọi dòng đơn để tính tổng, kiểm tra giảm giá | Đơn hàng có sở hữu cấu trúc dòng và chính sách giá này không? | Cân nhắc đưa hành vi tính vào `Order` |
| Service gọi `order.amountToChargeVnd()` | Nó đang yêu cầu một kết quả có nghĩa không? | Thường là cộng tác hợp lệ |
| Service gọi `paymentPort.charge(...)` | Thu tiền có là tác dụng phụ ngoài domain object? | Giữ ở ranh giới orchestration/integration |
| Service nạp `Order` và lưu lại qua repository | Việc truy cập DB có thuộc trách nhiệm application layer? | Không chuyển I/O vào entity chỉ để giảm lời gọi |
| Báo cáo đọc nhiều field của đơn để dựng projection | Nó có thật sự quyết định bất biến của đơn không? | Có thể là read model/query hợp lệ |
| Một policy xét hạn mức từ **nhiều** đơn và số dư khách hàng | Một `Order` đơn lẻ có đủ dữ liệu và quyền sở hữu không? | Cân nhắc domain service/policy riêng |

**Câu hỏi trọng tâm:** “Ai có đủ ngữ cảnh và chịu trách nhiệm khi quy tắc này thay đổi?” Không phải cứ một method đọc nhiều thuộc tính của đối tượng khác là phải đặt method đó vào đối tượng ấy.

## 2. Phân định domain, application và integration trước khi refactor

Ví dụ xuyên suốt là một đơn hàng thương mại điện tử rất giản lược. Ta chủ ý chọn quy tắc **thuộc nội tại của đơn hàng** để xem xét hành vi đặt sai chỗ:

1. Một đơn có `id` không rỗng, ít nhất một dòng hàng và trạng thái `draft` hoặc `paid`.
2. Mỗi dòng có mã `sku` không rỗng, số lượng `quantity` nguyên dương, giá đơn vị `unitPriceVnd` nguyên không âm và giảm giá mỗi đơn vị `discountPerUnitVnd` nguyên không âm, không lớn hơn giá đơn vị. Tất cả nằm trong miền số nguyên an toàn của JavaScript; đơn vị là đồng VND.
3. Giá phải thu của một dòng là `quantity × (unitPriceVnd - discountPerUnitVnd)`; giá đơn hàng là tổng các dòng. Cả tích và tổng phải là số nguyên an toàn.
4. Chỉ đơn `draft` mới được gửi yêu cầu thu tiền và chỉ chuyển sang `paid` sau khi lời gọi cổng thanh toán **trả thành công** trong mô hình của ví dụ.
5. Nếu tính tiền không hợp lệ hoặc payment port báo lỗi, không được đánh dấu `paid`. Lỗi giữ nguyên tên đã xác định trong các ví dụ.
6. Không có thuế, phí vận chuyển, tỷ giá, hoàn tiền, giao dịch đa bước hay cập nhật giá sản phẩm sau khi đơn được tạo. Những yêu cầu đó cần hợp đồng riêng khi áp dụng thực tế.

Trong mô hình này:

- **Order** sở hữu các dòng, điều kiện hợp lệ của chúng, phép tính tiền và chuyển trạng thái từ `draft` sang `paid`.
- **Checkout application service** sở hữu **thứ tự phối hợp** giữa việc lấy giá trị cần thu, gọi payment port rồi cập nhật đơn sau khi thu thành công. Trong hệ thống thật, service còn phối hợp repository, idempotency, quyền người dùng và transaction.
- **Payment port/adapter** sở hữu cách giao tiếp với nhà cung cấp bên ngoài, không sở hữu phép cộng giá từng dòng đơn.

| Câu hỏi | Chủ thể phù hợp trong ví dụ | Vì sao |
| --- | --- | --- |
| Giảm giá mỗi đơn vị có vượt giá bán không? | `Order` khi tạo dữ liệu | Bất biến của từng dòng đơn |
| Tổng tiền đơn là bao nhiêu? | `Order` | Tính trên dữ liệu mà đơn sở hữu |
| Đơn đã được trả tiền có nên thu lần nữa không? | `Order` bảo vệ trạng thái; service quyết định luồng | Quy tắc chuyển trạng thái của đơn |
| Nên gọi nhà cung cấp thanh toán lúc nào? | Application service | Phối hợp tác dụng phụ và workflow |
| Payment provider trả lỗi mạng thì xử lý sao? | Adapter/service và chính sách retry | Không phải chi tiết nội tại của dòng đơn |
| Có được phép thanh toán đơn của khách hàng khác không? | Authorization boundary/application service | Cần danh tính người gọi, không chỉ dữ liệu đơn |

Các quy tắc là **giả định cho bài học**, không phải đặc tả checkout tổng quát. Dùng giá ở mức VND nguyên và tính giảm giá mỗi đơn vị giúp cô lập khái niệm ownership; hệ thống thật có thể cần money value object, thời điểm định giá, quy tắc làm tròn và dữ liệu lịch sử.

## 3. Các kiểu và validation của ví dụ

Để tập trung vào ranh giới trách nhiệm, cả phiên bản trước và sau cùng dùng một hàm tạo **snapshot dòng đơn hợp lệ**. Việc dùng chung kiểm tra đầu vào giúp ta phân biệt thay đổi vị trí **tính tổng tiền** với thay đổi hợp đồng validation.

```ts
type OrderStatus = "draft" | "paid";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  discountPerUnitVnd: number;
}>;

type PaymentResult = Readonly<{
  status: "paid";
  amountVnd: number;
}>;

interface PaymentPort {
  charge(orderId: string, amountVnd: number): Promise<void>;
}

function validateOrderId(raw: string): string {
  const id = raw.trim();
  if (id.length === 0) {
    throw new Error("EMPTY_ORDER_ID");
  }
  return id;
}

function validateAndCopyLines(
  lines: ReadonlyArray<OrderLine>
): ReadonlyArray<OrderLine> {
  if (lines.length === 0) {
    throw new Error("EMPTY_ORDER");
  }

  return lines.map((line) => {
    const sku = line.sku.trim();
    if (sku.length === 0) {
      throw new Error("EMPTY_SKU");
    }
    if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }
    if (!Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0 ||
        !Number.isSafeInteger(line.discountPerUnitVnd) ||
        line.discountPerUnitVnd < 0) {
      throw new Error("INVALID_AMOUNT");
    }
    if (line.discountPerUnitVnd > line.unitPriceVnd) {
      throw new Error("DISCOUNT_EXCEEDS_PRICE");
    }

    // Bản sao tách khỏi các object dòng đơn mà caller có thể giữ.
    return Object.freeze({
      sku,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd,
      discountPerUnitVnd: line.discountPerUnitVnd,
    });
  });
}
```

`Readonly` và `ReadonlyArray` chỉ là ràng buộc kiểu ở TypeScript; `Object.freeze` ở đây bảo vệ từng bản sao dòng đơn đối với phép sửa trực tiếp tại runtime. Đầu vào JSON chưa tin cậy vẫn cần parser kiểm tra shape trước khi gọi hàm (chẳng hạn tránh `line.sku.trim()` trên giá trị không phải chuỗi). Đoạn code trên minh họa **dữ liệu đã được kiểm tra kiểu ở ranh giới** chứ không phải thư viện validate JSON toàn diện.

Một điểm quan trọng: dữ liệu nội tại của đơn có thể được cất kín nhưng service vẫn phải biết **hình dạng bản sao** nếu API của đơn bắt các caller tự tính tổng. Tạo getter trả bản sao giải quyết phần nào nguy cơ sửa trực tiếp, **không tự giải quyết hành vi đặt sai chỗ**.

## 4. Trước refactoring: checkout service tự hiểu cấu trúc dòng đơn

Trong phiên bản đầu, `OrderBefore` lưu dòng đơn và quản lý trạng thái. Nhưng service bên ngoài lại tự tính tổng bằng cách đọc toàn bộ snapshot chi tiết:

```ts
class OrderBefore {
  readonly id: string;
  private readonly lines: ReadonlyArray<OrderLine>;
  private status: OrderStatus = "draft";

  constructor(rawId: string, inputLines: ReadonlyArray<OrderLine>) {
    this.id = validateOrderId(rawId);
    this.lines = validateAndCopyLines(inputLines);
  }

  getLineSnapshots(): ReadonlyArray<OrderLine> {
    return this.lines.map((line) => ({ ...line }));
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  markPaid(): void {
    if (this.status !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }
    this.status = "paid";
  }
}

class CheckoutBefore {
  constructor(private readonly paymentPort: PaymentPort) {}

  async checkout(order: OrderBefore): Promise<PaymentResult> {
    if (order.getStatus() !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }

    // Service hiểu chi tiết giá, giảm giá và phép tính của từng dòng.
    let amountVnd = 0;
    for (const line of order.getLineSnapshots()) {
      const unitPayableVnd =
        line.unitPriceVnd - line.discountPerUnitVnd;
      const linePayableVnd = line.quantity * unitPayableVnd;
      if (!Number.isSafeInteger(linePayableVnd)) {
        throw new Error("LINE_TOTAL_OVERFLOW");
      }

      const nextTotal = amountVnd + linePayableVnd;
      if (!Number.isSafeInteger(nextTotal)) {
        throw new Error("ORDER_TOTAL_OVERFLOW");
      }
      amountVnd = nextTotal;
    }

    await this.paymentPort.charge(order.id, amountVnd);
    order.markPaid();
    return { status: "paid", amountVnd };
  }
}
```

Giả sử hai dòng hàng như sau:

```ts
const orderBefore = new OrderBefore("order-42", [
  {
    sku: "BOOK",
    quantity: 2,
    unitPriceVnd: 150_000,
    discountPerUnitVnd: 10_000,
  },
  {
    sku: "PEN",
    quantity: 1,
    unitPriceVnd: 80_000,
    discountPerUnitVnd: 0,
  },
]);

// (150000 - 10000) * 2 + 80000 = 360000 VND.
```

Nhìn vào `CheckoutBefore.checkout`, có **hai nhóm trách nhiệm** khác nhau:

1. **Tính nội tại của đơn**: trừ giảm giá, nhân số lượng, kiểm tra tràn và cộng dòng.
2. **Phối hợp luồng thu tiền**: kiểm tra có thể checkout, yêu cầu cổng thanh toán và ghi nhận thành công.

Nhóm thứ nhất phải hiểu cấu trúc dữ liệu của `OrderBefore`. Nếu chính sách giảm giá thay đổi thành “giảm theo cả dòng nhưng không vượt giá dòng”, các service nào tự tính theo `discountPerUnitVnd` có thể phải sửa cùng nhau. Nhóm thứ hai lại đang làm việc hợp lý: nó biết cần gọi payment port sau khi có số tiền, chứ không cần biết chi tiết từng dòng.

**Đọc kỹ trước khi kết luận:** đây là **ứng viên Feature Envy**, không phải lỗi chắc chắn. Nếu `OrderBefore` chỉ là DTO được nhận từ một hệ thống khác, không sở hữu quy tắc tính giá, hoặc service này thật sự là **pricing policy** chuyên trách được chia sẻ giữa nhiều đơn, việc tính tổng ở đó có thể đúng trách nhiệm. Ta chọn cách di chuyển ở đây vì **đặc tả ví dụ đã giao quy tắc tính giá cho Order**.

### Không phải “đọc một đối tượng khác” luôn sai

Code báo cáo `order.getLineSnapshots()` để xuất hóa đơn hoặc xây read model có thể cần đọc các dòng và nhãn. Điều đó không đồng nghĩa báo cáo đang làm thay Order, miễn là nó **không tự thực hiện quy tắc chuyển trạng thái hoặc quyết định giá cần thanh toán** theo bản sao logic miền nghiệp vụ. Đôi khi các projection cần số liệu gốc; ta phải phân biệt **truy vấn dữ liệu** và **ra quyết định**.

## 5. Sau refactoring: Move Method cho phép tính, giữ orchestration ở service

Ta đưa phép tính từ `CheckoutBefore` vào `OrderAfter.amountToChargeVnd`. `OrderAfter` sở hữu dữ liệu dòng hàng và bất biến giá; application service không còn phải lấy snapshot để tự tính:

```ts
class OrderAfter {
  readonly id: string;
  private readonly lines: ReadonlyArray<OrderLine>;
  private status: OrderStatus = "draft";

  constructor(rawId: string, inputLines: ReadonlyArray<OrderLine>) {
    this.id = validateOrderId(rawId);
    this.lines = validateAndCopyLines(inputLines);
  }

  amountToChargeVnd(): number {
    this.requireDraft();

    let amountVnd = 0;
    for (const line of this.lines) {
      const unitPayableVnd =
        line.unitPriceVnd - line.discountPerUnitVnd;
      const linePayableVnd = line.quantity * unitPayableVnd;
      if (!Number.isSafeInteger(linePayableVnd)) {
        throw new Error("LINE_TOTAL_OVERFLOW");
      }

      const nextTotal = amountVnd + linePayableVnd;
      if (!Number.isSafeInteger(nextTotal)) {
        throw new Error("ORDER_TOTAL_OVERFLOW");
      }
      amountVnd = nextTotal;
    }
    return amountVnd;
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  markPaid(): void {
    this.requireDraft();
    this.status = "paid";
  }

  private requireDraft(): void {
    if (this.status !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }
  }
}

class CheckoutAfter {
  constructor(private readonly paymentPort: PaymentPort) {}

  async checkout(order: OrderAfter): Promise<PaymentResult> {
    const amountVnd = order.amountToChargeVnd();
    await this.paymentPort.charge(order.id, amountVnd);
    order.markPaid();
    return { status: "paid", amountVnd };
  }
}
```

Ở phiên bản mới:

- `OrderAfter.amountToChargeVnd()` có thể đọc `this.lines` trực tiếp, không cần để checkout biết cấu trúc dòng. Khi cách tính dòng đơn đổi theo **quy tắc chung của Order**, có một nơi chịu trách nhiệm.
- `OrderAfter.markPaid()` bảo vệ chuyển trạng thái từ draft sang paid, không cho một caller tự gán field `status`.
- `CheckoutAfter.checkout()` vẫn **gọi nhiều thành phần** nhưng đúng nhiệm vụ của nó: yêu cầu số tiền từ domain, gọi cổng thanh toán, rồi ghi nhận trạng thái.
- `PaymentPort` vẫn là phụ thuộc ngoài, không bị nhét vào `OrderAfter`. Một entity không nên gửi request mạng chỉ để “tự làm hết việc của mình”.

Phần mã được viết theo hợp đồng **đã chuẩn hóa đầu vào** ở mục 3. Không thêm tùy tiện quy tắc giảm giá mới, thuế, phí vận chuyển hoặc thời điểm thu tiền. Nếu cần những quy tắc đó, hãy xác định **owner** và test nghiệp vụ trước.

### Hai luồng phụ thuộc trước/sau

```mermaid
flowchart TD
  subgraph Old["Trước: checkout biết chi tiết đơn hàng"]
    A["CheckoutBefore"] --> B["OrderBefore.getLineSnapshots()"]
    B --> C["OrderLine: quantity, unitPrice, discount"]
    A --> D["Tự nhân/cộng/kiểm tra overflow"]
    A --> E["PaymentPort.charge"]
    A --> F["OrderBefore.markPaid"]
  end
  subgraph New["Sau: trách nhiệm theo ranh giới"]
    G["CheckoutAfter"] --> H["OrderAfter.amountToChargeVnd"]
    H --> I["Dữ liệu + bất biến dòng đơn"]
    G --> J["PaymentPort.charge"]
    G --> K["OrderAfter.markPaid"]
  end
```

Sơ đồ không có ý nói “application service chỉ được gọi một method”. Nó minh họa rằng service **không cần hiểu cách Order thực hiện quy tắc nội tại**. Việc nạp, lưu, gọi adapter và phân quyền vẫn có thể đòi hỏi nhiều bước có chủ đích.

### Tránh chuyển quá nhiều hành vi vào Order

Một phiên bản “tự động hoàn toàn” như `order.checkoutAndCharge(paymentGateway, userPermissions, repository)` sẽ khiến domain entity biết SDK, database và người gọi. Điều đó có thể tạo **Large Class**, khó test bất biến nếu không khởi tạo hạ tầng, và có nguy cơ vòng phụ thuộc giữa domain và application. **Move Method** chỉ phù hợp cho phần hành vi có cùng owner và lý do thay đổi với dữ liệu của Order.

Trong thực tế, một **pricing domain service** hoặc `OrderPricingPolicy` cũng có thể là nơi tốt để đặt phép tính nếu giá phụ thuộc bộ luật thuế, chiến dịch liên đơn, tỷ giá hoặc thông tin thị trường không thuộc một Order. Tránh cố ép mọi quy tắc về entity chỉ vì quy tắc đọc một vài field của nó.

## 6. Vì sao nguyên tắc “Tell, Don't Ask” không phải lệnh cấm getter?

*Tell, Don't Ask* khuyến khích yêu cầu đối tượng **thực hiện hành vi có ý nghĩa** thay vì lấy dữ liệu rồi tự tái tạo quyết định của nó:

```ts
// Ask quá sâu để tự quyết định nghiệp vụ:
const total = order.getLineSnapshots().reduce(
  (sum, line) =>
    sum + line.quantity * (line.unitPriceVnd - line.discountPerUnitVnd),
  0
);

// Tell / query có nghĩa miền nghiệp vụ:
const payable = order.amountToChargeVnd();
```

Nhưng getter và query không phải điều xấu tự thân. Một API đọc `order.id` để log hoặc `order.getStatus()` để hiển thị có thể hoàn toàn đúng. Một màn hình cần kết xuất danh sách dòng hàng có lý do đọc snapshot. Quan trọng là **logic quyết định quy tắc nằm ở đâu**, không phải số lần đặt dấu chấm.

Tương tự, **Law of Demeter** có thể gợi ý hạn chế điều hướng chuỗi đối tượng phụ thuộc sâu, nhưng đếm các biểu thức như `order.customer.address.country` cũng không đủ kết luận. Với DTO hoặc dữ liệu truy vấn chỉ đọc, một chuỗi property có thể tự nhiên; với domain object, code thay đổi `order.customer.address.region.taxRate` để tự tính phí có thể là dấu hiệu ranh giới quy tắc chưa rõ.

| Đoạn mã | Chẩn đoán thận trọng |
| --- | --- |
| `order.getStatus()` để render badge UI | Truy vấn trạng thái có thể hợp lệ |
| `order.amountToChargeVnd()` để yêu cầu giá phải thu | Giao tiếp qua API có nghĩa |
| `order.getLineSnapshots()` rồi tự tính giảm giá ở nhiều service | Ứng viên Feature Envy/Duplicate Code |
| `repository.load(orderId)` rồi `payment.charge(...)` | Phối hợp I/O của application service |
| `shippingPolicy.feeFor(order, destination)` | Có thể là policy hợp lệ nếu cần dữ liệu nhiều đối tượng |
| `order.customer.address.country` để tạo read-only projection | Chưa đủ chứng cứ về misplaced behavior |

**Thước đo hữu ích:** Nếu một quy tắc đổi, đối tượng nào phải sửa? Liệu caller chỉ dùng hợp đồng công khai có ý nghĩa hay bắt buộc biết chi tiết nội tại của nhiều lớp? Có thêm hay giảm những nơi nhân bản tri thức?

## 7. Characterization test: kiểm tra đúng ranh giới trước/sau

Khi dùng **Move Method**, cần bảo vệ hợp đồng cũ trước: tổng VND, xử lý giảm giá, lỗi vượt miền số nguyên an toàn, điều kiện `draft` và **số lần gọi cổng thanh toán**. Một refactoring tốt giúp service ít phụ thuộc chi tiết hơn nhưng không tự thay đổi tiền khách phải trả.

Ví dụ Vitest dưới đây chạy chung bộ test cho `CheckoutBefore` và `CheckoutAfter`. Ta tạo hai adapter để test không cần biết code tính tiền nằm ở đâu:

```ts
import { describe, expect, it } from "vitest";

type CheckoutScenario = {
  checkout(): Promise<PaymentResult>;
  status(): OrderStatus;
};

type CheckoutVariant = {
  name: string;
  create(
    orderId: string,
    lines: ReadonlyArray<OrderLine>,
    port: PaymentPort
  ): CheckoutScenario;
};

const variants: CheckoutVariant[] = [
  {
    name: "trước: service tự tính từng dòng",
    create(orderId, lines, port) {
      const order = new OrderBefore(orderId, lines);
      const service = new CheckoutBefore(port);
      return {
        checkout: () => service.checkout(order),
        status: () => order.getStatus(),
      };
    },
  },
  {
    name: "sau: Order sở hữu phép tính",
    create(orderId, lines, port) {
      const order = new OrderAfter(orderId, lines);
      const service = new CheckoutAfter(port);
      return {
        checkout: () => service.checkout(order),
        status: () => order.getStatus(),
      };
    },
  },
];

const validLines: ReadonlyArray<OrderLine> = [
  {
    sku: "BOOK",
    quantity: 2,
    unitPriceVnd: 150_000,
    discountPerUnitVnd: 10_000,
  },
  {
    sku: "PEN",
    quantity: 1,
    unitPriceVnd: 80_000,
    discountPerUnitVnd: 0,
  },
];

function recordingPort(
  calls: Array<readonly [string, number]>
): PaymentPort {
  return {
    async charge(orderId, amountVnd) {
      calls.push([orderId, amountVnd]);
    },
  };
}

for (const variant of variants) {
  describe(variant.name, () => {
    it("tính đúng tiền và gọi cổng thanh toán đúng một lần", async () => {
      const calls: Array<readonly [string, number]> = [];
      const scenario = variant.create(
        " order-42 ", validLines, recordingPort(calls)
      );

      expect(scenario.status()).toBe("draft");
      await expect(scenario.checkout()).resolves.toEqual({
        status: "paid",
        amountVnd: 360_000,
      });
      expect(calls).toEqual([["order-42", 360_000]]);
      expect(scenario.status()).toBe("paid");
    });

    it("tránh thu lần hai khi instance đã được đánh dấu paid", async () => {
      const calls: Array<readonly [string, number]> = [];
      const scenario = variant.create(
        "order-42", validLines, recordingPort(calls)
      );

      await scenario.checkout();
      await expect(scenario.checkout())
        .rejects.toThrow("ORDER_NOT_DRAFT");
      expect(calls).toEqual([["order-42", 360_000]]);
    });

    it("payment port lỗi thì không tự đánh dấu paid", async () => {
      const calls: Array<readonly [string, number]> = [];
      const port: PaymentPort = {
        async charge(id, amount) {
          calls.push([id, amount]);
          throw new Error("PAYMENT_UNAVAILABLE");
        },
      };
      const scenario = variant.create("order-42", validLines, port);

      await expect(scenario.checkout())
        .rejects.toThrow("PAYMENT_UNAVAILABLE");
      expect(calls).toEqual([["order-42", 360_000]]);
      expect(scenario.status()).toBe("draft");
    });

    it("không nhận giảm giá vượt giá gốc", () => {
      const calls: Array<readonly [string, number]> = [];
      expect(() => variant.create("x", [{
        sku: "BOOK",
        quantity: 1,
        unitPriceVnd: 100,
        discountPerUnitVnd: 101,
      }], recordingPort(calls))).toThrow("DISCOUNT_EXCEEDS_PRICE");
      expect(calls).toEqual([]);
    });

    it("từ chối số lượng không nguyên hoặc không dương", () => {
      const calls: Array<readonly [string, number]> = [];
      for (const quantity of [0, -1, 1.5, Number.NaN]) {
        expect(() => variant.create("x", [{
          sku: "BOOK",
          quantity,
          unitPriceVnd: 100,
          discountPerUnitVnd: 0,
        }], recordingPort(calls))).toThrow("INVALID_QUANTITY");
      }
      expect(calls).toEqual([]);
    });

    it("không nhận đơn trống hoặc id rỗng", () => {
      const calls: Array<readonly [string, number]> = [];
      const port = recordingPort(calls);
      expect(() => variant.create("x", [], port))
        .toThrow("EMPTY_ORDER");
      expect(() => variant.create("   ", validLines, port))
        .toThrow("EMPTY_ORDER_ID");
      expect(calls).toEqual([]);
    });

    it("phát hiện phép nhân một dòng bị tràn", async () => {
      const calls: Array<readonly [string, number]> = [];
      const scenario = variant.create("x", [{
        sku: "BOOK",
        quantity: 2,
        unitPriceVnd: Number.MAX_SAFE_INTEGER,
        discountPerUnitVnd: 0,
      }], recordingPort(calls));

      await expect(scenario.checkout())
        .rejects.toThrow("LINE_TOTAL_OVERFLOW");
      expect(calls).toEqual([]);
      expect(scenario.status()).toBe("draft");
    });

    it("phát hiện cộng các dòng bị tràn", async () => {
      const calls: Array<readonly [string, number]> = [];
      const scenario = variant.create("x", [
        {
          sku: "BOOK",
          quantity: 1,
          unitPriceVnd: Number.MAX_SAFE_INTEGER,
          discountPerUnitVnd: 0,
        },
        {
          sku: "PEN",
          quantity: 1,
          unitPriceVnd: 1,
          discountPerUnitVnd: 0,
        },
      ], recordingPort(calls));

      await expect(scenario.checkout())
        .rejects.toThrow("ORDER_TOTAL_OVERFLOW");
      expect(calls).toEqual([]);
      expect(scenario.status()).toBe("draft");
    });
  });
}
```

**Điều được chứng minh ở phạm vi ví dụ:** từ cùng đơn hợp lệ, hai cách tổ chức cho kết quả **360.000 VND** và cùng gọi port một lần; lỗi validation/tính toán xảy ra trước khi có I/O; port ném lỗi không làm object tự chuyển sang `paid`. Các test đặt kỳ vọng bằng số cụ thể, không chỉ kiểm tra hai phiên bản tình cờ cho cùng kết quả.

Test lặp một checkout đã hoàn tất chỉ cho thấy **một instance tuần tự** không thu lần hai. Nó **không chứng minh** chống thanh toán kép trên nhiều process hoặc trong trường hợp nhà cung cấp đã nhận giao dịch nhưng trả timeout. Những trường hợp đó thuộc orchestration, repository, idempotency key và giao thức thanh toán ngoài phạm vi mô hình thuần.

### Kiểm thử tránh phụ thuộc vào dữ liệu mutable của caller

Vì cả hai constructor dùng `validateAndCopyLines`, dữ liệu đã nạp không tự đổi khi mảng đầu vào bị sửa về sau:

```ts
it("snapshot dòng đơn đã nạp không phụ thuộc mảng của caller", async () => {
  const input = [{
    sku: "BOOK",
    quantity: 2,
    unitPriceVnd: 100_000,
    discountPerUnitVnd: 10_000,
  }];
  const calls: Array<readonly [string, number]> = [];
  const order = new OrderAfter("x", input);

  input[0].quantity = 99;
  const result = await new CheckoutAfter(recordingPort(calls))
    .checkout(order);

  expect(result.amountVnd).toBe(180_000);
  expect(calls).toEqual([["x", 180_000]]);
});
```

Điểm này có thể quan trọng trong một hệ thống thật nhưng **không phải nội dung chính của Move Method**. Ta đã giữ khả năng tách dữ liệu khỏi caller ở cả hai phiên bản để không thay đổi đồng thời quá nhiều điều. Nếu mã gốc thực tế còn cho caller sửa trực tiếp các dòng đơn, khóa API đó là một **siết chặt hợp đồng riêng** cần phát hiện và kiểm chứng ở mọi caller.

### Không chuyển test orchestration thành test thuật toán

Sau refactoring, `OrderAfter.amountToChargeVnd` có thể unit test độc lập (không cần payment port), còn `CheckoutAfter` có thể test bằng fake port để kiểm tra thứ tự và kết quả. **Đừng chỉ test một phương thức trả số tiền** rồi coi đã bảo vệ toàn bộ checkout: lỗi khi thu tiền, lưu đơn hoặc gửi sự kiện vẫn cần integration tests ở tầng thích hợp.

## 8. Phối hợp nghiệp vụ hợp lệ có thể đi qua nhiều đối tượng

Một application service không phải “mùi mã” chỉ vì gọi nhiều dependency. Trong checkout thật, nó có thể cần:

1. Xác thực danh tính người gọi và kiểm tra quyền thao tác trên đơn.
2. Nạp đơn và phiên bản từ repository.
3. Yêu cầu đơn kiểm tra và cung cấp số tiền hợp lệ.
4. Chuẩn bị mã giao dịch/idempotency key cho cổng thanh toán.
5. Gọi payment port với timeout và xử lý trạng thái kết quả theo hợp đồng provider.
6. Ghi nhận trạng thái thanh toán với transaction/version check thích hợp.
7. Phát event hoặc cập nhật read model khi giao dịch đã được cam kết, theo cơ chế đáng tin cậy.

Những bước này **có trật tự và tác dụng phụ khác nhau**. Việc một service gọi repository rồi port rồi entity thường đúng với vai trò của tầng application. Nó không cần tự biết `discountPerUnitVnd` hay cách nhân giá từng dòng.

Một sơ đồ trách nhiệm:

```mermaid
flowchart TD
  Caller["HTTP / job / command"] --> App["CheckoutApplicationService"]
  App --> Auth["Authorization / idempotency"]
  App --> Repo["OrderRepository"]
  Repo --> Domain["Order: tiền + bất biến + trạng thái"]
  App --> Domain
  App --> Gateway["PaymentPort / provider adapter"]
  App --> Persistence["Transaction + outbox (khi cần)"]
```

Sơ đồ thể hiện **ranh giới**, không quy định một thứ tự transaction đủ dùng trong mọi cổng thanh toán. Không thể chỉ bằng một transaction DB thông thường mà biến lệnh thu tiền qua mạng thành một thao tác nguyên tử với việc đổi trạng thái của đơn.

### Lưu ý về lỗi và concurrency của ví dụ

Trong `CheckoutAfter`, có một `await` giữa `order.amountToChargeVnd()` và `order.markPaid()`. Trong lúc đó, một request khác có thể xử lý cùng đơn ở một instance khác, hoặc provider đã thực hiện thu tiền nhưng client nhận timeout. Do đó:

- Check `draft` trên object **không đủ** để ngăn hai process cùng thu tiền.
- Nếu payment port ném lỗi, object trong ví dụ vẫn `draft`, nhưng **không chắc chắn** nhà cung cấp chưa thu; phải đối soát giao dịch theo ID/idempotency key.
- Nếu thu tiền thành công nhưng lưu trạng thái đơn thất bại, việc retry mù quáng có thể thu lần hai.
- Cần thiết kế state machine thanh toán thực tế, ràng buộc DB, transaction phù hợp, khả năng đối soát và idempotency ở **tầng phối hợp/hạ tầng**.

Đây là lý do **không nên gộp `PaymentPort` vào `Order`** chỉ để service “khỏi gọi nhiều thứ”. Việc đặt logic tính giá ở Order giúp rõ trách nhiệm, nhưng không tự giải quyết các vấn đề phân tán.

### Domain service và application service không hoàn toàn giống nhau

Một **domain service/policy** có thể sở hữu quy tắc nghiệp vụ không thuộc trọn một entity, ví dụ quyết định hạn mức thanh toán dựa trên **cả đơn hàng, hồ sơ tín dụng và trạng thái hợp đồng**. Một **application service** phối hợp nạp dữ liệu, quyền, giao dịch và các adapter bên ngoài. Domain policy có thể nhận dữ liệu cần thiết đã được chuẩn bị rồi trả một quyết định thuần, thay vì tự lấy database và gọi HTTP.

Ví dụ:

```ts
type CreditLimitSnapshot = Readonly<{
  remainingVnd: number;
}>;

function canUseCreditForOrder(
  payableVnd: number,
  credit: CreditLimitSnapshot
): boolean {
  if (!Number.isSafeInteger(payableVnd) || payableVnd < 0 ||
      !Number.isSafeInteger(credit.remainingVnd) ||
      credit.remainingVnd < 0) {
    throw new Error("INVALID_CREDIT_INPUT");
  }
  return payableVnd <= credit.remainingVnd;
}
```

Hàm này đọc **hai khái niệm**: số tiền phải trả và tín dụng còn lại. Gắn nó vào `Order` có thể khiến đơn hàng phải biết vòng đời của hạn mức tín dụng; gắn vào một DTO tín dụng lại khiến DTO phải biết chính sách checkout. Một domain policy với tên và input rõ là lựa chọn đáng cân nhắc. Ví dụ chỉ quyết định điều kiện đơn giản, **không đặt chỗ tín dụng**; việc cập nhật hạn mức cùng giao dịch thực tế vẫn cần bảo vệ concurrency.

## 9. Khi nào không nên Move Method?

### 9.1. Hành vi thuộc một read model hoặc một use case truy vấn

Một dashboard liệt kê top sản phẩm bán chạy cần đọc nhiều đơn, cộng số lượng theo SKU và hiển thị kết quả. Không có một `Order` riêng lẻ nào **sở hữu** thống kê toàn bộ cửa hàng. Chuyển thuật toán báo cáo vào `Order` chỉ vì nó truy cập `line.quantity` là đặt sai trách nhiệm theo chiều ngược lại.

Với CQRS hoặc reporting, dữ liệu được chọn có thể là DTO/projection chỉ đọc; service truy vấn được phép biết shape để tổng hợp. Điều cần bảo vệ là không dùng code báo cáo này để tự cập nhật các bất biến của Order.

### 9.2. Quy tắc cần dữ liệu của nhiều entity hoặc policy bên ngoài

Thuế phụ thuộc nơi giao, loại hàng và chính sách pháp lý; giảm giá phụ thuộc chương trình marketing; phí vận chuyển phụ thuộc nhà vận chuyển. Nếu `Order` không có đầy đủ quyền sở hữu/ngữ cảnh, việc nhét tất cả vào entity có thể tạo **Large Class** hoặc **Feature Envy ngược** (Order phải đọc sâu dữ liệu của các entity khác).

Thay thế có thể là `PricingPolicy`, domain service, hoặc các value object diễn đạt phép tính. `Order` vẫn có thể sở hữu *giá trị đã chốt* và bất biến của đơn, trong khi cách xác định giá theo nguồn ngoài thuộc về thành phần phù hợp.

### 9.3. Hành vi là orchestration với side effect

Nếu service gọi repository, gửi yêu cầu payment, ghi outbox, kiểm tra retry, nó đang phối hợp I/O và vòng đời của use case. Chuyển toàn bộ method sang entity để giảm số lời gọi sẽ làm domain phụ thuộc hạ tầng. Nên **trích xuất phần quy tắc thuần** vào domain và giữ orchestration ở service.

### 9.4. Object được đọc chỉ là DTO hoặc record nhập/xuất

`OrderLine` lấy từ API bên ngoài có thể là cấu trúc dữ liệu, không phải entity domain. Bắt DTO chứa đầy đủ hành vi chỉ vì một mapper đọc nhiều property có thể tạo abstraction ít giá trị. Trong hệ thống như vậy, một function/module chịu trách nhiệm mapping hoặc validation là hoàn toàn hợp lý.

### 9.5. Quy tắc chỉ tình cờ giống nhau

Hai service có cùng phép tính “giảm 10%” nhưng một bên là chương trình khuyến mãi, bên kia là phí quản lý có hợp đồng riêng. Đặt chung vào `Order.discount()` có thể ghép hai vòng đời thay đổi. Cần tìm **cùng tri thức**, không chỉ cùng cú pháp.

### 9.6. Đối tượng đích đã quá tải trách nhiệm

Một `Order` đã chứa hàng chục use case, truy vấn repository, giao diện xuất báo cáo, xử lý payment và logistics không phải nơi nên tiếp tục dồn tất cả logic chỉ vì nó giữ `lines`. Có thể cần tách các policy, value object và application service trước khi quyết định nơi đặt method mới.

| Bối cảnh | Hướng đáng cân nhắc | Cảnh báo |
| --- | --- | --- |
| Tính giá nội tại của các dòng Order | **Move Method** vào Order hoặc value object dòng | Kiểm tra input và overflow như hợp đồng cũ |
| Một predicate lặp lại, không cần state | **Extract Function** có tên rõ | Đừng chia sẻ nhầm quy tắc khác miền |
| Quyết định dùng dữ liệu nhiều aggregate | **Domain Service/Policy** | Không tạo service chỉ chuyển tiếp mà không có trách nhiệm |
| Điều phối payment, repository, outbox | **Application service** | Không tự tái tạo logic tính tiền của domain |
| Tổng hợp dashboard từ dữ liệu đọc | **Query/Projection service** | Tránh dùng read model để thay nguồn sự thật |
| Tích hợp SDK và đổi format dữ liệu | **Adapter/Anti-corruption layer** | Đừng để domain phụ thuộc kiểu SDK |

## 10. Quy trình kiểm chứng ranh giới hành vi

Trước khi dùng Move Method hoặc Extract Class, có thể thực hiện quy trình sau:

1. **Xem điều kiện ban đầu.** Phương thức đang đọc những dữ liệu nào, ghi vào đâu, gọi I/O hay không, và các caller nào phụ thuộc hợp đồng của nó?
2. **Chỉ ra quyết định thật sự.** Phân biệt việc **tính/kiểm tra một bất biến** với việc điều phối một loạt bước. Tìm đoạn code đặt ra “được phép hay không”, “tổng tiền là bao nhiêu”, “trạng thái kế tiếp là gì”.
3. **Tìm owner và lý do thay đổi.** Ai sở hữu dữ liệu? Ai chịu trách nhiệm nếu quy tắc đổi? Code có đang gọi quá nhiều getter chỉ để tái tạo một tính toán đã biết ở nơi khác không?
4. **Lập bản đồ các phụ thuộc.** Nếu chuyển method, đối tượng đích có phải phụ thuộc ngược vào service, database, SDK hoặc nhiều entity khác không? Có làm xuất hiện vòng phụ thuộc hay không?
5. **Ghi hợp đồng và characterization test.** Kiểm tra giá trị thường, giá trị biên, lỗi, validation order, side effect và trạng thái sau lỗi; bảo vệ **hành vi đang được phép**, không chỉ một nhánh thành công.
6. **Chọn thao tác nhỏ nhất đủ dùng.** Move phần tính thuần vào owner nếu thích hợp; dùng value object/policy cho hành vi có scope khác; giữ application orchestration ngoài domain.
7. **Chuyển caller có kiểm soát.** Di chuyển từng điểm gọi, bảo vệ public API/DI khi cần, không duy trì cả công thức cũ lẫn công thức mới như hai nguồn sự thật.
8. **Đọc lại thiết kế từ phía caller.** Caller có đang yêu cầu một hành vi có nghĩa (như `amountToChargeVnd`), hay vẫn phải hiểu các field bên trong? Trách nhiệm có rõ hơn không?
9. **Đánh giá bằng bằng chứng.** Khi quy tắc đổi, có ít nơi sửa hơn không? Test domain có chạy không cần I/O không? Có thêm Large Class, Lazy Class hoặc coupling do tách quá mức không?

### Chỉ số là tín hiệu, không phải phán quyết

| Tín hiệu | Có thể gợi ý | Điều không thể kết luận chỉ từ nó |
| --- | --- | --- |
| Một method dùng nhiều getter của đối tượng khác | Có thể là Feature Envy | Bắt buộc Move Method |
| Một thay đổi tính giá cần sửa nhiều service | Khả năng Shotgun Surgery | Owner phải là Order trong mọi dự án |
| Logic chuyển vào Order làm test không cần payment | Ranh giới domain rõ hơn | Checkout end-to-end đã an toàn |
| Service có nhiều dependency | Có thể gánh nhiều trách nhiệm | Mọi lời gọi đều sai; orchestration vốn cần phối hợp |
| Nhiều trường được truy cập bằng chuỗi dấu chấm | Coupling với cấu trúc nội bộ có thể cao | Mọi projection/getter đều là code smell |
| Các phương thức liên quan cùng sửa theo commit | Có thể có chung lý do thay đổi | Chắc chắn phải gộp thành một class |

Kết luận từ một chỉ số tĩnh như số getter, số lời gọi, số dòng hoặc LCOM thường yếu nếu thiếu **ngữ cảnh hợp đồng và lịch sử sửa đổi**. Với quy tắc có ảnh hưởng tiền, quyền hoặc dữ liệu quan trọng, hãy ưu tiên test và phân tích caller trước các thay đổi cấu trúc lớn.

## 11. Những cách “đặt lại hành vi” làm thiết kế kém hơn

### 11.1. Chuyển tất cả mã của service vào entity

Một phương thức `order.checkout(paymentClient, repository, metrics)` có thể trông đúng tinh thần “object tự làm việc”, nhưng nó trộn **quy tắc tính tiền**, **I/O**, **lưu trữ** và **observability**. Từ đây Order có nhiều lý do thay đổi và rất khó test nghiệp vụ nếu thiếu fake cho hạ tầng.

Giải pháp là chỉ di chuyển phần quyết định **nội tại của Order**, giữ workflow ở application service. Nếu service quá dài, có thể Extract Function cho từng bước phối hợp mà không buộc domain entity gánh toàn bộ luồng.

### 11.2. Cấm getter bằng mọi giá

Một entity có thể cần cung cấp thông tin để hiển thị, audit hoặc tích hợp, miễn ranh giới đọc không làm lộ khả năng sửa state và không khiến caller tái tạo quy tắc quan trọng. Loại bỏ mọi getter có thể dẫn đến hàng chục phương thức đặt tên kỳ lạ chỉ để trình bày dữ liệu, hoặc buộc object domain biết UI.

**Tách hai câu hỏi:** cần xuất thông tin gì, và ai có quyền **ra quyết định nghiệp vụ** dựa trên thông tin đó?

### 11.3. Đưa hành vi vào đối tượng “được đọc nhiều nhất”

Giả sử service tính ưu đãi dựa trên `Order`, `CustomerTier` và chương trình marketing. `Order` có nhiều field bị đọc nhất chưa có nghĩa nó sở hữu toàn bộ chính sách ưu đãi. Move Method sai có thể khiến Order phụ thuộc sâu vào những dữ liệu mà nó không kiểm soát vòng đời.

Một policy riêng, dùng giá trị được chuẩn bị đúng thời điểm, có thể là nơi thích hợp hơn. **Số lần truy cập không thay thế được quan hệ sở hữu.**

### 11.4. Chuyển phương thức nhưng vẫn nhân đôi thuật toán

Nếu sau khi thêm `Order.amountToChargeVnd()`, `CheckoutBefore` vẫn tự lặp dòng hàng ở một đường code khác, hai nguồn tri thức vẫn tồn tại. Khi sửa chính sách, có thể xuất hiện kết quả không nhất quán. Đừng dừng ở việc “đã tạo method”; cần **chuyển các caller liên quan** và xóa công thức dư thừa khi an toàn.

### 11.5. Tạo một helper chung không có chủ thể chịu trách nhiệm

`GlobalOrderUtils.calculate(lines)` có thể bỏ công thức khỏi application service, nhưng nếu mọi caller vẫn cần tự trích xuất giá, giảm giá và trạng thái nội bộ của Order thì điểm coupling chưa thực sự được giải quyết. Helper thuần có thể **rất hợp lý** khi logic không thuộc entity và nhận dữ liệu đúng phạm vi; nhưng một helper đặt tên chung không tự làm rõ owner.

### 11.6. Thêm facade chỉ để che chuỗi gọi

`CheckoutFacade.calculate(order)` chuyển tiếp đúng một lời gọi `order.amountToChargeVnd()`, không sở hữu hợp đồng hoặc bước phối hợp nào. Nếu không có lý do tương thích/kiến trúc, nó có thể tạo thêm **Middle Man/Lazy Class** mà không giảm số nơi phải hiểu chính sách.

Một facade có thể đáng giữ nếu nó che giấu API bên ngoài, ổn định contract công khai hoặc thực sự điều phối. Đánh giá theo **giá trị của ranh giới**, không theo số dòng.

### 11.7. Thay API public mà quên các bên đang dùng

`OrderBefore.getLineSnapshots()` có thể là API dùng cho báo cáo hoặc đối tác. Xóa nó chỉ vì checkout không còn cần sẽ phá consumer hợp lệ. Trong bài, `OrderAfter` được viết như minh họa đối chiếu; khi triển khai trên hệ thống thật, cần rà soát mọi caller, giữ snapshot API nếu nó còn có trách nhiệm đọc, hoặc có kế hoạch migration.

### 11.8. Làm thay đổi hành vi trong khi gọi đó là refactoring

Trong ví dụ, `OrderBefore` và `OrderAfter` cùng từ chối giảm giá vượt giá đơn vị. Nếu dời method rồi âm thầm đổi sang cho phép tổng âm để biểu diễn refund, đó là **thay đổi chính sách**, không còn chỉ là Move Method. Tương tự, nếu chuyển từ tính VND nguyên sang làm tròn thập phân, cần xác nhận yêu cầu và test.

Hãy tách **di chuyển trách nhiệm** khỏi **sửa lỗi hoặc thêm chức năng** để dễ quan sát nguyên nhân khi hành vi thay đổi.

### 11.9. Lẫn nguyên tắc đóng gói với bảo đảm transaction

`OrderAfter.markPaid()` bảo vệ state trên một instance. Nó không tự ngăn hai process cùng xử lý một đơn, không chứng minh gateway chưa thu tiền khi timeout, và không làm ghi DB với payment thành một giao dịch nguyên tử. Lấy kết quả unit test để tuyên bố checkout đã chống thanh toán kép là kết luận vượt quá bằng chứng.

## 12. Bài tập phân biệt phối hợp và truy cập sâu

**Tình huống A — tính tổng ở controller.** Một HTTP controller lặp `order.lines`, tính từng dòng sau giảm giá, rồi gửi tổng cho payment. Ba controller khác làm tương tự. Nên đặt phép tính ở đâu?

Gợi ý: nếu giá từng dòng là bất biến thuộc Order và cùng chính sách, hãy cân nhắc `Order.amountToChargeVnd()` hoặc value object giá nội tại. Controller/application service chỉ yêu cầu số tiền và phối hợp I/O. Viết characterization tests về giảm giá, ngưỡng, overflow và kết quả trước/sau.

**Tình huống B — report đọc nhiều dòng Order.** Báo cáo cuối tháng nhóm doanh thu theo SKU của hàng nghìn đơn, đồng thời đọc các ngày đặt hàng. Có phải Feature Envy vì truy cập sâu vào `OrderLine`?

Gợi ý: không mặc định. Đây có thể là query/projection logic chuyên cho báo cáo, không thuộc bất kỳ một Order nào. Nếu nó tự tính lại giá phải trả thay vì dùng giá lịch sử đã chốt, cần kiểm tra riêng tính đúng của chính sách và dữ liệu audit.

**Tình huống C — service gọi nhiều dependency.** Một service nạp đơn, xác thực người gọi, yêu cầu số tiền, gọi payment port và lưu kết quả. Reviewer đề xuất chuyển tất cả vào Order vì service “gọi nhiều lớp”.

Gợi ý: số lời gọi không phải bằng chứng đặt sai hành vi. Phần orchestration có side effect thuộc service; tính giá và chuyển trạng thái nội tại thuộc Order. Cần kiểm tra transaction, idempotency và test, không di chuyển I/O vào entity.

**Tình huống D — tính điểm thưởng xuyên nhiều đối tượng.** Điểm thưởng phụ thuộc tổng đơn, hạng khách hàng, chiến dịch đang hiệu lực và hạn mức tháng. Có nên làm `Order.calculateRewardPoints(customer, campaign, ledger)`?

Gợi ý: Order không sở hữu vòng đời của khách hàng, chiến dịch và ledger. Có thể tạo `RewardPolicy`/domain service nhận các snapshot cần thiết, còn application service nạp dữ liệu và phối hợp lưu điểm. Phân biệt policy thuần với xử lý giao dịch.

**Tình huống E — DTO chứa dữ liệu.** Service mapping từ payload API nhà cung cấp sang `OrderLine`, phải đọc nhiều property của DTO. Có nên chuyển mapper vào DTO của SDK?

Gợi ý: thường không cần. Mapper/adapter là ranh giới chống phụ thuộc vào định dạng vendor. DTO không nhất thiết có nghiệp vụ. Điều tra xem service đang **chuyển đổi dữ liệu** hay **ra quyết định** dựa trên bất biến.

**Tình huống F — một getter rất sâu.** Code hiển thị `order.customer.contactAddress.country` trong dashboard. Một reviewer kết luận vi phạm Law of Demeter và yêu cầu thêm `order.countryForDashboard()`.

Gợi ý: hãy xem đây có phải read model/projection ổn định và ai sở hữu dữ liệu địa chỉ. Một method đặt trên Order chỉ để phục vụ dashboard có thể ghép hai trách nhiệm không liên quan. Nếu chain phá vỡ ranh giới che giấu nội bộ hoặc được lặp trong logic nghiệp vụ, khi đó mới cân nhắc API có nghĩa hoặc projection riêng.

**Tình huống G — logic đã được chuyển nhưng công thức cũ còn sống.** `Order.amountToChargeVnd()` đã tồn tại, song một worker xuất hóa đơn vẫn tự tính `qty × (price - discount)`. Điều gì cần kiểm tra?

Gợi ý: tìm lý do worker tự tính: báo giá hiện tại, giá đã chốt hay diễn giải dữ liệu lịch sử? Nếu cùng quy tắc, chuyển sang API/giá trị chung để tránh phân kỳ. Nếu hóa đơn lịch sử cần số tiền snapshot khác với giá hiện tại, không gộp máy móc.

**Tình huống H — payment thành công nhưng ghi Order lỗi.** Payment provider đã thu, `markPaid()` chạy trên một instance, nhưng repository báo conflict. Có thể retry toàn bộ `checkout()` ngay không?

Gợi ý: không retry mù quáng. Cần đối soát giao dịch theo ID/idempotency, bảo vệ version ở nơi lưu và xác định cơ chế phục hồi hoặc workflow payment phù hợp. Encapsulation của Order không giải quyết tác dụng phụ qua mạng.

**Tình huống I — đổi tên method có đủ không?** `CheckoutService.computeOrderTotal(lines)` được chuyển thành `Order.computeTotalFrom(lines)`, vẫn nhận toàn bộ dòng do caller đưa vào mà không kiểm tra chúng có thuộc chính đơn hiện tại không.

Gợi ý: chỉ chuyển vị trí method chưa chắc chuyển được **quyền sở hữu dữ liệu**. Nếu Order cần tính từ dữ liệu nội tại, nên đọc chính dòng của mình hoặc nhận một value object có hợp đồng rõ. Nếu phép tính đúng là độc lập dữ liệu Order, một pricing function/service riêng có thể hợp lý hơn.

## 13. Checklist review: cộng tác hợp lệ hay Feature Envy?

### Chẩn đoán trách nhiệm

- Đoạn code đang **ra quyết định nghiệp vụ** hay chỉ phối hợp các bước có chủ đích?
- Những field được đọc có cùng owner, bất biến và lý do thay đổi không?
- Đối tượng bị đọc có API nghiệp vụ đủ để không phải phơi bày chi tiết xử lý không?
- Logic có bị chép vào nhiều controller/service, khiến một chính sách phải sửa nhiều nơi không?
- Nếu Move Method, đối tượng đích có thực sự sở hữu đủ dữ liệu và ngữ nghĩa để làm việc không?

### Xem lại phụ thuộc và hệ quả

- Việc di chuyển có kéo SDK, HTTP, repository, quyền hoặc giao dịch vào entity không?
- Hành vi cần dữ liệu nhiều aggregate có thuộc domain policy riêng thay vì một entity không?
- Các query/report/read model có bị ép vào entity chỉ vì chúng đọc nhiều field không?
- Getter/snapshot public còn consumer nào cần, và liệu có hợp đồng tương thích phải giữ không?
- Code mới có tạo vòng phụ thuộc, Large Class hoặc lớp forwarding không có giá trị không?

### Kiểm chứng

- Test đã bảo vệ số tiền, đơn vị, giảm giá, giá trị biên, lỗi, side effect và trạng thái sau lỗi chưa?
- Đã phân biệt thay đổi **cấu trúc** với thay đổi **chính sách** chưa?
- Khi thanh toán hoặc lưu DB thất bại, ranh giới idempotency/transaction/concurrency đã có owner chưa?
- Sau refactor, người đọc có thể chỉ ra **một nơi chịu trách nhiệm** khi công thức tính giá thay đổi không?
- Việc sửa một quy tắc có giảm số điểm cập nhật mà không làm tăng sự phụ thuộc vô lý không?

**Điểm cần nhớ:** Misplaced Behavior không đồng nghĩa với “method gọi nhiều object”. Cần nhìn vào **ai ra quyết định và ai sở hữu tri thức được sử dụng**. Khi service phải đọc sâu nhiều field của Order để tự tính giá, đó là ứng viên Move Method nếu quy tắc thuộc Order. Khi service yêu cầu Order tính giá, gọi payment port và quản lý workflow, đó có thể là **phối hợp nghiệp vụ đúng trách nhiệm**. Hãy dùng ngữ cảnh, test và phạm vi thay đổi để quyết định ranh giới thay vì đếm dấu chấm hay chuyển hết logic sang một lớp.
