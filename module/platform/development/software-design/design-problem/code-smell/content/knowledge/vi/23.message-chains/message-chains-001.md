# Nhận diện chuỗi truy cập đối tượng sâu (Message Chains)

Một đoạn mã như `order.getDelivery().getRecipient().getAddress().getServiceArea().getCode()` khiến người đọc phải lần qua nhiều đối tượng trước khi biết mã hiện tại muốn làm gì. Nếu nhiều service cùng đi theo đường đó để quyết định phí vận chuyển, vùng điều phối hoặc quyền xử lý, **cấu trúc đối tượng bên trong đã rò rỉ ra các caller**. Khi nhóm phụ trách địa chỉ đổi mô hình, rất nhiều nơi ở xa có thể phải sửa dù quy tắc nghiệp vụ thực tế không đổi. Đó là dấu hiệu thường gặp của **Message Chains** (chuỗi lời gọi/truy cập đối tượng).

Tuy nhiên, **độ dài của chuỗi dấu chấm không tự chứng minh có code smell**. Một mapper đọc JSON lồng nhau, một template hiển thị dữ liệu chỉ đọc hoặc một chuỗi fluent API có thể rất bình thường. Điều cần kiểm chứng là **mức độ phụ thuộc vào cấu trúc trung gian**, **chủ thể sở hữu hành vi**, **lý do thay đổi** và **chi phí bảo trì thực tế**.

Trong chương **Chuỗi lời gọi** thuộc học phần Code Smell, bài này giúp phát hiện rủi ro về trách nhiệm và khả năng bảo trì theo đúng tinh thần mô-đun: không chỉ nhìn cú pháp mà còn đối chiếu ngữ cảnh, test, lịch sử thay đổi và lựa chọn kỹ thuật refactoring phù hợp. Message Chains có thể đi cùng Feature Envy, Duplicate Code, Large Class hoặc Shotgun Surgery; sửa máy móc bằng cách thêm getter vào mọi lớp có thể chỉ chuyển mùi mã từ nơi này sang nơi khác.

Sau bài học, bạn có thể:

- Nhận diện **chuỗi lời gọi nhiều tầng** và chuỗi thuộc tính lồng sâu, phân biệt chúng với các chuỗi truy cập chỉ đọc hợp lệ.
- Giải thích vì sao code biết quá nhiều về **đường đi** tới một dữ liệu có thể dễ vỡ trước thay đổi cấu trúc.
- Xác định **bên sở hữu dữ liệu, bên sở hữu quy tắc và bên có nhiệm vụ điều phối**, thay vì chỉ đếm dấu chấm.
- So sánh **Hide Delegate**, API truy vấn có nghĩa nghiệp vụ, **Move Method**, **Extract Class/Function** và read model/DTO.
- Viết characterization test để bảo toàn kết quả, dữ liệu biên và ngoại lệ khi giảm coupling.

## 1. Message Chains là gì và xuất hiện ở đâu?

Một chuỗi gọi có thể đi qua nhiều đối tượng:

```ts
// Minh họa về hình dạng của chuỗi; các kiểu và method được giả định.
const zone = order
  .getDelivery()
  .getRecipient()
  .getAddress()
  .getServiceArea()
  .getCode();
```

Chuỗi tương tự có thể xuất hiện qua thuộc tính:

```ts
// Trong một mô hình dữ liệu lồng nhau:
const zone = order.delivery.recipient.address.location.serviceArea.code;
```

**Điểm chung:** caller biết những bước trung gian `delivery → recipient → address → location → serviceArea` chỉ để lấy một kết quả cuối. Nếu đổi từ `recipient.address.location` thành `delivery.destination`, mọi caller trực tiếp đi theo đường cũ có thể phải thay đổi.

Trong thuật ngữ refactoring, Message Chains thường gợi ý **Hide Delegate** (ẩn quan hệ ủy quyền) hoặc **Move Method** nếu caller còn tự tính toán dựa trên dữ liệu được lấy ra. Nhưng phải phân biệt:

| Quan sát | Vì sao cần khảo sát? | Chưa thể kết luận |
| --- | --- | --- |
| Nhiều lời gọi `getA().getB().getC()` | Caller có thể biết quá nhiều cấu trúc trung gian | Chuỗi nào cũng sai |
| Nhiều service lặp cùng đường đến `zone.code` | Thay cấu trúc có thể gây sửa hàng loạt | Mỗi chỗ chắc chắn cần chuyển vào cùng một lớp |
| Caller lấy nhiều field rồi tự tính phí/điều kiện | Có thể lộ quy tắc của đối tượng khác (**Feature Envy**) | Đối tượng bị đọc luôn phải tính phí |
| Mapper đọc JSON lồng sâu | Mapper đang chuyển đổi một schema bên ngoài | Mọi chỗ đọc nested JSON cần bọc getter |
| ORM truy cập quan hệ nhiều cấp | Có thể gây coupling và truy vấn thừa, tùy chế độ nạp | Bất kỳ dấu chấm nào cũng tạo truy vấn DB |
| Fluent API `query.where(...).orderBy(...).limit(...)` | Các method có thể là cùng một builder có chủ đích | Chắc chắn là Message Chains cần refactor |

**Nguyên nhân thường khiến chuỗi thành mùi mã là “biết đường đi thay vì biết ý định”.** Một service cần *vùng giao hàng của đơn* nhưng lại buộc hiểu rằng vùng hiện nằm trong địa chỉ của người nhận thuộc thông tin giao hàng của đơn.

## 2. Đọc ngữ cảnh: có phải mọi chuỗi dài đều xấu?

### Chuỗi phụ thuộc vào cấu trúc nội bộ

```ts
const fee = order.delivery.recipient.address.location.serviceArea.code
  === "remote" ? 45_000 : 15_000;
```

Đoạn minh họa vừa **đi xuyên nhiều lớp**, vừa đưa ra quyết định phí. Nếu người sở hữu chính sách vận chuyển ở một thành phần chuyên trách, việc tính phí tùy tiện tại caller làm rủi ro tăng thêm: chuỗi rò cấu trúc và quy tắc phí bị phân tán.

### Chuỗi chỉ là đường đọc một schema công khai

```ts
type ApiEnvelope = Readonly<{
  data: Readonly<{
    customer: Readonly<{
      profile: Readonly<{ displayName: string }>;
    }>;
  }>;
}>;

function mapDisplayName(payload: ApiEnvelope): string {
  return payload.data.customer.profile.displayName;
}
```

Nếu mục tiêu của mapper chính là chuyển schema của một API sang dữ liệu ứng dụng, biết cấu trúc `data.customer.profile` là **trách nhiệm của mapper**. Có thể cần kiểm soát version schema và validation runtime, nhưng không nhất thiết phải tạo `ApiEnvelope.getCustomer().getProfile()` chỉ để che ba cấp thuộc tính.

### Chuỗi fluent API có ý định tường minh

```ts
// Minh họa cú pháp của một thư viện query builder giả định:
const query = builder
  .where("status", "paid")
  .orderBy("createdAt", "desc")
  .limit(20);
```

Các method này có thể trả chính builder hoặc một giá trị mới biểu diễn từng bước của **một giao thức xây truy vấn**, không phải đi qua các đối tượng trung gian khác nhau. Số dấu chấm không đồng nhất với mức coupling vào cấu trúc domain.

### Optional chaining có thể che lỗi, không xóa dependency

```ts
const code = order?.delivery?.recipient?.address?.location
  ?.serviceArea?.code;
```

`?.` giúp tránh một số lỗi truy cập `null`/`undefined`, nhưng caller vẫn biết đúng **đường đi** tới vùng giao hàng. Kết quả có thể là `undefined`, khiến một câu hỏi mới xuất hiện: ứng dụng nên từ chối, yêu cầu chọn địa chỉ hay áp dụng chính sách mặc định? Thêm `?? "remote"` không tự động là đúng nghiệp vụ.

## 3. Hợp đồng ví dụ: phí giao hàng phụ thuộc vùng đã chốt trên đơn

Ta xét một ứng dụng checkout giản lược. Khi tạo đơn, ứng dụng đã lưu **snapshot địa chỉ giao hàng được chọn**, không liên kết động tới địa chỉ mặc định có thể đổi sau này trong hồ sơ khách hàng. Trong snapshot đó, mã vùng nằm khá sâu:

```text
Order
  └── delivery
       └── recipient
            └── address
                 └── location
                      └── serviceArea
                           └── code
```

Các quy tắc **chỉ dành cho ví dụ**:

1. `orderId` không rỗng sau khi cắt khoảng trắng. `subtotalVnd` là số nguyên an toàn không âm, tính bằng đồng VND.
2. Tên người nhận và tên đường không được rỗng sau `trim()`.
3. Vùng giao hàng là một trong `"city"`, `"suburb"` hoặc `"remote"`.
4. Phí cơ bản: `city` 15.000 VND, `suburb` 25.000 VND, `remote` 45.000 VND.
5. Với `city` và `suburb`, đơn có `subtotalVnd >= 400_000` được miễn phí; `remote` **không** được miễn phí trong mô hình này.
6. Thời gian ước tính: `city` 1 ngày, `suburb` 2 ngày, `remote` 5 ngày. Các số này chỉ minh họa, không tính ngày nghỉ hoặc thời điểm bàn giao.
7. Đơn ở vùng `remote` thuộc nhóm điều phối `"manual-review"`; các vùng còn lại thuộc nhóm `"standard-route"`.
8. Dữ liệu không hợp lệ phải được phát hiện rõ; sửa mảng/object đầu vào sau khi tạo đơn không được âm thầm đổi thông tin giao hàng đã chốt.

Chính sách phí và điều phối **không nhất thiết do Order sở hữu**. Order sở hữu snapshot đích giao hàng; thành phần tính phí sở hữu quy tắc theo vùng; thành phần điều phối sở hữu nhóm xử lý. Việc phân biệt các owner này là trọng tâm của bài.

Các kiểu dùng chung trong ví dụ TypeScript:

```ts
type ZoneCode = "city" | "suburb" | "remote";
type RouteGroup = "standard-route" | "manual-review";

type DeliverySnapshot = Readonly<{
  recipient: Readonly<{
    displayName: string;
    address: Readonly<{
      street: string;
      location: Readonly<{
        serviceArea: Readonly<{ code: ZoneCode }>;
      }>;
    }>;
  }>;
}>;

type ShippingQuote = Readonly<{
  orderId: string;
  zoneCode: ZoneCode;
  feeVnd: number;
  estimatedDays: number;
}>;

function parseZoneCode(raw: unknown): ZoneCode {
  if (raw === "city" || raw === "suburb" || raw === "remote") {
    return raw;
  }
  throw new Error("UNSUPPORTED_ZONE");
}

function requireSubtotalVnd(subtotalVnd: number): void {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
}

function normalizeOrderId(raw: string): string {
  const value = raw.trim();
  if (!value) throw new Error("EMPTY_ORDER_ID");
  return value;
}

function copyDelivery(input: DeliverySnapshot): DeliverySnapshot {
  const name = input.recipient.displayName.trim();
  const street = input.recipient.address.street.trim();
  if (!name) throw new Error("EMPTY_RECIPIENT");
  if (!street) throw new Error("EMPTY_STREET");

  const code = parseZoneCode(
    input.recipient.address.location.serviceArea.code
  );
  return {
    recipient: {
      displayName: name,
      address: {
        street,
        location: { serviceArea: { code } },
      },
    },
  };
}
```

`copyDelivery` cố ý chứa một **đường truy cập sâu ở ranh giới chuyển đổi dữ liệu**. Đây là nơi có nhiệm vụ hiểu shape đầu vào và tạo snapshot: đường truy cập sâu có thể hợp lý ở đây. Hàm giả định dữ liệu đã qua kiểm tra shape ở tầng API; `Readonly` của TypeScript không tự xác thực JSON runtime. Nếu nhận `null` hoặc sai cấu trúc từ mạng, cần một parser kiểm tra từng trường trước khi gọi hàm này.

Ta tạo thêm các phép tính nghiệp vụ để trước/sau cùng dùng một chính sách, tránh lẫn việc thay cấu trúc với việc đổi giá:

```ts
function shippingFeeForZone(
  zone: ZoneCode,
  subtotalVnd: number
): number {
  requireSubtotalVnd(subtotalVnd);
  switch (zone) {
    case "city":
      return subtotalVnd >= 400_000 ? 0 : 15_000;
    case "suburb":
      return subtotalVnd >= 400_000 ? 0 : 25_000;
    case "remote":
      return 45_000;
  }
}

function estimatedDaysForZone(zone: ZoneCode): number {
  switch (zone) {
    case "city": return 1;
    case "suburb": return 2;
    case "remote": return 5;
  }
}

function routeGroupForZone(zone: ZoneCode): RouteGroup {
  return zone === "remote" ? "manual-review" : "standard-route";
}
```

Các hàm trên là chính sách theo **vùng**; chúng không cần biết cây `Order → recipient → address`. Nếu một ngày có bảng giá riêng theo tenant hoặc yêu cầu gọi nhà vận chuyển, nên thiết kế lại chính sách theo trách nhiệm mới, không bắt mọi `Order` biết API của provider.

## 4. Trước refactoring: nhiều caller biết cùng một đường truy cập

Ví dụ tạo một `OrderBefore` chứa snapshot giao hàng. Để bảo vệ dữ liệu nội bộ, phương thức trả snapshot tạo **bản sao mới**. Dù vậy, API của nó vẫn để các caller biết toàn bộ cấu trúc:

```ts
class OrderBefore {
  readonly id: string;
  readonly subtotalVnd: number;
  private readonly delivery: DeliverySnapshot;

  constructor(
    rawId: string,
    subtotalVnd: number,
    inputDelivery: DeliverySnapshot
  ) {
    this.id = normalizeOrderId(rawId);
    requireSubtotalVnd(subtotalVnd);
    this.subtotalVnd = subtotalVnd;
    this.delivery = copyDelivery(inputDelivery);
  }

  getDeliverySnapshot(): DeliverySnapshot {
    return copyDelivery(this.delivery);
  }
}

function quoteShippingBefore(order: OrderBefore): ShippingQuote {
  const zone = order.getDeliverySnapshot()
    .recipient.address.location.serviceArea.code;

  return {
    orderId: order.id,
    zoneCode: zone,
    feeVnd: shippingFeeForZone(zone, order.subtotalVnd),
    estimatedDays: estimatedDaysForZone(zone),
  };
}

function routeGroupBefore(order: OrderBefore): RouteGroup {
  const zone = order.getDeliverySnapshot()
    .recipient.address.location.serviceArea.code;
  return routeGroupForZone(zone);
}
```

Một điểm gọi:

```ts
const delivery: DeliverySnapshot = {
  recipient: {
    displayName: "An",
    address: {
      street: "12 Phố Mẫu",
      location: { serviceArea: { code: "suburb" } },
    },
  },
};

const orderBefore = new OrderBefore(" order-15 ", 150_000, delivery);
console.log(quoteShippingBefore(orderBefore));
// { orderId: "order-15", zoneCode: "suburb",
//   feeVnd: 25000, estimatedDays: 2 }
console.log(routeGroupBefore(orderBefore));
// "standard-route"
```

Ở đây, cả **tính báo giá** và **phân tuyến** đều biết đường đi tới mã vùng. Hai service có hai nhiệm vụ khác nhau, nhưng cả hai bị phụ thuộc vào **cách Order lưu thông tin giao hàng**. Nếu chuyển `serviceArea` ra một cấp khác mà nghiệp vụ không đổi, những service vốn chỉ cần `ZoneCode` vẫn phải sửa.

Ta đã dùng `copyDelivery` và không trả trực tiếp object nội bộ để tránh sửa trạng thái qua reference. Điều đó giúp bảo vệ **mutability**, nhưng **không** giải quyết coupling: một caller vẫn phải biết `recipient.address.location.serviceArea.code`. Đây là hai vấn đề khác nhau.

### Điểm nào là dấu hiệu, điểm nào chưa phải lỗi?

- Đường dài trong `copyDelivery` là **mapping tại ranh giới dữ liệu**, được phép biết cấu trúc đầu vào.
- Đường dài trong `quoteShippingBefore` là **ứng viên Message Chains**, vì chức năng này chỉ cần vùng tính phí.
- Đường dài trong `routeGroupBefore` tiếp tục là ứng viên, vì chức năng phân tuyến cũng chỉ cần vùng.
- Cả hai chức năng đang trả **kết quả đúng** trong ví dụ. Code smell được nhận diện vì **rủi ro thay đổi và phụ thuộc**, không phải vì đã có bug.

Nếu hệ thống thật chỉ có một caller và schema này là dữ liệu công khai ổn định, lợi ích refactor có thể rất nhỏ. Ngược lại, nếu lịch sử sửa đổi cho thấy thay một cấp địa chỉ phải sửa hàng chục service, đó là bằng chứng mạnh rằng ranh giới hiện tại đang tạo **Shotgun Surgery**.

## 5. Phân tích theo trách nhiệm thay vì đếm dấu chấm

**Law of Demeter** (Nguyên tắc ít biết) thường được diễn giải ở mức thực dụng: một thành phần nên tương tác qua **hợp đồng của những đối tượng mà nó có lý do cộng tác trực tiếp**, thay vì phải hiểu nhiều lớp trung gian để tới một dữ liệu. Đây là nguyên tắc định hướng coupling, **không phải luật “mỗi dòng chỉ được có một dấu chấm”**.

Với ví dụ trên, có thể trả lời:

| Câu hỏi | Nhận định theo hợp đồng ví dụ |
| --- | --- |
| Ai sở hữu snapshot địa chỉ giao hàng đã chọn? | `Order` |
| Ai hiểu cấu trúc `recipient.address.location.serviceArea`? | `Order` và mapper/đối tượng giao hàng thích hợp |
| Ai biết phí vận chuyển theo `ZoneCode`? | `shippingFeeForZone` hoặc shipping policy |
| Ai biết số ngày theo vùng? | Chính sách ước tính giao hàng |
| Ai biết nhóm xử lý đơn vùng xa? | Chính sách điều phối |
| Checkout cần biết mấy cấp địa chỉ? | Không cần; nó chỉ cần thông tin vùng ổn định |

Ta cũng phải xét **lý do thay đổi**:

1. Thay **cấu trúc lưu địa chỉ** nhưng giữ nguyên mã vùng: ứng dụng lý tưởng chỉ sửa adapter/Order, không sửa quy tắc phí và điều phối.
2. Thay **mức phí vùng xa** từ 45.000 sang giá khác: sửa ở chính sách phí, không sửa cây địa chỉ.
3. Thay **quy trình phê duyệt đơn vùng xa**: sửa chính sách tuyến, không buộc `Order` học cách phân công nhân viên.
4. Thêm **địa chỉ đã chốt khi tạo đơn** thay vì đọc địa chỉ mặc định hiện tại của khách hàng: chủ sở hữu snapshot và thời điểm chốt là vấn đề domain, không phải thay đổi hình thức getter.

Nếu refactor tạo `order.getCustomer().getProfile().getDeliveryAddress().getZoneCode()` thành `order.getZoneCode()`, caller bớt hiểu cấu trúc, **nhưng** tên `getZoneCode` vẫn chưa chắc đủ ý nghĩa: vùng của địa chỉ nào, vùng thuế hay vùng giao hàng, giá trị tại thời điểm nào? Một API có nghĩa như `shippingZoneCode()` nêu rõ **ý định nghiệp vụ**.

### Không chuyển cả chính sách phí vào Order chỉ vì chuỗi dài

Việc làm sau có thể gây vấn đề:

```ts
// Minh họa phương án cần cân nhắc rất kỹ, KHÔNG phải lời giải mặc định:
// order.shippingFeeForCurrentCourier(tenant, weather, providerApi);
```

Nếu phí thực tế phụ thuộc provider, thời tiết, tenant hoặc bảng giá độc lập, `Order` không sở hữu tất cả dữ liệu đó. Nó chỉ cần cung cấp **đích giao hàng đã chốt** theo contract; chính sách phí hoặc service tính báo giá chịu trách nhiệm phần còn lại. Nếu chuyển hết I/O, cấu hình và chính sách vào Order, có thể biến Message Chains thành Large Class hoặc Feature Envy ở chiều ngược lại.

## 6. Sau refactoring: Hide Delegate bằng API có ý nghĩa

Trong bài này, giải pháp nhỏ nhất là thêm một truy vấn **theo mục đích sử dụng** ở `OrderAfter`: `shippingZoneCode()`. Nó ẩn đường dẫn nội bộ; các policy tiếp tục sở hữu phí và phân tuyến.

```ts
class OrderAfter {
  readonly id: string;
  readonly subtotalVnd: number;
  private readonly delivery: DeliverySnapshot;

  constructor(
    rawId: string,
    subtotalVnd: number,
    inputDelivery: DeliverySnapshot
  ) {
    this.id = normalizeOrderId(rawId);
    requireSubtotalVnd(subtotalVnd);
    this.subtotalVnd = subtotalVnd;
    this.delivery = copyDelivery(inputDelivery);
  }

  // Hợp đồng ổn định: vùng giao hàng đã chốt của đơn.
  shippingZoneCode(): ZoneCode {
    return this.delivery.recipient.address
      .location.serviceArea.code;
  }

  // Vẫn có thể giữ snapshot cho read model hoặc consumer hợp lệ.
  getDeliverySnapshot(): DeliverySnapshot {
    return copyDelivery(this.delivery);
  }
}

function quoteShippingAfter(order: OrderAfter): ShippingQuote {
  const zone = order.shippingZoneCode();
  return {
    orderId: order.id,
    zoneCode: zone,
    feeVnd: shippingFeeForZone(zone, order.subtotalVnd),
    estimatedDays: estimatedDaysForZone(zone),
  };
}

function routeGroupAfter(order: OrderAfter): RouteGroup {
  return routeGroupForZone(order.shippingZoneCode());
}
```

Kiểm tra nhanh:

```ts
const orderAfter = new OrderAfter(" order-15 ", 150_000, delivery);
console.log(quoteShippingAfter(orderAfter));
// { orderId: "order-15", zoneCode: "suburb",
//   feeVnd: 25000, estimatedDays: 2 }
console.log(routeGroupAfter(orderAfter)); // "standard-route"
```

Giờ đây, nếu cấu trúc lưu mã vùng đổi từ `delivery.recipient.address.location.serviceArea.code` sang một đối tượng đích giao hàng khác, **hai caller chỉ phụ thuộc vào `shippingZoneCode()`** và không cần sửa vì thay đổi nội bộ ấy. Giá trị trả về có ý nghĩa rõ ràng, không bắt caller biết đường đi.

```mermaid
flowchart LR
  subgraph Before["Trước: hai caller biết cây lồng nhau"]
    Q1["quoteShippingBefore"] --> A1["getDeliverySnapshot"]
    R1["routeGroupBefore"] --> A1
    A1 --> B1["recipient.address.location.serviceArea.code"]
  end
  subgraph After["Sau: caller phụ thuộc ý nghĩa"]
    Q2["quoteShippingAfter"] --> API["OrderAfter.shippingZoneCode()"]
    R2["routeGroupAfter"] --> API
    API --> B2["chi tiết delivery nội bộ"]
  end
```

### Vì sao đây là Hide Delegate chứ không phải một hierarchy mới?

`OrderAfter` **ủy quyền việc tìm vùng** tới dữ liệu mà nó sở hữu rồi trả về một kiểu `ZoneCode` ổn định. Không cần tạo `AbstractZoneProvider`, `CityZoneProvider` và các subclass chỉ để trả về một enum, cũng không cần xây một lớp `DeliveryManager` chỉ chuyển tiếp lời gọi.

Mặt khác, không nên thêm vào `Order` hàng chục phương thức như `recipientName()`, `streetName()`, `locationCode()`, `serviceAreaCode()` chỉ để xóa mọi dấu chấm ở mọi nơi. Khi nhiều caller có nhu cầu đọc một nhóm dữ liệu liên quan, một **value object hoặc projection có tên rõ** như `ShippingDestination` có thể tốt hơn một rừng delegation methods. Hãy chọn **hợp đồng phù hợp với use case**, không phải thay từng dấu chấm bằng một getter.

### Điều được giữ và điều cần xác minh

| Khía cạnh | Trước | Sau | Kết quả mong muốn |
| --- | --- | --- | --- |
| Địa chỉ được chọn | Snapshot khi tạo Order | Snapshot khi tạo Order | Không đổi |
| Phí và thời gian | Policy theo `ZoneCode` | Cùng policy theo `ZoneCode` | Không đổi |
| Nhóm điều phối | Cùng `routeGroupForZone` | Cùng `routeGroupForZone` | Không đổi |
| Đường lấy mã vùng ở caller | Chuỗi nhiều tầng | `order.shippingZoneCode()` | Giảm coupling |
| Cấu trúc bên trong Order | Bị caller biết chi tiết | Bị ẩn sau API có nghĩa | Dễ thay đổi |
| Consumer cần đọc địa chỉ đầy đủ | Có snapshot API | Vẫn có snapshot API | Giữ tương thích khi cần |

**Không nhầm refactor với đổi nghiệp vụ:** nếu `OrderBefore` từng lấy vùng từ hồ sơ khách hàng **ở thời điểm checkout**, còn `OrderAfter` lấy snapshot **ở thời điểm tạo đơn**, kết quả có thể khác sau khi khách đổi địa chỉ. Đó là thay đổi hợp đồng và thời điểm chốt dữ liệu, không chỉ là Hide Delegate. Trong ví dụ đã thống nhất cả hai phiên bản cùng dùng snapshot tạo lúc khởi tạo.

## 7. Khi nào chọn Hide Delegate, Move Method hoặc projection?

Message Chains có nhiều nguồn gốc. Không có một kỹ thuật refactoring phù hợp cho mọi chuỗi:

| Tình huống | Lựa chọn cân nhắc | Vì sao |
| --- | --- | --- |
| Nhiều caller chỉ cần một **khái niệm ổn định** từ đối tượng gần nhất | **Hide Delegate**, ví dụ `shippingZoneCode()` | Ẩn đường dẫn nội bộ mà không thay policy |
| Caller lấy nhiều field của một đối tượng khác rồi **tự quyết định quy tắc của đối tượng ấy** | **Move Method** nếu đúng owner | Đưa bất biến/hành vi về nơi sở hữu dữ liệu |
| Nhiều field cùng mô tả một khái niệm có vòng đời riêng | **Extract Class** hoặc value object | Cung cấp API/đơn vị thay đổi có nghĩa |
| Caller là mapper của schema/API bên ngoài | **Giữ truy cập trong mapper** và tạo DTO/domain model nội bộ | Mapper được phép biết schema ngoài; cô lập phụ thuộc |
| UI cần đọc một nhóm dữ liệu để hiển thị | **Read model/DTO/projection** | Không làm domain entity phụ thuộc nhu cầu của từng màn hình |
| Hành vi cần dữ liệu và chính sách từ nhiều aggregate | **Domain policy/service** | Không ép một entity sở hữu quy tắc nó không kiểm soát |
| Chuỗi thực sự là fluent query builder | **Có thể giữ nguyên** | Không nhất thiết là điều hướng nhiều object |
| Chuỗi chỉ xuất hiện một lần, schema ổn định | **Đánh giá chi phí trước khi sửa** | Abstraction mới có thể đắt hơn coupling hiện có |

### 7.1. Hide Delegate nhưng phải diễn đạt ý nghĩa

`order.shippingZoneCode()` giải thích **giá trị** caller cần: vùng giao hàng đã chốt. Một method `getDeepCode()` hoặc `getAddressAreaCodeThroughRecipient()` vẫn mang tư duy về **cấu trúc** và không cho thấy mục đích. Đặt tên API theo ngôn ngữ nghiệp vụ giúp caller bớt lệ thuộc chi tiết.

Nếu `Order` có nhiều loại vùng như vùng thuế, vùng kho và vùng giao hàng, chỉ gọi `zoneCode()` có thể gây nhầm. Hợp đồng phải đủ chính xác để tránh dùng nhầm trong một phép tính tiền.

### 7.2. Cân nhắc value object thay hàng chục getter

Nếu các use case thường cùng cần vùng, mã bưu điện, phương thức giao và thời điểm đã chốt, một đối tượng kết quả có ý nghĩa sẽ tốt hơn mỗi field một forwarding method:

```ts
type ShippingDestination = Readonly<{
  zoneCode: ZoneCode;
  postalCode: string | null;
  capturedAtMs: number;
}>;

// API có thể có trong một mô hình phong phú hơn:
// order.shippingDestination(): ShippingDestination
```

Mô hình trên chỉ là **lựa chọn thiết kế khi có yêu cầu thật**, không phải đặc tả bổ sung của `OrderAfter`. Khi dùng nó, phải xác định mã bưu điện có thể thiếu không, mốc `capturedAtMs` do ai cung cấp và trạng thái đã chốt được lưu ở đâu; không tạo thêm field giả chỉ để làm ví dụ trông phức tạp.

Một value object cũng không phải giấy phép cho mọi service truy cập sâu vào các property lồng tiếp theo. Nó nên có **hợp đồng ổn định đúng với nhu cầu của consumer**, còn việc kiểm tra liên trường thuộc nơi sở hữu dữ liệu.

### 7.3. Move Method chỉ khi caller đang làm thay quy tắc nội tại

Xét một caller lặp qua `order.getLineSnapshots()` để tự kiểm tra giảm giá và tính tổng tiền. Nếu Order sở hữu bất biến giảm giá của các dòng, đó là ứng viên Move Method: thay bằng `order.amountToChargeVnd()`. Nhưng nếu caller đang kết hợp dữ liệu từ **nhiều đơn** để thống kê doanh số tháng, Order đơn lẻ không sở hữu toàn bộ phép tổng hợp.

Trong ví dụ vận chuyển, phí theo vùng có thể do một `ShippingPolicy` độc lập sở hữu, vì chính sách thay đổi theo nhà vận chuyển hoặc hợp đồng. Nếu chuyển `shippingFeeForZone` vào `Order` chỉ vì mã vùng hiện nằm trong Order, ta có thể làm ranh giới xấu đi. **Giảm số lời gọi không phải mục tiêu quan trọng hơn quyền sở hữu quy tắc.**

### 7.4. Extract Function chỉ đúng khi có hành vi chung

Một helper như sau có thể là bước chuyển tiếp ngắn hạn:

```ts
function deliveryZoneFromSnapshot(
  delivery: DeliverySnapshot
): ZoneCode {
  return delivery.recipient.address.location.serviceArea.code;
}
```

Nó giảm số chỗ phải chỉnh **đường truy cập** nhưng vẫn bắt caller nắm và truyền một `DeliverySnapshot` có shape lồng nhau. Nếu nhiều caller đang thao tác trực tiếp với `Order` và chỉ cần vùng, `order.shippingZoneCode()` rõ trách nhiệm hơn. Ngược lại, với mapper đã nhận một DTO và chỉ muốn dùng lại phép đọc trong module mapping, helper này có thể đủ và không cần thêm method vào Order.

### 7.5. Chuyển một chuỗi sâu thành nhiều biến không xóa coupling

```ts
// Chỉ đổi hình thức, chưa giảm sự hiểu biết về cấu trúc:
const delivery = order.getDeliverySnapshot();
const recipient = delivery.recipient;
const address = recipient.address;
const area = address.location.serviceArea;
const code = area.code;
```

Code có thể dễ debug từng bước hơn, nhưng vẫn phụ thuộc cùng đường dẫn. Cần phân biệt **refactor để dễ đọc** với **refactor giảm coupling**. Đôi khi tách biến là đủ cho một mapper; đôi khi phải thay bằng API có ý nghĩa.

## 8. Characterization test: giữ đúng hành vi khi giảm độ sâu truy cập

Ta cần đảm bảo thay `order.getDeliverySnapshot().recipient.address.location.serviceArea.code` bằng `order.shippingZoneCode()` **không đổi** mã vùng, tiền phí, thời gian dự kiến hoặc nhóm điều phối. Ví dụ Vitest dùng một hợp đồng chung cho trước/sau:

```ts
import { describe, expect, it } from "vitest";

type DeliveryScenario = Readonly<{
  quote(): ShippingQuote;
  routeGroup(): RouteGroup;
  snapshot(): DeliverySnapshot;
}>;

type DeliveryVariant = Readonly<{
  name: string;
  build(
    id: string,
    subtotalVnd: number,
    delivery: DeliverySnapshot
  ): DeliveryScenario;
}>;

const variants: DeliveryVariant[] = [
  {
    name: "trước: caller truy cập chuỗi sâu",
    build(id, subtotal, delivery) {
      const order = new OrderBefore(id, subtotal, delivery);
      return {
        quote: () => quoteShippingBefore(order),
        routeGroup: () => routeGroupBefore(order),
        snapshot: () => order.getDeliverySnapshot(),
      };
    },
  },
  {
    name: "sau: caller yêu cầu vùng giao hàng",
    build(id, subtotal, delivery) {
      const order = new OrderAfter(id, subtotal, delivery);
      return {
        quote: () => quoteShippingAfter(order),
        routeGroup: () => routeGroupAfter(order),
        snapshot: () => order.getDeliverySnapshot(),
      };
    },
  },
];

function sampleDelivery(zoneCode: ZoneCode): DeliverySnapshot {
  return {
    recipient: {
      displayName: " An ",
      address: {
        street: " 12 Phố Mẫu ",
        location: { serviceArea: { code: zoneCode } },
      },
    },
  };
}

const cases: Array<{
  zoneCode: ZoneCode;
  subtotalVnd: number;
  feeVnd: number;
  estimatedDays: number;
  routeGroup: RouteGroup;
}> = [
  {
    zoneCode: "city",
    subtotalVnd: 399_999,
    feeVnd: 15_000,
    estimatedDays: 1,
    routeGroup: "standard-route",
  },
  {
    zoneCode: "city",
    subtotalVnd: 400_000,
    feeVnd: 0,
    estimatedDays: 1,
    routeGroup: "standard-route",
  },
  {
    zoneCode: "suburb",
    subtotalVnd: 399_999,
    feeVnd: 25_000,
    estimatedDays: 2,
    routeGroup: "standard-route",
  },
  {
    zoneCode: "suburb",
    subtotalVnd: 400_000,
    feeVnd: 0,
    estimatedDays: 2,
    routeGroup: "standard-route",
  },
  {
    zoneCode: "remote",
    subtotalVnd: 900_000,
    feeVnd: 45_000,
    estimatedDays: 5,
    routeGroup: "manual-review",
  },
];

for (const variant of variants) {
  describe(variant.name, () => {
    for (const expected of cases) {
      it(
        expected.zoneCode + " / " + expected.subtotalVnd,
        () => {
          const scenario = variant.build(
            " order-15 ",
            expected.subtotalVnd,
            sampleDelivery(expected.zoneCode)
          );

          expect(scenario.quote()).toEqual({
            orderId: "order-15",
            zoneCode: expected.zoneCode,
            feeVnd: expected.feeVnd,
            estimatedDays: expected.estimatedDays,
          });
          expect(scenario.routeGroup()).toBe(expected.routeGroup);
        }
      );
    }

    it("từ chối subtotal âm, thập phân hoặc không hữu hạn", () => {
      for (const subtotal of [-1, 1.5, NaN, Infinity]) {
        expect(() =>
          variant.build("order-15", subtotal, sampleDelivery("city"))
        ).toThrow("INVALID_SUBTOTAL");
      }
    });

    it("từ chối vùng không hỗ trợ", () => {
      const unexpected = "island" as ZoneCode;
      expect(() =>
        variant.build("order-15", 100_000, sampleDelivery(unexpected))
      ).toThrow("UNSUPPORTED_ZONE");
    });

    it("từ chối mã đơn, người nhận hoặc đường rỗng", () => {
      expect(() =>
        variant.build("   ", 100_000, sampleDelivery("city"))
      ).toThrow("EMPTY_ORDER_ID");

      const noRecipient: DeliverySnapshot = {
        recipient: {
          displayName: " ",
          address: sampleDelivery("city").recipient.address,
        },
      };
      expect(() =>
        variant.build("order-15", 100_000, noRecipient)
      ).toThrow("EMPTY_RECIPIENT");

      const noStreet: DeliverySnapshot = {
        recipient: {
          displayName: "An",
          address: {
            street: " ",
            location: { serviceArea: { code: "city" } },
          },
        },
      };
      expect(() =>
        variant.build("order-15", 100_000, noStreet)
      ).toThrow("EMPTY_STREET");
    });

    it("địa chỉ được chuẩn hóa và trả bằng bản sao", () => {
      const scenario = variant.build(
        "order-15", 100_000, sampleDelivery("city")
      );
      expect(scenario.snapshot().recipient.displayName).toBe("An");
      expect(scenario.snapshot().recipient.address.street).toBe("12 Phố Mẫu");

      const external = scenario.snapshot();
      (
        external.recipient.address.location.serviceArea as
          { code: ZoneCode }
      ).code = "remote";
      expect(scenario.quote().zoneCode).toBe("city");
      expect(scenario.routeGroup()).toBe("standard-route");
    });
  });
}
```

Test bảo vệ các giá trị **độc lập theo đặc tả** (không chỉ kiểm tra “trước và sau giống nhau”). Vì hai phiên bản có thể cùng mắc một lỗi chính sách, việc kỳ vọng cụ thể `city` ở 400.000 được miễn phí còn `remote` vẫn phải trả 45.000 giúp test có ý nghĩa.

### Kiểm tra dữ liệu nguồn bị sửa sau khi tạo đơn

Vì hai constructor cùng dùng `copyDelivery`, việc sửa object nguồn sau khởi tạo không được làm đổi mã vùng đã chốt:

```ts
it("thay địa chỉ nguồn sau khi tạo đơn không đổi vùng đã chốt", () => {
  const source = sampleDelivery("city");
  const order = new OrderAfter("order-15", 100_000, source);

  (
    source.recipient.address.location.serviceArea as { code: ZoneCode }
  ).code = "remote";

  expect(order.shippingZoneCode()).toBe("city");
  expect(quoteShippingAfter(order).feeVnd).toBe(15_000);
});
```

Test này còn khẳng định điều kiện **snapshot tại lúc tạo đơn** đã có trong hợp đồng ví dụ. Nếu sản phẩm thật muốn lấy địa chỉ mới nhất tại thời điểm giao hàng, đó là **quy tắc thời gian khác** và cần thiết kế riêng, không nên âm thầm thay đổi cùng lượt refactoring Message Chains.

### Hạn chế của bộ test minh họa

Các test trên chỉ kiểm tra hàm thuần và constructor theo shape TypeScript. Chúng chưa kiểm tra JSON ngoài hệ thống, ORM lazy loading, nhiều request cập nhật đơn song song hoặc nhà vận chuyển. Khi áp dụng thật, cần test tích hợp cho việc lưu/khôi phục snapshot, quyền truy cập, version, thay đổi cấu trúc địa chỉ và các consumer của `getDeliverySnapshot()`. Không cần tạo test giả lập I/O trong bài nếu chưa có hợp đồng I/O được xác định.

## 9. Những nguy cơ dễ bị che khuất khi truy cập sâu

### 9.1. Optional chaining xử lý thiếu giá trị, không xử lý coupling

Xét mã sau:

```ts
// Ví dụ không nên áp dụng nếu thiếu địa chỉ phải là lỗi nghiệp vụ:
function unsafeRemoteFee(order: any): number {
  const zone = order?.delivery?.recipient?.address?.location
    ?.serviceArea?.code;
  return zone === "remote" ? 45_000 : 0;
}
```

Với một trường không tồn tại, kết quả `zone` là `undefined`, nhánh `remote` không được chọn và phí trở thành **0 VND**. Tính năng có vẻ “không crash”, nhưng business rule đã bị thay đổi: **thiếu địa chỉ không đồng nghĩa miễn phí giao hàng**.

Nếu hệ thống cho phép đơn chưa có địa chỉ khi đang ở trạng thái nháp, nên biểu diễn điều đó bằng hợp đồng rõ:

```ts
type Fulfillment =
  | Readonly<{ kind: "pickup"; storeId: string }>
  | Readonly<{
      kind: "delivery";
      destination: DeliverySnapshot;
    }>;

function zoneForDelivery(
  fulfillment: Fulfillment
): ZoneCode {
  if (fulfillment.kind !== "delivery") {
    throw new Error("DELIVERY_NOT_SELECTED");
  }
  return parseZoneCode(
    fulfillment.destination.recipient.address
      .location.serviceArea.code
  );
}
```

Ở đoạn này, `Fulfillment` là một **discriminated union** để phân biệt đơn nhận tại cửa hàng với đơn giao đến địa chỉ. Việc truy cập sâu nằm trong một function chuyển đổi có trách nhiệm rõ; caller không phải tự đoán trường nào có thể thiếu. Nếu cần cả hai loại đơn trong hệ thống thật, cần bổ sung quy tắc phí riêng cho pickup thay vì cố lấy `ZoneCode` ở đơn không giao hàng.

### 9.2. Chuỗi ORM có thể che nhiều lần truy vấn

```ts
// Minh họa ở mức khái niệm; cách nạp dữ liệu tùy ORM.
const code = order.customer.profile.address.region.code;
```

Nếu các quan hệ `customer`, `profile`, `address` hoặc `region` được nạp theo kiểu **lazy loading**, truy cập các getter có thể kích hoạt thêm I/O. Trong một vòng lặp nhiều đơn, mỗi đơn có thể gây nhiều truy vấn phụ — hiện tượng **N+1 query**. Nhưng điều này **không phải hệ quả tất yếu của dấu chấm**: với eager loading, projection hoặc object đã nằm hoàn toàn trong bộ nhớ, chuỗi có thể không truy vấn thêm gì.

Điều nên làm là kiểm tra **cơ chế ORM, SQL thực thi, số truy vấn và thời gian phản hồi** trước khi kết luận. Một projection lấy đúng `shippingZoneCode` trong một truy vấn có thể phù hợp cho màn hình danh sách, nhưng không vì vậy mà mọi code domain phải được viết theo shape của database. Tránh biến `order.shippingZoneCode()` thành một getter âm thầm gọi mạng/DB nếu caller tưởng đó là truy vấn thuần.

### 9.3. Mối phụ thuộc thời gian có thể bị lẫn trong chuỗi

Nếu `order.customer.profile.defaultAddress` là địa chỉ **hiện tại**, còn nghiệp vụ cần địa chỉ **đã chọn lúc chốt đơn**, cùng một chain có thể trả một giá trị hợp lệ về mặt kiểu nhưng **sai thời điểm**. Khi khách sửa địa chỉ sau khi đặt hàng, phí giao hàng lịch sử không nên tự đổi theo mặc định.

Vì vậy không chỉ hỏi “đi qua bao nhiêu đối tượng?” mà còn hỏi:

- Địa chỉ này là **snapshot** hay một liên kết tới object sống?
- Khi nào vùng giao hàng được quyết định: lúc tạo đơn, checkout hay bàn giao cho nhà vận chuyển?
- Đối tượng nào có quyền thay giá trị sau khi chốt đơn?
- Dữ liệu có được lưu cùng revision/version hoặc thời điểm phù hợp không?

Trường hợp cần chuyển địa chỉ thực tế sau khi tạo đơn là **một use case nghiệp vụ mới** (có thể cần tính lại giá và xin xác nhận), không chỉ là việc sửa setter hoặc rút ngắn Message Chains.

### 9.4. Nullability có thể phản ánh trạng thái nghiệp vụ thật

Một đơn `draft` chưa chọn giao hàng có thể chưa có `DeliverySnapshot`. Nếu API `order.shippingZoneCode()` ném `DELIVERY_NOT_SELECTED` trước khi chốt đích, đó có thể là thiết kế phù hợp. Ngược lại, một màn hình tạo đơn cần hiển thị “chưa chọn địa chỉ” như một trạng thái **bình thường**, nên dùng kiểu kết quả cho phép chưa sẵn sàng thay vì coi mọi `null` là lỗi.

Đừng chỉ thêm `?.` để né exception mà không định nghĩa các trạng thái hợp lệ và ý nghĩa của `undefined`. Vấn đề Message Chains được xử lý bằng **hợp đồng đúng ngữ nghĩa**, không phải bằng cú pháp null-safe.

## 10. Ranh giới dữ liệu: domain object, DTO, mapper và API

Không phải mọi tầng của ứng dụng đều cần giấu cùng một mức chi tiết.

### Domain object cần tránh rò cấu trúc vào logic nghiệp vụ

`OrderAfter.shippingZoneCode()` là một hợp đồng rõ: vùng của **địa chỉ giao hàng được chọn cho đơn**. Chính sách tính phí không phải hiểu object `recipient` hoặc vị trí field `serviceArea`. Khi thay cách tổ chức delivery snapshot, chỉ phần chủ sở hữu/mapping cần thích ứng.

### API DTO có thể chủ động công khai shape lồng nhau

Một response JSON hoặc payload cho một màn hình có thể có dạng:

```json
{
  "orderId": "order-15",
  "delivery": {
    "recipient": {
      "displayName": "An",
      "address": {
        "street": "12 Phố Mẫu",
        "location": {
          "serviceArea": { "code": "suburb" }
        }
      }
    }
  }
}
```

Với client đang phụ thuộc response này, **cấu trúc lồng nhau chính là hợp đồng công khai**. Không thể tùy tiện xóa các cấp để “giảm Message Chains” mà không có kế hoạch version/migration. Ở tầng nội bộ, một mapper có thể chuyển response đó sang `ShippingDestination` hoặc domain entity; từ đó phần nghiệp vụ phụ thuộc vào model nội bộ, không phải schema bên ngoài.

### Read model có thể phẳng để phục vụ nhu cầu truy vấn

Ví dụ một trang danh sách đơn chỉ cần vùng, trạng thái và số tiền:

```ts
type OrderListRow = Readonly<{
  orderId: string;
  shippingZoneCode: ZoneCode;
  subtotalVnd: number;
  statusLabel: string;
}>;
```

Một query/projection chuyên cho danh sách có thể đọc dữ liệu từ nhiều bảng hoặc nhiều object để tạo `OrderListRow`. Đây là **đúng trách nhiệm read model**, không phải bằng chứng cần đưa `statusLabel` vào domain `Order`. Nếu các lớp UI liên tục đi sâu qua dữ liệu của domain để chỉ lấy ba cột, một projection như vậy có thể làm giao diện ổn định hơn.

### Quyền và dữ liệu nhạy cảm không được che bằng một method thiếu kiểm soát

Một API `order.getCustomer().getProfile().getPrivateContact()` có thể vô tình làm lộ dữ liệu cá nhân đến thành phần không cần biết. Rút gọn thành `order.privateContact()` **không giải quyết quyền truy cập** nếu method vẫn trả thông tin cho mọi caller. Phải xác định quyền, mục đích sử dụng, ranh giới serialize, audit và giới hạn dữ liệu ở application/API boundary.

### Không chèn I/O ẩn vào getter chỉ để giảm chain

Nếu `order.shippingZoneCode()` tự gọi repository, HTTP hoặc SDK mỗi khi được đọc, tên method có thể khiến người dùng **không biết chi phí và cách lỗi**. Trong ví dụ, API chỉ đọc snapshot đã có, không gây side effect. Nếu thông tin thật sự phải được nạp bất đồng bộ, nên thể hiện trách nhiệm và cách gọi rõ ràng ở application service hoặc adapter có tên có nghĩa, rồi truyền dữ liệu đã nạp tới policy.

## 11. Những refactoring tưởng đã hết Message Chains nhưng chưa giải quyết gốc

### 11.1. Chỉ tách chain thành biến trung gian

`const recipient = order.getDeliverySnapshot().recipient` giúp debugger theo dõi dễ hơn, nhưng nếu mọi service vẫn lần từ `recipient.address` tới `serviceArea.code`, coupling về cấu trúc vẫn còn. Đây là cải thiện tính dễ đọc, không hẳn là giải quyết code smell.

### 11.2. Thêm một getter cho từng cấp ở mọi lớp

`Order.getRecipient()`, `Order.getAddress()`, `Order.getLocation()`, `Order.getServiceArea()` có thể khiến class có rất nhiều method chuyển tiếp không rõ use case. Một vài API có nghĩa là hữu ích; thêm toàn bộ đường ủy quyền chỉ để xóa dấu chấm có thể tạo **Middle Man/Lazy Class** và API phình to.

### 11.3. Move Method đến đối tượng không sở hữu policy

Chuyển `shippingFeeForZone` vào `Recipient` chỉ vì `Recipient` có địa chỉ có thể gây sai owner: người nhận không sở hữu bảng giá giao hàng. Chuyển phép tính vào `Order` cũng có thể không phù hợp nếu fee do provider hoặc hợp đồng tuyến thay đổi độc lập. Tách **dữ liệu cần thiết** khỏi **quy tắc quyết định**.

### 11.4. Sao chép mọi field lên object cấp trên

Một cách làm dễ dãi là thêm `order.zoneCode`, `order.regionCode`, `order.addressZone`, `order.customerZone` như các field mutable song song. Nếu mỗi bản sao phải được cập nhật khi địa chỉ đổi, hệ thống xuất hiện **nhiều nguồn sự thật** và Mutable Data. API truy vấn có nghĩa hoặc snapshot bất biến sẽ an toàn hơn khi không cần lưu một field suy ra mới.

### 11.5. Coi mọi chuỗi trong DTO là lỗi

Một mapper đọc `payload.data.order.delivery.address` là chuyện bình thường nếu nhiệm vụ của nó là xử lý schema đó. Tạo hàng loạt class/hàm forwarding trong layer mapping mà không làm giảm phụ thuộc nào có thể chỉ tăng chi phí. Hãy ưu tiên cô lập truy cập schema vào **một ranh giới mapping có chủ đích**.

### 11.6. Dùng `?.` và fallback không đúng nghiệp vụ

`const zone = input?.delivery?.address?.zone ?? "city"` có thể biến một đơn thiếu địa chỉ thành đơn mặc định vùng nội thành, khiến phí thấp sai. Chính sách fallback cần được đặc tả và test; nếu không có, phải báo lỗi hoặc trả trạng thái thiếu dữ liệu.

### 11.7. Trả thẳng tham chiếu mutable trong API mới

Một method `order.shippingDestination()` trả object nội bộ đang có thể bị sửa bởi caller có thể cho phép thay đổi địa chỉ chốt mà không qua validation/version. Hide Delegate không thay cho **encapsulation**: cân nhắc bản sao bất biến hoặc value object với API bảo vệ trạng thái.

### 11.8. Giảm chuỗi nhưng làm mất nghĩa thời gian

Nếu trước refactor hệ thống dùng địa chỉ đã chốt còn sau đó getter mới tự đọc địa chỉ mặc định hiện tại, phí có thể thay đổi khi khách sửa profile. Không thể khẳng định refactor giữ hành vi nếu chưa kiểm tra **snapshot, thời điểm và nguồn dữ liệu**.

### 11.9. Giấu truy vấn ORM mà không đo hiệu năng

Một helper đẹp tên `order.shippingZoneCode()` nhưng thực hiện chuỗi lazy load có thể tạo nhiều truy vấn trong vòng lặp. Cần quan sát SQL/trace, chọn projection hoặc cách nạp phù hợp. Số dấu chấm giảm không đảm bảo thời gian phản hồi giảm.

### 11.10. Nhầm chuỗi phương thức trên một builder với việc đi qua object graph

`query.select(...).where(...).orderBy(...)` có thể là một giao thức fluent API rõ ràng. Nếu mỗi lời gọi trả cùng builder hoặc một biểu thức truy vấn bất biến, nó không phải bằng chứng service đang hiểu sâu cấu trúc domain. Cần xem **đối tượng nhận ở mỗi bước** và **tri thức caller phụ thuộc**, không phán đoán bằng hình dáng.

## 12. Quy trình nhận diện và xử lý Message Chains theo bằng chứng

Một cách làm có thể áp dụng trong code review:

1. **Liệt kê chuỗi thực tế.** Tìm các đường truy cập đối tượng qua nhiều cấp ở application service, domain logic, controller, mapper và report. Phân biệt getter, property, fluent API và quan hệ ORM. Công cụ tìm kiếm hoặc phân tích tĩnh giúp tạo danh sách **ứng viên**, không tự phán quyết code smell.
2. **Ghi ý định của caller.** Caller muốn “vùng giao hàng của đơn”, “giá cần thanh toán”, “tên hiển thị” hay “một bản ghi API”? Một cách viết dài có thể che một nhu cầu đơn giản mà API hiện chưa cung cấp.
3. **Xác định điểm bắt đầu và owner.** Ai sở hữu dữ liệu? Nó là snapshot, DTO, entity sống hay quan hệ lazy load? Cấu trúc nào được phép thay đổi độc lập với chức năng gọi?
4. **Tìm nơi cùng biết một đường đi.** Nếu nhiều caller cùng viết `recipient.address.location.serviceArea.code`, đánh giá thay đổi cấu trúc sẽ buộc sửa bao nhiêu module. Phân biệt các caller thực sự thuộc cùng use case với các mapper hợp lệ.
5. **Xem ai đang ra quyết định nghiệp vụ.** Nếu caller chỉ đọc một giá trị, Hide Delegate hoặc projection có thể đủ. Nếu caller đang đọc sâu nhiều dữ liệu để tự giữ bất biến của đối tượng khác, cân nhắc Move Method. Nếu quy tắc cần nhiều aggregate, chọn domain policy phù hợp.
6. **Ghi hợp đồng và characterization test.** Bảo vệ kết quả thường, biên, lỗi, nguồn dữ liệu, timestamp, quyền và side effect trong phạm vi thực tế. Ví dụ của bài yêu cầu vùng `remote` không được tự miễn phí và không lấy địa chỉ mới nhất của khách thay cho snapshot.
7. **Thiết kế API theo ngôn ngữ nghiệp vụ.** Ưu tiên tên như `shippingZoneCode()` hoặc `shippingDestination()` hơn `getNestedServiceAreaCode()`. Chỉ cung cấp những giá trị và hành vi mà caller có lý do sử dụng.
8. **Di chuyển caller có kiểm soát.** Thay từng đường gọi bằng hợp đồng mới; không xóa `getDeliverySnapshot()` khi còn consumer hợp lệ. Xem public API, mapper, serialization và DI trước khi đổi chữ ký.
9. **Xem lại phụ thuộc và hiệu năng.** Bảo đảm getter mới không giấu I/O; kiểm tra truy vấn ORM khi có lazy load; bảo vệ ranh giới quyền và snapshot có thể bị sửa.
10. **Đánh giá lợi ích thực.** Mỗi thay đổi cấu trúc địa chỉ có còn lan tới nhiều chính sách không? Số chỗ cần hiểu cây dữ liệu có giảm không? Có tạo thêm lớp trung gian hoặc method chuyển tiếp không có ý nghĩa không?

### Đọc chỉ số một cách đúng mức

| Chỉ số hoặc tín hiệu | Có thể gợi ý | Giới hạn cần nhớ |
| --- | --- | --- |
| Số cấp truy cập trong một biểu thức | Chuỗi có thể khó hiểu | Không có ngưỡng số dấu chấm tự động xác nhận smell |
| Số caller lặp cùng đường địa chỉ | Cấu trúc nội bộ có thể bị lộ rộng | Có thể là những mapper của cùng schema công khai |
| Số file phải sửa khi đổi một cấp dữ liệu | Nguy cơ Shotgun Surgery | Một lần thay đổi cụ thể chưa phản ánh mọi quy tắc |
| Số getter chỉ forwarding trong Order | Có thể xuất hiện Middle Man | Một số truy vấn có nghĩa vẫn mang giá trị |
| Số lỗi `undefined` sau thay đổi schema | Coupling và validation ở boundary có thể yếu | Không chứng minh mọi lỗi do Message Chains |
| Số SQL query khi render danh sách | Có thể xuất hiện lazy-loading/N+1 | Property access trong bộ nhớ không nhất thiết truy vấn DB |
| Unit test chính sách không cần cấu trúc Order | Ranh giới policy có thể đã được tách đúng | Không thay thế test mapping, persistence hoặc API |

Một chỉ số như “độ dài tối đa chuỗi” có thể giúp **ưu tiên nơi đọc**, nhưng không hiểu ranh giới domain, API, quyền hay vòng đời dữ liệu. Đánh giá nên gắn với những lần sửa thực tế, lỗi sản phẩm và mức dễ hiểu của API.

## 13. Bài tập nhận diện, lựa chọn và bảo vệ hành vi

### Tình huống A — tính phí qua một chuỗi lồng sâu

```ts
const zone = order.getDeliverySnapshot().recipient
  .address.location.serviceArea.code;
const feeVnd = shippingFeeForZone(zone, order.subtotalVnd);
```

**Hỏi:** Phần nào là ứng viên Message Chains, và chuyển toàn bộ phép tính `shippingFeeForZone` vào `Order` có bắt buộc không?

Gợi ý: việc service biết đường đi đến `ZoneCode` là coupling với cấu trúc giao hàng. `Order.shippingZoneCode()` hoặc một `ShippingDestination` hợp đồng ổn định có thể ẩn chi tiết. Phí theo vùng vẫn có thể thuộc chính sách vận chuyển độc lập; không chuyển toàn bộ phí vào Order nếu Order không sở hữu lý do thay đổi của giá.

### Tình huống B — một mapper JSON đọc năm cấp

Một adapter chuyển `payload.data.customer.contact.deliveryAddress.geo.zone` thành `CustomerDeliveryDto`. Nó chỉ chạy ở boundary và không bị sao chép sang business services.

**Hỏi:** Có cần tạo năm lớp wrapper để mỗi dấu chấm là một method không?

Gợi ý: không mặc định. Mapper **có trách nhiệm** biết schema ngoài, validate dữ liệu và tạo model ổn định nội bộ. Nếu schema thay đổi, mapper là nơi thích hợp để thích ứng. Tạo wrapper chỉ để giảm số dấu chấm có thể làm cấu trúc phức tạp hơn.

### Tình huống C — optional chaining che lỗi

```ts
const zone = order?.delivery?.address?.zone ?? "city";
```

**Hỏi:** Vì sao cách viết này có thể nguy hiểm nếu `city` được giảm phí so với `remote`?

Gợi ý: một đơn thiếu địa chỉ bị âm thầm coi như ở `city`. Cần định nghĩa trạng thái không có địa chỉ: từ chối báo giá, yêu cầu người dùng chọn đích, hay áp dụng một chính sách fallback **đã được duyệt**. `?.` chỉ giải quyết lỗi truy cập `null`, không quyết định đúng nghiệp vụ.

### Tình huống D — UI xây read model

Một trang liệt kê đơn dùng `order.customer.profile.displayName`, `order.delivery.recipient.address.street` và `order.status.label`. Reviewer đề xuất thêm ba method vào `Order` để “tuân thủ Law of Demeter”.

**Hỏi:** Có thể có giải pháp khác rõ ràng hơn không?

Gợi ý: một `OrderListRow` hoặc DTO chuyên cho màn hình có thể tốt hơn việc khiến Order biết mọi nhu cầu trình bày. Phải đánh giá đây là projection/query hay nghiệp vụ nội tại của Order. Không nên dùng số dấu chấm làm lý do duy nhất tạo domain method.

### Tình huống E — thay cấu trúc nhưng giữ nghĩa

Team đổi mô hình từ `address.location.serviceArea.code` sang `destination.zoneCode`, trong khi phí và phân tuyến vẫn như cũ. Ba module nghiệp vụ đều gọi đường cũ.

**Hỏi:** Refactoring nào làm thay đổi này ít lan truyền hơn?

Gợi ý: cung cấp `shippingZoneCode()` hoặc value object đích giao hàng có nghĩa, rồi chuyển caller sang hợp đồng ấy. Test trước/sau cho các vùng và ngưỡng phí; trong lần thay cấu trúc tiếp theo, phần policy không phải sửa vì đường đi thay đổi.

### Tình huống F — ORM và N+1

Một endpoint danh sách 500 đơn dùng `order.customer.address.region.code`. Log SQL cho thấy hàng trăm truy vấn để tải quan hệ. Team định thêm `order.shippingZoneCode()` và tuyên bố đã giải quyết hiệu năng.

**Hỏi:** Nhận định đó còn thiếu gì?

Gợi ý: method mới có thể vẫn đi qua cùng các quan hệ lazy load. Cần xem ORM query plan, chọn eager loading hoặc projection phù hợp, đo lại SQL và latency. Hide Delegate là giải pháp **coupling về thiết kế**, không tự động là giải pháp N+1.

### Tình huống G — chain dài nhưng là fluent API

```ts
const query = db.select("id").from("orders")
  .where("status", "paid").limit(20);
```

**Hỏi:** Vì sao chưa đủ căn cứ coi đây là Message Chains?

Gợi ý: nếu các method đang cấu thành một query builder theo giao thức rõ, caller không nhất thiết đang điều hướng các đối tượng domain lồng sâu. Cần hiểu contract của builder, cách tạo query và rủi ro thực tế; không kết luận chỉ từ dấu chấm.

### Tình huống H — nhiều getter khiến Order phình to

Sau khi đọc về Message Chains, nhóm thêm `order.recipientName()`, `order.street()`, `order.addressRegion()`, `order.serviceArea()`, `order.postalCode()` và hàng chục method khác, phần lớn chỉ forward property.

**Hỏi:** Vấn đề nào có thể xuất hiện và hướng điều chỉnh là gì?

Gợi ý: Order có thể trở thành một **Middle Man** cho mọi nhu cầu UI, buộc phải thay API khi chi tiết trình bày đổi. Nhóm các thông tin thực sự thuộc cùng một khái niệm thành value object hoặc projection, và chỉ giữ các API có ý nghĩa nghiệp vụ mà nhiều use case cần.

### Tình huống I — giá trị đúng kiểu nhưng sai thời điểm

Khi đơn được đặt, khách chọn giao ở `remote`. Sau đó khách đổi địa chỉ mặc định về `city`. Service tính phí lúc giao hàng thông qua `order.customer.profile.defaultAddress.zone`.

**Hỏi:** Đây là lỗi gì và có giải quyết được chỉ bằng `order.zoneCode()` không?

Gợi ý: có thể là lỗi **sai nguồn và thời điểm chốt dữ liệu**. Một getter rút gọn nếu vẫn đọc địa chỉ mặc định hiện tại sẽ giữ nguyên vấn đề. Cần quyết định snapshot giao hàng của đơn, quyền đổi địa chỉ, chính sách tính lại phí và hành vi đối với đơn lịch sử.

## 14. Checklist review: chuỗi sâu có đang làm lộ cấu trúc không?

### Nhận diện

- Caller đang đi qua **nhiều object khác nhau** hay đang dùng một fluent API?
- Caller cần một **ý định nghiệp vụ** như vùng giao hàng hay thực sự cần toàn bộ cấu trúc lồng nhau?
- Có bao nhiêu nơi biết cùng một đường truy cập? Khi schema đổi, những nơi nào phải sửa?
- Chuỗi nằm trong mapper/projection có trách nhiệm đọc schema hay trong code ra quyết định nghiệp vụ?
- Có điều kiện `null`/`undefined` nào bị xử lý bằng fallback không có chính sách rõ ràng không?

### Chọn ranh giới

- Ai sở hữu dữ liệu, bất biến và thời điểm dữ liệu có hiệu lực?
- Hide Delegate bằng method **có nghĩa** có giúp caller phụ thuộc ít chi tiết hơn không?
- Nếu cần nhiều thông tin liên quan, value object hoặc projection có phù hợp hơn hàng loạt getter không?
- Nếu caller tự thực hiện quy tắc của một đối tượng khác, Move Method có đúng owner hay cần domain policy riêng?
- Có giữ được consumer của API snapshot/DTO hiện hành khi thay đổi ranh giới không?

### Kiểm chứng

- Test có bảo vệ các vùng, giá tiền, ngưỡng, ngày ước tính, lỗi và nhóm điều phối không?
- Có phân biệt snapshot đã chốt với dữ liệu hiện tại của khách hàng không?
- Getter mới có gây thêm truy vấn ORM, I/O ẩn hoặc lộ reference mutable không?
- Nếu API nhận JSON ngoài hệ thống, việc validate shape và mã vùng đã được giữ chưa?
- Số nơi phụ thuộc cấu trúc lồng nhau có giảm mà không tạo thêm Middle Man hoặc Large Class không?

**Điểm cần nhớ:** Message Chains là dấu hiệu caller có thể **biết quá nhiều về đường đi tới dữ liệu**. Điều cần giảm không phải dấu chấm, mà là **coupling vào cấu trúc trung gian không thuộc trách nhiệm của caller**. Hãy đặt tên API theo ý định, giữ chính sách ở đúng owner, cho phép mapper/projection hiểu schema khi đó là nhiệm vụ của chúng, và dùng test cùng bằng chứng thay đổi thực tế để quyết định nên Hide Delegate, Move Method hay giữ nguyên.
