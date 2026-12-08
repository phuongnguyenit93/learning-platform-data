# Phân biệt chuỗi thao tác của API linh hoạt với chuỗi làm lộ quan hệ nội bộ

Hai đoạn code sau đều có nhiều dấu chấm, nhưng không hẳn đang gặp cùng một vấn đề:

```ts
// Trường hợp A: người dùng API diễn đạt các bước tạo yêu cầu.
const request = new ShipmentRequestBuilder()
  .forOrder("ORD-01")
  .toZone("remote")
  .withPriority("express")
  .build();

// Trường hợp B: caller phải biết đường đi qua các đối tượng bên trong.
const zone = order.delivery.shippingPlan.destination.zone;
```

Trường hợp A có thể là **fluent API** hợp lý: mỗi thao tác là một phần của hợp đồng tạo yêu cầu, được đặt tên theo ý định, và caller không cần biết builder lưu dữ liệu thế nào. Trường hợp B có thể là code smell **Message Chains** (*chuỗi lời gọi*): caller phải biết `Order` chứa `delivery`, trong `delivery` có `shippingPlan`, bên trong nữa có `destination`, rồi cuối cùng mới lấy được `zone`. Nếu cấu trúc bên trong thay đổi, nhiều caller có thể phải sửa cùng lúc.

Tuy nhiên, **không thể kết luận chỉ bằng cách đếm dấu chấm**. Một chuỗi `filter().map().reduce()` có thể rõ nghĩa; một chuỗi `getA().getB().getC()` có thể là biểu diễn phù hợp tại boundary khi chuyển đổi DTO; và một fluent builder được thiết kế kém cũng có thể giấu trạng thái dùng chung hoặc phụ thuộc thứ tự gọi nguy hiểm.

Trong chương **Chuỗi lời gọi** thuộc mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, bài học **“Phân biệt chuỗi thao tác của API linh hoạt với chuỗi làm lộ quan hệ nội bộ”** hướng đến việc nhận diện rủi ro trách nhiệm và khả năng bảo trì, tương tự các code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery*. Thay vì áp dụng quy tắc máy móc, người học sẽ kiểm chứng ngữ cảnh, hợp đồng, test và lý do thay đổi để chọn refactoring phù hợp.

**Mục tiêu học tập:** nhận diện Message Chains có hại; phân biệt traversal qua quan hệ nội bộ với fluent API hoặc pipeline có chủ đích; hiểu giới hạn của *Law of Demeter*; sử dụng **Hide Delegate / Move Function / Encapsulate Collection** khi phù hợp; tránh tạo *Middle Man*; và bảo vệ hành vi bằng kiểm thử trước/sau.

## 1. Message Chains thực sự là vấn đề gì?

**Message Chains** thường xuất hiện khi một đối tượng gọi đến một đối tượng khác, nhận về một đối tượng tiếp theo, rồi tiếp tục hỏi sâu qua nhiều tầng. Chuỗi có thể dùng method:

```ts
const city = order.getCustomer()
  .getProfile()
  .getAddress()
  .getCity();
```

Hoặc đọc property:

```ts
const city = order.customer.profile.address.city;
```

Hai hình thức khác nhau về cú pháp nhưng cùng đặt ra câu hỏi: **caller có đang phụ thuộc vào cấu trúc quan hệ bên trong của đối tượng mà nó chỉ nên giao tiếp qua một hợp đồng hẹp hơn không?**

Nếu caller thuộc use case tính phí giao hàng nhưng phải biết cách `Order` tổ chức `delivery`, `shippingPlan` và `destination`, việc đổi cấu trúc lưu dữ liệu có thể kéo theo sửa hàng loạt dịch vụ báo giá, báo cáo, thông báo và kiểm thử.

### Ba lớp chi phí có thể phát sinh

| Rủi ro | Cơ chế | Dấu hiệu quan sát |
| --- | --- | --- |
| **Coupling cấu trúc** | Caller biết nhiều quan hệ bên trong. | Đổi một nested field khiến nhiều module cùng phải sửa. |
| **Lộ tri thức nghiệp vụ** | Caller tự suy ra một khái niệm từ các field nằm sâu. | Các nơi cùng tính `zone`, tình trạng hợp lệ hoặc mức phí theo cách khác nhau. |
| **Lan truyền null/undefined** | Một mắt xích có thể không tồn tại và caller phải phòng thủ ở mọi cấp. | `?.`, `??` và điều kiện lồng nhau rải khắp code. |

Không phải mọi chi phí này đều có ở mọi chuỗi dài. Với **DTO công khai có schema cố định**, caller được phép đọc cấu trúc ấy. Với **model domain có cấu trúc nội bộ cần được đóng gói**, việc đào sâu thường đáng nghi hơn.

## 2. Fluent API không đồng nghĩa một chuỗi quan hệ nội bộ

*Fluent interface* là một cách thiết kế API để các thao tác có thể nối tiếp nhau bằng tên diễn đạt mục đích. Method có thể trả về `this`, một builder mới hoặc một đối tượng kế tiếp có hợp đồng rõ; người dùng đang **thực hiện chuỗi thao tác được API cho phép**, không nhất thiết đang lần theo đối tượng con.

```ts
const query = new QueryBuilder()
  .from("orders")
  .whereStatus("paid")
  .limit(20)
  .build();
```

Ví dụ này là **API minh họa**, không dựa vào thư viện SQL cụ thể. Các bước `from`, `whereStatus` và `limit` diễn đạt truy vấn. Caller không cần biết QueryBuilder dùng AST, chuỗi hay object nội bộ.

| Tiêu chí | Fluent API có chủ đích | Chuỗi làm lộ cấu trúc |
| --- | --- | --- |
| **Mục đích của mỗi dấu chấm** | Thêm cấu hình/thao tác theo hợp đồng. | Đi qua một quan hệ để tới đối tượng sâu hơn. |
| **Caller biết điều gì?** | Các thao tác nghiệp vụ hoặc truy vấn hợp lệ. | Những tầng object nội bộ và tên trường trung gian. |
| **Đối tượng trả về** | Có thể cùng builder hoặc một stage có API được thiết kế. | Thường là collaborator/data object thuộc mô hình bên trong. |
| **Nếu đổi cấu trúc bên trong** | Caller thường giữ nguyên nếu public API ổn định. | Caller có thể phải thay cả đường dẫn. |
| **Nếu thêm một bước** | Có thể là bổ sung khả năng API rõ nghĩa. | Có thể là thêm một tầng traversal và một phụ thuộc mới. |
| **Rủi ro riêng** | Thứ tự gọi, trạng thái builder, tổ hợp option và khả năng tái sử dụng. | Coupling, null, hiểu sai owner và *Shotgun Surgery*. |

**Điểm cốt lõi:** khác biệt nằm ở **hợp đồng được công bố và trách nhiệm** của từng thao tác, không phải cách xuống dòng hay số dấu chấm.

### Một chuỗi còn có thể là pipeline dữ liệu

```ts
const paidTotalVnd = orders
  .filter(order => order.status === "paid")
  .map(order => order.totalVnd)
  .reduce((sum, amountVnd) => sum + amountVnd, 0);
```

Đây là **chuỗi biến đổi một tập dữ liệu**. `filter` và `map` tạo tập kết quả; `reduce` tổng hợp. Nó không yêu cầu đọc sâu quan hệ nội bộ của một entity ở mỗi bước. Một pipeline vẫn có thể gây *Long Method*, tạo nhiều mảng trung gian hoặc chứa callback có side effect, nhưng không tự động là *Message Chains* chỉ vì có nhiều method liên tiếp.

## 3. Vì sao đếm dấu chấm không đủ?

So sánh:

```ts
// Nhiều dấu chấm nhưng có thể là API rõ ràng.
const command = builder
  .forOrder("ORD-01")
  .toZone("city")
  .build();

// Ít dấu chấm nhưng đã làm lộ một phần cấu trúc nội bộ.
const region = order.shipping.destination;

// Optional chaining chỉ làm cách đọc an toàn hơn với nullish.
const postal = order.customer?.profile?.address?.postalCode;
```

Một chuỗi `order.shipping.destination` có thể đã gây coupling nếu `shipping` là cấu trúc không thuộc public contract. Ngược lại, chuỗi dài với các method của một DSL có thể rất ổn định và dễ đọc.

**Optional chaining `?.` không chữa Message Chains.** Nó chỉ dừng truy cập khi một mắt xích là `null` hoặc `undefined` và trả về `undefined` thay vì ném lỗi truy cập thuộc tính trong tình huống đó. Caller **vẫn biết toàn bộ đường dẫn**; việc đổi `profile.address` thành `contact.shippingAddress` vẫn buộc caller phải sửa.

Đặc biệt nguy hiểm khi dùng fallback tùy tiện:

```ts
// Ví dụ đáng nghi: thiếu thông tin lại bị hiểu thành khu vực city.
const zone = order.delivery?.shippingPlan?.destination?.zone ?? "city";
```

Nếu thiếu địa chỉ là **lỗi dữ liệu** thì mặc định `"city"` có thể tính sai phí, giao sai tuyến hoặc giấu lỗi. Nếu nghiệp vụ thật cho phép fallback, phải **định nghĩa rõ ai sở hữu quy tắc ấy và test nó**, chứ không tự chọn một giá trị chỉ để tránh `undefined`.

## 4. Ca thực tế: nhiều caller phải biết đường đi tới khu vực giao hàng

Giả sử một hệ thống đã xác nhận hợp đồng:

1. Đơn hàng có **địa chỉ giao hàng đã chốt tại thời điểm tạo đơn**.
2. Khu vực giao hàng hiện gồm `"city"` và `"remote"`.
3. Với phí giao tiêu chuẩn, đơn có giá trị sau giảm giá từ **500.000đ** trở lên được miễn phí.
4. Nếu dưới ngưỡng, phí `city` là **25.000đ**, phí `remote` là **45.000đ**.
5. Đầu vào tiền và khu vực đã được validate ở boundary; bài học tập trung vào cấu trúc truy cập, không xây dựng hệ thống địa chỉ/giá đầy đủ.

### 4.1. Cấu trúc trước refactoring

```ts
type DeliveryZone = "city" | "remote";

type LegacyOrder = Readonly<{
  id: string;
  delivery: Readonly<{
    shippingPlan: Readonly<{
      destination: Readonly<{
        zone: DeliveryZone;
        postalCode: string;
      }>;
    }>;
  }>;
}>;

function standardShippingFeeVnd(
  zone: DeliveryZone,
  amountAfterDiscountVnd: number
): number {
  if (amountAfterDiscountVnd >= 500_000) return 0;
  return zone === "city" ? 25_000 : 45_000;
}

export function quoteShippingFeeBefore(
  order: LegacyOrder,
  amountAfterDiscountVnd: number
): number {
  const zone = order.delivery.shippingPlan.destination.zone;
  return standardShippingFeeVnd(zone, amountAfterDiscountVnd);
}
```

Ở đây **phép tính phí** thuộc module chính sách giao hàng và đã nằm trong hàm `standardShippingFeeVnd`. Mùi mã không nằm ở công thức, mà ở chỗ `quoteShippingFeeBefore` cần biết **ba quan hệ trung gian** chỉ để lấy một fact nghiệp vụ: **khu vực của điểm giao đã chốt trên Order**.

Giả sử còn có mã báo cáo:

```ts
function shippingZoneForReport(order: LegacyOrder): string {
  return order.delivery.shippingPlan.destination.zone;
}
```

Nếu Order đổi cách tổ chức từ `delivery.shippingPlan.destination` sang `fulfillment.destination`, cả mã báo giá lẫn báo cáo đều phải sửa. Nếu xuất hiện thêm mười caller như vậy, đây là **dấu hiệu Shotgun Surgery do coupling tới cấu trúc nội bộ**, chứ không nhất thiết vì quy tắc phí đã bị trùng.

### 4.2. Câu hỏi ownership trước khi che chuỗi

Không phải cứ nhìn thấy `.delivery.shippingPlan.destination.zone` là chuyển nó sang `Customer` hay `ShippingAddress`:

- **Order** có sở hữu **địa chỉ giao đã chốt** hay chỉ tham chiếu một preference của Customer?
- `zone` là fact ổn định của đơn hay phép phân loại riêng của **một carrier**?
- Caller muốn một **khái niệm nghiệp vụ** (khu vực giao), hay chỉ cần một field để serialize JSON?
- Đường dẫn nội bộ là API công khai đã cam kết cho consumer ngoài hay chỉ là chi tiết implementation?
- Có trường hợp đơn `pickup` không có destination, hoặc policy nhiều khu vực hơn không?

Trong ca này, **Order sở hữu destination đã chốt**, và `zone` là fact chuẩn của điểm giao trên Order. Vì vậy, có cơ sở tạo một API hẹp của Order để caller lấy **ý nghĩa** mà không biết đường đi.

## 5. Refactoring: Hide Delegate đúng phạm vi

### 5.1. Cho Order công bố một khái niệm nghiệp vụ ổn định

```ts
type DeliveryZone = "city" | "remote";

type Destination = Readonly<{
  zone: DeliveryZone;
  postalCode: string;
}>;

export class Order {
  constructor(
    readonly id: string,
    private readonly fulfillment: Readonly<{
      shippingPlan: Readonly<{
        destination: Destination;
      }>;
    }>
  ) {}

  deliveryZone(): DeliveryZone {
    return this.fulfillment.shippingPlan.destination.zone;
  }
}

function standardShippingFeeVnd(
  zone: DeliveryZone,
  amountAfterDiscountVnd: number
): number {
  if (amountAfterDiscountVnd >= 500_000) return 0;
  return zone === "city" ? 25_000 : 45_000;
}

export function quoteShippingFeeVnd(
  order: Order,
  amountAfterDiscountVnd: number
): number {
  return standardShippingFeeVnd(
    order.deliveryZone(),
    amountAfterDiscountVnd
  );
}
```

Đây là **phiên bản mô hình thay thế** cho `LegacyOrder` ở mục 4, không phải phần code chạy đồng thời trong cùng file. Đường dẫn bên trong vẫn có ba tầng, nhưng **chỉ một nơi đang sở hữu cấu trúc ấy** đọc chúng. Caller không cần biết nội bộ Order lưu dữ liệu ở đâu.

Quan trọng: `Order.deliveryZone()` chỉ **trả một fact về đơn hàng**. Quy tắc ngưỡng miễn phí và phí khu vực **vẫn thuộc chính sách giao hàng**, không phải đẩy mọi thứ vào Order. Nếu chuyển toàn bộ phí, campaign, hạng khách và biểu giá carrier vào Order, ta có thể tạo *Large Class* hoặc *Feature Envy* ngược.

### 5.2. Bằng chứng giảm coupling

Giả sử sau này lưu trữ chuyển sang dạng:

```ts
class Order {
  constructor(
    readonly id: string,
    private readonly shippingDestination: Readonly<{
      zone: DeliveryZone;
      postalCode: string;
    }>
  ) {}

  deliveryZone(): DeliveryZone {
    return this.shippingDestination.zone;
  }
}
```

Phần này chỉ mô tả **cách Order có thể được cài đặt lại** sau thay đổi; thay class cùng tên ở mục 5.1 chứ không thêm class thứ hai vào cùng module. Mã gọi `order.deliveryZone()` vẫn có thể giữ nguyên. Đó là lợi ích cần kiểm chứng của **Hide Delegate**: giảm số caller phải biết đường quan hệ.

Nếu `Order` chỉ đang chuyển tiếp hàng chục getter không có ý nghĩa như `getCustomerProfileAddressPostalCode()`, giải pháp có thể tạo *Middle Man* mới. **Che cấu trúc ở những ranh giới nghiệp vụ có giá trị**, không sinh một method cho từng leaf field.

## 6. Test trước/sau: bảo vệ hành vi và giảm ràng buộc vào cấu trúc

### 6.1. Characterization test cho tính phí

```ts
import { expect, it } from "vitest";
import { Order, quoteShippingFeeVnd } from "./shipping";

const cityOrder = new Order("ORD-01", {
  shippingPlan: {
    destination: { zone: "city", postalCode: "700000" },
  },
});

const remoteOrder = new Order("ORD-02", {
  shippingPlan: {
    destination: { zone: "remote", postalCode: "900000" },
  },
});

it("phí city dưới ngưỡng giữ nguyên", () => {
  expect(quoteShippingFeeVnd(cityOrder, 499_999)).toBe(25_000);
});

it("phí remote dưới ngưỡng giữ nguyên", () => {
  expect(quoteShippingFeeVnd(remoteOrder, 499_999)).toBe(45_000);
});

it("miễn phí đúng tại ngưỡng và trên ngưỡng", () => {
  expect(quoteShippingFeeVnd(cityOrder, 500_000)).toBe(0);
  expect(quoteShippingFeeVnd(remoteOrder, 500_001)).toBe(0);
});

it("Order cung cấp khu vực giao theo hợp đồng", () => {
  expect(cityOrder.deliveryZone()).toBe("city");
  expect(remoteOrder.deliveryZone()).toBe("remote");
});
```

Test giả định `Order` và `quoteShippingFeeVnd` được `export` từ `shipping.ts`. Các snippet TypeScript là ví dụ độc lập; cần đặt định nghĩa kiểu và export ở module thật khi sử dụng. Các giá trị bưu chính ở đây chỉ là dữ liệu giả định, **không có suy luận địa lý từ postalCode**.

### 6.2. Test nào sẽ dễ vỡ sau khi thay đổi cấu trúc?

Nếu unit test của `quoteShippingFeeVnd` **dựng sâu toàn bộ chi tiết Order ở mỗi case**, thay đổi cấu trúc Order có thể vẫn buộc nhiều fixture sửa. Ta có thể tạo **factory test có chủ sở hữu rõ**:

```ts
function orderInZone(zone: DeliveryZone, id = "ORD-TEST"): Order {
  return new Order(id, {
    shippingPlan: {
      destination: { zone, postalCode: "TEST-POSTAL" },
    },
  });
}

it("ngưỡng được tính dựa trên zone của Order", () => {
  expect(quoteShippingFeeVnd(orderInZone("city"), 100_000))
    .toBe(25_000);
  expect(quoteShippingFeeVnd(orderInZone("remote"), 100_000))
    .toBe(45_000);
});
```

Như vậy, bài test nghiệp vụ không cần lặp lại cấu trúc lồng nhau ở từng ca. Nếu muốn cô lập hoàn toàn chính sách, test trực tiếp hàm thuần `standardShippingFeeVnd(zone, amount)` ở module pricing; chỉ một nhóm integration/domain test cần kiểm tra việc Order cung cấp đúng zone.

**Không nên mock mọi entity hoặc mọi getter chỉ để có ít dấu chấm.** Có thể làm test trở nên gắn chặt vào interaction thay vì hành vi. Ưu tiên fixture rõ ràng và kiểm tra hợp đồng thực sự quan trọng.

### 6.3. Rủi ro tương thích khi đổi model

`LegacyOrder` là một record cấu trúc; `Order` mới là class có constructor và method. Đổi từ record sang class trong một ứng dụng thật **có thể ảnh hưởng serialization, ORM, API public và nơi tạo dữ liệu**. Không khẳng định đó là refactoring tương thích tuyệt đối.

Nếu codebase theo phong cách data-oriented hoặc phải giữ DTO, cách khác là **hàm trong module domain**:

```ts
function deliveryZoneOfOrder(order: LegacyOrder): DeliveryZone {
  return order.delivery.shippingPlan.destination.zone;
}

function quoteLegacyOrder(
  order: LegacyOrder,
  amountVnd: number
): number {
  return standardShippingFeeVnd(
    deliveryZoneOfOrder(order),
    amountVnd
  );
}
```

Hàm `deliveryZoneOfOrder` tập trung đường truy cập ở một nơi **nhưng vẫn nhận record cũ**. Việc dùng hàm hay method là quyết định về boundary, style và public contract; mục tiêu là **ít nơi biết chi tiết quan hệ hơn**, không phải bắt buộc dùng class.

## 7. Tại sao không chuyển mọi đoạn có chuỗi sâu vào Order?

Một vấn đề dễ phát sinh sau khi học *Law of Demeter* là tạo hàng loạt pass-through method:

```ts
// Thiết kế có nguy cơ thành Middle Man nếu chỉ chuyển tiếp cơ học.
order.customerName();
order.customerEmail();
order.customerPhone();
order.customerAddressCity();
order.customerAddressStreet();
order.customerAddressPostalCode();
```

Nếu `Order` không sở hữu và không nên bảo vệ những thông tin này, việc chuyển mọi getter qua Order khiến class biết quá nhiều về Customer, Contact, Address và nhu cầu từng consumer. Cần xem **ràng buộc thực sự thuộc đối tượng nào**:

| Câu hỏi caller cần giải quyết | Vị trí có thể phù hợp | Vì sao? |
| --- | --- | --- |
| Khu vực giao **đã chốt trên đơn** | `Order.deliveryZone()` hoặc hàm domain Order | Order sở hữu snapshot nơi giao trong ca giả định. |
| Địa chỉ liên lạc **hiện tại của Customer** | `CustomerContact` / module contact | Không phải thuộc tính bất biến của đơn hàng. |
| Phí theo khu vực, hạng khách và ưu đãi | `ShippingFeePolicy` / hàm pricing | Chính sách liên nhiều đối tượng; không đặt toàn bộ vào Order. |
| Định dạng JSON theo API của hãng giao | Adapter của hãng | Phụ thuộc schema bên ngoài, không phải domain core. |
| Dựng read-model báo cáo từ nhiều entity | Projection/mapper | Tổng hợp từ nhiều nguồn là mục đích của boundary ấy. |
| Điều phối tạo đơn, giữ hàng và gửi event | Application service | Sở hữu thứ tự use case và side effect. |

Một *Message Chain* trong một application service có thể là dấu hiệu cần **Extract Function** hoặc **Move Function** để tập trung tri thức. Nhưng nếu hàm là adapter chuyển đổi schema đã công bố, việc đọc sâu DTO có thể là **nhiệm vụ chính đáng**.

## 8. Fluent builder đầy đủ: chuỗi thao tác có hợp đồng rõ

Xét một API tạo yêu cầu gửi hàng. Người dùng gọi các method nối tiếp để khai báo **đơn**, **khu vực** và **mức ưu tiên**.

```ts
type DeliveryZone = "city" | "remote";
type Priority = "normal" | "express";

type ShipmentRequest = Readonly<{
  orderId: string;
  zone: DeliveryZone;
  priority: Priority;
}>;

export class ShipmentRequestBuilder {
  private orderId: string | undefined;
  private zone: DeliveryZone | undefined;
  private priority: Priority = "normal";

  forOrder(rawId: string): this {
    const id = rawId.trim();
    if (id.length === 0) {
      throw new Error("Order ID is required");
    }
    this.orderId = id;
    return this;
  }

  toZone(zone: DeliveryZone): this {
    this.zone = zone;
    return this;
  }

  withPriority(priority: Priority): this {
    this.priority = priority;
    return this;
  }

  build(): ShipmentRequest {
    const { orderId, zone, priority } = this;
    if (orderId === undefined || zone === undefined) {
      throw new Error("Order and zone must be provided");
    }
    return { orderId, zone, priority };
  }
}
```

Đoạn này **có tính fluent** vì:

1. `forOrder`, `toZone` và `withPriority` là **thao tác công khai được thiết kế cho caller**.
2. Mỗi method trả `this`, cho phép diễn đạt một chuỗi cấu hình.
3. Caller không cần biết các trường nội bộ `orderId`, `zone` hoặc `priority` được lưu thế nào.
4. `build` tạo **giá trị yêu cầu mới**, kiểm tra các trường bắt buộc trước khi trả kết quả.

### 8.1. Test builder như một API, không chỉ test số dấu chấm

```ts
import { expect, it } from "vitest";
import { ShipmentRequestBuilder } from "./shipment-request";

it("tạo yêu cầu theo chuỗi fluent hợp lệ", () => {
  const request = new ShipmentRequestBuilder()
    .forOrder(" ORD-01 ")
    .toZone("remote")
    .withPriority("express")
    .build();

  expect(request).toEqual({
    orderId: "ORD-01",
    zone: "remote",
    priority: "express",
  });
});

it("dùng mức ưu tiên mặc định khi không chỉ định", () => {
  expect(new ShipmentRequestBuilder()
    .forOrder("ORD-02")
    .toZone("city")
    .build()
  ).toEqual({
    orderId: "ORD-02",
    zone: "city",
    priority: "normal",
  });
});

it("không tạo request thiếu order hoặc zone", () => {
  expect(() => new ShipmentRequestBuilder().build())
    .toThrow("Order and zone must be provided");
  expect(() => new ShipmentRequestBuilder()
    .forOrder("ORD-03")
    .build()
  ).toThrow("Order and zone must be provided");
});

it("không chấp nhận mã đơn trống", () => {
  expect(() => new ShipmentRequestBuilder().forOrder("  "))
    .toThrow("Order ID is required");
});
```

Test giả định class được export từ `shipment-request.ts`. Nó kiểm tra **hợp đồng trạng thái bắt buộc** của builder; không cần biết builder dùng trường private, Map hay object nội bộ.

### 8.2. Builder có chain đẹp vẫn có thể sai về vòng đời

Ví dụ trên dùng **mutable builder**. Nếu tái sử dụng cùng instance cho nhiều request, các option cũ có thể tồn tại:

```ts
const reused = new ShipmentRequestBuilder();

const first = reused
  .forOrder("ORD-A")
  .toZone("remote")
  .withPriority("express")
  .build();

const second = reused
  .forOrder("ORD-B")
  .toZone("city")
  .build();

console.log(first.priority);  // "express"
console.log(second.priority); // "express", không tự quay về "normal"
```

Đây không phải *Message Chains* kiểu lộ quan hệ nội bộ, nhưng là **rủi ro về mutable state và tái sử dụng**. Trong ví dụ, contract sử dụng an toàn là **tạo builder mới cho mỗi yêu cầu**, hoặc thiết kế API reset/immutable builder có vòng đời rõ nếu nhu cầu thực sự đòi tái sử dụng.

Với builder có method bất đồng bộ hoặc được chia sẻ giữa request, còn phải xét xen kẽ lời gọi. **Fluent không đồng nghĩa thread-safe, immutable hay đúng mọi thứ tự**.

### 8.3. Fluent API tốt vẫn cần cân nhắc chi phí

Không phải mọi object cần builder. Nếu chỉ có hai trường bắt buộc:

```ts
function createShipmentRequest(
  orderId: string,
  zone: DeliveryZone
): ShipmentRequest {
  if (orderId.trim().length === 0) {
    throw new Error("Order ID is required");
  }
  return {
    orderId: orderId.trim(),
    zone,
    priority: "normal",
  };
}
```

Một hàm hoặc object literal có thể đủ rõ và dễ test hơn. Chọn builder khi **nó làm hợp đồng thao tác dễ dùng hơn**, không tạo fluent API chỉ vì muốn gọi nhiều method thành một dòng.

## 9. Optional chaining, nullable graph và ý nghĩa dữ liệu

Giả sử response từ hệ thống khác có cấu trúc optional:

```ts
type ExternalOrderDto = Readonly<{
  delivery?: Readonly<{
    shippingPlan?: Readonly<{
      destination?: Readonly<{
        zone?: "city" | "remote";
      }>;
    }>;
  }>;
}>;

function zoneFromDto(
  dto: ExternalOrderDto
): "city" | "remote" {
  const zone = dto.delivery?.shippingPlan?.destination?.zone;
  if (zone === undefined) {
    throw new Error("Missing delivery zone");
  }
  return zone;
}
```

Trong **adapter/boundary** chịu trách nhiệm hiểu schema của bên ngoài, việc đọc nested DTO là hợp lý: code đang **chuyển đổi dữ liệu**, không phải truy ngẫu nhiên vào nội bộ của một domain object.

Điều quan trọng là **đóng việc hiểu schema ở boundary**. Sau khi tạo một fact/domain model đã được validate, các module pricing và workflow nên dùng hợp đồng như `zoneFromDto(dto)` hoặc `order.deliveryZone()`, thay vì ai cũng sao chép đường dẫn `dto.delivery?.shippingPlan?.destination?.zone`.

### 9.1. Optional chaining không xác minh dữ liệu runtime

`?.` chỉ bảo vệ truy cập trên giá trị nullish. Nếu JSON gửi `zone: "moon"`, TypeScript type annotation **không làm giá trị runtime thành hợp lệ**. Boundary phải kiểm tra domain:

```ts
function parseDeliveryZone(value: unknown): "city" | "remote" {
  if (value === "city" || value === "remote") {
    return value;
  }
  throw new Error("Unsupported delivery zone");
}
```

Nếu thay `zone?: "city" | "remote"` bằng `unknown` khi dữ liệu chưa tin cậy, parser này có thể được dùng để xác nhận giá trị trước khi truyền vào domain. Ví dụ `zoneFromDto` ở trên giả định DTO đã được giải mã theo schema đúng; không thay thế validation đầu vào thực.

### 9.2. Đừng giấu lỗi bằng default không được duyệt

```ts
// Có vẻ an toàn với undefined, nhưng có thể làm lệch chính sách.
const zone = dto.delivery?.shippingPlan?.destination?.zone ?? "city";
```

Nếu business không định nghĩa thiếu zone là `city`, fallback như vậy **chuyển lỗi dữ liệu thành báo giá hợp lệ giả**. Cần phân biệt:

- **Optional thật:** không có zone là trạng thái hợp lệ, caller có nhánh xử lý riêng.
- **Missing required data:** phải trả lỗi hoặc yêu cầu hoàn thiện.
- **Default được duyệt:** có policy chọn default, tên rõ, test và owner.

Đây là câu hỏi **ngữ nghĩa và hợp đồng**, không phải kỹ thuật viết code ngắn.

## 10. Law of Demeter: hướng dẫn giảm phụ thuộc, không phải luật đếm method

*Law of Demeter* thường được diễn giải là một object nên giao tiếp với những collaborator gần nó thay vì đi sâu vào “bạn của bạn”. Mục tiêu là **hạn chế tri thức về mạng lưới nội bộ** mà caller phải sở hữu.

Ví dụ:

```ts
// Caller phải biết chuỗi đối tượng.
const email = order.customer.profile.contact.email;

// Một ranh giới rõ hơn nếu tác vụ là gửi receipt tới contact đã xác nhận.
const recipient = order.receiptRecipient();
```

Giải pháp thứ hai chỉ hợp lý **nếu Order thực sự sở hữu thông tin người nhận receipt** theo contract. Nếu email hiện tại thuộc Customer service bên ngoài, việc đưa `receiptRecipient` vào Order có thể khiến Order phải biết API người dùng hoặc giữ dữ liệu không thuộc nó. Khi đó một **application service/policy** phối hợp lấy contact có thể đúng hơn.

### Những ngoại lệ và phân biệt quan trọng

| Trường hợp | Cách đọc khuyến nghị |
| --- | --- |
| Fluent API trả cùng builder hoặc stage hợp lệ | Không đánh giá bằng số method; xem hợp đồng, vòng đời, side effect. |
| Pipeline `filter().map().reduce()` | Đánh giá tính rõ, việc đọc nhiều lần và mutation trong callback, không tự gán nhãn Message Chains. |
| Adapter đọc JSON/DTO/ORM theo schema | Truy cập lồng nhau có thể là **nhiệm vụ chính** ở boundary. |
| Domain object liên tục bị mổ xẻ từ nhiều service | Dấu hiệu mạnh hơn về lộ cấu trúc; cân nhắc API theo ý định. |
| Policy cần facts từ nhiều entity | Đặt policy ở đúng owner của quy tắc, không ép mọi thứ vào entity. |
| Một pass-through method chỉ có tác dụng đổi tên getter | Cân nhắc nguy cơ **Middle Man** và độ ổn định thực của abstraction. |

Vì vậy, *Law of Demeter* là **heuristic về coupling**, không phải yêu cầu “mỗi dòng chỉ được có một dấu chấm”.

## 11. Khi refactor Message Chains có thể tạo smell mới

Không nên chỉ nhìn vào code sau và thấy chuỗi ngắn hơn là kết luận tốt hơn.

### 11.1. Middle Man

```ts
// Trước:
order.customer.profile.contact.email;

// Sau:
order.email();
```

Nếu Order không sở hữu email và `email()` chỉ chuyển tiếp từng tầng, rủi ro không biến mất: **coupling có thể chuyển vào Order**, biến Order thành bộ ủy quyền cho mọi nơi khác. Có giá trị che cấu trúc **khi method biểu đạt ý định quan trọng và ổn định**, không phải khi tạo getter mới cho từng field.

### 11.2. Feature Envy ngược

Nếu `Order.shippingFeeVnd()` cần đọc Customer tier, Campaign, Carrier zone và giá qua nhiều đối tượng khác, việc đẩy hết tính phí vào Order để caller chỉ dùng một method có thể khiến **Order quá quan tâm dữ liệu của nơi khác**. Một policy đọc facts được cấp có chủ đích thường hợp lý hơn.

### 11.3. Long Parameter List và Primitive Obsession

Che chuỗi bằng một method:

```text
order.quoteShipping(
  customerTier,
  campaignCode,
  zone,
  provider,
  taxMode,
  currency,
  ...
);
```

Đây là **phác thảo lời gọi**, trong đó `...` tượng trưng cho các tham số khác, không phải ví dụ TypeScript để thực thi. Dù caller không còn dùng chuỗi property, API mới có thể chứa quá nhiều quyết định không thuộc Order. Nên thiết kế **input/policy với một trách nhiệm**, chứ không dồn hết dữ liệu sang một method.

### 11.4. Duplicate Code và Shotgun Surgery

Nếu mỗi caller tự viết `order.customer.profile.contact.email` rồi tự xử lý thiếu dữ liệu, việc đổi model gây sửa hàng loạt. Nhưng **không nên trích xuất một hàm tiện ích chung vô nghĩa chỉ để cắt chuỗi**:

```ts
type LegacyOrderLike = Readonly<{
  customer: Readonly<{
    profile: Readonly<{
      contact: Readonly<{ email: string }>;
    }>;
  }>;
}>;

function getDeepEmail(order: LegacyOrderLike): string {
  return order.customer.profile.contact.email;
}
```

`LegacyOrderLike` là kiểu minh họa một cấu trúc sâu. Bản thân hàm vẫn cần được đặt trong module sở hữu quan hệ hoặc ở adapter có trách nhiệm rõ. Đặt trong `GlobalUtils` mà nhiều layer import có thể làm coupling khó thấy chứ không mất.

### 11.5. Thay đổi contract ngoài ý muốn

Nếu trước đây `order.customer?.profile?.contact?.email` trả `undefined` khi không có contact, còn `order.receiptRecipient()` mới ném lỗi hoặc trả email mặc định, đây là **thay đổi hành vi**, không chỉ là Hide Delegate. Cần viết rõ hợp đồng nullable, lỗi, default và test thay vì coi hai biểu thức tương đương.

## 12. Chọn kỹ thuật refactoring đúng vai trò

| Quan sát | Lựa chọn có thể thử | Điều kiện cần kiểm chứng |
| --- | --- | --- |
| Nhiều caller đi sâu vào cùng cấu trúc nội bộ để lấy một fact nghiệp vụ | **Hide Delegate** qua API có tên theo ý định | Object/module owner thực sự sở hữu fact; giảm coupling tổng thể. |
| Một phép tính dựa chủ yếu trên dữ liệu/định luật của một object | **Move Function/Method** đến owner hoặc module domain | Không kéo thêm hạ tầng hoặc chính sách ngoài owner. |
| Chain truy cập vào DTO của vendor tại nhiều chỗ | **Adapter/Mapper**, parse dữ liệu ở boundary | Giữ contract ngoài, validate runtime, trả dữ liệu nội bộ rõ. |
| Nhiều caller phải hiểu tập dữ liệu con | **Encapsulate Collection / query method** theo domain | Không trả mutable collection rồi vẫn để caller sửa tùy ý. |
| Một policy đọc nhiều đối tượng | **Domain service/policy** nhận facts | Có một lý do thay đổi chung và test theo các biến thể thật. |
| Fluent builder khó dùng vì trạng thái bắt buộc | **Step builder / validation / constructor** phù hợp | Không có trạng thái không hợp lệ, không tạo phức tạp thừa. |
| Fluent builder bị tái sử dụng và rò option | **Builder theo lượt** hoặc immutable builder nếu cần | Test reuse/concurrency và semantics của `build`. |
| Một object trở thành tập hợp getter chuyển tiếp | **Remove Middle Man** hoặc thiết kế lại boundary | Giữ những method mang ý nghĩa thật, tránh pass-through máy móc. |

**Không phải chain nào cũng cần sửa.** Nếu một pipeline thuần rõ ràng hoặc DSL đã có hợp đồng tốt, hãy để nó yên. Nếu một adapter bắt buộc hiểu schema vendor, thay đổi nó có thể làm mất ranh giới cần thiết.

## 13. Kiểm chứng bằng lịch sử thay đổi và chỉ số

Các công cụ phân tích tĩnh có thể hỗ trợ tìm chuỗi sâu, nhưng khó phân biệt ý định nghiệp vụ.

| Tín hiệu | Giá trị điều tra | Giới hạn |
| --- | --- | --- |
| Số tầng truy cập liên tiếp | Khoanh vùng nơi caller biết nhiều đối tượng trung gian. | Không có ngưỡng “4 dấu chấm là smell”. |
| Số caller lặp lại cùng đường truy cập | Gợi ý tri thức cấu trúc bị phân tán. | DTO public có thể được dùng đúng schema ở nhiều chỗ. |
| Số file phải đổi khi model đổi | Bằng chứng coupling và nguy cơ *Shotgun Surgery*. | Một thay đổi nghiệp vụ lớn có thể hợp lý khi sửa nhiều file. |
| Số chuỗi `?.`, `??` với fallback khác nhau | Có thể có semantics về missing data không thống nhất. | Một số optional thật cần xử lý tại caller. |
| Số method chỉ forward getter | Nguy cơ *Middle Man*. | Một façade ổn định phục vụ contract ngoài vẫn có giá trị. |
| Lịch sử bug vì đổi quan hệ object | Thể hiện chi phí thực của lộ cấu trúc. | Không có bug report không có nghĩa coupling bằng 0. |
| Test phụ thuộc cách dựng nested fixture | Dấu hiệu test biết quá nhiều nội bộ. | Test domain/integration đôi khi cần mô hình thật. |
| Đường đi để debug một yêu cầu | Fluent API có diễn đạt ý định hay giấu quá nhiều trạng thái? | Cần quan sát use case, không chỉ tính chiều dài dòng. |

Một phép đo hữu ích là **đổi cấu trúc nội bộ tại một nơi và xem có bao nhiêu caller bị ảnh hưởng**. Nếu `Order.deliveryZone()` giữ nguyên và chỉ mã bên trong Order sửa, ranh giới đã có giá trị. Nhưng nếu để làm vậy phải thêm 20 pass-through method, cần xem xét lại thiết kế tổng thể.

## 14. Quy trình quyết định

```mermaid
flowchart TD
    A["Gặp chuỗi nhiều lời gọi / thuộc tính"] --> B["Xác định chain đang làm gì"]
    B --> C{"Thao tác theo public fluent/DSL contract?"}
    C -- "Có" --> D["Kiểm tra thứ tự, state builder, lỗi, test"]
    C -- "Không" --> E{"Đang chuyển đổi dữ liệu ở boundary?"}
    E -- "Có" --> F["Giữ traversal trong adapter và validate schema"]
    E -- "Không" --> G["Xem nguồn dữ liệu, owner và lý do thay đổi"]
    G --> H{"Caller biết cấu trúc nội bộ không cần thiết?"}
    H -- "Không" --> I["Giữ; không refactor vì số dấu chấm"]
    H -- "Có" --> J["Chọn API theo ý định, Move Function hoặc Policy"]
    J --> K["Đánh giá nguy cơ Middle Man/Feature Envy"]
    D --> L["Test và kiểm chứng hành vi"]
    F --> L
    I --> L
    K --> L
    L --> M["So diff, kiểm tra contract và dừng khi đủ"]
```

### Các bước áp dụng khi review

1. **Ghi lại chuỗi và mục đích sử dụng.** Caller cần “khu vực giao” hay “địa chỉ của Customer hiện tại” hay “cấu hình một request”?
2. **Phân loại:** traversal quan hệ, fluent API/DSL, pipeline tập dữ liệu, adapter DTO hay một phép kết hợp nhiều domain objects.
3. **Xác định owner và boundary.** Ai chịu trách nhiệm giữ fact hợp lệ, ai thay schema và ai phải hiểu nội bộ?
4. **Đọc các caller và lịch sử.** Có cùng đường truy cập bị sao chép? Những lần thay cấu trúc đã khiến bao nhiêu nơi sửa?
5. **Đánh giá nullable và lỗi.** Chuỗi hiện có fallback hợp lệ hay đang giấu missing data?
6. **Viết characterization tests.** Kết quả, điều kiện biên, lỗi, side effect, nơi sử dụng và public API.
7. **Chọn thay đổi nhỏ.** Có thể tập trung một fact trong domain module, thêm một method hẹp hoặc đóng traversal trong adapter.
8. **Kiểm tra smell mới.** Có làm entity biết policy/hạ tầng không? Có tạo Middle Man hoặc một builder nhiều trạng thái?
9. **Chạy typecheck/test và đọc diff.** Với DTO/serialization/public exports, cần contract tests theo mức rủi ro.
10. **Dừng khi ranh giới có ích đã rõ.** Không xóa pipeline/DSL đang tốt chỉ vì nó dài.

## 15. Bài tập thực hành: đơn hàng, voucher và API tạo yêu cầu

Một hệ thống có cả **chuỗi đọc dữ liệu** và **chuỗi xây dựng request**:

```ts
type VoucherStatus = "active" | "expired";

type Voucher = Readonly<{
  code: string;
  status: VoucherStatus;
}>;

type OrderDto = Readonly<{
  id: string;
  marketing: Readonly<{
    promotion: Readonly<{
      voucher: Voucher | null;
    }>;
  }>;
}>;

function voucherCode(order: OrderDto): string | null {
  return order.marketing.promotion.voucher?.code ?? null;
}

const request = new ShipmentRequestBuilder()
  .forOrder("ORD-EXERCISE")
  .toZone("city")
  .withPriority("normal")
  .build();
```

Giả định sản phẩm:

- `OrderDto` là **schema bên ngoài** do hệ thống marketing gửi; khi voucher `null`, không có mã voucher.
- Không được tính voucher hết hạn là voucher hợp lệ; caller cần biết trạng thái.
- Hệ thống logistics chỉ cần `orderId`, `zone` và `priority` để dựng `ShipmentRequest`.
- Ở phần bài tập, việc quyết định voucher có áp dụng được hay không **thuộc policy áp dụng khuyến mại**, không thuộc API gửi hàng.

### Câu hỏi

1. Trong hai chuỗi, chuỗi nào là **fluent API**? Chuỗi nào đi sâu qua quan hệ của DTO?
2. Việc đọc `order.marketing.promotion.voucher` có luôn là Feature Envy hoặc Message Chains cần sửa không? Ranh giới nào sẽ làm thay đổi kết luận?
3. Nếu năm service khác cùng đọc `order.marketing.promotion.voucher?.code`, rồi marketing đổi schema sang `benefits.voucher`, nên chọn kỹ thuật gì?
4. Có nên thêm `order.voucherCode()` vào **mọi** đối tượng Order chỉ để ngắn hơn? Khi nào nó có ý nghĩa, khi nào thành Middle Man?
5. Vì sao `voucherCode` ở snippet chỉ trả mã nhưng **không chứng minh voucher còn hiệu lực**?
6. Viết hàm parse/fact hợp lệ trả `string | null` khi voucher active, và test cho active, expired, null.
7. Nếu builder dùng chung giữa hai lượt gửi hàng, cần kiểm tra điều gì khi lượt thứ nhất đặt `express` còn lượt thứ hai không chỉ định priority?
8. Nếu người học đổi `?? null` thành `?? "WELCOME"` chỉ để tránh null, đó có phải refactoring bảo toàn hành vi không?

### Hướng giải

**Câu 1–2:** Chuỗi `new ShipmentRequestBuilder().forOrder(...).toZone(...).withPriority(...).build()` là fluent API biểu diễn các bước hợp đồng. `order.marketing.promotion.voucher` là traversal qua DTO. Nếu nằm trong **adapter marketing** đang chuyển đổi schema ngoài, traversal ấy có thể đúng vai trò; nếu nằm rải trong các domain services, coupling tới schema marketing là điều cần giảm.

**Câu 3:** Đặt việc chuyển đổi ở **một adapter/module sở hữu dữ liệu marketing**, trả một fact nội bộ đã validate. Khi schema ngoài đổi, thay adapter và test contract; các nơi dùng fact không cần biết mọi tầng của DTO.

**Câu 4:** Nếu Order là **domain object sở hữu voucher đã áp dụng cho đơn** và `appliedVoucherCode()` có ngữ nghĩa ổn định, method đó có giá trị. Nếu Order chỉ đang chuyển tiếp cây đối tượng của marketing service, thêm getter cho mọi trường là một dạng Middle Man; adapter hoặc policy riêng có thể đúng hơn.

**Câu 5–6:** Hàm `voucherCode` cũ chỉ kiểm tra voucher tồn tại, không kiểm tra `status`. Một hàm rõ ý định:

```ts
function activeVoucherCode(order: OrderDto): string | null {
  const voucher = order.marketing.promotion.voucher;
  return voucher !== null && voucher.status === "active"
    ? voucher.code
    : null;
}
```

Đoạn này tách **fact voucher còn active** khỏi cấu trúc DTO trong một nơi. Nó giả định `status` đã được validate theo schema; tính hiệu lực thật có thể còn phụ thuộc thời gian, merchant, giới hạn sử dụng và policy khác.

```ts
import { expect, it } from "vitest";
import { activeVoucherCode } from "./marketing-adapter";

function dtoWithVoucher(voucher: Voucher | null): OrderDto {
  return {
    id: "ORD-TEST",
    marketing: { promotion: { voucher } },
  };
}

it("trả mã với voucher active", () => {
  expect(activeVoucherCode(dtoWithVoucher({
    code: "SAVE10", status: "active",
  }))).toBe("SAVE10");
});

it("không coi voucher expired là active", () => {
  expect(activeVoucherCode(dtoWithVoucher({
    code: "OLD10", status: "expired",
  }))).toBeNull();
});

it("voucher null trả null", () => {
  expect(activeVoucherCode(dtoWithVoucher(null))).toBeNull();
});
```

Ví dụ test giả định các type và hàm được export từ module adapter khi đưa vào dự án thật. **Không nên đọc JSON chưa validate và gắn type `OrderDto` rồi xem như dữ liệu runtime chắc chắn hợp lệ.**

**Câu 7:** Builder trong ví dụ là **mutable**. Nếu tái sử dụng, `priority` có thể vẫn là `express` ở lượt hai. Tạo builder mới cho mỗi request, hoặc thiết kế reset/immutable builder theo hợp đồng và test vòng đời. Đây là lỗi state, **không phải bằng chứng rằng mọi fluent chain là Message Chains**.

**Câu 8:** Thay `null` bằng `"WELCOME"` là **thay đổi quy tắc**: một đơn không có voucher bị gán mã mới. Phải có yêu cầu và acceptance test riêng, không gộp vào refactoring nhằm giảm chuỗi quan hệ.

## 16. Checklist: chuỗi thao tác hợp lệ hay lộ cấu trúc?

1. **Chuỗi đang xây thao tác hay điều hướng quan hệ?** Có nhìn được mục đích nghiệp vụ từ tên method không?
2. **Đây có phải fluent API/DSL với hợp đồng công khai không?** Các bước có được tài liệu hóa và test thứ tự?
3. **Có phải pipeline biến đổi tập dữ liệu không?** Có side effect, đọc nhiều lần hoặc trung gian lớn cần kiểm tra?
4. **Caller có biết những object trung gian mà nó không nên biết không?** Điều này có làm thay đổi nhiều nơi khi model đổi?
5. **Đối tượng nguồn là domain model hay DTO/schema ngoài?** Traversal thuộc adapter hay đã lan sang business logic?
6. **Fact nào caller thực sự cần?** Có thể công bố một API theo **ý nghĩa** thay vì một getter cho từng tầng?
7. **Owner của fact hoặc bất biến có rõ không?** Có vô tình đưa policy liên nhiều đối tượng vào một entity?
8. **Hide Delegate có tạo Middle Man không?** Một method có trách nhiệm hay hàng chục forwarding getters?
9. **Optional chaining có đang che thiếu dữ liệu không?** Default có được phê duyệt, hay chỉ để tránh lỗi?
10. **Runtime validation được đặt đúng boundary chưa?** TypeScript type không tự kiểm tra JSON ngoài.
11. **Public contract có được bảo vệ không?** Từ DTO sang class có tác động serialization, ORM hoặc API không?
12. **Fluent builder có an toàn về trạng thái không?** Có reset, reuse, concurrency và validation cho `build`?
13. **Test đã bao phủ điều kiện biên và lỗi chưa?** Kết quả giá, thiếu dữ liệu, option mặc định và thứ tự thao tác?
14. **Refactor làm giảm số nơi biết cấu trúc hay chỉ chuyển coupling?** Có bằng chứng từ caller và diff thực tế?
15. **Có làm phát sinh smell khác?** Feature Envy ngược, Middle Man, Large Class, Long Parameter List hoặc tổng quát hóa sớm?
16. **Đã biết khi nào dừng chưa?** Không sửa fluent API/pipeline đang rõ chỉ để giảm dấu chấm.

**Kết luận:** Một chuỗi thao tác của **fluent API** diễn đạt cách sử dụng một hợp đồng có chủ đích; một **Message Chain đáng nghi** buộc caller hiểu mạng lưới quan hệ bên trong để đạt một mục đích mà nó không nên sở hữu. Hãy đánh giá **ý định, owner, boundary, lý do thay đổi và hành vi quan sát được** thay vì đếm dấu chấm. Dùng Hide Delegate hoặc hàm domain/adapter để tập trung tri thức khi thực sự giảm coupling; giữ policy ở đúng nơi, tránh tạo Middle Man; đồng thời kiểm tra vòng đời builder và ngữ nghĩa của optional chaining. Một refactor tốt không chỉ làm chuỗi ngắn hơn, mà khiến **thay đổi bên trong ít lan ra ngoài hơn** trong khi hợp đồng vẫn được bảo vệ bằng test.
