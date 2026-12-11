# Phân biệt chia sẻ giá trị với chia sẻ cấu trúc và trạng thái

## Mục tiêu bài học

Các thành phần trong một hệ thống cần trao đổi thông tin để cộng tác. Tuy nhiên, cách chúng chia sẻ dữ liệu quyết định mức độ phụ thuộc lẫn nhau. Hai module cùng trao đổi một giá trị bất biến thường ít ràng buộc hơn hai module cùng sửa một object dùng chung hoặc cùng phụ thuộc vào cấu trúc dữ liệu nội bộ.

Trong thiết kế liên kết lỏng (Loose Coupling), cần nhận diện rõ ba thứ có thể được chia sẻ:

- **Giá trị (value):** thông tin được truyền hoặc sao chép, chẳng hạn mã đơn hàng, số tiền hoặc một value object bất biến.
- **Cấu trúc (structure):** cách thông tin được tổ chức và biểu diễn, chẳng hạn tên trường, kiểu dữ liệu, cấu trúc object, schema bảng hoặc định dạng event.
- **Trạng thái (state):** dữ liệu có thể thay đổi theo thời gian và được quan sát hoặc cập nhật bởi nhiều bên, chẳng hạn object mutable, cache, biến toàn cục hoặc bản ghi dùng chung.

Ba khía cạnh này có thể xuất hiện cùng lúc nhưng tạo ra các loại phụ thuộc khác nhau. Sau bài học, bạn có thể phân biệt chúng, nhận diện rủi ro khi chia sẻ và chọn ranh giới dữ liệu phù hợp.

## 1. Ba dạng chia sẻ dữ liệu

### 1.1. Chia sẻ giá trị

Chia sẻ giá trị là trao đổi một kết quả hoặc dữ liệu có ý nghĩa đã được xác định. Ví dụ:

```typescript
const orderId = "ORD-2048";
const total = 1250000;
const currency = "VND";

paymentService.authorize({ orderId, total, currency });
```

Bên nhận cần hiểu ý nghĩa của `orderId`, `total` và `currency`. Nó không cần biết object ban đầu được lưu ở đâu, có những object con nào hoặc ai đã tính ra giá trị. Với kiểu dữ liệu nguyên thủy hoặc value object bất biến, việc truyền giá trị thường tạo ranh giới tương đối rõ.

Chia sẻ giá trị vẫn có thể tạo phụ thuộc vào **ý nghĩa**. Nếu `total` đổi từ số tiền trước thuế sang số tiền sau thuế mà tên và hợp đồng không làm rõ, bên nhận có thể tính toán sai. Vì vậy, giá trị cần có ngữ nghĩa, đơn vị và quy tắc hợp lệ rõ ràng.

### 1.2. Chia sẻ cấu trúc

Chia sẻ cấu trúc xảy ra khi nhiều thành phần cùng phụ thuộc vào cách dữ liệu được tổ chức. Ví dụ:

```typescript
type CustomerRecord = {
  id: string;
  fullName: string;
  address: {
    street: string;
    city: string;
    postalCode: string;
  };
};
```

Nếu nhiều module cùng import `CustomerRecord`, chúng cùng biết tên trường, cấu trúc lồng nhau và kiểu dữ liệu. Khi `address` được tách thành `shippingAddress` và `billingAddress`, nhiều module tiêu thụ có thể phải thay đổi.

Phụ thuộc cấu trúc thường xuất hiện qua:

- DTO hoặc JSON payload được dùng chung giữa các service;
- ORM entity hoặc schema cơ sở dữ liệu được import trực tiếp;
- event schema, message contract hoặc file trao đổi;
- object nội bộ được trả ra ngoài thay vì một kiểu kết quả công bố riêng.

Chia sẻ cấu trúc không nhất thiết có nghĩa là chia sẻ trạng thái mutable. Hai bên có thể nhận hai bản sao JSON giống nhau, nhưng vẫn phụ thuộc vào cùng một cấu trúc và ngữ nghĩa trường.

### 1.3. Chia sẻ trạng thái

Chia sẻ trạng thái xảy ra khi nhiều thành phần có thể quan sát cùng một dữ liệu có thể thay đổi hoặc cùng cập nhật nó. Ví dụ:

```typescript
const currentOrder = {
  status: "PENDING",
  items: [{ sku: "A-10", quantity: 1 }],
};

checkoutService.process(currentOrder);
reportingService.inspect(currentOrder);
```

Nếu hai service nhận cùng một reference, một bên có thể thay đổi `status` hoặc `items` và bên kia nhìn thấy thay đổi đó. Kết quả của một thao tác phụ thuộc vào thời điểm và thứ tự các bên đọc/ghi.

Trạng thái dùng chung có thể nằm trong:

- object mutable được truyền qua nhiều module;
- singleton hoặc biến toàn cục;
- cache dùng chung;
- bảng hoặc bản ghi cơ sở dữ liệu được nhiều service đọc và ghi;
- session, shared memory hoặc cấu trúc dữ liệu trong process;
- một aggregate bị nhiều luồng cùng giữ reference và sửa.

Chia sẻ trạng thái tạo ra câu hỏi về quyền sở hữu, đồng bộ, thứ tự thao tác, tính nhất quán và xử lý lỗi. Đây là dạng phụ thuộc thường khó kiểm soát nhất khi không có quy tắc rõ ràng.

## 2. So sánh ba dạng chia sẻ

| Khía cạnh | Chia sẻ giá trị | Chia sẻ cấu trúc | Chia sẻ trạng thái |
|---|---|---|---|
| Điều các bên cùng biết | Ý nghĩa của giá trị | Cách dữ liệu được biểu diễn | Dữ liệu hiện tại và khả năng thay đổi của nó |
| Ví dụ | `OrderId`, `Money`, mã trạng thái | DTO, JSON schema, ORM entity | Object mutable, cache, bản ghi dùng chung |
| Rủi ro chính | Sai ngữ nghĩa, đơn vị hoặc quy ước | Thay đổi trường, kiểu, nesting hoặc schema làm vỡ consumer | Race condition, cập nhật ngoài dự kiến, thứ tự phụ thuộc |
| Cách giảm phụ thuộc | Value object có ý nghĩa, bất biến | DTO/contract riêng, mapper, versioning | Quyền sở hữu rõ, command/query, snapshot, đồng bộ có chủ đích |
| Câu hỏi cần trả lời | Giá trị có nghĩa gì? | Consumer phụ thuộc vào phần cấu trúc nào? | Ai được đọc/ghi và khi nào? |

Ba khía cạnh không loại trừ nhau. Một object mutable được chia sẻ qua reference có thể làm lộ cả cấu trúc lẫn trạng thái. Một event bất biến có thể chia sẻ cấu trúc mà không chia sẻ trạng thái đang sống. Một giá trị `Money` bất biến chia sẻ cả dữ liệu và kiểu hợp đồng, nhưng không cho phép bên nhận sửa trạng thái của bên gửi.

## 3. Chia sẻ giá trị an toàn hơn khi giá trị có ngữ nghĩa rõ

### 3.1. Tránh truyền các giá trị khó hiểu

Một con số đơn lẻ có thể không nói lên nó biểu diễn điều gì:

```typescript
payment.authorize(order.id, 1250000, 1);
```

Người đọc phải nhớ tham số thứ hai là số tiền hay số lượng, tham số thứ ba là mã tiền tệ hay chế độ thanh toán. Một hợp đồng có tên giúp làm rõ:

```typescript
type Money = Readonly<{
  amount: number;
  currency: "VND" | "USD";
}>;

type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
}>;

payment.authorize({
  orderId: order.id,
  amount: { amount: 1250000, currency: "VND" },
});
```

Giá trị `Money` cho biết đơn vị tiền tệ đi cùng số tiền. Trong hệ thống tài chính thực tế, cần quy định thêm độ chính xác, cách làm tròn, giới hạn và cách biểu diễn số thập phân; không nên dựa vào quy tắc ngầm của kiểu `number` nếu nó không đáp ứng yêu cầu.

### 3.2. Ưu tiên value object bất biến

Value object biểu diễn một khái niệm theo giá trị của nó, ví dụ `Money`, `EmailAddress`, `DateRange` hoặc `OrderId`. Nếu nó bất biến, bên nhận có thể giữ reference mà không thể thay đổi nội dung mà bên gửi đang dựa vào.

```typescript
class OrderId {
  constructor(readonly value: string) {
    if (!value.trim()) throw new Error("OrderId is required");
    Object.freeze(this);
  }
}

const id = new OrderId("ORD-2048");
auditService.recordOrder(id);
```

`Object.freeze` trong ví dụ chỉ đóng băng nông object đó. Với object lồng nhau, cần bảo đảm các thành phần con cũng bất biến hoặc được sao chép phù hợp. Cách tốt hơn thường là thiết kế value object chỉ chứa các giá trị bất biến và không cung cấp thao tác sửa đổi.

Không phải lúc nào cũng cần tạo class riêng. Một kiểu dữ liệu có tên, được kiểm tra hợp lệ và dùng theo quy ước bất biến cũng có thể biểu đạt một value object tốt.

## 4. Chia sẻ cấu trúc tạo phụ thuộc vào hợp đồng dữ liệu

Khi hai thành phần cùng dùng một schema, thay đổi cấu trúc có thể lan sang mọi consumer. Rủi ro không chỉ nằm ở việc thêm hoặc xóa field, mà còn ở thay đổi ý nghĩa của field, định dạng, thứ tự, giá trị mặc định hoặc quy tắc null.

### 4.1. Ví dụ schema bị chia sẻ quá sâu

Giả sử ứng dụng dùng chung một ORM entity:

```typescript
// shared/customer-entity.ts
export class CustomerEntity {
  id!: string;
  fullName!: string;
  addressLine1!: string;
  city!: string;
  postalCode!: string;
  internalRiskScore!: number;
}
```

Controller, báo cáo, dịch vụ gửi email và module thanh toán đều import entity này. Khi module khách hàng tách địa chỉ hoặc đổi ORM, các consumer có thể bị kéo vào thay đổi dù chỉ cần một vài trường.

Một hướng thiết kế là giữ entity ở module sở hữu persistence, rồi công bố các hợp đồng phù hợp với nhu cầu:

```typescript
export type CustomerContact = Readonly<{
  customerId: string;
  displayName: string;
  email: string;
}>;

export type DeliveryRecipient = Readonly<{
  recipientName: string;
  street: string;
  city: string;
  postalCode: string;
}>;
```

Module khách hàng chuyển entity nội bộ thành các kiểu công bố:

```typescript
function toCustomerContact(entity: CustomerEntity): CustomerContact {
  return {
    customerId: entity.id,
    displayName: entity.fullName,
    email: entity.email,
  };
}
```

Consumer chỉ phụ thuộc vào dữ liệu mà use case của nó cần. Thay đổi ORM hoặc thêm trường nội bộ không nhất thiết làm thay đổi hợp đồng bên ngoài.

### 4.2. Mapper và anti-corruption layer

Mapper chuyển đổi giữa mô hình nội bộ và mô hình trao đổi. Với tích hợp bên ngoài, anti-corruption layer còn bảo vệ mô hình miền khỏi thuật ngữ, định dạng và quy tắc riêng của hệ thống đối tác.

Ví dụ, một nhà cung cấp thanh toán trả về `payer_full_name`, `txn_ref` và `settled_flag`. Module thanh toán có thể chuyển đổi thành kết quả nội bộ:

```typescript
type PaymentResult = Readonly<{
  paymentReference: string;
  payerName: string;
  settled: boolean;
}>;

function mapProviderResponse(raw: ProviderPaymentResponse): PaymentResult {
  return {
    paymentReference: raw.txn_ref,
    payerName: raw.payer_full_name,
    settled: raw.settled_flag === "Y",
  };
}
```

Khi nhà cung cấp đổi tên trường hoặc cách biểu diễn cờ, mapper là nơi cần cập nhật. Consumer nội bộ tiếp tục dùng `PaymentResult` với ý nghĩa ổn định.

### 4.3. Versioning và tương thích

Nếu hợp đồng được nhiều consumer sử dụng, thay đổi cần có chính sách tương thích:

- Thêm field tùy chọn có thể tương thích nếu consumer cũ bỏ qua field lạ và producer cung cấp mặc định hợp lý.
- Xóa field, đổi kiểu hoặc đổi ý nghĩa thường là thay đổi phá vỡ hợp đồng.
- Thay đổi event schema cần xét cả consumer đang chạy trễ hoặc đọc lại event cũ.
- Với API công khai, có thể cần versioning, giai đoạn chuyển tiếp hoặc phát hành song song schema cũ/mới.

Không phải mọi schema đều cần version trong URL. Điều quan trọng là biết ai tiêu thụ hợp đồng, cách phát hiện thay đổi không tương thích và cách chuyển consumer an toàn.

## 5. Chia sẻ trạng thái tạo phụ thuộc theo thời gian

Khác với một giá trị bất biến, trạng thái mutable có thể đổi sau khi được truyền đi. Khi nhiều bên giữ cùng reference, mỗi bên đều có khả năng ảnh hưởng đến quan sát của bên còn lại.

### 5.1. Aliasing: nhiều tên, một object

```typescript
const order = { status: "PENDING" };
const forCheckout = order;
const forReporting = order;

forCheckout.status = "PAID";

console.log(forReporting.status); // "PAID"
```

`forCheckout` và `forReporting` là hai biến nhưng cùng trỏ đến một object. Đây là aliasing. Người đọc có thể tưởng mỗi module có một bản dữ liệu riêng trong khi thực tế chúng đang chia sẻ cùng trạng thái.

Nếu reporting chỉ cần biết trạng thái tại thời điểm nhận, có thể truyền một snapshot bất biến:

```typescript
type OrderSnapshot = Readonly<{
  orderId: string;
  status: "PENDING" | "PAID" | "CANCELLED";
}>;

const snapshot: OrderSnapshot = {
  orderId: order.id,
  status: order.status,
};

reportingService.inspect(snapshot);
```

Consumer nhận giá trị tại một thời điểm. Thay đổi sau đó của aggregate không âm thầm thay đổi snapshot.

### 5.2. Shared mutable state và race condition

Khi nhiều thao tác đồng thời đọc rồi ghi cùng trạng thái, kết quả có thể phụ thuộc vào thứ tự xen kẽ:

```typescript
// Minh họa đơn giản: hai request cùng đọc và cập nhật số lượng.
const inventory = { available: 1 };

async function reserveOne() {
  if (inventory.available > 0) {
    await simulateNetworkDelay();
    inventory.available -= 1;
    return true;
  }
  return false;
}
```

Hai request có thể cùng đọc `available === 1` trước khi một request kịp ghi. Cả hai đều trả về thành công và tồn kho có thể thành số âm. Vấn đề là thao tác kiểm tra và cập nhật không được bảo vệ như một đơn vị nguyên tử.

Giải pháp cần phù hợp với nơi lưu trạng thái:

- Trong một process, dùng cơ chế đồng bộ hoặc cấu trúc dữ liệu an toàn luồng khi cần.
- Trong database, dùng transaction, khóa, constraint hoặc cập nhật có điều kiện/optimistic concurrency.
- Giữa các service, dùng quyền sở hữu dữ liệu, command có tính idempotent, version hoặc cơ chế phối hợp phù hợp.

Chỉ thêm lock không giải quyết mọi vấn đề. Cần xác định phạm vi lock, thời gian giữ, khả năng deadlock và cách xử lý khi tiến trình lỗi.

### 5.3. Chia sẻ database cũng là chia sẻ trạng thái và cấu trúc

Hai service cùng truy cập một bảng thường chia sẻ cả:

- **Trạng thái:** giá trị bản ghi có thể được service khác cập nhật.
- **Cấu trúc:** tên cột, kiểu dữ liệu, quan hệ và quy tắc schema.
- **Ngữ nghĩa:** ý nghĩa của trạng thái, thời điểm cập nhật và quy tắc nghiệp vụ.

Ví dụ, `OrderService` ghi bảng `orders`, trong khi `ReportingService` đọc trực tiếp bảng đó. Khi `OrderService` đổi schema hoặc quy tắc trạng thái, báo cáo có thể bị ảnh hưởng dù không gọi API của `OrderService`.

Một hướng giảm phụ thuộc là công bố read model hoặc API dữ liệu có hợp đồng rõ, hoặc phát sự kiện miền để consumer duy trì projection riêng. Những cách này có chi phí đồng bộ và độ trễ, vì vậy cần chọn theo yêu cầu nhất quán và khối lượng dữ liệu.

## 6. Phân biệt ba dạng chia sẻ trong một tình huống

Giả sử `CheckoutService` gửi dữ liệu sang `PaymentService`:

```typescript
type PaymentRequest = {
  order: OrderEntity;
  customer: CustomerEntity;
  amount: number;
};
```

Hợp đồng này tạo ra nhiều phụ thuộc:

1. `amount` là một giá trị, nhưng chưa thể hiện tiền tệ hoặc ý nghĩa trước/sau thuế.
2. `OrderEntity` và `CustomerEntity` làm lộ cấu trúc persistence của module bán hàng.
3. Nếu hai entity là object mutable được truyền cùng reference trong process, `PaymentService` có thể nhìn thấy hoặc thay đổi trạng thái của module bán hàng.
4. Nếu payload được serialize qua mạng, reference không còn được chia sẻ trực tiếp, nhưng cấu trúc và ngữ nghĩa dữ liệu vẫn được chia sẻ.

Một hợp đồng gọn hơn có thể là:

```typescript
type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
  payer: Readonly<{
    displayName: string;
    email: string;
  }>;
}>;
```

Hợp đồng mới chia sẻ những giá trị cần thiết cho use case. Nó không trao quyền truy cập vào entity nội bộ và không yêu cầu bên thanh toán hiểu schema lưu trữ của đơn hàng.

```mermaid
flowchart LR
    O[Order module] -->|maps values| P[PaymentRequest contract]
    P -->|consumed by| S[Payment service]
    O -.->|avoided dependency| E[(Internal ORM entities)]
```

Sơ đồ cho thấy module bán hàng chuyển dữ liệu nội bộ thành hợp đồng trao đổi. Payment service phụ thuộc vào `PaymentRequest`, còn mô hình ORM vẫn thuộc quyền sở hữu của module bán hàng.

## 7. Chọn cách chia sẻ phù hợp

Không cần loại bỏ mọi dữ liệu dùng chung. Hãy chọn cách chia sẻ dựa trên nhu cầu cộng tác và mức độ thay đổi của dữ liệu.

| Nhu cầu | Cách thường phù hợp | Điều cần xác định |
|---|---|---|
| Bên nhận chỉ cần một định danh hoặc số liệu | Truyền giá trị hoặc value object bất biến | Ngữ nghĩa, đơn vị, miền giá trị hợp lệ |
| Nhiều bên cần đọc một bản mô tả | DTO/snapshot bất biến | Trường nào thuộc hợp đồng, version và quy tắc tương thích |
| Bên nhận cần yêu cầu thay đổi dữ liệu | Command qua API hoặc port của bên sở hữu | Ai có quyền ghi, xác thực, lỗi và idempotency |
| Nhiều consumer cần phản ứng với thay đổi | Event bất biến hoặc message contract | Thứ tự, version, retry, duplicate và eventual consistency |
| Nhiều module cùng cần truy vấn dữ liệu lớn | Read model, API truy vấn hoặc data product được quản trị | Độ mới dữ liệu, quyền truy cập và trách nhiệm schema |
| Nhiều luồng cập nhật cùng một trạng thái | Transaction hoặc cơ chế concurrency phù hợp | Tính nguyên tử, xung đột và chiến lược retry |

### Quyền sở hữu trạng thái

Một nguyên tắc hữu ích là xác định một thành phần chịu trách nhiệm chính cho việc thay đổi trạng thái nghiệp vụ. Các thành phần khác yêu cầu thay đổi qua command hoặc API được công bố, thay vì sửa trực tiếp object hay bảng nội bộ.

Quyền sở hữu không nhất thiết đồng nghĩa với một process hoặc một database vật lý riêng. Nó là hợp đồng về trách nhiệm: ai được phép ghi, ai bảo vệ bất biến, ai công bố thay đổi và ai xử lý tương thích.

## 8. Cách giảm phụ thuộc khi chia sẻ dữ liệu

### 8.1. Truyền snapshot thay cho reference mutable

Nếu consumer chỉ cần quan sát dữ liệu tại một thời điểm, tạo bản sao có cấu trúc rõ và bất biến. Tránh truyền trực tiếp aggregate hoặc object có thể bị sửa từ bên ngoài.

### 8.2. Dùng command để thay đổi trạng thái

Thay vì trả object cho consumer tự sửa:

```typescript
const order = await orders.get(orderId);
order.status = "CANCELLED";
await orders.save(order);
```

Consumer gửi một yêu cầu có ý nghĩa:

```typescript
await orders.cancel({ orderId, reason: "CUSTOMER_REQUEST" });
```

Module sở hữu đơn hàng kiểm tra điều kiện hủy, cập nhật trạng thái và phát kết quả. Nếu cần, API có thể trả về trạng thái mới hoặc một kết quả bất biến.

### 8.3. Chuyển đổi tại ranh giới

Giữ entity, schema persistence và kiểu của nhà cung cấp ở phía adapter. Dùng mapper để chuyển sang kiểu hợp đồng của module. Nhờ đó, thay đổi ORM hoặc nhà cung cấp ít ảnh hưởng đến consumer.

### 8.4. Thiết kế event bất biến

Event nên mô tả sự kiện đã xảy ra, mang định danh, thời điểm và dữ liệu cần cho consumer. Không gửi reference mutable hoặc object graph lớn. Consumer cần hiểu rằng event là một sự kiện trong quá khứ; trạng thái hiện tại có thể đã thay đổi sau thời điểm event được phát.

### 8.5. Xác định chính sách nhất quán

Khi dữ liệu được sao chép sang read model hoặc consumer khác, cần xác định độ trễ chấp nhận được, cách xử lý event trùng, thứ tự, retry và khả năng phát lại. Chia sẻ ít trạng thái trực tiếp hơn có thể tăng nhu cầu đồng bộ; đó là một trade-off cần được mô tả trong hợp đồng.

## 9. Kiểm thử các ranh giới dữ liệu

Kiểm thử cần xác nhận đúng loại phụ thuộc mà hợp đồng cho phép.

| Loại kiểm thử | Mục đích | Ví dụ |
|---|---|---|
| Unit test giá trị | Xác nhận ngữ nghĩa và quy tắc của value object. | `Money` không cộng hai đơn vị tiền tệ khác nhau. |
| Contract test cấu trúc | Consumer và producer hiểu cùng schema, kiểu và ý nghĩa trường. | `PaymentRequest` có `amount` cùng currency bắt buộc. |
| Serialization test | Dữ liệu được chuyển thành JSON/event và đọc lại đúng hợp đồng. | Event `OrderPaid` tương thích với consumer. |
| Test quyền sở hữu trạng thái | Chỉ API của module sở hữu mới có thể thay đổi trạng thái nghiệp vụ theo quy tắc. | Không cho hủy đơn hàng đã giao. |
| Concurrency test | Các cập nhật đồng thời không phá vỡ bất biến. | Chỉ một yêu cầu giữ được sản phẩm cuối cùng trong kho. |
| Integration test | Transaction, constraint và adapter hoạt động đúng với hạ tầng. | Hai transaction cạnh tranh không tạo tồn kho âm. |

Test cũng nên phát hiện việc consumer vô tình phụ thuộc vào field nội bộ. Ví dụ, contract test có thể xác nhận API chỉ công bố `CustomerContact`, trong khi test của persistence adapter kiểm tra mapper xử lý đúng `CustomerEntity`.

## 10. Những nhầm lẫn cần tránh

- **Cho rằng copy dữ liệu là hết phụ thuộc:** bản sao vẫn có thể mang cấu trúc và ngữ nghĩa mà consumer phụ thuộc.
- **Cho rằng cùng schema đồng nghĩa cùng trạng thái:** hai bản sao có cùng cấu trúc không nhất thiết cùng reference hoặc được cập nhật đồng thời.
- **Cho rằng truyền qua mạng thì không còn chia sẻ trạng thái:** reference không được chia sẻ trực tiếp, nhưng hai bên vẫn có thể cùng phụ thuộc vào một nguồn trạng thái từ xa hoặc cùng ghi một bản ghi.
- **Trả toàn bộ entity để tiện dùng:** consumer có thể phụ thuộc vào field nội bộ, ORM behavior và vòng đời persistence.
- **Dùng DTO quá rộng:** DTO chứa mọi field của entity chỉ đổi tên lớp nhưng vẫn giữ phụ thuộc cấu trúc.
- **Đóng băng nông rồi xem object là bất biến:** object con vẫn có thể mutable nếu không được bảo vệ.
- **Dùng event như bản sao trạng thái hiện tại:** event mô tả điều đã xảy ra tại một thời điểm; không mặc định nó luôn phản ánh trạng thái mới nhất.
- **Tách database mà không xét nhất quán:** read model hoặc bản sao dữ liệu cần cơ chế đồng bộ, retry và xử lý sai lệch.
- **Cấm mọi chia sẻ:** các thành phần cần trao đổi giá trị và hợp đồng. Mục tiêu là làm rõ thứ được chia sẻ và giới hạn quyền thay đổi.

## 11. Checklist đánh giá một ranh giới dữ liệu

- [ ] Dữ liệu đang chia sẻ là giá trị, cấu trúc, trạng thái hay kết hợp cả ba?
- [ ] Giá trị có tên, đơn vị và ý nghĩa rõ ràng không?
- [ ] Cấu trúc có phải hợp đồng công khai được quản lý và version phù hợp không?
- [ ] Consumer có đang import entity hoặc schema nội bộ của producer không?
- [ ] Bên nào sở hữu trạng thái và có quyền cập nhật nó?
- [ ] Có reference mutable nào được chia sẻ ngoài ý muốn không?
- [ ] Có thể dùng snapshot, value object, DTO hoặc event bất biến cho nhu cầu đọc không?
- [ ] Thay đổi trạng thái có đi qua command/API bảo vệ bất biến không?
- [ ] Cơ chế concurrency, transaction, retry và idempotency có được xác định khi cần không?
- [ ] Contract test và integration test có bao phủ các ranh giới quan trọng không?

Phân biệt chia sẻ giá trị, cấu trúc và trạng thái giúp nhóm xác định chính xác loại phụ thuộc đang tồn tại. Hãy công bố giá trị có ngữ nghĩa rõ, giới hạn cấu trúc được chia sẻ ở hợp đồng cần thiết và giao quyền thay đổi trạng thái cho thành phần sở hữu. Khi các ranh giới này rõ ràng, một thay đổi triển khai ít tạo tác động dây chuyền và việc kiểm thử từng thành phần trở nên dễ kiểm soát hơn.
