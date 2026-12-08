# Nhận diện chuỗi if-else hoặc switch trộn nhiều trách nhiệm

Một chuỗi `if-else` dài hoặc một `switch` có nhiều `case` **không tự động là code smell**. Rẽ nhánh là công cụ cơ bản để diễn đạt quyết định: ứng dụng có thể cần chọn chính sách, phân loại dữ liệu hoặc xử lý các trạng thái hợp lệ. Vấn đề bắt đầu khi **cùng một chuỗi điều kiện gánh nhiều trách nhiệm có lý do thay đổi độc lập**: tính phí, kiểm tra quyền, chọn đối tác giao hàng, ghi database, phát sự kiện và định dạng thông báo.

Khi đó, một yêu cầu thay đổi phí có thể đụng tới mã gửi thông báo; một lỗi tích hợp đối tác khiến lập trình viên phải đọc các quy tắc chiết khấu không liên quan. Nếu cùng discriminator còn xuất hiện trong nhiều method khác, hệ thống có thể đồng thời có **Repeated Switches**, **Long Method**, **Duplicate Code** hoặc **Shotgun Surgery**. Nhưng nếu vội biến mọi nhánh thành subclass, ta có thể tạo thêm phụ thuộc và abstraction khó hiểu hơn bản gốc.

Bài **“Nhận diện chuỗi if-else hoặc switch trộn nhiều trách nhiệm”** thuộc chương **Điều kiện lặp lại** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là học cách **phát hiện rủi ro trách nhiệm và khả năng bảo trì bằng ngữ cảnh, test và chỉ số**, rồi chọn kỹ thuật refactoring phù hợp với dữ liệu thực tế thay vì “xóa mọi `if`”.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt **độ phức tạp của một quyết định** với **nhiều quyết định không cùng trách nhiệm bị trộn vào một nhánh**.
- Nhận diện dấu hiệu của một `switch` vừa tính giá, vừa thao tác I/O, vừa cập nhật trạng thái và phát thông báo.
- Đọc **caller, yêu cầu thay đổi, side effect, test và lịch sử PR** để xác định các lý do thay đổi.
- Phân biệt **Repeated Switches** có hại với nhiều `switch` riêng có cùng discriminator nhưng phục vụ những hợp đồng khác nhau.
- Lựa chọn **Extract Function**, **Decompose Conditional**, **Separate Phase**, **Replace Conditional with Polymorphism**, **Strategy**, bảng tra cứu hoặc guard clause theo bằng chứng.
- Dùng **discriminated union** và exhaustiveness check trong TypeScript để bảo vệ các nhánh trạng thái.
- Refactor mà vẫn kiểm soát **thứ tự thao tác, transaction, idempotency, xử lý lỗi, compatibility và dữ liệu lịch sử**.
- Viết unit/integration/contract test đủ sức phát hiện thay đổi ngoài ý muốn trong quá trình tách nhánh.

## 2. Vấn đề không nằm ở từ khóa if hay switch

Xem ba đoạn mã:

~~~typescript
function shippingFeeVnd(mode: "PICKUP" | "STANDARD"): number {
  return mode === "PICKUP" ? 0 : 25_000;
}
~~~

~~~typescript
function classifyHttpStatus(status: number): string {
  if (status >= 500) return "SERVER_ERROR";
  if (status >= 400) return "CLIENT_ERROR";
  if (status >= 300) return "REDIRECT";
  return "OTHER";
}
~~~

~~~typescript
function describePaymentState(
  state: "PENDING" | "CAPTURED" | "FAILED"
): string {
  switch (state) {
    case "PENDING": return "Đang xử lý";
    case "CAPTURED": return "Đã thanh toán";
    case "FAILED": return "Thất bại";
  }
}
~~~

Các đoạn trên có điều kiện nhưng **mỗi đoạn phục vụ một trách nhiệm rõ**. Phần lớn input và kết quả có thể đọc được từ chữ ký. Không có dấu hiệu rằng sửa định dạng thông báo sẽ khiến chính sách phí vận chuyển thay đổi.

Ngược lại, một phương thức như sau đáng điều tra hơn:

~~~typescript
async function processOrder(order: OrderInput): Promise<void> {
  if (order.deliveryMode === "PICKUP") {
    // Kiểm tra địa điểm nhận
    // Tính phí
    // Giữ hàng
    // Tạo lịch nhận hàng
    // Lưu đơn
    // Gửi email nhận tại cửa hàng
  } else if (order.deliveryMode === "STANDARD") {
    // Kiểm tra địa chỉ
    // Tính phí
    // Giữ hàng
    // Tạo vận đơn tiêu chuẩn
    // Lưu đơn
    // Gửi email có thông tin giao hàng
  } else {
    // Kiểm tra thời hạn nhận EXPRESS
    // Tính phí
    // Giữ hàng
    // Tạo yêu cầu đối tác EXPRESS
    // Lưu đơn
    // Gửi tin nhắn EXPRESS
  }
}
~~~

**Một biến phân loại `deliveryMode` đang quyết định nhiều loại hành vi khác nhau**. Code nằm trong cùng nhánh không có nghĩa tất cả trách nhiệm là một. Cần xác định: điều kiện chọn **chính sách phí** có cùng chủ sở hữu và vòng đời với điều kiện chọn **đối tác giao**, **người được thông báo**, **cách lưu** hay không?

### 2.1. Hai phép đo dễ bị nhầm lẫn

| Tín hiệu | Nó cho biết | Nó **không** cho biết |
| --- | --- | --- |
| Nhiều nhánh `if` / `switch` | Có nhiều đường ra quyết định | Mọi nhánh đều là smell |
| Cyclomatic complexity cao | Có nhiều đường thực thi độc lập cần xem xét/test | Các nhánh thuộc nhiều trách nhiệm hay một thuật toán hợp lệ |
| Method dài | Có chi phí đọc và nhiều thao tác | Tất cả thao tác đều không liên quan |
| Nhiều lần kiểm tra cùng enum | Có nhiều vị trí diễn giải cùng kiểu phân loại | Các vị trí phải bị ép vào một class |
| Nhiều service đổi khi thêm mode mới | Có phạm vi thay đổi rộng | Đó chắc chắn là Shotgun Surgery; có thể do hợp đồng mới thực sự trải nhiều phần |

Vì vậy, bài toán chẩn đoán là: **trách nhiệm nào được quyết định ở đâu, do ai sở hữu, và thay đổi nào khiến chỗ đó phải sửa?**

## 3. Tình huống xuyên suốt: checkout với ba cách nhận hàng

Giả sử hệ thống bán hàng hỗ trợ:

- `PICKUP`: nhận trực tiếp tại cửa hàng; không thu phí giao trong ví dụ.
- `STANDARD`: giao tiêu chuẩn; phí 25.000 VND.
- `EXPRESS`: giao nhanh; phí 60.000 VND, có điều kiện địa bàn và giờ nhận đơn.

Các số tiền chỉ là **giá trị minh họa**, không phải bảng phí thực tế. Đơn hàng có tổng trước phí `subtotalVnd` đã được chuẩn hóa thành số nguyên VND. Use case phải tạo đơn, giữ tồn kho và phát thông tin để thực hiện giao hàng.

### 3.1. Một phiên bản ban đầu trộn mọi việc trong switch

~~~typescript
type DeliveryMode = "PICKUP" | "STANDARD" | "EXPRESS";

type CheckoutInput = Readonly<{
  orderId: string;
  customerId: string;
  deliveryMode: DeliveryMode;
  subtotalVnd: number;
  addressId: string | null;
  pickupStoreId: string | null;
}>;

type CheckoutReceipt = Readonly<{
  orderId: string;
  totalVnd: number;
  deliveryMode: DeliveryMode;
}>;

interface CheckoutDependencies {
  inventory: {
    reserve(orderId: string): Promise<void>;
  };
  pickup: {
    createPickup(orderId: string, storeId: string): Promise<void>;
  };
  shipping: {
    createShipment(
      orderId: string,
      addressId: string,
      priority: "NORMAL" | "FAST"
    ): Promise<void>;
  };
  orders: {
    save(receipt: CheckoutReceipt): Promise<void>;
  };
  notifications: {
    send(customerId: string, message: string): Promise<void>;
  };
}

async function checkoutBefore(
  input: CheckoutInput,
  deps: CheckoutDependencies
): Promise<CheckoutReceipt> {
  // Ví dụ cố ý trộn trách nhiệm và không có transaction đảm bảo.
  switch (input.deliveryMode) {
    case "PICKUP": {
      if (!input.pickupStoreId) {
        throw new Error("Pickup store required");
      }

      const receipt: CheckoutReceipt = {
        orderId: input.orderId,
        deliveryMode: "PICKUP",
        totalVnd: input.subtotalVnd
      };
      await deps.inventory.reserve(input.orderId);
      await deps.pickup.createPickup(
        input.orderId,
        input.pickupStoreId
      );
      await deps.orders.save(receipt);
      await deps.notifications.send(
        input.customerId,
        "Đơn đã sẵn sàng cho quy trình nhận tại cửa hàng"
      );
      return receipt;
    }

    case "STANDARD": {
      if (!input.addressId) {
        throw new Error("Delivery address required");
      }

      const receipt: CheckoutReceipt = {
        orderId: input.orderId,
        deliveryMode: "STANDARD",
        totalVnd: input.subtotalVnd + 25_000
      };
      await deps.inventory.reserve(input.orderId);
      await deps.shipping.createShipment(
        input.orderId,
        input.addressId,
        "NORMAL"
      );
      await deps.orders.save(receipt);
      await deps.notifications.send(
        input.customerId,
        "Đơn đang được chuẩn bị giao tiêu chuẩn"
      );
      return receipt;
    }

    case "EXPRESS": {
      if (!input.addressId) {
        throw new Error("Express delivery address required");
      }

      const receipt: CheckoutReceipt = {
        orderId: input.orderId,
        deliveryMode: "EXPRESS",
        totalVnd: input.subtotalVnd + 60_000
      };
      await deps.inventory.reserve(input.orderId);
      await deps.shipping.createShipment(
        input.orderId,
        input.addressId,
        "FAST"
      );
      await deps.orders.save(receipt);
      await deps.notifications.send(
        input.customerId,
        "Đơn đang được chuẩn bị giao nhanh"
      );
      return receipt;
    }
  }
}
~~~

Đoạn mã có thể chạy theo các interface giả định nhưng **không phải thiết kế thanh toán/đặt đơn production an toàn**. Các lệnh giữ kho, tạo vận đơn, lưu đơn và gửi thông báo gọi qua nhiều hệ thống nhưng không cùng transaction. Nếu `createShipment` thành công còn `orders.save` lỗi, có thể phát sinh vận đơn mồ côi. Lỗi này cần xem như một rủi ro riêng khi refactoring.

### 3.2. Những trách nhiệm đang bị chồng lên nhau

| Trách nhiệm | Trong mỗi nhánh `case` | Ai có thể yêu cầu thay đổi? |
| --- | --- | --- |
| Validation đầu vào | `addressId`, `pickupStoreId` | Product, chính sách vận hành |
| Tính phí | 0 / 25.000 / 60.000 VND | Pricing, khuyến mãi |
| Giữ hàng | `inventory.reserve` | Inventory, độ tin cậy giao dịch |
| Quyết định cách thực hiện | Pickup hay shipment; NORMAL/FAST | Fulfillment, vận chuyển |
| Ghi dữ liệu | `orders.save` | Persistence, contract schema |
| Gửi thông báo | Mẫu nội dung theo hình thức giao | Customer communication |
| Xử lý lỗi | Hiện bị phân tán/thiếu | Reliability, operations |

Vấn đề không chỉ là ba `case`. **Một thay đổi về giá**, **một thay đổi về đối tác vận chuyển** và **một thay đổi nội dung email** đều đòi sửa cùng phương thức `checkoutBefore`. Điều đó khiến review và test khó khoanh vùng.

### 3.3. Vị trí trách nhiệm hiện tại

~~~mermaid
flowchart TD
    I["CheckoutInput"] --> S{"switch deliveryMode"}
    S --> P["PICKUP<br/>validate + fee + reserve + pickup + save + notify"]
    S --> N["STANDARD<br/>validate + fee + reserve + ship + save + notify"]
    S --> X["EXPRESS<br/>validate + fee + reserve + ship + save + notify"]
    P --> O["Nhiều side effect bên ngoài"]
    N --> O
    X --> O
~~~

Bằng chứng mạnh hơn “hàm dài” là **các nhánh lặp cùng một chuỗi I/O và phải thay đổi vì nhiều chính sách khác nhau**.

## 4. Phân biệt “một quyết định phức tạp” và “nhiều quyết định trộn nhau”

Cùng nhìn vào `deliveryMode`, có thể đặt bốn câu hỏi:

1. **Phí giao là bao nhiêu?** Đây là quyết định pricing.
2. **Cần những thông tin nào để nhận hàng?** Đây là validation contract.
3. **Cần tạo hành động thực hiện nào?** Đây là fulfillment planning.
4. **Sau khi ghi nhận đơn, cần thông báo gì?** Đây là notification.

Cả bốn có thể dùng cùng `deliveryMode` nhưng **không nhất thiết phải sống trong cùng một branch block**. Ngược lại, một thuật toán tính phí có vài điều kiện giá trị đơn, nhóm thành viên và hình thức giao vẫn có thể là **một trách nhiệm** nếu nó chỉ trả về phí.

### 4.1. Câu hỏi “nếu quy tắc này đổi, điều gì phải đổi cùng?”

Ví dụ giả định:

| Ticket | Pricing | Validation | Fulfillment | Notification |
| --- | --- | --- | --- | --- |
| EXPRESS tăng phí từ 60.000 lên 65.000 VND | **Đổi** | Không | Không | Thường không |
| PICKUP cần mã cửa hàng hợp lệ | Không | **Đổi** | Có thể kiểm tra tích hợp | Không |
| Đối tác EXPRESS đổi mã dịch vụ từ FAST sang PRIORITY | Không | Không | **Đổi** | Không |
| Email giao tiêu chuẩn đổi nội dung | Không | Không | Không | **Đổi** |
| Thêm hình thức giao mới | Có thể | Có thể | Có thể | Có thể |

Khi một ticket về **một cột** khiến ta phải sửa code nằm lẫn với cả ba cột khác, đó là dấu hiệu **phụ thuộc về thay đổi**. Nhưng hàng cuối cùng cũng quan trọng: thêm delivery mode **thực sự** có thể đòi các hợp đồng liên quan được cập nhật. Việc có nhiều file thay đổi không tự chứng minh thiết kế sai.

### 4.2. Phân loại điều kiện theo nguyên nhân

- **Điều kiện bảo vệ (guard):** input có hợp lệ không, caller có quyền không?
- **Điều kiện chọn policy:** áp mức phí, thuế hay ưu đãi nào?
- **Điều kiện chuyển trạng thái:** đơn hiện tại được chuyển sang trạng thái nào?
- **Điều kiện điều phối:** gọi adapter/cổng tích hợp nào?
- **Điều kiện trình bày:** mô tả nhãn, email, UI ra sao?
- **Điều kiện kỹ thuật:** retry, timeout, cache, feature flag, version.

Khi một `switch` xử lý đủ các nhóm trên, rất nên điều tra khả năng **nhiều trách nhiệm bị chồng**. Khi nó chỉ chọn một policy rõ ràng, vẫn có thể là cấu trúc hợp lý.

## 5. “Repeated Conditionals” có nhiều dạng

### 5.1. Cùng một switch xuất hiện trong nhiều nơi

Ví dụ:

~~~typescript
function feeFor(mode: DeliveryMode): number {
  switch (mode) {
    case "PICKUP": return 0;
    case "STANDARD": return 25_000;
    case "EXPRESS": return 60_000;
  }
}

function isAddressRequired(mode: DeliveryMode): boolean {
  switch (mode) {
    case "PICKUP": return false;
    case "STANDARD": return true;
    case "EXPRESS": return true;
  }
}

function deliveryLabel(mode: DeliveryMode): string {
  switch (mode) {
    case "PICKUP": return "Nhận tại cửa hàng";
    case "STANDARD": return "Giao tiêu chuẩn";
    case "EXPRESS": return "Giao nhanh";
  }
}
~~~

Cùng enum xuất hiện ở ba nơi. Điều này **chưa chắc là smell**: phí, validation và nhãn có lý do thay đổi riêng. Đôi khi đây là biểu hiện rõ trách nhiệm **tốt hơn** một hàm chung xử lý mọi thứ.

Nếu một chính sách duy nhất bị sao chép ở ba module (chẳng hạn cùng một công thức phí), đó mới là ứng viên **Duplicate Code** đáng tập trung.

### 5.2. Điều kiện lặp trong cùng một hàm

~~~typescript
function calculateReceipt(
  mode: DeliveryMode,
  subtotalVnd: number
): string {
  const feeVnd = feeFor(mode);
  const totalVnd = subtotalVnd + feeVnd;

  const label = deliveryLabel(mode);
  return label + ": " + totalVnd + " VND";
}
~~~

Đây là một cách tách có lợi nếu `feeFor` và `deliveryLabel` có hợp đồng riêng. Nhưng nếu helper được đặt ở nhiều module và mọi thay đổi bắt người bảo trì đi qua nhiều tầng không cần thiết, cần xem lại cách tổ chức. **Số lần kiểm tra enum không phải chỉ số chất lượng duy nhất**.

### 5.3. Conditionals lồng nhau theo nhiều trục khác nhau

~~~typescript
if (order.deliveryMode === "EXPRESS") {
  if (order.paymentMethod === "COD") {
    if (order.region === "REMOTE") {
      // ...
    }
  }
}
~~~

Một nhánh có thể đang trộn **hình thức giao**, **phương thức thanh toán** và **khu vực**, dẫn tới tổ hợp điều kiện khó test và khó duy trì. Cần xác định các trục thay đổi độc lập hay có cùng một policy thực sự. Có thể nên xây **policy có đầu vào rõ**, không nhất thiết tạo subclass cho mỗi tổ hợp.

### 5.4. Conditionals theo phiên bản và lịch sử

~~~typescript
if (order.pricingVersion === "v1") {
  // Quy tắc lịch sử.
} else {
  // Quy tắc hiện tại.
}
~~~

Một nhánh version chưa chắc dư thừa. Đơn đã chốt hoặc dữ liệu sự kiện cũ có thể cần cách đọc theo **phiên bản hiệu lực**. Đừng xóa `v1` chỉ để giảm số switch nếu replay, hoàn tiền hoặc đối soát vẫn phụ thuộc vào nó.

## 6. Bản đồ trách nhiệm trước khi refactor

Hãy đánh dấu mỗi đoạn trong `checkoutBefore` theo chức năng:

~~~mermaid
flowchart LR
    A["Input đã được xác thực"] --> B["Delivery pricing<br/>pure quote"]
    A --> C["Delivery requirements<br/>validation"]
    A --> D["Fulfillment planning<br/>tạo intent"]
    B --> E["Checkout orchestration"]
    C --> E
    D --> E
    E --> F["Atomic order state + outbox"]
    F --> G["Fulfillment worker"]
    F --> H["Notification worker"]
~~~

Đây là **kiến trúc ứng viên**, không phải yêu cầu mọi sản phẩm phải có worker hay outbox. Sơ đồ nhấn mạnh:

- **Quyết định** có thể được tính/kiểm tra mà không lập tức thực hiện I/O.
- **Điều phối** xác định thứ tự hợp lệ và ranh giới commit.
- **Side effect bên ngoài** cần chiến lược xử lý lỗi và idempotency.
- Các thành phần **không** được nhận tất cả dependency chỉ vì cùng dùng `deliveryMode`.

### 6.1. Tại sao tách “quyết định” khỏi “thực thi” hữu ích?

Nếu tính phí cần kiểm tra ở cả preview và checkout, một hàm thuần `quoteDelivery` có thể tái sử dụng. Nhưng không nên gọi `createShipment` chỉ để khách xem giá.

Nếu chọn đối tác vận chuyển phải thay đổi theo khu vực, một fulfillment planner có thể trả về **kế hoạch** mà orchestration thực thi hoặc ghi nhận. Điều này giúp test quyết định mà không dùng network, đồng thời tránh UI preview tạo vận đơn.

### 6.2. Khi không cần tách quá nhiều lớp

Với một ứng dụng nhỏ, các hàm `validateDeliveryInput`, `calculateDeliveryFee` và `planFulfillment` trong **một module** là đủ. Không nhất thiết tạo microservice pricing, fulfillment và notification. Mục tiêu là **ranh giới trách nhiệm**, không phải tối đa số file hoặc lớp.

## 7. Refactoring mức nhỏ: Extract Function và guard clause

Nếu các nhánh chứa một đoạn validation lặp, có thể bắt đầu bằng **Extract Function**:

~~~typescript
function validateDeliveryInput(input: CheckoutInput): void {
  if (!Number.isSafeInteger(input.subtotalVnd) ||
      input.subtotalVnd < 0) {
    throw new Error("Invalid subtotal");
  }

  if (input.deliveryMode === "PICKUP") {
    if (!input.pickupStoreId) {
      throw new Error("Pickup store required");
    }
    return;
  }

  if (!input.addressId) {
    throw new Error("Delivery address required");
  }
}
~~~

`validateDeliveryInput` chỉ kiểm tra các điều kiện của ví dụ. Trong hệ thống thật, kiểm tra quyền của customer, tồn tại địa chỉ/store và phạm vi dịch vụ có thể yêu cầu adapter/domain service; không nên đưa toàn bộ I/O vào một hàm validation thuần nếu điều đó làm lu mờ hợp đồng.

### 7.1. Guard clause giúp giảm nesting, không xóa vấn đề trách nhiệm

~~~typescript
function validateSubtotal(subtotalVnd: number): void {
  if (!Number.isSafeInteger(subtotalVnd)) {
    throw new Error("Subtotal must be an integer");
  }
  if (subtotalVnd < 0) {
    throw new Error("Subtotal cannot be negative");
  }
}
~~~

Đổi một `if-else` sâu thành guard clauses có thể giúp đọc dễ hơn, nhưng nếu phương thức vẫn giữ cả giá, shipment, persistence và email, **Long Method và trách nhiệm trộn vẫn còn**. Đây có thể là bước chuẩn bị tốt, không phải giải pháp cuối cùng.

### 7.2. Không chuyển logic sang helper vô nghĩa

Tên như `handleCase1` hoặc `doProcessing` chỉ giấu khối code ở file khác. Nên chọn tên có ý nghĩa nghiệp vụ và contract rõ: `calculateDeliveryFeeVnd`, `validateFulfillmentFacts`, `planFulfillment` hoặc `scheduleNotification`.

## 8. Tách phần tính phí thành quyết định thuần

Một hàm phí có thể sử dụng `switch` nhưng chỉ chịu **một trách nhiệm**:

~~~typescript
function calculateDeliveryFeeVnd(mode: DeliveryMode): number {
  switch (mode) {
    case "PICKUP":
      return 0;
    case "STANDARD":
      return 25_000;
    case "EXPRESS":
      return 60_000;
  }
}
~~~

Đây là ví dụ hợp lý để **giữ switch**. Không cần tạo ba subclass nếu mỗi case chỉ là một con số và chưa có bằng chứng các chính sách phí có vòng đời độc lập phức tạp.

### 8.1. Bảng tra cứu khi dữ liệu thực sự là dữ liệu

~~~typescript
const baseFeeVndByMode: Readonly<Record<DeliveryMode, number>> = {
  PICKUP: 0,
  STANDARD: 25_000,
  EXPRESS: 60_000
};

function calculateBaseFeeVnd(mode: DeliveryMode): number {
  return baseFeeVndByMode[mode];
}
~~~

Bảng có ích cho mapping cố định. Tuy nhiên:

- Nếu mức phí phụ thuộc tenant, thời điểm, khu vực hoặc khuyến mãi, bảng constant đơn giản không đủ.
- `Readonly<Record<...>>` hỗ trợ kiểm tra kiểu; không tự đóng băng runtime.
- Nếu dữ liệu được đọc từ JSON hoặc đối tác, một string lạ vẫn có thể đi vào runtime. Phải validate input ở ranh giới.
- Không nhét mọi logic gửi email/ship vào những field callback của một “bảng khổng lồ” chỉ để tránh chữ `switch`.

### 8.2. Kiểm tra số học và tiền tệ

Đơn giản hóa ví dụ không có nghĩa bỏ qua kiểu tiền. `subtotalVnd + deliveryFeeVnd` có thể gây tràn vùng số nguyên an toàn nếu đầu vào quá lớn. Trong production, có thể cần `Money` với currency/đơn vị nhỏ nhất và quy tắc rounding rõ. Thêm Value Object khi rủi ro đáng kể; không trộn thay đổi chính sách tiền trong cùng PR refactor nhánh nếu chưa được yêu cầu.

## 9. Tách lựa chọn fulfillment thành một quyết định riêng

Fulfillment có thể được biểu diễn bằng một **discriminated union** mang đúng dữ liệu cần cho từng phương án.

~~~typescript
type FulfillmentPlan =
  | Readonly<{
      kind: "STORE_PICKUP";
      orderId: string;
      pickupStoreId: string;
    }>
  | Readonly<{
      kind: "SHIP";
      orderId: string;
      addressId: string;
      priority: "NORMAL" | "FAST";
    }>;

function planFulfillment(input: CheckoutInput): FulfillmentPlan {
  switch (input.deliveryMode) {
    case "PICKUP": {
      if (!input.pickupStoreId) {
        throw new Error("Pickup store required");
      }
      return {
        kind: "STORE_PICKUP",
        orderId: input.orderId,
        pickupStoreId: input.pickupStoreId
      };
    }

    case "STANDARD": {
      if (!input.addressId) {
        throw new Error("Delivery address required");
      }
      return {
        kind: "SHIP",
        orderId: input.orderId,
        addressId: input.addressId,
        priority: "NORMAL"
      };
    }

    case "EXPRESS": {
      if (!input.addressId) {
        throw new Error("Delivery address required");
      }
      return {
        kind: "SHIP",
        orderId: input.orderId,
        addressId: input.addressId,
        priority: "FAST"
      };
    }
  }
}
~~~

Ở đây, `planFulfillment` **không gọi vận chuyển, không lưu đơn và không gửi email**. Nó chỉ chuyển một lựa chọn của khách thành kế hoạch có ý nghĩa.

Nếu thêm mode `SAME_DAY`, nhóm cần quyết định kế hoạch tương ứng. Đó là thay đổi thực sự thuộc **fulfillment planning**. Không có lý do logic pricing hay notification phải được nhét vào hàm này.

### 9.1. Một switch ở planner vẫn hoàn toàn hợp lý

Ta vẫn dùng `switch` trong `planFulfillment`. Nếu tiêu chí là “không còn chữ switch”, bài refactoring sẽ thất bại theo tiêu chí ấy; nhưng thực tế **trách nhiệm đã rõ hơn và side effect đã được tách**. Đây là cải thiện có thể kiểm chứng.

### 9.2. Khi cần kiểm tra khả năng giao nhanh

Nếu EXPRESS còn phụ thuộc vùng được phục vụ và giờ nhận đơn, planner có thể cần một `DeliveryEligibilityPolicy` hoặc snapshot khả năng phục vụ được truyền từ ứng dụng. Không để một hàm thuần bí mật gọi API đối tác mà không thể hiện dependency.

Một policy phức tạp có thể dùng bảng quyết định, chiến lược hoặc domain service. Không nên nhét thêm các trường tùy chọn vào mọi plan chỉ để ép tất cả mode cùng một shape.

## 10. Kiểu phân biệt và exhaustiveness trong TypeScript

Một rủi ro khi mở rộng enum/discriminated union là quên xử lý trường hợp mới. Với kiểu union khép kín, TypeScript có thể giúp phát hiện khi biên dịch.

~~~typescript
type PaymentStatus = "PENDING" | "CAPTURED" | "FAILED";

function assertNever(value: never): never {
  throw new Error("Unexpected case: " + String(value));
}

function describePaymentStatus(status: PaymentStatus): string {
  switch (status) {
    case "PENDING": return "Đang xử lý";
    case "CAPTURED": return "Đã thu tiền";
    case "FAILED": return "Thất bại";
    default: return assertNever(status);
  }
}
~~~

Khi thêm một literal mới vào `PaymentStatus` mà không bổ sung case, compiler có thể báo lỗi ở `assertNever(status)`. Điều này đặc biệt hữu ích với các nhánh khép kín.

Tuy nhiên, JSON từ API, queue hoặc database có thể chứa string không hợp lệ ở **runtime**, bất kể khai báo TypeScript. Cần kiểm tra ở ranh giới trước khi ép dữ liệu thô thành `PaymentStatus`. `assertNever` là cơ chế bảo vệ trong **code được typecheck**, không thay thế input validation.

### 10.1. Không lạm dụng default “im lặng”

~~~typescript
function badFeeFor(mode: string): number {
  switch (mode) {
    case "PICKUP": return 0;
    case "STANDARD": return 25_000;
    default: return 60_000;
  }
}
~~~

Nếu có mode mới hoặc input sai, `default` âm thầm áp phí EXPRESS. Điều này có thể tạo lỗi kinh doanh. Chọn cách xử lý fallback **theo hợp đồng**, và nếu mode không hợp lệ cần từ chối, hãy từ chối rõ ràng thay vì gán một giá trị “tiện”.

## 11. Tách điều phối khỏi quyết định và side effect

Một cách tổ chức sau refactoring: ứng dụng tính kế hoạch, rồi ghi nhận một ý định thực hiện. Ví dụ bên dưới sử dụng **port** cho ranh giới ghi, không tự giả định mọi hệ thống có transaction cùng cơ sở dữ liệu.

~~~typescript
type CheckoutPlan = Readonly<{
  receipt: CheckoutReceipt;
  fulfillment: FulfillmentPlan;
  notificationKind: "PICKUP" | "STANDARD" | "EXPRESS";
}>;

function planCheckout(input: CheckoutInput): CheckoutPlan {
  validateDeliveryInput(input);

  const deliveryFeeVnd =
    calculateDeliveryFeeVnd(input.deliveryMode);

  const receipt: CheckoutReceipt = {
    orderId: input.orderId,
    deliveryMode: input.deliveryMode,
    totalVnd: input.subtotalVnd + deliveryFeeVnd
  };

  return {
    receipt,
    fulfillment: planFulfillment(input),
    notificationKind: input.deliveryMode
  };
}
~~~

`planCheckout` chỉ lập kế hoạch. Tuy nó dùng cả pricing và fulfillment, chức năng của nó là **kết hợp những kết quả thuần cho một request**, không phát side effect. Đây là mức điều phối có thể chấp nhận nếu nó còn ngắn, rõ nghĩa và không mang chính sách riêng bị trộn.

Một port ghi:

~~~typescript
interface CheckoutCommitPort {
  commitCheckoutPlan(plan: CheckoutPlan): Promise<void>;
}

class CheckoutUseCase {
  constructor(private readonly commits: CheckoutCommitPort) {}

  async execute(input: CheckoutInput): Promise<CheckoutReceipt> {
    const plan = planCheckout(input);
    await this.commits.commitCheckoutPlan(plan);
    return plan.receipt;
  }
}
~~~

### 11.1. Điều mà port ghi phải thực sự bảo đảm

Tên `commitCheckoutPlan` **không tự tạo transaction**. Adapter triển khai cần quy định:

- Kiểm tra trạng thái đơn và quyền thực thi phù hợp.
- Giữ tồn kho theo cơ chế nhất quán mà sản phẩm đòi hỏi.
- Lưu snapshot phí/chính sách và ý định fulfillment.
- Tránh ghi hai đơn hoặc tạo hai lần side effect do retry.
- Nếu có event, xử lý nhất quán giữa trạng thái DB và outbox.
- Đảm bảo lỗi không để trạng thái trung gian không thể phục hồi.

Nếu inventory, shipping và payment thuộc các hệ thống riêng, một transaction database đơn lẻ không bao trùm tất cả. Có thể cần **saga, outbox, idempotency hoặc bù trừ**. Bài học ở đây là tách **quyết định branch** khỏi **thực thi với độ tin cậy**, chứ không hứa giải quyết giao dịch phân tán bằng cách trích hàm.

### 11.2. Quy trình sau refactoring

~~~mermaid
flowchart TD
    I["CheckoutInput"] --> V["Kiểm tra input"]
    V --> PR["DeliveryPricing<br/>feeVnd"]
    V --> FP["FulfillmentPlanner<br/>plan"]
    PR --> CP["CheckoutPlan"]
    FP --> CP
    CP --> UC["CheckoutUseCase"]
    UC --> CO["CommitPort<br/>state + intent/outbox"]
    CO --> W["Workers/adapters<br/>thực hiện & retry"]
    W --> N["Thông báo"]
~~~

Mẫu này phù hợp khi nhiệm vụ cần side effect tin cậy. Với ứng dụng nhỏ không có queue, vẫn cần phân biệt phần quyết định và phần thực thi nhưng **không nhất thiết** triển khai outbox/worker.

## 12. Notification có thể dùng cùng discriminator nhưng không cùng trách nhiệm

Một mapper thông báo:

~~~typescript
function notificationTemplateFor(
  mode: DeliveryMode
): "PICKUP_READY" | "STANDARD_PREPARING" | "EXPRESS_PREPARING" {
  switch (mode) {
    case "PICKUP": return "PICKUP_READY";
    case "STANDARD": return "STANDARD_PREPARING";
    case "EXPRESS": return "EXPRESS_PREPARING";
  }
}
~~~

Đây là một điều kiện riêng phục vụ **notification**. Nếu nội dung email thay đổi, ta không cần sửa `calculateDeliveryFeeVnd`. Nếu phí EXPRESS đổi, không cần đụng tới template.

Việc xuất hiện hai `switch` theo `mode` trong **hai policy khác nhau** có thể là **tách trách nhiệm đúng**. Không nên “gom lại một class DeliveryEverythingStrategy” chỉ để chỉ còn một switch.

### 12.1. Khi trùng lặp thật sự

Nếu có ba nơi tính cùng `deliveryFeeVnd` bằng cùng công thức và cùng version, việc sửa phí EXPRESS phải cập nhật cả ba. Đó là **cùng tri thức bị nhân bản**. Trích một policy phí hoặc chia sẻ contract giữa các luồng có thể giảm rủi ro.

### 12.2. Khi cùng cú pháp nhưng khác nghĩa

Báo giá đơn mới và hoàn phí cho đơn lịch sử có thể đều kiểm tra `deliveryMode` nhưng dùng **phiên bản chính sách khác nhau**. Gộp chúng vào hàm hiện tại duy nhất có thể làm sai tiền đã chốt. Phải xét version, snapshot và thời điểm hiệu lực.

## 13. Khi nào dùng Strategy hoặc Replace Conditional with Polymorphism?

Nếu mỗi hình thức giao có **một nhóm hành vi đồng nhất** và thường xuyên có biến thể thực sự khác nhau, `switch` có thể bắt đầu phình to. Khi đó **Strategy** hoặc **Replace Conditional with Polymorphism** là ứng viên.

Ví dụ một contract **chỉ cho pricing**, không ôm luôn notification và storage:

~~~typescript
interface DeliveryFeePolicy {
  readonly mode: DeliveryMode;
  feeVnd(subtotalVnd: number): number;
}

class PickupFeePolicy implements DeliveryFeePolicy {
  readonly mode = "PICKUP" as const;

  feeVnd(_subtotalVnd: number): number {
    return 0;
  }
}

class StandardFeePolicy implements DeliveryFeePolicy {
  readonly mode = "STANDARD" as const;

  feeVnd(_subtotalVnd: number): number {
    return 25_000;
  }
}

class ExpressFeePolicy implements DeliveryFeePolicy {
  readonly mode = "EXPRESS" as const;

  feeVnd(subtotalVnd: number): number {
    // Chính sách minh họa: mức cố định trong ví dụ.
    void subtotalVnd;
    return 60_000;
  }
}

class DeliveryFeeRegistry {
  constructor(
    private readonly policies:
      ReadonlyMap<DeliveryMode, DeliveryFeePolicy>
  ) {}

  feeVnd(mode: DeliveryMode, subtotalVnd: number): number {
    const policy = this.policies.get(mode);
    if (!policy) {
      throw new Error("Unsupported delivery mode");
    }
    return policy.feeVnd(subtotalVnd);
  }
}
~~~

Mẫu này có thể hợp lý khi mỗi policy có nhiều quy tắc, nguồn cấu hình hoặc vòng đời riêng. Với ví dụ chỉ trả 0/25.000/60.000 VND, **ba class + registry phức tạp hơn một `switch` hoặc bảng tra cứu**. Đây là điểm quan trọng: **pattern chỉ đáng dùng khi chứng minh được giá trị**.

### 13.1. Dấu hiệu nghiêng về Strategy

- Nhiều biến thể của **cùng một trách nhiệm** có thuật toán khác đáng kể.
- Mỗi biến thể có test và dependency riêng.
- Việc thêm biến thể mới không nên sửa một khối `if-else` lớn vốn chứa logic chi tiết của các biến thể khác.
- Ứng dụng cần chọn implementation theo cấu hình hoặc dependency injection.
- Một interface ổn định có thể mô tả đúng bất biến đầu vào/đầu ra.

### 13.2. Dấu hiệu chưa nên dùng Strategy

- Chỉ ba hằng số hoặc mapping đơn giản.
- Nhánh ít đổi, rõ và kiểm thử dễ.
- Các điều kiện **khác trách nhiệm**: ghép vào một strategy tổng quát chỉ làm tăng coupling.
- “Thêm mode mới” là sự kiện hiếm, trong khi mỗi lần sửa policy đòi thay cả registry và nhiều class.
- Vẫn phải thêm một nhánh ở integration boundary, nhưng pattern khiến nhóm tưởng đã xóa hết rủi ro.

### 13.3. Không tạo Strategy khổng lồ

Một interface như sau đáng nghi:

~~~typescript
interface EverythingDeliveryStrategy {
  calculateFee(): number;
  validateAddress(): Promise<void>;
  reserveInventory(): Promise<void>;
  chargePayment(): Promise<void>;
  createShipment(): Promise<void>;
  saveOrder(): Promise<void>;
  sendNotification(): Promise<void>;
}
~~~

Interface chứa **pricing, validation, inventory, payment, fulfillment, persistence, communication**. Nó có thể chỉ chuyển `switch` lớn sang **ba class lớn** với nhiều lý do thay đổi. Nếu các responsibility khác nhau, hãy phân tách hợp đồng theo đúng ranh giới.

## 14. Bảng quyết định (Decision Table) cho nhiều trục điều kiện

Nếu quy tắc phụ thuộc nhiều biến (member tier, delivery mode, subtotal, vùng giao), một `if` lồng nhiều cấp khó nhìn được toàn bộ tổ hợp.

Ví dụ giả định: miễn phí giao `STANDARD` cho `GOLD` khi tổng đạt ngưỡng; `PICKUP` luôn miễn phí; `EXPRESS` luôn thu phí.

| Delivery mode | Member tier | Subtotal sau giảm | Phí trong ví dụ |
| --- | --- | --- | --- |
| `PICKUP` | Bất kỳ | Bất kỳ | 0 |
| `STANDARD` | `GOLD` | Từ 500.000 VND | 0 |
| `STANDARD` | Khác | Bất kỳ | 25.000 |
| `STANDARD` | `GOLD` | Dưới 500.000 VND | 25.000 |
| `EXPRESS` | Bất kỳ | Bất kỳ | 60.000 |

Bảng giúp kiểm tra **các trường hợp loại trừ, ưu tiên và vùng còn thiếu**, nhất là khi logic có các nhóm điều kiện lặp lại.

Một hàm rõ trách nhiệm:

~~~typescript
type MemberTier = "REGULAR" | "GOLD";

type DeliveryPriceFacts = Readonly<{
  mode: DeliveryMode;
  tier: MemberTier;
  afterDiscountVnd: number;
}>;

function quoteDeliveryFeeVnd(facts: DeliveryPriceFacts): number {
  if (facts.mode === "PICKUP") {
    return 0;
  }
  if (facts.mode === "EXPRESS") {
    return 60_000;
  }

  const eligibleForFreeStandard =
    facts.tier === "GOLD" &&
    facts.afterDiscountVnd >= 500_000;

  return eligibleForFreeStandard ? 0 : 25_000;
}
~~~

Ở đây có `if` và toán tử ba ngôi, nhưng mọi nhánh trả lời **một câu hỏi: phí giao là bao nhiêu?** Đó có thể là thiết kế tốt hơn một hệ thống strategy phức tạp.

### 14.1. Tránh table-driven abstraction không biểu diễn được quy tắc

Nếu chính sách phụ thuộc nguồn tỷ giá, điều kiện pháp lý theo vùng hoặc khoảng thời gian hiệu lực, một mảng các object có field `predicate` và `action` có thể chỉ giấu logic khó hiểu. Chỉ dùng bảng dữ liệu khi nó diễn đạt quy tắc rõ hơn, có thứ tự ưu tiên xác định và có test đủ các trường hợp.

## 15. Chẩn đoán điều kiện lặp trong nhiều lớp

Giả sử các file/method sau đều có `switch (order.deliveryMode)`:

| Thành phần | Quyết định | Cùng trách nhiệm với pricing? |
| --- | --- | --- |
| `DeliveryFeePolicy` | Phí và khuyến mãi giao | Chính nó |
| `FulfillmentPlanner` | Pickup hay giao hàng | **Không** |
| `NotificationPresenter` | Mẫu thông báo | **Không** |
| `CheckoutController` | Validation DTO | Có thể khác boundary |
| `OrderHistoryReport` | Nhãn và snapshot giao dịch cũ | **Không**; có thể phụ thuộc version |
| `CheckoutService` | Tính phí lần nữa bằng công thức riêng | **Có thể trùng tri thức** |

Không nên dùng một câu trả lời chung cho cả bảng. Kỹ thuật clone detection có thể phát hiện những chuỗi giống nhau nhưng không biết **cùng một luật hay nhiều trách nhiệm**.

### 15.1. Chọn bằng chứng phù hợp

- **Caller:** hàm được gọi khi preview, checkout, hủy đơn hay xuất báo cáo?
- **Input:** có cùng dữ liệu và ý nghĩa không? Một nơi dùng tổng trước giảm, nơi khác dùng tổng sau giảm?
- **Output:** là phí, kế hoạch vận đơn, label hay sự kiện?
- **Side effect:** có lưu, gửi tin, giữ kho hoặc thanh toán không?
- **Thời điểm hiệu lực:** chính sách hiện tại hay lịch sử?
- **Lý do thay đổi:** ticket sửa phần nào, ai là owner?
- **Contract:** có consumer bên ngoài không, có versioning không?
- **Test:** khi đổi một luật, những assertion nào phải đổi cùng?

**Kết luận tốt** cần chỉ ra điều kiện nào đang trộn **hai hoặc nhiều lý do thay đổi**, thay vì chỉ mô tả “nhiều switch”.

## 16. Lịch sử thay đổi và change coupling

Dùng Git/ticket như **tín hiệu hỗ trợ**:

| PR/ticket minh họa | Thành phần thực sự đổi | Ý nghĩa |
| --- | --- | --- |
| Tăng phí EXPRESS | Pricing | Nếu phải sửa notification, có thể chúng đang bị trộn |
| Chuyển đối tác vận chuyển NORMAL | Fulfillment adapter | Pricing thường không cần đổi |
| Đổi mẫu email PICKUP | Notification | Logic phí/fulfillment không cần đổi |
| Thêm tính năng PICKUP | Pricing, validation, fulfillment, notification | Nhiều hợp đồng khác nhau **thực sự** có thêm trường hợp |
| Sửa lỗi tạo trùng vận đơn khi retry | Orchestration/idempotency | Không phải nguyên nhân để đổi phí |

Nếu cùng một method bị thay đổi vì cả năm ticket, đó là tín hiệu **nhiều trách nhiệm cùng sống trong một nơi**. Nhưng nếu một thay đổi loại giao mới cần chạm bốn module, không vội kết luận Shotgun Surgery; có thể bốn contract cần biểu diễn mode mới một cách chính đáng.

### 16.1. Chỉ số có ích nhưng không thay kết luận

| Chỉ số | Câu hỏi nó giúp đặt ra | Giới hạn |
| --- | --- | --- |
| Cyclomatic complexity | Có bao nhiêu đường điều khiển cần hiểu/test? | Không phân biệt chính sách và I/O |
| Số nhánh theo cùng discriminator | Mode có nhiều điểm diễn giải không? | Các policy riêng vẫn có thể đúng |
| LOC/method length | Method có khó nắm bắt không? | Thuật toán một trách nhiệm có thể dài |
| Số side effect trong một branch | Có nhiều quyền ghi/tích hợp bị trộn? | Một command hợp lệ có thể điều phối nhiều side effect |
| Số lý do thay đổi | Một method có nhiều owner/ticket không? | Cần đọc lịch sử và phạm vi thật |
| Change coupling | Những file nào thường sửa cùng ticket? | Đổi hợp đồng có chủ đích có thể cần nhiều file |
| Branch/condition coverage | Đã test đủ các nhánh chưa? | Coverage không chứng minh assertion đúng |
| Số default/fallback | Có trường hợp bị nuốt im lặng không? | Một fallback có thể là yêu cầu đúng |
| Bug regression theo mode | Có lỗi bỏ sót khi thêm mode không? | Cần phân tích nguyên nhân, không quy mọi lỗi về switch |

Không có ngưỡng phổ quát kiểu “hơn năm `if` phải dùng Strategy”. Đánh giá bằng **trách nhiệm, khả năng thay đổi và tác động lỗi**.

## 17. Viết test bảo vệ trước khi tách nhánh

### 17.1. Unit test phí đơn giản

~~~typescript
describe("calculateDeliveryFeeVnd", () => {
  it.each([
    ["PICKUP", 0],
    ["STANDARD", 25_000],
    ["EXPRESS", 60_000]
  ] as const)("quotes %s as %i VND", (mode, expected) => {
    expect(calculateDeliveryFeeVnd(mode)).toBe(expected);
  });
});
~~~

Test này bảo vệ kết quả pricing của **phiên bản giả định**, không khẳng định mọi checkout đã thực hiện đúng. Nếu đổi chính sách EXPRESS, test pricing là nơi cần cập nhật tiêu chí.

### 17.2. Unit test planner theo hành vi riêng

~~~typescript
describe("planFulfillment", () => {
  const base: CheckoutInput = {
    orderId: "order-1",
    customerId: "customer-1",
    deliveryMode: "STANDARD",
    subtotalVnd: 100_000,
    addressId: "addr-1",
    pickupStoreId: null
  };

  it("plans pickup without a shipment", () => {
    expect(planFulfillment({
      ...base,
      deliveryMode: "PICKUP",
      addressId: null,
      pickupStoreId: "store-1"
    })).toEqual({
      kind: "STORE_PICKUP",
      orderId: "order-1",
      pickupStoreId: "store-1"
    });
  });

  it("plans express shipment with FAST priority", () => {
    expect(planFulfillment({
      ...base,
      deliveryMode: "EXPRESS"
    })).toEqual({
      kind: "SHIP",
      orderId: "order-1",
      addressId: "addr-1",
      priority: "FAST"
    });
  });

  it("rejects standard shipping without an address", () => {
    expect(() => planFulfillment({
      ...base,
      addressId: null
    })).toThrow("Delivery address required");
  });
});
~~~

Test planner không cần mock email, database hoặc inventory. Đây là dấu hiệu trách nhiệm đã được tách khỏi I/O. Nếu `planFulfillment` sau này gọi gateway hay lưu dữ liệu, test sẽ phải thay đổi và ta nên xem có ranh giới trách nhiệm mới bị phá hay không.

### 17.3. Test kết hợp kế hoạch

~~~typescript
describe("planCheckout", () => {
  it("combines one quote and one fulfillment plan", () => {
    const input: CheckoutInput = {
      orderId: "order-2",
      customerId: "customer-2",
      deliveryMode: "EXPRESS",
      subtotalVnd: 100_000,
      addressId: "addr-2",
      pickupStoreId: null
    };

    const plan = planCheckout(input);

    expect(plan.receipt.totalVnd).toBe(160_000);
    expect(plan.fulfillment).toEqual({
      kind: "SHIP",
      orderId: "order-2",
      addressId: "addr-2",
      priority: "FAST"
    });
    expect(plan.notificationKind).toBe("EXPRESS");
  });
});
~~~

Đây là test về **dữ liệu quyết định**, không phải test transaction. Nó giúp nhận biết khi refactor vô tình áp sai mode giữa pricing và fulfillment.

## 18. Test side effect, thứ tự và failure modes

Một `switch` trộn nhiều I/O có thể che giấu **thứ tự thực thi là một phần hợp đồng**. Khi tách, đừng chỉ test giá trị trả về.

### 18.1. Test port ghi tại application boundary

~~~typescript
describe("CheckoutUseCase", () => {
  it("commits one plan and returns its receipt", async () => {
    const commitCheckoutPlan = jest.fn().mockResolvedValue(undefined);
    const useCase = new CheckoutUseCase({
      commitCheckoutPlan
    });

    const input: CheckoutInput = {
      orderId: "order-3",
      customerId: "customer-3",
      deliveryMode: "STANDARD",
      subtotalVnd: 100_000,
      addressId: "addr-3",
      pickupStoreId: null
    };

    const receipt = await useCase.execute(input);

    expect(receipt.totalVnd).toBe(125_000);
    expect(commitCheckoutPlan).toHaveBeenCalledTimes(1);

    const plan = commitCheckoutPlan.mock.calls[0][0] as CheckoutPlan;
    expect(plan.fulfillment).toEqual({
      kind: "SHIP",
      orderId: "order-3",
      addressId: "addr-3",
      priority: "NORMAL"
    });
  });
});
~~~

Test này bảo đảm **application use case gửi một kế hoạch đúng vào port**. Nó không chứng minh port thực hiện một transaction nguyên tử; để kiểm chứng điều đó cần integration test của adapter/DB/worker.

### 18.2. Ma trận test tích hợp

| Tình huống | Bất biến cần bảo vệ | Kiểu test |
| --- | --- | --- |
| Standard hợp lệ | Đơn đúng tổng, kế hoạch NORMAL | Use case + integration |
| Pickup hợp lệ | Không tạo shipment; có kế hoạch pickup | Integration |
| EXPRESS hợp lệ | Có priority FAST theo contract | Integration |
| Thiếu address | Không ghi đơn/giữ kho ngoài ý muốn | Boundary + integration |
| Hết hàng | Không tạo shipment/notification như đã thành công | Failure integration |
| Commit DB lỗi | Không để ý định side effect bị phát nhầm | Transaction/outbox |
| Worker xử lý lặp | Không tạo hai shipment cho cùng đơn | Idempotency |
| Retry checkout sau timeout | Một đơn được ghi theo idempotency contract | Workflow |
| Bổ sung mode mới | Các policy quan trọng xử lý hoặc từ chối rõ | Typecheck + contract |
| Đơn lịch sử | Phí đã chốt không bị tính lại bằng policy mới | Persistence/reporting |

Nếu chưa có test integration cho những ranh giới quan trọng, **chưa đủ bằng chứng để tuyên bố refactoring bảo toàn toàn bộ hành vi**.

### 18.3. Không thay đổi thứ tự side effect tùy tiện

Một phép Extract Function có thể vô tình đổi:

~~~text
Before: validate → reserve → create shipment → save → notify
After:  save → notify → reserve → create shipment
~~~

Hai luồng **không tương đương** khi bất kỳ bước nào lỗi hoặc timeout. Việc chuyển sang lưu ý định và thực thi bất đồng bộ cũng có thể thay đổi thời điểm khách nhận thông báo hoặc trạng thái đơn. Đây là **thay đổi kiến trúc/hành vi** cần tiêu chí chấp nhận và rollout riêng, không nên gọi đơn thuần là dọn `switch`.

Nếu mục tiêu chỉ là refactoring bảo toàn hành vi, hãy trích **các quyết định thuần và validation** trước, rồi thay đổi ranh giới transaction trong một bước có test/thiết kế riêng. Nếu mã cũ đã có lỗi giao dịch, sửa lỗi là hợp lý nhưng cần nêu rõ.

## 19. Khi nào cần Decompose Conditional?

Có khi một `if` không lặp lại nhưng điều kiện phức tạp che giấu ý nghĩa.

~~~typescript
if (
  customer.tier === "GOLD" &&
  deliveryMode === "STANDARD" &&
  subtotalAfterDiscountVnd >= 500_000 &&
  !coupon.isShippingOnly
) {
  // miễn phí giao tiêu chuẩn
}
~~~

Một cách làm rõ:

~~~typescript
type FreeShippingFacts = Readonly<{
  isGoldMember: boolean;
  mode: DeliveryMode;
  subtotalAfterDiscountVnd: number;
  couponIsShippingOnly: boolean;
}>;

function qualifiesForFreeStandardShipping(
  facts: FreeShippingFacts
): boolean {
  return facts.isGoldMember &&
    facts.mode === "STANDARD" &&
    facts.subtotalAfterDiscountVnd >= 500_000 &&
    !facts.couponIsShippingOnly;
}
~~~

Hàm có tên nói rõ **điều kiện quyết định**. Không cần tạo Strategy khi tất cả input thuộc một rule. Nhưng cũng phải test xem `couponIsShippingOnly` có thật sự là điều kiện của chính sách đó không; không được suy từ code cũ rằng mọi điều kiện đều đúng nghiệp vụ.

### 19.1. Điều kiện có side effect cần đặc biệt cẩn trọng

~~~typescript
if (await inventory.reserve(orderId) && hasValidAddress(order)) {
  // ...
}
~~~

Nếu `reserve` làm thay đổi tồn kho, việc tách và đảo thứ tự các vế có thể làm khác kết quả vì **short-circuit evaluation**. Cần đọc hợp đồng và side effect trước khi “làm đẹp” condition. Tốt hơn thường là tách validation không ghi khỏi command reserve; nhưng việc đổi thứ tự có thể là sửa lỗi nghiệp vụ, cần test và mô tả đúng.

## 20. Khi nào một switch lớn vẫn hợp lý?

Các trường hợp có thể giữ nguyên hoặc chỉ tinh chỉnh:

1. **Parser/compiler:** Một switch nhiều loại token nhưng vẫn cùng trách nhiệm phân tích cú pháp, có test và cấu trúc rõ.
2. **State machine có contract chặt:** Chọn transition theo trạng thái và sự kiện có thể cần tập trung một nơi để bảo vệ toàn bộ sơ đồ.
3. **Bộ ánh xạ protocol:** Chuyển mã trạng thái từ một chuẩn bên ngoài sang domain value, với exhaustive mapping.
4. **Mức phí cố định đơn giản:** Bảng hoặc switch vài case dễ đọc hơn cây subclass.
5. **Một enum khép kín với các case đồng nhất:** Các case chỉ khác dữ liệu, ít thay đổi và có test đủ.

Những câu hỏi cần kiểm chứng trước khi xóa:

- Switch có trả lời **một câu hỏi rõ ràng** không?
- Mọi nhánh có cùng loại đầu ra, lỗi và side effect hợp lệ không?
- Có nhiều policy độc lập bị nhét vào một case không?
- Có bằng chứng bug/churn do phương thức này quá nhiều trách nhiệm không?
- Pattern thay thế có thực sự giảm độ phức tạp của người bảo trì không?

Không dùng “số lượng nhánh” làm lý do duy nhất.

## 21. Những phương án refactor cần tránh

### 21.1. Tạo một class cho mỗi case dù chỉ có một hằng số

Ba class trả về ba mức phí cố định có thể gây nhiều boilerplate hơn một bảng nhỏ. Nếu không có nguồn thay đổi độc lập hoặc thuật toán riêng, abstraction mới chưa chắc có giá trị.

### 21.2. Đẩy toàn bộ case vào một Strategy lớn

Strategy có đủ payment, email, inventory, shipment và persistence chỉ là **Long Method/Large Class bị nhân thành nhiều phiên bản**. Cần tách theo trách nhiệm, rồi mới xem biến thể nào đáng Strategy.

### 21.3. Dùng một central context chứa tất cả dependency

~~~typescript
function processDelivery(
  context: EverythingContext,
  mode: DeliveryMode
) {
  // Giờ mọi nhánh có quyền truy cập DB, mailer, secret...
}
~~~

Đổi nhiều dependency thành một `EverythingContext` không giải quyết trách nhiệm trộn; nó còn tạo **Global Data hoặc service locator trá hình** nếu object dùng chung, mutable hay truyền khắp nơi. Cần interface hẹp theo use case.

### 21.4. Copy cùng quy tắc sang nhiều policy

Khi tách pricing và checkout, nếu hai nơi cần cùng phí mới nhất thì đừng sao chép cùng `switch` tính giá vào cả hai. Hãy xác minh **cùng nguồn tri thức**, chia sẻ policy đúng nghĩa khi cần.

### 21.5. Tách quá xa nhau khiến luồng không còn đọc được

Nếu một thuật toán đơn giản bị tách thành quá nhiều helper có tên mơ hồ, người đọc phải mở nhiều file để hiểu một phép tính. Nên ưu tiên **cấu trúc dễ định vị trách nhiệm** hơn việc tối thiểu hóa độ dài mỗi hàm.

### 21.6. Thêm default che mọi mode lạ

Một `default: return 0` có thể tạo miễn phí vận chuyển cho dữ liệu lỗi. Chỉ có fallback nếu hợp đồng rõ và được test.

### 21.7. Bỏ qua versioning

Đơn hàng lịch sử có snapshot phí và hợp đồng vận chuyển cũ. Nếu thay toàn bộ `switch` bằng policy mới nhất không có version, có thể làm sai tái tạo chứng từ. Đọc bản ghi và hợp đồng trước khi xóa code cũ.

### 21.8. Gộp sửa bug và refactoring không nói rõ

Nếu vừa đổi ngưỡng miễn phí giao vừa tách case, review khó biết kết quả khác là bug hay feature. Tách thay đổi giữ nguyên hành vi khỏi thay đổi yêu cầu nghiệp vụ khi có thể.

## 22. Quan hệ với các code smell trong module

| Code smell | Có thể xuất hiện cùng switch trộn trách nhiệm | Kiểm chứng trước khi sửa |
| --- | --- | --- |
| **Long Method** | Case chứa validation, tính giá, database, gửi email, xử lý lỗi | Có bao nhiêu quyết định độc lập và side effect? |
| **Large Class** | `CheckoutService` sở hữu toàn bộ giá, kho, giao, thông báo | Các phần có lý do thay đổi độc lập không? |
| **Duplicate Code** | Lặp cùng công thức phí trong preview, checkout, báo cáo | Các nơi có thật cùng policy/version không? |
| **Feature Envy** | Case đọc sâu dữ liệu shipping/provider/customer và quyết định hộ domain khác | Quy tắc thuộc đối tượng/policy nào? |
| **Shotgun Surgery** | Thêm mode mới buộc sửa nhiều bản sao logic phí, nhánh kiểm tra, event | Nơi nào là nguồn chung thật và nơi nào là hợp đồng độc lập? |
| **Repeated Conditionals** | Cùng discriminator được diễn giải ở nhiều chức năng | Cần chia sẻ rule hay tách trách nhiệm? |

### 22.1. “Một switch cho tất cả” không tự giải quyết Shotgun Surgery

Có thể làm cho việc thêm mode chỉ phải sửa **một file** bằng cách đặt tất cả chính sách vào một `DeliveryGodService`. Nhưng mọi ticket về phí, notification hay địa chỉ lại đụng cùng file ấy. Thiết kế như vậy chuyển chi phí phân tán thành **tập trung quá mức**, không tự giảm rủi ro.

### 22.2. “Nhiều switch” không tự có nghĩa Duplicate Code

Một switch chọn phí và một switch chọn nội dung email dùng cùng enum nhưng khác tri thức. Gộp chỉ để bớt chữ `switch` có thể là abstraction sai. Mục tiêu là **tránh trùng quy tắc cần nhất quán**, không phải tránh cùng một hình thức cú pháp.

### 22.3. Feature Envy cần xem thông tin mà method đọc

Nếu mỗi case liên tục đọc sâu `provider.contract.zoneRules` và `provider.rateTable` để tự tính phí, có thể chính sách nên thuộc `ShippingRatePolicy` hoặc adapter của đối tác. Nhưng một controller dùng DTO để chọn use case không tự là Feature Envy nếu nó chỉ thực hiện trách nhiệm điều phối.

## 23. Phương pháp chẩn đoán theo ticket thực tế

Giả sử nhận ticket:

> “Bổ sung hình thức giao `SAME_DAY` cho hai thành phố. Mức phí và điều kiện giao do nhóm vận chuyển sở hữu. Hệ thống không được tạo vận đơn nếu thiếu địa chỉ; việc gửi email có thể đến sau khi đơn được xác nhận.”

Trước khi code, tạo bảng:

| Câu hỏi | Bằng chứng cần lấy |
| --- | --- |
| Những nơi dùng `deliveryMode`? | Caller, query, switch trong pricing, fulfillment, notification |
| `SAME_DAY` khác EXPRESS ở điều gì? | SLA, cutoff time, vùng, đối tác, phí |
| Những contract nào phải thay? | Request DTO, UI choice, pricing, fulfillment, email, event |
| Có lưu lịch sử version policy không? | Order snapshot, API/schema version |
| Side effect nào không thể đảo ngược? | Ghi đơn, giữ kho, tạo shipment, gửi thông báo |
| Nếu provider timeout? | Retry/idempotency, trạng thái pending, bù trừ |
| Test nào bảo vệ? | Policy boundary, no address, giao sớm, request trùng |
| Điều chưa rõ? | Thời gian hiệu lực, vùng hỗ trợ, cutoff, quyền hủy |

Từ đó, có thể kết luận:

- `DeliveryPricePolicy` cần thêm rule cho `SAME_DAY`.
- `FulfillmentPlanner` cần lựa chọn kế hoạch hợp lệ; adapter thực thi có thể thay đổi.
- `NotificationPresenter` cần template mới nếu sản phẩm yêu cầu.
- `CheckoutUseCase` không nên tự viết lại mọi policy; nó chỉ kết hợp kết quả và điều phối ghi.
- Các thay đổi ở nhiều policy có thể **đúng trách nhiệm**, còn một thay đổi phí phải sửa cả notification là dấu hiệu có thể có vấn đề.

**Đó là chẩn đoán có bằng chứng**, không phải “có bốn switch nên tạo bốn subclass”.

## 24. Bài tập tự luyện

### Bài A — Một switch dài có phải smell?

Hàm `parseToken` có 18 `case` cho 18 loại token, chỉ trả về cấu trúc AST theo một grammar đã được test đầy đủ.

**Gợi ý:** Nhiều case không tự chứng minh trộn trách nhiệm. Nếu hàm thực sự chỉ parse và có thể đọc/kiểm thử, giữ switch có thể hợp lý. Xem độ phức tạp thật và các bất biến của parser.

### Bài B — Một case làm mọi thứ

`checkout` có ba case `PICKUP`, `STANDARD` và `EXPRESS`; mỗi case tự tính phí, giữ kho, tạo vận đơn, lưu đơn, gửi email.

**Gợi ý:** Có nhiều lý do thay đổi trong cùng nhánh. Điều tra khả năng tách pricing, fulfillment planning, orchestration và notification; giữ thứ tự/transaction bằng test.

### Bài C — Hai switch theo cùng enum nhưng khác nghĩa

Một switch tính phí, một switch hiển thị nhãn. Reviewer yêu cầu “gộp vì trùng discriminator”.

**Gợi ý:** Chưa đủ bằng chứng. Cần xác minh **cùng tri thức** hay chỉ dùng cùng phân loại. Có thể giữ hai switch riêng để mỗi trách nhiệm thay đổi độc lập.

### Bài D — Ba bản sao cùng chính sách phí

Pricing ở trang preview, trang checkout và worker đều có công thức EXPRESS giống nhau. Thay phí, một nơi quên cập nhật.

**Gợi ý:** Đây là tín hiệu Duplicate Code cùng tri thức và có thể gây Shotgun Surgery. Cân nhắc chia sẻ policy theo đúng version/contract.

### Bài E — Thêm một mode mới

TypeScript thêm `"SAME_DAY"` vào `DeliveryMode` nhưng một hàm `switch` có `default: return 0`. Hệ thống tự miễn phí cho mode mới.

**Gợi ý:** Fallback che input chưa được hỗ trợ. Dùng kiểu union và exhaustiveness check, validation ở boundary, viết test hợp đồng theo mode.

### Bài F — Strategy chứa quá nhiều việc

Mỗi implementation `DeliveryStrategy` được yêu cầu tính phí, gọi gateway, giữ kho, lưu đơn và gửi email.

**Gợi ý:** Có thể là abstraction sai. Các trách nhiệm có owner và lý do thay đổi khác nhau. Chiến lược nên bao quanh **một loại biến thể ổn định**, không biến thành God Object.

### Bài G — Refactor làm thay thứ tự

Trước khi trích hàm: `reserve → createShipment → save → notify`. Sau refactor: `save → notify → reserve → createShipment`.

**Gợi ý:** Đây không phải phép biến đổi hiển nhiên bảo toàn hành vi; lỗi ở các bước tạo trạng thái khác nhau. Cần test failure modes, transaction, retry và tiêu chí nghiệp vụ.

### Bài H — Dữ liệu lịch sử

`shippingFeeV1` và `shippingFeeV2` cùng dùng `switch` trên mode, khác ngưỡng. Nhóm muốn chỉ giữ v2 để bớt mã.

**Gợi ý:** Kiểm tra fee snapshot, thời điểm hiệu lực, replay/hoàn tiền/đối soát. Xóa version cũ khi còn nghĩa vụ lịch sử có thể thay đổi kết quả sai.

### Bài I — Có điều kiện phức tạp nhưng chỉ một trách nhiệm

`quoteDeliveryFeeVnd` xét mode, tier, giá trị đơn và khuyến mãi; không gọi database hoặc phát event.

**Gợi ý:** Có thể là một policy phí hợp lệ. Decompose Conditional, decision table và unit test có thể hữu ích hơn polymorphism.

### Bài J — Khi nào dùng Strategy?

Mỗi mode giao có thuật toán định giá khác nhau, một số cần gọi đối tác báo phí, hợp đồng riêng và đổi thường xuyên.

**Gợi ý:** Cân nhắc Strategy theo **pricing** với interface rõ; bảo vệ timeout, cache, policy version và currency. Không tự đưa notification, lưu đơn hay payment vào cùng strategy.

## 25. Checklist trước khi hoàn thành

- [ ] Tôi xác định **mỗi điều kiện đang trả lời câu hỏi nghiệp vụ nào**.
- [ ] Tôi phân biệt độ phức tạp của một policy với nhiều trách nhiệm bị trộn.
- [ ] Tôi đọc caller, ticket, source data, side effect và lịch sử thay đổi.
- [ ] Tôi nhận diện các nhóm **validation, pricing, fulfillment, persistence, notification, error handling**.
- [ ] Tôi không kết luận smell chỉ từ số case, LOC hoặc cyclomatic complexity.
- [ ] Tôi biết những nơi lặp cùng **tri thức nghiệp vụ** và những nơi chỉ dùng chung discriminator.
- [ ] Tôi cân nhắc `Extract Function` hoặc decision table trước khi tạo hệ thống class phức tạp.
- [ ] Tôi dùng Strategy/polymorphism chỉ khi có **nhóm biến thể cùng trách nhiệm** cần mở rộng.
- [ ] Tôi xác minh các policy không bị nhét vào một `EverythingStrategy` hoặc `EverythingContext`.
- [ ] Tôi kiểm tra runtime input và có cách xử lý mode không hợp lệ, không chỉ dựa TypeScript.
- [ ] Tôi sử dụng exhaustive switch/union khi hợp đồng có tập case khép kín.
- [ ] Tôi không vô tình đổi thứ tự side effect, transaction, retry hay idempotency.
- [ ] Tôi bảo vệ kết quả pricing và fulfillment bằng unit test.
- [ ] Tôi bảo vệ lưu đơn, inventory, shipment và notification bằng integration/contract test khi liên quan.
- [ ] Tôi đọc dữ liệu lịch sử và policy version trước khi thay hàm dùng chung.
- [ ] Tôi phân biệt refactoring giữ hành vi với sửa lỗi hoặc thay chính sách mới.
- [ ] Sau refactor, người sửa ticket biết **chính xác nơi sở hữu quy tắc**.
- [ ] Lợi ích được đánh giá theo lỗi bỏ sót, chi phí review và phạm vi thay đổi, không chỉ số chữ `switch` giảm.

## 26. Tổng kết

**Một chuỗi `if-else` hoặc `switch` trở thành tín hiệu thiết kế đáng điều tra khi nó khiến nhiều trách nhiệm độc lập bị ghép vào cùng một điểm sửa.** Vấn đề không nằm ở khả năng rẽ nhánh, mà ở việc một thay đổi phí, một thay đổi đối tác vận chuyển và một thay đổi thông báo cùng phải đi qua một hàm lớn hoặc được sao chép ở nhiều nơi không đúng ranh giới.

Cách xử lý tốt bắt đầu từ **luồng sử dụng, quyết định được đưa ra, chủ sở hữu quy tắc, side effect và test**. Có lúc chỉ cần guard clause, Extract Function hoặc bảng tra cứu; có lúc nên tách chính sách và điều phối; có lúc Strategy hoặc polymorphism thực sự có ích. Quan trọng nhất là **giữ trách nhiệm rõ, hành vi được kiểm chứng và số điểm sửa không cần thiết được giảm**, thay vì loại bỏ mọi điều kiện theo một công thức máy móc.
