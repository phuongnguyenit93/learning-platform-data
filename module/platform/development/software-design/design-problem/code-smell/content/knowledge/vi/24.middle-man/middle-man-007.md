# Nhận diện sự đánh đổi giữa ẩn quan hệ cộng tác và quá nhiều chuyển tiếp

Một service báo phí giao hàng cần biết **khu vực giao của đơn**. Ta có thể viết `order.shipment.destination.zone`, nhưng cách ấy buộc service hiểu ba tầng cấu trúc bên trong. Để “tuân thủ Law of Demeter”, một nhóm bổ sung `order.shippingZone()`. Sau đó lần lượt xuất hiện `order.shippingCity()`, `order.shippingPostalCode()`, `order.trackingCode()`, `order.carrierName()`, `order.trackingStatus()`. Cuối cùng, `Order` chứa cả một danh sách method chỉ chuyển lời gọi đến `Shipment` mà không còn làm rõ bất kỳ trách nhiệm nào.

**Che quan hệ cộng tác giúp giảm coupling, nhưng che quá nhiều có thể tạo một lớp trung gian dư thừa.** Đây là sự đánh đổi cốt lõi của code smell **Middle Man** (*Trung gian dư thừa*). Bài học này không cổ vũ xóa mọi phương thức chuyển tiếp: một façade có hợp đồng ổn định, một cổng xác thực, hoặc một adapter tương thích có thể đáng giữ dù implementation chỉ vài dòng.

Trong chương **Trung gian dư thừa** thuộc mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, chúng ta học cách **“Nhận diện sự đánh đổi giữa ẩn quan hệ cộng tác và quá nhiều chuyển tiếp”**. Mục đích của mô-đun là nhận diện các code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* bằng ngữ cảnh, test và bằng chứng, rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

**Sau bài học**, người học có thể phân biệt *delegation có giá trị* với *pass-through dư thừa*; nhận ra lúc **Hide Delegate** hữu ích và lúc **Remove Middle Man** thích hợp; kiểm chứng mức ảnh hưởng tới caller, API và side effect; thiết kế ranh giới ổn định mà không tạo hàng loạt getter; và biết khi nào **nên giữ** một trung gian dù method chỉ chuyển tiếp.

## 1. Middle Man là gì — và không phải là gì?

**Middle Man** là dấu hiệu một class, service hoặc lớp API trở thành nơi **chuyển tiếp phần lớn yêu cầu sang một collaborator** mà bản thân không sở hữu hợp đồng, tri thức hay trách nhiệm bổ sung đủ rõ. Caller tưởng giao tiếp với một owner nhưng thực tế chỉ đi qua một lớp mỏng để tới nơi xử lý thật.

Ví dụ:

```ts
class Customer {
  constructor(readonly email: string) {}

  contactEmail(): string {
    return this.email;
  }
}

class CustomerFacade {
  constructor(private readonly customer: Customer) {}

  getEmail(): string {
    return this.customer.contactEmail();
  }
}
```

Nếu `CustomerFacade` chỉ tồn tại để chuyển tiếp một getter và các caller nội bộ **đã có thể dùng Customer đúng ranh giới**, façade có thể không đáng chi phí. Nhưng nếu façade là **API công khai đã cam kết**, bảo vệ dữ liệu nhạy cảm hoặc chuyển đổi giao thức, việc nó có một dòng forwarding không đủ để kết luận nên xóa.

### Những khái niệm phải tách bạch

| Khái niệm | Ý nghĩa | Câu hỏi quan trọng |
| --- | --- | --- |
| **Delegation (ủy quyền)** | Một đối tượng giao một việc cho collaborator phù hợp hơn. | Việc được giao có owner rõ và có hợp đồng không? |
| **Hide Delegate** | Giấu quan hệ nội bộ để caller dùng API theo ý định. | Caller có bớt phụ thuộc vào cấu trúc bên trong không? |
| **Middle Man** | Một lớp chuyển tiếp nhiều lời gọi mà giá trị ranh giới không tương xứng. | Nó có đảm bảo bất biến, policy, quyền truy cập hoặc tương thích gì không? |
| **Remove Middle Man** | Bỏ bớt tầng chuyển tiếp không còn tạo giá trị. | Caller sẽ nhận dependency trực tiếp nào, và coupling có tăng không? |
| **Facade** | Cung cấp một bề mặt sử dụng ổn định, thường che subsystem phức tạp. | Nó có thật sự giảm trách nhiệm/tri thức của caller không? |
| **Adapter** | Chuyển đổi giữa hai hợp đồng/giao thức khác nhau. | Nếu bỏ đi, dependency giữa hai hệ thống có bị lộ không? |
| **Application service** | Điều phối use case, thứ tự gọi và side effect. | Có orchestration thật hay chỉ gọi ngay một method khác? |

**Một method forwarding không tự động là smell.** Cần đánh giá **toàn bộ vai trò của trung gian**, mức coupling trước/sau, người tiêu thụ API và chi phí thay đổi thực tế.

## 2. Vì sao trước đó ta lại muốn che quan hệ cộng tác?

Giả sử `Order` liên kết với `Shipment` và `Shipment` có `Destination`. Caller cần biết khu vực:

```ts
const zone = order.shipment.destination.zone;
```

Nếu `shipment` và `destination` là **chi tiết tổ chức nội bộ**, caller đã phụ thuộc vào các mối quan hệ không thuộc nhiệm vụ của nó. Khi đổi `Order.shipment.destination` thành `Order.fulfillment.deliveryAddress`, tất cả nơi đọc đường này có thể bị ảnh hưởng.

Một API theo ý định có thể tốt hơn:

```ts
const zone = order.deliveryZone();
```

`deliveryZone()` có thể diễn đạt **fact nghiệp vụ “khu vực giao đã chốt trên đơn”**. Caller không cần biết bên trong Order lưu nó thế nào. Đây là **Hide Delegate** có giá trị nếu **Order thực sự sở hữu fact ấy**.

Tuy nhiên, từ một method hữu ích đến hàng chục getter chuyển tiếp là một bước rất ngắn nếu đội ngũ áp dụng quy tắc “không bao giờ được truy cập object con” theo nghĩa máy móc.

### Sự căng kéo giữa hai hướng refactoring

```mermaid
flowchart LR
    A["Caller biết đường Order → Shipment → Destination"] --> B["Hide Delegate"]
    B --> C["Caller dùng API ý nghĩa của Order"]
    C --> D{"API có phình thành nhiều getter chuyển tiếp?"}
    D -- "Không" --> E["Giữ ranh giới có ích"]
    D -- "Có" --> F["Đánh giá Middle Man"]
    F --> G["Remove Middle Man từng phần / nhóm API / giao đúng owner"]
    G --> H["Kiểm tra coupling và hợp đồng mới"]
```

**Đây không phải hai quy tắc đối nghịch tuyệt đối.** Cả Hide Delegate và Remove Middle Man đều muốn **đặt tri thức và trách nhiệm ở đúng nơi**. Chúng chỉ tối ưu những chi phí khác nhau: một bên giảm hiểu biết về quan hệ nội bộ; bên kia giảm số tầng và số method không có giá trị.

## 3. Dấu hiệu đáng điều tra của một trung gian dư thừa

Một số tín hiệu xuất hiện trong code review:

| Dấu hiệu | Giả thuyết | Cần xác minh |
| --- | --- | --- |
| Nhiều method chỉ `return collaborator.getX()` | Lớp chủ yếu forward getter. | Lớp có public contract, kiểm soát quyền hoặc bảo vệ compatibility không? |
| Thêm field trên collaborator đòi thêm method tương ứng trên trung gian | API phình theo cấu trúc bên trong. | Caller có thật sự cần field đó hay có thể dùng một projection đúng trách nhiệm? |
| Debug phải đi qua 3–4 lớp không biến đổi dữ liệu | Có độ gián tiếp dư thừa. | Mỗi tầng có lý do vận hành, tracing, retry, policy hoặc DI không? |
| Hai class luôn thay đổi method theo cặp | Coupling giữa façade và collaborator. | Façade có đang cung cấp hợp đồng ổn định cho consumer ngoài không? |
| Caller phải chờ trung gian bổ sung wrapper cho mọi thao tác của collaborator | Trung gian đang che API một cách cơ học. | Caller có nên làm việc trực tiếp với collaborator ở boundary đó? |
| Một controller gọi service A, A gọi service B, B gọi service C với cùng args | Chuỗi forwarding hành vi. | Có owner nào kiểm tra quyền, transaction hoặc orchestration thật không? |
| Một class có rất ít logic nhưng rất nhiều method | Có nguy cơ *Middle Man*. | Đừng chỉ đếm dòng — điều khoản API, bảo mật và versioning vẫn là giá trị thật. |

Không có ngưỡng “hơn 50% method chuyển tiếp là smell”. Một façade ổn định thường **cố ý** có nhiều method ít code; một wrapper có **chỉ một method** cũng có thể vô ích nếu không rõ lý do tồn tại. Hãy hỏi **nếu bỏ lớp này thì điều gì tốt lên, điều gì xấu đi và ai phải thay đổi?**

## 4. Ca xuyên suốt: Order chuyển tiếp quá nhiều thông tin Shipment

Giả sử một hệ thống checkout đang hỗ trợ:

1. Mỗi đơn có **một Shipment** đã gắn với đơn, và `Destination` là snapshot nơi giao đã chốt.
2. `Destination.zone` nhận `city` hoặc `remote`, dùng cho phí giao hàng tiêu chuẩn.
3. Nếu số tiền sau giảm giá từ **500.000đ** trở lên, miễn phí; dưới ngưỡng, `city` là **25.000đ**, `remote` là **45.000đ**.
4. Màn hình theo dõi hiển thị **hãng vận chuyển, mã theo dõi, trạng thái, thành phố và mã bưu chính**.
5. Dữ liệu trong ví dụ đã được validate khi khởi tạo; `TrackingData` là **snapshot** tại thời điểm tạo object, không tự đồng bộ từ hãng vận chuyển.
6. Các method đang là API **nội bộ**, chưa có consumer bên ngoài repository. Nếu là public SDK, quyết định migration sẽ khác.

### 4.1. Các kiểu dữ liệu chung

```ts
type DeliveryZone = "city" | "remote";
type TrackingStatus = "created" | "in_transit" | "delivered";

type Destination = Readonly<{
  zone: DeliveryZone;
  city: string;
  postalCode: string;
}>;

type TrackingData = Readonly<{
  carrierName: string;
  code: string;
  status: TrackingStatus;
}>;

type ShipmentData = Readonly<{
  destination: Destination;
  tracking: TrackingData;
}>;

type TrackingCard = Readonly<{
  orderId: string;
  carrierName: string;
  trackingCode: string;
  status: TrackingStatus;
  destinationText: string;
}>;
```

### 4.2. Phiên bản trước: Order có sáu getter chỉ chuyển tiếp

```ts
export class OrderWithForwarders {
  constructor(
    readonly id: string,
    readonly amountAfterDiscountVnd: number,
    private readonly shipment: ShipmentData
  ) {}

  shippingZone(): DeliveryZone {
    return this.shipment.destination.zone;
  }

  shippingCity(): string {
    return this.shipment.destination.city;
  }

  shippingPostalCode(): string {
    return this.shipment.destination.postalCode;
  }

  carrierName(): string {
    return this.shipment.tracking.carrierName;
  }

  trackingCode(): string {
    return this.shipment.tracking.code;
  }

  trackingStatus(): TrackingStatus {
    return this.shipment.tracking.status;
  }
}

export function shippingFeeBefore(order: OrderWithForwarders): number {
  if (order.amountAfterDiscountVnd >= 500_000) return 0;
  return order.shippingZone() === "city" ? 25_000 : 45_000;
}

export function trackingCardBefore(
  order: OrderWithForwarders
): TrackingCard {
  return {
    orderId: order.id,
    carrierName: order.carrierName(),
    trackingCode: order.trackingCode(),
    status: order.trackingStatus(),
    destinationText:
      order.shippingCity().trim()
      + " (" + order.shippingPostalCode().trim() + ")",
  };
}
```

**Quan sát:** `shippingFeeBefore` chỉ thực sự cần **khu vực giao**. `trackingCardBefore` muốn **một tập thông tin theo dõi có cùng mục đích** nhưng phải gọi năm getter khác nhau. `OrderWithForwarders` trở thành danh sách các trường lẻ của `Shipment` dưới tên method mới.

Nếu Shipment đổi `tracking.code` thành `tracking.number`, phải sửa getter `trackingCode` trên Order; nếu thêm tracking provider, lại thêm forwarding getter cho từng chi tiết. Dữ liệu có thể không bị rò trực tiếp ra ngoài, nhưng **API của Order bắt đầu phản chiếu toàn bộ cấu trúc Shipment**.

### 4.3. Tại sao không xóa cả sáu getter ngay?

Hai loại consumer đang có **mục tiêu khác nhau**:

- **Pricing** cần một fact có ý nghĩa của đơn: **khu vực giao đã chốt**.
- **Tracking UI** cần một projection về **trạng thái giao hàng**; nó có thể thuộc một tracking query hoặc một API tổng hợp read-model.

Nếu xóa tất cả getter rồi bắt caller viết `order.shipment.destination.zone` và `order.shipment.tracking.code`, ta có thể **khôi phục Message Chains** ban đầu. Điều cần giảm là **số lần forward không mang ý nghĩa**, đồng thời vẫn giữ **một ranh giới thuận lợi cho từng nhiệm vụ**.

## 5. Cách giảm Middle Man mà không làm lộ cấu trúc

Một hướng nhỏ là thay nhiều getter lẻ bằng **một vài operation theo ý định**, còn logic chi tiết ở đúng owner.

### 5.1. Shipment cung cấp thông tin theo trách nhiệm của nó

```ts
export type TrackingOverview = Readonly<{
  carrierName: string;
  trackingCode: string;
  status: TrackingStatus;
  city: string;
  postalCode: string;
}>;

export class Shipment {
  constructor(
    private readonly destination: Destination,
    private readonly tracking: TrackingData
  ) {}

  deliveryZone(): DeliveryZone {
    return this.destination.zone;
  }

  trackingOverview(): TrackingOverview {
    return {
      carrierName: this.tracking.carrierName,
      trackingCode: this.tracking.code,
      status: this.tracking.status,
      city: this.destination.city,
      postalCode: this.destination.postalCode,
    };
  }
}
```

`trackingOverview()` là một **read-model hẹp**: nó tạo object mới chứa các **chuỗi và giá trị primitive**, không đưa tham chiếu mutable tới toàn bộ Shipment ra ngoài. Nó phù hợp với giả định UI cần một ảnh chụp trạng thái. Nếu có hệ thống theo dõi thời gian thực, vòng đời và độ mới của dữ liệu cần được định nghĩa riêng; không nên tự cho rằng snapshot này luôn mới nhất.

### 5.2. Order giữ lại một ranh giới có ý nghĩa, không phát lại mọi getter

```ts
export class Order {
  constructor(
    readonly id: string,
    readonly amountAfterDiscountVnd: number,
    private readonly shipment: Shipment
  ) {}

  // Fact nghiệp vụ đã chốt với Order.
  deliveryZone(): DeliveryZone {
    return this.shipment.deliveryZone();
  }

  // Một projection gắn với Shipment của Order, không phải 5 getter lẻ.
  trackingOverview(): TrackingOverview {
    return this.shipment.trackingOverview();
  }
}

export function shippingFeeVnd(order: Order): number {
  if (order.amountAfterDiscountVnd >= 500_000) return 0;
  return order.deliveryZone() === "city" ? 25_000 : 45_000;
}

export function trackingCard(order: Order): TrackingCard {
  const details = order.trackingOverview();
  return {
    orderId: order.id,
    carrierName: details.carrierName,
    trackingCode: details.trackingCode,
    status: details.status,
    destinationText:
      details.city.trim() + " (" + details.postalCode.trim() + ")",
  };
}
```

Đây là **phiên bản thay thế** của mô hình mục 4. `Order` vẫn có hai method chuyển tiếp, nhưng chúng tương ứng với **hai nhu cầu giao tiếp có ý nghĩa** của các caller đang chỉ giữ Order. `trackingCard` là phần trình bày, nên còn quyết định cách tạo `destinationText`; không ép quy tắc hiển thị vào mô hình Order.

**Đừng coi “giảm sáu getter xuống hai” là điểm tốt tự thân.** Thiết kế này chỉ đáng giữ nếu Order thực sự sở hữu snapshot giao hàng và các caller cần một **API Order ổn định**. Nếu tracking controller đã có Shipment hoặc một query service riêng, có thể **bỏ cả `Order.trackingOverview()`**, gọi collaborator tại boundary ấy thay vì tạo một forwarder không cần thiết. Chúng ta sẽ phân tích lựa chọn này ở mục 7.

### 5.3. Điều gì thực sự thay đổi?

| Mối quan tâm | Trước | Sau |
| --- | --- | --- |
| Pricing lấy khu vực | `order.shippingZone()` | `order.deliveryZone()` — tên theo fact của đơn |
| Tracking UI lấy dữ liệu | Gọi năm getter riêng trên Order | Nhận một `TrackingOverview` có contract rõ |
| Order biết chi tiết tracking | Trực tiếp đọc từng trường tracking | Giao cho `Shipment.trackingOverview()` |
| Caller biết graph Shipment | Không cần biết, nhờ nhiều getter | Vẫn không cần biết, nhờ API hẹp |
| Thay cấu trúc `Shipment.tracking` | Có thể sửa nhiều getter trong Order | Thường chỉ sửa nội bộ Shipment và mapping |
| Số điểm phải kiểm thử | Nhiều forwarding getter riêng | Một số hành vi theo ý định và integration |

**Giới hạn:** đổi tên/chữ ký từ API cũ sang API mới là **thay đổi bề mặt API**. Với caller nội bộ có thể cập nhật cùng PR; với consumer public cần kế hoạch tương thích. Không nói đây là refactor bảo toàn tất cả hợp đồng nếu không xét consumers.

## 6. Test trước và sau: giữ đúng kết quả, không kiểm tra số getter

Test quan trọng nhất phải bảo vệ **hợp đồng quan sát được**: tiền, dữ liệu theo dõi, thứ tự/format và khả năng đọc mà không mutate input. Đếm method chuyển tiếp không phải assertion nghiệp vụ.

### 6.1. Bộ test cho mô hình mới

```ts
import { expect, it } from "vitest";
import { Order, Shipment, shippingFeeVnd, trackingCard } from "./shipping";

function makeOrder(
  zone: "city" | "remote",
  amountAfterDiscountVnd: number
): Order {
  const shipment = new Shipment(
    { zone, city: " Hue ", postalCode: " 530000 " },
    {
      carrierName: "ParcelOne",
      code: "TRACK-01",
      status: "in_transit",
    }
  );
  return new Order("ORD-01", amountAfterDiscountVnd, shipment);
}

it("giữ mức phí remote khi dưới ngưỡng", () => {
  expect(shippingFeeVnd(makeOrder("remote", 499_999)))
    .toBe(45_000);
});

it("giữ mức phí city khi dưới ngưỡng", () => {
  expect(shippingFeeVnd(makeOrder("city", 499_999)))
    .toBe(25_000);
});

it("miễn phí đúng tại ngưỡng và khi vượt ngưỡng", () => {
  expect(shippingFeeVnd(makeOrder("city", 500_000))).toBe(0);
  expect(shippingFeeVnd(makeOrder("remote", 500_001))).toBe(0);
});

it("tạo card theo dõi không làm lộ graph Shipment", () => {
  const order = makeOrder("remote", 499_999);
  expect(trackingCard(order)).toEqual({
    orderId: "ORD-01",
    carrierName: "ParcelOne",
    trackingCode: "TRACK-01",
    status: "in_transit",
    destinationText: "Hue (530000)",
  });
});
```

Để code chạy ở dự án thực, đặt type `Destination`, `TrackingData`, `TrackingOverview`, `DeliveryZone`, `TrackingCard` và các class/hàm bản sau vào module `shipping.ts` với export phù hợp. Test dùng **bản sau ở mục 5**, không đặt cùng tên Order của nhiều phương án vào chung file.

### 6.2. Test theo hợp đồng hơn là getter cụ thể

Nếu các test cũ đều gọi `order.shippingCity()`, `order.shippingPostalCode()` và `order.trackingStatus()`, xóa chúng sẽ khiến test đỏ dù output cho người dùng vẫn đúng. Sau khi **đã xác nhận đây là API nội bộ**, chuyển test sang `trackingCard(order)` và `order.deliveryZone()` để bảo vệ **ý định**, thay vì giữ mọi getter cũ chỉ vì test đang phụ thuộc cấu trúc.

Nhưng nếu getter cũ thuộc API đã được SDK khác dùng, **không tự xóa** chỉ vì test mới xanh. Cần thống kê consumer thực, kiểm tra versioning/deprecation và test compatibility ở giai đoạn chuyển đổi.

### 6.3. Trường hợp khác nhau về tham chiếu và trạng thái

`TrackingOverview` mới là snapshot gồm primitive, vì thế caller sửa object output **không được quyền** thay đổi Shipment. Các type `Readonly` giúp ngăn ghi trong code TypeScript được kiểm tra, nhưng **không deep-freeze runtime**. Nếu output chứa object lồng hoặc Map/Set, phải xác định liệu nó còn alias tới state nội bộ hay không.

Không trộn mục tiêu “giảm forwarding” với việc thay đổi nguồn dữ liệu từ **snapshot** sang **lấy trực tiếp trạng thái carrier**; đó là thay đổi về độ mới và lỗi I/O, cần đặc tả riêng.

## 7. Khi nào nên Remove Middle Man thật sự?

Trong mục 5, Order vẫn có `trackingOverview()`. Điều đó phù hợp nếu **tracking thuộc snapshot giao hàng của Order** và consumer chỉ được cấp Order. Nhưng hãy đổi bối cảnh:

> Màn hình theo dõi là một use case riêng. Controller đã có `Shipment` do `ShipmentQueryService` tải theo mã đơn. Nó **không cần một Order instance** để dựng thẻ theo dõi.

Khi ấy, cho một `OrderFacade` vào giữa chỉ để chuyển tiếp có thể là trung gian dư thừa:

```ts
// Ở boundary mà Shipment đã có sẵn:
function renderShipmentTrackingCard(
  orderId: string,
  shipment: Shipment
): TrackingCard {
  const details = shipment.trackingOverview();
  return {
    orderId,
    carrierName: details.carrierName,
    trackingCode: details.trackingCode,
    status: details.status,
    destinationText:
      details.city.trim() + " (" + details.postalCode.trim() + ")",
  };
}
```

Không cần `Order.trackingOverview()` ở đường gọi này. UI/controller giao tiếp với **collaborator có trách nhiệm thực** theo một hợp đồng read-model, thay vì mang Order qua nhiều tầng chỉ để lấy một kết quả từ Shipment.

### 7.1. Điểm rất quan trọng về tính tương đương

Nếu trước đây controller **chỉ có Order**, việc bỏ Order rồi truy vấn `ShipmentRepository` riêng có thể:

- Tạo **thêm I/O** và một đường lỗi mới.
- Đọc trạng thái tracking **mới hơn/khác** snapshot đang lưu trong Order.
- Thay đổi transaction boundary, quyền truy cập hoặc cơ chế cache.
- Đòi thêm authorization cho truy vấn theo `orderId`.

Vì vậy **“cho caller gọi Shipment trực tiếp” không phải lúc nào là refactoring bảo toàn hành vi**. Chỉ làm như vậy khi collaborator **đã có mặt hợp lệ ở boundary**, hoặc khi thay đổi kiến trúc đã được đánh giá, có test và có kế hoạch migration.

### 7.2. Quy tắc chọn chỗ đứng

**Giữ Hide Delegate** khi:

- Caller chỉ nên biết `Order` và `Order` thực sự sở hữu **fact giao hàng đã chốt**.
- Một API Order có tên theo **ngữ nghĩa** giúp ổn định dependency.
- Bỏ delegation sẽ buộc nhiều caller biết cấu trúc con.

**Cân nhắc Remove Middle Man** khi:

- Caller đã có `Shipment` và có trách nhiệm xử lý tracking.
- Trung gian không kiểm tra gì, không biến đổi gì, không bảo vệ hợp đồng gì.
- Mỗi khả năng mới của Shipment buộc tạo một method tương ứng trên Order.
- Tầng trung gian chỉ thêm bước debug, import và thay đổi đồng bộ.

**Cân nhắc API tổng hợp** khi:

- Caller cần **một read-model/cohesive operation**, không cần năm getter.
- Tên API ổn định theo use case, không theo các field ngẫu nhiên.
- Kết quả được thiết kế rõ về snapshot, nullability, quyền truy cập và versioning.

## 8. Những trung gian một dòng nhưng vẫn có giá trị

Điểm khó của bài là **không nhầm “ít logic” với “không có trách nhiệm”**. Một façade có thể rất ngắn nhưng sở hữu một hợp đồng khó thay đổi.

### 8.1. Cổng kiểm soát quyền truy cập

```ts
type AccessPolicy = {
  canReadStatement(
    userId: string,
    accountId: string
  ): Promise<boolean>;
};

type StatementStore = {
  read(accountId: string): Promise<string>;
};

class StatementAccessService {
  constructor(
    private readonly access: AccessPolicy,
    private readonly store: StatementStore
  ) {}

  async readForUser(
    userId: string,
    accountId: string
  ): Promise<string> {
    if (!await this.access.canReadStatement(userId, accountId)) {
      throw new Error("Access denied");
    }
    return this.store.read(accountId);
  }
}
```

Lời gọi cuối `return this.store.read(accountId)` chỉ chuyển tiếp, nhưng service **chịu trách nhiệm kiểm tra quyền trước khi đọc**. Nếu xóa service và cho UI/controller gọi `store.read` trực tiếp, có thể bỏ qua một ranh giới bảo mật. Đây **không phải Middle Man vô ích** chỉ vì method ngắn.

Tuy nhiên, service cũng phải được sử dụng **nhất quán ở mọi đường đọc cần kiểm soát quyền**; một method kiểm tra quyền không tự bảo vệ các caller có thể truy cập store qua đường khác. Ví dụ là minh họa ownership, không thay thế thiết kế authorization đầy đủ.

### 8.2. Façade ổn định trước subsystem thay đổi

```ts
type PaymentGateway = {
  charge(amountVnd: number): Promise<string>;
};

class PaymentPort {
  constructor(private readonly gateway: PaymentGateway) {}

  chargeVnd(amountVnd: number): Promise<string> {
    return this.gateway.charge(amountVnd);
  }
}
```

`PaymentPort` có vẻ chỉ forward. Nhưng nếu nó là **hợp đồng application/domain với payment provider đã được thay đổi hoặc được mô phỏng ở test**, ranh giới vẫn có thể có giá trị. Khi hãng thanh toán đổi SDK, code domain không cần biết tên class SDK; adapter triển khai hợp đồng port.

Điều phải chứng minh là **phụ thuộc đã được đảo chiều hoặc được ổn định thật**. Nếu `PaymentPort` và `PaymentGateway` đều là hai class của cùng một module nội bộ, luôn thay đổi cùng nhau và không có consumer/hợp đồng riêng, có thể đó chỉ là một lớp thừa.

### 8.3. Lớp tương thích API cũ

Khi một SDK công khai đã có `order.shippingCity()` và `order.carrierName()`, xóa chúng trong một bản cập nhật nhỏ có thể phá người dùng. Một adapter chuyển tiếp tạm thời có thể đáng giữ **vì contract/versioning**:

```ts
class LegacyOrderView {
  constructor(private readonly order: Order) {}

  // Giữ chỉ những API cũ còn có consumer trong thời gian migration.
  shippingZone(): DeliveryZone {
    return this.order.deliveryZone();
  }
}
```

Đoạn này chỉ minh họa **một method tương thích**. Các getter cũ khác phải được giữ hoặc thay thế theo kế hoạch migration thực, không tự cho rằng adapter một method bảo toàn toàn bộ API cũ. Nên có thời hạn deprecation, tài liệu và test contract thay vì để lớp tương thích sống vô hạn không rõ owner.

### 8.4. Những trách nhiệm ranh giới khác

Một lớp ít code vẫn có thể hợp lý khi nó thực sự:

- Chuẩn hóa **lỗi và timeout** của dịch vụ ngoài theo contract.
- Bảo vệ **transaction, retry hoặc idempotency** theo yêu cầu đã xác nhận.
- Chuyển đổi **đơn vị tiền, schema hoặc định dạng** giữa hai hệ thống.
- Chặn truy cập trực tiếp đến collaborator vì **bảo mật, auditing hoặc quyền sở hữu dữ liệu**.
- Cung cấp API công khai ổn định trong khi subsystem được thay.

Những trách nhiệm này cần có **bằng chứng và test**, không phải chỉ viết comment “để dễ mở rộng về sau”.

## 9. Middle Man, Message Chains và Feature Envy dễ luân phiên xuất hiện

Một đội có thể đi qua vòng lặp sau:

```text
Caller đọc: order.shipment.destination.zone
    ↓ Khó bảo trì vì Message Chains
Thêm: order.shippingZone()
    ↓ Tiếp tục thêm getter cho mọi trường Shipment
Order trở thành Middle Man
    ↓ Xóa toàn bộ forwarding getter
Caller lại đọc: order.shipment.destination.zone
```

Không giải được bằng một quy tắc “luôn Hide Delegate” hay “luôn Remove Middle Man”. Phải xác định **nhu cầu thật và ranh giới ownership**.

| Smell liên quan | Cách Middle Man có thể xuất hiện | Hướng điều tra |
| --- | --- | --- |
| **Message Chains** | Che mọi đường truy cập sâu bằng getter trung gian. | Giữ API theo ý nghĩa quan trọng, không nhân bản từng leaf field. |
| **Feature Envy** | Đẩy logic ngoài vào Order làm Order phụ thuộc Customer, Campaign, Shipment. | Move Function về đúng owner hoặc domain policy; không đẩy mọi việc vào một entity. |
| **Large Class** | Order chứa nhiều getter, formatter và proxy cho mọi collaborator. | Nhóm theo trách nhiệm, bảo vệ invariants thật, giảm bề mặt API dư. |
| **Shotgun Surgery** | Đổi collaborator phải sửa hàng loạt forwarder và test trên nhiều lớp. | Tập trung contract ở boundary có ích, tránh mirror một-một cấu trúc. |
| **Duplicate Code** | Cùng đường truy cập hoặc mapping bị lặp ở nhiều caller. | Chỉ chia sẻ khi cùng tri thức/nguyên nhân thay đổi, không tạo utility vạn năng. |
| **Long Method** | Orchestrator dùng hàng chục forwarding call trong một workflow. | Tách quy tắc/nhóm dữ liệu, không chỉ chuyển cả method sang entity khác. |
| **Speculative Generality** | Tạo nhiều interface và façade cho provider chưa xuất hiện. | Cần nhu cầu thực và ranh giới hợp đồng đã xác nhận. |

**Mục tiêu chất lượng:** giảm **sự hiểu biết không cần thiết của caller về implementation** đồng thời giảm **bộ chuyển tiếp không có trách nhiệm riêng**. Đó là một bài toán thiết kế cân bằng, không phải tối thiểu hóa số dấu chấm, số class hoặc số method.

## 10. Phân biệt wrapper cho ý định với wrapper cho cấu trúc

Một cách chẩn đoán hiệu quả: thử **đổi tên các method** theo mục đích thực sự.

| API | Câu hỏi cần đặt | Nhận định có điều kiện |
| --- | --- | --- |
| `order.deliveryZone()` | “Khu vực giao của đơn” có phải fact Order sở hữu? | Có thể là Hide Delegate có giá trị. |
| `order.shipmentDestinationCity()` | Order có nghiệp vụ riêng cho thành phố hay chỉ forward `Shipment.destination.city`? | Dễ thành proxy dữ liệu. |
| `order.trackingOverview()` | Đây có phải một read-model ổn định cho Order? | Có thể đáng giữ nếu caller chỉ có Order. |
| `order.getTrackingStatusString()` | Có đang phản chiếu từng trường của Shipment thành getter? | Cần xem có API/lý do thay đổi độc lập không. |
| `receiptService.send(order)` | Có thực sự làm việc với mailer, template, lỗi và event? | Orchestrator có thể hợp lý. |
| `receiptService.send(order) { return mailer.send(order) }` | Có hợp đồng boundary nào được bảo vệ? | Ứng viên Remove Middle Man nếu chỉ là alias nội bộ. |
| `statementAccess.readForUser(user, account)` | Có kiểm tra quyền trước store.read không? | Một ranh giới chính sách cần giữ. |

Nếu API **biểu diễn fact, hành vi hoặc quyền hạn**, giá trị có thể lớn ngay cả khi implementation chuyển tiếp một dòng. Nếu API chỉ **đổi tên property** để caller không được thấy dấu chấm, nó có nguy cơ trở thành bộ getter lặp.

### Bẫy: tạo một `getEverything()` để giảm số getter

```ts
// Ví dụ đáng nghi nếu Order trả cả cấu trúc riêng tư ra ngoài.
function getEverything(order: {
  shipment: ShipmentData;
}): ShipmentData {
  return order.shipment;
}
```

Một method trả **toàn bộ collaborator** có thể là Remove Middle Man ở chỗ giảm số getter, nhưng lại làm lộ graph và cho caller truy cập dữ liệu ngoài phạm vi cần thiết. Nếu trả một object mutable thật, caller có thể sửa state qua alias. Hãy ưu tiên **kết quả hẹp theo use case** hoặc đưa collaborator trực tiếp đến boundary có quyền dùng nó, thay vì tạo một “lối tắt” vô kiểm soát.

## 11. Chọn cách refactor theo mức thay đổi

### 11.1. Bước nhỏ: Inline Method cho forwarding thật sự vô ích

Giả sử trong cùng module, một helper chỉ làm:

```ts
function shipmentCarrierName(shipment: ShipmentData): string {
  return shipment.tracking.carrierName;
}

function makeCarrierBadge(shipment: ShipmentData): string {
  return shipmentCarrierName(shipment);
}
```

Nếu helper không có consumer khác, không có hợp đồng riêng và **caller đã nhận ShipmentData đúng trách nhiệm**, có thể inline:

```ts
function makeCarrierBadge(shipment: ShipmentData): string {
  return shipment.tracking.carrierName;
}
```

Đây là **thay đổi nhỏ** không tự bắt caller ngoài module biết thêm quan hệ. Nhưng nếu helper là API công khai, che schema vendor, hoặc đang thực hiện permission checking ẩn, không được inline khi chưa kiểm chứng.

### 11.2. Bước có chủ đích: giảm các getter theo trường

Khi nhiều getter trên Order phục vụ **một màn tracking**, có thể thay bằng `TrackingOverview` như mục 5. Điều này:

- Tập trung dữ liệu của một use case.
- Cho phép Shipment đổi cấu trúc private mà không đổi caller.
- Dễ test snapshot và projection.
- Giảm bề mặt public API của Order.

Nhưng **không nên tạo một DTO toàn năng** chứa mọi field của Shipment chỉ để gom getter. Contract hẹp và owner rõ mới là điều có ích.

### 11.3. Bước kiến trúc: đưa trách nhiệm về đúng module

Nếu tracking UI đã tải `Shipment` riêng, truyền nó thẳng tới presenter/query ở **boundary có quyền truy cập**. Không buộc Order thành façade của toàn bộ tracking subsystem. Nếu chưa có Shipment ở scope ấy, đánh giá chi phí tải, độ mới dữ liệu, quyền truy cập và contract trước khi đổi.

### 11.4. Giữ adapter/facade khi có hợp đồng thật

Nếu lớp trung gian đảm bảo authorization, version compatibility hoặc chuyển đổi schema, có thể giữ nguyên. Refactor bên trong để giảm lặp, tách helper thuần hoặc đặt tên rõ hơn nhưng **không xóa ranh giới an toàn** chỉ vì muốn giảm indirection.

## 12. Cách kiểm chứng qua evidence, không qua số dòng

Nên thu thập những tín hiệu sau trước và sau thay đổi:

| Bằng chứng | Có thể giúp gì? | Giới hạn |
| --- | --- | --- |
| **Số method chỉ forward** | Chỉ ra lớp cần đọc kỹ về trách nhiệm. | Không chứng minh façade vô ích. |
| **Số nơi phải sửa khi Shipment đổi field** | Đo coupling do API mirror cấu trúc. | Một migration public contract có thể cố ý sửa nhiều nơi. |
| **Số consumer của từng wrapper** | Phân biệt method còn nhu cầu với method đã chết. | Dynamic calls/plugin có thể không thấy qua tìm kiếm tĩnh. |
| **Số tầng trong stack trace** | Gợi ý chi phí debug và tracing. | Một tầng bảo mật/transaction vẫn có giá trị. |
| **Số chỗ kiểm tra quyền hoặc validate bị lặp** | Có thể chỉ ra boundary đang cần tập trung. | Chuyển thành một class cũng phải bảo vệ mọi đường gọi. |
| **Độ sâu truy cập collaborator ở caller sau refactor** | Phát hiện việc xóa middle man làm Message Chains quay lại. | Adapter đọc schema có thể hợp lệ. |
| **Mức ảnh hưởng tới test fixture và DTO** | Lộ thay đổi constructor/type/serialization. | Test đỏ không luôn đồng nghĩa hành vi runtime sai. |
| **Lịch sử lỗi và chi phí PR** | Có bằng chứng thực về Shotgun Surgery hay API khó dùng. | Cần phân tích nguyên nhân, không chỉ đếm file. |

**Không có ngưỡng phổ quát** kiểu “70% method forwarding là Middle Man”, “mỗi method ít hơn ba dòng là vô ích”, hoặc “càng ít class càng tốt”. Một façade SDK tồn tại để giữ stable API có thể trông rất mỏng, nhưng giúp tránh hàng trăm consumer bị tác động khi vendor đổi.

## 13. Quy trình quyết định: ẩn, gộp, bỏ hay giữ?

```mermaid
flowchart TD
    A["Phát hiện nhiều method chuyển tiếp"] --> B["Liệt kê caller, collaborator và hợp đồng"]
    B --> C{"Có bảo vệ policy, quyền truy cập, I/O hoặc tương thích?"}
    C -- "Có" --> D["Giữ ranh giới; kiểm tra việc triển khai và test"]
    C -- "Không" --> E{"Caller cần một fact/nghiệp vụ ổn định từ owner?"}
    E -- "Có" --> F["Giữ API có ý nghĩa; gộp các getter lẻ nếu hợp lý"]
    E -- "Không" --> G{"Caller đã có collaborator đúng scope?"}
    G -- "Có" --> H["Xem Inline/Remove Middle Man từng phần"]
    G -- "Không" --> I["Cân nhắc adapter/query hoặc đổi ownership có chủ đích"]
    D --> J["Kiểm tra coupling, side effect và public contract"]
    F --> J
    H --> J
    I --> J
    J --> K{"Hành vi đúng và trách nhiệm rõ hơn?"}
    K -- "Không" --> L["Giảm scope hoặc hoàn tác giả thuyết"]
    L --> B
    K -- "Có" --> M["Đọc diff, ghi contract, dừng"]
```

Một trình tự áp dụng:

1. **Chọn một trung gian cụ thể.** Đọc toàn bộ method/consumer của nó, không kết luận từ một getter.
2. **Viết mục đích tồn tại.** Hợp đồng bảo mật, façade SDK, adapter, điều phối workflow hay chỉ “giúp code ít dấu chấm”?
3. **Lập bảng đường gọi.** Caller → trung gian → collaborator; ghi chỗ validate, transform, side effect và lỗi.
4. **Xác nhận quyền sở hữu.** Ai quản lý fact, ai quản lý transaction, ai có thể công khai dữ liệu?
5. **Nhóm consumer theo use case.** Pricing cần delivery zone; tracking cần overview; quản trị có thể cần snapshot khác.
6. **Viết characterization tests.** Output, lỗi, side effect, nullable, quyền truy cập, thời điểm snapshot và compatibility.
7. **Thay đổi nhỏ nhất.** Inline method vô ích, gộp getter theo intent hoặc chuyển caller đến collaborator ở boundary hợp lệ.
8. **Giữ những ranh giới có giá trị.** Không bỏ permission checks, adapter vendor, transaction hoặc façade public thiếu kế hoạch migration.
9. **Chạy typecheck/test và đọc diff.** Kiểm tra public API, dependency direction và mọi đường gọi.
10. **Dừng nếu coupling tổng thể đã giảm.** Không đẩy việc sang một lớp “Manager” mới chỉ để tiếp tục rút ngắn getter.

## 14. Các sai lầm thường gặp

**“Có một dòng `return x.y()` là phải xóa.”** Có thể đó là façade ổn định, port phụ thuộc ngược, authorization boundary hoặc adapter tương thích. Hỏi **hợp đồng của nó** trước.

**“Ẩn mọi quan hệ bên trong là luôn tốt.”** Tạo một getter trên Order cho từng property của Shipment có thể biến Order thành *Middle Man* và *Large Class*.

**“Bỏ mọi getter sẽ giảm coupling.”** Nếu caller phải đi qua `order.shipment.destination.zone` ở nhiều nơi, *Message Chains* có thể quay lại.

**“Gộp tất cả getter vào `getEverything()` là xong.”** Trả cả object mutable hoặc graph riêng tư có thể làm lộ state và tạo coupling khó kiểm soát.

**“Chỉ class có logic kinh doanh mới có ích.”** Một adapter, façade, port hoặc lớp kiểm soát quyền có thể có giá trị hợp đồng mà không cần tính toán phức tạp.

**“Đẩy mọi thứ vào entity sẽ giải quyết Middle Man.”** Nếu Order bắt đầu xử lý payment, inventory và tracking API, ranh giới domain có thể hỏng và tạo *Feature Envy* ngược.

**“Direct collaborator luôn nhanh và đơn giản hơn.”** Có thể tạo I/O mới, mất cache, phá scope hoặc bỏ qua quyền truy cập. Cần đo và xác minh.

**“Chỉ có một implementation thì interface là dư.”** Một port cho hạ tầng hoặc contract plugin thật có thể đáng giữ; số implementation không đủ kết luận.

**“Test output xanh là đủ.”** Cần kiểm tra cả contract lỗi, quyền truy cập, nguồn dữ liệu, mutation, thứ tự side effect và compatibility.

**“Thay getter thành property là refactor trung tính.”** Có thể đổi nullability, khả năng validate, getter lazy/async, serialization và public API.

**“Không thấy reference thì có thể xóa public method.”** Consumer bên ngoài repository, reflection, dynamic invocation hoặc SDK cũ có thể tồn tại. Cần scope và bằng chứng phù hợp.

**“Đổi cả chính sách giá trong lúc bỏ getter.”** Refactoring cấu trúc phải phân biệt với thay đổi nghiệp vụ; giữ điều kiện `>=`, đơn vị tiền và mức phí nếu chưa có yêu cầu mới.

## 15. Bài tập thực hành: BookingFacade có ba getter và một thao tác quan trọng

Xét một hệ thống đặt vé, với các dữ liệu giả định:

```ts
type Seat = Readonly<{
  section: string;
  row: string;
  number: number;
}>;

type Ticket = Readonly<{
  id: string;
  seat: Seat;
}>;

type BookingAccess = {
  canCancel(actorId: string, ticketId: string): Promise<boolean>;
};

type CancellationGateway = {
  cancelTicket(ticketId: string): Promise<void>;
};

class BookingFacade {
  constructor(
    private readonly ticket: Ticket,
    private readonly access: BookingAccess,
    private readonly gateway: CancellationGateway
  ) {}

  seatSection(): string {
    return this.ticket.seat.section;
  }

  seatRow(): string {
    return this.ticket.seat.row;
  }

  seatNumber(): number {
    return this.ticket.seat.number;
  }

  async cancel(actorId: string): Promise<void> {
    if (!await this.access.canCancel(actorId, this.ticket.id)) {
      throw new Error("Cancellation denied");
    }
    await this.gateway.cancelTicket(this.ticket.id);
  }
}
```

Giả định nghiệp vụ: màn hình chỗ ngồi cần **một nhãn ghế**, ví dụ `"A-03-12"`; việc hủy vé chỉ được thực hiện sau khi kiểm tra quyền; gateway có tác dụng phụ ngoài hệ thống và cần được gọi **đúng một lần khi đã được phép**. Code ví dụ chưa mô tả trạng thái hủy sau khi gateway lỗi, idempotency hay giao dịch.

### Câu hỏi

1. Ba getter `seatSection`, `seatRow`, `seatNumber` có cùng biểu hiện Middle Man nào? Chúng đang giúp caller che điều gì và đổi lấy chi phí gì?
2. `cancel` có phải một method chuyển tiếp vô ích chỉ vì cuối cùng gọi `gateway.cancelTicket` không?
3. Nếu UI chỉ cần một nhãn ghế, nên cho nó gọi ba getter hay một projection/hàm formatter theo đúng boundary?
4. Nếu `Ticket` là DTO của thư viện ngoài, có nhất thiết phải thêm method `seatLabel()` vào Ticket không?
5. Nếu xóa `BookingFacade` và cho UI gọi `gateway.cancelTicket` trực tiếp, rủi ro nào xuất hiện?
6. Viết test cho hai trường hợp **không có quyền** và **có quyền**, kiểm tra cả số lần gọi gateway.
7. Nếu đây là API public đã được client ngoài dùng, cần làm gì trước khi xóa ba getter?

### Hướng giải

**Câu 1 và 3:** Ba getter đang mirror từng trường của `ticket.seat`. Nếu UI chỉ cần **một nhãn ghế**, có thể tạo formatter đọc `Seat` trong module presentation:

```ts
function formatSeatLabel(seat: Seat): string {
  return seat.section + "-"
    + seat.row + "-"
    + String(seat.number);
}

function toSeatView(ticket: Ticket): Readonly<{ seatLabel: string }> {
  return { seatLabel: formatSeatLabel(ticket.seat) };
}
```

Ví dụ `Seat {section:"A", row:"03", number:12}` cho nhãn `"A-03-12"`. Nếu đây là **quy tắc chuẩn của domain Seat**, có thể đặt gần mô hình Seat; nếu format riêng của UI, đặt trong presenter/mapper hợp lý hơn. Không nhất thiết buộc Ticket thành class chỉ để có method.

**Câu 2 và 5:** `cancel` **không phải chỉ forward**. Nó kiểm tra `access.canCancel` trước khi gọi gateway; đây là ranh giới quyền hạn. Cho UI gọi gateway trực tiếp có thể bỏ qua kiểm tra này. Nếu đổi thiết kế, hãy giữ authorization ở một boundary không thể bị né.

**Câu 4:** Nếu Ticket là DTO ngoài, thêm method vào object không thuộc quyền sở hữu của chúng ta có thể phá schema/serialization hoặc đơn giản là không thực hiện được. Một formatter/hàm thuần trong module có owner rõ là lựa chọn phù hợp.

**Câu 6:** Test bằng fake dependencies; ví dụ dưới đây có thể đặt cùng file với class hoặc export/import những kiểu cần thiết:

```ts
import { expect, it, vi } from "vitest";

it("từ chối hủy và không gọi gateway nếu không có quyền", async () => {
  const ticket: Ticket = {
    id: "T-01",
    seat: { section: "A", row: "03", number: 12 },
  };
  const canCancel = vi.fn(async () => false);
  const cancelTicket = vi.fn(async () => {});

  const booking = new BookingFacade(
    ticket,
    { canCancel },
    { cancelTicket }
  );

  await expect(booking.cancel("USER-1"))
    .rejects.toThrow("Cancellation denied");
  expect(canCancel).toHaveBeenCalledWith("USER-1", "T-01");
  expect(cancelTicket).not.toHaveBeenCalled();
});

it("hủy đúng một lần khi được phép", async () => {
  const ticket: Ticket = {
    id: "T-02",
    seat: { section: "B", row: "04", number: 8 },
  };
  const calls: string[] = [];
  const canCancel = vi.fn(async () => {
    calls.push("authorize");
    return true;
  });
  const cancelTicket = vi.fn(async (ticketId: string) => {
    calls.push("cancel:" + ticketId);
  });

  const booking = new BookingFacade(
    ticket,
    { canCancel },
    { cancelTicket }
  );

  await booking.cancel("USER-2");

  expect(canCancel).toHaveBeenCalledWith("USER-2", "T-02");
  expect(cancelTicket).toHaveBeenCalledOnce();
  expect(cancelTicket).toHaveBeenCalledWith("T-02");
  expect(calls).toEqual(["authorize", "cancel:T-02"]);
});
```

Những test này bảo vệ **thứ tự kiểm tra quyền trước side effect** và số lần gọi gateway trong luồng minh họa. Chúng không chứng minh rằng gateway thực thi **exactly-once** trước retry, timeout hay lỗi mạng; cần thiết kế idempotency theo hợp đồng thực tế.

**Câu 7:** Nếu getter cũ thuộc API public, phải tìm consumer, phân tích versioning/deprecation, có thể giữ adapter tương thích một thời gian và viết contract tests. **Xóa getter là thay đổi API** dù UI nội bộ đã chuyển sang `toSeatView`.

### Thử chọn giữa ba phương án

| Phương án | Khi nào phù hợp? | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Giữ toàn bộ BookingFacade | API public ổn định, consumer còn dùng và có kiểm soát quyền. | Getter có thể phình thêm theo cấu trúc Ticket. |
| Tách seat view, vẫn giữ cancellation boundary | UI chỉ cần nhãn ghế; hành vi hủy cần authorization. | Phải migrate caller khỏi getter cũ đúng kế hoạch. |
| Cho controller làm việc trực tiếp với Ticket và gateway | Chỉ khi boundary có trách nhiệm và kiểm soát quyền được thiết kế lại rõ. | Dễ bỏ qua quyền, tạo coupling/side effect ngoài ý muốn. |

## 16. Checklist khi quyết định Hide Delegate hay Remove Middle Man

1. **Đã xác định trung gian và collaborator thật chưa?** Có đọc toàn bộ các method thay vì chỉ một dòng forwarding?
2. **Method đang chuyển tiếp một field hay diễn đạt ý định nghiệp vụ?** Tên method có giữ được khi cấu trúc bên trong thay đổi?
3. **Trung gian đang bảo vệ điều gì?** Authorization, policy, API compatibility, transaction, retry, adapter hay không gì cả?
4. **Caller có thật sự cần biết collaborator không?** Xóa wrapper có làm lộ Message Chains ở nhiều nơi?
5. **Đối tượng nào sở hữu fact hoặc bất biến?** Đưa method vào Order/Customer có làm sai trách nhiệm không?
6. **Có bao nhiêu getter phản chiếu từng trường?** Chúng có thể được thay bằng một projection hẹp theo use case?
7. **Caller đã có collaborator đúng scope chưa?** Hay cần thêm I/O, repository hoặc thay đổi lifecycle mới truy cập được?
8. **Có thay đổi độ mới/snapshot dữ liệu không?** Từ Order snapshot sang tracking query trực tiếp có thể làm khác kết quả?
9. **Có rủi ro mutable alias nếu trả collaborator không?** Một `getEverything()` có làm lộ state riêng tư?
10. **Public API có consumer ngoài không?** Cần migration, versioning hoặc adapter tương thích?
11. **Đã kiểm tra nullability, lỗi và async contract chưa?** Forwarder có thể đang che default, validation hay `Promise`?
12. **Đã kiểm thử cả kết quả lẫn side effect chưa?** Không bỏ qua thứ tự và quyền truy cập vì unit test giá trị cuối xanh.
13. **Có thể Inline Function từng phần không?** Không phải xóa cả façade chỉ vì một helper dư.
14. **Sau refactor, có tạo Middle Man khác hoặc Feature Envy ngược không?** Coupling tổng thể có giảm?
15. **Mức phức tạp mới có tương xứng không?** Một DTO/Strategy/DI framework mới có thật sự có consumer và contract?
16. **Có điều kiện dừng không?** Khi caller dùng hợp đồng ổn định và không phải đi qua lớp thừa, không tiếp tục thay code chỉ để giảm số dòng.

**Kết luận:** **Hide Delegate** có ích khi nó che **một quan hệ nội bộ mà caller không nên biết** và cung cấp **hành vi hoặc fact có ý nghĩa**. **Middle Man** xuất hiện khi việc che quan hệ biến thành một **bộ chuyển tiếp hàng loạt** phản chiếu từng phương thức, từng field của collaborator mà thiếu trách nhiệm riêng. **Remove Middle Man** giúp giảm tầng dư, nhưng không được làm Message Chains quay lại, phá API hoặc bỏ qua quyền truy cập và ranh giới hệ thống. Quyết định tốt phải xuất phát từ **owner, ý định, coupling, vòng đời dữ liệu, người dùng API và test**, chứ không phải số method một dòng hay số dấu chấm.
