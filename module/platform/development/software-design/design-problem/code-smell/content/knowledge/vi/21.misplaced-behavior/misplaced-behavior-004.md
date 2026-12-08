# Chuyển hàm hoặc một phần hành vi về nơi có dữ liệu phù hợp

Một ứng dụng giao hàng có **ShippingUseCase** vừa kiểm tra trạng thái đơn, vừa kiểm tra thanh toán, vừa hỏi hãng vận chuyển, đổi trạng thái sang **shipped** rồi lưu database. Khi chính sách “đơn chưa thu đủ tiền không được giao” thay đổi, lập trình viên phải sửa điều kiện trong use case; nhưng một batch job khác lại cập nhật **Order.status** trực tiếp, bỏ qua điều kiện ấy. Vấn đề không chỉ là một hàm dài: **quy tắc thuộc về vòng đời của Order đang được đặt ngoài nơi có thể bảo vệ trạng thái đó**.

Đây là dấu hiệu của **Misplaced Behavior — hành vi đặt sai chỗ**. Hành vi có thể sống trong lớp, hàm, module hoặc service không phải chủ sở hữu tự nhiên của dữ liệu và quyết định mà nó thực hiện. Hai kỹ thuật quan trọng là **Move Method/Move Function** (chuyển phương thức hoặc hàm đến nơi thích hợp) và **Extract Function rồi Move Function** (chỉ chuyển phần hành vi thực sự thuộc nơi khác). Nhưng không phải cứ phương thức đọc nhiều field của một đối tượng thì phải chuyển vào đối tượng ấy: **quy tắc tích hợp, giao dịch, quyền truy cập và định dạng trình bày** có thể thuộc các tầng khác.

Trong học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** — học nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để đánh giá rủi ro trách nhiệm và bảo trì — bài này luyện cách **tìm nơi sở hữu quyết định bằng ngữ cảnh, test, phụ thuộc và lịch sử thay đổi**, thay vì chỉ dựa vào cảm giác “method này nên ở class kia”.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện dấu hiệu **Feature Envy**, hành vi ngoài đối tượng, setter công khai làm lộ bất biến và một use case ôm trách nhiệm miền.
2. Phân biệt **dữ liệu được sử dụng nhiều nhất** với **nơi sở hữu quy tắc**: entity, value object, domain service, application service, adapter và presentation.
3. Chọn khi nào nên **Move Method** nguyên vẹn, khi nào phải **Extract Method/Function trước rồi chỉ Move phần phù hợp**.
4. Refactor ví dụ TypeScript từ **CheckoutCalculator** đọc dữ liệu Cart sang phép tính thuộc Cart, giữ hành vi và an toàn số học.
5. Tách quy tắc chuyển trạng thái Order khỏi luồng giao hàng có authorization, hãng vận chuyển và repository.
6. Thiết kế test bảo vệ bất biến, thứ tự lỗi/tác dụng phụ và compatibility khi chuyển trách nhiệm.
7. Đánh giá refactoring bằng cohesion, coupling, phạm vi thay đổi và khả năng kiểm thử, không chỉ số dòng hay số method đã chuyển.

## 2. Đặt đúng hành vi có nghĩa là gì?

**Hành vi** là logic đưa ra quyết định hoặc thực hiện phép biến đổi, ví dụ tính tiền hàng, kiểm tra một chuyển trạng thái, định dạng hóa đơn hoặc gửi thông báo. **Nơi đặt** là lớp hoặc module chịu trách nhiệm công bố và thực thi hành vi ấy.

Một nơi đặt hợp lý thường thỏa các tiêu chí:

- **Sở hữu tri thức hoặc bất biến:** nơi nào định nghĩa “đơn được giao khi nào”, “Money cộng thế nào”?
- **Có dữ liệu liên quan mà không phải làm lộ quá nhiều chi tiết:** có thể thực hiện quyết định mà không cần hàng loạt getter/setter bên ngoài.
- **Có cùng lý do thay đổi:** khi chính sách thay đổi, thành phần này có phải nơi chủ yếu nên sửa không?
- **Không tạo phụ thuộc ngược không mong muốn:** entity không phải import HTTP client hoặc ORM chỉ để thực hiện một hành vi thuần.
- **Có thể bảo vệ hợp đồng:** mọi đường cập nhật quan trọng có được kiểm soát ở cùng ranh giới không?
- **Dễ test bằng hành vi quan sát được:** test có thể gọi method và xác nhận kết quả/bất biến, không cần mô phỏng cả hệ thống cho một phép tính thuần.

Điều này không có nghĩa **“dữ liệu ở đâu, tất cả code dùng dữ liệu đó phải chuyển về đó”**. Ví dụ HTML hiển thị một Order dùng nhiều field của Order, nhưng **quyết định về giao diện** vẫn nên thuộc presentation; kiểm tra quyền dựa trên user và Order có thể thuộc authorization policy; thao tác gọi hãng vận chuyển thuộc adapter/use case.

### 2.1. Câu hỏi ưu tiên: ai sở hữu quyết định?

| Câu hỏi | Hướng xem xét |
| --- | --- |
| Hành vi thay đổi bất biến của một Order? | Xem method của **Order/aggregate** |
| Phép toán trên một giá trị Money? | Xem **Money value object** |
| Quy tắc kết hợp nhiều entity, không entity nào sở hữu tự nhiên? | Xem **domain service/policy** |
| Nạp dữ liệu, gọi dịch vụ ngoài, lưu và publish event? | Xem **application service** và adapter |
| Biến object thành JSON, HTML hoặc định dạng báo cáo? | Xem **mapper/presentation/serializer** |
| Chuyển lỗi SDK, gọi mạng và retry? | Xem **infrastructure adapter** |

Tên class chỉ gợi ý; quyết định cuối cùng phải dựa trên **hợp đồng và hướng phụ thuộc**.

## 3. Dấu hiệu hành vi đang đặt sai chỗ

### 3.1. Phương thức mải “nhìn” vào dữ liệu của đối tượng khác

~~~ts
function canShip(order: {
  status: string;
  paymentCaptured: boolean;
}): boolean {
  return order.status === "confirmed" &&
    order.paymentCaptured;
}
~~~

Nếu **canShip** là quy tắc **nội tại của vòng đời Order**, đặt nó trong helper ngoài Order có thể dẫn tới **Feature Envy**: helper biết quá rõ trạng thái của Order, còn Order không tự bảo vệ quyết định đó. Nhưng nếu helper là một **policy** kết hợp Order với hạn mức kho và quy định hãng vận chuyển, chưa chắc nên đưa cả helper vào Order.

### 3.2. Caller tự kiểm tra rồi tự sửa trạng thái

~~~ts
// Minh họa một thiết kế dễ bị gọi sai.
if (order.status === "confirmed" && order.paymentCaptured) {
  order.status = "shipped";
}
~~~

Hai lệnh cùng đúng trong một caller chưa đủ. Caller thứ hai có thể bỏ điều kiện hoặc kiểm tra một biến thể khác. Khi điều kiện thuộc **bất biến của Order**, một API như **order.ship(tracking)** có thể gom **kiểm tra và chuyển trạng thái** vào cùng nơi sở hữu.

### 3.3. Một thay đổi nhỏ phải sửa nhiều nơi ra quyết định

Khi quy tắc “đơn phải captured đủ tiền trước khi ship” thay đổi, controller, job và consumer event đều phải sửa các nhánh **if** riêng. Đó có thể là **Duplicate Code** và **Shotgun Surgery** bắt nguồn từ việc quyết định đặt sai nơi. Nhưng cập nhật các test, serializer và tài liệu theo một thay đổi có thật **không tự động** là smell.

### 3.4. Đối tượng chỉ còn getter/setter, service ngoài ôm phần lớn logic

Một entity giống **Data Class** có thể trở nên “anemic”: mọi hành vi nghiệp vụ ở bên ngoài, còn entity chỉ cung cấp dữ liệu thô. Đây là nghi vấn nếu một quyết định vốn cần bảo vệ bất biến bị phân tán, **không phải lệnh biến mọi DTO thành domain object**.

### 3.5. Phụ thuộc module đi sai hướng

Nếu **Order** phải import client HTTP chỉ để gọi hãng vận chuyển, hoặc **Money** phải biết template HTML để hiển thị, hành vi có thể bị đặt quá sâu vào domain. Đây là chiều ngược lại của Misplaced Behavior: **di chuyển quá tay cũng tạo hành vi đặt sai chỗ**.

## 4. Năm phép thử trước khi Move Method

| Phép thử | Cách thực hiện | Điều cần tránh |
| --- | --- | --- |
| **Ownership** | Viết một câu mô tả ai quyết định quy tắc | Chỉ đếm số field được đọc |
| **Cohesion** | Xem method có cùng lý do thay đổi với đối tượng đích không | Biến entity thành Large Class chứa mọi chức năng |
| **Coupling** | Xem tham số, import, adapter và hướng phụ thuộc sau khi move | Kéo HTTP, DB, UI vào domain |
| **Invariant** | Xem method có bảo vệ trạng thái ở tất cả đường ghi không | Chỉ di chuyển hàm kiểm tra, vẫn để setter bypass |
| **Compatibility** | Kiểm tra public API, ORM, DI, serializer và consumer khác | Xóa method cũ trước khi di chuyển caller |

Một chỉ dấu mạnh là **method dùng nhiều dữ liệu của đối tượng đích để đưa ra quyết định thuộc vòng đời của chính nó**, trong khi lớp nguồn chỉ chuyển tiếp hoặc điều phối. Ngược lại, nếu method đang xử lý **hai hay nhiều boundary**, cần cân nhắc **chỉ di chuyển phần quyết định nội tại**.

## 5. Ví dụ thứ nhất: tổng tiền hàng bị đặt ngoài Cart

Giả sử **Cart** sở hữu các dòng hàng. Hợp đồng minh họa:

- Mỗi dòng có SKU, **unitPriceCents** và **quantity**.
- Tiền dùng số nguyên **xu**, số lượng là số nguyên dương.
- Cart trả **subtotalCents** của các dòng đã thêm; không tính thuế, vận chuyển hoặc khuyến mãi.
- Cart không cho caller tự sửa dòng hàng bằng một tham chiếu lộ ra ngoài.
- Tổng phải là **số nguyên an toàn** của JavaScript, nếu vượt ngưỡng thì báo lỗi.

Đây là bài toán cụ thể: **tính tổng tiền hàng** thuộc trách nhiệm Cart; còn **CheckoutUseCase** có thể cần dùng subtotal để điều phối thanh toán hoặc báo giá.

### 5.1. Trước: CheckoutCalculator đọc sâu dữ liệu Cart

~~~ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

class Cart {
  private readonly lines: readonly CartLine[];

  constructor(lines: readonly CartLine[]) {
    this.lines = lines.map(line => ({ ...line }));
  }

  getLines(): readonly CartLine[] {
    return this.lines.map(line => ({ ...line }));
  }
}

class CheckoutCalculator {
  subtotalCents(cart: Cart): number {
    let total = 0;
    for (const line of cart.getLines()) {
      if (
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceCents) ||
        line.unitPriceCents < 0
      ) {
        throw new Error("INVALID_CART_LINE");
      }
      const amount = line.unitPriceCents * line.quantity;
      if (
        !Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(total + amount)
      ) {
        throw new Error("CART_TOTAL_OVERFLOW");
      }
      total += amount;
    }
    return total;
  }
}
~~~

Ở phiên bản này, Cart chỉ giữ dòng hàng và có getter. **CheckoutCalculator** lấy mọi dòng để tự tính subtotal. Nếu nơi khác như báo giá, đặt hàng từ batch hoặc giỏ hàng trên app cũng cần subtotal, các caller có thể tạo nhiều bản tính và ràng buộc giá trị khác nhau.

**Điểm cần kiểm chứng:** nếu việc tính subtotal là một chính sách chung thuộc Cart, việc đặt nó ở CheckoutCalculator có thể là **Misplaced Behavior**. Nhưng nếu calculator sở hữu một phép tính **giá cuối sau ưu đãi theo từng kênh**, chưa chắc nên chuyển cả phép tính ấy vào Cart.

### 5.2. Chọn phần hành vi sẽ chuyển

Từ mô tả yêu cầu, có thể tách:

1. **Bất biến của một dòng hàng và phép nhân số tiền:** Cart hoặc một value object của dòng hàng kiểm soát.
2. **Tổng tiền hàng:** Cart sở hữu, vì đó là kết quả xuất phát từ các dòng nó nắm giữ.
3. **Chính sách chiết khấu/thuế/vận chuyển:** không mặc nhiên thuộc Cart; có thể thuộc policy riêng.
4. **Lưu Cart và gọi payment gateway:** thuộc application/infrastructure, không đưa vào Cart chỉ để “gom code”.

Đây là tinh thần **Move Method theo trách nhiệm**, không chuyển mọi code của checkout vào domain.

### 5.3. Sau: Cart kiểm tra đầu vào và tự tính subtotal

~~~ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

class Cart {
  private readonly lines: readonly CartLine[];

  constructor(lines: readonly CartLine[]) {
    const copies = lines.map(line => {
      this.assertValidLine(line);
      return Object.freeze({ ...line });
    });
    this.lines = Object.freeze(copies);
  }

  private assertValidLine(line: CartLine): void {
    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceCents) ||
      line.unitPriceCents < 0
    ) {
      throw new Error("INVALID_CART_LINE");
    }
  }

  subtotalCents(): number {
    let total = 0;
    for (const line of this.lines) {
      const amount = line.unitPriceCents * line.quantity;
      if (
        !Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(total + amount)
      ) {
        throw new Error("CART_TOTAL_OVERFLOW");
      }
      total += amount;
    }
    return total;
  }

  lineCount(): number {
    return this.lines.length;
  }
}

class CheckoutQuoteService {
  subtotalCents(cart: Cart): number {
    return cart.subtotalCents();
  }
}
~~~

Đây là **một phiên bản thay thế**, không phải khai báo thêm class Cart cùng tên vào cùng một file TypeScript với phần 5.1. **CheckoutQuoteService** vẫn là một lớp minh họa cho caller; nếu nó chỉ có một method chuyển tiếp, có thể bỏ lớp đó ở một thay đổi riêng, **sau khi xác định nó không phải facade công khai hoặc ranh giới tích hợp quan trọng**.

Ở thiết kế mới, Cart:

- Kiểm tra dòng hợp lệ ngay khi tạo, thay vì chờ lúc một calculator ngoài gọi.
- Không cung cấp quyền sửa **lines** từ caller.
- Sở hữu phép tính **subtotalCents** có cùng ý nghĩa cho các consumer.
- Có method nói rõ nhu cầu thay vì buộc caller đọc hết dòng để tính toán.

**Lưu ý về bảo toàn hành vi:** việc chuyển validation từ lúc gọi **subtotalCents()** vào constructor khiến lỗi có thể xuất hiện **sớm hơn**. Nếu caller cũ được phép tạo Cart chứa dòng chưa hợp lệ để chỉnh sửa sau, đây là thay đổi hợp đồng; cần tách riêng quyết định **Encapsulate Field / siết invariant** khỏi refactoring chuyển hàm. Ví dụ này giả định **Cart được tạo từ danh sách dòng hoàn chỉnh** và không hỗ trợ trạng thái draft sai.

### 5.4. Test hành vi của phép tính sau khi di chuyển

~~~ts
import assert from "node:assert/strict";

const cart = new Cart([
  { sku: "A", quantity: 2, unitPriceCents: 1_500 },
  { sku: "B", quantity: 1, unitPriceCents: 700 }
]);

assert.equal(cart.subtotalCents(), 3_700);
assert.equal(cart.lineCount(), 2);
assert.equal(cart.subtotalCents(), 3_700);

assert.throws(
  () => new Cart([
    { sku: "BAD", quantity: 0, unitPriceCents: 100 }
  ]),
  /INVALID_CART_LINE/
);

assert.throws(
  () => new Cart([
    { sku: "BIG", quantity: 2, unitPriceCents: Number.MAX_SAFE_INTEGER }
  ]).subtotalCents(),
  /CART_TOTAL_OVERFLOW/
);
~~~

Test chứng minh **Cart** có thể tính subtotal mà không phụ thuộc CheckoutCalculator, đồng thời nêu rõ hành vi lỗi. Với dữ liệu thực, cần thêm test giới hạn số lượng dòng, phân loại tiền tệ, trạng thái giỏ hàng và dữ liệu đến từ JSON chưa được xác thực.

## 6. Khi chuyển nguyên một method là lựa chọn tốt

Một method có thể chuyển nguyên vẹn khi:

1. **Hầu hết logic** thuộc cùng một quy tắc được đối tượng đích sở hữu.
2. Không thực hiện I/O hoặc tác dụng phụ thuộc trách nhiệm của lớp nguồn.
3. Không yêu cầu đối tượng đích nhận các dependency “ngoại lai” như HTTP client, request context hoặc ORM transaction.
4. Sau khi chuyển, **API đích** diễn đạt hành vi có tên và bảo vệ bất biến hơn.
5. Các caller được cập nhật hoặc có lớp tương thích phù hợp.

Ví dụ, phép tính **subtotal** thường chỉ phụ thuộc Cart và những quy tắc giá đã được xác nhận thuộc Cart. Ngược lại, method vừa tính subtotal, vừa áp voucher, vừa gọi cổng thanh toán và lưu hóa đơn **không nên Move toàn bộ vào Cart**.

### 6.1. Move Method không chỉ là đổi vị trí dòng code

Chuyển method có thể cần:

- Thay tham số **cart: Cart** bằng **this** trong Cart.
- Thay các getter dữ liệu ngoài thành truy cập state được đóng gói.
- Chỉnh tên API, nơi import và các dependency.
- Chuyển hoặc tập trung validation thuộc đối tượng.
- Xóa đường gọi cũ sau khi caller được chuyển và test đạt.

Chuyển “nguyên thân code” mà vẫn để mọi field công khai và mọi caller tự tính lại có thể không giải quyết nguyên nhân ban đầu.

## 7. Ví dụ thứ hai: ShippingUseCase chứa cả quyết định domain lẫn tích hợp

Tình huống giao hàng có nhiều loại hành vi hơn phép tính subtotal. Ta giả định chính sách đơn hàng:

- Order bắt đầu ở **draft**, có thể **confirm**.
- Chỉ Order **confirmed** và đã ghi nhận **thanh toán captured** được chuyển sang **shipped**.
- Mã tracking phải có nội dung.
- Một Order đã shipped không được ship lần hai.
- Quyền ship của người gọi và tính hợp lệ mã tracking với hãng vận chuyển là **quy tắc bên ngoài Order**.

Đây là chính sách **minh họa**, không phải luật mọi hệ thống: đơn COD hoặc thanh toán nhiều đợt có thể yêu cầu điều kiện khác. Gọi hãng vận chuyển, đảm bảo giao dịch và bảo mật phải được thiết kế riêng.

### 7.1. Trước: một use case vừa quyết định vừa gán trạng thái

~~~ts
type LegacyOrderStatus = "draft" | "confirmed" | "shipped";

type LegacyOrder = {
  id: string;
  destinationCountry: string;
  status: LegacyOrderStatus;
  paymentCaptured: boolean;
  trackingNumber?: string;
};

type ShipCommand = Readonly<{
  orderId: string;
  trackingNumber: string;
  actorId: string;
}>;

interface LegacyOrderRepository {
  findById(id: string): Promise<LegacyOrder | null>;
  save(order: LegacyOrder): Promise<void>;
}

interface ShippingAuthorization {
  assertCanShip(actorId: string, orderId: string): Promise<void>;
}

interface CarrierTrackingPolicy {
  assertTrackingSupported(
    destinationCountry: string,
    trackingNumber: string
  ): Promise<void>;
}

class LegacyShipOrderUseCase {
  constructor(
    private readonly orders: LegacyOrderRepository,
    private readonly authorization: ShippingAuthorization,
    private readonly carrier: CarrierTrackingPolicy
  ) {}

  async execute(command: ShipCommand): Promise<void> {
    const order = await this.orders.findById(command.orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    await this.authorization.assertCanShip(
      command.actorId, order.id
    );

    if (
      order.status !== "confirmed" ||
      !order.paymentCaptured
    ) {
      throw new Error("CANNOT_SHIP");
    }
    if (!command.trackingNumber.trim()) {
      throw new Error("INVALID_TRACKING");
    }

    await this.carrier.assertTrackingSupported(
      order.destinationCountry,
      command.trackingNumber
    );

    order.status = "shipped";
    order.trackingNumber = command.trackingNumber;
    await this.orders.save(order);
  }
}
~~~

Đây là mô hình **trước refactoring** và còn có đường cập nhật **order.status** công khai. Use case phải biết **cả quy tắc nội tại của Order** lẫn hạ tầng. Nếu một batch job muốn ship đơn, nó có thể tự gán field mà không đi qua điều kiện. Đây là trường hợp không nên Move nguyên **execute()** vào Order, bởi execute còn chứa **authorization**, **carrier** và **repository**.

### 7.2. Phân nhóm hành vi theo chủ sở hữu

| Phần của execute() | Nơi có trách nhiệm phù hợp | Lý do |
| --- | --- | --- |
| Tìm Order bằng ID | Repository/application service | I/O và cách lưu trữ |
| Kiểm tra quyền actor đối với Order | Application/authorization policy | Kết hợp danh tính, vai trò và ngữ cảnh bảo mật |
| Kiểm tra confirmed và captured | **Order** | Bất biến của chuyển trạng thái |
| Kiểm tra tracking không rỗng khi ship | **Order** | Yêu cầu tối thiểu của trạng thái shipped |
| Kiểm tra tracking theo hãng/quốc gia | Carrier adapter/policy | Phụ thuộc quy tắc ngoài Order |
| Ghi trạng thái shipped/tracking | **Order** | Chuyển trạng thái nội tại phải được kiểm soát |
| Lưu Order và giao dịch | Repository/application | Persistence và đồng thời |

Phân tích này cho thấy cần **chuyển một phần hành vi**, chứ không ép use case thành method lớn của Order.

### 7.3. Phác thảo ranh giới sau khi chuyển

~~~mermaid
flowchart TD
    Client["Lệnh ship"] --> UseCase["ShipOrderUseCase: điều phối"]
    UseCase --> Auth["Authorization policy"]
    UseCase --> Carrier["Carrier tracking policy"]
    UseCase --> Repo["OrderRepository"]
    UseCase --> Order["Order.ship(tracking)"]
    Order --> Invariant["Bất biến: confirmed, captured, tracking"]
    Repo --> Database["Database / version check"]
~~~

Sơ đồ biểu diễn **trách nhiệm**, không khẳng định các bước mạng và ghi database tự thuộc cùng một transaction. Với giao thức thật, cần thiết kế thời điểm xác nhận hãng, idempotency và khôi phục khi một bước lỗi.

## 8. Sau refactoring: Order sở hữu chuyển trạng thái

### 8.1. Domain Entity có hành vi mang ý nghĩa

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";

class Order {
  private phase: OrderStatus = "draft";
  private captured = false;
  private shipmentTracking?: string;

  private constructor(
    readonly id: string,
    readonly destinationCountry: string
  ) {}

  static create(id: string, destinationCountry: string): Order {
    if (!id.trim() || !destinationCountry.trim()) {
      throw new Error("INVALID_ORDER_IDENTITY");
    }
    return new Order(id, destinationCountry);
  }

  get status(): OrderStatus {
    return this.phase;
  }

  get paymentCaptured(): boolean {
    return this.captured;
  }

  get trackingNumber(): string | undefined {
    return this.shipmentTracking;
  }

  confirm(): void {
    if (this.phase !== "draft") throw new Error("NOT_DRAFT");
    this.phase = "confirmed";
  }

  recordPaymentCaptured(): void {
    if (this.phase !== "confirmed") {
      throw new Error("NOT_CONFIRMED");
    }
    this.captured = true;
  }

  canShip(): boolean {
    return this.phase === "confirmed" && this.captured;
  }

  ship(trackingNumber: string): void {
    if (!this.canShip()) throw new Error("CANNOT_SHIP");
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");

    this.shipmentTracking = trackingNumber;
    this.phase = "shipped";
  }
}
~~~

Điểm chính là **Order.ship() kiểm tra điều kiện trước khi gán state**. Caller bên ngoài không có setter chung để nhảy từ draft sang shipped. **canShip()** có thể giúp lớp điều phối tránh một lời gọi hãng vận chuyển không cần thiết, nhưng **ship() vẫn phải kiểm tra lại**; không được dựa vào việc mọi caller đã gọi canShip trước.

Mô hình này chỉ xét **trạng thái trong bộ nhớ**, chưa có snapshot/restore. Khi nạp entity từ database, repository phải khôi phục qua một cơ chế đảm bảo bất biến, thay vì dùng reflection hoặc setter công khai để đặt những tổ hợp không hợp lệ.

### 8.2. Use case giữ lại đúng phần tích hợp

~~~ts
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

class ShipOrderUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly authorization: ShippingAuthorization,
    private readonly carrier: CarrierTrackingPolicy
  ) {}

  async execute(command: ShipCommand): Promise<void> {
    const order = await this.orders.findById(command.orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    await this.authorization.assertCanShip(
      command.actorId, order.id
    );

    // Kiểm tra sớm để tránh I/O không cần thiết.
    if (!order.canShip()) throw new Error("CANNOT_SHIP");
    if (!command.trackingNumber.trim()) {
      throw new Error("INVALID_TRACKING");
    }

    await this.carrier.assertTrackingSupported(
      order.destinationCountry,
      command.trackingNumber
    );

    // Domain kiểm tra lại; đây mới là đường đổi trạng thái.
    order.ship(command.trackingNumber);
    await this.orders.save(order);
  }
}
~~~

Đoạn này **giữ nguyên nhiệm vụ điều phối** của use case; nó không còn tự sửa field nội tại. Điều kiện **tracking không rỗng** được kiểm tra sớm trước khi hỏi hãng và được Order kiểm tra lại. Hai lần kiểm tra có mục đích khác nhau: tránh I/O vô ích ở application và **giữ bất biến không thể bị bypass** ở domain. Nếu hệ thống cần tránh lặp chính sách, có thể thiết kế một API kiểm tra hoàn chỉnh trong Order rồi gọi lại khi chuyển trạng thái; nhưng phải tránh **hai bộ điều kiện khác nhau dần theo thời gian**.

### 8.3. Không nhầm bảo vệ bất biến với bảo vệ giao dịch

Giả sử hai request cùng nạp Order phiên bản 7 trước khi ship. Mỗi instance Order có thể kiểm tra nội bộ đúng, nhưng cả hai vẫn có thể **save()** bản snapshot cũ và gây **lost update**, hoặc tạo hai nhãn vận chuyển. Repository có thể cần **optimistic concurrency/version**, transaction hoặc idempotency. **Move Method giúp một instance giữ bất biến, không thay thế cơ chế cạnh tranh tại database**.

Nếu **carrier.assertTrackingSupported()** là truy vấn thuần, việc gọi trước save hợp lý cho ví dụ. Nếu nó thực sự **đăng ký nhãn, thu phí hoặc tạo shipment** ở hệ thống ngoài, phải thiết kế lại thứ tự, retry, saga/outbox hoặc bù trừ; đừng ngụ ý một lời gọi HTTP nằm trong transaction database.

## 9. Test để chứng minh trách nhiệm đã chuyển đúng

### 9.1. Unit test trực tiếp trên Order

~~~ts
import assert from "node:assert/strict";

const order = Order.create("ORD-A1B2C3", "VN");

assert.equal(order.status, "draft");
assert.equal(order.canShip(), false);
assert.throws(
  () => order.ship("TRACK-1"),
  /CANNOT_SHIP/
);

order.confirm();
assert.equal(order.canShip(), false);
assert.throws(
  () => order.ship("TRACK-1"),
  /CANNOT_SHIP/
);

order.recordPaymentCaptured();
assert.equal(order.canShip(), true);
assert.throws(
  () => order.ship("   "),
  /INVALID_TRACKING/
);
assert.equal(order.status, "confirmed");

order.ship("TRACK-1");
assert.equal(order.status, "shipped");
assert.equal(order.trackingNumber, "TRACK-1");
assert.throws(
  () => order.ship("TRACK-2"),
  /CANNOT_SHIP/
);
~~~

Những assertion này tập trung vào **bất biến và chuyển trạng thái của Order**, không phụ thuộc HTTP, repository hay hãng vận chuyển. Test cho thấy **ship() không đổi state khi ném lỗi**, và một caller mới không cần sao chép điều kiện confirmed/captured.

### 9.2. Test ranh giới use case

Trong integration test, cần xác minh:

- **Authorization bị từ chối:** không gọi hãng vận chuyển và không lưu Order.
- **Order không tồn tại:** trả lỗi theo hợp đồng, không tạo shipment.
- **Order chưa eligible:** không gọi adapter ngoài, không lưu trạng thái shipped.
- **Tracking không hợp lệ:** lỗi domain hoặc ứng dụng được diễn đạt đúng, không có state mới.
- **Carrier từ chối:** Order không bị lưu là shipped.
- **Repository save thất bại:** lỗi được xử lý, không tự tuyên bố giao hàng thành công.
- **Hai lời gọi cạnh tranh:** repository/version hoặc giao dịch xử lý theo chính sách.
- **Retry sau timeout:** không âm thầm phát hai shipment ngoài hệ thống.

Một test gọi thẳng **Order.ship()** xanh **chưa chứng minh** những điều kiện liên quan transaction, quyền và tính nhất quán phân tán. Mỗi tầng phải được kiểm chứng theo trách nhiệm.

### 9.3. Bảo toàn hành vi và xử lý lỗi cũ

Nếu code trước đây cho phép **recordPaymentCaptured()** lặp hoặc có loại thanh toán COD, việc refactor không tự cho phép cấm hay thay đổi. Những thay đổi đó cần test riêng và yêu cầu nghiệp vụ riêng. Trong ví dụ, các phiên bản được giản lược để giải thích **trách nhiệm**, không phải migration production hoàn chỉnh.

## 10. Chuyển một phần hành vi: Extract Function trước khi Move

Nhiều method thực tế chứa **hai hoặc ba loại trách nhiệm**. Chuyển nguyên method vào entity có thể phá kiến trúc. Một trình tự thường hữu ích:

1. **Tách đoạn logic thuần** hoặc đoạn kiểm tra bất biến thành hàm có tên.
2. **Viết test ở mức hiện tại** để giữ đầu vào, kết quả và thứ tự side effect.
3. **Chuyển phần tách ra đến chủ sở hữu phù hợp**.
4. **Giữ phần điều phối** ở lớp nguồn, thay nó bằng lời gọi có tên.
5. **Chỉ xóa đường cập nhật cũ** sau khi đã chuyển caller và bảo vệ tương thích.

Trong ShippingUseCase, phần kiểm tra:

~~~ts
// Phần thuộc quy tắc domain, trước khi chuyển:
function isEligibleForShipment(
  status: OrderStatus,
  paymentCaptured: boolean
): boolean {
  return status === "confirmed" && paymentCaptured;
}
~~~

có thể là bước trung gian trước khi đưa thành **Order.canShip()**; sau đó **Order.ship()** giữ cả kiểm tra lẫn chuyển trạng thái. Tuy vậy, nếu mới chuyển **isEligibleForShipment** mà vẫn để setter **order.status = "shipped"** công khai, caller khác vẫn có đường bypass. **Chuyển một predicate không đồng nghĩa đã đóng gói được bất biến**.

### 10.1. Phân biệt Extract Function và Move Function

**Extract Function** tách đoạn logic thành đơn vị có tên, có thể vẫn nằm trong cùng module. **Move Function** thay đổi nơi sở hữu hàm, imports và cách các caller truy cập. Hai việc nên được kiểm chứng từng bước nếu rủi ro cao: chỉ đổi cấu trúc nội bộ trước, test đạt, rồi chuyển trách nhiệm.

### 10.2. Đừng chuyển phần I/O đi kèm chỉ vì nó nằm cạnh đoạn kiểm tra

Trong một method giao hàng, lệnh **await carrier.validateTracking(...)** có thể nằm ngay dưới điều kiện **order.status**. Vị trí gần nhau trong file không chứng minh chúng cùng trách nhiệm. Domain chỉ nên giữ quy tắc và dữ liệu nó sở hữu; adapter giữ chi tiết nhà cung cấp, use case điều phối.

## 11. Nơi có dữ liệu không đồng nghĩa nơi có mọi trách nhiệm

Một cách hiểu máy móc của Feature Envy là: **“method đọc nhiều thuộc tính của X thì Move vào X.”** Điều này có thể sai vì **nơi chứa dữ liệu** và **nơi sở hữu quyết định** không luôn trùng nhau.

### 11.1. Định dạng hóa đơn thuộc presentation

~~~ts
type InvoiceViewData = Readonly<{
  invoiceNo: string;
  customerName: string;
  totalCents: number;
}>;

function renderInvoiceHeading(data: InvoiceViewData): string {
  return "Hóa đơn " + data.invoiceNo +
    " - " + data.customerName;
}
~~~

Hàm này đọc nhiều field của một Invoice view, nhưng nó phục vụ **định dạng hiển thị**. Chuyển vào domain Invoice có thể khiến domain phụ thuộc UI/localization. Nếu dùng HTML, còn cần escape dữ liệu chưa tin cậy; ví dụ ở đây chỉ tạo chuỗi văn bản, **không phải hàm dựng HTML an toàn**.

### 11.2. Chính sách thuế không tự thuộc Money

~~~ts
type TaxContext = Readonly<{
  country: string;
  category: string;
  taxableCents: number;
}>;

interface TaxPolicy {
  taxCents(context: TaxContext): number;
}
~~~

Mặc dù thuế dùng số tiền, **Money** chỉ có thể sở hữu cộng/trừ và bất biến đơn vị. Quy tắc thuế có thể thuộc **TaxPolicy** vì còn phụ thuộc quốc gia, loại hàng, thời điểm và pháp lý. Đưa nó vào Money chỉ vì đọc **cents** sẽ làm Money biết quá nhiều nghiệp vụ bên ngoài.

### 11.3. Quyết định liên quan nhiều aggregate

Một quy tắc “được nhận đơn mới khi khách không bị khóa, kho đủ hàng và giới hạn tín dụng cho phép” phụ thuộc nhiều đối tượng và có thể cần dữ liệu mới từ các nguồn khác nhau. Không thể mặc định đặt hết trong Customer hay Order chỉ vì một object có nhiều field hơn. **Domain service/policy** có thể sở hữu quyết định thuần; **application service** xử lý nạp dữ liệu, quyền và transaction.

### 11.4. Quy tắc của hệ thống ngoài

Một hãng vận chuyển quy định định dạng tracking riêng theo từng quốc gia. Điều kiện này không nhất thiết thuộc Order, vì có thể đổi khi adapter/nhà cung cấp đổi. Order có thể chỉ yêu cầu **tracking không rỗng**, còn **CarrierTrackingPolicy** kiểm tra hợp đồng với hãng.

## 12. Khi dữ liệu là DTO hoặc record, nên đặt hàm ở đâu?

Không phải mọi hệ thống dùng domain entity giàu hành vi. Dữ liệu trong TypeScript có thể là object bất biến và các hàm thuần:

~~~ts
type OrderState = Readonly<{
  status: "draft" | "confirmed" | "shipped";
  paymentCaptured: boolean;
}>;

function canShipOrder(state: OrderState): boolean {
  return state.status === "confirmed" &&
    state.paymentCaptured;
}
~~~

Trong một codebase dùng **functional core**, đặt **canShipOrder** ngay tại module **order-domain** có thể là **nơi phù hợp**, dù không tồn tại class Order. Nguyên tắc vẫn là **nguồn sở hữu tri thức và ranh giới phụ thuộc**, không bắt buộc phương thức phải là **this.canShip()**.

Ngược lại, nếu **OrderState** chỉ là **DTO nhận từ HTTP**, việc thêm hành vi miền vào class DTO có thể tạo nhầm lẫn giữa payload chưa tin cậy và trạng thái có quyền quyết định. Cần parse/validate, ánh xạ vào domain hoặc chuyển cho policy phù hợp trước khi cập nhật nguồn sự thật.

### 12.1. Data Class và DTO không có cùng kỳ vọng

- **DTO/response model:** có thể chỉ có field, vì trách nhiệm là truyền dữ liệu.
- **Persistence row:** phản ánh schema và dữ liệu được nạp/lưu, không phải toàn bộ hợp đồng miền.
- **Domain entity:** nếu có vòng đời và bất biến, nên có đường thay đổi trạng thái kiểm soát được.
- **Value object:** có thể rất ít method nhưng phải biểu diễn giá trị và bất biến rõ.

Vì vậy, **Move Method** vào entity không phải kỹ thuật để “chữa” mọi Data Class. Trước hết xác định **đối tượng nào đang có trách nhiệm nghiệp vụ**.

## 13. Cohesion và coupling: đo chất lượng ranh giới sau Move

**Cohesion** mô tả mức độ các phần của một module/class cùng phục vụ một trách nhiệm có nghĩa. **Coupling** mô tả mức phụ thuộc giữa các thành phần. Move Method thường được kỳ vọng **tăng cohesion** ở nơi sở hữu hành vi và **giảm coupling không cần thiết** giữa các caller với dữ liệu nội bộ.

### 13.1. Biểu hiện tích cực

Trước refactoring, ba caller đọc **status**, **paymentCaptured**, rồi tự quyết định chuyển trạng thái. Sau refactoring, cả ba gọi **order.ship()** qua một use case phù hợp. Chính sách nội tại ở một nơi, dữ liệu không cần bị mở toàn bộ, test có thể bao phủ đường chuyển trạng thái.

### 13.2. Biểu hiện tiêu cực

Giả sử nhóm chuyển **ShipOrderUseCase.execute()** nguyên vẹn vào Order. Class Order giờ import **OrderRepository**, **CarrierSdk**, **AuthClient**, **Logger** và xử lý retry. Khi SDK hãng vận chuyển đổi, domain Order phải sửa. Số file giảm nhưng coupling với hạ tầng **tăng**, tạo nguy cơ **Large Class** và làm test domain nặng hơn.

### 13.3. Bảng đánh giá

| Tín hiệu | Sau Move tốt | Sau Move đáng xem lại |
| --- | --- | --- |
| Lý do thay đổi | Một quy tắc thuộc rõ chủ sở hữu | Entity ôm cả UI, API và persistence |
| Dữ liệu nội bộ | Ít getter/setter bị lộ hơn | Phải công khai thêm nhiều field để method chạy |
| Hướng dependency | Domain không biết adapter ngoài | Domain import SDK/ORM/HTTP |
| Test | Quy tắc thuần test dễ hơn | Phải dựng network và database để test một phép tính |
| Caller | Gọi API hành vi có tên | Vẫn tự kiểm tra/gán state ở nhiều nơi |
| Phạm vi sửa | Một chính sách được sửa chủ yếu một chỗ | Sửa một policy làm đổi nhiều miền không liên quan |

Không có ngưỡng số học tuyệt đối cho cohesion hay coupling; các chỉ số hỗ trợ **đặt câu hỏi**, cần quan sát cả nghiệp vụ và lịch sử thay đổi.

## 14. Tên method và quyền truy cập sau khi chuyển

Một refactoring nên cải thiện **ngôn ngữ của API**:

~~~ts
// API quá chung, dễ bỏ qua quy tắc:
// order.setStatus("shipped");
// order.setPaymentCaptured(true);

// API theo ý định nghiệp vụ:
order.confirm();
order.recordPaymentCaptured();
order.ship("TRACK-1");
~~~

Tên **ship()** nói rõ việc cần làm và tạo một chỗ kiểm tra trước khi đổi trạng thái. Các field dùng để bảo vệ bất biến nên được kiểm soát quyền ghi, không chỉ chuyển method nhưng giữ setter công khai.

Tuy nhiên, **private của TypeScript** không thay thế kiểm soát dữ liệu lúc restore từ ORM/JSON và không tự giải quyết concurrency ở database. Nếu dùng **readonly** ở compile-time, object runtime vẫn cần được xử lý theo môi trường. Một kiểu snapshot trả ra từ entity phải tránh để caller giữ tham chiếu mutable tới state nội bộ.

### 14.1. Khi public API cũ đang có consumer

Nếu **CheckoutCalculator.subtotalCents(cart)** được client ngoài package sử dụng, xóa ngay để ép gọi **cart.subtotalCents()** có thể phá tương thích. Một lớp adapter tạm thời:

~~~ts
class LegacyCheckoutCalculator {
  subtotalCents(cart: Cart): number {
    return cart.subtotalCents();
  }
}
~~~

có thể giúp migration. Lớp này là **cầu tương thích có thời hạn**, không nên tiếp tục phát triển chính sách tính tiền riêng bên trong. Khi mọi consumer đã chuyển và có kế hoạch versioning/deprecation, mới cân nhắc loại bỏ.

### 14.2. Không thay đổi exception vô tình

Nếu method cũ trả false khi không đủ điều kiện, còn method mới ném **CANNOT_SHIP**, đó có thể là thay đổi hợp đồng. Có thể thiết kế **canShip()** cho truy vấn và **ship()** cho lệnh chuyển trạng thái, nhưng caller phải được chuyển theo đúng kỳ vọng. Đánh giá cả loại lỗi, thứ tự lỗi và side effect trước/sau.

## 15. Quy trình refactoring an toàn từng bước

### Bước 1. Chọn một hành vi đang khó bảo trì

Ví dụ: “Đổi điều kiện shipment đòi sửa ba nơi và có batch job bypass”; hoặc “CheckoutCalculator và OrderPreview đều tự tính subtotal từ Cart”. Mô tả **một hậu quả cụ thể** thay vì chỉ nói “method ở sai class”.

### Bước 2. Lập bản đồ dữ liệu, caller và nơi ra quyết định

Liệt kê method đọc những field nào; các field thuộc ai; có bao nhiêu nơi ghi; nơi nào có tác dụng phụ; code được gọi qua API, job, event hay DI. Xem cả các consumer ngoài package nếu là interface public.

### Bước 3. Viết nguyên tắc và bất biến bằng ngôn ngữ miền

Ví dụ “Order chỉ chuyển từ confirmed sang shipped khi đã captured” hoặc “Cart subtotal bằng tổng quantity × unitPriceCents của mọi dòng hợp lệ”. Nêu các ngoại lệ như COD, hoàn tiền, số lượng âm, tiền tệ hoặc giảm giá nếu nghiệp vụ có yêu cầu.

### Bước 4. Chốt hành vi hiện tại bằng test

Viết characterization test và test hợp đồng cho output, lỗi, side effect và thứ tự. Không vội “sửa luôn” business rule khi đang chuyển method, vì sau đó khó biết lỗi do đổi cấu trúc hay đổi chính sách.

### Bước 5. Xác định chuyển toàn bộ hay chuyển một phần

- **Chuyển nguyên method** khi nó thật sự thuộc một chủ sở hữu và không kéo dependency ngoài.
- **Extract Function rồi Move Function** khi source method trộn quyết định domain với I/O hoặc presentation.
- **Giữ nguyên method** nếu đó là domain service, adapter hoặc use case có trách nhiệm đúng.

### Bước 6. Thực hiện thay đổi nhỏ, kiểm thử sau mỗi bước

Đặt method mới vào nơi đích, chuyển một số caller, giữ adapter nếu cần tương thích. Đóng gói các đường cập nhật có thể bypass. Chạy unit test, type-check và integration/contract test liên quan.

### Bước 7. Kiểm tra hướng phụ thuộc và concurrency

Xem class đích có phải import hạ tầng không, có bị tràn trách nhiệm không, trạng thái restore có hợp lệ không và repository có phát hiện cập nhật chồng lấn không. Với event/queue cần quan tâm idempotency và sự kiện lặp.

### Bước 8. Dọn đường cũ sau khi xác minh

Loại bỏ method, getter/setter, import và nhánh tính trùng **chỉ khi** đã biết không còn consumer hoặc đã có kế hoạch tương thích. Không để hai nguồn quyết định cùng tồn tại lâu dài.

### Bước 9. Đánh giá bằng một thay đổi thật tiếp theo

Thử đổi chính sách hoặc thêm một caller. Người sửa có tìm được nơi quyết định nhanh hơn không? Số vị trí cần sửa và số test bị ảnh hưởng có hợp lý hơn không? Nếu không, xem lại phân chia trách nhiệm.

## 16. Những lựa chọn refactoring liên quan

| Kỹ thuật | Khi nào phù hợp | Lưu ý |
| --- | --- | --- |
| **Move Method / Move Function** | Một hành vi có chủ sở hữu rõ nhưng đang ở module/class khác | Kiểm tra API, dependency, test |
| **Extract Function** | Chỉ một đoạn logic trong method cần tách hoặc đặt tên | Không tách quá vụn làm luồng phân mảnh |
| **Encapsulate Field** | Caller có thể thay đổi state bypass bất biến | Cần xử lý ORM, serialization và dữ liệu cũ |
| **Extract Class** | Có một nhóm trách nhiệm cùng dữ liệu, chưa có chủ sở hữu riêng | Tránh tạo lớp chỉ chuyển tiếp |
| **Inline Class/Function** | Cấu trúc trung gian hết giá trị sau khi chuyển hành vi | Không phá facade/adapter public |
| **Introduce Parameter Object** | Nhiều tham số liên quan luôn đi cùng | Parameter Object không tự trở thành domain entity |
| **Replace Primitive with Object** | Primitive che đơn vị/quy tắc như Money, OrderId | Không bọc mọi string vô điều kiện |
| **Giữ Domain Service/Policy** | Quy tắc thật sự thuộc nhiều entity hoặc kiến thức miền riêng | Không ép vào entity chỉ vì đọc vài field |

Những kỹ thuật này là **phương tiện**, không phải checklist phải hoàn thành. Một refactoring thành công có thể chỉ gồm một **Move Method nhỏ với test tốt**.

## 17. Quan hệ với các code smell của học phần

| Code smell | Misplaced Behavior có thể tạo hoặc che giấu điều gì? | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Long Method** | Use case chứa cả bất biến domain lẫn I/O và nhiều nhánh | Có thể Extract phần quyết định rồi Move đến nơi sở hữu không? |
| **Large Class** | Một service gom mọi rule của nhiều entity, hoặc entity bị Move quá nhiều method | Có bao nhiêu lý do thay đổi độc lập đang bị gom vào một nơi? |
| **Duplicate Code** | Nhiều caller tự tính tổng, tự kiểm tra điều kiện ship | Đây là **cùng một tri thức** hay các quy tắc chỉ giống cú pháp? |
| **Feature Envy** | Method ở ngoài dùng sâu dữ liệu của entity để ra quyết định của entity | Quyết định thật sự thuộc về entity hay domain service/presentation? |
| **Shotgun Surgery** | Một bất biến đổi phải sửa controller, batch, handler và service | Có thể đặt một đường cập nhật được bảo vệ, không bypass không? |

Một smell có thể là **triệu chứng của smell khác**, nhưng không có quan hệ một chiều cố định. Ví dụ, đặt **tax policy** ở ngoài Money có thể là đúng, không phải Feature Envy; một **Long Method** trong compiler có thể là một thuật toán có trách nhiệm thống nhất. Luôn xem code, quyền sở hữu và yêu cầu thực.

### 17.1. Mối liên hệ với Data Class

Nếu Order chỉ có field và setter, các service phải tự gánh bất biến. Nhưng chuyển hành vi vào **OrderResponseDto** chỉ vì DTO chứa các field tương tự là sai: DTO truyền dữ liệu theo hợp đồng, không phải chủ sở hữu vòng đời Order.

### 17.2. Mối liên hệ với trừu tượng hóa quá sớm

Khi chưa chắc hành vi thuộc đâu, nhóm có thể tạo **UniversalBusinessService** và interface cho mọi tương lai. Điều này thường làm chủ sở hữu mờ hơn. Tìm một khái niệm và nhu cầu **đã tồn tại** trước khi tạo abstraction mới.

## 18. Đo lường và bằng chứng để xác nhận cải thiện

| Quan sát | Giá trị tham khảo | Giới hạn |
| --- | --- | --- |
| Số method ngoài đọc nhiều field của một entity | Ứng viên Feature Envy | Presentation và policy nhiều đối tượng cũng đọc dữ liệu |
| Số setter công khai và đường cập nhật state | Nguy cơ bypass bất biến | DTO/record có setter là chuyện thường |
| Số file phải sửa cho một chính sách | Có dấu hiệu Shotgun Surgery không? | Schema, test và consumer hợp lệ vẫn cần đổi |
| Các file thường cùng đổi trong PR | Hành vi/data có bị tách sai trách nhiệm không? | Một PR có thể bao gồm nhiều yêu cầu |
| Số dependency của class sau Move | Có tăng coupling tới hạ tầng không? | Không phải dependency nào cũng xấu |
| Số unit test cần mock DB/network để kiểm tra một rule | Có đặt rule ở use case/hạ tầng không? | Integration test toàn luồng vẫn cần |
| Lỗi state bất hợp lệ hoặc dữ liệu lệch | Có thiếu đường cập nhật được bảo vệ không? | Lỗi còn có thể do transaction và retry |
| Thời gian tìm đúng nơi sửa, review, rollback | Ranh giới có dễ bảo trì hơn không? | Phụ thuộc kinh nghiệm, dữ liệu và mức độ thay đổi |

### 18.1. Một thí nghiệm thay đổi nhỏ

Đưa cho người chưa quen module yêu cầu: **“Chặn ship khi chưa captured, nhưng vẫn cho API hiển thị trạng thái confirmed.”** So sánh hai phiên bản về:

1. Số nơi phải đọc để tìm nguồn quy tắc.
2. Số đường ghi có thể bỏ qua điều kiện.
3. Test nào xác nhận không đổi trạng thái khi lỗi.
4. Có phải sửa adapter ngoài, ORM hoặc giao diện không cần thiết không.
5. Thời gian review và số câu hỏi còn mơ hồ.

Kết quả chỉ là **bằng chứng tình huống**; không có chuẩn số học rằng “giảm hai file chắc chắn tốt”. Mục tiêu là **rõ trách nhiệm và giảm lỗi thay đổi**.

## 19. Những sai lầm khi chuyển phương thức

**“Method dùng nhiều dữ liệu của X thì luôn Move vào X.”** Không đúng. Formatter, serializer, báo cáo và service phối hợp có lý do thay đổi khác entity.

**“Đã có domain method thì bỏ hết logic ở application service.”** Sai. Application vẫn cần authorization, repository, giao dịch, I/O, retry và điều phối nhiều đối tượng.

**“Chỉ cần chuyển điều kiện canShip vào Order.”** Chưa đủ nếu caller vẫn có setter **setStatus("shipped")** để bỏ qua kiểm tra. Hành vi chuyển trạng thái cũng cần được kiểm soát.

**“Move Method luôn chỉ thay đổi cấu trúc.”** Không chắc nếu thay thời điểm validation, loại lỗi, thứ tự gọi hoặc public API. Muốn refactoring thuần, cần kiểm chứng hành vi quan sát được trước/sau.

**“Domain method bảo đảm an toàn mọi request đồng thời.”** Không. Mỗi instance có thể hợp lệ nhưng hai transaction vẫn ghi chồng lấn; cần concurrency control ở nguồn lưu.

**“Entity lớn là dấu hiệu đã đưa hành vi về đúng nơi.”** Không. Gộp mọi tax, UI, HTTP và payment vào Order có thể tạo Large Class.

**“Tạo một interface mới luôn giải quyết coupling.”** Không. Interface không có hợp đồng hoặc chủ sở hữu rõ chỉ tạo thêm tầng; hãy giữ những boundary có giá trị thực.

**“Đặt tên đẹp là đã sửa smell.”** Không. Đổi **CommonOrderManager** thành **OrderDomainCoordinator** nhưng vẫn cho mọi service tự sửa status không giải quyết được phân tán trách nhiệm.

## 20. Bài tập tình huống và gợi ý lời giải

### Bài 1. Tìm hành vi đặt sai chỗ

~~~ts
class Customer {
  constructor(
    readonly registeredAt: Date,
    readonly emailVerified: boolean
  ) {}
}

function eligibleForWelcomeBonus(customer: Customer): boolean {
  return customer.emailVerified;
}
~~~

**Câu hỏi:** Có nên Move **eligibleForWelcomeBonus** vào Customer?

**Gợi ý:** Chưa đủ thông tin. Nếu đây là bất biến quyền nhận quyền lợi theo vòng đời Customer và chỉ Customer quyết định, có thể đặt gần domain. Nếu đây là **chính sách marketing** thay đổi độc lập, thuộc **WelcomeBonusPolicy** dù đọc field Customer. Tên và số field chưa đủ để kết luận.

### Bài 2. Move phần nào của một use case?

Một **RefundUseCase** đọc **Payment.capturedAmount**, kiểm tra số hoàn không vượt số đã thu, gọi cổng thanh toán, ghi refund và phát sự kiện. Nhóm muốn chuyển cả **execute()** vào Payment.

**Gợi ý:** Cân nhắc đưa bất biến **số hoàn được phép** và chuyển trạng thái nội tại vào Payment hoặc policy chủ sở hữu, nhưng giữ **gateway, repository, transaction và event** ở tầng điều phối/adapter. Cần xác định hoàn nhiều lần, số dư còn có thể hoàn và cập nhật đồng thời, tránh phương thức Payment phải biết SDK.

### Bài 3. Khi nào không nên Move Method?

~~~ts
function renderOrderCard(order: Order): string {
  return "Order: " + order.id + " - " + order.status;
}
~~~

**Gợi ý:** Đây có thể là presentation: phụ thuộc ngôn ngữ, giao diện, template và chính sách hiển thị, không thuộc domain dù đọc hai field Order. Nếu output là HTML, cần escape dữ liệu không tin cậy; đưa HTML vào Order sẽ tạo coupling không cần thiết.

### Bài 4. Rule đang bị lặp

API, job nền và event consumer đều kiểm tra **order.status === "confirmed" && order.paymentCaptured** trước khi đặt **status = "shipped"**.

**Gợi ý:** Nếu đây là bất biến Order, cân nhắc **order.ship(tracking)** kiểm tra và chuyển trạng thái tại một nơi. Chuyển từng caller qua use case phù hợp; đóng setter bypass; viết test cho đường đi lỗi và bảo đảm persistence xử lý ghi đồng thời.

### Bài 5. Tính subtotal thuộc ai?

Cart có danh sách **CartLine** với quantity/price; CheckoutService và CartPreviewService đều tự duyệt các dòng để tính cùng một subtotal theo đúng cùng chính sách.

**Gợi ý:** Đây là ứng viên **Move Method** vào Cart hoặc value object của giỏ, sau khi xác nhận subtotal có cùng ý nghĩa. Test giá trị bình thường, giỏ rỗng, overflow, dữ liệu lỗi và mọi caller. Nếu một service tính **giá sau khuyến mãi**, không tự gộp vào subtotal.

### Bài 6. Có cần Domain Service?

Quy tắc ưu đãi cần biết lịch sử giao dịch của Customer, mùa khuyến mãi và một ngưỡng cấu hình do bộ phận marketing quản lý.

**Gợi ý:** Một **DiscountPolicy** hoặc domain service có đầu vào và hợp đồng rõ có thể là chủ sở hữu, thay vì nhét vào Customer hoặc Order. Application service nạp dữ liệu và chọn phiên bản policy theo yêu cầu. Nếu có I/O, tách việc nạp khỏi phép tính để test dễ hơn.

### Bài 7. Refactoring qua ranh giới API

Lớp **InvoiceCalculator** là API công khai được nhiều module sử dụng, hiện chỉ tính **invoice.total** từ các dòng Invoice. Nhóm muốn chuyển method sang Invoice rồi xóa ngay class cũ.

**Gợi ý:** Có thể hợp lý về trách nhiệm, nhưng xóa ngay làm hỏng consumer. Giữ adapter chuyển tiếp trong thời gian deprecation/migration, kiểm tra contract test và versioning, rồi xóa theo kế hoạch. Không để hai thuật toán tổng tiền khác nhau cùng tồn tại.

### Bài 8. Test xanh nhưng production vẫn lỗi

Unit test **order.ship()** đạt, nhưng khi hai worker cùng nạp một Order, một worker ghi shipped còn worker kia ghi confirmed từ bản cũ.

**Gợi ý:** Đây là vấn đề **optimistic concurrency/lost update** tại repository. Bảo vệ bất biến trong mỗi instance là cần nhưng chưa đủ. Thêm version/transaction và integration test cạnh tranh; khi xung đột phải nạp lại và đánh giá lại quy tắc, không ghi đè vô điều kiện.

## 21. Checklist quyết định chuyển hàm

Trước một đề xuất Move Method, hãy xác nhận:

1. **Hành vi đang làm gì** và kết quả nào được người dùng quan sát?
2. **Dữ liệu nào thực sự thuộc chủ sở hữu** của quyết định?
3. **Ai có quyền thay đổi quy tắc**, và hành vi thường đổi cùng thành phần nào?
4. Method có chứa **I/O, authorization, transaction, UI** hoặc chi tiết hạ tầng không?
5. Chuyển **nguyên method** có hợp lý hay chỉ nên tách một phần?
6. Sau khi chuyển, có còn **setter/đường bypass** hoặc bản sao chính sách không?
7. Các caller và **API công khai** có cần cầu tương thích hoặc versioning không?
8. Test có kiểm tra **đầu ra, lỗi, side effect và trạng thái sau lỗi** không?
9. Có rủi ro **concurrency, restore ORM hoặc message retry** ở nơi lưu trạng thái không?
10. Sau Move, hướng phụ thuộc và khả năng đọc hiểu **thực sự tốt hơn** hay chỉ ít dòng hơn ở một file?

Nếu không trả lời được ai sở hữu quy tắc, hãy kiểm tra ngữ cảnh nghiệp vụ trước; việc tùy tiện chuyển code có thể làm tình hình xấu hơn. Nếu đã có chủ sở hữu và test rõ, chọn thay đổi **nhỏ nhất** để giảm rủi ro và giữ sự độc lập của các trách nhiệm.

## 22. Tổng kết

**Misplaced Behavior không phải “phương thức ở xa dữ liệu” theo nghĩa cơ học; nó là sự lệch nhau giữa nơi đặt logic và nơi thực sự sở hữu trách nhiệm hoặc bất biến.** Một helper ngoài đọc nhiều field của Order có thể là dấu hiệu Feature Envy nếu nó tự ra quyết định thuộc vòng đời Order. Nhưng hàm định dạng HTML, chính sách thuế hoặc quy trình gọi nhiều dịch vụ vẫn có thể ở bên ngoài entity một cách hoàn toàn đúng đắn.

**Move Method/Move Function** phù hợp khi cả hành vi thuộc về một chủ sở hữu rõ; **Extract Function rồi Move** phù hợp khi một use case đang trộn logic miền với quyền truy cập, I/O và lưu trữ. Khi chuyển, hãy bảo vệ hành vi bằng test, kiểm tra compatibility và các đường cập nhật có thể bypass; không quên transaction, đồng thời và dữ liệu lịch sử.

Mục tiêu của refactoring là **mỗi quyết định có một nơi chịu trách nhiệm rõ ràng, đối tượng bảo vệ được bất biến của mình, các tầng không phụ thuộc sai hướng và người bảo trì biết sửa ở đâu khi yêu cầu thay đổi** — không phải chuyển mọi phương thức về class chứa nhiều field nhất.
