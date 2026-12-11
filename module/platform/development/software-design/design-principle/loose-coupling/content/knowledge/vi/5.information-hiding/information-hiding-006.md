# Giảm chuỗi truy cập xuyên qua nhiều đối tượng

## Mục tiêu bài học

Trong thiết kế liên kết lỏng (Loose Coupling), một thành phần nên cộng tác với các đối tượng qua những hợp đồng có phạm vi rõ. Khi mã nguồn liên tục đi xuyên qua nhiều đối tượng để lấy dữ liệu hoặc điều khiển hành vi, thành phần gọi bắt đầu phụ thuộc vào cấu trúc bên trong của cả một nhóm đối tượng. Chỉ một thay đổi nhỏ ở cấu trúc đó cũng có thể buộc nhiều nơi phải sửa.

Bài học này tập trung vào cách nhận diện và giảm chuỗi truy cập như `a.getB().getC().getD()`, đồng thời giữ trách nhiệm đúng chỗ. Sau bài học, bạn có thể:

- Nhận diện chuỗi truy cập đang làm lộ cấu trúc đối tượng.
- Giải thích mối liên hệ giữa chuỗi truy cập, encapsulation, information hiding và Law of Demeter.
- Chuyển thao tác về đối tượng sở hữu dữ liệu hoặc hành vi cần thiết.
- Thiết kế phương thức và kiểu kết quả có tên theo ý định nghiệp vụ.
- Phân biệt điều hướng đối tượng với method chaining có chủ đích và dữ liệu dạng DTO.
- Kiểm thử hành vi qua ranh giới ổn định thay vì kiểm tra từng bước truy cập nội bộ.

## 1. Chuỗi truy cập xuyên qua nhiều đối tượng là gì?

Chuỗi truy cập xuất hiện khi một thành phần bắt đầu từ một đối tượng rồi lần lượt lấy các đối tượng hoặc thuộc tính bên trong nó để tiếp tục truy cập:

```typescript
const city = order.getCustomer().getProfile().getAddress().getCity();
```

Đoạn mã cho thấy nơi gọi cần biết `Order` chứa `Customer`, `Customer` có `Profile`, `Profile` có `Address` và `Address` có `City`. Nếu cấu trúc này thay đổi, nơi gọi có thể phải đổi dù yêu cầu nghiệp vụ “lấy thành phố giao hàng” vẫn giữ nguyên.

Một chuỗi dài không tự động là lỗi. Vấn đề nằm ở **kiến thức về cấu trúc nội bộ bị lan ra ngoài ranh giới sở hữu**. Khi nhiều module tự điều hướng qua cùng một nhóm đối tượng, chúng cùng phụ thuộc vào cách tổ chức dữ liệu của nhóm đó.

### Ví dụ về sự lan truyền thay đổi

Giả sử ban đầu `Order` giữ trực tiếp `Customer`, và `Customer` giữ `Address`. Sau này hệ thống thay đổi để khách hàng có nhiều địa chỉ và đơn hàng lưu riêng địa chỉ giao hàng đã chốt tại thời điểm mua:

```text
Trước:
Order -> Customer -> Address -> City

Sau:
Order -> ShippingAddress -> City
Customer -> AddressBook -> Address
```

Nếu nhiều thành phần đều viết `order.customer.address.city`, mỗi nơi phải hiểu cách chọn địa chỉ mới. Ngược lại, nếu bên ngoài chỉ yêu cầu `order.shippingDestination()` hoặc `order.createShipmentRequest()`, phần thay đổi cấu trúc có thể được xử lý bên trong mô hình đơn hàng.

## 2. Vì sao chuỗi truy cập làm giảm khả năng bảo trì?

Một chuỗi điều hướng xuyên qua nhiều đối tượng thường tạo ra một hoặc nhiều vấn đề sau:

| Vấn đề | Biểu hiện | Hệ quả |
|---|---|---|
| Rò rỉ cấu trúc | Module gọi biết các đối tượng lồng nhau và tên thuộc tính nội bộ. | Đổi cấu trúc dữ liệu làm nhiều bên gọi bị ảnh hưởng. |
| Phụ thuộc vào chi tiết không thuộc trách nhiệm | Controller tự tìm địa chỉ trong hồ sơ khách hàng để tạo nhãn giao hàng. | Logic nghiệp vụ bị phân tán ra khỏi đối tượng sở hữu thông tin. |
| Lặp lại quy tắc | Nhiều nơi tự đi qua cùng chuỗi và tự chọn dữ liệu. | Các nơi có thể xử lý khác nhau khi quy tắc thay đổi. |
| Kiểm thử mong manh | Test phải dựng nhiều object lồng nhau hoặc mock từng lời gọi trung gian. | Test tập trung vào cấu trúc nội bộ và dễ hỏng khi refactor. |
| Khó kiểm soát trạng thái | Bên gọi nhận một object nội bộ rồi đọc hoặc sửa trực tiếp. | Encapsulation suy yếu, khó xác định nơi chịu trách nhiệm bảo vệ bất biến. |

Chuỗi truy cập cũng có thể khiến bên gọi phụ thuộc vào các quyết định mà nó không cần quan tâm. Ví dụ, một trang hiển thị chỉ cần tên người nhận, nhưng lại phải biết tên được lưu trong `customer.profile.contact.name`. Tên người nhận là dữ liệu mà mô hình hóa đơn hoặc đơn hàng có thể cung cấp bằng một thao tác có ý nghĩa hơn.

## 3. Nguyên tắc liên quan: Information Hiding và Law of Demeter

### Information Hiding (che giấu thông tin)

Information Hiding yêu cầu một module che giấu các quyết định và cấu trúc có thể thay đổi bên trong nó. Bên ngoài tương tác qua hợp đồng công khai, chỉ gồm những gì bên sử dụng thực sự cần.

Với chuỗi truy cập, điều cần che giấu thường là:

- cấu trúc các object lồng nhau;
- cách tìm một giá trị trong các object con;
- quy tắc chọn dữ liệu hoặc tính toán dựa trên trạng thái nội bộ;
- cách một đối tượng phối hợp với các đối tượng con để hoàn thành thao tác.

Che giấu thông tin không có nghĩa là biến mọi thuộc tính thành private hoặc cấm mọi getter. Một getter trả về dữ liệu ổn định, có ý nghĩa và cần cho người dùng API có thể hoàn toàn hợp lý. Câu hỏi quan trọng là: **bên gọi có cần biết cấu trúc bên trong để hoàn thành công việc của nó không?**

### Law of Demeter (nguyên tắc Demeter)

Law of Demeter thường được diễn đạt bằng quy tắc thực hành: một đối tượng nên gửi thông điệp cho những đối tượng mà nó biết trực tiếp, chẳng hạn:

- chính nó;
- các trường hoặc collaborator trực tiếp của nó;
- đối tượng được truyền vào như tham số;
- đối tượng do nó tạo ra trong phạm vi thao tác.

Nó không nên thường xuyên đi qua một đối tượng trung gian để điều khiển hoặc khám phá một đối tượng sâu hơn. Cách viết `order.customer.address.city` là dấu hiệu cần xem xét vì `Order` bị bỏ qua như một ranh giới có thể cung cấp hành vi phù hợp.

Đây là heuristic thiết kế, không phải luật cú pháp đếm dấu chấm. Một method chain trên builder hoặc pipeline có thể là API chủ đích. Một DTO bất biến có thể được đọc theo cấu trúc lồng nhau khi cấu trúc đó chính là hợp đồng dữ liệu được công bố. Hãy đánh giá mức độ rò rỉ cấu trúc và tác động khi thay đổi thay vì chỉ đếm số dấu chấm.

## 4. Chuyển yêu cầu về đúng đối tượng sở hữu

Một cách cải tiến thường hiệu quả là thay việc “lấy dữ liệu qua nhiều object rồi tự quyết định” bằng việc “yêu cầu đối tượng sở hữu thực hiện thao tác có ý nghĩa”. Đây thường được gọi là *Tell, Don't Ask*: nói cho đối tượng biết cần làm gì, thay vì hỏi nhiều trạng thái của nó rồi tự thao tác từ bên ngoài.

### Ví dụ 1: tính chiết khấu thành viên

Phiên bản có điều hướng và thao tác từ bên ngoài:

```typescript
if (order.getCustomer().getMembership().getTier() === "GOLD") {
  order.setDiscount(order.getSubtotal() * 0.1);
}
```

Đoạn mã này buộc nơi gọi phải biết khách hàng có membership, membership có tier và tier `GOLD` được giảm theo một tỷ lệ cụ thể. Quy tắc chiết khấu cũng nằm ngoài đối tượng đang quản lý đơn hàng.

Có thể chuyển hành vi vào mô hình miền:

```typescript
class Order {
  constructor(
    private readonly customer: Customer,
    private readonly subtotal: Money,
    private discount: Money,
  ) {}

  applyEligibleMembershipDiscount(): void {
    const rate = this.customer.membershipDiscountRate();
    this.discount = this.subtotal.multiply(rate);
  }
}

class Customer {
  constructor(private readonly membership: Membership) {}

  membershipDiscountRate(): number {
    return this.membership.discountRate();
  }
}

class Membership {
  constructor(private readonly tier: string) {}

  discountRate(): number {
    return this.tier === "GOLD" ? 0.1 : 0;
  }
}
```

Nơi sử dụng chỉ cần gọi:

```typescript
order.applyEligibleMembershipDiscount();
```

`Order` cộng tác với collaborator trực tiếp `Customer`; `Customer` chịu trách nhiệm hiểu membership của nó. Bên gọi không cần biết membership được biểu diễn bằng lớp nào hoặc có những cấp nào. Trong hệ thống thực tế, quy tắc có thể nằm ở một `DiscountPolicy` riêng nếu nó được chia sẻ hoặc thay đổi độc lập; nguyên tắc vẫn là giữ quyết định ở nơi có trách nhiệm phù hợp.

### Ví dụ 2: tạo yêu cầu giao hàng

Phiên bản điều hướng từ service:

```typescript
async function dispatch(order: Order, carrier: CarrierGateway) {
  const customer = order.customer;
  const address = customer.profile.shippingAddress;

  await carrier.createLabel({
    orderId: order.id,
    recipient: customer.profile.fullName,
    street: address.street,
    city: address.city,
    postalCode: address.postalCode,
    itemCount: order.items.length,
  });
}
```

Service phải biết cách `Order` chứa `Customer`, cách `Customer` chứa `Profile`, cách profile chứa địa chỉ và cách đơn hàng lưu item. Nếu thay mô hình khách hàng hoặc địa chỉ giao hàng, service này có thể phải sửa.

Ta có thể để mô hình đơn hàng cung cấp một bản mô tả giao hàng có chủ đích:

```typescript
type ShipmentRequest = Readonly<{
  orderId: string;
  recipient: string;
  street: string;
  city: string;
  postalCode: string;
  itemCount: number;
}>;

class Customer {
  constructor(
    private readonly profile: CustomerProfile,
  ) {}

  shippingRecipient(): Readonly<{ name: string; address: ShippingAddress }> {
    return {
      name: this.profile.fullName(),
      address: this.profile.shippingAddressSnapshot(),
    };
  }
}

class Order {
  constructor(
    private readonly id: string,
    private readonly customer: Customer,
    private readonly items: readonly OrderItem[],
  ) {}

  createShipmentRequest(): ShipmentRequest {
    const recipient = this.customer.shippingRecipient();

    return {
      orderId: this.id,
      recipient: recipient.name,
      street: recipient.address.street,
      city: recipient.address.city,
      postalCode: recipient.address.postalCode,
      itemCount: this.items.length,
    };
  }
}

async function dispatch(order: Order, carrier: CarrierGateway) {
  await carrier.createLabel(order.createShipmentRequest());
}
```

Service chỉ cần yêu cầu `Order` tạo một `ShipmentRequest`, sau đó chuyển yêu cầu này cho cổng vận chuyển. `ShipmentRequest` là dữ liệu bất biến được tạo có chủ đích cho ranh giới giao tiếp; nó không phải object nội bộ có thể bị bên ngoài sửa ngược vào trạng thái đơn hàng.

Trong ví dụ, `Order` vẫn phối hợp với `Customer` và các `OrderItem` mà nó trực tiếp sở hữu. Điều quan trọng là service không phải biết đường dẫn thuộc tính bên trong những đối tượng đó. Nếu trách nhiệm tạo shipment request trở nên lớn hoặc được nhiều luồng dùng chung, có thể tách một factory/domain service có hợp đồng rõ ràng và truyền vào các dữ liệu cần thiết.

## 5. Các cách refactor chuỗi truy cập

Không có một cách thay thế duy nhất cho mọi chuỗi. Chọn theo loại công việc mà bên gọi đang thực hiện.

| Tình huống | Cách cải tiến thường phù hợp | Ví dụ tên API |
|---|---|---|
| Bên gọi cần yêu cầu hành vi của object con | Thêm thao tác có ý nghĩa trên object sở hữu hoặc aggregate root. | `order.cancel()` |
| Bên gọi cần một giá trị đã được tính từ nhiều object | Cung cấp một truy vấn có tên theo ý định, trả về giá trị hoặc value object. | `invoice.customerDisplayName()` |
| Bên gọi cần dữ liệu cho một ranh giới khác | Tạo DTO/command/query result bất biến và có cấu trúc công bố rõ. | `order.createShipmentRequest()` |
| Nhiều nơi lặp lại cùng một quy tắc | Đưa quy tắc vào domain object, policy hoặc domain service có trách nhiệm rõ. | `discountPolicy.calculateFor(order)` |
| Bên gọi phải phối hợp nhiều collaborator độc lập | Giữ điều phối trong application service, nhưng chỉ gọi trực tiếp các collaborator được inject. | `checkoutService.checkout(command)` |
| Một object con cần được thay thế độc lập | Công bố interface/port nhỏ và để adapter triển khai. | `PaymentGateway.authorize()` |

### 5.1. Thêm phương thức theo ý định

Thay vì công khai toàn bộ đường dẫn dữ liệu, hãy cung cấp một phương thức trả lời đúng câu hỏi của bên sử dụng:

```typescript
// Truy cập cấu trúc
const canShip = order.customer.address.isDeliverable();

// Truy vấn theo ý định
const canShip = order.hasDeliverableDestination();
```

Phương thức mới che giấu cách xác định địa chỉ giao hàng. Nếu quy tắc thay đổi để kiểm tra vùng phục vụ hoặc trạng thái địa chỉ, phần thay đổi được giữ trong ranh giới của `Order` hoặc collaborator mà `Order` sử dụng.

### 5.2. Trả về value object hoặc DTO có chủ đích

Đôi khi bên gọi thật sự cần một tập dữ liệu. Khi đó, trả về một kiểu kết quả được thiết kế cho nhu cầu đó:

```typescript
type CustomerSummary = Readonly<{
  displayName: string;
  contactEmail: string;
}>;

class Customer {
  summary(): CustomerSummary {
    return {
      displayName: this.profile.displayName(),
      contactEmail: this.contact.email(),
    };
  }
}
```

Đối tượng trả về nên có phạm vi nhỏ, bất biến nếu có thể và không để lộ reference có thể sửa trạng thái nội bộ. Đặt tên theo mục đích sử dụng, chẳng hạn `CustomerSummary`, thay vì trả toàn bộ entity hoặc một object nội bộ không rõ hợp đồng.

### 5.3. Giữ điều phối ở application service khi phù hợp

Không nên ép mọi hành vi vào entity. Application service có thể điều phối nhiều collaborator độc lập:

```typescript
class CheckoutApplicationService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentGateway,
    private readonly receipts: ReceiptSender,
  ) {}

  async checkout(command: CheckoutCommand): Promise<void> {
    const order = await this.orders.get(command.orderId);
    const payment = await this.payments.authorize(order.paymentRequest());
    order.markPaid(payment.reference);
    await this.orders.save(order);
    await this.receipts.send(order.receiptDetails());
  }
}
```

Application service biết trực tiếp các collaborator mà nó điều phối qua constructor injection. Nó không cần đi xuyên qua `order.customer.profile...` để tìm dữ liệu. Các entity chịu trách nhiệm bảo vệ quy tắc và cung cấp dữ liệu/hành vi có ý nghĩa cho use case.

## 6. Method chaining không phải lúc nào cũng là chuỗi truy cập xấu

Không nên áp dụng quy tắc “cứ có nhiều dấu chấm là phải refactor”. Hãy phân biệt điều hướng qua object nội bộ với API fluent được thiết kế để nối thao tác.

| Dạng mã | Nhận định |
|---|---|
| `order.customer.profile.address.city` | Thường là điều hướng qua cấu trúc nội bộ; cần xem có thể yêu cầu `Order` cung cấp điểm đến hay không. |
| `query.where(...).orderBy(...).limit(20)` | Có thể là fluent API có chủ đích; mỗi bước cấu hình cùng một query builder. |
| `items.filter(...).map(...).sort(...)` | Pipeline xử lý collection; không nhất thiết làm lộ cấu trúc object nội bộ. |
| `builder.withHeader(...).withTimeout(...).build()` | Builder được thiết kế để nối thao tác cấu hình. |
| `response.data.customer.address.city` | Có thể chấp nhận nếu `response.data` là DTO công khai của API; cần cân nhắc phiên bản và ổn định của hợp đồng dữ liệu. |

Hãy đặt câu hỏi: các bước có đang điều hướng qua những collaborator nội bộ không? Bên gọi có phải biết cấu trúc sở hữu của một thành phần khác không? Chuỗi có thể bị ảnh hưởng bởi thay đổi triển khai mà không thay đổi yêu cầu của bên gọi không? Nếu câu trả lời cho thấy rò rỉ cấu trúc, hãy thiết kế lại ranh giới.

## 7. Quy trình refactor an toàn

Khi phát hiện chuỗi truy cập đáng chú ý, thực hiện từng bước để giữ hành vi hiện tại.

### Bước 1: Xác định ý định của bên gọi

Đọc toàn bộ biểu thức và câu lệnh xung quanh để hiểu kết quả cuối cùng được dùng làm gì. Ví dụ, chuỗi `order.customer.address.city` có thể phục vụ hiển thị, tính phí giao hàng hoặc kiểm tra vùng phục vụ. Ba mục đích này có thể cần ba hợp đồng khác nhau.

### Bước 2: Xác định ai sở hữu dữ liệu và quy tắc

Tìm đối tượng sở hữu trạng thái, bất biến và quy tắc liên quan. Nếu cần tạo một bản mô tả giao hàng từ dữ liệu đơn hàng, aggregate `Order` có thể là nơi phù hợp. Nếu quy tắc là chính sách dùng chung giữa nhiều aggregate, một policy hoặc domain service có thể phù hợp hơn.

### Bước 3: Thiết kế hợp đồng nhỏ, có tên theo ý định

Chọn phương thức thể hiện hành động hoặc câu hỏi nghiệp vụ. Tránh tạo một phương thức chỉ đổi tên đường dẫn cũ nhưng vẫn trả về toàn bộ object con, ví dụ `getCustomerAddressObject()` nếu bên gọi vẫn phải đi sâu vào object đó.

### Bước 4: Chuyển logic vào đúng ranh giới

Di chuyển quy tắc chọn, tính toán hoặc thao tác đến object sở hữu thông tin. Nếu cần dữ liệu qua ranh giới, tạo value object hoặc DTO có phạm vi rõ ràng. Giữ các quyết định triển khai ở phía cung cấp.

### Bước 5: Cập nhật bên gọi

Thay chuỗi điều hướng bằng lời gọi mới. Tìm các nơi khác đang lặp lại cùng chuỗi hoặc cùng quy tắc để chuyển đổi có kiểm soát. Không mở rộng thay đổi sang những API không liên quan.

### Bước 6: Kiểm thử hành vi và ranh giới

Kiểm tra kết quả quan sát được, trường hợp biên và bất biến của object. Bổ sung contract test nếu API được dùng bởi module khác hoặc adapter khác nhau. Test không nên phụ thuộc vào số lần getter nội bộ được gọi nếu số lần gọi không phải hành vi công khai.

### Bước 7: Đánh giá mức độ che giấu sau refactor

Kiểm tra xem bên gọi còn phải biết cấu trúc object con không, phương thức mới có tên rõ và đúng trách nhiệm không, và thay đổi cấu trúc nội bộ có còn lan ra ngoài không. Nếu chỉ chuyển chuỗi từ một helper sang helper khác nhưng helper vẫn công khai cùng đường dẫn nội bộ, mức độ liên kết chưa giảm đáng kể.

## 8. Kiểm thử sau khi giảm chuỗi truy cập

Mục tiêu kiểm thử là xác nhận hành vi và hợp đồng, không khóa chặt cấu trúc bên trong.

| Loại kiểm thử | Điều cần xác nhận | Ví dụ |
|---|---|---|
| Unit test của domain object | Object thực hiện quy tắc dựa trên trạng thái của nó. | `Order.applyEligibleMembershipDiscount()` áp dụng đúng mức giảm. |
| Unit test của application service | Use case điều phối đúng collaborator và xử lý kết quả/lỗi. | Thanh toán thành công thì đơn hàng được đánh dấu đã trả. |
| Contract test | Kiểu kết quả hoặc thao tác công khai giữ đúng ý nghĩa cam kết. | `ShipmentRequest` luôn có người nhận và địa chỉ hợp lệ theo hợp đồng. |
| Integration test | Adapter hoặc persistence mapping thực hiện đúng khi nối với hạ tầng. | Repository tái tạo đúng đơn hàng và địa chỉ giao hàng đã chốt. |

Ví dụ kiểm thử hành vi của đơn hàng:

```typescript
it("creates a shipment request from the order's saved destination", () => {
  const customer = Customer.withShippingAddress({
    name: "Lan Nguyen",
    street: "12 Example Street",
    city: "Da Nang",
    postalCode: "550000",
  });
  const order = Order.withCustomerAndItems("ORD-100", customer, [itemA, itemB]);

  expect(order.createShipmentRequest()).toEqual({
    orderId: "ORD-100",
    recipient: "Lan Nguyen",
    street: "12 Example Street",
    city: "Da Nang",
    postalCode: "550000",
    itemCount: 2,
  });
});
```

Test xác nhận dữ liệu được công bố cho use case giao hàng. Nó không cần kiểm tra `Order` gọi getter nào trên `Customer` hoặc `CustomerProfile` theo thứ tự nào. Cách tổ chức nội bộ có thể thay đổi miễn là kết quả và hợp đồng vẫn đúng.

## 9. Những cách refactor dễ phản tác dụng

- **Chỉ gom chuỗi vào một helper ở bên gọi:** `getCity(order)` vẫn có thể biết toàn bộ cấu trúc `Order → Customer → Address`. Nếu helper thuộc module bên ngoài, sự phụ thuộc chỉ được che bằng một hàm.
- **Tạo getter cho mọi object con:** việc đổi `a.b.c.d` thành `a.getB().getC().getD()` không giảm kiến thức mà bên gọi cần.
- **Tạo facade chỉ chuyển tiếp:** một facade gọi tiếp các getter lồng nhau rồi trả nguyên object nội bộ có thể vẫn làm lộ cấu trúc và thêm lớp không cần thiết.
- **Đẩy mọi logic vào một entity lớn:** object có thể trở nên phình to nếu nhận trách nhiệm không thuộc về nó. Chọn aggregate, policy hoặc domain service theo quyền sở hữu và mức độ kết dính.
- **Cấm mọi getter hoặc property access:** điều này có thể làm API khó dùng và buộc tạo nhiều phương thức vô nghĩa. Getter cho giá trị ổn định, có ý nghĩa vẫn có chỗ đứng.
- **Trả về object nội bộ có thể sửa:** bên gọi có thể thay đổi trạng thái bên trong mà không qua quy tắc bảo vệ. Ưu tiên value object bất biến hoặc DTO được sao chép.
- **Nhầm method chaining với điều hướng nội bộ:** builder và pipeline có thể là API fluent có chủ đích; không cần phá vỡ chúng chỉ để giảm dấu chấm.
- **Mock toàn bộ object graph:** test phải dựng nhiều mock chỉ để đi qua chuỗi thường cho thấy hợp đồng của bên gọi quá phụ thuộc cấu trúc.

## 10. Checklist tự đánh giá

- [ ] Tôi đã xác định mục đích nghiệp vụ thực sự của chuỗi truy cập chưa?
- [ ] Bên gọi có đang biết cấu trúc object nội bộ của thành phần khác không?
- [ ] Tôi đã xác định đúng object sở hữu dữ liệu, bất biến và quy tắc chưa?
- [ ] Có thể thay việc đọc nhiều trạng thái bằng một hành động hoặc truy vấn có tên theo ý định không?
- [ ] Nếu cần trả dữ liệu, kết quả có phải value object/DTO nhỏ, rõ và ổn định không?
- [ ] Application service chỉ điều phối các collaborator trực tiếp mà nó thực sự cần không?
- [ ] Tôi đã phân biệt chuỗi điều hướng với builder, pipeline và DTO công khai chưa?
- [ ] Test tập trung vào hành vi và hợp đồng thay vì cấu trúc getter nội bộ chưa?
- [ ] Một thay đổi trong cấu trúc object con có còn buộc các module bên ngoài phải sửa không?

Giảm chuỗi truy cập xuyên qua nhiều đối tượng là cách củng cố encapsulation và information hiding. Hãy tìm nơi bên gọi đang biết quá nhiều về cấu trúc, xác định ý định nghiệp vụ, chuyển hành vi về đúng nơi sở hữu và chỉ công bố một hợp đồng nhỏ phù hợp. Kết quả mong muốn là các thành phần cộng tác qua hành vi rõ ràng, để thay đổi triển khai bên trong ít lan truyền ra bên ngoài hơn.
