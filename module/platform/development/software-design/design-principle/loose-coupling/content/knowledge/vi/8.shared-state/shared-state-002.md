# Phân tích thay đổi gián tiếp do nhiều thành phần cùng sửa một đối tượng

## Mục tiêu bài học

Trong một hệ thống, nhiều thành phần có thể cùng nhận reference đến một object và đọc hoặc thay đổi object đó. Khi một thành phần sửa trạng thái, những thành phần khác có thể quan sát kết quả dù chúng không gọi thành phần đã sửa. Một thay đổi nhỏ vì vậy có thể tạo ra tác động gián tiếp qua alias, object lồng nhau, dữ liệu dẫn xuất hoặc thứ tự thực thi.

Thiết kế liên kết lỏng (Loose Coupling) cần làm rõ ai sở hữu trạng thái, ai được phép thay đổi và những bên nào bị ảnh hưởng. Sau bài học, bạn có thể:

- Nhận diện object mutable được nhiều thành phần cùng tham chiếu.
- Lần theo các đường ghi, đọc và thay đổi gián tiếp qua object lồng nhau.
- Phân tích tác động của nhiều writer lên cùng một trạng thái và các dữ liệu dẫn xuất.
- Phát hiện phụ thuộc vào thứ tự gọi, thời điểm và thao tác bất đồng bộ.
- Lập bản đồ writer/reader để ước lượng phạm vi ảnh hưởng.
- Chọn cách giảm rủi ro bằng quyền sở hữu trạng thái, command, snapshot, dữ liệu bất biến và kiểm thử phù hợp.

## 1. Thay đổi gián tiếp từ object dùng chung

Một object dùng chung xuất hiện khi nhiều biến hoặc thành phần cùng giữ reference đến một vùng trạng thái có thể thay đổi. Trong JavaScript/TypeScript, phép gán object thường sao chép reference, không sao chép toàn bộ object:

```typescript
const order = { status: "PENDING" };
const checkoutView = order;
const supportView = order;

checkoutView.status = "PAID";

console.log(supportView.status); // "PAID"
```

`checkoutView` và `supportView` là hai tên khác nhau cho cùng một object. `supportView` nhìn thấy trạng thái mới dù nó không gọi `checkoutView`. Đây là một thay đổi gián tiếp do aliasing (nhiều reference cùng trỏ đến một object).

**Thay đổi gián tiếp** là thay đổi mà một thành phần quan sát được nhưng nguyên nhân nằm ở một thành phần khác, thông qua trạng thái được chia sẻ hoặc một cơ chế cộng tác trung gian. Nó có thể xảy ra mà không có lời gọi trực tiếp giữa hai thành phần tại thời điểm thay đổi.

### 1.1. Alias trực tiếp

```typescript
const shared = { enabled: true };
const featureA = shared;
const featureB = shared;

featureA.enabled = false;
// featureB.enabled cũng là false
```

Nếu `featureA` và `featureB` thuộc hai module khác nhau, cả hai module cùng có khả năng làm thay đổi trạng thái mà module còn lại đang dựa vào. Tên biến riêng không tạo ra quyền sở hữu riêng.

### 1.2. Alias qua object lồng nhau

Ngay cả khi hai thành phần không chia sẻ object gốc, chúng vẫn có thể cùng tham chiếu đến một object con:

```typescript
const address = { city: "Da Nang" };
const order = { shippingAddress: address };
const customer = { defaultAddress: address };

order.shippingAddress.city = "Hue";

console.log(customer.defaultAddress.city); // "Hue"
```

Nhìn vào cấu trúc, `order` và `customer` có vẻ là hai object độc lập. Tuy nhiên, `shippingAddress` và `defaultAddress` cùng trỏ đến `address`. Một thay đổi trong luồng đơn hàng làm thay đổi hồ sơ khách hàng.

### 1.3. Thay đổi thông qua phương thức hoặc collection

Không phải mọi mutation đều có dạng gán field trực tiếp. Các thao tác sau cũng thay đổi trạng thái được chia sẻ:

```typescript
order.items.push(newItem);
order.items.splice(0, 1);
order.items.sort(compareItems);
cache.set(order.id, order);
sharedMap.delete(key);
```

Các phương thức `add`, `remove`, `update`, `reset`, `clear`, `set` hoặc setter tùy biến cũng có thể thay đổi dữ liệu bên trong. Cần theo dõi cả mutation của object con và collection, không chỉ tìm dấu `=`.

## 2. Vì sao nhiều writer tạo ra liên kết chặt?

Khi nhiều thành phần cùng sửa một object, chúng phụ thuộc vào cùng cấu trúc và trạng thái, đồng thời phải hiểu tác động của các thao tác do bên khác thực hiện.

| Rủi ro | Cơ chế | Hệ quả |
|---|---|---|
| Tác động ngoài dự kiến | Một writer sửa field mà reader khác đang sử dụng. | Hành vi của reader thay đổi dù mã của nó không đổi. |
| Ghi đè lẫn nhau | Nhiều writer cùng cập nhật một field hoặc thay thế cả object. | Một cập nhật hợp lệ bị mất hoặc bị ghi đè. |
| Trạng thái trung gian không hợp lệ | Một writer cập nhật một phần object trước khi writer khác hoàn tất. | Reader quan sát tổ hợp field chưa nhất quán. |
| Phụ thuộc thứ tự | Writer B giả định writer A đã chạy trước. | Đảo thứ tự gọi hoặc thêm một nhánh xử lý làm kết quả sai. |
| Dữ liệu dẫn xuất lỗi thời | Field tổng hợp không được tính lại sau khi dữ liệu nguồn thay đổi. | Tổng tiền, số lượng hoặc trạng thái không khớp dữ liệu gốc. |
| Khó truy nguyên | Nhiều nơi có quyền sửa cùng trạng thái. | Khó xác định thay đổi nào gây ra lỗi và ai chịu trách nhiệm. |
| Kiểm thử mong manh | Test phải dựng toàn bộ object graph và thứ tự mutation. | Test dễ hỏng khi cấu trúc hoặc luồng gọi thay đổi. |

Mức độ rủi ro tăng khi object có vòng đời dài, nhiều alias, nhiều writer, thao tác bất đồng bộ hoặc nhiều field có quan hệ bất biến với nhau.

## 3. Ví dụ: nhiều thành phần cùng sửa bản nháp đơn hàng

Giả sử luồng checkout dùng chung một `OrderDraft`. Pricing cập nhật chiết khấu, Shipping cập nhật phí vận chuyển, Tax tính thuế và màn hình preview đọc tổng tiền.

```typescript
type OrderDraft = {
  items: Item[];
  subtotal: number;
  discount: number;
  shippingFee: number;
  tax: number;
  total: number;
  shippingAddress: {
    city: string;
    postalCode: string;
  };
};
```

Các thành phần cùng nhận object và tự sửa field:

```typescript
const draft: OrderDraft = loadDraft();

pricingService.applyDiscount(draft);
shippingService.updateFee(draft);
taxService.recalculate(draft);
previewService.render(draft);
```

Một phiên bản rút gọn của các writer:

```typescript
class PricingService {
  applyDiscount(draft: OrderDraft): void {
    draft.discount = calculateDiscount(draft.subtotal);
    draft.total = draft.subtotal - draft.discount
      + draft.shippingFee + draft.tax;
  }
}

class ShippingService {
  updateFee(draft: OrderDraft): void {
    draft.shippingFee = feeFor(draft.shippingAddress.city);
    draft.total = draft.subtotal - draft.discount
      + draft.shippingFee + draft.tax;
  }
}

class TaxService {
  recalculate(draft: OrderDraft): void {
    draft.tax = taxFor(
      draft.subtotal - draft.discount + draft.shippingFee,
    );
    draft.total = draft.subtotal - draft.discount
      + draft.shippingFee + draft.tax;
  }
}
```

Mỗi service có thể chạy đúng theo giả định cục bộ của nó, nhưng toàn bộ object có nhiều nơi cùng ghi. Nếu `PreviewService` đọc `total` sau khi Shipping cập nhật nhưng trước khi Tax tính lại, nó thấy tổng tiền tạm thời. Nếu một nhánh xử lý quên gọi `TaxService`, trạng thái cuối cùng cũng sai. Nếu một writer cập nhật `shippingAddress.city`, phí vận chuyển và thuế có thể cần tính lại dù hai service đó không được gọi trực tiếp.

Vấn đề cốt lõi là trạng thái của `OrderDraft` được điều khiển bởi nhiều nơi và các field có quan hệ với nhau. Người đọc phải biết cả chuỗi writer và thứ tự chúng chạy mới hiểu được giá trị `total`.

### 3.1. Ma trận writer/reader

Hãy ghi nhận thành phần nào đọc và thành phần nào ghi từng phần của object:

| Thành phần | Đọc | Ghi |
|---|---|---|
| `PricingService` | `subtotal`, `shippingFee`, `tax` | `discount`, `total` |
| `ShippingService` | `shippingAddress.city`, `subtotal`, `discount`, `tax` | `shippingFee`, `total` |
| `TaxService` | `subtotal`, `discount`, `shippingFee` | `tax`, `total` |
| `PreviewService` | `discount`, `shippingFee`, `tax`, `total` | Không ghi |
| `AddressEditor` | `shippingAddress` | `shippingAddress.city`, `shippingAddress.postalCode` |

Ma trận cho thấy `total` có ba writer và nhiều reader. Địa chỉ giao hàng có một writer trực tiếp nhưng có thể ảnh hưởng gián tiếp đến phí vận chuyển, thuế và tổng tiền. Nếu chỉ tìm nơi gán `total`, ta có thể bỏ sót đường tác động bắt đầu từ `AddressEditor`.

### 3.2. Sơ đồ luồng thay đổi

```mermaid
flowchart TD
    A[AddressEditor] -->|ghi city| D[(OrderDraft.shippingAddress)]
    D -->|ảnh hưởng phí| S[ShippingService]
    S -->|ghi shippingFee và total| O[(OrderDraft)]
    P[PricingService] -->|ghi discount và total| O
    T[TaxService] -->|ghi tax và total| O
    O -->|đọc trạng thái| V[PreviewService]
```

Sơ đồ cho thấy đường lan truyền có thể bắt đầu từ một field lồng nhau. `AddressEditor` không cần biết `PreviewService`, nhưng thay đổi của nó vẫn có thể làm dữ liệu preview thay đổi sau khi các quy tắc tính phí được chạy lại.

## 4. Phân tích thay đổi gián tiếp theo từng đường tác động

Để hiểu một thay đổi, không chỉ hỏi “ai gọi writer này?” mà còn phải hỏi “ai đang giữ hoặc đọc trạng thái mà writer sửa?”. Hãy phân tích theo các đường sau.

### 4.1. Đường reference (alias path)

Lần từ nơi tạo object đến mọi nơi nhận reference:

1. Object được tạo ở đâu và ai giữ reference đầu tiên?
2. Reference được truyền qua constructor, tham số, return value, collection hoặc container nào?
3. Có object con nào được trả ra hoặc lưu riêng ở module khác không?
4. Reference có bị cache, đăng ký làm listener hoặc giữ trong singleton không?
5. Có bản sao thực sự hay chỉ là một alias cùng object?

Ví dụ `const copy = original` chỉ tạo alias. Spread nông như `{ ...original }` tạo object ngoài mới nhưng các object con vẫn có thể được chia sẻ:

```typescript
const original = {
  customer: { city: "Da Nang" },
};

const shallowCopy = { ...original };
shallowCopy.customer.city = "Hue";

console.log(original.customer.city); // "Hue"
```

Vì vậy, khi đánh giá việc “copy object”, cần kiểm tra độ sâu sao chép và các reference lồng nhau.

### 4.2. Đường mutation (write path)

Liệt kê tất cả thao tác có thể thay đổi object:

- Gán trực tiếp field hoặc property lồng nhau.
- Gọi setter hoặc phương thức thay đổi trạng thái.
- Thêm, xóa, sắp xếp hoặc thay phần tử collection.
- Gọi hàm nhận object mutable và có quyền sửa object đó.
- Thay đổi thông qua Proxy, ORM change tracking, observer hoặc callback.
- Nạp dữ liệu mới vào cùng object reference bằng thao tác merge, assign hoặc deserialize.

Đừng chỉ tìm `object.field =`. Một hàm `normalize(order)` hoặc `refresh(order)` có thể thay đổi nhiều field bên trong mà chữ ký không nói rõ điều đó.

### 4.3. Đường quan sát (read path)

Tìm các reader phụ thuộc vào field bị thay đổi. Reader có thể:

- đọc trực tiếp ngay sau lời gọi;
- đọc sau một khoảng thời gian từ cache hoặc singleton;
- phản ứng khi observer/listener nhận thông báo;
- dùng field đó để tính một giá trị dẫn xuất;
- serialize object để gửi qua API hoặc ghi log;
- dùng object trong một request bất đồng bộ đang chờ.

Một thành phần có thể không đọc field trực tiếp nhưng vẫn phụ thuộc vào nó qua một hàm khác. Ví dụ `createInvoice(order)` đọc `order.total` bên trong; caller không thấy dependency này qua chữ ký hàm.

### 4.4. Đường tác động dẫn xuất

Một mutation có thể ảnh hưởng đến các giá trị được tính từ nó. Ví dụ:

```text
shippingAddress.city
        ↓
shippingFee
        ↓
taxableAmount
        ↓
tax
        ↓
total
        ↓
paymentRequest / invoice / preview
```

Đây là dependency chain của dữ liệu. Khi một field nguồn đổi, cần xác định giá trị dẫn xuất nào phải được tính lại, invalidated hoặc phát thông báo. Nếu một giá trị dẫn xuất được lưu lại mà không có cơ chế cập nhật, nó có thể trở thành dữ liệu lỗi thời.

## 5. Phụ thuộc vào thứ tự và thời điểm

Nhiều writer trên cùng object thường tạo ra temporal coupling: kết quả đúng phụ thuộc vào việc các thao tác được thực hiện theo thứ tự hoặc thời điểm cụ thể.

### 5.1. Thứ tự gọi

Giả sử `TaxService` tính thuế dựa trên phí vận chuyển và chiết khấu. Nếu nó chạy trước khi các giá trị đó được cập nhật, kết quả thuế dựa trên dữ liệu cũ. Nếu UI đọc object ở giữa hai bước, nó có thể hiển thị trạng thái chưa hoàn chỉnh.

Hãy xác định rõ:

- Trình tự nào là bắt buộc theo nghiệp vụ?
- Có bước nào có thể chạy song song không?
- Khi một bước thất bại, object đang ở trạng thái nào?
- Có thể đọc object trong lúc một quy trình đang cập nhật không?
- Ai chịu trách nhiệm đánh dấu bản nháp hoàn tất và công bố trạng thái mới?

Nếu thứ tự là một phần của hợp đồng, nó phải được điều phối tại một nơi rõ ràng và được kiểm thử. Nếu không có lý do nghiệp vụ để phụ thuộc thứ tự, hãy thiết kế các phép tính độc lập hoặc gom cập nhật thành một giao dịch.

### 5.2. Cập nhật bất đồng bộ và race condition

Hai tác vụ có thể cùng đọc một trạng thái cũ rồi ghi kết quả dựa trên trạng thái đó:

```typescript
async function addItem(draft: OrderDraft, item: Item) {
  const currentTotal = draft.total;
  await loadProductPrice(item.sku);
  draft.items.push(item);
  draft.total = currentTotal + item.price;
}
```

Nếu hai lần `addItem` chạy đồng thời, cả hai có thể đọc cùng `currentTotal`. Khi ghi, lần cập nhật sau có thể ghi đè kết quả của lần trước. Đây là lost update. Ngoài ra, `items` có thể đã chứa cả hai item trong khi `total` chỉ phản ánh một item.

Với trạng thái lưu trong database, cần cân nhắc transaction, optimistic concurrency/version, khóa hoặc cập nhật nguyên tử. Với object trong process, cần tuần tự hóa thao tác hoặc dùng một owner điều phối mutation. Không nên giả định `async/await` tự làm các thao tác cập nhật trở nên nguyên tử.

### 5.3. Side effect qua observer, setter và ORM

Một thay đổi có thể kích hoạt thêm hành vi:

- Setter tự cập nhật field khác hoặc phát event.
- Observer thông báo cho cache, UI hoặc service khác.
- ORM hook cập nhật timestamp, audit record hoặc quan hệ liên quan.
- Proxy ghi nhận mutation và kích hoạt callback.
- Event handler cập nhật projection hoặc gửi thông báo.

Khi truy nguyên lỗi, hãy phân biệt thao tác gán ban đầu với side effect được kích hoạt sau đó. Nếu các side effect không được công bố hoặc kiểm soát, một dòng code có thể gây ra chuỗi thay đổi khó dự đoán.

## 6. Phân biệt object dùng chung trong bộ nhớ và trạng thái dùng chung qua hạ tầng

Không phải mọi trường hợp nhiều thành phần cùng sửa “một đối tượng” đều dùng chung một JavaScript reference.

| Bối cảnh | Cơ chế chia sẻ | Rủi ro cần xem xét |
|---|---|---|
| Cùng process | Nhiều biến giữ cùng reference object. | Aliasing, mutation lồng nhau, race trong tác vụ bất đồng bộ. |
| Singleton/container | Nhiều request dùng cùng instance có trạng thái. | Dữ liệu request này rò sang request khác, tranh chấp cập nhật. |
| Cache | Nhiều module đọc/ghi cùng key hoặc object được cache. | Cache stale, ghi đè, invalidation sai. |
| Database | Nhiều transaction đọc/ghi cùng bản ghi hoặc bảng. | Lost update, dirty read tùy isolation, xung đột và schema coupling. |
| Message/event | Nhiều consumer nhận bản sao payload. | Cùng phụ thuộc schema/ý nghĩa; xử lý trùng, sai thứ tự hoặc trạng thái dẫn xuất lệch. |
| Shared memory | Nhiều process/thread truy cập vùng nhớ chung. | Race condition, đồng bộ và visibility. |

Khi dữ liệu được serialize qua mạng, reference trong bộ nhớ không được chia sẻ trực tiếp. Tuy nhiên, các service vẫn có thể cùng thay đổi một nguồn trạng thái từ xa hoặc cùng dựa vào hợp đồng dữ liệu. Hãy mô tả chính xác loại chia sẻ để chọn giải pháp đúng.

## 7. Quy trình phân tích tác động gián tiếp

Khi một object bị nhiều thành phần sửa, dùng quy trình sau để xác định phạm vi ảnh hưởng trước khi refactor.

### Bước 1: Chọn object và sự thay đổi cần điều tra

Ghi tên object, nơi tạo, vòng đời và field đang thay đổi. Ví dụ: `OrderDraft.total` bị sai sau khi địa chỉ giao hàng được sửa. Câu hỏi cụ thể giúp giới hạn việc truy vết.

### Bước 2: Tìm tất cả alias và nơi reference thoát ra

Theo dõi nơi object được truyền, trả về, lưu vào container, cache hoặc gắn với callback. Xác định chỗ nào nhận cùng reference và chỗ nào nhận bản sao nông/sâu.

### Bước 3: Lập danh sách writer

Ghi từng thao tác có thể sửa object, bao gồm sửa field lồng nhau, collection, setter và side effect. Với mỗi writer, ghi thành phần sở hữu mã, field bị sửa và điều kiện gọi.

### Bước 4: Lập danh sách reader và dữ liệu dẫn xuất

Tìm nơi đọc field bị sửa, các hàm tính toán dựa trên field đó và các consumer của giá trị dẫn xuất. Phân biệt reader trực tiếp với reader gián tiếp.

### Bước 5: Xác định thứ tự và tính đồng thời

Kiểm tra call sequence, callback, queue, promise, request đồng thời và transaction. Tìm giả định ngầm như “phí vận chuyển luôn được tính trước thuế” hoặc “chỉ một request sửa object tại một thời điểm”.

### Bước 6: Vẽ đồ thị thay đổi

Vẽ cạnh từ writer đến trạng thái nó sửa, từ trạng thái đến reader, và từ dữ liệu nguồn đến các giá trị dẫn xuất. Gắn loại cạnh `write`, `read`, `derive`, `notify` hoặc `persist` để phân biệt đường tác động.

### Bước 7: Đánh giá phạm vi và mức độ rủi ro

Ưu tiên object có nhiều writer, nhiều reader, nhiều alias, vòng đời dài, nhiều field liên quan hoặc có cập nhật bất đồng bộ. Không phải object có nhiều reader là lỗi; nhiều reader trên snapshot bất biến thường ít rủi ro hơn nhiều writer trên một object mutable.

### Bước 8: Chọn ranh giới sửa và kiểm chứng

Chọn owner cho trạng thái, thu hẹp quyền ghi, tách phép tính thuần hoặc công bố snapshot. Bổ sung kiểm thử cho bất biến, thứ tự, cạnh tranh và side effect trước khi loại bỏ đường mutation cũ.

## 8. Ví dụ phân tích đầy đủ: hồ sơ khách hàng được chia sẻ

Giả sử một object hồ sơ khách hàng được dùng trong nhiều luồng:

```typescript
type CustomerProfile = {
  id: string;
  address: {
    city: string;
    postalCode: string;
  };
  riskLevel: "LOW" | "MEDIUM" | "HIGH";
  deliveryEligible: boolean;
};
```

Các thành phần có hành vi:

```typescript
// SupportService
profile.address.city = requestedCity;

// RiskReviewService
profile.riskLevel = evaluateRisk(profile);

// DeliveryService
profile.deliveryEligible = isServiceable(profile.address);

// CheckoutService
if (profile.deliveryEligible && profile.riskLevel !== "HIGH") {
  createOrder();
}
```

Support chỉ muốn cập nhật địa chỉ. Nhưng thay đổi địa chỉ có thể làm điều kiện giao hàng mất hiệu lực. Nếu `DeliveryService` chưa chạy lại, `deliveryEligible` có thể vẫn giữ kết quả của địa chỉ cũ. Checkout đọc trạng thái kết hợp giữa địa chỉ mới và cờ cũ, tạo ra quyết định không nhất quán.

Ma trận đọc/ghi:

| Thành phần | Đọc | Ghi |
|---|---|---|
| `SupportService` | `id` | `address.city` |
| `RiskReviewService` | `address`, dữ liệu rủi ro | `riskLevel` |
| `DeliveryService` | `address` | `deliveryEligible` |
| `CheckoutService` | `deliveryEligible`, `riskLevel` | Không ghi hồ sơ |

Đường tác động cần theo dõi:

```mermaid
flowchart TD
    S[SupportService] -->|write city| A[(CustomerProfile.address)]
    A -->|input| D[DeliveryService]
    D -->|write flag| E[(deliveryEligible)]
    A -->|input| R[RiskReviewService]
    R -->|write risk| L[(riskLevel)]
    E --> C[CheckoutService]
    L --> C
```

Một thiết kế rõ trách nhiệm hơn là để module khách hàng sở hữu việc cập nhật địa chỉ và phát ra kết quả cần đánh giá lại. Module giao hàng tính eligibility từ địa chỉ mới, còn checkout sử dụng kết quả có version hoặc được xác nhận trong cùng một use case. Không để `SupportService` tự sửa một phần object rồi kỳ vọng các cờ dẫn xuất ở nơi khác tự cập nhật.

Ví dụ hợp đồng command và kết quả:

```typescript
type ChangeCustomerAddress = Readonly<{
  customerId: string;
  city: string;
  postalCode: string;
}>;

type AddressChangeResult = Readonly<{
  customerId: string;
  profileVersion: number;
  address: Readonly<{ city: string; postalCode: string }>;
}>;

const result = await customerService.changeAddress(command);
const eligibility = await deliveryPolicy.evaluate(result.address);
await customerService.recordDeliveryEligibility({
  customerId: result.customerId,
  profileVersion: result.profileVersion,
  eligible: eligibility.eligible,
});
```

Đoạn mã minh họa một hợp đồng tường minh. Trong hệ thống thực tế, việc cập nhật địa chỉ và eligibility có thể cần một workflow hoặc trạng thái “pending evaluation” để xử lý lỗi giữa các bước. Version giúp phát hiện kết quả đánh giá thuộc về phiên bản địa chỉ nào, tránh ghi kết quả cũ lên hồ sơ đã đổi tiếp.

## 9. Cách giảm rủi ro do nhiều writer

### 9.1. Xác định một owner cho trạng thái nghiệp vụ

Chọn một module hoặc aggregate chịu trách nhiệm bảo vệ bất biến và thay đổi trạng thái. Các thành phần khác gửi command hoặc gọi API của owner. Owner kiểm tra điều kiện và áp dụng thay đổi theo quy tắc.

Một owner không có nghĩa là tất cả logic phải nằm trong một class lớn. Nó có nghĩa quyền thay đổi trạng thái được điều phối qua một ranh giới có trách nhiệm rõ.

### 9.2. Công bố command thay cho reference mutable

Thay vì trả object nội bộ cho caller sửa:

```typescript
const profile = await profiles.get(customerId);
profile.address.city = city;
await profiles.save(profile);
```

Công bố hành động có ý nghĩa:

```typescript
await customers.changeAddress({ customerId, city, postalCode });
```

Owner có thể xác thực, cập nhật version, ghi audit và phát sự kiện sau khi trạng thái hợp lệ.

### 9.3. Dùng snapshot hoặc DTO bất biến cho reader

Reader thường chỉ cần quan sát dữ liệu. Cấp một snapshot thay vì object mutable giúp giảm khả năng vô tình thay đổi trạng thái:

```typescript
type CustomerSummary = Readonly<{
  customerId: string;
  city: string;
  riskLevel: "LOW" | "MEDIUM" | "HIGH";
  version: number;
}>;
```

Snapshot cần có semantics rõ: nó phản ánh dữ liệu tại thời điểm nào và có thể cũ đến mức nào. `Readonly` trong TypeScript chủ yếu là ràng buộc ở thời điểm biên dịch; nếu cần bảo vệ runtime, phải tránh rò reference mutable hoặc sao chép/đóng băng phù hợp.

### 9.4. Tách phép tính thuần khỏi mutation

Phép tính thuần nhận input và trả kết quả mới, không sửa input:

```typescript
type PricingInput = Readonly<{
  subtotal: number;
  discount: number;
  shippingFee: number;
}>;

type PricingResult = Readonly<{
  taxableAmount: number;
  tax: number;
  total: number;
}>;

function calculatePricing(input: PricingInput): PricingResult {
  const taxableAmount = input.subtotal - input.discount + input.shippingFee;
  const tax = taxableAmount * 0.1;

  return {
    taxableAmount,
    tax,
    total: taxableAmount + tax,
  };
}
```

Hàm thuần dễ kiểm thử và không tạo side effect lên object do caller truyền vào. Một owner có thể nhận kết quả và quyết định cập nhật trạng thái trong một bước có kiểm soát.

### 9.5. Quản lý đồng thời và phiên bản

Khi nhiều request có thể cập nhật cùng một trạng thái, dùng cơ chế phù hợp với kho lưu trữ:

- transaction để gom nhiều cập nhật cần nguyên tử;
- optimistic concurrency bằng version để phát hiện dữ liệu đã đổi;
- khóa hoặc cập nhật nguyên tử khi cần bảo vệ thao tác đọc-sửa-ghi;
- idempotency key để retry không lặp tác động;
- xử lý xung đột rõ ràng thay vì âm thầm ghi đè.

Không có một cơ chế đồng bộ duy nhất phù hợp mọi hệ thống. Cần xác định tính nhất quán cần thiết, thời gian giữ lock, khả năng retry và hành vi khi một bước thất bại.

## 10. Kiểm thử thay đổi gián tiếp

Kiểm thử cần chứng minh rằng mutation không làm hỏng reader, bất biến hoặc dữ liệu dẫn xuất.

| Loại kiểm thử | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Unit test writer | Writer chỉ thay đổi phần trạng thái được phép và duy trì bất biến không? | `changeAddress` không làm thay đổi risk level. |
| Unit test reader | Reader xử lý đúng snapshot hoặc trạng thái được công bố không? | Checkout từ chối địa chỉ chưa được đánh giá. |
| Mutation isolation test | Thay đổi object trả về có làm đổi trạng thái owner không? | Sửa DTO của caller không làm đổi aggregate. |
| Order-of-operations test | Các bước có kết quả đúng theo trình tự được quy định không? | Thay địa chỉ rồi tính lại phí và eligibility. |
| Concurrency test | Cập nhật đồng thời có gây lost update hoặc phá bất biến không? | Hai request cùng giữ sản phẩm cuối cùng. |
| Integration test | Transaction, version và persistence hoạt động đúng không? | Cập nhật với version cũ bị từ chối. |

Ví dụ kiểm tra snapshot không chia sẻ reference:

```typescript
const summary = customer.toSummary();
const originalCity = customer.city;

// Consumer chỉ sửa bản sao mà nó nhận.
const consumerCopy = { ...summary };
consumerCopy.city = "Hue";

expect(customer.city).toBe(originalCity);
```

Nếu snapshot có object lồng nhau, test cần sửa cả field lồng nhau để xác nhận không còn reference mutable bị rò ra. Một shallow copy có thể chưa đủ.

Test cũng cần xác nhận các giá trị dẫn xuất được cập nhật hoặc invalidated sau mutation nguồn. Ví dụ, khi địa chỉ đổi, eligibility cũ phải bị đánh dấu chưa xác minh cho đến khi được tính lại.

## 11. Sai lầm thường gặp

- **Chỉ tìm nơi gán field trực tiếp:** bỏ sót setter, method, collection mutation, ORM hook và callback.
- **Cho rằng object được truyền qua tham số là bản sao:** trong nhiều ngôn ngữ tham chiếu, caller và callee có thể cùng truy cập một object.
- **Nhầm shallow copy với deep copy:** object con vẫn có thể bị chia sẻ qua alias.
- **Cho nhiều module quyền sửa vì chúng đều cần dữ liệu:** quyền đọc không đồng nghĩa với quyền ghi.
- **Cập nhật một field mà quên dữ liệu dẫn xuất:** thay đổi địa chỉ nhưng không tính lại phí hoặc eligibility.
- **Dựa vào thứ tự gọi không được công bố:** một luồng khác có thể gọi writer theo thứ tự khác hoặc đọc object ở trạng thái trung gian.
- **Cho rằng async/await bảo đảm an toàn đồng thời:** các tác vụ vẫn có thể xen kẽ giữa những lần đọc và ghi.
- **Dùng lock mà không xác định phạm vi:** có thể tạo deadlock, giảm throughput hoặc không bảo vệ được dữ liệu ngoài phạm vi lock.
- **Dùng snapshot nhưng vẫn trả reference lồng nhau:** caller vẫn có thể sửa trạng thái owner qua object con.
- **Chuyển mọi mutation vào một class khổng lồ:** quyền sở hữu rõ không đồng nghĩa gom mọi trách nhiệm vào một nơi không kết dính.

## 12. Checklist phân tích object có nhiều writer

- [ ] Đã xác định nơi tạo object và vòng đời của nó chưa?
- [ ] Những thành phần nào giữ cùng reference hoặc reference đến object con?
- [ ] Có nơi nào trả object mutable ra ngoài, lưu vào cache hoặc singleton không?
- [ ] Đã tìm direct assignment, setter, collection mutation, hook và callback chưa?
- [ ] Field nào có nhiều writer và writer nào chịu trách nhiệm chính?
- [ ] Reader trực tiếp và gián tiếp nào phụ thuộc vào các field đó?
- [ ] Có dữ liệu dẫn xuất cần tính lại hoặc invalidation sau mutation không?
- [ ] Có giả định về thứ tự, thời điểm hoặc thao tác bất đồng bộ không?
- [ ] Có nguy cơ race condition, lost update hoặc trạng thái trung gian không hợp lệ không?
- [ ] Có thể giới hạn quyền ghi qua owner/command và cấp snapshot bất biến cho reader không?
- [ ] Unit, mutation isolation, order-of-operations, concurrency và integration test đã bao phủ ranh giới quan trọng chưa?

Khi nhiều thành phần cùng sửa một object, tác động của thay đổi không dừng ở nơi thực hiện phép gán. Nó có thể lan qua alias, object con, reader, dữ liệu dẫn xuất và các thao tác chạy sau đó. Hãy lần theo reference, lập bản đồ writer/reader, xác định quyền sở hữu và kiểm tra các giả định về thứ tự. Một ranh giới tốt giới hạn nơi được phép thay đổi trạng thái và công bố dữ liệu mà các thành phần khác cần quan sát.
